"""
N-grams / Search Term Performance Modeling (Expected CR vs. Intent).

Standalone script: gathers its own data (no dependency on WastedSpend or others).
Gathers:
  - Search term report (search_term_view): query, campaign, date, metrics (incl. Conversion Value).
  - Shopping performance (shopping_performance_view): product_item_id, brand, title, category L1, metrics (2nd extract; EDA + snapshot).
  - Campaign list (campaign.id, campaign.name) SEARCH reference.
Derives:
  - Brand vs Non-Brand: Brand = client name (case-insensitive) appears in search term.
  - N-gram length: exact word count per row (1-word, 2-word, …, N-word).
  - Segment by campaign: Campaign Name (+ ID) — no category mapping CSV.
Uses same auth as WastedSpend (google-ads.yaml). Writes EDA to results/Ngrams/Reports.
"""

from __future__ import annotations

import html as html_module
import json
import math
import pickle
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import requests
import yaml

# -----------------------------------------------------------------------------
# Paths and constants
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"

CHUNK_DAYS_SEARCH_TERM = 14

REPORTS_DIR = BASE_DIR / "results" / "Ngrams" / "Reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOTS_DIR = BASE_DIR / "data" / "Ngrams_Snapshots"
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)

# Date presets (days). End date = yesterday (exclude today for conversion lag).
DATE_PRESETS = (7, 30, 90, 365)
DEFAULT_PRESET_DAYS = 90

# Key Analysis Questions (project requirement)
KEY_ANALYSIS_QUESTIONS = [
    "Q1. Baseline Modeling: Can we establish a \"Normal\" CR range for Non-Brand terms within specific campaigns and N-gram lengths, adjusted by the specific Site's average performance?",
    "Q2. Brand Benchmarking: What is the specific CR delta between Brand and Non-Brand for these campaigns?",
    "Q3. The \"Profitability Shield\": At what point does a low-CR term remain viable because of a low CPC (maintaining Target COS)?",
    "Q4. Statistical Volatility: Is the variance in CR low enough that we can automate a \"Hard Fail\" flag using a data-driven minimum click count from a p<0.05 (one-sided) sample-size rule?",
]
DELIVERABLES = [
    "D1. The Baseline Matrix: A multi-dimensional table of Expected CRs (Site × Campaign × N-gram Length).",
    "D2. The Outlier Logic: A recommendation on the \"Sensitivity Slider\"—defining the statistical cutoff where a term moves from \"subtle performance\" to a \"documented hard-fail.\"",
]

# Q3 Multivariate Target COS (Phases 1–3): only reliable Multi models
MIN_ROWS_MULTIVARIATE = 30
HOLDOUT_R2_THRESHOLD = 0.30
OVERFITTING_DELTA_THRESHOLD = 0.30
# Segment key for Q3 multivariate ↔ Q3 table join (Campaign ID + N-gram label)
SEG_KEY_SEP = "\u241f"

# Q4: Min clicks per segment — sample size for one-sided binomial test (normal approx.), α=0.05, 80% power,
# to detect true CR at (MDE_RELATIVE × segment baseline). Data-driven from each segment's Expected CR.
Q4_ALPHA_ONE_SIDED = 0.05
Q4_POWER = 0.80
Q4_Z_ALPHA = 1.6448536269514722  # Φ^{-1}(1 - α) for one-sided α=0.05
Q4_Z_BETA = 0.8416212335729143  # Φ^{-1}(power) for 80% power
Q4_MDE_RELATIVE = 0.5  # alternative true CR = this × baseline p0 (e.g. 50% drop); tune if needed


def _ngram_sort_key(lab: Any) -> int:
    """Sort N-gram labels like '4-word' by word count."""
    m = re.match(r"^(\d+)-word$", str(lab).strip())
    return int(m.group(1)) if m else 9999


def _trunc(s: Any, w: int = 36) -> str:
    t = str(s) if s is not None else ""
    return (t[: w - 1] + "\u2026") if len(t) > w else t

try:
    from sklearn.linear_model import Ridge, LinearRegression, Lasso
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import r2_score
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


def _load_client_ids() -> Dict[str, str]:
    """Return name -> customer_id (10-digit, no dashes). Same source as WastedSpendApp."""
    try:
        from ALLCLIENTS import CLIENTS_LIST as ALL_CLIENTS_LIST
        out = {}
        for item in (ALL_CLIENTS_LIST or []):
            name = (item or {}).get("name")
            cid = (item or {}).get("customer_id")
            if name and cid:
                out[name] = str(cid).replace("-", "").strip()
        if out:
            return out
    except Exception:
        pass
    return {
        "Microscope": "1317845210",
        "Simply Seattle": "2230355745",
        "Grovemade": "7628371067",
        "HockeyMonkey": "8349021709",
        "GoalieMonkey": "6278923025",
        "BaseballMonkey": "8050129282",
        "LacrosseMonkey": "8730313021",
        "HockeyMonkey CA": "7378211911",
        "Dungarees": "7768735979",
        "TackleDirect": "2535347594",
        "Outdoor Research": "3071397038",
        "RoyalSwimmingPools.com": "9744442392",
        "Skid Steer Solutions": "5299282160",
        "MojoMotoSport": "4627964051",
        "People's Choice Beef Jerky": "9100328406",
        "Weaver Leather Supply": "4247630085",
        "123Inkjets.com": "2601934797",
        "QuickShipToner.com": "8793810935",
        "orchardvalleysupply.com": "4656339546",
        "Chantelle US": "7815676732",
        "ScaffoldMart": "3672071092",
        "Daniel House Club": "8879181709",
        "Revo": "4680780528",
        "Taylor Toolworks": "1908446271",
        "Weaver Livestock": "4247630085",
        "Weaver Equine": "4247630085",
        "LocalMonkey": "1038901390",
        "MyBinding": "2153825540",
    }


CLIENT_IDS = _load_client_ids()


def get_date_range_from_preset(preset_days: int) -> Tuple[date, date]:
    """End = yesterday, start = end - (preset_days - 1). Same logic as WastedSpendApp."""
    end = date.today() - timedelta(days=1)
    start = end - timedelta(days=preset_days - 1)
    return start, end


def _parse_args() -> Tuple[Optional[str], Optional[int]]:
    """Parse argv: first non-flag = client name or customer_id, second = preset_days. Strips --*."""
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    client_or_id = argv[0] if len(argv) > 0 else None
    preset = None
    if len(argv) > 1:
        try:
            preset = int(argv[1])
        except ValueError:
            preset = None
    return client_or_id, preset


def _interactive_client_menu() -> Tuple[Optional[str], int]:
    """Print numbered client list; return (customer_id_or_name, default_preset). 0 = exit -> (None, 30)."""
    names = sorted(CLIENT_IDS.keys())
    print("\n--- Client selection ---")
    for i, name in enumerate(names, 1):
        print(f"  {i}. {name}")
    print("  0. Exit")
    print("  Or enter a custom customer ID (10 digits).")
    raw = input("Choice [number or ID]: ").strip()
    if raw == "0":
        return None, DEFAULT_PRESET_DAYS
    if raw.isdigit() and len(raw) == 10:
        return raw, DEFAULT_PRESET_DAYS
    try:
        idx = int(raw)
        if 1 <= idx <= len(names):
            return names[idx - 1], DEFAULT_PRESET_DAYS
    except ValueError:
        pass
    return raw or None, DEFAULT_PRESET_DAYS


def _interactive_preset_menu(default_preset: int) -> int:
    """Ask for preset days (7/30/90/365). Returns chosen days."""
    print("\n--- Date range (preset days) ---")
    opts = "/".join(str(p) for p in DATE_PRESETS)
    raw = input(f"Preset days ({opts}) [{default_preset}]: ").strip()
    if not raw:
        return default_preset
    try:
        d = int(raw)
        if d in DATE_PRESETS:
            return d
    except ValueError:
        pass
    return default_preset


def _resolve_customer_id(customer_id_or_name: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolve to 10-digit ID (with dashes) and client label.
    Returns (customer_id_with_dashes, client_label) or (None, None).
    """
    if not customer_id_or_name:
        return None, None
    raw = str(customer_id_or_name).strip().replace("-", "")
    if raw in CLIENT_IDS.values():
        label = next((n for n, c in CLIENT_IDS.items() if c == raw), raw)
        return f"{raw[:3]}-{raw[3:6]}-{raw[6:]}", label
    if customer_id_or_name in CLIENT_IDS:
        cid = CLIENT_IDS[customer_id_or_name]
        return f"{cid[:3]}-{cid[3:6]}-{cid[6:]}", customer_id_or_name
    if len(raw) == 10 and raw.isdigit():
        return f"{raw[:3]}-{raw[3:6]}-{raw[6:]}", raw
    return None, None


def load_oauth_config() -> Dict[str, str]:
    """Load google-ads.yaml for API access."""
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {CONFIG_PATH}")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    if not config:
        raise RuntimeError("google-ads.yaml is empty or invalid")
    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    client_id = ads.get("client_id") or config.get("client_id")
    client_secret = ads.get("client_secret") or config.get("client_secret")
    if not developer_token:
        raise RuntimeError("google-ads.yaml missing developer_token")
    if not refresh_token or "NEED_TO_RUN" in str(refresh_token).upper():
        raise RuntimeError("google-ads.yaml missing valid refresh_token")
    if not client_id or not client_secret:
        raise RuntimeError("google-ads.yaml missing client_id or client_secret")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token using refresh token."""
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    resp = requests.post(TOKEN_URL, data=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


def _ads_headers(config: Dict[str, str], access_token: str) -> Dict[str, str]:
    h = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        h["login-customer-id"] = str(config.get("login_customer_id", "") or "").replace("-", "")
    return h


def _ads_search(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    query: str,
    page_token: Optional[str] = None,
    timeout_sec: int = 120,
    max_retries: int = 6,
) -> Tuple[Optional[requests.Response], Optional[str]]:
    """POST GAQL to googleAds:search (paginated). Returns (response, None) or (None, error_msg)."""
    cid = (customer_id or "").replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:search"
    headers = _ads_headers(config, access_token)
    payload: Dict[str, Any] = {"query": query}
    if page_token:
        payload["pageToken"] = page_token
    last = None
    last_exc: Optional[str] = None
    for attempt in range(max_retries):
        try:
            last = requests.post(url, json=payload, headers=headers, timeout=timeout_sec)
        except Exception as e:
            last_exc = str(e)
            last = None
            if attempt < max_retries - 1:
                time.sleep(5 + 2 * (2 ** attempt))
            continue
        if last and last.status_code in (500, 503) and attempt < max_retries - 1:
            time.sleep(5 + 2 * (2 ** attempt))
            continue
        break
    if last is None:
        return None, last_exc or "Request failed"
    if last.status_code != 200:
        return None, f"HTTP {last.status_code}: {last.text[:500]}"
    return last, None


def _parse_micros(v: Any) -> int:
    """Parse cost_micros from API response."""
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str) and v.isdigit():
        return int(v)
    return 0


def _parse_float(v: Any) -> float:
    """Parse float from API response."""
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            return 0.0
    return 0.0


# -----------------------------------------------------------------------------
# Data gathering: search terms
# -----------------------------------------------------------------------------
def fetch_search_terms(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch search_term_view: search term, campaign, date, metrics.
    Chunked by CHUNK_DAYS_SEARCH_TERM. Returns (df, error_message or None).
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS_SEARCH_TERM), end_date)
        q = f"""
        SELECT
            search_term_view.search_term,
            campaign.name,
            campaign.id,
            segments.date,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM search_term_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                stv = x.get("searchTermView", {}) or x.get("search_term_view", {})
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Search Term": (stv.get("searchTerm") or stv.get("search_term") or "").strip(),
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


# -----------------------------------------------------------------------------
# Data gathering: campaigns (for category mapping join)
# -----------------------------------------------------------------------------
def fetch_campaigns(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch campaign.id and campaign.name for all campaigns (active and removed).
    Used to join category from mapping/labels later. Returns (df, error_message or None).
    """
    cid = customer_id.replace("-", "")
    q = """
    SELECT
        campaign.id,
        campaign.name,
        campaign.status
    FROM campaign
    WHERE campaign.advertising_channel_type = 'SEARCH'
    """
    rows: List[Dict[str, Any]] = []
    page_token: Optional[str] = None
    while True:
        resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
        if err:
            return pd.DataFrame(), err
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"JSON parse: {e}"
        for x in data.get("results", []):
            camp = x.get("campaign", {})
            cid_val = camp.get("id", "")
            if cid_val:
                rows.append({
                    "Campaign ID": str(cid_val),
                    "Campaign Name": camp.get("name", ""),
                    "Campaign Status": camp.get("status", ""),
                })
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return pd.DataFrame(rows), None


