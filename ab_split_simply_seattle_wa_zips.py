##############################################################################
# METRO CLUSTER SPLIT — SIMPLY SEATTLE, WASHINGTON STATE (Spec Algorithm)
# Three fixes vs the plain city-level run:
#   1. Cities pre-aggregated into metro clusters → Seattle included, not excluded
#   2. MIN_REVENUE raised to $1,000 → removes sparse/noisy small cities
#   3. Fetch window extended to 18 months → enables 90-day MOE bootstrap
# GA4 property: 314888812  |  Dimension: city filtered to WA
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
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from split_optimizer import optimize_split

##############################################################################
# CONFIGURATION
##############################################################################

GA4_PROPERTY_ID = "314888812"
CLIENT_NAME     = "Simply Seattle"
PRIMARY_METRIC  = "totalRevenue"
METRICS         = ["totalRevenue", "sessions", "transactions"]
HOLDOUT_PCT     = 0.10
N_ITERATIONS    = 4000
N_BOOTSTRAP_MOE = 10000
SEED            = 42
MIN_REVENUE     = 1000.0   # per unit (cluster or individual city)
FETCH_MONTHS    = 18       # 12-month analysis + 6-month bootstrap

# Metro clusters — cities are aggregated into one unit before optimization.
# Any city not listed here is treated as its own individual unit.
METRO_CLUSTERS = {
    'Seattle Metro (King County)': [
        'Seattle', 'Bellevue', 'Kirkland', 'Redmond', 'Renton', 'Kent',
        'Federal Way', 'Auburn', 'Tukwila', 'Burien', 'SeaTac', 'Des Moines',
        'Normandy Park', 'Covington', 'Maple Valley', 'Black Diamond',
        'Enumclaw', 'Snoqualmie', 'North Bend', 'Issaquah', 'Mercer Island',
        'Sammamish', 'Kenmore', 'Woodinville', 'Cottage Lake', 'Newcastle',
        'Bothell', 'Shoreline', 'Lake Forest Park', 'Mountlake Terrace',
        'Medina', 'White Center', 'Bryn Mawr-Skyway', 'East Renton Highlands',
        'Union Hill-Novelty Hill', 'Lake Morton-Berrydale',
        'Maple Heights-Lake Desire', 'Mirrormont', 'Hobart',
    ],
    'North Puget Sound (Snohomish Co.)': [
        'Everett', 'Edmonds', 'Lynnwood', 'Marysville', 'Mukilteo',
        'Mill Creek', 'Brier', 'Lake Stevens', 'Arlington', 'Alderwood Manor',
        'Martha Lake', 'Picnic Point', 'Three Lakes', 'Woods Creek',
        'Cathcart', 'Machias', 'Lochsloy', 'Granite Falls', 'Stanwood',
        'Snohomish', 'Monroe', 'Sultan', 'Maltby', 'Lake Goodwin',
        'Lakeland North',
    ],
    'Tacoma Metro (Pierce Co.)': [
        'Tacoma', 'Lakewood', 'South Hill', 'University Place', 'Spanaway',
        'Puyallup', 'Parkland', 'Frederickson', 'Fircrest', 'Graham',
        'Orting', 'Sumner', 'Steilacoom', 'DuPont', 'Elk Plain',
        'Bonney Lake', 'Buckley', 'Eatonville', 'Prairie Ridge', 'Edgewood',
        'Milton', 'Pacific', 'Fife', 'Artondale',
    ],
    'Olympia Metro (Thurston Co.)': [
        'Olympia', 'Lacey', 'Tumwater', 'Yelm', 'Rainier', 'North Yelm',
        'Tenino', 'Rochester', 'Grand Mound',
    ],
    'Spokane Metro': [
        'Spokane', 'Spokane Valley', 'Airway Heights', 'Medical Lake',
        'Cheney', 'Mead', 'Deer Park', 'Liberty Lake', 'Chewelah',
        'Colville', 'Clarkston', 'Clarkston Heights-Vineland',
        'Fairchild Air Force Base',
    ],
    'Tri-Cities (Benton/Franklin Co.)': [
        'Kennewick', 'Richland', 'Pasco', 'West Richland', 'Finley',
        'Prosser', 'Grandview', 'Sunnyside', 'Warden', 'Othello',
        'Connell', 'Mattawa',
    ],
    'Vancouver Metro (Clark Co.)': [
        'Vancouver', 'Battle Ground', 'Ridgefield', 'Washougal', 'Camas',
        'Salmon Creek', 'Felida', 'Hazel Dell', 'Orchards', 'Mill Plain',
        'Mount Vista', 'Woodland', 'Kalama', 'Kelso', 'Longview',
        'Longview Heights', 'La Center', 'Lewisville',
    ],
    'Bellingham / Whatcom Co.': [
        'Bellingham', 'Ferndale', 'Lynden', 'Blaine', 'Everson',
        'Birch Bay', 'Burlington', 'Sedro-Woolley', 'Alger',
    ],
    'Kitsap Peninsula': [
        'Bremerton', 'Silverdale', 'Poulsbo', 'Port Orchard', 'Bainbridge Island',
        'Kingston', 'Belfair', 'Seabeck', 'Tracyton', 'Bangor Base',
    ],
}

