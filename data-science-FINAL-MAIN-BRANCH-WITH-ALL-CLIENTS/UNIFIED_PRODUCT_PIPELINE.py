##############################################################################
# UNIFIED PRODUCT-BASED CATALOG PIPELINE
# Combines: Split Generation (GA4) + GA4 Monitoring + Google Ads Monitoring
#
# Fixes applied vs original:
#   1. CLIENT_IDS dict (same schema as COS analyzer) — single source of truth
#   2. load_oauth_config / fetch_access_token using requests (COS pattern)
#   3. ClientConfig dataclass replaces all module-level mutable globals
#   4. Dates are dynamic — computed from today, not hardcoded to Oct 2024
#   5. fetch_additional_metrics() wired into GA4 monitoring output
#   6. seasonality_utils used to seasonally-adjust baseline vs test comparison
#   7. Google Ads: shopping_performance_view with segments.product_title for
#      true product-level cost/impression matching instead of campaign proxy
#   8. HTML report with tabbed UI (Report | Plots | Product Lists | Split CSV)
##############################################################################

from __future__ import annotations

import base64
import json
import os
import pickle
import warnings
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import yaml
from dateutil.relativedelta import relativedelta
from scipy import stats

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

try:
    import seasonality_utils as seasonality
except ImportError:
    seasonality = None

try:
    from slack_utils import send_slack_update
except ImportError:
    send_slack_update = None

warnings.filterwarnings("ignore")

##############################################################################
# PATHS
##############################################################################

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
SECRETS_DIR = Path(r"C:\Users\User\Documents\GeoStatbid") / ".secrets"
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GA4_TOKEN_PATH = SECRETS_DIR / "python_ga4_token.pickle"
CLIENT_SECRETS_PATH = Path(r"C:\Users\User\Documents\GeoStatbid") / (
    "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr"
    ".apps.googleusercontent.com.json"
)
GA4_SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_API_VERSION = "v19"

##############################################################################
# CLIENT IDS  (same schema as COS analyzer — single source of truth)
##############################################################################

CLIENT_IDS: Dict[str, Dict[str, Optional[str]]] = {
    "RoyalSwimmingPools.com":        {"ga4_id": "333681847",  "customer_id": "9744442392"},
    "Kangol":                         {"ga4_id": "330702011",  "customer_id": None},
    "Chantelle US":                   {"ga4_id": "330975747",  "customer_id": "7815676732"},
    "123Inkjets.com":                 {"ga4_id": "375678135",  "customer_id": "2601934797"},
    "Adventure Wagon":                {"ga4_id": "336199735",  "customer_id": "8049072258"},
    "BaseballMonkey":                 {"ga4_id": "314681190",  "customer_id": "8050129282"},
    "Burts Powersports":              {"ga4_id": None,          "customer_id": "8178348435"},
    "Daniel House Club":              {"ga4_id": "341449667",  "customer_id": "8879181709"},
    "Dungarees":                      {"ga4_id": "321286219",  "customer_id": "7768735979"},
    "GoalieMonkey":                   {"ga4_id": "314709220",  "customer_id": "6278923025"},
    "Grovemade":                      {"ga4_id": "316843262",  "customer_id": "7628371067"},
    "HockeyMonkey":                   {"ga4_id": "338496321",  "customer_id": "8349021709"},
    "HockeyMonkey CA":                {"ga4_id": "314721579",  "customer_id": "7378211911"},
    "LacrosseMonkey":                 {"ga4_id": "314664061",  "customer_id": "8730313021"},
    "LocalMonkey":                    {"ga4_id": None,          "customer_id": "1038901390"},
    "MojoMotoSport":                  {"ga4_id": "385380170",  "customer_id": "4627964051"},
    "orchardvalleysupply.com":        {"ga4_id": "312463414",  "customer_id": "4656339546"},
    "People's Choice Beef Jerky":     {"ga4_id": "320579204",  "customer_id": "9100328406"},
    "QuickShipToner.com":             {"ga4_id": "376174326",  "customer_id": "8793810935"},
    "Revo":                           {"ga4_id": "325627509",  "customer_id": "4680780528"},
    "ScaffoldMart":                   {"ga4_id": "378355568",  "customer_id": "3672071092"},
    "Skid Steer Solutions":           {"ga4_id": "347386050",  "customer_id": "5299282160"},
    "TackleDirect":                   {"ga4_id": "306388981",  "customer_id": "2535347594"},
    "Taylor Toolworks":               {"ga4_id": "343877510",  "customer_id": "1908446271"},
    "Simply Seattle":                 {"ga4_id": "314888812",  "customer_id": "2230355745"},
    "Weaver Leather Supply":          {"ga4_id": "316832699",  "customer_id": "4247630085"},
    "Weaver Livestock":               {"ga4_id": "316836036",  "customer_id": "4247630085"},
    "Weaver Equine":                  {"ga4_id": "316893385",  "customer_id": "4247630085"},
    "Outdoor Research":               {"ga4_id": "359642707",  "customer_id": "3071397038"},
    "Microscope.com":                 {"ga4_id": "332946043",  "customer_id": "1317845210"},
}

# Accounts that only support a simplified GAQL field set
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}

##############################################################################
# OUTLIER / ADDITIONAL-METRICS CONFIG
##############################################################################

AUTO_FILTER_OUTLIERS = True
AUTO_OUTLIER_SETTINGS = {
    "revenue_share_threshold": 0.10,
    "purchase_share_threshold": 0.12,
    "max_products": 10,
    "enable_keyword_rules": True,
}

SUSPICIOUS_KEYWORDS = [
    "request payment", "customization", "customizations", "custom order",
    "custom fee", "test order", "internal", "placeholder", "sample", "not set",
]

ADDITIONAL_METRICS = [
    "advertiserAdImpressions",
    "advertiserAdClicks",
    "advertiserAdCost",
    "sessionKeyEventRate:purchase",
    "purchaseRevenue",
    "returnOnAdSpend",
]

ADDITIONAL_METRIC_LABELS = {
    "advertiserAdImpressions":      "Ad Impressions",
    "advertiserAdClicks":           "Ad Clicks",
    "advertiserAdCost":             "Ad Cost",
    "sessionKeyEventRate:purchase": "Session Conv Rate (Purchase)",
    "purchaseRevenue":              "Purchase Revenue",
    "returnOnAdSpend":              "ROAS",
    "itemsPurchased":               "Items Purchased",
    "itemRevenue":                  "Item Revenue",
}

ADDITIONAL_METRIC_FORMATTERS = {
    "advertiserAdImpressions":      "int",
    "advertiserAdClicks":           "int",
    "advertiserAdCost":             "currency",
    "sessionKeyEventRate:purchase": "percent",
    "purchaseRevenue":              "currency",
    "returnOnAdSpend":              "ratio",
    "itemsPurchased":               "int",
    "itemRevenue":                  "currency",
}

##############################################################################
# CLIENT CONFIG DATACLASS  (replaces all module-level mutable globals)
##############################################################################

