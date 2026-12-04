##############################################################################
# CHECK ALL AVAILABLE DIMENSIONS - MOJOMOTOSPORT
# Tests both Google Ads API and GA4 API for available dimensions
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

client_name = "RoyalSwimmingPools.com"
customer_id = "9744442392"  # Google Ads Account
ga4id = "333681847"  # GA4 Property

# Test period (6 months)
current_date = date(2024, 10, 28)
end_date = current_date - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print("\n" + "="*80)
print("CHECKING ALL AVAILABLE DIMENSIONS - ROYALSWIMMINGPOOLS.COM")
print("="*80)
print(f"Client: {client_name}")
print(f"Google Ads Account ID: {customer_id}")
print(f"GA4 Property ID: {ga4id}")
print(f"Data period: {start_date} to {end_date}\n")

##############################################################################
# PART 1: GOOGLE ADS API DIMENSIONS
##############################################################################

print("="*80)
print("PART 1: GOOGLE ADS API DIMENSIONS")
print("="*80)
print()

# Authenticate
output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
creds_path = os.path.join(output_dir, "credentials.json")
with open(creds_path, 'r') as f:
    creds = json.load(f)

client_id = creds['installed']['client_id']
client_secret = creds['installed']['client_secret']

yaml_path = os.path.join(output_dir, "google-ads.yaml")
with open(yaml_path, 'r') as f:
    config = yaml.safe_load(f)

refresh_token = config.get('refresh_token', '')
developer_token = config['developer_token']
mcc_id = config['login_customer_id']

if not refresh_token or 'NEED_TO_RUN' in refresh_token:
    print("  ❌ No valid Google Ads refresh token found")
    google_ads_available = False
else:
    google_ads_available = True
    
    # Get access token
    try:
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
        
        print("  ✓ Google Ads API authentication successful\n")
        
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
        ]
        
        results_googleads = {}
        
        for dim_name, dim_field in dimensions_to_test:
            print(f"Testing Google Ads {dim_name}...")
            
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
                                if 'campaign' in dim_field:
                                    dim_value = row.get('campaign', {}).get('name', '(not set)')
                                elif 'segments' in dim_field:
                                    dim_value = row.get('segments', {}).get(dim_field.split('.')[-1], '(not set)')
                                
                                data_list.append({
                                    'dimension': dim_value,
                                    'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                                    'cost': cost_micros / 1_000_000,
                                    'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                                    'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                                })
                elif isinstance(result, dict) and 'results' in result:
                    for row in result['results']:
                        cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
                        if 'campaign' in dim_field:
                            dim_value = row.get('campaign', {}).get('name', '(not set)')
                        elif 'segments' in dim_field:
                            dim_value = row.get('segments', {}).get(dim_field.split('.')[-1], '(not set)')
                        
                        data_list.append({
                            'dimension': dim_value,
                            'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                            'cost': cost_micros / 1_000_000,
                            'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                            'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                        })
                
                if len(data_list) > 0:
                    df = pd.DataFrame(data_list)
                    unique_values = df['dimension'].unique()
                    unique_values = [v for v in unique_values if v and v != '(not set)' and v != '']
                    
                    if len(unique_values) > 0:
                        print(f"  ✓ Found {len(unique_values)} unique values")
                        
                        totals = df.groupby('dimension').agg({
                            'conversion_value': 'sum',
                            'conversions': 'sum',
                        }).reset_index()
                        totals = totals.sort_values('conversion_value', ascending=False)
                        
                        print(f"  ✓ Total revenue: ${totals['conversion_value'].sum():,.0f}")
                        top_5 = totals.head(5)
                        print(f"  ✓ Top 5 {dim_name.lower()}:")
                        for _, row in top_5.iterrows():
                            pct = (row['conversion_value'] / totals['conversion_value'].sum() * 100) if totals['conversion_value'].sum() > 0 else 0
                            print(f"     {row['dimension'][:60]}: ${row['conversion_value']:,.0f} ({pct:.1f}%)")
                        
                        results_googleads[dim_name] = {
                            'available': True,
                            'count': len(unique_values),
                            'revenue': totals['conversion_value'].sum(),
                            'data': totals.head(10)
                        }
                    else:
                        print(f"  ⚠️  No valid values")
                        results_googleads[dim_name] = {'available': False, 'reason': 'No valid values'}
                else:
                    print(f"  ❌ No data")
                    results_googleads[dim_name] = {'available': False, 'reason': 'No data'}
                    
            except urllib.error.HTTPError as e:
                error_body = e.read().decode()
                try:
                    error_json = json.loads(error_body)
                    error_msg = error_json.get('error', {}).get('message', 'Unknown error')
                    if 'UNRECOGNIZED_FIELD' in error_msg or 'Unrecognized field' in error_msg:
                        print(f"  ❌ Dimension not available")
                    else:
                        print(f"  ❌ Error: {error_msg[:100]}")
                except:
                    pass
                results_googleads[dim_name] = {'available': False}
            except Exception as e:
                print(f"  ❌ Error: {str(e)[:100]}")
                results_googleads[dim_name] = {'available': False}
            
            print()
    except Exception as e:
        print(f"  ❌ Authentication failed: {e}")
        google_ads_available = False