def _shopping_perf_row(camp: Dict, seg: Dict, m: Dict, include_cat_l1: bool) -> Dict[str, Any]:
    cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
    pid = seg.get("productItemId") or seg.get("product_item_id")
    out: Dict[str, Any] = {
        "Campaign ID": str(camp.get("id", "") or ""),
        "Campaign Name": camp.get("name", "") or "",
        "Date": seg.get("date", ""),
        "Product Item ID": str(pid).strip() if pid is not None else "",
        "Product Brand": str(seg.get("productBrand") or seg.get("product_brand") or "").strip(),
        "Product Title": str(seg.get("productTitle") or seg.get("product_title") or "").strip(),
        "Impressions": int(m.get("impressions", 0) or 0),
        "Clicks": int(m.get("clicks", 0) or 0),
        "Conversions": _parse_float(m.get("conversions", 0)),
        "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
        "Cost (USD)": cost_micros / 1_000_000.0,
    }
    if include_cat_l1:
        out["Product Category L1"] = str(
            seg.get("productCategoryLevel1") or seg.get("product_category_level1") or ""
        ).strip()
    else:
        out["Product Category L1"] = ""
    return out


def fetch_shopping_performance(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch shopping_performance_view: campaign × date × product_item_id (+ brand, title, category L1 if API allows).
    Grain differs from search_term_view — use for GMC join / category exploration.
    """
    cid = customer_id.replace("-", "")
    last_err: Optional[str] = None
    for include_l1 in (True, False):
        rows: List[Dict[str, Any]] = []
        cat_line = "            segments.product_category_level1,\n" if include_l1 else ""
        failed = False
        d = start_date
        while d <= end_date:
            c_end = min(d + timedelta(days=CHUNK_DAYS_SEARCH_TERM), end_date)
            q = f"""
        SELECT
            campaign.id,
            campaign.name,
            segments.date,
            segments.product_item_id,
            segments.product_brand,
            segments.product_title,
{cat_line}            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
        """
            page_token: Optional[str] = None
            while True:
                resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
                if err:
                    last_err = err
                    failed = True
                    break
                try:
                    data = resp.json()
                except Exception as e:
                    last_err = f"JSON parse: {e}"
                    failed = True
                    break
                for x in data.get("results", []):
                    camp = x.get("campaign", {})
                    seg = x.get("segments", {}) or {}
                    m = x.get("metrics", {})
                    rows.append(_shopping_perf_row(camp, seg, m, include_l1))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
            if failed:
                break
            d = c_end + timedelta(days=1)
        if not failed:
            df = pd.DataFrame(rows)
            if not df.empty:
                df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
            return df, None
    return pd.DataFrame(), last_err or "shopping_performance_view failed"


# -----------------------------------------------------------------------------
# Gather all data for one client
# -----------------------------------------------------------------------------
def gather_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
    fetch_campaigns_list: bool = True,
) -> Dict[str, Any]:
    """
    Fetch search terms, shopping_performance_view, and optionally campaigns.
    Returns dict with search_terms_df, shopping_performance_df, campaigns_df, errors.
    """
    out: Dict[str, Any] = {
        "search_terms_df": pd.DataFrame(),
        "shopping_performance_df": pd.DataFrame(),
        "campaigns_df": pd.DataFrame(),
        "client_label": client_label,
        "customer_id": customer_id,
        "start_date": start_date,
        "end_date": end_date,
        "errors": {"search_terms": None, "shopping_performance": None, "campaigns": None},
    }
    nsteps = 2 if fetch_campaigns_list else 1
    print(f"  [1/{nsteps}] Fetching search_term_view...")
    df_st, err_st = fetch_search_terms(customer_id, config, access_token, start_date, end_date)
    out["search_terms_df"] = df_st
    out["errors"]["search_terms"] = err_st
    if err_st:
        print(f"       Error: {err_st}")
    else:
        print(f"       Rows: {len(df_st):,}")
    # Disabled for now (large pull): shopping_performance_view
    # print("  [2/3] Fetching shopping_performance_view (product_item_id + category segments)...")
    # df_shop, err_shop = fetch_shopping_performance(customer_id, config, access_token, start_date, end_date)
    # out["shopping_performance_df"] = df_shop
    # out["errors"]["shopping_performance"] = err_shop
    # if err_shop:
    #     print(f"       Error: {err_shop}")
    # else:
    #     print(f"       Rows: {len(df_shop):,}")
    out["shopping_performance_df"] = pd.DataFrame()
    out["errors"]["shopping_performance"] = "skipped"
    if fetch_campaigns_list:
        print("  [2/2] Fetching campaigns (SEARCH)...")
        df_camp, err_camp = fetch_campaigns(customer_id, config, access_token)
        out["campaigns_df"] = df_camp
        out["errors"]["campaigns"] = err_camp
        if err_camp:
            print(f"       Error: {err_camp}")
        else:
            print(f"       Rows: {len(df_camp):,}")
    return out


def add_derived_columns(data: Dict[str, Any], client_label: str) -> None:
    """
    Add Brand vs Non-Brand and N-gram length to search_terms_df (in place).
    Brand = client name (case-insensitive) appears in the search term.
    N-gram = exact word count per query (1-word, 2-word, …).
    """
    df = data.get("search_terms_df")
    if not isinstance(df, pd.DataFrame) or df.empty:
        return
    if "Search Term" not in df.columns:
        return
    term_series = df["Search Term"].fillna("").astype(str).str.strip()
    term_lower = term_series.str.lower()
    client = (client_label or "").strip()
    client_lower = client.lower()
    if client_lower:
        data["search_terms_df"]["Is_Brand"] = term_lower.str.contains(client_lower, regex=False)
    else:
        data["search_terms_df"]["Is_Brand"] = False
    wc = term_series.str.split().str.len().fillna(0).astype(int)
    # Exact word count; empty query treated as 1 word for stable bucketing
    data["search_terms_df"]["Ngram_Length"] = wc.clip(lower=1)
    data["search_terms_df"]["Ngram_Label"] = data["search_terms_df"]["Ngram_Length"].astype(str) + "-word"


def assign_campaign_segment(data: Dict[str, Any]) -> None:
    """
    Set Campaign (display name) per row from Campaign Name for segmentation
    (baseline matrix = Site × Campaign × N-gram). Uses Campaign ID in groupbys elsewhere.
    """
    df_st = data.get("search_terms_df")
    if not isinstance(df_st, pd.DataFrame) or df_st.empty:
        return
    df_st.drop(columns=["Category", "Campaign"], errors="ignore", inplace=True)
    if "Campaign ID" in df_st.columns:
        df_st["Campaign ID"] = df_st["Campaign ID"].astype(str).str.strip()
        df_st.loc[df_st["Campaign ID"].isin(["", "nan", "None"]), "Campaign ID"] = "(no id)"
    else:
        df_st["Campaign ID"] = "(no id)"
    if "Campaign Name" not in df_st.columns:
        df_st["Campaign"] = "(No campaign name)"
        return
    s = df_st["Campaign Name"].fillna("").astype(str).str.strip()
    df_st["Campaign"] = s.where(s != "", "(No campaign name)")


def save_gathered_data(data: Dict[str, Any], client_label: str) -> Path:
    """Save gathered data to a pickle file. Returns path to .pkl."""
    data = dict(data)
    data["client_label"] = client_label
    start_date = data.get("start_date")
    end_date = data.get("end_date")
    if not start_date or not end_date:
        raise ValueError("data must contain start_date and end_date")
    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    stem = f"Ngrams_Data_{safe}_{start_date}_{end_date}_{ts}"
    pkl_path = SNAPSHOTS_DIR / f"{stem}.pkl"
    meta_path = SNAPSHOTS_DIR / f"{stem}.json"
    with open(pkl_path, "wb") as f:
        pickle.dump(data, f)
    meta = {
        "client_label": client_label,
        "customer_id": data.get("customer_id", ""),
        "start_date": str(start_date),
        "end_date": str(end_date),
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return pkl_path


# -----------------------------------------------------------------------------
# Q3: Multivariate Target COS — Phase 1 (segment × time), Phase 2 (model + reliability), Phase 3 (Target COS per segment)
# -----------------------------------------------------------------------------
def build_segment_time_table(data: Dict[str, Any]) -> pd.DataFrame:
    """
    Phase 1.1: Build segment × time table from search_terms_df.
    Aggregate by Date and segment (Campaign ID, Campaign, Ngram_Label). One row per (segment, date).
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    required = [
        "Campaign ID", "Campaign", "Ngram_Label", "Date",
        "Cost (USD)", "Conversion Value (USD)", "Clicks", "Conversions", "Impressions",
    ]
    if not all(c in df.columns for c in required) or df.empty:
        return pd.DataFrame()

    agg = df.groupby(["Campaign ID", "Campaign", "Ngram_Label", "Date"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversion Value (USD)": "sum",
        "Clicks": "sum",
        "Conversions": "sum",
        "Impressions": "sum",
    })
    agg["Segment"] = agg["Campaign ID"].astype(str) + SEG_KEY_SEP + agg["Ngram_Label"].astype(str)
    dt = pd.to_datetime(agg["Date"], errors="coerce")
    agg["month"] = dt.dt.month.fillna(0).astype(int)
    agg["dayofweek"] = dt.dt.dayofweek.fillna(0).astype(int)
    agg["year"] = dt.dt.year.fillna(0).astype(int)
    return agg


def prepare_multivariate_xy(segment_time_df: pd.DataFrame) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], List[str], Optional[np.ndarray], Optional[pd.DataFrame]]:
    """
    Phase 2.1: Build design matrix X and target y for Multivariate model.
    Returns (X, y, feature_names, dates, df_meta). y = Conversion Value (USD).
    """
    if segment_time_df is None or segment_time_df.empty or len(segment_time_df) < MIN_ROWS_MULTIVARIATE:
        return None, None, [], None, None

    df = segment_time_df.copy()
    target_col = "Conversion Value (USD)"
    df[target_col] = pd.to_numeric(df[target_col], errors="coerce")
    df = df[df[target_col].notna() & (df[target_col] > 0)]
    if len(df) < MIN_ROWS_MULTIVARIATE:
        return None, None, [], None, None

    numeric_cols = ["Cost (USD)", "Clicks", "Impressions", "Conversions", "month", "dayofweek", "year"]
    X_num = df[numeric_cols].astype(float).fillna(0)

    cat_cols = ["Campaign", "Ngram_Label"]
    X_cat_list = []
    for col in cat_cols:
        if col not in df.columns:
            continue
        s = df[col].astype(str).fillna("other")
        top = s.value_counts().head(25).index.tolist()
        s_lim = s.where(s.isin(top), "other")
        dummies = pd.get_dummies(s_lim, prefix=col, drop_first=True)
        X_cat_list.append(dummies)
    if X_cat_list:
        X_cat = pd.concat(X_cat_list, axis=1)
    else:
        X_cat = pd.DataFrame(index=df.index)

    X_all = pd.concat([X_num, X_cat], axis=1)
    zero_var = [c for c in X_all.columns if X_all[c].nunique() <= 1]
    if zero_var:
        X_all = X_all.drop(columns=zero_var)
    if X_all.empty:
        return None, None, [], None, None

    X = X_all.values.astype(float)
    y = df[target_col].values.astype(float)
    feature_names = list(X_all.columns)
    dates = pd.to_datetime(df["Date"], errors="coerce").values if "Date" in df.columns else None
    df_meta = df[["Segment", "Cost (USD)"]].copy()
    df_meta.columns = ["Segment", "Cost"]
    return X, y, feature_names, dates, df_meta


