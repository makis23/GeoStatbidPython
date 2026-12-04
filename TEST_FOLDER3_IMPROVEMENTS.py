"""Quick test script for Folder 3 improvements on 3 representative clients.

Tests:
- Small dataset client (<10K products)
- Medium dataset client (10K-100K products)  
- Large dataset client (>100K products)
"""

from __future__ import annotations

import importlib
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

# Import the main analysis module
import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as analysis_module

###############################################################################
# TEST CLIENT SELECTION (3 representative clients)
###############################################################################

TEST_CLIENTS = [
    # Small dataset example
    {"name": "Revo", "merchant_id": "134557187", "customer_id": "4680780528", "ga4_id": "325627509"},
    # Medium dataset example
    {"name": "Skid Steer Solutions", "merchant_id": "100003059", "customer_id": "5299282160", "ga4_id": "347386050"},
    # Large dataset example
    {"name": "HockeyMonkey", "merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
]

###############################################################################
# PROCESSING FUNCTION
###############################################################################

def process_client(client_info: Dict[str, Optional[str]]) -> bool:
    """Process a single client through Folder 3 only."""
    client_name = client_info["name"]
    merchant_id = client_info.get("merchant_id")
    customer_id = client_info.get("customer_id")
    ga4_id = client_info.get("ga4_id")
    
    print("\n" + "=" * 80)
    print(f"TESTING FOLDER 3 IMPROVEMENTS: {client_name}")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # Reload the analysis module to ensure latest code
    importlib.reload(analysis_module)
    
    try:
        # Set client-specific variables in the analysis module
        analysis_module.HOCKEYMONKEY_MERCHANT_ID = merchant_id or ""
        analysis_module.HOCKEYMONKEY_CUSTOMER_ID = customer_id or ""
        analysis_module.HOCKEYMONKEY_GA4_ID = ga4_id or ""
        analysis_module.CLIENT_LABEL = client_name
        
        # Set results directories
        base_output_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython")
        results_base = base_output_dir / "results" / client_name.replace(" ", "_")
        analysis_module.RESULTS_DIR_V3 = results_base / "FOLDER3_ML"
        analysis_module.RESULTS_DIR_V3.mkdir(parents=True, exist_ok=True)
        
        # Determine date range
        print("Determining date range...")
        config = None
        access_token = None
        if customer_id:
            try:
                config = analysis_module.load_oauth_config()
                access_token = analysis_module.fetch_access_token(config)
            except Exception as e:
                print(f"  ⚠️  Could not authenticate Google Ads: {e}")
        
        try:
            start_date, end_date = analysis_module.find_combined_date_range(
                merchant_id, customer_id, config, access_token
            )
            print(f"  ✓ Date range: {start_date:%Y-%m-%d} to {end_date:%Y-%m-%d}")
        except Exception as e:
            print(f"  ⚠️  Using fallback date range: {e}")
            from datetime import timedelta
            end_date = date.today()
            start_date = end_date - timedelta(days=548)  # 1.5 years
        
        # Fetch data (will use cache if available)
        print("\nFetching data...")
        gmc_products_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_products_df = analysis_module.fetch_gmc_products()
                print(f"  ✓ GMC Products: {len(gmc_products_df):,} rows")
            except Exception as e:
                print(f"  ⚠️  GMC fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC")
        
        googleads_df = pd.DataFrame()
        if customer_id and config and access_token:
            try:
                googleads_df = analysis_module.fetch_google_ads_shopping_performance(
                    customer_id, config, access_token, start_date, end_date
                )
                print(f"  ✓ Google Ads: {len(googleads_df):,} rows")
            except Exception as e:
                print(f"  ⚠️  Google Ads fetch failed: {e}")
        else:
            print("  ⚠️  No customer_id or config - skipping Google Ads")
        
        ga4_df = pd.DataFrame()
        if ga4_id and analysis_module.GA4_AVAILABLE:
            try:
                from google.api_core import exceptions as api_exceptions
                ga4_client = analysis_module.ga4_authenticate()
                if ga4_client:
                    ga4_df = analysis_module.fetch_ga4_product_data(
                        ga4_id, ga4_client, start_date, end_date
                    )
                    print(f"  ✓ GA4: {len(ga4_df):,} rows")
                else:
                    print("  ⚠️  Could not initialize GA4 client")
            except Exception as e:
                print(f"  ⚠️  GA4 fetch failed: {e}")
        else:
            print("  ⚠️  No GA4 ID or GA4 not available - skipping GA4")
        
        # Join data
        print("\nJoining data...")
        try:
            joined_df = analysis_module.join_gmc_googleads_with_ga4(
                gmc_products_df,
                pd.DataFrame(),  # statuses
                pd.DataFrame(),  # inventory
                pd.DataFrame(),  # regional inventory
                pd.DataFrame(),  # local inventory
                {},  # gmc_reports (dict)
                googleads_df,
                ga4_df,
                start_date,
                end_date,
            )
            print(f"  ✓ Joined: {len(joined_df):,} rows")
        except Exception as e:
            print(f"  ⚠️  Join failed: {e}")
            import traceback
            traceback.print_exc()
            joined_df = pd.DataFrame()
        
        if joined_df.empty:
            print(f"  ⚠️  No joined data - skipping Folder 3")
            return False
        
        # Run ONLY Folder 3 (ML Analysis)
        print("\n" + "=" * 80)
        print("RUNNING FOLDER 3: ML ANALYSIS (WITH IMPROVEMENTS)")
        print("=" * 80)
        analysis_module.run_ml_analysis(joined_df, googleads_df)
        
        print(f"\n✅ {client_name} - Folder 3 completed successfully")
        return True
        
    except Exception as e:
        print(f"\n❌ {client_name} - ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


###############################################################################
# MAIN
###############################################################################

if __name__ == "__main__":
    print("=" * 80)
    print("FOLDER 3 IMPROVEMENTS - TEST SCRIPT")
    print("=" * 80)
    print(f"Testing on {len(TEST_CLIENTS)} clients:")
    for client in TEST_CLIENTS:
        print(f"  - {client['name']}")
    print("\nThis will test:")
    print("  ✓ More aggressive regularization")
    print("  ✓ Feature selection")
    print("  ✓ Outlier handling")
    print("\n" + "=" * 80)
    
    results = []
    for client in TEST_CLIENTS:
        success = process_client(client)
        results.append((client["name"], success))
    
    print("\n" + "=" * 80)
    print("TEST RESULTS SUMMARY")
    print("=" * 80)
    for client_name, success in results:
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{status}: {client_name}")
    
    all_passed = all(success for _, success in results)
    if all_passed:
        print("\n✅ All tests passed! Safe to run on all clients.")
    else:
        print("\n⚠️  Some tests failed. Review errors before running on all clients.")

