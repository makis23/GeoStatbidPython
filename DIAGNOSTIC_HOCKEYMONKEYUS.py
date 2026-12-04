"""
HockeyMonkey (US) Connection & Data Diagnostic Script
=====================================================
This script tests API connections and checks what data is available.

Purpose:
1. Test connection to all 3 APIs (GMC, Google Ads, GA4)
2. If connection works, check what data can be gathered
3. Report connection status and data availability
"""

import pandas as pd
import json
from pathlib import Path
from datetime import date, datetime, timedelta
import logging
import sys

# Setup logging
log_file = Path(__file__).parent / "HockeyMonkeyUS_Diagnostic.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Client IDs for HockeyMonkey (US)
CLIENT_NAME = "HockeyMonkey"
CLIENT_IDS = {
    "merchant_id": "5630726",
    "customer_id": "8349021709",
    "ga4_id": "338496321"
}

BASE_DIR = Path(__file__).parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GMC_CREDENTIALS_PATH = BASE_DIR / "gmc_credentials.json"

# Date range for testing (last 30 days)
end_date = date.today()
start_date = end_date - timedelta(days=30)

logger.info("="*80)
logger.info(f"HOCKEYMONKEY (US) CONNECTION & DATA DIAGNOSTIC")
logger.info("="*80)
logger.info(f"Client: {CLIENT_NAME}")
logger.info(f"Merchant ID: {CLIENT_IDS['merchant_id']}")
logger.info(f"Customer ID: {CLIENT_IDS['customer_id']}")
logger.info(f"GA4 Property ID: {CLIENT_IDS['ga4_id']}")
logger.info(f"Date Range: {start_date} to {end_date}")
logger.info("="*80)

# Results storage
results = {
    "GMC": {"connected": False, "data_available": False, "data_summary": {}, "error": None},
    "Google Ads": {"connected": False, "data_available": False, "data_summary": {}, "error": None},
    "GA4": {"connected": False, "data_available": False, "data_summary": {}, "error": None}
}

# ============================================================================
# 1. CHECK CREDENTIALS FILES
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 1: CHECKING CREDENTIALS FILES")
logger.info("="*80)

credentials_status = {
    "credentials.json": CREDENTIALS_PATH.exists(),
    "google-ads.yaml": CONFIG_PATH.exists(),
    "gmc_credentials.json": GMC_CREDENTIALS_PATH.exists()
}

for cred_file, exists in credentials_status.items():
    status = "✅ EXISTS" if exists else "❌ MISSING"
    logger.info(f"  {status}: {cred_file}")
    if exists:
        file_path = BASE_DIR / cred_file
        if file_path.exists():
            file_size = file_path.stat().st_size
            logger.info(f"    Size: {file_size} bytes")

if not all(credentials_status.values()):
    logger.warning("\n  ⚠️  WARNING: Some credential files are missing!")
    logger.warning("     This will prevent API connections from working.")

