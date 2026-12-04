##############################################################################
# PRODUCT CATALOG SPLIT — SIMPLY SEATTLE (Spec Algorithm) v2
# Adds itemId dimension from GA4 and supports two split modes:
#   SPLIT_UNIT = 'itemName'  → split by product name, export includes itemIds
#   SPLIT_UNIT = 'itemId'    → split by variant/SKU, export includes itemName
# GA4 property: 314888812
# Metrics: itemRevenue (primary), itemsPurchased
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
    DateRange, Dimension, Metric, RunReportRequest
)
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

from split_optimizer import optimize_split

##############################################################################
# CONFIGURATION
##############################################################################

GA4_PROPERTY_ID = "314888812"
CLIENT_NAME     = "Simply Seattle"
PRIMARY_METRIC  = "itemRevenue"
METRICS         = ["itemRevenue", "itemsPurchased"]
HOLDOUT_PCT     = 0.10
N_ITERATIONS    = 4000
N_BOOTSTRAP_MOE = 10000
SEED            = 42
FETCH_MONTHS    = 18       # 12-month analysis + 6-month bootstrap
MIN_REVENUE     = 500.0    # exclude units with < $500 revenue over 12 months

# ── Split mode ────────────────────────────────────────────────────────────────
# 'itemName' → split on product display name, export includes all associated itemIds
# 'itemId'   → split on individual SKU/variant, export includes display name
SPLIT_UNIT = 'itemName'

INVALID_NAMES   = {'(not set)', '', 'uncategorized', 'Uncategorized', None}
INVALID_IDS     = {'(not set)', '', None}

SECRETS_DIR    = r"C:\Users\User\Documents\GeoStatbid\.secrets"
CLIENT_SECRETS = os.path.join(
    r"C:\Users\User\Documents\GeoStatbid",
    "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
)
TOKEN_PATH     = os.path.join(SECRETS_DIR, "python_ga4_token.pickle")

OUTPUT_DIR     = r"C:\Users\User\Documents\GeoStatbidPython\SIMPLYSEATTLE"
SPLITS_DIR     = os.path.join(OUTPUT_DIR, "product_splits")
PLOTS_DIR      = os.path.join(OUTPUT_DIR, "plots")
REPORTS_DIR    = os.path.join(OUTPUT_DIR, "reports")

for d in [SPLITS_DIR, PLOTS_DIR, REPORTS_DIR]:
    os.makedirs(d, exist_ok=True)

if SPLIT_UNIT not in ('itemName', 'itemId'):
    raise ValueError(f"SPLIT_UNIT must be 'itemName' or 'itemId', got '{SPLIT_UNIT}'")

script_start = datetime.now()
run_label    = f"simplyseattle-products-{SPLIT_UNIT.lower()}-{script_start.strftime('%Y%m%d')}"

print("\n" + "="*80)
print(f"PRODUCT CATALOG SPLIT — SIMPLY SEATTLE (Spec Algorithm) v2")
print(f"Split mode: {SPLIT_UNIT}")
print("="*80)
print(f"Started: {script_start.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: AUTHENTICATE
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
# STEP 2: FETCH 18 MONTHS OF DAILY PRODUCT DATA (with itemId + itemName)
##############################################################################

print(f"STEP 2: Fetching {FETCH_MONTHS} months of product-level data from GA4...")

today          = datetime.now().date() - timedelta(days=1)
fetch_start    = today - relativedelta(months=FETCH_MONTHS)
analysis_start = today - relativedelta(years=1)

all_rows = []
offset   = 0
limit    = 250000

while True:
    response = ga4.run_report(RunReportRequest(
        property=f"properties/{GA4_PROPERTY_ID}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="itemId"),
            Dimension(name="itemName"),
        ],
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased"),
        ],
        date_ranges=[DateRange(
            start_date=fetch_start.strftime("%Y-%m-%d"),
            end_date=today.strftime("%Y-%m-%d"),
        )],
        limit=limit,
        offset=offset,
    ))

    for row in response.rows:
        all_rows.append({
            'date':           pd.Timestamp(row.dimension_values[0].value),
            'itemId':         row.dimension_values[1].value,
            'itemName':       row.dimension_values[2].value,
            'itemRevenue':    float(row.metric_values[0].value),
            'itemsPurchased': float(row.metric_values[1].value),
        })

    total_rows = response.row_count
    offset    += len(response.rows)
    if offset >= total_rows or len(response.rows) == 0:
        break
    print(f"  Fetched {offset:,} / {total_rows:,} rows...")

