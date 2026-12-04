##############################################################################
# CATEGORY3-BASED CATALOG SPLIT - SKID STEER SOLUTIONS (Python)
# Uses itemCategory3 from GA4 - EXACT SAME METHOD AS MONKEYSPORTS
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
test_name = "Category3-Based Catalog Split"
ga4id = "347386050"

script_start_time = datetime.now()

print("\n" + "="*80)
print("CATEGORY3-BASED CATALOG SPLIT - SKID STEER SOLUTIONS")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 1: Authenticating and fetching GA4 data...")
print("  (Using exact same method as MonkeySports)\n")

def ga4_authenticate():
    """Authenticate with GA4 API - uses same cached token as R scripts"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    # Use .secrets folder (same as R script) - this is where ga_auth caches tokens
    secrets_dir = os.path.join(r"C:\Users\User\Documents\GeoStatbid", ".secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    
    # Python token - store in same .secrets directory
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

# Get 6 months of historical data (using fixed date for consistency)
end_date = date(2024, 10, 28) - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

# Fetch category3-level daily data
print("  Fetching category3-level data (date + itemCategory3)...")
fetch_start = datetime.now()

request = RunReportRequest(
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
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d")
    )],
    limit=100000
)

response = client.run_report(request)

data_rows = []
for row in response.rows:
    data_rows.append({
        'date': row.dimension_values[0].value,
        'itemCategory3': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dat = pd.DataFrame(data_rows)
dat['date'] = pd.to_datetime(dat['date'])

fetch_time = (datetime.now() - fetch_start).total_seconds()
print(f"  ✓ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean category data
dat['itemCategory3'] = dat['itemCategory3'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemCategory3'] = dat['itemCategory3'].fillna('Uncategorized')

print(f"✓ Final dataset: {len(dat):,} rows")
print(f"✓ Unique categories: {dat['itemCategory3'].nunique():,}\n")

##############################################################################
# STEP 2: PREPARE DATA FOR OPTIMIZATION
##############################################################################

print("STEP 2: Preparing data for optimization...\n")

# Use ALL 6 months for category assignment
dat0 = dat.copy()

# Aggregate by category (all dates combined)
categories = dat0.groupby('itemCategory3').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

categories.columns = ['Category', 'Revenue', 'Purchases']

# Remove uncategorized entries (treat separately if needed)
categories = categories[categories['Category'] != 'Uncategorized'].copy()

# Sort by revenue
categories = categories.sort_values('Revenue', ascending=False).reset_index(drop=True)

print(f"Categories to split: {len(categories)}")
print(f"Total Revenue: ${categories['Revenue'].sum():,.0f}")
print(f"Total Purchases: {categories['Purchases'].sum():,.0f}\n")

##############################################################################
# STEP 3: OPTIMIZATION - FIND BALANCED SPLIT
##############################################################################

print("STEP 3: Running RMSE optimization algorithm...")
print("  (Testing combinations to minimize revenue/purchase differences)\n")

best_rmse = float('inf')
best_split = None
best_control_indices = None
best_test_indices = None

n_categories = len(categories)
n_iterations = min(5000, 2 ** min(n_categories, 15))

print(f"  Running {n_iterations:,} iterations...\n")

np.random.seed(42)

for iteration in range(n_iterations):
    # Random split
    random_indices = np.random.choice(n_categories, size=n_categories, replace=False)
    split_point = n_categories // 2
    
    control_indices = random_indices[:split_point]
    test_indices = random_indices[split_point:]
    
    control_revenue = categories.loc[control_indices, 'Revenue'].sum()
    control_purchases = categories.loc[control_indices, 'Purchases'].sum()
    
    test_revenue = categories.loc[test_indices, 'Revenue'].sum()
    test_purchases = categories.loc[test_indices, 'Purchases'].sum()
    
    total_revenue = control_revenue + test_revenue
    total_purchases = control_purchases + test_purchases
    
    # Normalize to percentages
    control_revenue_pct = control_revenue / total_revenue if total_revenue > 0 else 0
    control_purchases_pct = control_purchases / total_purchases if total_purchases > 0 else 0
    
    # RMSE: penalize deviations from 50-50
    revenue_rmse = (control_revenue_pct - 0.5) ** 2
    purchases_rmse = (control_purchases_pct - 0.5) ** 2
    combined_rmse = np.sqrt(revenue_rmse + purchases_rmse)
    
    if combined_rmse < best_rmse:
        best_rmse = combined_rmse
        best_split = {
            'control_revenue': control_revenue,
            'control_purchases': control_purchases,
            'test_revenue': test_revenue,
            'test_purchases': test_purchases,
        }
        best_control_indices = control_indices
        best_test_indices = test_indices

print(f"  ✓ Best RMSE found: {best_rmse:.6f}\n")

# Create final split assignment
split_assignment = pd.DataFrame({
    'Category': categories['Category'],
    'Revenue': categories['Revenue'],
    'Purchases': categories['Purchases'],
    'Group': 'Test Group 1'
})

split_assignment.loc[best_control_indices, 'Group'] = 'Control Group'
split_assignment.loc[best_test_indices, 'Group'] = 'Test Group 1'

##############################################################################
# STEP 4: CALCULATE BALANCE METRICS
##############################################################################

print("STEP 4: Calculating balance metrics...\n")

control = split_assignment[split_assignment['Group'] == 'Control Group']
test = split_assignment[split_assignment['Group'] == 'Test Group 1']

control_revenue = control['Revenue'].sum()
test_revenue = test['Revenue'].sum()
total_revenue = control_revenue + test_revenue

control_purchases = control['Purchases'].sum()
test_purchases = test['Purchases'].sum()
total_purchases = control_purchases + test_purchases

revenue_diff = abs(control_revenue - test_revenue) / total_revenue * 100
purchases_diff = abs(control_purchases - test_purchases) / total_purchases * 100

balance_score = 100 - ((revenue_diff + purchases_diff) / 2)

print(f"Control Group:")
print(f"  • Categories: {len(control)}")
print(f"  • Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}%)")
print(f"  • Purchases: {control_purchases:,.0f} ({control_purchases/total_purchases*100:.1f}%)\n")

print(f"Test Group 1:")
print(f"  • Categories: {len(test)}")
print(f"  • Revenue: ${test_revenue:,.0f} ({test_revenue/total_revenue*100:.1f}%)")
print(f"  • Purchases: {test_purchases:,.0f} ({test_purchases/total_purchases*100:.1f}%)\n")

print(f"Balance Assessment:")
print(f"  • Revenue Difference: {revenue_diff:.2f}%")
print(f"  • Purchases Difference: {purchases_diff:.2f}%")
print(f"  • Overall Balance Score: {balance_score:.1f}%\n")

##############################################################################
# STEP 5: SAVE SPLIT CSV
##############################################################################

print("STEP 5: Saving split assignment...\n")

timestamp = script_start_time.strftime("%Y%m%d")
split_csv_path = os.path.join(csvs_dir, f"01_SKIDSTEER_CATEGORY3_SPLIT_{timestamp}.csv")

split_assignment.to_csv(split_csv_path, index=False)
print(f"✓ Split saved: {split_csv_path}\n")

##############################################################################
# STEP 6: CREATE VISUALIZATION
##############################################################################

print("STEP 6: Creating visualization...\n")

fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle(f'{client_name} - Category3-Based Split Distribution', fontsize=14, fontweight='bold')

# Revenue by group
ax = axes[0, 0]
groups = ['Control Group', 'Test Group 1']
revenues = [control_revenue, test_revenue]
colors = ['#2ecc71', '#e74c3c']
bars = ax.bar(groups, revenues, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Revenue ($)', fontweight='bold')
ax.set_title('Revenue Distribution')
for i, bar in enumerate(bars):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'${height:,.0f}\n({revenues[i]/total_revenue*100:.1f}%)',
            ha='center', va='bottom', fontweight='bold')

# Purchases by group
ax = axes[0, 1]
purchases = [control_purchases, test_purchases]
bars = ax.bar(groups, purchases, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Purchases', fontweight='bold')
ax.set_title('Purchases Distribution')
for i, bar in enumerate(bars):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{height:,.0f}\n({purchases[i]/total_purchases*100:.1f}%)',
            ha='center', va='bottom', fontweight='bold')

# Categories breakdown
ax = axes[1, 0]
control_cats = control.nlargest(8, 'Revenue')
test_cats = test.nlargest(8, 'Revenue')
y_pos = np.arange(len(control_cats))
ax.barh(y_pos, control_cats['Revenue'].values, label='Control', alpha=0.7, color='#2ecc71')
ax.set_yticks(y_pos)
ax.set_yticklabels(control_cats['Category'].values, fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Categories - Control Group')
ax.invert_yaxis()

# Test categories
ax = axes[1, 1]
y_pos = np.arange(len(test_cats))
ax.barh(y_pos, test_cats['Revenue'].values, label='Test', alpha=0.7, color='#e74c3c')
ax.set_yticks(y_pos)
ax.set_yticklabels(test_cats['Category'].values, fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Categories - Test Group 1')
ax.invert_yaxis()

plt.tight_layout()

plot_path = os.path.join(plots_dir, f"01_SKIDSTEER_CATEGORY3_SPLIT_VISUALIZATION_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 7: CREATE REPORT
##############################################################################

print("STEP 7: Creating report...\n")

report_content = f"""================================================================================
{client_name.upper()} CATEGORY3-BASED SPLIT REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report documents the Category3-based A/B test split generation for {client_name} using Google Analytics 4 data.
The split divides product categories into two balanced groups (Control and Test Group 1) to enable accurate incrementality testing.

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: Product Category (itemCategory3 - granular level)
  • Splitting Method: RMSE Optimization Algorithm

