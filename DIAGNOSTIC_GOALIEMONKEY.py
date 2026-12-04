"""
GoalieMonkey Connection & Data Diagnostic Script
=================================================
This script tests API connections and checks what data is available.

Purpose:
1. Test connection to all 3 APIs (GMC, Google Ads, GA4)
2. If connection works, check what data can be gathered
3. Check raw data file structure for margin calculation
4. Report connection status and data availability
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
        logging.FileHandler('GoalieMonkey_Diagnostic.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Client IDs for GoalieMonkey (from ALLCLIENTS.py)
CLIENT_NAME = "GoalieMonkey"
CLIENT_IDS = {
    "merchant_id": "6027366",
    "customer_id": "6278923025",
    "ga4_id": "314709220"
}

BASE_DIR = Path(__file__).parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GMC_CREDENTIALS_PATH = BASE_DIR / "gmc_credentials.json"
RAW_DATA_PATH = BASE_DIR / "goaliemonkey_rawdata.txt"

# Date range for testing (last 30 days)
end_date = date.today()
start_date = end_date - timedelta(days=30)

logger.info("="*80)
logger.info(f"GOALIEMONKEY CONNECTION & DATA DIAGNOSTIC")
logger.info("="*80)
logger.info(f"Client: {CLIENT_NAME}")
logger.info(f"Merchant ID: {CLIENT_IDS['merchant_id']}")
logger.info(f"Customer ID: {CLIENT_IDS['customer_id']}")
logger.info(f"GA4 Property ID: {CLIENT_IDS['ga4_id']}")
logger.info(f"Date Range: {start_date} to {end_date}")
logger.info("="*80)

# Results storage
results = {
    "Raw Data File": {"exists": False, "data_summary": {}, "error": None},
    "GMC": {"connected": False, "data_available": False, "data_summary": {}, "error": None},
    "Google Ads": {"connected": False, "data_available": False, "data_summary": {}, "error": None},
    "GA4": {"connected": False, "data_available": False, "data_summary": {}, "error": None}
}

# ============================================================================
# 0. CHECK RAW DATA FILE FOR MARGIN CALCULATION
# ============================================================================
logger.info("\n" + "="*80)
logger.info("STEP 0: CHECKING RAW DATA FILE (MARGIN CALCULATION)")
logger.info("="*80)

try:
    if RAW_DATA_PATH.exists():
        results["Raw Data File"]["exists"] = True
        logger.info(f"  ✅ Raw data file found: {RAW_DATA_PATH.name}")
        
        # Read a sample to check structure
        logger.info(f"  📖 Reading raw data file...")
        df_raw = pd.read_csv(
            RAW_DATA_PATH,
            sep='\t',
            quotechar='"',
            low_memory=False,
            encoding='utf-8',
            nrows=1000  # Read first 1000 rows for analysis
        )
        
        logger.info(f"  ✓ Loaded {len(df_raw):,} sample rows")
        logger.info(f"  📊 Total columns: {len(df_raw.columns)}")
        
        # Check for required columns
        required_cols = ['cost', 'price', 'sale_price', 'brand', 'margin']
        data_summary = {
            "total_rows_sample": len(df_raw),
            "total_columns": len(df_raw.columns),
            "has_cost": False,
            "cost_nonzero": 0,
            "has_price": False,
            "price_nonzero": 0,
            "has_sale_price": False,
            "sale_price_nonzero": 0,
            "has_brand": False,
            "unique_brands": 0,
            "has_margin": False,
            "margin_nonzero": 0,
            "columns_with_cost_price": []
        }
        
        # Check for cost column
        if 'cost' in df_raw.columns:
            data_summary["has_cost"] = True
            df_raw['cost_numeric'] = pd.to_numeric(df_raw['cost'], errors='coerce')
            data_summary["cost_nonzero"] = (df_raw['cost_numeric'] > 0).sum()
            logger.info(f"     ✅ Cost column found: {data_summary['cost_nonzero']:,} rows with cost > 0 (out of {len(df_raw):,})")
            if data_summary["cost_nonzero"] == 0:
                logger.warning(f"        ⚠️  WARNING: All cost values are 0 or missing!")
        else:
            logger.warning(f"     ❌ Cost column NOT FOUND")
            logger.warning(f"        Available columns with 'cost': {[c for c in df_raw.columns if 'cost' in c.lower()]}")
        
        # Check for price column
        if 'price' in df_raw.columns:
            data_summary["has_price"] = True
            df_raw['price_numeric'] = pd.to_numeric(df_raw['price'], errors='coerce')
            data_summary["price_nonzero"] = (df_raw['price_numeric'] > 0).sum()
            logger.info(f"     ✅ Price column found: {data_summary['price_nonzero']:,} rows with price > 0 (out of {len(df_raw):,})")
            if data_summary["price_nonzero"] == 0:
                logger.warning(f"        ⚠️  WARNING: All price values are 0 or missing!")
        else:
            logger.warning(f"     ❌ Price column NOT FOUND")
            logger.warning(f"        Available columns with 'price': {[c for c in df_raw.columns if 'price' in c.lower()]}")
        
        # Check for sale_price column
        if 'sale_price' in df_raw.columns:
            data_summary["has_sale_price"] = True
            df_raw['sale_price_numeric'] = pd.to_numeric(df_raw['sale_price'], errors='coerce')
            data_summary["sale_price_nonzero"] = (df_raw['sale_price_numeric'] > 0).sum()
            logger.info(f"     ✅ Sale price column found: {data_summary['sale_price_nonzero']:,} rows with sale_price > 0")
        else:
            logger.info(f"     ℹ️  Sale price column not found (will use price)")
        
        # Check for brand column
        if 'brand' in df_raw.columns:
            data_summary["has_brand"] = True
            data_summary["unique_brands"] = df_raw['brand'].nunique()
            logger.info(f"     ✅ Brand column found: {data_summary['unique_brands']} unique brands")
        else:
            logger.warning(f"     ❌ Brand column NOT FOUND")
        
        # Check for margin column
        if 'margin' in df_raw.columns:
            data_summary["has_margin"] = True
            df_raw['margin_numeric'] = pd.to_numeric(df_raw['margin'], errors='coerce')
            margin_valid = df_raw['margin_numeric'].notna() & (df_raw['margin_numeric'] != 0)
            data_summary["margin_nonzero"] = margin_valid.sum()
            logger.info(f"     ✅ Margin column found: {data_summary['margin_nonzero']:,} rows with non-zero margin")
            if data_summary["margin_nonzero"] > 0:
                logger.info(f"        Margin range: {df_raw['margin_numeric'].min():.2f} to {df_raw['margin_numeric'].max():.2f}")
                # Check if margin is in decimal (0-1) or percentage (0-100) format
                sample_margin = df_raw['margin_numeric'].dropna().iloc[0] if len(df_raw['margin_numeric'].dropna()) > 0 else None
                if sample_margin is not None:
                    format_type = "percentage" if sample_margin > 1 else "decimal"
                    logger.info(f"        Format: {format_type} (sample value: {sample_margin})")
            else:
                logger.warning(f"        ⚠️  WARNING: All margin values are 0, NaN, or invalid!")
        else:
            logger.info(f"     ℹ️  Margin column not found (will calculate from cost/price)")
        
        # Find all columns with cost/price in name
        data_summary["columns_with_cost_price"] = [c for c in df_raw.columns if any(x in c.lower() for x in ['cost', 'price', 'margin'])]
        
        results["Raw Data File"]["data_summary"] = data_summary
        
        # Save sample
        sample_file = BASE_DIR / f"GoalieMonkey_RawData_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        df_raw[['brand', 'cost', 'price', 'sale_price', 'margin']].head(100).to_csv(sample_file, index=False)
        logger.info(f"  💾 Sample saved: {sample_file.name}")
        
        # Diagnosis
        logger.info(f"\n  🔍 DIAGNOSIS:")
        if data_summary["cost_nonzero"] == 0:
            logger.error(f"     ❌ ISSUE: No cost data (all zeros/missing)")
            logger.error(f"        → Margin calculation will fail (margin = (price - cost) / price)")
            logger.error(f"        → ACTION: Check if cost column exists and has valid data")
        elif data_summary["price_nonzero"] == 0:
            logger.error(f"     ❌ ISSUE: No price data (all zeros/missing)")
            logger.error(f"        → Margin calculation will fail (division by zero)")
            logger.error(f"        → ACTION: Check if price column exists and has valid data")
        elif data_summary["cost_nonzero"] > 0 and data_summary["price_nonzero"] > 0:
            logger.info(f"     ✅ Cost and price data available - margin calculation should work")
            # Calculate sample margin
            sample_df = df_raw[(df_raw['cost_numeric'] > 0) & (df_raw['price_numeric'] > 0)].head(5)
            if len(sample_df) > 0:
                sample_df['calculated_margin'] = ((sample_df['price_numeric'] - sample_df['cost_numeric']) / sample_df['price_numeric'] * 100).round(2)
                logger.info(f"     Sample calculated margins:")
                for idx, row in sample_df.iterrows():
                    logger.info(f"        Brand: {row.get('brand', 'N/A')}, Cost: ${row['cost_numeric']:.2f}, Price: ${row['price_numeric']:.2f}, Margin: {row['calculated_margin']:.2f}%")
        
    else:
        results["Raw Data File"]["error"] = "File not found"
        logger.error(f"  ❌ Raw data file NOT FOUND: {RAW_DATA_PATH.name}")
        logger.error(f"     Expected location: {RAW_DATA_PATH}")
        logger.error(f"     → ACTION: Ensure goaliemonkey_rawdata.txt is in the correct location")
        
except Exception as e:
    results["Raw Data File"]["error"] = str(e)
    logger.error(f"  ❌ Error reading raw data file: {e}")
    import traceback
    logger.error(traceback.format_exc())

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

if CLIENT_IDS['merchant_id'] == "YOUR_MERCHANT_ID":
    logger.warning(f"  ⚠️  SKIPPING: Merchant ID is placeholder ('YOUR_MERCHANT_ID')")
    logger.warning(f"     → ACTION: Update CLIENT_IDS with actual Merchant ID")
    results["GMC"]["error"] = "Placeholder Merchant ID"
else:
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
            sample_file = BASE_DIR / f"GoalieMonkey_GMC_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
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

if CLIENT_IDS['customer_id'] == "YOUR_CUSTOMER_ID":
    logger.warning(f"  ⚠️  SKIPPING: Customer ID is placeholder ('YOUR_CUSTOMER_ID')")
    logger.warning(f"     → ACTION: Update CLIENT_IDS with actual Customer ID")
    results["Google Ads"]["error"] = "Placeholder Customer ID"
else:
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
            error_str = str(fetch_error)
            if "403" in error_str or "Forbidden" in error_str:
                results["Google Ads"]["error"] = error_str
                raise
            else:
                raise
        
        # Check for 403 errors in log file
        is_403_error = False
        error_msg = None
        
        if (googleads_data is None or googleads_data.empty):
            # Flush log handlers
            for handler in logger.handlers:
                if hasattr(handler, 'flush'):
                    handler.flush()
            
            import time
            time.sleep(0.3)
            
            # Check log file for 403 errors
            log_file = BASE_DIR / "GoalieMonkey_Diagnostic.log"
            if log_file.exists():
                try:
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        if "403" in content and "Forbidden" in content:
                            lines = content.split('\n')
                            search_start = max(0, len(lines) - 500)
                            for i in range(len(lines) - 1, search_start, -1):
                                line = lines[i]
                                if ("403" in line and "Forbidden" in line) and \
                                   ("Error fetching Google Ads" in line or "googleads.googleapis.com" in line):
                                    is_403_error = True
                                    if "Error fetching Google Ads data:" in line:
                                        error_msg = line.split("Error fetching Google Ads data:")[-1].strip()
                                    elif "403 Client Error:" in line:
                                        error_msg = line.split("403 Client Error:")[-1].strip()
                                    else:
                                        error_msg = line.strip()
                                    if error_msg.startswith("ERROR -"):
                                        error_msg = error_msg.replace("ERROR -", "").strip()
                                    if len(error_msg) > 200:
                                        error_msg = error_msg[:200] + "..."
                                    break
                except Exception as e:
                    logger.debug(f"Could not read log file: {e}")
        
        if is_403_error:
            results["Google Ads"]["error"] = error_msg or "403 Forbidden"
            logger.error(f"  ❌ CONNECTION FAILED: 403 Forbidden detected")
            logger.error(f"     Error: {error_msg}")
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
            sample_file = BASE_DIR / f"GoalieMonkey_GoogleAds_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            googleads_data.head(100).to_csv(sample_file, index=False)
            logger.info(f"  💾 Sample saved: {sample_file.name}")
            
        else:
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

if CLIENT_IDS['ga4_id'] == "YOUR_GA4_PROPERTY_ID":
    logger.warning(f"  ⚠️  SKIPPING: GA4 Property ID is placeholder ('YOUR_GA4_PROPERTY_ID')")
    logger.warning(f"     → ACTION: Update CLIENT_IDS with actual GA4 Property ID")
    results["GA4"]["error"] = "Placeholder GA4 Property ID"
else:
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
            sample_file = BASE_DIR / f"GoalieMonkey_GA4_Sample_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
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
        elif "400" in str(e) and "Invalid property ID" in str(e):
            logger.error(f"     → 400 Invalid Property ID: Check GA4 Property ID")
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
    if api_name == "Raw Data File":
        if result["exists"]:
            status = "✅ EXISTS"
        else:
            status = f"❌ NOT FOUND: {result['error'] if result['error'] else 'File missing'}"
    elif result["connected"]:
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
    if api_name == "Raw Data File":
        if result["exists"]:
            logger.info(f"  File: ✅ EXISTS")
            summary = result["data_summary"]
            for key, value in summary.items():
                if key != "columns" and key != "columns_with_cost_price":
                    logger.info(f"    {key}: {value}")
        else:
            logger.info(f"  File: ❌ NOT FOUND")
            if result["error"]:
                logger.info(f"  Error: {result['error']}")
    elif result["connected"]:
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
