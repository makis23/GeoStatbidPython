##############################################################################
# PRODUCT-BASED CATALOG TEST MONITORING - QUICKSHIPTONER.COM (Python)
# Uses itemName - Product-based split
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import glob
import seasonality_utils as seasonality
import lifecycle_utils as lifecycle

##############################################################################
# CONFIGURATION
##############################################################################

output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
inkjets_dir = os.path.join(output_dir, "QUICKSHIPTONER")
csvs_dir = os.path.join(inkjets_dir, "csvs")
reports_dir = os.path.join(inkjets_dir, "reports")
plots_dir = os.path.join(inkjets_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "QuickShipToner.com"
test_name = "Product-Based Catalog Monitoring"
ga4id = "376174326"
channel = "Google Search"

# VALIDATION MODE: Use 2024 dates (April-October 2024) to match Script 3
validation_end_date = date(2024, 10, 28) - timedelta(days=1)
validation_start_date = validation_end_date - relativedelta(months=6)

# Split the 6 months into two periods for comparison (3 + 3)
split_point = validation_end_date - relativedelta(months=3)
baseline_start_date = validation_start_date
baseline_end_date = split_point - timedelta(days=1)
test_start_date = split_point
test_end_date = validation_end_date

script_start_time = datetime.now()

print("\n" + "="*80)
print("PRODUCT-BASED CATALOG TEST MONITORING - QUICKSHIPTONER")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# AUTHENTICATION
##############################################################################

def ga4_authenticate():
    """Authenticate with GA4 API - uses same cached token as R scripts"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    # Use .secrets folder (same as R script)
    secrets_dir = os.path.join(r"C:\Users\User\Documents\GeoStatbid", ".secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    python_token_path = os.path.join(secrets_dir, 'python_ga4_token.pickle')
    
    if os.path.exists(python_token_path):
        with open(python_token_path, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets = os.path.join(
                r"C:\Users\User\Documents\GeoStatbid",
                "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            )
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(python_token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)

client = ga4_authenticate()

##############################################################################
# STEP 1: LOAD SPLIT FILE
##############################################################################

print("STEP 1: Loading product split file...\n")

split_files = glob.glob(os.path.join(csvs_dir, "01_QUICKSHIPTONER_PRODUCT_SPLIT_*.csv"))
if not split_files:
    # Fallback to category split if product split doesn't exist yet
    split_files = glob.glob(os.path.join(csvs_dir, "01_QUICKSHIPTONER_CATEGORY_SPLIT_*.csv"))
split_files = sorted(split_files, reverse=True)

if not split_files:
    raise FileNotFoundError("No product-based split file found")

split_file = split_files[0]
product_split = pd.read_csv(split_file)

print(f"  β“ Loaded {len(product_split)} products from {os.path.basename(split_file)}\n")

# CRITICAL: Must have Test column in split file!
if 'Test' not in product_split.columns:
    raise ValueError("ERROR: Split file is missing 'Test' column!")

##############################################################################
# STEP 2: FETCH GA4 DATA
##############################################################################

print("STEP 2: Fetching GA4 data (product-level, same as split)...\n")
print(f"  Full Period: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} (6 months)")
print(f"  Baseline (first 3 months): {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')}")
print(f"  Test (last 3 months): {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')}\n")

# Fetch test period
print("  Fetching test period product data...")
fetch1_start = datetime.now()

request_test = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemName")
    ],
    metrics=[
        Metric(name="itemRevenue"),
        Metric(name="itemsPurchased")
    ],
    date_ranges=[DateRange(
        start_date=test_start_date.strftime("%Y-%m-%d"),
        end_date=test_end_date.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_test = client.run_report(request_test)

test_rows = []
for row in response_test.rows:
    test_rows.append({
        'date': row.dimension_values[0].value,
        'itemName': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_test = pd.DataFrame(test_rows)
dt_test['date'] = pd.to_datetime(dt_test['date'])

fetch1_time = (datetime.now() - fetch1_start).total_seconds()
print(f"  β“ Retrieved {len(dt_test):,} rows in {fetch1_time:.1f} seconds\n")

# Fetch baseline period
print("  Fetching baseline period product data...")
fetch2_start = datetime.now()

request_base = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemName")
    ],
    metrics=[
        Metric(name="itemRevenue"),
        Metric(name="itemsPurchased")
    ],
    date_ranges=[DateRange(
        start_date=baseline_start_date.strftime("%Y-%m-%d"),
        end_date=baseline_end_date.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_base = client.run_report(request_base)

base_rows = []
for row in response_base.rows:
    base_rows.append({
        'date': row.dimension_values[0].value,
        'itemName': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_base = pd.DataFrame(base_rows)
dt_base['date'] = pd.to_datetime(dt_base['date'])

fetch2_time = (datetime.now() - fetch2_start).total_seconds()
print(f"  β“ Retrieved {len(dt_base):,} rows in {fetch2_time:.1f} seconds\n")

# Clean product data
dt_test['itemName'] = dt_test['itemName'].replace(['(not set)', '', None], 'Uncategorized')
dt_base['itemName'] = dt_base['itemName'].replace(['(not set)', '', None], 'Uncategorized')
dt_test['itemName'] = dt_test['itemName'].fillna('Uncategorized')
dt_base['itemName'] = dt_base['itemName'].fillna('Uncategorized')

##############################################################################
# STEP 3: JOIN TEST ASSIGNMENTS
##############################################################################

print("STEP 3: Joining test group assignments...\n")

# Create product-to-test mapping
product_to_test = dict(zip(product_split['Product'], product_split['Test']))

# Join test assignments
dt_test['Test'] = dt_test['itemName'].map(product_to_test)
dt_base['Test'] = dt_base['itemName'].map(product_to_test)

# Remove products not in split file or with empty Test
dt_test = dt_test[dt_test['Test'].notna() & (dt_test['Test'] != '')].copy()
dt_base = dt_base[dt_base['Test'].notna() & (dt_base['Test'] != '')].copy()

print(f"  β“ Product rows in test period: {len(dt_test)}")
print(f"  β“ Product rows in baseline period: {len(dt_base)}")
print(f"  β“ Products in split: {len(product_split)}")
print(f"  β“ Test groups: {', '.join(sorted(product_split['Test'].unique()))}\n")

##############################################################################
# STEP 4: AGGREGATION
##############################################################################

print("STEP 4: Aggregating data by test group...\n")

agg_test = dt_test.groupby(['date', 'Test']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
agg_test.columns = ['date', 'Test', 'Revenue', 'Purchases']

agg_base = dt_base.groupby(['date', 'Test']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
agg_base.columns = ['date', 'Test', 'Revenue', 'Purchases']

# Totals
test_tot = agg_test.groupby('Test').agg({
    'date': 'nunique',
    'Purchases': 'sum',
    'Revenue': 'sum'
}).reset_index()
test_tot.columns = ['Test', 'Days', 'Purchases', 'Revenue']
test_tot = test_tot.sort_values('Test')

base_tot = agg_base.groupby('Test').agg({
    'date': 'nunique',
    'Purchases': 'sum',
    'Revenue': 'sum'
}).reset_index()
base_tot.columns = ['Test', 'Days', 'Purchases', 'Revenue']
base_tot = base_tot.sort_values('Test')

# Validation: Should have exactly 2 test groups
if len(test_tot) != 2:
    print(f"\nWARNING: Expected 2 test groups, found {len(test_tot)}")
    print(test_tot)
    raise ValueError("Split file validation failed")

# Product totals (for analysis)
product_tot = dt_test.groupby(['Test', 'itemName']).agg({
    'itemsPurchased': 'sum',
    'itemRevenue': 'sum'
}).reset_index()
product_tot.columns = ['Test', 'Product', 'Purchases', 'Revenue']

##############################################################################
# STEP 5: BASELINE VS TEST COMPARISON
##############################################################################

print("STEP 5: Calculating baseline vs test comparison...\n")

base_all = dt_base.groupby('Test').agg({
    'itemsPurchased': 'sum',
    'itemRevenue': 'sum'
}).reset_index()
base_all.columns = ['Test', 'Purchases', 'Revenue']

test_all = dt_test.groupby('Test').agg({
    'itemsPurchased': 'sum',
    'itemRevenue': 'sum'
}).reset_index()
test_all.columns = ['Test', 'Purchases', 'Revenue']

merge_all = pd.merge(base_all, test_all, on='Test', suffixes=('_base', '_test'))
merge_all['Lift_Purch'] = (merge_all['Purchases_test'] - merge_all['Purchases_base']) / merge_all['Purchases_base'] * 100
merge_all['Lift_Revenue'] = (merge_all['Revenue_test'] - merge_all['Revenue_base']) / merge_all['Revenue_base'] * 100

##############################################################################
# STEP 6: CALCULATE LIFTS
##############################################################################

print("STEP 6: Calculating lifts...\n")

control_test = test_tot[test_tot['Test'] == 'Control Group'].iloc[0]
testgroup_test = test_tot[test_tot['Test'] == 'Test Group 1'].iloc[0]
control_base = base_tot[base_tot['Test'] == 'Control Group'].iloc[0]
testgroup_base = base_tot[base_tot['Test'] == 'Test Group 1'].iloc[0]

obs_lift_purchases = (testgroup_test['Purchases'] / control_test['Purchases']) - 1
obs_lift_revenue = (testgroup_test['Revenue'] / control_test['Revenue']) - 1

base_lift_purchases = (testgroup_base['Purchases'] / control_base['Purchases']) - 1
base_lift_revenue = (testgroup_base['Revenue'] / control_base['Revenue']) - 1

adj_lift_purchases = obs_lift_purchases - base_lift_purchases
adj_lift_revenue = obs_lift_revenue - base_lift_revenue

##############################################################################
# STEP 7: CALCULATE CONFIDENCE INTERVALS (Hybrid Bootstrap/T-Test)
##############################################################################

print("STEP 7: Calculating confidence intervals (hybrid method)...\n")

# Reshape data for daily differences
test_wide_purch = agg_test.pivot(index='date', columns='Test', values='Purchases')
test_wide_rev = agg_test.pivot(index='date', columns='Test', values='Revenue')
baseline_wide_purch = agg_base.pivot(index='date', columns='Test', values='Purchases')
baseline_wide_rev = agg_base.pivot(index='date', columns='Test', values='Revenue')

test_wide_purch['Diff'] = test_wide_purch['Test Group 1'] - test_wide_purch['Control Group']
test_wide_rev['Diff'] = test_wide_rev['Test Group 1'] - test_wide_rev['Control Group']
baseline_wide_purch['Diff'] = baseline_wide_purch['Test Group 1'] - baseline_wide_purch['Control Group']
baseline_wide_rev['Diff'] = baseline_wide_rev['Test Group 1'] - baseline_wide_rev['Control Group']

# Hybrid CI calculation function
def calc_hybrid_ci(test_diff, baseline_diff, control_mean):
    # Bootstrap from baseline
    n_boot = 1000
    boot_diffs = [np.mean(np.random.choice(baseline_diff, len(baseline_diff), replace=True)) for _ in range(n_boot)]
    boot_se = np.std(boot_diffs) / control_mean
    
    # T-test from test period
    if len(test_diff) > 1:
        t_se = stats.sem(test_diff) / control_mean
    else:
        t_se = boot_se
    
    # Weighted combination
    boot_days = len(baseline_diff)
    boot_weight = min((boot_days / 120) ** 2, 0.75)
    if boot_weight < 0.25:
        boot_weight = 0
    
    combined_se = (boot_weight * boot_se) + ((1 - boot_weight) * t_se)
    margin = 1.96 * combined_se
    
    return margin

purch_ci_margin = calc_hybrid_ci(
    test_wide_purch['Diff'].dropna().values,
    baseline_wide_purch['Diff'].dropna().values,
    control_test['Purchases'] / control_test['Days']
)

rev_ci_margin = calc_hybrid_ci(
    test_wide_rev['Diff'].dropna().values,
    baseline_wide_rev['Diff'].dropna().values,
    control_test['Revenue'] / control_test['Days']
)

purch_ci_lower = adj_lift_purchases - purch_ci_margin
purch_ci_upper = adj_lift_purchases + purch_ci_margin
rev_ci_lower = adj_lift_revenue - rev_ci_margin
rev_ci_upper = adj_lift_revenue + rev_ci_margin

purch_sig = "***" if (purch_ci_lower > 0 or purch_ci_upper < 0) else "(ns)"
rev_sig = "***" if (rev_ci_lower > 0 or rev_ci_upper < 0) else "(ns)"

##############################################################################
# STEP 7.5: SEASONALITY & PRODUCT LIFECYCLE ANALYSIS
##############################################################################

print("STEP 7.5: Analyzing seasonality and product lifecycle...\n")

# Prepare data for seasonality analysis
baseline_data = agg_base.copy()
test_data = agg_test.copy()

# Seasonality Analysis
all_data = pd.concat([baseline_data, test_data], ignore_index=True)

try:
    metric_col = 'Purchases'
    seasonality_factors = seasonality.detect_seasonality(
        df=all_data,
        date_col='date',
        metric_col=metric_col
    )
    baseline_adjusted, test_adjusted, adjustment_info = seasonality.adjust_for_seasonality(
        baseline_data=baseline_data,
        test_data=test_data,
        seasonality_factors=seasonality_factors
    )
    seasonality.print_seasonality_report(
        baseline_start=baseline_start_date,
        baseline_end=baseline_end_date,
        test_start=test_start_date,
        test_end=test_end_date,
        seasonality_factors=seasonality_factors,
        adjustment_info=adjustment_info
    )
    seasonality_applied = True
except Exception as e:
    print(f"  β οΈ  Seasonality analysis failed: {e}")
    print(f"  Continuing without seasonality adjustment...\n")
    baseline_adjusted = baseline_data
    test_adjusted = test_data
    adjustment_info = None
    seasonality_applied = False

print("  β­οΈ  Product lifecycle analysis skipped (methodology needs refinement)\n")
lifecycle_results = None
lifecycle_applied = False

##############################################################################
# STEP 8: PRODUCT-LEVEL ANALYSIS (SKIPPED FOR PRODUCT-BASED SPLIT)
##############################################################################

print("STEP 8: Product-level analysis skipped (not applicable to product-based split)...\n")

# Skip individual product analysis as we're splitting BY product
product_results = {}
print("  β­οΈ  Product-level breakdown not applicable\n")

##############################################################################
# STEP 9: BALANCE SCORE
##############################################################################

balance_purchases = abs(testgroup_test['Purchases'] - control_test['Purchases']) / control_test['Purchases']
balance_revenue = abs(testgroup_test['Revenue'] - control_test['Revenue']) / control_test['Revenue']
balance_score = 100 * np.mean([balance_purchases, balance_revenue])

##############################################################################
# STEP 10: PLOTTING - 4 SEPARATE PLOTS
##############################################################################

print("STEP 10: Generating plots...\n")

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

# Overall time series
test_daily = agg_test.groupby(['date', 'Test']).agg({
    'Purchases': 'sum',
    'Revenue': 'sum'
}).reset_index()

# Plot 1: Purchases Over Time
fig1, ax1 = plt.subplots(figsize=(12, 7))
for test_group in test_daily['Test'].unique():
    data = test_daily[test_daily['Test'] == test_group]
    ax1.plot(data['date'], data['Purchases'], label=test_group, linewidth=1.5)

ax1.set_xlabel('Date')
ax1.set_ylabel('Purchases')
ax1.set_title(f'{client_name} | Overall Purchases Over Time\nValidation Period: {test_start_date.strftime("%B %d, %Y")} to {test_end_date.strftime("%B %d, %Y")}', 
              fontweight='bold')
ax1.legend(loc='best')
ax1.grid(True, alpha=0.3)
plt.tight_layout()

plot_file_1 = os.path.join(plots_dir, f"02_QUICKSHIPTONER_GA4_PURCHASES_TIMESERIES_{timestamp}.png")
plt.savefig(plot_file_1, dpi=150, bbox_inches='tight')
plt.close()
print(f"  β“ Plot 1 saved: {os.path.basename(plot_file_1)}")

# Plot 2: Revenue Over Time
fig2, ax2 = plt.subplots(figsize=(12, 7))
for test_group in test_daily['Test'].unique():
    data = test_daily[test_daily['Test'] == test_group]
    ax2.plot(data['date'], data['Revenue'], label=test_group, linewidth=1.5)

ax2.set_xlabel('Date')
ax2.set_ylabel('Revenue ($)')
ax2.set_title(f'{client_name} | Overall Revenue Over Time\nValidation Period: {test_start_date.strftime("%B %d, %Y")} to {test_end_date.strftime("%B %d, %Y")}', 
              fontweight='bold')
ax2.legend(loc='best')
ax2.grid(True, alpha=0.3)
plt.tight_layout()

plot_file_2 = os.path.join(plots_dir, f"02_QUICKSHIPTONER_GA4_REVENUE_TIMESERIES_{timestamp}.png")
plt.savefig(plot_file_2, dpi=150, bbox_inches='tight')
plt.close()
print(f"  β“ Plot 2 saved: {os.path.basename(plot_file_2)}")

# Skip individual category/product breakdowns (not relevant for product-based split)
print(f"  β­οΈ  Product-level breakdown plots skipped\n")

print(f"  β“ All plots saved to: {plots_dir}\n")

##############################################################################
# STEP 11: TEXT REPORT
##############################################################################

print("STEP 11: Generating text report...\n")

report_lines = [
    f"*{client_name} | {channel} | {test_name}*",
    "**VALIDATION REPORT - Pre-Test Balance Check**",
    "",
    f"(validation period: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} - 6 months)",
    f"(report date: {datetime.now().strftime('%B %d, %Y')})",
    "",
    "NOTE: This report validates that Control and Test groups are balanced",
    "BEFORE implementing any intervention. All results should show 'ns' (not significant).",
    "If you see significant differences, the split may need regeneration.",
    "",
    "**Overall Results**",
    f"Purchases: {test_tot['Purchases'].sum():,.0f} // Revenue: ${test_tot['Revenue'].sum():,.0f}",
    f"*Test Period Balance Score:* {balance_score:.2f}%",
    "",
    "*Control Group*",
    f"Days: {control_test['Days']} | Purchases: {control_test['Purchases']:,.0f} | Revenue: ${control_test['Revenue']:,.0f}",
    f"Avg/Day: {control_test['Purchases']/control_test['Days']:.1f} purchases | ${control_test['Revenue']/control_test['Days']:.1f} revenue",
    "",
    "*Test Group 1*",
    f"Days: {testgroup_test['Days']} | Purchases: {testgroup_test['Purchases']:,.0f} | Revenue: ${testgroup_test['Revenue']:,.0f}",
    f"Avg/Day: {testgroup_test['Purchases']/testgroup_test['Days']:.1f} purchases | ${testgroup_test['Revenue']/testgroup_test['Days']:.1f} revenue",
    "",
    "**Baseline vs Test Comparison**"
]

for _, row in merge_all.iterrows():
    report_lines.append(f"*{row['Test']}*")
    report_lines.append(f"Purchases Lift: {row['Lift_Purch']:+.1f}% | Revenue Lift: {row['Lift_Revenue']:+.1f}%")
    report_lines.append("")

report_lines.extend([
    "**VALIDATION RESULTS - Pre-Test Balance**",
    f"Adjusted Lift - Purchases: {100*adj_lift_purchases:+.2f}% [95% CI: {100*purch_ci_lower:+.2f}% to {100*purch_ci_upper:+.2f}%] {purch_sig}{'  β“ GOOD' if purch_sig == '(ns)' else ' β  WARNING'}",
    f"Adjusted Lift - Revenue: {100*adj_lift_revenue:+.2f}% [95% CI: {100*rev_ci_lower:+.2f}% to {100*rev_ci_upper:+.2f}%] {rev_sig}{' β“ GOOD' if rev_sig == '(ns)' else ' β  WARNING'}",
    "",
    "β“ GOOD = Groups are balanced (expected for validation)",
    "β  WARNING = Groups show significant difference (may need to regenerate split)",
    "(ns) = Not statistically significant",
    "*** = Statistically significant at p < 0.05",
    "",
    "**Product-Level Breakdown**",
    "(Skipped for product-based split - not applicable)",
    ""
])

# Skip category/product breakdown in report as we're splitting by products

report_file = os.path.join(reports_dir, f"02_QUICKSHIPTONER_GA4_MONITORING_REPORT_{timestamp}.txt")
with open(report_file, 'w') as f:
    f.write('\n'.join(report_lines))

print(f"  β“ Report saved: {os.path.basename(report_file)}\n")

print("="*80)
print('\n'.join(report_lines))
print("="*80 + "\n")

# Calculate total elapsed time
script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds() / 60

print("MONITORING COMPLETE")
print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
print(f"Total Time: {elapsed_time:.1f} minutes\n")




