##############################################################################
# GEO SPLIT GENERATION — SIMPLY SEATTLE (Spec Algorithm)
# Implements A/B Testing Tool spec §5 via split_optimizer.py
# GA4 property: 314888812  |  Geo: US regions (state-level)
# Metrics: totalRevenue (primary), sessions, transactions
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
TEST_NAME         = "Geo Split"
PRIMARY_METRIC    = "totalRevenue"
METRICS           = ["totalRevenue", "sessions", "transactions"]
HOLDOUT_PCT       = 0.10
N_ITERATIONS      = 4000   # per j-level, 4 levels = 16,000 total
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
run_label = f"simplyseattle-geo-{script_start.strftime('%Y%m%d')}"

print("\n" + "="*80)
print("GEO SPLIT GENERATION — SIMPLY SEATTLE (Spec Algorithm)")
print("="*80)
print(f"Started: {script_start.strftime('%B %d, %Y %H:%M:%S')}\n")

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
# STEP 2: FETCH 15 MONTHS OF DAILY GEO DATA
##############################################################################

print("STEP 2: Fetching 15 months of regional data from GA4...")

today = datetime.now().date() - timedelta(days=1)
fetch_start = today - relativedelta(months=15)
analysis_start = today - relativedelta(years=1)  # 12-month analysis window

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
print(f"  Retrieved {len(raw):,} rows "
      f"({fetch_start} → {today})\n")

##############################################################################
# STEP 3: CLEAN AND JOIN GEO REFERENCE
##############################################################################

print("STEP 3: Cleaning data and joining geo reference...")

georef = pd.read_csv(GEOREF_PATH)
region_to_id = dict(zip(georef['Name'], georef['ID']))

raw['regionId'] = raw['region'].map(region_to_id)
raw = raw.dropna(subset=['regionId']).copy()
raw = raw[raw['region'] != '(not set)'].copy()

# Split into 12-month analysis window and bootstrap period
dat_analysis = raw[raw['date'] >= pd.Timestamp(analysis_start)].copy()
dat_bootstrap = raw[raw['date'] < pd.Timestamp(analysis_start)].copy()

regions_with_data = (
    dat_analysis.groupby('region')['totalRevenue']
    .sum()
    .sort_values(ascending=False)
)
print(f"  Regions in analysis window: {len(regions_with_data)}")
print(f"  Analysis window:  {analysis_start} → {today}")
print(f"  Bootstrap window: {fetch_start} → {analysis_start - timedelta(days=1)}")
print(f"  Bootstrap days:   {(pd.Timestamp(analysis_start) - pd.Timestamp(fetch_start)).days}\n")

##############################################################################
# STEP 4: BUILD WEEKLY ANALYSIS DATA AND DAILY BOOTSTRAP DATA
##############################################################################

print("STEP 4: Building weekly analysis matrices and daily bootstrap matrices...")

# Rank regions by total primary metric in analysis window
ranked_regions = regions_with_data.index.tolist()  # sorted DESC already

# Weekly pivot per metric (analysis window)
dat_analysis['week'] = dat_analysis['date'].dt.to_period('W').dt.start_time

analysis_weekly = {}
for m in METRICS:
    pivot = (
        dat_analysis
        .groupby(['week', 'region'])[m]
        .sum()
        .unstack(fill_value=0.0)
    )
    # Ensure all ranked regions are present
    for r in ranked_regions:
        if r not in pivot.columns:
            pivot[r] = 0.0
    analysis_weekly[m] = pivot[ranked_regions].sort_index()

# Daily pivot per metric (bootstrap window)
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

n_weeks = len(analysis_weekly[PRIMARY_METRIC])
n_boot_days = len(bootstrap_daily[PRIMARY_METRIC])
print(f"  Analysis weeks: {n_weeks}")
print(f"  Bootstrap days: {n_boot_days}")
print(f"  Regions:        {len(ranked_regions)}\n")

##############################################################################
# STEP 5: RUN SPLIT OPTIMIZER
##############################################################################

print("STEP 5: Running split optimizer (this may take a few minutes)...\n")

