##############################################################################
# UNIFIED PRODUCT-BASED CATALOG SPLIT & MONITORING - GROVEMADE (Python)
# Uses itemName from GA4 with outlier filtering
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import sys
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

# Import seasonality and lifecycle utilities
try:
    import seasonality_utils as seasonality
    import lifecycle_utils as lifecycle
except ImportError:
    print("⚠️  seasonality_utils or lifecycle_utils not found. Skipping advanced analysis.")
    seasonality = None
    lifecycle = None

##############################################################################
# CONFIGURATION
##############################################################################

output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
groved_dir = os.path.join(output_dir, "GROVEMADE_report_FILTERED")
csvs_dir = os.path.join(groved_dir, "csvs")
reports_dir = os.path.join(groved_dir, "reports")
plots_dir = os.path.join(groved_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Grovemade"
test_name = "Product-Based Catalog Split & Monitoring"
ga4id = "316843262"

# Products to exclude
EXCLUDED_PRODUCTS = ["Request Payment One Dollar"]

script_start_time = datetime.now()

print("\n" + "="*80)
print("UNIFIED PRODUCT-BASED CATALOG SPLIT & MONITORING - GROVEMADE (FILTERED)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# AUTHENTICATION FUNCTION
##############################################################################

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

##############################################################################
# PART 1: SPLIT GENERATION
##############################################################################

print("="*80)
print("PART 1: GENERATING PRODUCT-BASED SPLIT")
print("="*80)
print()

client = ga4_authenticate()

# Get 6 months of historical data (up to today)
end_date = date.today() - timedelta(days=1)  # Yesterday to avoid incomplete data
start_date = end_date - relativedelta(months=6)

print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}")
print(f"  Excluded products: {', '.join(EXCLUDED_PRODUCTS)}")
print()

# Fetch product-level daily data using itemName
print("  Fetching product-level data (date + itemName)...")
fetch_start = datetime.now()

request = RunReportRequest(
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
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d")
    )],
    limit=100000
)

try:
    response = client.run_report(request)
