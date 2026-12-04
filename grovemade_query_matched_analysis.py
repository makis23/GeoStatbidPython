"""Grovemade — query-matched incrementality analysis.

Organic GSC is restricted to campaign-fired search terms (Google Ads
search_term_view), then the same seasonal / cannibalization read as
grovemade_seasonal_expanded.py. Also compares to the prior proxy filter.
"""
from __future__ import annotations

import sys
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd

# Unbuffered stdout so progress shows immediately in PowerShell.
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(line_buffering=True, write_through=True)
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).parent))
import grovemade_incrementality_analysis_complete as inc
from grovemade_incrementality_analysis_complete import (
    GROVEMADE_CUSTOMER_ID,
    GROVEMADE_GSC_URL,
    OUTPUT_DIR,
    get_gsc_service,
)

CAMPAIGN_FILTER = "Branded Mobile Shopping Test"
TEST_START = date(2026, 5, 13)
TEST_END = date.today()
LONG_START = date(2025, 3, 1)
LONG_END = TEST_END
END25 = date(TEST_END.year - 1, TEST_END.month, TEST_END.day)
GENERIC_EQUALS_MIN_CLICKS = 3


def progress(msg: str) -> None:
    """Print a timestamped progress line and flush immediately."""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


class _Tee:
    """Print live and capture for the report file."""

    def __init__(self, stream, buffer: list[str]):
        self._stream = stream
        self._buffer = buffer

    def write(self, text: str) -> None:
        self._stream.write(text)
        self._stream.flush()
        self._buffer.append(text)

    def flush(self) -> None:
        self._stream.flush()

    def isatty(self) -> bool:
        return getattr(self._stream, "isatty", lambda: False)()


def avg_series(s: pd.Series, start: str, end: str) -> tuple[float, int]:
    mask = (s.index >= pd.Timestamp(start)) & (s.index <= pd.Timestamp(end))
    m = s[mask]
    return (float(m.mean()) if len(m) else float("nan"), len(m))


def cannibalization_line(label: str, expected: float, actual: float, paid_ppd: float) -> None:
    cann = max(0.0, expected - actual)
    pct = cann / paid_ppd * 100 if paid_ppd else 0.0
    progress(
        f"  vs {label:34} exp={expected:5.1f}  actual={actual:5.1f}  "
        f"cannibalized={cann:4.1f}/day = {pct:4.0f}% of paid -> {100 - pct:.0f}% incremental"
    )


def _fetch_gsc_paginated(
    svc,
    dimensions: list[str],
    filter_op: str | None = None,
    filter_expr: str | None = None,
    label: str = "GSC",
) -> pd.DataFrame:
    rows: list[dict] = []
    start_row = 0
    page = 0
    while True:
        page += 1
        progress(f"  {label}: requesting page {page} (startRow={start_row:,})...")
        body: dict = {
            "startDate": LONG_START.strftime("%Y-%m-%d"),
            "endDate": LONG_END.strftime("%Y-%m-%d"),
            "dimensions": dimensions,
            "rowLimit": 25000,
            "startRow": start_row,
        }
        if filter_op and filter_expr:
            body["dimensionFilterGroups"] = [{
                "groupType": "and",
                "filters": [{"dimension": "query", "operator": filter_op, "expression": filter_expr}],
            }]
        resp = svc.searchanalytics().query(siteUrl=GROVEMADE_GSC_URL, body=body).execute()
        chunk = resp.get("rows", [])
        if not chunk:
            progress(f"  {label}: page {page} empty — done ({len(rows):,} rows total)")
            break
        for row in chunk:
            rec = {"clicks": row.get("clicks", 0)}
            for i, dim in enumerate(dimensions):
                rec[dim] = row["keys"][i]
            rows.append(rec)
        progress(f"  {label}: page {page} got {len(chunk):,} rows ({len(rows):,} cumulative)")
        if len(chunk) < 25000:
            break
        start_row += len(chunk)
    return pd.DataFrame(rows)


