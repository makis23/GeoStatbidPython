##############################################################################
# PRODUCT-BASED CATALOG TEST MONITORING - QUICKSHIPTONER.COM (Python)
# Uses Google Ads API - Product-based split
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
# Try to import Google Ads library, but don't fail if not installed
try:
    from google.ads.googleads.client import GoogleAdsClient
    from google.ads.googleads.errors import GoogleAdsException
    GOOGLE_ADS_AVAILABLE = True
except ImportError:
    GOOGLE_ADS_AVAILABLE = False
    print("NOTE: google-ads library not installed. Install with: pip install google-ads")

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
test_name = "Product-Based Catalog Monitoring (Google Ads)"
ga_account_id = "8793810935"  # QuickShipToner.com Google Ads Account ID
customer_id = ga_account_id  # For API calls

# VALIDATION MODE: Use 2024 dates (April-October 2024) for consistency
from datetime import date
current_date = date(2024, 10, 28)
validation_end_date = current_date - timedelta(days=1)
validation_start_date = validation_end_date - relativedelta(months=6)

# Split the 6 months into two periods for comparison (3 + 3)
split_point = validation_end_date - relativedelta(months=3)
baseline_start = validation_start_date
baseline_end = split_point - timedelta(days=1)
test_start = split_point
test_end = validation_end_date

script_start_time = datetime.now()

print("\n" + "="*80)
print("PRODUCT-BASED CATALOG TEST MONITORING - QUICKSHIPTONER (GOOGLE ADS)")
print("="*80)
print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# STEP 1: LOAD SPLIT FILE
##############################################################################

print("STEP 1: Loading product split file...\n")

split_files = glob.glob(os.path.join(csvs_dir, "01_QUICKSHIPTONER_PRODUCT_SPLIT_*.csv"))
if not split_files:
    # Fallback to category split if product split doesn't exist yet
    split_files = glob.glob(os.path.join(csvs_dir, "01_QUICKSHIPTONER_CATEGORY_SPLIT_*.csv"))
split_files = sorted(split_files, reverse=True)

if not split_files:
    raise FileNotFoundError("No product-based split file found")

split_file = split_files[0]
product_split = pd.read_csv(split_file)

print(f"  β“ Loaded {len(product_split)} products from {os.path.basename(split_file)}\n")

# CRITICAL: Must have Test column in split file!
if 'Test' not in product_split.columns:
    raise ValueError("ERROR: Split file is missing 'Test' column!")

control_count = len(product_split[product_split['Test'] == 'Control Group'])
test_count = len(product_split[product_split['Test'] == 'Test Group 1'])

print(f"  Split composition:")
print(f"    Control Group: {control_count} products")
print(f"    Test Group 1: {test_count} products\n")

##############################################################################
# STEP 2: FETCH REAL GOOGLE ADS DATA
##############################################################################

print("STEP 2: Fetching real Google Ads data...\n")

# Extract product lists for mapping
control_products = set(product_split[product_split['Test'] == 'Control Group']['Product'].values)
test_products = set(product_split[product_split['Test'] == 'Test Group 1']['Product'].values)

print(f"  Control products: {len(control_products)}")
print(f"  Test products: {len(test_products)}\n")

