##############################################################################
# BATCH PROCESSING - ALL 28 GA4 CLIENTS
# Unified Product-Based Catalog Split & Monitoring
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import sys
from pathlib import Path
import shutil
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
    FilterExpression,
    Filter
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import json
import re as _re
import requests
import yaml

# Additional metrics configuration for Google Shopping Feed Title Test
ADDITIONAL_METRICS = [
    "advertiserAdImpressions",
    "advertiserAdClicks",
    "advertiserAdCost",
    "sessionKeyEventRate:purchase",
    "purchaseRevenue",
    "returnOnAdSpend"
]

ADDITIONAL_METRIC_LABELS = {
    "advertiserAdImpressions": "Ad Impressions",
    "advertiserAdClicks": "Ad Clicks",
    "advertiserAdCost": "Ad Cost",
    "sessionKeyEventRate:purchase": "Session Conversion Rate (Purchase)",
    "purchaseRevenue": "Purchase Revenue",
    "returnOnAdSpend": "Return on Ad Spend",
    "itemsPurchased": "Items Purchased",
    "itemRevenue": "Item Revenue"
}

ADDITIONAL_METRIC_FORMATTERS = {
    "advertiserAdImpressions": "int",
    "advertiserAdClicks": "int",
    "advertiserAdCost": "currency",
    "sessionKeyEventRate:purchase": "percent",
    "purchaseRevenue": "currency",
    "returnOnAdSpend": "ratio",
    "itemsPurchased": "int",
    "itemRevenue": "currency"
}

# Automatic outlier filtering configuration
AUTO_FILTER_OUTLIERS = False
AUTO_OUTLIER_SETTINGS = {
    "revenue_share_threshold": 0.10,
    "purchase_share_threshold": 0.12,
    "max_products": 10,
    "enable_keyword_rules": True
}

SUSPICIOUS_KEYWORDS = [
    "request payment",
    "customization",
    "customizations",
    "custom order",
    "custom fee",
    "test order",
    "internal",
    "placeholder",
    "sample",
    "not set"
]

# Import seasonality utilities
try:
    import seasonality_utils as seasonality
except ImportError:
    print("⚠️  seasonality_utils not found. Skipping advanced analysis.")
    seasonality = None

try:
    from slack_utils import send_slack_update
except ImportError:
    send_slack_update = None

RNG = np.random.default_rng(42)

##############################################################################
# CLIENT LIST - 28 GA4 CLIENTS
##############################################################################

CLIENTS = [
    {"name": "HockeyMonkey", "ga4": "338496321"},
    {"name": "GoalieMonkey", "ga4": "314709220"},
    {"name": "BaseballMonkey", "ga4": "314681190"},
    {"name": "LacrosseMonkey", "ga4": "314664061"},
    {"name": "HockeyMonkey CA", "ga4": "314721579"},
    {"name": "Dungarees", "ga4": "321286219"},
    {"name": "TackleDirect", "ga4": "306388981"},
    {"name": "Outdoor Research", "ga4": "359642707"},
    {"name": "RoyalSwimmingPools.com", "ga4": "333681847"},
    {"name": "Skid Steer Solutions", "ga4": "347386050"},
    {"name": "MojoMotoSport", "ga4": "385380170"},
    {"name": "Grovemade", "ga4": "316843262"},
    {"name": "People's Choice Beef Jerky", "ga4": "320579204"},
    {"name": "Weaver Leather Supply", "ga4": "316832699"},
    {"name": "123Inkjets.com", "ga4": "375678135"},
    {"name": "QuickShipToner.com", "ga4": "376174326"},
    {"name": "orchardvalleysupply.com", "ga4": "312463414"},
    {"name": "Chantelle US", "ga4": "330975747"},
    {"name": "Adventure Wagon", "ga4": "336199735"},
    {"name": "ScaffoldMart", "ga4": "378355568"},
    {"name": "Daniel House Club", "ga4": "341449667"},
    {"name": "Revo", "ga4": "325627509"},
    {"name": "Taylor Toolworks", "ga4": "343877510"},
    {"name": "Kangol", "ga4": "330702011"},
    {"name": "Simply Seattle", "ga4": "314888812"},
    {"name": "Weaver Livestock", "ga4": "316836036"},
    {"name": "Weaver Equine", "ga4": "316893385"},
    {"name": "Microscope.com", "ga4": "332946043"}
]

##############################################################################
# CLIENT-SPECIFIC DATA FILTERS
# Products to exclude from split generation for each client
##############################################################################

CLIENT_EXCLUSIONS = {
    "Grovemade": ["Request Payment One Dollar"],
    "Weaver Equine": ["Customizations"]
}

##############################################################################
# GOOGLE ADS CUSTOMER IDS  (mirrors UNIFIED_PRODUCT_PIPELINE.py)
# None = GA4-only client (no Google Ads account)
##############################################################################

CLIENT_ADS_IDS = {
    "HockeyMonkey":                 "8349021709",
    "GoalieMonkey":                 "6278923025",
    "BaseballMonkey":               "8050129282",
    "LacrosseMonkey":               "8730313021",
    "HockeyMonkey CA":              "7378211911",
    "Dungarees":                    "7768735979",
    "TackleDirect":                 "2535347594",
    "Outdoor Research":             "3071397038",
    "RoyalSwimmingPools.com":       "9744442392",
    "Skid Steer Solutions":         "5299282160",
    "MojoMotoSport":                "4627964051",
    "Grovemade":                    "7628371067",
    "People's Choice Beef Jerky":   "9100328406",
    "Weaver Leather Supply":        "4247630085",
    "123Inkjets.com":               "2601934797",
    "QuickShipToner.com":           "8793810935",
    "orchardvalleysupply.com":      "4656339546",
    "Chantelle US":                 "7815676732",
    "Adventure Wagon":              "8049072258",
    "ScaffoldMart":                 "3672071092",
    "Daniel House Club":            "8879181709",
    "Revo":                         "4680780528",
    "Taylor Toolworks":             "1908446271",
    "Kangol":                       None,
    "Simply Seattle":               "2230355745",
    "Weaver Livestock":             "4247630085",
    "Weaver Equine":                "4247630085",
    "Microscope.com":               "1317845210",
}

# GMC Merchant IDs (for 3-source EDA; same as COS analyzer). None = skip GMC.
MERCHANT_IDS = {
    "HockeyMonkey": "5630726",
    "GoalieMonkey": "6027366",
    "BaseballMonkey": "6153786",
    "LacrosseMonkey": "5630446",
    "HockeyMonkey CA": "123140838",
    "Dungarees": "1162823",
    "Outdoor Research": "10093030",
    "RoyalSwimmingPools.com": "385770",
    "Skid Steer Solutions": "100003059",
    "MojoMotoSport": "7189068",
    "Grovemade": "112090882",
    "People's Choice Beef Jerky": "100835897",
    "Weaver Leather Supply": "11022658",
    "123Inkjets.com": "5289177",
    "QuickShipToner.com": "2798429",
    "orchardvalleysupply.com": "319563374",
    "Chantelle US": "9478567",
    "Adventure Wagon": "5308181335",
    "ScaffoldMart": "100542550",
    "Daniel House Club": "528306214",
    "Revo": "134557187",
    "Taylor Toolworks": "142439541",
    "Simply Seattle": "145364643",
    "Weaver Livestock": "125924953",
    "Weaver Equine": "571127580",
    "Microscope.com": "9032503",
}

# Accounts that need a simplified GAQL field set (no impression-share fields)
_LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}

# Paths for Google Ads auth — same files used by COS analyzer
_BASE_DIR            = Path(r"C:\Users\User\Documents\GeoStatbidPython")
_ADS_CREDENTIALS     = _BASE_DIR / "credentials.json"
_ADS_YAML            = _BASE_DIR / "google-ads.yaml"
_ADS_TOKEN_URL       = "https://accounts.google.com/o/oauth2/token"
_ADS_API_VERSION     = "v19"

# Exact same Google Ads fetch as COS (copy-pasted into google_ads_fetch_cos.py — no COS import)
if str(_BASE_DIR) not in sys.path:
    sys.path.insert(0, str(_BASE_DIR))
try:
    from google_ads_fetch_cos import fetch_google_ads_shopping_performance_standalone as _cos_fetch_ads
except ImportError:
    _cos_fetch_ads = None


def detect_auto_outliers(products_df, client_name):
    """Identify outlier products based on share thresholds and keyword rules."""
    if not AUTO_FILTER_OUTLIERS or products_df.empty:
        return []

    settings = AUTO_OUTLIER_SETTINGS
    total_revenue = products_df["Revenue"].sum()
    total_purchases = products_df["Purchases"].sum()

    candidate_products = set()

    revenue_threshold = settings.get("revenue_share_threshold", 0)
    if total_revenue > 0 and revenue_threshold:
        revenue_share = products_df["Revenue"] / total_revenue
        high_revenue = products_df.loc[revenue_share >= revenue_threshold, "Product"]
        candidate_products.update(high_revenue.tolist())

    purchase_threshold = settings.get("purchase_share_threshold", 0)
    if total_purchases > 0 and purchase_threshold:
        purchase_share = products_df["Purchases"] / total_purchases
        high_purchases = products_df.loc[purchase_share >= purchase_threshold, "Product"]
        candidate_products.update(high_purchases.tolist())

    if settings.get("enable_keyword_rules", True):
        lowered = products_df["Product"].str.lower()
        for keyword in SUSPICIOUS_KEYWORDS:
            mask = lowered.str.contains(keyword, na=False, regex=False)
            if mask.any():
                keyword_hits = products_df.loc[mask, "Product"]
                candidate_products.update(keyword_hits.tolist())

    if not candidate_products:
        return []

    candidate_df = products_df[products_df["Product"].isin(candidate_products)].copy()
    if candidate_df.empty:
        return []

    if total_revenue > 0:
        candidate_df["revenue_share"] = candidate_df["Revenue"] / total_revenue
    else:
        candidate_df["revenue_share"] = 0.0

    if total_purchases > 0:
        candidate_df["purchases_share"] = candidate_df["Purchases"] / total_purchases
    else:
        candidate_df["purchases_share"] = 0.0

    candidate_df = candidate_df.sort_values(
        ["revenue_share", "purchases_share", "Revenue"],
        ascending=False
    )

    max_products = settings.get("max_products", 10)
    selected = candidate_df.head(max_products)["Product"].tolist()

    # Ensure we do not remove too many products relative to catalog size
    if len(products_df) - len(selected) < 2:
        return []

    return selected