def _gsc_equals_daily(svc, exact_term: str) -> pd.Series:
    rows: list[dict] = []
    start_row = 0
    while True:
        body = {
            "startDate": LONG_START.strftime("%Y-%m-%d"),
            "endDate": LONG_END.strftime("%Y-%m-%d"),
            "dimensions": ["date", "device"],
            "dimensionFilterGroups": [{
                "groupType": "and",
                "filters": [
                    {"dimension": "query", "operator": "equals", "expression": exact_term},
                    {"dimension": "device", "operator": "equals", "expression": "MOBILE"},
                ],
            }],
            "rowLimit": 25000,
            "startRow": start_row,
        }
        resp = svc.searchanalytics().query(siteUrl=GROVEMADE_GSC_URL, body=body).execute()
        chunk = resp.get("rows", [])
        if not chunk:
            break
        for row in chunk:
            d, _dev = row["keys"]
            rows.append({"date": d, "clicks": row.get("clicks", 0)})
        if len(chunk) < 25000:
            break
        start_row += len(chunk)
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.groupby("date")["clicks"].sum()


def proxy_branded_mobile_daily(svc) -> pd.Series:
    progress("Step 3a — proxy organic: fetching 'contains grovemade'...")
    incl_df = _fetch_gsc_paginated(
        svc, ["date", "device"], "contains", "grovemade", label="proxy/grovemade"
    )
    progress("Step 3a — proxy organic: fetching equals 'grovemade'...")
    bare1_df = _fetch_gsc_paginated(
        svc, ["date", "device"], "equals", "grovemade", label="proxy/bare-grovemade"
    )
    progress("Step 3a — proxy organic: fetching equals 'grovemade.com'...")
    bare2_df = _fetch_gsc_paginated(
        svc, ["date", "device"], "equals", "grovemade.com", label="proxy/bare-grovemade.com"
    )

    def to_mobile_daily(df: pd.DataFrame) -> pd.Series:
        if df.empty:
            return pd.Series(dtype=float)
        df = df[df["device"] == "MOBILE"].copy()
        df["date"] = pd.to_datetime(df["date"])
        return df.groupby("date")["clicks"].sum()

    incl = to_mobile_daily(incl_df)
    bare = to_mobile_daily(bare1_df).add(to_mobile_daily(bare2_df), fill_value=0)
    branded = incl.subtract(bare, fill_value=0).clip(lower=0)
    branded.index = pd.to_datetime(branded.index)
    progress(f"Step 3a — proxy organic: done ({len(branded)} daily points)")
    return branded


def query_matched_organic_daily(
    svc,
    campaign_queries: dict[str, str],
    term_clicks: dict[str, int],
) -> pd.Series:
    query_norms = set(campaign_queries.keys())
    progress(f"Step 3b — query-matched organic: {len(campaign_queries):,} campaign queries")

    parts: list[pd.DataFrame] = []
    for expr in ("grovemade", "grove"):
        progress(f"Step 3b — bulk GSC pull (contains '{expr}')...")
        df = _fetch_gsc_paginated(
            svc, ["query", "device", "date"], "contains", expr, label=f"matched/{expr}"
        )
        if not df.empty:
            parts.append(df)

    bulk = (
        pd.concat(parts, ignore_index=True).drop_duplicates(
            subset=["query", "device", "date"], keep="first"
        )
        if parts else pd.DataFrame()
    )

    matched_daily = pd.Series(dtype=float)
    matched_norms: set[str] = set()

    if not bulk.empty:
        bulk = bulk[bulk["device"] == "MOBILE"].copy()
        bulk["qnorm"] = bulk["query"].str.strip().str.lower()
        bulk = bulk[bulk["qnorm"].isin(query_norms)].copy()
        bulk["date"] = pd.to_datetime(bulk["date"])
        matched_norms = set(bulk["qnorm"].unique())
        matched_daily = bulk.groupby("date")["clicks"].sum()
        progress(f"Step 3b — bulk matched {len(matched_norms):,}/{len(query_norms):,} queries")

    missing = [campaign_queries[n] for n in query_norms - matched_norms]
    missing = sorted(missing, key=lambda q: term_clicks.get(q.lower(), 0), reverse=True)
    tail = [q for q in missing if term_clicks.get(q.lower(), 0) >= GENERIC_EQUALS_MIN_CLICKS]
    skipped = len(missing) - len(tail)
    if tail:
        progress(
            f"Step 3b — equals tail for {len(tail):,} generic terms "
            f"(>={GENERIC_EQUALS_MIN_CLICKS} paid clicks)..."
        )
    if skipped:
        progress(f"Step 3b — skipped {skipped:,} low-click generic terms (1-2 paid clicks)")

    tail_series: list[pd.Series] = []
    for i, exact_term in enumerate(tail, start=1):
        progress(f"Step 3b — equals tail {i}/{len(tail)}: '{exact_term[:60]}'")
        s = _gsc_equals_daily(svc, exact_term)
        if not s.empty:
            tail_series.append(s)
            matched_norms.add(exact_term.lower())
        time.sleep(0.1)

    if matched_daily.empty and not tail_series:
        progress("Step 3b — WARNING: no GSC organic data matched")
        return pd.Series(dtype=float)

    all_parts = ([matched_daily] if not matched_daily.empty else []) + tail_series
    combined = pd.concat(all_parts, axis=1, sort=True).fillna(0).sum(axis=1)
    combined.index = pd.to_datetime(combined.index)
    progress(
        f"Step 3b — done: {len(matched_norms):,}/{len(query_norms):,} queries with GSC data"
    )
    return combined


