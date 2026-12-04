"""
Fetch weekly organic search metrics from GA4 and save as CSV
for use with the organic revenue control chart.

Uses the same authentication (google-ads.yaml) as the COS analyzer.
Filters GA4 data to sessionDefaultChannelGroup = "Organic Search".

Available metrics (select at startup or via --metric):
  1. Organic Revenue          — total purchaseRevenue from Organic Search
  2. Organic Sessions         — total sessions from Organic Search
  3. Organic Conversion Rate  — transactions / sessions × 100 (%)
  4. Average Order Value      — purchaseRevenue / transactions ($)
  5. Revenue per Session      — purchaseRevenue / sessions ($)

Default behaviour: runs ALL clients with a GA4 property ID.
Use --client to restrict to one client.

Usage:
    # All clients (default, shows interactive metric menu):
    python fetch_organic_revenue_ga4.py

    # Choose metric directly (skip menu):
    python fetch_organic_revenue_ga4.py --metric sessions

    # Single client:
    python fetch_organic_revenue_ga4.py --client "Dungarees"

    # Custom date range (default: last 2 years):
    python fetch_organic_revenue_ga4.py --start 2023-01-01 --end 2025-02-27

    # Fetch CSVs only, skip chart generation:
    python fetch_organic_revenue_ga4.py --no-chart

    # Choose detection method (default: all — Nelson + CUSUM + EWMA):
    python fetch_organic_revenue_ga4.py --method cusum

    # Skip reliability analysis:
    python fetch_organic_revenue_ga4.py --no-reliability

Output:
    data/{metric_key}/{ClientName}.csv               (columns: date, {metric_key})
    results/control_charts/{ClientName}/             (chart PNGs + report TXT)
    results/spc_reliability_report.txt               (cross-client reliability metrics)
    results/spc_reliability_chart.png                (7-panel reliability chart)
"""

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR    = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"

# ── Metric definitions ────────────────────────────────────────────────────────
#
# Each entry describes one metric the user can monitor:
#   key          – short identifier; used for the CSV column name and output folder
#   name         – human-readable display name
#   ga4_metrics  – list of GA4 metric names to fetch (1 for simple, 2 for ratio)
#   agg          – aggregation: "sum" | "ratio"
#                  "sum"   → weekly = Σ daily values  (single ga4_metric)
#                  "ratio" → weekly = Σ(ga4_metrics[0]) / Σ(ga4_metrics[1]) × multiplier
#   multiplier   – factor applied after ratio (e.g. 100 for %)
#   unit         – display unit string
#   y_label      – Y-axis label on control chart
#   data_subdir  – subfolder inside data/ for CSV files
#   chart_prefix – prefix for chart/report filenames
#   chart_title  – chart window title
#   chart_subtitle – subtitle below the main title
#   description  – one-line tooltip shown in the menu
#
METRICS = {
    "1": {
        "key":            "organic_revenue",
        "name":           "Organic Revenue",
        "ga4_metrics":    ["purchaseRevenue"],
        "agg":            "sum",
        "multiplier":     1.0,
        "unit":           "$",
        "y_label":        "Weekly Organic Revenue ($)",
        "data_subdir":    "organic_revenue",
        "chart_prefix":   "organic_revenue",
        "chart_title":    "Weekly Organic Revenue — Control Chart & Forecast",
        "chart_subtitle": "First Touch Attributed Organic Search Revenue (Google Analytics)",
        "description":    "Total purchaseRevenue from Organic Search sessions",
    },
    "2": {
        "key":            "organic_sessions",
        "name":           "Organic Sessions",
        "ga4_metrics":    ["sessions"],
        "agg":            "sum",
        "multiplier":     1.0,
        "unit":           "",
        "y_label":        "Weekly Organic Sessions",
        "data_subdir":    "organic_sessions",
        "chart_prefix":   "organic_sessions",
        "chart_title":    "Weekly Organic Sessions — Control Chart & Forecast",
        "chart_subtitle": "Organic Search Sessions (Google Analytics)",
        "description":    "Total sessions from Organic Search",
    },
    "3": {
        "key":            "conversion_rate",
        "name":           "Organic Conversion Rate",
        "ga4_metrics":    ["ecommercePurchases", "sessions"],
        "agg":            "ratio",
        "multiplier":     100.0,
        "unit":           "%",
        "y_label":        "Weekly Conversion Rate (%)",
        "data_subdir":    "organic_conversion_rate",
        "chart_prefix":   "organic_conversion_rate",
        "chart_title":    "Weekly Organic Conversion Rate — Control Chart & Forecast",
        "chart_subtitle": "ecommercePurchases ÷ Sessions × 100, Organic Search (Google Analytics)",
        "description":    "ecommercePurchases / Sessions × 100  (purchase conversion rate)",
    },
    "4": {
        "key":            "aov",
        "name":           "Average Order Value (AOV)",
        "ga4_metrics":    ["purchaseRevenue", "ecommercePurchases"],
        "agg":            "ratio",
        "multiplier":     1.0,
        "unit":           "$",
        "y_label":        "Weekly Average Order Value ($)",
        "data_subdir":    "organic_aov",
        "chart_prefix":   "organic_aov",
        "chart_title":    "Weekly Average Order Value — Control Chart & Forecast",
        "chart_subtitle": "Revenue ÷ ecommercePurchases, Organic Search (Google Analytics)",
        "description":    "purchaseRevenue / ecommercePurchases  (average order value)",
    },
    "5": {
        "key":            "rev_per_session",
        "name":           "Revenue per Session",
        "ga4_metrics":    ["purchaseRevenue", "sessions"],
        "agg":            "ratio",
        "multiplier":     1.0,
        "unit":           "$",
        "y_label":        "Weekly Revenue per Session ($)",
        "data_subdir":    "organic_rev_per_session",
        "chart_prefix":   "organic_rev_per_session",
        "chart_title":    "Weekly Revenue per Session — Control Chart & Forecast",
        "chart_subtitle": "Revenue ÷ Sessions, Organic Search (Google Analytics)",
        "description":    "purchaseRevenue / sessions  (value per organic visit)",
    },
}

