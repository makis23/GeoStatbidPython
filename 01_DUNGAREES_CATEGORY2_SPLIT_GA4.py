##############################################################################
# CATEGORY2-BASED CATALOG SPLIT - DUNGAREES (Python)
# Uses itemCategory2 from GA4 - EXACT SAME METHOD AS MONKEYSPORTS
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
dungarees_dir = os.path.join(output_dir, "DUNGAREES")
csvs_dir = os.path.join(dungarees_dir, "csvs")
reports_dir = os.path.join(dungarees_dir, "reports")
plots_dir = os.path.join(dungarees_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Dungarees"
test_name = "Category2-Based Catalog Split"
ga4id = "321286219"

script_start_time = datetime.now()

print("\n" + "="*80)
print("CATEGORY2-BASED CATALOG SPLIT - DUNGAREES")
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

# Get 6 months of historical data - Use 2024 dates to match Script 3
end_date = date(2024, 10, 28) - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

# Fetch category2-level daily data
print("  Fetching category2-level data (date + itemCategory2)...")
fetch_start = datetime.now()

request = RunReportRequest(
    property=f"properties/{ga4id}",
    dimensions=[
        Dimension(name="date"),
        Dimension(name="itemCategory2")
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
        'itemCategory2': row.dimension_values[1].value,
        'itemRevenue': float(row.metric_values[0].value),
        'itemsPurchased': float(row.metric_values[1].value)
    })

dat = pd.DataFrame(data_rows)
dat['date'] = pd.to_datetime(dat['date'])

fetch_time = (datetime.now() - fetch_start).total_seconds()
print(f"  ✓ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean category data
dat['itemCategory2'] = dat['itemCategory2'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemCategory2'] = dat['itemCategory2'].fillna('Uncategorized')

print(f"✓ Final dataset: {len(dat):,} rows")
print(f"✓ Unique categories: {dat['itemCategory2'].nunique():,}\n")

##############################################################################
# STEP 2: PREPARE DATA FOR OPTIMIZATION
##############################################################################

print("STEP 2: Preparing data for optimization...\n")

# Use ALL 6 months for category assignment
dat0 = dat.copy()

# Use last 3 months for power analysis
split_date = end_date - relativedelta(months=3)
boot = dat[dat['date'] > pd.Timestamp(split_date)].copy()

print(f"  Optimization period: {dat0['date'].min().strftime('%B %d, %Y')} to {dat0['date'].max().strftime('%B %d, %Y')} (6 months - all data)")
print(f"  Power analysis period: {boot['date'].min().strftime('%B %d, %Y')} to {boot['date'].max().strftime('%B %d, %Y')} (3 months - for variance)\n")

##############################################################################
# STEP 3: AGGREGATE BY CATEGORY2
##############################################################################

print("STEP 3: Aggregating data by category2...\n")

# Category-level summary
category_summary = dat0.groupby('itemCategory2').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
category_summary.columns = ['Category2', 'Revenue', 'Purchases']
category_summary = category_summary.sort_values('Revenue', ascending=False)

print(f"CATEGORY2 BREAKDOWN ({len(category_summary)} categories):\n")
print(f"{'Category2':<50} {'Revenue':>15} {'Purchases':>15}")
print("-" * 85)
for i in range(min(20, len(category_summary))):
    row = category_summary.iloc[i]
    cat_name = row['Category2'][:50]
    print(f"{cat_name:<50} ${row['Revenue']:>14,.0f} {row['Purchases']:>15,.0f}")
if len(category_summary) > 20:
    print(f"... and {len(category_summary) - 20} more categories")
print()

##############################################################################
# STEP 4: FILTER CATEGORIES (INCLUDE ALL WITH REVENUE > 0)
##############################################################################

print("STEP 4: Filtering categories (excluding only $0 revenue)...\n")

total_revenue = category_summary['Revenue'].sum()

# Include ALL categories with any revenue
categories_to_test = category_summary[category_summary['Revenue'] > 0].copy()

print(f"  Total categories: {len(category_summary)}")
print(f"  Categories with revenue > $0: {len(categories_to_test)}")
print(f"  Categories with $0 revenue: {len(category_summary) - len(categories_to_test)}")
print(f"  Revenue in test: ${categories_to_test['Revenue'].sum():,.0f} (100%)\n")

##############################################################################
# STEP 5: BALANCE OPTIMIZATION
##############################################################################

print("STEP 5: Optimizing category2 assignments to test groups...")
print("  (Using exact same algorithm as MonkeySports)")
print("  Running 5,000 iterations to minimize week-to-week variance...")
print("  (More iterations help balance categories)\n")

np.random.seed(123)

# Rank categories by revenue
ranked_categories = categories_to_test.sort_values('Revenue', ascending=False).reset_index(drop=True)

# PRE-AGGREGATE data by category and week (do this ONCE!)
print("  Pre-aggregating data by category and week...")
dat0_with_week = dat0.copy()
dat0_with_week['week'] = dat0_with_week['date'].dt.isocalendar().week
dat0_weekly = dat0_with_week.groupby(['itemCategory2', 'week']).agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
dat0_weekly.columns = ['itemCategory2', 'week', 'Revenue', 'Purchases']

# Create category-to-index mapping for fast lookups
category_to_idx = {cat: idx for idx, cat in enumerate(ranked_categories['Category2'])}

# Fast RMSE function
def calc_category_rmse(assignment):
    # Assign test groups using fast dictionary lookup
    datx = dat0_weekly.copy()
    datx['Test'] = datx['itemCategory2'].map(lambda c: assignment[category_to_idx[c]] if c in category_to_idx else None)
    datx = datx[datx['Test'].notna()]
    
    # Aggregate by week and test
    weekly = datx.groupby(['week', 'Test']).agg({
        'Revenue': 'sum',
        'Purchases': 'sum'
    }).reset_index()
    
    # Calculate RMSE between groups
    control_weeks = weekly[weekly['Test'] == 'Control Group']
    test_weeks = weekly[weekly['Test'] == 'Test Group 1']
    
    if len(control_weeks) == 0 or len(test_weeks) == 0:
        return float('inf')
    
    merged = pd.merge(control_weeks, test_weeks, on='week', suffixes=('_Control', '_Test'))
    
    if len(merged) == 0:
        return float('inf')
    
    rev_diff = (merged['Revenue_Test'] - merged['Revenue_Control']) / merged['Revenue_Control']
    purch_diff = (merged['Purchases_Test'] - merged['Purchases_Control']) / merged['Purchases_Control']
    
    rmse = np.sqrt(np.mean(np.concatenate([rev_diff**2, purch_diff**2])))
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
    nt = (forward + backward) * (len(ranked_categories) // 2 + 1)
    nt = nt[:len(ranked_categories)]
    
    if iter == 0:
        assignment = nt
    else:
        assignment = np.random.permutation(nt).tolist()
    
    rmse = calc_category_rmse(assignment)
    
    if rmse < best_rmse:
        best_rmse = rmse
        best_assignment = assignment

print(" Done!\n")

# Assign best split to categories
ranked_categories['Test'] = best_assignment

# Calculate final balance using fast dictionary lookup
datx = dat0.copy()
datx['Test'] = datx['itemCategory2'].map(lambda c: ranked_categories[ranked_categories['Category2']==c]['Test'].values[0] 
                                          if c in ranked_categories['Category2'].values else None)
datx = datx[datx['Test'].notna()]

test_summary = datx.groupby('Test').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()
test_summary.columns = ['Test', 'Revenue', 'Purchases']

control_rev = test_summary[test_summary['Test'] == 'Control Group']['Revenue'].values[0]
test_rev = test_summary[test_summary['Test'] == 'Test Group 1']['Revenue'].values[0]
control_purch = test_summary[test_summary['Test'] == 'Control Group']['Purchases'].values[0]
test_purch = test_summary[test_summary['Test'] == 'Test Group 1']['Purchases'].values[0]

rev_diff_pct = 100 * abs(test_rev - control_rev) / control_rev
purch_diff_pct = 100 * abs(test_purch - control_purch) / control_purch
balance_score = (rev_diff_pct + purch_diff_pct) / 2

print("FINAL BALANCE (Optimized):\n")
print(f"  Control Group    : {len(ranked_categories[ranked_categories['Test'] == 'Control Group'])} categories | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases")
print(f"  Test Group 1     : {len(ranked_categories[ranked_categories['Test'] == 'Test Group 1'])} categories | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases\n")
print(f"  Balance Score    : {balance_score:.2f}%")
print(f"  Revenue Diff     : {rev_diff_pct:.2f}%")
print(f"  Purchase Diff    : {purch_diff_pct:.2f}%")
print(f"  Final RMSE       : {best_rmse:.4f}\n")

##############################################################################
# STEP 6: POWER ANALYSIS
##############################################################################

print("STEP 6: Calculating power analysis...\n")

# Create category mapping for boot period
cat_to_test = dict(zip(ranked_categories['Category2'], ranked_categories['Test']))
boot_with_test = boot.copy()
boot_with_test['Test'] = boot_with_test['itemCategory2'].map(cat_to_test)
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

# Prepare data for plotting - ALL categories
plot_data = ranked_categories.sort_values('Revenue', ascending=True).copy()
plot_data['Category2_Short'] = plot_data['Category2'].apply(lambda x: x[:27] + "..." if len(x) > 30 else x)

# Create figure with 2 subplots
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, max(12, len(plot_data) * 0.15)))

# Plot 1: Revenue
colors = {'Control Group': '#3498db', 'Test Group 1': '#e74c3c'}
for test_group in ['Control Group', 'Test Group 1']:
    data = plot_data[plot_data['Test'] == test_group]
    ax1.barh(data['Category2_Short'], data['Revenue'] / 1000, label=test_group, color=colors[test_group])

ax1.set_xlabel('Revenue (Thousands $)')
ax1.set_ylabel('Category2')
ax1.set_title(f'{client_name} - Category2 Split by Revenue\nAll {len(plot_data)} categories included in test', fontweight='bold')
ax1.legend(title='Test Group')
ax1.tick_params(axis='y', labelsize=6)

# Plot 2: Purchases
for test_group in ['Control Group', 'Test Group 1']:
    data = plot_data[plot_data['Test'] == test_group]
    ax2.barh(data['Category2_Short'], data['Purchases'], label=test_group, color=colors[test_group])

ax2.set_xlabel('Purchases')
ax2.set_ylabel('Category2')
ax2.set_title(f'{client_name} - Category2 Split by Purchases\nAll {len(plot_data)} categories included in test', fontweight='bold')
ax2.legend(title='Test Group')
ax2.tick_params(axis='y', labelsize=6)

plt.tight_layout()

timestamp = datetime.now().strftime("%Y%m%d")
plot_file = os.path.join(plots_dir, f"01_DUNGAREES_CATEGORY2_SPLIT_VISUALIZATION_{timestamp}.png")
plt.savefig(plot_file, dpi=150, bbox_inches='tight')
plt.close()

print(f"✓ Visualization saved to: {os.path.basename(plot_file)}\n")

##############################################################################
# STEP 8: SAVING OUTPUTS
##############################################################################

print("STEP 8: Saving outputs...\n")

output_filename = f"01_DUNGAREES_CATEGORY2_SPLIT_{timestamp}.csv"
output_path = os.path.join(csvs_dir, output_filename)

ranked_categories.to_csv(output_path, index=False)
print(f"✓ Category2 split saved to: {output_filename}\n")

##############################################################################
# STEP 9: GENERATE REPORT
##############################################################################

print("STEP 9: Generating report...\n")

report_filename = f"01_DUNGAREES_CATEGORY2_SPLIT_REPORT_{timestamp}.txt"
report_path = os.path.join(reports_dir, report_filename)

report_lines = [
    "="*80,
    "CATEGORY2-BASED CATALOG SPLIT REPORT - DUNGAREES",
    "="*80,
    "",
    f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}",
    f"Client Name: {client_name}",
    f"Test Name: {test_name}",
    f"Data Period: {dat0['date'].min().strftime('%B %d, %Y')} to {dat0['date'].max().strftime('%B %d, %Y')}",
    "",
    "="*80,
    f"CATEGORY2 BREAKDOWN ({len(category_summary)} categories)",
    "="*80,
    ""
]

for _, row in category_summary.iterrows():
    report_lines.append(f"{row['Category2']}")
    report_lines.append(f"  Revenue: ${row['Revenue']:,.0f} | Purchases: {row['Purchases']:,.0f}")
    report_lines.append("")

report_lines.extend([
    "="*80,
    "FINAL BALANCE (Optimized)",
    "="*80,
    "",
    f"Control Group: {len(ranked_categories[ranked_categories['Test'] == 'Control Group'])} categories | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases",
    f"Test Group 1: {len(ranked_categories[ranked_categories['Test'] == 'Test Group 1'])} categories | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases",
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
    f"Category Split CSV: {output_path}",
    f"Report TXT: {report_path}",
    f"Visualization: {plot_file}",
    ""
])

with open(report_path, 'w') as f:
    f.write('\n'.join(report_lines))

print(f"✓ Report saved to: {report_filename}\n")

# Calculate total elapsed time
script_end_time = datetime.now()
elapsed_time = (script_end_time - script_start_time).total_seconds() / 60

print("="*80)
print("CATEGORY2-BASED CATALOG SPLIT COMPLETE")
print("="*80)
print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
print(f"Total Time: {elapsed_time:.1f} minutes\n")

print('\n'.join(report_lines))