if not google_ads_available:
    print("  ⚠️  Skipping Google Ads API check\n")
    results_googleads = {}

##############################################################################
# PART 2: GA4 API DIMENSIONS
##############################################################################

print("="*80)
print("PART 2: GA4 API DIMENSIONS")
print("="*80)
print()

# Authenticate with GA4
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
        from google.auth.transport.requests import Request
        from google_auth_oauthlib.flow import InstalledAppFlow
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
    
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    return BetaAnalyticsDataClient(credentials=creds)

try:
    client = ga4_authenticate()
    print("  ✓ GA4 authentication successful\n")
    
    dimensions_to_test_ga4 = [
        ("itemCategory", "itemCategory"),
        ("itemCategory2", "itemCategory2"),
        ("itemCategory3", "itemCategory3"),
        ("itemCategory4", "itemCategory4"),
        ("itemCategory5", "itemCategory5"),
        ("itemBrand", "itemBrand"),
        ("itemName", "itemName"),
    ]
    
    results_ga4 = {}
    
    for dim_name, dim_field in dimensions_to_test_ga4:
        print(f"Testing GA4 {dim_name}...")
        
        try:
            from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest
            
            request = RunReportRequest(
                property=f"properties/{ga4id}",
                dimensions=[Dimension(name=dim_field)],
                metrics=[
                    Metric(name="itemRevenue"),
                    Metric(name="itemsPurchased")
                ],
                date_ranges=[DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d")
                )],
                limit=10000
            )
            
            response = client.run_report(request)
            
            rows = []
            for row in response.rows:
                rows.append({
                    'dimension': row.dimension_values[0].value,
                    'revenue': float(row.metric_values[0].value),
                    'purchases': float(row.metric_values[1].value)
                })
            
            if len(rows) > 0:
                df = pd.DataFrame(rows)
                df = df[df['dimension'] != '(not set)']
                df = df[df['dimension'] != '']
                
                if len(df) > 0:
                    df = df.sort_values('revenue', ascending=False)
                    
                    print(f"  ✓ Found {len(df)} unique values")
                    print(f"  ✓ Total revenue: ${df['revenue'].sum():,.0f}")
                    top_5 = df.head(5)
                    print(f"  ✓ Top 5 {dim_name}:")
                    for _, row in top_5.iterrows():
                        pct = (row['revenue'] / df['revenue'].sum() * 100) if df['revenue'].sum() > 0 else 0
                        print(f"     {row['dimension'][:60]}: ${row['revenue']:,.0f} ({pct:.1f}%)")
                    
                    results_ga4[dim_name] = {
                        'available': True,
                        'count': len(df),
                        'revenue': df['revenue'].sum(),
                        'data': df.head(10)
                    }
                else:
                    print(f"  ⚠️  No valid values")
                    results_ga4[dim_name] = {'available': False, 'reason': 'No valid values'}
            else:
                print(f"  ❌ No data")
                results_ga4[dim_name] = {'available': False, 'reason': 'No data'}
                
        except Exception as e:
            print(f"  ❌ Error: {str(e)[:100]}")
            results_ga4[dim_name] = {'available': False, 'reason': str(e)[:100]}
        
        print()
        