# Lookup by key (e.g. "organic_revenue") for argparse convenience
_METRICS_BY_KEY = {v["key"]: v for v in METRICS.values()}

# ── Client registry (GA4 property IDs) ───────────────────────────────────────
CLIENT_IDS = {
    "Microscope":                  "332946043",
    "Simply Seattle":              "314888812",
    "Grovemade":                   "316843262",
    "HockeyMonkey":                "338496321",
    "GoalieMonkey":                "314709220",
    "BaseballMonkey":              "314681190",
    "LacrosseMonkey":              "314664061",
    "HockeyMonkey CA":             "314721579",
    "Dungarees":                   "321286219",
    "TackleDirect":                "306388981",
    "Outdoor Research":            "359642707",
    "RoyalSwimmingPools.com":      "333681847",
    "Skid Steer Solutions":        "347386050",
    "MojoMotoSport":               "385380170",
    "People's Choice Beef Jerky":  "320579204",
    "Weaver Leather Supply":       "316832699",
    "123Inkjets.com":              "375678135",
    "QuickShipToner.com":          "376174326",
    "orchardvalleysupply.com":     "312463414",
    "Chantelle US":                "330975747",
    "ScaffoldMart":                "378355568",
    "Daniel House Club":           "341449667",
    "Revo":                        "325627509",
    "Taylor Toolworks":            "343877510",
    "Weaver Livestock":            "316836036",
    "Weaver Equine":               "316893385",
}

ORGANIC_CHANNEL = "Organic Search"   # GA4 sessionDefaultChannelGroup value

# ── GA4 imports ───────────────────────────────────────────────────────────────
try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import (
        DateRange,
        Dimension,
        Filter,
        FilterExpression,
        Metric,
        RunReportRequest,
    )
    from google.oauth2.credentials import Credentials
    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False

TOKEN_URL = "https://oauth2.googleapis.com/token"


