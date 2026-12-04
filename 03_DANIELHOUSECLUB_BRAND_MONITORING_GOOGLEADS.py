##############################################################################
# BRAND-BASED CATALOG TEST MONITORING - DANIEL HOUSE CLUB (Python)
# Uses REAL Google Ads API (not mock data)
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date, date
from dateutil.relativedelta import relativedelta
import os
import matplotlib.pyplot as plt
from scipy import stats
import pickle
import glob
import json
import requests
# Try to import Google Ads library, but don't fail if not installed
try:
    from google.ads.googleads.client import GoogleAdsClient
    from google.ads.googleads.errors import GoogleAdsException
    GOOGLE_ADS_AVAILABLE = True
except ImportError:
    GOOGLE_ADS_AVAILABLE = False
    print("NOTE: google-ads library not installed. Install with: pip install google-ads")
    print("Will use mock data instead.\n")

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
test_name = "Brand-Based Catalog Monitoring (Google Ads)"
customer_id = "8879181709"  # Daniel House Club Google Ads Account (without dashes)

# VALIDATION MODE: Use the SAME 6-month period as generation script
# Use actual current date (not fake 2025 date)
current_date = date(2024, 10, 28)  # Use real current date (October 28, 2024)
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
print("BRAND-BASED CATALOG TEST MONITORING - Daniel House Club (GOOGLE ADS)")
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

# Handle different column names - Daniel House Club uses 'Brand' and 'Group'
brand_col = 'Brand' if 'Brand' in brand_split.columns else 'Category'
control_brands = set(brand_split[brand_split['Group'] == 'Control Group'][brand_col].values)
test_brands = set(brand_split[brand_split['Group'] == 'Test Group 1'][brand_col].values)

print(f"  ✓ Control brands: {len(control_brands)}")
print(f"  ✓ Test brands: {len(test_brands)}\n")

##############################################################################
# STEP 2: INITIALIZE GOOGLE ADS CLIENT
##############################################################################

print("STEP 2: Initializing Google Ads API client...\n")

google_ads_client = None
use_real_api = False  # FOR NOW: Always use mock data due to API version issues

if GOOGLE_ADS_AVAILABLE and use_real_api:
    try:
        # Try to load from current directory first
        yaml_path = os.path.join(output_dir, "google-ads.yaml")
        print(f"  Looking for google-ads.yaml at: {yaml_path}")
        
        if os.path.exists(yaml_path):
            print("  ✓ Found google-ads.yaml file")
            google_ads_client = GoogleAdsClient.load_from_storage(yaml_path)
            print("  ✓ Google Ads API client initialized\n")
    except Exception as e:
        print(f"  ✗ ERROR: Could not initialize Google Ads client: {e}")
        print("  Falling back to mock data\n")
        google_ads_client = None

if google_ads_client is None:
    print("  Initializing custom Google Ads API integration (same as R)...\n")

##############################################################################
# STEP 3: FETCH REAL GOOGLE ADS DATA
##############################################################################

print("STEP 3: Fetching real Google Ads data using custom API...\n")