##############################################################################
# AUTHENTICATION FUNCTION
##############################################################################

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    secrets_dir = os.path.join(r"C:\Users\User\Documents\GeoStatbid", ".secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    python_token_path = os.path.join(secrets_dir, 'python_ga4_token.pickle')
    
    if os.path.exists(python_token_path):
        with open(python_token_path, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets = os.path.join(
                r"C:\Users\User\Documents\GeoStatbid",
                "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            )
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(python_token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)


##############################################################################
# GOOGLE ADS AUTHENTICATION  (same pattern as COS analyzer)
##############################################################################

def load_ads_oauth_config():
    """
    Load Google Ads OAuth credentials from credentials.json + google-ads.yaml.
    Mirrors the COS analyzer / UNIFIED_PRODUCT_PIPELINE pattern exactly.
    Returns None (with a warning) if files are missing, so GA4-only runs still work.
    """
    if not _ADS_CREDENTIALS.exists() or not _ADS_YAML.exists():
        print("  ⚠️  Google Ads credentials not found — running GA4-only mode.")
        return None
    try:
        creds  = json.loads(_ADS_CREDENTIALS.read_text())
        config = yaml.safe_load(_ADS_YAML.read_text()) or {}
        ads    = config.get("ads") or {}

        refresh_token    = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
        developer_token  = config.get("developer_token") or ads.get("developer_token")
        login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")

        if not developer_token or not refresh_token or "NEED_TO_RUN" in refresh_token.upper():
            print("  ⚠️  google-ads.yaml missing developer_token or refresh_token — skipping Ads data.")
            return None

        if ads.get("client_id") and ads.get("client_secret"):
            client_id     = ads["client_id"]
            client_secret = ads["client_secret"]
        else:
            installed     = creds.get("installed", {})
            client_id     = installed.get("client_id")
            client_secret = installed.get("client_secret")

        if not client_id or not client_secret:
            print("  ⚠️  credentials.json missing client_id/client_secret — skipping Ads data.")
            return None

        return {
            "client_id":          client_id,
            "client_secret":      client_secret,
            "refresh_token":      refresh_token,
            "developer_token":    str(developer_token),
            "login_customer_id":  str(login_customer_id) if login_customer_id else "",
        }
    except Exception as exc:
        print(f"  ⚠️  Could not load Google Ads config: {exc}")
        return None


def fetch_ads_access_token(oauth_cfg):
    """Exchange a refresh token for a short-lived access token."""
    resp = requests.post(
        _ADS_TOKEN_URL,
        data={
            "refresh_token": oauth_cfg["refresh_token"],
            "client_id":     oauth_cfg["client_id"],
            "client_secret": oauth_cfg["client_secret"],
            "grant_type":    "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _normalize_product_name(name: str) -> str:
    """
    Lowercase + strip punctuation for fuzzy product-title matching between
    GA4 itemName and Google Ads segments.product_title.
    Mirrors the normalization logic in the COS analyzer.
    """
    name = str(name).lower().strip()
    name = _re.sub(r"[^a-z0-9 ]", " ", name)
    name = _re.sub(r"\s+", " ", name).strip()
    return name


# Chunk size for Google Ads API (same as COS analyzer — avoids 500 on large responses)
_ADS_CHUNK_DAYS = 180


def fetch_google_ads_product_data(customer_id: str, oauth_cfg: dict,
                                   access_token: str,
                                   start_date, end_date) -> pd.DataFrame:
    """
    Fetch product-level shopping performance from the Google Ads API using
    searchStream (same as COS analyzer) to avoid 500 errors on large accounts.
    shopping_performance_view with segments.product_title.

    Returns a DataFrame with columns:
        product_title, ads_cost, ads_clicks, ads_impressions,
        ads_conversions, ads_conversion_value, ads_roas, ads_norm
    Returns empty DataFrame on failure so the caller can degrade gracefully.
    """
    cid = customer_id.replace("-", "")
    is_limited = cid in _LIMITED_FIELDS_CUSTOMERS
    mcc = (oauth_cfg.get("login_customer_id") or "").replace("-", "")

    # Use searchStream like COS analyzer — more robust than search for large result sets
    api_url = (
        f"https://googleads.googleapis.com/{_ADS_API_VERSION}"
        f"/customers/{cid}/googleAds:searchStream"
    )
    headers = {
        "Content-Type":   "application/json",
        "Authorization":  f"Bearer {access_token}",
        "developer-token": oauth_cfg["developer_token"],
    }
    if mcc:
        headers["login-customer-id"] = mcc

    # Simplified query for LIMITED_FIELDS (no impression-share); full otherwise
    def _build_query(c_start, c_end, simplified):
        if simplified:
            return (
                f"SELECT segments.date, segments.product_title, "
                f"metrics.cost_micros, metrics.clicks, metrics.impressions, "
                f"metrics.conversions, metrics.conversions_value "
                f"FROM shopping_performance_view "
                f"WHERE segments.date BETWEEN '{c_start.strftime('%Y-%m-%d')}' AND '{c_end.strftime('%Y-%m-%d')}'"
            )
        return (
            f"SELECT segments.date, segments.product_title, "
            f"metrics.cost_micros, metrics.clicks, metrics.impressions, "
            f"metrics.conversions, metrics.conversions_value "
            f"FROM shopping_performance_view "
            f"WHERE segments.date BETWEEN '{c_start.strftime('%Y-%m-%d')}' AND '{c_end.strftime('%Y-%m-%d')}'"
        )

    all_rows = []
    chunk_start = start_date
    use_simplified = is_limited
    while chunk_start <= end_date:
        chunk_end = min(chunk_start + timedelta(days=_ADS_CHUNK_DAYS), end_date)
        query = _build_query(chunk_start, chunk_end, use_simplified)
        payload = {"query": query}
        try:
            resp = requests.post(api_url, headers=headers, json=payload, timeout=180)
            if resp.status_code == 400 and not use_simplified:
                use_simplified = True
                query = _build_query(chunk_start, chunk_end, True)
                payload = {"query": query}
                resp = requests.post(api_url, headers=headers, json=payload, timeout=180)
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            print(f"    ⚠️  Google Ads API error ({chunk_start}→{chunk_end}): {exc}")
            chunk_start = chunk_end + timedelta(days=1)
            continue

        # searchStream returns a list of batches (each batch has "results")
        batches = data if isinstance(data, list) else [data]
        for batch in batches:
            results = batch.get("results", []) if isinstance(batch, dict) else []
            for r in results:
                seg = r.get("segments", {})
                met = r.get("metrics", {})
                cost = float(met.get("cost_micros") or met.get("costMicros") or 0) / 1_000_000
                all_rows.append({
                    "product_title": seg.get("product_title") or seg.get("productTitle") or "",
                    "ads_cost": cost,
                    "ads_clicks": int(met.get("clicks") or 0),
                    "ads_impressions": int(met.get("impressions") or 0),
                    "ads_conversions": float(met.get("conversions") or 0),
                    "ads_conversion_value": float(met.get("conversions_value") or met.get("conversionsValue") or 0),
                })

        chunk_start = chunk_end + timedelta(days=1)

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    agg = df.groupby("product_title", as_index=False).agg({
        "ads_cost": "sum",
        "ads_clicks": "sum",
        "ads_impressions": "sum",
        "ads_conversions": "sum",
        "ads_conversion_value": "sum",
    })
    agg["ads_roas"] = (agg["ads_conversion_value"] / agg["ads_cost"]).where(agg["ads_cost"] > 0, 0.0)
    agg["ads_norm"] = agg["product_title"].apply(_normalize_product_name)
    return agg


def fetch_gmc_products_batch(merchant_id: str, client_label: str):
    """
    Optional GMC fetch for 3-source EDA. Uses gmc_credentials.json in _BASE_DIR.
    Returns DataFrame of products or empty DataFrame if unavailable.
    """
    if not merchant_id:
        return pd.DataFrame()
    gmc_creds = _BASE_DIR / "gmc_credentials.json"
    if not gmc_creds.exists():
        return pd.DataFrame()
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        return pd.DataFrame()
    try:
        creds = service_account.Credentials.from_service_account_file(
            str(gmc_creds), scopes=["https://www.googleapis.com/auth/content"]
        )
        api = build("content", "v2.1", credentials=creds)
        all_products = []
        request = api.products().list(merchantId=merchant_id, maxResults=250)
        while request is not None:
            response = request.execute()
            products = response.get("resources", [])
            all_products.extend(products)
            request = api.products().list_next(request, response)
        if not all_products:
            return pd.DataFrame()
        # Flatten for simple EDA (title, etc.)
        rows = []
        for p in all_products:
            title = (p.get("title") or "").strip() if isinstance(p.get("title"), str) else ""
            rows.append({"product_id": p.get("id", ""), "title": title})
        return pd.DataFrame(rows)
    except Exception:
        return pd.DataFrame()


def write_sources_eda_report_product(
    reports_dir: str,
    client_slug: str,
    client_name: str,
    start_date,
    end_date,
    ga4_daily: pd.DataFrame,
    ga4_products: pd.DataFrame,
    ads_df: pd.DataFrame,
    gmc_df: pd.DataFrame,
):
    """
    Write a COS-style 3-source EDA report (GA4, Google Ads, GMC) with revenue as main metric.
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(reports_dir, f"{client_slug}_SOURCES_EDA_{ts}.txt")
    lines = [
        "=" * 80,
        f"SOURCES EDA — {client_name.upper()} (Product-Based)",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Date range: {start_date} to {end_date}",
        "",
        "This report describes the three data sources before split generation.",
        "Main metrics tested in Control vs Test: Revenue and Purchases (GA4 item revenue / items purchased; Ads conversion value).",
        "",
        "=" * 80,
        "1. GA4 (Google Analytics 4)",
        "=" * 80,
    ]
    if ga4_daily.empty:
        lines.append("  No GA4 daily data.")
    else:
        total_rev = ga4_daily["itemRevenue"].sum() if "itemRevenue" in ga4_daily.columns else 0
        total_pur = ga4_daily["itemsPurchased"].sum() if "itemsPurchased" in ga4_daily.columns else 0
        lines.append(f"  Daily rows: {len(ga4_daily):,}")
        lines.append(f"  Date range: {ga4_daily['date'].min()} to {ga4_daily['date'].max()}")
        lines.append(f"  Total revenue (tested in Control vs Test): ${total_rev:,.2f}")
        lines.append(f"  Total purchases (tested in Control vs Test): {total_pur:,.0f}")
    if not ga4_products.empty:
        lines.append(f"  Unique products (aggregated): {len(ga4_products):,}")
        if "Revenue" in ga4_products.columns:
            lines.append(f"  Revenue (from aggregate): ${ga4_products['Revenue'].sum():,.2f}")
    lines.extend(["", "=" * 80, "2. GOOGLE ADS (Shopping Performance)", "=" * 80])
    if ads_df.empty:
        lines.append("  No Google Ads product-level data (API error or empty).")
    else:
        cost = ads_df["ads_cost"].sum() if "ads_cost" in ads_df.columns else 0
        cv = ads_df["ads_conversion_value"].sum() if "ads_conversion_value" in ads_df.columns else 0
        lines.append(f"  Rows (by product): {len(ads_df):,}")
        lines.append(f"  Total cost: ${cost:,.2f}")
        lines.append(f"  Total conversion value (revenue proxy): ${cv:,.2f}")
        lines.append(f"  Unique product titles: {ads_df['product_title'].nunique():,}")
    lines.extend(["", "=" * 80, "3. GMC (Google Merchant Center)", "=" * 80])
    if gmc_df.empty:
        lines.append("  No GMC data (no merchant_id or fetch failed).")
    else:
        lines.append(f"  Product records: {len(gmc_df):,}")
        if "title" in gmc_df.columns:
            non_empty = (gmc_df["title"].astype(str).str.strip() != "").sum()
            lines.append(f"  With non-empty title: {non_empty:,}")
    lines.append("")
    lines.append("=" * 80)
    lines.append("End of sources EDA.")
    lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def fetch_additional_metrics(client, ga4id, start_date, end_date, by_date=False):
    """Fetch additional acquisition and conversion metrics for a date range.

    When by_date=True, returns daily series per metric as:
    {metric_name: {"dates": [...], "values": [...]}}
    Otherwise returns total values per metric.
    """
    metrics = [Metric(name=m) for m in ADDITIONAL_METRICS]
    date_range = DateRange(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d")
    )

    def _run_request(dimensions):
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            metrics=metrics,
            dimensions=dimensions,
            date_ranges=[date_range],
            limit=1000
        )
        return client.run_report(request)

    response = None
    error_msg = None

    dimension_options = []
    if by_date:
        dimension_options = [
            [Dimension(name="date"), Dimension(name="sessionCampaignName")],
            [Dimension(name="date")]
        ]
    else:
        dimension_options = [
            [Dimension(name="sessionCampaignName")],
            []
        ]

    for dimensions in dimension_options:
        try:
            response = _run_request(dimensions)
            break
        except Exception as e:
            error_msg = str(e)
            response = None
            continue

    if response is None:
        return None, error_msg or "Failed to fetch additional metrics"

    if response is None:
        return None, error_msg or "No data returned"

    if by_date:
        from collections import defaultdict
        daily_totals = {metric: defaultdict(float) for metric in ADDITIONAL_METRICS}
        daily_counts = {metric: defaultdict(int) for metric in ADDITIONAL_METRICS}

        if response.rows:
            for row in response.rows:
                if not row.dimension_values:
                    continue
                date_value = row.dimension_values[0].value
                if not date_value:
                    continue
                for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                    value_str = row.metric_values[idx].value if idx < len(row.metric_values) else "0"
                    try:
                        value = float(value_str) if value_str not in ("", None) else 0.0
                        daily_totals[metric_name][date_value] += value
                        daily_counts[metric_name][date_value] += 1
                    except ValueError:
                        continue
        elif response.totals:
            totals = response.totals[0].metric_values
            for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                value_str = totals[idx].value if idx < len(totals) else "0"
                try:
                    value = float(value_str) if value_str not in ("", None) else 0.0
                    key_date = start_date.strftime("%Y-%m-%d")
                    daily_totals[metric_name][key_date] += value
                    daily_counts[metric_name][key_date] += 1
                except ValueError:
                    continue
        else:
            return None, "No data returned"

        result = {}
        for metric_name, series in daily_totals.items():
            sorted_dates = sorted(series.keys())
            values = []
            for d in sorted_dates:
                val = series[d]
                if ADDITIONAL_METRIC_FORMATTERS.get(metric_name) == "percent":
                    count = daily_counts[metric_name][d] or 1
                    val = val / count
                values.append(val)
            result[metric_name] = {
                "dates": sorted_dates,
                "values": values
            }

        if "returnOnAdSpend" in result:
            roas_dates = result["returnOnAdSpend"]["dates"]
            roas_values = []
            for d in roas_dates:
                cost = daily_totals.get("advertiserAdCost", {}).get(d, 0.0)
                revenue = daily_totals.get("purchaseRevenue", {}).get(d, 0.0)
                roas_values.append((revenue / cost) if cost > 0 else 0.0)
            result["returnOnAdSpend"]["values"] = roas_values

        return result, None

    metric_totals = {metric: 0.0 for metric in ADDITIONAL_METRICS}

    if response.totals:
        totals = response.totals[0].metric_values
        for idx, metric_name in enumerate(ADDITIONAL_METRICS):
            value_str = totals[idx].value if idx < len(totals) else "0"
            try:
                metric_totals[metric_name] = float(value_str) if value_str not in ("", None) else 0.0
            except ValueError:
                metric_totals[metric_name] = 0.0
    elif response.rows:
        row_counts = {metric: 0 for metric in ADDITIONAL_METRICS}
        for row in response.rows:
            for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                value_str = row.metric_values[idx].value if idx < len(row.metric_values) else "0"
                try:
                    value = float(value_str) if value_str not in ("", None) else 0.0
                    metric_totals[metric_name] += value
                    row_counts[metric_name] += 1
                except ValueError:
                    continue

        for metric_name in ADDITIONAL_METRICS:
            if ADDITIONAL_METRIC_FORMATTERS.get(metric_name) == "percent":
                count = row_counts.get(metric_name, 1) or 1
                metric_totals[metric_name] = metric_totals[metric_name] / count
    else:
        return None, "No data returned"

    if metric_totals.get("returnOnAdSpend", 0) == 0 and metric_totals.get("advertiserAdCost", 0) > 0:
        metric_totals["returnOnAdSpend"] = (
            metric_totals.get("purchaseRevenue", 0) / metric_totals.get("advertiserAdCost", 1)
        )

    return metric_totals, None


def format_additional_metric(metric_name, value):
    formatter = ADDITIONAL_METRIC_FORMATTERS.get(metric_name, "float")
    if formatter == "currency":
        return f"${value:,.2f}"
    if formatter == "percent":
        return f"{value * 100:.2f}%"
    if formatter == "ratio":
        return f"{value:.2f}x"
    if formatter == "int":
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def percent_change(new_value, old_value):
    if old_value == 0:
        return None
    try:
        return ((new_value - old_value) / old_value) * 100
    except ZeroDivisionError:
        return None


def _eda_describe_df(df: pd.DataFrame) -> list:
    """Produce EDA lines for a single DataFrame. Returns list of text lines."""
    lines = []
    if df is None or (hasattr(df, "empty") and df.empty):
        lines.append("  (empty or missing)")
        return lines
    n, p = df.shape
    lines.append(f"  Rows: {n:,}  |  Columns: {p}")
    lines.append("  Columns & dtypes:")
    for c in df.columns:
        dtype = str(df[c].dtype)
        lines.append(f"    • {c}: {dtype}")
    # Missing
    missing = df.isnull().sum()
    if missing.any():
        lines.append("  Missing values:")
        for c in df.columns:
            cnt = int(missing.get(c, 0))
            if cnt > 0:
                pct = 100 * cnt / n
                lines.append(f"    • {c}: {cnt:,} ({pct:.2f}%)")
    else:
        lines.append("  Missing values: none")
    # Numeric stats
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if num_cols:
        lines.append("  Numeric summary:")
        desc = df[num_cols].describe()
        for c in num_cols:
            s = desc[c]
            lines.append(
                f"    • {c}: count={s['count']:,.0f}, mean={s['mean']:,.2f}, std={s['std']:,.2f}, "
                f"min={s['min']:,.2f}, 25%={s['25%']:,.2f}, 50%={s['50%']:,.2f}, 75%={s['75%']:,.2f}, max={s['max']:,.2f}"
            )
    # Object / categorical
    obj_cols = df.select_dtypes(include=["object", "string"]).columns.tolist()
    for c in obj_cols:
        if c in df.columns:
            nu = df[c].nunique()
            lines.append(f"  Column '{c}' (object): unique values = {nu:,}")
            vc = df[c].value_counts().head(10)
            for val, cnt in vc.items():
                val_str = str(val)[:60] + ("..." if len(str(val)) > 60 else "")
                lines.append(f"    • {val_str}: {cnt:,}")
    # Date column
    for c in df.columns:
        if "date" in c.lower() and pd.api.types.is_datetime64_any_dtype(df[c]):
            lines.append(f"  Date column '{c}': min={df[c].min()}, max={df[c].max()}, unique days={df[c].nunique():,}")
            break
    # Duplicates
    dup = df.duplicated().sum()
    if dup > 0:
        lines.append(f"  Duplicate rows: {int(dup):,}")
    return lines


def write_eda_report(
    reports_dir: str,
    client_slug: str,
    client_name: str,
    datasets: list,
    split_kind_label: str = "Product-Based",
):
    """
    Write one EDA report (TXT) per client covering all key datasets.
    datasets: list of (dataset_name, description, dataframe).
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(reports_dir, f"{client_slug}_EDA_{timestamp}.txt")
    lines = [
        "=" * 80,
        f"EDA REPORT — {client_name.upper()} ({split_kind_label})",
        "=" * 80,
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "This report describes the datasets used in split generation and monitoring.",
        "",
    ]
    for name, desc, df in datasets:
        lines.append("")
        lines.append("-" * 80)
        lines.append(f"Dataset: {name}")
        lines.append("-" * 80)
        lines.append(f"Description: {desc}")
        lines.append("")
        lines.extend(_eda_describe_df(df))
        lines.append("")
    lines.append("=" * 80)
    lines.append("END OF EDA REPORT")
    lines.append("=" * 80)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


##############################################################################
# MAIN PROCESSING FUNCTION
##############################################################################

def process_client(client_info, client_num, total_clients, client, report_suffix="_report"):
    """Process a single client for split generation and monitoring."""
    client_name = client_info['name']
    ga4id = client_info['ga4']
    client_start_time = datetime.now()
    split_dimension = client_info.get("split_dimension", "itemName")
    revenue_metric_name = client_info.get("revenue_metric", "itemRevenue")
    purchases_metric_name = client_info.get("purchases_metric", "itemsPurchased")
    country_filter_value = client_info.get("country_filter")
    split_description = client_info.get("split_description")

    split_metadata_defaults = {
        "itemName": {
            "kind": "Product-Based",
            "entity_singular": "product",
            "entity_plural": "products",
            "dimension_label": "Product Name (itemName)",
        },
        "region": {
            "kind": "State-Based",
            "entity_singular": "state",
            "entity_plural": "states",
            "dimension_label": "State (region)",
        },
    }

    split_meta = split_metadata_defaults.get(split_dimension, {
        "kind": f"{split_dimension.title()}-Based",
        "entity_singular": split_dimension.lower(),
        "entity_plural": f"{split_dimension.lower()}s",
        "dimension_label": split_dimension,
    })

    split_kind = client_info.get("split_kind_label", split_meta["kind"])
    entity_singular = client_info.get("entity_label_singular", split_meta["entity_singular"])
    entity_plural = client_info.get("entity_label_plural", split_meta["entity_plural"])
    split_dimension_label = client_info.get("split_dimension_label", split_meta["dimension_label"])

    if not split_description:
        split_description = f"{split_kind} Split"

    entity_title = entity_singular.capitalize()
    entities_title = entity_plural.capitalize()
    entity_plural_slug = entity_plural.replace(" ", "_").upper()
    entity_lists_dirname = client_info.get(
        "entity_lists_dir",
        "product_lists"
    )

    # Create slug from client name for folder names
    client_slug = client_name.replace(' ', '').replace('.', '').replace('-', '').upper()
    
    # Create directories
    output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
    client_dir = os.path.join(output_dir, f"{client_slug}{report_suffix}")
    csvs_dir = os.path.join(client_dir, "csvs")
    reports_dir = os.path.join(client_dir, "reports")
    plots_dir = os.path.join(client_dir, "plots")
    product_lists_dir = os.path.join(client_dir, entity_lists_dirname)
    
    os.makedirs(csvs_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)
    os.makedirs(plots_dir, exist_ok=True)
    os.makedirs(product_lists_dir, exist_ok=True)

    legacy_product_lists = Path(client_dir) / "product_lists"
    if legacy_product_lists != Path(product_lists_dir) and legacy_product_lists.exists():
        shutil.rmtree(legacy_product_lists, ignore_errors=True)
    
    print(f"  Output directory: {client_dir}")
    print(f"  CSV directory: {csvs_dir}")
    print(f"  Entity lists directory: {product_lists_dir}")
    
    progress_pct = (client_num / total_clients) * 100
    print("\n" + "="*80)
    print(f"CLIENT {client_num}/{total_clients} ({progress_pct:.1f}% COMPLETE)")
    print(f"PROCESSING: {client_name}")
    print("="*80)
    print(f"Started: {client_start_time.strftime('%H:%M:%S')}\n")
    
    # Track excluded products for report
    excluded_products_list = []
    excluded_revenue_total = 0
    excluded_purchases_total = 0

    # ── Google Ads auth (one-time per client, same credentials as COS analyzer) ──
    _ads_customer_id = CLIENT_ADS_IDS.get(client_name)
    _ads_oauth       = load_ads_oauth_config() if _ads_customer_id else None
    _ads_token       = None
    if _ads_oauth and _ads_customer_id:
        try:
            _ads_token = fetch_ads_access_token(_ads_oauth)
            print(f"  ✓ Google Ads token obtained for {client_name} ({_ads_customer_id})")
        except Exception as _exc:
            print(f"  ⚠️  Google Ads token refresh failed: {_exc} — proceeding GA4-only")
            _ads_token = None

    try:
        # PART 1: SPLIT GENERATION
        print(f"  [PART 1] Generating {split_kind.lower()} split...")
        
        # Get 6 months of historical data (up to today)
        end_date = date.today() - timedelta(days=1)  # Yesterday to avoid incomplete data
        start_date = end_date - relativedelta(months=6)
        
        # Fetch split-dimension daily data
        dimension_filter = None
        if country_filter_value:
            dimension_filter = FilterExpression(
                filter=Filter(
                    field_name="country",
                    string_filter=Filter.StringFilter(value=country_filter_value)
                )
            )

        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        try:
            response = client.run_report(request)
        except Exception as e:
            print(f"\n    ❌ ERROR: Failed to fetch data from GA4 API for {client_name}")
            print(f"       Error: {type(e).__name__}")
            print(f"       Details: {str(e)[:150]}")  # Truncate long error messages
            print(f"       Property ID: {ga4id}")
            print(f"       Skipping this client and continuing...\n")
            return
        
        data_rows = []
        for row in response.rows:
            data_rows.append({
                'date': row.dimension_values[0].value,
                'itemName': row.dimension_values[1].value,
                'itemRevenue': float(row.metric_values[0].value),
                'itemsPurchased': float(row.metric_values[1].value)
            })
        
        if len(data_rows) == 0:
            print(f"\n    ❌ ERROR: No data returned from GA4 API for {client_name}")
            print(f"       Property ID: {ga4id}, Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
            print(f"       Skipping this client and continuing...\n")
            return
        
        dat = pd.DataFrame(data_rows)
        dat['date'] = pd.to_datetime(dat['date'])
        dat['itemName'] = dat['itemName'].replace(['(not set)', '', None], 'Uncategorized').fillna('Uncategorized')
        
        print(f"    ✓ Retrieved {len(dat):,} rows, {dat['itemName'].nunique():,} unique {entity_plural}")
        
        # Aggregate by product
        products = dat.groupby('itemName').agg({
            'itemRevenue': 'sum',
            'itemsPurchased': 'sum'
        }).reset_index()
        
        products.columns = ['Product', 'Revenue', 'Purchases']
        products = products[products['Product'] != 'Uncategorized'].copy()
        
        # ── Phase 0: Download all 3 sources and write SOURCES EDA (like COS analyzer) ──
        print(f"  [PHASE 0] Downloading all sources and writing SOURCES EDA (metrics: revenue and purchases)...")
        ads_product_df = pd.DataFrame()
        if _ads_token and _ads_customer_id:
            try:
                if _cos_fetch_ads is not None:
                    # Same method as COS analyzer: probe, simplified query, campaign/customer fallbacks
                    config_cos = {
                        "developer_token": _ads_oauth["developer_token"],
                        "login_customer_id": _ads_oauth.get("login_customer_id") or "",
                    }
                    # use_cache=True = same as COS: use cached Ads when available (avoids 500 for LIMITED_FIELDS)
                    df_ads, _ = _cos_fetch_ads(
                        customer_id=_ads_customer_id,
                        config=config_cos,
                        access_token=_ads_token,
                        start_date=start_date,
                        end_date=end_date,
                        use_cache=True,
                        client_label=client_name,
                    )
                    if df_ads.empty:
                        ads_product_df = pd.DataFrame()
                    else:
                        # Convert COS result to product-level: group by Product Title, sum metrics
                        need = ["Product Title", "Cost (USD)", "Clicks", "Impressions", "Conversions", "Conversion Value (USD)"]
                        if all(c in df_ads.columns for c in need):
                            agg = df_ads.groupby("Product Title", as_index=False).agg({
                                "Cost (USD)": "sum",
                                "Clicks": "sum",
                                "Impressions": "sum",
                                "Conversions": "sum",
                                "Conversion Value (USD)": "sum",
                            })
                            agg = agg.rename(columns={
                                "Product Title": "product_title",
                                "Cost (USD)": "ads_cost",
                                "Clicks": "ads_clicks",
                                "Impressions": "ads_impressions",
                                "Conversions": "ads_conversions",
                                "Conversion Value (USD)": "ads_conversion_value",
                            })
                            agg["ads_roas"] = (agg["ads_conversion_value"] / agg["ads_cost"]).where(agg["ads_cost"] > 0, 0.0)
                            agg["ads_norm"] = agg["product_title"].apply(_normalize_product_name)
                            ads_product_df = agg
                            print(f"    ✓ Google Ads (COS): {len(ads_product_df):,} product-level rows")
                        else:
                            ads_product_df = pd.DataFrame()
                else:
                    ads_product_df = fetch_google_ads_product_data(
                        customer_id=_ads_customer_id,
                        oauth_cfg=_ads_oauth,
                        access_token=_ads_token,
                        start_date=start_date,
                        end_date=end_date,
                    )
                    if not ads_product_df.empty:
                        print(f"    ✓ Google Ads: {len(ads_product_df):,} product-level rows")
                    else:
                        print("    ⚠️  Google Ads returned no product data")
                if ads_product_df.empty and _cos_fetch_ads is not None:
                    print("    ⚠️  Google Ads (COS) returned no data")
            except Exception as _exc:
                print(f"    ⚠️  Google Ads fetch failed: {_exc}")
        else:
            print("    ⚠️  Google Ads skipped (no token)")
        if not ads_product_df.empty:
            print(f"    → Google Ads: INCLUDED ({len(ads_product_df):,} rows) — used in SOURCES EDA")
        else:
            print("    → Google Ads: NOT INCLUDED — no data or no token")
        gmc_df = pd.DataFrame()
        merchant_id = MERCHANT_IDS.get(client_name)
        if merchant_id:
            try:
                gmc_df = fetch_gmc_products_batch(merchant_id, client_name)
                if not gmc_df.empty:
                    print(f"    ✓ GMC: {len(gmc_df):,} product records")
                else:
                    print("    ⚠️  GMC returned no data")
            except Exception as _exc:
                print(f"    ⚠️  GMC fetch failed: {_exc}")
        else:
            print("    ⚠️  GMC skipped (no merchant_id)")
        sources_eda_path = write_sources_eda_report_product(
            reports_dir=reports_dir,
            client_slug=client_slug,
            client_name=client_name,
            start_date=start_date,
            end_date=end_date,
            ga4_daily=dat,
            ga4_products=products,
            ads_df=ads_product_df,
            gmc_df=gmc_df,
        )
        print(f"    ✓ SOURCES EDA saved: {os.path.basename(sources_eda_path)}")
        
        # Apply client-specific exclusions
        if client_name in CLIENT_EXCLUSIONS:
            excluded_products = CLIENT_EXCLUSIONS[client_name]
            matched_manual = products[products['Product'].isin(excluded_products)].copy()
            if not matched_manual.empty:
                products = products[~products['Product'].isin(excluded_products)].copy()
                excluded_revenue = matched_manual['Revenue'].sum()
                excluded_purchases = matched_manual['Purchases'].sum()
                excluded_products_list.extend(
                    matched_manual.sort_values('Revenue', ascending=False)['Product'].tolist()
                )
                excluded_revenue_total += excluded_revenue
                excluded_purchases_total += excluded_purchases
                manual_names = matched_manual['Product'].tolist()
                print(f"    ⚠️  Excluded {len(matched_manual)} manual outlier {entity_plural}: {', '.join(manual_names)}")
                print(f"       Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases")

        if AUTO_FILTER_OUTLIERS:
            total_revenue_before = products['Revenue'].sum()
            total_purchases_before = products['Purchases'].sum()
            auto_outliers = detect_auto_outliers(products, client_name)
            if auto_outliers:
                matched_auto = products[products['Product'].isin(auto_outliers)].copy()
                products = products[~products['Product'].isin(auto_outliers)].copy()
                excluded_revenue = matched_auto['Revenue'].sum()
                excluded_purchases = matched_auto['Purchases'].sum()
                excluded_products_list.extend(
                    matched_auto.sort_values('Revenue', ascending=False)['Product'].tolist()
                )
                excluded_revenue_total += excluded_revenue
                excluded_purchases_total += excluded_purchases

                print(f"    ⚠️  Auto-detected {len(matched_auto)} outlier {entity_plural}:")
                for _, row in matched_auto.sort_values('Revenue', ascending=False).iterrows():
                    revenue_share = (row['Revenue'] / total_revenue_before * 100) if total_revenue_before > 0 else 0
                    purchases_share = (row['Purchases'] / total_purchases_before * 100) if total_purchases_before > 0 else 0
                    print(f"       • {row['Product']} (Revenue Share: {revenue_share:.2f}%, Purchases Share: {purchases_share:.2f}%)")
                print(f"       Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases")

        if excluded_products_list:
            excluded_products_list = list(dict.fromkeys(excluded_products_list))

        products = products.sort_values('Revenue', ascending=False).reset_index(drop=True)
        products_ga4_only = products.copy()  # Snapshot for EDA before Ads join

        # ── Enrich products with Google Ads (already fetched in Phase 0) ─────
        if not ads_product_df.empty:
            # Normalize GA4 itemNames for matching
            products["_ga4_norm"] = products["Product"].apply(_normalize_product_name)
            # Build a lookup: normalized title → ads row
            ads_lookup = (
                ads_product_df
                .sort_values("ads_cost", ascending=False)
                .drop_duplicates(subset="ads_norm")
                .set_index("ads_norm")
            )
            products["Cost"]       = products["_ga4_norm"].map(ads_lookup["ads_cost"]).fillna(0.0)
            products["Clicks"]     = products["_ga4_norm"].map(ads_lookup["ads_clicks"]).fillna(0).astype(int)
            products["Impressions"]= products["_ga4_norm"].map(ads_lookup["ads_impressions"]).fillna(0).astype(int)
            products["ROAS"]       = products["_ga4_norm"].map(ads_lookup["ads_roas"]).fillna(0.0)
            products.drop(columns=["_ga4_norm"], inplace=True)
            matched = (products["Cost"] > 0).sum()
            print(f"    ✓ Joined Google Ads data: {matched:,}/{len(products):,} products matched by title")
        else:
            products["Cost"]       = 0.0
            products["Clicks"]     = 0
            products["Impressions"]= 0
            products["ROAS"]       = 0.0

        print(f"    ✓ {entities_title} to split: {len(products)}")
        
        # RMSE Optimization
        print(f"    ✓ Running RMSE optimization...")
        best_rmse = float('inf')
        n_products = len(products)
        n_iterations = min(5000, 2 ** min(n_products, 15))
        
        np.random.seed(42)
        
        for iteration in range(n_iterations):
            random_indices = np.random.choice(n_products, size=n_products, replace=False)
            split_point = n_products // 2
            
            control_indices = random_indices[:split_point]
            test_indices = random_indices[split_point:]
            
            control_revenue = products.loc[control_indices, 'Revenue'].sum()
            control_purchases = products.loc[control_indices, 'Purchases'].sum()
            test_revenue = products.loc[test_indices, 'Revenue'].sum()
            test_purchases = products.loc[test_indices, 'Purchases'].sum()
            
            total_revenue = control_revenue + test_revenue
            total_purchases = control_purchases + test_purchases
            
            control_revenue_pct = control_revenue / total_revenue if total_revenue > 0 else 0
            control_purchases_pct = control_purchases / total_purchases if total_purchases > 0 else 0
            
            revenue_rmse = (control_revenue_pct - 0.5) ** 2
            purchases_rmse = (control_purchases_pct - 0.5) ** 2
            combined_rmse = np.sqrt(revenue_rmse + purchases_rmse)
            
            if combined_rmse < best_rmse:
                best_rmse = combined_rmse
                best_control_indices = control_indices
                best_test_indices = test_indices
        
        # Create split assignment — include Google Ads columns if available
        split_assignment = pd.DataFrame({
            'Product':     products['Product'],
            'Revenue':     products['Revenue'],
            'Purchases':   products['Purchases'],
            'Cost':        products['Cost'],
            'Clicks':      products['Clicks'],
            'Impressions': products['Impressions'],
            'ROAS':        products['ROAS'],
            'Group':       'Test Group 1',
        })
        
        split_assignment.loc[best_control_indices, 'Group'] = 'Control Group'
        split_assignment.loc[best_test_indices, 'Group'] = 'Test Group 1'
        
        # Save product lists for Control and Test groups
        timestamp = datetime.now().strftime("%Y%m%d")
        control_products_df = split_assignment[split_assignment['Group'] == 'Control Group'][['Product', 'Revenue', 'Purchases']].sort_values('Revenue', ascending=False)
        test_products_df = split_assignment[split_assignment['Group'] == 'Test Group 1'][['Product', 'Revenue', 'Purchases']].sort_values('Revenue', ascending=False)
        
        control_list_path = os.path.join(product_lists_dir, f"{client_slug}_CONTROL_{entity_plural_slug}_{timestamp}.csv")
        test_list_path = os.path.join(product_lists_dir, f"{client_slug}_TEST_{entity_plural_slug}_{timestamp}.csv")
        
        control_export = control_products_df.rename(columns={"Product": entity_title})
        test_export = test_products_df.rename(columns={"Product": entity_title})

        control_export.to_csv(control_list_path, index=False)
        test_export.to_csv(test_list_path, index=False)

        split_type_slug = split_kind.replace(" ", "_").upper()
        full_split_path = os.path.join(csvs_dir, f"{client_slug}_{split_type_slug}_SPLIT_{timestamp}.csv")
        split_export = split_assignment.rename(columns={"Product": entity_title})
        split_export.to_csv(full_split_path, index=False)
        print(f"    ✓ Split CSV saved: {full_split_path}")

        for legacy_file in Path(product_lists_dir).glob(f"{client_slug}_*_PRODUCTS_*.csv"):
            try:
                legacy_file.unlink()
            except OSError:
                pass

        print(f"    → Control list CSV: {control_list_path}")
        print(f"    → Test list CSV: {test_list_path}")
        
        print(f"    ✓ {entities_title} lists saved: Control ({len(control_products_df)} {entity_plural}), Test ({len(test_products_df)} {entity_plural})")
        
        # Calculate balance metrics
        control = split_assignment[split_assignment['Group'] == 'Control Group']
        test = split_assignment[split_assignment['Group'] == 'Test Group 1']
        
        control_revenue_total = control['Revenue'].sum()
        test_revenue_total = test['Revenue'].sum()
        total_revenue_all = control_revenue_total + test_revenue_total
        
        control_purch_total = control['Purchases'].sum()
        test_purch_total = test['Purchases'].sum()
        total_purch_all = control_purch_total + test_purch_total
        
        revenue_diff = abs(control_revenue_total - test_revenue_total) / total_revenue_all * 100
        purch_diff = abs(control_purch_total - test_purch_total) / total_purch_all * 100
        balance_score = 100 - ((revenue_diff + purch_diff) / 2)
        
        print(f"    ✓ Balance Score: {balance_score:.2f}%")
        
        # Get control and test product lists
        control_products = set(split_assignment[split_assignment['Group'] == 'Control Group']['Product'].values)
        test_products = set(split_assignment[split_assignment['Group'] == 'Test Group 1']['Product'].values)
        
        # PART 2: MONITORING ANALYSIS
        print("  [PART 2] Running monitoring analysis...")
        
        # Split the 6 months into two periods
        split_point_date = end_date - relativedelta(months=3)
        baseline_start = start_date
        baseline_end = split_point_date - timedelta(days=1)
        test_start = split_point_date
        test_end = end_date
        
        # Fetch BASELINE data
        request_baseline = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=baseline_start.strftime("%Y-%m-%d"),
                end_date=baseline_end.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        response_baseline = client.run_report(request_baseline)
        baseline_rows = []
        for row in response_baseline.rows:
            baseline_rows.append({
                'date': row.dimension_values[0].value,
                'product': row.dimension_values[1].value,
                'revenue': float(row.metric_values[0].value),
                'purchases': float(row.metric_values[1].value)
            })
        
        baseline_df = pd.DataFrame(baseline_rows)
        baseline_df['date'] = pd.to_datetime(baseline_df['date'])
        
        # Fetch TEST period data
        request_test = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=test_start.strftime("%Y-%m-%d"),
                end_date=test_end.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        response_test = client.run_report(request_test)
        test_rows = []
        for row in response_test.rows:
            test_rows.append({
                'date': row.dimension_values[0].value,
                'product': row.dimension_values[1].value,
                'revenue': float(row.metric_values[0].value),
                'purchases': float(row.metric_values[1].value)
            })
        
        test_df = pd.DataFrame(test_rows)
        test_df['date'] = pd.to_datetime(test_df['date'])
        
        print(f"    ✓ Baseline: {len(baseline_df):,} rows, Test: {len(test_df):,} rows")
        
        # Segment by group
        baseline_df['product'] = baseline_df['product'].fillna('(not set)').replace('', '(not set)')
        test_df['product'] = test_df['product'].fillna('(not set)').replace('', '(not set)')
        
        baseline_df['group'] = baseline_df['product'].apply(
            lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
        )
        test_df['group'] = test_df['product'].apply(
            lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
        )
        
        baseline_df = baseline_df[baseline_df['group'] != 'Other']
        test_df = test_df[test_df['group'] != 'Other']

        # Aggregate by group
        baseline_summary = baseline_df.groupby('group').agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        
        test_summary = test_df.groupby('group').agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        
        # Daily aggregates for statistical testing and visualization
        baseline_daily = baseline_df.groupby(['date', 'group']).agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        test_daily = test_df.groupby(['date', 'group']).agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()

        export_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Remove previous period exports so only latest files remain
        for existing_csv in Path(product_lists_dir).glob("*.csv"):
            try:
                existing_csv.unlink()
            except OSError:
                pass

        def _export_period(df: pd.DataFrame, period_label: str):
            if df.empty:
                return None
            summary = (
                df.groupby(['product', 'group'], as_index=False)
                .agg({'revenue': 'sum', 'purchases': 'sum'})
                .sort_values('revenue', ascending=False)
            )
            summary = summary.rename(
                columns={
                    'product': entity_title,
                    'group': 'Group',
                    'revenue': 'Revenue',
                    'purchases': 'Purchases',
                }
            )
            filename = f"{client_slug}_{period_label}_{entity_plural_slug}_{export_timestamp}.csv"
            path = os.path.join(product_lists_dir, filename)
            summary.to_csv(path, index=False)
            return path

        baseline_list_path = _export_period(baseline_df, "BASELINE")
        test_list_path = _export_period(test_df, "TEST")

        if baseline_list_path:
            print(f"    ✓ Baseline list saved: {baseline_list_path}")
        if test_list_path:
            print(f"    ✓ Test list saved: {test_list_path}")

        # Merged monitoring dataset (baseline + test with period column) for EDA
        monitoring_combined = pd.concat([
            baseline_df.assign(period="Baseline"),
            test_df.assign(period="Test"),
        ], ignore_index=True)

        # EDA report: all datasets (raw, GA4-only, enriched, split, monitoring, merged)
        eda_datasets = [
            ("Split raw (daily)", "GA4 daily rows by date and product (before aggregation).", dat),
            ("Split by product (GA4 only)", "Products with Revenue and Purchases only (before Google Ads join).", products_ga4_only),
            ("Split by product (GA4 + Ads enriched)", "Products with Cost, Clicks, Impressions, ROAS from Google Ads (merged).", products),
            ("Split assignment", "Products with Control/Test group from RMSE optimization.", split_assignment),
            ("Monitoring baseline", "Baseline period daily rows by product and group.", baseline_df),
            ("Monitoring test", "Test period daily rows by product and group.", test_df),
            ("Monitoring combined", "Baseline + Test with period column (merged before final summaries).", monitoring_combined),
        ]
        eda_path = write_eda_report(reports_dir, client_slug, client_name, eda_datasets, split_kind_label=split_kind)
        print(f"    ✓ EDA report saved: {os.path.basename(eda_path)}")

        # ── Per-period, per-group Google Ads data (direct API, not GA4 estimates) ──
        # This mirrors the COS analyzer: real cost/clicks/impressions per product
        # group in each period, not account-wide GA4 advertiser* metrics.
        ads_group_stats = {
            "baseline": {"Control": {}, "Test": {}},
            "test":     {"Control": {}, "Test": {}},
        }
        if _ads_token and _ads_customer_id:
            for period_label, p_start, p_end in [
                ("baseline", baseline_start, baseline_end),
                ("test",     test_start,     test_end),
            ]:
                try:
                    period_ads = fetch_google_ads_product_data(
                        customer_id  = _ads_customer_id,
                        oauth_cfg    = _ads_oauth,
                        access_token = _ads_token,
                        start_date   = p_start,
                        end_date     = p_end,
                    )
                    if not period_ads.empty:
                        for grp_label, grp_products in [
                            ("Control", control_products),
                            ("Test",    test_products),
                        ]:
                            grp_norms = {_normalize_product_name(p) for p in grp_products}
                            grp_ads   = period_ads[period_ads["ads_norm"].isin(grp_norms)]
                            ads_group_stats[period_label][grp_label] = {
                                "cost":             grp_ads["ads_cost"].sum(),
                                "clicks":           int(grp_ads["ads_clicks"].sum()),
                                "impressions":      int(grp_ads["ads_impressions"].sum()),
                                "conversions":      grp_ads["ads_conversions"].sum(),
                                "conversion_value": grp_ads["ads_conversion_value"].sum(),
                                "roas": (
                                    grp_ads["ads_conversion_value"].sum() / grp_ads["ads_cost"].sum()
                                    if grp_ads["ads_cost"].sum() > 0 else 0.0
                                ),
                            }
                except Exception as _exc:
                    print(f"    ⚠️  Ads group stats ({period_label}) failed: {_exc}")

        # Fetch additional metrics for baseline and test periods
        baseline_additional_metrics = {}
        test_additional_metrics = {}
        baseline_additional_daily = {}
        test_additional_daily = {}
        additional_metrics_notes = []

        baseline_metrics, baseline_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=baseline_start,
            end_date=baseline_end
        )

        if baseline_error:
            note = f"Baseline additional metrics unavailable: {baseline_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            baseline_additional_metrics = baseline_metrics

        daily_baseline_metrics, daily_baseline_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=baseline_start,
            end_date=baseline_end,
            by_date=True
        )

        if daily_baseline_error:
            note = f"Baseline daily metrics unavailable: {daily_baseline_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            baseline_additional_daily = daily_baseline_metrics

        test_metrics, test_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=test_start,
            end_date=test_end
        )

        if test_error:
            note = f"Test-period additional metrics unavailable: {test_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            test_additional_metrics = test_metrics
            print("    ✓ Additional acquisition & conversion metrics retrieved")

        daily_test_metrics, daily_test_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=test_start,
            end_date=test_end,
            by_date=True
        )

        if daily_test_error:
            note = f"Test daily metrics unavailable: {daily_test_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            test_additional_daily = daily_test_metrics

        def _summary_value(summary_df, group_name, column_name):
            series = summary_df.loc[summary_df['group'] == group_name, column_name]
            if series.empty:
                return 0.0
            return float(series.iloc[0])

        control_baseline_revenue = _summary_value(baseline_summary, 'Control', 'revenue')
        control_baseline_purchases = _summary_value(baseline_summary, 'Control', 'purchases')
        control_test_revenue = _summary_value(test_summary, 'Control', 'revenue')
        control_test_purchases = _summary_value(test_summary, 'Control', 'purchases')

        test_baseline_revenue = _summary_value(baseline_summary, 'Test', 'revenue')
        test_baseline_purchases = _summary_value(baseline_summary, 'Test', 'purchases')
        test_test_revenue = _summary_value(test_summary, 'Test', 'revenue')
        test_test_purchases = _summary_value(test_summary, 'Test', 'purchases')

        additional_metrics_summary = {}
        for metric_name in ADDITIONAL_METRICS:
            baseline_val = baseline_additional_metrics.get(metric_name, 0.0) if baseline_additional_metrics else 0.0
            test_val = test_additional_metrics.get(metric_name, 0.0) if test_additional_metrics else 0.0
            diff_val = test_val - baseline_val
            diff_pct_val = percent_change(test_val, baseline_val)
            additional_metrics_summary[metric_name] = {
                "baseline": baseline_val,
                "test": test_val,
                "diff": diff_val,
                "diff_pct": diff_pct_val
            }

        total_baseline_items = control_baseline_purchases + test_baseline_purchases
        total_test_items = control_test_purchases + test_test_purchases
        total_baseline_revenue = control_baseline_revenue + test_baseline_revenue
        total_test_revenue = control_test_revenue + test_test_revenue

        additional_metrics_summary["itemsPurchased"] = {
            "baseline": total_baseline_items,
            "test": total_test_items,
            "diff": total_test_items - total_baseline_items,
            "diff_pct": percent_change(total_test_items, total_baseline_items),
        }
        additional_metrics_summary["itemRevenue"] = {
            "baseline": total_baseline_revenue,
            "test": total_test_revenue,
            "diff": total_test_revenue - total_baseline_revenue,
            "diff_pct": percent_change(total_test_revenue, total_baseline_revenue),
        }
        baseline_additional_metrics["itemsPurchased"] = total_baseline_items
        baseline_additional_metrics["itemRevenue"] = total_baseline_revenue
        test_additional_metrics["itemsPurchased"] = total_test_items
        test_additional_metrics["itemRevenue"] = total_test_revenue

        def _merge_daily_metric(container, metric_name, dates, values):
            if metric_name not in container:
                container[metric_name] = {"dates": [], "values": []}
            container[metric_name]["dates"] = dates
            container[metric_name]["values"] = values

        baseline_items_daily = (
            baseline_daily.groupby('date')['purchases'].sum().sort_index()
        )
        test_items_daily = (
            test_daily.groupby('date')['purchases'].sum().sort_index()
        )
        _merge_daily_metric(
            baseline_additional_daily,
            "itemsPurchased",
            [d.strftime("%Y-%m-%d") for d in baseline_items_daily.index],
            baseline_items_daily.values.tolist(),
        )
        _merge_daily_metric(
            test_additional_daily,
            "itemsPurchased",
            [d.strftime("%Y-%m-%d") for d in test_items_daily.index],
            test_items_daily.values.tolist(),
        )

        baseline_revenue_daily_series = (
            baseline_daily.groupby('date')['revenue'].sum().sort_index()
        )
        test_revenue_daily_series = (
            test_daily.groupby('date')['revenue'].sum().sort_index()
        )
        _merge_daily_metric(
            baseline_additional_daily,
            "itemRevenue",
            [d.strftime("%Y-%m-%d") for d in baseline_revenue_daily_series.index],
            baseline_revenue_daily_series.values.tolist(),
        )
        _merge_daily_metric(
            test_additional_daily,
            "itemRevenue",
            [d.strftime("%Y-%m-%d") for d in test_revenue_daily_series.index],
            test_revenue_daily_series.values.tolist(),
        )

        def format_metric_value(metric_name, value, include_sign=False):
            fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name, "float")
            if fmt_type == "currency":
                return f"${value:+,.2f}" if include_sign else f"${value:,.2f}"
            if fmt_type == "percent":
                scaled = value * 100
                return f"{scaled:+.2f}%" if include_sign else f"{scaled:.2f}%"
            if fmt_type == "ratio":
                return f"{value:+.2f}x" if include_sign else f"{value:.2f}x"
            if fmt_type == "int":
                return f"{value:+,}" if include_sign else f"{int(round(value)):,}"
            return f"{value:+.2f}" if include_sign else f"{value:,.2f}"

        metric_order = [
            "advertiserAdImpressions",
            "advertiserAdClicks",
            "advertiserAdCost",
            "sessionKeyEventRate:purchase",
            "purchaseRevenue",
            "returnOnAdSpend",
            "itemsPurchased",
            "itemRevenue",
        ]

        table_lines = [
            "GOOGLE SHOPPING FEED TITLE TEST METRICS",
            "======================================",
            "",
            "Metric                                            Baseline              Test                 Δ          Δ%",
            "----------------------------------------------------------------------------------------------------------",
        ]

        for metric_name in metric_order:
            summary = additional_metrics_summary.get(metric_name)
            if not summary:
                continue
            label = ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name)
            baseline_fmt = format_metric_value(metric_name, summary["baseline"])
            test_fmt = format_metric_value(metric_name, summary["test"])
            diff_fmt = format_metric_value(metric_name, summary["diff"], include_sign=True)
            diff_pct_val = summary.get("diff_pct")
            diff_pct_fmt = f"{diff_pct_val:+.2f}%" if diff_pct_val is not None else ""
            table_lines.append(
                f"{label:<45}{baseline_fmt:>18}{test_fmt:>18}{diff_fmt:>18}{diff_pct_fmt:>12}"
            )

        table_lines.append("")
        diag_lines = []
        diag_lines.append("Diagnostic Totals (from aggregated revenue/purchases):")
        diag_lines.append(
            f"  • Test Period Items Purchased: {format_metric_value('itemsPurchased', total_test_items)}"
        )
        diag_lines.append(
            f"  • Test Period Item Revenue: {format_metric_value('itemRevenue', total_test_revenue)}"
        )
        diag_lines.append(
            f"  • Baseline Items Purchased: {format_metric_value('itemsPurchased', total_baseline_items)}"
        )
        diag_lines.append(
            f"  • Baseline Item Revenue: {format_metric_value('itemRevenue', total_baseline_revenue)}"
        )
        table_lines.extend(diag_lines)
        table_lines.append("")

        if additional_metrics_notes:
            table_lines.append("")
            table_lines.append("Notes:")
            for note in additional_metrics_notes:
                table_lines.append(f"  • {note}")
            table_lines.append("")

        additional_metrics_section = "\n".join(table_lines)

        def format_insight_component(metric_key, label):
            data = additional_metrics_summary.get(metric_key)
            if not data:
                return None
            diff_pct_val = data.get("diff_pct")
            if diff_pct_val is not None:
                return f"{label} {diff_pct_val:+.2f}%"
            diff_val = data.get("diff")
            if diff_val is None:
                return None
            return f"{label} {format_metric_value(metric_key, diff_val, include_sign=True)}"

        insight_parts = []
        for metric_key, label in [
            ("advertiserAdClicks", "clicks"),
            ("sessionKeyEventRate:purchase", "conversion rate"),
            ("returnOnAdSpend", "ROAS"),
        ]:
            component = format_insight_component(metric_key, label)
            if component:
                insight_parts.append(component)

        if insight_parts:
            shopping_insight_line = (
                "5. Shopping acquisition metrics: "
                + ", ".join(insight_parts)
                + " compared to baseline."
            )
        else:
            shopping_insight_line = (
                "5. Shopping acquisition metrics: Not enough data to evaluate."
            )


        # Calculate metrics
        control_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Control']['revenue'].values[0]
        control_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Control']['purchases'].values[0]
        
        control_test_revenue = test_summary[test_summary['group'] == 'Control']['revenue'].values[0]
        control_test_purchases = test_summary[test_summary['group'] == 'Control']['purchases'].values[0]
        
        test_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Test']['revenue'].values[0]
        test_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Test']['purchases'].values[0]
        
        test_test_revenue = test_summary[test_summary['group'] == 'Test']['revenue'].values[0]
        test_test_purchases = test_summary[test_summary['group'] == 'Test']['purchases'].values[0]
        
        # ── Lift calculation using DAILY AVERAGES ─────────────────────────────
        # Fix: the original code compared raw period totals across unequal windows
        # (baseline vs test periods can have different lengths).  Dividing by the
        # number of days in each period normalises to a per-day rate before
        # computing the percentage change, giving a fair apples-to-apples lift.
        _baseline_days = max((baseline_end - baseline_start).days + 1, 1)
        _test_days_cnt = max((test_end - test_start).days + 1, 1)

        control_baseline_revenue_daily  = control_baseline_revenue  / _baseline_days
        control_test_revenue_daily      = control_test_revenue       / _test_days_cnt
        control_baseline_purch_daily    = control_baseline_purchases / _baseline_days
        control_test_purch_daily        = control_test_purchases     / _test_days_cnt

        test_baseline_revenue_daily     = test_baseline_revenue      / _baseline_days
        test_test_revenue_daily         = test_test_revenue          / _test_days_cnt
        test_baseline_purch_daily       = test_baseline_purchases    / _baseline_days
        test_test_purch_daily           = test_test_purchases        / _test_days_cnt

        control_revenue_lift = (
            (control_test_revenue_daily - control_baseline_revenue_daily)
            / control_baseline_revenue_daily * 100
        ) if control_baseline_revenue_daily > 0 else 0

        control_purchase_lift = (
            (control_test_purch_daily - control_baseline_purch_daily)
            / control_baseline_purch_daily * 100
        ) if control_baseline_purch_daily > 0 else 0

        test_revenue_lift = (
            (test_test_revenue_daily - test_baseline_revenue_daily)
            / test_baseline_revenue_daily * 100
        ) if test_baseline_revenue_daily > 0 else 0

        test_purchase_lift = (
            (test_test_purch_daily - test_baseline_purch_daily)
            / test_baseline_purch_daily * 100
        ) if test_baseline_purch_daily > 0 else 0
        
        # Calculate margin of error (approximation using daily totals)
        test_days = max((test_end - test_start).days, 1)
        control_revenue_ci = control_test_revenue / np.sqrt(test_days) * 1.96
        control_purchase_ci = control_test_purchases / np.sqrt(test_days) * 1.96
        test_revenue_ci = test_test_revenue / np.sqrt(test_days) * 1.96
        test_purchase_ci = test_test_purchases / np.sqrt(test_days) * 1.96

        seasonality_applied = False
        seasonality_text = ""
        adjustment_info = None

        if seasonality:
            try:
                combined_daily = pd.concat([baseline_daily, test_daily], ignore_index=True)
                aggregated_daily = combined_daily.groupby('date', as_index=False)[['purchases']].sum()

                metric_col = 'purchases' if 'purchases' in aggregated_daily.columns else None
                if metric_col:
                    seasonality_factors = seasonality.detect_seasonality(
                        df=aggregated_daily,
                        date_col='date',
                        metric_col=metric_col
                    )

                    baseline_adjusted, test_adjusted, adjustment_info = seasonality.adjust_for_seasonality(
                        baseline_data=baseline_df,
                        test_data=test_df,
                        seasonality_factors=seasonality_factors
                    )

                    seasonality_applied = True
            except Exception as exc:  # noqa: BLE001
                print(f"    ⚠️  Seasonality analysis failed: {exc}")
                seasonality_applied = False
                adjustment_info = None

        if seasonality_applied and adjustment_info:
            seasonality_text = (
                f"  • Baseline Period Seasonality Index: {adjustment_info['baseline_index']:.2f}x (vs average)\n"
                f"  • Test Period Seasonality Index: {adjustment_info['test_index']:.2f}x (vs average)\n"
                f"  • Index Difference: {adjustment_info['difference']:.2f}x"
            )
            if adjustment_info.get('adjustment_applied'):
                seasonality_text += (
                    "\n  → Adjusted metrics to account for seasonal differences between periods."
                )
        else:
            seasonality_text = ""

        # Frequentist significance (Welch t-test on daily totals)
        revenue_t_stat = revenue_p_value = None
        purchase_t_stat = purchase_p_value = None

        test_revenue_pivot = test_daily.pivot(index='date', columns='group', values='revenue').fillna(0)
        control_revenue_series = None
        test_revenue_series = None
        if 'Control' in test_revenue_pivot.columns and 'Test' in test_revenue_pivot.columns:
            control_revenue_series = test_revenue_pivot['Control'].astype(float)
            test_revenue_series = test_revenue_pivot['Test'].astype(float)
            if len(control_revenue_series.dropna()) >= 2 and len(test_revenue_series.dropna()) >= 2:
                revenue_t_stat, revenue_p_value = stats.ttest_ind(
                    test_revenue_series.dropna(),
                    control_revenue_series.dropna(),
                    equal_var=False,
                    nan_policy='omit'
                )

        test_purchase_pivot = test_daily.pivot(index='date', columns='group', values='purchases').fillna(0)
        control_purchase_series = None
        test_purchase_series = None
        if 'Control' in test_purchase_pivot.columns and 'Test' in test_purchase_pivot.columns:
            control_purchase_series = test_purchase_pivot['Control'].astype(float)
            test_purchase_series = test_purchase_pivot['Test'].astype(float)
            if len(control_purchase_series.dropna()) >= 2 and len(test_purchase_series.dropna()) >= 2:
                purchase_t_stat, purchase_p_value = stats.ttest_ind(
                    test_purchase_series.dropna(),
                    control_purchase_series.dropna(),
                    equal_var=False,
                    nan_policy='omit'
                )

        if revenue_p_value is not None and not np.isnan(revenue_p_value):
            print(f"    • Revenue Welch t-test: t={revenue_t_stat:.2f}, p={revenue_p_value:.4f}")
        if purchase_p_value is not None and not np.isnan(purchase_p_value):
            print(f"    • Purchases Welch t-test: t={purchase_t_stat:.2f}, p={purchase_p_value:.4f}")

        # Campaign-level aggregation from GA4
        print("  [PART 2A] Summarizing campaign activity...")
        campaign_fields = ['sessionCampaignName', 'sessionCampaignId', 'sessionSource', 'sessionMedium']
        campaign_request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name=field) for field in campaign_fields],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased"),
                Metric(name="sessions"),
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )],
            limit=5000,
        )

        try:
            campaign_response = client.run_report(campaign_request)
            campaign_rows = []
            for row in campaign_response.rows:
                campaign_rows.append({
                    "campaign": row.dimension_values[0].value or "(not set)",
                    "campaign_id": row.dimension_values[1].value or "",
                    "source": row.dimension_values[2].value or "",
                    "medium": row.dimension_values[3].value or "",
                    "revenue": float(row.metric_values[0].value or 0.0),
                    "purchases": float(row.metric_values[1].value or 0.0),
                    "sessions": float(row.metric_values[2].value or 0.0),
                })
            campaign_df = pd.DataFrame(campaign_rows)
        except Exception as exc:  # noqa: BLE001
            print(f"    ⚠️ Unable to fetch campaigns: {exc}")
            campaign_df = pd.DataFrame(columns=['campaign', 'campaign_id', 'source', 'medium', 'revenue', 'purchases', 'sessions'])

        top_campaigns = campaign_df.sort_values('revenue', ascending=False).head(10)

        # Frequentist + Bayesian summary remains unchanged

        def format_significance_line(statistic, p_value, label):
            if statistic is None or p_value is None or np.isnan(statistic) or np.isnan(p_value):
                return f"  • {label}: Not enough data for statistical test."
            direction = "Test > Control" if statistic > 0 else "Test < Control"
            significance_flag = "SIGNIFICANT" if p_value < 0.05 else "not significant"
            return (
                f"  • {label}: t = {statistic:.2f}, p = {p_value:.4f} "
                f"({significance_flag} at α=0.05, {direction})"
            )

        significance_lines = [
            format_significance_line(revenue_t_stat, revenue_p_value, "Revenue Welch t-test"),
            format_significance_line(purchase_t_stat, purchase_p_value, "Purchases Welch t-test")
        ]
        significance_section = "\n".join(significance_lines)

        revenue_significant = revenue_p_value is not None and not np.isnan(revenue_p_value) and revenue_p_value < 0.05
        purchases_significant = purchase_p_value is not None and not np.isnan(purchase_p_value) and purchase_p_value < 0.05

        revenue_bayes_prob = revenue_bayes_ci_lower = revenue_bayes_ci_upper = None
        revenue_bayes_significant = False
        revenue_bayes_direction = None
        purchases_bayes_prob = purchases_bayes_ci_lower = purchases_bayes_ci_upper = None
        purchases_bayes_significant = False
        purchases_bayes_direction = None

        def compute_bayesian_summary(control_series, test_series):
            control_vals = control_series.dropna().astype(float)
            test_vals = test_series.dropna().astype(float)
            if len(control_vals) < 2 or len(test_vals) < 2:
                return None

            diff_mean = test_vals.mean() - control_vals.mean()
            pooled_var = (
                test_vals.var(ddof=1) / len(test_vals)
                + control_vals.var(ddof=1) / len(control_vals)
            )
            if pooled_var <= 0 or np.isnan(pooled_var):
                return None

            diff_std = np.sqrt(pooled_var)
            if diff_std == 0 or np.isnan(diff_std):
                return None

            prob = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
            ci_low, ci_high = stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
            significant = ci_low > 0 or ci_high < 0
            direction = "Test > Control" if diff_mean >= 0 else "Test < Control"
            total_days = min(len(control_vals), len(test_vals))
            total_low = ci_low * total_days
            total_high = ci_high * total_days

            return {
                "prob": prob,
                "ci_low": total_low,
                "ci_high": total_high,
                "significant": significant,
                "direction": direction,
            }

        revenue_bayes_result = None
        if control_revenue_series is not None and test_revenue_series is not None:
            revenue_bayes_result = compute_bayesian_summary(
                control_revenue_series, test_revenue_series
            )

        if revenue_bayes_result:
            revenue_bayes_prob = revenue_bayes_result["prob"]
            revenue_bayes_ci_lower = revenue_bayes_result["ci_low"]
            revenue_bayes_ci_upper = revenue_bayes_result["ci_high"]
            revenue_bayes_significant = revenue_bayes_result["significant"]
            revenue_bayes_direction = revenue_bayes_result["direction"]

        purchases_bayes_result = None
        if control_purchase_series is not None and test_purchase_series is not None:
            purchases_bayes_result = compute_bayesian_summary(
                control_purchase_series, test_purchase_series
            )

        if purchases_bayes_result:
            purchases_bayes_prob = purchases_bayes_result["prob"]
            purchases_bayes_ci_lower = purchases_bayes_result["ci_low"]
            purchases_bayes_ci_upper = purchases_bayes_result["ci_high"]
            purchases_bayes_significant = purchases_bayes_result["significant"]
            purchases_bayes_direction = purchases_bayes_result["direction"]

        def format_bayesian_line(prob, lower, upper, significant, direction, label, formatter):
            if prob is None or lower is None or upper is None:
                return f"  • {label}: Not enough data for Bayesian estimate."
            significant_text = "SIGNIFICANT" if significant else "not significant"
            direction_text = direction or "N/A"
            return (
                f"  • {label}: P(Test > Control) = {prob:.3f}, "
                f"95% credible interval (Test - Control) = [{formatter(lower)}, {formatter(upper)}] "
                f"({significant_text}, {direction_text})"
            )

        bayesian_lines = [
            format_bayesian_line(
                revenue_bayes_prob,
                revenue_bayes_ci_lower,
                revenue_bayes_ci_upper,
                revenue_bayes_significant,
                revenue_bayes_direction,
                "Revenue",
                lambda v: f"${v:,.2f}"
            ),
            format_bayesian_line(
                purchases_bayes_prob,
                purchases_bayes_ci_lower,
                purchases_bayes_ci_upper,
                purchases_bayes_significant,
                purchases_bayes_direction,
                "Purchases",
                lambda v: f"{v:,.2f}"
            )
        ]
        bayesian_section = "\n".join(bayesian_lines)

        campaign_section = "\n".join([
            "Top GA4 Campaigns (by Revenue)",
            "================================",
        ] + [
            f"  • {row['campaign'][:60]:60} | Revenue ${row['revenue']:,.0f} | Purchases {row['purchases']:,.0f} | Sessions {row['sessions']:,.0f}"
            for _, row in top_campaigns.iterrows()
        ])

        if excluded_products_list:
            exclusion_lines = [
                "DATA FILTERING APPLIED:",
                f"  The following {entity_plural} were excluded from the split due to manual rules or automatic outlier detection:",
            ]
            exclusion_lines.extend(f"  • {product}" for product in excluded_products_list)
            exclusion_lines.append(
                f"  Removed impact: ${excluded_revenue_total:,.0f} revenue | {excluded_purchases_total:,.0f} purchases"
            )
            exclusion_lines.append("")
            exclusion_text = "\n".join(exclusion_lines)
        else:
            exclusion_text = ""

        report_content = f"""================================================================================
{client_name.upper()} UNIFIED {split_kind.upper()} SPLIT & MONITORING REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This unified report documents the {split_kind.lower()} A/B test split generation and 
performance monitoring for {client_name} using GA4 data{(' with enriched details' if report_suffix == '_product_detail_pilot' else '')}.{(' Outlier filtering applied.' if excluded_products_list else '')}

{exclusion_text}PART 1: SPLIT GENERATION
========================

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: {split_dimension_label}
  • Splitting Method: RMSE Optimization Algorithm

DATA OVERVIEW
  • Total {entities_title}: {len(products)}
  • Total Revenue Analyzed: ${total_revenue_all:,.0f}
  • Total Purchases Analyzed: {total_purch_all:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} {entity_plural}
    - Revenue: ${control_revenue_total:,.0f} ({control_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {control_purch_total:,.0f} ({control_purch_total/total_purch_all*100:.1f}% of total)

  • Test Group 1: {len(test)} {entity_plural}
    - Revenue: ${test_revenue_total:,.0f} ({test_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {test_purch_total:,.0f} ({test_purch_total/total_purch_all*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purch_diff:.2f}%

PART 2: MONITORING ANALYSIS
===========================

TEST CONFIGURATION
  • Baseline Period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')} ({_baseline_days} days)
  • Test Period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')} ({_test_days_cnt} days)
  • Lift Method: Daily-average rate comparison (period totals ÷ days) to normalise unequal windows

BASELINE PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_baseline_revenue:,.2f}  (${control_baseline_revenue_daily:,.2f}/day)
  • Total Purchases: {control_baseline_purchases:,.0f}  ({control_baseline_purch_daily:,.1f}/day)

Test Group:
  • Total Revenue: ${test_baseline_revenue:,.2f}  (${test_baseline_revenue_daily:,.2f}/day)
  • Total Purchases: {test_baseline_purchases:,.0f}  ({test_baseline_purch_daily:,.1f}/day)

TEST PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_test_revenue:,.2f}  (${control_test_revenue_daily:,.2f}/day)
  • Daily-Rate Change from Baseline: {control_revenue_lift:+.2f}%
  • Total Purchases: {control_test_purchases:,.0f}  ({control_test_purch_daily:,.1f}/day)
  • Daily-Rate Change from Baseline: {control_purchase_lift:+.2f}%

Test Group:
  • Total Revenue: ${test_test_revenue:,.2f}  (${test_test_revenue_daily:,.2f}/day)
  • Daily-Rate Change from Baseline: {test_revenue_lift:+.2f}%
  • Total Purchases: {test_test_purchases:,.0f}  ({test_test_purch_daily:,.1f}/day)
  • Daily-Rate Change from Baseline: {test_purchase_lift:+.2f}%

GOOGLE ADS PRODUCT-LEVEL DATA (Direct API — by group)
  Source: shopping_performance_view, segments.product_title — same data the COS analyzer uses.
  Products matched to split groups by normalised title.
  Baseline ({_baseline_days} days):
    Control: Cost ${ads_group_stats['baseline']['Control'].get('cost', 0):,.2f} | Clicks {ads_group_stats['baseline']['Control'].get('clicks', 0):,} | Impressions {ads_group_stats['baseline']['Control'].get('impressions', 0):,} | ROAS {ads_group_stats['baseline']['Control'].get('roas', 0):.2f}x
    Test:    Cost ${ads_group_stats['baseline']['Test'].get('cost', 0):,.2f} | Clicks {ads_group_stats['baseline']['Test'].get('clicks', 0):,} | Impressions {ads_group_stats['baseline']['Test'].get('impressions', 0):,} | ROAS {ads_group_stats['baseline']['Test'].get('roas', 0):.2f}x
  Test Period ({_test_days_cnt} days):
    Control: Cost ${ads_group_stats['test']['Control'].get('cost', 0):,.2f} | Clicks {ads_group_stats['test']['Control'].get('clicks', 0):,} | Impressions {ads_group_stats['test']['Control'].get('impressions', 0):,} | ROAS {ads_group_stats['test']['Control'].get('roas', 0):.2f}x
    Test:    Cost ${ads_group_stats['test']['Test'].get('cost', 0):,.2f} | Clicks {ads_group_stats['test']['Test'].get('clicks', 0):,} | Impressions {ads_group_stats['test']['Test'].get('impressions', 0):,} | ROAS {ads_group_stats['test']['Test'].get('roas', 0):.2f}x

STATISTICAL SIGNIFICANCE (TEST PERIOD)
======================================
{significance_section}

BAYESIAN SUMMARY (TEST PERIOD)
==============================
{bayesian_section}

{campaign_section}

{additional_metrics_section}

MARGIN OF ERROR (95% Confidence Interval)
Control Group:
  • Revenue MOE: ±${control_revenue_ci:,.0f}
  • Purchases MOE: ±{control_purchase_ci:,.0f}

Test Group:
  • Revenue MOE: ±${test_revenue_ci:,.0f}
  • Purchases MOE: ±{test_purchase_ci:,.0f}

SEASONALITY ANALYSIS
{('Seasonality adjustment applied to normalize baseline and test periods for fair comparison.' if seasonality_applied else 'Seasonality analysis: Not available or not needed.')}
{seasonality_text}

KEY INSIGHTS
============

1. Split Quality: Achieved {balance_score:.2f}% balance score with {revenue_diff:.2f}% revenue difference and {purch_diff:.2f}% purchase difference.

2. Control Group Trend: The control group showed {control_revenue_lift:+.2f}% daily-rate revenue change and {control_purchase_lift:+.2f}% daily-rate purchase change during the test period vs baseline (normalised for {_baseline_days}-day baseline vs {_test_days_cnt}-day test window).

3. Test Group Performance: The test group showed {test_revenue_lift:+.2f}% daily-rate revenue change and {test_purchase_lift:+.2f}% daily-rate purchase change during the test period vs baseline.

4. Relative Performance: The test group performed {test_revenue_lift - control_revenue_lift:+.2f}% relatively for revenue and {test_purchase_lift - control_purchase_lift:+.2f}% relatively for purchases compared to control (daily-rate basis).

4b. Google Ads (Direct API): Control group spent ${ads_group_stats['test']['Control'].get('cost', 0):,.2f} and Test group spent ${ads_group_stats['test']['Test'].get('cost', 0):,.2f} during the test period. Control ROAS: {ads_group_stats['test']['Control'].get('roas', 0):.2f}x, Test ROAS: {ads_group_stats['test']['Test'].get('roas', 0):.2f}x.

{shopping_insight_line}

RECOMMENDATIONS
===============

1. The {split_kind.lower()} split is {'EXCELLENT' if balance_score >= 95 else 'GOOD' if balance_score >= 90 else 'ACCEPTABLE'} quality and ready for testing.
2. Monitor the test for at least 4-8 weeks to ensure statistical significance.
3. Review visualizations to assess performance trajectories.
4. Cross-validate with Google Ads data for consistency.
5. Consider external factors that may influence results (seasonality, promotions, etc.).

================================================================================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: {split_dimension_label} ({split_description})
================================================================================
"""
        
        report_path = os.path.join(reports_dir, f"{client_slug}_UNIFIED_REPORT_{timestamp}.txt")
        with open(report_path, 'w') as f:
            f.write(report_content)
        
        print(f"    ✓ Report saved")
        print(f"\n✓ {client_name} COMPLETED successfully!")
        print(f"  Balance Score: {balance_score:.2f}%")
        elapsed_seconds = (datetime.now() - client_start_time).total_seconds()
        print(f"  Time taken: {elapsed_seconds:.1f}s\n")

        # Optional Slack notification
        try:
            slack_destination = None
            if isinstance(client_info, dict):
                slack_destination = client_info.get("slack_channel") or None
            if send_slack_update:
                headline = f"*{client_name} | Product Feed Title Test*"
                summary_lines = [
                    f"Balance Score {balance_score:.2f}% (ΔRev {revenue_diff:.2f}%, ΔPurch {purch_diff:.2f}%)",
                    f"Revenue Lift: Control {control_revenue_lift:+.2f}% · Test {test_revenue_lift:+.2f}% "
                    f"(Δ {test_revenue_lift - control_revenue_lift:+.2f}%)",
                    f"Purchases Lift: Control {control_purchase_lift:+.2f}% · Test {test_purchase_lift:+.2f}% "
                    f"(Δ {test_purchase_lift - control_purchase_lift:+.2f}%)",
                ]

                if excluded_products_list:
                    summary_lines.append(
                        f"Outliers removed: {len(excluded_products_list)} "
                        f"(−${excluded_revenue_total:,.0f} revenue, −{excluded_purchases_total:,.0f} {entity_plural})"
                    )

                if revenue_p_value is not None and not np.isnan(revenue_p_value):
                    rev_direction = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
                    rev_status = "SIGNIFICANT" if revenue_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Revenue t-test: p={revenue_p_value:.4f} ({rev_status}, {rev_direction})"
                    )
                if purchase_p_value is not None and not np.isnan(purchase_p_value):
                    pur_direction = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
                    pur_status = "SIGNIFICANT" if purchase_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Purchases t-test: p={purchase_p_value:.4f} ({pur_status}, {pur_direction})"
                    )

                revenue_bayes_prob_val = locals().get("revenue_bayes_prob")
                revenue_bayes_sig_val = locals().get("revenue_bayes_significant")
                revenue_bayes_dir_val = locals().get("revenue_bayes_direction")
                revenue_bayes_ci_lower_val = locals().get("revenue_bayes_ci_lower")
                revenue_bayes_ci_upper_val = locals().get("revenue_bayes_ci_upper")

                if revenue_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if revenue_bayes_sig_val else "ns"
                    bayes_direction = revenue_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (revenue_bayes_ci_lower_val, revenue_bayes_ci_upper_val):
                        ci_text = (
                            f" [${revenue_bayes_ci_lower_val:,.2f}, ${revenue_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Revenue Bayesian: P(Test>Control)={revenue_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                purchases_bayes_prob_val = locals().get("purchases_bayes_prob")
                purchases_bayes_sig_val = locals().get("purchases_bayes_significant")
                purchases_bayes_dir_val = locals().get("purchases_bayes_direction")
                purchases_bayes_ci_lower_val = locals().get("purchases_bayes_ci_lower")
                purchases_bayes_ci_upper_val = locals().get("purchases_bayes_ci_upper")

                if purchases_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if purchases_bayes_sig_val else "ns"
                    bayes_direction = purchases_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (purchases_bayes_ci_lower_val, purchases_bayes_ci_upper_val):
                        ci_text = (
                            f" [{purchases_bayes_ci_lower_val:,.2f}, {purchases_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Purchases Bayesian: P(Test>Control)={purchases_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                highlight_metrics = ("purchaseRevenue", "itemsPurchased", "itemRevenue")
                for metric_name in highlight_metrics:
                    metric_data = additional_metrics_summary.get(metric_name)
                    if not metric_data:
                        continue
                    label = ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name)
                    baseline_fmt = format_additional_metric(metric_name, metric_data["baseline"])
                    test_fmt = format_additional_metric(metric_name, metric_data["test"])
                    if metric_data["diff_pct"] is not None:
                        delta_fmt = f"{metric_data['diff_pct']:+.1f}%"
                    else:
                        delta_fmt = format_additional_metric(metric_name, metric_data["diff"])
                    summary_lines.append(f"{label}: {baseline_fmt} → {test_fmt} ({delta_fmt})")

                plot_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                generated_plots = []

                metrics_to_plot = [
                    "advertiserAdImpressions",
                    "advertiserAdClicks",
                    "advertiserAdCost",
                    "sessionKeyEventRate:purchase",
                    "purchaseRevenue",
                    "returnOnAdSpend",
                    "itemsPurchased",
                    "itemRevenue",
                ]

                def _plot_value(metric_name, value):
                    if value is None:
                        return 0.0
                    fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name)
                    if fmt_type == "percent":
                        return value * 100
                    return value

                def _y_label(metric_name):
                    fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name)
                    if fmt_type == "currency":
                        return "Value ($)"
                    if fmt_type == "percent":
                        return "Percent (%)"
                    if fmt_type == "ratio":
                        return "Ratio (x)"
                    return "Value"

                summary_fig, summary_axes = plt.subplots(4, 2, figsize=(18, 16))
                for idx, metric_name in enumerate(metrics_to_plot):
                    ax = summary_axes[idx // 2][idx % 2]
                    baseline_val = (baseline_additional_metrics or {}).get(metric_name, 0.0)
                    test_val = (test_additional_metrics or {}).get(metric_name, 0.0)
                    plot_baseline = _plot_value(metric_name, baseline_val)
                    plot_test = _plot_value(metric_name, test_val)

                    if plot_baseline == 0 and plot_test == 0:
                        ax.text(0.5, 0.5, 'No data available', ha='center', va='center')
                        ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name))
                        ax.axis('off')
                        continue

                    bars = ax.bar(
                        ['Baseline', 'Test'],
                        [plot_baseline, plot_test],
                        color=['#1f77b4', '#ff7f0e'],
                        alpha=0.8
                    )
                    ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name), fontsize=12, fontweight='bold')
                    ax.set_ylabel(_y_label(metric_name))
                    ax.grid(True, axis='y', alpha=0.2)
                    for bar, val, raw_val in zip(bars, [plot_baseline, plot_test], [baseline_val, test_val]):
                        height = bar.get_height()
                        label = format_additional_metric(metric_name, raw_val)
                        ax.text(bar.get_x() + bar.get_width() / 2, height, label, ha='center', va='bottom', fontsize=9)

                summary_fig.tight_layout()
                summary_plot_path = Path(plots_dir) / f"{client_slug}_METRIC_SUMMARY_{plot_timestamp}.png"
                summary_fig.savefig(summary_plot_path, dpi=200, bbox_inches='tight')
                plt.close(summary_fig)
                generated_plots.append(summary_plot_path)

                timeseries_fig, timeseries_axes = plt.subplots(4, 2, figsize=(18, 16))
                for idx, metric_name in enumerate(metrics_to_plot):
                    ax = timeseries_axes[idx // 2][idx % 2]
                    baseline_series = (baseline_additional_daily or {}).get(metric_name)
                    test_series = (test_additional_daily or {}).get(metric_name)

                    plotted_any = False
                    if baseline_series and baseline_series.get("dates"):
                        baseline_dates = pd.to_datetime(baseline_series["dates"])
                        baseline_values = [_plot_value(metric_name, v) for v in baseline_series["values"]]
                        ax.plot(baseline_dates, baseline_values, label='Baseline', color='#1f77b4')
                        plotted_any = True
                    if test_series and test_series.get("dates"):
                        test_dates = pd.to_datetime(test_series["dates"])
                        test_values = [_plot_value(metric_name, v) for v in test_series["values"]]
                        ax.plot(test_dates, test_values, label='Test', color='#ff7f0e')
                        plotted_any = True

                    ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name), fontsize=12, fontweight='bold')
                    ax.set_ylabel(_y_label(metric_name))
                    ax.set_xlabel('Date')
                    ax.grid(True, alpha=0.3)
                    ax.tick_params(axis='x', rotation=45)
                    if plotted_any:
                        ax.legend()
                    else:
                        ax.text(0.5, 0.5, 'No data available', ha='center', va='center')

                timeseries_fig.tight_layout()
                timeseries_plot_path = Path(plots_dir) / f"{client_slug}_METRIC_TIMESERIES_{plot_timestamp}.png"
                timeseries_fig.savefig(timeseries_plot_path, dpi=200, bbox_inches='tight')
                plt.close(timeseries_fig)
                generated_plots.append(timeseries_plot_path)

                if generated_plots:
                    print(f"    ✓ Saved {len(generated_plots)} plot(s) to {plots_dir}")
                else:
                    print("    ⚠️ No plots generated (insufficient data)")

                plot_candidates = sorted(
                    Path(plots_dir).glob("*.png"), key=os.path.getmtime, reverse=True
                )

                attachments = []
                attachments.extend(plot_candidates[:2])
                attachments.append(Path(report_path))
                attachments = [path for path in attachments if path and path.exists()]

                send_slack_update(
                    header=headline,
                    details=summary_lines,
                    channel=slack_destination,
                    file_paths=attachments,
                )
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Slack notification failed: {exc}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ ERROR processing {client_name}: {str(e)}\n")
        return False

