"""
Quick test script to verify GMC, Google Ads, and GA4 connections for GoalieMonkey, HockeyMonkeyCA, and HockeyMonkeyUS.
"""

import sys
from pathlib import Path
from datetime import date, timedelta

# Add the script directory to path to import from main script
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

# Force reload to avoid caching issues
import importlib
if 'COS_OVERSEND_UNDERSPEND_ANALYZER' in sys.modules:
    importlib.reload(sys.modules['COS_OVERSEND_UNDERSPEND_ANALYZER'])

# Import functions from main script
from COS_OVERSEND_UNDERSPEND_ANALYZER import (
    fetch_gmc_products_standalone,
    fetch_google_ads_shopping_performance_standalone,
    fetch_ga4_product_data_standalone,
    ga4_authenticate_standalone,
    CLIENT_IDS,
    load_oauth_config,
    fetch_access_token
)

# Test clients
TEST_CLIENTS = [
    {"name": "GoalieMonkey", "key": "GoalieMonkey"},
    {"name": "HockeyMonkeyCA", "key": "HockeyMonkeyCA"},
    {"name": "HockeyMonkeyUS", "key": "HockeyMonkey"}  # Note: HockeyMonkeyUS is stored as "HockeyMonkey" in CLIENT_IDS
]

# Date range (last 7 days for quick test)
end_date = date.today() - timedelta(days=1)
start_date = end_date - timedelta(days=6)

print("="*80)
print("TESTING ALL 3 DATA SOURCES")
print("="*80)
print(f"Date Range: {start_date} to {end_date}")
print(f"Test Clients: {len(TEST_CLIENTS)}")
print("="*80)

# Load OAuth config for Google Ads and GA4
print("\n" + "="*80)
print("LOADING OAUTH CONFIGURATION")
print("="*80)

try:
    config = load_oauth_config()
    access_token = fetch_access_token(config)
    ga4_client = ga4_authenticate_standalone()
    print("  ✅ OAuth configuration loaded")
    print("  ✅ Access token obtained")
    print(f"  ✅ GA4 client: {'Available' if ga4_client else 'Not available'}")
except Exception as e:
    print(f"  ❌ ERROR loading OAuth config: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test each client
print("\n" + "="*80)
print("TESTING EACH CLIENT")
print("="*80)

results = {}

for client_info in TEST_CLIENTS:
    client_name = client_info["name"]
    client_key = client_info["key"]
    
    if client_key not in CLIENT_IDS:
        print(f"\n  ❌ {client_name}: Not found in CLIENT_IDS")
        continue
    
    client_ids = CLIENT_IDS[client_key]
    merchant_id = client_ids.get("merchant_id")
    customer_id = client_ids.get("customer_id")
    ga4_id = client_ids.get("ga4_id")
    
    print(f"\n  {'='*76}")
    print(f"  CLIENT: {client_name}")
    print(f"  {'='*76}")
    print(f"    Merchant ID: {merchant_id}")
    print(f"    Customer ID: {customer_id}")
    print(f"    GA4 ID: {ga4_id}")
    
    client_results = {}
    
    # Test 1: GMC
    print(f"\n  📦 TEST 1: GMC (Google Merchant Center)")
    print(f"     Merchant ID: {merchant_id}")
    try:
        gmc_data = fetch_gmc_products_standalone(merchant_id, use_cache=False, client_label=client_name)
        if gmc_data is not None and len(gmc_data) > 0:
            print(f"     ✅ SUCCESS: {len(gmc_data):,} products retrieved")
            print(f"        Columns: {len(gmc_data.columns)}")
            has_brand = 'brand' in gmc_data.columns or 'Brand' in gmc_data.columns
            print(f"        Has brand data: {has_brand}")
            client_results["GMC"] = {"success": True, "rows": len(gmc_data), "columns": len(gmc_data.columns)}
        else:
            print(f"     ⚠️  CONNECTED but NO DATA")
            client_results["GMC"] = {"success": False, "rows": 0, "error": "No data returned"}
    except Exception as e:
        print(f"     ❌ ERROR: {str(e)[:200]}")
        client_results["GMC"] = {"success": False, "rows": 0, "error": str(e)}
    
    # Test 2: Google Ads
    print(f"\n  📊 TEST 2: Google Ads")
    print(f"     Customer ID: {customer_id}")
    try:
        googleads_data = fetch_google_ads_shopping_performance_standalone(
            customer_id=customer_id,
            config=config,
            access_token=access_token,
            start_date=start_date,
            end_date=end_date,
            use_cache=False,
            client_label=client_name
        )
        if googleads_data is not None and len(googleads_data) > 0:
            print(f"     ✅ SUCCESS: {len(googleads_data):,} rows retrieved")
            print(f"        Columns: {len(googleads_data.columns)}")
            has_date = 'Date' in googleads_data.columns or 'date' in googleads_data.columns
            print(f"        Has date data: {has_date}")
            client_results["GoogleAds"] = {"success": True, "rows": len(googleads_data), "columns": len(googleads_data.columns)}
        else:
            print(f"     ⚠️  CONNECTED but NO DATA")
            client_results["GoogleAds"] = {"success": False, "rows": 0, "error": "No data returned"}
    except Exception as e:
        print(f"     ❌ ERROR: {str(e)[:200]}")
        client_results["GoogleAds"] = {"success": False, "rows": 0, "error": str(e)}
    
    # Test 3: GA4
    print(f"\n  📈 TEST 3: GA4 (Google Analytics 4)")
    print(f"     Property ID: {ga4_id}")
    try:
        if ga4_client is None:
            print(f"     ⚠️  GA4 client not available")
            client_results["GA4"] = {"success": False, "rows": 0, "error": "GA4 client not available"}
        else:
            ga4_data = fetch_ga4_product_data_standalone(
                ga4_id=ga4_id,
                client=ga4_client,
                start_date=start_date,
                end_date=end_date,
                use_cache=False,
                client_label=client_name
            )
            if ga4_data is not None and len(ga4_data) > 0:
                print(f"     ✅ SUCCESS: {len(ga4_data):,} rows retrieved")
                print(f"        Columns: {len(ga4_data.columns)}")
                has_revenue = 'Revenue' in ga4_data.columns or 'revenue' in ga4_data.columns
                print(f"        Has revenue data: {has_revenue}")
                client_results["GA4"] = {"success": True, "rows": len(ga4_data), "columns": len(ga4_data.columns)}
            else:
                print(f"     ⚠️  CONNECTED but NO DATA")
                client_results["GA4"] = {"success": False, "rows": 0, "error": "No data returned"}
    except Exception as e:
        print(f"     ❌ ERROR: {str(e)[:200]}")
        client_results["GA4"] = {"success": False, "rows": 0, "error": str(e)}
    
    results[client_name] = client_results

# Summary
print("\n" + "="*80)
print("SUMMARY")
print("="*80)

for client_name, client_results in results.items():
    print(f"\n  {client_name}:")
    for source, result in client_results.items():
        if result.get("success"):
            print(f"    ✅ {source:12} | {result.get('rows', 0):,} rows")
        else:
            error = result.get("error", "Unknown error")
            print(f"    ❌ {source:12} | FAILED: {error[:50]}")

print("\n" + "="*80)
print("TEST COMPLETE")
print("="*80)