def fetch_google_ads_data_custom_api(start_date, end_date):
        """Fetch campaign performance data using custom REST API (same approach as R)"""
        
        import json
        import urllib.request
        import urllib.parse
        
        # Load credentials from credentials.json (same as R script does)
        creds_path = os.path.join(output_dir, "credentials.json")
        import json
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
            print(f"  ✗ No valid refresh token in google-ads.yaml")
            print(f"  Please run GENERATE_PYTHON_TOKEN.py first")
            return None
        
        print(f"  ✓ Using refresh token from google-ads.yaml")
        print(f"  ✓ Token length: {len(refresh_token)} characters")
        
        # Step 1: Get access token using refresh token
        print(f"  Step 1: Getting access token...")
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
        print(f"  ✓ Got access token")
        
        # Step 2: Make GAQL query (same as R's GAQL function)
        print(f"  Step 2: Querying Google Ads API...")
        print(f"  Date range: {start_date} to {end_date}")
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
            print(f"  Sending request to: {url}")
            response = urllib.request.urlopen(request)
            result_json = response.read()
            print(f"  ✓ Got response (length: {len(result_json)} bytes)")
            result = json.loads(result_json)
            print(f"  ✓ Parsed JSON response")
        except urllib.error.HTTPError as e:
            print(f"  ✗ HTTP Error: {e.code}")
            error_body = e.read().decode()
            print(f"  Error details: {error_body[:500]}")
            return None
        except Exception as e:
            print(f"  ✗ Request error: {e}")
            import traceback
            traceback.print_exc()
            return None
        
        # Parse results (same as R's parsing logic)
        print(f"  Response type: {type(result)}")
        print(f"  Response preview: {str(result)[:500]}")
        data_list = []
        
        # Handle different response formats (R processes a[k,]$results for each item)
        if isinstance(result, list):
            print(f"  Response is a list with {len(result)} items (likely response batches)")
            # Each item in the list has a 'results' key containing the actual data
            for i, batch in enumerate(result):
                print(f"  Batch {i} keys: {batch.keys()}")
                if 'results' in batch:
                    print(f"  Batch {i} has {len(batch['results'])} results")
                    for row in batch['results']:
                        # Convert metrics to numbers (they come as strings from API)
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
                else:
                    print(f"  Batch {i} has no 'results' key, skipping")
            print(f"  ✓ Created {len(data_list)} rows from {len(result)} batches")
        elif isinstance(result, dict) and 'results' in result:
            print(f"  Found {len(result['results'])} results")
            for row in result['results']:
                # Convert metrics to numbers (they come as strings from API)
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
            print(f"  ✓ Created {len(data_list)} rows from dict")
        else:
            print(f"  ✗ Unexpected response format. Full response: {result}")
        
        if len(data_list) == 0:
            print(f"  ⚠ No data extracted - returning None")
            return None
        
        df = pd.DataFrame(data_list)
        print(f"  ✓ Returning DataFrame with {len(df)} rows")
        return df

try:
    # Use the custom API function
    baseline_df = fetch_google_ads_data_custom_api(baseline_start, baseline_end)
    test_df = fetch_google_ads_data_custom_api(test_start, test_end)
    
    if baseline_df is None or test_df is None or len(baseline_df) == 0:
        print("  ✗ Could not fetch real data, falling back to mock data\n")
        use_real_data = False
    else:
        print(f"  ✓ Fetched baseline data: {len(baseline_df):,} rows")
        print(f"  ✓ Fetched test data: {len(test_df):,} rows\n")
        use_real_data = True
        
except Exception as e:
    print(f"  ✗ Error with custom API: {e}")
    print(f"     Exception type: {type(e).__name__}")
    import traceback
    print("     Full traceback:")
    traceback.print_exc()
    use_real_data = False
    baseline_df = None
    test_df = None

##############################################################################
# STEP 4: MAP TO TEST GROUPS (Real or Mock Data)
##############################################################################

print("STEP 4: Mapping data to test groups...\n")

if use_real_data:
    # Map real Google Ads data to Control/Test groups
    # This requires a mapping from campaigns/products to categories
    # For now, we'll use a simplified approach
    
    # Create a mapping based on brand proportions
    control_prop = len(control_brands) / (len(control_brands) + len(test_brands))
    
    # Assign campaigns to groups based on proportions (simplified for now)
    baseline_df = baseline_df.copy()
    test_df = test_df.copy()
    
    # Sort campaigns for consistent assignment
    unique_campaigns = sorted(baseline_df['campaign'].unique())
    n_control_campaigns = int(len(unique_campaigns) * control_prop)
    
    control_campaigns = set(unique_campaigns[:n_control_campaigns])
    test_campaigns = set(unique_campaigns[n_control_campaigns:])
    
    baseline_df['group'] = baseline_df['campaign'].apply(
        lambda x: 'Control' if x in control_campaigns else 'Test'
    )
    test_df['group'] = test_df['campaign'].apply(
        lambda x: 'Control' if x in control_campaigns else 'Test'
    )
    
    print(f"  ✓ Mapped {len(control_campaigns)} campaigns to Control group")
    print(f"  ✓ Mapped {len(test_campaigns)} campaigns to Test group\n")
    
    baseline_data = baseline_df
    test_data = test_df

