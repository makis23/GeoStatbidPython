##############################################################################
# BRAND-BASED CATALOG TEST MONITORING - TACKLEDIRECT (Python)
# Uses Google Ads API
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import os
import matplotlib.pyplot as plt
from scipy import stats
import pickle
import glob

##############################################################################
# CONFIGURATION
##############################################################################

output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
TACKLEDIRECT_dir = os.path.join(output_dir, "TACKLEDIRECT")
splits_dir = os.path.join(TACKLEDIRECT_dir, "csvs")
reports_dir = os.path.join(TACKLEDIRECT_dir, "reports")
plots_dir = os.path.join(TACKLEDIRECT_dir, "plots")

os.makedirs(splits_dir, exist_ok=True)
os.makedirs(reports_dir, exist_ok=True)
os.makedirs(plots_dir, exist_ok=True)

client_name = "TACKLEDIRECT"
test_name = "BRAND-Based Catalog Monitoring (Google Ads)"
# Note: Google Ads Account ID - need to find for TACKLEDIRECT
# ga_account_id = "XXX-XXX-XXXX"  # TACKLEDIRECT Google Ads Account

# VALIDATION MODE: Use the SAME 6-month period as generation script
validation_end_date = datetime.now().date() - timedelta(days=1)
validation_start_date = validation_end_date - relativedelta(months=6)

# Split the 6 months into two periods for comparison (3 + 3)
split_point = validation_end_date - relativedelta(months=3)
baseline_start = validation_start_date
baseline_end = split_point - timedelta(days=1)
test_start = split_point
test_end = validation_end_date

script_start_time = datetime.now()