def test_multivariate_models_ngrams(
    X: np.ndarray,
    y: np.ndarray,
    feature_names: List[str],
    dates: Optional[np.ndarray] = None,
    random_state: int = 42,
) -> Optional[Dict[str, Any]]:
    """
    Phase 2.2: Fit Multivariate models, select best by holdout R².
    Phase 2.3: Mark reliable if holdout R² >= threshold and not overfitting.
    Returns dict with fitted_model, holdout_r2, overfitting_flag, reliable, etc.
    """
    if not SKLEARN_AVAILABLE or X is None or y is None or len(y) < MIN_ROWS_MULTIVARIATE or len(y) != len(X):
        return None

    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if dates is not None and len(dates) == len(y):
        sort_idx = np.argsort(pd.to_datetime(dates, errors="coerce"))
        n = len(y)
        cut = max(MIN_ROWS_MULTIVARIATE // 2, int(0.8 * n))
        if cut < n - 2:
            train_idx = sort_idx[:cut]
            test_idx = sort_idx[cut:]
        else:
            train_idx, test_idx = train_test_split(np.arange(n), test_size=0.2, random_state=random_state)
    else:
        train_idx, test_idx = train_test_split(np.arange(len(y)), test_size=0.2, random_state=random_state)

    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(np.nan_to_num(X_train, nan=0.0, posinf=0.0, neginf=0.0))
    X_te_s = scaler.transform(np.nan_to_num(X_test, nan=0.0, posinf=0.0, neginf=0.0))

    models = [
        ("LinearRegression", LinearRegression()),
        ("Ridge", Ridge(alpha=1.0)),
        ("Lasso", Lasso(alpha=0.01, max_iter=10000)),
        ("RandomForest", RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=20, random_state=random_state)),
        ("GradientBoosting", GradientBoostingRegressor(n_estimators=50, max_depth=4, min_samples_leaf=20, random_state=random_state)),
    ]
    best_name = None
    best_holdout_r2 = -np.inf
    best_train_r2 = 0.0
    best_model = None
    for name, model in models:
        try:
            model.fit(X_tr_s, y_train)
            train_r2 = r2_score(y_train, model.predict(X_tr_s))
            holdout_r2 = r2_score(y_test, model.predict(X_te_s))
            if holdout_r2 > best_holdout_r2:
                best_holdout_r2 = holdout_r2
                best_train_r2 = train_r2
                best_name = name
                best_model = model
        except Exception:
            continue

    if best_model is None:
        return None

    overfitting = (best_train_r2 - best_holdout_r2) > OVERFITTING_DELTA_THRESHOLD
    reliable = best_holdout_r2 >= HOLDOUT_R2_THRESHOLD and not overfitting

    X_full_s = scaler.transform(np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0))
    try:
        best_model.fit(X_full_s, y)
    except Exception:
        pass

    return {
        "fitted_model": best_model,
        "scaler": scaler,
        "best_model_name": best_name,
        "holdout_r2": best_holdout_r2,
        "train_r2": best_train_r2,
        "overfitting_flag": overfitting,
        "reliable": reliable,
        "feature_names": feature_names,
    }


def compute_multi_cos_per_segment_ngrams(
    fitted_model: Any,
    X: np.ndarray,
    df_meta: pd.DataFrame,
) -> Dict[str, float]:
    """
    Phase 3.1: Multi COS per segment = 100 * sum(Cost) / sum(predicted_revenue).
    Returns dict segment_id -> Multi_COS (0–100).
    """
    if fitted_model is None or df_meta is None or X is None or len(X) == 0:
        return {}
    if "Segment" not in df_meta.columns or "Cost" not in df_meta.columns or len(df_meta) != len(X):
        return {}

    try:
        pred = fitted_model.predict(X)
        pred = np.maximum(np.asarray(pred, dtype=float), 1e-9)
        df = df_meta.copy()
        df["_pred_rev"] = pred
        df["Cost"] = pd.to_numeric(df["Cost"], errors="coerce").fillna(0)
        agg = df.groupby("Segment", as_index=False).agg({"Cost": "sum", "_pred_rev": "sum"})
        out = {}
        for _, row in agg.iterrows():
            seg = str(row["Segment"]).strip()
            cost = float(row["Cost"])
            pred_rev = float(row["_pred_rev"])
            if pred_rev > 0:
                cos = 100.0 * cost / pred_rev
                out[seg] = max(0.0, min(100.0, cos))
            else:
                out[seg] = 0.0
        return out
    except Exception:
        return {}


