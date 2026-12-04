##############################################################################
# GEO SPLIT — SIMPLY SEATTLE — 4-GROUP CHANNEL INTERACTION TEST
# Groups: Google Only / No Advertising / Meta Only / Google & Meta
# Same algorithm as 2-group spec but with 4 balanced groups.
##############################################################################

import os
import pickle
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange, Dimension, Metric, FilterExpression, Filter, RunReportRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

from split_optimizer import optimize_split

##############################################################################
# CONFIGURATION
##############################################################################

GA4_PROPERTY_ID   = "314888812"
CLIENT_NAME       = "Simply Seattle"
PRIMARY_METRIC    = "totalRevenue"
METRICS           = ["totalRevenue", "sessions", "transactions"]
GROUP_NAMES       = ["Google Only", "No Advertising", "Meta Only", "Google & Meta"]
HOLDOUT_PCT       = 0.10
N_ITERATIONS      = 4000
N_BOOTSTRAP_MOE   = 10000
SEED              = 42

SECRETS_DIR       = r"C:\Users\User\Documents\GeoStatbid\.secrets"
CLIENT_SECRETS    = os.path.join(
    r"C:\Users\User\Documents\GeoStatbid",
    "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
)
TOKEN_PATH        = os.path.join(SECRETS_DIR, "python_ga4_token.pickle")
GEOREF_PATH       = os.path.join(r"C:\Users\User\Documents\GeoStatbid", "google_geo_reference.csv")

OUTPUT_DIR        = r"C:\Users\User\Documents\GeoStatbidPython\SIMPLYSEATTLE"
SPLITS_DIR        = os.path.join(OUTPUT_DIR, "geo_splits")
PLOTS_DIR         = os.path.join(OUTPUT_DIR, "plots")
REPORTS_DIR       = os.path.join(OUTPUT_DIR, "reports")

for d in [SPLITS_DIR, PLOTS_DIR, REPORTS_DIR]:
    os.makedirs(d, exist_ok=True)

script_start = datetime.now()
run_label = f"simplyseattle-4group-{script_start.strftime('%Y%m%d')}"

print("\n" + "="*80)
print("GEO SPLIT — SIMPLY SEATTLE — 4-GROUP CHANNEL INTERACTION TEST")
print("="*80)
print(f"Started: {script_start.strftime('%B %d, %Y %H:%M:%S')}\n")
print(f"Groups:  {' / '.join(GROUP_NAMES)}\n")

##############################################################################
# STEP 1: GA4 AUTHENTICATION
##############################################################################

print("STEP 1: Authenticating with GA4...")

SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
creds = None

if os.path.exists(TOKEN_PATH):
    with open(TOKEN_PATH, 'rb') as fh:
        creds = pickle.load(fh)

if not creds or not creds.valid:
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES)
        creds = flow.run_local_server(port=0)
    os.makedirs(SECRETS_DIR, exist_ok=True)
    with open(TOKEN_PATH, 'wb') as fh:
        pickle.dump(creds, fh)

ga4 = BetaAnalyticsDataClient(credentials=creds)
print("  Authentication successful\n")

##############################################################################
# STEP 2: FETCH 18 MONTHS OF DAILY GEO DATA
##############################################################################

print("STEP 2: Fetching 18 months of regional data from GA4...")

today = datetime.now().date() - timedelta(days=1)
fetch_start    = today - relativedelta(months=18)
analysis_start = today - relativedelta(years=1)

response = ga4.run_report(RunReportRequest(
    property=f"properties/{GA4_PROPERTY_ID}",
    dimensions=[Dimension(name="date"), Dimension(name="region")],
    metrics=[
        Metric(name="sessions"),
        Metric(name="transactions"),
        Metric(name="totalRevenue"),
    ],
    date_ranges=[DateRange(
        start_date=fetch_start.strftime("%Y-%m-%d"),
        end_date=today.strftime("%Y-%m-%d"),
    )],
    dimension_filter=FilterExpression(
        filter=Filter(
            field_name="country",
            string_filter=Filter.StringFilter(value="United States"),
        )
    ),
    limit=100000,
))

rows = []
for row in response.rows:
    rows.append({
        'date':         pd.Timestamp(row.dimension_values[0].value),
        'region':       row.dimension_values[1].value,
        'sessions':     float(row.metric_values[0].value),
        'transactions': float(row.metric_values[1].value),
        'totalRevenue': float(row.metric_values[2].value),
    })

raw = pd.DataFrame(rows)
print(f"  Retrieved {len(raw):,} rows ({fetch_start} -> {today})\n")

##############################################################################
# STEP 3: CLEAN, JOIN GEO REFERENCE, AND APPLY REVENUE FILTER
##############################################################################

print("STEP 3: Cleaning and filtering...")

georef = pd.read_csv(GEOREF_PATH)
region_to_id = dict(zip(georef['Name'], georef['ID']))