# ============================================================================
# 2. TEST GMC API CONNECTION & DATA
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 2: TESTING GMC API CONNECTION")
logger.info("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_gmc_products_standalone
    
    logger.info(f"  📡 Attempting connection to GMC (Merchant ID: {CLIENT_IDS['merchant_id']})...")
    gmc_data = fetch_gmc_products_standalone(
        merchant_id=CLIENT_IDS['merchant_id'],
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if gmc_data is not None and not gmc_data.empty:
        results["GMC"]["connected"] = True
        results["GMC"]["data_available"] = True
        
        # Data summary
        results["GMC"]["data_summary"] = {
            "total_products": len(gmc_data),
            "has_brand": "brand" in gmc_data.columns or "Brand" in gmc_data.columns,
            "unique_brands": 0,
            "has_price": False,
            "has_product_id": "id" in gmc_data.columns or "offerId" in gmc_data.columns
        }
        
        # Check for brand column
        brand_col = None
        if "brand" in gmc_data.columns:
            brand_col = "brand"
        elif "Brand" in gmc_data.columns:
            brand_col = "Brand"
        
        if brand_col:
            results["GMC"]["data_summary"]["unique_brands"] = gmc_data[brand_col].nunique()
        
        # Check for price
        price_cols = [col for col in gmc_data.columns if "price" in col.lower()]
        results["GMC"]["data_summary"]["has_price"] = len(price_cols) > 0
        
        logger.info(f"  ✅ CONNECTION SUCCESSFUL")
        logger.info(f"  ✅ DATA AVAILABLE: {results['GMC']['data_summary']['total_products']} products retrieved")
        logger.info(f"     ✅ Brand data: {results['GMC']['data_summary']['unique_brands']} unique brands")
        logger.info(f"     ✅ Price data available: {results['GMC']['data_summary']['has_price']}")
        logger.info(f"     ✅ Product ID available: {results['GMC']['data_summary']['has_product_id']}")
        
        # Save sample
        sample_file = BASE_DIR / f"HockeyMonkeyUS_GMC_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        gmc_data.head(100).to_csv(sample_file, index=False)
        logger.info(f"  💾 Sample saved: {sample_file.name}")
        
    else:
        results["GMC"]["connected"] = True
        results["GMC"]["data_available"] = False
        logger.warning(f"  ✅ CONNECTION SUCCESSFUL but NO DATA")
        logger.warning(f"     Possible reasons:")
        logger.warning(f"     - No products in GMC feed")
        logger.warning(f"     - Merchant ID is incorrect")
        
except Exception as e:
    results["GMC"]["connected"] = False
    results["GMC"]["error"] = str(e)
    logger.error(f"  ❌ CONNECTION FAILED: {e}")
    import traceback
    logger.error(traceback.format_exc())

# ============================================================================
# 3. TEST GOOGLE ADS API CONNECTION & DATA
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 3: TESTING GOOGLE ADS API CONNECTION")
logger.info("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_google_ads_data_standalone
    
    logger.info(f"  📡 Attempting connection to Google Ads (Customer ID: {CLIENT_IDS['customer_id']})...")
    googleads_data = fetch_google_ads_data_standalone(
        customer_id=CLIENT_IDS['customer_id'],
        start_date=start_date,
        end_date=end_date,
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if googleads_data is not None and not googleads_data.empty:
        results["Google Ads"]["connected"] = True
        results["Google Ads"]["data_available"] = True
        
        # Check for 403 Forbidden in logs
        log_content = ""
        if log_file.exists():
            with open(log_file, 'r', encoding='utf-8') as f:
                log_content = f.read()
        
        if "403" in log_content or "Forbidden" in log_content:
            results["Google Ads"]["connected"] = False
            results["Google Ads"]["data_available"] = False
            results["Google Ads"]["error"] = "403 Forbidden - Permission denied"
            logger.error(f"  ❌ CONNECTION FAILED: 403 Forbidden")
            logger.error(f"     This indicates a permission issue:")
            logger.error(f"     - OAuth token may not have access to this customer ID")
            logger.error(f"     - Customer ID may be incorrect")
            logger.error(f"     - API permissions may be insufficient")
        else:
            # Data summary
            results["Google Ads"]["data_summary"] = {
                "total_rows": len(googleads_data),
                "has_date": "Date" in googleads_data.columns,
                "unique_dates": googleads_data["Date"].nunique() if "Date" in googleads_data.columns else 0,
                "has_spend": "Cost (USD)" in googleads_data.columns or "Cost" in googleads_data.columns,
                "has_revenue": "Conversion Value (USD)" in googleads_data.columns,
                "has_product": "Product Name" in googleads_data.columns or "Product Title" in googleads_data.columns,
                "unique_products": 0
            }
            
            # Count unique products
            product_col = None
            if "Product Name" in googleads_data.columns:
                product_col = "Product Name"
            elif "Product Title" in googleads_data.columns:
                product_col = "Product Title"
            
            if product_col:
                results["Google Ads"]["data_summary"]["unique_products"] = googleads_data[product_col].nunique()
            
            logger.info(f"  ✅ CONNECTION SUCCESSFUL")
            logger.info(f"  ✅ DATA AVAILABLE: {results['Google Ads']['data_summary']['total_rows']} rows retrieved")
            logger.info(f"     ✅ Date column: {results['Google Ads']['data_summary']['has_date']}")
            logger.info(f"     ✅ Unique dates: {results['Google Ads']['data_summary']['unique_dates']}")
            logger.info(f"     ✅ Spend data: {results['Google Ads']['data_summary']['has_spend']}")
            logger.info(f"     ✅ Revenue data: {results['Google Ads']['data_summary']['has_revenue']}")
            logger.info(f"     ✅ Product data: {results['Google Ads']['data_summary']['has_product']}")
            logger.info(f"     ✅ Unique products: {results['Google Ads']['data_summary']['unique_products']}")
            
            # Save sample
            sample_file = BASE_DIR / f"HockeyMonkeyUS_GoogleAds_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            googleads_data.head(100).to_csv(sample_file, index=False)
            logger.info(f"  💾 Sample saved: {sample_file.name}")
    else:
        results["Google Ads"]["connected"] = True
        results["Google Ads"]["data_available"] = False
        logger.warning(f"  ✅ CONNECTION SUCCESSFUL but NO DATA")
        logger.warning(f"     Possible reasons:")
        logger.warning(f"     - No campaigns running for this customer ID")
        logger.warning(f"     - No data in the specified date range")
        logger.warning(f"     - Customer ID is incorrect")
        
except Exception as e:
    error_msg = str(e)
    results["Google Ads"]["error"] = error_msg
    
    # Check if it's a 403 error
    if "403" in error_msg or "Forbidden" in error_msg:
        results["Google Ads"]["connected"] = False
        logger.error(f"  ❌ CONNECTION FAILED: 403 Forbidden")
        logger.error(f"     This indicates a permission issue:")
        logger.error(f"     - OAuth token may not have access to this customer ID")
        logger.error(f"     - Customer ID may be incorrect")
        logger.error(f"     - API permissions may be insufficient")
    else:
        results["Google Ads"]["connected"] = True
        logger.error(f"  ❌ ERROR: {error_msg}")
    
    import traceback
    logger.error(traceback.format_exc())

# ============================================================================
# 4. TEST GA4 API CONNECTION & DATA
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 4: TESTING GA4 API CONNECTION")
logger.info("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import diagnose_ga4_connection
    
    logger.info(f"  📡 Attempting connection to GA4 (Property ID: {CLIENT_IDS['ga4_id']})...")
    ga4_diagnostic = diagnose_ga4_connection(
        property_id=CLIENT_IDS['ga4_id'],
        start_date=start_date,
        end_date=end_date
    )
    
    if ga4_diagnostic:
        results["GA4"]["connected"] = ga4_diagnostic.get("connection_status") == "SUCCESS"
        results["GA4"]["data_available"] = ga4_diagnostic.get("data_available", False)
        
        if results["GA4"]["connected"]:
            logger.info(f"  ✅ GA4 Connection: {ga4_diagnostic.get('connection_status')}")
            logger.info(f"  ✅ GA4 Data: {'Available' if results['GA4']['data_available'] else 'Not Available'}")
            
            if results["GA4"]["data_available"]:
                logger.info(f"     Query Type: {ga4_diagnostic.get('query_type', 'N/A')}")
                logger.info(f"     Ecommerce Tracking: {ga4_diagnostic.get('ecommerce_tracking', 'N/A')}")
                
                data_summary = ga4_diagnostic.get("data_summary", {})
                logger.info(f"     Revenue: ${data_summary.get('total_revenue', 0):,.2f}")
                logger.info(f"     Purchases: {data_summary.get('total_purchases', 0):,}")
                logger.info(f"     Unique Dates: {data_summary.get('unique_dates', 0)}")
                logger.info(f"     Unique Products: {data_summary.get('unique_products', 0)}")
                logger.info(f"     Data Level: {data_summary.get('data_level', 'N/A')}")
                
                results["GA4"]["data_summary"] = data_summary
                
                # Check if it's date-only data
                if ga4_diagnostic.get('query_type', '').startswith('date_only'):
                    logger.warning(f"     ⚠️  Date-only data (no product breakdown)")
                    logger.warning(f"     This means:")
                    logger.warning(f"     - Revenue data is available but not at product level")
                    logger.warning(f"     - Cannot join with product catalog for brand-level analysis")
                    logger.warning(f"     - Ecommerce tracking may not be fully configured")
                    logger.warning(f"     - Product-level dimensions (itemName/itemId) are not available")
            else:
                logger.warning(f"     Possible reasons:")
                logger.warning(f"     - No conversions/revenue in the date range")
                logger.warning(f"     - Ecommerce tracking not set up")
                logger.warning(f"     - GA4 property ID is incorrect")
        else:
            logger.error(f"  ❌ GA4 Connection Failed")
            logger.error(f"     Error: {ga4_diagnostic.get('error', 'Unknown error')}")
            results["GA4"]["error"] = ga4_diagnostic.get('error', 'Unknown error')
    else:
        results["GA4"]["connected"] = False
        results["GA4"]["error"] = "Diagnostic function returned None"
        logger.error(f"  ❌ GA4 diagnostic failed")
        
except Exception as e:
    results["GA4"]["connected"] = False
    results["GA4"]["error"] = str(e)
    logger.error(f"  ❌ GA4 Connection Failed: {e}")
    import traceback
    logger.error(traceback.format_exc())

# ============================================================================
# FINAL SUMMARY
# ============================================================================
logger.info("\n" + "="*80)
logger.info("FINAL SUMMARY")
logger.info("="*80)

logger.info(f"  GMC             | {'✅ CONNECTED + DATA' if results['GMC']['connected'] and results['GMC']['data_available'] else '✅ CONNECTED (NO DATA)' if results['GMC']['connected'] else '❌ NOT CONNECTED'}")
logger.info(f"  Google Ads      | {'✅ CONNECTED + DATA' if results['Google Ads']['connected'] and results['Google Ads']['data_available'] else '✅ CONNECTED (NO DATA)' if results['Google Ads']['connected'] else '❌ NOT CONNECTED'}")
logger.info(f"  GA4             | {'✅ CONNECTED + DATA' if results['GA4']['connected'] and results['GA4']['data_available'] else '✅ CONNECTED (NO DATA)' if results['GA4']['connected'] else '❌ NOT CONNECTED'}")

logger.info("\n" + "-"*80)
logger.info("DETAILED STATUS:")
logger.info("-"*80)

# GMC Status
logger.info("\nGMC:")
logger.info(f"  Connection: {'✅ SUCCESS' if results['GMC']['connected'] else '❌ FAILED'}")
if results['GMC']['connected']:
    logger.info(f"  Data: {'✅ AVAILABLE' if results['GMC']['data_available'] else '⚠️  NOT AVAILABLE'}")
    if results['GMC']['data_available']:
        summary = results['GMC']['data_summary']
        logger.info(f"    total_products: {summary.get('total_products', 0)}")
        logger.info(f"    has_brand: {summary.get('has_brand', False)}")
        logger.info(f"    unique_brands: {summary.get('unique_brands', 0)}")
        logger.info(f"    has_price: {summary.get('has_price', False)}")
        logger.info(f"    has_product_id: {summary.get('has_product_id', False)}")
if results['GMC']['error']:
    logger.error(f"  Error: {results['GMC']['error']}")

# Google Ads Status
logger.info("\nGoogle Ads:")
logger.info(f"  Connection: {'✅ SUCCESS' if results['Google Ads']['connected'] else '❌ FAILED'}")
if results['Google Ads']['connected']:
    logger.info(f"  Data: {'✅ AVAILABLE' if results['Google Ads']['data_available'] else '⚠️  NOT AVAILABLE'}")
    if results['Google Ads']['data_available']:
        summary = results['Google Ads']['data_summary']
        logger.info(f"    total_rows: {summary.get('total_rows', 0)}")
        logger.info(f"    has_date: {summary.get('has_date', False)}")
        logger.info(f"    unique_dates: {summary.get('unique_dates', 0)}")
        logger.info(f"    has_spend: {summary.get('has_spend', False)}")
        logger.info(f"    has_revenue: {summary.get('has_revenue', False)}")
        logger.info(f"    has_product: {summary.get('has_product', False)}")
        logger.info(f"    unique_products: {summary.get('unique_products', 0)}")
if results['Google Ads']['error']:
    logger.error(f"  Error: {results['Google Ads']['error']}")

# GA4 Status
logger.info("\nGA4:")
logger.info(f"  Connection: {'✅ SUCCESS' if results['GA4']['connected'] else '❌ FAILED'}")
if results['GA4']['connected']:
    logger.info(f"  Data: {'✅ AVAILABLE' if results['GA4']['data_available'] else '⚠️  NOT AVAILABLE'}")
    if results['GA4']['data_available']:
        summary = results['GA4']['data_summary']
        logger.info(f"    total_revenue: ${summary.get('total_revenue', 0):,.2f}")
        logger.info(f"    total_purchases: {summary.get('total_purchases', 0):,}")
        logger.info(f"    unique_dates: {summary.get('unique_dates', 0)}")
        logger.info(f"    unique_products: {summary.get('unique_products', 0)}")
        logger.info(f"    data_level: {summary.get('data_level', 'N/A')}")
if results['GA4']['error']:
    logger.error(f"  Error: {results['GA4']['error']}")

logger.info("\n" + "="*80)
logger.info("DIAGNOSTIC COMPLETE")
logger.info("="*80)
logger.info("\nCheck the log file and sample CSV files for detailed information.")
logger.info("="*80)

# Save results to JSON
results_file = BASE_DIR / f"HockeyMonkeyUS_Diagnostic_Results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
with open(results_file, 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, default=str)
logger.info(f"\n💾 Results saved to: {results_file.name}")