def run_organic_analysis(label: str, branded: pd.Series, paid_ppd: float) -> dict:
    progress(f"Analyzing: {label}")
    t26, n26 = avg_series(branded, "2026-05-13", TEST_END.strftime("%Y-%m-%d"))
    t25, n25 = avg_series(branded, "2025-05-13", END25.strftime("%Y-%m-%d"))
    pre26, _ = avg_series(branded, "2026-04-13", "2026-05-12")
    pre25, _ = avg_series(branded, "2025-04-13", "2025-05-12")
    base12, nb = avg_series(branded, "2025-05-13", "2026-05-12")
    seasonal_mult = (t25 / pre25) if pre25 else float("nan")
    expected_seasonal = pre26 * seasonal_mult

    print(f"\n{'=' * 80}", flush=True)
    print(f"ORGANIC: {label}", flush=True)
    print(f"{'=' * 80}", flush=True)
    progress(f"  2026 test window: {t26:.1f}/day  ({n26}d)")
    progress(f"  2025 same window: {t25:.1f}/day  ({n25}d)  YoY {(t26 / t25 - 1) * 100:+.1f}%")
    progress(f"  2026 pre-launch 30d: {pre26:.1f}/day")
    progress(f"  12-mo baseline:      {base12:.1f}/day  ({nb}d)")
    progress(f"  Seasonally-adjusted expectation: {expected_seasonal:.1f}/day")
    progress("  NON-SEASONAL counterfactuals:")
    cannibalization_line("12-mo baseline", base12, t26, paid_ppd)
    cannibalization_line("pre-launch 30d run-rate", pre26, t26, paid_ppd)
    progress("  SEASONAL counterfactuals:")
    cannibalization_line("YoY same window", t25, t26, paid_ppd)
    cannibalization_line("YoY seasonally-adjusted", expected_seasonal, t26, paid_ppd)

    return {
        "test_daily": t26,
        "yoy_daily": t25,
        "pre_launch_daily": pre26,
        "baseline_12mo_daily": base12,
        "seasonal_expected_daily": expected_seasonal,
    }


def main() -> None:
    buf: list[str] = []
    sys.stdout = _Tee(sys.__stdout__, buf)
    try:
        _run_analysis()
    finally:
        sys.stdout = sys.__stdout__
    report_path = OUTPUT_DIR / f"Grovemade_Query_Matched_Analysis_{TEST_END.strftime('%Y%m%d')}.txt"
    report_path.write_text("".join(buf), encoding="utf-8")
    print(f"\nSaved report -> {report_path}", flush=True)