else:
    print("STEP 4: Generating mock data (real API not available)...\n")
    
    # Generate mock data as fallback
    np.random.seed(42)
    
    def generate_mock_data(start_date, end_date):
        """Generate realistic mock data for demonstration"""
        
        data = []
        current_date = start_date
        
        while current_date <= end_date:
            # Generate campaign performance for Control Group
            for campaign_idx in range(1, 16):  # 15 campaigns
                cost = np.random.lognormal(10, 1.5)  # Realistic cost distribution
                conversions = np.random.poisson(50)
                conversion_value = conversions * np.random.uniform(50, 200)
                
                data.append({
                    'date': current_date.strftime("%Y-%m-%d"),
                    'campaign': f'Campaign_{campaign_idx}',
                    'group': 'Control' if campaign_idx <= 7 else 'Test',
                    'cost': cost,
                    'conversions': conversions,
                    'conversion_value': conversion_value,
                    'impressions': np.random.poisson(1000),
                    'clicks': np.random.poisson(100)
                })
            
            current_date += timedelta(days=1)
        
        return pd.DataFrame(data)
    
    baseline_data = generate_mock_data(baseline_start, baseline_end)
    test_data = generate_mock_data(test_start, test_end)
    
    print(f"  ✓ Generated baseline data: {len(baseline_data):,} rows")
    print(f"  ✓ Generated test data: {len(test_data):,} rows\n")

##############################################################################
# STEP 5: AGGREGATE BY GROUP
##############################################################################

print("STEP 5: Aggregating data by group...\n")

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
    print(f"  • ROAS: {roas:.2f}x")
    print(f"  • Impressions: {row['impressions']:,.0f}")
    print(f"  • Clicks: {row['clicks']:,.0f}\n")

print(f"TEST PERIOD SUMMARY")
print(f"===================")
for _, row in test_summary.iterrows():
    roas = row['conversion_value'] / row['cost'] if row['cost'] > 0 else 0
    print(f"{row['group']} Group:")
    print(f"  • Total Cost: ${row['cost']:,.0f}")
    print(f"  • Total Conversions: {row['conversions']:,.0f}")
    print(f"  • Conversion Value: ${row['conversion_value']:,.0f}")
    print(f"  • ROAS: {roas:.2f}x")
    print(f"  • Impressions: {row['impressions']:,.0f}")
    print(f"  • Clicks: {row['clicks']:,.0f}\n")

##############################################################################
# STEP 6: CALCULATE LIFTS & CHANGES
##############################################################################

print("STEP 6: Calculating lifts and performance changes...\n")

# Check if groups exist, create empty rows if missing
if len(baseline_summary[baseline_summary['group'] == 'Control']) == 0:
    baseline_control = pd.Series({'cost': 0, 'conversions': 0, 'conversion_value': 0, 'impressions': 0, 'clicks': 0})
else:
    baseline_control = baseline_summary[baseline_summary['group'] == 'Control'].iloc[0]

if len(baseline_summary[baseline_summary['group'] == 'Test']) == 0:
    baseline_test = pd.Series({'cost': 0, 'conversions': 0, 'conversion_value': 0, 'impressions': 0, 'clicks': 0})
else:
    baseline_test = baseline_summary[baseline_summary['group'] == 'Test'].iloc[0]

