from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

# --- Libraries ---
try:
    import pandas as pd
    import yaml
    import requests
except ImportError as e:
    print(f"Required: pandas, pyyaml, requests. Error: {e}")
    sys.exit(1)

try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    GMC_OK = True
except ImportError:
    GMC_OK = False

try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import RunReportRequest, Dimension, Metric, DateRange
    from google.oauth2.credentials import Credentials
    GA4_OK = True
except ImportError:
    GA4_OK = False

# --- Paths & Global Constants ---
SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_YAML = SCRIPT_DIR / "google-ads.yaml"  # Single source of truth
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"
GMC_SCOPE = "https://www.googleapis.com/auth/content"
OUTPUT_DIR = SCRIPT_DIR / "EDA_5Clients_Reports"
# Accounts that often return 500 on full request; use 14-day chunks + retries
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}
CHUNK_DAYS_LIMITED = 14
ADS_RETRY_ATTEMPTS = 4

# --- Clients ---
CLIENTS = {
    "HockeyMonkey CA":   {"merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
    "HockeyMonkey":      {"merchant_id": "5630726",   "customer_id": "8349021709", "ga4_id": "338496321"},
    "GoalieMonkey":      {"merchant_id": "6027366",   "customer_id": "6278923025", "ga4_id": "314709220"},
    "LacrosseMonkey":    {"merchant_id": "5630446",   "customer_id": "8730313021", "ga4_id": "314664061"},
    "BaseballMonkey":    {"merchant_id": "6153786",   "customer_id": "8050129282", "ga4_id": "314681190"},
}

# ============== Helpers ==============

def flatten_dict(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten_dict(v, key))
        elif isinstance(v, list):
            if v and isinstance(v[0], dict):
                out[key] = json.dumps(v)
            else:
                out[key] = ", ".join(str(x) for x in v) if v else ""
        else:
            out[key] = v
    return out

def get_ads_token(ads_cfg: dict) -> str:
    """Uses logic from the successful connection test."""
    payload = {
        "refresh_token": ads_cfg.get("refresh_token"),
        "client_id": ads_cfg.get("client_id"),
        "client_secret": ads_cfg.get("client_secret"),
        "grant_type": "refresh_token",
    }
    r = requests.post(TOKEN_URL, data=payload, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]

# ============== Fetchers ==============

def fetch_gmc(merchant_id: str, gmc_cfg: dict) -> "pd.DataFrame":
    """Authenticates via Service Account info directly from YAML."""
    if not GMC_OK or not gmc_cfg:
        return pd.DataFrame()
    
    print(f"        [GMC] Authenticating via Service Account from YAML...")
    creds = service_account.Credentials.from_service_account_info(
        gmc_cfg, 
        scopes=[GMC_SCOPE]
    )
    api = build("content", "v2.1", credentials=creds)
    
    all_p = []
    req = api.products().list(merchantId=merchant_id, maxResults=250)
    page = 0
    while req:
        try:
            resp = req.execute()
            items = resp.get("resources", [])
            all_p.extend(items)
            page += 1
            if page % 10 == 0:
                print(f"        [GMC] Page {page}, {len(all_p):,} products so far...")
            req = api.products().list_next(req, resp)
        except Exception as e:
            print(f"        [GMC] Error: {e}")
            break
    
    return pd.DataFrame([flatten_dict(p) for p in all_p]) if all_p else pd.DataFrame()

def _ads_post_with_retry(url: str, headers: dict, payload: dict, timeout: int = 180) -> requests.Response:
    """POST with retries on 500/503 so LIMITED_FIELDS accounts can succeed."""
    for attempt in range(ADS_RETRY_ATTEMPTS):
        r = requests.post(url, json=payload, headers=headers, timeout=timeout)
        if r.status_code in (500, 503) and attempt < ADS_RETRY_ATTEMPTS - 1:
            wait = 2 * (2 ** attempt)
            print(f"        [Google Ads] HTTP {r.status_code} — retry {attempt + 1}/{ADS_RETRY_ATTEMPTS} in {wait}s...")
            time.sleep(wait)
            continue
        return r
    return r


def _parse_ads_results(data: Any) -> List[dict]:
    rows = []
    for batch in (data if isinstance(data, list) else [data]):
        for x in (batch.get("results") or []):
            c, s, m = x.get("campaign", {}), x.get("segments", {}), x.get("metrics", {})
            cost_m = m.get("cost_micros", 0)
            rows.append({
                "Campaign Name": c.get("name", ""),
                "Date": s.get("date", ""),
                "Product Item ID": s.get("product_item_id", ""),
                "Product Title": s.get("product_title", ""),
                "Clicks": m.get("clicks", 0),
                "Impressions": m.get("impressions", 0),
                "Cost (USD)": int(cost_m) / 1_000_000,
                "Conversions": m.get("conversions", 0),
                "Conversion Value (USD)": float(m.get("conversions_value", 0)),
            })
    return rows


def fetch_google_ads(customer_id: str, ads_cfg: dict, tok: str, start: date, end: date) -> "pd.DataFrame":
    cid_clean = customer_id.replace("-", "")
    is_limited = cid_clean in LIMITED_FIELDS_CUSTOMERS
    print(f"        [Google Ads] Requesting searchStream (customer {cid_clean})...")
    if is_limited:
        print(f"        [Google Ads] LIMITED_FIELDS: using {CHUNK_DAYS_LIMITED}-day chunks + retries")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid_clean}/googleAds:searchStream"
    h = {
        "Authorization": f"Bearer {tok}",
        "developer-token": ads_cfg["developer_token"],
        "Content-Type": "application/json",
    }
    if ads_cfg.get("login_customer_id"):
        h["login-customer-id"] = str(ads_cfg["login_customer_id"]).replace("-", "")

    all_rows: List[dict] = []
    chunk_days = CHUNK_DAYS_LIMITED if is_limited else (end - start).days + 1
    d = start
    while d <= end:
        c_end = min(d + timedelta(days=chunk_days), end)
        q = f"""
            SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type,
                   segments.date, segments.device, segments.product_item_id, segments.product_title,
                   metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value,
                   metrics.ctr, metrics.average_cpc
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
            ORDER BY segments.date
        """
        r = _ads_post_with_retry(url, h, {"query": q})
        if r.status_code != 200:
            if is_limited:
                print(f"        [Google Ads] Chunk {d}–{c_end} failed (HTTP {r.status_code}); trying campaign fallback...")
                q_camp = f"""
                    SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                    FROM campaign
                    WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
                      AND campaign.advertising_channel_type IN ('SHOPPING', 'PERFORMANCE_MAX')
                    ORDER BY segments.date
                """
                r2 = _ads_post_with_retry(url, h, {"query": q_camp})
                if r2.status_code == 200:
                    data = r2.json()
                    for batch in (data if isinstance(data, list) else [data]):
                        for x in (batch.get("results") or []):
                            s, m = x.get("segments", {}), x.get("metrics", {})
                            cost_m = m.get("cost_micros", 0)
                            all_rows.append({
                                "Campaign Name": x.get("campaign", {}).get("name", ""),
                                "Date": s.get("date", ""),
                                "Product Item ID": "",
                                "Product Title": "All (campaign)",
                                "Clicks": 0,
                                "Impressions": 0,
                                "Cost (USD)": int(cost_m) / 1_000_000,
                                "Conversions": 0,
                                "Conversion Value (USD)": float(m.get("conversions_value", 0)),
                            })
                else:
                    print(f"        [Google Ads] Fallback also failed ({r2.status_code}); skipping chunk.")
            else:
                print(f"        [Google Ads] HTTP {r.status_code}; returning empty.")
            d = c_end + timedelta(days=1)
            continue
        data = r.json()
        all_rows.extend(_parse_ads_results(data))
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(all_rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df

def fetch_ga4(ga4_id: str, ga4_cfg: dict, start: date, end: date) -> "pd.DataFrame":
    """Authenticates via Credentials object using YAML data."""
    if not GA4_OK or not ga4_cfg:
        return pd.DataFrame()
    
    creds = Credentials(
        token=None,
        refresh_token=ga4_cfg["refresh_token"],
        token_uri=TOKEN_URL,
        client_id=ga4_cfg["client_id"],
        client_secret=ga4_cfg["client_secret"],
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    client = BetaAnalyticsDataClient(credentials=creds)
    
    req = RunReportRequest(
        property=f"properties/{ga4_id}",
        dimensions=[Dimension(name="date"), Dimension(name="itemName")],
        metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
        date_ranges=[DateRange(start_date=start.strftime("%Y-%m-%d"), end_date=end.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    try:
        resp = client.run_report(req)
        rows = []
        for row in resp.rows:
            rows.append({
                "Date": row.dimension_values[0].value,
                "Product Name": row.dimension_values[1].value,
                "GA4 Revenue": float(row.metric_values[0].value),
                "GA4 Purchases": float(row.metric_values[1].value),
            })
        df = pd.DataFrame(rows)
        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        return df
    except Exception as e:
        print(f"        [GA4] Error: {e}")
        return pd.DataFrame()

# ============== EDA & Reporting ==============

def _pct(n: int, total: int) -> str:
    return f"({100.0 * n / total:.1f}%)" if total else "(0.0%)"

def run_eda(df: "pd.DataFrame", name: str, lines: List[str]) -> None:
    if df is None or df.empty:
        lines.append(f"  ❌ {name}: EMPTY (0 rows)\n")
        return
    n = len(df)
    lines.extend([f"  ✅ {name}: {n:,} rows, {len(df.columns)} columns", ""])
    for i, col in enumerate(df.columns, 1):
        d = df[col]
        non_null = int(d.notna().sum())
        null_count = int(d.isna().sum())
        lines.append(f"     {i:3d}. '{col}'")
        lines.append(f"         • Non-null: {non_null:,} {_pct(non_null, n)}")
        lines.append(f"         • Null: {null_count:,} {_pct(null_count, n)}")
        lines.append("")

def write_report(client: str, gmc: pd.DataFrame, ads: pd.DataFrame, ga4: pd.DataFrame, start: date, end: date) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / f"{client.replace(' ', '_')}_EDA_Standalone.txt"
    lines = [
        "=" * 80, f"EDA REPORT — {client}", f"Range: {start} to {end}", "=" * 80, ""
    ]
    run_eda(gmc, "1. GMC PRODUCTS", lines)
    run_eda(ads, "2. GOOGLE ADS", lines)
    run_eda(ga4, "3. GA4 DATA", lines)
    out.write_text("\n".join(lines), encoding="utf-8")
    return out

# ============== Main Execution ==============

def main():
    end = date.today()
    start = end - timedelta(days=6 * 31)
    
    print(f"Loading configuration from {CONFIG_YAML}...")
    try:
        full_cfg = yaml.safe_load(CONFIG_YAML.read_text(encoding='utf-8'))
        ads_cfg = full_cfg.get("ads", {})
        gmc_cfg = full_cfg.get("gmc", {})
        ga4_cfg = full_cfg.get("ga4", {})
        ads_tok = get_ads_token(ads_cfg)
        print("✅ Config and Access Token acquired.\n")
    except Exception as e:
        print(f"❌ CRITICAL ERROR: {e}")
        return

    for i, (client, ids) in enumerate(CLIENTS.items(), 1):
        print(f"[{i}/5] Processing {client}...")
        
        gmc_df = fetch_gmc(ids["merchant_id"], gmc_cfg) if ids.get("merchant_id") else pd.DataFrame()
        ads_df = fetch_google_ads(ids["customer_id"], ads_cfg, ads_tok, start, end) if ids.get("customer_id") else pd.DataFrame()
        ga4_df = fetch_ga4(ids["ga4_id"], ga4_cfg, start, end) if ids.get("ga4_id") else pd.DataFrame()
        
        path = write_report(client, gmc_df, ads_df, ga4_df, start, end)
        print(f"      -> Report generated: {path.name}\n")
        time.sleep(1)

if __name__ == "__main__":
    main()