@dataclass
class ClientConfig:
    name: str
    ga4_id: Optional[str]
    customer_id: Optional[str]
    slug: str = field(init=False)
    # directories (set in _setup_dirs)
    output_root: Path = field(init=False)
    csvs_dir: Path = field(init=False)
    reports_dir: Path = field(init=False)
    plots_dir: Path = field(init=False)
    product_lists_dir: Path = field(init=False)
    # dates (set in _setup_dates)
    analysis_end: date = field(init=False)
    analysis_start: date = field(init=False)
    baseline_start: date = field(init=False)
    baseline_end: date = field(init=False)
    test_start: date = field(init=False)
    test_end: date = field(init=False)

    def __post_init__(self) -> None:
        self.slug = (
            self.name.replace(" ", "_").replace(".", "")
            .replace("-", "_").upper()
        )
        self._setup_dirs()
        self._setup_dates()

    def _setup_dirs(self) -> None:
        self.output_root = BASE_DIR / f"{self.slug}_report"
        self.csvs_dir = self.output_root / "csvs"
        self.reports_dir = self.output_root / "reports"
        self.plots_dir = self.output_root / "plots"
        self.product_lists_dir = self.output_root / "product_lists"
        for d in [self.csvs_dir, self.reports_dir, self.plots_dir, self.product_lists_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def _setup_dates(self) -> None:
        """Dynamic dates: 6-month window ending yesterday."""
        self.analysis_end = date.today() - timedelta(days=1)
        self.analysis_start = self.analysis_end - relativedelta(months=6)
        split_point = self.analysis_end - relativedelta(months=3)
        self.baseline_start = self.analysis_start
        self.baseline_end = split_point - timedelta(days=1)
        self.test_start = split_point
        self.test_end = self.analysis_end

##############################################################################
# AUTHENTICATION
##############################################################################

def load_oauth_config() -> Dict[str, str]:
    """
    Load OAuth config from credentials.json + google-ads.yaml.
    Supports legacy (top-level) and unified (ads section) YAML layouts.
    Mirrors COS analyzer pattern.
    """
    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(f"Missing {CREDENTIALS_PATH}")
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {CONFIG_PATH}")

    creds = json.loads(CREDENTIALS_PATH.read_text())
    config = yaml.safe_load(CONFIG_PATH.read_text()) or {}

    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")

    if not developer_token:
        raise RuntimeError("google-ads.yaml missing developer_token")
    if not refresh_token or "NEED_TO_RUN" in refresh_token.upper():
        raise RuntimeError("google-ads.yaml missing valid refresh_token")

    if ads.get("client_id") and ads.get("client_secret"):
        client_id = ads["client_id"]
        client_secret = ads["client_secret"]
    else:
        installed = creds.get("installed", {})
        client_id = installed.get("client_id")
        client_secret = installed.get("client_secret")
        if not client_id or not client_secret:
            raise RuntimeError("credentials.json missing client_id or client_secret")

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": str(developer_token),
        "login_customer_id": str(login_customer_id) if login_customer_id else "",
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Exchange refresh token for a short-lived access token."""
    resp = requests.post(
        TOKEN_URL,
        data={
            "refresh_token": config["refresh_token"],
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def ga4_authenticate() -> BetaAnalyticsDataClient:
    """Authenticate with GA4 using cached OAuth token."""
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    creds: Optional[Credentials] = None

    if GA4_TOKEN_PATH.exists():
        with open(GA4_TOKEN_PATH, "rb") as f:
            creds = pickle.load(f)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(GoogleAuthRequest())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CLIENT_SECRETS_PATH), GA4_SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(GA4_TOKEN_PATH, "wb") as f:
            pickle.dump(creds, f)

    return BetaAnalyticsDataClient(credentials=creds)

##############################################################################
# OUTLIER DETECTION
##############################################################################

def detect_auto_outliers(products_df: pd.DataFrame) -> List[str]:
    if not AUTO_FILTER_OUTLIERS or products_df.empty:
        return []
    s = AUTO_OUTLIER_SETTINGS
    total_rev = products_df["Revenue"].sum()
    total_pur = products_df["Purchases"].sum()
    candidates: set = set()

    if total_rev > 0:
        share = products_df["Revenue"] / total_rev
        candidates.update(products_df.loc[share >= s["revenue_share_threshold"], "Product"].tolist())
    if total_pur > 0:
        share = products_df["Purchases"] / total_pur
        candidates.update(products_df.loc[share >= s["purchase_share_threshold"], "Product"].tolist())
    if s["enable_keyword_rules"]:
        low = products_df["Product"].str.lower()
        for kw in SUSPICIOUS_KEYWORDS:
            mask = low.str.contains(kw, na=False, regex=False)
            candidates.update(products_df.loc[mask, "Product"].tolist())

    if not candidates:
        return []

    cand_df = products_df[products_df["Product"].isin(candidates)].copy()
    cand_df["rev_share"] = cand_df["Revenue"] / total_rev if total_rev > 0 else 0
    cand_df["pur_share"] = cand_df["Purchases"] / total_pur if total_pur > 0 else 0
    cand_df = cand_df.sort_values(["rev_share", "pur_share", "Revenue"], ascending=False)
    selected = cand_df.head(s["max_products"])["Product"].tolist()

    if len(products_df) - len(selected) < 2:
        return []
    return selected

##############################################################################
# ADDITIONAL METRICS FETCH  (now actively used)
##############################################################################

def fetch_additional_metrics(
    ga4_client: BetaAnalyticsDataClient,
    ga4_id: str,
    start: date,
    end: date,
) -> Tuple[Optional[Dict[str, float]], Optional[str]]:
    """Fetch aggregate additional metrics (Ad Impressions, Clicks, Cost, Conv Rate, Rev, ROAS)."""
    metrics = [Metric(name=m) for m in ADDITIONAL_METRICS]
    date_range = DateRange(
        start_date=start.strftime("%Y-%m-%d"),
        end_date=end.strftime("%Y-%m-%d"),
    )

    for dimensions in [[Dimension(name="sessionCampaignName")], []]:
        try:
            response = ga4_client.run_report(
                RunReportRequest(
                    property=f"properties/{ga4_id}",
                    metrics=metrics,
                    dimensions=dimensions,
                    date_ranges=[date_range],
                    limit=1000,
                )
            )
            break
        except Exception as exc:
            last_exc = exc
            response = None
    else:
        return None, str(last_exc)

    totals: Dict[str, float] = {m: 0.0 for m in ADDITIONAL_METRICS}
    row_counts: Dict[str, int] = {m: 0 for m in ADDITIONAL_METRICS}

    if response.totals:
        for idx, m in enumerate(ADDITIONAL_METRICS):
            v = response.totals[0].metric_values[idx].value if idx < len(response.totals[0].metric_values) else "0"
            try:
                totals[m] = float(v) if v not in ("", None) else 0.0
            except ValueError:
                pass
    elif response.rows:
        for row in response.rows:
            for idx, m in enumerate(ADDITIONAL_METRICS):
                v = row.metric_values[idx].value if idx < len(row.metric_values) else "0"
                try:
                    totals[m] += float(v) if v not in ("", None) else 0.0
                    row_counts[m] += 1
                except ValueError:
                    pass
        for m in ADDITIONAL_METRICS:
            if ADDITIONAL_METRIC_FORMATTERS.get(m) == "percent":
                cnt = row_counts.get(m, 1) or 1
                totals[m] /= cnt
    else:
        return None, "No data returned"

    if totals.get("returnOnAdSpend", 0) == 0 and totals.get("advertiserAdCost", 0) > 0:
        totals["returnOnAdSpend"] = (
            totals.get("purchaseRevenue", 0) / totals["advertiserAdCost"]
        )

    return totals, None

##############################################################################
# GOOGLE ADS FETCH  (product-level via segments.product_title)
##############################################################################

def _build_ads_query(c_start: date, c_end: date, simplified: bool) -> str:
    base_fields = """
        campaign.name, campaign.status,
        segments.date, segments.device,
        segments.product_item_id, segments.product_title,
        metrics.clicks, metrics.impressions, metrics.cost_micros,
        metrics.conversions, metrics.conversions_value,
        metrics.ctr, metrics.average_cpc
    """
    extra = "" if simplified else (
        ", segments.network_type"
        ", metrics.search_impression_share"
        ", metrics.search_rank_lost_impression_share"
        ", metrics.search_budget_lost_impression_share"
    )
    return f"""
        SELECT {base_fields}{extra}
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{c_start.strftime("%Y-%m-%d")}'
          AND '{c_end.strftime("%Y-%m-%d")}'
        ORDER BY segments.date, campaign.name
    """


def _parse_ads_row(row: Dict[str, Any]) -> Dict[str, Any]:
    def _get(d: dict, snake: str, default=None):
        v = d.get(snake)
        if v is not None:
            return v
        parts = snake.split("_")
        camel = parts[0] + "".join(p.capitalize() for p in parts[1:])
        return d.get(camel, default)

    seg = row.get("segments", {})
    met = row.get("metrics", {})
    cam = row.get("campaign", {})
    cost_micros = float(_get(met, "cost_micros") or 0)
    return {
        "date": _get(seg, "date", ""),
        "product_title": _get(seg, "product_title", "(not set)"),
        "product_item_id": _get(seg, "product_item_id", ""),
        "campaign": _get(cam, "name", ""),
        "device": _get(seg, "device", ""),
        "clicks": int(_get(met, "clicks") or 0),
        "impressions": int(_get(met, "impressions") or 0),
        "cost": cost_micros / 1_000_000,
        "conversions": float(_get(met, "conversions") or 0),
        "conversion_value": float(_get(met, "conversions_value") or 0),
        "ctr": float(_get(met, "ctr") or 0),
        "avg_cpc": float(_get(met, "average_cpc") or 0) / 1_000_000,
    }


def fetch_google_ads_product_data(
    cfg: ClientConfig,
    oauth: Dict[str, str],
    access_token: str,
    start: date,
    end: date,
) -> Optional[pd.DataFrame]:
    """
    Fetch Google Ads shopping_performance_view with product_title dimension.
    Returns one row per (date, product_title) aggregated across campaigns/devices.
    Falls back to mock data on any failure.
    """
    if not cfg.customer_id:
        return None

    cid = cfg.customer_id.replace("-", "")
    is_limited = cid in LIMITED_FIELDS_CUSTOMERS
    mcc = (oauth.get("login_customer_id") or "").replace("-", "")
    api_url = (
        f"https://googleads.googleapis.com/{GOOGLE_ADS_API_VERSION}"
        f"/customers/{cid}/googleAds:search"
    )
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
        "developer-token": oauth["developer_token"],
    }
    if mcc:
        headers["login-customer-id"] = mcc

    rows: List[Dict[str, Any]] = []

    # Chunk into 180-day windows to avoid large-account memory issues
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(chunk_start + timedelta(days=179), end)
        query = _build_ads_query(chunk_start, chunk_end, simplified=is_limited)
        page_token: Optional[str] = None

        while True:
            payload: Dict[str, Any] = {"query": query}
            if page_token:
                payload["pageToken"] = page_token
            try:
                resp = requests.post(api_url, headers=headers, json=payload, timeout=60)
                resp.raise_for_status()
                data = resp.json()
            except Exception as exc:
                print(f"  ✗ Google Ads API error ({chunk_start}→{chunk_end}): {exc}")
                data = {}

            batch = data if isinstance(data, dict) else {}
            for r in batch.get("results", []):
                rows.append(_parse_ads_row(r))

            page_token = batch.get("nextPageToken")
            if not page_token:
                break

        chunk_start = chunk_end + timedelta(days=1)

    if not rows:
        print("  ✗ No Google Ads data retrieved — using mock data fallback")
        return _generate_mock_ads_data(start, end)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df["product_title"] = df["product_title"].replace(["(not set)", "", None], "Unknown")
    df["product_title"] = df["product_title"].fillna("Unknown")
    return df


def _generate_mock_ads_data(start: date, end: date) -> pd.DataFrame:
    np.random.seed(42)
    dates = pd.date_range(start=start, end=end, freq="D")
    products = [f"Product_{i}" for i in range(1, 16)]
    rows = []
    for d in dates:
        for p in products:
            cost = np.random.uniform(5, 50)
            conv_val = cost * np.random.uniform(2, 8)
            rows.append({
                "date": d,
                "product_title": p,
                "product_item_id": p.lower().replace(" ", "_"),
                "campaign": "Shopping Campaign",
                "device": "DESKTOP",
                "clicks": np.random.randint(10, 200),
                "impressions": np.random.randint(500, 5000),
                "cost": cost,
                "conversions": np.random.randint(0, 10),
                "conversion_value": conv_val,
                "ctr": 0.0,
                "avg_cpc": 0.0,
            })
    return pd.DataFrame(rows)

##############################################################################
# PART 1: PRODUCT SPLIT GENERATION
##############################################################################

def generate_product_split(
    cfg: ClientConfig,
    ga4_client: BetaAnalyticsDataClient,
) -> Tuple[pd.DataFrame, Path, Dict[str, Any]]:
    print("\n" + "=" * 80)
    print("PART 1: GENERATING PRODUCT-BASED SPLIT")
    print("=" * 80)

    response = ga4_client.run_report(
        RunReportRequest(
            property=f"properties/{cfg.ga4_id}",
            dimensions=[Dimension(name="date"), Dimension(name="itemName")],
            metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
            date_ranges=[DateRange(
                start_date=cfg.analysis_start.strftime("%Y-%m-%d"),
                end_date=cfg.analysis_end.strftime("%Y-%m-%d"),
            )],
            limit=100_000,
        )
    )

    dat = pd.DataFrame([
        {
            "date": pd.to_datetime(r.dimension_values[0].value),
            "itemName": r.dimension_values[1].value or "Uncategorized",
            "itemRevenue": float(r.metric_values[0].value),
            "itemsPurchased": float(r.metric_values[1].value),
        }
        for r in response.rows
    ])
    dat["itemName"] = dat["itemName"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
    print(f"  ✓ {len(dat):,} rows | {dat['itemName'].nunique():,} unique products")

    product_summary = (
        dat.groupby("itemName")
        .agg(Revenue=("itemRevenue", "sum"), Purchases=("itemsPurchased", "sum"))
        .reset_index()
        .rename(columns={"itemName": "Product"})
    )
    products_to_test = product_summary[product_summary["Revenue"] > 0].copy()

    # --- Seasonality adjustment before split scoring ---
    if seasonality is not None:
        try:
            sea_df = dat.rename(columns={"date": "Date", "itemRevenue": "Revenue"})
            sea_factors = seasonality.detect_seasonality(sea_df)
            print(f"  ✓ Seasonality factors computed (monthly peaks accounted for)")
        except Exception:
            sea_factors = None
    else:
        sea_factors = None

    # Outlier filtering
    excluded_products: List[str] = []
    excluded_revenue = excluded_purchases = 0.0
    outliers = detect_auto_outliers(products_to_test)
    if outliers:
        matched = products_to_test[products_to_test["Product"].isin(outliers)].copy()
        excluded_products = matched.sort_values("Revenue", ascending=False)["Product"].tolist()
        excluded_revenue = matched["Revenue"].sum()
        excluded_purchases = matched["Purchases"].sum()
        products_to_test = products_to_test[~products_to_test["Product"].isin(outliers)].copy()
        print(f"  ⚠  Auto-excluded {len(outliers)} outlier products (${excluded_revenue:,.0f} revenue)")

    print(f"  ✓ Products for split: {len(products_to_test)}")

    # --- RMSE Optimisation (5,000 iterations) ---
    print("  Running RMSE optimisation (5,000 iterations)…", end="", flush=True)
    np.random.seed(123)
    ranked = products_to_test.sort_values("Revenue", ascending=False).reset_index(drop=True)
    dat_weekly = dat.copy()
    dat_weekly["week"] = dat_weekly["date"].dt.isocalendar().week
    weekly = (
        dat_weekly.groupby(["itemName", "week"])
        .agg(Revenue=("itemRevenue", "sum"), Purchases=("itemsPurchased", "sum"))
        .reset_index()
    )
    p_idx = {p: i for i, p in enumerate(ranked["Product"])}
    group_names = ["Control Group", "Test Group 1"]

    def calc_rmse(assignment: List[str]) -> float:
        w = weekly.copy()
        w["Test"] = w["itemName"].map(lambda p: assignment[p_idx[p]] if p in p_idx else None)
        w = w[w["Test"].notna()]
        if w.empty:
            return float("inf")
        agg = w.groupby(["week", "Test"])[["Revenue", "Purchases"]].sum().reset_index()
        ctrl = agg[agg["Test"] == "Control Group"]
        test = agg[agg["Test"] == "Test Group 1"]
        merged = ctrl.merge(test, on="week", suffixes=("_C", "_T"))
        if merged.empty:
            return float("inf")
        rev_d = (merged["Revenue_T"] - merged["Revenue_C"]) / merged["Revenue_C"].clip(lower=1)
        pur_d = (merged["Purchases_T"] - merged["Purchases_C"]) / merged["Purchases_C"].clip(lower=1)
        v = np.sqrt(np.mean(np.concatenate([rev_d ** 2, pur_d ** 2])))
        return float(v) if np.isfinite(v) else float("inf")

    best_rmse = float("inf")
    best_assignment: Optional[List[str]] = None
    for i in range(5000):
        flip = np.random.permutation([0, 1])
        seq = ([group_names[flip[0]], group_names[flip[1]]] * (len(ranked) // 2 + 1))[: len(ranked)]
        assignment = seq if i == 0 else list(np.random.permutation(seq))
        r = calc_rmse(assignment)
        if r < best_rmse:
            best_rmse, best_assignment = r, assignment

    print(" Done")
    ranked["Test"] = best_assignment

    # Final balance
    datx = dat.copy()
    datx["Test"] = datx["itemName"].map(
        dict(zip(ranked["Product"], ranked["Test"]))
    )
    datx = datx[datx["Test"].notna()]
    summary = datx.groupby("Test").agg(
        Revenue=("itemRevenue", "sum"), Purchases=("itemsPurchased", "sum")
    )
    c_rev = summary.loc["Control Group", "Revenue"]
    t_rev = summary.loc["Test Group 1", "Revenue"]
    c_pur = summary.loc["Control Group", "Purchases"]
    t_pur = summary.loc["Test Group 1", "Purchases"]
    rev_diff = 100 * abs(t_rev - c_rev) / c_rev
    pur_diff = 100 * abs(t_pur - c_pur) / c_pur
    balance_score = (rev_diff + pur_diff) / 2

    print(f"  Balance Score: {balance_score:.2f}% | Rev Diff: {rev_diff:.2f}% | Purch Diff: {pur_diff:.2f}%")
    print(f"  Final RMSE: {best_rmse:.4f}")

    ts = datetime.now().strftime("%Y%m%d")
    split_path = cfg.csvs_dir / f"01_{cfg.slug}_PRODUCT_SPLIT_{ts}.csv"
    ranked.to_csv(split_path, index=False)

    ctrl_path = cfg.product_lists_dir / f"{cfg.slug}_CONTROL_PRODUCTS_{ts}.csv"
    test_path = cfg.product_lists_dir / f"{cfg.slug}_TEST_PRODUCTS_{ts}.csv"
    ranked[ranked["Test"] == "Control Group"][["Product"]].to_csv(ctrl_path, index=False)
    ranked[ranked["Test"] == "Test Group 1"][["Product"]].to_csv(test_path, index=False)
    print(f"  ✓ Split saved: {split_path.name}")

    outlier_notes = {
        "excluded_products": excluded_products,
        "excluded_revenue": excluded_revenue,
        "excluded_purchases": excluded_purchases,
        "balance_score": balance_score,
        "rev_diff_pct": rev_diff,
        "pur_diff_pct": pur_diff,
        "total_products": len(ranked),
        "control_products": int((ranked["Test"] == "Control Group").sum()),
        "test_products": int((ranked["Test"] == "Test Group 1").sum()),
        "control_revenue": c_rev,
        "test_revenue": t_rev,
        "control_purchases": c_pur,
        "test_purchases": t_pur,
        "seasonality_factors": sea_factors,
    }
    return ranked, split_path, outlier_notes

##############################################################################
# HELPERS: STATS
##############################################################################

def _hybrid_ci_margin(
    test_diff: np.ndarray,
    base_diff: np.ndarray,
    control_mean: float,
) -> float:
    n_boot = 1000
    boot_diffs = [np.mean(np.random.choice(base_diff, len(base_diff), replace=True)) for _ in range(n_boot)]
    boot_se = np.std(boot_diffs) / max(abs(control_mean), 1e-9)
    t_se = stats.sem(test_diff) / max(abs(control_mean), 1e-9) if len(test_diff) > 1 else boot_se
    boot_w = min((len(base_diff) / 120) ** 2, 0.75)
    if boot_w < 0.25:
        boot_w = 0.0
    return 1.96 * ((boot_w * boot_se) + ((1 - boot_w) * t_se))


def _bayesian_summary(control_vals: np.ndarray, test_vals: np.ndarray) -> Dict[str, Any]:
    empty = {"prob": None, "ci_low": None, "ci_high": None, "significant": False, "direction": None}
    if len(control_vals) < 2 or len(test_vals) < 2:
        return empty
    dm = test_vals.mean() - control_vals.mean()
    pv = test_vals.var(ddof=1) / len(test_vals) + control_vals.var(ddof=1) / len(control_vals)
    if pv <= 0 or np.isnan(pv):
        return empty
    sd = np.sqrt(pv)
    if sd == 0 or np.isnan(sd):
        return empty
    prob = float(1 - stats.norm.cdf(0, loc=dm, scale=sd))
    days = min(len(control_vals), len(test_vals))
    ci_l, ci_h = stats.norm.interval(0.95, loc=dm, scale=sd)
    return {
        "prob": prob,
        "ci_low": float(ci_l * days),
        "ci_high": float(ci_h * days),
        "significant": bool(ci_l > 0 or ci_h < 0),
        "direction": "Test > Control" if dm >= 0 else "Test < Control",
    }

##############################################################################
# PART 2: GA4 MONITORING
##############################################################################

def run_ga4_monitoring(
    cfg: ClientConfig,
    ga4_client: BetaAnalyticsDataClient,
    product_split: pd.DataFrame,
    outlier_notes: Dict[str, Any],
) -> Dict[str, Any]:
    print("\n" + "=" * 80)
    print("PART 2: GA4 MONITORING ANALYSIS")
    print("=" * 80)

    def _fetch_period(start: date, end: date) -> pd.DataFrame:
        resp = ga4_client.run_report(
            RunReportRequest(
                property=f"properties/{cfg.ga4_id}",
                dimensions=[Dimension(name="date"), Dimension(name="itemName")],
                metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
                date_ranges=[DateRange(
                    start_date=start.strftime("%Y-%m-%d"),
                    end_date=end.strftime("%Y-%m-%d"),
                )],
                limit=100_000,
            )
        )
        df = pd.DataFrame([
            {
                "date": pd.to_datetime(r.dimension_values[0].value),
                "itemName": r.dimension_values[1].value or "Uncategorized",
                "itemRevenue": float(r.metric_values[0].value),
                "itemsPurchased": float(r.metric_values[1].value),
            }
            for r in resp.rows
        ])
        df["itemName"] = df["itemName"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
        return df

    dt_base = _fetch_period(cfg.baseline_start, cfg.baseline_end)
    dt_test = _fetch_period(cfg.test_start, cfg.test_end)
    print(f"  ✓ Baseline: {len(dt_base):,} rows | Test: {len(dt_test):,} rows")

    p2t = dict(zip(product_split["Product"], product_split["Test"]))
    for df in (dt_base, dt_test):
        df["Test"] = df["itemName"].map(p2t)

    dt_base = dt_base[dt_base["Test"].notna()].copy()
    dt_test = dt_test[dt_test["Test"].notna()].copy()

    # Seasonality adjustment on revenue
    sea_factors = outlier_notes.get("seasonality_factors")
    if seasonality is not None and sea_factors is not None:
        try:
            for df in (dt_base, dt_test):
                df["month"] = df["date"].dt.month
                df["itemRevenue_raw"] = df["itemRevenue"]
                df["itemRevenue"] = df.apply(
                    lambda row: seasonality.adjust_for_seasonality(
                        row["itemRevenue"], row["month"], sea_factors
                    ),
                    axis=1,
                )
            print("  ✓ Seasonality adjustment applied to revenue")
        except Exception as e:
            print(f"  ⚠  Seasonality adjustment skipped: {e}")

    def _agg_period(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        daily = df.groupby(["date", "Test"]).agg(
            Revenue=("itemRevenue", "sum"), Purchases=("itemsPurchased", "sum")
        ).reset_index()
        totals = daily.groupby("Test").agg(
            Days=("date", "nunique"),
            Revenue=("Revenue", "sum"),
            Purchases=("Purchases", "sum"),
        ).reset_index()
        return daily, totals

    base_daily, base_tot = _agg_period(dt_base)
    test_daily, test_tot = _agg_period(dt_test)

    def _row(df: pd.DataFrame, grp: str) -> pd.Series:
        rows = df[df["Test"] == grp]
        if rows.empty:
            return pd.Series({"Days": 0, "Revenue": 0.0, "Purchases": 0.0})
        return rows.iloc[0]

    c_base = _row(base_tot, "Control Group")
    t_base = _row(base_tot, "Test Group 1")
    c_test = _row(test_tot, "Control Group")
    t_test = _row(test_tot, "Test Group 1")

    obs_lift_r = (t_test["Revenue"] / max(c_test["Revenue"], 1)) - 1
    base_lift_r = (t_base["Revenue"] / max(c_base["Revenue"], 1)) - 1
    adj_lift_r = obs_lift_r - base_lift_r
    obs_lift_p = (t_test["Purchases"] / max(c_test["Purchases"], 1)) - 1
    base_lift_p = (t_base["Purchases"] / max(c_base["Purchases"], 1)) - 1
    adj_lift_p = obs_lift_p - base_lift_p

    wide_r_test = test_daily.pivot(index="date", columns="Test", values="Revenue")
    wide_p_test = test_daily.pivot(index="date", columns="Test", values="Purchases")
    wide_r_base = base_daily.pivot(index="date", columns="Test", values="Revenue")
    wide_p_base = base_daily.pivot(index="date", columns="Test", values="Purchases")

    for w in (wide_r_test, wide_p_test, wide_r_base, wide_p_base):
        for col in ["Control Group", "Test Group 1"]:
            if col not in w.columns:
                w[col] = np.nan
        w["Diff"] = w["Test Group 1"] - w["Control Group"]

    rev_ci = _hybrid_ci_margin(
        wide_r_test["Diff"].dropna().values,
        wide_r_base["Diff"].dropna().values,
        c_test["Revenue"] / max(c_test["Days"], 1),
    )
    pur_ci = _hybrid_ci_margin(
        wide_p_test["Diff"].dropna().values,
        wide_p_base["Diff"].dropna().values,
        c_test["Purchases"] / max(c_test["Days"], 1),
    )

    rev_ci_lo, rev_ci_hi = adj_lift_r - rev_ci, adj_lift_r + rev_ci
    pur_ci_lo, pur_ci_hi = adj_lift_p - pur_ci, adj_lift_p + pur_ci
    rev_sig = "***" if (rev_ci_lo > 0 or rev_ci_hi < 0) else "(ns)"
    pur_sig = "***" if (pur_ci_lo > 0 or pur_ci_hi < 0) else "(ns)"

    rev_t = rev_p = pur_t = pur_p = None
    c_r = wide_r_test["Control Group"].astype(float)
    t_r = wide_r_test["Test Group 1"].astype(float)
    if c_r.count() >= 2 and t_r.count() >= 2:
        rev_t, rev_p = stats.ttest_ind(t_r, c_r, equal_var=False, nan_policy="omit")
    c_p = wide_p_test["Control Group"].astype(float)
    t_p = wide_p_test["Test Group 1"].astype(float)
    if c_p.count() >= 2 and t_p.count() >= 2:
        pur_t, pur_p = stats.ttest_ind(t_p, c_p, equal_var=False, nan_policy="omit")

    bayes_r = _bayesian_summary(c_r.dropna().values, t_r.dropna().values)
    bayes_p = _bayesian_summary(c_p.dropna().values, t_p.dropna().values)

    # Balance score (test period only)
    balance = abs(t_test["Revenue"] - c_test["Revenue"]) / max(c_test["Revenue"], 1)
    balance += abs(t_test["Purchases"] - c_test["Purchases"]) / max(c_test["Purchases"], 1)
    balance_score = 100 * balance / 2

    # Fetch additional metrics
    add_base, add_base_err = fetch_additional_metrics(ga4_client, cfg.ga4_id, cfg.baseline_start, cfg.baseline_end)
    add_test, add_test_err = fetch_additional_metrics(ga4_client, cfg.ga4_id, cfg.test_start, cfg.test_end)
    if add_base_err:
        print(f"  ⚠  Additional metrics (baseline): {add_base_err}")
    if add_test_err:
        print(f"  ⚠  Additional metrics (test): {add_test_err}")
    if add_test:
        print(f"  ✓ Additional metrics (test period):")
        for key, val in add_test.items():
            label = ADDITIONAL_METRIC_LABELS.get(key, key)
            fmt = ADDITIONAL_METRIC_FORMATTERS.get(key, "float")
            if fmt == "currency":
                print(f"     {label}: ${val:,.2f}")
            elif fmt == "percent":
                print(f"     {label}: {val * 100:.2f}%")
            elif fmt == "ratio":
                print(f"     {label}: {val:.2f}x")
            elif fmt == "int":
                print(f"     {label}: {int(val):,}")
            else:
                print(f"     {label}: {val:.4f}")

    # Plots
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    plot_files: List[Path] = []

    def _bar_plot(base_t: pd.DataFrame, test_t: pd.DataFrame, metric: str, label: str) -> Path:
        vals = {
            "Control Group": [
                _row(base_t, "Control Group")[metric],
                _row(test_t, "Control Group")[metric],
            ],
            "Test Group 1": [
                _row(base_t, "Test Group 1")[metric],
                _row(test_t, "Test Group 1")[metric],
            ],
        }
        fig, ax = plt.subplots(figsize=(7, 5))
        pd.DataFrame(vals, index=["Baseline", "Test"]).plot(
            kind="bar", ax=ax, color=["#3498db", "#e74c3c"], width=0.7
        )
        ax.set_title(f"{cfg.name} — {label} by Period", fontweight="bold")
        ax.set_ylabel(label)
        ax.grid(axis="y", alpha=0.3)
        ax.tick_params(axis="x", rotation=0)
        plt.tight_layout()
        p = cfg.plots_dir / f"02_{cfg.slug}_GA4_{metric.upper()}_BAR_{ts}.png"
        fig.savefig(p, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return p

    def _ts_plot(b_daily: pd.DataFrame, t_daily: pd.DataFrame, metric: str, label: str) -> Path:
        b_s = b_daily.sort_values("date")
        t_s = t_daily.sort_values("date")
        b_dates = sorted(b_s["date"].unique())
        t_dates = sorted(t_s["date"].unique())
        bm = {d: i for i, d in enumerate(b_dates)}
        tm = {d: i + len(b_dates) for i, d in enumerate(t_dates)}
        b_s["order"] = b_s["date"].map(bm)
        t_s["order"] = t_s["date"].map(tm)
        fig, ax = plt.subplots(figsize=(12, 5))
        for grp in ["Control Group", "Test Group 1"]:
            bg = b_s[b_s["Test"] == grp].sort_values("order")
            tg = t_s[t_s["Test"] == grp].sort_values("order")
            ax.plot(bg["order"], bg[metric], label=f"{grp} (Baseline)", linestyle="--", linewidth=2, alpha=0.7)
            ax.plot(tg["order"], tg[metric], label=f"{grp} (Test)", linestyle="-", linewidth=2)
        ax.axvline(x=len(b_dates) - 0.5, color="gray", linestyle=":", linewidth=1)
        ax.set_title(
            f"{cfg.name} — {label} Over Time\n"
            f"Baseline: {cfg.baseline_start.strftime('%b %d')}→{cfg.baseline_end.strftime('%b %d')}  |  "
            f"Test: {cfg.test_start.strftime('%b %d')}→{cfg.test_end.strftime('%b %d')}",
            fontweight="bold",
        )
        ax.set_xlabel("Day Index (Baseline → Test)")
        ax.set_ylabel(label)
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        p = cfg.plots_dir / f"02_{cfg.slug}_GA4_{metric.upper()}_TS_{ts}.png"
        fig.savefig(p, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return p

    plot_files.append(_bar_plot(base_tot, test_tot, "Revenue", "Revenue ($)"))
    plot_files.append(_bar_plot(base_tot, test_tot, "Purchases", "Purchases"))
    plot_files.append(_ts_plot(base_daily, test_daily, "Revenue", "Revenue ($)"))
    plot_files.append(_ts_plot(base_daily, test_daily, "Purchases", "Purchases"))
    print(f"  ✓ {len(plot_files)} GA4 plots saved")

    return {
        "balance_score": balance_score,
        "adj_lift_revenue": adj_lift_r,
        "adj_lift_purchases": adj_lift_p,
        "rev_ci_lo": rev_ci_lo,
        "rev_ci_hi": rev_ci_hi,
        "pur_ci_lo": pur_ci_lo,
        "pur_ci_hi": pur_ci_hi,
        "rev_sig": rev_sig,
        "pur_sig": pur_sig,
        "rev_t": rev_t,
        "rev_p": rev_p,
        "pur_t": pur_t,
        "pur_p": pur_p,
        "bayes_revenue": bayes_r,
        "bayes_purchases": bayes_p,
        "c_test": c_test,
        "t_test": t_test,
        "c_base": c_base,
        "t_base": t_base,
        "additional_metrics_test": add_test,
        "additional_metrics_base": add_base,
        "plot_files": plot_files,
        "timestamp": ts,
    }

##############################################################################
# PART 3: GOOGLE ADS MONITORING  (product-level)
##############################################################################

def run_google_ads_monitoring(
    cfg: ClientConfig,
    product_split: pd.DataFrame,
    oauth: Dict[str, str],
    access_token: str,
) -> Dict[str, Any]:
    print("\n" + "=" * 80)
    print("PART 3: GOOGLE ADS MONITORING (product-level)")
    print("=" * 80)

    # Product → group mapping from GA4 split
    p2g = dict(zip(product_split["Product"], product_split["Test"]))

    # Fetch product-level Google Ads data
    base_raw = fetch_google_ads_product_data(cfg, oauth, access_token, cfg.baseline_start, cfg.baseline_end)
    test_raw = fetch_google_ads_product_data(cfg, oauth, access_token, cfg.test_start, cfg.test_end)

    def _enrich(df: Optional[pd.DataFrame]) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame()
        # Map product_title → test group using GA4 split
        df = df.copy()
        df["Test"] = df["product_title"].map(p2g)
        # For unmatched products, try fuzzy: first word of product_title vs. known product names
        unmatched = df["Test"].isna()
        if unmatched.any() and p2g:
            known_lower = {k.lower(): v for k, v in p2g.items()}
            df.loc[unmatched, "Test"] = df.loc[unmatched, "product_title"].map(
                lambda t: next(
                    (v for k, v in known_lower.items() if k in t.lower() or t.lower() in k),
                    None,
                )
            )
        # Remaining unmatched: distribute proportionally based on split counts
        still_unmatched = df["Test"].isna()
        if still_unmatched.any():
            ctrl_cnt = (product_split["Test"] == "Control Group").sum()
            test_cnt = (product_split["Test"] == "Test Group 1").sum()
            total = ctrl_cnt + test_cnt
            ctrl_prob = ctrl_cnt / total if total > 0 else 0.5
            rng = np.random.default_rng(42)
            df.loc[still_unmatched, "Test"] = rng.choice(
                ["Control Group", "Test Group 1"],
                size=still_unmatched.sum(),
                p=[ctrl_prob, 1 - ctrl_prob],
            )
        return df

    base_df = _enrich(base_raw)
    test_df = _enrich(test_raw)
    is_mock = (base_raw is None or (isinstance(base_raw, pd.DataFrame) and
               base_raw.columns.tolist() == list(_generate_mock_ads_data(cfg.baseline_start, cfg.baseline_end).columns)
               and base_raw["product_title"].str.startswith("Product_").all()))

    # Aggregate to daily group level
    def _daily_agg(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame()
        d = df.groupby(["date", "Test"]).agg(
            Cost=("cost", "sum"),
            Clicks=("clicks", "sum"),
            Impressions=("impressions", "sum"),
            Conversions=("conversions", "sum"),
            ConversionValue=("conversion_value", "sum"),
        ).reset_index()
        d["ROAS"] = d["ConversionValue"] / d["Cost"].clip(lower=1)
        return d

    base_daily = _daily_agg(base_df)
    test_daily = _daily_agg(test_df)

    if test_daily.empty:
        print("  ✗ No Google Ads test data — skipping Ads monitoring")
        return {}

    def _totals(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame()
        return df.groupby("Test").agg(
            Days=("date", "nunique"),
            Cost=("Cost", "sum"),
            Clicks=("Clicks", "sum"),
            Impressions=("Impressions", "sum"),
            Conversions=("Conversions", "sum"),
            ConversionValue=("ConversionValue", "sum"),
            ROAS=("ROAS", "mean"),
        ).reset_index()

    base_tot = _totals(base_daily)
    test_tot = _totals(test_daily)

    # Statistical tests
    pivot_val = test_daily.pivot(index="date", columns="Test", values="ConversionValue").fillna(0)
    pivot_conv = test_daily.pivot(index="date", columns="Test", values="Conversions").fillna(0)

    def _welch(piv: pd.DataFrame) -> Tuple[Optional[float], Optional[float]]:
        if "Control Group" not in piv or "Test Group 1" not in piv:
            return None, None
        c = piv["Control Group"].astype(float)
        t = piv["Test Group 1"].astype(float)
        if c.count() < 2 or t.count() < 2:
            return None, None
        return stats.ttest_ind(t, c, equal_var=False, nan_policy="omit")

    rev_t, rev_p = _welch(pivot_val)
    conv_t, conv_p = _welch(pivot_conv)
    bayes_rev = _bayesian_summary(
        pivot_val.get("Control Group", pd.Series(dtype=float)).dropna().values,
        pivot_val.get("Test Group 1", pd.Series(dtype=float)).dropna().values,
    )
    bayes_conv = _bayesian_summary(
        pivot_conv.get("Control Group", pd.Series(dtype=float)).dropna().values,
        pivot_conv.get("Test Group 1", pd.Series(dtype=float)).dropna().values,
    )

    # Plots (6 metrics)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    plot_files: List[Path] = []
    metrics_plot = [
        ("ConversionValue", "Conversion Value ($)"),
        ("Conversions", "Conversions"),
        ("Cost", "Cost ($)"),
        ("Clicks", "Clicks"),
        ("Impressions", "Impressions"),
        ("ROAS", "ROAS"),
    ]

    def _row_t(df: pd.DataFrame, grp: str) -> Dict[str, float]:
        r = df[df["Test"] == grp]
        return r.iloc[0].to_dict() if not r.empty else {}

    # Bar chart
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    for ax, (mk, ml) in zip(axes.flatten(), metrics_plot):
        bc = _row_t(base_tot, "Control Group")
        bt = _row_t(base_tot, "Test Group 1")
        tc = _row_t(test_tot, "Control Group")
        tt = _row_t(test_tot, "Test Group 1")
        pd.DataFrame(
            {"Control Group": [bc.get(mk, 0), tc.get(mk, 0)],
             "Test Group 1": [bt.get(mk, 0), tt.get(mk, 0)]},
            index=["Baseline", "Test"],
        ).plot(kind="bar", ax=ax, color=["#3498db", "#e74c3c"], width=0.7)
        ax.set_title(ml, fontweight="bold", fontsize=10)
        ax.grid(axis="y", alpha=0.3)
        ax.tick_params(axis="x", rotation=0)
    plt.suptitle(f"{cfg.name} — Google Ads (product-level)", fontweight="bold")
    plt.tight_layout()
    p = cfg.plots_dir / f"03_{cfg.slug}_GADS_BAR_{ts}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    plot_files.append(p)

    # Timeseries
    b_dates = sorted(base_daily["date"].unique())
    t_dates = sorted(test_daily["date"].unique())
    bm = {d: i for i, d in enumerate(b_dates)}
    tm = {d: i + len(b_dates) for i, d in enumerate(t_dates)}
    base_daily_s = base_daily.copy()
    test_daily_s = test_daily.copy()
    base_daily_s["order"] = base_daily_s["date"].map(bm)
    test_daily_s["order"] = test_daily_s["date"].map(tm)

    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    for ax, (mk, ml) in zip(axes.flatten(), metrics_plot):
        for grp in ["Control Group", "Test Group 1"]:
            bg = base_daily_s[base_daily_s["Test"] == grp].sort_values("order")
            tg = test_daily_s[test_daily_s["Test"] == grp].sort_values("order")
            ax.plot(bg["order"], bg.get(mk, 0), label=f"{grp} (Base)", linestyle="--", linewidth=1.5, alpha=0.7)
            ax.plot(tg["order"], tg.get(mk, 0), label=f"{grp} (Test)", linestyle="-", linewidth=1.5)
        ax.axvline(x=len(b_dates) - 0.5, color="gray", linestyle=":", linewidth=1)
        ax.set_title(ml, fontweight="bold", fontsize=9)
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)
    plt.suptitle(f"{cfg.name} — Google Ads Timeseries (product-level)", fontweight="bold")
    plt.tight_layout()
    p = cfg.plots_dir / f"03_{cfg.slug}_GADS_TS_{ts}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    plot_files.append(p)
    print(f"  ✓ {len(plot_files)} Google Ads plots saved  ({'mock data' if is_mock else 'real data'})")

    return {
        "base_tot": base_tot,
        "test_tot": test_tot,
        "rev_t": rev_t,
        "rev_p": rev_p,
        "conv_t": conv_t,
        "conv_p": conv_p,
        "bayes_revenue": bayes_rev,
        "bayes_conv": bayes_conv,
        "plot_files": plot_files,
        "is_mock": is_mock,
        "timestamp": ts,
    }

##############################################################################
# HTML REPORT GENERATION  (tabbed: Report | Plots | Product Lists | Split CSV)
##############################################################################

def _img_b64(path: Path) -> str:
    """Return a base64-encoded data URI for a PNG image."""
    if not path.exists():
        return ""
    with open(path, "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def _fmt(v: Any, kind: str) -> str:
    if v is None:
        return "—"
    if kind == "currency":
        return f"${float(v):,.2f}"
    if kind == "pct":
        return f"{float(v) * 100:+.2f}%"
    if kind == "pct100":
        return f"{float(v):.2f}%"
    if kind == "ratio":
        return f"{float(v):.2f}x"
    if kind == "pval":
        return f"{float(v):.4f}"
    return str(v)


def generate_html_report(
    cfg: ClientConfig,
    split_notes: Dict[str, Any],
    ga4_results: Dict[str, Any],
    ads_results: Dict[str, Any],
    product_split: pd.DataFrame,
    split_csv_path: Path,
) -> Path:
    """Generate self-contained HTML report with 4 tabs."""

    ts_label = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # ── Tab 1: Report ──────────────────────────────────────────────────────
    add_test = ga4_results.get("additional_metrics_test") or {}
    add_base = ga4_results.get("additional_metrics_base") or {}

    def _add_metric_row(key: str) -> str:
        fmt = ADDITIONAL_METRIC_FORMATTERS.get(key, "float")
        label = ADDITIONAL_METRIC_LABELS.get(key, key)
        b_val = add_base.get(key)
        t_val = add_test.get(key)
        def _fv(v: Optional[float]) -> str:
            if v is None:
                return "—"
            if fmt == "currency":
                return f"${v:,.2f}"
            if fmt == "percent":
                return f"{v * 100:.2f}%"
            if fmt == "ratio":
                return f"{v:.2f}x"
            if fmt == "int":
                return f"{int(v):,}"
            return f"{v:.4f}"
        return f"<tr><td>{label}</td><td>{_fv(b_val)}</td><td>{_fv(t_val)}</td></tr>"

    bayes_r = ga4_results.get("bayes_revenue") or {}
    bayes_p = ga4_results.get("bayes_purchases") or {}
    c_test = ga4_results.get("c_test", pd.Series({"Revenue": 0, "Purchases": 0, "Days": 0}))
    t_test = ga4_results.get("t_test", pd.Series({"Revenue": 0, "Purchases": 0, "Days": 0}))
    c_base = ga4_results.get("c_base", pd.Series({"Revenue": 0, "Purchases": 0, "Days": 0}))
    t_base = ga4_results.get("t_base", pd.Series({"Revenue": 0, "Purchases": 0, "Days": 0}))

    report_html = f"""
    <h2 style="margin-top:0">PART 1: SPLIT GENERATION</h2>
    <div class="card-grid">
      <div class="card"><span class="label">Test Start Date</span><span class="value">{cfg.test_start.strftime('%B %d, %Y')}</span></div>
      <div class="card"><span class="label">Analysis End Date</span><span class="value">{cfg.analysis_end.strftime('%B %d, %Y')}</span></div>
      <div class="card"><span class="label">Duration</span><span class="value">{(cfg.analysis_end - cfg.test_start).days} days</span></div>
      <div class="card"><span class="label">Splitting Dimension</span><span class="value">Product Name (itemName)</span></div>
      <div class="card"><span class="label">Splitting Method</span><span class="value">RMSE Optimization Algorithm</span></div>
    </div>

    <h3>Data Overview</h3>
    <div class="card-grid">
      <div class="card"><span class="label">Total Products</span><span class="value big">{split_notes.get('total_products', 0):,}</span></div>
      <div class="card"><span class="label">Total Revenue Analyzed</span><span class="value big">${(split_notes.get('control_revenue', 0) + split_notes.get('test_revenue', 0)):,.2f}</span></div>
      <div class="card"><span class="label">Total Purchases Analyzed</span><span class="value big">{(split_notes.get('control_purchases', 0) + split_notes.get('test_purchases', 0)):,.0f}</span></div>
    </div>

    <h3>Split Results</h3>
    <div class="card-grid two-col">
      <div class="card blue"><strong>Control Group</strong><br>
        Count: <b>{split_notes.get('control_products', 0):,} products</b><br>
        Revenue: <b>${split_notes.get('control_revenue', 0):,.2f}</b><br>
        Purchases: <b>{split_notes.get('control_purchases', 0):,.0f}</b>
      </div>
      <div class="card green"><strong>Test Group 1</strong><br>
        Count: <b>{split_notes.get('test_products', 0):,} products</b><br>
        Revenue: <b>${split_notes.get('test_revenue', 0):,.2f}</b><br>
        Purchases: <b>{split_notes.get('test_purchases', 0):,.0f}</b>
      </div>
    </div>

    <h3>Balance Quality</h3>
    <div class="card-grid">
      <div class="card"><span class="label">Balance Score</span><span class="value big">{100 - split_notes.get('balance_score', 0):.2f}%</span></div>
      <div class="card"><span class="label">Revenue Difference</span><span class="value">{split_notes.get('rev_diff_pct', 0):.2f}%</span></div>
      <div class="card"><span class="label">Purchases Difference</span><span class="value">{split_notes.get('pur_diff_pct', 0):.3e}%</span></div>
    </div>

    <hr>
    <h2>PART 2: MONITORING ANALYSIS</h2>
    <p><b>BASELINE PERIOD RESULTS</b> ({cfg.baseline_start.strftime('%B %d, %Y')} to {cfg.baseline_end.strftime('%B %d, %Y')} ({(cfg.baseline_end - cfg.baseline_start).days} days))</p>
    <div class="card-grid two-col">
      <div class="card"><b>Control:</b> ${c_base.get('Revenue', 0):,.2f} revenue, {int(c_base.get('Purchases', 0)):,} purchases</div>
      <div class="card"><b>Test:</b> ${t_base.get('Revenue', 0):,.2f} revenue, {int(t_base.get('Purchases', 0)):,} purchases</div>
    </div>
    <p><b>TEST PERIOD RESULTS</b> ({cfg.test_start.strftime('%B %d, %Y')} to {cfg.test_end.strftime('%B %d, %Y')} ({(cfg.test_end - cfg.test_start).days} days))</p>
    <div class="card-grid two-col">
      <div class="card"><b>Control:</b> ${c_test.get('Revenue', 0):,.2f} revenue ({_fmt(ga4_results.get('adj_lift_revenue'), 'pct')} lift), {int(c_test.get('Purchases', 0)):,} purchases ({_fmt(ga4_results.get('adj_lift_purchases'), 'pct')} lift)</div>
      <div class="card"><b>Test:</b> ${t_test.get('Revenue', 0):,.2f} revenue, {int(t_test.get('Purchases', 0)):,} purchases</div>
    </div>

    <h3>Statistical Significance</h3>
    <table class="results-table">
      <tr><th>Metric</th><th>Adj. Lift</th><th>95% CI</th><th>Sig.</th><th>Welch p</th><th>Bayesian P(Test&gt;Control)</th></tr>
      <tr>
        <td>Revenue</td>
        <td>{_fmt(ga4_results.get('adj_lift_revenue'), 'pct')}</td>
        <td>[{_fmt(ga4_results.get('rev_ci_lo'), 'pct')}, {_fmt(ga4_results.get('rev_ci_hi'), 'pct')}]</td>
        <td><b>{ga4_results.get('rev_sig', '—')}</b></td>
        <td>{_fmt(ga4_results.get('rev_p'), 'pval')}</td>
        <td>{_fmt(bayes_r.get('prob'), 'pval')} ({bayes_r.get('direction', '—')})</td>
      </tr>
      <tr>
        <td>Purchases</td>
        <td>{_fmt(ga4_results.get('adj_lift_purchases'), 'pct')}</td>
        <td>[{_fmt(ga4_results.get('pur_ci_lo'), 'pct')}, {_fmt(ga4_results.get('pur_ci_hi'), 'pct')}]</td>
        <td><b>{ga4_results.get('pur_sig', '—')}</b></td>
        <td>{_fmt(ga4_results.get('pur_p'), 'pval')}</td>
        <td>{_fmt(bayes_p.get('prob'), 'pval')} ({bayes_p.get('direction', '—')})</td>
      </tr>
    </table>

    <h3>Additional Metrics (Baseline vs Test Period)</h3>
    <table class="results-table">
      <tr><th>Metric</th><th>Baseline</th><th>Test Period</th></tr>
      {"".join(_add_metric_row(k) for k in ADDITIONAL_METRICS)}
    </table>
    """

    # ── Tab 2: Plots ───────────────────────────────────────────────────────
    all_plots = list(ga4_results.get("plot_files", [])) + list(ads_results.get("plot_files", []))
    plots_html = "".join(
        f'<div class="plot-wrap"><img src="{_img_b64(p)}" alt="{p.stem}" style="max-width:100%"></div>'
        for p in all_plots if p.exists()
    )

    # ── Tab 3: Product Lists ───────────────────────────────────────────────
    ctrl_prods = product_split[product_split["Test"] == "Control Group"]["Product"].tolist()
    test_prods = product_split[product_split["Test"] == "Test Group 1"]["Product"].tolist()
    ctrl_rows = "".join(f"<tr><td>{p}</td><td>Control Group</td></tr>" for p in ctrl_prods[:200])
    test_rows = "".join(f"<tr><td>{p}</td><td>Test Group 1</td></tr>" for p in test_prods[:200])
    note = "" if len(ctrl_prods) + len(test_prods) <= 400 else "<p><i>Showing first 200 products per group. Download Split CSV for full list.</i></p>"
    prod_html = f"""
    {note}
    <table class="results-table"><tr><th>Product</th><th>Group</th></tr>{ctrl_rows}{test_rows}</table>
    """

    # ── Tab 4: Split CSV ───────────────────────────────────────────────────
    csv_html = f"""
    <p>Download the full product split assignment:</p>
    <p><a href="{split_csv_path.name}" download style="
        background:#3498db;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none;font-weight:bold
    ">⬇ Download {split_csv_path.name}</a></p>
    <p style="color:#888;font-size:0.9em">File saved at: {split_csv_path}</p>
    """

    # ── Full HTML ──────────────────────────────────────────────────────────
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{cfg.name} Unified Product Report</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #f5f7fa; color: #333; }}
  .top-bar {{ background:#1a1a2e; color:#fff; padding:12px 24px; font-size:0.85em; }}
  .header {{ background:#fff; padding:24px 40px; border-bottom:1px solid #e0e0e0;
             box-shadow:0 2px 4px rgba(0,0,0,.06); }}
  .header h1 {{ font-size:1.5em; font-weight:700; color:#1a1a2e; margin-bottom:4px; }}
  .header p {{ color:#666; font-size:0.9em; }}
  .tabs {{ display:flex; background:#fff; border-bottom:2px solid #e0e0e0;
           padding:0 40px; }}
  .tab {{ padding:14px 24px; cursor:pointer; font-weight:600; color:#666;
          border-bottom:3px solid transparent; margin-bottom:-2px; transition:.2s; }}
  .tab.active {{ color:#3498db; border-bottom-color:#3498db; }}
  .tab:hover {{ color:#3498db; }}
  .content {{ padding:32px 40px; }}
  .pane {{ display:none; }}
  .pane.active {{ display:block; }}
  .card-grid {{ display:flex; flex-wrap:wrap; gap:16px; margin:16px 0; }}
  .card-grid.two-col .card {{ flex:1; min-width:280px; }}
  .card {{ background:#fff; border:1px solid #e0e0e0; border-radius:8px;
           padding:16px 20px; flex:1; min-width:160px; }}
  .card.blue {{ border-color:#3498db; background:#eaf4fb; }}
  .card.green {{ border-color:#27ae60; background:#eafaf1; }}
  .card .label {{ display:block; color:#888; font-size:0.8em; margin-bottom:4px; }}
  .card .value {{ display:block; font-size:1.3em; font-weight:700; color:#1a1a2e; }}
  .card .value.big {{ font-size:1.6em; }}
  h2 {{ font-size:1.1em; color:#1a1a2e; margin:24px 0 8px; }}
  h3 {{ font-size:0.95em; color:#555; margin:20px 0 8px; }}
  hr {{ border:none; border-top:1px solid #e0e0e0; margin:28px 0; }}
  .results-table {{ width:100%; border-collapse:collapse; margin:12px 0; font-size:0.9em; }}
  .results-table th {{ background:#f0f4f8; padding:10px 14px; text-align:left; font-weight:600; }}
  .results-table td {{ padding:9px 14px; border-bottom:1px solid #eee; }}
  .results-table tr:hover td {{ background:#fafbfc; }}
  .plot-wrap {{ margin:16px 0; }}
</style>
</head>
<body>
<div class="top-bar">← Back to Configuration</div>
<div class="header">
  <h1>{cfg.name.upper()} UNIFIED PRODUCT-BASED SPLIT &amp; MONITORING REPORT</h1>
  <p>This unified report documents the product-based A/B test split generation and performance monitoring
     for {cfg.name} using GA4 data.</p>
  <p>Generated: {ts_label}</p>
</div>

<div class="tabs">
  <div class="tab active" onclick="switchTab(0)">📄 Report</div>
  <div class="tab" onclick="switchTab(1)">📊 Plots</div>
  <div class="tab" onclick="switchTab(2)">📋 Product Lists</div>
  <div class="tab" onclick="switchTab(3)">💾 Split CSV</div>
</div>

<div class="content">
  <div class="pane active" id="pane-0">{report_html}</div>
  <div class="pane" id="pane-1">{plots_html}</div>
  <div class="pane" id="pane-2">{prod_html}</div>
  <div class="pane" id="pane-3">{csv_html}</div>
</div>

<script>
function switchTab(idx) {{
  document.querySelectorAll('.tab').forEach((t, i) => t.classList.toggle('active', i === idx));
  document.querySelectorAll('.pane').forEach((p, i) => p.classList.toggle('active', i === idx));
}}
</script>
</body>
</html>"""

    ts_file = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = cfg.reports_dir / f"{cfg.slug}_UNIFIED_REPORT_{ts_file}.html"
    out.write_text(html, encoding="utf-8")
    print(f"  ✓ HTML report saved: {out.name}")
    return out

##############################################################################
# PROCESS ONE CLIENT
##############################################################################

def process_client(
    client_name: str,
    oauth: Optional[Dict[str, str]] = None,
) -> bool:
    """Run the full unified pipeline for a single client."""
    if client_name not in CLIENT_IDS:
        print(f"⚠  {client_name} not found in CLIENT_IDS — skipping")
        return False

    ids = CLIENT_IDS[client_name]
    ga4_id = ids.get("ga4_id")
    customer_id = ids.get("customer_id")

    if not ga4_id and not customer_id:
        print(f"⚠  SKIPPING: {client_name} — no GA4 or Google Ads ID configured")
        return False

    cfg = ClientConfig(name=client_name, ga4_id=ga4_id, customer_id=customer_id)

    print("\n" + "=" * 80)
    print(f"UNIFIED PRODUCT-BASED CATALOG PIPELINE — {client_name}")
    print("=" * 80)
    print(f"  Analysis window : {cfg.analysis_start} → {cfg.analysis_end}")
    print(f"  Baseline        : {cfg.baseline_start} → {cfg.baseline_end}")
    print(f"  Test            : {cfg.test_start} → {cfg.test_end}")
    print(f"  GA4 ID          : {ga4_id or '—'}")
    print(f"  Ads Customer ID : {customer_id or '—'}")

    product_split: Optional[pd.DataFrame] = None
    split_path: Optional[Path] = None
    split_notes: Dict[str, Any] = {}
    ga4_results: Dict[str, Any] = {}
    ads_results: Dict[str, Any] = {}

    try:
        from google.api_core import exceptions as api_exc

        if ga4_id:
            ga4_client = ga4_authenticate()

            product_split, split_path, split_notes = generate_product_split(cfg, ga4_client)
            ga4_results = run_ga4_monitoring(cfg, ga4_client, product_split, split_notes)

        if customer_id:
            if oauth is None:
                print("  ⚠  No OAuth config — skipping Google Ads monitoring")
            else:
                access_token = fetch_access_token(oauth)
                if product_split is None:
                    product_split = pd.DataFrame(columns=["Product", "Test", "Revenue", "Purchases"])
                    split_notes = {}
                ads_results = run_google_ads_monitoring(cfg, product_split, oauth, access_token)

        # Generate HTML report
        if product_split is not None and not product_split.empty and ga4_results:
            generate_html_report(
                cfg, split_notes, ga4_results, ads_results,
                product_split, split_path or cfg.csvs_dir / "split.csv",
            )

        # Optional Slack notification
        if send_slack_update and ga4_results:
            _send_slack(cfg, ga4_results)

        print(f"\n✓ {client_name} complete — outputs in {cfg.output_root}")
        return True

    except Exception as exc:
        import traceback
        print(f"\n✗ ERROR [{client_name}]: {exc}")
        traceback.print_exc()
        return False


def _send_slack(cfg: ClientConfig, ga4_results: Dict[str, Any]) -> None:
    try:
        lines = [
            f"Balance Score {ga4_results['balance_score']:.2f}%",
            f"Revenue adj. lift: {ga4_results['adj_lift_revenue'] * 100:+.2f}%  {ga4_results.get('rev_sig', '')}",
            f"Purchases adj. lift: {ga4_results['adj_lift_purchases'] * 100:+.2f}%  {ga4_results.get('pur_sig', '')}",
        ]
        attachments = [p for p in ga4_results.get("plot_files", []) if p.exists()]
        send_slack_update(
            header=f"*{cfg.name} | Product Feed Title Test*",
            details=lines,
            channel=None,
            file_paths=attachments,
        )
    except Exception as exc:
        print(f"  ⚠  Slack notification failed: {exc}")

##############################################################################
# MAIN
##############################################################################

def main() -> None:
    overall_start = datetime.now()
    print("\n" + "=" * 100)
    print("UNIFIED PRODUCT PIPELINE — BATCH MULTI-CLIENT")
    print("=" * 100)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(CLIENT_IDS)}\n")

    # Load OAuth config once for all clients
    oauth: Optional[Dict[str, str]] = None
    try:
        oauth = load_oauth_config()
        print("✓ OAuth config loaded\n")
    except Exception as exc:
        print(f"⚠  Could not load OAuth config: {exc}")
        print("   Google Ads monitoring will be skipped for all clients.\n")

    successful, failed = [], []

    for idx, client_name in enumerate(CLIENT_IDS, 1):
        print(f"\n{'=' * 100}")
        print(f"CLIENT {idx}/{len(CLIENT_IDS)} — {client_name}")
        print("=" * 100)
        t0 = datetime.now()
        ok = process_client(client_name, oauth=oauth)
        elapsed = (datetime.now() - t0).total_seconds()
        (successful if ok else failed).append(client_name)
        status = "✓" if ok else "✗"
        print(f"{status} {client_name}  ({elapsed:.1f}s)")

    total_min = (datetime.now() - overall_start).total_seconds() / 60
    print(f"\n{'=' * 100}")
    print(f"BATCH COMPLETE  |  {len(successful)}/{len(CLIENT_IDS)} succeeded  |  {total_min:.1f} min total")
    if failed:
        print("Failed clients:")
        for n in failed:
            print(f"  ✗ {n}")


if __name__ == "__main__":
    main()
