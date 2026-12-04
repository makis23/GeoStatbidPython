"""
HockeyMonkeyCA Connection & Data Diagnostic Script
=================================================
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

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('HockeyMonkeyCA_Diagnostic.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Client IDs for HockeyMonkeyCA
CLIENT_NAME = "HockeyMonkeyCA"
CLIENT_IDS = {
    "merchant_id": "123140838",
    "customer_id": "7378211911",
    "ga4_id": "314721579"
}

BASE_DIR = Path(__file__).parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GMC_CREDENTIALS_PATH = BASE_DIR / "gmc_credentials.json"

# Date range for testing (last 30 days)
end_date = date.today()
start_date = end_date - timedelta(days=30)

logger.info("="*80)
logger.info(f"HOCKEYMONKEYCA CONNECTION & DATA DIAGNOSTIC")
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
        file_size = Path(cred_file).stat().st_size if Path(cred_file).exists() else 0
        logger.info(f"    Size: {file_size} bytes")

if not all(credentials_status.values()):
    logger.error("\n  ⚠️  WARNING: Some credential files are missing!")
    logger.error("     This will prevent API connections from working.")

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
        
        logger.info(f"  ✅ CONNECTION SUCCESSFUL")
        logger.info(f"  ✅ DATA AVAILABLE: {len(gmc_data)} products retrieved")
        
        # Analyze what data is available
        data_summary = {
            "total_products": len(gmc_data),
            "columns": list(gmc_data.columns),
            "has_brand": False,
            "unique_brands": 0,
            "has_price": False,
            "has_product_id": False
        }
        
        # Check for brand column
        brand_cols = [col for col in gmc_data.columns if 'brand' in col.lower()]
        if brand_cols:
            data_summary["has_brand"] = True
            data_summary["unique_brands"] = gmc_data[brand_cols[0]].nunique()
            logger.info(f"     ✅ Brand data: {data_summary['unique_brands']} unique brands")
        else:
            logger.warning(f"     ⚠️  No brand column found")
        
        # Check for price
        price_cols = [col for col in gmc_data.columns if 'price' in col.lower()]
        if price_cols:
            data_summary["has_price"] = True
            logger.info(f"     ✅ Price data available")
        
        # Check for product ID
        id_cols = [col for col in gmc_data.columns if any(x in col.lower() for x in ['id', 'sku', 'item_id'])]
        if id_cols:
            data_summary["has_product_id"] = True
            logger.info(f"     ✅ Product ID available")
        
        results["GMC"]["data_summary"] = data_summary
        
        # Save sample
        sample_file = BASE_DIR / f"HockeyMonkeyCA_GMC_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        gmc_data.head(100).to_csv(sample_file, index=False)
        logger.info(f"  💾 Sample saved: {sample_file.name}")
        
    else:
        results["GMC"]["connected"] = True  # Connection worked but no data
        logger.warning(f"  ✅ CONNECTION SUCCESSFUL but NO DATA")
        logger.warning(f"     Possible reasons:")
        logger.warning(f"     - No products in GMC account")
        logger.warning(f"     - Merchant ID is incorrect")
        
except Exception as e:
    results["GMC"]["error"] = str(e)
    logger.error(f"  ❌ CONNECTION FAILED: {e}")
    if "403" in str(e) or "Forbidden" in str(e):
        logger.error(f"     → 403 Forbidden: Check API credentials and permissions")
    elif "404" in str(e):
        logger.error(f"     → 404 Not Found: Check Merchant ID")
    else:
        logger.error(f"     → Check credentials and API access")

# ============================================================================
# 3. TEST GOOGLE ADS API CONNECTION & DATA
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 3: TESTING GOOGLE ADS API CONNECTION")
logger.info("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        load_oauth_config,
        fetch_access_token,
        fetch_google_ads_shopping_performance_standalone
    )
    
    logger.info(f"  📡 Attempting connection to Google Ads (Customer ID: {CLIENT_IDS['customer_id']})...")
    
    oauth_config = load_oauth_config()
    access_token = fetch_access_token(oauth_config)
    
    if not access_token:
        raise Exception("Could not obtain access token")
    
    logger.info(f"  ✅ OAuth token obtained")
    logger.info(f"  📥 Fetching data for date range: {start_date} to {end_date}...")
    
    googleads_data = None
    
    try:
        googleads_data = fetch_google_ads_shopping_performance_standalone(
            customer_id=CLIENT_IDS['customer_id'],
            config=oauth_config,
            access_token=access_token,
            start_date=start_date,
            end_date=end_date,
            use_cache=False,
            client_label=CLIENT_NAME
        )
    except Exception as fetch_error:
        # If function raises exception, it's a connection failure
        error_str = str(fetch_error)
        if "403" in error_str or "Forbidden" in error_str:
            results["Google Ads"]["error"] = error_str
            raise  # Re-raise to be caught by outer exception handler
        else:
            raise
    
    # Check if we got empty data - could be no data OR 403 error (function catches it internally)
    # The function logs "Error fetching Google Ads data: 403..." but returns empty DataFrame
    # Check the log file immediately after the call (flush first to ensure it's written)
    is_403_error = False
    error_msg = None
    
    if (googleads_data is None or googleads_data.empty):
        # Flush log handlers to ensure error is written to file
        for handler in logger.handlers:
            if hasattr(handler, 'flush'):
                handler.flush()
        
        # Small delay to ensure file is written
        import time
        time.sleep(0.3)  # Increased delay to ensure log is written
        
        # Check log file for 403 errors
        log_file = BASE_DIR / "HockeyMonkeyCA_Diagnostic.log"
        if log_file.exists():
            try:
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    # Read entire file content
                    content = f.read()
                    # Search for 403 errors - look for the specific pattern
                    if "403" in content and "Forbidden" in content:
                        # Split into lines and search backwards
                        lines = content.split('\n')
                        # Search from end backwards (most recent first) - check last 500 lines
                        search_start = max(0, len(lines) - 500)
                        for i in range(len(lines) - 1, search_start, -1):
                            line = lines[i]
                            # Look for 403 errors related to Google Ads - multiple patterns
                            if ("403" in line and "Forbidden" in line) and \
                               ("Error fetching Google Ads" in line or "googleads.googleapis.com" in line or "customers/7378211911" in line):
                                is_403_error = True
                                # Extract the error message
                                if "Error fetching Google Ads data:" in line:
                                    error_msg = line.split("Error fetching Google Ads data:")[-1].strip()
                                elif "403 Client Error:" in line:
                                    error_msg = line.split("403 Client Error:")[-1].strip()
                                else:
                                    error_msg = line.strip()
                                # Clean up the error message
                                if error_msg.startswith("ERROR -"):
                                    error_msg = error_msg.replace("ERROR -", "").strip()
                                if error_msg.startswith("    "):
                                    error_msg = error_msg.strip()
                                # Limit error message length
                                if len(error_msg) > 200:
                                    error_msg = error_msg[:200] + "..."
                                break
            except Exception as e:
                logger.debug(f"Could not read log file: {e}")
    
    if is_403_error:
        # It's a connection failure (403), not just no data
        results["Google Ads"]["error"] = error_msg or "403 Forbidden"
        logger.error(f"  ❌ CONNECTION FAILED: 403 Forbidden detected")
        logger.error(f"     Error: {error_msg}")
        logger.error(f"     This is a permission/access issue, not a 'no data' issue")
        logger.error(f"     ACTION: Re-authorize OAuth (delete token.json and re-authenticate)")
        raise Exception(f"403 Forbidden: {error_msg}")
    
    if googleads_data is not None and not googleads_data.empty:
        results["Google Ads"]["connected"] = True
        results["Google Ads"]["data_available"] = True
        
        logger.info(f"  ✅ CONNECTION SUCCESSFUL")
        logger.info(f"  ✅ DATA AVAILABLE: {len(googleads_data)} rows retrieved")
        
        # Analyze what data is available
        data_summary = {
            "total_rows": len(googleads_data),
            "columns": list(googleads_data.columns),
            "has_date": False,
            "date_range": None,
            "has_cost": False,
            "total_cost": 0,
            "has_revenue": False,
            "total_revenue": 0,
            "has_clicks": False,
            "total_clicks": 0,
            "has_product": False,
            "unique_products": 0
        }
        
        # Check for Date
        if 'Date' in googleads_data.columns:
            data_summary["has_date"] = True
            data_summary["date_range"] = {
                "min": str(googleads_data['Date'].min()),
                "max": str(googleads_data['Date'].max()),
                "unique_dates": googleads_data['Date'].nunique()
            }
            logger.info(f"     ✅ Date data: {data_summary['date_range']['unique_dates']} unique dates")
            logger.info(f"        Range: {data_summary['date_range']['min']} to {data_summary['date_range']['max']}")
        
        # Check for Cost
        cost_cols = [col for col in googleads_data.columns if 'cost' in col.lower()]
        if cost_cols:
            data_summary["has_cost"] = True
            data_summary["total_cost"] = float(googleads_data[cost_cols[0]].sum())
            logger.info(f"     ✅ Cost data: ${data_summary['total_cost']:,.2f} total")
        
        # Check for Revenue/Conversions
        revenue_cols = [col for col in googleads_data.columns if any(x in col.lower() for x in ['revenue', 'conversion value'])]
        if revenue_cols:
            data_summary["has_revenue"] = True
            data_summary["total_revenue"] = float(googleads_data[revenue_cols[0]].sum())
            logger.info(f"     ✅ Revenue data: ${data_summary['total_revenue']:,.2f} total")
        
        # Check for Clicks
        if 'Clicks' in googleads_data.columns:
            data_summary["has_clicks"] = True
            data_summary["total_clicks"] = int(googleads_data['Clicks'].sum())
            logger.info(f"     ✅ Clicks data: {data_summary['total_clicks']:,} total")
        
        # Check for Product
        product_cols = [col for col in googleads_data.columns if 'product' in col.lower()]
        if product_cols:
            data_summary["has_product"] = True
            data_summary["unique_products"] = googleads_data[product_cols[0]].nunique()
            logger.info(f"     ✅ Product data: {data_summary['unique_products']} unique products")
        
        results["Google Ads"]["data_summary"] = data_summary
        
        # Save sample
        sample_file = BASE_DIR / f"HockeyMonkeyCA_GoogleAds_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        googleads_data.head(100).to_csv(sample_file, index=False)
        logger.info(f"  💾 Sample saved: {sample_file.name}")
        
    else:
        # Empty DataFrame - could be no data OR 403 error (function catches it internally)
        # Check the log file for 403 errors to determine if it's a connection failure
        log_file = BASE_DIR / "HockeyMonkeyCA_Diagnostic.log"
        is_403_error = False
        if log_file.exists():
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                    # Check recent log entries for 403 errors
                    if "403" in log_content and "Forbidden" in log_content:
                        # Find the most recent 403 error
                        lines = log_content.split('\n')
                        for line in reversed(lines[-50:]):  # Check last 50 lines
                            if "403" in line and ("Forbidden" in line or "Error fetching Google Ads" in line):
                                is_403_error = True
                                error_msg = line.strip()
                                results["Google Ads"]["error"] = error_msg
                                break
            except:
                pass
        
        if is_403_error:
            # It's a connection failure (403), not just no data
            logger.error(f"  ❌ CONNECTION FAILED: 403 Forbidden detected in logs")
            logger.error(f"     This is a permission/access issue, not a 'no data' issue")
            logger.error(f"     ACTION: Re-authorize OAuth (delete token.json and re-authenticate)")
            raise Exception("403 Forbidden: OAuth token doesn't have access to this customer ID")
        else:
            # Genuinely no data (connection worked)
            results["Google Ads"]["connected"] = True
            logger.warning(f"  ✅ CONNECTION SUCCESSFUL but NO DATA")
            logger.warning(f"     Possible reasons:")
            logger.warning(f"     - No campaigns running for this customer ID")
            logger.warning(f"     - No data in the specified date range")
            logger.warning(f"     - Customer ID is incorrect")
        
except Exception as e:
    results["Google Ads"]["error"] = str(e)
    logger.error(f"  ❌ CONNECTION FAILED: {e}")
    if "403" in str(e) or "Forbidden" in str(e):
        logger.error(f"     → 403 Forbidden: OAuth token doesn't have access to this customer ID")
        logger.error(f"     → ACTION: Re-authorize OAuth (delete token.json and re-authenticate)")
    elif "400" in str(e):
        logger.error(f"     → 400 Bad Request: Check customer ID format")
    else:
        logger.error(f"     → Check OAuth credentials and customer ID")

# ============================================================================
# 4. TEST GA4 API CONNECTION & DATA
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 4: TESTING GA4 API CONNECTION")
logger.info("="*80)

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        ga4_authenticate_standalone,
        fetch_ga4_product_data_standalone
    )
    
    logger.info(f"  📡 Attempting connection to GA4 (Property ID: {CLIENT_IDS['ga4_id']})...")
    
    ga4_client = ga4_authenticate_standalone()
    
    if not ga4_client:
        raise Exception("Could not authenticate GA4 client")
    
    logger.info(f"  ✅ GA4 client authenticated")
    logger.info(f"  📥 Fetching data for date range: {start_date} to {end_date}...")
    
    ga4_data = fetch_ga4_product_data_standalone(
        ga4_id=CLIENT_IDS['ga4_id'],
        client=ga4_client,
        start_date=start_date,
        end_date=end_date,
        use_cache=False,
        client_label=CLIENT_NAME
    )
    
    if ga4_data is not None and not ga4_data.empty:
        results["GA4"]["connected"] = True
        results["GA4"]["data_available"] = True
        
        logger.info(f"  ✅ CONNECTION SUCCESSFUL")
        logger.info(f"  ✅ DATA AVAILABLE: {len(ga4_data)} rows retrieved")
        
        # Analyze what data is available
        data_summary = {
            "total_rows": len(ga4_data),
            "columns": list(ga4_data.columns),
            "has_date": False,
            "date_range": None,
            "has_revenue": False,
            "total_revenue": 0,
            "has_purchases": False,
            "total_purchases": 0,
            "has_product": False,
            "unique_products": 0,
            "is_product_level": False
        }
        
        # Check for Date
        if 'Date' in ga4_data.columns:
            data_summary["has_date"] = True
            data_summary["date_range"] = {
                "min": str(ga4_data['Date'].min()),
                "max": str(ga4_data['Date'].max()),
                "unique_dates": ga4_data['Date'].nunique()
            }
            logger.info(f"     ✅ Date data: {data_summary['date_range']['unique_dates']} unique dates")
            logger.info(f"        Range: {data_summary['date_range']['min']} to {data_summary['date_range']['max']}")
        
        # Check for Revenue
        revenue_cols = [col for col in ga4_data.columns if 'revenue' in col.lower()]
        if revenue_cols:
            data_summary["has_revenue"] = True
            data_summary["total_revenue"] = float(ga4_data[revenue_cols[0]].sum())
            logger.info(f"     ✅ Revenue data: ${data_summary['total_revenue']:,.2f} total")
        
        # Check for Purchases
        purchase_cols = [col for col in ga4_data.columns if 'purchase' in col.lower()]
        if purchase_cols:
            data_summary["has_purchases"] = True
            data_summary["total_purchases"] = int(ga4_data[purchase_cols[0]].sum())
            logger.info(f"     ✅ Purchase data: {data_summary['total_purchases']:,} total")
        
        # Check for Product
        product_cols = [col for col in ga4_data.columns if 'product' in col.lower()]
        if product_cols:
            data_summary["has_product"] = True
            data_summary["is_product_level"] = True
            data_summary["unique_products"] = ga4_data[product_cols[0]].nunique()
            logger.info(f"     ✅ Product-level data: {data_summary['unique_products']} unique products")
        else:
            logger.warning(f"     ⚠️  No product-level data (date-only query)")
            logger.warning(f"     → Ecommerce tracking may not be set up")
        
        results["GA4"]["data_summary"] = data_summary
        
        # Save sample
        sample_file = BASE_DIR / f"HockeyMonkeyCA_GA4_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        ga4_data.head(100).to_csv(sample_file, index=False)
        logger.info(f"  💾 Sample saved: {sample_file.name}")
        
    else:
        results["GA4"]["connected"] = True  # Connection worked but no data
        logger.warning(f"  ✅ CONNECTION SUCCESSFUL but NO DATA")
        logger.warning(f"     Possible reasons:")
        logger.warning(f"     - No conversions/revenue in the date range")
        logger.warning(f"     - Ecommerce tracking not set up")
        logger.warning(f"     - GA4 property ID is incorrect")
        
except Exception as e:
    results["GA4"]["error"] = str(e)
    logger.error(f"  ❌ CONNECTION FAILED: {e}")
    if "400" in str(e) and "incompatible" in str(e).lower():
        logger.error(f"     → 400 Incompatible Dimensions: Ecommerce tracking not configured")
        logger.error(f"     → ACTION: Enable ecommerce tracking in GA4 Admin")
    elif "403" in str(e) or "Forbidden" in str(e):
        logger.error(f"     → 403 Forbidden: Check API credentials and property access")
    elif "404" in str(e):
        logger.error(f"     → 404 Not Found: Check GA4 Property ID")
    else:
        logger.error(f"     → Check GA4 credentials and property ID")

# ============================================================================
# 5. FINAL SUMMARY
# ============================================================================
logger.info("\n" + "="*80)
logger.info("FINAL SUMMARY")
logger.info("="*80)

summary_table = []
for api_name, result in results.items():
    if result["connected"]:
        if result["data_available"]:
            status = "✅ CONNECTED + DATA"
        else:
            status = "✅ CONNECTED (NO DATA)"
    else:
        status = f"❌ FAILED: {result['error'][:50] if result['error'] else 'Unknown error'}"
    
    summary_table.append(f"  {api_name:15} | {status}")

logger.info("\n".join(summary_table))

logger.info("\n" + "-"*80)
logger.info("DETAILED STATUS:")
logger.info("-"*80)

for api_name, result in results.items():
    logger.info(f"\n{api_name}:")
    if result["connected"]:
        logger.info(f"  Connection: ✅ SUCCESS")
        if result["data_available"]:
            logger.info(f"  Data: ✅ AVAILABLE")
            summary = result["data_summary"]
            for key, value in summary.items():
                if key != "columns":  # Skip columns list
                    logger.info(f"    {key}: {value}")
        else:
            logger.info(f"  Data: ⚠️  NOT AVAILABLE")
    else:
        logger.info(f"  Connection: ❌ FAILED")
        if result["error"]:
            logger.info(f"  Error: {result['error']}")

logger.info("\n" + "="*80)
logger.info("DIAGNOSTIC COMPLETE")
logger.info("="*80)
logger.info("\nCheck the log file and sample CSV files for detailed information.")
logger.info("="*80)