SECRETS_DIR  = r"C:\Users\User\Documents\GeoStatbid\.secrets"
CLIENT_SECRETS = os.path.join(
    r"C:\Users\User\Documents\GeoStatbid",
    "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
)
TOKEN_PATH   = os.path.join(SECRETS_DIR, "python_ga4_token.pickle")

OUTPUT_DIR   = r"C:\Users\User\Documents\GeoStatbidPython\SIMPLYSEATTLE"
SPLITS_DIR   = os.path.join(OUTPUT_DIR, "wa_metro_splits")
PLOTS_DIR    = os.path.join(OUTPUT_DIR, "plots")
REPORTS_DIR  = os.path.join(OUTPUT_DIR, "reports")

for d in [SPLITS_DIR, PLOTS_DIR, REPORTS_DIR]:
    os.makedirs(d, exist_ok=True)

script_start = datetime.now()
run_label    = f"simplyseattle-wa-metro-{script_start.strftime('%Y%m%d')}"

# Build reverse lookup: city -> cluster name
city_to_cluster = {}
for cluster, cities in METRO_CLUSTERS.items():
    for city in cities:
        city_to_cluster[city] = cluster

print("\n" + "="*80)
print("METRO CLUSTER SPLIT — SIMPLY SEATTLE, WASHINGTON STATE (Spec Algorithm)")
print("="*80)
print(f"Started: {script_start.strftime('%B %d, %Y %H:%M:%S')}")
print(f"Metro clusters defined: {len(METRO_CLUSTERS)}")
print(f"Min revenue per unit:   ${MIN_REVENUE:,.0f}")
print(f"Fetch window:           {FETCH_MONTHS} months\n")

##############################################################################
# STEP 1: GA4 AUTHENTICATION
##############################################################################

print("STEP 1: Authenticating with GA4...")

SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
creds  = None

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
# STEP 2: FETCH 18 MONTHS OF DAILY CITY DATA (WASHINGTON ONLY)
##############################################################################

print(f"STEP 2: Fetching {FETCH_MONTHS} months of Washington State city data from GA4...")

today          = datetime.now().date() - timedelta(days=1)
fetch_start    = today - relativedelta(months=FETCH_MONTHS)
analysis_start = today - relativedelta(years=1)

response = ga4.run_report(RunReportRequest(
    property=f"properties/{GA4_PROPERTY_ID}",
    dimensions=[Dimension(name="date"), Dimension(name="city")],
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
            field_name="region",
            string_filter=Filter.StringFilter(value="Washington"),
        )
    ),
    limit=250000,
))

rows = []
for row in response.rows:
    rows.append({
        'date':         pd.Timestamp(row.dimension_values[0].value),
        'city':         row.dimension_values[1].value,
        'sessions':     float(row.metric_values[0].value),
        'transactions': float(row.metric_values[1].value),
        'totalRevenue': float(row.metric_values[2].value),
    })

raw = pd.DataFrame(rows)
print(f"  Retrieved {len(raw):,} rows ({fetch_start} -> {today})\n")

