"""
AB Testing — Standalone data extraction script (no external script imports).
================================================
Gathers 1 year of data the same way as the COS analyzer (fresh or cache), then writes EDA reports.

Data sources:
- Google Ads: Impressions, Clicks, Conversions, Conversion Value. Same fetch logic as COS (inlined).
- GA4: Revenue (itemRevenue), Transactions (itemsPurchased). Dimensions: Item Name (itemName), State (region).

Run: python abtesting.py [ClientName]
     Default: HockeyMonkey. Use --no-cache for fresh fetch only.
"""
from pathlib import Path
from datetime import date, timedelta
from typing import Dict, Optional, Tuple, Any
import sys
import yaml
import pickle
import time
import requests
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
CACHE_DIR = BASE_DIR / "cache"

# Google Ads (same as COS)
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}
GOOGLE_ADS_MAX_DAYS = 365  # 1 year
GOOGLE_ADS_CHUNK_DAYS = 180
GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS = 14

# Same client IDs as COS analyzer
CLIENT_IDS = {
    "HockeyMonkey": {"merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    "GoalieMonkey": {"merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    "BaseballMonkey": {"merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
    "LacrosseMonkey": {"merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
    "HockeyMonkey CA": {"merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
    "Simply Seattle": {"merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"},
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


def _ads_save_cache(data: pd.DataFrame, cache_path: Path) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "wb") as f:
            pickle.dump(data, f)
    except Exception as e:
        print(f"    ⚠️  Cache save error: {e}")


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
        print("    ⚠️  Capping date range to 1 year")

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

            for batch in (data if isinstance(data, list) else [data]):
                for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                    camp = x.get("campaign", {})
                    seg = x.get("segments", {})
                    m = x.get("metrics", {})
                    row = {
                        "Campaign Name": camp.get("name", ""),
                        "Date": seg.get("date", ""),
                        "Device": seg.get("device", ""),
                        "Product Item ID": seg.get("product_item_id", ""),
                        "Product Title": seg.get("product_title", ""),
                        "Clicks": m.get("clicks", 0) or 0,
                        "Impressions": m.get("impressions", 0) or 0,
                        "Conversions": m.get("conversions", 0) or 0,
                    }
                    cost_micros = m.get("cost_micros", 0) or 0
                    row["Cost (USD)"] = cost_micros / 1_000_000 if cost_micros else 0
                    cv = m.get("conversions_value", 0) or 0
                    row["Conversion Value (USD)"] = float(cv) if cv else 0
                    row["CTR (%)"] = (m.get("ctr", 0) or 0) * 100
                    acpc = m.get("average_cpc", {})
                    row["Avg CPC (USD)"] = (acpc.get("micros", 0) or 0) / 1_000_000 if isinstance(acpc, dict) else 0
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
                            seg = x.get("segments", {})
                            m = x.get("metrics", {})
                            cost_m = m.get("cost_micros") or 0
                            cv = m.get("conversions_value") or 0
                            camp_rows.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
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
    """Load Ads OAuth strictly from google-ads.yaml (unified format)."""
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
    """Exchange refresh token for access token."""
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
  
    if not GA4_AVAILABLE:
        print("  ⚠️  GA4 libraries not available (install google-analytics-data)")
        return None
    if not CONFIG_PATH.exists():
        print(f"  ⚠️  Config not found: {CONFIG_PATH}")
        return None
        
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    ga4 = config.get("ga4", {})
    
    if not ga4.get("refresh_token") or not ga4.get("client_id") or not ga4.get("client_secret"):
        print("  ⚠️  GA4 config missing refresh_token, client_id, or client_secret in google-ads.yaml (ga4 section)")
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
    """GA4 report with dimensions date, itemName (Item Name); metrics itemRevenue, itemsPurchased (Transactions)."""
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


def write_eda_report(
    out_path: Path,
    start_date: date,
    end_date: date,
    client_name: str,
    ads_df: pd.DataFrame,
    ga4_product_df: pd.DataFrame,
    ga4_region_df: pd.DataFrame,
):
    """Write EDA of gathered data to a txt report."""
    lines = [
        "=" * 80,
        "AB TESTING — DATA EXTRACTION EDA",
        "=" * 80,
        f"Generated: {date.today().isoformat()}",
        f"Client: {client_name}",
        f"Date range: {start_date} to {end_date} (1 year)",
        "",
    ]

    # —— Google Ads ——
    lines.extend(["=" * 80, "1. GOOGLE ADS (COS method: shopping_performance_view + fallbacks)", "=" * 80])
    if ads_df is None or ads_df.empty:
        lines.append("  No data (API error or skipped).")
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

    # —— GA4 Product (Item Name) ——
    lines.extend(["=" * 80, "2. GA4 — BY ITEM NAME (product-level)", "=" * 80])
    lines.append("  Dimensions: Date, Item Name (GA4 dimension: itemName)")
    lines.append("  Metrics: Revenue (itemRevenue), Transactions (itemsPurchased)")
    if ga4_product_df is None or ga4_product_df.empty:
        lines.append("  No data.")
    else:
        lines.append(f"  Rows: {len(ga4_product_df):,}")
        lines.append(f"  Columns: {list(ga4_product_df.columns)}")
        rev = ga4_product_df["Revenue"].sum()
        trans = ga4_product_df["Transactions"].sum()
        lines.append(f"  Total Revenue: ${rev:,.2f}")
        lines.append(f"  Total Transactions: {trans:,.0f}")
        lines.append(f"  Unique Item Names: {ga4_product_df['Item Name'].nunique():,}")
        lines.append("  Sample (first 5 rows):")
        lines.append(ga4_product_df.head(5).to_string(index=False))
    lines.append("")

    # —— GA4 Region (State) ——
    lines.extend(["=" * 80, "3. GA4 — BY STATE (region-level)", "=" * 80])
    lines.append("  Dimensions: Date, State (GA4 dimension: region)")
    lines.append("  Metrics: Revenue (itemRevenue), Transactions (itemsPurchased)")
    if ga4_region_df is None or ga4_region_df.empty:
        lines.append("  No data.")
    else:
        lines.append(f"  Rows: {len(ga4_region_df):,}")
        lines.append(f"  Columns: {list(ga4_region_df.columns)}")
        rev = ga4_region_df["Revenue"].sum()
        trans = ga4_region_df["Transactions"].sum()
        lines.append(f"  Total Revenue: ${rev:,.2f}")
        lines.append(f"  Total Transactions: {trans:,.0f}")
        lines.append(f"  Unique States: {ga4_region_df['State'].nunique():,}")
        lines.append("  Sample (first 5 rows):")
        lines.append(ga4_region_df.head(5).to_string(index=False))
    lines.append("")

    lines.append("=" * 80)
    lines.append("END OF EDA")
    lines.append("=" * 80)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  ✓ EDA report saved: {out_path}")


def main():
    use_cache = "--no-cache" not in sys.argv
    args = [a for a in sys.argv[1:] if a != "--no-cache"]
    client_name = args[0] if args else "HockeyMonkey"

    if client_name not in CLIENT_IDS:
        print(f"Unknown client: {client_name}. Use one of: {list(CLIENT_IDS.keys())}")
        sys.exit(1)

    ids = CLIENT_IDS[client_name]
    customer_id = ids.get("customer_id")
    ga4_id = ids.get("ga4_id")

    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=365)
    print("=" * 80)
    print("AB TESTING — 1 year data extraction (COS method)")
    print("=" * 80)
    print(f"Client: {client_name}")
    print(f"Date range: {start_date} to {end_date}")
    print(f"Cache: {'yes' if use_cache else 'no (fresh only)'}")
    print()

    # —— Google Ads (same logic as COS, inlined above) ——
    ads_df = None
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
                start_date=start_date,
                end_date=end_date,
                use_cache=use_cache,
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

    # —— GA4 (same as COS: product + region) ——
    ga4_product_df = pd.DataFrame()
    ga4_region_df = pd.DataFrame()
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
        else:
            print("  ⚠️  GA4 auth failed; skipping GA4.")
    else:
        print("  ⚠️  No ga4_id for this client; skipping GA4.")

    # —— EDA report ——
    out_dir = BASE_DIR / "results"
    out_path = out_dir / f"abtesting_EDA_{client_name.replace(' ', '_')}_{date.today().isoformat()}.txt"
    ads_for_report = pd.DataFrame() if ads_df is None else ads_df
    write_eda_report(out_path, start_date, end_date, client_name, ads_for_report, ga4_product_df, ga4_region_df)

    print()
    print("Done.")


if __name__ == "__main__":
    main()