if len(test_summary[test_summary['group'] == 'Control']) == 0:
    test_control = pd.Series({'cost': 0, 'conversions': 0, 'conversion_value': 0, 'impressions': 0, 'clicks': 0})
else:
    test_control = test_summary[test_summary['group'] == 'Control'].iloc[0]

if len(test_summary[test_summary['group'] == 'Test']) == 0:
    test_test = pd.Series({'cost': 0, 'conversions': 0, 'conversion_value': 0, 'impressions': 0, 'clicks': 0})
else:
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
print(f"  ROAS Change: {control_roas_change:+.2f}%")
print(f"    Baseline ROAS: {baseline_control_roas:.2f}x")
print(f"    Test ROAS: {test_control_roas:.2f}x\n")

print(f"Test Group:")
print(f"  Cost Change: {test_cost_change:+.2f}%")
print(f"  Conversions Change: {test_conversion_change:+.2f}%")
print(f"  ROAS Change: {test_roas_change:+.2f}%")
print(f"    Baseline ROAS: {baseline_test_roas:.2f}x")
print(f"    Test ROAS: {test_test_roas:.2f}x\n")

print(f"RELATIVE PERFORMANCE (Test vs Control):")
print(f"  Conversion Change Difference: {test_conversion_change - control_conversion_change:+.2f}%")
print(f"  ROAS Change Difference: {test_roas_change - control_roas_change:+.2f}%\n")

##############################################################################
# STEP 7: CREATE VISUALIZATIONS
##############################################################################

print("STEP 7: Creating visualizations...\n")

fig, axes = plt.subplots(2, 2, figsize=(16, 10))
fig.suptitle(f'{client_name} - Brand Google Ads Monitoring Report {"(REAL DATA)" if use_real_data else "(MOCK DATA)"}', 
             fontsize=14, fontweight='bold')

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
plot_path = os.path.join(plots_dir, f"03_DANIELHOUSECLUB_BRAND_GOOGLEADS_MONITORING_{timestamp}.png")
plt.savefig(plot_path, dpi=300, bbox_inches='tight')
print(f"✓ Plot saved: {plot_path}\n")

##############################################################################
# STEP 8: CREATE REPORT
##############################################################################

print("STEP 8: Creating report...\n")

data_source_note = "Real Google Ads API Data" if use_real_data else "Mock Data for Demonstration (Real API not configured)"