##############################################################################
# STEP 3: MAP CITIES TO UNITS (CLUSTER OR INDIVIDUAL)
##############################################################################

print("STEP 3: Mapping cities to metro clusters and filtering...")

raw = raw[~raw['city'].isin(['(not set)', ''])].copy()
raw = raw[raw['city'].notna()].copy()

# Map each city to its cluster name, or keep as-is if no cluster
raw['unit'] = raw['city'].map(lambda c: city_to_cluster.get(c, c))

# Split into analysis and bootstrap windows
dat_analysis  = raw[raw['date'] >= pd.Timestamp(analysis_start)].copy()
dat_bootstrap = raw[raw['date'] <  pd.Timestamp(analysis_start)].copy()

# Rank units by total revenue, apply minimum threshold
unit_revenue = (
    dat_analysis.groupby('unit')['totalRevenue']
    .sum()
    .sort_values(ascending=False)
)
unit_revenue_filtered = unit_revenue[unit_revenue >= MIN_REVENUE]
ranked_units = unit_revenue_filtered.index.tolist()

n_clusters    = sum(1 for u in ranked_units if u in METRO_CLUSTERS)
n_individuals = len(ranked_units) - n_clusters

boot_days = (pd.Timestamp(analysis_start) - pd.Timestamp(fetch_start)).days

print(f"  Metro cluster units:  {n_clusters}")
print(f"  Individual city units: {n_individuals}")
print(f"  Total units:           {len(ranked_units)}")
print(f"  Analysis window:       {analysis_start} -> {today}")
print(f"  Bootstrap window:      {fetch_start} -> {analysis_start} ({boot_days} days)\n")

# Filter data
dat_analysis  = dat_analysis[dat_analysis['unit'].isin(ranked_units)].copy()
dat_bootstrap = dat_bootstrap[dat_bootstrap['unit'].isin(ranked_units)].copy()

total_wa_rev    = unit_revenue.sum()
filtered_rev    = unit_revenue_filtered.sum()
print(f"  Total WA revenue (analysis):   ${total_wa_rev:,.0f}")
print(f"  Revenue in qualifying units:   ${filtered_rev:,.0f} "
      f"({filtered_rev/total_wa_rev*100:.1f}%)\n")

# Show cluster revenues
print("  Cluster revenues:")
for cluster in METRO_CLUSTERS:
    rev = unit_revenue.get(cluster, 0)
    if rev > 0:
        print(f"    {cluster:<40} ${rev:>12,.0f}")
print()

##############################################################################
# STEP 4: BUILD WEEKLY ANALYSIS AND DAILY BOOTSTRAP MATRICES
##############################################################################

print("STEP 4: Building weekly and daily matrices...")

dat_analysis['week'] = dat_analysis['date'].dt.to_period('W').dt.start_time

analysis_weekly = {}
for m in METRICS:
    pivot = (
        dat_analysis
        .groupby(['week', 'unit'])[m]
        .sum()
        .unstack(fill_value=0.0)
    )
    for u in ranked_units:
        if u not in pivot.columns:
            pivot[u] = 0.0
    analysis_weekly[m] = pivot[ranked_units].sort_index()

bootstrap_daily = {}
for m in METRICS:
    pivot = (
        dat_bootstrap
        .groupby(['date', 'unit'])[m]
        .sum()
        .unstack(fill_value=0.0)
    )
    for u in ranked_units:
        if u not in pivot.columns:
            pivot[u] = 0.0
    bootstrap_daily[m] = pivot[ranked_units].sort_index()

n_weeks = len(analysis_weekly[PRIMARY_METRIC])
n_boot  = len(bootstrap_daily[PRIMARY_METRIC])
print(f"  Analysis weeks: {n_weeks}")
print(f"  Bootstrap days: {n_boot}")
print(f"  Units:          {len(ranked_units)}\n")

##############################################################################
# STEP 5: RUN SPLIT OPTIMIZER
##############################################################################

print("STEP 5: Running split optimizer...\n")