def run_q3_phases_1_2_3_report(
    data: Dict[str, Any], client_label: str = "Unknown"
) -> Tuple[Optional[Path], Optional[Dict[str, float]]]:
    """
    Run Q3 Phases 1–3 (segment × time table, Multivariate model, Target COS per segment)
    and write results to a TXT report. Returns (report_path, segment_to_cos or None).

    (Currently not called from main() — Q3 block there is commented out.)
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df_st = _ensure_df(data.get("search_terms_df"))
    if df_st.empty or "Campaign ID" not in df_st.columns or "Campaign" not in df_st.columns or "Ngram_Label" not in df_st.columns:
        return None, None

    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    report_path = REPORTS_DIR / f"Ngrams_Q3_Multivariate_Phases_{safe}_{ts}.txt"

    lines = [
        "=" * 80,
        "NGRAMS — Q3 MULTIVARIATE TARGET COS (PHASES 1–3)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Client: {client_label}",
        f"Date range: {data.get('start_date')} to {data.get('end_date')}",
        "",
    ]

    # Phase 1
    lines.append("=" * 80)
    lines.append("PHASE 1: Segment × Time table")
    lines.append("=" * 80)
    segment_time_df = build_segment_time_table(data)
    if segment_time_df.empty:
        lines.append("  No segment × time table built (missing columns or empty data).")
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path, None

    lines.append(f"  Rows: {len(segment_time_df):,} (one per segment × date)")
    lines.append(f"  Date range: {segment_time_df['Date'].min()} to {segment_time_df['Date'].max()}")
    lines.append(f"  Segments (Campaign ID + N-gram): {segment_time_df['Segment'].nunique()}")
    for seg in sorted(segment_time_df["Segment"].unique()):
        n = (segment_time_df["Segment"] == seg).sum()
        cid, _, ng = seg.partition(SEG_KEY_SEP)
        cname = segment_time_df.loc[segment_time_df["Segment"] == seg, "Campaign"].iloc[0] if n else ""
        lines.append(f"    [{_trunc(cname, 40)}] id={cid} + {ng}: {n} rows")
    lines.append("")
    lines.append("  Sample (first 5 rows):")
    for _, row in segment_time_df.head(5).iterrows():
        lines.append(f"    {row['Date']} | {row['Segment']} | Cost=${row['Cost (USD)']:.2f} | ConvVal=${row['Conversion Value (USD)']:.2f} | Clicks={row['Clicks']:.0f}")
    lines.append("")

    # Phase 2
    lines.append("=" * 80)
    lines.append("PHASE 2: Multivariate model and reliability")
    lines.append("=" * 80)
    X, y, feature_names, dates, df_meta = prepare_multivariate_xy(segment_time_df)
    if X is None or y is None:
        lines.append("  Could not build design matrix (need ≥30 rows with positive Conversion Value).")
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path, None

    lines.append(f"  Design matrix: {X.shape[0]} rows, {X.shape[1]} features")
    lines.append(f"  Features: {feature_names}")

    if not SKLEARN_AVAILABLE:
        lines.append("  sklearn not available — Multivariate model skipped.")
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path, None

    model_result = test_multivariate_models_ngrams(X, y, feature_names, dates=dates)
    if model_result is None:
        lines.append("  Model fitting failed or returned no valid model.")
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return report_path, None

    lines.append(f"  Best model: {model_result['best_model_name']}")
    lines.append(f"  Holdout R²: {model_result['holdout_r2']:.4f}")
    lines.append(f"  Train R²:   {model_result['train_r2']:.4f}")
    lines.append(f"  Overfitting (train−holdout > {OVERFITTING_DELTA_THRESHOLD}): {model_result['overfitting_flag']}")
    lines.append(f"  Reliable (holdout R² ≥ {HOLDOUT_R2_THRESHOLD} and not overfitting): {model_result['reliable']}")
    lines.append("")

    # Phase 3
    lines.append("=" * 80)
    lines.append("PHASE 3: Target COS per segment (Multi only, reliable only)")
    lines.append("=" * 80)
    segment_to_cos_out: Optional[Dict[str, float]] = None
    if not model_result["reliable"]:
        lines.append("  Model not reliable — Target COS set to N/A for all segments.")
        lines.append("  (Use fallback or re-run with more data / different date range.)")
    else:
        # X, df_meta from same prepare call so rows align; scale and predict
        if X is not None and df_meta is not None:
            X_scaled = model_result["scaler"].transform(np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0))
            segment_to_cos_out = compute_multi_cos_per_segment_ngrams(model_result["fitted_model"], X_scaled, df_meta)
            lines.append("  Campaign (trunc.)              | N-gram    | Target COS %")
            lines.append("  " + "-" * 58)
            for seg in sorted(segment_to_cos_out.keys()):
                sub = df_st.loc[df_st["Campaign ID"].astype(str) == cid]
            cname = _trunc(sub["Campaign"].iloc[0], 32) if len(sub) else cid
            lines.append(f"  {cname:<32} | {ng:<10} | {segment_to_cos_out[seg]:>8.2f}%")
        else:
            lines.append("  Could not compute Multi COS per segment.")
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF Q3 PHASES 1–3 REPORT")
    lines.append("=" * 80)

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path, segment_to_cos_out


# -----------------------------------------------------------------------------
# EDA report (TXT)
# -----------------------------------------------------------------------------
def run_eda(data: Dict[str, Any], client_label: str = "Unknown") -> Path:
    """
    Write EDA report for ngrams gathered data (search terms + campaigns). Returns path to report file.
    """
    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    report_path = REPORTS_DIR / f"Ngrams_EDA_{safe}_{ts}.txt"

    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    errors = data.get("errors") or {}
    df_st = _ensure_df(data.get("search_terms_df"))
    df_camp = _ensure_df(data.get("campaigns_df"))

    lines = [
        "=" * 80,
        "NGRAMS / SEARCH TERM PERFORMANCE MODELING — EXPLORATORY DATA ANALYSIS",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Customer ID: {data.get('customer_id', 'N/A')}",
        f"Client: {client_label}",
        f"Date range: {data.get('start_date')} to {data.get('end_date')}",
        "",
        "This data feeds Expected CR modeling: Site × Campaign × N-gram (brand vs non-brand from client name + term).",
        "Second extract: shopping_performance_view (product_item_id, optional category L1) for GMC-style joins — not merged into search-term rows here.",
        "",
    ]

    # 1. Search terms
    lines.append("=" * 80)
    lines.append("1. SEARCH TERMS (search_term_view)")
    lines.append("=" * 80)
    if errors.get("search_terms"):
        lines.append(f"   Error: {errors['search_terms']}")
    else:
        lines.append(f"   Rows: {len(df_st):,}")
        if not df_st.empty:
            lines.append(f"   Columns: {list(df_st.columns)}")
            if "Cost (USD)" in df_st.columns:
                lines.append(f"   Total cost: ${df_st['Cost (USD)'].sum():,.2f}")
            if "Conversions" in df_st.columns:
                lines.append(f"   Total conversions: {df_st['Conversions'].sum():,.2f}")
            if "Clicks" in df_st.columns:
                lines.append(f"   Total clicks: {df_st['Clicks'].sum():,.0f}")
            if "Conversion Value (USD)" in df_st.columns:
                lines.append(f"   Total conversion value: ${df_st['Conversion Value (USD)'].sum():,.2f}")
            if "Search Term" in df_st.columns:
                lines.append(f"   Unique search terms: {df_st['Search Term'].nunique():,}")
            if "Campaign Name" in df_st.columns:
                lines.append(f"   Unique campaigns: {df_st['Campaign Name'].nunique():,}")
            lines.append("   Note: Search query report coverage may be incomplete (Google may suppress some data).")
        else:
            lines.append("   No rows returned (search_term_view may be empty for this account/date range).")
    lines.append("")

    # 2. Shopping performance (product / category exploration)
    lines.append("=" * 80)
    lines.append("2. SHOPPING PERFORMANCE VIEW (product_item_id × campaign × date)")
    lines.append("=" * 80)
    lines.append("   Grain: one row per campaign × date × product (Shopping / product listing context).")
    lines.append("   Join key to GMC: Product Item ID ≈ offerId (normalize format). Not the same as search_term_view.")
    df_shop = _ensure_df(data.get("shopping_performance_df"))
    if errors.get("shopping_performance") == "skipped":
        lines.append("   Shopping performance fetch is disabled in gather_data (re-enable block to pull product_item_id / category).")
    elif errors.get("shopping_performance"):
        lines.append(f"   Error: {errors['shopping_performance']}")
        lines.append("   (Common: no Shopping campaigns, MCC-only access, or API field restrictions.)")
    elif df_shop.empty:
        lines.append("   Rows: 0 — no shopping performance in range, or account has no eligible Shopping/PMax product rows.")
    else:
        lines.append(f"   Rows: {len(df_shop):,}")
        lines.append(f"   Columns: {list(df_shop.columns)}")
        if "Cost (USD)" in df_shop.columns:
            lines.append(f"   Total cost: ${df_shop['Cost (USD)'].sum():,.2f}")
        if "Clicks" in df_shop.columns:
            lines.append(f"   Total clicks: {df_shop['Clicks'].sum():,.0f}")
        if "Conversion Value (USD)" in df_shop.columns:
            lines.append(f"   Total conversion value: ${df_shop['Conversion Value (USD)'].sum():,.2f}")
        if "Product Item ID" in df_shop.columns:
            n_pid = df_shop["Product Item ID"].astype(str).str.strip().replace("", pd.NA).notna().sum()
            lines.append(f"   Rows with non-empty Product Item ID: {n_pid:,}")
            lines.append(f"   Unique Product Item IDs: {df_shop['Product Item ID'].astype(str).nunique():,}")
        if "Product Brand" in df_shop.columns:
            lines.append(f"   Unique Product Brand: {df_shop['Product Brand'].nunique():,}")
        if "Product Category L1" in df_shop.columns:
            nonempty = df_shop["Product Category L1"].astype(str).str.len() > 0
            lines.append(f"   Rows with Product Category L1 populated: {nonempty.sum():,}")
            ucat = df_shop.loc[nonempty, "Product Category L1"].nunique()
            lines.append(f"   Unique Product Category L1 (raw resource names): {ucat:,}")
        if "Campaign Name" in df_shop.columns:
            lines.append(f"   Unique campaigns in this extract: {df_shop['Campaign Name'].nunique():,}")
        lines.append("   Sample rows (up to 8):")
        sample_cols = [c for c in [
            "Date", "Campaign Name", "Product Item ID", "Product Brand", "Product Title",
            "Product Category L1", "Clicks", "Cost (USD)",
        ] if c in df_shop.columns]
        if sample_cols:
            lines.append(df_shop[sample_cols].head(8).to_string(index=False))
    lines.append("")

    # 3. Campaigns (SEARCH reference)
    lines.append("=" * 80)
    lines.append("3. CAMPAIGNS (SEARCH — reference list)")
    lines.append("=" * 80)
    if errors.get("campaigns"):
        lines.append(f"   Error: {errors['campaigns']}")
    else:
        lines.append(f"   Rows: {len(df_camp):,}")
        if not df_camp.empty:
            lines.append(f"   Columns: {list(df_camp.columns)}")
            if "Campaign Name" in df_camp.columns:
                lines.append(f"   Unique campaign names: {df_camp['Campaign Name'].nunique():,}")
                sample = df_camp["Campaign Name"].dropna().head(15).tolist()
                lines.append(f"   Sample campaign names: {sample}")
        else:
            lines.append("   No campaigns returned.")
    lines.append("")

    # 4. Derived: Brand vs Non-Brand, N-gram
    lines.append("=" * 80)
    lines.append("4. DERIVED — Brand vs Non-Brand, N-gram length")
    lines.append("=" * 80)
    if "Is_Brand" in df_st.columns and "Ngram_Label" in df_st.columns:
        n_brand = df_st["Is_Brand"].sum()
        n_non = len(df_st) - n_brand
        lines.append("   Brand vs Non-Brand (Brand = client name appears in search term):")
        lines.append(f"     Brand:    {n_brand:,} rows ({100*n_brand/len(df_st):.1f}%)")
        lines.append(f"     Non-Brand: {n_non:,} rows ({100*n_non/len(df_st):.1f}%)")
        if "Cost (USD)" in df_st.columns:
            cost_brand = df_st.loc[df_st["Is_Brand"], "Cost (USD)"].sum()
            cost_non = df_st.loc[~df_st["Is_Brand"], "Cost (USD)"].sum()
            lines.append(f"     Cost — Brand: ${cost_brand:,.2f}, Non-Brand: ${cost_non:,.2f}")
        if "Clicks" in df_st.columns:
            clk_brand = df_st.loc[df_st["Is_Brand"], "Clicks"].sum()
            clk_non = df_st.loc[~df_st["Is_Brand"], "Clicks"].sum()
            lines.append(f"     Clicks — Brand: {clk_brand:,.0f}, Non-Brand: {clk_non:,.0f}")
        if "Conversions" in df_st.columns:
            conv_brand = df_st.loc[df_st["Is_Brand"], "Conversions"].sum()
            conv_non = df_st.loc[~df_st["Is_Brand"], "Conversions"].sum()
            lines.append(f"     Conversions — Brand: {conv_brand:,.2f}, Non-Brand: {conv_non:,.2f}")
        ngram_labels = sorted(df_st["Ngram_Label"].dropna().unique(), key=_ngram_sort_key)
        lines.append("   N-gram length (exact word count per row, e.g. 1-word, 2-word, …):")
        for lab in ngram_labels:
            sub = df_st[df_st["Ngram_Label"] == lab]
            n = len(sub)
            pct = 100 * n / len(df_st) if len(df_st) else 0
            lines.append(f"     {lab}: {n:,} rows ({pct:.1f}%)")
        if "Cost (USD)" in df_st.columns:
            lines.append("   Cost by N-gram:")
            for lab in ngram_labels:
                sub = df_st[df_st["Ngram_Label"] == lab]
                c = sub["Cost (USD)"].sum()
                lines.append(f"     {lab}: ${c:,.2f}")
    else:
        lines.append("   (Derived columns not present — run add_derived_columns before EDA.)")
    lines.append("")

    # 5. Campaign segments (search-term data)
    lines.append("=" * 80)
    lines.append("5. CAMPAIGNS (search-term rows — segment = campaign × row)")
    lines.append("=" * 80)
    if "Campaign" in df_st.columns and "Campaign ID" in df_st.columns and not df_st.empty:
        camp_counts = df_st.groupby(["Campaign ID", "Campaign"], as_index=False).size()
        camp_counts = camp_counts.sort_values("size", ascending=False)
        lines.append(f"   Unique campaigns: {camp_counts['Campaign ID'].nunique():,}")
        lines.append("   Top campaigns by row count (sample):")
        for _, crow in camp_counts.head(20).iterrows():
            pct = 100 * crow["size"] / len(df_st)
            lines.append(f"     [{crow['Campaign ID']}] {_trunc(crow['Campaign'], 50)}: {crow['size']:,} ({pct:.1f}%)")
        if "Cost (USD)" in df_st.columns:
            lines.append("   Cost by campaign (top 10):")
            cost_by = df_st.groupby(["Campaign ID", "Campaign"], as_index=False)["Cost (USD)"].sum()
            cost_by = cost_by.sort_values("Cost (USD)", ascending=False).head(10)
            for _, crow in cost_by.iterrows():
                lines.append(f"     [{crow['Campaign ID']}] {_trunc(crow['Campaign'], 45)}: ${crow['Cost (USD)']:,.2f}")
    else:
        lines.append("   (Campaign columns not present — run assign_campaign_segment before EDA.)")
    lines.append("")

    lines.append("=" * 80)
    lines.append("END OF EDA")
    lines.append("=" * 80)

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


# -----------------------------------------------------------------------------
# Analysis report: single TXT with answers for all 4 questions (HTML with charts later)
# -----------------------------------------------------------------------------
def _compute_q1_baseline(
    data: Dict[str, Any],
) -> Optional[Tuple[float, float, float, pd.DataFrame]]:
    """Compute Q1 baseline stats. Returns (site_cr_pct, low, high, agg_df) or None."""
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    required = ["Is_Brand", "Campaign ID", "Campaign", "Ngram_Label", "Clicks", "Conversions"]
    if not all(c in df.columns for c in required) or df.empty:
        return None
    non = df.loc[~df["Is_Brand"]].copy()
    if len(non) == 0:
        return None
    site_clicks = non["Clicks"].sum()
    site_conv = non["Conversions"].sum()
    site_cr_pct = 100.0 * site_conv / site_clicks if site_clicks else 0.0
    low, high = site_cr_pct * 0.5, site_cr_pct * 1.5
    agg = non.groupby(["Campaign ID", "Campaign", "Ngram_Label"], as_index=False).agg(
        Clicks=("Clicks", "sum"),
        Conversions=("Conversions", "sum"),
    )
    agg["Expected_CR"] = (100.0 * agg["Conversions"] / agg["Clicks"]).round(2)
    agg["Ratio_to_Site"] = (agg["Expected_CR"] / site_cr_pct).round(3) if site_cr_pct else 0.0
    agg["In_Normal_Range"] = (agg["Expected_CR"] >= low) & (agg["Expected_CR"] <= high)
    agg["_nord"] = agg["Ngram_Label"].map(_ngram_sort_key)
    agg = agg.sort_values(["Campaign", "_nord"]).drop(columns=["_nord"])
    return site_cr_pct, low, high, agg


def _compute_q2_brand_benchmark(data: Dict[str, Any]) -> Optional[pd.DataFrame]:
    """
    Q2: CR delta between Brand and Non-Brand by Campaign × N-gram.
    Returns Campaign ID, Campaign, Ngram_Label, Brand_*, NonBrand_*, Delta_pp, Delta_ratio.
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    required = ["Is_Brand", "Campaign ID", "Campaign", "Ngram_Label", "Clicks", "Conversions"]
    if not all(c in df.columns for c in required) or df.empty:
        return None

    keys = ["Campaign ID", "Campaign", "Ngram_Label"]
    brand = df.loc[df["Is_Brand"]].groupby(keys, as_index=False).agg(
        Clicks=("Clicks", "sum"),
        Conversions=("Conversions", "sum"),
    )
    non = df.loc[~df["Is_Brand"]].groupby(keys, as_index=False).agg(
        Clicks=("Clicks", "sum"),
        Conversions=("Conversions", "sum"),
    )
    brand["Brand_CR_pct"] = (100.0 * brand["Conversions"] / brand["Clicks"]).round(2)
    non["NonBrand_CR_pct"] = (100.0 * non["Conversions"] / non["Clicks"]).round(2)
    brand = brand.rename(columns={"Clicks": "Brand_Clicks", "Conversions": "Brand_Conv"})
    non = non.rename(columns={"Clicks": "NonBrand_Clicks", "Conversions": "NonBrand_Conv"})
    merge = brand[keys + ["Brand_Clicks", "Brand_Conv", "Brand_CR_pct"]].merge(
        non[keys + ["NonBrand_Clicks", "NonBrand_Conv", "NonBrand_CR_pct"]],
        on=keys,
        how="outer",
    ).fillna(0)
    merge["Delta_pp"] = (merge["Brand_CR_pct"] - merge["NonBrand_CR_pct"]).round(2)
    merge["Delta_ratio"] = (merge["Brand_CR_pct"] / merge["NonBrand_CR_pct"].replace(0, float("nan"))).round(3)
    merge["_nord"] = merge["Ngram_Label"].map(_ngram_sort_key)
    merge = merge.sort_values(["Campaign", "_nord"]).drop(columns=["_nord"])
    return merge


