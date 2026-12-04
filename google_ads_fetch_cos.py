"""
Exact copy of the COS analyzer's Google Ads fetch method.
Used by batch scripts so they use the same code path as COS (cache, retries, LIMITED_FIELDS chunks, fallbacks).
No dependency on COS_OVERSEND_UNDERSPEND_ANALYZER — this file is self-contained.
"""
from pathlib import Path
from datetime import date, timedelta
from typing import Dict, Optional, Tuple, Any
import pickle
import time
import requests
import pandas as pd
import numpy as np

# Same constants as COS
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}
GOOGLE_ADS_MAX_DAYS = 3 * 365
GOOGLE_ADS_CHUNK_DAYS = 180
GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS = 14

CACHE_DIR = Path(__file__).resolve().parent / "cache"


def get_cache_path(data_type: str, client_label: str, identifier: str = "") -> Path:
    safe_label = client_label.replace(" ", "_").replace("/", "_")
    if identifier:
        filename = f"{safe_label}_{data_type}_{identifier}.pkl"
    else:
        filename = f"{safe_label}_{data_type}.pkl"
    return CACHE_DIR / filename


def load_cached_data(cache_path: Path) -> Optional[pd.DataFrame]:
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, "rb") as f:
            return pickle.load(f)
    except Exception as e:
        print(f"    ⚠️  Error loading cache {cache_path.name}: {e}")
        return None


def save_cached_data(data: pd.DataFrame, cache_path: Path) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, "wb") as f:
            pickle.dump(data, f)
    except Exception as e:
        print(f"    ⚠️  Error saving cache {cache_path.name}: {e}")


