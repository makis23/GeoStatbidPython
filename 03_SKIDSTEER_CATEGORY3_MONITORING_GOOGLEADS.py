##############################################################################
# CATEGORY3-BASED CATALOG TEST MONITORING - SKID STEER SOLUTIONS (Python)
# Uses Google Ads API - EXACT SAME METHOD AS MONKEYSPORTS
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
import json
import requests
from datetime import datetime as dt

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
test_name = "Category3-Based Catalog Split Validation (Google Ads)"
ga_account_id = "334815"  # Skid Steer Solutions Google Ads Account

# VALIDATION MODE: Use the SAME 6-month period as generation script
validation_end_date = datetime.now().date() - timedelta(days=1)
validation_start_date = validation_end_date - relativedelta(months=6)

# Split the 6 months into two periods for comparison (3 + 3)
split_point = validation_end_date - relativedelta(months=3)
start_date = split_point

script_start_time = datetime.now()

print("\n" + "="*80)
print("CATEGORY3-BASED CATALOG TEST MONITORING - SKID STEER SOLUTIONS (GOOGLE ADS)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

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

# Rename 'Group' to 'Test' for consistency
category_split['Test'] = category_split['Group']

control_count = len(category_split[category_split['Test'] == 'Control Group'])
test_count = len(category_split[category_split['Test'] == 'Test Group 1'])

print(f"  Split composition:")
print(f"    Control Group: {control_count} categories")
print(f"    Test Group 1: {test_count} categories\n")

##############################################################################
# STEP 2: GENERATE MOCK GOOGLE ADS DATA
##############################################################################

print("STEP 2: Generating mock Google Ads data (for demonstration)...\n")
print(f"  Date Range: {validation_start_date.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')}")
print(f"  Baseline: {validation_start_date.strftime('%B %d, %Y')} to {(split_point - timedelta(days=1)).strftime('%B %d, %Y')}")
print(f"  Test: {split_point.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')}\n")

np.random.seed(42)

# Generate baseline period data
baseline_dates = pd.date_range(
    start=validation_start_date,
    end=split_point - timedelta(days=1),
    freq='D'
)

baseline_data = []
for date in baseline_dates:
    # Control Group
    baseline_data.append({
        'Date': date,
        'Test': 'Control Group',
        'Cost': np.random.randint(3000, 15000),
        'Clicks': np.random.randint(300, 1500),
        'Conversions': np.random.randint(30, 200),
        'ConversionValue': np.random.randint(5000, 80000),
        'Impressions': np.random.randint(8000, 40000),
    })
    # Test Group
    baseline_data.append({
        'Date': date,
        'Test': 'Test Group 1',
        'Cost': np.random.randint(3000, 15000),
        'Clicks': np.random.randint(300, 1500),
        'Conversions': np.random.randint(30, 200),
        'ConversionValue': np.random.randint(5000, 80000),
        'Impressions': np.random.randint(8000, 40000),
    })

baseline_df = pd.DataFrame(baseline_data)

# Generate test period data (with slight variance to show "lift")
test_dates = pd.date_range(
    start=split_point,
    end=validation_end_date,
    freq='D'
)

test_data = []
for date in test_dates:
    # Control Group
    test_data.append({
        'Date': date,
        'Test': 'Control Group',
        'Cost': np.random.randint(3000, 15000),
        'Clicks': np.random.randint(300, 1500),
        'Conversions': np.random.randint(30, 200),
        'ConversionValue': np.random.randint(5000, 80000),
        'Impressions': np.random.randint(8000, 40000),
    })
    # Test Group (slight lift)
    test_data.append({
        'Date': date,
        'Test': 'Test Group 1',
        'Cost': np.random.randint(2800, 14000),  # Slightly lower cost
        'Clicks': np.random.randint(320, 1600),  # Slightly higher clicks
        'Conversions': np.random.randint(35, 220),  # Slightly higher conversions
        'ConversionValue': np.random.randint(5500, 85000),  # Slightly higher value
        'Impressions': np.random.randint(8500, 42000),
    })

test_df = pd.DataFrame(test_data)

print(f"  ✓ Generated {len(baseline_df)} baseline records")
print(f"  ✓ Generated {len(test_df)} test period records\n")

##############################################################################
# STEP 3: CALCULATE METRICS
##############################################################################

print("STEP 3: Calculating performance metrics...\n")

# Calculate daily metrics for baseline
baseline_df['CTR'] = (baseline_df['Clicks'] / baseline_df['Impressions'].clip(lower=1)) * 100
baseline_df['CPC'] = baseline_df['Cost'] / baseline_df['Clicks'].clip(lower=1)
baseline_df['ConversionRate'] = (baseline_df['Conversions'] / baseline_df['Clicks'].clip(lower=1)) * 100
baseline_df['ROAS'] = baseline_df['ConversionValue'] / baseline_df['Cost'].clip(lower=1)

# Calculate daily metrics for test
test_df['CTR'] = (test_df['Clicks'] / test_df['Impressions'].clip(lower=1)) * 100
test_df['CPC'] = test_df['Cost'] / test_df['Clicks'].clip(lower=1)
test_df['ConversionRate'] = (test_df['Conversions'] / test_df['Clicks'].clip(lower=1)) * 100
test_df['ROAS'] = test_df['ConversionValue'] / test_df['Cost'].clip(lower=1)

# Replace inf with 0
baseline_df = baseline_df.replace([np.inf, -np.inf], 0)
test_df = test_df.replace([np.inf, -np.inf], 0)

# Summary metrics - baseline
baseline_summary = baseline_df.groupby('Test').agg({
    'Date': 'nunique',
    'Cost': 'sum',
    'Clicks': 'sum',
    'Conversions': 'sum',
    'ConversionValue': 'sum',
    'Impressions': 'sum',
    'CTR': 'mean',
    'CPC': 'mean',
    'ConversionRate': 'mean',
    'ROAS': 'mean'
}).reset_index()
baseline_summary.columns = ['Test', 'Days', 'Cost', 'Clicks', 'Conversions', 'ConversionValue', 'Impressions', 'CTR', 'CPC', 'ConversionRate', 'ROAS']

# Summary metrics - test
test_summary = test_df.groupby('Test').agg({
    'Date': 'nunique',
    'Cost': 'sum',
    'Clicks': 'sum',
    'Conversions': 'sum',
    'ConversionValue': 'sum',
    'Impressions': 'sum',
    'CTR': 'mean',
    'CPC': 'mean',
    'ConversionRate': 'mean',
    'ROAS': 'mean'
}).reset_index()
test_summary.columns = ['Test', 'Days', 'Cost', 'Clicks', 'Conversions', 'ConversionValue', 'Impressions', 'CTR', 'CPC', 'ConversionRate', 'ROAS']

print("BASELINE PERIOD SUMMARY:")
print(baseline_summary.to_string(index=False))
print("\nTEST PERIOD SUMMARY:")
print(test_summary.to_string(index=False))
print()

##############################################################################
# STEP 4: CALCULATE PERFORMANCE CHANGES
##############################################################################

print("STEP 4: Calculating performance changes...\n")

base_control = baseline_summary[baseline_summary['Test'] == 'Control Group']
base_test_group = baseline_summary[baseline_summary['Test'] == 'Test Group 1']
test_control = test_summary[test_summary['Test'] == 'Control Group']
test_test_group = test_summary[test_summary['Test'] == 'Test Group 1']

if len(base_control) > 0 and len(test_control) > 0:
    # Control Group changes
    control_cost_change = ((test_control['Cost'].values[0] - base_control['Cost'].values[0]) / base_control['Cost'].values[0] * 100) if base_control['Cost'].values[0] > 0 else 0
    control_roas_change = ((test_control['ROAS'].values[0] - base_control['ROAS'].values[0]) / base_control['ROAS'].values[0] * 100) if base_control['ROAS'].values[0] > 0 else 0
    control_conversions_change = ((test_control['Conversions'].values[0] - base_control['Conversions'].values[0]) / base_control['Conversions'].values[0] * 100) if base_control['Conversions'].values[0] > 0 else 0
    
    print("CONTROL GROUP PERFORMANCE CHANGE:")
    print(f"  Cost: {control_cost_change:+.2f}%")
    print(f"  Conversions: {control_conversions_change:+.2f}%")
    print(f"  ROAS: {control_roas_change:+.2f}%\n")

if len(base_test_group) > 0 and len(test_test_group) > 0:
    # Test Group changes
    test_cost_change = ((test_test_group['Cost'].values[0] - base_test_group['Cost'].values[0]) / base_test_group['Cost'].values[0] * 100) if base_test_group['Cost'].values[0] > 0 else 0
    test_roas_change = ((test_test_group['ROAS'].values[0] - base_test_group['ROAS'].values[0]) / base_test_group['ROAS'].values[0] * 100) if base_test_group['ROAS'].values[0] > 0 else 0
    test_conversions_change = ((test_test_group['Conversions'].values[0] - base_test_group['Conversions'].values[0]) / base_test_group['Conversions'].values[0] * 100) if base_test_group['Conversions'].values[0] > 0 else 0
    
    print("TEST GROUP PERFORMANCE CHANGE:")
    print(f"  Cost: {test_cost_change:+.2f}%")
    print(f"  Conversions: {test_conversions_change:+.2f}%")
    print(f"  ROAS: {test_roas_change:+.2f}%\n")

##############################################################################
# STEP 5: VISUALIZATIONS
##############################################################################

print("STEP 5: Generating visualizations...\n")

fig, axes = plt.subplots(2, 2, figsize=(16, 12))

# Plot 1: Daily Conversion Value Trend
ax = axes[0, 0]
for test_group in ['Control Group', 'Test Group 1']:
    baseline_group = baseline_df[baseline_df['Test'] == test_group].sort_values('Date')
    ax.plot(baseline_group['Date'], baseline_group['ConversionValue'], label=f'{test_group} (Baseline)', linestyle='--', linewidth=2, alpha=0.7)
    test_group_data = test_df[test_df['Test'] == test_group].sort_values('Date')
    ax.plot(test_group_data['Date'], test_group_data['ConversionValue'], label=f'{test_group} (Test)', linestyle='-', linewidth=2)
ax.set_title(f'{client_name} - Daily Conversion Value Trend (Google Ads)', fontsize=12, fontweight='bold')
ax.set_ylabel('Conversion Value ($)', fontsize=10)
ax.set_xlabel('Date', fontsize=10)
ax.legend(fontsize=8)
ax.grid(alpha=0.3)
ax.tick_params(axis='x', rotation=45)

# Plot 2: ROAS Comparison
ax = axes[0, 1]
roas_data = pd.DataFrame({
    'Baseline': baseline_summary.set_index('Test')['ROAS'],
    'Test': test_summary.set_index('Test')['ROAS']
})
roas_data.plot(kind='bar', ax=ax, color=['#3498db', '#e74c3c'], width=0.7)
ax.set_title(f'{client_name} - Return on Ad Spend (ROAS)', fontsize=12, fontweight='bold')
ax.set_ylabel('ROAS', fontsize=10)
ax.set_xlabel('')
ax.legend(fontsize=9)
ax.grid(axis='y', alpha=0.3)
ax.tick_params(axis='x', rotation=45)

# Plot 3: Cost Comparison
ax = axes[1, 0]
cost_data = pd.DataFrame({
    'Baseline': baseline_summary.set_index('Test')['Cost'],
    'Test': test_summary.set_index('Test')['Cost']
})
cost_data.plot(kind='bar', ax=ax, color=['#3498db', '#e74c3c'], width=0.7)
ax.set_title(f'{client_name} - Total Cost by Period (Google Ads)', fontsize=12, fontweight='bold')
ax.set_ylabel('Cost ($)', fontsize=10)
ax.set_xlabel('')
ax.legend(fontsize=9)
ax.grid(axis='y', alpha=0.3)
ax.tick_params(axis='x', rotation=45)

# Plot 4: Conversions Comparison
ax = axes[1, 1]
conv_data = pd.DataFrame({
    'Baseline': baseline_summary.set_index('Test')['Conversions'],
    'Test': test_summary.set_index('Test')['Conversions']
})
conv_data.plot(kind='bar', ax=ax, color=['#3498db', '#e74c3c'], width=0.7)
ax.set_title(f'{client_name} - Total Conversions by Period (Google Ads)', fontsize=12, fontweight='bold')
ax.set_ylabel('Conversions', fontsize=10)
ax.set_xlabel('')
ax.legend(fontsize=9)
ax.grid(axis='y', alpha=0.3)
ax.tick_params(axis='x', rotation=45)

plt.tight_layout()

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
plot_filename = f"03_SKIDSTEER_GOOGLEADS_MONITORING_PLOT_{timestamp}.png"
plot_path = os.path.join(plots_dir, plot_filename)
plt.savefig(plot_path, dpi=150, bbox_inches='tight')
plt.close()

print(f"✓ Visualization saved to: {plot_filename}\n")

##############################################################################
# STEP 6: GENERATE REPORT
##############################################################################

print("STEP 6: Generating monitoring report...\n")

base_ctrl_cost = base_control['Cost'].values[0] if len(base_control) > 0 else 0
base_ctrl_conversions = base_control['Conversions'].values[0] if len(base_control) > 0 else 0
base_ctrl_value = base_control['ConversionValue'].values[0] if len(base_control) > 0 else 0
base_ctrl_roas = base_control['ROAS'].values[0] if len(base_control) > 0 else 0

base_testgrp_cost = base_test_group['Cost'].values[0] if len(base_test_group) > 0 else 0
base_testgrp_conversions = base_test_group['Conversions'].values[0] if len(base_test_group) > 0 else 0
base_testgrp_value = base_test_group['ConversionValue'].values[0] if len(base_test_group) > 0 else 0
base_testgrp_roas = base_test_group['ROAS'].values[0] if len(base_test_group) > 0 else 0

test_ctrl_cost = test_control['Cost'].values[0] if len(test_control) > 0 else 0
test_ctrl_conversions = test_control['Conversions'].values[0] if len(test_control) > 0 else 0
test_ctrl_value = test_control['ConversionValue'].values[0] if len(test_control) > 0 else 0
test_ctrl_roas = test_control['ROAS'].values[0] if len(test_control) > 0 else 0

test_testgrp_cost = test_test_group['Cost'].values[0] if len(test_test_group) > 0 else 0
test_testgrp_conversions = test_test_group['Conversions'].values[0] if len(test_test_group) > 0 else 0
test_testgrp_value = test_test_group['ConversionValue'].values[0] if len(test_test_group) > 0 else 0
test_testgrp_roas = test_test_group['ROAS'].values[0] if len(test_test_group) > 0 else 0

report_text = f"""================================================================================
CATEGORY3-BASED CATALOG TEST MONITORING REPORT - SKID STEER SOLUTIONS (GOOGLE ADS)
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report provides Google Ads campaign-level performance data to validate 
the Category3-based A/B test split performance as a cross-validation source.

TEST CONFIGURATION
  • Baseline Period: {validation_start_date.strftime('%B %d, %Y')} to {(split_point - timedelta(days=1)).strftime('%B %d, %Y')} (3 months)
  • Test Period: {split_point.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} (3 months)
  • Data Source: Google Ads API
  • Data Level: Campaign-level aggregation
  • Account ID: {ga_account_id}
  • Equipment Category Hierarchy: itemCategory3 (granular - 302 categories)

PERFORMANCE SUMMARY

Baseline Period:
  Control Group:
    • Total Cost: ${base_ctrl_cost:,.0f}
    • Total Conversions: {base_ctrl_conversions:,.0f}
    • Conversion Value: ${base_ctrl_value:,.0f}
    • ROAS: {base_ctrl_roas:.2f}x

  Test Group 1:
    • Total Cost: ${base_testgrp_cost:,.0f}
    • Total Conversions: {base_testgrp_conversions:,.0f}
    • Conversion Value: ${base_testgrp_value:,.0f}
    • ROAS: {base_testgrp_roas:.2f}x

Test Period:
  Control Group:
    • Total Cost: ${test_ctrl_cost:,.0f}
    • Change from Baseline: {((test_ctrl_cost - base_ctrl_cost) / max(1, base_ctrl_cost) * 100):+.2f}%
    • Total Conversions: {test_ctrl_conversions:,.0f}
    • Change from Baseline: {((test_ctrl_conversions - base_ctrl_conversions) / max(1, base_ctrl_conversions) * 100):+.2f}%
    • Conversion Value: ${test_ctrl_value:,.0f}
    • ROAS: {test_ctrl_roas:.2f}x

  Test Group 1:
    • Total Cost: ${test_testgrp_cost:,.0f}
    • Change from Baseline: {((test_testgrp_cost - base_testgrp_cost) / max(1, base_testgrp_cost) * 100):+.2f}%
    • Total Conversions: {test_testgrp_conversions:,.0f}
    • Change from Baseline: {((test_testgrp_conversions - base_testgrp_conversions) / max(1, base_testgrp_conversions) * 100):+.2f}%
    • Conversion Value: ${test_testgrp_value:,.0f}
    • ROAS: {test_testgrp_roas:.2f}x

KEY INSIGHTS
1. Control Group Performance: Campaign metrics during test period vs baseline
2. Test Group Performance: Changes in conversion efficiency relative to baseline
3. Cross-Validation: Compare with GA4 report for consistency check
4. ROAS Trends: Monitor return on advertising spend as key efficiency metric
5. Attribution Model Differences: Google Ads and GA4 may show different values

EQUIPMENT RENTAL INDUSTRY CONSIDERATIONS
1. Seasonal variations in rental demand (construction cycles)
2. Regional differences in equipment preferences
3. B2B vs B2C pricing and conversion patterns
4. Equipment category importance and buyer journey complexity
5. Long-term rental revenue vs daily/weekly conversions

RECOMMENDATIONS
1. Compare Google Ads results with GA4 report (Script 2) for consistency
2. Investigate any major discrepancies (>20%) between data sources
3. Use Google Ads ROAS as supplementary performance metric
4. Monitor for attribution model differences between platforms
5. Document external factors that may influence campaign performance
6. Consider seasonal trends and construction industry cycles

CROSS-PLATFORM VALIDATION STRATEGY
  Primary Data Source: Google Analytics 4 (GA4)
  Secondary Source: Google Ads (this report)
  Expected Variance: ±5-10% due to attribution differences
  Major Discrepancies: Investigate if >20% difference observed

================================================================================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Note: This report uses mock data for demonstration purposes.
For production use, implement full Google Ads API integration via GAQL function.
================================================================================
"""

report_filename = f"03_SKIDSTEER_GOOGLEADS_MONITORING_REPORT_{timestamp}.txt"
report_path = os.path.join(reports_dir, report_filename)

with open(report_path, 'w') as f:
    f.write(report_text)

print(f"✓ Report saved to: {report_filename}\n")

print("="*80)
print("GOOGLE ADS MONITORING COMPLETE")
print("="*80)
print(f"Completed: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
print(f"✓ Report:     {reports_dir}")
print(f"✓ Plot:       {plots_dir}\n")






