raw = pd.DataFrame(all_rows)
print(f"  Retrieved {len(raw):,} rows ({fetch_start} -> {today})\n")

##############################################################################
# STEP 3: CLEAN AND FILTER
##############################################################################

print("STEP 3: Cleaning and filtering...")

# Compute itemId population rate before any filtering (used for validation below)
total_rev_raw = raw[raw['date'] >= pd.Timestamp(analysis_start)]['itemRevenue'].sum()
valid_id_mask = raw['itemId'].notna() & ~raw['itemId'].isin(INVALID_IDS)
total_rev_with_valid_id = (
    raw[valid_id_mask & (raw['date'] >= pd.Timestamp(analysis_start))]['itemRevenue'].sum()
)
itemid_coverage = total_rev_with_valid_id / total_rev_raw if total_rev_raw > 0 else 1.0

# ── Mode: itemName split ──────────────────────────────────────────────────────
if SPLIT_UNIT == 'itemName':
    raw = raw[~raw['itemName'].isin(INVALID_NAMES)].copy()
    raw = raw[raw['itemName'].notna()].copy()
    raw['itemName'] = raw['itemName'].str.strip()
    raw = raw[raw['itemName'] != ''].copy()

    # Map each product name → all itemIds observed with it
    valid_ids = raw[valid_id_mask & raw['itemName'].isin(
        raw[~raw['itemName'].isin(INVALID_NAMES)]['itemName'].unique()
    )]
    itemid_map = (
        valid_ids.groupby('itemName')['itemId']
        .apply(lambda s: sorted(set(s)))
        .to_dict()
    )

    UNIT_COL = 'itemName'
    dat_analysis  = raw[raw['date'] >= pd.Timestamp(analysis_start)].copy()
    dat_bootstrap = raw[raw['date'] <  pd.Timestamp(analysis_start)].copy()
    product_revenue = (
        dat_analysis.groupby('itemName')['itemRevenue']
        .sum()
        .sort_values(ascending=False)
    )

# ── Mode: itemId split ────────────────────────────────────────────────────────
else:
    raw = raw[valid_id_mask].copy()  # keep only rows with valid itemId
    raw['itemId'] = raw['itemId'].str.strip()
    raw = raw[raw['itemId'] != ''].copy()
    raw['itemName'] = raw['itemName'].fillna('(unknown)')
    raw['itemName'] = raw['itemName'].str.strip()

    # Map each itemId → most common display name
    itemname_map = (
        raw.groupby('itemId')['itemName']
        .agg(lambda x: x.mode()[0])
        .to_dict()
    )

    UNIT_COL = 'itemId'
    dat_analysis  = raw[raw['date'] >= pd.Timestamp(analysis_start)].copy()
    dat_bootstrap = raw[raw['date'] <  pd.Timestamp(analysis_start)].copy()
    product_revenue = (
        dat_analysis.groupby('itemId')['itemRevenue']
        .sum()
        .sort_values(ascending=False)
    )

product_revenue_filtered = product_revenue[product_revenue >= MIN_REVENUE]
ranked_products = product_revenue_filtered.index.tolist()

boot_days = (pd.Timestamp(analysis_start) - pd.Timestamp(fetch_start)).days

unit_label = "products" if SPLIT_UNIT == 'itemName' else "variants (itemIds)"
print(f"  Total {unit_label} with any data:   {len(product_revenue)}")
print(f"  {unit_label.capitalize()} above ${MIN_REVENUE:.0f} threshold:  {len(ranked_products)}")
print(f"  Analysis window:  {analysis_start} -> {today}")
print(f"  Bootstrap window: {fetch_start} -> {analysis_start} ({boot_days} days)\n")