raw['regionId'] = raw['region'].map(region_to_id)
raw = raw.dropna(subset=['regionId']).copy()
raw = raw[raw['region'] != '(not set)'].copy()

dat_analysis  = raw[raw['date'] >= pd.Timestamp(analysis_start)].copy()
dat_bootstrap = raw[raw['date'] <  pd.Timestamp(analysis_start)].copy()

regions_all = (
    dat_analysis.groupby('region')['totalRevenue']
    .sum()
    .sort_values(ascending=False)
)

# Revenue floor: $1,000 minimum in analysis window
MIN_REVENUE = 1_000
regions_with_data = regions_all[regions_all >= MIN_REVENUE]
print(f"  Total US regions:          {len(regions_all)}")
print(f"  After $1K revenue filter:  {len(regions_with_data)}")
print(f"  Analysis window:  {analysis_start} -> {today}")
boot_days = (pd.Timestamp(analysis_start) - pd.Timestamp(fetch_start)).days
print(f"  Bootstrap window: {fetch_start} -> {analysis_start}  ({boot_days} days)\n")

ranked_regions = regions_with_data.index.tolist()

##############################################################################
# STEP 3.5: DATA VALIDATION
##############################################################################

print("STEP 3.5: Data validation checks...\n")

today_dt = today
blocking_issues = []
warnings = []

# --- BLOCKING ---
analysis_days = (today_dt - analysis_start).days
if boot_days < 90:
    blocking_issues.append(f"BLOCK [min-history]: Bootstrap window = {boot_days}d (min 90d)")
if analysis_days < 90:
    blocking_issues.append(f"BLOCK [min-history]: Analysis window = {analysis_days}d (min 90d)")
if len(ranked_regions) < 10:
    blocking_issues.append(f"BLOCK [min-units]: Only {len(ranked_regions)} qualifying regions (min 10)")
total_rev = regions_with_data.sum()
if total_rev < 10_000:
    blocking_issues.append(f"BLOCK [min-revenue]: Total revenue ${total_rev:,.0f} (min $10,000)")

for issue in blocking_issues:
    print(f"  {issue}")
if blocking_issues:
    raise SystemExit("Blocked by data validation — fix issues above and re-run.")

# --- WARNINGS ---
top_share = regions_with_data.max() / total_rev
if top_share >= 0.25:
    warnings.append(f"WARN [dominant-unit]: Top region is {top_share:.1%} of revenue")

