"""
MyBinding Data Diagnostic Script

This script tests each data source (GMC, Google Ads, GA4) to see:
- If we can access the APIs
- What data is available
- Date ranges
- Row counts
- Sample data

Run this before the full analysis to diagnose any access issues.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime, date, timedelta
import sys
import json
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('mybinding_diagnostic.log')
    ]
)
logger = logging.getLogger(__name__)

# MyBinding Configuration
MYBINDING_CONFIG = {
    "merchant_id": "386771",
    "customer_id": "215382554",
    "ga4_id": "320154992"
}

# Date range for testing (3 years back or GA4 minimum, whichever is later)
GA4_MIN_DATE = date(2015, 8, 14)
THREE_YEARS_AGO = date.today() - timedelta(days=1095)
TEST_START_DATE = max(GA4_MIN_DATE, THREE_YEARS_AGO)
TEST_END_DATE = date.today()

print("="*80)
print("MYBINDING DATA DIAGNOSTIC")
print("="*80)
print(f"\nTesting date range: {TEST_START_DATE} to {TEST_END_DATE}")
print(f"Merchant ID: {MYBINDING_CONFIG['merchant_id']}")
print(f"Customer ID: {MYBINDING_CONFIG['customer_id']}")
print(f"GA4 ID: {MYBINDING_CONFIG['ga4_id']}")
print("\n" + "="*80)

# Import API functions from main script
try:
    sys.path.insert(0, str(Path(__file__).parent))
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        fetch_gmc_products_standalone,
        fetch_google_ads_shopping_performance_standalone,
        fetch_ga4_product_data_standalone,
        ga4_authenticate_standalone,
        load_oauth_config,
        fetch_access_token,
        GMC_AVAILABLE,
        GA4_AVAILABLE
    )
    logger.info("✅ Successfully imported API functions from main script")
except Exception as e:
    logger.error(f"❌ Failed to import API functions: {e}")
    print(f"\n❌ ERROR: Could not import API functions: {e}")
    print("Make sure COS_OVERSEND_UNDERSPEND_ANALYZER.py is in the same directory")
    sys.exit(1)

# ============================================================================
# TEST 1: Google Merchant Center (GMC)
# ============================================================================
print("\n" + "="*80)
print("TEST 1: GOOGLE MERCHANT CENTER (GMC)")
print("="*80)

if not GMC_AVAILABLE:
    print("❌ GMC library not available (googleapiclient not installed)")
    gmc_data = None
    gmc_error = "Library not available"
else:
    try:
        print(f"  Attempting to connect to GMC (Merchant ID: {MYBINDING_CONFIG['merchant_id']})...")
        print(f"  Fetching products from GMC...")
        gmc_data = fetch_gmc_products_standalone(
            merchant_id=MYBINDING_CONFIG['merchant_id'],
            use_cache=False,  # Don't use cache for diagnostic
            client_label="MyBinding_Diagnostic"
        )
        
        if gmc_data is not None and not gmc_data.empty:
            print(f"  ✅ SUCCESS: Retrieved {len(gmc_data)} products from GMC")
            print(f"  Columns: {list(gmc_data.columns)[:10]}...")
            if 'price.value' in gmc_data.columns:
                print(f"  Price range: ${gmc_data['price.value'].min():.2f} - ${gmc_data['price.value'].max():.2f}")
            if 'googleProductCategory' in gmc_data.columns:
                categories = gmc_data['googleProductCategory'].nunique()
                print(f"  Unique categories: {categories}")
            print(f"\n  Sample products (first 5):")
            if 'title' in gmc_data.columns:
                for idx, row in gmc_data.head(5).iterrows():
                    title = str(row.get('title', 'N/A'))[:60]
                    print(f"    - {title}")
            gmc_error = None
        else:
            print(f"  ⚠️  WARNING: GMC returned empty data")
            gmc_data = None
            gmc_error = "Empty response"
    except Exception as e:
        print(f"  ❌ ERROR: {str(e)}")
        logger.exception("GMC error")
        gmc_data = None
        gmc_error = str(e)

# ============================================================================
# TEST 2: Google Ads
# ============================================================================
print("\n" + "="*80)
print("TEST 2: GOOGLE ADS")
print("="*80)

try:
    print(f"  Attempting to connect to Google Ads (Customer ID: {MYBINDING_CONFIG['customer_id']})...")
    print(f"  Loading OAuth configuration...")
    ads_config = load_oauth_config()
    print("  ✅ Google Ads config loaded successfully")
    print(f"  Fetching access token...")
    ads_token = fetch_access_token(ads_config)
    print("  ✅ Access token obtained")
    print(f"  Fetching shopping performance data ({TEST_START_DATE} to {TEST_END_DATE})...")
    
    ads_data = fetch_google_ads_shopping_performance_standalone(
        customer_id=MYBINDING_CONFIG['customer_id'],
        config=ads_config,
        access_token=ads_token,
        start_date=TEST_START_DATE,
        end_date=TEST_END_DATE,
        use_cache=False,  # Don't use cache for diagnostic
        client_label="MyBinding_Diagnostic"
    )
    
    if ads_data is not None and not ads_data.empty:
        print(f"  ✅ SUCCESS: Retrieved {len(ads_data)} rows from Google Ads")
        print(f"  Columns: {list(ads_data.columns)[:10]}...")
        
        if 'segments.date' in ads_data.columns or 'Date' in ads_data.columns:
            date_col = 'segments.date' if 'segments.date' in ads_data.columns else 'Date'
            ads_data[date_col] = pd.to_datetime(ads_data[date_col], errors='coerce')
            date_range = ads_data[date_col].dropna()
            if not date_range.empty:
                print(f"  Date range: {date_range.min().date()} to {date_range.max().date()}")
                print(f"  Unique dates: {date_range.nunique()}")
        
        if 'metrics.cost_micros' in ads_data.columns:
            total_cost = ads_data['metrics.cost_micros'].sum() / 1_000_000
            print(f"  Total cost: ${total_cost:,.2f}")
        
        if 'metrics.conversions_value' in ads_data.columns:
            total_revenue = ads_data['metrics.conversions_value'].sum()
            print(f"  Total revenue: ${total_revenue:,.2f}")
        
        if 'segments.product_title' in ads_data.columns:
            unique_products = ads_data['segments.product_title'].nunique()
            print(f"  Unique products: {unique_products}")
        
        print(f"\n  Sample data (first 3 rows):")
        for idx, row in ads_data.head(3).iterrows():
            product = str(row.get('segments.product_title', 'N/A'))[:50]
            cost = row.get('metrics.cost_micros', 0) / 1_000_000 if 'metrics.cost_micros' in ads_data.columns else 0
            print(f"    - {product}: ${cost:.2f}")
        
        ads_error = None
    else:
        print(f"  ⚠️  WARNING: Google Ads returned empty data")
        ads_data = None
        ads_error = "Empty response"
except Exception as e:
    print(f"  ❌ ERROR: {str(e)}")
    logger.exception("Google Ads error")
    ads_data = None
    ads_error = str(e)

# ============================================================================
# TEST 3: GA4
# ============================================================================
print("\n" + "="*80)
print("TEST 3: GOOGLE ANALYTICS 4 (GA4)")
print("="*80)

if not GA4_AVAILABLE:
    print("❌ GA4 library not available (google-analytics-data not installed)")
    ga4_data = None
    ga4_error = "Library not available"
else:
    try:
        print(f"  Attempting to connect to GA4 (Property ID: {MYBINDING_CONFIG['ga4_id']})...")
        ga4_client = ga4_authenticate_standalone()
        
        if ga4_client:
            print("  ✅ GA4 client created successfully")
            print(f"  Fetching product data ({TEST_START_DATE} to {TEST_END_DATE})...")
            
            ga4_data = fetch_ga4_product_data_standalone(
                ga4_id=MYBINDING_CONFIG['ga4_id'],
                client=ga4_client,
                start_date=TEST_START_DATE,
                end_date=TEST_END_DATE,
                use_cache=False,  # Don't use cache for diagnostic
                client_label="MyBinding_Diagnostic"
            )
            
            if ga4_data is not None and not ga4_data.empty:
                print(f"  ✅ SUCCESS: Retrieved {len(ga4_data)} rows from GA4")
                print(f"  Columns: {list(ga4_data.columns)}")
                
                if 'Date' in ga4_data.columns:
                    ga4_data['Date'] = pd.to_datetime(ga4_data['Date'], errors='coerce')
                    date_range = ga4_data['Date'].dropna()
                    if not date_range.empty:
                        print(f"  Date range: {date_range.min().date()} to {date_range.max().date()}")
                        print(f"  Unique dates: {date_range.nunique()}")
                
                if 'GA4 Revenue' in ga4_data.columns:
                    total_revenue = ga4_data['GA4 Revenue'].sum()
                    print(f"  Total revenue: ${total_revenue:,.2f}")
                
                if 'GA4 Purchases' in ga4_data.columns:
                    total_purchases = ga4_data['GA4 Purchases'].sum()
                    print(f"  Total purchases: {total_purchases:,.0f}")
                
                if 'Product Name' in ga4_data.columns:
                    unique_products = ga4_data['Product Name'].nunique()
                    print(f"  Unique products: {unique_products}")
                
                print(f"\n  Sample data (first 3 rows):")
                for idx, row in ga4_data.head(3).iterrows():
                    product = str(row.get('Product Name', 'N/A'))[:50]
                    revenue = row.get('GA4 Revenue', 0)
                    print(f"    - {product}: ${revenue:.2f}")
                
                ga4_error = None
            else:
                print(f"  ⚠️  WARNING: GA4 returned empty data")
                ga4_data = None
                ga4_error = "Empty response"
        else:
            print("  ❌ Failed to create GA4 client")
            ga4_data = None
            ga4_error = "Client creation failed"
    except Exception as e:
        print(f"  ❌ ERROR: {str(e)}")
        logger.exception("GA4 error")
        ga4_data = None
        ga4_error = str(e)

# ============================================================================
# SUMMARY
# ============================================================================
print("\n" + "="*80)
print("DIAGNOSTIC SUMMARY")
print("="*80)

results = {
    "GMC": {
        "status": "✅ SUCCESS" if gmc_data is not None and not gmc_data.empty else "❌ FAILED",
        "rows": len(gmc_data) if gmc_data is not None and not gmc_data.empty else 0,
        "error": gmc_error
    },
    "Google Ads": {
        "status": "✅ SUCCESS" if ads_data is not None and not ads_data.empty else "❌ FAILED",
        "rows": len(ads_data) if ads_data is not None and not ads_data.empty else 0,
        "error": ads_error
    },
    "GA4": {
        "status": "✅ SUCCESS" if ga4_data is not None and not ga4_data.empty else "❌ FAILED",
        "rows": len(ga4_data) if ga4_data is not None and not ga4_data.empty else 0,
        "error": ga4_error
    }
}

print("\nData Source Status:")
for source, info in results.items():
    print(f"  {source:15} {info['status']:15} Rows: {info['rows']:>8,}")
    if info['error']:
        print(f"    Error: {info['error'][:100]}")

print("\n" + "="*80)
print("RECOMMENDATIONS")
print("="*80)

if results["GMC"]["rows"] == 0:
    print("  ⚠️  GMC: No product data available - check Merchant Center access permissions")
if results["Google Ads"]["rows"] == 0:
    print("  ⚠️  Google Ads: No performance data - check Customer ID and date range")
if results["GA4"]["rows"] == 0:
    print("  ⚠️  GA4: No revenue data - check Property ID and date range")

if results["Google Ads"]["rows"] > 0 and results["GA4"]["rows"] > 0:
    print("  ✅ Both Google Ads and GA4 have data - full analysis should work")
elif results["Google Ads"]["rows"] > 0:
    print("  ⚠️  Only Google Ads has data - analysis will use Google Ads revenue only")
elif results["GA4"]["rows"] > 0:
    print("  ⚠️  Only GA4 has data - analysis will use GA4 revenue only")
else:
    print("  ❌ No data available from any source - cannot run full analysis")

print("\n" + "="*80)
print("Diagnostic complete. Check 'mybinding_diagnostic.log' for detailed logs.")
print("="*80)
