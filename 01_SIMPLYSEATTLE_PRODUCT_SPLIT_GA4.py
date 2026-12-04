##############################################################################
# PRODUCT-BASED CATALOG SPLIT - SIMPLY SEATTLE (Python)
# Uses itemName from GA4 (No category data available)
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
simplyseattle_dir = os.path.join(output_dir, "SIMPLYSEATTLE")
csvs_dir = os.path.join(simplyseattle_dir, "csvs")
reports_dir = os.path.join(simplyseattle_dir, "reports")
plots_dir = os.path.join(simplyseattle_dir, "plots")

os.makedirs(csvs_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "Simply Seattle"
test_name = "Product-Based Catalog Split"
ga4id = "314888812"

# ── DB config ──────────────────────────────────────────────────────────────
# Set DB_ENABLED = False to skip all database writes (file-only mode).
DB_ENABLED = True
ARGOS_USER_EMAIL = "efthymios@statbid.com"
# ──────────────────────────────────────────────────────────────────────────

script_start_time = datetime.now()

print("\n" + "="*80)
print("PRODUCT-BASED CATALOG SPLIT - SIMPLY SEATTLE")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: AUTHENTICATE & FETCH DATA
##############################################################################

print("STEP 1: Authenticating and fetching GA4 data...")
print("  (Using itemName - product names)\n")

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

# Get 6 months of historical data - Use 2024 dates to match Script 3
end_date = date(2024, 10, 28) - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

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
print(f"  ✓ Retrieved {len(dat):,} rows in {fetch_time:.1f} seconds\n")

# Clean product data
dat['itemName'] = dat['itemName'].replace(['(not set)', '', None], 'Uncategorized')
dat['itemName'] = dat['itemName'].fillna('Uncategorized')

print(f"✓ Final dataset: {len(dat):,} rows")
print(f"✓ Unique products: {dat['itemName'].nunique():,}\n")

##############################################################################
# STEP 2: PREPARE DATA FOR OPTIMIZATION
##############################################################################

print("STEP 2: Preparing data for optimization...\n")

# Use ALL 6 months for product assignment
dat0 = dat.copy()

# Aggregate by product (all dates combined) - using itemName
products = dat0.groupby('itemName').agg({
    'itemRevenue': 'sum',
    'itemsPurchased': 'sum'
}).reset_index()

products.columns = ['Product', 'Revenue', 'Purchases']

# Remove uncategorized entries
products = products[products['Product'] != 'Uncategorized'].copy()

# Sort by revenue
products = products.sort_values('Revenue', ascending=False).reset_index(drop=True)

print(f"Products to split: {len(products)}")
print(f"Total Revenue: ${products['Revenue'].sum():,.0f}")
print(f"Total Purchases: {products['Purchases'].sum():,.0f}\n")

##############################################################################
# STEP 3: OPTIMIZATION - FIND BALANCED SPLIT
##############################################################################

print("STEP 3: Running RMSE optimization algorithm...")
print("  (Testing combinations to minimize revenue/purchase differences)\n")

best_rmse = float('inf')
best_split = None
best_control_indices = None
best_test_indices = None

n_products = len(products)
n_iterations = min(5000, 2 ** min(n_products, 15))

print(f"  Running {n_iterations:,} iterations...\n")

np.random.seed(42)

for iteration in range(n_iterations):
    # Random split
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
    'Product': products['Product'],
    'Revenue': products['Revenue'],
    'Purchases': products['Purchases'],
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

control_purch = control['Purchases'].sum()
test_purch = test['Purchases'].sum()
total_purch = control_purch + test_purch

revenue_diff = abs(control_revenue - test_revenue) / total_revenue * 100
purch_diff = abs(control_purch - test_purch) / total_purch * 100

balance_score = 100 - ((revenue_diff + purch_diff) / 2)

print(f"Control Group:")
print(f"  • Products: {len(control)}")
print(f"  • Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}%)")
print(f"  • Purchases: {control_purch:,.0f} ({control_purch/total_purch*100:.1f}%)\n")

print(f"Test Group 1:")
print(f"  • Products: {len(test)}")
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
split_csv_path = os.path.join(csvs_dir, f"01_SIMPLYSEATTLE_PRODUCT_SPLIT_{timestamp}.csv")

split_assignment.to_csv(split_csv_path, index=False)
print(f"✓ Split saved: {split_csv_path}\n")

##############################################################################
# STEP 6: CREATE VISUALIZATION
##############################################################################

print("STEP 6: Creating visualization...\n")

fig, axes = plt.subplots(2, 2, figsize=(14, 10))
fig.suptitle(f'{client_name} - Product-Based Split Distribution', fontsize=14, fontweight='bold')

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

# Products breakdown
ax = axes[1, 0]
control_prods = control.nlargest(8, 'Revenue')
y_pos = np.arange(len(control_prods))
ax.barh(y_pos, control_prods['Revenue'].values, alpha=0.7, color='#2ecc71')
ax.set_yticks(y_pos)
ax.set_yticklabels([p[:40] for p in control_prods['Product'].values], fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Products - Control Group')
ax.invert_yaxis()

# Test products
ax = axes[1, 1]
test_prods = test.nlargest(8, 'Revenue')
y_pos = np.arange(len(test_prods))
ax.barh(y_pos, test_prods['Revenue'].values, alpha=0.7, color='#e74c3c')
ax.set_yticks(y_pos)
ax.set_yticklabels([p[:40] for p in test_prods['Product'].values], fontsize=9)
ax.set_xlabel('Revenue ($)', fontweight='bold')
ax.set_title('Top Products - Test Group 1')
ax.invert_yaxis()

plt.tight_layout()

plot_path = os.path.join(plots_dir, f"01_SIMPLYSEATTLE_PRODUCT_SPLIT_VISUALIZATION_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 7: CREATE REPORT
##############################################################################

print("STEP 7: Creating report...\n")

report_content = f"""================================================================================
SIMPLY SEATTLE PRODUCT-BASED SPLIT REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report documents the product-based A/B test split generation for Simply Seattle using GA4 data.
Since itemCategory dimensions are not available, we use itemName (product names) for splitting.

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: Product Name (itemName)
  • Splitting Method: RMSE Optimization Algorithm
  • Reason for Product-Based: itemCategory not populated in GA4

DATA OVERVIEW
  • Total Products: {len(products)}
  • Total Revenue Analyzed: ${total_revenue:,.0f}
  • Total Purchases Analyzed: {total_purch:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} products
    - Revenue: ${control_revenue:,.0f} ({control_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {control_purch:,.0f} ({control_purch/total_purch*100:.1f}% of total)

  • Test Group 1: {len(test)} products
    - Revenue: ${test_revenue:,.0f} ({test_revenue/total_revenue*100:.1f}% of total)
    - Purchases: {test_purch:,.0f} ({test_purch/total_purch*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Balance Quality: {'Excellent' if balance_score >= 95 else 'Good' if balance_score >= 90 else 'Acceptable'}
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purch_diff:.2f}%

INTERPRETATION
The optimization algorithm achieved a balance score of {balance_score:.2f}%, with revenue and purchase differences of only {revenue_diff:.2f}% and {purch_diff:.2f}% respectively. This product-based split is suitable for A/B testing.

KEY PRODUCTS IN EACH GROUP

Control Group:
"""

for idx, row in control.iterrows():
    report_content += f"  • {row['Product']} (${row['Revenue']:,.0f})\n"

report_content += f"""
Test Group 1:
"""

for idx, row in test.iterrows():
    report_content += f"  • {row['Product']} (${row['Revenue']:,.0f})\n"

report_content += f"""
RECOMMENDATIONS
1. Review the split allocation above to ensure alignment with your testing strategy
2. Implement holdout/control group at the product level in your advertising platform
3. Deploy test changes only to Test Group 1 products
4. Monitor performance daily and track key metrics: revenue, purchases, ROAS
5. Use the monitoring scripts to compare performance between groups
6. Minimum test duration should be at least 60 days for statistical significance
7. Ensure statistical significance before drawing conclusions

NEXT STEPS
1. Run 02_SIMPLYSEATTLE_PRODUCT_MONITORING_GA4.py to monitor test performance
2. Run 03_SIMPLYSEATTLE_PRODUCT_MONITORING_GOOGLEADS.py to validate with Google Ads data
3. Export this split to your campaign management platform
4. Begin A/B test with the defined control and test groups

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: itemName (Product-Based Split)
================================================================================
"""

report_path = os.path.join(reports_dir, f"01_SIMPLYSEATTLE_PRODUCT_SPLIT_REPORT_{timestamp}.txt")
with open(report_path, 'w', encoding='utf-8') as f:
    f.write(report_content)

print(f"✓ Report saved: {report_path}\n")

##############################################################################
# STEP 8: WRITE TO ARGOS DATABASE (Section 8 schema)
##############################################################################

if DB_ENABLED:
    print("STEP 8: Writing split to Argos database...\n")
    try:
        from ab_testing_db import (
            get_db_connection, get_website_id, get_user_id_by_email,
            find_or_create_ab_test, insert_generation, set_launched_snapshot,
            insert_group, insert_units_batch, upsert_moe,
        )
        import math

        conn = get_db_connection()

        # ── Look up FK values ──────────────────────────────────────────────
        website_id = get_website_id(conn, client_name)
        if not website_id:
            raise ValueError(f"No website found in Argos for '{client_name}'. Check the websites table.")
        created_by = get_user_id_by_email(conn, ARGOS_USER_EMAIL) or 1
        print(f"  website_id={website_id}  created_by={created_by}")

        # ── ab_tests ───────────────────────────────────────────────────────
        ab_test_id = find_or_create_ab_test(
            conn,
            website_id=website_id,
            name=test_name,
            test_type="product",
            data_source="ga4",
            optimization_metric="revenue",
            start_date=start_date,
            created_by=created_by,
        )
        print(f"  ab_test_id={ab_test_id}")

        # ── ab_test_generations ────────────────────────────────────────────
        # bootstrap_start_date = 12 months before analysis window
        bootstrap_start = start_date - relativedelta(months=12)

        generation_id = insert_generation(
            conn,
            ab_test_id=ab_test_id,
            analysis_start_date=start_date,
            analysis_end_date=end_date,
            bootstrap_start_date=bootstrap_start,
            outlier_exclusion_count=0,
            seed_used=42,
            composite_rmse=best_rmse,
            power_est_days=None,
        )
        print(f"  generation_id={generation_id}")

        # Mark this generation as the launched snapshot
        set_launched_snapshot(conn, ab_test_id, generation_id)

        # ── ab_test_groups ─────────────────────────────────────────────────
        ctrl_group_id = insert_group(
            conn,
            generation_id=generation_id,
            ab_test_id=ab_test_id,
            group_index=0,
            group_role="control",
            group_label="Control Group",
            baseline_transactions=float(control_purch),
            baseline_revenue=float(control_revenue),
        )
        test_group_id = insert_group(
            conn,
            generation_id=generation_id,
            ab_test_id=ab_test_id,
            group_index=1,
            group_role="test",
            group_label="Test Group 1",
            baseline_transactions=float(test_purch),
            baseline_revenue=float(test_revenue),
        )
        print(f"  ctrl_group_id={ctrl_group_id}  test_group_id={test_group_id}")

        # ── ab_test_units ──────────────────────────────────────────────────
        ctrl_units = [
            {
                "unit_value": row["Product"],
                "baseline_transactions": float(row["Purchases"]),
                "baseline_revenue": float(row["Revenue"]),
            }
            for _, row in control.iterrows()
        ]
        test_units = [
            {
                "unit_value": row["Product"],
                "baseline_transactions": float(row["Purchases"]),
                "baseline_revenue": float(row["Revenue"]),
            }
            for _, row in test.iterrows()
        ]
        insert_units_batch(conn, ctrl_group_id, generation_id, ctrl_units)
        insert_units_batch(conn, test_group_id, generation_id, test_units)
        print(f"  Inserted {len(ctrl_units)} control units, {len(test_units)} test units")

        # ── ab_moe_table ───────────────────────────────────────────────────
        # Approximate MOE using the same fallback as the monitoring script.
        # Proper bootstrap requires a 12-month bootstrap window (spec §6.6).
        # se_boot = 0.094 is the fallback from the monitoring script (9.4% 30d MOE).
        _moe_30 = 9.40
        _moe_60 = _moe_30 * math.sqrt(30 / 60)
        _moe_90 = _moe_30 * math.sqrt(30 / 90)
        for metric in ("revenue", "transactions"):
            upsert_moe(conn, generation_id, 30, metric, _moe_30)
            upsert_moe(conn, generation_id, 60, metric, round(_moe_60, 4))
            upsert_moe(conn, generation_id, 90, metric, round(_moe_90, 4))

        conn.close()
        print(f"  ✅ DB writes complete\n")

    except Exception as _db_err:
        print(f"  ⚠️  DB write failed (file output is unaffected): {_db_err}\n")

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


































