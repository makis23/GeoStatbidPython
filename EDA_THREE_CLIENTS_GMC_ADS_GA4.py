"""
EDA for GoalieMonkey, HockeyMonkey (US), HockeyMonkeyCA
========================================================
Run by an engineer: fetches FRESH data (no cache) from GMC, Google Ads, and GA4,
runs a detailed EDA per source, writes one consolidated TXT.

Purpose: Understand what we export from each source and how to work with the data
(join keys, caveats, product-level vs date-only, etc.).

Run: python EDA_THREE_CLIENTS_GMC_ADS_GA4.py
See RUN_EDA_README.txt for: files to pack, credentials, pip install, folder layout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional

import pandas as pd

# Project root = folder containing this script (or EDA_PROJECT_DIR). Add to path
# so "from COS_OVERSEND_UNDERSPEND_ANALYZER import ..." works when both files
# are in the same folder.
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Reduce log noise from COS_OVERSEND_UNDERSPEND_ANALYZER during fetch
import logging
logging.getLogger().setLevel(logging.WARNING)
for _n in ["COS_OVERSEND", "COS"]:
    logging.getLogger(_n).setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Config: 3 clients and date ranges (fresh fetch, no cache)
# ---------------------------------------------------------------------------
CLIENTS = [
    {"name": "GoalieMonkey", "merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    {"name": "HockeyMonkey", "merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    {"name": "HockeyMonkeyCA", "merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
]
EDA_ADS_DAYS = 30   # Google Ads: last N days (keeps fetch tractable)
EDA_GA4_DAYS = 365  # GA4: last N days
OUTPUT_DIR = BASE_DIR / "results" / "COS_Analysis"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _log(buf: List[str], s: str) -> None:
    buf.append(s)


def _series_stats(ser, name: str) -> List[str]:
    out: List[str] = []
    if ser is None or (hasattr(ser, 'empty') and ser.empty):
        out.append(f"      {name}: N/A (missing or empty)")
        return out
    n = ser.count()
    uniq = ser.nunique()
    out.append(f"      {name}: non-null={n:,}, unique={uniq}")
    if uniq <= 20 and n > 0:
        sample = ser.dropna().astype(str).head(10).tolist()
        out.append(f"         sample: {sample[:5]}{'...' if len(sample)>5 else ''}")
    elif n > 0:
        sample = ser.dropna().astype(str).head(3).tolist()
        out.append(f"         sample: {sample}")
    return out


def eda_gmc(df, source_label: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{source_label}] GMC PRODUCTS")
    _log(lines, "  " + "-" * 60)
    if df is None or (getattr(df, "empty", False) and (not hasattr(df, "columns") or len(df.columns) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {df.shape[0]:,} rows x {df.shape[1]} cols")
    dc = df.dtypes.astype(str).to_dict()
    _log(lines, "    dtypes (first 20): " + ", ".join([f"{k}={v}" for k, v in list(dc.items())[:20]]) + (" ..." if len(dc) > 20 else ""))
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    # Join‑relevant
    for c in ["offerId", "id", "title", "brand", "price.value", "availability"]:
        if c in df.columns:
            for L in _series_stats(df[c], c):
                _log(lines, L)
    # Null counts (top 15 cols by null pct)
    nulls = df.isnull().sum()
    nullp = (nulls / len(df) * 100).round(1)
    top = nullp.nlargest(15)
    _log(lines, "    null % (top 15): " + ", ".join([f"{k}={v}%" for k, v in top.items()]))
    # Sample row (first, key cols only)
    key_cols = [c for c in ["id", "offerId", "title", "brand", "price.value"] if c in df.columns]
    if key_cols:
        row = df[key_cols].iloc[0]
        _log(lines, "    sample row (key): " + str(row.to_dict()))
    _log(lines, "")
    return lines


def eda_googleads(df, source_label: str, date_range: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{source_label}] GOOGLE ADS (SHOPPING)")
    _log(lines, "  " + "-" * 60)
    _log(lines, f"    requested date range: {date_range}")
    if df is None or (getattr(df, "empty", False) and (not hasattr(df, "columns") or len(df.columns) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {df.shape[0]:,} rows x {df.shape[1]} cols")
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    # Date
    if "Date" in df.columns:
        d = df["Date"].dropna()
        if len(d) > 0:
            d = d.astype(str)
            _log(lines, f"    Date: non-null={d.count():,}, unique={d.nunique()}, range≈ {d.min()} .. {d.max()}")
        else:
            _log(lines, "    Date: all null or empty")
    else:
        _log(lines, "    Date: column missing")
    # Product keys
    for c in ["Product Title", "Product Name", "Product Item ID"]:
        if c in df.columns:
            for L in _series_stats(df[c], c):
                _log(lines, L)
    # Metrics
    for c in ["Cost (USD)", "Conversion Value (USD)", "Impressions", "Clicks", "Conversions"]:
        if c in df.columns:
            s = df[c]
            try:
                tot = float(pd.to_numeric(s, errors="coerce").sum())
                nn = s.notna().sum()
                _log(lines, f"      {c}: sum={tot:,.2f}, non-null={nn:,}")
            except Exception:
                _log(lines, f"      {c}: (non-numeric or error)")
    # Detect empty product / no spend
    cost_col = "Cost (USD)" if "Cost (USD)" in df.columns else None
    cv_col = "Conversion Value (USD)" if "Conversion Value (USD)" in df.columns else None
    pt_col = "Product Title" if "Product Title" in df.columns else None
    if cost_col and cv_col:
        csum = pd.to_numeric(df[cost_col], errors="coerce").sum()
        vsum = pd.to_numeric(df[cv_col], errors="coerce").sum()
        _log(lines, f"    >>> Cost sum={csum:,.2f}, Conversion Value sum={vsum:,.2f}")
    if pt_col and len(df) > 0:
        uniq = df[pt_col].astype(str).str.strip().replace("", "{{empty}}").nunique()
        empty_ish = (df[pt_col].fillna("").astype(str).str.strip() == "").all()
        _log(lines, f"    >>> Product Title: unique={uniq}, effectively_all_empty={bool(empty_ish)}")
    _log(lines, "")
    return lines


def eda_ga4(df, source_label: str, date_range: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{source_label}] GA4")
    _log(lines, "  " + "-" * 60)
    _log(lines, f"    requested date range: {date_range}")
    if df is None or (getattr(df, "empty", False) and (not hasattr(df, "columns") or len(df.columns) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {df.shape[0]:,} rows x {df.shape[1]} cols")
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    if "Date" in df.columns:
        d = df["Date"].dropna()
        if len(d) > 0:
            _log(lines, f"    Date: non-null={d.count():,}, unique={d.nunique()}, range≈ {str(d.min())} .. {str(d.max())}")
        else:
            _log(lines, "    Date: all null")
    if "Product Name" in df.columns:
        for L in _series_stats(df["Product Name"], "Product Name"):
            _log(lines, L)
        all_null = df["Product Name"].isna().all()
        _log(lines, f"    >>> Product Name all-null (date-only): {all_null}")
    for c in ["GA4 Revenue", "GA4 Purchases"]:
        if c in df.columns:
            try:
                tot = float(pd.to_numeric(df[c], errors="coerce").sum())
                _log(lines, f"      {c}: sum={tot:,.2f}")
            except Exception:
                _log(lines, f"      {c}: (non-numeric or error)")
    _log(lines, "")
    return lines


def _ga4_authenticate_eda(project_root: Path):
    """GA4 auth using project_root/.secrets and project_root/client_secret_*.json.
    Lets the engineer run without a 'GeoStatbid' sibling folder."""
    try:
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        import pickle
    except ImportError:
        return None
    SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]
    secrets_dir = project_root / ".secrets"
    secrets_dir.mkdir(parents=True, exist_ok=True)
    token_path = secrets_dir / "python_ga4_token.pickle"
    # Prefer client_secret_*.json in project root
    candidates = list(project_root.glob("client_secret_*.json"))
    if not candidates:
        candidates = [project_root / "client_secret.json"] if (project_root / "client_secret.json").exists() else []
    if not candidates:
        return None
    client_secrets = str(candidates[0])
    creds = None
    if token_path.exists():
        with open(token_path, "rb") as f:
            creds = pickle.load(f)
    if not creds or not creds.valid:
        if creds and creds.expired and getattr(creds, "refresh_token", None):
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "wb") as f:
            pickle.dump(creds, f)
    return BetaAnalyticsDataClient(credentials=creds)


def how_to_work_with(
    gmc_df, ads_df, ga4_df,
    client_name: str,
    lines: List[str],
) -> None:
    _log(lines, f"  HOW TO WORK WITH [{client_name}]")
    _log(lines, "  " + "-" * 60)
    # GMC join key
    g_ok = gmc_df is not None and not getattr(gmc_df, 'empty', True)
    g_title = (gmc_df["title"].notna().sum() > 0) if g_ok and "title" in gmc_df.columns else False
    g_offer = (gmc_df["offerId"].notna().sum() > 0) if g_ok and "offerId" in gmc_df.columns else False
    _log(lines, f"    GMC: title for join={'OK' if g_title else 'weak/missing'}, offerId for join={'OK' if g_offer else 'weak/missing'}")
    # Ads join key and spend
    a_ok = ads_df is not None and not getattr(ads_df, 'empty', True)
    a_pt = False
    a_pid = False
    a_cost = 0.0
    a_cv = 0.0
    if a_ok:
        if "Product Title" in ads_df.columns:
            a_pt = (ads_df["Product Title"].astype(str).str.strip().replace("", pd.NA).dropna()).shape[0] > 0
        if "Product Item ID" in ads_df.columns:
            a_pid = (ads_df["Product Item ID"].astype(str).str.strip().replace("", pd.NA).dropna()).shape[0] > 0
        if "Cost (USD)" in ads_df.columns:
            a_cost = float(pd.to_numeric(ads_df["Cost (USD)"], errors="coerce").sum())
        if "Conversion Value (USD)" in ads_df.columns:
            a_cv = float(pd.to_numeric(ads_df["Conversion Value (USD)"], errors="coerce").sum())
    _log(lines, f"    Google Ads: Product Title usable={'yes' if a_pt else 'NO (empty/single)'}, Product Item ID usable={'yes' if a_pid else 'NO'}")
    _log(lines, f"               Cost sum={a_cost:,.2f}, Conversion Value sum={a_cv:,.2f} => has_spend={a_cost>0 or a_cv>0}")
    # GA4
    ga4_ok = ga4_df is not None and not getattr(ga4_df, 'empty', True)
    ga4_prod = False
    ga4_rev = 0.0
    if ga4_ok:
        if "Product Name" in ga4_df.columns:
            ga4_prod = ga4_df["Product Name"].notna().any()
        if "GA4 Revenue" in ga4_df.columns:
            ga4_rev = float(pd.to_numeric(ga4_df["GA4 Revenue"], errors="coerce").sum())
    _log(lines, f"    GA4: product-level={'yes' if ga4_prod else 'NO (date-only)'}, GA4 Revenue sum={ga4_rev:,.2f}")
    # Join strategy
    _log(lines, "    Join: GMC<>Ads on Product Title (or Product Item ID→offerId if Title empty); GA4 on Date+Product if product-level, else Date-only.")
    _log(lines, "    has_performance_data: (Cost+ConversionValue>0) OR (GA4 Revenue>0).")
    _log(lines, "")


def main() -> None:
    # Project root: folder with this script and credentials (or set EDA_PROJECT_DIR).
    PROJECT_ROOT = Path(os.environ.get("EDA_PROJECT_DIR", str(BASE_DIR)))
    # Point the analyzer at PROJECT_ROOT so it finds credentials.json, google-ads.yaml,
    # gmc_credentials.json, and cache in that folder (no hardcoded C:\... path).
    import COS_OVERSEND_UNDERSPEND_ANALYZER as _ana
    _ana.BASE_DIR = PROJECT_ROOT
    _ana.CREDENTIALS_PATH = PROJECT_ROOT / "credentials.json"
    _ana.CONFIG_PATH = PROJECT_ROOT / "google-ads.yaml"
    _ana.GMC_CREDENTIALS_PATH = PROJECT_ROOT / "gmc_credentials.json"
    _ana.CACHE_DIR = PROJECT_ROOT / "cache"

    out_buf: List[str] = []
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    _log(out_buf, "=" * 100)
    _log(out_buf, "EDA: GOALIEMONKEY, HOCKEYMONKEY (US), HOCKEYMONKEYCA — GMC, GOOGLE ADS, GA4 (FRESH, NO CACHE)")
    _log(out_buf, "=" * 100)
    _log(out_buf, f"Generated: {datetime.now().isoformat()}")
    _log(out_buf, f"Project root: {PROJECT_ROOT}")
    _log(out_buf, f"Google Ads window: last {EDA_ADS_DAYS} days | GA4 window: last {EDA_GA4_DAYS} days")
    _log(out_buf, "")

    end_date = date.today()
    ads_start = end_date - timedelta(days=EDA_ADS_DAYS)
    ga4_start = end_date - timedelta(days=EDA_GA4_DAYS)
    ads_range = f"{ads_start} to {end_date}"
    ga4_range = f"{ga4_start} to {end_date}"

    # GA4 client once for all (uses project_root/.secrets and client_secret_*.json)
    ga4_client = None
    try:
        ga4_client = _ga4_authenticate_eda(PROJECT_ROOT)
    except Exception as e:
        _log(out_buf, f"GA4 auth failed: {e}")
        _log(out_buf, "  GA4 fetches will be skipped.")
        _log(out_buf, "")

    for client in CLIENTS:
        cname = client["name"]
        _log(out_buf, "=" * 100)
        _log(out_buf, f"CLIENT: {cname}")
        _log(out_buf, f"  merchant_id={client['merchant_id']}, customer_id={client['customer_id']}, ga4_id={client['ga4_id']}")
        _log(out_buf, "")

        gmc_df = None
        ads_df = None
        ga4_df = None

        # --- GMC (use_cache=False) ---
        try:
            from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_gmc_products_standalone
            gmc_df = fetch_gmc_products_standalone(
                merchant_id=client["merchant_id"],
                use_cache=False,
                client_label=cname,
            )
        except Exception as e:
            _log(out_buf, f"  GMC fetch error: {e}")
        if gmc_df is not None and hasattr(gmc_df, 'empty') and gmc_df.empty:
            gmc_df = None
        out_buf.extend(eda_gmc(gmc_df, cname))

        # --- Google Ads (use_cache=False) ---
        try:
            from COS_OVERSEND_UNDERSPEND_ANALYZER import (
                load_oauth_config,
                fetch_access_token,
                fetch_google_ads_shopping_performance_standalone,
            )
            cfg = load_oauth_config()
            tok = fetch_access_token(cfg)
            ads_df, _ = fetch_google_ads_shopping_performance_standalone(
                customer_id=client["customer_id"],
                config=cfg,
                access_token=tok,
                start_date=ads_start,
                end_date=end_date,
                use_cache=False,
                client_label=cname,
            )
            if ads_df is None:
                ads_df = pd.DataFrame()
        except Exception as e:
            _log(out_buf, f"  Google Ads fetch error: {e}")
            ads_df = pd.DataFrame()
        out_buf.extend(eda_googleads(ads_df, cname, ads_range))

        # --- GA4 (use_cache=False) ---
        if ga4_client is not None:
            try:
                from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_ga4_product_data_standalone
                ga4_df = fetch_ga4_product_data_standalone(
                    ga4_id=client["ga4_id"],
                    client=ga4_client,
                    start_date=ga4_start,
                    end_date=end_date,
                    use_cache=False,
                    client_label=cname,
                )
            except Exception as e:
                _log(out_buf, f"  GA4 fetch error: {e}")
            if ga4_df is not None and hasattr(ga4_df, 'empty') and ga4_df.empty:
                ga4_df = None
        else:
            _log(out_buf, f"  [{cname}] GA4: skipped (no client)")
        out_buf.extend(eda_ga4(ga4_df, cname, ga4_range))

        how_to_work_with(gmc_df, ads_df, ga4_df, cname, out_buf)

    # Write TXT (use PROJECT_ROOT so it respects EDA_PROJECT_DIR)
    out_dir = PROJECT_ROOT / "results" / "COS_Analysis"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"EDA_ThreeClients_GMC_Ads_GA4_{ts}.txt"
    out_path.write_text("\n".join(out_buf), encoding="utf-8")
    print(f"EDA report written: {out_path}")
    return


if __name__ == "__main__":
    main()