def fetch_google_ads_data_custom_api(start_date, end_date):
    """Fetch campaign performance data using custom REST API (same approach as R)"""
    
    import urllib.request
    import urllib.parse
    
    # Load credentials from credentials.json (same as R script does)
    creds_path = os.path.join(output_dir, "credentials.json")
    with open(creds_path, 'r') as f:
        creds = json.load(f)
    
    # Extract client_id and client_secret from credentials.json
    client_id = creds['installed']['client_id']
    client_secret = creds['installed']['client_secret']
    
    # Load refresh token from yaml (should be updated by GENERATE_PYTHON_TOKEN.py)
    yaml_path = os.path.join(output_dir, "google-ads.yaml")
    with open(yaml_path, 'r') as f:
        import yaml
        config = yaml.safe_load(f)
    
    refresh_token = config.get('refresh_token', '')
    developer_token = config['developer_token']
    mcc_id = config['login_customer_id']
    
    if not refresh_token or 'NEED_TO_RUN' in refresh_token:
        print(f"  β— No valid refresh token in google-ads.yaml")
        return None
    
    # Step 1: Get access token using refresh token
    token_url = "https://accounts.google.com/o/oauth2/token"
    token_data = urllib.parse.urlencode({
        'refresh_token': refresh_token,
        'client_id': client_id,
        'client_secret': client_secret,
        'grant_type': 'refresh_token'
    })
    
    req = urllib.request.Request(token_url, data=token_data.encode(), method='POST')
    response = urllib.request.urlopen(req)
    token_info = json.loads(response.read())
    access_token = token_info['access_token']
    
    # Step 2: Make GAQL query
    api_version = "v19"
    aid = customer_id.replace("-", "")
    mcc_id_clean = mcc_id.replace("-", "") if "-" in mcc_id else mcc_id
    
    query = f"""
        SELECT 
            campaign.name,
            segments.date,
            metrics.clicks,
            metrics.impressions,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY segments.date
    """
    
    url = f"https://googleads.googleapis.com/{api_version}/customers/{aid}/googleAds:search"
    
    data = json.dumps({"query": query})
    
    request = urllib.request.Request(url, data=data.encode(), method='POST')
    request.add_header('Content-Type', 'application/json')
    request.add_header('Authorization', f"Bearer {access_token}")
    request.add_header('developer-token', developer_token)
    request.add_header('login-customer-id', mcc_id_clean)
    
    try:
        response = urllib.request.urlopen(request)
        result_json = response.read()
        result = json.loads(result_json)
    except Exception as e:
        print(f"  β— Request error: {e}")
        return None
    
    # Parse results
    data_list = []
    
    if isinstance(result, list):
        for batch in result:
            if 'results' in batch:
                for row in batch['results']:
                    cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
                    data_list.append({
                        'date': row.get('segments', {}).get('date', ''),
                        'campaign': row.get('campaign', {}).get('name', ''),
                        'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                        'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                        'cost': cost_micros / 1_000_000,
                        'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                        'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                    })
    elif isinstance(result, dict) and 'results' in result:
        for row in result['results']:
            cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
            data_list.append({
                'date': row.get('segments', {}).get('date', ''),
                'campaign': row.get('campaign', {}).get('name', ''),
                'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                'cost': cost_micros / 1_000_000,
                'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
            })
    
    if len(data_list) == 0:
        return None
    
    return pd.DataFrame(data_list)

# Fetch real data
try:
    baseline_df_raw = fetch_google_ads_data_custom_api(baseline_start, baseline_end)
    test_df_raw = fetch_google_ads_data_custom_api(test_start, test_end)
    
    if baseline_df_raw is None or test_df_raw is None or len(baseline_df_raw) == 0:
        print("  β— Could not fetch real data, falling back to mock data\n")
        use_real_data = False
    else:
        print(f"  β“ Fetched baseline data: {len(baseline_df_raw):,} rows")
        print(f"  β“ Fetched test data: {len(test_df_raw):,} rows\n")
        use_real_data = True
        
except Exception as e:
    print(f"  β— Error fetching data: {e}\n")
    use_real_data = False
    baseline_df_raw = None
    test_df_raw = None

# If real data failed, generate mock data
if not use_real_data:
    print("STEP 2 (FALLBACK): Generating mock Google Ads data...\n")
    np.random.seed(42)
    
    # Generate baseline period data
    baseline_dates = pd.date_range(start=baseline_start, end=baseline_end, freq='D')
    baseline_df_raw = pd.DataFrame([{
        'date': date.strftime("%Y-%m-%d"),
        'campaign': f'Campaign_{i}',
        'clicks': np.random.randint(500, 2000),
        'impressions': np.random.randint(10000, 50000),
        'cost': np.random.randint(5, 20),
        'conversions': np.random.randint(50, 300),
        'conversion_value': np.random.randint(10000, 100000)
    } for date in baseline_dates for i in range(1, 16)])
    
    # Generate test period data
    test_dates = pd.date_range(start=test_start, end=test_end, freq='D')
    test_df_raw = pd.DataFrame([{
        'date': date.strftime("%Y-%m-%d"),
        'campaign': f'Campaign_{i}',
        'clicks': np.random.randint(500, 2000),
        'impressions': np.random.randint(10000, 50000),
        'cost': np.random.randint(5, 20),
        'conversions': np.random.randint(50, 300),
        'conversion_value': np.random.randint(10000, 100000)
    } for date in test_dates for i in range(1, 16)])
    
    print(f"  β“ Generated mock baseline data: {len(baseline_df_raw):,} rows")
    print(f"  β“ Generated mock test data: {len(test_df_raw):,} rows\n")

# Map campaigns to test groups (simplified for now)
baseline_df_raw = baseline_df_raw.copy()
test_df_raw = test_df_raw.copy()

unique_campaigns = sorted(baseline_df_raw['campaign'].unique())
control_prop = len(control_products) / (len(control_products) + len(test_products))
n_control_campaigns = int(len(unique_campaigns) * control_prop)

