##############################################################################
# PRODUCT-BASED CATALOG SPLIT - QUICKSHIPTONER.COM (Python)
# Uses itemName from GA4 (Category data is mostly "Uncategorized")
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
inkjets_dir = os.path.join(output_dir, "QUICKSHIPTONER")
csvs_dir = os.path.join(inkjets_dir, "csvs")
reports_dir = os.path.join(inkjets_dir, "reports")
plots_dir = os.path.join(inkjets_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "QuickShipToner.com"
test_name = "Product-Based Catalog Split"
ga4id = "376174326"

script_start_time = datetime.now()

print("\n" + "="*80)
print("PRODUCT-BASED CATALOG SPLIT - QUICKSHIPTONER.COM")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 1: Authenticating and fetching GA4 data...\n")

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

# Fetch product-level daily data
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

response = client.run_report(request)

data_rows = []
for row in response.rows:
    data_rows.append({
        'date': row.dimension_values[0].value,
        'itemName': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dat = pd.DataFrame(data_rows)
dat['date'] = pd.to_datetime(dat['date'])

fetch_time = (datetime.now() - fetch_start).total_seconds()
print(f"  β“ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean product data
dat['itemName'] = dat['itemName'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemName'] = dat['itemName'].fillna('Uncategorized')

print(f"β“ Final dataset: {len(dat):,} rows")
print(f"β“ Unique products: {dat['itemName'].nunique():,}\n")

##############################################################################
# STEP 2: PREPARE DATA FOR OPTIMIZATION
##############################################################################

print("STEP 2: Preparing data for optimization...\n")

# Use ALL 6 months for brand assignment
dat0 = dat.copy()

# Use last 3 months for power analysis
split_date = end_date - relativedelta(months=3)
boot = dat[dat['date'] > pd.Timestamp(split_date)].copy()

print(f"  Optimization period: {dat0['date'].min().strftime('%B %d, %Y')} to {dat0['date'].max().strftime('%B %d, %Y')} (6 months - all data)")
print(f"  Power analysis period: {boot['date'].min().strftime('%B %d, %Y')} to {boot['date'].max().strftime('%B %d, %Y')} (3 months - for variance)\n")

##############################################################################
# STEP 3: AGGREGATE BY PRODUCT
##############################################################################

print("STEP 3: Aggregating data by product...\n")

# Product-level summary
product_summary = dat0.groupby('itemName').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
product_summary.columns = ['Product', 'Revenue', 'Purchases']
product_summary = product_summary.sort_values('Revenue', ascending=False)

print(f"PRODUCT BREAKDOWN ({len(product_summary)} products):\n")
print(f"{'Product':<50} {'Revenue':>15} {'Purchases':>15}")
print("-" * 85)
for i in range(min(20, len(product_summary))):
    row = product_summary.iloc[i]
    product_name = row['Product'][:50]
    print(f"{product_name:<50} ${row['Revenue']:>14,.0f} {row['Purchases']:>15,.0f}")
if len(product_summary) > 20:
    print(f"... and {len(product_summary) - 20} more products")
print()

##############################################################################
# STEP 4: FILTER PRODUCTS (INCLUDE ALL WITH REVENUE > 0)
##############################################################################

print("STEP 4: Filtering products (excluding only $0 revenue)...\n")

total_revenue = product_summary['Revenue'].sum()

# Include ALL products with any revenue
products_to_test = product_summary[product_summary['Revenue'] > 0].copy()

print(f"  Total products: {len(product_summary)}")
print(f"  Products with revenue > $0: {len(products_to_test)}")
print(f"  Products with $0 revenue: {len(product_summary) - len(products_to_test)}")
print(f"  Revenue in test: ${products_to_test['Revenue'].sum():,.0f} (100%)\n")

##############################################################################
# STEP 5: BALANCE OPTIMIZATION
##############################################################################

print("STEP 5: Optimizing product assignments to test groups...")
print("  Running 5,000 iterations to minimize week-to-week variance...")
print("  (More iterations help balance brands)\n")

np.random.seed(123)

# Rank products by revenue
ranked_products = products_to_test.sort_values('Revenue', ascending=False).reset_index(drop=True)

# PRE-AGGREGATE data by brand and week (do this ONCE!)
print("  Pre-aggregating data by product and week...")
dat0_with_week = dat0.copy()
dat0_with_week['week'] = dat0_with_week['date'].dt.isocalendar().week
dat0_weekly = dat0_with_week.groupby(['itemName', 'week']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
dat0_weekly.columns = ['itemName', 'week', 'Revenue', 'Purchases']

# Create product-to-index mapping for fast lookups
product_to_idx = {prod: idx for idx, prod in enumerate(ranked_products['Product'])}

# Debug: Verify we have overlap between dat0_weekly and ranked_products
overlap = set(dat0_weekly['itemName'].unique()) & set(ranked_products['Product'].unique())
print(f"  β“ Products in weekly data: {len(dat0_weekly['itemName'].unique())}")
print(f"  β“ Products in ranked_products: {len(ranked_products)}")
print(f"  β“ Overlapping products: {len(overlap)}")
if len(overlap) != len(ranked_products):
    print(f"  β οΈ  WARNING: {len(ranked_products) - len(overlap)} products missing from weekly data")
    missing = set(ranked_products['Product'].unique()) - set(dat0_weekly['itemName'].unique())
    print(f"  Missing products: {list(missing)[:5]}")

# Fast RMSE function
def calc_product_rmse(assignment, iteration=None):
    if iteration == 0:
        print(f"  DEBUG: calc_product_rmse called with iteration={iteration}, assignment length={len(assignment)}")
    
    # Assign test groups using fast dictionary lookup
    datx = dat0_weekly.copy()
    datx['Test'] = datx['itemName'].map(lambda p: assignment[product_to_idx[p]] if p in product_to_idx else None)
    
    if iteration == 0:
        print(f"  DEBUG: After mapping: {datx['Test'].notna().sum()} non-null values out of {len(datx)}")
    
    datx = datx[datx['Test'].notna()]
    
    # Debug check
    if len(datx) == 0:
        if iteration == 0:  # Only print on first iteration
            print(f"  DEBUG: No data matched in calc_product_rmse. Assignment length: {len(assignment)}, Products in ranked_products: {len(ranked_products)}")
            # Sample debug
            if len(product_to_idx) > 0:
                sample_p = list(product_to_idx.keys())[0]
                sample_idx = product_to_idx[sample_p]
                print(f"  DEBUG: Sample product '{sample_p[:40]}...' -> idx {sample_idx}, assignment has {len(assignment)} items")
                if sample_idx < len(assignment):
                    print(f"  DEBUG: assignment[{sample_idx}] = {assignment[sample_idx]}")
                
                # Check if sample product is in dat0_weekly
                print(f"  DEBUG: Sample product in dat0_weekly: {sample_p in dat0_weekly['itemName'].values}")
                
                # Check the actual mapping
                sample_mapped = dat0_weekly.copy()
                sample_mapped['Test'] = sample_mapped['itemName'].map(lambda p: assignment[product_to_idx[p]] if p in product_to_idx else None)
                print(f"  DEBUG: After mapping sample_mapped['Test'].unique() = {sample_mapped['Test'].unique()}")
        return float('inf')
    
    # Aggregate by week and test
    weekly = datx.groupby(['week', 'Test']).agg({
        'Revenue': 'sum',
        'Purchases': 'sum'
    }).reset_index()
    
    if iteration == 0:
        print(f"    DEBUG: After grouping by week and Test: {len(weekly)} weekly rows")
        print(f"    DEBUG: Test group counts: {weekly['Test'].value_counts().to_dict()}")
    
    # Calculate RMSE between groups
    control_weeks = weekly[weekly['Test'] == 'Control Group']
    test_weeks = weekly[weekly['Test'] == 'Test Group 1']
    
    # Debug: Check what groups we have
    unique_tests = weekly['Test'].unique()
    
    if len(control_weeks) == 0 or len(test_weeks) == 0:
        if iteration == 0:  # Only print on first iteration
            print(f"    DEBUG: control_weeks={len(control_weeks)}, test_weeks={len(test_weeks)}")
            print(f"    DEBUG: Unique test groups in weekly: {unique_tests}")
            print(f"    DEBUG: Total weeks: {weekly['week'].nunique()}")
        return float('inf')
    
    merged = pd.merge(control_weeks, test_weeks, on='week', suffixes=('_Control', '_Test'))
    
    if iteration == 0:
        print(f"    DEBUG: After merging: {len(merged)} overlapping weeks")
    
    if len(merged) == 0:
        if iteration == 0:  # Only print on first iteration
            print(f"    DEBUG: No overlapping weeks! Control weeks: {control_weeks['week'].unique()[:5]}, Test weeks: {test_weeks['week'].unique()[:5]}")
        return float('inf')
    
    # Calculate diffs, handling division by zero
    rev_diff = np.where(merged['Revenue_Control'] > 0, 
                       (merged['Revenue_Test'] - merged['Revenue_Control']) / merged['Revenue_Control'],
                       0)  # If Control is 0, difference is 0
    purch_diff = np.where(merged['Purchases_Control'] > 0,
                         (merged['Purchases_Test'] - merged['Purchases_Control']) / merged['Purchases_Control'],
                         0)  # If Control is 0, difference is 0
    
    if iteration == 0:
        print(f"    DEBUG: rev_diff has {np.isnan(rev_diff).sum()} NaN values, {np.isinf(rev_diff).sum()} Inf values")
        print(f"    DEBUG: purch_diff has {np.isnan(purch_diff).sum()} NaN values, {np.isinf(purch_diff).sum()} Inf values")
    
    # Filter out any remaining NaN values before calculating RMSE
    valid_diffs = np.concatenate([rev_diff[np.isfinite(rev_diff)], purch_diff[np.isfinite(purch_diff)]])
    
    if len(valid_diffs) == 0:
        if iteration == 0:
            print(f"    DEBUG: No valid differences to calculate RMSE")
        return float('inf')
    
    rmse = np.sqrt(np.mean(valid_diffs**2))
    
    if iteration == 0:
        print(f"    DEBUG: RMSE = {rmse}, isfinite = {np.isfinite(rmse)}")
    
    return rmse if np.isfinite(rmse) else float('inf')

best_rmse = float('inf')
best_assignment = None
ngroups = 2
group_names = ['Control Group', 'Test Group 1']

# Progress indicator
print("  Progress: ", end='', flush=True)
for iter in range(5000):
    if (iter + 1) % 500 == 0:
        print(f"{(iter + 1)//50}%...", end='', flush=True)
    
    # Snake draft initialization
    coinflip = np.random.permutation([0, 1])
    forward = [group_names[coinflip[0]], group_names[coinflip[1]]]
    backward = [group_names[coinflip[1]], group_names[coinflip[0]]]
    nt = (forward + backward) * (len(ranked_products) // 2 + 1)
    nt = nt[:len(ranked_products)]
    
    if iter == 0:
        assignment = nt
    else:
        assignment = np.random.permutation(nt).tolist()
    
    rmse = calc_product_rmse(assignment, iteration=iter)
    
    # Debug: Print first iteration to see what's happening
    if iter == 0:
        print(f"\n  First iteration RMSE: {rmse}")
        if rmse == float('inf'):
            print("  β οΈ  First iteration returned infinity - checking product name matching")
    
    if rmse < best_rmse:
        best_rmse = rmse
        best_assignment = assignment

print(" Done!\n")

# Check if best_assignment was ever set
if best_assignment is None:
    print("  β οΈ  WARNING: best_assignment is None! All RMSE calculations returned infinity.")
    print("  This means calc_product_rmse found no matching data in all 5000 iterations.")
    print("  Product names between dat0_weekly and ranked_products may not match properly.")
    raise ValueError("No valid split found - all RMSE calculations returned infinity")

# Assign best split to products
ranked_products['Test'] = best_assignment
print(f"  β“ Best assignment has {len(best_assignment)} products")

# Calculate final balance using fast dictionary lookup
print("  Verifying data before final balance calculation...")
print(f"  dat0 shape: {dat0.shape}")
print(f"  ranked_products shape: {ranked_products.shape}")

datx = dat0.copy()

# Create a dictionary for faster mapping
test_dict = dict(zip(ranked_products['Product'], ranked_products['Test']))
print(f"  test_dict has {len(test_dict)} products")

# Debug: Check if dictionary was created correctly
if len(test_dict) == 0:
    print("  ERROR: test_dict is empty!")
    raise ValueError("test_dict is empty - cannot map product assignments")
    
# Test the first product from test_dict
sample_product = list(test_dict.keys())[0]
print(f"  Sample product in test_dict: {sample_product[:60]}... -> {test_dict[sample_product]}")

# Check if that product exists in datx
if sample_product in datx['itemName'].values:
    print(f"  β“ Sample product found in datx")
else:
    print(f"  β— Sample product NOT found in datx!")
    print(f"    First few in datx: {datx['itemName'].head(3).tolist()}")

datx['Test'] = datx['itemName'].map(test_dict)

# Debug before filtering
print(f"  datx before filtering: {len(datx)} rows, {datx['Test'].notna().sum()} matched")
datx = datx[datx['Test'].notna()]

# Debug: Check if mapping worked
if len(datx) == 0:
    print("  β οΈ  WARNING: No data matched after Test assignment. Checking product names...")
    print(f"  Sample from dat0['itemName']: {dat0['itemName'].head(3).tolist()}")
    print(f"  Sample from ranked_products['Product']: {ranked_products['Product'].head(3).tolist()}")
    
    # Check if there's a mismatch issue
    print(f"\n  Checking for exact matches...")
    dat0_products = set(dat0['itemName'].unique())
    ranked_products_set = set(ranked_products['Product'].unique())
    print(f"  Products in dat0: {len(dat0_products)}")
    print(f"  Products in ranked_products: {len(ranked_products_set)}")
    print(f"  Products in both: {len(dat0_products & ranked_products_set)}")
    
    # Check if there are products in ranked_products that aren't in dat0
    missing_from_dat0 = ranked_products_set - dat0_products
    if len(missing_from_dat0) > 0:
        print(f"  Products in ranked_products but NOT in dat0: {len(missing_from_dat0)}")
        print(f"  Examples: {list(missing_from_dat0)[:3]}")
    
    # Check reverse - products in dat0 but not in ranked_products
    missing_from_ranked = dat0_products - ranked_products_set
    if len(missing_from_ranked) > 0:
        print(f"  Products in dat0 but NOT in ranked_products: {len(missing_from_ranked)}")
        print(f"  Examples: {list(missing_from_ranked)[:3]}")
    
    raise ValueError("Product name mismatch - no data could be assigned to test groups")

print(f"  β“ Matched {len(datx)} rows for final balance calculation\n")

test_summary = datx.groupby('Test').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
test_summary.columns = ['Test', 'Revenue', 'Purchases']

# Defensive checks for empty groups
control_row = test_summary[test_summary['Test'] == 'Control Group']
test_row = test_summary[test_summary['Test'] == 'Test Group 1']

if len(control_row) == 0 or len(test_row) == 0:
    print(f"  ERROR: test_summary = {test_summary}")
    raise ValueError("One or both test groups have no data after aggregation")

control_rev = control_row['Revenue'].values[0]
test_rev = test_row['Revenue'].values[0]
control_purch = control_row['Purchases'].values[0]
test_purch = test_row['Purchases'].values[0]

rev_diff_pct = 100 * abs(test_rev - control_rev) / control_rev
purch_diff_pct = 100 * abs(test_purch - control_purch) / control_purch
balance_score = (rev_diff_pct + purch_diff_pct) / 2

print("FINAL BALANCE (Optimized):\n")
print(f"  Control Group    : {len(ranked_products[ranked_products['Test'] == 'Control Group'])} products | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases")
print(f"  Test Group 1     : {len(ranked_products[ranked_products['Test'] == 'Test Group 1'])} products | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases\n")
print(f"  Balance Score    : {balance_score:.2f}%")
print(f"  Revenue Diff     : {rev_diff_pct:.2f}%")
print(f"  Purchase Diff    : {purch_diff_pct:.2f}%")
print(f"  Final RMSE       : {best_rmse:.4f}\n")

##############################################################################
# STEP 6: POWER ANALYSIS
##############################################################################

print("STEP 6: Calculating power analysis...\n")

# Create product mapping for boot period
product_to_test = dict(zip(ranked_products['Product'], ranked_products['Test']))
boot_with_test = boot.copy()
boot_with_test['Test'] = boot_with_test['itemName'].map(product_to_test)
boot_with_test = boot_with_test[boot_with_test['Test'].notna()]

# Calculate weekly variance
boot_with_test['week'] = boot_with_test['date'].dt.isocalendar().week
boot_weekly = boot_with_test.groupby(['week', 'Test']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
boot_weekly.columns = ['week', 'Test', 'Revenue', 'Purchases']

# Calculate variance between groups
boot_summary = boot_weekly.groupby('Test').agg({
    'Revenue': ['var', 'mean'],
    'Purchases': ['var', 'mean']
})
boot_summary.columns = ['Revenue_Var', 'Revenue', 'Purchases_Var', 'Purchases']

def calc_simple_margin(weekly_var, mean_val, weeks):
    se = np.sqrt(weekly_var / weeks)
    margin = 1.96 * se / mean_val
    return 100 * margin

durations = [30, 60, 90]
weeks = [d / 7 for d in durations]

purchase_var = boot_summary['Purchases_Var'].mean()
revenue_var = boot_summary['Revenue_Var'].mean()
mean_purchases = boot_summary['Purchases'].mean()
mean_revenue = boot_summary['Revenue'].mean()

margins = pd.DataFrame({
    'Duration': durations,
    'Purchases_Margin': [calc_simple_margin(purchase_var, mean_purchases, w) for w in weeks],
    'Revenue_Margin': [calc_simple_margin(revenue_var, mean_revenue, w) for w in weeks]
})

print("EXPECTED MARGINS OF ERROR:\n")
for _, row in margins.iterrows():
    print(f"  {int(row['Duration'])}-Day Test:")
    print(f"    Purchases: +/- {row['Purchases_Margin']:.1f}%")
    print(f"    Revenue: +/- {row['Revenue_Margin']:.1f}%\n")

##############################################################################
# STEP 7: CREATE VISUALIZATION
##############################################################################

print("STEP 7: Creating visualizations...\n")

# Prepare data for plotting - ALL products
plot_data = ranked_products.sort_values('Revenue', ascending=True).copy()
plot_data['Product_Short'] = plot_data['Product'].apply(lambda x: x[:27] + "..." if len(x) > 30 else x)

# Create figure with 2 subplots
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, max(12, len(plot_data) * 0.15)))

# Plot 1: Revenue
colors = {'Control Group': '#3498db', 'Test Group 1': '#e74c3c'}
for test_group in ['Control Group', 'Test Group 1']:
    data = plot_data[plot_data['Test'] == test_group]
    ax1.barh(data['Product_Short'], data['Revenue'] / 1000, label=test_group, color=colors[test_group])

ax1.set_xlabel('Revenue (Thousands $)')
ax1.set_ylabel('Product')
ax1.set_title(f'{client_name} - Product Split by Revenue\nAll {len(plot_data)} products included in test', fontweight='bold')
ax1.legend(title='Test Group')
ax1.tick_params(axis='y', labelsize=6)

# Plot 2: Purchases
for test_group in ['Control Group', 'Test Group 1']:
    data = plot_data[plot_data['Test'] == test_group]
    ax2.barh(data['Product_Short'], data['Purchases'], label=test_group, color=colors[test_group])

ax2.set_xlabel('Purchases')
ax2.set_ylabel('Product')
ax2.set_title(f'{client_name} - Product Split by Purchases\nAll {len(plot_data)} products included in test', fontweight='bold')
ax2.legend(title='Test Group')
ax2.tick_params(axis='y', labelsize=6)

plt.tight_layout()

timestamp = datetime.now().strftime("%Y%m%d")
plot_file = os.path.join(plots_dir, f"01_QUICKSHIPTONER_PRODUCT_SPLIT_VISUALIZATION_{timestamp}.png")
plt.savefig(plot_file, dpi=150, bbox_inches='tight')
plt.close()

print(f"β“ Visualization saved to: {os.path.basename(plot_file)}\n")

##############################################################################
# STEP 8: SAVING OUTPUTS
##############################################################################

print("STEP 8: Saving outputs...\n")

output_filename = f"01_QUICKSHIPTONER_PRODUCT_SPLIT_{timestamp}.csv"
output_path = os.path.join(csvs_dir, output_filename)

ranked_products.to_csv(output_path, index=False)
print(f"β“ Product split saved to: {output_filename}\n")

##############################################################################
# STEP 9: GENERATE REPORT
##############################################################################

print("STEP 9: Generating report...\n")

report_filename = f"01_QUICKSHIPTONER_PRODUCT_SPLIT_REPORT_{timestamp}.txt"
report_path = os.path.join(reports_dir, report_filename)

report_lines = [
    "="*80,
    "PRODUCT-BASED CATALOG SPLIT REPORT - QUICKSHIPTONER",
    "="*80,
    "",
    f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}",
    f"Client Name: {client_name}",
    f"Test Name: {test_name}",
    f"Data Period: {dat0['date'].min().strftime('%B %d, %Y')} to {dat0['date'].max().strftime('%B %d, %Y')}",
    "",
    "="*80,
    f"PRODUCT BREAKDOWN ({len(product_summary)} products)",
    "="*80,
    ""
]

for _, row in product_summary.iterrows():
    report_lines.append(f"{row['Product']}")
    report_lines.append(f"  Revenue: ${row['Revenue']:,.0f} | Purchases: {row['Purchases']:,.0f}")
    report_lines.append("")

report_lines.extend([
    "="*80,
    "FINAL BALANCE (Optimized)",
    "="*80,
    "",
    f"Control Group: {len(ranked_products[ranked_products['Test'] == 'Control Group'])} products | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases",
    f"Test Group 1: {len(ranked_products[ranked_products['Test'] == 'Test Group 1'])} products | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases",
    "",
    f"Balance Score: {balance_score:.2f}%",
    f"Revenue Difference: {rev_diff_pct:.2f}%",
    f"Purchase Difference: {purch_diff_pct:.2f}%",
    f"Final RMSE: {best_rmse:.4f}",
    "",
    "="*80,
    "EXPECTED MARGIN OF ERROR",
    "="*80,
    ""
])

for _, row in margins.iterrows():
    report_lines.append(f"{int(row['Duration'])}-Day Test:")
    report_lines.append(f"  Purchases: +/- {row['Purchases_Margin']:.1f}%")
    report_lines.append(f"  Revenue: +/- {row['Revenue_Margin']:.1f}%")
    report_lines.append("")

report_lines.extend([
    "="*80,
    "OUTPUT FILES",
    "="*80,
    "",
    f"Product Split CSV: {output_path}",
    f"Report TXT: {report_path}",
    f"Visualization: {plot_file}",
    ""
])

with open(report_path, 'w') as f:
    f.write('\n'.join(report_lines))

print(f"β“ Report saved to: {report_filename}\n")

# Calculate total elapsed time
script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds() / 60

print("="*80)
print("PRODUCT-BASED CATALOG SPLIT COMPLETE")
print("="*80)
print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
print(f"Total Time: {elapsed_time:.1f} minutes\n")

print('\n'.join(report_lines))