# ── Menu ──────────────────────────────────────────────────────────────────────
def show_mode_menu() -> str:
    """
    Top-level mode selection menu.
    Returns: 'charts' | 'validate'
    """
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║           ORGANIC REVENUE SPC TOOLKIT               ║")
    print("╠══════════════════════════════════════════════════════╣")
    print("║  1.  Control Charts & Data Fetch                    ║")
    print("║       Fetch GA4 data and run Nelson/CUSUM/EWMA      ║")
    print("║       charts for all clients.                       ║")
    print("║                                                      ║")
    print("║  2.  SPC Method Validation (Monte Carlo)            ║")
    print("║       Statistically validate which SPC method is    ║")
    print("║       most reliable per client using synthetic      ║")
    print("║       shift injection (500 iterations × 4 shifts).  ║")
    print("║       Works for all 5 metrics (you choose next).    ║")
    print("╚══════════════════════════════════════════════════════╝")
    print()
    while True:
        choice = input("  Enter mode [1–2, default=1]: ").strip() or "1"
        if choice == "1":
            print("\n  ✅ Mode: Control Charts & Data Fetch\n")
            return "charts"
        if choice == "2":
            print("\n  ✅ Mode: SPC Method Validation (Monte Carlo)\n")
            return "validate"
        print("  ⚠  Invalid choice. Enter 1 or 2.")


def show_metric_menu() -> dict:
    """
    Print interactive metric selection menu and return the chosen metric config.
    Returns the metric config dict from METRICS.
    """
    print()
    print("╔══════════════════════════════════════════════════════╗")
    print("║         SELECT METRIC TO MONITOR                    ║")
    print("╠══════════════════════════════════════════════════════╣")
    for num, cfg in METRICS.items():
        unit_str = f"  [{cfg['unit']}]" if cfg["unit"] else ""
        print(f"║  {num}.  {cfg['name']:<30}{unit_str:<6}  ║")
        print(f"║       {cfg['description']:<46}  ║")
        if num != list(METRICS.keys())[-1]:
            print("║                                                      ║")
    print("╚══════════════════════════════════════════════════════╝")
    print()
    while True:
        choice = input(f"  Enter choice [1–{len(METRICS)}, default=1]: ").strip() or "1"
        if choice in METRICS:
            cfg = METRICS[choice]
            print(f"\n  ✅ Selected: {cfg['name']}\n")
            return cfg
        print(f"  ⚠  Invalid choice '{choice}'. Please enter a number between 1 and {len(METRICS)}.")


