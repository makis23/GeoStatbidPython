"""
AB Testing — Standalone data extraction script (no external script imports).
================================================
Gathers 1 year of data the same way as the COS analyzer (COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py; fresh or cache), then writes EDA reports.

Data sources:
- Google Ads: Impressions, Clicks, Conversions, Conversion Value. Same fetch logic as COS (inlined).
- GA4: Revenue (itemRevenue), Transactions (itemsPurchased). Dimensions: Item Name (itemName), State (region).

Run: python abtesting.py
     Uses Simply Seattle only. Google Ads: cache preferred (fallback when API 500). GMC and GA4: fetched normally.
"""
from pathlib import Path
from datetime import date, timedelta, datetime
from typing import Dict, Optional, Tuple, Any, List
import sys
import json
import yaml
import pickle
import time
import requests
import pandas as pd

try:
    import numpy as np
    from scipy import stats as scipy_stats
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    scipy_stats = None
    NUMPY_AVAILABLE = False

try:
    from dateutil.relativedelta import relativedelta
except ImportError:
    relativedelta = None

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    plt = None
    MATPLOTLIB_AVAILABLE = False

try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    GMC_AVAILABLE = True
except ImportError:
    GMC_AVAILABLE = False

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GMC_CREDENTIALS = BASE_DIR / "gmc_credentials.json"
GMC_SCOPE = "https://www.googleapis.com/auth/content"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
CACHE_DIR = BASE_DIR / "cache"

# Google Ads (v23; credentials from google-ads.yaml only, same as abtestingJ)
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}
GOOGLE_ADS_MAX_DAYS = 3 * 365
GOOGLE_ADS_CHUNK_DAYS = 180
GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS = 14

# Clients: merchant_id, customer_id, ga4_id (same as COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py)
# Order of keys = order in client selection menu.
CLIENT_IDS = {
    "Microscope": {"merchant_id": "9032503", "customer_id": "1317845210", "ga4_id": "332946043"},
    "Simply Seattle": {"merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"},
    "Grovemade": {"merchant_id": "112090882", "customer_id": "7628371067", "ga4_id": "316843262"},
    "HockeyMonkey": {"merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    "GoalieMonkey": {"merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    "BaseballMonkey": {"merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
    "LacrosseMonkey": {"merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
    "HockeyMonkey CA": {"merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
    "Dungarees": {"merchant_id": "1162823", "customer_id": "7768735979", "ga4_id": "321286219"},
    "TackleDirect": {"merchant_id": "", "customer_id": "2535347594", "ga4_id": "306388981"},
    "Outdoor Research": {"merchant_id": "10093030", "customer_id": "3071397038", "ga4_id": "359642707"},
    "RoyalSwimmingPools.com": {"merchant_id": "385770", "customer_id": "9744442392", "ga4_id": "333681847"},
    "Skid Steer Solutions": {"merchant_id": "100003059", "customer_id": "5299282160", "ga4_id": "347386050"},
    "MojoMotoSport": {"merchant_id": "7189068", "customer_id": "4627964051", "ga4_id": "385380170"},
    "People's Choice Beef Jerky": {"merchant_id": "100835897", "customer_id": "9100328406", "ga4_id": "320579204"},
    "Weaver Leather Supply": {"merchant_id": "11022658", "customer_id": "4247630085", "ga4_id": "316832699"},
    "123Inkjets.com": {"merchant_id": "5289177", "customer_id": "2601934797", "ga4_id": "375678135"},
    "QuickShipToner.com": {"merchant_id": "2798429", "customer_id": "8793810935", "ga4_id": "376174326"},
    "orchardvalleysupply.com": {"merchant_id": "319563374", "customer_id": "4656339546", "ga4_id": "312463414"},
    "Chantelle US": {"merchant_id": "9478567", "customer_id": "7815676732", "ga4_id": "330975747"},
    "ScaffoldMart": {"merchant_id": "100542550", "customer_id": "3672071092", "ga4_id": "378355568"},
    "Daniel House Club": {"merchant_id": "528306214", "customer_id": "8879181709", "ga4_id": "341449667"},
    "Revo": {"merchant_id": "134557187", "customer_id": "4680780528", "ga4_id": "325627509"},
    "Taylor Toolworks": {"merchant_id": "142439541", "customer_id": "1908446271", "ga4_id": "343877510"},
    "Weaver Livestock": {"merchant_id": "125924953", "customer_id": "4247630085", "ga4_id": "316836036"},
    "Weaver Equine": {"merchant_id": "571127580", "customer_id": "4247630085", "ga4_id": "316893385"},
    "LocalMonkey": {"merchant_id": "", "customer_id": "1038901390", "ga4_id": ""},
}

# US states (incl. DC) for Per State mode — GA4 region filter
US_STATES = {
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut",
    "Delaware", "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois",
    "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland", "Massachusetts",
    "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota",
    "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
    "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia",
    "Wisconsin", "Wyoming",
}


def _ads_cache_path(client_label: str, customer_id: str, start_date: date, end_date: date) -> Path:
    safe = client_label.replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{safe}_googleads_{customer_id}_{start_date}_{end_date}.pkl"


def _ads_load_cache(cache_path: Path) -> Optional[pd.DataFrame]:
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, "rb") as f:
            return pickle.load(f)
    except Exception as e:
        print(f"    ⚠️  Cache load error: {e}")
        return None


def _ads_find_any_cache(client_label: str, customer_id: str) -> Optional[Path]:
    """Find any existing Ads cache for this client/customer (e.g. from COS or earlier run)."""
    safe = client_label.replace(" ", "_").replace("/", "_")
    pattern = f"{safe}_googleads_{customer_id.replace('-', '')}_*.pkl"
    files = sorted(CACHE_DIR.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def _ads_save_cache(data: pd.DataFrame, cache_path: Path) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "wb") as f:
            pickle.dump(data, f)
    except Exception as e:
        print(f"    ⚠️  Cache save error: {e}")


def _flatten_dict(d: dict, prefix: str = "") -> dict:
    """Flatten nested dict for DataFrame (same as COS)."""
    out = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten_dict(v, key))
        elif isinstance(v, list):
            if v and isinstance(v[0], dict):
                out[key] = json.dumps(v)
            else:
                out[key] = ", ".join(str(x) for x in v) if v else ""
        else:
            out[key] = v
    return out


def _gmc_cache_path(client_label: str, merchant_id: str) -> Path:
    safe = client_label.replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{safe}_gmc_products_{merchant_id}.pkl"


def _gmc_load_cache(cache_path: Path) -> Optional[pd.DataFrame]:
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, "rb") as f:
            return pickle.load(f)
    except Exception as e:
        print(f"    ⚠️  GMC cache load error: {e}")
        return None


def _gmc_save_cache(data: pd.DataFrame, cache_path: Path) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "wb") as f:
            pickle.dump(data, f)
    except Exception as e:
        print(f"    ⚠️  GMC cache save error: {e}")


def fetch_gmc_products_standalone(
    merchant_id: str,
    use_cache: bool = True,
    client_label: str = "Unknown",
) -> pd.DataFrame:
    """Fetch GMC products via Content API (same pattern as COS). Normal fetch with cache."""
    cache_path = _gmc_cache_path(client_label, merchant_id)
    if use_cache:
        cached = _gmc_load_cache(cache_path)
        if cached is not None:
            print(f"    ✅ Loaded {len(cached):,} GMC products from cache")
            return cached
    if not GMC_AVAILABLE:
        print("  ⚠️  GMC libraries not available (google-auth, google-api-python-client)")
        return pd.DataFrame()
    if not GMC_CREDENTIALS.exists():
        print(f"  ⚠️  GMC credentials not found: {GMC_CREDENTIALS.name}")
        return pd.DataFrame()
    try:
        creds = service_account.Credentials.from_service_account_file(str(GMC_CREDENTIALS), scopes=[GMC_SCOPE])
        api = build("content", "v2.1", credentials=creds)
        all_products = []
        request = api.products().list(merchantId=merchant_id, maxResults=250)
        page = 0
        max_retries = 5
        retry_delay = 2
        while request is not None:
            retry_count = 0
            success = False
            while retry_count < max_retries and not success:
                try:
                    response = request.execute()
                    products = response.get("resources", [])
                    all_products.extend(products)
                    page += 1
                    if page == 1 or page % 10 == 0:
                        print(f"    [GMC] Page {page}: {len(products)} products (total: {len(all_products):,})")
                    request = api.products().list_next(request, response)
                    success = True
                except Exception as e:
                    status_code = getattr(getattr(e, "resp", None), "status", None)
                    if status_code in (500, 503, 429) and retry_count < max_retries - 1:
                        retry_count += 1
                        time.sleep(retry_delay * (2 ** (retry_count - 1)))
                        continue
                    print(f"    ⚠️  GMC error: {e}")
                    request = None
                    break
        if not all_products:
            print("  ⚠️  GMC: no products returned")
            return pd.DataFrame()
        flattened = [_flatten_dict(p) for p in all_products]
        df = pd.DataFrame(flattened)
        print(f"    ✓ GMC: {len(df):,} products, {len(df.columns)} columns")
        if use_cache:
            _gmc_save_cache(df, cache_path)
            print(f"    💾 Cached to {cache_path.name}")
        return df
    except Exception as e:
        print(f"  ⚠️  GMC failed: {e}")
        return pd.DataFrame()


def fetch_google_ads_shopping_performance_standalone(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    use_cache: bool = True,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[Dict[str, Any]]]:
    """Exact COS method inlined: cache, 14-day chunks for LIMITED_FIELDS, retries, campaign/customer fallbacks."""
    cache_path = _ads_cache_path(client_label, customer_id, start_date, end_date)
    if use_cache:
        cached = _ads_load_cache(cache_path)
        if cached is not None:
            print(f"    ✅ Loaded {len(cached):,} Google Ads rows from cache")
            return cached, None

    if not use_cache:
        print("    🔄 FRESH FETCH: Google Ads from API (cache bypassed)")
    print(f"    📡 Fetching Google Ads (Customer ID: {customer_id})...")
    print(f"       Date range: {start_date} to {end_date}")

    customer_id_clean = customer_id.replace("-", "")
    use_full_query = customer_id_clean not in LIMITED_FIELDS_CUSTOMERS
    print(f"    [Ads] use_cache={use_cache} | is_limited_fields={customer_id_clean in LIMITED_FIELDS_CUSTOMERS} | query_type={'FULL' if use_full_query else 'SIMPLIFIED'}")

    error_diagnostics = {"customer_id_original": customer_id, "customer_id_cleaned": customer_id_clean}

    fetch_start = start_date
    fetch_end = end_date
    if (fetch_end - fetch_start).days > GOOGLE_ADS_MAX_DAYS:
        fetch_start = fetch_end - timedelta(days=GOOGLE_ADS_MAX_DAYS)
        print("    ⚠️  Capping date range to 3 years")

    def _build_query(c_start: date, c_end: date, simplified: bool) -> str:
        if simplified:
            return f"""
                SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.campaign_budget,
                segments.date, segments.device, segments.product_item_id, segments.product_title,
                metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.ctr, metrics.average_cpc
                FROM shopping_performance_view
                WHERE segments.date BETWEEN '{c_start.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                ORDER BY segments.date, campaign.name
            """
        return f"""
            SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.campaign_budget,
            segments.date, segments.device, segments.network_type, segments.product_item_id, segments.product_title,
            metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.ctr, metrics.average_cpc,
            metrics.search_impression_share, metrics.search_rank_lost_impression_share, metrics.search_budget_lost_impression_share
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{c_start.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
            ORDER BY segments.date, campaign.name
        """

    url = f"{GOOGLE_ADS_BASE}/customers/{customer_id_clean}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        headers["login-customer-id"] = str(config.get("login_customer_id", "") or "").replace("-", "")

    def _post_retry(json_payload, timeout_sec=180, max_retries=4):
        for attempt in range(max_retries):
            resp = requests.post(url, json=json_payload, headers=headers, timeout=timeout_sec)
            if resp.status_code in (500, 503) and attempt < max_retries - 1:
                wait = 2 * (2 ** attempt)
                print(f"    [Ads] HTTP {resp.status_code} — retry {attempt + 1}/{max_retries} in {wait}s...")
                time.sleep(wait)
                continue
            return resp
        return resp

    rows = []
    use_simplified = not use_full_query
    chunk_days = GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS if customer_id_clean in LIMITED_FIELDS_CUSTOMERS else GOOGLE_ADS_CHUNK_DAYS
    if customer_id_clean in LIMITED_FIELDS_CUSTOMERS:
        print(f"    [Ads] LIMITED_FIELDS: using {chunk_days}-day chunks")

    if customer_id_clean in LIMITED_FIELDS_CUSTOMERS and not use_full_query:
        print("    [Ads] LIMITED_FIELDS: probing FULL for 1 day...")
        probe_end = min(fetch_start + timedelta(days=1), fetch_end)
        try:
            r = _post_retry({"query": _build_query(fetch_start, probe_end, False)}, timeout_sec=60)
            if r.status_code == 200:
                use_full_query = True
                use_simplified = False
                print("    [Ads] Probe: FULL accepted.")
            else:
                print(f"    [Ads] Probe: FULL returned {r.status_code} — using SIMPLIFIED.")
        except Exception as e:
            print(f"    [Ads] Probe failed ({e}) — using SIMPLIFIED.")

    try:
        d = fetch_start
        while d < fetch_end:
            c_end = min(d + timedelta(days=chunk_days), fetch_end)
            q = _build_query(d, c_end, use_simplified)
            response = _post_retry({"query": q})

            if response.status_code == 400 and use_full_query and not use_simplified:
                print("    ⚠️  400 — switching to SIMPLIFIED")
                use_simplified = True
                q = _build_query(d, c_end, True)
                response = _post_retry({"query": q})

            response.raise_for_status()
            data = response.json()

            # v23 REST API returns camelCase and may return numbers as strings; support both
            def _num(v, default=0):
                if v is None: return default
                try: return float(v)
                except (TypeError, ValueError): return default
            for batch in (data if isinstance(data, list) else [data]):
                for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                    camp = x.get("campaign", {}) or {}
                    seg = x.get("segments", {}) or {}
                    m = x.get("metrics", {}) or {}
                    row = {
                        "Campaign Name": camp.get("name", ""),
                        "Date": seg.get("date", ""),
                        "Device": seg.get("device", ""),
                        "Product Item ID": seg.get("product_item_id") or seg.get("productItemId", ""),
                        "Product Title": seg.get("product_title") or seg.get("productTitle", ""),
                        "Clicks": int(_num(m.get("clicks") or m.get("clicks", 0))),
                        "Impressions": int(_num(m.get("impressions") or m.get("impressions", 0))),
                        "Conversions": _num(m.get("conversions") or m.get("conversions", 0)),
                    }
                    cost_micros = _num(m.get("cost_micros") or m.get("costMicros"), 0)
                    row["Cost (USD)"] = cost_micros / 1_000_000 if cost_micros else 0
                    cv = _num(m.get("conversions_value") or m.get("conversionsValue"), 0)
                    row["Conversion Value (USD)"] = cv
                    row["CTR (%)"] = _num(m.get("ctr", 0)) * 100
                    acpc = m.get("average_cpc") or m.get("averageCpc") or {}
                    acpc_micros = _num(acpc.get("micros", 0), 0) if isinstance(acpc, dict) else 0
                    row["Avg CPC (USD)"] = acpc_micros / 1_000_000 if acpc_micros else 0
                    rows.append(row)
            d = c_end

        df = pd.DataFrame(rows)
        print(f"    [Ads] shopping_performance_view: {len(rows):,} rows.")

        if df.empty and (customer_id_clean in LIMITED_FIELDS_CUSTOMERS or use_simplified):
            print("    [Ads] Shopping 0 rows; trying campaign/customer fallbacks...")
            try:
                camp_rows = []
                d = fetch_start
                while d < fetch_end:
                    c_end = min(d + timedelta(days=chunk_days), fetch_end)
                    q_c = f"SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value FROM campaign WHERE segments.date BETWEEN '{d.strftime('%Y-%m-%d')}' AND '{c_end.strftime('%Y-%m-%d')}' AND campaign.advertising_channel_type IN ('SHOPPING', 'PERFORMANCE_MAX') ORDER BY segments.date"
                    r = _post_retry({"query": q_c})
                    r.raise_for_status()
                    data = r.json()
                    for batch in (data if isinstance(data, list) else [data]):
                        for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                            seg = x.get("segments", {}) or {}
                            m = x.get("metrics", {}) or {}
                            cost_m = _num(m.get("cost_micros") or m.get("costMicros"), 0)
                            cv = _num(m.get("conversions_value") or m.get("conversionsValue"), 0)
                            camp_rows.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": cv})
                    d = c_end
                if camp_rows:
                    cdf = pd.DataFrame(camp_rows)
                    cdf["Date"] = pd.to_datetime(cdf["Date"], errors="coerce")
                    by = cdf.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                    if by["Cost (USD)"].sum() > 0:
                        df = pd.DataFrame([{"Campaign Name": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (campaign)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0} for _, r in by.iterrows()])
                        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                        print("    ✅ Built from campaign (SHOPPING/PMax) fallback.")
            except Exception as e:
                print(f"    ⚠️  Fallback failed: {e}")

        if not df.empty:
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
            if use_cache:
                _ads_save_cache(df, cache_path)
                print(f"    💾 Cached to {cache_path.name}")
        error_diagnostics["success"] = True
        return df, error_diagnostics

    except requests.exceptions.HTTPError as e:
        print(f"    ❌ HTTP Error: {e}")
        error_diagnostics["success"] = False
        error_diagnostics["error"] = str(e)
        if use_cache:
            other = _ads_find_any_cache(client_label, customer_id_clean)
            if other and other != cache_path:
                cached = _ads_load_cache(other)
                if cached is not None and not cached.empty:
                    print(f"    ✅ Using existing cache (API 500): {other.name} ({len(cached):,} rows)")
                    return cached, error_diagnostics
        return pd.DataFrame(), error_diagnostics
    except Exception as e:
        print(f"    ❌ Error: {e}")
        error_diagnostics["success"] = False
        error_diagnostics["error"] = str(e)
        return pd.DataFrame(), error_diagnostics


# Optional GA4/Ads libs
try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import RunReportRequest, Dimension, Metric, DateRange
    from google.oauth2.credentials import Credentials
    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False


def load_oauth_config():
    """Load Ads OAuth strictly from google-ads.yaml (unified format, same as abtestingJ)."""
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {CONFIG_PATH}. Unified configuration is required.")
    config = yaml.safe_load(CONFIG_PATH.read_text()) or {}
    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    client_id = ads.get("client_id") or config.get("client_id")
    client_secret = ads.get("client_secret") or config.get("client_secret")
    if not developer_token or not refresh_token:
        raise RuntimeError("google-ads.yaml missing developer_token or refresh_token")
    if not client_id or not client_secret:
        raise RuntimeError("google-ads.yaml missing client_id or client_secret (ensure they are under the 'ads' section)")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": str(developer_token),
        "login_customer_id": str(login_customer_id) if login_customer_id else "",
    }