DATA OVERVIEW
  • Total Categories: {len(categories)}
  • Total Revenue Analyzed: ${total_revenue:,.0f}
  • Total Purchases Analyzed: {total_purchases:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} categories
    - Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {control_purchases:,.0f} ({control_purchases/total_purchases*100:.1f}% of total)

  • Test Group 1: {len(test)} categories
    - Revenue: ${test_revenue:,.0f} ({test_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {test_purchases:,.0f} ({test_purchases/total_purchases*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Balance Quality: {'Excellent' if balance_score >= 95 else 'Good' if balance_score >= 90 else 'Acceptable'}
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purchases_diff:.2f}%

INTERPRETATION
The optimization algorithm achieved a balance score of {balance_score:.2f}%, with revenue and purchase differences of only {revenue_diff:.2f}% and {purchases_diff:.2f}% respectively. This level of balance indicates that the split is Ready for Testing for A/B testing implementation.

KEY CATEGORIES IN EACH GROUP

Control Group:
"""

for idx, row in control.iterrows():
    report_content += f"  • {row['Category']} (${row['Revenue']:,.0f})\n"

report_content += f"""
Test Group 1:
"""

for idx, row in test.iterrows():
    report_content += f"  • {row['Category']} (${row['Revenue']:,.0f})\n"

report_content += f"""
RECOMMENDATIONS
1. Review the split allocation above to ensure alignment with your testing strategy
2. Implement holdout/control group at the category level in your advertising platform
3. Deploy test changes only to Test Group 1 categories
4. Monitor performance daily and track key metrics: revenue, purchases, ROAS
5. Use the monitoring scripts to compare performance between groups
6. Minimum test duration should be at least 2-4 weeks to account for seasonal variation
7. Ensure statistical significance before drawing conclusions

NEXT STEPS
1. Run 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py to monitor test performance
2. Run 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py to validate with Google Ads data
3. Export this split to your campaign management platform
4. Begin A/B test with the defined control and test groups

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
================================================================================

"""

report_path = os.path.join(reports_dir, f"01_SKIDSTEER_CATEGORY3_SPLIT_REPORT_{timestamp}.txt")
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
print(f"  1. {split_csv_path}")
print(f"  2. {report_path}")
print(f"  3. {plot_path}\n")

print(f"Balance Score: {balance_score:.2f}%")
print(f"Status: Ready for Testing\n")