def run_validation_mode(args) -> None:
    """
    Run SPC Method Validation (Monte Carlo synthetic shift injection).
    Uses spc_method_validation module. Supports all 5 metrics.
    """
    try:
        import spc_method_validation as val
    except ImportError:
        print("❌ spc_method_validation.py not found in the same directory.")
        return

    # ── Metric selection ──────────────────────────────────────────────────────
    metric_cfg = show_metric_menu()
    value_col  = metric_cfg["key"]

    data_dir = BASE_DIR / "data" / metric_cfg["data_subdir"]
    out_dir  = BASE_DIR / "results" / "method_validation" / metric_cfg["data_subdir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    # Client filter
    if args.client:
        csv_paths = [data_dir / f"{args.client.replace(' ', '_').replace('/', '_')}.csv"]
        csv_paths = [p for p in csv_paths if p.exists()]
        if not csv_paths:
            print(f"❌ No CSV found for client '{args.client}' in {data_dir}")
            return
    else:
        csv_paths = sorted(data_dir.glob("*.csv"))

    if not csv_paths:
        print(f"❌ No CSVs found in {data_dir}. Run mode 1 first to fetch data.")
        return

    # Validation parameters menu — simplified, auto-selects per client
    rec = val.RECOMMENDED
    print("╔══════════════════════════════════════════════════════╗")
    print("║         VALIDATION PARAMETERS                       ║")
    print("╠══════════════════════════════════════════════════════╣")
    print("║  Stability method: AUTO per client                  ║")
    print("║    Each client automatically uses the most          ║")
    print("║    conservative method that yields enough data:     ║")
    print("║    ewma → majority → all  (in order of preference)  ║")
    print("╚══════════════════════════════════════════════════════╝")
    print()
    try:
        n_iter_str = input(f"  Monte Carlo iterations per shift [default={rec['iterations']}]: ").strip() or str(rec['iterations'])
        n_iter = int(n_iter_str)
    except ValueError:
        n_iter = rec['iterations']
    try:
        window_str = input(f"  Max detection window in weeks [default={rec['detect_window']}]: ").strip() or str(rec['detect_window'])
        detect_window = int(window_str)
    except ValueError:
        detect_window = rec['detect_window']
    stability_str = "auto"   # always auto per client

    # ── Pre-flight data scan ──────────────────────────────────────────────
    print(f"\nScanning data [{metric_cfg['name']}] — auto-selecting best stability method per client...\n")
    try:
        from organic_revenue_control_chart import load_weekly_revenue as _lwrev
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return

    # Pre-scan: show what will be used per client
    print(f"  {'Client':<30} {'Auto method':<12} {'Segments':>9} {'Stable wk':>10} {'Longest':>8} {'Max win':>8}")
    print(f"  {'-'*30} {'-'*12} {'-'*9} {'-'*10} {'-'*8} {'-'*8}")
    client_settings = {}   # client_name → auto_select result
    for cp in csv_paths:
        cname = cp.stem.replace("_", " ")
        try:
            _df = _lwrev(cp, date_col="date", value_col=value_col)
            _rev = _df["revenue"].values
            if len(_rev) < 30:
                print(f"  {cname:<30} {'skip (<30wk)':<12}")
                continue
            chosen = val.auto_select_settings(
                _rev, detect_window=detect_window,
                min_baseline=val.MIN_BASELINE, min_stable=val.MIN_STABLE,
            )
            if chosen:
                reduced = chosen.get("reduced_window")
                win_note = f" (win={reduced})" if reduced else ""
                ok = "✓"
                print(f"  {cname:<30} {ok} {chosen['stability_method']:<10}{win_note:<3} "
                      f"{chosen['n_usable_segs']:>9} {chosen['n_stable']:>10} "
                      f"{chosen['longest_seg']:>8} {detect_window if not reduced else reduced:>8}")
                client_settings[cname] = chosen
            else:
                print(f"  {cname:<30} {'✗ no data':<12}")
        except Exception as e:
            print(f"  {cname:<30} {'✗ error':<12}  {e}")

    n_viable = len(client_settings)
    print(f"\n  → {n_viable}/{len(csv_paths)} clients have enough stable data to run.\n")

    print(f"Running validation on {len(csv_paths)} client(s)  [{metric_cfg['name']}]...")
    print(f"  Iterations   : {n_iter} × {len(val.SHIFT_MAGS)} shift magnitudes")
    print(f"  Shift mags   : {val.SHIFT_MAGS} × σ")
    print(f"  Detect window: {detect_window} weeks")
    print(f"  Stability    : {stability_str}")
    print(f"  Metric       : {metric_cfg['name']}  (column: {value_col})")
    print(f"  Output dir   : {out_dir}")
    print("=" * 65)

    try:
        import pandas as pd
        from organic_revenue_control_chart import load_weekly_revenue
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return

    rng = val.np.random.default_rng(2026)
    all_results = []

    for csv_path in csv_paths:
        client = csv_path.stem.replace("_", " ")
        print(f"\n── {client}")

        if client not in client_settings:
            print(f"   ⚠  Skipped (no viable stable segments found in pre-scan)")
            all_results.append({"client": client, "mc_results": {}, "far": {}, "verdicts": {}, "arl0_tests": {}, "n_stable": 0})
            continue

        chosen       = client_settings[client]
        segs         = chosen["segments"]
        n_stable     = chosen["n_stable"]
        stab_method  = chosen["stability_method"]
        eff_window   = chosen.get("reduced_window") or detect_window
        min_baseline = val.MIN_BASELINE

        try:
            df = load_weekly_revenue(csv_path, date_col="date", value_col=value_col)
        except Exception as e:
            print(f"   ⚠  Load failed: {e}")
            continue

        rev = df["revenue"].values

        _, _, info = val._import_spc()[0](rev)
        mean = info["mean"]
        std  = info["std"]
        if std == 0 or val.math.isnan(std):
            std = float(val.np.nanstd(rev)) or 1.0

        print(f"   Stability method : {stab_method}  |  Detect window: {eff_window} wk  |  Stable weeks: {n_stable}")

        far = val.false_alarm_rates(rev, segs, mean, std)
        arl0_tests = {m: val.arl0_poisson_test(far.get(m, float("nan")), n_stable) for m in ["Nelson", "CUSUM", "EWMA"]}

        print(f"   Running {n_iter} iterations × {len(val.SHIFT_MAGS)} shift magnitudes...")
        mc_results = val.run_monte_carlo(rev, segs, mean, std, n_iter=n_iter,
                                         shift_mags=val.SHIFT_MAGS, detect_window=eff_window,
                                         min_baseline=min_baseline, rng=rng)

        if not mc_results:
            print(f"   ⚠  Monte Carlo returned no results")
            all_results.append({"client": client, "mc_results": {}, "far": far, "verdicts": {}, "arl0_tests": arl0_tests, "n_stable": n_stable})
            continue

        comparisons  = val.compare_methods(mc_results)
        far_unbiased = chosen.get("far_unbiased", True)
        verdicts     = val.best_method_verdict(mc_results, far, arl0_tests=arl0_tests,
                                               far_unbiased=far_unbiased)
        overall_best  = verdicts.get("overall", {}).get("best", "?")
        overall_score = verdicts.get("overall", {}).get("scores", {}).get(overall_best, 0)

        dq_set = set(verdicts.get("overall", {}).get("disqualified", []))
        bias_note = "" if far_unbiased else "  ⚠ FAR biased (ewma-defined)"
        print(f"   {'Method':<10} {'FAR':>8} {'DR@+2σ':>8} {'ARL₀ verdict':<30} {'Status'}")
        print(f"   {'------':<10} {'---':>8} {'------':>8} {'------------':<30} {'------'}")
        for m in ["Nelson", "CUSUM", "EWMA"]:
            f_val = far.get(m, val.math.nan)
            dr2   = val.detection_rate(mc_results.get(2.0, {}).get(m, {"detected": []}))
            _, _, verdict = arl0_tests[m]
            dq_mark = "  ✗ DISQUALIFIED" if (m in dq_set and far_unbiased) else ""
            print(f"   {m:<10} {val._pct(f_val,3):>8} {val._pct(dr2):>8}   {verdict:<30}{dq_mark}")
        print(f"   Stability basis: {stab_method}{bias_note}")
        print(f"   ► Best method: {overall_best}  (score {overall_score:.3f})")

        html_path = val.write_client_html(client, mc_results, far, n_stable,
                                          arl0_tests, comparisons, verdicts, n_iter, out_dir,
                                          metric_name=metric_cfg["name"])
        print(f"   ✅ Report: {html_path.name}")

        all_results.append({"client": client, "mc_results": mc_results, "far": far,
                             "arl0_tests": arl0_tests, "comparisons": comparisons,
                             "verdicts": verdicts, "n_stable": n_stable})

    if all_results:
        summary_path = val.write_summary_html(all_results, out_dir, n_iter,
                                              metric_name=metric_cfg["name"])
        print(f"\n{'=' * 65}")
        print(f"✅ Summary report : {summary_path}")

        valid = [r for r in all_results if r.get("mc_results") and 2.0 in r.get("mc_results", {})]
        if valid:
            best_counts = {"Nelson": 0, "CUSUM": 0, "EWMA": 0}
            for r in valid:
                b = r.get("verdicts", {}).get("overall", {}).get("best")
                if b in best_counts:
                    best_counts[b] += 1
            print(f"\nPortfolio best-method distribution:")
            for m, cnt in best_counts.items():
                bar = "█" * cnt
                print(f"  {m:<10}  {bar}  ({cnt} clients)")


# ── Authentication ────────────────────────────────────────────────────────────
def authenticate_ga4() -> "BetaAnalyticsDataClient":
    """Create GA4 client using the same ga4 section in google-ads.yaml as COS script."""
    if not GA4_AVAILABLE:
        raise ImportError(
            "GA4 libraries not installed. Run:\n"
            "  pip install google-analytics-data google-auth"
        )
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"google-ads.yaml not found at {CONFIG_PATH}")

    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    ga4_cfg = config.get("ga4", {})

    if not ga4_cfg.get("refresh_token"):
        raise ValueError("google-ads.yaml is missing ga4.refresh_token")

    creds = Credentials(
        token=None,
        refresh_token=ga4_cfg["refresh_token"],
        token_uri=TOKEN_URL,
        client_id=ga4_cfg["client_id"],
        client_secret=ga4_cfg["client_secret"],
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    return BetaAnalyticsDataClient(credentials=creds)


# ── GA4 fetch — daily organic data ────────────────────────────────────────────
def fetch_organic_daily(
    client: "BetaAnalyticsDataClient",
    ga4_id: str,
    start_date: date,
    end_date: date,
    metric_cfg: dict,
) -> pd.DataFrame:
    """
    Query GA4 for daily data filtered to Organic Search channel.

    Dimensions : date, sessionDefaultChannelGroup
    Metrics    : as specified by metric_cfg["ga4_metrics"]
    Filter     : sessionDefaultChannelGroup EXACT "Organic Search"

    Returns DataFrame with columns: date (datetime), plus one column per GA4 metric.
    """
    ga4_metric_names = metric_cfg["ga4_metrics"]

    request = RunReportRequest(
        property=f"properties/{ga4_id}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="sessionDefaultChannelGroup"),
        ],
        metrics=[Metric(name=m) for m in ga4_metric_names],
        date_ranges=[DateRange(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d"),
        )],
        dimension_filter=FilterExpression(
            filter=Filter(
                field_name="sessionDefaultChannelGroup",
                string_filter=Filter.StringFilter(
                    match_type=Filter.StringFilter.MatchType.EXACT,
                    value=ORGANIC_CHANNEL,
                ),
            )
        ),
        limit=100_000,
    )

    response = client.run_report(request)

    rows = []
    for row in response.rows:
        row_data = {"date": row.dimension_values[0].value}
        for i, m_name in enumerate(ga4_metric_names):
            row_data[m_name] = float(row.metric_values[i].value)
        rows.append(row_data)

    if not rows:
        print(f"    ⚠  No rows returned for property {ga4_id} "
              f"({start_date} → {end_date}).")
        empty_cols = ["date"] + ga4_metric_names
        return pd.DataFrame(columns=empty_cols)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d", errors="coerce")
    df = df.dropna(subset=["date"])
    return df