def fetch_ads_access_token(oauth_cfg):
    """Same as COS: exchange refresh token for access token."""
    r = requests.post(
        TOKEN_URL,
        data={
            "refresh_token": oauth_cfg["refresh_token"],
            "client_id": oauth_cfg["client_id"],
            "client_secret": oauth_cfg["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def ga4_authenticate():
    """Same as COS: GA4 client from ga4 section in google-ads.yaml."""
    if not GA4_AVAILABLE:
        print("  ⚠️  GA4 libraries not available (install google-analytics-data)")
        return None
    if not CONFIG_PATH.exists():
        print(f"  ⚠️  Config not found: {CONFIG_PATH}")
        return None
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    ga4 = config.get("ga4", {})
    if not ga4.get("refresh_token"):
        print("  ⚠️  GA4 config missing refresh_token in google-ads.yaml (ga4 section)")
        return None
    creds = Credentials(
        token=None,
        refresh_token=ga4.get("refresh_token"),
        token_uri=TOKEN_URL,
        client_id=ga4.get("client_id"),
        client_secret=ga4.get("client_secret"),
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    return BetaAnalyticsDataClient(credentials=creds)


def fetch_ga4_product(ga4_id, client, start_date, end_date):
    """Same as COS: GA4 report with dimensions date, itemName (Item Name); metrics itemRevenue, itemsPurchased (Transactions)."""
    if not GA4_AVAILABLE or client is None:
        return pd.DataFrame()
    request = RunReportRequest(
        property=f"properties/{ga4_id}",
        dimensions=[Dimension(name="date"), Dimension(name="itemName")],
        metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    try:
        response = client.run_report(request)
    except Exception as e:
        print(f"  ⚠️  GA4 product report failed: {e}")
        return pd.DataFrame()
    rows = []
    for row in response.rows:
        rows.append({
            "Date": row.dimension_values[0].value,
            "Item Name": row.dimension_values[1].value or "Uncategorized",
            "Revenue": float(row.metric_values[0].value),
            "Transactions": float(row.metric_values[1].value),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df["Item Name"] = df["Item Name"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
    return df


def fetch_ga4_region(ga4_id, client, start_date, end_date):
    """GA4 report with dimensions date, region (State); metrics itemRevenue, itemsPurchased (Transactions)."""
    if not GA4_AVAILABLE or client is None:
        return pd.DataFrame()
    request = RunReportRequest(
        property=f"properties/{ga4_id}",
        dimensions=[Dimension(name="date"), Dimension(name="region")],
        metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    try:
        response = client.run_report(request)
    except Exception as e:
        print(f"  ⚠️  GA4 region (state) report failed: {e}")
        return pd.DataFrame()
    rows = []
    for row in response.rows:
        rows.append({
            "Date": row.dimension_values[0].value,
            "State": row.dimension_values[1].value or "(not set)",
            "Revenue": float(row.metric_values[0].value),
            "Transactions": float(row.metric_values[1].value),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df["State"] = df["State"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
    return df


def fetch_ga4_product_region(ga4_id, client, start_date, end_date):
    """GA4 report with dimensions date, itemName, region (State); metrics itemRevenue, itemsPurchased.
    For full merge: Date + Product + State."""
    if not GA4_AVAILABLE or client is None:
        return pd.DataFrame()
    request = RunReportRequest(
        property=f"properties/{ga4_id}",
        dimensions=[Dimension(name="date"), Dimension(name="itemName"), Dimension(name="region")],
        metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    try:
        response = client.run_report(request)
    except Exception as e:
        print(f"  ⚠️  GA4 product+region report failed: {e}")
        return pd.DataFrame()
    rows = []
    for row in response.rows:
        rows.append({
            "Date": row.dimension_values[0].value,
            "Item Name": row.dimension_values[1].value or "Uncategorized",
            "State": row.dimension_values[2].value or "(not set)",
            "Revenue": float(row.metric_values[0].value),
            "Transactions": float(row.metric_values[1].value),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df["Item Name"] = df["Item Name"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
        df["State"] = df["State"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
    return df


def _norm_product(s) -> str:
    """Normalize product name for merge: strip, lowercase; empty/na -> ''."""
    if pd.isna(s) or s is None:
        return ""
    return str(s).strip().lower()


def merge_ga4_ads_only(
    ga4_product_df: pd.DataFrame,
    ads_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, bool]:
    """
    Merge GA4 (product) and Google Ads only. One dataset: Date + Product (Item Name) + 6 metrics
    (Revenue, Transactions, Impressions, Clicks, Cost (USD), Conversions, Conversion Value (USD)).
    Join on Date + normalized product name when Ads has product-level data; otherwise Date only.
    Returns (merged_df, used_product_level).
    """
    empty = pd.DataFrame()
    if ga4_product_df is None or ga4_product_df.empty:
        return empty, False
    if ads_df is None or ads_df.empty:
        return empty, False

    ga4 = ga4_product_df.copy()
    ads = ads_df.copy()
    ga4["Date"] = pd.to_datetime(ga4["Date"], errors="coerce")
    ads["Date"] = pd.to_datetime(ads["Date"], errors="coerce")
    ga4 = ga4.dropna(subset=["Date"])
    ads = ads.dropna(subset=["Date"])

    # Normalize product names
    ga4["_product_norm"] = ga4["Item Name"].map(_norm_product)
    if "Product Title" in ads.columns:
        ads["_product_norm"] = ads["Product Title"].map(_norm_product)
    else:
        ads["_product_norm"] = ""

    # Decide product-level vs date-only: use product-level if Ads has meaningful product titles
    ads_titles = ads["_product_norm"].dropna().replace("", pd.NA).dropna()
    use_product_level = (
        "Product Title" in ads.columns
        and len(ads_titles) > 0
        and (ads_titles != "all (campaign)").any()
    )

    ads_numeric = [c for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"] if c in ads.columns]
    # Coerce Ads numeric columns so aggregation sums numbers, not strings
    for c in ads_numeric:
        ads[c] = pd.to_numeric(ads[c], errors="coerce").fillna(0)

    if use_product_level:
        ga4["_date"] = ga4["Date"].dt.normalize()
        agg_dict = {c: "sum" for c in ads_numeric if c in ads.columns}
        ads["_date"] = ads["Date"].dt.normalize()
        if agg_dict:
            ads_agg = ads.groupby(["_date", "_product_norm"], as_index=False).agg(agg_dict)
        else:
            ads_agg = ads[["_date", "_product_norm"]].drop_duplicates()
            for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
                ads_agg[c] = 0
        ads_agg = ads_agg.rename(columns={"_date": "Date"})
        # Aggregate GA4 by (Date, _product_norm) → Date + Product + metrics
        ga4_agg = ga4.groupby(["_date", "_product_norm"], as_index=False).agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
        ga4_agg = ga4_agg.rename(columns={"_date": "Date"})
        merged = pd.merge(
            ga4_agg,
            ads_agg,
            on=["Date", "_product_norm"],
            how="outer",
            suffixes=("", "_ads"),
        )
        for c in list(merged.columns):
            if c.endswith("_ads") and c.replace("_ads", "") in merged.columns:
                merged = merged.drop(columns=[c])
        merged = merged.fillna(0)
        for col in ["Revenue", "Transactions", "Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
            if col in merged.columns:
                merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0)
        if "Item Name" not in merged.columns and "_product_norm" in merged.columns:
            merged["Item Name"] = merged["_product_norm"]
        merged = merged.drop(columns=["_product_norm"], errors="ignore")
        return merged, True

    # Date-only merge (use explicit column so groupby result has "Date" for merge)
    ga4["_date"] = ga4["Date"].dt.normalize()
    ga4_by_date = ga4.groupby("_date", as_index=False).agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
    ga4_by_date = ga4_by_date.rename(columns={"_date": "Date"})
    agg_dict = {c: "sum" for c in ads_numeric if c in ads.columns}
    if not agg_dict:
        ga4_by_date["Impressions"] = 0
        ga4_by_date["Clicks"] = 0
        ga4_by_date["Cost (USD)"] = 0.0
        ga4_by_date["Conversions"] = 0
        ga4_by_date["Conversion Value (USD)"] = 0.0
        return ga4_by_date, False
    ads["_date"] = ads["Date"].dt.normalize()
    ads_by_date = ads.groupby("_date", as_index=False).agg(agg_dict)
    ads_by_date = ads_by_date.rename(columns={"_date": "Date"})
    merged = pd.merge(ga4_by_date, ads_by_date, on="Date", how="outer").fillna(0)
    for col in ["Revenue", "Transactions", "Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
        if col in merged.columns:
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0)
    return merged, False


def merge_ga4_ads_state_only(
    ga4_region_df: pd.DataFrame,
    ads_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Merge GA4 by State and Google Ads only. One dataset: Date + State + 6 metrics
    (Revenue, Transactions, Impressions, Clicks, Cost (USD), Conversions, Conversion Value (USD)).
    Ads has no state breakdown, so aggregate Ads by Date and attach to each (Date, State) row.
    """
    empty = pd.DataFrame()
    if ga4_region_df is None or ga4_region_df.empty:
        return empty
    ga4 = ga4_region_df.copy()
    ga4["Date"] = pd.to_datetime(ga4["Date"], errors="coerce")
    ga4 = ga4.dropna(subset=["Date"])
    if ads_df is None or ads_df.empty:
        for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
            ga4[c] = 0
        return ga4
    ads = ads_df.copy()
    ads["Date"] = pd.to_datetime(ads["Date"], errors="coerce")
    ads = ads.dropna(subset=["Date"])
    ads_numeric = [c for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"] if c in ads.columns]
    for c in ads_numeric:
        ads[c] = pd.to_numeric(ads[c], errors="coerce").fillna(0)
    agg_dict = {c: "sum" for c in ads_numeric if c in ads.columns}
    if not agg_dict:
        for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
            ga4[c] = 0
        return ga4
    ads["_date"] = ads["Date"].dt.normalize()
    ads_by_date = ads.groupby("_date", as_index=False).agg(agg_dict)
    ads_by_date = ads_by_date.rename(columns={"_date": "Date"})
    ga4["_date"] = ga4["Date"].dt.normalize()
    merged = pd.merge(ga4, ads_by_date, left_on="_date", right_on="Date", how="left")
    merged = merged.drop(columns=["_date"], errors="ignore")
    if "Date_y" in merged.columns:
        merged = merged.drop(columns=["Date_y"])
    if "Date_x" in merged.columns:
        merged = merged.rename(columns={"Date_x": "Date"})
    merged = merged.fillna(0)
    for col in ["Revenue", "Transactions", "Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
        if col in merged.columns:
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0)
    return merged


def merge_ga4_ads_full(
    ga4_product_region_df: pd.DataFrame,
    ads_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Full merge: Date + Product + State + all metrics.
    GA4 (Date, Item Name, State) joined with Ads on Date + normalized product name.
    One row per (Date, Product, State). Ads metrics attached per (Date, Product); no state in Ads.
    """
    empty = pd.DataFrame()
    if ga4_product_region_df is None or ga4_product_region_df.empty:
        return empty
    ga4 = ga4_product_region_df.copy()
    ga4["Date"] = pd.to_datetime(ga4["Date"], errors="coerce")
    ga4 = ga4.dropna(subset=["Date"])
    ga4["_product_norm"] = ga4["Item Name"].map(_norm_product)
    if ads_df is None or ads_df.empty:
        for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
            ga4[c] = 0
        return ga4.drop(columns=["_product_norm"], errors="ignore")
    ads = ads_df.copy()
    ads["Date"] = pd.to_datetime(ads["Date"], errors="coerce")
    ads = ads.dropna(subset=["Date"])
    if "Product Title" in ads.columns:
        ads["_product_norm"] = ads["Product Title"].map(_norm_product)
    else:
        ads["_product_norm"] = ""
    ads_numeric = [c for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"] if c in ads.columns]
    for c in ads_numeric:
        ads[c] = pd.to_numeric(ads[c], errors="coerce").fillna(0)
    agg_dict = {c: "sum" for c in ads_numeric if c in ads.columns}
    if not agg_dict:
        for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
            ga4[c] = 0
        return ga4.drop(columns=["_product_norm"], errors="ignore")
    ads["_date"] = ads["Date"].dt.normalize()
    ads_agg = ads.groupby(["_date", "_product_norm"], as_index=False).agg(agg_dict)
    ads_agg = ads_agg.rename(columns={"_date": "Date"})
    ga4["_date"] = ga4["Date"].dt.normalize()
    merged = pd.merge(ga4, ads_agg, left_on=["_date", "_product_norm"], right_on=["Date", "_product_norm"], how="left")
    merged = merged.drop(columns=["_date", "_product_norm"], errors="ignore")
    if "Date_y" in merged.columns:
        merged = merged.drop(columns=["Date_y"])
    if "Date_x" in merged.columns:
        merged = merged.rename(columns={"Date_x": "Date"})
    merged = merged.fillna(0)
    for col in ["Revenue", "Transactions", "Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
        if col in merged.columns:
            merged[col] = pd.to_numeric(merged[col], errors="coerce").fillna(0)
    # Order: Date, Item Name, State, then metrics
    cols = ["Date", "Item Name", "State"] + [c for c in merged.columns if c not in ("Date", "Item Name", "State")]
    merged = merged[[c for c in cols if c in merged.columns]]
    return merged


def full_merged_to_product_inputs(full_merged: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    From full merged (Date + Product + State), derive inputs for product A/B test.
    Returns (ga4_product_df, ads_df) with same shape/columns as expected by run_ab_test_per_product.
    - ga4_product_df: one row per (Date, Item Name), sum Revenue & Transactions over State.
    - ads_df: one row per (Date, Product Title), Ads metrics (one per Date+Product, not summed over State).
    """
    if full_merged is None or full_merged.empty:
        return pd.DataFrame(), pd.DataFrame()
    full = full_merged.copy()
    full["Date"] = pd.to_datetime(full["Date"], errors="coerce")
    full["_date"] = full["Date"].dt.normalize()
    ga4_product = (
        full.groupby(["_date", "Item Name"], as_index=False)
        .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
    )
    ga4_product = ga4_product.rename(columns={"_date": "Date"})
    ads_cols = ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]
    ads_agg = {c: "max" for c in ads_cols if c in full.columns}
    if not ads_agg:
        ads_df = ga4_product[["Date", "Item Name"]].drop_duplicates()
        ads_df = ads_df.rename(columns={"Item Name": "Product Title"})
        for c in ads_cols:
            ads_df[c] = 0.0
    else:
        ads_df = (
            full.groupby(["_date", "Item Name"], as_index=False)
            .agg(ads_agg)
        )
        ads_df = ads_df.rename(columns={"_date": "Date", "Item Name": "Product Title"})
    return ga4_product, ads_df


def full_merged_to_state_inputs(full_merged: pd.DataFrame) -> pd.DataFrame:
    """
    From full merged (Date + Product + State), derive ga4_region_df for state A/B test.
    Returns ga4_region_df: one row per (Date, State), sum Revenue & Transactions over Product, US states only.
    """
    if full_merged is None or full_merged.empty:
        return pd.DataFrame()
    full = full_merged.copy()
    full["Date"] = pd.to_datetime(full["Date"], errors="coerce")
    full["_date"] = full["Date"].dt.normalize()
    region = (
        full.groupby(["_date", "State"], as_index=False)
        .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
    )
    region = region.rename(columns={"_date": "Date"})
    region = region[region["State"].isin(US_STATES)]
    return region


def write_ga4_ads_merged_eda_report(
    out_path: Path,
    merged_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    client_name: str,
    merge_level_label: str,
) -> None:
    """Write EDA of the GA4 + Google Ads merged dataset to a .txt report.
    merge_level_label: e.g. 'Date + Product (normalized name)' or 'Date + State (Ads account-level by date)'.
    """
    lines = [
        "=" * 80,
        "GA4 + GOOGLE ADS MERGED — EDA (no GMC, no margin)",
        "=" * 80,
        f"Generated: {date.today().isoformat()}",
        f"Client: {client_name}",
        f"Date range: {start_date} to {end_date}",
        f"Merge level: {merge_level_label}",
        "",
    ]
    if merged_df is None or merged_df.empty:
        lines.append("  No merged data (GA4 or Ads missing/empty).")
        lines.append("")
        lines.append("=" * 80)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"  ✓ GA4+Ads merged EDA report saved: {out_path}")
        return

    lines.append(f"  Rows: {len(merged_df):,}")
    lines.append(f"  Columns: {list(merged_df.columns)}")
    lines.append("")

    if "Date" in merged_df.columns:
        d = pd.to_datetime(merged_df["Date"], errors="coerce").dropna()
        if not d.empty:
            lines.append(f"  Date range in data: {d.min()} to {d.max()}")
    lines.append("")

    # Match rates (rows with GA4/Ads data); coerce to numeric
    if "Revenue" in merged_df.columns and "Impressions" in merged_df.columns:
        rev = pd.to_numeric(merged_df["Revenue"], errors="coerce").fillna(0)
        trans = pd.to_numeric(merged_df["Transactions"], errors="coerce").fillna(0)
        imp = pd.to_numeric(merged_df["Impressions"], errors="coerce").fillna(0)
        clk = pd.to_numeric(merged_df["Clicks"], errors="coerce").fillna(0)
        has_ga4 = (rev + trans) != 0
        has_ads = (imp + clk) != 0
        both = has_ga4 & has_ads
        lines.append("  Match rates:")
        lines.append(f"    Rows with GA4 data: {has_ga4.sum():,} ({100 * has_ga4.mean():.1f}%)")
        lines.append(f"    Rows with Ads data: {has_ads.sum():,} ({100 * has_ads.mean():.1f}%)")
        lines.append(f"    Rows with both:     {both.sum():,} ({100 * both.mean():.1f}%)")
        if "State" in merged_df.columns:
            lines.append(f"  Unique states: {merged_df['State'].nunique():,} (Ads metrics are account-level, repeated per state per date.)")
        lines.append("")
    elif "Revenue" in merged_df.columns:
        has_ga4 = (merged_df["Revenue"].fillna(0) + merged_df["Transactions"].fillna(0)) != 0
        lines.append(f"  Rows with GA4 (Revenue/Transactions): {has_ga4.sum():,}")
        lines.append("")

    # Nulls
    lines.append("  Null counts:")
    for c in merged_df.columns:
        n = merged_df[c].isna().sum()
        if n > 0:
            lines.append(f"    {c}: {n:,}")
    if merged_df.isna().sum().sum() == 0:
        lines.append("    (none)")
    lines.append("")

    # Totals
    lines.append("  Totals (merged dataset):")
    if "State" in merged_df.columns and "Item Name" in merged_df.columns:
        lines.append("  Note: Full merge (Date + Product + State). Ads are at product level; summing over rows inflates Ads totals (same product Ads repeated per state). Revenue/Transactions are true per (Date, Product, State). For account-level Ads use product merged EDA.")
        lines.append("")
    elif "State" in merged_df.columns:
        lines.append("  Note: Ads metrics (Impressions, Clicks, Cost, Conversions, Conv. value) are repeated once per state per date; their totals below are inflated and are NOT account-level. Use GA4 totals above or the product merged EDA for true account totals.")
        lines.append("")
    for col in ["Revenue", "Transactions", "Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
        if col in merged_df.columns:
            total = pd.to_numeric(merged_df[col], errors="coerce").fillna(0).sum()
            if "USD" in col or col == "Revenue":
                lines.append(f"    {col}: {total:,.2f}")
            else:
                lines.append(f"    {col}: {total:,.0f}")
    lines.append("")
    lines.append("  Sample (first 10 rows):")
    lines.append(merged_df.head(10).to_string(index=False))
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF GA4+ADS MERGED EDA")
    lines.append("=" * 80)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✓ GA4+Ads merged EDA report saved: {out_path}")


def write_eda_report(
    out_path: Path,
    start_date: date,
    end_date: date,
    client_name: str,
    ads_df: pd.DataFrame,
    gmc_df: pd.DataFrame,
    ga4_product_df: pd.DataFrame,
    ga4_region_df: pd.DataFrame,
):
    """Write EDA of gathered data to a txt report (3 EDAs: Google Ads, GMC, GA4)."""
    lines = [
        "=" * 80,
        "AB TESTING — DATA EXTRACTION EDA",
        "=" * 80,
        f"Generated: {date.today().isoformat()}",
        f"Client: {client_name}",
        f"Date range: {start_date} to {end_date} (1 year)",
        "",
    ]

    # —— 1. Google Ads (cache or API) ——
    lines.extend(["=" * 80, "1. GOOGLE ADS (cache preferred; COS method + fallbacks)", "=" * 80])
    if ads_df is None or ads_df.empty:
        lines.append("  No data (API error or no cache).")
    else:
        lines.append(f"  Rows: {len(ads_df):,}")
        lines.append(f"  Columns: {list(ads_df.columns)}")
        if "Date" in ads_df.columns:
            d = pd.to_datetime(ads_df["Date"], errors="coerce").dropna()
            if not d.empty:
                lines.append(f"  Date range in data: {d.min()} to {d.max()}")
        lines.append("")
        lines.append("  Metrics (totals):")
        for col in ["Impressions", "Clicks", "Conversions", "Cost (USD)", "Conversion Value (USD)"]:
            if col in ads_df.columns:
                total = pd.to_numeric(ads_df[col], errors="coerce").fillna(0).sum()
                lines.append(f"    • {col}: {total:,.2f}" if "USD" in col or col == "Conversion Value (USD)" else f"    • {col}: {total:,.0f}")
        lines.append("")
        lines.append("  Key dimensions: Date, Campaign Name, Product Title (item), Device.")
        lines.append("  Sample (first 5 rows):")
        lines.append(ads_df.head(5).to_string(index=False))
    lines.append("")

    # —— 2. GMC (Google Merchant Center) ——
    lines.extend(["=" * 80, "2. GMC — PRODUCTS (Content API)", "=" * 80])
    lines.append("  Source: Google Merchant Center products list (flattened).")
    if gmc_df is None or gmc_df.empty:
        lines.append("  No data.")
    else:
        lines.append(f"  Rows: {len(gmc_df):,}")
        lines.append(f"  Columns: {list(gmc_df.columns)}")
        # Common GMC columns if present
        for col in ["title", "productId", "brand", "offerId"]:
            for c in gmc_df.columns:
                if col in c.lower() or c.endswith("." + col):
                    n = gmc_df[c].notna().sum()
                    lines.append(f"  Non-null '{c}': {n:,}")
                    break
        lines.append("  Sample (first 5 rows, first 6 cols):")
        sample_cols = list(gmc_df.columns)[:6]
        lines.append(gmc_df[sample_cols].head(5).to_string(index=False))
    lines.append("")

    # —— 3. GA4 (by Item Name + by State) ——
    lines.extend(["=" * 80, "3. GA4 — BY ITEM NAME (product) & BY STATE (region)", "=" * 80])
    lines.append("  Dimensions: Date, Item Name (itemName) and Date, State (region).")
    lines.append("  Metrics: Revenue (itemRevenue), Transactions (itemsPurchased)")
    if (ga4_product_df is None or ga4_product_df.empty) and (ga4_region_df is None or ga4_region_df.empty):
        lines.append("  No data.")
    else:
        if ga4_product_df is not None and not ga4_product_df.empty:
            lines.append("  — By Item Name —")
            lines.append(f"  Rows: {len(ga4_product_df):,}")
            rev = ga4_product_df["Revenue"].sum()
            trans = ga4_product_df["Transactions"].sum()
            lines.append(f"  Total Revenue: ${rev:,.2f} | Transactions: {trans:,.0f}")
            lines.append(f"  Unique Item Names: {ga4_product_df['Item Name'].nunique():,}")
            lines.append("  Sample:")
            lines.append(ga4_product_df.head(5).to_string(index=False))
            lines.append("")
        if ga4_region_df is not None and not ga4_region_df.empty:
            lines.append("  — By State —")
            lines.append(f"  Rows: {len(ga4_region_df):,}")
            rev = ga4_region_df["Revenue"].sum()
            trans = ga4_region_df["Transactions"].sum()
            lines.append(f"  Total Revenue: ${rev:,.2f} | Transactions: {trans:,.0f}")
            lines.append(f"  Unique States: {ga4_region_df['State'].nunique():,}")
            lines.append("  Sample:")
            lines.append(ga4_region_df.head(5).to_string(index=False))
    lines.append("")

    lines.append("=" * 80)
    lines.append("END OF EDA")
    lines.append("=" * 80)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✓ EDA report saved: {out_path}")


def run_ab_test_per_product(
    client_name: str,
    start_date: date,
    end_date: date,
    ga4_product_df: pd.DataFrame,
    ads_df: pd.DataFrame,
    client_dir: Path,
    csvs_dir: Path,
    plots_dir: Path,
    reports_dir: Path,
    date_range_label: str = "Last 365 days",
) -> None:
    """
    Run product-based A/B test: RMSE split, baseline vs test periods, Welch/Bayesian,
    CSVs (output_TEST_PRODUCTS, output_CONTROL_PRODUCTS, output_PRODUCT_BASED_SPLIT) with all metrics,
    unified report, and baseline vs test plots. Data = last year; baseline = first half, test = second half.
    """
    if not NUMPY_AVAILABLE or scipy_stats is None:
        print("  ⚠️ numpy/scipy required for A/B test. Install: pip install numpy scipy")
        return
    if ga4_product_df is None or ga4_product_df.empty:
        print("  ⚠️ No GA4 product data; skipping Per Product A/B test.")
        return

    print("  [1/7] Preparing product list from GA4 (last year)...")
    # Normalize GA4 product data
    df_ga4 = ga4_product_df.copy()
    df_ga4["Item Name"] = df_ga4["Item Name"].replace(["(not set)", "", None], "Uncategorized").fillna("Uncategorized")
    df_ga4 = df_ga4[df_ga4["Item Name"] != "Uncategorized"]

    # Aggregate by product (full year)
    products = (
        df_ga4.groupby("Item Name")
        .agg(Revenue=("Revenue", "sum"), Purchases=("Transactions", "sum"))
        .reset_index()
        .rename(columns={"Item Name": "Product"})
    )
    products = products.sort_values("Revenue", ascending=False).reset_index(drop=True)
    print("  [2/7] Merging Google Ads metrics by product (Impressions, Clicks, Conversions, Conversion Value)...")
    # Coerce Ads numeric columns first so groupby().sum() never concatenates strings
    if ads_df is not None and not ads_df.empty:
        for col in ["Impressions", "Clicks", "Conversions", "Conversion Value (USD)", "Cost (USD)"]:
            if col in ads_df.columns:
                ads_df[col] = pd.to_numeric(ads_df[col], errors="coerce").fillna(0).astype(float)
    # Ads by product (Product Title) — full year totals
    ads_cols = {"Impressions": "sum", "Clicks": "sum", "Conversions": "sum", "Conversion Value (USD)": "sum"}
    if "Cost (USD)" in (ads_df.columns if ads_df is not None else []):
        ads_cols["Cost (USD)"] = "sum"
    if ads_df is not None and not ads_df.empty and "Product Title" in ads_df.columns:
        ads_by_product = (
            ads_df.groupby("Product Title")
            .agg({k: v for k, v in ads_cols.items() if k in ads_df.columns})
            .reset_index()
            .rename(columns={"Product Title": "Product"})
        )
        products = products.merge(ads_by_product, on="Product", how="left")
    for c in ["Impressions", "Clicks", "Conversions", "Conversion Value (USD)", "Cost (USD)"]:
        if c not in products.columns:
            products[c] = 0.0
    products = products.fillna(0)
    # Coerce to numeric so sum() never concatenates (object columns can produce huge wrong numbers)
    for c in ["Impressions", "Clicks", "Conversions", "Conversion Value (USD)", "Cost (USD)", "Revenue", "Purchases"]:
        if c in products.columns:
            products[c] = pd.to_numeric(products[c], errors="coerce").fillna(0).astype(float)

    print("  [3/7] Running RMSE split optimization (Control vs Test groups)...")
    # RMSE split (50/50 on Revenue & Purchases)
    n_products = len(products)
    n_iterations = min(5000, 2 ** min(n_products, 15))
    best_rmse = float("inf")
    best_control_idx = best_test_idx = None
    np.random.seed(42)
    for _ in range(n_iterations):
        perm = np.random.permutation(n_products)
        split = n_products // 2
        c_idx, t_idx = perm[:split], perm[split:]
        c_rev = products.iloc[c_idx]["Revenue"].sum()
        c_pur = products.iloc[c_idx]["Purchases"].sum()
        t_rev = products.iloc[t_idx]["Revenue"].sum()
        t_pur = products.iloc[t_idx]["Purchases"].sum()
        tot_rev = c_rev + t_rev
        tot_pur = c_pur + t_pur
        rev_pct = (c_rev / tot_rev - 0.5) ** 2 if tot_rev else 0
        pur_pct = (c_pur / tot_pur - 0.5) ** 2 if tot_pur else 0
        rmse = np.sqrt(rev_pct + pur_pct)
        if rmse < best_rmse:
            best_rmse = rmse
            best_control_idx, best_test_idx = c_idx, t_idx

    products["Group"] = "Test Group 1"
    products.loc[products.index[list(best_control_idx)], "Group"] = "Control Group"
    products.loc[products.index[list(best_test_idx)], "Group"] = "Test Group 1"

    control_df = products[products["Group"] == "Control Group"].drop(columns=["Group"]).sort_values("Revenue", ascending=False)
    test_df = products[products["Group"] == "Test Group 1"].drop(columns=["Group"]).sort_values("Revenue", ascending=False)
    split_df = products.copy()

    # Balance metrics
    c_rev = control_df["Revenue"].sum()
    t_rev = test_df["Revenue"].sum()
    c_pur = control_df["Purchases"].sum()
    t_pur = test_df["Purchases"].sum()
    tot_rev = c_rev + t_rev
    tot_pur = c_pur + t_pur
    revenue_diff_pct = abs(c_rev - t_rev) / tot_rev * 100 if tot_rev else 0
    purch_diff_pct = abs(c_pur - t_pur) / tot_pur * 100 if tot_pur else 0
    balance_score = 100 - (revenue_diff_pct + purch_diff_pct) / 2  # used by text report; HTML uses 7-metric version later

    print("  [4/7] Computing baseline (first 6 months) and test (last 6 months) periods...")
    # Periods: baseline = first half of year, test = second half
    if relativedelta:
        mid = start_date + relativedelta(months=6)
        baseline_end = mid - timedelta(days=1)
        test_start = mid
    else:
        half_days = 182
        baseline_end = start_date + timedelta(days=half_days - 1)
        test_start = baseline_end + timedelta(days=1)

    baseline_start = start_date
    test_end = end_date
    df_ga4["Date"] = pd.to_datetime(df_ga4["Date"], errors="coerce")
    control_products = set(products[products["Group"] == "Control Group"]["Product"].tolist())
    test_products_set = set(products[products["Group"] == "Test Group 1"]["Product"].tolist())

    baseline_ga4 = df_ga4[(df_ga4["Date"] >= pd.Timestamp(baseline_start)) & (df_ga4["Date"] <= pd.Timestamp(baseline_end))]
    test_ga4 = df_ga4[(df_ga4["Date"] >= pd.Timestamp(test_start)) & (df_ga4["Date"] <= pd.Timestamp(test_end))]
    baseline_ga4 = baseline_ga4.copy()
    baseline_ga4["group"] = baseline_ga4["Item Name"].map(lambda x: "Control" if x in control_products else ("Test" if x in test_products_set else "Other"))
    test_ga4 = test_ga4.copy()
    test_ga4["group"] = test_ga4["Item Name"].map(lambda x: "Control" if x in control_products else ("Test" if x in test_products_set else "Other"))
    baseline_ga4 = baseline_ga4[baseline_ga4["group"] != "Other"]
    test_ga4 = test_ga4[test_ga4["group"] != "Other"]

    baseline_summary = baseline_ga4.groupby("group").agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()
    test_summary = test_ga4.groupby("group").agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()

    baseline_daily = baseline_ga4.groupby(["Date", "group"]).agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()
    test_daily = test_ga4.groupby(["Date", "group"]).agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()

    print("  [5/7] Running statistical tests (Welch t-test, Bayesian)...")
    # Welch t-test on daily totals
    revenue_t_stat = revenue_p_value = purchase_t_stat = purchase_p_value = None
    rev_pivot = test_daily.pivot(index="Date", columns="group", values="revenue").fillna(0)
    pur_pivot = test_daily.pivot(index="Date", columns="group", values="purchases").fillna(0)
    if "Control" in rev_pivot.columns and "Test" in rev_pivot.columns:
        c_rev_ser = rev_pivot["Control"].astype(float)
        t_rev_ser = rev_pivot["Test"].astype(float)
        if c_rev_ser.notna().sum() >= 2 and t_rev_ser.notna().sum() >= 2:
            revenue_t_stat, revenue_p_value = scipy_stats.ttest_ind(t_rev_ser.dropna(), c_rev_ser.dropna(), equal_var=False, nan_policy="omit")
    if "Control" in pur_pivot.columns and "Test" in pur_pivot.columns:
        c_pur_ser = pur_pivot["Control"].astype(float)
        t_pur_ser = pur_pivot["Test"].astype(float)
        if c_pur_ser.notna().sum() >= 2 and t_pur_ser.notna().sum() >= 2:
            purchase_t_stat, purchase_p_value = scipy_stats.ttest_ind(t_pur_ser.dropna(), c_pur_ser.dropna(), equal_var=False, nan_policy="omit")

    # Bayesian (daily difference)
    def bayes_summary(control_ser, test_ser):
        c = control_ser.dropna().astype(float)
        t = test_ser.dropna().astype(float)
        if len(c) < 2 or len(t) < 2:
            return None
        diff_mean = t.mean() - c.mean()
        pooled = (t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
        if pooled <= 0 or np.isnan(pooled):
            return None
        diff_std = np.sqrt(pooled)
        prob = 1 - scipy_stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
        ci_lo, ci_hi = scipy_stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
        n_days = min(len(c), len(t))
        return {"prob": prob, "ci_lo": ci_lo * n_days, "ci_hi": ci_hi * n_days, "significant": ci_lo > 0 or ci_hi < 0, "direction": "Test > Control" if diff_mean >= 0 else "Test < Control"}

    rev_bayes = bayes_summary(rev_pivot["Control"].astype(float), rev_pivot["Test"].astype(float)) if "Control" in rev_pivot.columns and "Test" in rev_pivot.columns else None
    pur_bayes = bayes_summary(pur_pivot["Control"].astype(float), pur_pivot["Test"].astype(float)) if "Control" in pur_pivot.columns and "Test" in pur_pivot.columns else None

    # Baseline period: Welch and Bayesian (for Baseline table columns)
    baseline_rev_pivot = baseline_daily.pivot(index="Date", columns="group", values="revenue").fillna(0)
    baseline_pur_pivot = baseline_daily.pivot(index="Date", columns="group", values="purchases").fillna(0)
    baseline_revenue_p_value = baseline_purchase_p_value = None
    baseline_rev_sig = baseline_pur_sig = False
    baseline_rev_bayes = baseline_pur_bayes = None
    if "Control" in baseline_rev_pivot.columns and "Test" in baseline_rev_pivot.columns:
        br_c = baseline_rev_pivot["Control"].astype(float)
        br_t = baseline_rev_pivot["Test"].astype(float)
        if br_c.notna().sum() >= 2 and br_t.notna().sum() >= 2:
            _, baseline_revenue_p_value = scipy_stats.ttest_ind(br_t.dropna(), br_c.dropna(), equal_var=False, nan_policy="omit")
    baseline_rev_sig = baseline_revenue_p_value is not None and not (hasattr(baseline_revenue_p_value, "__float__") and np.isnan(baseline_revenue_p_value)) and baseline_revenue_p_value < 0.05
    if "Control" in baseline_rev_pivot.columns and "Test" in baseline_rev_pivot.columns:
        baseline_rev_bayes = bayes_summary(baseline_rev_pivot["Control"].astype(float), baseline_rev_pivot["Test"].astype(float))
    if "Control" in baseline_pur_pivot.columns and "Test" in baseline_pur_pivot.columns:
        bp_c = baseline_pur_pivot["Control"].astype(float)
        bp_t = baseline_pur_pivot["Test"].astype(float)
        if bp_c.notna().sum() >= 2 and bp_t.notna().sum() >= 2:
            _, baseline_purchase_p_value = scipy_stats.ttest_ind(bp_t.dropna(), bp_c.dropna(), equal_var=False, nan_policy="omit")
    baseline_pur_sig = baseline_purchase_p_value is not None and not (hasattr(baseline_purchase_p_value, "__float__") and np.isnan(baseline_purchase_p_value)) and baseline_purchase_p_value < 0.05
    if "Control" in baseline_pur_pivot.columns and "Test" in baseline_pur_pivot.columns:
        baseline_pur_bayes = bayes_summary(baseline_pur_pivot["Control"].astype(float), baseline_pur_pivot["Test"].astype(float))

    # Ads totals by period for "Google Shopping Feed Title Test" table
    ads_baseline = ads_test = None
    if ads_df is not None and not ads_df.empty and "Date" in ads_df.columns:
        ads_df = ads_df.copy()
        ads_df["Date"] = pd.to_datetime(ads_df["Date"], errors="coerce")
        ads_baseline = ads_df[(ads_df["Date"] >= pd.Timestamp(baseline_start)) & (ads_df["Date"] <= pd.Timestamp(baseline_end))]
        ads_test = ads_df[(ads_df["Date"] >= pd.Timestamp(test_start)) & (ads_df["Date"] <= pd.Timestamp(test_end))]
    baseline_imp = baseline_clicks = baseline_conv = baseline_cv = baseline_cost = 0.0
    test_imp = test_clicks = test_conv = test_cv = test_cost = 0.0
    if ads_baseline is not None and not ads_baseline.empty:
        baseline_imp = float(pd.to_numeric(ads_baseline["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in ads_baseline.columns else 0.0
        baseline_clicks = float(pd.to_numeric(ads_baseline["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in ads_baseline.columns else 0.0
        baseline_conv = float(pd.to_numeric(ads_baseline["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in ads_baseline.columns else 0.0
        baseline_cv = float(pd.to_numeric(ads_baseline["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in ads_baseline.columns else 0.0
        baseline_cost = float(pd.to_numeric(ads_baseline["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in ads_baseline.columns else 0.0
    if ads_test is not None and not ads_test.empty:
        test_imp = float(pd.to_numeric(ads_test["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in ads_test.columns else 0.0
        test_clicks = float(pd.to_numeric(ads_test["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in ads_test.columns else 0.0
        test_conv = float(pd.to_numeric(ads_test["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in ads_test.columns else 0.0
        test_cv = float(pd.to_numeric(ads_test["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in ads_test.columns else 0.0
        test_cost = float(pd.to_numeric(ads_test["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in ads_test.columns else 0.0

    baseline_revenue = float(pd.to_numeric(baseline_ga4["Revenue"], errors="coerce").fillna(0).sum())
    baseline_purchases = int(pd.to_numeric(baseline_ga4["Transactions"], errors="coerce").fillna(0).sum())
    test_revenue = float(pd.to_numeric(test_ga4["Revenue"], errors="coerce").fillna(0).sum())
    test_purchases = int(pd.to_numeric(test_ga4["Transactions"], errors="coerce").fillna(0).sum())
    roas_baseline = (baseline_revenue / baseline_cost) if baseline_cost else 0
    roas_test = (test_revenue / test_cost) if test_cost else 0

    # Ads by group (Control vs Test) for Part 2 — filter by Product Title in control_products / test_products_set
    def _ads_sum(df_sub, col, control_set, test_set):
        if df_sub is None or df_sub.empty or col not in df_sub.columns:
            return 0.0, 0.0
        if "Product Title" not in df_sub.columns:
            return float(pd.to_numeric(df_sub[col], errors="coerce").fillna(0).sum()), 0.0
        c = df_sub[df_sub["Product Title"].isin(control_set)]
        t = df_sub[df_sub["Product Title"].isin(test_set)]
        return float(pd.to_numeric(c[col], errors="coerce").fillna(0).sum()), float(pd.to_numeric(t[col], errors="coerce").fillna(0).sum())
    baseline_imp_c, baseline_imp_t = _ads_sum(ads_baseline, "Impressions", control_products, test_products_set)
    baseline_clicks_c, baseline_clicks_t = _ads_sum(ads_baseline, "Clicks", control_products, test_products_set)
    baseline_cost_c, baseline_cost_t = _ads_sum(ads_baseline, "Cost (USD)", control_products, test_products_set)
    baseline_conv_c, baseline_conv_t = _ads_sum(ads_baseline, "Conversions", control_products, test_products_set)
    baseline_cv_c, baseline_cv_t = _ads_sum(ads_baseline, "Conversion Value (USD)", control_products, test_products_set)
    test_imp_c, test_imp_t = _ads_sum(ads_test, "Impressions", control_products, test_products_set)
    test_clicks_c, test_clicks_t = _ads_sum(ads_test, "Clicks", control_products, test_products_set)
    test_cost_c, test_cost_t = _ads_sum(ads_test, "Cost (USD)", control_products, test_products_set)
    test_conv_c, test_conv_t = _ads_sum(ads_test, "Conversions", control_products, test_products_set)
    test_cv_c, test_cv_t = _ads_sum(ads_test, "Conversion Value (USD)", control_products, test_products_set)

    # Daily ads by group for extra statistical tests (Impressions, Clicks, Cost, Conversions, Conv. value)
    extra_stats = {}
    extra_bayes = {}
    if ads_test is not None and not ads_test.empty and "Product Title" in ads_test.columns and "Date" in ads_test.columns:
        ads_grp = ads_test.copy()
        ads_grp["group"] = ads_grp["Product Title"].map(lambda x: "Control" if x in control_products else ("Test" if x in test_products_set else "Other"))
        ads_grp = ads_grp[ads_grp["group"] != "Other"]
        if not ads_grp.empty:
            for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
                if c not in ads_grp.columns:
                    ads_grp[c] = 0
                ads_grp[c] = pd.to_numeric(ads_grp[c], errors="coerce").fillna(0)
            ads_daily = ads_grp.groupby(["Date", "group"]).agg(
                impressions=("Impressions", "sum"),
                clicks=("Clicks", "sum"),
                cost=("Cost (USD)", "sum"),
                conversions=("Conversions", "sum"),
                conv_value=("Conversion Value (USD)", "sum"),
            ).reset_index()
            for metric_key, col in [("Impressions", "impressions"), ("Clicks", "clicks"), ("Cost", "cost"), ("Conversions", "conversions"), ("Conv. value", "conv_value")]:
                pivot = ads_daily.pivot(index="Date", columns="group", values=col).fillna(0)
                if "Control" in pivot.columns and "Test" in pivot.columns:
                    c_ser = pivot["Control"].astype(float)
                    t_ser = pivot["Test"].astype(float)
                    if c_ser.notna().sum() >= 2 and t_ser.notna().sum() >= 2:
                        t_stat, p_val = scipy_stats.ttest_ind(t_ser.dropna(), c_ser.dropna(), equal_var=False, nan_policy="omit")
                        extra_stats[metric_key] = {"t_stat": t_stat, "p_value": p_val, "sig": p_val < 0.05, "dir": "Test > Control" if t_stat > 0 else "Test < Control"}
                    else:
                        extra_stats[metric_key] = None
                    extra_bayes[metric_key] = bayes_summary(pivot["Control"].astype(float), pivot["Test"].astype(float))
                else:
                    extra_stats[metric_key] = extra_bayes[metric_key] = None
        else:
            for k in ["Impressions", "Clicks", "Cost", "Conversions", "Conv. value"]:
                extra_stats[k] = extra_bayes[k] = None
    else:
        for k in ["Impressions", "Clicks", "Cost", "Conversions", "Conv. value"]:
            extra_stats[k] = extra_bayes[k] = None

    # Daily ads by group for BASELINE (Welch + Bayesian for Baseline table)
    baseline_extra_stats = {}
    baseline_extra_bayes = {}
    if ads_baseline is not None and not ads_baseline.empty and "Product Title" in ads_baseline.columns and "Date" in ads_baseline.columns:
        ads_bl = ads_baseline.copy()
        ads_bl["group"] = ads_bl["Product Title"].map(lambda x: "Control" if x in control_products else ("Test" if x in test_products_set else "Other"))
        ads_bl = ads_bl[ads_bl["group"] != "Other"]
        if not ads_bl.empty:
            for c in ["Impressions", "Clicks", "Cost (USD)", "Conversions", "Conversion Value (USD)"]:
                if c not in ads_bl.columns:
                    ads_bl[c] = 0
                ads_bl[c] = pd.to_numeric(ads_bl[c], errors="coerce").fillna(0)
            ads_baseline_daily = ads_bl.groupby(["Date", "group"]).agg(
                impressions=("Impressions", "sum"),
                clicks=("Clicks", "sum"),
                cost=("Cost (USD)", "sum"),
                conversions=("Conversions", "sum"),
                conv_value=("Conversion Value (USD)", "sum"),
            ).reset_index()
            for metric_key, col in [("Impressions", "impressions"), ("Clicks", "clicks"), ("Cost", "cost"), ("Conversions", "conversions"), ("Conv. value", "conv_value")]:
                pivot = ads_baseline_daily.pivot(index="Date", columns="group", values=col).fillna(0)
                if "Control" in pivot.columns and "Test" in pivot.columns:
                    c_ser = pivot["Control"].astype(float)
                    t_ser = pivot["Test"].astype(float)
                    if c_ser.notna().sum() >= 2 and t_ser.notna().sum() >= 2:
                        _, p_val = scipy_stats.ttest_ind(t_ser.dropna(), c_ser.dropna(), equal_var=False, nan_policy="omit")
                        baseline_extra_stats[metric_key] = {"p_value": p_val, "sig": p_val < 0.05}
                    else:
                        baseline_extra_stats[metric_key] = None
                    baseline_extra_bayes[metric_key] = bayes_summary(pivot["Control"].astype(float), pivot["Test"].astype(float))
                else:
                    baseline_extra_stats[metric_key] = baseline_extra_bayes[metric_key] = None
        else:
            for k in ["Impressions", "Clicks", "Cost", "Conversions", "Conv. value"]:
                baseline_extra_stats[k] = baseline_extra_bayes[k] = None
    else:
        for k in ["Impressions", "Clicks", "Cost", "Conversions", "Conv. value"]:
            baseline_extra_stats[k] = baseline_extra_bayes[k] = None

    # Period-over-period (Baseline vs Test totals): daily series → Welch + P(Test>Baseline)
    period_totals_stats = {}
    def _daily_totals_ga4(df, rev_col="Revenue", pur_col="Transactions"):
        if df is None or df.empty: return None, None
        d = df.copy()
        d["_date"] = pd.to_datetime(d["Date"], errors="coerce").dt.normalize()
        d = d.dropna(subset=["_date"])
        by_date = d.groupby("_date").agg(revenue=(rev_col, "sum"), purchases=(pur_col, "sum")).reset_index()
        by_date["revenue"] = pd.to_numeric(by_date["revenue"], errors="coerce").fillna(0)
        by_date["purchases"] = pd.to_numeric(by_date["purchases"], errors="coerce").fillna(0)
        return by_date["revenue"].values, by_date["purchases"].values
    bl_rev_d, bl_pur_d = _daily_totals_ga4(baseline_ga4, "Revenue", "Transactions")
    te_rev_d, te_pur_d = _daily_totals_ga4(test_ga4, "Revenue", "Transactions")
    for name, bl_ser, te_ser in [
        ("Revenue", bl_rev_d, te_rev_d),
        ("Purchases", bl_pur_d, te_pur_d),
    ]:
        if bl_ser is not None and te_ser is not None and len(bl_ser) >= 2 and len(te_ser) >= 2:
            _, welch_p = scipy_stats.ttest_ind(te_ser, bl_ser, equal_var=False, nan_policy="omit")
            bayes = bayes_summary(pd.Series(bl_ser), pd.Series(te_ser))
            period_totals_stats[name] = {"welch_p": welch_p, "sig": welch_p < 0.05 if not (hasattr(welch_p, "__float__") and np.isnan(welch_p)) else False, "prob": bayes["prob"] if bayes else None}
        else:
            period_totals_stats[name] = {"welch_p": None, "sig": False, "prob": None}
    for metric_key, col in [
        ("Impressions", "Impressions"), ("Clicks", "Clicks"), ("Cost", "Cost (USD)"), ("Conversions", "Conversions"), ("Conv. value", "Conversion Value (USD)"),
    ]:
        bl_ser = te_ser = None
        if ads_baseline is not None and not ads_baseline.empty and col in ads_baseline.columns:
            ad = ads_baseline.copy()
            ad["_date"] = pd.to_datetime(ad["Date"], errors="coerce").dt.normalize()
            ad[col] = pd.to_numeric(ad[col], errors="coerce").fillna(0)
            bl = ad.groupby("_date", as_index=False)[col].sum()
            bl_ser = bl[col].values
        if ads_test is not None and not ads_test.empty and col in ads_test.columns:
            ad = ads_test.copy()
            ad["_date"] = pd.to_datetime(ad["Date"], errors="coerce").dt.normalize()
            ad[col] = pd.to_numeric(ad[col], errors="coerce").fillna(0)
            te = ad.groupby("_date", as_index=False)[col].sum()
            te_ser = te[col].values
        if bl_ser is not None and te_ser is not None and len(bl_ser) >= 2 and len(te_ser) >= 2:
            _, welch_p = scipy_stats.ttest_ind(te_ser, bl_ser, equal_var=False, nan_policy="omit")
            bayes = bayes_summary(pd.Series(bl_ser), pd.Series(te_ser))
            period_totals_stats[metric_key] = {"welch_p": welch_p, "sig": welch_p < 0.05 if not (hasattr(welch_p, "__float__") and np.isnan(welch_p)) else False, "prob": bayes["prob"] if bayes else None}
        else:
            period_totals_stats[metric_key] = {"welch_p": None, "sig": False, "prob": None}

    print("  [6/7] Writing CSVs and report (TEST, CONTROL, SPLIT + unified report)...")
    # CSVs: output_TEST_PRODUCTS_<date>.csv, output_CONTROL_PRODUCTS_<date>.csv, output_PRODUCT_BASED_SPLIT_<date>.csv
    ts = datetime.now().strftime("%Y%m%d")
    out_cols = ["Product", "Revenue", "Purchases", "Impressions", "Clicks", "Conversions", "Conversion Value (USD)"]
    if "Cost (USD)" in control_df.columns:
        out_cols = out_cols + ["Cost (USD)"]
    for col in out_cols:
        if col not in control_df.columns:
            control_df[col] = 0
        if col not in test_df.columns:
            test_df[col] = 0
        if col not in split_df.columns:
            split_df[col] = 0
    control_df[out_cols].to_csv(csvs_dir / f"output_CONTROL_PRODUCTS_{ts}.csv", index=False)
    test_df[out_cols].to_csv(csvs_dir / f"output_TEST_PRODUCTS_{ts}.csv", index=False)
    split_export = split_df[[c for c in out_cols + ["Group"] if c in split_df.columns]]
    split_export.to_csv(csvs_dir / f"output_PRODUCT_BASED_SPLIT_{ts}.csv", index=False)
    print(f"  ✓ CSVs saved to {csvs_dir}")

    # Report text (unified)
    control_baseline_rev = baseline_summary[baseline_summary["group"] == "Control"]["revenue"].sum()
    control_baseline_pur = baseline_summary[baseline_summary["group"] == "Control"]["purchases"].sum()
    test_baseline_rev = baseline_summary[baseline_summary["group"] == "Test"]["revenue"].sum()
    test_baseline_pur = baseline_summary[baseline_summary["group"] == "Test"]["purchases"].sum()
    control_test_rev = test_summary[test_summary["group"] == "Control"]["revenue"].sum()
    control_test_pur = test_summary[test_summary["group"] == "Control"]["purchases"].sum()
    test_test_rev = test_summary[test_summary["group"] == "Test"]["revenue"].sum()
    test_test_pur = test_summary[test_summary["group"] == "Test"]["purchases"].sum()

    _diff_pct_bl = lambda c, t: (abs(c - t) / (c + t) * 100) if (c + t) else 0
    balance_score_baseline = 100 - (
        _diff_pct_bl(control_baseline_rev, test_baseline_rev) + _diff_pct_bl(control_baseline_pur, test_baseline_pur)
        + _diff_pct_bl(baseline_imp_c, baseline_imp_t) + _diff_pct_bl(baseline_clicks_c, baseline_clicks_t)
        + _diff_pct_bl(baseline_cost_c, baseline_cost_t) + _diff_pct_bl(baseline_conv_c, baseline_conv_t)
        + _diff_pct_bl(baseline_cv_c, baseline_cv_t)
    ) / 7

    baseline_days = (pd.Timestamp(baseline_end) - pd.Timestamp(baseline_start)).days + 1
    test_days = (pd.Timestamp(test_end) - pd.Timestamp(test_start)).days + 1

    def _safe_int(x):
        try:
            v = float(x)
            return 0 if (v != v or v < 0) else int(min(v, 1e15))
        except (TypeError, ValueError):
            return 0

    def _safe_float(x):
        try:
            v = float(x)
            return 0.0 if (v != v or v < 0) else min(v, 1e15)
        except (TypeError, ValueError):
            return 0.0

    report_lines = [
        f"{client_name.upper()} UNIFIED PRODUCT-BASED SPLIT & MONITORING REPORT",
        "This unified report documents the product-based A/B test split generation and performance monitoring using GA4 and Google Ads data.",
        "",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "PART 1: SPLIT GENERATION",
        f"Date range: {date_range_label}",
        f"Duration: {(end_date - start_date).days + 1} days",
        f"Baseline Period: {baseline_start} to {baseline_end} ({baseline_days} days)",
        f"Test Period: {test_start} to {test_end} ({test_days} days)",
        "Splitting Dimension: Product Name (itemName)",
        "Splitting Method: RMSE Optimization Algorithm",
        "",
        "Data Overview",
        f"Total Products: {len(products):,}",
        f"Total Revenue Analyzed: ${products['Revenue'].sum():,.2f}",
        f"Total Purchases Analyzed: {int(products['Purchases'].sum()):,}",
        "",
        "Split Results",
        "Control Group:",
        f"  Count: {len(control_df)} products, Revenue: ${c_rev:,.2f} ({100*c_rev/tot_rev:.2f}%), Purchases: {int(c_pur):,} ({100*c_pur/tot_pur:.2f}%)",
        f"  Impressions: {_safe_int(baseline_imp_c + test_imp_c):,}, Clicks: {_safe_int(baseline_clicks_c + test_clicks_c):,}, Cost: ${_safe_float(baseline_cost_c + test_cost_c):,.2f}, Conversions: {_safe_int(baseline_conv_c + test_conv_c):,}, Conv. Value: ${_safe_float(baseline_cv_c + test_cv_c):,.2f}",
        "Test Group 1:",
        f"  Count: {len(test_df)} products, Revenue: ${t_rev:,.2f} ({100*t_rev/tot_rev:.2f}%), Purchases: {int(t_pur):,} ({100*t_pur/tot_pur:.2f}%)",
        f"  Impressions: {_safe_int(baseline_imp_t + test_imp_t):,}, Clicks: {_safe_int(baseline_clicks_t + test_clicks_t):,}, Cost: ${_safe_float(baseline_cost_t + test_cost_t):,.2f}, Conversions: {_safe_int(baseline_conv_t + test_conv_t):,}, Conv. Value: ${_safe_float(baseline_cv_t + test_cv_t):,.2f}",
        "",
        "Balance Quality",
        f"Balance Score: {balance_score:.2f}%",
        f"Revenue Difference: {revenue_diff_pct:.2f}%",
        f"Purchases Difference: {purch_diff_pct:.2f}%",
        "",
        "PART 2: MONITORING ANALYSIS",
        f"BASELINE PERIOD RESULTS ({baseline_start} to {baseline_end} ({baseline_days} days))",
        "Control:",
        f"  Revenue: ${control_baseline_rev:,.2f}, Purchases: {int(control_baseline_pur):,}",
        f"  Impressions: {_safe_int(baseline_imp_c):,}, Clicks: {_safe_int(baseline_clicks_c):,}, Cost: ${_safe_float(baseline_cost_c):,.2f}, Conversions: {_safe_int(baseline_conv_c):,}, Conv. Value: ${_safe_float(baseline_cv_c):,.2f}",
        "Test:",
        f"  Revenue: ${test_baseline_rev:,.2f}, Purchases: {int(test_baseline_pur):,}",
        f"  Impressions: {_safe_int(baseline_imp_t):,}, Clicks: {_safe_int(baseline_clicks_t):,}, Cost: ${_safe_float(baseline_cost_t):,.2f}, Conversions: {_safe_int(baseline_conv_t):,}, Conv. Value: ${_safe_float(baseline_cv_t):,.2f}",
        "",
        f"TEST PERIOD RESULTS ({test_start} to {test_end} ({test_days} days))",
        "Control:",
        f"  Revenue: ${control_test_rev:,.2f} ({((control_test_rev/control_baseline_rev-1)*100) if control_baseline_rev else 0:.2f}% lift), Purchases: {int(control_test_pur):,} ({((control_test_pur/control_baseline_pur-1)*100) if control_baseline_pur else 0:.2f}% lift)",
        f"  Impressions: {_safe_int(test_imp_c):,}, Clicks: {_safe_int(test_clicks_c):,}, Cost: ${_safe_float(test_cost_c):,.2f}, Conversions: {_safe_int(test_conv_c):,}, Conv. Value: ${_safe_float(test_cv_c):,.2f}",
        "Test:",
        f"  Revenue: ${test_test_rev:,.2f} ({((test_test_rev/test_baseline_rev-1)*100) if test_baseline_rev else 0:.2f}% lift), Purchases: {int(test_test_pur):,} ({((test_test_pur/test_baseline_pur-1)*100) if test_baseline_pur else 0:.2f}% lift)",
        f"  Impressions: {_safe_int(test_imp_t):,}, Clicks: {_safe_int(test_clicks_t):,}, Cost: ${_safe_float(test_cost_t):,.2f}, Conversions: {_safe_int(test_conv_t):,}, Conv. Value: ${_safe_float(test_cv_t):,.2f}",
        "",
        "Statistical Significance",
    ]
    if revenue_p_value is not None and not np.isnan(revenue_p_value):
        rev_dir = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
        report_lines.append(f"Revenue Welch t-test: t = {revenue_t_stat:.2f}, p = {revenue_p_value:.4f} — {'not significant' if revenue_p_value >= 0.05 else 'significant'} at α=0.05, {rev_dir}")
    else:
        report_lines.append("Revenue Welch t-test: Not enough data.")
    if purchase_p_value is not None and not np.isnan(purchase_p_value):
        pur_dir = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
        report_lines.append(f"Purchases Welch t-test: t = {purchase_t_stat:.2f}, p = {purchase_p_value:.4f} — {'not significant' if purchase_p_value >= 0.05 else 'significant'} at α=0.05, {pur_dir}")
    else:
        report_lines.append("Purchases Welch t-test: Not enough data.")
    report_lines.append("")
    report_lines.append("Bayesian Analysis")
    if rev_bayes:
        report_lines.append(f"Revenue: P(Test > Control) = {rev_bayes['prob']:.3f}, 95% CI: [${rev_bayes['ci_lo']:,.2f}, ${rev_bayes['ci_hi']:,.2f}] — {rev_bayes['direction']}")
    else:
        report_lines.append("Revenue: Not enough data for Bayesian estimate.")
    if pur_bayes:
        report_lines.append(f"Purchases: P(Test > Control) = {pur_bayes['prob']:.3f}, 95% CI: [{pur_bayes['ci_lo']:,.2f}, {pur_bayes['ci_hi']:,.2f}] — {pur_bayes['direction']}")
    else:
        report_lines.append("Purchases: Not enough data for Bayesian estimate.")
    for metric_key in ["Impressions", "Clicks", "Cost", "Conversions", "Conv. value"]:
        st = extra_stats.get(metric_key)
        bay = extra_bayes.get(metric_key)
        if st:
            report_lines.append(f"{metric_key} Welch t-test: t = {st['t_stat']:.2f}, p = {st['p_value']:.4f} — {'not significant' if not st['sig'] else 'significant'} at α=0.05, {st['dir']}")
        else:
            report_lines.append(f"{metric_key} Welch t-test: Not enough data.")
        if bay:
            if metric_key in ("Cost", "Conv. value"):
                report_lines.append(f"{metric_key}: P(Test > Control) = {bay['prob']:.3f}, 95% CI: [${bay['ci_lo']:,.2f}, ${bay['ci_hi']:,.2f}] — {bay['direction']}")
            else:
                report_lines.append(f"{metric_key}: P(Test > Control) = {bay['prob']:.3f}, 95% CI: [{bay['ci_lo']:,.2f}, {bay['ci_hi']:,.2f}] — {bay['direction']}")
        else:
            report_lines.append(f"{metric_key}: Not enough data for Bayesian estimate.")
    report_lines.append("")
    report_lines.append("GOOGLE SHOPPING FEED TITLE TEST METRICS")
    report_lines.append("Metric\tBaseline\tTest\tChange\t% Change")
    def _num(x):
        if x is None: return 0.0
        try: return float(x)
        except (TypeError, ValueError): return 0.0
    for label, b_val, t_val in [
        ("Impressions", baseline_imp, test_imp),
        ("Clicks", baseline_clicks, test_clicks),
        ("Cost (USD)", baseline_cost, test_cost),
        ("Conversions", baseline_conv, test_conv),
        ("Conv. value", baseline_cv, test_cv),
        ("Revenue", baseline_revenue, test_revenue),
        ("Transactions", baseline_purchases, test_purchases),
    ]:
        b, t = _num(b_val), _num(t_val)
        ch = t - b
        pct = (ch / b * 100) if b else 0
        report_lines.append(f"{label}\t{b:,.2f}\t{t:,.2f}\t{ch:,.2f}\t{pct:.2f}%")
    report_path = reports_dir / f"AB_TEST_PRODUCT_REPORT_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"  ✓ Report saved: {report_path}")

    # Build formatted metrics for HTML table (with % change for green/red) — only: Impressions, Clicks, Conversions, Conv. value, Revenue, Transactions
    metrics_rows = []
    for label, b_val, t_val in [
        ("Impressions", baseline_imp, test_imp),
        ("Clicks", baseline_clicks, test_clicks),
        ("Conversions", baseline_conv, test_conv),
        ("Conv. value", baseline_cv, test_cv),
        ("Revenue", baseline_revenue, test_revenue),
        ("Transactions", baseline_purchases, test_purchases),
    ]:
        b, t = _num(b_val), _num(t_val)
        ch = t - b
        pct = (ch / b * 100) if b else 0
        metrics_rows.append((label, b, t, ch, pct))

    # Styled HTML report (cards, table with green/red % change)
    def _esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    client_esc = _esc(client_name)
    gen_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    control_rev_pct = 100 * c_rev / tot_rev if tot_rev else 0
    control_pur_pct = 100 * c_pur / tot_pur if tot_pur else 0
    test_rev_pct = 100 * t_rev / tot_rev if tot_rev else 0
    test_pur_pct = 100 * t_pur / tot_pur if tot_pur else 0
    control_lift_rev = ((control_test_rev / control_baseline_rev - 1) * 100) if control_baseline_rev else 0
    control_lift_pur = ((control_test_pur / control_baseline_pur - 1) * 100) if control_baseline_pur else 0
    test_lift_rev = ((test_test_rev / test_baseline_rev - 1) * 100) if test_baseline_rev else 0
    test_lift_pur = ((test_test_pur / test_baseline_pur - 1) * 100) if test_baseline_pur else 0
    rev_sig = revenue_p_value is not None and not np.isnan(revenue_p_value) and revenue_p_value < 0.05
    pur_sig = purchase_p_value is not None and not np.isnan(purchase_p_value) and purchase_p_value < 0.05
    rev_dir = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
    pur_dir = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"

    def _safe_int_fmt(x, max_val=1e15):
        """Format as integer with commas; cap at max_val to avoid garbage huge numbers from bad data."""
        try:
            v = float(x)
            if np.isnan(v) or v < 0:
                return "0"
            v = min(v, max_val)
            return f"{int(v):,}"
        except (TypeError, ValueError):
            return "0"

    # Part 1 totals (all products) and by group (Control / Test)
    total_imp = float(pd.to_numeric(products["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in products.columns else 0
    total_clicks = float(pd.to_numeric(products["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in products.columns else 0
    total_cost = float(pd.to_numeric(products["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in products.columns else 0
    total_conv = float(pd.to_numeric(products["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in products.columns else 0
    total_cv = float(pd.to_numeric(products["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in products.columns else 0
    c_imp = float(pd.to_numeric(control_df["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in control_df.columns else 0
    t_imp = float(pd.to_numeric(test_df["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in test_df.columns else 0
    c_clicks = float(pd.to_numeric(control_df["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in control_df.columns else 0
    t_clicks = float(pd.to_numeric(test_df["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in test_df.columns else 0
    c_cost = float(pd.to_numeric(control_df["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in control_df.columns else 0
    t_cost = float(pd.to_numeric(test_df["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in test_df.columns else 0
    c_conv = float(pd.to_numeric(control_df["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in control_df.columns else 0
    t_conv = float(pd.to_numeric(test_df["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in test_df.columns else 0
    c_cv = float(pd.to_numeric(control_df["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in control_df.columns else 0
    t_cv = float(pd.to_numeric(test_df["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in test_df.columns else 0
    # Balance score from all 7 metrics in Split Results (same formula per metric: % gap from 50/50)
    tot_imp = c_imp + t_imp
    tot_clicks = c_clicks + t_clicks
    tot_cost = c_cost + t_cost
    tot_conv = c_conv + t_conv
    tot_cv = c_cv + t_cv
    imp_diff_pct = abs(c_imp - t_imp) / tot_imp * 100 if tot_imp else 0
    clicks_diff_pct = abs(c_clicks - t_clicks) / tot_clicks * 100 if tot_clicks else 0
    cost_diff_pct = abs(c_cost - t_cost) / tot_cost * 100 if tot_cost else 0
    conv_diff_pct = abs(c_conv - t_conv) / tot_conv * 100 if tot_conv else 0
    cv_diff_pct = abs(c_cv - t_cv) / tot_cv * 100 if tot_cv else 0
    balance_score = 100 - (revenue_diff_pct + purch_diff_pct + imp_diff_pct + clicks_diff_pct + cost_diff_pct + conv_diff_pct + cv_diff_pct) / 7

    _date_range_options = [
        ("Last 7 days", "1. Last 7 days"),
        ("Last 30 days", "2. Last 30 days"),
        ("Last 90 days", "3. Last 90 days"),
        ("Last 365 days", "4. Last 365 days"),
        ("This Month", "5. This Month"),
        ("Last Month", "6. Last Month"),
        ("This Year", "7. This Year"),
        ("Last Year", "8. Last Year"),
        ("Custom Range", "9. Custom Range"),
    ]
    _baseline_exact = str(baseline_start) + " to " + str(baseline_end)
    _test_exact = str(test_start) + " to " + str(test_end)
    _baseline_select_opts = (
        '<option value="' + _esc(_baseline_exact) + '" selected="selected">' + _esc(_baseline_exact) + '</option>'
        + "".join('<option value="' + _esc(lbl) + '">' + _esc(txt) + '</option>' for lbl, txt in _date_range_options)
    )
    _test_select_opts = (
        '<option value="' + _esc(_test_exact) + '" selected="selected">' + _esc(_test_exact) + '</option>'
        + "".join('<option value="' + _esc(lbl) + '">' + _esc(txt) + '</option>' for lbl, txt in _date_range_options)
    )
    _client_opts_html = "".join(
        '<option value="' + _esc(name) + '"' + (' selected="selected"' if name == client_name else '') + '>' + _esc(name) + '</option>'
        for name in CLIENT_IDS
    )

    html_parts = []
    html_parts.append("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>""" + _esc(client_name) + """ — A/B Test Report</title>
<style>
:root { --bg: #f8f9fa; --card: #fff; --border: #e0e0e0; --text: #333; --muted: #6c757d; --control: #e9ecef; --test: #d4edda; --positive: #198754; --negative: #dc3545; --highlight: #fd7e14; }
* { box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 24px; line-height: 1.5; }
.report { max-width: 960px; margin: 0 auto; }
.nav { display: flex; gap: 0; border-bottom: 1px solid var(--border); margin-bottom: 24px; }
.nav a { padding: 12px 20px; text-decoration: none; color: var(--muted); font-weight: 500; border-bottom: 2px solid transparent; }
.nav a.active { color: #0d6efd; border-bottom-color: #0d6efd; }
.nav a:hover { color: var(--text); }
h1 { font-size: 1.5rem; font-weight: 700; margin: 0 0 8px 0; color: var(--text); }
.subtitle { color: var(--muted); font-size: 0.95rem; margin-bottom: 4px; }
.gen { font-size: 0.85rem; color: var(--muted); margin-bottom: 28px; }
.section { margin-bottom: 28px; }
.section h2 { font-size: 1.1rem; font-weight: 600; margin: 0 0 12px 0; color: var(--text); }
.kv-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; margin-bottom: 20px; }
.kv-card { background: var(--control); padding: 12px 16px; border-radius: 8px; }
.kv-card label { display: block; font-size: 0.8rem; color: var(--muted); margin-bottom: 4px; }
.kv-card span { font-weight: 600; }
.kv-card select { display: block; width: 100%; max-width: 100%; font-size: 0.9rem; font-weight: 600; padding: 8px 10px; border: 1px solid var(--border); border-radius: 6px; background: var(--card); color: var(--text); }
.overview { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 20px; }
.overview .card { background: linear-gradient(135deg, #e3f2fd 0%, #f5f5f5 100%); padding: 20px; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
.overview .card .label { font-size: 0.85rem; color: var(--muted); margin-bottom: 8px; }
.overview .card .value { font-size: 1.5rem; font-weight: 700; }
.split-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
.split-card { padding: 20px; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
.split-card.control { background: var(--control); }
.split-card.test { background: var(--test); }
.split-card h3 { font-size: 1rem; margin: 0 0 12px 0; }
.split-card p { margin: 4px 0; font-size: 0.95rem; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
.stat-card { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 16px; }
.stat-card h3 { font-size: 0.95rem; margin: 0 0 8px 0; }
.stat-card .conclusion { margin-top: 8px; padding: 6px 10px; border-radius: 6px; font-size: 0.9rem; }
.stat-card .conclusion.not-sig { background: #fff3cd; color: #856404; }
.stat-card .conclusion.sig { background: #d1e7dd; color: #0f5132; }
.metrics-table { width: 100%; border-collapse: collapse; background: var(--card); border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.08); margin-top: 12px; }
.metrics-table th { background: #e9ecef; padding: 12px 16px; text-align: left; font-weight: 600; font-size: 0.9rem; }
.metrics-table th.num { text-align: right; }
.metrics-table td { padding: 10px 16px; border-top: 1px solid var(--border); }
.metrics-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
.metrics-table tr:hover { background: #f8f9fa; }
.pct-pos { color: var(--positive); font-weight: 500; }
.pct-neg { color: var(--negative); font-weight: 500; }
@media (max-width: 640px) { .overview { grid-template-columns: 1fr; } .split-row, .two-col { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="report" id="report">
  <nav class="nav">
    <a class="active" href="#report">Report</a>
    <a href="../plots/">Plots</a>
    <a href="../csvs/">Product Lists</a>
    <a href="../csvs/">Split CSV</a>
  </nav>
  <h1>""" + _esc(client_name).upper() + """ UNIFIED PRODUCT-BASED SPLIT &amp; MONITORING REPORT</h1>
  <p class="subtitle">This unified report documents the product-based A/B test split generation and performance monitoring using GA4 and Google Ads data.</p>
  <p class="gen">Generated: """ + _esc(gen_ts) + """</p>

  <section class="section" id="part1">
    <h2>PART 1: SPLIT GENERATION</h2>
    <div class="kv-grid">
      <div class="kv-card"><label>Client</label><select id="client-select" aria-label="Client">""" + _client_opts_html + """</select></div>
      <div class="kv-card"><label>Baseline Period</label><select>""" + _baseline_select_opts + """</select></div>
      <div class="kv-card"><label>Test Period</label><select>""" + _test_select_opts + """</select></div>
      <div class="kv-card"><label>Duration</label><span>""" + str((end_date - start_date).days + 1) + """ days</span></div>
      <div class="kv-card"><label>Splitting Dimension</label><span>Product Name (itemName)</span></div>
      <div class="kv-card"><label>Splitting Method</label><span>RMSE Optimization Algorithm</span></div>
    </div>
    <h3 style="font-size:1rem;margin-bottom:8px;">Data Overview</h3>
    <div class="overview">
      <div class="card"><div class="label">Count (products)</div><div class="value">""" + f"{len(control_df) + len(test_df):,}" + """</div></div>
      <div class="card"><div class="label">Baseline Revenue</div><div class="value">""" + f"${control_baseline_rev + test_baseline_rev:,.2f}" + """</div></div>
      <div class="card"><div class="label">Baseline Purchases</div><div class="value">""" + _safe_int_fmt(control_baseline_pur + test_baseline_pur) + """</div></div>
      <div class="card"><div class="label">Balance Score</div><div class="value">""" + f"{balance_score_baseline:.2f}%" + """</div></div>
      <div class="card"><div class="label">Baseline Impressions</div><div class="value">""" + _safe_int_fmt(baseline_imp_c + baseline_imp_t) + """</div></div>
      <div class="card"><div class="label">Baseline Clicks</div><div class="value">""" + _safe_int_fmt(baseline_clicks_c + baseline_clicks_t) + """</div></div>
      <div class="card"><div class="label">Baseline Cost</div><div class="value">""" + f"${min(float(baseline_cost_c + baseline_cost_t), 1e15):,.2f}" + """</div></div>
      <div class="card"><div class="label">Baseline Conversions</div><div class="value">""" + _safe_int_fmt(baseline_conv_c + baseline_conv_t) + """</div></div>
      <div class="card"><div class="label">Baseline Conv. value</div><div class="value">""" + f"${min(float(baseline_cv_c + baseline_cv_t), 1e15):,.2f}" + """</div></div>
    </div>
  </section>

  <section class="section" id="part2">
    <h2>PART 2: MONITORING ANALYSIS</h2>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Baseline: """ + _esc(str(baseline_start)) + """ to """ + _esc(str(baseline_end)) + """ (""" + str(baseline_days) + """ days). Test: """ + _esc(str(test_start)) + """ to """ + _esc(str(test_end)) + """ (""" + str(test_days) + """ days).</p>
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Baseline period: Control vs Test</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Performance of Control vs Test during the <strong>baseline period</strong> (before the experiment). Use this table to check that the two groups were roughly comparable at the start.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Baseline Control</th><th class="num">Baseline Test</th><th class="num">Difference %</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>""")
    def _pct_diff(baseline_val, test_val):
        if baseline_val is None or (hasattr(baseline_val, '__float__') and (np.isnan(baseline_val) or baseline_val == 0)): return "—"
        try:
            b, t = float(baseline_val), float(test_val) if test_val is not None else 0
            if b == 0: return "—"
            return f"{((t - b) / b * 100):+.2f}%"
        except (TypeError, ValueError): return "—"
    _currency = lambda v: f"${min(float(v), 1e15):,.2f}"
    _int_fmt = lambda v: _safe_int_fmt(v)
    _bl_s = lambda k: (baseline_extra_stats.get(k) or {}).get("p_value")
    _bl_sig = lambda k: (baseline_extra_stats.get(k) or {}).get("sig")
    _bl_b = lambda k: (baseline_extra_bayes.get(k) or {}).get("prob") if isinstance(baseline_extra_bayes.get(k), dict) else None
    _bl_baseline = [
        ("Count (products)", _int_fmt(len(control_df)), _int_fmt(len(test_df)), _pct_diff(len(control_df), len(test_df)), None, False, None),
        ("Revenue", _currency(control_baseline_rev), _currency(test_baseline_rev), _pct_diff(control_baseline_rev, test_baseline_rev), baseline_revenue_p_value, baseline_rev_sig, baseline_rev_bayes["prob"] if baseline_rev_bayes else None),
        ("Purchases", _int_fmt(control_baseline_pur), _int_fmt(test_baseline_pur), _pct_diff(control_baseline_pur, test_baseline_pur), baseline_purchase_p_value, baseline_pur_sig, baseline_pur_bayes["prob"] if baseline_pur_bayes else None),
        ("Impressions", _int_fmt(baseline_imp_c), _int_fmt(baseline_imp_t), _pct_diff(baseline_imp_c, baseline_imp_t), _bl_s("Impressions"), _bl_sig("Impressions"), _bl_b("Impressions")),
        ("Clicks", _int_fmt(baseline_clicks_c), _int_fmt(baseline_clicks_t), _pct_diff(baseline_clicks_c, baseline_clicks_t), _bl_s("Clicks"), _bl_sig("Clicks"), _bl_b("Clicks")),
        ("Cost", _currency(baseline_cost_c), _currency(baseline_cost_t), _pct_diff(baseline_cost_c, baseline_cost_t), _bl_s("Cost"), _bl_sig("Cost"), _bl_b("Cost")),
        ("Conversions", _int_fmt(baseline_conv_c), _int_fmt(baseline_conv_t), _pct_diff(baseline_conv_c, baseline_conv_t), _bl_s("Conversions"), _bl_sig("Conversions"), _bl_b("Conversions")),
        ("Conv. value", _currency(baseline_cv_c), _currency(baseline_cv_t), _pct_diff(baseline_cv_c, baseline_cv_t), _bl_s("Conv. value"), _bl_sig("Conv. value"), _bl_b("Conv. value")),
    ]
    for name, bc, bt, diff, wp, sig, prob in _bl_baseline:
        wp_fmt = f"{wp:.4f}" if wp is not None and not (hasattr(wp, "__float__") and np.isnan(wp)) else "—"
        sig_fmt = "yes" if sig is True else "no"
        prob_fmt = f"{prob:.3f}" if prob is not None else "—"
        html_parts.append("<tr><td>" + _esc(name) + "</td><td class=\"num\">" + str(bc) + "</td><td class=\"num\">" + str(bt) + "</td><td class=\"num\">" + str(diff) + "</td><td class=\"num\">" + wp_fmt + "</td><td>" + sig_fmt + "</td><td class=\"num\">" + prob_fmt + "</td></tr>")
    html_parts.append("""      </tbody>
    </table>
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Test period: Control vs Test</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Performance of Control vs Test during the <strong>test period</strong>. This is the period used to evaluate whether Test beats Control; the Welch p and P(Test&gt;Ctrl) columns indicate whether the difference is statistically meaningful.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Test Control</th><th class="num">Test Test</th><th class="num">Difference %</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>""")
    _bl_test = [
        ("Revenue", _currency(control_test_rev), _currency(test_test_rev), _pct_diff(control_test_rev, test_test_rev), revenue_p_value, rev_sig, rev_bayes["prob"] if rev_bayes else None),
        ("Purchases", _int_fmt(control_test_pur), _int_fmt(test_test_pur), _pct_diff(control_test_pur, test_test_pur), purchase_p_value, pur_sig, pur_bayes["prob"] if pur_bayes else None),
        ("Impressions", _int_fmt(test_imp_c), _int_fmt(test_imp_t), _pct_diff(test_imp_c, test_imp_t), (extra_stats.get("Impressions") or {}).get("p_value"), (extra_stats.get("Impressions") or {}).get("sig"), (extra_bayes.get("Impressions") or {}).get("prob")),
        ("Clicks", _int_fmt(test_clicks_c), _int_fmt(test_clicks_t), _pct_diff(test_clicks_c, test_clicks_t), (extra_stats.get("Clicks") or {}).get("p_value"), (extra_stats.get("Clicks") or {}).get("sig"), (extra_bayes.get("Clicks") or {}).get("prob")),
        ("Cost", _currency(test_cost_c), _currency(test_cost_t), _pct_diff(test_cost_c, test_cost_t), (extra_stats.get("Cost") or {}).get("p_value"), (extra_stats.get("Cost") or {}).get("sig"), (extra_bayes.get("Cost") or {}).get("prob")),
        ("Conversions", _int_fmt(test_conv_c), _int_fmt(test_conv_t), _pct_diff(test_conv_c, test_conv_t), (extra_stats.get("Conversions") or {}).get("p_value"), (extra_stats.get("Conversions") or {}).get("sig"), (extra_bayes.get("Conversions") or {}).get("prob")),
        ("Conv. value", _currency(test_cv_c), _currency(test_cv_t), _pct_diff(test_cv_c, test_cv_t), (extra_stats.get("Conv. value") or {}).get("p_value"), (extra_stats.get("Conv. value") or {}).get("sig"), (extra_bayes.get("Conv. value") or {}).get("prob")),
    ]
    for name, tc, tt, diff, wp, sig, prob in _bl_test:
        wp_fmt = f"{wp:.4f}" if wp is not None and not (hasattr(wp, '__float__') and np.isnan(wp)) else "—"
        sig_fmt = "yes" if sig is True else "no"
        prob_fmt = f"{prob:.3f}" if prob is not None else "—"
        html_parts.append("<tr><td>" + _esc(name) + "</td><td class=\"num\">" + str(tc) + "</td><td class=\"num\">" + str(tt) + "</td><td class=\"num\">" + str(diff) + "</td><td class=\"num\">" + wp_fmt + "</td><td>" + sig_fmt + "</td><td class=\"num\">" + prob_fmt + "</td></tr>")
    html_parts.append("""      </tbody>
    </table>""")
    # Third table: Baseline vs Test period (totals)
    _bl_tot_rev = control_baseline_rev + test_baseline_rev
    _test_tot_rev = control_test_rev + test_test_rev
    _bl_tot_pur = control_baseline_pur + test_baseline_pur
    _test_tot_pur = control_test_pur + test_test_pur
    _bl_tot_imp = baseline_imp_c + baseline_imp_t
    _test_tot_imp = test_imp_c + test_imp_t
    _bl_tot_clk = baseline_clicks_c + baseline_clicks_t
    _test_tot_clk = test_clicks_c + test_clicks_t
    _bl_tot_cost = baseline_cost_c + baseline_cost_t
    _test_tot_cost = test_cost_c + test_cost_t
    _bl_tot_conv = baseline_conv_c + baseline_conv_t
    _test_tot_conv = test_conv_c + test_conv_t
    _bl_tot_cv = baseline_cv_c + baseline_cv_t
    _test_tot_cv = test_cv_c + test_cv_t
    def _chg(b, t):
        if b is None or (hasattr(b, '__float__') and np.isnan(b)): return None, None
        bf = float(b)
        tf = float(t) if t is not None else 0
        chg = tf - bf
        pct = (chg / bf * 100) if bf else 0
        return chg, pct
    _period_rows = [
        ("Revenue", _bl_tot_rev, _test_tot_rev, True),
        ("Purchases", _bl_tot_pur, _test_tot_pur, False),
        ("Impressions", _bl_tot_imp, _test_tot_imp, False),
        ("Clicks", _bl_tot_clk, _test_tot_clk, False),
        ("Cost", _bl_tot_cost, _test_tot_cost, True),
        ("Conversions", _bl_tot_conv, _test_tot_conv, False),
        ("Conv. value", _bl_tot_cv, _test_tot_cv, True),
    ]
    html_parts.append("""
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Baseline vs Test period (totals)</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Period-over-period comparison: <strong>Baseline</strong> = sum of Control + Test in the baseline period; <strong>Test</strong> = sum of Control + Test in the test period. Welch p and P(Test&gt;Baseline) from daily totals (baseline vs test period). This shows how overall activity and outcomes changed between the two periods.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Baseline</th><th class="num">Test</th><th class="num">Change</th><th class="num">% Change</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>""")
    for name, b, t, is_currency in _period_rows:
        chg, pct = _chg(b, t)
        if is_currency:
            b_fmt = f"${min(float(b), 1e15):,.2f}" if b is not None else "—"
            t_fmt = f"${min(float(t), 1e15):,.2f}" if t is not None else "—"
            chg_fmt = f"${chg:+,.2f}" if chg is not None else "—"
        else:
            b_fmt = _safe_int_fmt(int(b)) if b is not None else "—"
            t_fmt = _safe_int_fmt(int(t)) if t is not None else "—"
            chg_fmt = f"{chg:+,.0f}" if chg is not None else "—"
        pct_fmt = f"{pct:+.2f}%" if pct is not None else "—"
        pct_cls = "pct-pos" if (pct is not None and pct >= 0) else "pct-neg"
        pt = period_totals_stats.get(name, {})
        wp_val = pt.get("welch_p")
        wp_fmt = f"{wp_val:.4f}" if wp_val is not None and not (hasattr(wp_val, "__float__") and np.isnan(wp_val)) else "—"
        sig_fmt = "yes" if pt.get("sig") else "no"
        prob_val = pt.get("prob")
        prob_fmt = f"{prob_val:.3f}" if prob_val is not None else "—"
        html_parts.append("<tr><td>" + _esc(name) + "</td><td class=\"num\">" + b_fmt + "</td><td class=\"num\">" + t_fmt + "</td><td class=\"num\">" + chg_fmt + "</td><td class=\"num " + pct_cls + "\">" + pct_fmt + "</td><td class=\"num\">" + wp_fmt + "</td><td>" + sig_fmt + "</td><td class=\"num\">" + prob_fmt + "</td></tr>")
    html_parts.append("""      </tbody>
    </table>
  </section>
</div>
</body>
</html>""")

    html_path = report_path.with_suffix(".html")
    html_path.write_text("\n".join(html_parts), encoding="utf-8")
    print(f"  ✓ HTML report saved: {html_path}")

    print("  [7/7] Generating plots...")
    if MATPLOTLIB_AVAILABLE and plt is not None:
        ts_plot = datetime.now().strftime("%Y%m%d_%H%M%S")
        # 1) Period-over-period (3rd table style): 7 metrics, Baseline vs Test totals
        period_metrics = [
            ("Revenue", [_bl_tot_rev, _test_tot_rev]),
            ("Purchases", [_bl_tot_pur, _test_tot_pur]),
            ("Impressions", [_bl_tot_imp, _test_tot_imp]),
            ("Clicks", [_bl_tot_clk, _test_tot_clk]),
            ("Cost", [_bl_tot_cost, _test_tot_cost]),
            ("Conversions", [_bl_tot_conv, _test_tot_conv]),
            ("Conv. value", [_bl_tot_cv, _test_tot_cv]),
        ]
        fig, axes = plt.subplots(3, 3, figsize=(14, 12))
        axes_flat = list(axes.flat)
        for ax, (title, vals) in zip(axes_flat[:7], period_metrics):
            bars = ax.bar(["Baseline", "Test"], vals, color=["#1f77b4", "#ff7f0e"], alpha=0.8)
            ax.set_title(title)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:,.0f}", ha="center", va="bottom", fontsize=8)
        for ax in axes_flat[7:]:
            ax.set_visible(False)
        fig.suptitle(f"{client_name} — Product: Baseline vs Test Period (totals)", fontsize=12)
        fig.tight_layout()
        fig.savefig(plots_dir / f"AB_TEST_PRODUCT_PERIOD_{ts_plot}.png", dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"  ✓ Period plot saved: AB_TEST_PRODUCT_PERIOD_{ts_plot}.png")

        # 2) A/B differences: Control vs Test in baseline and in test (all 7 metrics, 4 bars each)
        ab_diff_metrics = [
            ("Revenue", [control_baseline_rev, test_baseline_rev, control_test_rev, test_test_rev]),
            ("Purchases", [control_baseline_pur, test_baseline_pur, control_test_pur, test_test_pur]),
            ("Impressions", [baseline_imp_c, baseline_imp_t, test_imp_c, test_imp_t]),
            ("Clicks", [baseline_clicks_c, baseline_clicks_t, test_clicks_c, test_clicks_t]),
            ("Cost", [baseline_cost_c, baseline_cost_t, test_cost_c, test_cost_t]),
            ("Conversions", [baseline_conv_c, baseline_conv_t, test_conv_c, test_conv_t]),
            ("Conv. value", [baseline_cv_c, baseline_cv_t, test_cv_c, test_cv_t]),
        ]
        fig2, axes2 = plt.subplots(3, 3, figsize=(14, 12))
        for ax, (title, vals) in zip(axes2.flat[:7], ab_diff_metrics):
            bars = ax.bar(["Baseline Ctrl", "Baseline Test", "Test Ctrl", "Test Test"], vals, color=["#1f77b4", "#3f9fbf", "#ff7f0e", "#ff9f4f"], alpha=0.8)
            ax.set_title(title)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:,.0f}", ha="center", va="bottom", fontsize=7)
        for ax in axes2.flat[7:]:
            ax.set_visible(False)
        fig2.suptitle(f"{client_name} — Product: A/B Control vs Test by period", fontsize=12)
        fig2.tight_layout()
        fig2.savefig(plots_dir / f"AB_TEST_PRODUCT_AB_DIFF_{ts_plot}.png", dpi=150, bbox_inches="tight")
        plt.close(fig2)
        print(f"  ✓ A/B differences plot saved: AB_TEST_PRODUCT_AB_DIFF_{ts_plot}.png")


def run_ab_test_per_state(
    client_name: str,
    start_date: date,
    end_date: date,
    ga4_region_df: pd.DataFrame,
    ads_df: pd.DataFrame,
    client_dir: Path,
    csvs_dir: Path,
    plots_dir: Path,
    reports_dir: Path,
    date_range_label: str = "Last 365 days",
) -> None:
    """Per State (US only) A/B test: filter to US states, RMSE split, baseline/test, report, plots."""
    if not NUMPY_AVAILABLE or scipy_stats is None:
        print("  ⚠️ numpy/scipy required for A/B test.")
        return
    if ga4_region_df is None or ga4_region_df.empty:
        print("  ⚠️ No GA4 region data; skipping Per State A/B test.")
        return
    print("  [1/5] Filtering to US states and building state aggregates (last year)...")
    df = ga4_region_df.copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["State"] = df["State"].replace(["(not set)", "", None], "").fillna("")
    df = df[df["State"].isin(US_STATES)]
    if df.empty:
        print("  ⚠️ No US state data in GA4; skipping Per State A/B test.")
        return
    states = (
        df.groupby("State")
        .agg(Revenue=("Revenue", "sum"), Purchases=("Transactions", "sum"))
        .reset_index()
        .rename(columns={"State": "Product"})
    )
    states["Impressions"] = 0.0
    states["Clicks"] = 0.0
    states["Conversions"] = 0.0
    states["Conversion Value (USD)"] = 0.0
    if ads_df is not None and "Cost (USD)" in ads_df.columns:
        states["Cost (USD)"] = 0.0
    products = states.sort_values("Revenue", ascending=False).reset_index(drop=True)
    print("  [2/5] Running RMSE split (Control vs Test states)...")
    n_products = len(products)
    n_iterations = min(5000, 2 ** min(n_products, 15))
    best_rmse = float("inf")
    best_control_idx = best_test_idx = None
    np.random.seed(42)
    for _ in range(n_iterations):
        perm = np.random.permutation(n_products)
        split = n_products // 2
        c_idx, t_idx = perm[:split], perm[split:]
        c_rev = products.iloc[c_idx]["Revenue"].sum()
        c_pur = products.iloc[c_idx]["Purchases"].sum()
        t_rev = products.iloc[t_idx]["Revenue"].sum()
        t_pur = products.iloc[t_idx]["Purchases"].sum()
        tot_rev = c_rev + t_rev
        tot_pur = c_pur + t_pur
        rev_pct = (c_rev / tot_rev - 0.5) ** 2 if tot_rev else 0
        pur_pct = (c_pur / tot_pur - 0.5) ** 2 if tot_pur else 0
        rmse = np.sqrt(rev_pct + pur_pct)
        if rmse < best_rmse:
            best_rmse = rmse
            best_control_idx, best_test_idx = c_idx, t_idx
    products["Group"] = "Test Group 1"
    products.loc[products.index[list(best_control_idx)], "Group"] = "Control Group"
    products.loc[products.index[list(best_test_idx)], "Group"] = "Test Group 1"
    control_df = products[products["Group"] == "Control Group"].drop(columns=["Group"]).sort_values("Revenue", ascending=False)
    test_df = products[products["Group"] == "Test Group 1"].drop(columns=["Group"]).sort_values("Revenue", ascending=False)
    split_df = products.copy()
    revenue_diff_pct = abs(c_rev - t_rev) / tot_rev * 100 if tot_rev else 0
    purch_diff_pct = abs(c_pur - t_pur) / tot_pur * 100 if tot_pur else 0
    balance_score = 100 - (revenue_diff_pct + purch_diff_pct) / 2
    control_states = set(products[products["Group"] == "Control Group"]["Product"].tolist())
    test_states_set = set(products[products["Group"] == "Test Group 1"]["Product"].tolist())

    print("  [3/5] Computing baseline and test periods; running Welch & Bayesian...")
    if relativedelta:
        mid = start_date + relativedelta(months=6)
        baseline_end = mid - timedelta(days=1)
        test_start = mid
    else:
        baseline_end = start_date + timedelta(days=181)
        test_start = baseline_end + timedelta(days=1)
    baseline_start = start_date
    test_end = end_date

    baseline_ga4 = df[(df["Date"] >= pd.Timestamp(baseline_start)) & (df["Date"] <= pd.Timestamp(baseline_end))]
    test_ga4 = df[(df["Date"] >= pd.Timestamp(test_start)) & (df["Date"] <= pd.Timestamp(test_end))]
    baseline_ga4 = baseline_ga4.copy()
    baseline_ga4["group"] = baseline_ga4["State"].map(lambda x: "Control" if x in control_states else ("Test" if x in test_states_set else "Other"))
    test_ga4 = test_ga4.copy()
    test_ga4["group"] = test_ga4["State"].map(lambda x: "Control" if x in control_states else ("Test" if x in test_states_set else "Other"))
    baseline_ga4 = baseline_ga4[baseline_ga4["group"] != "Other"]
    test_ga4 = test_ga4[test_ga4["group"] != "Other"]
    baseline_summary = baseline_ga4.groupby("group").agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()
    test_summary = test_ga4.groupby("group").agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()
    baseline_daily = baseline_ga4.groupby(["Date", "group"]).agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()
    test_daily = test_ga4.groupby(["Date", "group"]).agg(revenue=("Revenue", "sum"), purchases=("Transactions", "sum")).reset_index()

    revenue_t_stat = revenue_p_value = purchase_t_stat = purchase_p_value = None
    rev_pivot = test_daily.pivot(index="Date", columns="group", values="revenue").fillna(0)
    pur_pivot = test_daily.pivot(index="Date", columns="group", values="purchases").fillna(0)
    if "Control" in rev_pivot.columns and "Test" in rev_pivot.columns:
        c_rev_ser = rev_pivot["Control"].astype(float)
        t_rev_ser = rev_pivot["Test"].astype(float)
        if c_rev_ser.notna().sum() >= 2 and t_rev_ser.notna().sum() >= 2:
            revenue_t_stat, revenue_p_value = scipy_stats.ttest_ind(t_rev_ser.dropna(), c_rev_ser.dropna(), equal_var=False, nan_policy="omit")
    if "Control" in pur_pivot.columns and "Test" in pur_pivot.columns:
        c_pur_ser = pur_pivot["Control"].astype(float)
        t_pur_ser = pur_pivot["Test"].astype(float)
        if c_pur_ser.notna().sum() >= 2 and t_pur_ser.notna().sum() >= 2:
            purchase_t_stat, purchase_p_value = scipy_stats.ttest_ind(t_pur_ser.dropna(), c_pur_ser.dropna(), equal_var=False, nan_policy="omit")

    def bayes_summary(control_ser, test_ser):
        c = control_ser.dropna().astype(float)
        t = test_ser.dropna().astype(float)
        if len(c) < 2 or len(t) < 2:
            return None
        diff_mean = t.mean() - c.mean()
        pooled = (t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
        if pooled <= 0 or np.isnan(pooled):
            return None
        diff_std = np.sqrt(pooled)
        prob = 1 - scipy_stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
        ci_lo, ci_hi = scipy_stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
        n_days = min(len(c), len(t))
        return {"prob": prob, "ci_lo": ci_lo * n_days, "ci_hi": ci_hi * n_days, "direction": "Test > Control" if diff_mean >= 0 else "Test < Control"}
    rev_bayes = bayes_summary(rev_pivot["Control"].astype(float), rev_pivot["Test"].astype(float)) if "Control" in rev_pivot.columns and "Test" in rev_pivot.columns else None
    pur_bayes = bayes_summary(pur_pivot["Control"].astype(float), pur_pivot["Test"].astype(float)) if "Control" in pur_pivot.columns and "Test" in pur_pivot.columns else None

    # Baseline period: Welch and Bayesian (for Baseline table columns)
    baseline_rev_pivot = baseline_daily.pivot(index="Date", columns="group", values="revenue").fillna(0)
    baseline_pur_pivot = baseline_daily.pivot(index="Date", columns="group", values="purchases").fillna(0)
    baseline_revenue_p_value = baseline_purchase_p_value = None
    baseline_rev_sig = baseline_pur_sig = False
    baseline_rev_bayes = baseline_pur_bayes = None
    if "Control" in baseline_rev_pivot.columns and "Test" in baseline_rev_pivot.columns:
        br_c = baseline_rev_pivot["Control"].astype(float)
        br_t = baseline_rev_pivot["Test"].astype(float)
        if br_c.notna().sum() >= 2 and br_t.notna().sum() >= 2:
            _, baseline_revenue_p_value = scipy_stats.ttest_ind(br_t.dropna(), br_c.dropna(), equal_var=False, nan_policy="omit")
    baseline_rev_sig = baseline_revenue_p_value is not None and not (hasattr(baseline_revenue_p_value, "__float__") and np.isnan(baseline_revenue_p_value)) and baseline_revenue_p_value < 0.05
    if "Control" in baseline_rev_pivot.columns and "Test" in baseline_rev_pivot.columns:
        baseline_rev_bayes = bayes_summary(baseline_rev_pivot["Control"].astype(float), baseline_rev_pivot["Test"].astype(float))
    if "Control" in baseline_pur_pivot.columns and "Test" in baseline_pur_pivot.columns:
        bp_c = baseline_pur_pivot["Control"].astype(float)
        bp_t = baseline_pur_pivot["Test"].astype(float)
        if bp_c.notna().sum() >= 2 and bp_t.notna().sum() >= 2:
            _, baseline_purchase_p_value = scipy_stats.ttest_ind(bp_t.dropna(), bp_c.dropna(), equal_var=False, nan_policy="omit")
    baseline_pur_sig = baseline_purchase_p_value is not None and not (hasattr(baseline_purchase_p_value, "__float__") and np.isnan(baseline_purchase_p_value)) and baseline_purchase_p_value < 0.05
    if "Control" in baseline_pur_pivot.columns and "Test" in baseline_pur_pivot.columns:
        baseline_pur_bayes = bayes_summary(baseline_pur_pivot["Control"].astype(float), baseline_pur_pivot["Test"].astype(float))

    control_baseline_rev = baseline_summary[baseline_summary["group"] == "Control"]["revenue"].sum()
    control_baseline_pur = baseline_summary[baseline_summary["group"] == "Control"]["purchases"].sum()
    test_baseline_rev = baseline_summary[baseline_summary["group"] == "Test"]["revenue"].sum()
    test_baseline_pur = baseline_summary[baseline_summary["group"] == "Test"]["purchases"].sum()
    control_test_rev = test_summary[test_summary["group"] == "Control"]["revenue"].sum()
    control_test_pur = test_summary[test_summary["group"] == "Control"]["purchases"].sum()
    test_test_rev = test_summary[test_summary["group"] == "Test"]["revenue"].sum()
    test_test_pur = test_summary[test_summary["group"] == "Test"]["purchases"].sum()

    baseline_days = (pd.Timestamp(baseline_end) - pd.Timestamp(baseline_start)).days + 1
    test_days = (pd.Timestamp(test_end) - pd.Timestamp(test_start)).days + 1

    # Account-level Ads and GA4 totals for metrics table (Ads not broken by state)
    ads_baseline = ads_test = None
    if ads_df is not None and not ads_df.empty and "Date" in ads_df.columns:
        ads_df = ads_df.copy()
        for col in ["Impressions", "Clicks", "Conversions", "Conversion Value (USD)", "Cost (USD)"]:
            if col in ads_df.columns:
                ads_df[col] = pd.to_numeric(ads_df[col], errors="coerce").fillna(0).astype(float)
        ads_df["Date"] = pd.to_datetime(ads_df["Date"], errors="coerce")
        ads_baseline = ads_df[(ads_df["Date"] >= pd.Timestamp(baseline_start)) & (ads_df["Date"] <= pd.Timestamp(baseline_end))]
        ads_test = ads_df[(ads_df["Date"] >= pd.Timestamp(test_start)) & (ads_df["Date"] <= pd.Timestamp(test_end))]
    baseline_imp = baseline_clicks = baseline_conv = baseline_cv = baseline_cost = 0.0
    test_imp = test_clicks = test_conv = test_cv = test_cost = 0.0
    if ads_baseline is not None and not ads_baseline.empty:
        baseline_imp = float(pd.to_numeric(ads_baseline["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in ads_baseline.columns else 0.0
        baseline_clicks = float(pd.to_numeric(ads_baseline["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in ads_baseline.columns else 0.0
        baseline_conv = float(pd.to_numeric(ads_baseline["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in ads_baseline.columns else 0.0
        baseline_cv = float(pd.to_numeric(ads_baseline["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in ads_baseline.columns else 0.0
        baseline_cost = float(pd.to_numeric(ads_baseline["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in ads_baseline.columns else 0.0
    if ads_test is not None and not ads_test.empty:
        test_imp = float(pd.to_numeric(ads_test["Impressions"], errors="coerce").fillna(0).sum()) if "Impressions" in ads_test.columns else 0.0
        test_clicks = float(pd.to_numeric(ads_test["Clicks"], errors="coerce").fillna(0).sum()) if "Clicks" in ads_test.columns else 0.0
        test_conv = float(pd.to_numeric(ads_test["Conversions"], errors="coerce").fillna(0).sum()) if "Conversions" in ads_test.columns else 0.0
        test_cv = float(pd.to_numeric(ads_test["Conversion Value (USD)"], errors="coerce").fillna(0).sum()) if "Conversion Value (USD)" in ads_test.columns else 0.0
        test_cost = float(pd.to_numeric(ads_test["Cost (USD)"], errors="coerce").fillna(0).sum()) if "Cost (USD)" in ads_test.columns else 0.0
    baseline_revenue = float(pd.to_numeric(baseline_ga4["Revenue"], errors="coerce").fillna(0).sum())
    baseline_purchases = int(pd.to_numeric(baseline_ga4["Transactions"], errors="coerce").fillna(0).sum())
    test_revenue = float(pd.to_numeric(test_ga4["Revenue"], errors="coerce").fillna(0).sum())
    test_purchases = int(pd.to_numeric(test_ga4["Transactions"], errors="coerce").fillna(0).sum())
    roas_baseline = (baseline_revenue / baseline_cost) if baseline_cost else 0
    roas_test = (test_revenue / test_cost) if test_cost else 0

    # Period-over-period (Baseline vs Test totals) for state 3rd table: daily series → Welch + P(Test>Baseline)
    period_totals_stats_state = {}
    def _daily_state_ga4(ga4_df, rev_col="Revenue", pur_col="Transactions"):
        if ga4_df is None or ga4_df.empty: return None, None
        d = ga4_df.copy()
        d["_date"] = pd.to_datetime(d["Date"], errors="coerce").dt.normalize()
        d = d.dropna(subset=["_date"])
        by_date = d.groupby("_date").agg(revenue=(rev_col, "sum"), purchases=(pur_col, "sum")).reset_index()
        by_date["revenue"] = pd.to_numeric(by_date["revenue"], errors="coerce").fillna(0)
        by_date["purchases"] = pd.to_numeric(by_date["purchases"], errors="coerce").fillna(0)
        return by_date["revenue"].values, by_date["purchases"].values
    bl_rev_d, bl_pur_d = _daily_state_ga4(baseline_ga4, "Revenue", "Transactions")
    te_rev_d, te_pur_d = _daily_state_ga4(test_ga4, "Revenue", "Transactions")
    for name, bl_ser, te_ser in [("Revenue", bl_rev_d, te_rev_d), ("Purchases", bl_pur_d, te_pur_d)]:
        if bl_ser is not None and te_ser is not None and len(bl_ser) >= 2 and len(te_ser) >= 2:
            _, welch_p = scipy_stats.ttest_ind(te_ser, bl_ser, equal_var=False, nan_policy="omit")
            bayes = bayes_summary(pd.Series(bl_ser), pd.Series(te_ser))
            period_totals_stats_state[name] = {"welch_p": welch_p, "sig": welch_p < 0.05 if not (hasattr(welch_p, "__float__") and np.isnan(welch_p)) else False, "prob": bayes["prob"] if bayes else None}
        else:
            period_totals_stats_state[name] = {"welch_p": None, "sig": False, "prob": None}
    for metric_key, col in [
        ("Impressions", "Impressions"), ("Clicks", "Clicks"), ("Cost", "Cost (USD)"), ("Conversions", "Conversions"), ("Conv. value", "Conversion Value (USD)"),
    ]:
        bl_ser = te_ser = None
        if ads_baseline is not None and not ads_baseline.empty and col in ads_baseline.columns:
            ad = ads_baseline.copy()
            ad["_date"] = pd.to_datetime(ad["Date"], errors="coerce").dt.normalize()
            ad[col] = pd.to_numeric(ad[col], errors="coerce").fillna(0)
            bl = ad.groupby("_date", as_index=False)[col].sum()
            bl_ser = bl[col].values
        if ads_test is not None and not ads_test.empty and col in ads_test.columns:
            ad = ads_test.copy()
            ad["_date"] = pd.to_datetime(ad["Date"], errors="coerce").dt.normalize()
            ad[col] = pd.to_numeric(ad[col], errors="coerce").fillna(0)
            te = ad.groupby("_date", as_index=False)[col].sum()
            te_ser = te[col].values
        if bl_ser is not None and te_ser is not None and len(bl_ser) >= 2 and len(te_ser) >= 2:
            _, welch_p = scipy_stats.ttest_ind(te_ser, bl_ser, equal_var=False, nan_policy="omit")
            bayes = bayes_summary(pd.Series(bl_ser), pd.Series(te_ser))
            period_totals_stats_state[metric_key] = {"welch_p": welch_p, "sig": welch_p < 0.05 if not (hasattr(welch_p, "__float__") and np.isnan(welch_p)) else False, "prob": bayes["prob"] if bayes else None}
        else:
            period_totals_stats_state[metric_key] = {"welch_p": None, "sig": False, "prob": None}

    c_rev = control_df["Revenue"].sum()
    t_rev = test_df["Revenue"].sum()
    c_pur = control_df["Purchases"].sum()
    t_pur = test_df["Purchases"].sum()
    tot_rev = c_rev + t_rev
    tot_pur = c_pur + t_pur

    print("  [4/5] Writing CSVs and report...")
    ts = datetime.now().strftime("%Y%m%d")
    # State CSVs: only state (Product), Revenue, Purchases — no Ads (account-level, not per state)
    out_cols = ["Product", "Revenue", "Purchases"]
    csvs_dir.mkdir(parents=True, exist_ok=True)
    control_df[out_cols].to_csv(csvs_dir / f"output_CONTROL_STATES_{ts}.csv", index=False)
    test_df[out_cols].to_csv(csvs_dir / f"output_TEST_STATES_{ts}.csv", index=False)
    split_export = split_df[[c for c in out_cols + ["Group"] if c in split_df.columns]]
    split_export.to_csv(csvs_dir / f"output_STATE_BASED_SPLIT_{ts}.csv", index=False)

    def _safe_int_fmt_state(x, max_val=1e15):
        try:
            v = float(x)
            if np.isnan(v) or v < 0:
                return "0"
            v = min(v, max_val)
            return f"{int(v):,}"
        except (TypeError, ValueError):
            return "0"

    report_lines = [
        f"{client_name.upper()} UNIFIED STATE-BASED (US) SPLIT & MONITORING REPORT",
        "This unified report documents the state-based A/B test split generation and performance monitoring using GA4 data (US states only).",
        "",
        "Generated: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "",
        "PART 1: SPLIT GENERATION",
        f"Date range: {date_range_label}",
        f"Duration: {(end_date - start_date).days + 1} days",
        f"Baseline Period: {baseline_start} to {baseline_end} ({baseline_days} days)",
        f"Test Period: {test_start} to {test_end} ({test_days} days)",
        "Splitting Dimension: Geographic Region (State)",
        "Splitting Method: RMSE Optimization Algorithm",
        "",
        "Data Overview",
        f"Count (states): {len(control_df) + len(test_df):,}",
        f"Baseline Revenue: ${control_baseline_rev + test_baseline_rev:,.2f}",
        f"Baseline Purchases: {int(control_baseline_pur + test_baseline_pur):,}",
        "",
        "Split Results",
        "Control Group:",
        f"  Count: {len(control_df)} states, Revenue: ${c_rev:,.2f} ({100*c_rev/tot_rev:.2f}%), Purchases: {int(c_pur):,} ({100*c_pur/tot_pur:.2f}%)",
        "  Account (Ads): Impressions " + _safe_int_fmt_state(baseline_imp + test_imp) + ", Clicks " + _safe_int_fmt_state(baseline_clicks + test_clicks) + ", Cost $" + f"{min(float(baseline_cost + test_cost), 1e15):,.2f}" + ", Conv " + _safe_int_fmt_state(baseline_conv + test_conv) + ", Conv Val $" + f"{min(float(baseline_cv + test_cv), 1e15):,.2f}" + " (account-level; shared)",
        "Test Group 1:",
        f"  Count: {len(test_df)} states, Revenue: ${t_rev:,.2f} ({100*t_rev/tot_rev:.2f}%), Purchases: {int(t_pur):,} ({100*t_pur/tot_pur:.2f}%)",
        "  Account (Ads): Impressions " + _safe_int_fmt_state(baseline_imp + test_imp) + ", Clicks " + _safe_int_fmt_state(baseline_clicks + test_clicks) + ", Cost $" + f"{min(float(baseline_cost + test_cost), 1e15):,.2f}" + ", Conv " + _safe_int_fmt_state(baseline_conv + test_conv) + ", Conv Val $" + f"{min(float(baseline_cv + test_cv), 1e15):,.2f}" + " (account-level; same as Control)",
        "",
        "Balance Quality",
        f"Balance Score: {balance_score:.2f}%",
        f"Revenue Difference: {revenue_diff_pct:.2f}%",
        f"Purchases Difference: {purch_diff_pct:.2f}%",
        "",
        "PART 2: MONITORING ANALYSIS",
        f"BASELINE PERIOD RESULTS ({baseline_start} to {baseline_end} ({baseline_days} days))",
        "Control (state group):",
        f"  Revenue: ${control_baseline_rev:,.2f}, Purchases: {int(control_baseline_pur):,}",
        "Test (state group):",
        f"  Revenue: ${test_baseline_rev:,.2f}, Purchases: {int(test_baseline_pur):,}",
        "Account (Ads) (account-level; not split by state):",
        "  Impressions " + _safe_int_fmt_state(baseline_imp) + ", Clicks " + _safe_int_fmt_state(baseline_clicks) + ", Cost $" + f"{min(float(baseline_cost), 1e15):,.2f}" + ", Conversions " + _safe_int_fmt_state(baseline_conv) + ", Conv. Value $" + f"{min(float(baseline_cv), 1e15):,.2f}",
        "",
        f"TEST PERIOD RESULTS ({test_start} to {test_end} ({test_days} days))",
        "Control (state group):",
        f"  Revenue: ${control_test_rev:,.2f} ({((control_test_rev/control_baseline_rev-1)*100) if control_baseline_rev else 0:.2f}% lift), Purchases: {int(control_test_pur):,} ({((control_test_pur/control_baseline_pur-1)*100) if control_baseline_pur else 0:.2f}% lift)",
        "Test (state group):",
        f"  Revenue: ${test_test_rev:,.2f} ({((test_test_rev/test_baseline_rev-1)*100) if test_baseline_rev else 0:.2f}% lift), Purchases: {int(test_test_pur):,} ({((test_test_pur/test_baseline_pur-1)*100) if test_baseline_pur else 0:.2f}% lift)",
        "Account (Ads) (account-level; not split by state):",
        "  Impressions " + _safe_int_fmt_state(test_imp) + ", Clicks " + _safe_int_fmt_state(test_clicks) + ", Cost $" + f"{min(float(test_cost), 1e15):,.2f}" + ", Conversions " + _safe_int_fmt_state(test_conv) + ", Conv. Value $" + f"{min(float(test_cv), 1e15):,.2f}",
        "",
        "Statistical Significance (Revenue and Purchases only; Ads are account-level, not split by state)",
    ]
    rev_dir = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
    pur_dir = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
    if revenue_p_value is not None and not np.isnan(revenue_p_value):
        report_lines.append(f"Revenue Welch t-test: t = {revenue_t_stat:.2f}, p = {revenue_p_value:.4f} — {'not significant' if revenue_p_value >= 0.05 else 'significant'} at α=0.05, {rev_dir}")
    else:
        report_lines.append("Revenue Welch t-test: Not enough data.")
    if purchase_p_value is not None and not np.isnan(purchase_p_value):
        report_lines.append(f"Purchases Welch t-test: t = {purchase_t_stat:.2f}, p = {purchase_p_value:.4f} — {'not significant' if purchase_p_value >= 0.05 else 'significant'} at α=0.05, {pur_dir}")
    else:
        report_lines.append("Purchases Welch t-test: Not enough data.")
    report_lines.append("")
    report_lines.append("Bayesian Analysis")
    if rev_bayes:
        report_lines.append(f"Revenue: P(Test > Control) = {rev_bayes['prob']:.3f}, 95% CI: [${rev_bayes['ci_lo']:,.2f}, ${rev_bayes['ci_hi']:,.2f}] — {rev_bayes['direction']}")
    else:
        report_lines.append("Revenue: Not enough data for Bayesian estimate.")
    if pur_bayes:
        report_lines.append(f"Purchases: P(Test > Control) = {pur_bayes['prob']:.3f}, 95% CI: [{pur_bayes['ci_lo']:,.2f}, {pur_bayes['ci_hi']:,.2f}] — {pur_bayes['direction']}")
    else:
        report_lines.append("Purchases: Not enough data for Bayesian estimate.")
    report_lines.append("")
    report_lines.append("GOOGLE SHOPPING FEED TITLE TEST METRICS (account-level; Ads not broken by state)")
    report_lines.append("Metric\tBaseline\tTest\tChange\t% Change")
    def _num_state(x):
        if x is None: return 0.0
        try: return float(x)
        except (TypeError, ValueError): return 0.0
    for label, b_val, t_val in [
        ("Impressions", baseline_imp, test_imp),
        ("Clicks", baseline_clicks, test_clicks),
        ("Cost (USD)", baseline_cost, test_cost),
        ("Conversions", baseline_conv, test_conv),
        ("Conv. value", baseline_cv, test_cv),
        ("Revenue", baseline_revenue, test_revenue),
        ("Transactions", baseline_purchases, test_purchases),
    ]:
        b, t = _num_state(b_val), _num_state(t_val)
        ch = t - b
        pct = (ch / b * 100) if b else 0
        report_lines.append(f"{label}\t{b:,.2f}\t{t:,.2f}\t{ch:,.2f}\t{pct:.2f}%")
    report_lines.append("")
    report_lines.append("Note: Ads metrics are account-level (not broken by state). State CSVs contain Revenue and Purchases only.")

    report_path = reports_dir / f"AB_TEST_STATE_REPORT_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"  ✓ Report saved: {report_path}")

    # Build metrics_rows for HTML table — Revenue/Transactions from Part 2 sums so they match; Ads are account-level
    part2_baseline_rev = control_baseline_rev + test_baseline_rev
    part2_test_rev = control_test_rev + test_test_rev
    part2_baseline_pur = control_baseline_pur + test_baseline_pur
    part2_test_pur = control_test_pur + test_test_pur
    metrics_rows = []
    for label, b_val, t_val in [
        ("Impressions", baseline_imp, test_imp),
        ("Clicks", baseline_clicks, test_clicks),
        ("Conversions", baseline_conv, test_conv),
        ("Conv. value", baseline_cv, test_cv),
        ("Revenue", part2_baseline_rev, part2_test_rev),
        ("Transactions", part2_baseline_pur, part2_test_pur),
    ]:
        b, t = _num_state(b_val), _num_state(t_val)
        ch = t - b
        pct = (ch / b * 100) if b else 0
        metrics_rows.append((label, b, t, ch, pct))

    # Styled HTML report (same form as product report)
    def _esc(s):
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    gen_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    control_rev_pct = 100 * c_rev / tot_rev if tot_rev else 0
    control_pur_pct = 100 * c_pur / tot_pur if tot_pur else 0
    test_rev_pct = 100 * t_rev / tot_rev if tot_rev else 0
    test_pur_pct = 100 * t_pur / tot_pur if tot_pur else 0
    control_lift_rev = ((control_test_rev / control_baseline_rev - 1) * 100) if control_baseline_rev else 0
    control_lift_pur = ((control_test_pur / control_baseline_pur - 1) * 100) if control_baseline_pur else 0
    test_lift_rev = ((test_test_rev / test_baseline_rev - 1) * 100) if test_baseline_rev else 0
    test_lift_pur = ((test_test_pur / test_baseline_pur - 1) * 100) if test_baseline_pur else 0
    rev_sig = revenue_p_value is not None and not np.isnan(revenue_p_value) and revenue_p_value < 0.05
    pur_sig = purchase_p_value is not None and not np.isnan(purchase_p_value) and purchase_p_value < 0.05
    _diff_pct_s = lambda c, t: (abs(c - t) / (c + t) * 100) if (c + t) else 0
    balance_score_baseline_state = 100 - (_diff_pct_s(control_baseline_rev, test_baseline_rev) + _diff_pct_s(control_baseline_pur, test_baseline_pur)) / 2

    _date_range_options = [
        ("Last 7 days", "1. Last 7 days"),
        ("Last 30 days", "2. Last 30 days"),
        ("Last 90 days", "3. Last 90 days"),
        ("Last 365 days", "4. Last 365 days"),
        ("This Month", "5. This Month"),
        ("Last Month", "6. Last Month"),
        ("This Year", "7. This Year"),
        ("Last Year", "8. Last Year"),
        ("Custom Range", "9. Custom Range"),
    ]
    _baseline_exact = str(baseline_start) + " to " + str(baseline_end)
    _test_exact = str(test_start) + " to " + str(test_end)
    _baseline_select_opts = (
        '<option value="' + _esc(_baseline_exact) + '" selected="selected">' + _esc(_baseline_exact) + '</option>'
        + "".join('<option value="' + _esc(lbl) + '">' + _esc(txt) + '</option>' for lbl, txt in _date_range_options)
    )
    _test_select_opts = (
        '<option value="' + _esc(_test_exact) + '" selected="selected">' + _esc(_test_exact) + '</option>'
        + "".join('<option value="' + _esc(lbl) + '">' + _esc(txt) + '</option>' for lbl, txt in _date_range_options)
    )
    _client_opts_html = "".join(
        '<option value="' + _esc(name) + '"' + (' selected="selected"' if name == client_name else '') + '>' + _esc(name) + '</option>'
        for name in CLIENT_IDS
    )

    html_parts = []
    html_parts.append("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>""" + _esc(client_name) + """ — State A/B Report</title>
<style>
:root { --bg: #f8f9fa; --card: #fff; --border: #e0e0e0; --text: #333; --muted: #6c757d; --control: #e9ecef; --test: #d4edda; --positive: #198754; --negative: #dc3545; }
* { box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 24px; line-height: 1.5; }
.report { max-width: 960px; margin: 0 auto; }
.nav { display: flex; gap: 0; border-bottom: 1px solid var(--border); margin-bottom: 24px; }
.nav a { padding: 12px 20px; text-decoration: none; color: var(--muted); font-weight: 500; border-bottom: 2px solid transparent; }
.nav a.active { color: #0d6efd; border-bottom-color: #0d6efd; }
.nav a:hover { color: var(--text); }
h1 { font-size: 1.5rem; font-weight: 700; margin: 0 0 8px 0; color: var(--text); }
.subtitle { color: var(--muted); font-size: 0.95rem; margin-bottom: 4px; }
.gen { font-size: 0.85rem; color: var(--muted); margin-bottom: 28px; }
.section { margin-bottom: 28px; }
.section h2 { font-size: 1.1rem; font-weight: 600; margin: 0 0 12px 0; color: var(--text); }
.kv-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; margin-bottom: 20px; }
.kv-card { background: var(--control); padding: 12px 16px; border-radius: 8px; }
.kv-card label { display: block; font-size: 0.8rem; color: var(--muted); margin-bottom: 4px; }
.kv-card span { font-weight: 600; }
.kv-card select { display: block; width: 100%; max-width: 100%; font-size: 0.9rem; font-weight: 600; padding: 8px 10px; border: 1px solid var(--border); border-radius: 6px; background: var(--card); color: var(--text); }
.overview { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 20px; }
.overview .card { background: linear-gradient(135deg, #e3f2fd 0%, #f5f5f5 100%); padding: 20px; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
.overview .card .label { font-size: 0.85rem; color: var(--muted); margin-bottom: 8px; }
.overview .card .value { font-size: 1.5rem; font-weight: 700; }
.split-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
.split-stack { display: flex; flex-direction: column; gap: 16px; margin-bottom: 20px; }
.split-stack .split-card { width: 100%; max-width: 100%; }
.split-card { padding: 20px; border-radius: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }
.split-card.control { background: var(--control); }
.split-card.test { background: var(--test); }
.split-card h3 { font-size: 1rem; margin: 0 0 12px 0; }
.split-card p { margin: 4px 0; font-size: 0.95rem; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
.stat-card { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 16px; }
.stat-card h3 { font-size: 0.95rem; margin: 0 0 8px 0; }
.stat-card .conclusion { margin-top: 8px; padding: 6px 10px; border-radius: 6px; font-size: 0.9rem; }
.stat-card .conclusion.not-sig { background: #fff3cd; color: #856404; }
.stat-card .conclusion.sig { background: #d1e7dd; color: #0f5132; }
.metrics-table { width: 100%; border-collapse: collapse; background: var(--card); border-radius: 10px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,0.08); margin-top: 12px; }
.metrics-table th { background: #e9ecef; padding: 12px 16px; text-align: left; font-weight: 600; font-size: 0.9rem; }
.metrics-table th.num { text-align: right; }
.metrics-table td { padding: 10px 16px; border-top: 1px solid var(--border); }
.metrics-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
.metrics-table tr:hover { background: #f8f9fa; }
.pct-pos { color: var(--positive); font-weight: 500; }
.pct-neg { color: var(--negative); font-weight: 500; }
@media (max-width: 640px) { .overview { grid-template-columns: 1fr; } .split-row, .two-col { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="report" id="report">
  <nav class="nav">
    <a class="active" href="#report">Report</a>
    <a href="../plots/">Plots</a>
    <a href="../csvs/">State Lists</a>
    <a href="../csvs/">Split CSV</a>
  </nav>
  <h1>""" + _esc(client_name).upper() + """ UNIFIED STATE-BASED (US) SPLIT &amp; MONITORING REPORT</h1>
  <p class="subtitle">This unified report documents the state-based A/B test split generation and performance monitoring using GA4 data (US states only).</p>
  <p class="gen">Generated: """ + _esc(gen_ts) + """</p>

  <section class="section" id="part1">
    <h2>PART 1: SPLIT GENERATION</h2>
    <div class="kv-grid">
      <div class="kv-card"><label>Client</label><select id="client-select" aria-label="Client">""" + _client_opts_html + """</select></div>
      <div class="kv-card"><label>Baseline Period</label><select>""" + _baseline_select_opts + """</select></div>
      <div class="kv-card"><label>Test Period</label><select>""" + _test_select_opts + """</select></div>
      <div class="kv-card"><label>Duration</label><span>""" + str((end_date - start_date).days + 1) + """ days</span></div>
      <div class="kv-card"><label>Splitting Dimension</label><span>Geographic Region (State)</span></div>
      <div class="kv-card"><label>Splitting Method</label><span>RMSE Optimization Algorithm</span></div>
    </div>
    <h3 style="font-size:1rem;margin-bottom:8px;">Data Overview</h3>
    <div class="overview">
      <div class="card"><div class="label">Count (states)</div><div class="value">""" + f"{len(control_df) + len(test_df):,}" + """</div></div>
      <div class="card"><div class="label">Baseline Revenue</div><div class="value">""" + f"${control_baseline_rev + test_baseline_rev:,.2f}" + """</div></div>
      <div class="card"><div class="label">Baseline Purchases</div><div class="value">""" + _safe_int_fmt_state(control_baseline_pur + test_baseline_pur) + """</div></div>
      <div class="card"><div class="label">Balance Score</div><div class="value">""" + f"{balance_score_baseline_state:.2f}%" + """</div></div>
      <div class="card"><div class="label">Total Impressions (account)</div><div class="value">""" + _safe_int_fmt_state(baseline_imp + test_imp) + """</div></div>
      <div class="card"><div class="label">Total Clicks (account)</div><div class="value">""" + _safe_int_fmt_state(baseline_clicks + test_clicks) + """</div></div>
      <div class="card"><div class="label">Total Ad Cost (account)</div><div class="value">""" + f"${min(float(baseline_cost + test_cost), 1e15):,.2f}" + """</div></div>
      <div class="card"><div class="label">Total Conversions (account)</div><div class="value">""" + _safe_int_fmt_state(baseline_conv + test_conv) + """</div></div>
      <div class="card"><div class="label">Total Conv. value (account)</div><div class="value">""" + f"${min(float(baseline_cv + test_cv), 1e15):,.2f}" + """</div></div>
    </div>
  </section>

  <section class="section" id="part2">
    <h2>PART 2: MONITORING ANALYSIS</h2>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Baseline: """ + _esc(str(baseline_start)) + """ to """ + _esc(str(baseline_end)) + """ (""" + str(baseline_days) + """ days). Test: """ + _esc(str(test_start)) + """ to """ + _esc(str(test_end)) + """ (""" + str(test_days) + """ days).</p>
    <p style="font-size:0.9rem;color:var(--muted);margin-bottom:12px;">At state level, only <strong>Revenue</strong> and <strong>Purchases</strong> can be compared between Control and Test (from GA4 by state). Account-level Ads metrics (Impressions, Clicks, etc.) are in the Data Overview above.</p>
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Baseline period: Control vs Test</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Performance of Control vs Test during the <strong>baseline period</strong> (before the experiment). Use this table to check that the two groups were roughly comparable at the start.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Baseline Control</th><th class="num">Baseline Test</th><th class="num">Difference %</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>""")
    def _pct_diff_state(b, t):
        if b is None or (hasattr(b, '__float__') and (np.isnan(b) or b == 0)): return "—"
        try:
            bf, tf = float(b), float(t) if t is not None else 0
            if bf == 0: return "—"
            return f"{((tf - bf) / bf * 100):+.2f}%"
        except (TypeError, ValueError): return "—"
    def _wp_fmt(wp): return f"{wp:.4f}" if wp is not None and not (hasattr(wp, "__float__") and np.isnan(wp)) else "—"
    html_parts.append("<tr><td>Count (states)</td><td class=\"num\">" + f"{len(control_df):,}" + "</td><td class=\"num\">" + f"{len(test_df):,}" + "</td><td class=\"num\">" + _pct_diff_state(len(control_df), len(test_df)) + "</td><td class=\"num\">—</td><td>no</td><td class=\"num\">—</td></tr>")
    html_parts.append("<tr><td>Revenue</td><td class=\"num\">" + f"${control_baseline_rev:,.2f}" + "</td><td class=\"num\">" + f"${test_baseline_rev:,.2f}" + "</td><td class=\"num\">" + _pct_diff_state(control_baseline_rev, test_baseline_rev) + "</td><td class=\"num\">" + _wp_fmt(baseline_revenue_p_value) + "</td><td>" + ("yes" if baseline_rev_sig else "no") + "</td><td class=\"num\">" + (f"{baseline_rev_bayes['prob']:.3f}" if baseline_rev_bayes else "—") + "</td></tr>")
    html_parts.append("<tr><td>Purchases</td><td class=\"num\">" + _safe_int_fmt_state(control_baseline_pur) + "</td><td class=\"num\">" + _safe_int_fmt_state(test_baseline_pur) + "</td><td class=\"num\">" + _pct_diff_state(control_baseline_pur, test_baseline_pur) + "</td><td class=\"num\">" + _wp_fmt(baseline_purchase_p_value) + "</td><td>" + ("yes" if baseline_pur_sig else "no") + "</td><td class=\"num\">" + (f"{baseline_pur_bayes['prob']:.3f}" if baseline_pur_bayes else "—") + "</td></tr>")
    html_parts.append("""      </tbody>
    </table>
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Test period: Control vs Test</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Performance of Control vs Test during the <strong>test period</strong>. This is the period used to evaluate whether Test beats Control; the Welch p and P(Test&gt;Ctrl) columns indicate whether the difference is statistically meaningful.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Test Control</th><th class="num">Test Test</th><th class="num">Difference %</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>
        <tr><td>Revenue</td><td class="num">""" + f"${control_test_rev:,.2f}" + """</td><td class="num">""" + f"${test_test_rev:,.2f}" + """</td><td class="num">""" + _pct_diff_state(control_test_rev, test_test_rev) + """</td><td class="num">""" + (f"{revenue_p_value:.4f}" if revenue_p_value is not None and not (hasattr(revenue_p_value, '__float__') and np.isnan(revenue_p_value)) else "—") + """</td><td>""" + ("yes" if rev_sig else "no") + """</td><td class="num">""" + (f"{rev_bayes['prob']:.3f}" if rev_bayes else "—") + """</td></tr>
        <tr><td>Purchases</td><td class="num">""" + _safe_int_fmt_state(control_test_pur) + """</td><td class="num">""" + _safe_int_fmt_state(test_test_pur) + """</td><td class="num">""" + _pct_diff_state(control_test_pur, test_test_pur) + """</td><td class="num">""" + (f"{purchase_p_value:.4f}" if purchase_p_value is not None and not (hasattr(purchase_p_value, '__float__') and np.isnan(purchase_p_value)) else "—") + """</td><td>""" + ("yes" if pur_sig else "no") + """</td><td class="num">""" + (f"{pur_bayes['prob']:.3f}" if pur_bayes else "—") + """</td></tr>
      </tbody>
    </table>
    <h3 style="font-size:0.95rem;margin:16px 0 8px 0;">Baseline vs Test period (totals)</h3>
    <p style="font-size:0.85rem;color:var(--muted);margin-bottom:8px;">Period-over-period comparison: <strong>Baseline</strong> = sum of Control + Test in the baseline period; <strong>Test</strong> = sum of Control + Test in the test period. <strong>Revenue</strong> and <strong>Purchases</strong> are state-level (GA4); <strong>Impressions, Clicks, Cost, Conversions, Conv. value</strong> are account-level (Ads not split by state). Welch p and P(Test&gt;Baseline) from daily totals. This shows how overall activity and outcomes changed between the two periods.</p>
    <table class="metrics-table">
      <thead><tr><th>Metric</th><th class="num">Baseline</th><th class="num">Test</th><th class="num">Change</th><th class="num">% Change</th><th class="num">Welch p</th><th>Sig</th><th class="num">P(Test&gt;Ctrl)</th></tr></thead>
      <tbody>""")
    # State 3rd table: period-over-period (Revenue, Purchases = state totals; rest = account)
    def _chg_s(b, t):
        if b is None or (hasattr(b, '__float__') and np.isnan(b)): return None, None
        bf, tf = float(b), float(t) if t is not None else 0
        return tf - bf, (tf - bf) / bf * 100 if bf else 0
    _s_bl_rev = control_baseline_rev + test_baseline_rev
    _s_te_rev = control_test_rev + test_test_rev
    _s_bl_pur = control_baseline_pur + test_baseline_pur
    _s_te_pur = control_test_pur + test_test_pur
    _state_period_rows = [
        ("Revenue", _s_bl_rev, _s_te_rev, True),
        ("Purchases", _s_bl_pur, _s_te_pur, False),
        ("Impressions", baseline_imp, test_imp, False),
        ("Clicks", baseline_clicks, test_clicks, False),
        ("Cost", baseline_cost, test_cost, True),
        ("Conversions", baseline_conv, test_conv, False),
        ("Conv. value", baseline_cv, test_cv, True),
    ]
    for _label, _b, _t, _cur in _state_period_rows:
        _ch, _pct = _chg_s(_b, _t)
        _bf = f"${min(float(_b), 1e15):,.2f}" if _cur and _b is not None else (_safe_int_fmt_state(_b) if _b is not None else "—")
        _tf = f"${min(float(_t), 1e15):,.2f}" if _cur and _t is not None else (_safe_int_fmt_state(_t) if _t is not None else "—")
        _chf = (f"${_ch:+,.2f}" if _cur else f"{_ch:+,.0f}") if _ch is not None else "—"
        _pctf = f"{_pct:+.2f}%" if _pct is not None else "—"
        _pcls = "pct-pos" if (_pct is not None and _pct >= 0) else "pct-neg"
        _pt = period_totals_stats_state.get(_label, {})
        _wp_val = _pt.get("welch_p")
        _wp_fmt = f"{_wp_val:.4f}" if _wp_val is not None and not (hasattr(_wp_val, "__float__") and np.isnan(_wp_val)) else "—"
        _sig_fmt = "yes" if _pt.get("sig") else "no"
        _prob_val = _pt.get("prob")
        _prob_fmt = f"{_prob_val:.3f}" if _prob_val is not None else "—"
        html_parts.append("<tr><td>" + _esc(_label) + "</td><td class=\"num\">" + _bf + "</td><td class=\"num\">" + _tf + "</td><td class=\"num\">" + _chf + "</td><td class=\"num " + _pcls + "\">" + _pctf + "</td><td class=\"num\">" + _wp_fmt + "</td><td>" + _sig_fmt + "</td><td class=\"num\">" + _prob_fmt + "</td></tr>")
    html_parts.append("""      </tbody>
    </table>
  </section>
</div>
</body>
</html>""")

    html_path = report_path.with_suffix(".html")
    html_path.write_text("\n".join(html_parts), encoding="utf-8")
    print(f"  ✓ HTML report saved: {html_path}")

    print("  [5/5] Generating plots...")
    if MATPLOTLIB_AVAILABLE and plt is not None:
        # 1) Period-over-period (3rd table style): 7 metrics, Baseline vs Test totals
        state_period_metrics = [
            ("Revenue", [_s_bl_rev, _s_te_rev]),
            ("Purchases", [_s_bl_pur, _s_te_pur]),
            ("Impressions", [baseline_imp, test_imp]),
            ("Clicks", [baseline_clicks, test_clicks]),
            ("Cost", [baseline_cost, test_cost]),
            ("Conversions", [baseline_conv, test_conv]),
            ("Conv. value", [baseline_cv, test_cv]),
        ]
        fig, axes = plt.subplots(3, 3, figsize=(14, 12))
        axes_flat = list(axes.flat)
        for ax, (title, vals) in zip(axes_flat[:7], state_period_metrics):
            bars = ax.bar(["Baseline", "Test"], vals, color=["#1f77b4", "#ff7f0e"], alpha=0.8)
            ax.set_title(title)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:,.0f}", ha="center", va="bottom", fontsize=8)
        for ax in axes_flat[7:]:
            ax.set_visible(False)
        fig.suptitle(f"{client_name} — State (US): Baseline vs Test Period (totals)", fontsize=12)
        fig.tight_layout()
        fig.savefig(plots_dir / f"AB_TEST_STATE_PERIOD_{ts}.png", dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"  ✓ Period plot saved: AB_TEST_STATE_PERIOD_{ts}.png")

        # 2) A/B differences: Control vs Test in baseline and test (Revenue, Purchases only)
        state_ab_metrics = [
            ("Revenue", [control_baseline_rev, test_baseline_rev, control_test_rev, test_test_rev]),
            ("Purchases", [control_baseline_pur, test_baseline_pur, control_test_pur, test_test_pur]),
        ]
        fig2, axes2 = plt.subplots(1, 2, figsize=(10, 5))
        for ax, (title, vals) in zip(axes2.flat, state_ab_metrics):
            bars = ax.bar(["Baseline Ctrl", "Baseline Test", "Test Ctrl", "Test Test"], vals, color=["#1f77b4", "#3f9fbf", "#ff7f0e", "#ff9f4f"], alpha=0.8)
            ax.set_title(title)
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{v:,.0f}", ha="center", va="bottom", fontsize=8)
        fig2.suptitle(f"{client_name} — State (US): A/B Control vs Test by period", fontsize=12)
        fig2.tight_layout()
        fig2.savefig(plots_dir / f"AB_TEST_STATE_AB_DIFF_{ts}.png", dpi=150, bbox_inches="tight")
        plt.close(fig2)
        print(f"  ✓ A/B differences plot saved: AB_TEST_STATE_AB_DIFF_{ts}.png")
    print(f"  ✓ Per State CSVs, report, and plot saved to {client_dir}")


def main():
    use_cache = "--no-cache" not in sys.argv
    args = [a for a in sys.argv[1:] if a != "--no-cache"]
    client_name = "Simply Seattle"
    if args and args[0] in CLIENT_IDS:
        client_name = args[0]
    else:
        # Interactive client selection (default: Simply Seattle = option 2)
        client_list = list(CLIENT_IDS.keys())
        print("Client:")
        for i, name in enumerate(client_list, 1):
            print(f"  {i}. {name}")
        default_choice = "2"  # Simply Seattle
        choice = input(f"Choose 1–{len(client_list)} [{default_choice}]: ").strip() or default_choice
        try:
            idx = int(choice)
            if 1 <= idx <= len(client_list):
                client_name = client_list[idx - 1]
        except ValueError:
            pass

    if client_name not in CLIENT_IDS:
        print(f"Unknown client: {client_name}. Allowed: {list(CLIENT_IDS.keys())}")
        sys.exit(1)

    # Menu 1: Per Product or Per State (US only)
    print("=" * 80)
    print("AB TESTING — A/B test split & monitoring")
    print("=" * 80)
    print("  1. Per Product (by itemName)")
    print("  2. Per State (US only)")
    choice = input("Choose 1 or 2 [1]: ").strip() or "1"
    if choice not in ("1", "2"):
        choice = "1"
    ab_mode = "product" if choice == "1" else "state"
    print(f"  → Mode: {'Per Product (itemName)' if ab_mode == 'product' else 'Per State (US only)'}")
    print()

    ids = CLIENT_IDS[client_name]
    customer_id = ids.get("customer_id")
    merchant_id = ids.get("merchant_id")
    ga4_id = ids.get("ga4_id")

    # Date range: dropdown-style choices; show default baseline/test at top
    today = date.today()
    yesterday = today - timedelta(days=1)

    def _baseline_test_from_range(s: date, e: date):
        if relativedelta:
            mid = s + relativedelta(months=6)
            bl_end = mid - timedelta(days=1)
            te_start = mid
        else:
            bl_end = s + timedelta(days=181)
            te_start = bl_end + timedelta(days=1)
        return s, bl_end, te_start, e

    # Default range (4. Last 365 days) for display at top
    _def_end = yesterday
    _def_start = _def_end - timedelta(days=364)
    _bl_start, _bl_end, _te_start, _te_end = _baseline_test_from_range(_def_start, _def_end)
    print("Date range (baseline = first 6 months, test = last 6 months):")
    print(f"  Default: Baseline period {_bl_start} to {_bl_end}, Test period {_te_start} to {_te_end}")
    print()
    print("  1. Last 7 days")
    print("  2. Last 30 days")
    print("  3. Last 90 days")
    print("  4. Last 365 days")
    print("  5. This Month")
    print("  6. Last Month")
    print("  7. This Year")
    print("  8. Last Year")
    print("  9. Custom Range")
    date_choice = input("Choose 1–9 [4]: ").strip() or "4"
    if date_choice not in ("1", "2", "3", "4", "5", "6", "7", "8", "9"):
        date_choice = "4"
    date_range_labels = {
        "1": "Last 7 days",
        "2": "Last 30 days",
        "3": "Last 90 days",
        "4": "Last 365 days",
        "5": "This Month",
        "6": "Last Month",
        "7": "This Year",
        "8": "Last Year",
        "9": "Custom Range",
    }
    if date_choice == "1":
        end_date = yesterday
        start_date = end_date - timedelta(days=6)
    elif date_choice == "2":
        end_date = yesterday
        start_date = end_date - timedelta(days=29)
    elif date_choice == "3":
        end_date = yesterday
        start_date = end_date - timedelta(days=89)
    elif date_choice == "4":
        end_date = yesterday
        start_date = end_date - timedelta(days=364)
    elif date_choice == "5":
        start_date = today.replace(day=1)
        end_date = yesterday
        if end_date < start_date:
            end_date = start_date
    elif date_choice == "6":
        first_this_month = today.replace(day=1)
        last_day_prev = first_this_month - timedelta(days=1)
        end_date = last_day_prev
        start_date = last_day_prev.replace(day=1)
    elif date_choice == "7":
        start_date = today.replace(month=1, day=1)
        end_date = yesterday
    elif date_choice == "8":
        start_date = today.replace(year=today.year - 1, month=1, day=1)
        end_date = today.replace(year=today.year - 1, month=12, day=31)
    else:  # 9 = Custom Range
        while True:
            try:
                s = input("Start date (YYYY-MM-DD): ").strip()
                e = input("End date (YYYY-MM-DD): ").strip()
                start_date = date.fromisoformat(s)
                end_date = date.fromisoformat(e)
                if start_date <= end_date:
                    break
                print("  Start must be on or before end. Try again.")
            except ValueError:
                print("  Invalid date format. Use YYYY-MM-DD.")
    date_range_label = date_range_labels[date_choice]
    print(f"  → {start_date} to {end_date} ({date_range_label})")
    print()
    # Google Ads: cached vs new (1 year)
    print("Google Ads data:")
    print("  1. Use cached (if available, for selected date range)")
    print("  2. Fetch new (1 year from API, then filter to selected range)")
    ads_choice = input("Choose 1 or 2 [1]: ").strip() or "1"
    if ads_choice not in ("1", "2"):
        ads_choice = "1"
    use_cache_ads = ads_choice == "1"
    if use_cache_ads:
        ads_start_date = start_date
        ads_end_date = end_date
    else:
        ads_end_date = end_date
        ads_start_date = end_date - timedelta(days=364)
    print(f"  → Google Ads: {'cached (if available)' if use_cache_ads else 'fresh fetch (1 year)'}")
    print()
    print(f"Client: {client_name}")
    print(f"Date range: {start_date} to {end_date}")
    print(f"Google Ads: {'cached' if use_cache_ads else 'new (1 year)'}  |  GMC/cache: {'yes' if use_cache else 'no'}")
    print()

    # Client output folder: results/<ClientName>/
    client_slug = client_name.replace(" ", "_")
    client_dir = BASE_DIR / "results" / client_slug
    client_dir.mkdir(parents=True, exist_ok=True)
    csvs_dir = client_dir / "csvs"
    plots_dir = client_dir / "plots"
    reports_dir = client_dir / "reports"
    csvs_dir.mkdir(exist_ok=True)
    plots_dir.mkdir(exist_ok=True)
    reports_dir.mkdir(exist_ok=True)

    # —— Google Ads connection diagnostics (understand why connection fails) ——
    ads_df = None
    if customer_id:
        print("  [Google Ads] Connection diagnostics:")
        try:
            if not CONFIG_PATH.exists():
                print(f"    ❌ Config file missing: {CONFIG_PATH}")
            else:
                print(f"    ✓ Config file: {CONFIG_PATH.name} (Ads OAuth from here only)")
            oauth = load_oauth_config()
            has_dt = bool(oauth.get("developer_token"))
            has_login = bool(oauth.get("login_customer_id"))
            print(f"    ✓ developer_token: {'set' if has_dt else 'MISSING'}")
            print(f"    ✓ login_customer_id: {'set' if has_login else '(none)'}")
            access_token = fetch_ads_access_token(oauth)
            print(f"    ✓ Access token: obtained ({len(access_token)} chars)")
            # Probe: one minimal request to see actual API response
            cid_clean = customer_id.replace("-", "")
            probe_url = f"{GOOGLE_ADS_BASE}/customers/{cid_clean}/googleAds:searchStream"
            probe_q = f"SELECT segments.date FROM customer WHERE segments.date = '{end_date:%Y-%m-%d}'"
            probe_h = {
                "Authorization": f"Bearer {access_token}",
                "developer-token": oauth["developer_token"],
                "Content-Type": "application/json",
            }
            if oauth.get("login_customer_id"):
                probe_h["login-customer-id"] = str(oauth["login_customer_id"]).replace("-", "")
            r = requests.post(probe_url, json={"query": probe_q}, headers=probe_h, timeout=60)
            print(f"    API probe (1 day, customer resource): HTTP {r.status_code}")
            if r.status_code != 200:
                try:
                    body = r.text[:300] if r.text else "(empty)"
                    print(f"    Response snippet: {body}")
                except Exception:
                    pass
            print()
        except Exception as e:
            print(f"    ❌ Diagnostics failed: {e}")
            print()

    # —— Google Ads (same logic as COS, inlined above) ——
    if customer_id:
        try:
            oauth = load_oauth_config()
            config_for_ads = {
                "developer_token": oauth["developer_token"],
                "login_customer_id": oauth.get("login_customer_id") or "",
            }
            access_token = fetch_ads_access_token(oauth)
            ads_df, _ = fetch_google_ads_shopping_performance_standalone(
                customer_id=customer_id,
                config=config_for_ads,
                access_token=access_token,
                start_date=ads_start_date,
                end_date=ads_end_date,
                use_cache=use_cache_ads,
                client_label=client_name,
            )
            if ads_df is not None and not ads_df.empty:
                print(f"  ✓ Google Ads: {len(ads_df):,} rows (Impressions, Clicks, Conversions, Conv. value + all columns)")
            else:
                print("  ⚠️  Google Ads: no data returned")
        except Exception as e:
            print(f"  ⚠️  Google Ads failed: {e}")
            ads_df = pd.DataFrame()
    else:
        print("  ⚠️  No customer_id for this client; skipping Ads.")

    # —— GMC (download normally; cache used when available) ——
    gmc_df = pd.DataFrame()
    if merchant_id:
        print("  Fetching GMC products...")
        gmc_df = fetch_gmc_products_standalone(
            merchant_id=merchant_id,
            use_cache=use_cache,
            client_label=client_name,
        )
        if gmc_df.empty:
            print("  ⚠️  GMC: no data")
    else:
        print("  ⚠️  No merchant_id for this client; skipping GMC.")

    # —— GA4 (download normally) ——
    ga4_product_df = pd.DataFrame()
    ga4_region_df = pd.DataFrame()
    ga4_product_region_df = pd.DataFrame()
    if ga4_id:
        ga4_client = ga4_authenticate()
        if ga4_client:
            print("  Fetching GA4 by Item Name (product)...")
            ga4_product_df = fetch_ga4_product(ga4_id, ga4_client, start_date, end_date)
            if not ga4_product_df.empty:
                print(f"  ✓ GA4 Product: {len(ga4_product_df):,} rows (Revenue, Transactions)")
            print("  Fetching GA4 by State (region)...")
            ga4_region_df = fetch_ga4_region(ga4_id, ga4_client, start_date, end_date)
            if not ga4_region_df.empty:
                print(f"  ✓ GA4 State: {len(ga4_region_df):,} rows (Revenue, Transactions)")
            print("  Fetching GA4 by Item Name + State (for full merge)...")
            ga4_product_region_df = fetch_ga4_product_region(ga4_id, ga4_client, start_date, end_date)
            if not ga4_product_region_df.empty:
                print(f"  ✓ GA4 Product+State: {len(ga4_product_region_df):,} rows (Date, Product, State)")
            else:
                ga4_product_region_df = pd.DataFrame()
        else:
            print("  ⚠️  GA4 auth failed; skipping GA4.")
            ga4_product_region_df = pd.DataFrame()
    else:
        print("  ⚠️  No ga4_id for this client; skipping GA4.")
        ga4_product_region_df = pd.DataFrame()

    # Data is already for the selected range (APIs requested start_date..end_date). Ensure Date is datetime only; do not filter to specific dates.
    if ads_df is not None and not ads_df.empty and "Date" in ads_df.columns:
        ads_df["Date"] = pd.to_datetime(ads_df["Date"], errors="coerce")
    if ga4_product_df is not None and not ga4_product_df.empty and "Date" in ga4_product_df.columns:
        ga4_product_df["Date"] = pd.to_datetime(ga4_product_df["Date"], errors="coerce")
    if ga4_region_df is not None and not ga4_region_df.empty and "Date" in ga4_region_df.columns:
        ga4_region_df["Date"] = pd.to_datetime(ga4_region_df["Date"], errors="coerce")
    if ga4_product_region_df is not None and not ga4_product_region_df.empty and "Date" in ga4_product_region_df.columns:
        ga4_product_region_df["Date"] = pd.to_datetime(ga4_product_region_df["Date"], errors="coerce")
    print()

    # —— EDA report (in client folder) ——
    out_path = reports_dir / f"abtesting_EDA_{client_name.replace(' ', '_')}_{date.today().isoformat()}.txt"
    ads_for_report = pd.DataFrame() if ads_df is None else ads_df
    write_eda_report(out_path, start_date, end_date, client_name, ads_for_report, gmc_df, ga4_product_df, ga4_region_df)

    # —— Two merged datasets: (1) Date + Product + 6 vars  (2) Date + State + 6 vars — each with its EDA ——
    product_merged, used_product_level = merge_ga4_ads_only(ga4_product_df, ads_for_report)
    product_merge_label = "Date + Product (normalized name)" if used_product_level else "Date only"
    product_eda_path = reports_dir / f"ga4_ads_merged_EDA_product_{client_slug}_{date.today().isoformat()}.txt"
    write_ga4_ads_merged_eda_report(product_eda_path, product_merged, start_date, end_date, client_name, product_merge_label)
    state_merged = merge_ga4_ads_state_only(ga4_region_df, ads_for_report)
    state_eda_path = reports_dir / f"ga4_ads_merged_EDA_state_{client_slug}_{date.today().isoformat()}.txt"
    write_ga4_ads_merged_eda_report(state_eda_path, state_merged, start_date, end_date, client_name, "Date + State (Ads account-level by date)")
    # —— Full merge: Date + Product + State — one EDA ——
    full_merged = merge_ga4_ads_full(ga4_product_region_df, ads_for_report)
    full_eda_path = reports_dir / f"ga4_ads_merged_EDA_full_{client_slug}_{date.today().isoformat()}.txt"
    write_ga4_ads_merged_eda_report(full_eda_path, full_merged, start_date, end_date, client_name, "Date + Product + State (full; Ads at product level)")

    # —— A/B test (Per Product or Per State) — use full merged dataset for both when available ——
    print()
    print("  " + "=" * 60)
    print("  A/B TEST ANALYSIS (selected date range)")
    print("  " + "=" * 60)
    if not full_merged.empty:
        print("  Using full merged dataset (Date + Product + State) for A/B test inputs.")
    if ab_mode == "product":
        if not full_merged.empty:
            ga4_product_for_ab, ads_for_ab = full_merged_to_product_inputs(full_merged)
            if not ga4_product_for_ab.empty:
                run_ab_test_per_product(
                    client_name=client_name,
                    start_date=start_date,
                    end_date=end_date,
                    ga4_product_df=ga4_product_for_ab,
                    ads_df=ads_for_ab,
                    client_dir=client_dir,
                    csvs_dir=csvs_dir,
                    plots_dir=plots_dir,
                    reports_dir=reports_dir,
                    date_range_label=date_range_label,
                )
            else:
                run_ab_test_per_product(
                    client_name=client_name,
                    start_date=start_date,
                    end_date=end_date,
                    ga4_product_df=ga4_product_df,
                    ads_df=ads_df if ads_df is not None else pd.DataFrame(),
                    client_dir=client_dir,
                    csvs_dir=csvs_dir,
                    plots_dir=plots_dir,
                    reports_dir=reports_dir,
                    date_range_label=date_range_label,
                )
        else:
            run_ab_test_per_product(
                client_name=client_name,
                start_date=start_date,
                end_date=end_date,
                ga4_product_df=ga4_product_df,
                ads_df=ads_df if ads_df is not None else pd.DataFrame(),
                client_dir=client_dir,
                csvs_dir=csvs_dir,
                plots_dir=plots_dir,
                reports_dir=reports_dir,
                date_range_label=date_range_label,
            )
    else:
        if not full_merged.empty:
            ga4_region_for_ab = full_merged_to_state_inputs(full_merged)
            if not ga4_region_for_ab.empty:
                run_ab_test_per_state(
                    client_name=client_name,
                    start_date=start_date,
                    end_date=end_date,
                    ga4_region_df=ga4_region_for_ab,
                    ads_df=ads_for_report if ads_for_report is not None and not ads_for_report.empty else pd.DataFrame(),
                    client_dir=client_dir,
                    csvs_dir=csvs_dir,
                    plots_dir=plots_dir,
                    reports_dir=reports_dir,
                    date_range_label=date_range_label,
                )
            else:
                run_ab_test_per_state(
                    client_name=client_name,
                    start_date=start_date,
                    end_date=end_date,
                    ga4_region_df=ga4_region_df,
                    ads_df=ads_df if ads_df is not None else pd.DataFrame(),
                    client_dir=client_dir,
                    csvs_dir=csvs_dir,
                    plots_dir=plots_dir,
                    reports_dir=reports_dir,
                    date_range_label=date_range_label,
                )
        else:
            run_ab_test_per_state(
                client_name=client_name,
                start_date=start_date,
                end_date=end_date,
                ga4_region_df=ga4_region_df,
                ads_df=ads_df if ads_df is not None else pd.DataFrame(),
                client_dir=client_dir,
                csvs_dir=csvs_dir,
                plots_dir=plots_dir,
                reports_dir=reports_dir,
                date_range_label=date_range_label,
            )

    print()
    print("Done.")


if __name__ == "__main__":
    main()