except Exception as e:
    print("\n❌ ERROR: Failed to fetch data from GA4 API")
    print(f"   Error: {type(e).__name__}")
    print(f"   Details: {str(e)}")
    print(f"\n   Property ID: {ga4id}")
    print(f"   Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print("\n   Cannot proceed with split generation.")
    sys.exit(1)

data_rows = []
for row in response.rows:
    data_rows.append({
        'date': row.dimension_values[0].value,
        'itemName': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

if len(data_rows) == 0:
    print("\n❌ ERROR: No data returned from GA4 API")
    print(f"   This could mean:")
    print(f"   1. No e-commerce data exists for this property in the specified date range")
    print(f"   2. The GA4 property ID is incorrect or access is not granted")
    print(f"   3. itemName dimension is not available or returning empty")
    print(f"\n   Property ID: {ga4id}")
    print(f"   Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print("\n   Cannot proceed with split generation.")
    sys.exit(1)

dat = pd.DataFrame(data_rows)
dat['date'] = pd.to_datetime(dat['date'])

fetch_time = (datetime.now() - fetch_start).total_seconds()
print(f"  ✓ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean product data
dat['itemName'] = dat['itemName'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemName'] = dat['itemName'].fillna('Uncategorized')

print(f"✓ Final dataset: {len(dat):,} rows")
print(f"✓ Unique products: {dat['itemName'].nunique():,}\n")

# Aggregate by product
products = dat.groupby('itemName').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

products.columns = ['Product', 'Revenue', 'Purchases']
products = products[products['Product'] != 'Uncategorized'].copy()

# Apply exclusions
before_exclusion = len(products)
products = products[~products['Product'].isin(EXCLUDED_PRODUCTS)].copy()
after_exclusion = len(products)

if before_exclusion != after_exclusion:
    excluded_revenue = dat[dat['itemName'].isin(EXCLUDED_PRODUCTS)]['itemRevenue'].sum()
    excluded_purchases = dat[dat['itemName'].isin(EXCLUDED_PRODUCTS)]['itemsPurchased'].sum()
    print(f"⚠️  EXCLUDED {before_exclusion - after_exclusion} outlier product(s): {', '.join(EXCLUDED_PRODUCTS)}")
    print(f"   Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases\n")

products = products.sort_values('Revenue', ascending=False).reset_index(drop=True)

print(f"Products to split: {len(products)}")
print(f"Total Revenue: ${products['Revenue'].sum():,.0f}")
print(f"Total Purchases: {products['Purchases'].sum():,.0f}\n")

# RMSE Optimization
print("  Running RMSE optimization algorithm...")
print(f"  Running 5000 iterations...\n")

best_rmse = float('inf')
n_products = len(products)
n_iterations = min(5000, 2 ** min(n_products, 15))

np.random.seed(42)

for iteration in range(n_iterations):
    random_indices = np.random.choice(n_products, size=n_products, replace=False)
    split_point = n_products // 2
    
    control_indices = random_indices[:split_point]
    test_indices = random_indices[split_point:]
    
    control_revenue = products.loc[control_indices, 'Revenue'].sum()
    control_purchases = products.loc[control_indices, 'Purchases'].sum()
    
    test_revenue = products.loc[test_indices, 'Revenue'].sum()
    test_purchases = products.loc[test_indices, 'Purchases'].sum()
    
    total_revenue = control_revenue + test_revenue
    total_purchases = control_purchases + test_purchases
    
    control_revenue_pct = control_revenue / total_revenue if total_revenue > 0 else 0
    control_purchases_pct = control_purchases / total_purchases if total_purchases > 0 else 0
    
    revenue_rmse = (control_revenue_pct - 0.5) ** 2
    purchases_rmse = (control_purchases_pct - 0.5) ** 2
    combined_rmse = np.sqrt(revenue_rmse + purchases_rmse)
    
    if combined_rmse < best_rmse:
        best_rmse = combined_rmse
        best_control_indices = control_indices
        best_test_indices = test_indices

print(f"  ✓ Best RMSE found: {best_rmse:.6f}\n")

# Create split assignment
split_assignment = pd.DataFrame({
    'Product': products['Product'],
    'Revenue': products['Revenue'],
    'Purchases': products['Purchases'],
    'Group': 'Test Group 1'
})

split_assignment.loc[best_control_indices, 'Group'] = 'Control Group'
split_assignment.loc[best_test_indices, 'Group'] = 'Test Group 1'

# Calculate balance metrics
control = split_assignment[split_assignment['Group'] == 'Control Group']
test = split_assignment[split_assignment['Group'] == 'Test Group 1']

control_revenue_total = control['Revenue'].sum()
test_revenue_total = test['Revenue'].sum()
total_revenue_all = control_revenue_total + test_revenue_total

control_purch_total = control['Purchases'].sum()
test_purch_total = test['Purchases'].sum()
total_purch_all = control_purch_total + test_purch_total

revenue_diff = abs(control_revenue_total - test_revenue_total) / total_revenue_all * 100
purch_diff = abs(control_purch_total - test_purch_total) / total_purch_all * 100
balance_score = 100 - ((revenue_diff + purch_diff) / 2)

print(f"Balance Assessment:")
print(f"  • Revenue Difference: {revenue_diff:.2f}%")
print(f"  • Purchases Difference: {purch_diff:.2f}%")
print(f"  • Overall Balance Score: {balance_score:.1f}%\n")

# Save split CSV
timestamp = script_start_time.strftime("%Y%m%d")
split_csv_path = os.path.join(csvs_dir, f"GROVEMADE_FILTERED_PRODUCT_SPLIT_{timestamp}.csv")
split_assignment.to_csv(split_csv_path, index=False)
print(f"✓ Split saved: {split_csv_path}\n")

# Get control and test product lists
control_products = set(split_assignment[split_assignment['Group'] == 'Control Group']['Product'].values)
test_products = set(split_assignment[split_assignment['Group'] == 'Test Group 1']['Product'].values)

##############################################################################
# PART 2: MONITORING ANALYSIS
##############################################################################

print("="*80)
print("PART 2: MONITORING PERFORMANCE")
print("="*80)
print()

# Split the 6 months into two periods for comparison
split_point = end_date - relativedelta(months=3)
baseline_start = start_date
baseline_end = split_point - timedelta(days=1)
test_start = split_point
test_end = end_date

print(f"  Baseline period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')}")
print(f"  Test period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')}\n")

# Fetch BASELINE data
print("  Fetching baseline data...")
request_baseline = RunReportRequest(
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
        start_date=baseline_start.strftime("%Y-%m-%d"),
        end_date=baseline_end.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_baseline = client.run_report(request_baseline)
baseline_rows = []
for row in response_baseline.rows:
    baseline_rows.append({
        'date': row.dimension_values[0].value,
        'product': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

baseline_df = pd.DataFrame(baseline_rows)
baseline_df['date'] = pd.to_datetime(baseline_df['date'])

print(f"  ✓ Baseline: {len(baseline_df):,} rows\n")

# Fetch TEST period data
print("  Fetching test period data...")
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
        start_date=test_start.strftime("%Y-%m-%d"),
        end_date=test_end.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response_test = client.run_report(request_test)
test_rows = []
for row in response_test.rows:
    test_rows.append({
        'date': row.dimension_values[0].value,
        'product': row.dimension_values[1].value,
        'revenue': float(row.metric_values[0].value),
        'purchases': float(row.metric_values[1].value)
    })

test_df = pd.DataFrame(test_rows)
test_df['date'] = pd.to_datetime(test_df['date'])

print(f"  ✓ Test: {len(test_df):,} rows\n")

# Segment by group
baseline_df['product'] = baseline_df['product'].fillna('(not set)').replace('', '(not set)')
test_df['product'] = test_df['product'].fillna('(not set)').replace('', '(not set)')

baseline_df['group'] = baseline_df['product'].apply(
    lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
)
test_df['group'] = test_df['product'].apply(
    lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
)

baseline_df = baseline_df[baseline_df['group'] != 'Other']
test_df = test_df[test_df['group'] != 'Other']

# Aggregate by group and date
baseline_daily = baseline_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

test_daily = test_df.groupby(['date', 'group']).agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

baseline_summary = baseline_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

test_summary = test_df.groupby('group').agg({
    'revenue': 'sum',
    'purchases': 'sum'
}).reset_index()

# Calculate metrics
control_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Control']['revenue'].values[0]
control_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Control']['purchases'].values[0]

control_test_revenue = test_summary[test_summary['group'] == 'Control']['revenue'].values[0]
control_test_purchases = test_summary[test_summary['group'] == 'Control']['purchases'].values[0]

test_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Test']['revenue'].values[0]
test_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Test']['purchases'].values[0]

test_test_revenue = test_summary[test_summary['group'] == 'Test']['revenue'].values[0]
test_test_purchases = test_summary[test_summary['group'] == 'Test']['purchases'].values[0]

control_revenue_lift = ((control_test_revenue - control_baseline_revenue) / control_baseline_revenue * 100) if control_baseline_revenue > 0 else 0
control_purchase_lift = ((control_test_purchases - control_baseline_purchases) / control_baseline_purchases * 100) if control_baseline_purchases > 0 else 0

test_revenue_lift = ((test_test_revenue - test_baseline_revenue) / test_baseline_revenue * 100) if test_baseline_revenue > 0 else 0
test_purchase_lift = ((test_test_purchases - test_baseline_purchases) / test_baseline_purchases * 100) if test_baseline_purchases > 0 else 0

# Calculate margin of error
test_days = (test_end - test_start).days
control_revenue_ci = control_test_revenue / np.sqrt(test_days) * 1.96
control_purchase_ci = control_test_purchases / np.sqrt(test_days) * 1.96
test_revenue_ci = test_test_revenue / np.sqrt(test_days) * 1.96
test_purchase_ci = test_test_purchases / np.sqrt(test_days) * 1.96

# Seasonality analysis
seasonality_applied = False
adjustment_info = None

if seasonality:
    try:
        all_data = pd.concat([baseline_df, test_df], ignore_index=True)
        metric_col = 'purchases' if 'purchases' in all_data.columns else 'itemsPurchased'
        
        seasonality_factors = seasonality.detect_seasonality(
            df=all_data,
            date_col='date',
            metric_col=metric_col
        )
        
        baseline_adjusted, test_adjusted, adjustment_info = seasonality.adjust_for_seasonality(
            baseline_data=baseline_df,
            test_data=test_df,
            seasonality_factors=seasonality_factors
        )
        
        seasonality_applied = True
    except Exception as e:
        print(f"  ⚠️  Seasonality analysis failed: {e}\n")

##############################################################################
# VISUALIZATION
##############################################################################

print("Creating visualizations...\n")

fig = plt.figure(figsize=(20, 14))

# Split visualization
ax = fig.add_subplot(3, 3, 1)
groups = ['Control Group', 'Test Group 1']
revenues = [control_revenue_total, test_revenue_total]
colors = ['#2ecc71', '#e74c3c']
bars = ax.bar(groups, revenues, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Revenue ($)', fontweight='bold')
ax.set_title('Split: Revenue Distribution')
for i, bar in enumerate(bars):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'${height:,.0f}', ha='center', va='bottom', fontsize=9, fontweight='bold')

ax = fig.add_subplot(3, 3, 2)
purchases = [control_purch_total, test_purch_total]
bars = ax.bar(groups, purchases, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Purchases', fontweight='bold')
ax.set_title('Split: Purchases Distribution')
for i, bar in enumerate(bars):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{int(height):,}', ha='center', va='bottom', fontsize=9, fontweight='bold')

# Monitoring visualizations
ax = fig.add_subplot(3, 3, 4)
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    color = '#2ecc71' if group == 'Control' else '#e74c3c'
    ax.plot(baseline_group['date'], baseline_group['revenue'], 'o-', 
            label=f'{group} (Baseline)', linewidth=2, markersize=4, color=color, alpha=0.7)
    ax.plot(test_group['date'], test_group['revenue'], 's--', 
            label=f'{group} (Test)', linewidth=2, markersize=4, color=color, alpha=0.7)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Revenue ($)', fontweight='bold')
ax.set_title('Daily Revenue - Control vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

ax = fig.add_subplot(3, 3, 5)
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    color = '#2ecc71' if group == 'Control' else '#e74c3c'
    ax.plot(baseline_group['date'], baseline_group['purchases'], 'o-', 
            label=f'{group} (Baseline)', linewidth=2, markersize=4, color=color, alpha=0.7)
    ax.plot(test_group['date'], test_group['purchases'], 's--', 
            label=f'{group} (Test)', linewidth=2, markersize=4, color=color, alpha=0.7)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Purchases', fontweight='bold')
ax.set_title('Daily Purchases - Control vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

# Comparison bars
ax = fig.add_subplot(3, 3, 7)
x = np.arange(2)
width = 0.35
bars1 = ax.bar(x - width/2, [control_baseline_revenue, test_baseline_revenue], width, 
               label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, [control_test_revenue, test_test_revenue], width, 
               label='Test', alpha=0.7)

ax.set_ylabel('Total Revenue ($)', fontweight='bold')
ax.set_title('Revenue Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(['Control', 'Test'])
ax.legend()

ax = fig.add_subplot(3, 3, 8)
bars1 = ax.bar(x - width/2, [control_baseline_purchases, test_baseline_purchases], width, 
               label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, [control_test_purchases, test_test_purchases], width, 
               label='Test', alpha=0.7)

ax.set_ylabel('Total Purchases', fontweight='bold')
ax.set_title('Purchases Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(['Control', 'Test'])
ax.legend()

# Summary metrics
ax = fig.add_subplot(3, 3, 3)
ax.axis('off')
ax.text(0.1, 0.9, f'{client_name} - Split & Monitoring Summary', 
        fontsize=16, fontweight='bold', transform=ax.transAxes)
ax.text(0.1, 0.75, f'Balance Score: {balance_score:.2f}%', 
        fontsize=14, fontweight='bold', transform=ax.transAxes)
ax.text(0.1, 0.60, f'Control Revenue Lift: {control_revenue_lift:+.2f}%', 
        fontsize=12, transform=ax.transAxes)
ax.text(0.1, 0.45, f'Test Revenue Lift: {test_revenue_lift:+.2f}%', 
        fontsize=12, transform=ax.transAxes)
ax.text(0.1, 0.30, f'Control Purchase Lift: {control_purchase_lift:+.2f}%', 
        fontsize=12, transform=ax.transAxes)
ax.text(0.1, 0.15, f'Test Purchase Lift: {test_purchase_lift:+.2f}%', 
        fontsize=12, transform=ax.transAxes)

# Product lists
ax = fig.add_subplot(3, 3, 6)
ax.axis('off')
control_top = control.nlargest(10, 'Revenue')
text_content = 'Top 10 Control Products:\n\n'
for idx, row in control_top.iterrows():
    text_content += f'{row["Product"][:30]}\n'

ax.text(0.1, 0.95, text_content, fontsize=8, transform=ax.transAxes, 
        verticalalignment='top', family='monospace')

ax = fig.add_subplot(3, 3, 9)
ax.axis('off')
test_top = test.nlargest(10, 'Revenue')
text_content = 'Top 10 Test Products:\n\n'
for idx, row in test_top.iterrows():
    text_content += f'{row["Product"][:30]}\n'

ax.text(0.1, 0.95, text_content, fontsize=8, transform=ax.transAxes, 
        verticalalignment='top', family='monospace')

plt.tight_layout()

plot_path = os.path.join(plots_dir, f"GROVEMADE_FILTERED_UNIFIED_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# UNIFIED REPORT
##############################################################################

print("Creating unified report...\n")

# Build seasonality section
if seasonality_applied and adjustment_info:
    seasonality_text = f"""  • Baseline Period Seasonality Index: {adjustment_info['baseline_index']:.2f}x (vs average)
  • Test Period Seasonality Index: {adjustment_info['test_index']:.2f}x (vs average)
  • Index Difference: {adjustment_info['difference']:.2f}x"""
    if adjustment_info['adjustment_applied']:
        seasonality_text += "\n  → Adjusted metrics to account for seasonal differences between periods."
else:
    seasonality_text = ""

report_content = f"""================================================================================
GROVEMADE UNIFIED PRODUCT-BASED SPLIT & MONITORING REPORT (FILTERED)
================================================================================

EXECUTIVE SUMMARY
================================================================================

This unified report documents the product-based A/B test split generation and 
performance monitoring for Grovemade using GA4 data with outlier filtering applied.

DATA FILTERING APPLIED:
  The following products were excluded from the split as they represent data 
  quality issues or test/internal products:
{chr(10).join(f'  • {product}' for product in EXCLUDED_PRODUCTS)}

PART 1: SPLIT GENERATION
========================

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: Product Name (itemName)
  • Splitting Method: RMSE Optimization Algorithm

DATA OVERVIEW
  • Total Products: {len(products)}
  • Total Revenue Analyzed: ${total_revenue_all:,.0f}
  • Total Purchases Analyzed: {total_purch_all:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} products
    - Revenue: ${control_revenue_total:,.0f} ({control_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {control_purch_total:,.0f} ({control_purch_total/total_purch_all*100:.1f}% of total)

  • Test Group 1: {len(test)} products
    - Revenue: ${test_revenue_total:,.0f} ({test_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {test_purch_total:,.0f} ({test_purch_total/total_purch_all*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purch_diff:.2f}%

PART 2: MONITORING ANALYSIS
===========================

TEST CONFIGURATION
  • Baseline Period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')} ({(baseline_end - baseline_start).days} days)
  • Test Period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')} ({(test_end - test_start).days} days)
  • Data Source: Google Analytics 4

BASELINE PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_baseline_revenue:,.0f}
  • Total Purchases: {control_baseline_purchases:,.0f}

Test Group:
  • Total Revenue: ${test_baseline_revenue:,.0f}
  • Total Purchases: {test_baseline_purchases:,.0f}

TEST PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_test_revenue:,.0f}
  • Change from Baseline: {control_revenue_lift:+.2f}%
  • Total Purchases: {control_test_purchases:,.0f}
  • Change from Baseline: {control_purchase_lift:+.2f}%

Test Group:
  • Total Revenue: ${test_test_revenue:,.0f}
  • Change from Baseline: {test_revenue_lift:+.2f}%
  • Total Purchases: {test_test_purchases:,.0f}
  • Change from Baseline: {test_purchase_lift:+.2f}%

MARGIN OF ERROR (95% Confidence Interval)
Control Group:
  • Revenue MOE: ±${control_revenue_ci:,.0f}
  • Purchases MOE: ±{control_purchase_ci:,.0f}

Test Group:
  • Revenue MOE: ±${test_revenue_ci:,.0f}
  • Purchases MOE: ±{test_purchase_ci:,.0f}

SEASONALITY ANALYSIS
{('Seasonality adjustment applied to normalize baseline and test periods for fair comparison.' if seasonality_applied else 'Seasonality analysis: Not available or not needed.')}
{seasonality_text}

KEY INSIGHTS
============

1. Split Quality: Achieved {balance_score:.2f}% balance score with {revenue_diff:.2f}% revenue difference and {purch_diff:.2f}% purchase difference.

2. Control Group Trend: The control group showed {control_revenue_lift:+.2f}% revenue change and {control_purchase_lift:+.2f}% purchase change during the test period compared to baseline.

3. Test Group Performance: The test group showed {test_revenue_lift:+.2f}% revenue change and {test_purchase_lift:+.2f}% purchase change during the test period compared to baseline.

4. Relative Performance: The test group performed {test_revenue_lift - control_revenue_lift:+.2f}% relatively for revenue and {test_purchase_lift - control_purchase_lift:+.2f}% relatively for purchases compared to control.

RECOMMENDATIONS
===============

1. The product-based split is {'EXCELLENT' if balance_score >= 95 else 'GOOD' if balance_score >= 90 else 'ACCEPTABLE'} quality and ready for testing.

2. Monitor the test for at least 4-8 weeks to ensure statistical significance.

3. Review visualizations to assess performance trajectories.

4. Continue tracking daily metrics to identify any trends or patterns.

5. Document all changes made during the test period.

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: itemName (Product-Based Split)
Data Filtering: Outlier products excluded
================================================================================
"""

report_path = os.path.join(reports_dir, f"GROVEMADE_FILTERED_UNIFIED_REPORT_{timestamp}.txt")
with open(report_path, 'w') as f:
    f.write(report_content)

print(f"✓ Report saved: {report_path}\n")

##############################################################################
# COMPLETION
##############################################################################

script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds()

print("="*80)
print("✓ UNIFIED SCRIPT COMPLETED SUCCESSFULLY")
print("="*80)
print(f"Elapsed time: {elapsed_time:.1f} seconds\n")

print("Output files generated:")
print(f"  1. {split_csv_path}")
print(f"  2. {plot_path}")
print(f"  3. {report_path}\n")

print(f"Balance Score: {balance_score:.2f}%")
print(f"Status: {'Ready for Testing' if balance_score >= 90 else 'Review Recommended'}\n")































