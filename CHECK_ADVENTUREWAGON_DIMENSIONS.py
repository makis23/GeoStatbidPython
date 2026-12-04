##############################################################################
# CHECK ADVENTURE WAGON DIMENSIONS (GA4 ONLY)
# Tests itemCategory, itemBrand, itemName
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import os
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

client_name = "Adventure Wagon"
ga4id = "336199735"

print("\n" + "="*80)
print("CHECKING AVAILABLE DIMENSIONS - ADVENTURE WAGON (GA4)")
print("="*80)
print(f"Client: {client_name}")
print(f"GA4 Property ID: {ga4id}")
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# AUTHENTICATE WITH GA4
##############################################################################

print("STEP 1: Authenticating with GA4...\n")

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

try:
    client = ga4_authenticate()
    print("  ✓ GA4 authentication complete\n")
except Exception as e:
    print(f"  ❌ Authentication failed: {e}\n")
    exit(1)

##############################################################################
# TEST DIMENSIONS
##############################################################################

# Get 6 months of data
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"STEP 2: Testing dimensions...")
print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

results = {}

# Test all dimensions
dimensions_to_test = [
    "itemCategory",
    "itemCategory2", 
    "itemCategory3",
    "itemCategory4",
    "itemCategory5",
    "itemBrand",
    "itemName"
]

for dim_name in dimensions_to_test:
    print(f"Testing {dim_name}...")
    
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name=dim_name)],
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
            df = df[df['revenue'] > 0]
            
            if len(df) > 0:
                unique_vals = df['dimension'].nunique()
                total_revenue = df['revenue'].sum()
                total_purchases = df['purchases'].sum()
                
                # Get top values
                top_values = df.groupby('dimension').agg({
                    'revenue': 'sum',
                    'purchases': 'sum'
                }).reset_index().sort_values('revenue', ascending=False).head(5)
                
                print(f"  ✓ Found {unique_vals} unique values")
                print(f"  ✓ Total revenue: ${total_revenue:,.0f}")
                print(f"  ✓ Total purchases: {total_purchases:,.0f}")
                print(f"  ✓ Top 5 values:")
                for _, row in top_values.iterrows():
                    pct = (row['revenue'] / total_revenue * 100) if total_revenue > 0 else 0
                    print(f"     {row['dimension'][:60]}: ${row['revenue']:,.0f} ({pct:.1f}%)")
                
                results[dim_name] = {
                    'available': True,
                    'count': unique_vals,
                    'revenue': total_revenue,
                    'data': top_values
                }
            else:
                print(f"  ⚠️  No valid data")
                results[dim_name] = {'available': False}
        else:
            print(f"  ❌ No data")
            results[dim_name] = {'available': False}
            
    except Exception as e:
        print(f"  ❌ Error: {str(e)[:100]}")
        results[dim_name] = {'available': False}
    
    print()

##############################################################################
# SUMMARY
##############################################################################

print("="*80)
print("SUMMARY")
print("="*80)
print()

available_dims = [name for name, info in results.items() if info.get('available', False)]

if available_dims:
    print("AVAILABLE DIMENSIONS:")
    for dim in available_dims:
        info = results[dim]
        print(f"  ✓ {dim}: {info['count']} unique values, ${info['revenue']:,.0f} revenue")
    
    # Find best dimension for splitting
    best_dim = None
    best_score = -1
    
    for dim in available_dims:
        info = results[dim]
        count = info['count']
        revenue = info['revenue']
        
        # Calculate top value percentage
        top_revenue = info['data']['revenue'].iloc[0] if len(info['data']) > 0 else 0
        top_pct = (top_revenue / revenue * 100) if revenue > 0 else 100
        
        # Score: more values + better balance (lower top %)
        score = count * (100 - top_pct)
        
        if score > best_score:
            best_score = score
            best_dim = dim
    
    print()
    print("="*80)
    print("RECOMMENDATION")
    print("="*80)
    print(f"\n🎯 Best dimension for splitting: {best_dim}")
    info = results[best_dim]
    print(f"   • {info['count']} unique values")
    print(f"   • ${info['revenue']:,.0f} total revenue")
    
    top_pct = (info['data']['revenue'].iloc[0] / info['revenue'] * 100) if info['revenue'] > 0 else 0
    print(f"   • Top value represents {top_pct:.1f}% of revenue")
    
    if top_pct < 80:
        print(f"   ✓ Balance: GOOD (top value < 80% of revenue)")
    else:
        print(f"   ⚠️  Balance: MAY NEED REBALANCING (top value ≥ 80% of revenue)")
else:
    print("❌ NO AVAILABLE DIMENSIONS FOUND")
    print("   Adventure Wagon may need a custom split approach")

print("\n" + "="*80)
print("ANALYSIS COMPLETE")
print("="*80)

