def _min_clicks_for_hard_fail(cr_decimal: float) -> float:
    """
    Minimum clicks n per segment (data-driven, p<0.05 framework).

    Uses the standard normal-approximation sample size for a *one-sided* test of a proportion:
    H0: true CR = p0 (segment non-brand baseline from data) vs H1: true CR = p1 < p0,
    with significance α = Q4_ALPHA_ONE_SIDED and power Q4_POWER, where
    p1 = max(p0 × Q4_MDE_RELATIVE, ε) (default: detect a drop to 50% of baseline CR).

    n ≈ ((z_α √(p0(1-p0)) + z_β √(p1(1-p1))) / (p0 - p1))²

    Returns ceil(n), or NaN if undefined (p0≤0, p0≥1, or p0≈p1).
    """
    if cr_decimal is None or (isinstance(cr_decimal, float) and not math.isfinite(cr_decimal)):
        return float("nan")
    p0 = float(cr_decimal)
    if p0 <= 0.0 or p0 >= 1.0:
        return float("nan")
    p1 = max(p0 * Q4_MDE_RELATIVE, 1e-8)
    if p0 - p1 < 1e-12:
        return float("nan")
    za, zb = Q4_Z_ALPHA, Q4_Z_BETA
    num = za * math.sqrt(p0 * (1.0 - p0)) + zb * math.sqrt(p1 * (1.0 - p1))
    denom = p0 - p1
    n = (num / denom) ** 2
    if not math.isfinite(n) or n <= 0:
        return float("nan")
    return float(math.ceil(n))


def _compute_q4_click_threshold(data: Dict[str, Any]) -> Optional[pd.DataFrame]:
    """
    Q4: Statistical volatility — min clicks per segment for hard-fail automation.
    Min clicks = sample size for one-sided α=0.05, 80% power, detecting CR at Q4_MDE_RELATIVE×baseline.
    Returns table: Campaign ID, Campaign, Ngram_Label, Expected_CR, Clicks, Min_Clicks_Threshold, Meets_Threshold.
    """
    q1 = _compute_q1_baseline(data)
    if not q1:
        return None
    _, _, _, agg = q1
    agg = agg.copy()
    cr_decimal = agg["Expected_CR"] / 100.0
    agg["Min_Clicks_Threshold"] = cr_decimal.apply(_min_clicks_for_hard_fail).round(0)
    agg["Meets_Threshold"] = agg["Clicks"] >= agg["Min_Clicks_Threshold"]
    return agg