##############################################################################
# MAIN EXECUTION
##############################################################################

class _Tee:
    """Write to both console and a file (run log)."""
    def __init__(self, file_handle, stream):
        self.file = file_handle
        self.stream = stream
    def write(self, data):
        self.stream.write(data)
        if self.file:
            self.file.write(data)
            self.file.flush()
    def flush(self):
        self.stream.flush()
        if self.file:
            self.file.flush()


if __name__ == "__main__":
    _base_dir = r"C:\Users\User\Documents\GeoStatbidPython"
    _log_dir = os.path.join(_base_dir, "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _log_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    _script_name = os.path.splitext(os.path.basename(__file__))[0]
    _log_path = os.path.join(_log_dir, f"{_script_name}_{_log_ts}.txt")
    _log_file = open(_log_path, "w", encoding="utf-8")
    _log_file.write(f"Run log: {_script_name}\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    _log_file.flush()
    _stdout_orig = sys.stdout
    _stderr_orig = sys.stderr
    sys.stdout = _Tee(_log_file, _stdout_orig)
    sys.stderr = _Tee(_log_file, _stderr_orig)
    try:
        overall_start = datetime.now()

        print("\n" + "="*80)
        print("BATCH PROCESSING: ALL 28 GA4 CLIENTS")
        print("="*80)
        print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
        print(f"Total clients: {len(CLIENTS)}\n")

        print("Authenticating with GA4 API...")
        client = ga4_authenticate()
        print("✓ Authentication successful\n")

        successful = 0
        failed = 0

        for idx, client_info in enumerate(CLIENTS, 1):
            if process_client(client_info, idx, len(CLIENTS), client):
                successful += 1
            else:
                failed += 1

        overall_end = datetime.now()
        elapsed_time = (overall_end - overall_start).total_seconds()

        print("\n" + "="*80)
        print("BATCH PROCESSING COMPLETE")
        print("="*80)
        print(f"Total time: {elapsed_time:.1f} seconds ({elapsed_time/60:.1f} minutes)")
        print(f"Successful: {successful}/{len(CLIENTS)}")
        print(f"Failed: {failed}/{len(CLIENTS)}")
        print(f"Success rate: {(successful/len(CLIENTS)*100):.1f}%")

        try:
            from CREATE_CLIENT_SUMMARIES import generate_client_summaries

            print("\nRegenerating client summaries...")
            summary_result = generate_client_summaries(verbose=False)
            print(f"✓ Client summaries refreshed in: {summary_result.get('summaries_dir')}")
            if summary_result.get("csv_path"):
                print(f"  Summary CSV: {summary_result['csv_path']}")
            if summary_result.get("table_image_path"):
                print(f"  Table image: {summary_result['table_image_path']}")
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Unable to refresh client summaries automatically: {exc}")

        print("\nAll reports saved in: C:\\Users\\User\\Documents\\GeoStatbidPython\\")
        print("Each client has its own folder: [CLIENTNAME]_report/\n")
    finally:
        sys.stdout = _stdout_orig
        sys.stderr = _stderr_orig
        _log_file.write("\n[Run log closed.]\n")
        _log_file.close()
        print(f"Run log saved: {_log_path}")