dat_analysis  = dat_analysis[dat_analysis[UNIT_COL].isin(ranked_products)].copy()
dat_bootstrap = dat_bootstrap[dat_bootstrap[UNIT_COL].isin(ranked_products)].copy()

total_rev    = product_revenue.sum()
filtered_rev = product_revenue_filtered.sum()
print(f"  Total revenue (analysis):           ${total_rev:,.0f}")
print(f"  Revenue in qualifying {unit_label}:  ${filtered_rev:,.0f} "
      f"({filtered_rev/total_rev*100:.1f}%)\n")

print(f"  Top 10 by revenue:")
for name, rev in product_revenue_filtered.head(10).items():
    display = name
    if SPLIT_UNIT == 'itemId':
        display = f"{name}  [{itemname_map.get(name, '')[:35]}]"
    print(f"    {display[:65]:<65}  ${rev:>10,.0f}")
print()

##############################################################################
# STEP 3.5: DATA VALIDATION (Spec §5)
##############################################################################

print("STEP 3.5: Running data validation checks (spec §5)...\n")

blocking_issues = []
warnings = []

# ── Blocking: minimum history ─────────────────────────────────────────────────
MIN_HISTORY_DAYS = 90
if boot_days < MIN_HISTORY_DAYS:
    blocking_issues.append(
        f"BLOCK [min-history]: Bootstrap window = {boot_days}d (need ≥{MIN_HISTORY_DAYS}d). "
        f"MOE estimates will be unreliable."
    )
analysis_days_count = (today - analysis_start).days
if analysis_days_count < MIN_HISTORY_DAYS:
    blocking_issues.append(
        f"BLOCK [min-history]: Analysis window = {analysis_days_count}d (need ≥{MIN_HISTORY_DAYS}d)."
    )

# ── Blocking: minimum unit count ─────────────────────────────────────────────
MIN_UNITS = 10
if len(ranked_products) < MIN_UNITS:
    blocking_issues.append(
        f"BLOCK [min-units]: Only {len(ranked_products)} {unit_label} above ${MIN_REVENUE:.0f} "
        f"(need ≥{MIN_UNITS}). Split would not be meaningful."
    )

# ── Blocking: revenue too low ────────────────────────────────────────────────
MIN_TOTAL_REVENUE = 1_000
if filtered_rev < MIN_TOTAL_REVENUE:
    blocking_issues.append(
        f"BLOCK [min-revenue]: Qualifying revenue = ${filtered_rev:,.0f} "
        f"(need ≥${MIN_TOTAL_REVENUE:,.0f})."
    )

# ── Warning: dominant unit ≥25% ───────────────────────────────────────────────
top_product_share = 0.0
if len(product_revenue_filtered) > 0:
    top_unit_key   = product_revenue_filtered.idxmax()
    top_unit_rev   = product_revenue_filtered.max()
    top_product_share = top_unit_rev / filtered_rev if filtered_rev > 0 else 0
    if top_product_share >= 0.25:
        top_display = top_unit_key
        if SPLIT_UNIT == 'itemId':
            top_display = f"{top_unit_key} [{itemname_map.get(top_unit_key, '')[:35]}]"
        warnings.append(
            f"WARN [dominant-unit]: '{top_display[:55]}' = "
            f"{top_product_share*100:.1f}% of qualifying revenue "
            f"(${top_unit_rev:,.0f}). May distort balance — consider excluding it."
        )

# ── Warning: post-holdout coverage <50% ──────────────────────────────────────
n_holdout_est   = len(ranked_products) - int((1 - HOLDOUT_PCT) * len(ranked_products))
holdout_rev_est = product_revenue_filtered.tail(n_holdout_est).sum() if n_holdout_est > 0 else 0
active_rev_est  = filtered_rev - holdout_rev_est
active_coverage = active_rev_est / total_rev if total_rev > 0 else 0
if active_coverage < 0.50:
    warnings.append(
        f"WARN [post-holdout-coverage]: Active split covers only "
        f"{active_coverage*100:.1f}% of total revenue "
        f"(${active_rev_est:,.0f} of ${total_rev:,.0f}). "
        f"Holdout may be absorbing too much revenue."
    )