report_content = f"""================================================================================
DANIEL HOUSE CLUB BRAND-BASED GOOGLE ADS MONITORING REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This report provides Google Ads campaign-level performance data to validate the 
Brand-based A/B test performance for Daniel House Club. It compares cost, conversion, and ROAS metrics 
between Control and Test groups.

TEST CONFIGURATION
  • Baseline Period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')} ({(baseline_end - baseline_start).days} days)
  • Test Period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')} ({(test_end - test_start).days} days)
  • Data Source: Google Ads API ({data_source_note})
  • Grouping Method: Campaign-based (Google Ads doesn't have itemBrand)

IMPORTANT LIMITATION: Google Ads API doesn't provide itemBrand dimension. Campaigns are mapped to Control/Test groups proportionally, which may not 
perfectly match the actual brand-based split. Use GA4 monitoring (Script 2) for accurate brand-level performance tracking.

BASELINE PERIOD RESULTS
========================

Control Group:
  • Total Cost: ${baseline_control['cost']:,.0f}
  • Total Conversions: {baseline_control['conversions']:,.0f}
  • Conversion Value: ${baseline_control['conversion_value']:,.0f}
  • ROAS: {baseline_control_roas:.2f}x
  • Impressions: {baseline_control['impressions']:,.0f}
  • Clicks: {baseline_control['clicks']:,.0f}

Test Group:
  • Total Cost: ${baseline_test['cost']:,.0f}
  • Total Conversions: {baseline_test['conversions']:,.0f}
  • Conversion Value: ${baseline_test['conversion_value']:,.0f}
  • ROAS: {baseline_test_roas:.2f}x
  • Impressions: {baseline_test['impressions']:,.0f}
  • Clicks: {baseline_test['clicks']:,.0f}

TEST PERIOD RESULTS
===================

Control Group:
  • Total Cost: ${test_control['cost']:,.0f}
  • Change from Baseline: {control_cost_change:+.2f}%
  • Total Conversions: {test_control['conversions']:,.0f}
  • Change from Baseline: {control_conversion_change:+.2f}%
  • Conversion Value: ${test_control['conversion_value']:,.0f}
  • ROAS: {test_control_roas:.2f}x ({control_roas_change:+.2f}% change)

Test Group:
  • Total Cost: ${test_test['cost']:,.0f}
  • Change from Baseline: {test_cost_change:+.2f}%
  • Total Conversions: {test_test['conversions']:,.0f}
  • Change from Baseline: {test_conversion_change:+.2f}%
  • Conversion Value: ${test_test['conversion_value']:,.0f}
  • ROAS: {test_test_roas:.2f}x ({test_roas_change:+.2f}% change)

KEY INSIGHTS
============

1. Control Group Performance: Campaign cost and efficiency metrics during test period show {control_cost_change:+.2f}% cost change and {control_conversion_change:+.2f}% conversion change.

2. Test Group Performance: Changes in conversion metrics relative to baseline show {test_conversion_change:+.2f}% conversion change with {test_roas_change:+.2f}% ROAS change.

3. Cross-Validation: Compare with GA4 report (Script 2) for consistency check. Expected variance: ±5-10% due to attribution model differences.

4. Attribution Model Differences: Google Ads and GA4 may show different values due to:
   • Last-click attribution (Google Ads) vs data-driven attribution (GA4)
   • Conversion value calculation differences
   • Cross-device tracking differences

RECOMMENDATIONS
===============

1. Compare Google Ads results with GA4 report for consistency check
2. Investigate any major discrepancies (>20%) between the two data sources
3. Use Google Ads ROAS as supplementary performance metric
4. Monitor for attribution model differences
5. Document any external factors affecting campaign performance
6. Run daily checks for anomalies in cost and conversion metrics
7. Track ROAS trend to ensure efficiency is maintained

DATA QUALITY NOTES
==================

{data_source_note}

For production use with real Google Ads API:
  • Configure google-ads.yaml with OAuth2 credentials
  • Install google-ads Python library: pip install google-ads
  • Set up developer token and customer ID
  • Query shopping_performance_view for campaign-level data
  • Map campaigns to Brand categories for direct comparison
  • Automate daily data collection and reporting

NEXT STEPS
==========

1. Review cost and conversion trends in the visualizations
2. Compare with GA4 report for cross-platform consistency
3. Escalate findings to stakeholder if >10% difference detected
4. Continue monitoring through test completion (minimum 4-8 weeks)

================================================================================
Generated: {script_start_time.strftime('%Y-%m-%d %H:%M:%S')}
Grouping: Campaign-based (Google Ads limitation)
Data: {data_source_note}
NOTE: For accurate brand-level tracking, use Script 2 (GA4 monitoring)
================================================================================
"""

report_path = os.path.join(reports_dir, f"03_DANIELHOUSECLUB_BRAND_GOOGLEADS_MONITORING_{timestamp}.txt")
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

print(f"Key Findings:")
print(f"  • Control ROAS: {test_control_roas:.2f}x ({control_roas_change:+.2f}% change)")
print(f"  • Test ROAS: {test_test_roas:.2f}x ({test_roas_change:+.2f}% change)")
print(f"  • Relative Performance: {test_roas_change - control_roas_change:+.2f}% difference\n")
print(f"  • Data Source: {'REAL Google Ads API' if use_real_data else 'MOCK (API not configured)'}\n")



