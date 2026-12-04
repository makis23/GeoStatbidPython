from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# --- Libraries ---
try:
    import numpy as np
    import pandas as pd
    import yaml
    import requests
except ImportError as e:
    print(f"Required: pandas, numpy, pyyaml, requests. Error: {e}")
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

def fetch_google_ads(customer_id: str, ads_cfg: dict, tok: str, start: date, end: date) -> "pd.DataFrame":
    cid_clean = customer_id.replace("-", "")
    print(f"        [Google Ads] Requesting searchStream (customer {cid_clean})...")
    q = f"""
        SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type,
               segments.date, segments.device, segments.product_item_id, segments.product_title,
               metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value,
               metrics.ctr, metrics.average_cpc
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start:%Y-%m-%d}' AND '{end:%Y-%m-%d}'
        ORDER BY segments.date
    """
    url = f"{GOOGLE_ADS_BASE}/customers/{cid_clean}/googleAds:searchStream"
    h = {
        "Authorization": f"Bearer {tok}",
        "developer-token": ads_cfg["developer_token"],
        "Content-Type": "application/json"
    }
    if ads_cfg.get("login_customer_id"):
        h["login-customer-id"] = str(ads_cfg["login_customer_id"]).replace("-", "")

    r = requests.post(url, json={"query": q}, headers=h, timeout=180)
    r.raise_for_status()

    rows = []
    for batch in (r.json() if isinstance(r.json(), list) else [r.json()]):
        for x in (batch.get("results") or []):
            c = x.get("campaign", {})
            s = x.get("segments", {})
            m = x.get("metrics", {})

            cost_m = m.get("costMicros", 0)

            rows.append({
                "Campaign Name": c.get("name", ""),
                "Date": s.get("date", ""),
                "Product Item ID": s.get("productItemId", ""),
                "Product Title": s.get("productTitle", ""),
                "Clicks": m.get("clicks", 0),
                "Impressions": m.get("impressions", 0),
                "Cost (USD)": int(cost_m) / 1_000_000,
                "Conversions": m.get("conversions", 0),
                "Conversion Value (USD)": float(m.get("conversionsValue", 0)),
            })

    df = pd.DataFrame(rows)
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

# ============== Join (two-step: ID first, then product name fallback) ==============