result = optimize_split(
    analysis_weekly=analysis_weekly,
    bootstrap_daily=bootstrap_daily,
    primary_metric=PRIMARY_METRIC,
    unit_ranks=ranked_regions,
    group_names=['Control Group', 'Test Group 1'],
    holdout_pct=HOLDOUT_PCT,
    n_iterations=N_ITERATIONS,
    n_bootstrap_moe=N_BOOTSTRAP_MOE,
    seed=SEED,
)

print(f"\n  Best RMSE:        {result.best_rmse:.4f}")
print(f"  Second-best RMSE: {result.second_best_rmse:.4f}")
print(f"  Outliers trimmed: {result.outliers_trimmed}")
print(f"  MOE 30d:  ±{result.moe['30d']*100:.1f}%" if result.moe['30d'] else "  MOE 30d:  n/a")
print(f"  MOE 60d:  ±{result.moe['60d']*100:.1f}%" if result.moe['60d'] else "  MOE 60d:  n/a")
print(f"  MOE 90d:  ±{result.moe['90d']*100:.1f}%" if result.moe['90d'] else "  MOE 90d:  n/a")

##############################################################################
# STEP 6: SUMMARISE RESULTS
##############################################################################

print("\nSTEP 6: Summarising results...\n")

assignment = result.best_assignment
region_df = pd.DataFrame([
    {
        'Region':  r,
        'RegionID': int(region_to_id.get(r, 0)),
        'Country': 'US',
        'Group':   assignment.get(r),
        'Revenue': float(regions_with_data.get(r, 0)),
    }
    for r in ranked_regions
])

assigned = region_df[region_df['Group'].notna()].copy()
summary = (
    assigned.groupby('Group')
    .agg(Regions=('Region', 'count'), Revenue=('Revenue', 'sum'))
    .reset_index()
)

total_rev = summary['Revenue'].sum()
summary['Revenue_pct'] = summary['Revenue'] / total_rev * 100

print(summary[['Group', 'Regions', 'Revenue', 'Revenue_pct']].to_string(index=False))
print(f"\n  Holdout/excluded: {region_df['Group'].isna().sum()} regions")

##############################################################################
# STEP 7: GENERATE VISUALIZATIONS
##############################################################################

print("\nSTEP 7: Generating visualizations...")

# Weekly time series per group
fig, axes = plt.subplots(3, 1, figsize=(13, 12), sharex=True)
fig.suptitle(
    f'{CLIENT_NAME} — Geo Split Balance (Spec Algorithm)\nBest RMSE: {result.best_rmse:.4f}',
    fontsize=13, fontweight='bold'
)

group_colors = {'Control Group': '#2ecc71', 'Test Group 1': '#e74c3c'}

for ax, m in zip(axes, METRICS):
    df_m = analysis_weekly[m]
    for g in ['Control Group', 'Test Group 1']:
        units_in_g = [r for r in ranked_regions if assignment.get(r) == g]
        if not units_in_g:
            continue
        series = df_m[units_in_g].sum(axis=1)
        n_units = len(units_in_g)
        ax.plot(series.index, series / n_units,
                label=f'{g} ({n_units} regions)',
                color=group_colors[g], linewidth=1.5)
    ax.set_ylabel(m, fontsize=10)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

axes[-1].set_xlabel('Week', fontsize=10)
axes[-1].xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
axes[-1].xaxis.set_major_locator(mdates.MonthLocator(interval=2))
plt.xticks(rotation=30)
plt.tight_layout()

plot_path = os.path.join(PLOTS_DIR, f"{run_label}_balance.png")
plt.savefig(plot_path, dpi=150, bbox_inches='tight')
plt.close()
print(f"  Plot saved: {plot_path}")

##############################################################################
# STEP 8: EXPORT SPLIT CSV
##############################################################################

split_path = os.path.join(SPLITS_DIR, f"{run_label}_split.csv")
export = region_df[['Country', 'Region', 'RegionID', 'Group', 'Revenue']].copy()
export['Group'] = export['Group'].fillna('Holdout')
export.to_csv(split_path, index=False)
print(f"  Split CSV saved: {split_path}")

# Second-best split CSV for re-roll
if result.second_best_assignment:
    second_path = os.path.join(SPLITS_DIR, f"{run_label}_split_secondbest.csv")
    export2 = region_df[['Country', 'Region', 'RegionID', 'Revenue']].copy()
    export2['Group'] = [
        result.second_best_assignment.get(r) or 'Holdout'
        for r in ranked_regions
    ]
    export2.to_csv(second_path, index=False)
    print(f"  Second-best CSV: {second_path}")

