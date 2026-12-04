##############################################################################
# CHECK ADVENTURE WAGON DIMENSIONS (GOOGLE ADS ONLY)
# Tests Google Ads API for available dimensions since GA4 has permission issues
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import json
import urllib.request
import urllib.parse
import yaml
import pickle

##############################################################################
# CONFIGURATION
##############################################################################

client_name = "Adventure Wagon"
customer_id = "8049072258"  # Google Ads Account
ga4id = "336199735"  # GA4 Property (has permission issues)

# Test period (6 months)
current_date = date(2024, 10, 31)
end_date = current_date - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print("\n" + "="*80)
print("CHECKING AVAILABLE DIMENSIONS - ADVENTURE WAGON (GOOGLE ADS)")
print("="*80)
print(f"Client: {client_name}")
print(f"Google Ads Account ID: {customer_id}")
print(f"GA4 Property ID: {ga4id} (permission issues - testing Google Ads only)")
print(f"Data period: {start_date} to {end_date}\n")

##############################################################################
# AUTHENTICATE
##############################################################################

print("STEP 1: Authenticating with Google Ads...\n")

# Load credentials
output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
creds_path = os.path.join(output_dir, "credentials.json")
with open(creds_path, 'r') as f:
    creds = json.load(f)

client_id = creds['installed']['client_id']
client_secret = creds['installed']['client_secret']

# Load config from yaml
yaml_path = os.path.join(output_dir, "google-ads.yaml")
with open(yaml_path, 'r') as f:
    config = yaml.safe_load(f)

refresh_token = config.get('refresh_token', '')
developer_token = config['developer_token']
mcc_id = config['login_customer_id']

if not refresh_token or 'NEED_TO_RUN' in refresh_token:
    print("  ❌ No valid refresh token found")
    exit(1)

# Get access token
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

print("  ✓ Got access token\n")

##############################################################################
# TEST VARIOUS DIMENSIONS
##############################################################################

print("STEP 2: Testing various Google Ads dimensions...\n")

api_version = "v19"
aid = customer_id.replace("-", "")
mcc_id_clean = mcc_id.replace("-", "") if "-" in mcc_id else mcc_id

dimensions_to_test = [
    ("Campaigns", "campaign.name"),
    ("Product Brand", "segments.product_brand"),
    ("Product ID", "segments.product_id"),
    ("Product Title", "segments.product_title"),
    ("Product Type 1", "segments.product_type_l1"),
    ("Product Type 2", "segments.product_type_l2"),
    ("Product Type 3", "segments.product_type_l3"),
    ("Product Type 4", "segments.product_type_l4"),
    ("Product Type 5", "segments.product_type_l5"),
    ("Product Channel", "segments.product_channel"),
    ("Product Channel Exclusivity", "segments.product_channel_exclusivity"),
]

results = {}

