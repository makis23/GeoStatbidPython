#!/usr/bin/env python3
"""
Demand Gen Incrementality (Geo State A/B) - Net Sales lift via GA4

Purpose
-------
Create a statistically grounded incrementality test for a geo-targeted Demand Gen
experiment by splitting US states into Control vs Test groups.

We use GA4 "itemRevenue" as a proxy for Net Sales (Revenue) and "itemsPurchased"
as a volume proxy (Transactions).

Test design
------------
1) Choose a baseline period (pre-campaign) and a test period (during campaign).
2) Split states into Control/Test via RMSE optimization to match baseline
   Revenue + Purchases distribution.
3) Compare Revenue lift between groups in the test period, using:
   - Welch t-test on weekly totals (if scipy is available)
   - Difference-in-differences regression:
       Revenue ~ treated*post + state FE + week FE (if statsmodels is available)
   - Always report DiD point estimate (even if regression libs are missing)

Note on Ads-attribution vs incrementality
-------------------------------------------
This script focuses on *GA4 net sales lift* rather than Ads-attributed conversions,
which is usually closer to "true incrementality" when Demand Gen conversion attribution
is expected to behave differently.

If you later want to incorporate "Google directly attributed performance" as a
control variable, we can extend the script with an Ads-at-week CSV export.

Data access requirements
-------------------------
This script reuses GA4 fetch logic from `abtesting.py`:
  - It reads GA4 refresh_token + client credentials from `google-ads.yaml`
  - It calls GA4 Data API with property = --ga4-id

Run
---
Example (using your shared identifiers; adjust dates as desired):
  python demand_gen_incrementality_state_test.py ^
    --ga4-id 374590345 ^
    --campaign-start 2026-02-01 ^
    --test-weeks 6 ^
    --baseline-weeks 6 ^
    --min-state-days 14

Or provide explicit windows:
  python demand_gen_incrementality_state_test.py --ga4-id 374590345 ^
    --baseline-start 2025-12-01 --baseline-end 2025-12-31 ^
    --test-start 2026-02-01 --test-end 2026-02-28

Optional:
  --ga4-region-csv "path/to/export.csv"   (skip API fetch; use saved GA4 region export)

CSV formats
------------
When using --ga4-region-csv, the file must have columns:
  Date, State, Revenue, Transactions
Where:
  - Date is parseable as datetime
  - State is full state name (e.g. "Washington")
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import pandas as pd
import requests


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "results" / "DemandGen_Incrementality"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Spyder-friendly config (so the script can run via the Play button with no args)
LOCAL_CONFIG_PATH = BASE_DIR / "demand_gen_incrementality_config.json"

# Project defaults (BlueMoth Hearing). Used only when neither CLI nor local config provides values.
DEFAULT_GA4_ID = "374590345"
DEFAULT_CAMPAIGN_START = "2026-01-31"
DEFAULT_ADS_CUSTOMER_ID = "9284441784"

# US states (incl. DC) copied to keep this script self-contained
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


def _parse_date(d: str) -> date:
    return date.fromisoformat(d)


def _week_start(dts: pd.Series) -> pd.Series:
    # Use Monday as week boundary to avoid locale ambiguity.
    return pd.to_datetime(dts, errors="coerce").dt.to_period("W-MON").dt.start_time


def _ads_safe_customer_id(cid: str) -> str:
    return str(cid or "").replace("-", "").strip()


def _ads_date_str(d: date) -> str:
    return d.strftime("%Y-%m-%d")


def _ads_search(
    customer_id: str,
    oauth_cfg: dict,
    access_token: str,
    query: str,
    page_token: Optional[str] = None,
) -> Tuple[Optional[dict], Optional[str], Optional[str]]:
    """
    Minimal Google Ads v23 search wrapper (googleAds:search).
    Returns: (json, nextPageToken, error)
    """
    cid = _ads_safe_customer_id(customer_id)
    url = f"https://googleads.googleapis.com/v23/customers/{cid}/googleAds:search"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": str(oauth_cfg.get("developer_token") or ""),
        "Content-Type": "application/json",
    }
    login = str(oauth_cfg.get("login_customer_id") or "").replace("-", "").strip()
    if login:
        headers["login-customer-id"] = login
    payload: dict = {"query": query}
    if page_token:
        payload["pageToken"] = page_token

    for attempt in range(6):
        try:
            r = requests.post(url, json=payload, headers=headers, timeout=120)
        except Exception as e:
            if attempt < 5:
                continue
            return None, None, str(e)
        if r.status_code in (500, 503) and attempt < 5:
            continue
        if r.status_code != 200:
            return None, None, f"HTTP {r.status_code}: {r.text[:800]}"
        data = r.json()
        return data, data.get("nextPageToken"), None
    return None, None, "Max retries"


def fetch_ga4_city(
    ga4_id: str,
    ga4_client,
    start_date: date,
    end_date: date,
    region_filter: Optional[str] = None,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch GA4 city-level revenue/transactions.
    Optionally filter to one region/state (e.g. "California").
    """
    try:
        # Reuse GA4 request classes from abtesting module (already available in this repo).
        import abtesting as ab
        RunReportRequest = ab.RunReportRequest
        Dimension = ab.Dimension
        Metric = ab.Metric
        DateRange = ab.DateRange
    except Exception as e:
        return pd.DataFrame(), f"GA4 request classes unavailable: {e}"

    dims = [Dimension(name="date"), Dimension(name="region"), Dimension(name="city")]
    metrics = [Metric(name="itemRevenue"), Metric(name="itemsPurchased")]

    dim_filter = None
    if region_filter:
        try:
            from google.analytics.data_v1beta.types import FilterExpression, Filter
            dim_filter = FilterExpression(
                filter=Filter(
                    field_name="region",
                    string_filter=Filter.StringFilter(value=str(region_filter), match_type=Filter.StringFilter.MatchType.EXACT),
                )
            )
        except Exception:
            dim_filter = None

    kwargs = dict(
        property=f"properties/{ga4_id}",
        dimensions=dims,
        metrics=metrics,
        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    if dim_filter is not None:
        kwargs["dimension_filter"] = dim_filter

    try:
        req = RunReportRequest(**kwargs)
        resp = ga4_client.run_report(req)
    except Exception as e:
        return pd.DataFrame(), str(e)

    rows: list[dict] = []
    for row in resp.rows:
        rows.append(
            {
                "Date": row.dimension_values[0].value,
                "Region": row.dimension_values[1].value or "(not set)",
                "City": row.dimension_values[2].value or "(not set)",
                "Revenue": float(row.metric_values[0].value or 0),
                "Transactions": float(row.metric_values[1].value or 0),
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df, None
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Region"] = df["Region"].astype(str).str.strip().replace({"": "(not set)"})
    df["City"] = df["City"].astype(str).str.strip().replace({"": "(not set)"})
    df["Revenue"] = pd.to_numeric(df["Revenue"], errors="coerce").fillna(0).astype(float)
    df["Transactions"] = pd.to_numeric(df["Transactions"], errors="coerce").fillna(0).astype(float)
    return df, None


def write_city_eda(city_df: pd.DataFrame, out_path: Path, region_filter: Optional[str]) -> None:
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("GA4 CITY EDA (Revenue/Transactions)")
    lines.append("=" * 80)
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Region filter: {region_filter if region_filter else '(none)'}")
    lines.append("")
    if city_df is None or city_df.empty:
        lines.append("No city data returned.")
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return

    lines.append(f"Rows: {len(city_df):,}")
    lines.append(f"Date range: {city_df['Date'].min()} .. {city_df['Date'].max()}")
    lines.append(f"Unique days: {city_df['Date'].dt.normalize().nunique():,}")
    lines.append(f"Unique regions: {city_df['Region'].nunique():,}")
    lines.append(f"Unique cities: {city_df['City'].nunique():,}")
    lines.append(f"Revenue total: ${city_df['Revenue'].sum():,.2f}")
    lines.append(f"Transactions total: {city_df['Transactions'].sum():,.0f}")
    lines.append("")

    by_city = (
        city_df.groupby(["Region", "City"], as_index=False)
        .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"), Days=("Date", lambda s: pd.to_datetime(s).dt.normalize().nunique()))
        .sort_values("Revenue", ascending=False)
    )
    total_rev = float(by_city["Revenue"].sum()) if not by_city.empty else 0.0
    if total_rev > 0:
        by_city["Revenue_Share"] = by_city["Revenue"] / total_rev
    else:
        by_city["Revenue_Share"] = 0.0

    lines.append("Top 25 cities by revenue:")
    lines.append(by_city.head(25).to_string(index=False))
    lines.append("")
    lines.append("Coverage summary (city days present):")
    lines.append(by_city["Days"].describe().to_string())
    out_path.write_text("\n".join(lines), encoding="utf-8")


def fetch_ads_daily_metrics(
    customer_id: str,
    oauth_cfg: dict,
    access_token: str,
    start_date: date,
    end_date: date,
    campaign_id: Optional[str] = None,
    campaign_name_contains: Optional[str] = None,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch Ads daily metrics (Cost, Impr, Clicks, Conversions, Conv Value) for:
      - whole account (if no campaign filter)
      - a single campaign id
      - campaigns whose name contains a substring

    Notes:
    - "platform comparable" metrics are not guaranteed available via API across setups,
      so we stick to stable metrics and compute CV/Cost ourselves.
    """
    where = [f"segments.date BETWEEN '{_ads_date_str(start_date)}' AND '{_ads_date_str(end_date)}'"]
    if campaign_id:
        cid = str(campaign_id).strip()
        if cid.isdigit():
            where.append(f"campaign.id = {cid}")
    if campaign_name_contains:
        s = str(campaign_name_contains).replace("'", "\\'")
        where.append(f"campaign.name LIKE '%{s}%'")

    q = f"""
    SELECT
      segments.date,
      campaign.id,
      campaign.name,
      campaign.advertising_channel_type,
      metrics.impressions,
      metrics.clicks,
      metrics.conversions,
      metrics.conversions_value,
      metrics.cost_micros
    FROM campaign
    WHERE {' AND '.join(where)}
    ORDER BY segments.date, campaign.id
    """

    rows: list[dict] = []
    page_token: Optional[str] = None
    while True:
        data, next_token, err = _ads_search(customer_id, oauth_cfg, access_token, q, page_token=page_token)
        if err:
            return pd.DataFrame(), err
        results = (data or {}).get("results", [])
        for r in results:
            seg = r.get("segments", {}) or {}
            camp = r.get("campaign", {}) or {}
            met = r.get("metrics", {}) or {}
            cost_micros = float(met.get("costMicros") or met.get("cost_micros") or 0)
            rows.append(
                {
                    "Date": seg.get("date"),
                    "Campaign ID": str(camp.get("id") or ""),
                    "Campaign Name": str(camp.get("name") or ""),
                    "Channel Type": str(camp.get("advertisingChannelType") or camp.get("advertising_channel_type") or ""),
                    "Impressions": float(met.get("impressions") or 0),
                    "Clicks": float(met.get("clicks") or 0),
                    "Conversions": float(met.get("conversions") or 0),
                    "Conversion Value (USD)": float(met.get("conversionsValue") or met.get("conversions_value") or 0),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                }
            )
        page_token = next_token
        if not page_token:
            break

    df = pd.DataFrame(rows)
    if df.empty:
        return df, None
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    for c in ["Impressions", "Clicks", "Conversions", "Conversion Value (USD)", "Cost (USD)"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(float)
    df["Conv Value / Cost"] = df["Conversion Value (USD)"] / df["Cost (USD)"].replace(0, np.nan)
    df["Conv Value / Cost"] = df["Conv Value / Cost"].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df, None


def merge_ga4_state_with_ads_daily(ga4_state_df: pd.DataFrame, ads_daily_df: pd.DataFrame) -> pd.DataFrame:
    """
    Merge GA4 (Date, State, Revenue, Transactions) with Ads daily totals by Date.
    Since Ads is not state-split, we attach the same Ads totals to every state row for that date.
    """
    if ga4_state_df is None or ga4_state_df.empty:
        return pd.DataFrame()
    out = ga4_state_df.copy()
    out["Date"] = pd.to_datetime(out["Date"], errors="coerce").dt.normalize()
    if ads_daily_df is None or ads_daily_df.empty:
        return out
    ad = ads_daily_df.copy()
    ad["Date"] = pd.to_datetime(ad["Date"], errors="coerce").dt.normalize()
    # account-level totals by day
    by_day = (
        ad.groupby("Date", as_index=False)
        .agg(
            Ads_Impressions=("Impressions", "sum"),
            Ads_Clicks=("Clicks", "sum"),
            Ads_Cost_USD=("Cost (USD)", "sum"),
            Ads_Conversions=("Conversions", "sum"),
            Ads_ConvValue_USD=("Conversion Value (USD)", "sum"),
        )
    )
    by_day["Ads_ConvValue_per_Cost"] = by_day["Ads_ConvValue_USD"] / by_day["Ads_Cost_USD"].replace(0, np.nan)
    by_day["Ads_ConvValue_per_Cost"] = by_day["Ads_ConvValue_per_Cost"].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return out.merge(by_day, on="Date", how="left").fillna(0)


def _write_eda(
    out_path: Path,
    raw_df: pd.DataFrame,
    filtered_df: pd.DataFrame,
    baseline_start: date,
    baseline_end: date,
    test_start: date,
    test_end: date,
    use_weekly: bool,
    min_state_days: int,
) -> None:
    """
    Lightweight EDA so you can sanity-check GA4 region data quality:
    - how many rows, states, days
    - baseline state coverage distribution (days present per state)
    - whether revenue is concentrated in a handful of states
    - weekly/daily totals trend to detect sparse/noisy data
    """
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("DEMAND GEN INCREMENTALITY — EDA (GA4 region/state data)")
    lines.append("=" * 80)
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Baseline: {baseline_start} .. {baseline_end}")
    lines.append(f"Test:     {test_start} .. {test_end}")
    lines.append(f"Aggregation for stats: {'weekly' if use_weekly else 'daily'}")
    lines.append(f"Baseline min_state_days filter: {min_state_days}")
    lines.append("")

    def _df_block(name: str, df: pd.DataFrame) -> None:
        lines.append("-" * 80)
        lines.append(name)
        lines.append("-" * 80)
        if df is None:
            lines.append("None")
            lines.append("")
            return
        lines.append(f"Rows: {len(df):,} | Cols: {len(df.columns)}")
        lines.append(f"Columns: {list(df.columns)}")
        if "Date" in df.columns:
            d = pd.to_datetime(df["Date"], errors="coerce")
            lines.append(f"Date non-null: {d.notna().sum():,}")
            if d.notna().any():
                lines.append(f"Date min/max: {d.min()} .. {d.max()}")
                lines.append(f"Unique days: {d.dt.normalize().nunique():,}")
        if "State" in df.columns:
            s = df["State"].astype(str).str.strip()
            lines.append(f"Unique states: {s.replace('', pd.NA).dropna().nunique():,}")
        for col in ("Revenue", "Transactions"):
            if col in df.columns:
                ser = pd.to_numeric(df[col], errors="coerce").fillna(0)
                lines.append(f"{col}: sum={ser.sum():,.2f} | mean={ser.mean():,.4f} | median={ser.median():,.4f} | p95={ser.quantile(0.95):,.4f}")
        lines.append("")

    _df_block("RAW INPUT (as loaded/fetched)", raw_df)
    _df_block("FILTERED (US states + allowlist + date window + baseline coverage)", filtered_df)

    if filtered_df is not None and not filtered_df.empty:
        df = filtered_df.copy()
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df = df.dropna(subset=["Date"])
        df["_day"] = df["Date"].dt.normalize()

        # Coverage per state in baseline
        base = df[(df["_day"].dt.date >= baseline_start) & (df["_day"].dt.date <= baseline_end)].copy()
        if not base.empty:
            cov = base.groupby("State")["_day"].nunique().reset_index().rename(columns={"_day": "Baseline_Days"})
            lines.append("=" * 80)
            lines.append("BASELINE COVERAGE (days present per state)")
            lines.append("=" * 80)
            lines.append(cov["Baseline_Days"].describe().to_string())
            lines.append("")
            lines.append("States with lowest baseline coverage (bottom 10):")
            lines.append(cov.sort_values("Baseline_Days", ascending=True).head(10).to_string(index=False))
            lines.append("")

            # Revenue concentration in baseline
            base_state = base.groupby("State").agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum")).reset_index()
            base_state["Revenue"] = pd.to_numeric(base_state["Revenue"], errors="coerce").fillna(0)
            total_rev = float(base_state["Revenue"].sum())
            lines.append("=" * 80)
            lines.append("BASELINE STATE DISTRIBUTION (top 15 by revenue)")
            lines.append("=" * 80)
            top = base_state.sort_values("Revenue", ascending=False).head(15).copy()
            if total_rev > 0:
                top["Revenue_Share"] = top["Revenue"] / total_rev
            else:
                top["Revenue_Share"] = 0.0
            lines.append(top.to_string(index=False))
            lines.append("")

        # Time series totals
        df["_bucket"] = _week_start(df["_day"]) if use_weekly else df["_day"]
        totals = df.groupby("_bucket").agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum")).reset_index()
        lines.append("=" * 80)
        lines.append(f"TIME SERIES TOTALS ({'weekly' if use_weekly else 'daily'}) — whole dataset window")
        lines.append("=" * 80)
        lines.append(totals.head(10).to_string(index=False))
        if len(totals) > 10:
            lines.append("...")
            lines.append(totals.tail(10).to_string(index=False))
        lines.append("")

        # Missing days diagnostic within full window
        full_start = baseline_start
        full_end = test_end
        full_days = pd.date_range(pd.Timestamp(full_start), pd.Timestamp(full_end), freq="D")
        present = set(df["_day"].unique().tolist())
        missing = [d for d in full_days if d.to_datetime64() not in present]
        lines.append("=" * 80)
        lines.append("MISSING DAYS DIAGNOSTIC")
        lines.append("=" * 80)
        lines.append(f"Expected days in window: {len(full_days)} | Present days: {len(present)} | Missing: {len(missing)}")
        if missing:
            lines.append("First 20 missing days:")
            lines.append(", ".join(str(pd.Timestamp(x).date()) for x in missing[:20]))
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def _load_local_config() -> dict:
    """
    Optional JSON config next to the script so Spyder runs without CLI args.
    Example file: demand_gen_incrementality_config.json

    {
      "ga4_id": "374590345",
      "campaign_start": "2026-01-31",
      "baseline_weeks": 6,
      "test_weeks": 6,
      "weekly": true,
      "min_state_days": 14,
      "state_allowlist": "California,Texas,Washington"
    }
    """
    if not LOCAL_CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(LOCAL_CONFIG_PATH.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _rmse_balance_split(
    baseline_df: pd.DataFrame,
    state_col: str,
    revenue_col: str,
    purchase_col: str,
    test_fraction: float = 0.5,
    max_iterations: int = 5000,
) -> Tuple[pd.DataFrame, float]:
    """
    RMSE optimization split for small categorical lists.

    Score = sqrt((rev_share-0.5)^2 + (pur_share-0.5)^2) in baseline.
    """
    df = baseline_df.copy()
    df = df.sort_values(revenue_col, ascending=False).reset_index(drop=True)
    states = df[state_col].tolist()
    n = len(states)
    if n < 4:
        raise ValueError(f"Need at least 4 states for a meaningful split; got {n}.")

    # Target ~50/50 (or slightly imbalanced if odd count)
    target_test_n = int(round(test_fraction * n))
    target_test_n = max(1, min(n - 1, target_test_n))

    rev = pd.to_numeric(df[revenue_col], errors="coerce").fillna(0).values.astype(float)
    pur = pd.to_numeric(df[purchase_col], errors="coerce").fillna(0).values.astype(float)

    n_iterations = min(max_iterations, 2 ** min(n, 12))  # cap for stability
    rng = np.random.default_rng(42)

    best_score = float("inf")
    best_test_mask = None

    # Precompute sums to speed up scoring
    total_rev = float(rev.sum())
    total_pur = float(pur.sum())

    for _ in range(n_iterations):
        perm = rng.permutation(n)
        test_idx = perm[:target_test_n]
        control_idx = perm[target_test_n:]

        t_rev = float(rev[test_idx].sum())
        c_rev = total_rev - t_rev
        t_pur = float(pur[test_idx].sum())
        c_pur = total_pur - t_pur

        tot_rev = c_rev + t_rev
        tot_pur = c_pur + t_pur

        rev_share = (c_rev / tot_rev) if tot_rev else 0.5  # control share
        pur_share = (c_pur / tot_pur) if tot_pur else 0.5

        # Score around control=0.5 (equivalently test=0.5)
        score = math.sqrt((rev_share - 0.5) ** 2 + (pur_share - 0.5) ** 2)
        if score < best_score:
            best_score = score
            best_test_mask = np.zeros(n, dtype=bool)
            best_test_mask[test_idx] = True

    out = df.copy()
    out["Group"] = np.where(best_test_mask, "Test", "Control")
    out = out[[state_col, "Group", revenue_col, purchase_col]].rename(
        columns={revenue_col: "Baseline_Revenue", purchase_col: "Baseline_Transactions"}
    )
    return out, best_score


def _welch_t_test(control_ser: pd.Series, test_ser: pd.Series) -> Optional[float]:
    try:
        from scipy import stats as scipy_stats  # type: ignore
    except Exception:
        return None
    c = pd.to_numeric(control_ser, errors="coerce").dropna().astype(float)
    t = pd.to_numeric(test_ser, errors="coerce").dropna().astype(float)
    if len(c) < 2 or len(t) < 2:
        return None
    # scipy returns t-stat and p-value for two-sided by default; we only need p here.
    _, p = scipy_stats.ttest_ind(t, c, equal_var=False, nan_policy="omit")
    return float(p)


def _did_estimate(panel: pd.DataFrame, treated_col: str, post_col: str, y_col: str) -> float:
    """
    DID point estimate:
      (E[y|treated=1, post=1] - E[y|treated=1, post=0]) -
      (E[y|treated=0, post=1] - E[y|treated=0, post=0])
    """
    treated = panel[panel[treated_col] == 1]
    control = panel[panel[treated_col] == 0]

    def _mean(df: pd.DataFrame, post: int) -> float:
        sub = df[df[post_col] == post]
        if sub.empty:
            return float("nan")
        return float(pd.to_numeric(sub[y_col], errors="coerce").dropna().mean())

    t_post = _mean(treated, 1)
    t_pre = _mean(treated, 0)
    c_post = _mean(control, 1)
    c_pre = _mean(control, 0)

    if any(math.isnan(x) for x in [t_post, t_pre, c_post, c_pre]):
        return float("nan")
    return (t_post - t_pre) - (c_post - c_pre)


def main() -> int:
    parser = argparse.ArgumentParser(description="Demand Gen geo-state incrementality test (GA4 net sales).")
    # NOTE: not required so Spyder can run without args; we validate after parsing.
    parser.add_argument("--ga4-id", required=False, help="GA4 property id (e.g. 374590345).")
    parser.add_argument("--campaign-start", type=str, default=None, help="Campaign start date (YYYY-MM-DD).")
    parser.add_argument("--baseline-weeks", type=int, default=6, help="Baseline window length in weeks.")
    parser.add_argument("--test-weeks", type=int, default=6, help="Test window length in weeks.")
    parser.add_argument("--baseline-start", type=str, default=None, help="Baseline start (YYYY-MM-DD).")
    parser.add_argument("--baseline-end", type=str, default=None, help="Baseline end (YYYY-MM-DD).")
    parser.add_argument("--test-start", type=str, default=None, help="Test start (YYYY-MM-DD).")
    parser.add_argument("--test-end", type=str, default=None, help="Test end (YYYY-MM-DD).")

    parser.add_argument(
        "--min-state-days",
        type=int,
        default=14,
        help="Minimum number of distinct days per state in baseline to keep it in the analysis.",
    )
    parser.add_argument(
        "--state-allowlist",
        type=str,
        default=None,
        help="Optional comma-separated allowlist of state names (e.g. \"California,Texas,Washington\"). "
             "If provided, split/test only those states.",
    )
    parser.add_argument(
        "--weekly",
        action="store_true",
        help="Aggregate to weekly totals for tests (recommended when volume is low).",
    )
    parser.add_argument(
        "--ga4-region-csv",
        type=str,
        default=None,
        help="Optional: load GA4 region export from CSV instead of calling GA4 API.",
    )
    parser.add_argument(
        "--ads-customer-id",
        type=str,
        default=None,
        help="Optional: Google Ads customer id (10 digits). Defaults to BlueMoth Hearing.",
    )
    parser.add_argument(
        "--demandgen-campaign-id",
        type=str,
        default=None,
        help="Optional: specific Demand Gen campaign id to export (Ads).",
    )
    parser.add_argument(
        "--demandgen-campaign-name-contains",
        type=str,
        default="",
        help="Optional: export any campaigns whose name contains this substring (Ads).",
    )
    parser.add_argument(
        "--max-split-iterations",
        type=int,
        default=5000,
        help="Max iterations for RMSE split optimization.",
    )
    parser.add_argument(
        "--ga4-city-breakdown",
        action="store_true",
        help="Also fetch GA4 city-level revenue/transactions for diagnostics.",
    )
    parser.add_argument(
        "--ga4-city-region-filter",
        type=str,
        default="",
        help="Optional region/state filter for city pull. Empty means all regions.",
    )

    # Spyder's %runfile sometimes injects args; accept unknown flags (e.g. --wdir).
    args, _unknown = parser.parse_known_args()

    # Merge local config defaults (only where arg was not explicitly provided)
    cfg = _load_local_config()
    if getattr(args, "ga4_id", None) in (None, "") and cfg.get("ga4_id"):
        args.ga4_id = str(cfg["ga4_id"])
    if getattr(args, "campaign_start", None) in (None, "") and cfg.get("campaign_start"):
        args.campaign_start = str(cfg["campaign_start"])
    if args.baseline_start is None and cfg.get("baseline_start"):
        args.baseline_start = str(cfg["baseline_start"])
    if args.baseline_end is None and cfg.get("baseline_end"):
        args.baseline_end = str(cfg["baseline_end"])
    if args.test_start is None and cfg.get("test_start"):
        args.test_start = str(cfg["test_start"])
    if args.test_end is None and cfg.get("test_end"):
        args.test_end = str(cfg["test_end"])
    if cfg.get("baseline_weeks") is not None and "baseline_weeks" not in sys.argv:
        try:
            args.baseline_weeks = int(cfg["baseline_weeks"])
        except Exception:
            pass
    if cfg.get("test_weeks") is not None and "test_weeks" not in sys.argv:
        try:
            args.test_weeks = int(cfg["test_weeks"])
        except Exception:
            pass
    if cfg.get("min_state_days") is not None and "min_state_days" not in sys.argv:
        try:
            args.min_state_days = int(cfg["min_state_days"])
        except Exception:
            pass
    if getattr(args, "state_allowlist", None) in (None, "") and cfg.get("state_allowlist"):
        args.state_allowlist = str(cfg["state_allowlist"])
    if (not bool(getattr(args, "weekly", False))) and cfg.get("weekly") is True:
        args.weekly = True
    if getattr(args, "ads_customer_id", None) in (None, "") and cfg.get("ads_customer_id"):
        args.ads_customer_id = str(cfg["ads_customer_id"])
    if getattr(args, "demandgen_campaign_id", None) in (None, "") and cfg.get("demandgen_campaign_id"):
        args.demandgen_campaign_id = str(cfg["demandgen_campaign_id"])
    if (getattr(args, "demandgen_campaign_name_contains", "") in (None, "",) and cfg.get("demandgen_campaign_name_contains")):
        args.demandgen_campaign_name_contains = str(cfg["demandgen_campaign_name_contains"])
    if (not bool(getattr(args, "ga4_city_breakdown", False))) and cfg.get("ga4_city_breakdown") is True:
        args.ga4_city_breakdown = True
    if getattr(args, "ga4_city_region_filter", None) in (None,) and cfg.get("ga4_city_region_filter"):
        args.ga4_city_region_filter = str(cfg["ga4_city_region_filter"])

    # Default behavior for Spyder Play-button usage:
    # always pull city-level data unless explicitly disabled in local config.
    if "ga4_city_breakdown" not in cfg:
        args.ga4_city_breakdown = True

    # If still missing GA4 id, fall back to project default (Play button use-case)
    if not getattr(args, "ga4_id", None):
        args.ga4_id = DEFAULT_GA4_ID
    if not getattr(args, "ads_customer_id", None):
        args.ads_customer_id = DEFAULT_ADS_CUSTOMER_ID

    # Resolve date windows
    if args.baseline_start and args.baseline_end and args.test_start and args.test_end:
        baseline_start = _parse_date(args.baseline_start)
        baseline_end = _parse_date(args.baseline_end)
        test_start = _parse_date(args.test_start)
        test_end = _parse_date(args.test_end)
    else:
        if not args.campaign_start:
            args.campaign_start = DEFAULT_CAMPAIGN_START
        campaign_start = _parse_date(str(args.campaign_start))
        test_end = campaign_start + timedelta(days=args.test_weeks * 7 - 1)
        baseline_end = campaign_start - timedelta(days=1)
        baseline_start = baseline_end - timedelta(days=args.baseline_weeks * 7 - 1)
        test_start = campaign_start

    if baseline_start > baseline_end or test_start > test_end:
        raise SystemExit("Invalid date ranges.")
    if baseline_end >= test_start:
        # Overlap can bias DiD; allow overlap only if explicitly requested later.
        raise SystemExit("Baseline and test windows must not overlap (baseline_end < test_start).")

    ga4_id = str(args.ga4_id).strip()
    if not ga4_id.isdigit():
        raise SystemExit(f"Invalid --ga4-id: {ga4_id!r}")
    use_weekly = bool(args.weekly)

    out_tag = f"GA4_{ga4_id}_BL_{baseline_start}_{baseline_end}_TE_{test_start}_{test_end}".replace(":", "-")
    out_dir = OUTPUT_DIR / out_tag
    out_dir.mkdir(parents=True, exist_ok=True)

    # Load GA4 data
    if args.ga4_region_csv:
        raw_ga4_df = pd.read_csv(args.ga4_region_csv, encoding="utf-8")
        ga4_df = raw_ga4_df.copy()
        ga4_df.columns = [str(c).strip() for c in ga4_df.columns]
        missing = {"Date", "State", "Revenue", "Transactions"} - set(ga4_df.columns)
        if missing:
            raise SystemExit(f"--ga4-region-csv missing columns: {sorted(missing)}")
        ga4_df["Date"] = pd.to_datetime(ga4_df["Date"], errors="coerce")
        ga4_df["State"] = ga4_df["State"].astype(str).str.strip()
    else:
        sys.path.insert(0, str(BASE_DIR))
        import abtesting as ab  # local repo module

        ga4_client = ab.ga4_authenticate()
        if ga4_client is None:
            raise SystemExit("GA4 auth failed (check google-ads.yaml ga4 refresh_token and credentials).")

        print(f"Fetching GA4 region (state) data: {baseline_start} .. {test_end} ...")
        raw_ga4_df = ab.fetch_ga4_region(ga4_id, ga4_client, baseline_start, test_end)
        ga4_df = raw_ga4_df.copy()
        if ga4_df is None or ga4_df.empty:
            raise SystemExit("No GA4 region data returned for the requested date range.")

        # Optional city-level diagnostics pull
        if bool(args.ga4_city_breakdown):
            city_region_filter = str(args.ga4_city_region_filter or "").strip() or None
            print(
                "Fetching GA4 city-level data"
                + (f" (region={city_region_filter})" if city_region_filter else "")
                + f": {baseline_start} .. {test_end} ..."
            )
            city_df, city_err = fetch_ga4_city(
                ga4_id=ga4_id,
                ga4_client=ga4_client,
                start_date=baseline_start,
                end_date=test_end,
                region_filter=city_region_filter,
            )
            if city_err:
                print(f"  ⚠️ City pull failed: {city_err}")
            elif city_df is None or city_df.empty:
                print("  ⚠️ City pull returned no rows.")
            else:
                city_df.to_csv(out_dir / "ga4_city_data.csv", index=False, encoding="utf-8")
                write_city_eda(city_df, out_dir / "ga4_city_eda.txt", city_region_filter)

    # Clean/filter states
    ga4_df = ga4_df.copy()
    ga4_df["Date"] = pd.to_datetime(ga4_df["Date"], errors="coerce")
    ga4_df["State"] = ga4_df["State"].astype(str).str.strip()
    ga4_df = ga4_df.dropna(subset=["Date", "State"])

    # Restrict to US states
    ga4_df = ga4_df[ga4_df["State"].isin(US_STATES)]

    # Optional: restrict to only the states you plan to target with Demand Gen
    if args.state_allowlist:
        allowed = {s.strip() for s in str(args.state_allowlist).split(",") if s.strip()}
        allowed = {s for s in allowed if s in US_STATES}
        if allowed:
            ga4_df = ga4_df[ga4_df["State"].isin(allowed)]

    # Filter to requested windows only (keep for split & stats)
    ga4_df = ga4_df[(ga4_df["Date"].dt.date >= baseline_start) & (ga4_df["Date"].dt.date <= test_end)]
    ga4_df["Revenue"] = pd.to_numeric(ga4_df["Revenue"], errors="coerce").fillna(0).astype(float)
    ga4_df["Transactions"] = pd.to_numeric(ga4_df["Transactions"], errors="coerce").fillna(0).astype(float)

    # Ensure enough baseline coverage per state
    baseline_mask = (ga4_df["Date"].dt.date >= baseline_start) & (ga4_df["Date"].dt.date <= baseline_end)
    baseline_df = ga4_df.loc[baseline_mask].copy()
    coverage = baseline_df.groupby("State")["Date"].nunique().reset_index().rename(columns={"Date": "Days"})

    # Always write a "pre-coverage-filter" EDA so sparse-data issues are visible even if we abort.
    _write_eda(
        out_dir / "eda_pre_coverage_filter.txt",
        raw_df=raw_ga4_df,
        filtered_df=ga4_df,
        baseline_start=baseline_start,
        baseline_end=baseline_end,
        test_start=test_start,
        test_end=test_end,
        use_weekly=use_weekly,
        min_state_days=int(args.min_state_days),
    )

    # Auto-adapt min_state_days downward if it would otherwise remove everything.
    # Goal: keep at least 4 states so a split is possible.
    min_days = int(args.min_state_days)
    good_states = coverage[coverage["Days"] >= min_days]["State"].tolist()
    while len(good_states) < 4 and min_days > 1:
        min_days -= 1
        good_states = coverage[coverage["Days"] >= min_days]["State"].tolist()

    ga4_df = ga4_df[ga4_df["State"].isin(good_states)].copy()
    # Recompute baseline mask after filtering to avoid boolean reindex warnings
    baseline_mask = (ga4_df["Date"].dt.date >= baseline_start) & (ga4_df["Date"].dt.date <= baseline_end)
    if ga4_df.empty or len(good_states) < 4:
        # Write a final EDA showing the failure state, then abort.
        _write_eda(
            out_dir / "eda_failed.txt",
            raw_df=raw_ga4_df,
            filtered_df=ga4_df,
            baseline_start=baseline_start,
            baseline_end=baseline_end,
            test_start=test_start,
            test_end=test_end,
            use_weekly=use_weekly,
            min_state_days=min_days,
        )
        raise SystemExit(
            "GA4 state data is too sparse in baseline window to form a split. "
            "Try increasing baseline_weeks, or ensure GA4 has revenue by region, or provide a state allowlist."
        )

    # Write final EDA (after coverage filter and any auto-lowering)
    _write_eda(
        out_dir / "eda.txt",
        raw_df=raw_ga4_df,
        filtered_df=ga4_df,
        baseline_start=baseline_start,
        baseline_end=baseline_end,
        test_start=test_start,
        test_end=test_end,
        use_weekly=use_weekly,
        min_state_days=min_days,
    )

    # ---------------------------------------------------------------------
    # Google Ads exports (supporting diagnostics, not the primary lift metric)
    # ---------------------------------------------------------------------
    ads_customer_id = _ads_safe_customer_id(str(args.ads_customer_id))
    ads_daily = pd.DataFrame()
    ads_daily_err = None
    try:
        # Reuse Ads OAuth from WastedSpendApp so we match the repo's config expectations.
        sys.path.insert(0, str(BASE_DIR))
        from WastedSpendApp import load_oauth_config as _ws_load_oauth, fetch_access_token as _ws_token

        oauth_cfg = _ws_load_oauth()
        access_token = _ws_token(oauth_cfg)
        print(f"Fetching Google Ads daily metrics (account): {baseline_start} .. {test_end} ...")
        ads_daily, ads_daily_err = fetch_ads_daily_metrics(
            customer_id=ads_customer_id,
            oauth_cfg=oauth_cfg,
            access_token=access_token,
            start_date=baseline_start,
            end_date=test_end,
        )
        if ads_daily_err:
            print(f"  ⚠️ Ads daily fetch error: {ads_daily_err}")
        else:
            ads_daily.to_csv(out_dir / "ads_account_daily.csv", index=False, encoding="utf-8")

        # Optional Demand Gen campaign slice (by id or name contains)
        if str(args.demandgen_campaign_id or "").strip() or str(args.demandgen_campaign_name_contains or "").strip():
            print("Fetching Google Ads daily metrics (Demand Gen campaign slice)...")
            dg_df, dg_err = fetch_ads_daily_metrics(
                customer_id=ads_customer_id,
                oauth_cfg=oauth_cfg,
                access_token=access_token,
                start_date=baseline_start,
                end_date=test_end,
                campaign_id=(str(args.demandgen_campaign_id).strip() if args.demandgen_campaign_id else None),
                campaign_name_contains=(str(args.demandgen_campaign_name_contains).strip() if args.demandgen_campaign_name_contains else None),
            )
            if dg_err:
                print(f"  ⚠️ Demand Gen slice error: {dg_err}")
            else:
                dg_df.to_csv(out_dir / "ads_demandgen_campaign_daily.csv", index=False, encoding="utf-8")
    except Exception as e:
        ads_daily_err = str(e)
        print(f"  ⚠️ Skipping Ads export (auth/import): {ads_daily_err}")

    # Merge GA4 state rows with Ads daily totals by Date (diagnostics panel)
    merged_state_ads = merge_ga4_state_with_ads_daily(ga4_df, ads_daily)
    if merged_state_ads is not None and not merged_state_ads.empty:
        merged_state_ads.to_csv(out_dir / "ga4_state_with_ads_daily.csv", index=False, encoding="utf-8")

    # Baseline state aggregates used for split
    base_agg = (
        ga4_df.loc[baseline_mask]
        .groupby("State")
        .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
        .reset_index()
    )

    split_df, best_rmse = _rmse_balance_split(
        base_agg,
        state_col="State",
        revenue_col="Revenue",
        purchase_col="Transactions",
        max_iterations=int(args.max_split_iterations),
    )
    split_df.to_csv(out_dir / "state_split.csv", index=False, encoding="utf-8")

    # Build weekly (or daily) panel for DiD + t-test inputs
    ga4_df["Week"] = _week_start(ga4_df["Date"]) if use_weekly else ga4_df["Date"].dt.normalize()

    ga4_df = ga4_df.merge(split_df[["State", "Group"]], on="State", how="inner")
    ga4_df["treated"] = (ga4_df["Group"] == "Test").astype(int)
    ga4_df["post"] = (
        (ga4_df["Date"].dt.date >= test_start) & (ga4_df["Date"].dt.date <= test_end)
    ).astype(int)

    panel = ga4_df.copy()
    y_col = "Revenue"

    # Aggregate to (Week, StateGroup) if weekly; for t-test we use group totals per week.
    if use_weekly:
        # group total per week
        group_week = (
            panel.groupby(["Week", "Group"])
            .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
            .reset_index()
        )
        # Split into pre/post within test period only for t-test: compare weekly totals in test period
        test_group_week = group_week[group_week["Week"].dt.date >= test_start]
        ctrl = test_group_week[test_group_week["Group"] == "Control"]["Revenue"]
        trt = test_group_week[test_group_week["Group"] == "Test"]["Revenue"]
    else:
        # daily totals
        panel["Day"] = panel["Date"].dt.normalize()
        group_day = (
            panel.groupby(["Day", "Group"])
            .agg(Revenue=("Revenue", "sum"), Transactions=("Transactions", "sum"))
            .reset_index()
        )
        test_group_day = group_day[group_day["Day"].dt.date >= test_start]
        ctrl = test_group_day[test_group_day["Group"] == "Control"]["Revenue"]
        trt = test_group_day[test_group_day["Group"] == "Test"]["Revenue"]

    p_val = _welch_t_test(ctrl, trt)

    # DiD point estimate
    # Use panel aggregated at (Week, State) for regression/estimate.
    state_week = (
        panel.groupby(["Week", "State", "treated", "post"])
        .agg(Revenue=(y_col, "sum"))
        .reset_index()
    )
    did_point = _did_estimate(state_week, "treated", "post", "Revenue")

    # A simpler, dependency-light DiD regression:
    # Revenue ~ treated_post + state FE + week FE (omit main effects to reduce collinearity issues)
    did_model_summary = None
    did_coef = None
    did_p = None
    try:
        import statsmodels.api as sm  # type: ignore

        X_base = state_week[["treated_post"]].copy()
        state_d = pd.get_dummies(state_week["State"], drop_first=True)
        week_d = pd.get_dummies(state_week["Week"], drop_first=True)
        X = pd.concat([X_base, state_d, week_d], axis=1)
        X = X.astype(float)
        X = sm.add_constant(X, has_constant="add")
        y = state_week["Revenue"].astype(float)
        model = sm.OLS(y, X).fit()
        if "treated_post" in model.params:
            did_coef = float(model.params["treated_post"])
            did_p = float(model.pvalues.get("treated_post", np.nan))
        did_model_summary = str(model.summary())
    except Exception:
        did_model_summary = None

    # Compute group totals in baseline and test (for interpretability)
    def _totals(group: str, start: date, end: date) -> Tuple[float, float]:
        sub = panel[(panel["Group"] == group) & (panel["Date"].dt.date >= start) & (panel["Date"].dt.date <= end)]
        rev = float(sub["Revenue"].sum())
        tx = float(sub["Transactions"].sum())
        return rev, tx

    ctrl_bl_rev, ctrl_bl_tx = _totals("Control", baseline_start, baseline_end)
    trt_bl_rev, trt_bl_tx = _totals("Test", baseline_start, baseline_end)
    ctrl_te_rev, ctrl_te_tx = _totals("Control", test_start, test_end)
    trt_te_rev, trt_te_tx = _totals("Test", test_start, test_end)

    # Percent lift of Test vs Control in test period (relative, using baseline-corrected DiD)
    # Provide multiple views:
    lift_raw = (trt_te_rev / ctrl_te_rev - 1) * 100 if ctrl_te_rev else float("nan")
    lift_did_pct = (
        did_point / ctrl_te_rev * 100 if (ctrl_te_rev and not math.isnan(did_point)) else float("nan")
    )

    report = []
    report.append("DEMAND GEN INCREMENTALITY — STATE (A/B) TEST (GA4 net sales)")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")
    report.append(f"GA4 property id: {ga4_id}")
    report.append(f"Baseline: {baseline_start} .. {baseline_end}")
    report.append(f"Test:     {test_start} .. {test_end}")
    report.append(f"Split method: RMSE-balanced state groups (baseline Revenue + Transactions)")
    report.append(f"Best split RMSE score: {best_rmse:.6f}")
    report.append(f"States after coverage filter: {len(split_df)}")
    report.append("")

    report.append("STATE SPLIT (baseline aggregates)")
    report.append("(see state_split.csv for full list)")
    rep_split = split_df.copy()
    rep_split["Baseline_Revenue"] = rep_split["Baseline_Revenue"].map(lambda x: f"${x:,.2f}")
    rep_split["Baseline_Transactions"] = rep_split["Baseline_Transactions"].map(lambda x: f"{x:,.0f}")
    report.append(rep_split.sort_values(["Group", "Baseline_Revenue"], ascending=[True, False]).to_string(index=False))
    report.append("")

    report.append("GROUP TOTALS")
    report.append(f"Control baseline revenue: ${ctrl_bl_rev:,.2f} | transactions: {ctrl_bl_tx:,.0f}")
    report.append(f"Test baseline revenue:    ${trt_bl_rev:,.2f} | transactions: {trt_bl_tx:,.0f}")
    report.append(f"Control test revenue:    ${ctrl_te_rev:,.2f} | transactions: {ctrl_te_tx:,.0f}")
    report.append(f"Test test revenue:       ${trt_te_rev:,.2f} | transactions: {trt_te_tx:,.0f}")
    report.append("")

    report.append("INCREMENTAL LIFT — TEST PERIOD COMPARISON")
    report.append(f"Raw Test/Control revenue lift in test period: {lift_raw:.2f}%")
    if p_val is None:
        report.append("Welch t-test on weekly totals: p-value not available (scipy missing or not enough data).")
    else:
        # Direction Test > Control
        report.append(f"Welch t-test on {'weekly' if use_weekly else 'daily'} totals in test period: p={p_val:.4f}")
        report.append(f"Interpretation: if p < 0.05, revenue lift difference is statistically notable.")
    report.append("")

    report.append("DIFFERENCE-IN-DIFFERENCES (DiD)")
    report.append(f"DiD point estimate (Test gain - Control gain), in $: {did_point:,.2f}")
    report.append(f"Approx DiD as % of Control test revenue: {lift_did_pct:.2f}%")
    if did_coef is not None:
        report.append(f"DiD FE regression: treated_post coef=${did_coef:,.2f}, p={did_p if did_p is not None else 'n/a'}")
    else:
        report.append("DiD FE regression: not available (statsmodels missing or model build failed).")

    if did_model_summary:
        (out_dir / "did_regression_summary.txt").write_text(did_model_summary, encoding="utf-8")

    report_path = out_dir / "incrementality_report.txt"
    report_path.write_text("\n".join(report), encoding="utf-8")

    # Save panel for auditability
    state_week.to_csv(out_dir / "state_week_panel.csv", index=False, encoding="utf-8")
    # Save the weekly/daily group totals used for the t-test
    if use_weekly:
        group_week.to_csv(out_dir / "group_week_totals.csv", index=False, encoding="utf-8")
    else:
        group_day.to_csv(out_dir / "group_day_totals.csv", index=False, encoding="utf-8")

    print(f"Saved report: {report_path}")
    print(f"Saved outputs in: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