##############################################################################
# STEP 9: WRITE REPORT
##############################################################################

elapsed = (datetime.now() - script_start).total_seconds()

def fmt_moe(val):
    return f"±{val*100:.1f}%" if val is not None else "n/a (insufficient bootstrap data)"

report_lines = [
    "="*80,
    f"GEO SPLIT REPORT — {CLIENT_NAME.upper()} (Spec Algorithm)",
    "="*80,
    "",
    f"Generated:           {script_start.strftime('%Y-%m-%d %H:%M:%S')}",
    f"Elapsed:             {elapsed:.0f}s",
    f"GA4 Property:        {GA4_PROPERTY_ID}",
    f"Algorithm:           A/B Testing Tool spec §5",
    "",
    "CONFIGURATION",
    f"  Primary metric:    {PRIMARY_METRIC}",
    f"  All metrics:       {', '.join(METRICS)}",
    f"  Holdout:           {HOLDOUT_PCT*100:.0f}%",
    f"  Iterations/j:      {N_ITERATIONS}",
    f"  MOE bootstrap:     {N_BOOTSTRAP_MOE:,} samples",
    f"  Seed:              {SEED}",
    "",
    "DATA WINDOWS",
    f"  Analysis:          {analysis_start} → {today} ({n_weeks} weeks)",
    f"  Bootstrap:         {fetch_start} → {analysis_start} ({n_boot_days} days)",
    "",
    "OPTIMIZATION RESULTS",
    f"  Best RMSE:         {result.best_rmse:.4f}",
    f"  Second-best RMSE:  {result.second_best_rmse:.4f}",
    f"  Outliers trimmed:  {result.outliers_trimmed}",
    f"  Iterations run:    {result.n_iterations_run:,}",
    "",
    "MARGIN OF ERROR (primary metric: totalRevenue)",
    f"  30-day test:       {fmt_moe(result.moe['30d'])}",
    f"  60-day test:       {fmt_moe(result.moe['60d'])}",
    f"  90-day test:       {fmt_moe(result.moe['90d'])}",
    "",
    "GROUP BREAKDOWN (12-month analysis window)",
    "="*80,
]

for _, row in summary.iterrows():
    report_lines.append(
        f"  {row['Group']}: {int(row['Regions'])} regions, "
        f"${row['Revenue']:,.0f} ({row['Revenue_pct']:.1f}% of assigned revenue)"
    )

report_lines += [
    f"  Holdout/excluded:  {region_df['Group'].isna().sum()} regions",
    "",
    "REGION ASSIGNMENTS",
    "="*80,
]

for g in ['Control Group', 'Test Group 1', None]:
    label = g if g else 'Holdout'
    regions_in_g = region_df[region_df['Group'] == g]['Region'].tolist()
    if g is None:
        regions_in_g = region_df[region_df['Group'].isna()]['Region'].tolist()
    report_lines.append(f"\n{label} ({len(regions_in_g)} regions):")
    for r in regions_in_g:
        rev = regions_with_data.get(r, 0)
        report_lines.append(f"  {r:<30}  ${rev:>12,.0f}")

report_lines += [
    "",
    "OUTPUT FILES",
    f"  Split CSV:         {split_path}",
    f"  Plot:              {plot_path}",
]
if result.second_best_assignment:
    report_lines.append(f"  Second-best CSV:   {second_path}")

report_path = os.path.join(REPORTS_DIR, f"{run_label}_report.txt")
with open(report_path, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(report_lines) + '\n')

print(f"  Report saved: {report_path}")

##############################################################################
# DONE
##############################################################################

print("\n" + "="*80)
print("COMPLETE")
print("="*80)
print(f"  Best RMSE:    {result.best_rmse:.4f}")
print(f"  MOE 30d:      {fmt_moe(result.moe['30d'])}")
print(f"  MOE 60d:      {fmt_moe(result.moe['60d'])}")
print(f"  MOE 90d:      {fmt_moe(result.moe['90d'])}")
print(f"  Elapsed:      {elapsed:.0f}s")
print("="*80 + "\n")
