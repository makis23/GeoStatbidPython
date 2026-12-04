##############################################################################
# CHECK CHANTELLE ITEMCATEGORY DIMENSIONS (GA4)
# Tests all itemCategory levels and shows what's available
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

client_name = "Chantelle"
ga4id = "330975747"

print("\n" + "="*80)
print("CHECKING CHANTELLE ITEMCATEGORY DIMENSIONS (GA4)")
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
# TEST ALL ITEMCATEGORY LEVELS
##############################################################################

# Get 6 months of data
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

print(f"STEP 2: Testing itemCategory dimensions...")
print(f"  Testing: itemCategory, itemCategory2, itemCategory3, itemCategory4, itemCategory5")
print(f"  Data period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')}\n")

results = {}

# Test category dimensions
# GA4 uses: itemCategory (single level), itemCategory2, itemCategory3, itemCategory4, itemCategory5
category_names = ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]

for cat_name in category_names:
    print(f"Testing {cat_name}...")
    
    try:
        # Build request
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name=cat_name)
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
        
        # Fetch data
        response = client.run_report(request)
        
        # Parse data
        data_rows = []
        for row in response.rows:
            data_rows.append({
                'date': row.dimension_values[0].value,
                'category': row.dimension_values[1].value,
                'revenue': float(row.metric_values[0].value),
                'purchases': float(row.metric_values[1].value)
            })
        
        df = pd.DataFrame(data_rows)
        
        if len(df) > 0:
            # Clean categories
            df['category'] = df['category'].replace(['(not set)', '', None], 'Uncategorized')
            df['category'] = df['category'].fillna('Uncategorized')
            
            # Aggregate by category
            categories = df.groupby('category').agg({
                'revenue': 'sum',
                'purchases': 'sum'
            }).reset_index()
            
            categories = categories[categories['category'] != 'Uncategorized']
            categories = categories.sort_values('revenue', ascending=False).reset_index(drop=True)
            
            unique_cats = len(categories)
            total_revenue = categories['revenue'].sum()
            total_purchases = categories['purchases'].sum()
            
            if unique_cats > 0:
                top_revenue = categories['revenue'].iloc[0]
                top_pct = (top_revenue / total_revenue * 100) if total_revenue > 0 else 0
                
                print(f"  ✓ Data found: {len(df):,} rows")
                print(f"  ✓ Unique categories: {unique_cats}")
                print(f"  ✓ Total Revenue: ${total_revenue:,.0f}")
                print(f"  ✓ Total Purchases: {total_purchases:,.0f}")
                print(f"  ✓ Top category: {categories['category'].iloc[0]} (${top_revenue:,.0f}, {top_pct:.1f}% of total)")
                
                # Check balance
                if top_pct < 80 and unique_cats >= 3:
                    print(f"  ✅ SUITABLE FOR SPLITTING!")
                    suitable = True
                else:
                    print(f"  ⚠️  Imbalanced (top = {top_pct:.1f}%) or too few categories")
                    suitable = False
                
                # Show top 10 categories
                print(f"  ✓ Top 10 categories:")
                for i in range(min(10, len(categories))):
                    pct = (categories['revenue'].iloc[i] / total_revenue * 100) if total_revenue > 0 else 0
                    print(f"     {i+1:2d}. {categories['category'].iloc[i][:50]:50s} "
                          f"${categories['revenue'].iloc[i]:>12,.0f} ({pct:>5.1f}%) "
                          f"| {categories['purchases'].iloc[i]:>6,.0f} purchases")
                
                results[cat_name] = {
                    'success': True,
                    'categories': unique_cats,
                    'total_revenue': total_revenue,
                    'total_purchases': total_purchases,
                    'top_pct': top_pct,
                    'suitable': suitable,
                    'data': categories
                }
            else:
                print(f"  ⚠️  No valid categories found")
                results[cat_name] = {
                    'success': False,
                    'error': 'No valid categories'
                }
        else:
            print(f"  ❌ No data returned")
            results[cat_name] = {
                'success': False,
                'error': 'No data'
            }
            
    except Exception as e:
        print(f"  ❌ Error: {str(e)[:100]}")
        results[cat_name] = {
            'success': False,
            'error': str(e)[:200]
        }
    
    print()

##############################################################################
# SUMMARY AND RECOMMENDATIONS
##############################################################################

print("="*80)
print("SUMMARY AND RECOMMENDATIONS FOR CHANTELLE")
print("="*80)
print()

suitable_categories = [name for name, result in results.items() if result.get('success') and result.get('suitable')]

if suitable_categories:
    print("✅ SUITABLE ITEMCATEGORY DIMENSIONS FOUND:\n")
    for cat_name in suitable_categories:
        result = results[cat_name]
        print(f"  {cat_name}:")
        print(f"    - Categories: {result['categories']}")
        print(f"    - Total Revenue: ${result['total_revenue']:,.0f}")
        print(f"    - Top category: {result['top_pct']:.1f}% of revenue")
        print(f"    - Balance: GOOD")
        print(f"    - Suitable for A/B testing: YES\n")
    
    # Find best category (most categories with good balance)
    best_category = suitable_categories[0]
    if len(suitable_categories) > 1:
        best_idx = max(range(len(suitable_categories)), 
                      key=lambda i: results[suitable_categories[i]]['categories'])
        best_category = suitable_categories[best_idx]
    
    print(f"🎯 RECOMMENDED CATEGORY: {best_category}")
    print(f"   - Use this in split generation scripts")
    print(f"   - GA4 dimension name: '{best_category}'\n")
    
else:
    print("⚠️  NO IDEAL ITEMCATEGORY DIMENSIONS FOUND")
    print("   Checking all results...\n")
    
    for cat_name in ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]:
        if cat_name in results and results[cat_name].get('success'):
            result = results[cat_name]
            print(f"  {cat_name}:")
            print(f"    - Categories: {result['categories']}")
            if result['categories'] > 0:
                print(f"    - Total Revenue: ${result['total_revenue']:,.0f}")
                print(f"    - Top category: {result['top_pct']:.1f}% of revenue")
                if result['top_pct'] < 95:
                    print(f"    - Status: POTENTIALLY USABLE (with some rebalancing)")
                else:
                    print(f"    - Status: TOO IMBALANCED")
            print()

print("="*80)
print("ANALYSIS COMPLETE")
print("="*80)
print()







