print("\n" + "="*80)
print("BRAND-BASED CATALOG TEST MONITORING - TACKLEDIRECT (GOOGLE ADS)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: LOAD SPLIT ASSIGNMENT
##############################################################################

print("STEP 1: Loading split assignment...\n")

# Find the latest split CSV
split_files = glob.glob(os.path.join(splits_dir, "01_TACKLEDIRECT_BRAND_SPLIT_*.csv"))
if not split_files:
    print("ERROR: No split file found. Please run 01_TACKLEDIRECT_BRAND_SPLIT_GA4.py first.")
    exit(1)

split_file = sorted(split_files)[-1]
print(f"  Loading: {os.path.basename(split_file)}")

brand_split = pd.read_csv(split_file)

control_brands = set(brand_split[brand_split['Group'] == 'Control Group']['Brand'].values)
test_brands = set(brand_split[brand_split['Group'] == 'Test Group 1']['Brand'].values)

print(f"  ✓ Control brands: {len(control_brands)}")
print(f"  ✓ Test brands: {len(test_brands)}\n")

##############################################################################
# STEP 2: GENERATE MOCK DATA (BRANDion uses real Google Ads API)
##############################################################################

print("STEP 2: Generating mock data for demonstration...\n")
print("  NOTE: In BRANDion, this would use the Google Ads API")
print("  For now, using simulated campaign performance data\n")

np.random.seed(42)

def generate_mock_data(start_date, end_date, control_brands, test_brands):
    """Generate realistic mock data for demonstration"""
    
    data = []
    current_date = start_date
    
    while current_date <= end_date:
        # Generate campaign performance for Control Group
        for campaign_idx in range(1, 11):  # 10 campaigns
            cost = np.random.lognormal(8, 1.2)
            conversions = np.random.poisson(30)
            conversion_value = conversions * np.random.uniform(40, 150)
            
            data.append({
                'date': current_date.strftime("%Y-%m-%d"),
                'campaign': f'Campaign_{campaign_idx}',
                'group': 'Control' if campaign_idx <= 5 else 'Test',
                'cost': cost,
                'conversions': conversions,
                'conversion_value': conversion_value,
                'impressions': np.random.poisson(500),
                'clicks': np.random.poisson(50)
            })
        
        current_date += timedelta(days=1)
    
    return pd.DataFrame(data)

# Generate mock data for baseline and test periods
baseline_data = generate_mock_data(baseline_start, baseline_end, control_brands, test_brands)
test_data = generate_mock_data(test_start, test_end, control_brands, test_brands)

print(f"  ✓ Generated baseline data: {len(baseline_data):,} rows")
print(f"  ✓ Generated test data: {len(test_data):,} rows\n")

##############################################################################
# STEP 3: AGGREGATE BY GROUP
##############################################################################

print("STEP 3: Aggregating data by group...\n")

# Aggregate baseline by group
baseline_summary = baseline_data.groupby('group').agg({
    'cost': 'sum',
    'conversions': 'sum',
    'conversion_value': 'sum',
    'impressions': 'sum',
    'clicks': 'sum'
}).reset_index()

# Aggregate test by group
test_summary = test_data.groupby('group').agg({
    'cost': 'sum',
    'conversions': 'sum',
    'conversion_value': 'sum',
    'impressions': 'sum',
    'clicks': 'sum'
}).reset_index()

# Calculate daily aggregates
baseline_daily = baseline_data.groupby(['date', 'group']).agg({
    'cost': 'sum',
    'conversions': 'sum',
    'conversion_value': 'sum'
}).reset_index()

test_daily = test_data.groupby(['date', 'group']).agg({
    'cost': 'sum',
    'conversions': 'sum',
    'conversion_value': 'sum'
}).reset_index()

print(f"BASELINE PERIOD SUMMARY")
print(f"========================")
for _, row in baseline_summary.iterrows():
    roas = row['conversion_value'] / row['cost'] if row['cost'] > 0 else 0
    print(f"{row['group']} Group:")
    print(f"  • Total Cost: ${row['cost']:,.0f}")
    print(f"  • Total Conversions: {row['conversions']:,.0f}")
    print(f"  • Conversion Value: ${row['conversion_value']:,.0f}")
    print(f"  • ROAS: {roas:.2f}x\n")

print(f"TEST PERIOD SUMMARY")
print(f"===================")
for _, row in test_summary.iterrows():
    roas = row['conversion_value'] / row['cost'] if row['cost'] > 0 else 0
    print(f"{row['group']} Group:")
    print(f"  • Total Cost: ${row['cost']:,.0f}")
    print(f"  • Total Conversions: {row['conversions']:,.0f}")
    print(f"  • Conversion Value: ${row['conversion_value']:,.0f}")
    print(f"  • ROAS: {roas:.2f}x\n")

##############################################################################
# STEP 4: CALCULATE LIFTS & CHANGES
##############################################################################

print("STEP 4: Calculating lifts and performance changes...\n")

baseline_control = baseline_summary[baseline_summary['group'] == 'Control'].iloc[0]
baseline_test = baseline_summary[baseline_summary['group'] == 'Test'].iloc[0]
test_control = test_summary[test_summary['group'] == 'Control'].iloc[0]
test_test = test_summary[test_summary['group'] == 'Test'].iloc[0]

# Calculate changes
control_cost_change = ((test_control['cost'] - baseline_control['cost']) / baseline_control['cost'] * 100) if baseline_control['cost'] > 0 else 0
control_conversion_change = ((test_control['conversions'] - baseline_control['conversions']) / baseline_control['conversions'] * 100) if baseline_control['conversions'] > 0 else 0

test_cost_change = ((test_test['cost'] - baseline_test['cost']) / baseline_test['cost'] * 100) if baseline_test['cost'] > 0 else 0
test_conversion_change = ((test_test['conversions'] - baseline_test['conversions']) / baseline_test['conversions'] * 100) if baseline_test['conversions'] > 0 else 0

# Calculate ROAS
baseline_control_roas = baseline_control['conversion_value'] / baseline_control['cost'] if baseline_control['cost'] > 0 else 0
baseline_test_roas = baseline_test['conversion_value'] / baseline_test['cost'] if baseline_test['cost'] > 0 else 0
test_control_roas = test_control['conversion_value'] / test_control['cost'] if test_control['cost'] > 0 else 0
test_test_roas = test_test['conversion_value'] / test_test['cost'] if test_test['cost'] > 0 else 0

control_roas_change = ((test_control_roas - baseline_control_roas) / baseline_control_roas * 100) if baseline_control_roas > 0 else 0
test_roas_change = ((test_test_roas - baseline_test_roas) / baseline_test_roas * 100) if baseline_test_roas > 0 else 0

print(f"BASELINE vs TEST COMPARISON")
print(f"============================\n")

print(f"Control Group:")
print(f"  Cost Change: {control_cost_change:+.2f}%")
print(f"  Conversions Change: {control_conversion_change:+.2f}%")
print(f"  ROAS Change: {control_roas_change:+.2f}%\n")

print(f"Test Group:")
print(f"  Cost Change: {test_cost_change:+.2f}%")
print(f"  Conversions Change: {test_conversion_change:+.2f}%")
print(f"  ROAS Change: {test_roas_change:+.2f}%\n")

##############################################################################
# STEP 5: CREATE VISUALIZATIONS
##############################################################################

print("STEP 5: Creating visualizations...\n")

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle(f'{client_name} - BRAND-Based Google Ads Monitoring Report', fontsize=14, fontweight='bold')

# Cost trends
ax = axes[0, 0]
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    baseline_group['date'] = pd.to_datetime(baseline_group['date'])
    test_group['date'] = pd.to_datetime(test_group['date'])
    
    ax.plot(baseline_group['date'], baseline_group['cost'], 'o-', label=f'{group} (Baseline)', linewidth=2, markersize=4)
    ax.plot(test_group['date'], test_group['cost'], 's--', label=f'{group} (Test)', linewidth=2, markersize=4)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Cost ($)', fontweight='bold')
ax.set_title('Daily Cost - Baseline vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

# Conversion trends
ax = axes[0, 1]
for group in ['Control', 'Test']:
    baseline_group = baseline_daily[baseline_daily['group'] == group].sort_values('date')
    test_group = test_daily[test_daily['group'] == group].sort_values('date')
    
    baseline_group['date'] = pd.to_datetime(baseline_group['date'])
    test_group['date'] = pd.to_datetime(test_group['date'])
    
    ax.plot(baseline_group['date'], baseline_group['conversions'], 'o-', label=f'{group} (Baseline)', linewidth=2, markersize=4)
    ax.plot(test_group['date'], test_group['conversions'], 's--', label=f'{group} (Test)', linewidth=2, markersize=4)

ax.set_xlabel('Date', fontweight='bold')
ax.set_ylabel('Daily Conversions', fontweight='bold')
ax.set_title('Daily Conversions - Baseline vs Test')
ax.legend()
ax.grid(True, alpha=0.3)

# Cost comparison bars
ax = axes[1, 0]
groups = ['Control', 'Test']
baseline_costs = [baseline_control['cost'], baseline_test['cost']]
test_costs = [test_control['cost'], test_test['cost']]

x = np.arange(len(groups))
width = 0.35

bars1 = ax.bar(x - width/2, baseline_costs, width, label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, test_costs, width, label='Test', alpha=0.7)

ax.set_ylabel('Total Cost ($)', fontweight='bold')
ax.set_title('Cost Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(groups)
ax.legend()

for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'${height:,.0f}', ha='center', va='bottom', fontsize=9)

# ROAS comparison bars
ax = axes[1, 1]
baseline_roas = [baseline_control_roas, baseline_test_roas]
test_roas = [test_control_roas, test_test_roas]

bars1 = ax.bar(x - width/2, baseline_roas, width, label='Baseline', alpha=0.7)
bars2 = ax.bar(x + width/2, test_roas, width, label='Test', alpha=0.7)

ax.set_ylabel('ROAS (x)', fontweight='bold')
ax.set_title('ROAS Comparison - Baseline vs Test')
ax.set_xticks(x)
ax.set_xticklabels(groups)
ax.legend()

for bars in [bars1, bars2]:
    for bar in bars:
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height,
                f'{height:.2f}x', ha='center', va='bottom', fontsize=9)

plt.tight_layout()

timestamp = script_start_time.strftime("%Y%m%d_%H%M%S")
plot_path = os.path.join(plots_dir, f"03_TACKLEDIRECT_BRAND_GOOGLEADS_MONITORING_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 6: CREATE REPORT
##############################################################################

print("STEP 6: Creating report...\n")

report_content = f"""================================================================================
TACKLEDIRECT BRAND-BASED GOOGLE ADS MONITORING REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report provides Google Ads campaign-level performance data to validate the 
BRAND-based A/B test performance. It compares cost, conversion, and ROAS metrics 
between Control and Test groups.

TEST CONFIGURATION
  • Baseline Period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')} ({(baseline_end - baseline_start).days} days)
  • Test Period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')} ({(test_end - test_start).days} days)
  • Data Source: Google Ads API (Mock Data for Demonstration)
  • Split Dimension: BRAND Name (itemName)

NOTE: This report contains MOCK DATA for demonstration purposes. In BRANDion, actual 
Google Ads data would be retrieved via the Google Ads API.

BASELINE PERIOD RESULTS
========================

Control Group:
  • Total Cost: ${baseline_control['cost']:,.0f}
  • Total Conversions: {baseline_control['conversions']:,.0f}
  • Conversion Value: ${baseline_control['conversion_value']:,.0f}
  • ROAS: {baseline_control_roas:.2f}x

Test Group:
  • Total Cost: ${baseline_test['cost']:,.0f}
  • Total Conversions: {baseline_test['conversions']:,.0f}
  • Conversion Value: ${baseline_test['conversion_value']:,.0f}
  • ROAS: {baseline_test_roas:.2f}x

TEST PERIOD RESULTS
===================

Control Group:
  • Total Cost: ${test_control['cost']:,.0f}
  • Change from Baseline: {control_cost_change:+.2f}%
  • Total Conversions: {test_control['conversions']:,.0f}
  • Change from Baseline: {control_conversion_change:+.2f}%
  • ROAS: {test_control_roas:.2f}x ({control_roas_change:+.2f}% change)

Test Group:
  • Total Cost: ${test_test['cost']:,.0f}
  • Change from Baseline: {test_cost_change:+.2f}%
  • Total Conversions: {test_test['conversions']:,.0f}
  • Change from Baseline: {test_conversion_change:+.2f}%
  • ROAS: {test_test_roas:.2f}x ({test_roas_change:+.2f}% change)

KEY INSIGHTS
============

1. Control Group Performance: Campaign cost and efficiency metrics during test period show {control_cost_change:+.2f}% cost change and {control_conversion_change:+.2f}% conversion change.

2. Test Group Performance: Changes in conversion metrics relative to baseline show {test_conversion_change:+.2f}% conversion change with {test_roas_change:+.2f}% ROAS change.

3. Cross-Validation: Compare with GA4 report (Script 2) for consistency check. Expected variance: ±5-10% due to attribution model differences.

RECOMMENDATIONS
===============

1. Compare Google Ads results with GA4 report for consistency check
2. Investigate any major discrepancies (>20%) between the two data sources
3. Use Google Ads ROAS as supplementary performance metric
4. Monitor for attribution model differences
5. Document any external factors affecting campaign performance

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: itemName (BRAND-Based Split)
Data: MOCK FOR DEMONSTRATION
================================================================================
"""

report_path = os.path.join(reports_dir, f"03_TACKLEDIRECT_BRAND_GOOGLEADS_MONITORING_{timestamp}.txt")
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