def _compute_q3_effective_cos_and_status(
    data: Dict[str, Any],
    segment_to_cos: Optional[Dict[str, float]] = None,
) -> Optional[pd.DataFrame]:
    """
    Phase 4: Effective COS per segment and status (Shielded / Hard-fail candidate / OK / Low volume / No target).
    Uses Q1 normal band (low) and Q4 sensitivity slider (max Min_Clicks_Threshold) for status rules.
    Returns DataFrame: Campaign ID, Campaign, Ngram_Label, Segment (for Target COS join), metrics, Status.
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    required = [
        "Campaign ID", "Campaign", "Ngram_Label",
        "Cost (USD)", "Conversion Value (USD)", "Clicks", "Conversions",
    ]
    if not all(c in df.columns for c in required) or df.empty:
        return None

    agg = df.groupby(["Campaign ID", "Campaign", "Ngram_Label"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversion Value (USD)": "sum",
        "Clicks": "sum",
        "Conversions": "sum",
    })
    agg["Segment"] = agg["Campaign ID"].astype(str) + SEG_KEY_SEP + agg["Ngram_Label"].astype(str)
    agg["CR_All_Traffic_pct"] = (100.0 * agg["Conversions"] / agg["Clicks"]).round(2).fillna(0)
    conv_val = pd.to_numeric(agg["Conversion Value (USD)"], errors="coerce").fillna(0)
    cost = pd.to_numeric(agg["Cost (USD)"], errors="coerce").fillna(0)
    agg["Effective_COS_pct"] = np.where(conv_val > 0, (100.0 * cost / conv_val).round(2), np.nan)
    agg["Target_COS_pct"] = agg["Segment"].map(segment_to_cos) if segment_to_cos else np.nan

    q1 = _compute_q1_baseline(data)
    q4 = _compute_q4_click_threshold(data)
    low = q1[1] if q1 else 0.0
    sensitivity_slider = 0.0
    if q4 is not None and not q4.empty and "Min_Clicks_Threshold" in q4.columns:
        thresh = q4["Min_Clicks_Threshold"].replace([np.inf, -np.inf], np.nan)
        if thresh.notna().any():
            sensitivity_slider = float(thresh.max())

    # Non-brand CR & clicks (same as Q1) — use for "below normal band" + click threshold, not blended CR
    if q1 is not None:
        _, _, _, nb_seg = q1
        nb_seg = nb_seg[["Campaign ID", "Ngram_Label", "Clicks", "Expected_CR"]].rename(
            columns={"Clicks": "NB_Clicks", "Expected_CR": "CR_NonBrand_pct"}
        )
        agg = agg.merge(nb_seg, on=["Campaign ID", "Ngram_Label"], how="left")
    else:
        agg["NB_Clicks"] = np.nan
        agg["CR_NonBrand_pct"] = np.nan

    def status_row(r: pd.Series) -> str:
        target = r.get("Target_COS_pct")
        if pd.isna(target) or (segment_to_cos is None):
            return "No target"
        effective = r.get("Effective_COS_pct")
        if pd.isna(effective):
            return "No conv. value"
        cr_nb = float(r.get("CR_NonBrand_pct") or 0) if pd.notna(r.get("CR_NonBrand_pct")) else 0.0
        nb_clicks = float(r.get("NB_Clicks") or 0) if pd.notna(r.get("NB_Clicks")) else 0.0
        if effective <= target:
            return "Shielded"
        if cr_nb < low and nb_clicks >= sensitivity_slider:
            return "Hard-fail candidate"
        if nb_clicks < sensitivity_slider:
            return "Low volume"
        return "OK"

    agg["Status"] = agg.apply(status_row, axis=1)
    agg = agg.rename(columns={"Cost (USD)": "Cost", "Conversion Value (USD)": "Conv_Value", "Clicks": "Clicks_Total"})
    agg["_nord"] = agg["Ngram_Label"].map(_ngram_sort_key)
    agg = agg.sort_values(["Campaign", "_nord"]).drop(columns=["_nord"])
    return agg


def run_analysis_report_txt(
    data: Dict[str, Any],
    client_label: str = "Unknown",
    segment_to_cos: Optional[Dict[str, float]] = None,
) -> Optional[Path]:
    """
    Write one TXT report with answers for all 4 Key Analysis Questions.
    When segment_to_cos is provided (from Q3 Phases 1–3), Q3 section includes Effective COS vs Target COS and status (Shielded / Hard-fail candidate).
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    if df.empty or "Is_Brand" not in df.columns:
        return None

    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    report_path = REPORTS_DIR / f"Ngrams_Analysis_Report_{safe}_{ts}.txt"

    lines = [
        "=" * 80,
        "NGRAMS — ANALYSIS REPORT (4 KEY QUESTIONS)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Site/Client: {client_label}",
        f"Customer ID: {data.get('customer_id', 'N/A')}",
        f"Date range: {data.get('start_date')} to {data.get('end_date')}",
        "",
        "--- KEY ANALYSIS QUESTIONS ---",
    ]
    for q in KEY_ANALYSIS_QUESTIONS:
        lines.append(f"  {q}")
    lines.append("")
    lines.append("--- DELIVERABLES ---")
    for d in DELIVERABLES:
        lines.append(f"  {d}")
    lines.append("")
    lines.append("")
    # ----- QUESTION 1 -----
    lines.append("=" * 80)
    lines.append("QUESTION 1: Baseline Modeling — Normal CR range for Non-Brand (site-adjusted)")
    lines.append("=" * 80)
    q1 = _compute_q1_baseline(data)
    if q1:
        site_cr_pct, low, high, agg = q1
        site_clicks = agg["Clicks"].sum()
        site_conv = agg["Conversions"].sum()
        lines.append("Approach: Non-Brand only; Site baseline CR; segments = Campaign × N-gram; normal band = Site_CR × [0.5, 1.5].")
        lines.append("Note: Brand traffic is excluded from Q1 by design (brand skews baselines); Brand vs Non-Brand comparison is in Q2.")
        lines.append("")
        lines.append("Site (Non-Brand) baseline:")
        lines.append(f"  Total clicks: {site_clicks:,.0f}  |  Total conversions: {site_conv:,.2f}  |  Site CR: {site_cr_pct:.2f}%")
        lines.append(f"  Normal CR band: [{low:.2f}%, {high:.2f}%]")
        lines.append("")
        lines.append("Segments (Campaign × N-gram):")
        lines.append("  Campaign (trunc.)                    | Camp ID    | Ngram    | Clicks   | Conv. | Exp.CR | Ratio | Normal?")
        lines.append("  " + "-" * 100)
        for _, r in agg.iterrows():
            in_norm = "Yes" if r["In_Normal_Range"] else "No"
            lines.append(
                f"  {_trunc(r['Campaign'], 36):36} | {str(r['Campaign ID'])[:10]:>10} | {str(r['Ngram_Label']):8} | {r['Clicks']:>7,.0f} | {r['Conversions']:>5,.1f} | {r['Expected_CR']:>6.2f} | {r['Ratio_to_Site']:>5} | {in_norm}"
            )
        lines.append("")
        lines.append("Answer Q1: Yes. We establish a normal CR range per segment; segments with CR inside the band are 'normal'; outside can be reviewed.")
    else:
        lines.append("Answer Q1: Not computed (no non-brand data).")
    lines.append("")
    lines.append("")
    # ----- QUESTION 2: Brand Benchmarking -----
    lines.append("=" * 80)
    lines.append("QUESTION 2: Brand Benchmarking — CR delta between Brand and Non-Brand by campaign")
    lines.append("=" * 80)
    lines.append(KEY_ANALYSIS_QUESTIONS[1] if len(KEY_ANALYSIS_QUESTIONS) > 1 else "Q2.")
    lines.append("")
    lines.append("Approach: By Campaign × N-gram, compute Brand CR and Non-Brand CR; report delta (pp) and ratio.")
    lines.append("")
    q2 = _compute_q2_brand_benchmark(data)
    if q2 is not None and not q2.empty:
        lines.append("Campaign × N-gram: Brand vs Non-Brand CR and delta")
        lines.append("  Campaign (trunc.)              | ID         | Ngram    | Br CR% | NB CR% | Δpp  | Ratio | B.Clk | NB.Clk")
        lines.append("  " + "-" * 100)
        for _, r in q2.iterrows():
            ratio_str = f"{r['Delta_ratio']:.2f}" if pd.notna(r['Delta_ratio']) and (r['NonBrand_CR_pct'] or 0) != 0 else "-"
            lines.append(
                f"  {_trunc(r['Campaign'], 30):30} | {str(r['Campaign ID'])[:10]:>10} | {str(r['Ngram_Label']):8} | {r['Brand_CR_pct']:>6.2f} | {r['NonBrand_CR_pct']:>6.2f} | {r['Delta_pp']:>5.2f} | {ratio_str:>5} | {r['Brand_Clicks']:>6,.0f} | {r['NonBrand_Clicks']:>7,.0f}"
            )
        lines.append("")
        lines.append("Answer Q2: CR delta (Brand minus Non-Brand) and ratio by campaign and N-gram length. Brand typically outperforms where volume exists.")
    else:
        lines.append("Answer Q2: Not computed (insufficient Brand/Non-Brand data by segment).")
    lines.append("")
    lines.append("")
    # ----- QUESTION 3: Profitability Shield ----- (commented out; uncomment to restore)
    # lines.append("=" * 80)
    # lines.append("QUESTION 3: The \"Profitability Shield\" — Low CR + low CPC vs Target COS")
    # lines.append("=" * 80)
    # lines.append(KEY_ANALYSIS_QUESTIONS[2] if len(KEY_ANALYSIS_QUESTIONS) > 2 else "Q3.")
    # lines.append("")
    # lines.append("Approach: Effective COS = Cost/Conversion Value (all traffic). Target COS from reliable Multivariate model (Phases 1–3). Shielded = Effective ≤ Target. Hard-fail candidate = Effective > Target and non-brand CR below Q1 normal band and non-brand clicks ≥ Q4 sensitivity (aligned with Q1/Q4).")
    # lines.append("")
    # q3_table = _compute_q3_effective_cos_and_status(data, segment_to_cos)
    # if q3_table is not None and not q3_table.empty:
    #     lines.append("Segment (Campaign × N-gram): Total clicks; Non-brand clicks & CR (Q1); Effective COS; Status")
    #     lines.append("  Campaign (trunc.)           | ID       | Ngram  | TotClk | NB | CR(NB)% | Conv$      | Cost$    | Eff% | Tgt% | Status")
    #     lines.append("  " + "-" * 115)
    #     for _, r in q3_table.iterrows():
    #         eff = r.get("Effective_COS_pct")
    #         tgt = r.get("Target_COS_pct")
    #         eff_s = f"{eff:.2f}" if pd.notna(eff) else "—"
    #         tgt_s = f"{tgt:.2f}" if pd.notna(tgt) else "—"
    #         nb = r.get("NB_Clicks")
    #         cr_nb = r.get("CR_NonBrand_pct")
    #         nb_s = f"{nb:,.0f}" if pd.notna(nb) else "—"
    #         cr_s = f"{cr_nb:.2f}" if pd.notna(cr_nb) else "—"
    #         lines.append(
    #             f"  {_trunc(r['Campaign'], 27):27} | {str(r['Campaign ID'])[:8]:>8} | {str(r['Ngram_Label']):6} | {r['Clicks_Total']:>6,.0f} | {nb_s:>3} | {cr_s:>7} | ${r['Conv_Value']:>9,.0f} | ${r['Cost']:>7,.0f} | {eff_s:>4} | {tgt_s:>4} | {r['Status']}"
    #         )
    #     lines.append("")
    #     if segment_to_cos:
    #         lines.append("Answer Q3: Target COS is from the reliable Multivariate model (Phases 1–3). Segments with Effective COS ≤ Target COS are shielded. Hard-fail candidates require Effective > Target, non-brand CR below the Q1 band, and non-brand clicks ≥ Q4 threshold.")
    #     else:
    #         lines.append("Answer Q3: No reliable Target COS (model not reliable or not run). Segments show Effective COS only; status is No target until Target COS is available.")
    # else:
    #     lines.append("Answer Q3: Could not compute Q3 table (missing data or columns).")
    lines.append("")
    lines.append("")
    # ----- QUESTION 4: Statistical Volatility / Hard-Fail click threshold -----
    lines.append("=" * 80)
    lines.append("QUESTION 4: Statistical Volatility — Click threshold for \"Hard Fail\" automation")
    lines.append("=" * 80)
    lines.append(KEY_ANALYSIS_QUESTIONS[3] if len(KEY_ANALYSIS_QUESTIONS) > 3 else "Q4.")
    lines.append("")
    lines.append(
        "Approach: Minimum clicks n from statistical sample size (normal approximation): one-sided test at "
        f"α={Q4_ALPHA_ONE_SIDED} (p<0.05 framework) with {100*Q4_POWER:.0f}% power to detect true CR at "
        f"{100*Q4_MDE_RELATIVE:.0f}% of each segment's non-brand baseline CR (Expected CR). "
        "Below n, treat as subtle performance; at or above n, eligible for documented hard-fail when CR is below the normal band."
    )
    lines.append("")
    q4 = _compute_q4_click_threshold(data)
    if q4 is not None and not q4.empty:
        lines.append("Segment (Non-Brand) — Min clicks threshold and whether segment meets it:")
        lines.append("  Campaign (trunc.)              | Camp ID  | Ngram    | Exp.CR | Clicks | MinClkThresh | Meets")
        lines.append("  " + "-" * 95)
        for _, r in q4.iterrows():
            thresh = r["Min_Clicks_Threshold"]
            thresh_str = f"{thresh:,.0f}" if pd.notna(thresh) and np.isfinite(thresh) else "-"
            meets = "Yes" if r["Meets_Threshold"] else "No"
            lines.append(
                f"  {_trunc(r['Campaign'], 30):30} | {str(r['Campaign ID'])[:8]:>8} | {str(r['Ngram_Label']):8} | {r['Expected_CR']:>6.2f} | {r['Clicks']:>6,.0f} | {thresh_str:>12} | {meets}"
            )
        # Recommendation for D2 (Sensitivity Slider)
        max_thresh = q4["Min_Clicks_Threshold"].replace([np.inf, -np.inf], np.nan).max()
        if pd.notna(max_thresh) and np.isfinite(max_thresh):
            lines.append("")
            lines.append("Recommendation (D2 — Outlier Logic / Sensitivity Slider): Use the maximum segment min-click n as the portfolio cutoff (conservative). Same interpretation: below = subtle; at or above + CR below normal band = documented hard-fail candidate.")
            lines.append(f"  Suggested minimum clicks cutoff (sensitivity slider): {max_thresh:,.0f}")
        lines.append("")
        lines.append("Answer Q4: Min clicks are data-driven from each segment's baseline CR under a p<0.05 (one-sided) sample-size rule; the table shows which segments have enough volume; max n across segments is the suggested sensitivity slider.")
    else:
        lines.append("Answer Q4: Not computed (no non-brand segment data).")
    lines.append("")
    lines.append("")
    # ----- DELIVERABLES SUMMARY -----
    lines.append("=" * 80)
    lines.append("DELIVERABLES SUMMARY")
    lines.append("=" * 80)
    for d in DELIVERABLES:
        lines.append(f"  {d}")
    lines.append("  (See also the HTML report for answers, charts, and deliverables.)")
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF ANALYSIS REPORT")
    lines.append("=" * 80)

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def run_analysis_report_html(
    data: Dict[str, Any],
    client_label: str = "Unknown",
    segment_to_cos: Optional[Dict[str, float]] = None,
) -> Optional[Path]:
    """
    Write HTML report with answers, deliverables, and charts for all 4 questions.
    When segment_to_cos is provided, Q3 section includes Effective COS vs Target COS and status.
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    if df.empty or "Is_Brand" not in df.columns:
        return None

    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    report_path = REPORTS_DIR / f"Ngrams_Analysis_Report_{safe}_{ts}.html"

    q1 = _compute_q1_baseline(data)
    q2 = _compute_q2_brand_benchmark(data)
    q4 = _compute_q4_click_threshold(data)
    cid = html_module.escape(str(data.get("customer_id", "N/A")))
    start_d = html_module.escape(str(data.get("start_date", "")))
    end_d = html_module.escape(str(data.get("end_date", "")))
    client_safe = html_module.escape(client_label or "Unknown")
    gen = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")

    def _bar_css(width_pct: float, color: str = "#4a90d9") -> str:
        return f"width:{max(0, min(100, width_pct))}%;background:{color};height:18px;border-radius:2px;"

    parts: List[str] = []
    parts.append("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ngrams — Analysis Report (4 Key Questions)</title>
<style>
body { font-family: system-ui, -apple-system, sans-serif; margin: 24px; max-width: 960px; color: #1a1a1a; line-height: 1.5; }
h1 { font-size: 1.5rem; border-bottom: 2px solid #2c3e50; padding-bottom: 8px; }
h2 { font-size: 1.2rem; margin-top: 28px; color: #2c3e50; }
h3 { font-size: 1rem; margin-top: 16px; color: #34495e; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 0.9rem; }
th, td { border: 1px solid #bdc3c7; padding: 8px 10px; text-align: left; }
th { background: #ecf0f1; font-weight: 600; }
tr:nth-child(even) { background: #f8f9fa; }
.answer { background: #e8f4f8; padding: 10px 14px; border-left: 4px solid #3498db; margin: 12px 0; }
.deliverable { margin: 8px 0; padding: 6px 0; }
.summary-list { margin: 16px 0; }
.summary-list li { margin: 6px 0; }
.chart-bar-wrap { background: #eee; border-radius: 4px; margin: 4px 0; overflow: hidden; }
.meta { color: #7f8c8d; font-size: 0.9rem; margin: 8px 0; }
.interpretation-card { background: #f5f5f5; border: 1px solid #ddd; border-radius: 6px; padding: 14px 18px; margin: 16px 0; }
.interpretation-card h3 { margin: 0 0 10px 0; font-size: 1rem; color: #2c3e50; }
.interpretation-card p { margin: 0; font-size: 0.95rem; line-height: 1.5; color: #333; }
</style>
</head>
<body>""")
    parts.append(f"<h1>Ngrams — Analysis Report (4 Key Questions)</h1>")
    parts.append(f'<p class="meta">Generated: {gen} | Site: {client_safe} | Customer ID: {cid} | Date range: {start_d} to {end_d}</p>')

    # Q1 section
    parts.append("<h2>Q1: Baseline Modeling</h2>")
    parts.append(f"<p>{html_module.escape(KEY_ANALYSIS_QUESTIONS[0])}</p>")
    parts.append("<p>Approach: Non-Brand only; Site baseline CR; segments = Campaign × N-gram; normal band = Site_CR × [0.5, 1.5].</p>")
    parts.append("<p><strong>Note:</strong> Brand is excluded from Q1 by design; Brand vs Non-Brand is in Q2.</p>")
    if q1:
        site_cr_pct, low, high, agg = q1
        parts.append(f"<p><strong>Site (Non-Brand):</strong> CR = {site_cr_pct:.2f}% | Normal band: [{low:.2f}%, {high:.2f}%]</p>")
        parts.append("<table><thead><tr><th>Campaign</th><th>Campaign ID</th><th>N-gram</th><th>Clicks</th><th>Conversions</th><th>Expected CR</th><th>Ratio to Site</th><th>In Normal Range</th></tr></thead><tbody>")
        for _, r in agg.iterrows():
            in_norm = "Yes" if r["In_Normal_Range"] else "No"
            parts.append(f"<tr><td>{html_module.escape(_trunc(r['Campaign'], 45))}</td><td>{html_module.escape(str(r['Campaign ID']))}</td><td>{html_module.escape(str(r['Ngram_Label']))}</td><td>{r['Clicks']:,.0f}</td><td>{r['Conversions']:,.2f}</td><td>{r['Expected_CR']:.2f}</td><td>{r['Ratio_to_Site']:.3f}</td><td>{in_norm}</td></tr>")
        parts.append("</tbody></table>")
        max_cr = agg["Expected_CR"].max() or 10
        parts.append("<h3>Chart: Segment Expected CR</h3><div class=\"chart-bar-wrap\" style=\"max-width:400px\">")
        for _, r in agg.iterrows():
            seg = f"{_trunc(r['Campaign'], 22)} / {r['Ngram_Label']}"
            pct = (r["Expected_CR"] / max_cr) * 100 if max_cr else 0
            parts.append(f"<div style=\"display:flex;align-items:center;margin:4px 0\"><span style=\"width:140px;font-size:0.85rem\">{html_module.escape(seg)}</span><div style=\"{_bar_css(pct)}\"></div><span style=\"margin-left:8px;font-size:0.85rem\">{r['Expected_CR']:.2f}%</span></div>")
        parts.append("</div>")
    parts.append('<p class="answer"><strong>Answer Q1:</strong> Yes. We establish a normal CR range per segment; segments inside the band are normal; outside can be reviewed.</p>')
    if q1:
        site_cr_pct, low, high, _ = q1
        q1_interp = f"""<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> We looked only at searches that don't contain your brand name (e.g. "{html_module.escape(client_safe)}") and asked: what's a normal range for "how many of these clicks led to a conversion?" For {html_module.escape(client_safe)}, the non-brand site rate is {site_cr_pct:.2f}%, so we call "normal" anything between {low:.2f}% and {high:.2f}%. The table breaks this down by <strong>campaign</strong> and exact query length (1-word, 2-word, 3-word, etc.). Groups inside that band are fine; outside can be reviewed. <strong>Brand is not in this table on purpose</strong>—see Q2.</p></div>"""
    else:
        q1_interp = """<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> Normal conversion-rate range for non-brand searches vs site average. Segments are campaign × N-gram length.</p></div>"""
    parts.append(q1_interp)

    # Q2 section
    parts.append("<h2>Q2: Brand Benchmarking</h2>")
    parts.append(f"<p>{html_module.escape(KEY_ANALYSIS_QUESTIONS[1])}</p>")
    parts.append("<p>Approach: By Campaign × N-gram, compute Brand CR and Non-Brand CR; report delta (pp) and ratio.</p>")
    if q2 is not None and not q2.empty:
        parts.append("<table><thead><tr><th>Campaign</th><th>Campaign ID</th><th>N-gram</th><th>Brand CR%</th><th>NonBrand CR%</th><th>Delta (pp)</th><th>Ratio</th><th>Brand Clicks</th><th>NonBrand Clicks</th></tr></thead><tbody>")
        for _, r in q2.iterrows():
            ratio_str = f"{r['Delta_ratio']:.2f}" if pd.notna(r["Delta_ratio"]) and (r["NonBrand_CR_pct"] or 0) != 0 else "—"
            parts.append(f"<tr><td>{html_module.escape(_trunc(r['Campaign'], 40))}</td><td>{html_module.escape(str(r['Campaign ID']))}</td><td>{html_module.escape(str(r['Ngram_Label']))}</td><td>{r['Brand_CR_pct']:.2f}</td><td>{r['NonBrand_CR_pct']:.2f}</td><td>{r['Delta_pp']:.2f}</td><td>{ratio_str}</td><td>{r['Brand_Clicks']:,.0f}</td><td>{r['NonBrand_Clicks']:,.0f}</td></tr>")
        parts.append("</tbody></table>")
        brand_max = pd.to_numeric(q2["Brand_CR_pct"], errors="coerce").replace([np.inf, -np.inf], np.nan).max()
        nonbrand_max = pd.to_numeric(q2["NonBrand_CR_pct"], errors="coerce").replace([np.inf, -np.inf], np.nan).max()
        max_cr2 = max(
            float(brand_max) if pd.notna(brand_max) and np.isfinite(brand_max) else 0,
            float(nonbrand_max) if pd.notna(nonbrand_max) and np.isfinite(nonbrand_max) else 0,
        ) or 1.0
        parts.append("<h3>Chart: Brand vs Non-Brand CR by segment</h3><div class=\"chart-bar-wrap\" style=\"max-width:420px\">")
        for _, r in q2.iterrows():
            seg = f"{_trunc(r['Campaign'], 22)} / {r['Ngram_Label']}"
            b_val = pd.to_numeric(r.get("Brand_CR_pct"), errors="coerce")
            n_val = pd.to_numeric(r.get("NonBrand_CR_pct"), errors="coerce")
            b_val = b_val if (pd.notna(b_val) and np.isfinite(b_val) and b_val >= 0) else 0.0
            n_val = n_val if (pd.notna(n_val) and np.isfinite(n_val) and n_val >= 0) else 0.0
            pct_b = (float(b_val) / max_cr2) * 100 if max_cr2 > 0 else 0.0
            pct_n = (float(n_val) / max_cr2) * 100 if max_cr2 > 0 else 0.0
            parts.append(f"<div style=\"margin:6px 0;font-size:0.85rem\">{html_module.escape(seg)}</div>")
            parts.append(f"<div style=\"display:flex;align-items:center;margin:2px 0\"><span style=\"width:60px\">Brand</span><div style=\"{_bar_css(pct_b, '#27ae60')}\"></div><span style=\"margin-left:6px\">{b_val:.2f}%</span></div>")
            parts.append(f"<div style=\"display:flex;align-items:center;margin:2px 0\"><span style=\"width:60px\">NonBrand</span><div style=\"{_bar_css(pct_n, '#4a90d9')}\"></div><span style=\"margin-left:6px\">{n_val:.2f}%</span></div>")
        parts.append("</div>")
    parts.append('<p class="answer"><strong>Answer Q2:</strong> CR delta and ratio by campaign × N-gram. Brand typically outperforms where volume exists.</p>')
    parts.append("""<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> Per campaign and query length: Brand vs Non-Brand conversion rate. 0% Brand often means no brand queries in that slice.</p></div>""")

    # Q3 section (commented out; uncomment to restore)
    # parts.append("<h2>Q3: Profitability Shield</h2>")
    # parts.append(f"<p>{html_module.escape(KEY_ANALYSIS_QUESTIONS[2])}</p>")
    # parts.append("<p>Approach: Effective COS uses all traffic (cost/value). Shielded = Effective ≤ Target. Hard-fail uses non-brand CR (Q1) and non-brand clicks vs Q4 threshold.</p>")
    # q3_table = _compute_q3_effective_cos_and_status(data, segment_to_cos)
    # if q3_table is not None and not q3_table.empty:
    #     parts.append("<table><thead><tr><th>Campaign</th><th>ID</th><th>N-gram</th><th>Clicks (all)</th><th>NB clicks</th><th>CR non-brand %</th><th>Conv Value</th><th>Cost</th><th>Eff. COS %</th><th>Tgt COS %</th><th>Status</th></tr></thead><tbody>")
    #     for _, r in q3_table.iterrows():
    #         eff = r.get("Effective_COS_pct")
    #         tgt = r.get("Target_COS_pct")
    #         eff_s = f"{eff:.2f}" if pd.notna(eff) else "—"
    #         tgt_s = f"{tgt:.2f}" if pd.notna(tgt) else "—"
    #         nb = r.get("NB_Clicks")
    #         cr_nb = r.get("CR_NonBrand_pct")
    #         nb_s = f"{nb:,.0f}" if pd.notna(nb) else "—"
    #         cr_s = f"{cr_nb:.2f}" if pd.notna(cr_nb) else "—"
    #         parts.append(f"<tr><td>{html_module.escape(_trunc(r['Campaign'], 35))}</td><td>{html_module.escape(str(r['Campaign ID']))}</td><td>{html_module.escape(str(r['Ngram_Label']))}</td><td>{r['Clicks_Total']:,.0f}</td><td>{nb_s}</td><td>{cr_s}</td><td>${r['Conv_Value']:,.2f}</td><td>${r['Cost']:,.2f}</td><td>{eff_s}</td><td>{tgt_s}</td><td>{html_module.escape(str(r['Status']))}</td></tr>")
    #     parts.append("</tbody></table>")
    #     if segment_to_cos:
    #         parts.append('<p class="answer"><strong>Answer Q3:</strong> Target COS is from the reliable Multivariate model. <strong>Shielded</strong> = Effective ≤ Target. <strong>Hard-fail candidates</strong> = Effective &gt; Target, non-brand CR below Q1 band, non-brand clicks ≥ Q4 threshold.</p>')
    #     else:
    #         parts.append('<p class="answer"><strong>Answer Q3:</strong> No reliable Target COS; segments show Effective COS only. Run Q3 Phases 1–3 report for model status.</p>')
    # else:
    #     parts.append('<p class="answer"><strong>Answer Q3:</strong> Could not compute Q3 table.</p>')
    # parts.append("""<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> Effective COS uses <em>all</em> spend and value in the segment. Whether generic (non-brand) conversion is "too low" uses the same non-brand CR and click counts as Q1/Q4—so it lines up with your normal band and statistical threshold. Shielded = efficient enough vs target COS. Hard-fail = over target COS <em>and</em> weak non-brand CR with enough non-brand clicks to trust the signal.</p></div>""")

    # Q4 section
    parts.append("<h2>Q4: Statistical Volatility — Hard-Fail threshold</h2>")
    parts.append(f"<p>{html_module.escape(KEY_ANALYSIS_QUESTIONS[3])}</p>")
    parts.append(
        f"<p>Approach: Min clicks = sample size for one-sided α={Q4_ALPHA_ONE_SIDED} (p&lt;0.05), "
        f"{100*Q4_POWER:.0f}% power, detecting true CR at {100*Q4_MDE_RELATIVE:.0f}% of segment baseline (normal approx.).</p>"
    )
    if q4 is not None and not q4.empty:
        parts.append("<table><thead><tr><th>Campaign</th><th>Campaign ID</th><th>N-gram</th><th>Expected CR</th><th>Clicks</th><th>Min Clicks Threshold</th><th>Meets Threshold</th></tr></thead><tbody>")
        for _, r in q4.iterrows():
            thresh = r["Min_Clicks_Threshold"]
            thresh_str = f"{thresh:,.0f}" if pd.notna(thresh) and np.isfinite(thresh) else "—"
            meets = "Yes" if r["Meets_Threshold"] else "No"
            parts.append(f"<tr><td>{html_module.escape(_trunc(r['Campaign'], 40))}</td><td>{html_module.escape(str(r['Campaign ID']))}</td><td>{html_module.escape(str(r['Ngram_Label']))}</td><td>{r['Expected_CR']:.2f}</td><td>{r['Clicks']:,.0f}</td><td>{thresh_str}</td><td>{meets}</td></tr>")
        parts.append("</tbody></table>")
        max_thresh = q4["Min_Clicks_Threshold"].replace([np.inf, -np.inf], np.nan).max()
        if pd.notna(max_thresh) and np.isfinite(max_thresh):
            parts.append(f"<p><strong>D2 — Sensitivity Slider:</strong> Suggested minimum clicks cutoff: <strong>{max_thresh:,.0f}</strong>. Terms below = subtle performance; at or above = eligible for documented hard-fail when CR below normal band.</p>")
        max_cl = max(q4["Clicks"].max() or 0, q4["Min_Clicks_Threshold"].max() or 0) or 1
        parts.append("<h3>Chart: Clicks vs Min Clicks Threshold by segment</h3><div class=\"chart-bar-wrap\" style=\"max-width:400px\">")
        for _, r in q4.iterrows():
            seg = f"{_trunc(r['Campaign'], 22)} / {r['Ngram_Label']}"
            pct_cl = (r["Clicks"] / max_cl) * 100
            thresh_val = r["Min_Clicks_Threshold"] if pd.notna(r["Min_Clicks_Threshold"]) and np.isfinite(r["Min_Clicks_Threshold"]) else 0
            pct_th = (thresh_val / max_cl) * 100
            parts.append(f"<div style=\"margin:6px 0;font-size:0.85rem\">{html_module.escape(seg)}</div>")
            parts.append(f"<div style=\"display:flex;align-items:center;margin:2px 0\"><span style=\"width:70px\">Clicks</span><div style=\"{_bar_css(pct_cl, '#3498db')}\"></div><span style=\"margin-left:6px\">{r['Clicks']:,.0f}</span></div>")
            parts.append(f"<div style=\"display:flex;align-items:center;margin:2px 0\"><span style=\"width:70px\">Threshold</span><div style=\"{_bar_css(pct_th, '#95a5a6')}\"></div><span style=\"margin-left:6px\">{thresh_val:,.0f}</span></div>")
        parts.append("</div>")
    parts.append('<p class="answer"><strong>Answer Q4:</strong> Variance is low enough to automate hard-fail only when clicks meet the threshold. The recommended cutoff defines the sensitivity slider.</p>')
    # Q4 interpretation: use actual sensitivity cutoff and normal-band low when available
    if q4 is not None and not q4.empty:
        max_thresh_q4 = q4["Min_Clicks_Threshold"].replace([np.inf, -np.inf], np.nan).max()
        cutoff_val = int(max_thresh_q4) if pd.notna(max_thresh_q4) and np.isfinite(max_thresh_q4) else None
    else:
        cutoff_val = None
    low_val = float(q1[1]) if q1 else None
    if cutoff_val is not None and low_val is not None:
        q4_interp = f"""<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> When a search term has only a few clicks, the conversion rate can be misleading—a handful of conversions (or none) can be luck. So we only want to automatically mark a term as "hard fail" when we have enough clicks to trust the number. The table shows how many clicks each segment needs for that; we recommend using the highest of those (<strong>{cutoff_val}</strong>) as your cutoff. <strong>Bottom line:</strong> If a term has fewer than {cutoff_val} clicks, don't treat it as a proven underperformer—the data isn't strong enough. If it has {cutoff_val} or more clicks and its conversion rate is below the normal range (under {low_val:.2f}% for {html_module.escape(client_safe)}), then you can safely treat it as a documented underperformer and act on it (e.g. pause or reduce bid).</p></div>"""
    else:
        q4_interp = """<div class="interpretation-card"><h3>Interpretation</h3><p><strong>In plain language:</strong> When a search term has only a few clicks, the conversion rate can be misleading. We only want to automatically mark a term as "hard fail" when we have enough clicks to trust the number. The table shows the minimum clicks each segment needs; use the recommended cutoff (sensitivity slider) above. Terms below that cutoff = subtle performance; at or above with CR below the normal band = documented underperformer to act on.</p></div>"""
    parts.append(q4_interp)

    parts.append("</body></html>")

    report_path.write_text("".join(parts), encoding="utf-8")
    return report_path