def _run_analysis() -> None:
    progress("Starting Grovemade query-matched incrementality analysis")
    progress(f"Test window: {TEST_START} -> {TEST_END}")

    progress("Authenticating GSC...")
    svc = get_gsc_service()
    progress("GSC authenticated")

    progress("Step 1/4 — fetching campaign search terms from Google Ads...")
    st_df = inc.fetch_google_ads_search_terms(
        GROVEMADE_CUSTOMER_ID,
        TEST_START,
        TEST_END,
        campaign_name_filter=CAMPAIGN_FILTER,
        min_impressions=1,
    )
    if st_df.empty:
        progress("ERROR: no search terms returned from Google Ads")
        sys.exit(1)

    raw_count = st_df["Search Term"].nunique()
    st_df = st_df[st_df["Clicks"] >= 1].copy()
    progress(
        f"Step 1/4 — done: {raw_count:,} raw terms -> "
        f"{st_df['Search Term'].nunique():,} with clicks >= 1"
    )

    term_summary = (
        st_df.groupby("Search Term", as_index=False)
        .agg({"Clicks": "sum", "Impressions": "sum", "Cost (USD)": "sum"})
        .sort_values("Clicks", ascending=False)
    )
    campaign_queries: dict[str, str] = {}
    term_clicks: dict[str, int] = {}
    for _, row in term_summary.iterrows():
        t = str(row["Search Term"]).strip()
        if not t:
            continue
        norm = t.lower()
        campaign_queries.setdefault(norm, t)
        term_clicks[norm] = int(row["Clicks"])

    out_csv = OUTPUT_DIR / f"Grovemade_Campaign_Search_Terms_{TEST_END.strftime('%Y%m%d')}.csv"
    term_summary.to_csv(out_csv, index=False)
    progress(f"Step 1/4 — saved CSV -> {out_csv.name}")

    progress("Top 15 campaign search terms by clicks:")
    for _, row in term_summary.head(15).iterrows():
        progress(
            f"  {row['Clicks']:4.0f} clicks  {row['Impressions']:5.0f} imp  {row['Search Term']}"
        )

    progress("Step 2/4 — fetching paid totals (shopping_performance_view)...")
    ads = inc.fetch_google_ads_mobile_shopping_campaign(
        GROVEMADE_CUSTOMER_ID, TEST_START, TEST_END, campaign_name_filter=CAMPAIGN_FILTER
    )
    days = (TEST_END - TEST_START).days + 1
    paid_clicks = ads["Clicks"].sum()
    paid_ppd = paid_clicks / days
    paid_cost = ads["Cost (USD)"].sum()
    paid_rev = ads["Conversion Value (USD)"].sum()
    paid_conv = ads["Conversions"].sum()
    progress(
        f"Step 2/4 — done: {paid_clicks:.0f} clicks ({paid_ppd:.1f}/day)  "
        f"${paid_cost:,.0f}  {paid_conv:.0f} conv  ${paid_rev:,.0f} rev  "
        f"ROAS {paid_rev / paid_cost:.1f}x"
    )
    st_clicks = st_df["Clicks"].sum()
    progress(
        f"  search-term-view clicks: {st_clicks:.0f} "
        f"({st_clicks / paid_clicks * 100:.1f}% of shopping view)"
    )

    progress("Step 3/4 — organic analysis (proxy + query-matched)...")
    proxy_stats = run_organic_analysis(
        "PROXY (grovemade contains minus bare brand)",
        proxy_branded_mobile_daily(svc),
        paid_ppd,
    )
    matched_stats = run_organic_analysis(
        f"QUERY-MATCHED ({len(campaign_queries)} clicked terms)",
        query_matched_organic_daily(svc, campaign_queries, term_clicks),
        paid_ppd,
    )

    progress("Step 4/4 — comparison summary")
    print(f"\n{'=' * 80}", flush=True)
    print("COMPARISON SUMMARY", flush=True)
    print(f"{'=' * 80}", flush=True)
    progress(f"  Campaign search terms (clicked): {len(campaign_queries):,}")
    progress(f"  Proxy test-window organic:       {proxy_stats['test_daily']:.1f}/day")
    progress(f"  Matched test-window organic:     {matched_stats['test_daily']:.1f}/day")
    progress(
        f"  Delta (matched - proxy):         "
        f"{matched_stats['test_daily'] - proxy_stats['test_daily']:+.1f}/day"
    )
    for name, stats in [("Proxy", proxy_stats), ("Query-matched", matched_stats)]:
        exp = stats["seasonal_expected_daily"]
        act = stats["test_daily"]
        cann = max(0.0, exp - act)
        pct = cann / paid_ppd * 100 if paid_ppd else 0.0
        progress(f"  {name} seasonal cannibalization: {pct:.0f}%  ({100 - pct:.0f}% incremental)")

    progress("Done.")


if __name__ == "__main__":
    main()
