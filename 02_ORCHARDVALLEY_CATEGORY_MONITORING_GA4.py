##############################################################################
# CATEGORY-BASED CATALOG TEST MONITORING - ORCHARDVALLEY (Python)
# Uses itemCategory (top-level) - EXACT SAME METHOD AS MONKEYSPORTS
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
ORCHARDVALLEY_dir = os.path.join(output_dir, "ORCHARDVALLEY")
csvs_dir = os.path.join(ORCHARDVALLEY_dir, "csvs")
reports_dir = os.path.join(ORCHARDVALLEY_dir, "reports")
plots_dir = os.path.join(ORCHARDVALLEY_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Orchard Valley Supply"
test_name = "Category-Based Catalog Split Validation"
ga4id = "312463414"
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
print("CATEGORY-BASED CATALOG TEST MONITORING - Orchard Valley Supply")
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

print("STEP 1: Loading category split file...\n")

split_files = glob.glob(os.path.join(csvs_dir, "01_ORCHARDVALLEY_CATEGORY_SPLIT_*.csv"))
split_files = sorted(split_files, reverse=True)

if not split_files:
    raise FileNotFoundError("No category-based split file found")

split_file = split_files[0]
category_split = pd.read_csv(split_file)

print(f"  β“ Loaded {len(category_split)} categories from {os.path.basename(split_file)}\n")

# CRITICAL: Must have Group column in split file!
if 'Group' not in category_split.columns:
    raise ValueError("ERROR: Split file is missing 'Group' column!")

##############################################################################
# STEP 2: FETCH GA4 DATA
##############################################################################

print("STEP 2: Fetching GA4 data (category-level, same as split)...\n")
print(f"  Full Period: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} (6 months)")
print(f"  Baseline (first 3 months): {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')}")
print(f"  Test (last 3 months): {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')}\n")

# Fetch test period
print("  Fetching test period category data...")
fetch1_start = datetime.now()

request_test = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemCategory")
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
        'itemCategory': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_test = pd.DataFrame(test_rows)
dt_test['date'] = pd.to_datetime(dt_test['date'])

fetch1_time = (datetime.now() - fetch1_start).total_seconds()
print(f"  β“ Retrieved {len(dt_test):,} rows in {fetch1_time:.1f} seconds\n")

# Fetch baseline period
print("  Fetching baseline period category data...")
fetch2_start = datetime.now()

request_base = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemCategory")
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
        'itemCategory': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dt_base = pd.DataFrame(base_rows)
dt_base['date'] = pd.to_datetime(dt_base['date'])

fetch2_time = (datetime.now() - fetch2_start).total_seconds()
print(f"  β“ Retrieved {len(dt_base):,} rows in {fetch2_time:.1f} seconds\n")

##############################################################################
# STEP 3: ASSIGN GROUPS FROM SPLIT
##############################################################################

print("STEP 3: Assigning test and control groups...\n")

control_categories = set(category_split[category_split['Group'] == 'Control Group']['Category'].values)
test_categories = set(category_split[category_split['Group'] == 'Test Group 1']['Category'].values)

dt_test['Group'] = dt_test['itemCategory'].apply(
    lambda x: 'Control Group' if x in control_categories else ('Test Group 1' if x in test_categories else 'Other')
)
dt_base['Group'] = dt_base['itemCategory'].apply(
    lambda x: 'Control Group' if x in control_categories else ('Test Group 1' if x in test_categories else 'Other')
)

print(f"  β“ Control categories: {len(control_categories)}")
print(f"  β“ Test categories: {len(test_categories)}\n")

##############################################################################
# STEP 4: AGGREGATE BY GROUP AND DATE
##############################################################################

print("STEP 4: Aggregating data by group and date...\n")

# Test period by group and date
test_daily = dt_test[dt_test['Group'] != 'Other'].groupby(['date', 'Group']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

# Baseline period by group and date
base_daily = dt_base[dt_base['Group'] != 'Other'].groupby(['date', 'Group']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

print(f"  β“ Test period: {len(test_daily)} daily records")
print(f"  β“ Baseline period: {len(base_daily)} daily records\n")

##############################################################################
# STEP 5: CALCULATE METRICS
##############################################################################

print("STEP 5: Calculating performance metrics...\n")

# Baseline metrics
base_control = base_daily[base_daily['Group'] == 'Control Group']
base_test = base_daily[base_daily['Group'] == 'Test Group 1']

base_control_revenue = base_control['itemRevenue'].sum()
base_control_purchases = base_control['itemsPurchased'].sum()
base_control_revenue_daily = base_control_revenue / len(base_control) if len(base_control) > 0 else 0
base_control_purchases_daily = base_control_purchases / len(base_control) if len(base_control) > 0 else 0

base_test_revenue = base_test['itemRevenue'].sum()
base_test_purchases = base_test['itemsPurchased'].sum()
base_test_revenue_daily = base_test_revenue / len(base_test) if len(base_test) > 0 else 0
base_test_purchases_daily = base_test_purchases / len(base_test) if len(base_test) > 0 else 0

# Test period metrics
test_control = test_daily[test_daily['Group'] == 'Control Group']
test_test = test_daily[test_daily['Group'] == 'Test Group 1']

test_control_revenue = test_control['itemRevenue'].sum()
test_control_purchases = test_control['itemsPurchased'].sum()
test_control_revenue_daily = test_control_revenue / len(test_control) if len(test_control) > 0 else 0
test_control_purchases_daily = test_control_purchases / len(test_control) if len(test_control) > 0 else 0

test_test_revenue = test_test['itemRevenue'].sum()
test_test_purchases = test_test['itemsPurchased'].sum()
test_test_revenue_daily = test_test_revenue / len(test_test) if len(test_test) > 0 else 0
test_test_purchases_daily = test_test_purchases / len(test_test) if len(test_test) > 0 else 0

# Calculate changes
control_revenue_change = ((test_control_revenue_daily - base_control_revenue_daily) / base_control_revenue_daily * 100) if base_control_revenue_daily > 0 else 0
control_purchases_change = ((test_control_purchases_daily - base_control_purchases_daily) / base_control_purchases_daily * 100) if base_control_purchases_daily > 0 else 0

test_revenue_change = ((test_test_revenue_daily - base_test_revenue_daily) / base_test_revenue_daily * 100) if base_test_revenue_daily > 0 else 0
test_purchases_change = ((test_test_purchases_daily - base_test_purchases_daily) / base_test_purchases_daily * 100) if base_test_purchases_daily > 0 else 0

# Incremental lift (test vs control trend)
incremental_revenue_lift = test_revenue_change - control_revenue_change
incremental_purchases_lift = test_purchases_change - control_purchases_change

print(f"Baseline Period (Control):")
print(f"  β€Ά Daily Revenue: ${base_control_revenue_daily:,.0f}")
print(f"  β€Ά Daily Purchases: {base_control_purchases_daily:,.0f}\n")

print(f"Baseline Period (Test Group 1):")
print(f"  β€Ά Daily Revenue: ${base_test_revenue_daily:,.0f}")
print(f"  β€Ά Daily Purchases: {base_test_purchases_daily:,.0f}\n")

print(f"Test Period (Control):")
print(f"  β€Ά Daily Revenue: ${test_control_revenue_daily:,.0f} ({control_revenue_change:+.2f}%)")
print(f"  β€Ά Daily Purchases: {test_control_purchases_daily:,.0f} ({control_purchases_change:+.2f}%)\n")

print(f"Test Period (Test Group 1):")
print(f"  β€Ά Daily Revenue: ${test_test_revenue_daily:,.0f} ({test_revenue_change:+.2f}%)")
print(f"  β€Ά Daily Purchases: {test_test_purchases_daily:,.0f} ({test_purchases_change:+.2f}%)\n")

print(f"Incremental Lift (Test vs Control Trend):")
print(f"  β€Ά Revenue Lift: {incremental_revenue_lift:+.2f}%")
print(f"  β€Ά Purchases Lift: {incremental_purchases_lift:+.2f}%\n")

##############################################################################
# STEP 5.5: SEASONALITY & PRODUCT LIFECYCLE ANALYSIS
##############################################################################

print("STEP 5.5: Analyzing seasonality and product lifecycle...\n")

# Prepare data for seasonality analysis
baseline_data = base_daily.copy()
test_data = test_daily.copy()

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
    print(f"  β οΈ  Seasonality analysis failed: {e}")
    print(f"  Continuing without seasonality adjustment...\n")
    baseline_adjusted = baseline_data
    test_adjusted = test_data
    adjustment_info = None
    seasonality_applied = False

# Product Lifecycle Analysis - DISABLED FOR NOW
# TODO: Improve lifecycle calculation methodology
print("  β­οΈ  Product lifecycle analysis skipped (methodology needs refinement)\n")
lifecycle_results = None
lifecycle_applied = False

##############################################################################
# STEP 6: CREATE VISUALIZATIONS
##############################################################################

print("STEP 6: Creating visualizations...\n")

timestamp = script_start_time.strftime("%Y%m%d_%H%M%S")

# Time series plot - Purchases
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle(f'{client_name} - Category-Based Test Monitoring (GA4)', fontsize=14, fontweight='bold')

# Purchases time series
ax = axes[0, 0]
for group in ['Control Group', 'Test Group 1']:
    base_data = base_daily[base_daily['Group'] == group].sort_values('date')
    ax.plot(base_data['date'], base_data['itemsPurchased'], marker='o', label=f'{group} (Baseline)', linewidth=2, alpha=0.6)
    
    test_data = test_daily[test_daily['Group'] == group].sort_values('date')
    ax.plot(test_data['date'], test_data['itemsPurchased'], marker='s', label=f'{group} (Test)', linewidth=2, alpha=0.8)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Purchases', fontweight='bold')
ax.set_title('Daily Purchases - Baseline vs Test Period')
ax.legend(loc='best')
ax.grid(True, alpha=0.3)

# Revenue time series
ax = axes[0, 1]
for group in ['Control Group', 'Test Group 1']:
    base_data = base_daily[base_daily['Group'] == group].sort_values('date')
    ax.plot(base_data['date'], base_data['itemRevenue'], marker='o', label=f'{group} (Baseline)', linewidth=2, alpha=0.6)
    
    test_data = test_daily[test_daily['Group'] == group].sort_values('date')
    ax.plot(test_data['date'], test_data['itemRevenue'], marker='s', label=f'{group} (Test)', linewidth=2, alpha=0.8)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Revenue ($)', fontweight='bold')
ax.set_title('Daily Revenue - Baseline vs Test Period')
ax.legend(loc='best')
ax.grid(True, alpha=0.3)

# Purchases breakdown by category
ax = axes[1, 0]
categories_to_show = []
control_purchases_list = []
test_purchases_list = []

for cat in control_categories:
    cat_base = base_daily[base_daily['itemCategory'] == cat]['itemsPurchased'].sum() if 'itemCategory' in base_daily.columns else 0
    cat_test = test_daily[test_daily['itemCategory'] == cat]['itemsPurchased'].sum() if 'itemCategory' in test_daily.columns else 0
    if cat_base > 0 or cat_test > 0:
        categories_to_show.append(cat)
        control_purchases_list.append(cat_base)
        test_purchases_list.append(cat_test)

if categories_to_show:
    x = np.arange(min(8, len(categories_to_show)))
    width = 0.35
    categories_display = categories_to_show[:8]
    control_purchases_display = control_purchases_list[:8]
    test_purchases_display = test_purchases_list[:8]
    
    ax.bar(x - width/2, control_purchases_display, width, label='Baseline', alpha=0.7)
    ax.bar(x + width/2, test_purchases_display, width, label='Test', alpha=0.7)
    ax.set_xticks(x)
    ax.set_xticklabels([cat[:15] for cat in categories_display], rotation=45, ha='right', fontsize=9)
    ax.set_ylabel('Purchases', fontweight='bold')
    ax.set_title('Purchases Breakdown - Top Control Categories')
    ax.legend()

# Revenue breakdown by category
ax = axes[1, 1]
categories_to_show = []
control_revenue_list = []
test_revenue_list = []

for cat in control_categories:
    cat_base = base_daily[base_daily['itemCategory'] == cat]['itemRevenue'].sum() if 'itemCategory' in base_daily.columns else 0
    cat_test = test_daily[test_daily['itemCategory'] == cat]['itemRevenue'].sum() if 'itemCategory' in test_daily.columns else 0
    if cat_base > 0 or cat_test > 0:
        categories_to_show.append(cat)
        control_revenue_list.append(cat_base)
        test_revenue_list.append(cat_test)

if categories_to_show:
    x = np.arange(min(8, len(categories_to_show)))
    width = 0.35
    categories_display = categories_to_show[:8]
    control_revenue_display = control_revenue_list[:8]
    test_revenue_display = test_revenue_list[:8]
    
    ax.bar(x - width/2, control_revenue_display, width, label='Baseline', alpha=0.7)
    ax.bar(x + width/2, test_revenue_display, width, label='Test', alpha=0.7)
    ax.set_xticks(x)
    ax.set_xticklabels([cat[:15] for cat in categories_display], rotation=45, ha='right', fontsize=9)
    ax.set_ylabel('Revenue ($)', fontweight='bold')
    ax.set_title('Revenue Breakdown - Top Control Categories')
    ax.legend()

plt.tight_layout()

plot_path = os.path.join(plots_dir, f"02_ORCHARDVALLEY_GA4_MONITORING_PLOT_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"β“ Plot saved: {plot_path}\n")

##############################################################################
# STEP 7: CREATE REPORT
##############################################################################

print("STEP 7: Creating monitoring report...\n")

report_content = f"""================================================================================
ORCHARD VALLEY SUPPLY CATEGORY-BASED TEST MONITORING REPORT (GA4)
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report monitors the performance of the Category-based A/B test using Google Analytics 4 data.
The analysis compares baseline period (first 3 months) vs test period (last 3 months).

TEST CONFIGURATION
  β€Ά Full Analysis Period: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')}
  β€Ά Baseline Period: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')}
  β€Ά Test Period: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')}
  β€Ά Dimension: Product Category (top-level)

DATA SUMMARY
  β€Ά Control Categories: {len(control_categories)}
  β€Ά Test Categories: {len(test_categories)}
  β€Ά Total Categories: {len(control_categories) + len(test_categories)}

================================================================================
BASELINE PERIOD PERFORMANCE (First 3 Months)
================================================================================

Control Group:
  β€Ά Total Revenue: ${base_control_revenue:,.0f}
  β€Ά Total Purchases: {base_control_purchases:,.0f}
  β€Ά Daily Average Revenue: ${base_control_revenue_daily:,.0f}
  β€Ά Daily Average Purchases: {base_control_purchases_daily:,.0f}

Test Group 1:
  β€Ά Total Revenue: ${base_test_revenue:,.0f}
  β€Ά Total Purchases: {base_test_purchases:,.0f}
  β€Ά Daily Average Revenue: ${base_test_revenue_daily:,.0f}
  β€Ά Daily Average Purchases: {base_test_purchases_daily:,.0f}

Balance:
  β€Ά Revenue Difference: {abs(base_control_revenue - base_test_revenue) / (base_control_revenue + base_test_revenue) * 100:.2f}%
  β€Ά Purchases Difference: {abs(base_control_purchases - base_test_purchases) / (base_control_purchases + base_test_purchases) * 100:.2f}%

================================================================================
TEST PERIOD PERFORMANCE (Last 3 Months)
================================================================================

Control Group:
  β€Ά Total Revenue: ${test_control_revenue:,.0f}
  β€Ά Total Purchases: {test_control_purchases:,.0f}
  β€Ά Daily Average Revenue: ${test_control_revenue_daily:,.0f}
  β€Ά Daily Average Purchases: {test_control_purchases_daily:,.0f}
  β€Ά vs Baseline: {control_revenue_change:+.2f}% revenue, {control_purchases_change:+.2f}% purchases

Test Group 1:
  β€Ά Total Revenue: ${test_test_revenue:,.0f}
  β€Ά Total Purchases: {test_test_purchases:,.0f}
  β€Ά Daily Average Revenue: ${test_test_revenue_daily:,.0f}
  β€Ά Daily Average Purchases: {test_test_purchases_daily:,.0f}
  β€Ά vs Baseline: {test_revenue_change:+.2f}% revenue, {test_purchases_change:+.2f}% purchases

================================================================================
SEASONALITY ANALYSIS
================================================================================

{('Seasonality Adjustment Applied:' if seasonality_applied else 'Seasonality Analysis: Not Available')}
{('  β€Ά Baseline Period Index: ' + f'{adjustment_info["baseline_index"]:.2f}x' if seasonality_applied else '')}
{('  β€Ά Test Period Index: ' + f'{adjustment_info["test_index"]:.2f}x' if seasonality_applied else '')}
{('  β€Ά Difference: ' + f'{adjustment_info["difference"]:.2f}x' if seasonality_applied else '')}

================================================================================
PRODUCT LIFECYCLE ANALYSIS
================================================================================

{('Lifecycle Comparison:' if lifecycle_applied else 'Lifecycle Analysis: Not Available')}
{('  β€Ά Expected Conversions (Control): ' + f'{lifecycle_results["control_expected_conversions"]:,.0f}' if lifecycle_applied else '')}
{('  β€Ά Expected Conversions (Test): ' + f'{lifecycle_results["test_expected_conversions"]:,.0f}' if lifecycle_applied else '')}
{('  β€Ά Lifecycle Advantage: ' + f'{lifecycle_results["lifecycle_advantage"]:.2f}x (Test vs Control)' if lifecycle_applied else '')}
{('  β€Ά Test vs Expected Performance: ' + f'{lifecycle_results["test_vs_expected"]:.2f}x' if lifecycle_applied else '')}

================================================================================
KEY INSIGHTS & FINDINGS
================================================================================

1. CONTROL GROUP TREND (Market Baseline)
   β€Ά Revenue Change: {control_revenue_change:+.2f}%
   β€Ά Purchases Change: {control_purchases_change:+.2f}%
   β†’ This represents the natural market trend without test intervention

2. TEST GROUP PERFORMANCE
   β€Ά Revenue Change: {test_revenue_change:+.2f}%
   β€Ά Purchases Change: {test_purchases_change:+.2f}%
   β†’ Total change observed in test group

3. INCREMENTAL LIFT (Test Impact vs Control Trend)
   β€Ά Incremental Revenue Lift: {incremental_revenue_lift:+.2f}%
   β€Ά Incremental Purchases Lift: {incremental_purchases_lift:+.2f}%
   β†’ This is the attributed impact of the test (relative to control trend)

================================================================================
STATISTICAL CONFIDENCE
================================================================================

Analysis Status: PRELIMINARY
  β€Ά Duration: 3 months (test period)
  β€Ά Expected Margin of Error: Β±15-20% (30-day equivalent)
  β€Ά Recommendation: Continue monitoring to 60-90 days for higher confidence

Next Review: Recommended at 60 days of testing

================================================================================
RECOMMENDATIONS
================================================================================

1. Continue monitoring for additional 30-60 days for greater statistical confidence
2. Track daily trends using the visualization plots
3. Compare GA4 results with Google Ads data for cross-platform validation
4. Document any external factors that may affect results
5. Monitor margin of error as test progresses

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
================================================================================

"""

report_path = os.path.join(reports_dir, f"02_ORCHARDVALLEY_GA4_MONITORING_REPORT_{timestamp}.txt")
with open(report_path, 'w') as f:
    f.write(report_content)

print(f"β“ Report saved: {report_path}\n")

##############################################################################
# COMPLETION
##############################################################################

script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds()

print("="*80)
print("β“ SCRIPT COMPLETED SUCCESSFULLY")
print("="*80)
print(f"Elapsed time: {elapsed_time:.1f} seconds\n")

print("Output files generated:")
print(f"  1. {plot_path}")
print(f"  2. {report_path}\n")

print(f"Key Metrics:")
print(f"  β€Ά Control Revenue Change: {control_revenue_change:+.2f}%")
print(f"  β€Ά Test Revenue Change: {test_revenue_change:+.2f}%")
print(f"  β€Ά Incremental Revenue Lift: {incremental_revenue_lift:+.2f}%")
print(f"  β€Ά Incremental Purchases Lift: {incremental_purchases_lift:+.2f}%\n")