n_holdout_est = len(ranked_regions) - int((1 - HOLDOUT_PCT) * len(ranked_regions))
n_holdout_est = (n_holdout_est // 4) * 4 + len(ranked_regions) % 4
holdout_rev_est = regions_with_data.sort_values(ascending=False).head(n_holdout_est).sum()
active_coverage = (total_rev - holdout_rev_est) / regions_all.sum()
if active_coverage < 0.50:
    warnings.append(f"WARN [post-holdout-coverage]: Active split = {active_coverage:.1%} of total revenue")

days_stale = (today_dt - raw['date'].max().date()).days
if days_stale > 7:
    warnings.append(f"WARN [stale-data]: Most recent data is {days_stale} days old")

analysis_dates = sorted(dat_analysis['date'].unique())
if len(analysis_dates) > 1:
    gaps = [(analysis_dates[i] - analysis_dates[i-1]).days
            for i in range(1, len(analysis_dates))]
    max_gap = max(gaps)
    if max_gap > 7:
        warnings.append(f"WARN [tracking-gap]: Max consecutive gap = {max_gap} days")

if warnings:
    for w in warnings:
        print(f"  {w}")
else:
    print("  All checks passed.\n")

##############################################################################
# STEP 4: BUILD WEEKLY ANALYSIS AND DAILY BOOTSTRAP MATRICES
##############################################################################

print("STEP 4: Building matrices...")

dat_analysis['week'] = dat_analysis['date'].dt.to_period('W').dt.start_time

analysis_weekly = {}
for m in METRICS:
    pivot = (
        dat_analysis
        .groupby(['week', 'region'])[m]
        .sum()
        .unstack(fill_value=0.0)
    )
    for r in ranked_regions:
        if r not in pivot.columns:
            pivot[r] = 0.0
    analysis_weekly[m] = pivot[ranked_regions].sort_index()

bootstrap_daily = {}
for m in METRICS:
    pivot = (
        dat_bootstrap
        .groupby(['date', 'region'])[m]
        .sum()
        .unstack(fill_value=0.0)
    )
    for r in ranked_regions:
        if r not in pivot.columns:
            pivot[r] = 0.0
    bootstrap_daily[m] = pivot[ranked_regions].sort_index()

n_weeks    = len(analysis_weekly[PRIMARY_METRIC])
n_boot_days = len(bootstrap_daily[PRIMARY_METRIC])
print(f"  Analysis weeks: {n_weeks}")
print(f"  Bootstrap days: {n_boot_days}")
print(f"  Regions:        {len(ranked_regions)}\n")

##############################################################################
# STEP 5: RUN 4-GROUP SPLIT OPTIMIZER
##############################################################################

print("STEP 5: Running 4-group split optimizer...\n")

result = optimize_split(
    analysis_weekly=analysis_weekly,
    bootstrap_daily=bootstrap_daily,
    primary_metric=PRIMARY_METRIC,
    unit_ranks=ranked_regions,
    group_names=GROUP_NAMES,
    holdout_pct=HOLDOUT_PCT,
    n_iterations=N_ITERATIONS,
    n_bootstrap_moe=N_BOOTSTRAP_MOE,
    seed=SEED,
)

def fmt_moe(val):
    return f"+-{val*100:.1f}%" if val is not None else "n/a"

print(f"\n  Best RMSE:        {result.best_rmse:.4f}")
print(f"  Second-best RMSE: {result.second_best_rmse:.4f}")
print(f"  Outliers trimmed: {result.outliers_trimmed}")
print(f"  MOE 30d:          {fmt_moe(result.moe['30d'])}")
print(f"  MOE 60d:          {fmt_moe(result.moe['60d'])}")
print(f"  MOE 90d:          {fmt_moe(result.moe['90d'])}")

##############################################################################
# STEP 6: SUMMARISE RESULTS
##############################################################################

print("\nSTEP 6: Summarising results...\n")

assignment = result.best_assignment
region_df = pd.DataFrame([
    {
        'Region':   r,
        'RegionID': int(region_to_id.get(r, 0)),
        'Country':  'US',
        'Group':    assignment.get(r),
        'Revenue':  float(regions_with_data.get(r, 0)),
    }
    for r in ranked_regions
])

assigned = region_df[region_df['Group'].notna()].copy()
summary = (
    assigned.groupby('Group')
    .agg(Regions=('Region', 'count'), Revenue=('Revenue', 'sum'))
    .reset_index()
)
total_assigned_rev = summary['Revenue'].sum()
summary['Revenue_pct'] = summary['Revenue'] / total_assigned_rev * 100

# Reorder to match GROUP_NAMES order
summary['_order'] = summary['Group'].apply(lambda g: GROUP_NAMES.index(g) if g in GROUP_NAMES else 99)
summary = summary.sort_values('_order').drop(columns='_order')

for _, row in summary.iterrows():
    print(f"  {row['Group']}: {int(row['Regions'])} regions  "
          f"${row['Revenue']:>10,.0f}  ({row['Revenue_pct']:.1f}%)")
print(f"\n  Holdout: {region_df['Group'].isna().sum()} regions")

##############################################################################
# STEP 7: VISUALIZATIONS
##############################################################################

print("\nSTEP 7: Generating visualizations...")

group_colors = {
    "Google Only":     "#346ED9",
    "No Advertising":  "#E74C3C",
    "Meta Only":       "#9B59B6",
    "Google & Meta":   "#27AE60",
}

fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)
fig.suptitle(
    f"{CLIENT_NAME} — 4-Group Channel Interaction Split\n"
    f"Best RMSE: {result.best_rmse:.4f}  |  MOE (Google Only vs No Ads): "
    f"30d {fmt_moe(result.moe['30d'])}  60d {fmt_moe(result.moe['60d'])}  90d {fmt_moe(result.moe['90d'])}",
    fontsize=12, fontweight='bold'
)

for ax, m in zip(axes, METRICS):
    df_m = analysis_weekly[m]
    for g in GROUP_NAMES:
        units_in_g = [r for r in ranked_regions if assignment.get(r) == g]
        if not units_in_g:
            continue
        series = df_m[units_in_g].sum(axis=1)
        n_u = len(units_in_g)
        ax.plot(series.index, series / n_u,
                label=f"{g} ({n_u})",
                color=group_colors.get(g, '#888888'), linewidth=1.8)
    ax.set_ylabel(m, fontsize=9)
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

axes[-1].set_xlabel('Week')
axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=2))
plt.xticks(rotation=30)
plt.tight_layout()

plot_path = os.path.join(PLOTS_DIR, f"{run_label}_balance.png")
plt.savefig(plot_path, dpi=150, bbox_inches='tight')
plt.close()
print(f"  Plot saved: {plot_path}")

##############################################################################
# STEP 8: EXPORT CSVs
##############################################################################

split_path = os.path.join(SPLITS_DIR, f"{run_label}_split.csv")
export = region_df[['Country', 'Region', 'RegionID', 'Group', 'Revenue']].copy()
export['Group'] = export['Group'].fillna('Holdout')
export.to_csv(split_path, index=False)
print(f"  Split CSV: {split_path}")

