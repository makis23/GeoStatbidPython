##############################################################################
# CATEGORY3-BASED CATALOG TEST MONITORING - SKID STEER SOLUTIONS (Python)
# Uses itemCategory3 - EXACT SAME METHOD AS MONKEYSPORTS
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
skidsteer_dir = os.path.join(output_dir, "SKIDSTEER")
csvs_dir = os.path.join(skidsteer_dir, "csvs")
reports_dir = os.path.join(skidsteer_dir, "reports")
plots_dir = os.path.join(skidsteer_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Skid Steer Solutions"
test_name = "Category3-Based Catalog Split Validation"
ga4id = "347386050"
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
print("CATEGORY3-BASED CATALOG TEST MONITORING - SKID STEER SOLUTIONS")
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

print("STEP 1: Loading category3 split file...\n")

split_files = glob.glob(os.path.join(csvs_dir, "01_SKIDSTEER_CATEGORY3_SPLIT_*.csv"))
split_files = sorted(split_files, reverse=True)

if not split_files:
    raise FileNotFoundError("No category3-based split file found")

split_file = split_files[0]
category_split = pd.read_csv(split_file)

print(f"  ✓ Loaded {len(category_split)} categories from {os.path.basename(split_file)}\n")

# CRITICAL: Must have Group column in split file!
if 'Group' not in category_split.columns:
    raise ValueError("ERROR: Split file is missing 'Group' column!")

# Rename 'Group' to 'Test' for consistency with monitoring logic
category_split['Test'] = category_split['Group']

##############################################################################
# STEP 2: FETCH GA4 DATA
##############################################################################

print("STEP 2: Fetching GA4 data (category3-level, same as split)...\n")
print(f"  Full Period: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} (6 months)")
print(f"  Baseline (first 3 months): {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')}")
print(f"  Test (last 3 months): {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')}\n")

# Fetch test period
print("  Fetching test period category3 data...")
fetch1_start = datetime.now()

request_test = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemCategory3")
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
        'itemCategory3': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_test = pd.DataFrame(test_rows)
dt_test['date'] = pd.to_datetime(dt_test['date'])

fetch1_time = (datetime.now() - fetch1_start).total_seconds()
print(f"  ✓ Retrieved {len(dt_test):,} rows in {fetch1_time:.1f} seconds\n")

# Fetch baseline period
print("  Fetching baseline period category3 data...")
fetch2_start = datetime.now()

request_base = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemCategory3")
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
        'itemCategory3': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_base = pd.DataFrame(base_rows)
dt_base['date'] = pd.to_datetime(dt_base['date'])

fetch2_time = (datetime.now() - fetch2_start).total_seconds()
print(f"  ✓ Retrieved {len(dt_base):,} rows in {fetch2_time:.1f} seconds\n")

# Clean category data
dt_test['itemCategory3'] = dt_test['itemCategory3'].replace(['(not set)', '', None], 'Uncategorized')
dt_base['itemCategory3'] = dt_base['itemCategory3'].replace(['(not set)', '', None], 'Uncategorized')
dt_test['itemCategory3'] = dt_test['itemCategory3'].fillna('Uncategorized')
dt_base['itemCategory3'] = dt_base['itemCategory3'].fillna('Uncategorized')

##############################################################################
# STEP 3: JOIN TEST ASSIGNMENTS
##############################################################################

print("STEP 3: Joining test group assignments...\n")

# Create category-to-test mapping
cat_to_test = dict(zip(category_split['Category'], category_split['Test']))

# Join test assignments
dt_test['Test'] = dt_test['itemCategory3'].map(cat_to_test)
dt_base['Test'] = dt_base['itemCategory3'].map(cat_to_test)

# Remove categories not in split file or with empty Test
dt_test = dt_test[dt_test['Test'].notna() & (dt_test['Test'] != '')].copy()
dt_base = dt_base[dt_base['Test'].notna() & (dt_base['Test'] != '')].copy()

print(f"  ✓ Category rows in test period: {len(dt_test)}")
print(f"  ✓ Category rows in baseline period: {len(dt_base)}")
print(f"  ✓ Categories in split: {len(category_split)}")
print(f"  ✓ Test groups: {', '.join(sorted(category_split['Test'].unique()))}\n")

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

# Category3 totals (for analysis)
category_tot = dt_test.groupby(['Test', 'itemCategory3']).agg({
    'itemsPurchased': 'sum',
    'itemRevenue': 'sum'
}).reset_index()
category_tot.columns = ['Test', 'Category3', 'Purchases', 'Revenue']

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
# STEP 8: CATEGORY3-LEVEL ANALYSIS
##############################################################################

print("STEP 8: Calculating category3-level statistics...\n")

categories = sorted(dt_test['itemCategory3'].unique())
category_results = {}

for cat in categories:
    cat_test = dt_test[dt_test['itemCategory3'] == cat].groupby(['date', 'Test']).agg({
        'itemsPurchased': 'sum',
        'itemRevenue': 'sum'
    }).reset_index()
    cat_test.columns = ['date', 'Test', 'Purchases', 'Revenue']
    
    cat_base = dt_base[dt_base['itemCategory3'] == cat].groupby(['date', 'Test']).agg({
        'itemsPurchased': 'sum',
        'itemRevenue': 'sum'
    }).reset_index()
    cat_base.columns = ['date', 'Test', 'Purchases', 'Revenue']
    
    cat_test_tot = cat_test.groupby('Test').agg({
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    
    cat_base_tot = cat_base.groupby('Test').agg({
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    
    if len(cat_test_tot) == 2 and len(cat_base_tot) == 2:
        try:
            control_test_cat = cat_test_tot[cat_test_tot['Test'] == 'Control Group'].iloc[0]
            testgroup_test_cat = cat_test_tot[cat_test_tot['Test'] == 'Test Group 1'].iloc[0]
            control_base_cat = cat_base_tot[cat_base_tot['Test'] == 'Control Group'].iloc[0]
            testgroup_base_cat = cat_base_tot[cat_base_tot['Test'] == 'Test Group 1'].iloc[0]
            
            obs_lift_purch_cat = (testgroup_test_cat['Purchases'] / control_test_cat['Purchases']) - 1
            obs_lift_rev_cat = (testgroup_test_cat['Revenue'] / control_test_cat['Revenue']) - 1
            base_lift_purch_cat = (testgroup_base_cat['Purchases'] / control_base_cat['Purchases']) - 1
            base_lift_rev_cat = (testgroup_base_cat['Revenue'] / control_base_cat['Revenue']) - 1
            adj_lift_purch_cat = obs_lift_purch_cat - base_lift_purch_cat
            adj_lift_rev_cat = obs_lift_rev_cat - base_lift_rev_cat
            
            cat_test_wide_purch = cat_test.pivot(index='date', columns='Test', values='Purchases')
            cat_test_wide_rev = cat_test.pivot(index='date', columns='Test', values='Revenue')
            cat_base_wide_purch = cat_base.pivot(index='date', columns='Test', values='Purchases')
            cat_base_wide_rev = cat_base.pivot(index='date', columns='Test', values='Revenue')
            
            cat_test_wide_purch['Diff'] = cat_test_wide_purch['Test Group 1'] - cat_test_wide_purch['Control Group']
            cat_test_wide_rev['Diff'] = cat_test_wide_rev['Test Group 1'] - cat_test_wide_rev['Control Group']
            cat_base_wide_purch['Diff'] = cat_base_wide_purch['Test Group 1'] - cat_base_wide_purch['Control Group']
            cat_base_wide_rev['Diff'] = cat_base_wide_rev['Test Group 1'] - cat_base_wide_rev['Control Group']
            
            purch_ci_margin_cat = calc_hybrid_ci(
                cat_test_wide_purch['Diff'].dropna().values,
                cat_base_wide_purch['Diff'].dropna().values,
                cat_test_wide_purch['Control Group'].mean()
            )
            
            rev_ci_margin_cat = calc_hybrid_ci(
                cat_test_wide_rev['Diff'].dropna().values,
                cat_base_wide_rev['Diff'].dropna().values,
                cat_test_wide_rev['Control Group'].mean()
            )
            
            category_results[cat] = {
                'control_purch': control_test_cat['Purchases'],
                'test_purch': testgroup_test_cat['Purchases'],
                'control_rev': control_test_cat['Revenue'],
                'test_rev': testgroup_test_cat['Revenue'],
                'adj_lift_purch': adj_lift_purch_cat,
                'adj_lift_rev': adj_lift_rev_cat,
                'purch_ci_lower': adj_lift_purch_cat - purch_ci_margin_cat,
                'purch_ci_upper': adj_lift_purch_cat + purch_ci_margin_cat,
                'rev_ci_lower': adj_lift_rev_cat - rev_ci_margin_cat,
                'rev_ci_upper': adj_lift_rev_cat + rev_ci_margin_cat,
                'purch_sig': "***" if ((adj_lift_purch_cat - purch_ci_margin_cat) > 0 or 
                                      (adj_lift_purch_cat + purch_ci_margin_cat) < 0) else "(ns)",
                'rev_sig': "***" if ((adj_lift_rev_cat - rev_ci_margin_cat) > 0 or 
                                    (adj_lift_rev_cat + rev_ci_margin_cat) < 0) else "(ns)"
            }
        except:
            pass

##############################################################################
# STEP 8.5: SEASONALITY & PRODUCT LIFECYCLE ANALYSIS
##############################################################################

print("STEP 8.5: Analyzing seasonality and product lifecycle...\n")

# Prepare data for seasonality analysis
baseline_data = dt_base.copy()
test_data = dt_test.copy()

# Seasonality Analysis
all_data = pd.concat([baseline_data, test_data], ignore_index=True)

try:
    # Use purchases as the metric for seasonality (available in GA4 data)
    metric_col = 'itemsPurchased' if 'itemsPurchased' in all_data.columns else 'purchases'
    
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
    print(f"  ⚠️  Seasonality analysis failed: {e}")
    print(f"  Continuing without seasonality adjustment...\n")
    baseline_adjusted = baseline_data
    test_adjusted = test_data
    adjustment_info = None
    seasonality_applied = False

# Product Lifecycle Analysis - DISABLED FOR NOW
# TODO: Improve lifecycle calculation methodology
print("  ⏭️  Product lifecycle analysis skipped (methodology needs refinement)\n")
lifecycle_results = None
lifecycle_applied = False

##############################################################################
# STEP 9: BALANCE SCORE
##############################################################################

balance_purchases = abs(testgroup_test['Purchases'] - control_test['Purchases']) / control_test['Purchases']
balance_revenue = abs(testgroup_test['Revenue'] - control_test['Revenue']) / control_test['Revenue']
balance_score = 100 * np.mean([balance_purchases, balance_revenue])

##############################################################################
# STEP 10: PLOTTING - 4 SEPARATE PLOTS
##############################################################################

print("STEP 10: Generating 4 separate plots (showing ALL categories)...\n")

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

plot_file_1 = os.path.join(plots_dir, f"02_SKIDSTEER_GA4_PURCHASES_TIMESERIES_{timestamp}.png")
plt.savefig(plot_file_1, dpi=150, bbox_inches='tight')
plt.close()
print(f"  ✓ Plot 1 saved: {os.path.basename(plot_file_1)}")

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

plot_file_2 = os.path.join(plots_dir, f"02_SKIDSTEER_GA4_REVENUE_TIMESERIES_{timestamp}.png")
plt.savefig(plot_file_2, dpi=150, bbox_inches='tight')
plt.close()
print(f"  ✓ Plot 2 saved: {os.path.basename(plot_file_2)}")

# Category3 breakdown - ALL CATEGORIES
category_plot_data = category_tot.sort_values('Revenue', ascending=False)
category_plot_data['Category3_Short'] = category_plot_data['Category3'].apply(
    lambda x: x[:27] + "..." if len(x) > 30 else x
)

# Sort for plotting (ascending for horizontal bars)
category_plot_data = category_plot_data.sort_values('Purchases', ascending=True)

# Plot 3: Purchases by Category3
fig3, ax3 = plt.subplots(figsize=(12, max(10, len(category_plot_data) * 0.15)))

# Get unique categories and ensure consistent ordering
categories_plot = category_plot_data['Category3_Short'].values
positions = np.arange(len(categories_plot))
bar_height = 0.35

# Create a mapping of categories to their full data
category_data_dict = {row['Category3_Short']: row for _, row in category_plot_data.iterrows()}

# Plot for each test group
for i, test_group in enumerate(['Control Group', 'Test Group 1']):
    group_data = category_plot_data[category_plot_data['Test'] == test_group]
    group_dict = {row['Category3_Short']: row['Purchases'] for _, row in group_data.iterrows()}
    
    # Create array aligned with all categories
    purchases_aligned = np.array([group_dict.get(cat, 0) for cat in categories_plot])
    offset = (i - 0.5) * bar_height
    ax3.barh(positions + offset, purchases_aligned, bar_height, label=test_group, alpha=0.8)

ax3.set_yticks(positions)
ax3.set_yticklabels(categories_plot, fontsize=7)
ax3.set_xlabel('Purchases')
ax3.set_ylabel('Category3')
ax3.set_title(f'Purchases by Category3 (All {len(categories_plot)} categories)\nOrdered by Total Purchases (Highest to Lowest)', 
              fontweight='bold')
ax3.legend(loc='best')
ax3.grid(True, alpha=0.3, axis='x')
plt.tight_layout()

plot_file_3 = os.path.join(plots_dir, f"02_SKIDSTEER_GA4_PURCHASES_BREAKDOWN_{timestamp}.png")
plt.savefig(plot_file_3, dpi=150, bbox_inches='tight')
plt.close()
print(f"  ✓ Plot 3 saved: {os.path.basename(plot_file_3)}")

# Plot 4: Revenue by Category3
category_plot_data = category_plot_data.sort_values('Revenue', ascending=True)

fig4, ax4 = plt.subplots(figsize=(12, max(10, len(category_plot_data) * 0.15)))

categories_plot = category_plot_data['Category3_Short'].values
positions = np.arange(len(categories_plot))
bar_height = 0.35

# Create a mapping of categories to their full data
category_data_dict = {row['Category3_Short']: row for _, row in category_plot_data.iterrows()}

# Plot for each test group
for i, test_group in enumerate(['Control Group', 'Test Group 1']):
    group_data = category_plot_data[category_plot_data['Test'] == test_group]
    group_dict = {row['Category3_Short']: row['Revenue'] for _, row in group_data.iterrows()}
    
    # Create array aligned with all categories
    revenue_aligned = np.array([group_dict.get(cat, 0) for cat in categories_plot])
    offset = (i - 0.5) * bar_height
    ax4.barh(positions + offset, revenue_aligned, bar_height, label=test_group, alpha=0.8)

ax4.set_yticks(positions)
ax4.set_yticklabels(categories_plot, fontsize=7)
ax4.set_xlabel('Revenue ($)')
ax4.set_ylabel('Category3')
ax4.set_title(f'Revenue by Category3 (All {len(categories_plot)} categories)\nOrdered by Total Revenue (Highest to Lowest)', 
              fontweight='bold')
ax4.legend(loc='best')
ax4.grid(True, alpha=0.3, axis='x')
plt.tight_layout()

plot_file_4 = os.path.join(plots_dir, f"02_SKIDSTEER_GA4_REVENUE_BREAKDOWN_{timestamp}.png")
plt.savefig(plot_file_4, dpi=150, bbox_inches='tight')
plt.close()
print(f"  ✓ Plot 4 saved: {os.path.basename(plot_file_4)}\n")

print(f"  ✓ All 4 plots saved to: {plots_dir}\n")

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
    f"Adjusted Lift - Purchases: {100*adj_lift_purchases:+.2f}% [95% CI: {100*purch_ci_lower:+.2f}% to {100*purch_ci_upper:+.2f}%] {purch_sig}{'  ✓ GOOD' if purch_sig == '(ns)' else ' ⚠ WARNING'}",
    f"Adjusted Lift - Revenue: {100*adj_lift_revenue:+.2f}% [95% CI: {100*rev_ci_lower:+.2f}% to {100*rev_ci_upper:+.2f}%] {rev_sig}{' ✓ GOOD' if rev_sig == '(ns)' else ' ⚠ WARNING'}",
    "",
    "✓ GOOD = Groups are balanced (expected for validation)",
    "⚠ WARNING = Groups show significant difference (may need to regenerate split)",
    "(ns) = Not statistically significant",
    "*** = Statistically significant at p < 0.05",
    "",
    "**SEASONALITY ANALYSIS**",
    ('Seasonality Adjustment Applied:' if seasonality_applied else 'Seasonality Analysis: Not Available'),
    (f"  • Baseline Period Index: {adjustment_info['baseline_index']:.2f}x" if seasonality_applied else ''),
    (f"  • Test Period Index: {adjustment_info['test_index']:.2f}x" if seasonality_applied else ''),
    (f"  • Difference: {adjustment_info['difference']:.2f}x" if seasonality_applied else ''),
    "",
    "**PRODUCT LIFECYCLE ANALYSIS**",
    ('Lifecycle Comparison:' if lifecycle_applied else 'Lifecycle Analysis: Not Available'),
    (f"  • Expected Conversions (Control): {lifecycle_results['control_expected_conversions']:,.0f}" if lifecycle_applied else ''),
    (f"  • Expected Conversions (Test): {lifecycle_results['test_expected_conversions']:,.0f}" if lifecycle_applied else ''),
    (f"  • Lifecycle Advantage: {lifecycle_results['lifecycle_advantage']:.2f}x (Test vs Control)" if lifecycle_applied else ''),
    (f"  • Test vs Expected Performance: {lifecycle_results['test_vs_expected']:.2f}x" if lifecycle_applied else ''),
    "",
    "**Category3-Level Breakdown (with Statistical Testing)**",
    "(Showing categories with both Control and Test data)",
    ""
])

for cat, res in category_results.items():
    try:
        report_lines.append(f"*{cat}*")
        report_lines.append(f"Control: Purchases: {res['control_purch']:,.0f} | Revenue: ${res['control_rev']:,.0f}")
        report_lines.append(f"Test: Purchases: {res['test_purch']:,.0f} | Revenue: ${res['test_rev']:,.0f}")
        report_lines.append(f"Adj Lift Purchases: {100*res['adj_lift_purch']:+.2f}% [95% CI: {100*res['purch_ci_lower']:+.2f}% to {100*res['purch_ci_upper']:+.2f}%] {res['purch_sig']}")
        report_lines.append(f"Adj Lift Revenue: {100*res['adj_lift_rev']:+.2f}% [95% CI: {100*res['rev_ci_lower']:+.2f}% to {100*res['rev_ci_upper']:+.2f}%] {res['rev_sig']}")
        report_lines.append("")
    except:
        pass

report_file = os.path.join(reports_dir, f"02_SKIDSTEER_GA4_MONITORING_REPORT_{timestamp}.txt")
with open(report_file, 'w') as f:
    f.write('\n'.join(report_lines))

print(f"  ✓ Report saved: {os.path.basename(report_file)}\n")

print("="*80)
print('\n'.join(report_lines))
print("="*80 + "\n")

# Calculate total elapsed time
script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds() / 60

print("MONITORING COMPLETE")
print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
print(f"Total Time: {elapsed_time:.1f} minutes\n")