# ── Aggregate daily → weekly ──────────────────────────────────────────────────
def aggregate_weekly(daily_df: pd.DataFrame, metric_cfg: dict) -> pd.DataFrame:
    """
    Aggregate daily data to ISO weeks anchored on Monday (W-MON).

    For "sum" metrics: Σ daily values per week.
    For "ratio" metrics: Σ(numerator) / Σ(denominator) × multiplier per week.

    Returns DataFrame with columns: date (week start), {metric_cfg["key"]}.
    """
    if daily_df.empty:
        return pd.DataFrame(columns=["date", metric_cfg["key"]])

    value_col = metric_cfg["key"]
    agg_type  = metric_cfg["agg"]
    ga4_cols  = metric_cfg["ga4_metrics"]

    weekly_raw = (
        daily_df
        .set_index("date")[ga4_cols]
        .resample("W-MON", label="left", closed="left")
        .sum()
        .reset_index()
    )

    if agg_type == "sum":
        weekly_raw[value_col] = weekly_raw[ga4_cols[0]]
    elif agg_type == "ratio":
        num_col, den_col = ga4_cols[0], ga4_cols[1]
        with_denom = weekly_raw[den_col] > 0
        weekly_raw[value_col] = 0.0
        weekly_raw.loc[with_denom, value_col] = (
            weekly_raw.loc[with_denom, num_col]
            / weekly_raw.loc[with_denom, den_col]
            * metric_cfg["multiplier"]
        )
        # Drop weeks where we had no sessions/transactions at all
        weekly_raw = weekly_raw[with_denom]
    else:
        raise ValueError(f"Unknown agg type: {agg_type!r}")

    weekly = weekly_raw[["date", value_col]].copy()
    # Drop weeks with zero value (sparse edges of date range)
    weekly = weekly[weekly[value_col] > 0].reset_index(drop=True)
    return weekly