control_campaigns = set(unique_campaigns[:n_control_campaigns])
test_campaigns = set(unique_campaigns[n_control_campaigns:])

baseline_df_raw['group'] = baseline_df_raw['campaign'].apply(
    lambda x: 'Control' if x in control_campaigns else 'Test'
)
test_df_raw['group'] = test_df_raw['campaign'].apply(
    lambda x: 'Control' if x in control_campaigns else 'Test'
)

# Rename columns to match original structure
baseline_df = baseline_df_raw.copy()
baseline_df['Date'] = pd.to_datetime(baseline_df['date'])
baseline_df['Test'] = baseline_df['group'].apply(lambda x: 'Control Group' if x == 'Control' else 'Test Group 1')
baseline_df['Cost'] = baseline_df['cost']
baseline_df['Clicks'] = baseline_df['clicks']
baseline_df['Conversions'] = baseline_df['conversions']
baseline_df['ConversionValue'] = baseline_df['conversion_value']
baseline_df['Impressions'] = baseline_df['impressions']

test_df = test_df_raw.copy()
test_df['Date'] = pd.to_datetime(test_df['date'])
test_df['Test'] = test_df['group'].apply(lambda x: 'Control Group' if x == 'Control' else 'Test Group 1')
test_df['Cost'] = test_df['cost']
test_df['Clicks'] = test_df['clicks']
test_df['Conversions'] = test_df['conversions']
test_df['ConversionValue'] = test_df['conversion_value']
test_df['Impressions'] = test_df['impressions']

print(f"  β“ Mapped {len(control_campaigns)} campaigns to Control group")
print(f"  β“ Mapped {len(test_campaigns)} campaigns to Test group\n")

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
plot_filename = f"03_QUICKSHIPTONER_GOOGLEADS_MONITORING_PLOT_{timestamp}.png"
plot_path = os.path.join(plots_dir, plot_filename)
plt.savefig(plot_path, dpi=150, bbox_inches='tight')
plt.close()

print(f"β“ Visualization saved to: {plot_filename}\n")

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
PRODUCT-BASED CATALOG TEST MONITORING REPORT - QUICKSHIPTONER (GOOGLE ADS)
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report provides Google Ads campaign-level performance data to validate 
the Product-based A/B test split performance as a cross-validation source.

CRITICAL LIMITATION: Google Ads API does NOT provide itemName product-level data.
This script uses CAMPAIGN-level aggregation as a proxy. Campaigns are assigned
to Control/Test groups proportionally based on the product split, but this does
NOT guarantee that campaigns actually correspond to the specific products in each group.
For accurate product-level tracking, rely on GA4 Script 2 monitoring reports.

TEST CONFIGURATION
  • Baseline Period: {validation_start_date.strftime('%B %d, %Y')} to {(split_point - timedelta(days=1)).strftime('%B %d, %Y')} (3 months)
  • Test Period: {split_point.strftime('%B %d, %Y')} to {validation_end_date.strftime('%B %d, %Y')} (3 months)
  • Data Source: Google Ads API
  • Data Level: Campaign-level aggregation (PROXY - not true product-level)
  • Account ID: {ga_account_id}
  • Disclaimer: Campaign assignment is proportional approximation only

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

RECOMMENDATIONS
1. Compare Google Ads results with GA4 report (Script 2) for consistency
2. Investigate any major discrepancies (>20%) between data sources
3. Use Google Ads ROAS as supplementary performance metric
4. Monitor for attribution model differences between platforms
5. Document external factors that may influence campaign performance
6. Consider seasonal trends and promotional activities

CROSS-PLATFORM VALIDATION STRATEGY
  Primary Data Source: Google Analytics 4 (GA4)
  Secondary Source: Google Ads (this report)
  Expected Variance: Β±5-10% due to attribution differences
  Major Discrepancies: Investigate if >20% difference observed

================================================================================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Data Source: {'Real Google Ads API Data' if use_real_data else 'Mock Data (API unavailable)'}
================================================================================
"""

report_filename = f"03_QUICKSHIPTONER_GOOGLEADS_MONITORING_REPORT_{timestamp}.txt"
report_path = os.path.join(reports_dir, report_filename)

with open(report_path, 'w') as f:
    f.write(report_text)

print(f"β“ Report saved to: {report_filename}\n")

print("="*80)
print("GOOGLE ADS MONITORING COMPLETE")
print("="*80)
print(f"Completed: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
print(f"β“ Report:     {reports_dir}")
print(f"β“ Plot:       {plots_dir}\n")