# ── Warning: stale data >7 days ───────────────────────────────────────────────
last_data_date = raw['date'].max().date() if len(raw) > 0 else None
days_stale = 0
if last_data_date is not None:
    days_stale = (today - last_data_date).days
    if days_stale > 7:
        warnings.append(
            f"WARN [stale-data]: Most recent data is {days_stale} days old ({last_data_date}). "
            f"Consider re-fetching before finalising the split."
        )

# ── Warning: tracking gap >7 days ────────────────────────────────────────────
max_gap_days = 0
gap_window   = (None, None)
if len(dat_analysis) > 0:
    analysis_dates = sorted(dat_analysis['date'].dt.date.unique())
    for _i in range(1, len(analysis_dates)):
        _g = (analysis_dates[_i] - analysis_dates[_i - 1]).days
        if _g > max_gap_days:
            max_gap_days = _g
            gap_window   = (analysis_dates[_i - 1], analysis_dates[_i])
    if max_gap_days > 7:
        warnings.append(
            f"WARN [tracking-gap]: {max_gap_days}-day gap in analysis data "
            f"({gap_window[0]} → {gap_window[1]}). Possible GA4 tracking disruption."
        )

# ── Warning: itemId coverage <80% (actual itemId validity check) ──────────────
if itemid_coverage < 0.80:
    warnings.append(
        f"WARN [itemid-coverage]: Only {itemid_coverage*100:.1f}% of analysis revenue "
        f"has a valid itemId (${total_rev_with_valid_id:,.0f} of ${total_rev_raw:,.0f}). "
        f"GA4 item tracking may be incomplete."
    )

# ── Print results ─────────────────────────────────────────────────────────────
if blocking_issues:
    print("  BLOCKING ISSUES — cannot proceed:\n")
    for issue in blocking_issues:
        print(f"     * {issue}")
    print()
    raise SystemExit("Blocked by data validation — fix issues above and re-run.")

if warnings:
    print("  WARNINGS:\n")
    for w in warnings:
        print(f"     * {w}")
    print()
else:
    print("  All validation checks passed.\n")

validation_summary = {
    'blocking_issues': blocking_issues,
    'warnings':        warnings,
    'analysis_days':   analysis_days_count,
    'boot_days':       boot_days,
    'top_product_share': top_product_share,
    'active_coverage':   active_coverage,
    'itemid_coverage':   itemid_coverage,
    'days_stale':        days_stale,
    'max_gap_days':      max_gap_days,
}

##############################################################################
# STEP 4: BUILD WEEKLY ANALYSIS AND DAILY BOOTSTRAP MATRICES
##############################################################################

print("STEP 4: Building weekly and daily matrices...")

dat_analysis['week'] = dat_analysis['date'].dt.to_period('W').dt.start_time

analysis_weekly = {}
for m in METRICS:
    pivot = (
        dat_analysis
        .groupby(['week', UNIT_COL])[m]
        .sum()
        .unstack(fill_value=0.0)
        .reindex(columns=ranked_products, fill_value=0.0)
    )
    analysis_weekly[m] = pivot.sort_index()

bootstrap_daily = {}
for m in METRICS:
    pivot = (
        dat_bootstrap
        .groupby(['date', UNIT_COL])[m]
        .sum()
        .unstack(fill_value=0.0)
        .reindex(columns=ranked_products, fill_value=0.0)
    )
    bootstrap_daily[m] = pivot.sort_index()

n_weeks = len(analysis_weekly[PRIMARY_METRIC])
n_boot  = len(bootstrap_daily[PRIMARY_METRIC])
print(f"  Analysis weeks: {n_weeks}")
print(f"  Bootstrap days: {n_boot}")
print(f"  Units:          {len(ranked_products)}\n")

##############################################################################
# STEP 5: RUN SPLIT OPTIMIZER
##############################################################################

print("STEP 5: Running split optimizer...\n")