result = optimize_split(
    analysis_weekly=analysis_weekly,
    bootstrap_daily=bootstrap_daily,
    primary_metric=PRIMARY_METRIC,
    unit_ranks=ranked_units,
    group_names=['Control Group', 'Test Group 1'],
    holdout_pct=HOLDOUT_PCT,
    n_iterations=N_ITERATIONS,
    n_bootstrap_moe=N_BOOTSTRAP_MOE,
    seed=SEED,
)

def fmt_moe(val):
    return f"±{val*100:.1f}%" if val is not None else "n/a"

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
unit_df = pd.DataFrame([
    {
        'Unit':    u,
        'Type':    'Metro Cluster' if u in METRO_CLUSTERS else 'City',
        'Group':   assignment.get(u),
        'Revenue': float(unit_revenue_filtered.get(u, 0)),
    }
    for u in ranked_units
])

assigned = unit_df[unit_df['Group'].notna()].copy()
summary = (
    assigned.groupby('Group')
    .agg(Units=('Unit', 'count'), Revenue=('Revenue', 'sum'))
    .reset_index()
)
total_rev = summary['Revenue'].sum()
summary['Revenue_pct'] = summary['Revenue'] / total_rev * 100

print(summary[['Group', 'Units', 'Revenue', 'Revenue_pct']].to_string(index=False))
print(f"\n  Holdout/excluded: {unit_df['Group'].isna().sum()} units")

##############################################################################
# STEP 7: VISUALIZATION
##############################################################################

print("\nSTEP 7: Generating visualizations...")

fig, axes = plt.subplots(3, 1, figsize=(13, 12), sharex=True)
fig.suptitle(
    f'{CLIENT_NAME} — WA Metro Cluster Split (Spec Algorithm)\n'
    f'Best RMSE: {result.best_rmse:.4f}  |  '
    f'MOE 30d: {fmt_moe(result.moe["30d"])}  '
    f'60d: {fmt_moe(result.moe["60d"])}  '
    f'90d: {fmt_moe(result.moe["90d"])}',
    fontsize=12, fontweight='bold'
)

group_colors = {'Control Group': '#2ecc71', 'Test Group 1': '#e74c3c'}

for ax, m in zip(axes, METRICS):
    df_m = analysis_weekly[m]
    for g in ['Control Group', 'Test Group 1']:
        units_in_g = [u for u in ranked_units if assignment.get(u) == g]
        if not units_in_g:
            continue
        series = df_m[units_in_g].sum(axis=1)
        n_u = len(units_in_g)
        ax.plot(series.index, series,
                label=f'{g} ({n_u} units)',
                color=group_colors[g], linewidth=1.8)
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
# STEP 8: EXPORT CSVs
##############################################################################

# Expand clusters back to individual cities for Google Ads use
cluster_to_cities = {v: k for k, v in city_to_cluster.items()}

city_rows = []
for _, row in unit_df.iterrows():
    grp = row['Group'] if pd.notna(row['Group']) else 'Holdout'
    if row['Unit'] in METRO_CLUSTERS:
        for city in METRO_CLUSTERS[row['Unit']]:
            city_rows.append({'State': 'WA', 'City': city,
                              'MetroCluster': row['Unit'], 'Group': grp,
                              'ClusterRevenue': row['Revenue']})
    else:
        city_rows.append({'State': 'WA', 'City': row['Unit'],
                         'MetroCluster': '', 'Group': grp,
                         'ClusterRevenue': row['Revenue']})

city_export = pd.DataFrame(city_rows)
split_path  = os.path.join(SPLITS_DIR, f"{run_label}_split.csv")
city_export.to_csv(split_path, index=False)
print(f"  Split CSV saved: {split_path}")

# Unit-level summary CSV
unit_path = os.path.join(SPLITS_DIR, f"{run_label}_units.csv")
unit_df['Group'] = unit_df['Group'].fillna('Holdout')
unit_df.to_csv(unit_path, index=False)
print(f"  Units CSV saved: {unit_path}")