except Exception as e:
    print(f"  ❌ GA4 authentication failed: {e}")
    results_ga4 = {}

##############################################################################
# SUMMARY AND RECOMMENDATIONS
##############################################################################

print("="*80)
print("SUMMARY AND RECOMMENDATIONS")
print("="*80)
print()

# Google Ads Summary
if results_googleads:
    print("GOOGLE ADS API DIMENSIONS:")
    available_gads = [name for name, info in results_googleads.items() if info.get('available', False)]
    for dim in available_gads:
        info = results_googleads[dim]
        print(f"  ✓ {dim}: {info['count']} unique values, ${info['revenue']:,.0f} revenue")
    if not available_gads:
        print("  ⚠️  No dimensions available")

print()

# GA4 Summary
if results_ga4:
    print("GA4 API DIMENSIONS:")
    available_ga4 = [name for name, info in results_ga4.items() if info.get('available', False)]
    for dim in available_ga4:
        info = results_ga4[dim]
        print(f"  ✓ {dim}: {info['count']} unique values, ${info['revenue']:,.0f} revenue")
    if not available_ga4:
        print("  ⚠️  No dimensions available")

print()

# Best dimension recommendation
all_available = {}
all_available.update(results_googleads)
all_available.update(results_ga4)

available_dims = [name for name, info in all_available.items() if info.get('available', False)]

if available_dims:
    # Score each dimension
    best_dim = None
    best_score = -1
    
    for dim in available_dims:
        info = all_available[dim]
        count = info['count']
        revenue = info['revenue']
        
        # Calculate balance (lower top % is better)
        if len(info['data']) > 0:
            top_revenue = info['data'].iloc[0]['revenue'] if isinstance(info['data'].iloc[0], pd.Series) else info['data']['revenue'].iloc[0]
        else:
            top_revenue = 0
            
        balance_pct = (top_revenue / revenue * 100) if revenue > 0 else 100
        score = count * (100 - balance_pct)
        
        if score > best_score:
            best_score = score
            best_dim = dim
    
    print("="*80)
    print("RECOMMENDATION")
    print("="*80)
    print(f"\n🎯 Best dimension for A/B splitting: {best_dim}")
    info = all_available[best_dim]
    print(f"   • {info['count']} unique values")
    print(f"   • ${info['revenue']:,.0f} total revenue")
    
    if len(info['data']) > 0:
        top_revenue = info['data'].iloc[0]['revenue'] if isinstance(info['data'].iloc[0], pd.Series) else info['data']['revenue'].iloc[0]
        top_pct = (top_revenue / info['revenue'] * 100) if info['revenue'] > 0 else 0
        print(f"   • Top value represents {top_pct:.1f}% of revenue")
        
        if top_pct < 80:
            print(f"   ✓ Balance: GOOD (top value < 80% of revenue)")
        else:
            print(f"   ⚠️  Balance: MAY NEED REBALANCING (top value ≥ 80% of revenue)")
    
    # Determine which API to use
    if best_dim in results_googleads:
        print(f"   • Data source: Google Ads API")
    else:
        print(f"   • Data source: GA4 API")
else:
    print("="*80)
    print("RECOMMENDATION")
    print("="*80)
    print("\n⚠️  NO SUITABLE DIMENSIONS FOUND")
    print("   RoyalSwimmingPools.com may need a custom split approach")

print("\n" + "="*80)
print("ANALYSIS COMPLETE")
print("="*80)


































