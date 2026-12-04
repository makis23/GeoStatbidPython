"""
GoalieMonkey - Fetch Data from All 3 Sources
=============================================
This script fetches data from GMC, Google Ads, and GA4 APIs for GoalieMonkey
and shows what data is available.
"""

import pandas as pd
from pathlib import Path
from datetime import date, datetime, timedelta
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('GoalieMonkey_FetchData.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent

# GoalieMonkey API IDs
CLIENT_NAME = "GoalieMonkey"
CLIENT_IDS = {
    "merchant_id": "6027366",
    "customer_id": "6278923025",
    "ga4_id": "314709220"
}

# Date range (try last 90 days for Google Ads, last 30 days for GA4)
end_date = date.today()
start_date_90d = end_date - timedelta(days=90)
start_date_30d = end_date - timedelta(days=30)

print("="*80)
print("GOALIEMONKEY - FETCH DATA FROM ALL 3 SOURCES")
print("="*80)
print(f"Client: {CLIENT_NAME}")
print(f"Merchant ID: {CLIENT_IDS['merchant_id']}")
print(f"Customer ID: {CLIENT_IDS['customer_id']}")
print(f"GA4 Property ID: {CLIENT_IDS['ga4_id']}")
print("="*80)

results = {}

# ============================================================================
# 1. FETCH GMC DATA
# ============================================================================
print("\n" + "="*80)
print("STEP 1: FETCHING GMC DATA")
print("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_gmc_products_standalone
    
    logger.info(f"  📡 Fetching GMC products (Merchant ID: {CLIENT_IDS['merchant_id']})...")
    gmc_data = fetch_gmc_products_standalone(
        merchant_id=CLIENT_IDS['merchant_id'],
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if gmc_data is not None and not gmc_data.empty:
        results['GMC'] = {
            'success': True,
            'data': gmc_data,
            'rows': len(gmc_data),
            'columns': list(gmc_data.columns)
        }
        
        print(f"  ✅ SUCCESS: {len(gmc_data):,} products retrieved")
        
        # Analyze data
        brand_cols = [col for col in gmc_data.columns if 'brand' in col.lower()]
        if brand_cols:
            unique_brands = gmc_data[brand_cols[0]].nunique()
            print(f"     Unique brands: {unique_brands}")
            print(f"     Top 10 brands:")
            for brand, count in gmc_data[brand_cols[0]].value_counts().head(10).items():
                print(f"       {brand}: {count:,} products")
        
        # Save sample
        sample_file = BASE_DIR / f"GoalieMonkey_GMC_Data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        gmc_data.head(100).to_csv(sample_file, index=False)
        print(f"  💾 Sample saved: {sample_file.name}")
    else:
        results['GMC'] = {'success': False, 'error': 'No data returned'}
        print(f"  ⚠️  No data returned")
        
except Exception as e:
    results['GMC'] = {'success': False, 'error': str(e)}
    print(f"  ❌ ERROR: {e}")

# ============================================================================
# 2. FETCH GOOGLE ADS DATA
# ============================================================================
print("\n" + "="*80)
print("STEP 2: FETCHING GOOGLE ADS DATA")
print("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        load_oauth_config,
        fetch_access_token,
        fetch_google_ads_shopping_performance_standalone
    )
    
    logger.info(f"  📡 Fetching Google Ads data (Customer ID: {CLIENT_IDS['customer_id']})...")
    logger.info(f"     Date range: {start_date_90d} to {end_date} (90 days)")
    
    oauth_config = load_oauth_config()
    access_token = fetch_access_token(oauth_config)
    
    if not access_token:
        raise Exception("Could not obtain access token")
    
    logger.info(f"  ✅ OAuth token obtained")
    
    # Try 90 days first
    googleads_data = fetch_google_ads_shopping_performance_standalone(
        customer_id=CLIENT_IDS['customer_id'],
        config=oauth_config,
        access_token=access_token,
        start_date=start_date_90d,
        end_date=end_date,
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if googleads_data is not None and not googleads_data.empty:
        results['Google Ads'] = {
            'success': True,
            'data': googleads_data,
            'rows': len(googleads_data),
            'columns': list(googleads_data.columns),
            'date_range': f"{start_date_90d} to {end_date}"
        }
        
        print(f"  ✅ SUCCESS: {len(googleads_data):,} rows retrieved")
        
        # Analyze data
        if 'Date' in googleads_data.columns:
            unique_dates = googleads_data['Date'].nunique()
            date_min = googleads_data['Date'].min()
            date_max = googleads_data['Date'].max()
            print(f"     Date range: {date_min} to {date_max} ({unique_dates} unique dates)")
        
        cost_cols = [col for col in googleads_data.columns if 'cost' in col.lower()]
        if cost_cols:
            total_cost = float(googleads_data[cost_cols[0]].sum())
            print(f"     Total cost: ${total_cost:,.2f}")
        
        revenue_cols = [col for col in googleads_data.columns if any(x in col.lower() for x in ['revenue', 'conversion value'])]
        if revenue_cols:
            total_revenue = float(googleads_data[revenue_cols[0]].sum())
            print(f"     Total revenue: ${total_revenue:,.2f}")
        
        product_cols = [col for col in googleads_data.columns if 'product' in col.lower()]
        if product_cols:
            unique_products = googleads_data[product_cols[0]].nunique()
            print(f"     Unique products: {unique_products}")
        
        # Save sample
        sample_file = BASE_DIR / f"GoalieMonkey_GoogleAds_Data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        googleads_data.head(100).to_csv(sample_file, index=False)
        print(f"  💾 Sample saved: {sample_file.name}")
    else:
        results['Google Ads'] = {'success': False, 'error': 'No data in date range'}
        print(f"  ⚠️  No data in date range ({start_date_90d} to {end_date})")
        print(f"     Possible reasons:")
        print(f"     - No campaigns running")
        print(f"     - No data in this date range")
        print(f"     - Customer ID might be incorrect")
        
except Exception as e:
    results['Google Ads'] = {'success': False, 'error': str(e)}
    error_str = str(e)
    if "403" in error_str or "Forbidden" in error_str:
        print(f"  ❌ ERROR: 403 Forbidden - OAuth token doesn't have access")
        print(f"     ACTION: Re-authorize OAuth (delete token.json and re-authenticate)")
    elif "400" in error_str:
        print(f"  ❌ ERROR: 400 Bad Request - Check customer ID format")
    else:
        print(f"  ❌ ERROR: {e}")

# ============================================================================
# 3. FETCH GA4 DATA
# ============================================================================
print("\n" + "="*80)
print("STEP 3: FETCHING GA4 DATA")
print("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        ga4_authenticate_standalone,
        fetch_ga4_product_data_standalone
    )
    
    logger.info(f"  📡 Fetching GA4 data (Property ID: {CLIENT_IDS['ga4_id']})...")
    logger.info(f"     Date range: {start_date_30d} to {end_date} (30 days)")
    
    ga4_client = ga4_authenticate_standalone()
    
    if not ga4_client:
        raise Exception("Could not authenticate GA4 client")
    
    logger.info(f"  ✅ GA4 client authenticated")
    
    ga4_data = fetch_ga4_product_data_standalone(
        ga4_id=CLIENT_IDS['ga4_id'],
        client=ga4_client,
        start_date=start_date_30d,
        end_date=end_date,
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if ga4_data is not None and not ga4_data.empty:
        results['GA4'] = {
            'success': True,
            'data': ga4_data,
            'rows': len(ga4_data),
            'columns': list(ga4_data.columns),
            'date_range': f"{start_date_30d} to {end_date}"
        }
        
        print(f"  ✅ SUCCESS: {len(ga4_data):,} rows retrieved")
        
        # Analyze data
        if 'Date' in ga4_data.columns:
            unique_dates = ga4_data['Date'].nunique()
            date_min = ga4_data['Date'].min()
            date_max = ga4_data['Date'].max()
            print(f"     Date range: {date_min} to {date_max} ({unique_dates} unique dates)")
        
        revenue_cols = [col for col in ga4_data.columns if 'revenue' in col.lower()]
        if revenue_cols:
            total_revenue = float(ga4_data[revenue_cols[0]].sum())
            print(f"     Total revenue: ${total_revenue:,.2f}")
        
        purchase_cols = [col for col in ga4_data.columns if 'purchase' in col.lower()]
        if purchase_cols:
            total_purchases = int(ga4_data[purchase_cols[0]].sum())
            print(f"     Total purchases: {total_purchases:,}")
        
        product_cols = [col for col in ga4_data.columns if 'product' in col.lower()]
        if product_cols:
            unique_products = ga4_data[product_cols[0]].nunique()
            print(f"     Unique products: {unique_products}")
            if unique_products == 0:
                print(f"     ⚠️  WARNING: No product-level data (date-only query)")
                print(f"        Ecommerce tracking may not be fully enabled")
        else:
            print(f"     ⚠️  WARNING: No product-level data (date-only query)")
            print(f"        Ecommerce tracking may not be fully enabled")
        
        # Save sample
        sample_file = BASE_DIR / f"GoalieMonkey_GA4_Data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        ga4_data.head(100).to_csv(sample_file, index=False)
        print(f"  💾 Sample saved: {sample_file.name}")
    else:
        results['GA4'] = {'success': False, 'error': 'No data returned'}
        print(f"  ⚠️  No data returned")
        
except Exception as e:
    results['GA4'] = {'success': False, 'error': str(e)}
    error_str = str(e)
    if "400" in error_str and "incompatible" in error_str.lower():
        print(f"  ❌ ERROR: 400 Incompatible Dimensions - Ecommerce tracking not configured")
        print(f"     ACTION: Enable ecommerce tracking in GA4 Admin")
    elif "400" in error_str and "Invalid property ID" in error_str:
        print(f"  ❌ ERROR: 400 Invalid Property ID - Check GA4 Property ID")
    else:
        print(f"  ❌ ERROR: {e}")

# ============================================================================
# 4. SUMMARY
# ============================================================================
print("\n" + "="*80)
print("SUMMARY")
print("="*80)

summary_table = []
for source, result in results.items():
    if result.get('success'):
        rows = result.get('rows', 0)
        status = f"✅ SUCCESS ({rows:,} rows)"
    else:
        error = result.get('error', 'Unknown error')
        status = f"❌ FAILED: {error[:50]}"
    summary_table.append(f"  {source:15} | {status}")

print("\n".join(summary_table))

print("\n" + "-"*80)
print("DETAILED RESULTS:")
print("-"*80)

for source, result in results.items():
    print(f"\n{source}:")
    if result.get('success'):
        print(f"  ✅ Data available: {result.get('rows', 0):,} rows")
        print(f"  📊 Columns: {len(result.get('columns', []))}")
        if 'date_range' in result:
            print(f"  📅 Date range: {result['date_range']}")
        
        # Show sample data structure
        if 'data' in result:
            data = result['data']
            print(f"  📋 Sample columns (first 10): {list(data.columns[:10])}")
            print(f"  📋 Sample row:")
            print(f"     {data.iloc[0].to_dict()}")
    else:
        print(f"  ❌ Error: {result.get('error', 'Unknown error')}")

print("\n" + "="*80)
print("FETCH COMPLETE")
print("="*80)
print(f"\nCheck the log file and sample CSV files for detailed information.")
print("="*80)