for dim_name, dim_field in dimensions_to_test:
    print(f"Testing {dim_name}...")
    
    query = f"""
        SELECT 
            {dim_field},
            segments.date,
            metrics.clicks,
            metrics.impressions,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY segments.date
        LIMIT 10000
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
        
        # Parse results
        data_list = []
        
        if isinstance(result, list):
            for batch in result:
                if 'results' in batch:
                    for row in batch['results']:
                        cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
                        # Get dimension value
                        dim_value = "Unknown"
                        if 'campaign' in dim_field:
                            dim_value = row.get('campaign', {}).get('name', '(not set)')
                        elif 'segments' in dim_field:
                            dim_value = row.get('segments', {}).get(dim_field.split('.')[-1], '(not set)')
                        
                        data_list.append({
                            'dimension': dim_value,
                            'date': row.get('segments', {}).get('date', ''),
                            'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                            'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                            'cost': cost_micros / 1_000_000,
                            'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                            'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                        })
        elif isinstance(result, dict) and 'results' in result:
            for row in result['results']:
                cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
                dim_value = "Unknown"
                if 'campaign' in dim_field:
                    dim_value = row.get('campaign', {}).get('name', '(not set)')
                elif 'segments' in dim_field:
                    dim_value = row.get('segments', {}).get(dim_field.split('.')[-1], '(not set)')
                
                data_list.append({
                    'dimension': dim_value,
                    'date': row.get('segments', {}).get('date', ''),
                    'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                    'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                    'cost': cost_micros / 1_000_000,
                    'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                    'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                })
        
        if len(data_list) > 0:
            df = pd.DataFrame(data_list)
            
            # Get unique values
            unique_values = df['dimension'].unique()
            unique_values = [v for v in unique_values if v and v != '(not set)' and v != '']
            
            if len(unique_values) > 0:
                print(f"  ✓ Found {len(unique_values)} unique {dim_name.lower()}")
                
                # Calculate totals
                totals = df.groupby('dimension').agg({
                    'conversion_value': 'sum',
                    'conversions': 'sum',
                    'clicks': 'sum',
                    'cost': 'sum'
                }).reset_index()
                totals = totals.sort_values('conversion_value', ascending=False)
                
                print(f"  ✓ Total revenue: ${totals['conversion_value'].sum():,.0f}")
                print(f"  ✓ Top 5 {dim_name.lower()}:")
                for i, row in totals.head(5).iterrows():
                    pct = (row['conversion_value'] / totals['conversion_value'].sum() * 100) if totals['conversion_value'].sum() > 0 else 0
                    print(f"     {row['dimension']}: ${row['conversion_value']:,.0f} ({pct:.1f}%)")
                
                results[dim_name] = {
                    'available': True,
                    'count': len(unique_values),
                    'revenue': totals['conversion_value'].sum(),
                    'data': totals.head(10)
                }
            else:
                print(f"  ⚠️  Data found but all values are empty/(not set)")
                results[dim_name] = {'available': False, 'reason': 'No valid values'}
        else:
            print(f"  ❌ No data returned")
            results[dim_name] = {'available': False, 'reason': 'No data'}
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        print(f"  ❌ HTTP Error: {e.code}")
        try:
            error_json = json.loads(error_body)
            error_msg = error_json.get('error', {}).get('message', 'Unknown error')
            if 'UNRECOGNIZED_FIELD' in error_msg or 'Unrecognized field' in error_msg:
                print(f"     Dimension not available")
            else:
                print(f"     {error_msg}")
        except:
            print(f"     {error_body[:200]}")
        results[dim_name] = {'available': False, 'reason': f'HTTP {e.code}'}
    except Exception as e:
        print(f"  ❌ Error: {str(e)[:100]}")
        results[dim_name] = {'available': False, 'reason': str(e)[:100]}
    
    print()

##############################################################################
# SUMMARY
##############################################################################

print("="*80)
print("SUMMARY")
print("="*80)
print()

available_dims = [name for name, info in results.items() if info.get('available', False)]
unavailable_dims = [name for name, info in results.items() if not info.get('available', False)]

print(f"✓ Available dimensions: {len(available_dims)}")
for dim in available_dims:
    info = results[dim]
    print(f"   • {dim}: {info['count']} unique values, ${info['revenue']:,.0f} revenue")

print(f"\n✗ Unavailable dimensions: {len(unavailable_dims)}")
for dim in unavailable_dims:
    info = results[dim]
    print(f"   • {dim}: {info.get('reason', 'Unknown error')}")

print()

# Recommendation
if available_dims:
    # Determine best dimension for splitting
    best_dim = None
    best_score = -1
    
    for dim in available_dims:
        info = results[dim]
        count = info['count']
        revenue = info['revenue']
        
        # Calculate balance score (lower is better)
        top_revenue = info['data']['conversion_value'].iloc[0] if len(info['data']) > 0 else 0
        balance_pct = (top_revenue / revenue * 100) if revenue > 0 else 100
        
        # Score: More unique values + better balance (lower top %)
        score = count * (100 - balance_pct)
        
        if score > best_score:
            best_score = score
            best_dim = dim
    
    print("="*80)
    print("RECOMMENDATION")
    print("="*80)
    print(f"\n🎯 Best dimension for A/B splitting: {best_dim}")
    print(f"   • {results[best_dim]['count']} unique values")
    print(f"   • ${results[best_dim]['revenue']:,.0f} total revenue")
    
    top_pct = (results[best_dim]['data']['conversion_value'].iloc[0] / results[best_dim]['revenue'] * 100) if results[best_dim]['revenue'] > 0 else 0
    print(f"   • Top value represents {top_pct:.1f}% of revenue")
    
    if top_pct < 80:
        print(f"   ✓ Balance: GOOD (top value < 80% of revenue)")
    else:
        print(f"   ⚠️  Balance: MAY NEED REBALANCING (top value ≥ 80% of revenue)")
else:
    print("="*80)
    print("RECOMMENDATION")
    print("="*80)
    print("\n⚠️  NO SUITABLE DIMENSIONS FOUND")
    print("   Adventure Wagon may need a campaign-based split or custom dimension")

print("\n" + "="*80)
print("ANALYSIS COMPLETE")
print("="*80)

