if result.second_best_assignment:
    second_path = os.path.join(SPLITS_DIR, f"{run_label}_split_secondbest.csv")
    export2 = region_df[['Country', 'Region', 'RegionID', 'Revenue']].copy()
    export2['Group'] = [result.second_best_assignment.get(r) or 'Holdout' for r in ranked_regions]
    export2.to_csv(second_path, index=False)
    print(f"  Second-best CSV: {second_path}")

##############################################################################
# STEP 9: WRITE REPORT
##############################################################################

elapsed = (datetime.now() - script_start).total_seconds()

report = f"""{'='*80}
GEO SPLIT REPORT — {CLIENT_NAME.upper()} — 4-GROUP CHANNEL INTERACTION TEST
{'='*80}

Generated:           {script_start.strftime('%Y-%m-%d %H:%M:%S')}
Elapsed:             {elapsed:.0f}s
Algorithm:           A/B Testing Tool spec §5 (4-group extension)

CONFIGURATION
  Primary metric:    {PRIMARY_METRIC}
  Groups:            {' / '.join(GROUP_NAMES)}
  Holdout:           {HOLDOUT_PCT*100:.0f}%
  Min revenue/unit:  $1,000
  Iterations/j:      {N_ITERATIONS}
  MOE bootstrap:     {N_BOOTSTRAP_MOE:,} samples

TEST DESIGN
  MOE compares "Google Only" vs "No Advertising" (primary incrementality pair).
  The optimizer balances all 4 groups simultaneously on RMSE.

DATA WINDOWS
  Analysis:          {analysis_start} -> {today} ({n_weeks} weeks)
  Bootstrap:         {fetch_start} -> {analysis_start} ({n_boot_days} days)

OPTIMIZATION RESULTS
  Best RMSE:         {result.best_rmse:.4f}
  Second-best RMSE:  {result.second_best_rmse:.4f}
  Outliers trimmed:  {result.outliers_trimmed}
  Iterations run:    {result.n_iterations_run:,}

MARGIN OF ERROR (Google Only vs No Advertising)
  30-day test:       {fmt_moe(result.moe['30d'])}
  60-day test:       {fmt_moe(result.moe['60d'])}
  90-day test:       {fmt_moe(result.moe['90d'])}

COMPARISON WITH 2-GROUP OPTION
  2-group (Google only, run 2026-05-07):
    Groups:          Control (21 states) / Test Group 1 (21 states)
    MOE 30d:         +-5.2%   MOE 60d: +-3.5%
    RMSE:            0.1699
    Min recommended: 60 days

  4-group (this run):
    Groups:          {' / '.join(f'{g} ({int(summary[summary["Group"]==g]["Regions"].values[0])} states)' if g in summary["Group"].values else f'{g} (0 states)' for g in GROUP_NAMES)}
    MOE 30d:         {fmt_moe(result.moe['30d'])}   MOE 60d: {fmt_moe(result.moe['60d'])}
    RMSE:            {result.best_rmse:.4f}
    Min recommended: 90 days

WHAT EACH GROUP MEASURES
  Google Only  vs  No Advertising  = Google incrementality
  Meta Only    vs  No Advertising  = Meta incrementality
  Google+Meta  vs  No Advertising  = Combined channel value
  Google+Meta  vs  Google Only     = Meta synergy on top of Google
  Google+Meta  vs  Meta Only       = Google synergy on top of Meta

GROUP ASSIGNMENTS
{'='*80}"""

for g in GROUP_NAMES + [None]:
    label = g if g else 'Holdout'
    if g is not None:
        grp_regions = region_df[region_df['Group'] == g]
    else:
        grp_regions = region_df[region_df['Group'].isna()]
    report += f"\n\n{label} ({len(grp_regions)} regions):"
    for _, row in grp_regions.iterrows():
        report += f"\n  {row['Region']:<30}  ${row['Revenue']:>12,.0f}"

report += f"""

OUTPUT FILES
  Split CSV:         {split_path}
  Plot:              {plot_path}
"""

report_path = os.path.join(REPORTS_DIR, f"{run_label}_report.txt")
with open(report_path, 'w', encoding='utf-8') as fh:
    fh.write(report)
print(f"  Report saved: {report_path}")

##############################################################################
# DONE
##############################################################################

print("\n" + "="*80)
print("COMPLETE")
print("="*80)
print(f"  Elapsed:  {elapsed:.0f}s")
print(f"  RMSE:     {result.best_rmse:.4f}")
print(f"  MOE 30d:  {fmt_moe(result.moe['30d'])}")
print(f"  MOE 60d:  {fmt_moe(result.moe['60d'])}")
print(f"  MOE 90d:  {fmt_moe(result.moe['90d'])}")
print(f"  Report:   {report_path}")
print(f"  Plot:     {plot_path}")
print("="*80 + "\n")