def fetch_google_ads_shopping_performance_standalone(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    use_cache: bool = True,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[Dict[str, Any]]]:
    """
    Exact copy of COS fetch: cache, probe, SIMPLIFIED query, 14-day chunks for LIMITED_FIELDS,
    retries on 500/503, campaign/customer fallbacks. Returns (DataFrame, error_diagnostics).
    """
    cache_path = get_cache_path("googleads", client_label, f"{customer_id}_{start_date}_{end_date}")
    if use_cache:
        cached_data = load_cached_data(cache_path)
        if cached_data is not None:
            print(f"    ✅ Loaded {len(cached_data):,} Google Ads rows from cache")
            return cached_data, None

    if not use_cache:
        print("    🔄 FRESH FETCH: Fetching Google Ads from API (cache bypassed)")
    print(f"    📡 Fetching Google Ads (Customer ID: {customer_id})...")
    print(f"       Date range: {start_date} to {end_date}")

    customer_id_clean = customer_id.replace("-", "")
    use_full_query = customer_id_clean not in LIMITED_FIELDS_CUSTOMERS
    print(f"    [Ads] use_cache={use_cache} | is_limited_fields={customer_id_clean in LIMITED_FIELDS_CUSTOMERS} | query_type={'FULL' if use_full_query else 'SIMPLIFIED'}")

    error_diagnostics = {
        "customer_id_original": customer_id,
        "customer_id_cleaned": customer_id_clean,
        "use_full_query": use_full_query,
        "is_limited_fields_account": customer_id_clean in LIMITED_FIELDS_CUSTOMERS,
        "query_type": "FULL" if use_full_query else "SIMPLIFIED",
        "fetch_start": str(start_date),
        "fetch_end": str(end_date),
        "limited_fields_list": list(LIMITED_FIELDS_CUSTOMERS),
        "query_switched": False,
        "switch_reason": None,
    }

    fetch_start = start_date
    fetch_end = end_date
    if (fetch_end - fetch_start).days > GOOGLE_ADS_MAX_DAYS:
        fetch_start = fetch_end - timedelta(days=GOOGLE_ADS_MAX_DAYS)
        print(f"    ⚠️  Capping date range to 3 years")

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

    customer_path = customer_id.replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{customer_path}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        headers["login-customer-id"] = str(config.get("login_customer_id", "") or "").replace("-", "")

    def _ads_post_with_retry(json_payload, timeout_sec=180, max_retries=4):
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
    query_switched = False
    use_simplified = not use_full_query
    chunk_days = GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS if customer_id_clean in LIMITED_FIELDS_CUSTOMERS else GOOGLE_ADS_CHUNK_DAYS
    if customer_id_clean in LIMITED_FIELDS_CUSTOMERS:
        print(f"    [Ads] LIMITED_FIELDS: using {chunk_days}-day chunks to reduce 500 risk")

    if customer_id_clean in LIMITED_FIELDS_CUSTOMERS and not use_full_query:
        print("    [Ads] LIMITED_FIELDS: probing FULL for 1 day...")
        probe_end = min(fetch_start + timedelta(days=1), fetch_end)
        q_probe = _build_query(fetch_start, probe_end, simplified=False)
        try:
            resp_probe = _ads_post_with_retry({"query": q_probe}, timeout_sec=60)
            if resp_probe.status_code == 200:
                use_full_query = True
                use_simplified = False
                error_diagnostics["query_type"] = "FULL (probe succeeded)"
                print("    [Ads] Probe: FULL accepted (200) — using FULL.")
            else:
                print(f"    [Ads] Probe: FULL returned {resp_probe.status_code} — using SIMPLIFIED.")
        except Exception as e:
            print(f"    [Ads] Probe failed ({e}) — using SIMPLIFIED.")

    try:
        d = fetch_start
        while d < fetch_end:
            c_end = min(d + timedelta(days=chunk_days), fetch_end)
            q = _build_query(d, c_end, use_simplified)
            payload = {"query": q}
            response = _ads_post_with_retry(payload)

            if response.status_code == 400 and use_full_query and not use_simplified:
                print("    ⚠️  400 Bad Request — switching to SIMPLIFIED for remaining chunks")
                use_simplified = True
                query_switched = True
                error_diagnostics["query_switched"] = True
                error_diagnostics["switch_reason"] = "400 Bad Request"
                error_diagnostics["query_type"] = "SIMPLIFIED (fallback)"
                q = _build_query(d, c_end, True)
                payload = {"query": q}
                response = _ads_post_with_retry(payload)

            response.raise_for_status()
            data = response.json()

            for batch in (data if isinstance(data, list) else [data]):
                results = batch.get("results", []) if isinstance(batch, dict) else []
                for x in results:
                    row = {}
                    camp = x.get("campaign", {})
                    row["Campaign Name"] = camp.get("name", "")
                    row["Campaign Status"] = camp.get("status", "")
                    row["Campaign Type"] = camp.get("advertising_channel_type", "")
                    row["Bidding Strategy"] = camp.get("bidding_strategy_type", "")

                    seg = x.get("segments", {})
                    row["Date"] = seg.get("date", "")
                    row["Device"] = seg.get("device", "")
                    if use_full_query and not query_switched:
                        row["Network Type"] = seg.get("network_type", "")

                    row["Product Item ID"] = seg.get("product_item_id", "")
                    row["Product Title"] = seg.get("product_title", "")

                    m = x.get("metrics", {})
                    row["Clicks"] = m.get("clicks", 0) or 0
                    row["Impressions"] = m.get("impressions", 0) or 0
                    cost_micros = m.get("cost_micros", 0) or 0
                    row["Cost (USD)"] = cost_micros / 1_000_000 if cost_micros else 0
                    row["Conversions"] = m.get("conversions", 0) or 0
                    cv = m.get("conversions_value", 0) or 0
                    row["Conversion Value (USD)"] = float(cv) if cv else 0
                    row["CTR (%)"] = (m.get("ctr", 0) or 0) * 100
                    acpc = m.get("average_cpc", {})
                    micros = acpc.get("micros", 0) if isinstance(acpc, dict) else 0
                    row["Avg CPC (USD)"] = micros / 1_000_000 if micros else 0

                    if use_full_query and not query_switched:
                        row["Search Impression Share"] = m.get("search_impression_share")
                        row["Search Rank Lost Impression Share"] = m.get("search_rank_lost_impression_share")
                        row["Search Budget Lost Impression Share"] = m.get("search_budget_lost_impression_share")

                    rows.append(row)

            d = c_end

        df = pd.DataFrame(rows)
        print(f"    [Ads] shopping_performance_view: retrieved {len(rows):,} rows.")

        if df.empty and (customer_id_clean in LIMITED_FIELDS_CUSTOMERS or use_simplified or query_switched):
            print("    [Ads] Shopping returned 0 rows; building from campaign/customer fallbacks.")
            try:
                camp_rows = []
                print("    [Ads] Trying campaign (SHOPPING/PMax)...")
                d = fetch_start
                while d < fetch_end:
                    c_end = min(d + timedelta(days=chunk_days), fetch_end)
                    q_camp = f"""
                        SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                        FROM campaign
                        WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                          AND campaign.advertising_channel_type IN ('SHOPPING', 'PERFORMANCE_MAX')
                        ORDER BY segments.date
                    """
                    resp = _ads_post_with_retry({"query": q_camp})
                    resp.raise_for_status()
                    data = resp.json()
                    for batch in (data if isinstance(data, list) else [data]):
                        for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                            seg = x.get("segments", {})
                            m = x.get("metrics", {})
                            cost_m = m.get("cost_micros") or 0
                            cv = m.get("conversions_value") or 0
                            camp_rows.append({
                                "Date": seg.get("date"),
                                "Cost (USD)": cost_m / 1_000_000 if cost_m else 0,
                                "Conversion Value (USD)": float(cv) if cv else 0,
                            })
                    d = c_end
                if camp_rows:
                    camp_df = pd.DataFrame(camp_rows)
                    camp_df["Date"] = pd.to_datetime(camp_df["Date"], errors="coerce")
                    by_date = camp_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                    tot_c = by_date["Cost (USD)"].sum()
                    print(f"    [Ads] campaign (SHOPPING/PMax) → rows={len(camp_rows):,}, tot_c=${tot_c:,.2f}")
                    if tot_c > 0:
                        built_rows = [
                            {"Campaign Name": "", "Campaign Status": "", "Campaign Type": "SHOPPING", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (campaign-level)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0}
                            for _, r in by_date.iterrows()
                        ]
                        df = pd.DataFrame(built_rows)
                        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                        df["Product Name"] = df["Product Title"]
                        print("    ✅ Built Ads df from campaign (SHOPPING/PMax) fallback.")
                        error_diagnostics["built_from_campaign_fallback"] = True
                if df.empty:
                    print("    [Ads] Trying campaign (all types)...")
                    camp_rows_u = []
                    d = fetch_start
                    while d < fetch_end:
                        c_end = min(d + timedelta(days=chunk_days), fetch_end)
                        q_camp_u = f"""
                            SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                            FROM campaign
                            WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                            ORDER BY segments.date
                        """
                        resp = _ads_post_with_retry({"query": q_camp_u})
                        resp.raise_for_status()
                        data = resp.json()
                        for batch in (data if isinstance(data, list) else [data]):
                            for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                seg = x.get("segments", {})
                                m = x.get("metrics", {})
                                cost_m = m.get("cost_micros") or 0
                                cv = m.get("conversions_value") or 0
                                camp_rows_u.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
                        d = c_end
                    if camp_rows_u:
                        camp_df_u = pd.DataFrame(camp_rows_u)
                        camp_df_u["Date"] = pd.to_datetime(camp_df_u["Date"], errors="coerce")
                        by_date_u = camp_df_u.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                        tot_c_u = by_date_u["Cost (USD)"].sum()
                        print(f"    [Ads] campaign (all types) → rows={len(camp_rows_u):,}, tot_c=${tot_c_u:,.2f}")
                        if tot_c_u > 0:
                            built_rows = [{"Campaign Name": "", "Campaign Status": "", "Campaign Type": "", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (campaign-level, all types)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0} for _, r in by_date_u.iterrows()]
                            df = pd.DataFrame(built_rows)
                            df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                            df["Product Name"] = df["Product Title"]
                            print("    ✅ Built Ads df from campaign (all types) fallback.")
                            error_diagnostics["built_from_campaign_fallback"] = True
                if df.empty:
                    print("    [Ads] Trying customer-level...")
                    cust_rows = []
                    d = fetch_start
                    while d < fetch_end:
                        c_end = min(d + timedelta(days=chunk_days), fetch_end)
                        q_cust = f"""
                            SELECT segments.date, metrics.cost_micros, metrics.conversions_value
                            FROM customer
                            WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                        """
                        resp = _ads_post_with_retry({"query": q_cust})
                        resp.raise_for_status()
                        data = resp.json()
                        for batch in (data if isinstance(data, list) else [data]):
                            for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                seg = x.get("segments", {})
                                m = x.get("metrics", {})
                                cost_m = m.get("cost_micros") or 0
                                cv = m.get("conversions_value") or 0
                                cust_rows.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
                        d = c_end
                    if cust_rows:
                        cust_df = pd.DataFrame(cust_rows)
                        cust_df["Date"] = pd.to_datetime(cust_df["Date"], errors="coerce")
                        by_date_c = cust_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                        tot_c = by_date_c["Cost (USD)"].sum()
                        print(f"    [Ads] customer → rows={len(cust_rows):,}, tot_c=${tot_c:,.2f}")
                        if tot_c > 0:
                            built_rows = [
                                {"Campaign Name": "", "Campaign Status": "", "Campaign Type": "", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (customer-level)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0}
                                for _, r in by_date_c.iterrows()
                            ]
                            df = pd.DataFrame(built_rows)
                            df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                            df["Product Name"] = df["Product Title"]
                            print("    ✅ Built Ads df from customer-level fallback.")
                            error_diagnostics["built_from_customer_fallback"] = True
            except Exception as e:
                print(f"    ⚠️  Campaign/customer fallback failed: {e}")

        if not df.empty:
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
            if "Product Title" in df.columns:
                df["Product Name"] = df["Product Title"]

        if not df.empty and "Cost (USD)" in df.columns:
            _dc = float(pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0).sum())
            _dv = float(pd.to_numeric(df.get("Conversion Value (USD)", pd.Series(dtype=float)), errors="coerce").fillna(0).sum())
            print(f"    [Ads] Done: rows={len(df):,}, Cost total=${_dc:,.2f}, Conv total=${_dv:,.2f}")
        else:
            print(f"    [Ads] Done: rows={len(df) if not df.empty else 0} (no Cost/Conv or empty).")

        error_diagnostics["success"] = True
        error_diagnostics["rows_retrieved"] = len(df)

        if use_cache and not df.empty:
            save_cached_data(df, cache_path)
            print(f"    💾 Cached Google Ads data to {cache_path.name}")

        return df, error_diagnostics

    except requests.exceptions.HTTPError as e:
        error_msg = str(e)
        status_code = e.response.status_code if e.response else None
        print(f"    ❌ HTTP Error {status_code}: {error_msg}")
        error_diagnostics["success"] = False
        error_diagnostics["error"] = error_msg
        error_diagnostics["status_code"] = status_code
        return pd.DataFrame(), error_diagnostics

    except Exception as e:
        print(f"    ❌ Error fetching Google Ads: {e}")
        error_diagnostics["success"] = False
        error_diagnostics["error"] = str(e)
        return pd.DataFrame(), error_diagnostics