result = optimize_split(
    analysis_weekly=analysis_weekly,
    bootstrap_daily=bootstrap_daily,
    primary_metric=PRIMARY_METRIC,
    unit_ranks=ranked_products,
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

if SPLIT_UNIT == 'itemName':
    product_df = pd.DataFrame([
        {
            'Product':  p,
            'ItemIds':  ','.join(itemid_map.get(p, [])),
            'Group':    assignment.get(p),
            'Revenue':  float(product_revenue_filtered.get(p, 0)),
        }
        for p in ranked_products
    ])
else:
    product_df = pd.DataFrame([
        {
            'ItemId':   p,
            'ItemName': itemname_map.get(p, p),
            'Group':    assignment.get(p),
            'Revenue':  float(product_revenue_filtered.get(p, 0)),
        }
        for p in ranked_products
    ])

assigned = product_df[product_df['Group'].notna()].copy()
summary  = (
    assigned.groupby('Group')
    .agg(Units=('Revenue', 'count'), Revenue=('Revenue', 'sum'))
    .reset_index()
)
total_rev_assigned     = summary['Revenue'].sum()
summary['Revenue_pct'] = summary['Revenue'] / total_rev_assigned * 100

print(summary[['Group', 'Units', 'Revenue', 'Revenue_pct']].to_string(index=False))
print(f"\n  Holdout/excluded: {product_df['Group'].isna().sum()} {unit_label}")

##############################################################################
# STEP 7: VISUALIZATION
##############################################################################

print("\nSTEP 7: Generating visualizations...")

fig, axes = plt.subplots(2, 1, figsize=(13, 9), sharex=True)
fig.suptitle(
    f'{CLIENT_NAME} — Product Catalog Split ({SPLIT_UNIT}) (Spec Algorithm)\n'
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
        prods_in_g = [p for p in ranked_products if assignment.get(p) == g]
        if not prods_in_g:
            continue
        series = df_m[prods_in_g].sum(axis=1)
        ax.plot(series.index, series,
                label=f'{g} ({len(prods_in_g)} {unit_label})',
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

split_path = os.path.join(SPLITS_DIR, f"{run_label}_split.csv")
export = product_df.copy()
export['Group'] = export['Group'].fillna('Holdout')
export.to_csv(split_path, index=False)
print(f"  Split CSV saved: {split_path}")

if result.second_best_assignment:
    second_path = os.path.join(SPLITS_DIR, f"{run_label}_split_secondbest.csv")
    key_col = 'Product' if SPLIT_UNIT == 'itemName' else 'ItemId'
    export2 = export[[key_col, 'Revenue']].copy()
    export2['Group'] = [
        result.second_best_assignment.get(p) or 'Holdout' for p in ranked_products
    ]
    export2.to_csv(second_path, index=False)
    print(f"  Second-best CSV: {second_path}")

##############################################################################
# STEP 9: WRITE REPORT
##############################################################################

elapsed = (datetime.now() - script_start).total_seconds()

report_lines = [
    "="*80,
    f"PRODUCT CATALOG SPLIT REPORT — {CLIENT_NAME.upper()} (Spec Algorithm)",
    f"Split mode: {SPLIT_UNIT}",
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
    f"  Split unit:        {SPLIT_UNIT}",
    f"  Holdout:           {HOLDOUT_PCT*100:.0f}%",
    f"  Min revenue:       ${MIN_REVENUE:,.0f}",
    f"  Fetch window:      {FETCH_MONTHS} months",
    f"  Iterations/j:      {N_ITERATIONS}",
    f"  MOE bootstrap:     {N_BOOTSTRAP_MOE:,} samples",
    "",
    "DATA VALIDATION (Spec §5)",
    f"  Analysis window:   {validation_summary['analysis_days']} days  {'[PASS]' if validation_summary['analysis_days'] >= 90 else '[FAIL]'}",
    f"  Bootstrap window:  {validation_summary['boot_days']} days  {'[PASS]' if validation_summary['boot_days'] >= 90 else '[FAIL]'}",
    f"  Unit count:        {len(ranked_products)} {unit_label}  {'[PASS]' if len(ranked_products) >= 10 else '[FAIL]'}",
    f"  Revenue floor:     ${filtered_rev:,.0f}  {'[PASS]' if filtered_rev >= 1000 else '[FAIL]'}",
    f"  Dominant unit:     {validation_summary['top_product_share']*100:.1f}%  {'[WARN]' if validation_summary['top_product_share'] >= 0.25 else '[PASS]'}",
    f"  Active coverage:   {validation_summary['active_coverage']*100:.1f}%  {'[WARN]' if validation_summary['active_coverage'] < 0.50 else '[PASS]'}",
    f"  Stale data:        {validation_summary['days_stale']} days since last data  {'[WARN]' if validation_summary['days_stale'] > 7 else '[PASS]'}",
    f"  Tracking gap:      {validation_summary['max_gap_days']} days max gap  {'[WARN]' if validation_summary['max_gap_days'] > 7 else '[PASS]'}",
    f"  itemId coverage:   {validation_summary['itemid_coverage']*100:.1f}% of revenue has valid itemId  {'[WARN]' if validation_summary['itemid_coverage'] < 0.80 else '[PASS]'}",
] + (["  BLOCKING ISSUES:"] + [f"    * {b}" for b in validation_summary['blocking_issues']] if validation_summary['blocking_issues'] else []) + \
  (["  WARNINGS:"] + [f"    * {w}" for w in validation_summary['warnings']] if validation_summary['warnings'] else []) + [
    "",
    "DATA WINDOWS",
    f"  Analysis:          {analysis_start} -> {today} ({n_weeks} weeks)",
    f"  Bootstrap:         {fetch_start} -> {analysis_start} ({n_boot} days)",
    "",
    "OPTIMIZATION RESULTS",
    f"  Best RMSE:         {result.best_rmse:.4f}",
    f"  Second-best RMSE:  {result.second_best_rmse:.4f}",
    f"  Outliers trimmed:  {result.outliers_trimmed}",
    f"  Iterations run:    {result.n_iterations_run:,}",
    "",
    "MARGIN OF ERROR (itemRevenue)",
    f"  30-day test:       {fmt_moe(result.moe['30d'])}",
    f"  60-day test:       {fmt_moe(result.moe['60d'])}",
    f"  90-day test:       {fmt_moe(result.moe['90d'])}",
    "",
    "GROUP BREAKDOWN (12-month analysis window)",
    "="*80,
]

for _, row in summary.iterrows():
    report_lines.append(
        f"  {row['Group']}: {int(row['Units'])} {unit_label}, "
        f"${row['Revenue']:,.0f} ({row['Revenue_pct']:.1f}%)"
    )
report_lines.append(
    f"  Holdout: {product_df['Group'].isna().sum()} {unit_label}"
)

for g in ['Control Group', 'Test Group 1', None]:
    label      = g if g else 'Holdout'
    prods_in_g = product_df[product_df['Group'] == g] if g else product_df[product_df['Group'].isna()]
    report_lines.append(f"\n{label} ({len(prods_in_g)} {unit_label}):")
    for _, row in prods_in_g.iterrows():
        if SPLIT_UNIT == 'itemName':
            ids_str = row['ItemIds'][:40] if row['ItemIds'] else '(no itemId)'
            report_lines.append(
                f"  {row['Product'][:50]:<50}  ${row['Revenue']:>10,.0f}  ids: {ids_str}"
            )
        else:
            report_lines.append(
                f"  {row['ItemId']:<40}  {row['ItemName'][:35]:<35}  ${row['Revenue']:>10,.0f}"
            )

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
print(f"  Split mode:      {SPLIT_UNIT}")
print(f"  Units split:     {len(assigned)}")
print(f"  Best RMSE:       {result.best_rmse:.4f}")
print(f"  MOE 30d:         {fmt_moe(result.moe['30d'])}")
print(f"  MOE 60d:         {fmt_moe(result.moe['60d'])}")
print(f"  MOE 90d:         {fmt_moe(result.moe['90d'])}")
print(f"  Elapsed:         {elapsed:.0f}s")
print("="*80 + "\n")