# -----------------------------------------------------------------------------
# Analysis Q1: Baseline CR — Non-Brand by Campaign × N-gram, site-adjusted
# (Kept for optional standalone Q1 report; main pipeline uses run_analysis_report_txt.)
# -----------------------------------------------------------------------------
def run_baseline_analysis(data: Dict[str, Any], client_label: str = "Unknown") -> Optional[Path]:
    """
    Answer Q1: Establish a normal CR range for Non-Brand terms by Campaign and N-gram,
    adjusted by the Site's (non-brand) average CR. Writes results to a TXT report; returns path or None.
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    df = _ensure_df(data.get("search_terms_df"))
    required = ["Is_Brand", "Campaign ID", "Campaign", "Ngram_Label", "Clicks", "Conversions"]
    if not all(c in df.columns for c in required) or df.empty:
        return None

    non = df.loc[~df["Is_Brand"]].copy()
    if len(non) == 0:
        return None

    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    safe = (client_label or "Unknown").replace(" ", "_").replace("/", "_")
    report_path = REPORTS_DIR / f"Ngrams_Baseline_Q1_{safe}_{ts}.txt"

    # Site-level (non-brand) CR
    site_clicks = non["Clicks"].sum()
    site_conv = non["Conversions"].sum()
    site_cr_pct = 100.0 * site_conv / site_clicks if site_clicks else 0.0

    agg = non.groupby(["Campaign ID", "Campaign", "Ngram_Label"], as_index=False).agg(
        Clicks=("Clicks", "sum"),
        Conversions=("Conversions", "sum"),
    )
    agg["Expected_CR"] = (100.0 * agg["Conversions"] / agg["Clicks"]).round(2)
    agg["Site_CR_pct"] = round(site_cr_pct, 2)
    agg["Ratio_to_Site"] = (agg["Expected_CR"] / site_cr_pct).round(3) if site_cr_pct else 0.0
    # Normal range: segment CR within [site_CR * 0.5, site_CR * 1.5]
    low, high = site_cr_pct * 0.5, site_cr_pct * 1.5
    agg["In_Normal_Range"] = (agg["Expected_CR"] >= low) & (agg["Expected_CR"] <= high)
    agg["_nord"] = agg["Ngram_Label"].map(_ngram_sort_key)
    agg = agg.sort_values(["Campaign", "_nord"]).drop(columns=["_nord"])

    lines = [
        "=" * 80,
        "NGRAMS — KEY ANALYSIS Q1: BASELINE CR (NON-BRAND)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Site/Client: {client_label}",
        f"Customer ID: {data.get('customer_id', 'N/A')}",
        f"Date range: {data.get('start_date')} to {data.get('end_date')}",
        "",
        "--- KEY ANALYSIS QUESTIONS (reminder) ---",
    ]
    for q in KEY_ANALYSIS_QUESTIONS:
        lines.append(f"  {q}")
    lines.append("")
    lines.append("--- DELIVERABLES (reminder) ---")
    for d in DELIVERABLES:
        lines.append(f"  {d}")
    lines.append("")
    lines.append("--- Q1: BASELINE MODELING — APPROACH ---")
    lines.append("  • Filter: Non-Brand terms only.")
    lines.append("  • Site baseline: Overall non-brand CR (conversions / clicks) for this site.")
    lines.append("  • Segments: Campaign × exact N-gram length (1-word, 2-word, …).")
    lines.append("  • For each segment: Expected CR, Clicks, Conversions; ratio to site CR.")
    lines.append('  • "Normal" range: Segment CR within [Site_CR × 0.5, Site_CR × 1.5].')
    lines.append("")
    lines.append("=" * 80)
    lines.append("SITE (NON-BRAND) BASELINE")
    lines.append("=" * 80)
    lines.append(f"  Total clicks (non-brand): {site_clicks:,.0f}")
    lines.append(f"  Total conversions (non-brand): {site_conv:,.2f}")
    lines.append(f"  Site CR (non-brand): {site_cr_pct:.2f}%")
    lines.append(f"  Normal CR band: [{low:.2f}%, {high:.2f}%]")
    lines.append("")
    lines.append("=" * 80)
    lines.append("SEGMENTS (Campaign × N-gram) — Non-Brand only")
    lines.append("=" * 80)
    lines.append("  Campaign (trunc.)                    | Camp ID    | Ngram    | Clicks   | Conv. | Exp.CR | Ratio | Normal?")
    lines.append("  " + "-" * 100)
    for _, r in agg.iterrows():
        in_norm = "Yes" if r["In_Normal_Range"] else "No"
        lines.append(
            f"  {_trunc(r['Campaign'], 36):36} | {str(r['Campaign ID'])[:10]:>10} | {str(r['Ngram_Label']):8} | {r['Clicks']:>7,.0f} | {r['Conversions']:>5,.1f} | {r['Expected_CR']:>6.2f} | {r['Ratio_to_Site']:>5} | {in_norm}"
        )
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF BASELINE REPORT (Q1)")
    lines.append("=" * 80)

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


# -----------------------------------------------------------------------------
# Main: client + date menus (same source as WastedSpendApp), download + EDA
# -----------------------------------------------------------------------------
# Profitability shield: design TBD. Options: (1) Target COS as config input;
# (2) compare effective COS = f(CR, CPC) to target; (3) flag only when above threshold.
# -----------------------------------------------------------------------------
def main() -> None:
    client_or_id, preset_from_args = _parse_args()
    if client_or_id is None:
        client_or_id, default_preset = _interactive_client_menu()
        if client_or_id is None:
            print("Exiting.")
            return
        preset_days = _interactive_preset_menu(default_preset)
    else:
        preset_days = preset_from_args if (preset_from_args and preset_from_args in DATE_PRESETS) else DEFAULT_PRESET_DAYS

    customer_id, client_label = _resolve_customer_id(client_or_id)
    if not customer_id:
        print(f"Could not resolve client or customer ID: {client_or_id!r}. Exiting.")
        return

    start_date, end_date = get_date_range_from_preset(preset_days)

    print("NGRAMS — Search Term Performance Modeling (standalone download + EDA)")
    print("=" * 60)
    print(f"  Client: {client_label}")
    print(f"  Customer ID: {customer_id}")
    print(f"  Date range: {start_date} to {end_date} ({preset_days} days)")
    print()

    config = load_oauth_config()
    access_token = fetch_access_token(config)
    print("  Auth OK")
    print()

    data = gather_data(
        customer_id,
        config,
        access_token,
        start_date,
        end_date,
        client_label=client_label,
        fetch_campaigns_list=True,
    )
    print()

    if data.get("errors", {}).get("search_terms"):
        print("  Search terms request failed — skipping snapshot, EDA, and Baseline.")
        print("  (HTTP 500 is usually transient. Try again later or use a shorter date range, e.g. 90 days.)")
        print()
        print("Done.")
        return

    add_derived_columns(data, client_label)
    assign_campaign_segment(data)
    print("  Derived: Is_Brand, Ngram_Length / Ngram_Label (exact word count); segment = Campaign ID + name")
    print()

    snapshot_path = save_gathered_data(data, client_label)
    print(f"  Saved snapshot: {snapshot_path}")
    print()

    eda_path = run_eda(data, client_label)
    print(f"  EDA report: {eda_path}")
    # --- Q3 multivariate / Target COS (commented out; uncomment to restore) ---
    # q3_report_path, segment_to_cos = run_q3_phases_1_2_3_report(data, client_label)
    # if q3_report_path:
    #     print(f"  Q3 Multivariate (Phases 1–3) report: {q3_report_path}")
    segment_to_cos = None
    analysis_path = run_analysis_report_txt(data, client_label, segment_to_cos=segment_to_cos)
    if analysis_path:
        print(f"  Analysis report (4 questions): {analysis_path}")
    html_path = run_analysis_report_html(data, client_label, segment_to_cos=segment_to_cos)
    if html_path:
        print(f"  HTML report (answers, charts, deliverables): {html_path}")
    print()
    print("Done.")


if __name__ == "__main__":
    main()
