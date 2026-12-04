##############################################################################
# BRAND-BASED CATALOG SPLIT - DANIEL HOUSE CLUB (Python)
# Uses itemBrand from GA4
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
danielhouseclub_dir = os.path.join(output_dir, "DANIELHOUSECLUB")
csvs_dir = os.path.join(danielhouseclub_dir, "csvs")
reports_dir = os.path.join(danielhouseclub_dir, "reports")
plots_dir = os.path.join(danielhouseclub_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Daniel House Club"
test_name = "Brand-Based Catalog Split"
ga4id = "341449667"

script_start_time = datetime.now()

print("\n" + "="*80)
print("BRAND-BASED CATALOG SPLIT - DANIEL HOUSE CLUB")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 1: Authenticating and fetching GA4 data...")
print("  (Using itemBrand - brand names)\n")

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

# Get 6 months of historical data (using fixed date for consistency)
end_date = date(2024, 10, 28) - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

# Fetch brand-level daily data using itemBrand
print("  Fetching brand-level data (date + itemBrand)...")
fetch_start = datetime.now()

request = RunReportRequest(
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
        'itemBrand': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dat = pd.DataFrame(data_rows)
dat['date'] = pd.to_datetime(dat['date'])

fetch_time = (datetime.now() - fetch_start).total_seconds()
print(f"  ✓ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean brand data
dat['itemBrand'] = dat['itemBrand'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemBrand'] = dat['itemBrand'].fillna('Uncategorized')

print(f"✓ Final dataset: {len(dat):,} rows")
print(f"✓ Unique brands: {dat['itemBrand'].nunique():,}\n")

##############################################################################
# STEP 2: PREPARE DATA FOR OPTIMIZATION
##############################################################################

print("STEP 2: Preparing data for optimization...\n")

# Use ALL 6 months for brand assignment
dat0 = dat.copy()

# Aggregate by brand (all dates combined)
brands = dat0.groupby('itemBrand').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

brands.columns = ['Brand', 'Revenue', 'Purchases']

# Remove uncategorized entries
brands = brands[brands['Brand'] != 'Uncategorized'].copy()

# Sort by revenue
brands = brands.sort_values('Revenue', ascending=False).reset_index(drop=True)

print(f"Brands to split: {len(brands)}")
print(f"Total Revenue: ${brands['Revenue'].sum():,.0f}")
print(f"Total Purchases: {brands['Purchases'].sum():,.0f}\n")

##############################################################################
# STEP 3: OPTIMIZATION - FIND BALANCED SPLIT
##############################################################################

print("STEP 3: Running improved RMSE optimization algorithm...")
print("  (Using multiple strategies: random, greedy, and iterative improvement)\n")

best_rmse = float('inf')
best_control_indices = None
best_test_indices = None

n_brands = len(brands)
total_revenue = brands['Revenue'].sum()
total_purchases = brands['Purchases'].sum()

print(f"  Strategy 1: Random sampling (5000 iterations)...")
np.random.seed(42)

for iteration in range(5000):
    random_indices = np.random.choice(n_brands, size=n_brands, replace=False)
    split_point = n_brands // 2
    
    control_indices = random_indices[:split_point]
    test_indices = random_indices[split_point:]
    
    control_revenue = brands.loc[control_indices, 'Revenue'].sum()
    control_purchases = brands.loc[control_indices, 'Purchases'].sum()
    
    control_revenue_pct = control_revenue / total_revenue
    control_purchases_pct = control_purchases / total_purchases
    
    revenue_diff = abs(control_revenue_pct - 0.5)
    purchases_diff = abs(control_purchases_pct - 0.5)
    combined_rmse = np.sqrt(revenue_diff ** 2 + purchases_diff ** 2)
    
    if combined_rmse < best_rmse:
        best_rmse = combined_rmse
        best_control_indices = control_indices.copy()
        best_test_indices = test_indices.copy()

print(f"    ✓ Best after random: {best_rmse:.6f}")

# Strategy 2: Greedy assignment starting from best random
print(f"  Strategy 2: Greedy optimization (starting from best random split)...")

improved = True
improvement_iterations = 0
max_improvements = 200

while improved and improvement_iterations < max_improvements:
    improved = False
    
    # Try moving each brand from Control to Test and vice versa
    for brand_idx in range(n_brands):
        control_indices_test = best_control_indices.copy()
        test_indices_test = best_test_indices.copy()
        
        if brand_idx in control_indices_test:
            # Move from Control to Test
            control_indices_test = control_indices_test[control_indices_test != brand_idx]
            test_indices_test = np.concatenate([test_indices_test, [brand_idx]])
        else:
            # Move from Test to Control
            test_indices_test = test_indices_test[test_indices_test != brand_idx]
            control_indices_test = np.concatenate([control_indices_test, [brand_idx]])
        
        control_revenue = brands.loc[control_indices_test, 'Revenue'].sum()
        control_purchases = brands.loc[control_indices_test, 'Purchases'].sum()
        
        control_revenue_pct = control_revenue / total_revenue
        control_purchases_pct = control_purchases / total_purchases
        
        revenue_diff = abs(control_revenue_pct - 0.5)
        purchases_diff = abs(control_purchases_pct - 0.5)
        combined_rmse = np.sqrt(revenue_diff ** 2 + purchases_diff ** 2)
        
        if combined_rmse < best_rmse:
            best_rmse = combined_rmse
            best_control_indices = control_indices_test.copy()
            best_test_indices = test_indices_test.copy()
            improved = True
            improvement_iterations += 1
            break

print(f"    ✓ Best after greedy: {best_rmse:.6f} ({improvement_iterations} improvements)")

# Strategy 3: Simulated annealing for fine-tuning
print(f"  Strategy 3: Fine-tuning with simulated annealing...")

current_control = best_control_indices.copy()
current_test = best_test_indices.copy()
current_rmse = best_rmse
temperature = 0.01
cooling_rate = 0.99

for iteration in range(1000):
    # Random swap between control and test
    if len(current_control) > 0 and len(current_test) > 0:
        control_brand = np.random.choice(current_control)
        test_brand = np.random.choice(current_test)
        
        new_control = current_control[current_control != control_brand]
        new_control = np.concatenate([new_control, [test_brand]])
        new_test = current_test[current_test != test_brand]
        new_test = np.concatenate([new_test, [control_brand]])
        
        control_revenue = brands.loc[new_control, 'Revenue'].sum()
        control_purchases = brands.loc[new_control, 'Purchases'].sum()
        
        control_revenue_pct = control_revenue / total_revenue
        control_purchases_pct = control_purchases / total_purchases
        
        revenue_diff = abs(control_revenue_pct - 0.5)
        purchases_diff = abs(control_purchases_pct - 0.5)
        new_rmse = np.sqrt(revenue_diff ** 2 + purchases_diff ** 2)
        
        # Accept if better, or with probability if worse (simulated annealing)
        if new_rmse < current_rmse or np.random.random() < np.exp(-(new_rmse - current_rmse) / temperature):
            current_rmse = new_rmse
            current_control = new_control.copy()
            current_test = new_test.copy()
            
            if new_rmse < best_rmse:
                best_rmse = new_rmse
                best_control_indices = new_control.copy()
                best_test_indices = new_test.copy()
        
        temperature *= cooling_rate

print(f"    ✓ Best after annealing: {best_rmse:.6f}\n")
print(f"  ✓ Final best RMSE: {best_rmse:.6f}\n")

# Create final split assignment
split_assignment = brands.copy()
split_assignment['Group'] = 'Test Group 1'

# Assign groups based on optimized indices (convert to list and use iloc)
control_list = list(best_control_indices)
test_list = list(best_test_indices)

split_assignment.loc[split_assignment.index.isin(control_list), 'Group'] = 'Control Group'
split_assignment.loc[split_assignment.index.isin(test_list), 'Group'] = 'Test Group 1'

##############################################################################
# STEP 4: CALCULATE BALANCE METRICS
##############################################################################

print("STEP 4: Calculating balance metrics...\n")

control = split_assignment[split_assignment['Group'] == 'Control Group']
test = split_assignment[split_assignment['Group'] == 'Test Group 1']

control_revenue = control['Revenue'].sum()
test_revenue = test['Revenue'].sum()
total_revenue = control_revenue + test_revenue

control_purch = control['Purchases'].sum()
test_purch = test['Purchases'].sum()
total_purch = control_purch + test_purch

revenue_diff = abs(control_revenue - test_revenue) / total_revenue * 100
purch_diff = abs(control_purch - test_purch) / total_purch * 100

balance_score = 100 - ((revenue_diff + purch_diff) / 2)

print(f"Control Group:")
print(f"  • Brands: {len(control)}")
print(f"  • Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}%)")
print(f"  • Purchases: {control_purch:,.0f} ({control_purch/total_purch*100:.1f}%)\n")

print(f"Test Group 1:")
print(f"  • Brands: {len(test)}")
print(f"  • Revenue: ${test_revenue:,.0f} ({test_revenue/total_revenue*100:.1f}%)")
print(f"  • Purchases: {test_purch:,.0f} ({test_purch/total_purch*100:.1f}%)\n")

print(f"Balance Assessment:")
print(f"  • Revenue Difference: {revenue_diff:.2f}%")
print(f"  • Purchases Difference: {purch_diff:.2f}%")
print(f"  • Overall Balance Score: {balance_score:.1f}%\n")

##############################################################################
# STEP 5: SAVE SPLIT CSV
##############################################################################

print("STEP 5: Saving split assignment...\n")

timestamp = script_start_time.strftime("%Y%m%d")
split_csv_path = os.path.join(csvs_dir, f"01_DANIELHOUSECLUB_BRAND_SPLIT_{timestamp}.csv")

split_assignment.to_csv(split_csv_path, index=False)
print(f"✓ Split saved: {split_csv_path}\n")

##############################################################################
# STEP 6: CREATE VISUALIZATION
##############################################################################

print("STEP 6: Creating visualization...\n")

fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle(f'{client_name} - Brand-Based Split Distribution', fontsize=14, fontweight='bold')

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
purchases = [control_purch, test_purch]
bars = ax.bar(groups, purchases, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Purchases', fontweight='bold')
ax.set_title('Purchases Distribution')
for i, bar in enumerate(bars):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{height:,.0f}\n({purchases[i]/total_purch*100:.1f}%)',
            ha='center', va='bottom', fontweight='bold')

# Top brands breakdown - Control
ax = axes[1, 0]
control_brands = control.nlargest(10, 'Revenue')
y_pos = np.arange(len(control_brands))
ax.barh(y_pos, control_brands['Revenue'].values, alpha=0.7, color='#2ecc71')
ax.set_yticks(y_pos)
ax.set_yticklabels(control_brands['Brand'].values, fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Brands - Control Group')
ax.invert_yaxis()

# Top brands breakdown - Test
ax = axes[1, 1]
test_brands = test.nlargest(10, 'Revenue')
y_pos = np.arange(len(test_brands))
ax.barh(y_pos, test_brands['Revenue'].values, alpha=0.7, color='#e74c3c')
ax.set_yticks(y_pos)
ax.set_yticklabels(test_brands['Brand'].values, fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Brands - Test Group 1')
ax.invert_yaxis()

plt.tight_layout()

plot_path = os.path.join(plots_dir, f"01_DANIELHOUSECLUB_BRAND_SPLIT_VISUALIZATION_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 7: CREATE REPORT
##############################################################################

print("STEP 7: Creating report...\n")

report_content = f"""================================================================================
DANIEL HOUSE CLUB BRAND-BASED SPLIT REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report documents the brand-based A/B test split generation for Daniel House Club using GA4 data.
Since itemCategory dimensions are not available, we use itemBrand (brand names) for splitting.

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: Brand Name (itemBrand)
  • Splitting Method: RMSE Optimization Algorithm
  • Reason for Brand-Based: itemCategory not populated in GA4

DATA OVERVIEW
  • Total Brands: {len(brands)}
  • Total Revenue Analyzed: ${total_revenue:,.0f}
  • Total Purchases Analyzed: {total_purch:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} brands
    - Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {control_purch:,.0f} ({control_purch/total_purch*100:.1f}% of total)

  • Test Group 1: {len(test)} brands
    - Revenue: ${test_revenue:,.0f} ({test_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {test_purch:,.0f} ({test_purch/total_purch*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Balance Quality: {'Excellent' if balance_score >= 95 else 'Good' if balance_score >= 90 else 'Acceptable'}
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purch_diff:.2f}%

INTERPRETATION
The optimization algorithm achieved a balance score of {balance_score:.2f}%, with revenue and purchase differences of only {revenue_diff:.2f}% and {purch_diff:.2f}% respectively. This brand-based split is suitable for A/B testing.

KEY BRANDS IN EACH GROUP

Control Group (Top 10):
"""

for idx, row in control.nlargest(10, 'Revenue').iterrows():
    report_content += f"  • {row['Brand']} (${row['Revenue']:,.0f})\n"

report_content += f"""
Test Group 1 (Top 10):
"""

for idx, row in test.nlargest(10, 'Revenue').iterrows():
    report_content += f"  • {row['Brand']} (${row['Revenue']:,.0f})\n"

report_content += f"""
RECOMMENDATIONS
1. Review the split allocation above to ensure alignment with your testing strategy
2. Implement holdout/control group at the brand level in your advertising platform
3. Deploy test changes only to Test Group 1 brands
4. Monitor performance daily and track key metrics: revenue, purchases, ROAS
5. Use the monitoring scripts to compare performance between groups
6. Minimum test duration should be at least 60 days for statistical significance
7. Ensure statistical significance before drawing conclusions

NEXT STEPS
1. Run 02_DANIELHOUSECLUB_BRAND_MONITORING_GA4.py to monitor test performance
2. Run 03_DANIELHOUSECLUB_BRAND_MONITORING_GOOGLEADS.py to validate with Google Ads data
3. Export this split to your campaign management platform
4. Begin A/B test with the defined control and test groups

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: itemBrand (Brand-Based Split)
================================================================================
"""

report_path = os.path.join(reports_dir, f"01_DANIELHOUSECLUB_BRAND_SPLIT_REPORT_{timestamp}.txt")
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

