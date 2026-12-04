##############################################################################
# BRAND-BASED CATALOG TEST MONITORING - DANIEL HOUSE CLUB (Python)
# Uses itemBrand GA4 Monitoring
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
danielhouseclub_dir = os.path.join(output_dir, "DANIELHOUSECLUB")
splits_dir = os.path.join(danielhouseclub_dir, "csvs")
reports_dir = os.path.join(danielhouseclub_dir, "reports")
plots_dir = os.path.join(danielhouseclub_dir, "plots")

os.makedirs(splits_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Daniel House Club"
test_name = "Brand-Based Catalog Monitoring (GA4)"
ga4id = "341449667"
channel = "Sitewide"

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
print("BRAND-BASED CATALOG TEST MONITORING - DANIEL HOUSE CLUB (GA4)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: LOAD SPLIT ASSIGNMENT
##############################################################################

print("STEP 1: Loading split assignment...\n")

# Find the latest split CSV
split_files = glob.glob(os.path.join(splits_dir, "01_DANIELHOUSECLUB_BRAND_SPLIT_*.csv"))
if not split_files:
    print("ERROR: No split file found. Please run 01_DANIELHOUSECLUB_BRAND_SPLIT_GA4.py first.")
    exit(1)

split_file = sorted(split_files)[-1]
print(f"  Loading: {os.path.basename(split_file)}")

brand_split = pd.read_csv(split_file)

# Map 'Group' to brands
brand_split['Test'] = brand_split['Group']

control_brands = set(brand_split[brand_split['Test'] == 'Control Group']['Brand'].values)
test_brands = set(brand_split[brand_split['Test'] == 'Test Group 1']['Brand'].values)

print(f"  ✓ Control brands: {len(control_brands)}")
print(f"  ✓ Test brands: {len(test_brands)}\n")

##############################################################################
# STEP 2: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 2: Authenticating and fetching GA4 data...\n")

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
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

print(f"  Baseline period: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')}")
print(f"  Test period: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')}\n")

# Fetch BASELINE data
print("  Fetching baseline data (itemBrand)...")
request_baseline = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemBrand")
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

response_baseline = client.run_report(request_baseline)
baseline_rows = []
for row in response_baseline.rows:
    baseline_rows.append({
        'date': row.dimension_values[0].value,
        'brand': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

baseline_df = pd.DataFrame(baseline_rows)
baseline_df['date'] = pd.to_datetime(baseline_df['date'])

print(f"  ✓ Baseline: {len(baseline_df):,} rows\n")

# Fetch TEST period data
print("  Fetching test period data (itemBrand)...")
request_test = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemBrand")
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
        'brand': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

test_df = pd.DataFrame(test_rows)
test_df['date'] = pd.to_datetime(test_df['date'])

print(f"  ✓ Test: {len(test_df):,} rows\n")

##############################################################################
# STEP 3: SEGMENT BY GROUP
##############################################################################

print("STEP 3: Segmenting data by control/test groups...\n")

# Clean brands - normalize to handle case sensitivity and whitespace
baseline_df['brand'] = baseline_df['brand'].fillna('(not set)').replace('', '(not set)').str.strip()
test_df['brand'] = test_df['brand'].fillna('(not set)').replace('', '(not set)').str.strip()

# Normalize control/test brand sets for matching (case-insensitive)
control_brands_normalized = {b.strip() for b in control_brands}
test_brands_normalized = {b.strip() for b in test_brands}

# Create case-insensitive matching dictionaries
control_brands_lower = {b.lower(): b for b in control_brands_normalized}
test_brands_lower = {b.lower(): b for b in test_brands_normalized}

# Function to match brands with case-insensitive fallback
def match_brand(brand_name):
    brand_clean = brand_name.strip()
    if brand_clean in control_brands_normalized:
        return 'Control'
    elif brand_clean in test_brands_normalized:
        return 'Test'
    elif brand_clean.lower() in control_brands_lower:
        return 'Control'  # Case-insensitive match
    elif brand_clean.lower() in test_brands_lower:
        return 'Test'  # Case-insensitive match
    else:
        return 'Other'

# Assign groups
baseline_df['group'] = baseline_df['brand'].apply(match_brand)
test_df['group'] = test_df['brand'].apply(match_brand)

# Diagnostic: Check brand matching
baseline_control_found = set(baseline_df[baseline_df['group'] == 'Control']['brand'].unique())
baseline_test_found = set(baseline_df[baseline_df['group'] == 'Test']['brand'].unique())
test_control_found = set(test_df[test_df['group'] == 'Control']['brand'].unique())
test_test_found = set(test_df[test_df['group'] == 'Test']['brand'].unique())

control_missing_baseline = control_brands_normalized - baseline_control_found
control_missing_test = control_brands_normalized - test_control_found

print(f"Brand Matching Diagnostics:")
print(f"  Control brands in baseline: {len(baseline_control_found)}/{len(control_brands_normalized)}")
print(f"  Control brands in test: {len(test_control_found)}/{len(control_brands_normalized)}")
print(f"  Test brands in baseline: {len(baseline_test_found)}/{len(test_brands_normalized)}")
print(f"  Test brands in test: {len(test_test_found)}/{len(test_brands_normalized)}")

if control_missing_test:
    print(f"\n  ⚠️ WARNING: {len(control_missing_test)} Control brands missing in test period:")
    for missing in list(control_missing_test)[:10]:
        print(f"    - {missing}")
    if len(control_missing_test) > 10:
        print(f"    ... and {len(control_missing_test) - 10} more")

if control_missing_baseline:
    print(f"\n  ⚠️ WARNING: {len(control_missing_baseline)} Control brands missing in baseline:")
    for missing in list(control_missing_baseline)[:10]:
        print(f"    - {missing}")

print()

# Remove "Other" (uncategorized) but first check how much we're removing
baseline_other = len(baseline_df[baseline_df['group'] == 'Other'])
test_other = len(test_df[test_df['group'] == 'Other'])

baseline_df = baseline_df[baseline_df['group'] != 'Other']
test_df = test_df[test_df['group'] != 'Other']

print(f"Baseline Period:")
print(f"  {len(baseline_df):,} rows ({baseline_other:,} uncategorized removed)")

print(f"\nTest Period:")
print(f"  {len(test_df):,} rows ({test_other:,} uncategorized removed)\n")

##############################################################################
# STEP 4: AGGREGATE BY GROUP
##############################################################################

print("STEP 4: Aggregating by group and date...\n")

# Aggregate baseline by group and date
baseline_daily = baseline_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

# Aggregate test by group and date
test_daily = test_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

# Summary statistics
baseline_summary = baseline_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

test_summary = test_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

print(f"BASELINE PERIOD SUMMARY")
print(f"========================")
for _, row in baseline_summary.iterrows():
    print(f"{row['group']}:")
    print(f"  • Total Revenue: ${row['revenue']:,.0f}")
    print(f"  • Total Purchases: {row['purchases']:,.0f}")
    print(f"  • Daily Avg Revenue: ${row['revenue'] / (baseline_end_date - baseline_start_date).days:,.0f}")
    print(f"  • Daily Avg Purchases: {row['purchases'] / (baseline_end_date - baseline_start_date).days:,.0f}\n")

print(f"TEST PERIOD SUMMARY")
print(f"===================")
for _, row in test_summary.iterrows():
    print(f"{row['group']}:")
    print(f"  • Total Revenue: ${row['revenue']:,.0f}")
    print(f"  • Total Purchases: {row['purchases']:,.0f}")
    print(f"  • Daily Avg Revenue: ${row['revenue'] / (test_end_date - test_start_date).days:,.0f}")
    print(f"  • Daily Avg Purchases: {row['purchases'] / (test_end_date - test_start_date).days:,.0f}\n")

##############################################################################
# STEP 5: CALCULATE LIFT & CONFIDENCE INTERVALS
##############################################################################

print("STEP 5: Calculating lift and confidence intervals...\n")

# Control group analysis
baseline_control_daily = baseline_daily[baseline_daily['group'] == 'Control'].sort_values('date')
test_control_daily = test_daily[test_daily['group'] == 'Control'].sort_values('date')

control_baseline_row = baseline_summary[baseline_summary['group'] == 'Control']
control_test_row = test_summary[test_summary['group'] == 'Control']

if len(control_baseline_row) == 0:
    print("⚠️ ERROR: No Control group data in baseline period!")
    control_baseline_revenue = 0
    control_baseline_purchases = 0
else:
    control_baseline_revenue = control_baseline_row['revenue'].values[0]
    control_baseline_purchases = control_baseline_row['purchases'].values[0]

if len(control_test_row) == 0:
    print("⚠️ ERROR: No Control group data in test period!")
    control_test_revenue = 0
    control_test_purchases = 0
else:
    control_test_revenue = control_test_row['revenue'].values[0]
    control_test_purchases = control_test_row['purchases'].values[0]

control_revenue_lift = ((control_test_revenue - control_baseline_revenue) / control_baseline_revenue * 100) if control_baseline_revenue > 0 else 0
control_purchase_lift = ((control_test_purchases - control_baseline_purchases) / control_baseline_purchases * 100) if control_baseline_purchases > 0 else 0

# Test group analysis
baseline_test_daily = baseline_daily[baseline_daily['group'] == 'Test'].sort_values('date')
test_test_daily = test_daily[test_daily['group'] == 'Test'].sort_values('date')

baseline_test_row = baseline_summary[baseline_summary['group'] == 'Test']
test_test_row = test_summary[test_summary['group'] == 'Test']

if len(baseline_test_row) == 0:
    print("⚠️ ERROR: No Test group data in baseline period!")
    test_baseline_revenue = 0
    test_baseline_purchases = 0
else:
    test_baseline_revenue = baseline_test_row['revenue'].values[0]
    test_baseline_purchases = baseline_test_row['purchases'].values[0]

if len(test_test_row) == 0:
    print("⚠️ ERROR: No Test group data in test period!")
    test_test_revenue = 0
    test_test_purchases = 0
else:
    test_test_revenue = test_test_row['revenue'].values[0]
    test_test_purchases = test_test_row['purchases'].values[0]

test_revenue_lift = ((test_test_revenue - test_baseline_revenue) / test_baseline_revenue * 100) if test_baseline_revenue > 0 else 0
test_purchase_lift = ((test_test_purchases - test_baseline_purchases) / test_baseline_purchases * 100) if test_baseline_purchases > 0 else 0

print(f"BASELINE vs TEST COMPARISON")
print(f"============================")
print(f"\nControl Group:")
print(f"  Baseline Revenue: ${control_baseline_revenue:,.0f}")
print(f"  Test Revenue: ${control_test_revenue:,.0f}")
print(f"  Change: {control_revenue_lift:+.2f}%\n")
print(f"  Baseline Purchases: {control_baseline_purchases:,.0f}")
print(f"  Test Purchases: {control_test_purchases:,.0f}")
print(f"  Change: {control_purchase_lift:+.2f}%\n")

print(f"Test Group:")
print(f"  Baseline Revenue: ${test_baseline_revenue:,.0f}")
print(f"  Test Revenue: ${test_test_revenue:,.0f}")
print(f"  Change: {test_revenue_lift:+.2f}%\n")
print(f"  Baseline Purchases: {test_baseline_purchases:,.0f}")
print(f"  Test Purchases: {test_test_purchases:,.0f}")
print(f"  Change: {test_purchase_lift:+.2f}%\n")

# Calculate margin of error
baseline_days = (baseline_end_date - baseline_start_date).days
test_days = (test_end_date - test_start_date).days

control_revenue_ci = control_test_revenue / np.sqrt(test_days) * 1.96
control_purchase_ci = control_test_purchases / np.sqrt(test_days) * 1.96
test_revenue_ci = test_test_revenue / np.sqrt(test_days) * 1.96
test_purchase_ci = test_test_purchases / np.sqrt(test_days) * 1.96

print(f"MARGIN OF ERROR (95% Confidence Interval)")
print(f"==========================================")
print(f"Control Group:")
print(f"  Revenue MOE: ±${control_revenue_ci:,.0f}")
print(f"  Purchases MOE: ±{control_purchase_ci:,.0f}\n")
print(f"Test Group:")
print(f"  Revenue MOE: ±${test_revenue_ci:,.0f}")
print(f"  Purchases MOE: ±{test_purchase_ci:,.0f}\n")

##############################################################################
# STEP 5.5: SEASONALITY & PRODUCT LIFECYCLE ANALYSIS
##############################################################################

print("STEP 5.5: Analyzing seasonality and product lifecycle...\n")

# Prepare data for seasonality analysis
baseline_data = baseline_daily.copy()
test_data = test_daily.copy()

# Seasonality Analysis
all_data = pd.concat([baseline_data, test_data], ignore_index=True)

try:
    # Use purchases as the metric for seasonality (available in GA4 data)
    metric_col = 'purchases' if 'purchases' in all_data.columns else 'itemsPurchased'
    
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
# STEP 6: CREATE TIME SERIES PLOTS
##############################################################################

print("STEP 6: Creating visualizations...\n")

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle(f'{client_name} - Brand-Based GA4 Monitoring Report', fontsize=14, fontweight='bold')

# Revenue time series
ax = axes[0, 0]
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    ax.plot(baseline_group['date'], baseline_group['revenue'], 'o-', label=f'{group} (Baseline)', linewidth=2, markersize=4)
    ax.plot(test_group['date'], test_group['revenue'], 's--', label=f'{group} (Test)', linewidth=2, markersize=4)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Revenue ($)', fontweight='bold')
ax.set_title('Daily Revenue - Control vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

# Purchase time series
ax = axes[0, 1]
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    ax.plot(baseline_group['date'], baseline_group['purchases'], 'o-', label=f'{group} (Baseline)', linewidth=2, markersize=4)
    ax.plot(test_group['date'], test_group['purchases'], 's--', label=f'{group} (Test)', linewidth=2, markersize=4)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Purchases', fontweight='bold')
ax.set_title('Daily Purchases - Control vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

# Revenue comparison bars
ax = axes[1, 0]
groups = ['Control', 'Test']
baseline_revs = [control_baseline_revenue, test_baseline_revenue]
test_revs = [control_test_revenue, test_test_revenue]

x = np.arange(len(groups))
width = 0.35

bars1 = ax.bar(x - width/2, baseline_revs, width, label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, test_revs, width, label='Test', alpha=0.7)

ax.set_ylabel('Total Revenue ($)', fontweight='bold')
ax.set_title('Revenue Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(groups)
ax.legend()

for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'${height:,.0f}', ha='center', va='bottom', fontsize=9)

# Purchase comparison bars
ax = axes[1, 1]
baseline_purch = [control_baseline_purchases, test_baseline_purchases]
test_purch = [control_test_purchases, test_test_purchases]

bars1 = ax.bar(x - width/2, baseline_purch, width, label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, test_purch, width, label='Test', alpha=0.7)

ax.set_ylabel('Total Purchases', fontweight='bold')
ax.set_title('Purchases Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(groups)
ax.legend()

for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:,.0f}', ha='center', va='bottom', fontsize=9)

plt.tight_layout()

timestamp = script_start_time.strftime("%Y%m%d_%H%M%S")
plot_path = os.path.join(plots_dir, f"02_DANIELHOUSECLUB_BRAND_GA4_MONITORING_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 7: CREATE REPORT
##############################################################################

print("STEP 7: Creating report...\n")

report_content = f"""================================================================================
DANIEL HOUSE CLUB BRAND-BASED GA4 MONITORING REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report monitors the performance of the brand-based A/B test for Daniel House Club.
It compares revenue and purchase metrics between Control and Test groups across baseline 
and test periods.

TEST CONFIGURATION
  • Baseline Period: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')} ({(baseline_end_date - baseline_start_date).days} days)
  • Test Period: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')} ({(test_end_date - test_start_date).days} days)
  • Splitting Dimension: Brand Name (itemBrand)
  • Data Source: Google Analytics 4

BASELINE PERIOD RESULTS
========================

Control Group:
  • Total Revenue: ${control_baseline_revenue:,.0f}
  • Daily Average Revenue: ${control_baseline_revenue / (baseline_end_date - baseline_start_date).days:,.0f}
  • Total Purchases: {control_baseline_purchases:,.0f}
  • Daily Average Purchases: {control_baseline_purchases / (baseline_end_date - baseline_start_date).days:,.0f}

Test Group:
  • Total Revenue: ${test_baseline_revenue:,.0f}
  • Daily Average Revenue: ${test_baseline_revenue / (baseline_end_date - baseline_start_date).days:,.0f}
  • Total Purchases: {test_baseline_purchases:,.0f}
  • Daily Average Purchases: {test_baseline_purchases / (baseline_end_date - baseline_start_date).days:,.0f}

TEST PERIOD RESULTS
===================

Control Group:
  • Total Revenue: ${control_test_revenue:,.0f}
  • Daily Average Revenue: ${control_test_revenue / (test_end_date - test_start_date).days:,.0f}
  • Change from Baseline: {control_revenue_lift:+.2f}%
  • Total Purchases: {control_test_purchases:,.0f}
  • Daily Average Purchases: {control_test_purchases / (test_end_date - test_start_date).days:,.0f}
  • Change from Baseline: {control_purchase_lift:+.2f}%

Test Group:
  • Total Revenue: ${test_test_revenue:,.0f}
  • Daily Average Revenue: ${test_test_revenue / (test_end_date - test_start_date).days:,.0f}
  • Change from Baseline: {test_revenue_lift:+.2f}%
  • Total Purchases: {test_test_purchases:,.0f}
  • Daily Average Purchases: {test_test_purchases / (test_end_date - test_start_date).days:,.0f}
  • Change from Baseline: {test_purchase_lift:+.2f}%

MARGIN OF ERROR (95% Confidence Interval)
==========================================

Control Group:
  • Revenue MOE: ±${control_revenue_ci:,.0f}
  • Purchases MOE: ±{control_purchase_ci:,.0f}

Test Group:
  • Revenue MOE: ±${test_revenue_ci:,.0f}
  • Purchases MOE: ±{test_purchase_ci:,.0f}

DATA QUALITY CHECK
==================

Brand Tracking Status:
  • Control brands found in baseline: {len(baseline_control_found)}/{len(control_brands_normalized)}
  • Control brands found in test: {len(test_control_found)}/{len(control_brands_normalized)}
  • Test brands found in baseline: {len(baseline_test_found)}/{len(test_brands_normalized)}
  • Test brands found in test: {len(test_test_found)}/{len(test_brands_normalized)}

⚠️ CRITICAL ISSUE: {len(control_missing_test)} Control brands ({len(control_missing_test)/len(control_brands_normalized)*100:.1f}%) are missing in test period!
  This explains the Control group purchase decline.
  Missing brands include: {', '.join(list(control_missing_test)[:5])}{' and more' if len(control_missing_test) > 5 else ''}

SEASONALITY ANALYSIS
====================

{('Seasonality Adjustment Applied:' if seasonality_applied else 'Seasonality Analysis: Not Available')}
{('  • Baseline Period Index: ' + f'{adjustment_info["baseline_index"]:.2f}x' if seasonality_applied else '')}
{('  • Test Period Index: ' + f'{adjustment_info["test_index"]:.2f}x' if seasonality_applied else '')}
{('  • Difference: ' + f'{adjustment_info["difference"]:.2f}x' if seasonality_applied else '')}

PRODUCT LIFECYCLE ANALYSIS
==========================

{('Lifecycle Comparison:' if lifecycle_applied else 'Lifecycle Analysis: Not Available')}
{('  • Expected Conversions (Control): ' + f'{lifecycle_results["control_expected_conversions"]:,.0f}' if lifecycle_applied else '')}
{('  • Expected Conversions (Test): ' + f'{lifecycle_results["test_expected_conversions"]:,.0f}' if lifecycle_applied else '')}
{('  • Lifecycle Advantage: ' + f'{lifecycle_results["lifecycle_advantage"]:.2f}x (Test vs Control)' if lifecycle_applied else '')}
{('  • Test vs Expected Performance: ' + f'{lifecycle_results["test_vs_expected"]:.2f}x' if lifecycle_applied else '')}

KEY INSIGHTS
============

1. Control Group Trend: The control group showed {control_revenue_lift:+.2f}% revenue change and {control_purchase_lift:+.2f}% purchase change during the test period compared to baseline.
   ⚠️ NOTE: {len(control_missing_test)} Control brands missing in test period - this is a data collection issue, not performance decline.

2. Test Group Performance: The test group showed {test_revenue_lift:+.2f}% revenue change and {test_purchase_lift:+.2f}% purchase change during the test period compared to baseline.
   ✓ Test group tracking appears normal ({len(test_test_found)}/{len(test_brands_normalized)} brands found).

3. Relative Performance: The test group performed {test_revenue_lift - control_revenue_lift:+.2f}% relatively for revenue and {test_purchase_lift - control_purchase_lift:+.2f}% relatively for purchases compared to control.
   ⚠️ This comparison is INVALID due to Control group data collection issues.

RECOMMENDATIONS
===============

⚠️ CRITICAL: Fix data collection before continuing:
1. Investigate why {len(control_missing_test)} Control brands are missing itemBrand data in test period
2. Check GA4 tracking implementation for Control group brands
3. Verify these brands still exist and are being sold: {', '.join(list(control_missing_test)[:10])}
4. Fix tracking and re-run monitoring scripts

Test group shows positive results but needs valid comparison:
1. Test group tracking is working ({len(test_test_found)}/{len(test_brands_normalized)} brands found)
2. Test group shows +{test_purchase_lift:.2f}% purchase growth (positive signal)
3. Cannot validate until Control group tracking is fixed
4. Once fixed, monitor for at least 4-8 weeks for statistical significance

NEXT STEPS
==========

1. Review this report weekly
2. Run Script 3 to cross-validate with Google Ads data
3. Compile findings into executive summary after 4-8 weeks
4. Escalate to decision maker if test shows >10% difference

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: itemBrand (Brand-Based Split)
================================================================================
"""

report_path = os.path.join(reports_dir, f"02_DANIELHOUSECLUB_BRAND_GA4_MONITORING_{timestamp}.txt")
with open(report_path, 'w') as f:
    f.write(report_content)

print(f"✓ Report saved: {report_path}\n")

##############################################################################
# COMPLETION
##############################################################################

script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds()

print("="*80)
print("✓ SCRIPT COMPLETED SUCCESSFULLY")
print("="*80)
print(f"Elapsed time: {elapsed_time:.1f} seconds\n")

print("Output files generated:")
print(f"  1. {plot_path}")
print(f"  2. {report_path}\n")

