# ── Save CSV ──────────────────────────────────────────────────────────────────
def safe_filename(name: str) -> str:
    return name.replace(" ", "_").replace("/", "_").replace("'", "").strip()


def save_csv(weekly_df: pd.DataFrame, client_name: str, metric_cfg: dict) -> Path:
    out_dir = BASE_DIR / "data" / metric_cfg["data_subdir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    fname    = safe_filename(client_name) + ".csv"
    out_path = out_dir / fname
    weekly_df.to_csv(out_path, index=False, date_format="%Y-%m-%d")
    return out_path


# ── Run control chart for one client ─────────────────────────────────────────
def run_control_chart(
    client_name: str,
    metric_cfg: dict,
    data_dir: Path,
    method: str = "all",
    forecast_weeks: int = 18,
) -> None:
    """Run the control chart immediately after saving the CSV."""
    from run_organic_revenue_control_chart_all_clients import run_one_client

    output_dir = BASE_DIR / "results" / "control_charts"

    print(f"\n  Running control chart for {client_name} (metric={metric_cfg['name']}, method={method})...")
    chart_path, report_or_err = run_one_client(
        client_name,
        output_dir=output_dir,
        data_dir=data_dir,
        method=method,
        forecast_weeks=forecast_weeks,
        value_col=metric_cfg["key"],
        chart_prefix=metric_cfg["chart_prefix"],
        chart_title=metric_cfg["chart_title"],
        chart_subtitle=metric_cfg["chart_subtitle"],
    )
    if chart_path is None:
        print(f"  ❌ Control chart failed: {report_or_err}")
    else:
        print(f"  ✅ Chart  : {chart_path}")
        print(f"  ✅ Report : {report_or_err}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main() -> None:
    ap = argparse.ArgumentParser(
        description="Fetch GA4 organic search metrics and generate weekly CSV + control chart."
    )
    ap.add_argument(
        "--metric", "-M", type=str, default=None,
        choices=list(_METRICS_BY_KEY.keys()),
        help=(
            "Metric to fetch and monitor. Choices: "
            + ", ".join(_METRICS_BY_KEY.keys())
            + ". If omitted, an interactive menu is shown."
        ),
    )
    ap.add_argument(
        "--client", "-c", type=str, default=None,
        help="Single client name to run. Omit to run all clients.",
    )
    ap.add_argument(
        "--start", type=str, default=None,
        help="Start date YYYY-MM-DD (default: 2 years ago).",
    )
    ap.add_argument(
        "--end", type=str, default=None,
        help="End date YYYY-MM-DD (default: today).",
    )
    ap.add_argument(
        "--method", "-m", type=str, default="all",
        choices=["nelson", "cusum", "ewma", "all"],
        help="Detection method for control chart (default: all).",
    )
    ap.add_argument(
        "--forecast-weeks", type=int, default=18,
        help="Weeks to forecast (default: 18).",
    )
    ap.add_argument(
        "--no-chart", action="store_true",
        help="Fetch and save CSV only; skip running the control chart.",
    )
    ap.add_argument(
        "--no-reliability", action="store_true",
        help="Skip cross-client reliability analysis after charts (only runs when --method all).",
    )
    args = ap.parse_args()

    # ── Top-level mode selection (only when running interactively) ────────────
    if args.metric is None and not any([args.client, args.start, args.end, args.no_chart]):
        mode = show_mode_menu()
        if mode == "validate":
            run_validation_mode(args)
            return
    else:
        mode = "charts"

    # ── Metric selection ──────────────────────────────────────────────────────
    if args.metric is not None:
        metric_cfg = _METRICS_BY_KEY[args.metric]
        print(f"\nMetric         : {metric_cfg['name']}")
    else:
        metric_cfg = show_metric_menu()

    # Output data directory for this metric
    data_dir = BASE_DIR / "data" / metric_cfg["data_subdir"]

    # ── Date range ────────────────────────────────────────────────────────────
    end_date   = date.fromisoformat(args.end)   if args.end   else date.today()
    start_date = date.fromisoformat(args.start) if args.start else end_date - timedelta(days=2 * 365)

    print(f"Date range     : {start_date} → {end_date}")
    print(f"Output dir     : {data_dir}")
    print(f"Chart method   : {args.method}")
    print(f"Forecast weeks : {args.forecast_weeks}")
    print()

    # ── Clients to run ────────────────────────────────────────────────────────
    if args.client:
        if args.client not in CLIENT_IDS:
            print(f"❌ Unknown client '{args.client}'. Available clients:")
            for c in sorted(CLIENT_IDS):
                print(f"   {c}")
            sys.exit(1)
        clients = [args.client]
        print(f"Client         : {args.client}")
    else:
        clients = list(CLIENT_IDS.keys())
        print(f"Clients        : all ({len(clients)})")

    # ── Authenticate once ─────────────────────────────────────────────────────
    print("Authenticating with GA4...")
    try:
        ga4_client = authenticate_ga4()
        print("✅ GA4 auth OK.\n")
    except Exception as e:
        print(f"❌ GA4 authentication failed: {e}")
        sys.exit(1)

    # ── Process each client ───────────────────────────────────────────────────
    done, failed = [], []
    value_col = metric_cfg["key"]

    for client_name in clients:
        ga4_id = CLIENT_IDS[client_name]
        print(f"── {client_name}  (GA4 property {ga4_id}) ──")

        try:
            print(f"  Fetching daily {metric_cfg['name']} {start_date} → {end_date}...")
            daily_df = fetch_organic_daily(ga4_client, ga4_id, start_date, end_date, metric_cfg)

            if daily_df.empty:
                print(f"  ⚠  No data returned — skipping.\n")
                failed.append((client_name, "No data returned from GA4"))
                continue

            print(f"  ✅ {len(daily_df):,} daily rows fetched.")

            weekly_df = aggregate_weekly(daily_df, metric_cfg)

            # Show the weekly computed range with the correct unit
            unit  = metric_cfg["unit"]
            w_min = weekly_df[metric_cfg["key"]].min()
            w_max = weekly_df[metric_cfg["key"]].max()
            if unit == "$":
                range_str = f"${w_min:,.2f} – ${w_max:,.2f}"
            elif unit == "%":
                range_str = f"{w_min:.2f}% – {w_max:.2f}%"
            else:
                range_str = f"{w_min:,.1f} – {w_max:,.1f}"
            print(f"  ✅ Aggregated to {len(weekly_df)} weekly rows.  "
                  f"Weekly {metric_cfg['name']} range: {range_str}")

            csv_path = save_csv(weekly_df, client_name, metric_cfg)
            print(f"  ✅ Saved: {csv_path}")

            done.append((client_name, csv_path))

            if not args.no_chart:
                run_control_chart(
                    client_name,
                    metric_cfg=metric_cfg,
                    data_dir=data_dir,
                    method=args.method,
                    forecast_weeks=args.forecast_weeks,
                )

        except Exception as e:
            print(f"  ❌ Error: {e}")
            failed.append((client_name, str(e)))

        print()

    # ── Summary ───────────────────────────────────────────────────────────────
    print("=" * 60)
    print(f"Done: {len(done)} client(s).  Failed: {len(failed)}.")
    if done:
        print("\nCSVs saved:")
        for name, path in done:
            print(f"  {name:30s}  {path}")
    if failed:
        print("\nFailed:")
        for name, msg in failed:
            print(f"  {name:30s}  {msg}")

    # ── Cross-client reliability analysis ─────────────────────────────────────
    # Only meaningful for revenue (SPC method comparison); skipped for other metrics
    if (
        value_col == "organic_revenue"
        and args.method == "all"
        and not args.no_chart
        and not args.no_reliability
        and len(done) >= 3
    ):
        print()
        print("=" * 60)
        print("Running cross-client reliability analysis...")
        try:
            from run_organic_revenue_control_chart_all_clients import run_reliability_analysis
            run_reliability_analysis(data_dir, BASE_DIR / "results" / "control_charts")
        except Exception as e:
            print(f"  ⚠  Reliability analysis failed: {e}")


if __name__ == "__main__":
    main()