if result.second_best_assignment:
    second_path = os.path.join(SPLITS_DIR, f"{run_label}_units_secondbest.csv")
    unit_df2 = unit_df[['Unit', 'Type', 'Revenue']].copy()
    unit_df2['Group'] = [
        result.second_best_assignment.get(u) or 'Holdout' for u in ranked_units
    ]
    unit_df2.to_csv(second_path, index=False)
    print(f"  Second-best CSV: {second_path}")

##############################################################################
# STEP 9: WRITE REPORT
##############################################################################

elapsed = (datetime.now() - script_start).total_seconds()

report_lines = [
    "="*80,
    f"METRO CLUSTER SPLIT REPORT — {CLIENT_NAME.upper()}, WASHINGTON STATE",
    "="*80,
    "",
    f"Generated:           {script_start.strftime('%Y-%m-%d %H:%M:%S')}",
    f"Elapsed:             {elapsed:.0f}s",
    f"Algorithm:           A/B Testing Tool spec §5",
    "",
    "CONFIGURATION",
    f"  Primary metric:    {PRIMARY_METRIC}",
    f"  Holdout:           {HOLDOUT_PCT*100:.0f}%",
    f"  Min revenue/unit:  ${MIN_REVENUE:,.0f}",
    f"  Fetch window:      {FETCH_MONTHS} months",
    f"  Iterations/j:      {N_ITERATIONS}",
    f"  MOE bootstrap:     {N_BOOTSTRAP_MOE:,} samples",
    "",
    "DATA WINDOWS",
    f"  Analysis:          {analysis_start} -> {today} ({n_weeks} weeks)",
    f"  Bootstrap:         {fetch_start} -> {analysis_start} ({n_boot} days)",
    "",
    "CLUSTER REVENUES",
    "="*80,
]
for cluster in METRO_CLUSTERS:
    rev = unit_revenue.get(cluster, 0)
    grp = assignment.get(cluster, 'Holdout') or 'Holdout'
    report_lines.append(f"  {cluster:<45} ${rev:>12,.0f}  -> {grp}")

report_lines += [
    "",
    "OPTIMIZATION RESULTS",
    f"  Best RMSE:         {result.best_rmse:.4f}",
    f"  Second-best RMSE:  {result.second_best_rmse:.4f}",
    f"  Outliers trimmed:  {result.outliers_trimmed}",
    f"  Iterations run:    {result.n_iterations_run:,}",
    "",
    "MARGIN OF ERROR (totalRevenue)",
    f"  30-day test:       {fmt_moe(result.moe['30d'])}",
    f"  60-day test:       {fmt_moe(result.moe['60d'])}",
    f"  90-day test:       {fmt_moe(result.moe['90d'])}",
    "",
    "GROUP BREAKDOWN",
    "="*80,
]

for _, row in summary.iterrows():
    report_lines.append(
        f"  {row['Group']}: {int(row['Units'])} units, "
        f"${row['Revenue']:,.0f} ({row['Revenue_pct']:.1f}%)"
    )
report_lines.append(f"  Holdout: {unit_df['Group'].eq('Holdout').sum()} units")

for g in ['Control Group', 'Test Group 1', 'Holdout']:
    units_in_g = unit_df[unit_df['Group'] == g]
    report_lines.append(f"\n{g} ({len(units_in_g)} units):")
    for _, row in units_in_g.iterrows():
        tag = '[CLUSTER]' if row['Type'] == 'Metro Cluster' else '         '
        report_lines.append(f"  {tag} {row['Unit']:<45} ${row['Revenue']:>12,.0f}")

report_lines += ["", "OUTPUT FILES",
    f"  City-level CSV:    {split_path}",
    f"  Unit CSV:          {unit_path}",
    f"  Plot:              {plot_path}",
]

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
print(f"  Units: {n_clusters} clusters + {n_individuals} individual cities")
print(f"  Best RMSE:  {result.best_rmse:.4f}")
print(f"  MOE 30d:    {fmt_moe(result.moe['30d'])}")
print(f"  MOE 60d:    {fmt_moe(result.moe['60d'])}")
print(f"  MOE 90d:    {fmt_moe(result.moe['90d'])}")
print(f"  Elapsed:    {elapsed:.0f}s")
print("="*80 + "\n")