def join_ads_gmc_ga4(
    ads_df: pd.DataFrame,
    gmc_df: pd.DataFrame,
    ga4_df: pd.DataFrame,
    client_name: str = "Unknown",
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """
    Two-step merge: Ads + GMC (ID first, product name fallback), then GA4.
    Returns (joined_df, join_stats) where join_stats has:
        matched_on_id, fallback_on_name, merged_name_only, total_joined
    """
    join_stats: Dict[str, int] = {"matched_on_id": 0, "fallback_on_name": 0, "merged_name_only": 0, "total_joined": 0}

    if ads_df.empty:
        return pd.DataFrame(), join_stats

    metric_cols = ["Clicks", "Impressions", "Cost (USD)", "Conversions", "Conversion Value (USD)"]
    for c in metric_cols:
        if c in ads_df.columns:
            ads_df = ads_df.copy()
            ads_df[c] = pd.to_numeric(ads_df[c], errors="coerce").fillna(0)

    ads_product_col = "Product Title" if "Product Title" in ads_df.columns else "Product Name"
    ads_df = ads_df.copy()
    ads_df["Normalized_Product_Name"] = ads_df[ads_product_col].astype(str).str.strip().str.lower()

    ads_id_col = "Product Item ID" if "Product Item ID" in ads_df.columns else None
    if ads_id_col:
        _raw = ads_df[ads_id_col].astype(str).str.strip().str.lower().replace(["", "nan", "none"], np.nan)
        ads_df["Normalized_Product_ID"] = _raw
    else:
        ads_df["Normalized_Product_ID"] = np.nan

    agg_dict = {col: "sum" for col in metric_cols if col in ads_df.columns}
    agg_dict["Normalized_Product_ID"] = "first"
    googleads_by_product = ads_df.groupby(["Date", "Normalized_Product_Name"]).agg(agg_dict).reset_index()

    if gmc_df.empty:
        joined_df = googleads_by_product.copy()
        join_stats["total_joined"] = len(joined_df)
        return joined_df, join_stats

    gmc_product_col = "title" if "title" in gmc_df.columns else next((c for c in ["Title", "product_title"] if c in gmc_df.columns), None)
    if not gmc_product_col:
        joined_df = googleads_by_product.copy()
        join_stats["total_joined"] = len(joined_df)
        return joined_df, join_stats
    gmc_brand_col = "brand" if "brand" in gmc_df.columns else "Brand"

    gmc_clean = gmc_df.copy()
    gmc_clean["Normalized_Product_Name"] = gmc_clean[gmc_product_col].astype(str).str.strip().str.lower()

    gmc_id_col = "offerId" if "offerId" in gmc_clean.columns else None
    if gmc_id_col:
        _g = gmc_clean[gmc_id_col].astype(str).str.strip().str.lower().replace(["", "nan", "none"], np.nan)
        gmc_clean["Normalized_Product_ID"] = _g
    else:
        gmc_clean["Normalized_Product_ID"] = np.nan

    gmc_for_name = gmc_clean.drop_duplicates(subset=["Normalized_Product_Name"], keep="first")
    gmc_for_id = gmc_clean.dropna(subset=["Normalized_Product_ID"]).drop_duplicates(subset=["Normalized_Product_ID"], keep="first")

    ads_has_id = googleads_by_product["Normalized_Product_ID"].notna()
    parts: List[pd.DataFrame] = []

    if ads_has_id.any():
        ads_with_id = googleads_by_product[ads_has_id]
        merged_on_id = ads_with_id.merge(
            gmc_for_id,
            left_on="Normalized_Product_ID",
            right_on="Normalized_Product_ID",
            how="left",
            suffixes=("", "_gmc"),
        )
        dup_cols = [c for c in merged_on_id.columns if c.endswith("_gmc")]
        if dup_cols:
            merged_on_id = merged_on_id.drop(columns=dup_cols)

        id_matched = merged_on_id[gmc_brand_col].notna() if gmc_brand_col in merged_on_id.columns else pd.Series([False] * len(merged_on_id))
        parts.append(merged_on_id[id_matched])
        join_stats["matched_on_id"] = int(id_matched.sum())

        unmatched = merged_on_id[~id_matched]
        if len(unmatched) > 0:
            base_cols = ["Date", "Normalized_Product_Name", "Normalized_Product_ID"] + [c for c in metric_cols if c in unmatched.columns]
            unmatched_base = unmatched[[c for c in base_cols if c in unmatched.columns]].copy()
            fallback = unmatched_base.merge(gmc_for_name, on="Normalized_Product_Name", how="left")
            parts.append(fallback)
            join_stats["fallback_on_name"] = len(unmatched)

    if (~ads_has_id).any():
        ads_no_id = googleads_by_product[~ads_has_id]
        merged_name_only = ads_no_id.merge(gmc_for_name, on="Normalized_Product_Name", how="left")
        parts.append(merged_name_only)
        join_stats["merged_name_only"] = len(ads_no_id)

    joined_df = pd.concat(parts, ignore_index=True) if parts else googleads_by_product.copy()
    join_stats["total_joined"] = len(joined_df)

    # Merge GA4
    if not ga4_df.empty and "GA4 Revenue" in ga4_df.columns and "Product Name" in ga4_df.columns:
        ga4_tmp = ga4_df.copy()
        ga4_tmp["Normalized_Product_Name"] = ga4_tmp["Product Name"].astype(str).str.strip().str.lower()
        ga4_tmp["Date"] = pd.to_datetime(ga4_tmp["Date"], errors="coerce")
        ga4_cols = [c for c in ["GA4 Revenue", "GA4 Purchases"] if c in ga4_tmp.columns]
        if ga4_cols:
            ga4_grouped = ga4_tmp.groupby(["Date", "Normalized_Product_Name"], as_index=False)[ga4_cols].sum()
            joined_df = joined_df.merge(
                ga4_grouped,
                on=["Date", "Normalized_Product_Name"],
                how="left",
            )
        for c in ["GA4 Revenue", "GA4 Purchases"]:
            if c not in joined_df.columns:
                joined_df[c] = np.nan

    return joined_df, join_stats

# ============== Revenue Enrichment ==============

def apply_revenue_enrichment(joined_df: pd.DataFrame, ga4_df: pd.DataFrame) -> pd.DataFrame:
    """Create Revenue (USD) and Revenue Source columns (Ads Conv Value, Price×Conv fallback, GA4 override)."""
    if joined_df is None or joined_df.empty:
        return joined_df
    df = joined_df.copy()
    if "Conversion Value (USD)" in df.columns:
        df["Revenue (USD)"] = pd.to_numeric(df["Conversion Value (USD)"], errors="coerce")
        df["Revenue Source"] = "Ads Conversion Value"
    else:
        df["Revenue (USD)"] = np.nan
        df["Revenue Source"] = "Unknown"

    price_col = next((c for c in df.columns if "price" in str(c).lower() and "value" in str(c).lower() or str(c).lower() == "price"), None)
    if price_col and "Conversions" in df.columns:
        price_vals = pd.to_numeric(df[price_col], errors="coerce")
        conv_vals = pd.to_numeric(df["Conversions"], errors="coerce")
        calc_rev = price_vals * conv_vals
        missing = (df["Revenue (USD)"].isna()) | (df["Revenue (USD)"] == 0)
        override = missing & calc_rev.notna() & (calc_rev > 0)
        df.loc[override, "Revenue (USD)"] = calc_rev[override]
        df.loc[override, "Revenue Source"] = "Price × Conversions"

    if ga4_df is not None and not ga4_df.empty and "GA4 Revenue" in ga4_df.columns and "Product Name" in ga4_df.columns:
        ga4_tmp = ga4_df[["Date", "Product Name", "GA4 Revenue"]].copy()
        ga4_tmp["Normalized_Product_Name"] = ga4_tmp["Product Name"].astype(str).str.strip().str.lower()
        ga4_tmp["Date"] = pd.to_datetime(ga4_tmp["Date"], errors="coerce")
        ga4_grouped = ga4_tmp.groupby(["Date", "Normalized_Product_Name"], as_index=False)["GA4 Revenue"].sum()
        ga4_map = {(row["Date"], row["Normalized_Product_Name"]): row["GA4 Revenue"] for _, row in ga4_grouped.iterrows()}
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        for idx, row in df.iterrows():
            key = (row["Date"], row.get("Normalized_Product_Name", ""))
            if key in ga4_map and pd.notna(ga4_map[key]) and ga4_map[key] > 0:
                df.at[idx, "Revenue (USD)"] = ga4_map[key]
                df.at[idx, "Revenue Source"] = "GA4"
    return df

# ============== Pre-Join EDA (aligned with COS patterns) ==============

def _pct(n: int, total: int) -> str:
    return f"({100.0 * n / total:.1f}%)" if total else "(0.0%)"

def _column_block(df: pd.DataFrame, lines: List[str], n: int) -> None:
    """Write column stats with coverage for each column (COS-style)."""
    for i, col in enumerate(df.columns, 1):
        d = df[col]
        non_null = int(d.notna().sum())
        null_count = int(d.isna().sum())
        lines.append(f"     {i:3d}. '{col}'")
        lines.append(f"         • Data type: {d.dtype}")
        lines.append(f"         • Non-null: {non_null:,} {_pct(non_null, n)}")
        lines.append(f"         • Null: {null_count:,} {_pct(null_count, n)}")
        if pd.api.types.is_numeric_dtype(d):
            try:
                s = pd.to_numeric(d, errors="coerce")
                non_zero = int((s.fillna(0) != 0).sum())
                lines.append(f"         • Non-zero: {non_zero:,} {_pct(non_zero, n)}")
                mn, mx = s.min(skipna=True), s.max(skipna=True)
                mean_val = d.mean()
                if pd.notna(mn) and pd.notna(mx):
                    lines.append(f"         • Range: {mn:.2f} to {mx:.2f} (mean: {mean_val:.2f})")
            except Exception:
                lines.append(f"         • Coverage: —")
        else:
            blank = int((d.isna() | (d.astype(str).str.strip().isin(["", "nan", "None"]))).sum())
            non_blank = n - blank
            lines.append(f"         • Non-null: {non_null:,} {_pct(non_null, n)} | Non-blank: {non_blank:,} {_pct(non_blank, n)}")
            if non_null > 0:
                sample = d.dropna().head(3).astype(str).tolist()
                lines.append(f"         • Sample: {sample}")
        uniq = int(d.nunique())
        lines.append(f"         • Unique values: {uniq:,}")
        lines.append("")

def write_pre_join_eda(
    client: str,
    gmc: pd.DataFrame,
    ads: pd.DataFrame,
    ga4: pd.DataFrame,
    start: date,
    end: date,
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = OUTPUT_DIR / f"{client.replace(' ', '_')}_Pre_Join_EDA_{ts}.txt"

    lines: List[str] = []
    lines.append("=" * 80)
    lines.append("PRE-JOIN EXPLORATORY DATA ANALYSIS (EDA) REPORT")
    lines.append(f"Client: {client}")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Range: {start} to {end}")
    lines.append("=" * 80)
    lines.append("")
    lines.append("This report analyzes the 3 data sources BEFORE joining:")
    lines.append("  1. GMC (Google Merchant Center) Products")
    lines.append("  2. Google Ads Shopping Performance")
    lines.append("  3. GA4 (Google Analytics 4) Product Revenue")
    lines.append("")
    lines.append("=" * 80)
    lines.append("")

    # 1. GMC
    lines.append("=" * 80)
    lines.append("1. GMC (Google Merchant Center) PRODUCTS")
    lines.append("=" * 80)
    lines.append("")
    if gmc.empty:
        lines.append("  ❌ GMC DataFrame is EMPTY")
    else:
        n = len(gmc)
        lines.append(f"  ✅ GMC DataFrame: {n:,} rows, {len(gmc.columns)} columns")
        lines.append("")
        lines.append("  📋 ALL COLUMNS:")
        _column_block(gmc, lines, n)
        lines.append("  🔍 KEY COLUMNS:")
        pn = "title" if "title" in gmc.columns else next((c for c in ["Title", "product_title"] if c in gmc.columns), None)
        if pn:
            lines.append(f"     ✅ Product Name/Title: '{pn}'")
            lines.append(f"        • Non-empty: {gmc[pn].notna().sum():,}")
            lines.append(f"        • Unique: {gmc[pn].nunique():,}")
        pid = "offerId" if "offerId" in gmc.columns else None
        if pid:
            lines.append(f"     ✅ Product ID: '{pid}'")
        brand_col = "brand" if "brand" in gmc.columns else "Brand"
        if brand_col in gmc.columns:
            lines.append(f"     ✅ Brand: '{brand_col}'")
            lines.append(f"        • Non-empty: {gmc[brand_col].notna().sum():,}")
            lines.append(f"        • Unique brands: {gmc[brand_col].nunique():,}")
    lines.append("")

    # 2. Google Ads
    lines.append("=" * 80)
    lines.append("2. GOOGLE ADS SHOPPING PERFORMANCE")
    lines.append("=" * 80)
    lines.append("")
    if ads.empty:
        lines.append("  ❌ Google Ads DataFrame is EMPTY")
    else:
        n = len(ads)
        lines.append(f"  ✅ Google Ads DataFrame: {n:,} rows, {len(ads.columns)} columns")
        _date_col = next((c for c in ["Date", "date"] if c in ads.columns), None)
        if _date_col:
            _d = pd.to_datetime(ads[_date_col], errors="coerce")
            _min_d, _max_d = _d.min(), _d.max()
            lines.append(f"  📅 Date column '{_date_col}': Min (oldest) = {_min_d} | Max (newest) = {_max_d}")
        lines.append("")
        lines.append("  📋 ALL COLUMNS:")
        _column_block(ads, lines, n)
        lines.append("  📊 METRIC COLUMNS:")
        for col, label in [
            ("Cost (USD)", "Cost"),
            ("Conversion Value (USD)", "Revenue"),
            ("Conversions", "Conversions"),
            ("Clicks", "Clicks"),
        ]:
            if col in ads.columns:
                s = pd.to_numeric(ads[col], errors="coerce")
                total = s.sum()
                nn = int(s.notna().sum())
                nz = int((s.fillna(0) != 0).sum())
                pct_nn = 100.0 * nn / n if n else 0
                pct_nz = 100.0 * nz / n if n else 0
                lines.append(f"     ✅ {label}: '{col}'")
                lines.append(f"        • Total: {total:,.2f}" if "USD" in col or "Value" in col else f"        • Total: {total:,.0f}")
                lines.append(f"        • Non-null: {nn:,} ({pct_nn:.2f}%) | Non-zero: {nz:,} ({pct_nz:.2f}%)")
        lines.append("")
    lines.append("")

    # 3. GA4
    lines.append("=" * 80)
    lines.append("3. GA4 (Google Analytics 4) PRODUCT REVENUE")
    lines.append("=" * 80)
    lines.append("")
    if ga4.empty:
        lines.append("  ❌ GA4 DataFrame is EMPTY")
    else:
        n = len(ga4)
        lines.append(f"  ✅ GA4 DataFrame: {n:,} rows, {len(ga4.columns)} columns")
        _date_col = next((c for c in ["Date", "date"] if c in ga4.columns), None)
        if _date_col:
            _d = pd.to_datetime(ga4[_date_col], errors="coerce")
            _min_d, _max_d = _d.min(), _d.max()
            lines.append(f"  📅 Date column '{_date_col}': Min (oldest) = {_min_d} | Max (newest) = {_max_d}")
        lines.append("")
        lines.append("  📋 ALL COLUMNS:")
        _column_block(ga4, lines, n)
        lines.append("  📊 METRIC COLUMNS:")
        if "GA4 Revenue" in ga4.columns:
            s = pd.to_numeric(ga4["GA4 Revenue"], errors="coerce")
            nn, nz = int(s.notna().sum()), int((s.fillna(0) != 0).sum())
            lines.append(f"     ✅ Revenue: 'GA4 Revenue'")
            lines.append(f"        • Total revenue: ${s.sum():,.2f}")
            lines.append(f"        • Non-null: {nn:,} ({100.0 * nn / n:.2f}%) | Non-zero: {nz:,} ({100.0 * nz / n:.2f}%)")
        if "GA4 Purchases" in ga4.columns:
            s = pd.to_numeric(ga4["GA4 Purchases"], errors="coerce")
            nn, nz = int(s.notna().sum()), int((s.fillna(0) != 0).sum())
            lines.append(f"     ✅ Purchases: 'GA4 Purchases'")
            lines.append(f"        • Total: {s.sum():,.2f}")
            lines.append(f"        • Non-null: {nn:,} ({100.0 * nn / n:.2f}%) | Non-zero: {nz:,} ({100.0 * nz / n:.2f}%)")
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF PRE-JOIN EDA REPORT")
    lines.append("=" * 80)

    out.write_text("\n".join(lines), encoding="utf-8")
    return out

# ============== Post-Join EDA (with join stats and coverage) ==============

def write_post_join_eda(
    client: str,
    joined_df: pd.DataFrame,
    join_stats: Dict[str, int],
    start: date,
    end: date,
) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = OUTPUT_DIR / f"{client.replace(' ', '_')}_Post_Join_EDA_{ts}.txt"

    def _pct_val(n: float, d: float) -> float:
        return (100.0 * float(n) / float(d)) if d else 0.0

    lines: List[str] = []
    lines.append("=" * 80)
    lines.append(f"POST-JOIN EDA REPORT - {client}")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Range: {start} to {end}")
    lines.append("=" * 80)
    lines.append("")

    # JOIN SUMMARY (matched rows)
    lines.append("JOIN SUMMARY (Two-step: ID first, product name fallback)")
    lines.append("-" * 80)
    lines.append(f"  Matched on ID (offerId = Product Item ID): {join_stats.get('matched_on_id', 0):,}")
    lines.append(f"  Fallback on product name (ID present, no GMC match): {join_stats.get('fallback_on_name', 0):,}")
    lines.append(f"  Merged on product name only (no Product Item ID in Ads): {join_stats.get('merged_name_only', 0):,}")
    lines.append(f"  Total joined rows: {join_stats.get('total_joined', 0):,}")
    if join_stats.get("total_joined", 0) > 0:
        mid = join_stats.get("matched_on_id", 0)
        lines.append(f"  ID match rate: {_pct_val(mid, join_stats['total_joined']):.2f}%")
    lines.append("")

    if joined_df.empty:
        lines.append("(Joined DataFrame is empty)")
        out.write_text("\n".join(lines), encoding="utf-8")
        return out

    df = joined_df
    n = len(df)

    # Dataset shape
    lines.append("DATASET SHAPE")
    lines.append("-" * 80)
    lines.append(f"Rows: {n:,}")
    lines.append(f"Columns: {len(df.columns):,}")
    lines.append("")

    # Date coverage
    date_col = next((c for c in ["Date", "date"] if c in df.columns), None)
    if date_col:
        _d = pd.to_datetime(df[date_col], errors="coerce")
        d_min, d_max = _d.min(), _d.max()
        lines.append("DATE COVERAGE")
        lines.append("-" * 80)
        lines.append(f"Requested range: {start} to {end} ({(end - start).days:,} days)")
        lines.append(f"Date column '{date_col}': Min (oldest) = {d_min} | Max (newest) = {d_max} ({_d.nunique(dropna=True):,} unique days)")
        if pd.notna(d_min) and pd.notna(d_max):
            actual_span = (d_max - d_min).days if hasattr(d_max - d_min, "days") else 0
            requested_span = (end - start).days
            if actual_span < requested_span * 0.9:
                lines.append("")
                lines.append("  ℹ️  Note: Actual data spans less than requested range; account may have limited history.")
        lines.append("")

    # Entity coverage
    lines.append("ENTITY COVERAGE")
    lines.append("-" * 80)
    brand_col = next((c for c in ["brand", "Brand"] if c in df.columns), None)
    product_col = next((c for c in ["Normalized_Product_Name", "Product Name", "Product Title"] if c in df.columns), None)
    if brand_col:
        b = df[brand_col].astype(str).replace(["None", "nan", ""], pd.NA)
        non_empty = b.notna().sum()
        lines.append(f"Brand column: {brand_col}")
        lines.append(f"Non-empty brands: {non_empty:,} ({_pct_val(non_empty, n):.2f}%)")
        lines.append(f"Unique brands: {b.dropna().nunique():,}")
    if product_col:
        p = df[product_col].astype(str).replace(["None", "nan", ""], pd.NA)
        non_empty = p.notna().sum()
        lines.append(f"Product column: {product_col}")
        lines.append(f"Non-empty products: {non_empty:,} ({_pct_val(non_empty, n):.2f}%)")
        lines.append(f"Unique products: {p.dropna().nunique():,}")
    lines.append("")

    # Metric health blocks (with coverage)
    def metric_block(col_name: Optional[str], label: str) -> None:
        lines.append(label)
        lines.append("-" * 80)
        if not col_name or col_name not in df.columns:
            lines.append("(missing)")
            lines.append("")
            return
        s = pd.to_numeric(df[col_name], errors="coerce")
        non_null = s.notna().sum()
        zero = (s.fillna(0) == 0).sum()
        non_zero = n - zero
        lines.append(f"Column: {col_name}")
        lines.append(f"Non-null: {non_null:,} ({_pct_val(non_null, n):.2f}%)")
        lines.append(f"Non-zero: {non_zero:,} ({_pct_val(non_zero, n):.2f}%)")
        lines.append(f"Zero: {zero:,} ({_pct_val(zero, n):.2f}%)")
        lines.append(f"Sum: {s.sum(skipna=True):,.4f}")
        lines.append(f"Mean: {s.mean(skipna=True):,.4f}")
        lines.append(f"Median: {s.median(skipna=True):,.4f}")
        lines.append(f"Min/Max: {s.min(skipna=True):,.4f} / {s.max(skipna=True):,.4f}")
        lines.append("")

    cost_col = next((c for c in ["Cost (USD)", "Cost"] if c in df.columns), None)
    conv_col = next((c for c in ["Conversions"] if c in df.columns), None)
    conv_val_col = next((c for c in ["Conversion Value (USD)", "Conversion Value"] if c in df.columns), None)
    rev_col = next((c for c in ["Revenue (USD)", "Revenue"] if c in df.columns), None)

    metric_block(cost_col, "COST HEALTH")
    metric_block(conv_col, "CONVERSIONS HEALTH")
    metric_block(conv_val_col, "CONVERSION VALUE HEALTH")
    metric_block(rev_col, "REVENUE HEALTH")

    # Revenue source distribution
    if "Revenue Source" in df.columns:
        lines.append("REVENUE SOURCE DISTRIBUTION")
        lines.append("-" * 80)
        vc = df["Revenue Source"].fillna("(missing)").astype(str).value_counts()
        for k, v in vc.head(20).items():
            lines.append(f"{k}: {v:,} ({_pct_val(v, n):.2f}%)")
        lines.append("")

    # Column inventory with coverage
    lines.append("COLUMN INVENTORY (first 80)")
    lines.append("-" * 80)
    for c in list(df.columns)[:80]:
        nn = df[c].notna().sum()
        if pd.api.types.is_numeric_dtype(df[c]):
            s = pd.to_numeric(df[c], errors="coerce")
            nz = int((s.fillna(0) != 0).sum())
            lines.append(f"{c}: Non-null {nn:,} ({_pct_val(nn, n):.2f}%) | Non-zero {nz:,} ({_pct_val(nz, n):.2f}%)")
        else:
            blank = (df[c].isna() | df[c].astype(str).str.strip().isin(["", "nan", "None"])).sum()
            non_blank = n - int(blank)
            lines.append(f"{c}: Non-null {nn:,} ({_pct_val(nn, n):.2f}%) | Non-blank {non_blank:,} ({_pct_val(non_blank, n):.2f}%)")
    if len(df.columns) > 80:
        lines.append(f"... +{len(df.columns) - 80} more columns")
    lines.append("")

    lines.append("=" * 80)
    lines.append("END OF POST-JOIN EDA REPORT")
    lines.append("=" * 80)

    out.write_text("\n".join(lines), encoding="utf-8")
    return out

# ============== Main Execution ==============

def main():
    end = date.today()
    start = end - timedelta(days=int(365 * 3.5))  # 3.5 years (APIs return only available data if less)

    print(f"Loading configuration from {CONFIG_YAML}...")
    try:
        full_cfg = yaml.safe_load(CONFIG_YAML.read_text(encoding="utf-8"))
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

        # Pre-Join EDA only (join and post-join reports skipped)
        pre_path = write_pre_join_eda(client, gmc_df, ads_df, ga4_df, start, end)
        print(f"      -> Pre-Join EDA: {pre_path.name}\n")

        time.sleep(1)

if __name__ == "__main__":
    main()
