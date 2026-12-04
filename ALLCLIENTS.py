"""Process all clients through the full GMC + Google Ads joined analysis pipeline.

This script:
1. Iterates through a predefined list of clients
2. Fetches GMC and Google Ads data for each client (last 1.5 years)
3. Joins the data by Product Name (Google Ads) and title (GMC)
4. Runs all 4 analysis folders: COS, Metadata, ML, ROI
   - All analyses use StatBid ROI rules as the ONLY criterion for overspenders/underspenders
   - No hardcoded COS thresholds (30% removed)
5. Includes robust error handling to continue processing even if a client fails
6. Automatically determines date range from available GMC and Google Ads data (last 1.5 years)
7. Includes retry logic for transient errors (500, 503, 429, timeout, connection errors)
"""

from __future__ import annotations

import importlib
import json
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

import pandas as pd

# Progress tracking
try:
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    TQDM_AVAILABLE = False
    class tqdm:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def update(self, n=1):
            pass
        def set_description(self, desc):
            pass

# Parallel processing
try:
    from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
    PARALLEL_AVAILABLE = True
except ImportError:
    PARALLEL_AVAILABLE = False

# Import the main analysis module
import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as analysis_module

###############################################################################
# CLIENT CONFIGURATION
###############################################################################

CLIENTS_LIST = [
   {"name": "HockeyMonkey", "merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
   {"name": "GoalieMonkey", "merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
   {"name": "BaseballMonkey", "merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
   {"name": "LacrosseMonkey", "merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
   {"name": "HockeyMonkey CA", "merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
   {"name": "Dungarees", "merchant_id": "1162823", "customer_id": "7768735979", "ga4_id": "321286219"},
   {"name": "TackleDirect", "merchant_id": None, "customer_id": "2535347594", "ga4_id": "306388981"},
   {"name": "Outdoor Research", "merchant_id": "10093030", "customer_id": "3071397038", "ga4_id": "359642707"},
   {"name": "RoyalSwimmingPools.com", "merchant_id": "385770", "customer_id": "9744442392", "ga4_id": "333681847"},
   {"name": "Skid Steer Solutions", "merchant_id": "100003059", "customer_id": "5299282160", "ga4_id": "347386050"},
   {"name": "MojoMotoSport", "merchant_id": "7189068", "customer_id": "4627964051", "ga4_id": "385380170"},
   {"name": "Grovemade", "merchant_id": "112090882", "customer_id": "7628371067", "ga4_id": "316843262"},
   {"name": "People's Choice Beef Jerky", "merchant_id": "100835897", "customer_id": "9100328406", "ga4_id": "320579204"},
   {"name": "Weaver Leather Supply", "merchant_id": "11022658", "customer_id": "4247630085", "ga4_id": "316832699"},
   {"name": "123Inkjets.com", "merchant_id": "5289177", "customer_id": "2601934797", "ga4_id": "375678135"},
   {"name": "QuickShipToner.com", "merchant_id": "2798429", "customer_id": "8793810935", "ga4_id": "376174326"},
   {"name": "orchardvalleysupply.com", "merchant_id": "319563374", "customer_id": "4656339546", "ga4_id": "312463414"},
   {"name": "Chantelle US", "merchant_id": "9478567", "customer_id": "7815676732", "ga4_id": "330975747"},
   # {"name": "Adventure Wagon", ...}: former client, removed
   {"name": "ScaffoldMart", "merchant_id": "100542550", "customer_id": "3672071092", "ga4_id": "378355568"},
   {"name": "Daniel House Club", "merchant_id": "528306214", "customer_id": "8879181709", "ga4_id": "341449667"},
   {"name": "Revo", "merchant_id": "134557187", "customer_id": "4680780528", "ga4_id": "325627509"},
   {"name": "Taylor Toolworks", "merchant_id": "142439541", "customer_id": "1908446271", "ga4_id": "343877510"},
   {"name": "Simply Seattle", "merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"},
   {"name": "Weaver Livestock", "merchant_id": "125924953", "customer_id": "4247630085", "ga4_id": "316836036"},
   {"name": "Weaver Equine", "merchant_id": "571127580", "customer_id": "4247630085", "ga4_id": "316893385"},
   {"name": "Microscope.com", "merchant_id": "9032503", "customer_id": "1317845210", "ga4_id": "332946043"},
   # {"name": "Burts Powersports", ...}: dead site from MojoMotoSport, removed
   {"name": "LocalMonkey", "merchant_id": None, "customer_id": "1038901390", "ga4_id": None},
   {"name": "MyBinding", "merchant_id": "386771", "customer_id": "2153825540", "ga4_id": "320154992"},
]

# Filter clients - can be customized to process specific clients only
CLIENTS_LIST_FILTERED = CLIENTS_LIST  # Process all clients by default

# Date range will be determined dynamically for each client from available Google Ads data

# Configuration
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
STATE_FILE = OUTPUT_DIR / "allclients_batch_state.json"
ERROR_REPORT_DIR = OUTPUT_DIR / "batch_error_reports"
ERROR_REPORT_DIR.mkdir(exist_ok=True)

# Parallel processing settings
ENABLE_PARALLEL = False  # Set to True to enable parallel processing
MAX_WORKERS = 3  # Maximum parallel workers (to avoid API rate limits)

###############################################################################
# STATE MANAGEMENT (Resume Capability)
###############################################################################

def load_batch_state() -> Dict[str, Any]:
    """Load batch processing state from file."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_batch_state(state: Dict[str, Any]):
    """Save batch processing state to file."""
    try:
        with open(STATE_FILE, 'w') as f:
            json.dump(state, f, indent=2, default=str)
    except Exception as e:
        print(f"⚠️  Could not save batch state: {e}")

def clear_batch_state():
    """Clear batch processing state."""
    if STATE_FILE.exists():
        STATE_FILE.unlink()

def is_client_completed(client_name: str, state: Dict[str, Any]) -> bool:
    """Check if a client has been successfully processed.
    
    Verifies that:
    1. Client is in completed_clients list
    2. Results actually exist (Folder 3 and Folder 4 have output files)
    """
    completed = state.get('completed_clients', [])
    if client_name not in completed:
        return False
    
    # Verify results actually exist
    results_base = OUTPUT_DIR / "results" / client_name.replace(" ", "_")
    folder3_dir = results_base / "FOLDER3_ML"
    folder4_dir = results_base / "FOLDER4_ROI"
    
    # Check if at least one result file exists in each active folder
    folder3_has_files = folder3_dir.exists() and any(folder3_dir.glob("*_ML_Summary_*.txt"))
    folder4_has_files = folder4_dir.exists() and any(folder4_dir.glob("*_ROI_Summary_*.txt"))
    
    # Client is only truly completed if results exist
    return folder3_has_files and folder4_has_files

def mark_client_completed(client_name: str, state: Dict[str, Any], timestamp: str = None):
    """Mark a client as successfully completed."""
    if 'completed_clients' not in state:
        state['completed_clients'] = []
    if client_name not in state['completed_clients']:
        state['completed_clients'].append(client_name)
    if timestamp:
        if 'completion_times' not in state:
            state['completion_times'] = {}
        state['completion_times'][client_name] = timestamp

def mark_client_failed(client_name: str, state: Dict[str, Any], error: str, timestamp: str = None):
    """Mark a client as failed with error details."""
    if 'failed_clients' not in state:
        state['failed_clients'] = {}
    state['failed_clients'][client_name] = {
        'error': str(error),
        'timestamp': timestamp or datetime.now().isoformat()
    }

###############################################################################
# ERROR REPORTING
###############################################################################

def categorize_error(error: Exception) -> str:
    """Categorize an error for reporting."""
    error_str = str(error).lower()
    if any(keyword in error_str for keyword in ['api', 'token', 'oauth', 'authentication', '403', '401', '429']):
        return "API/Authentication Error"
    elif any(keyword in error_str for keyword in ['data', 'empty', 'missing', 'null', 'nan']):
        return "Data Issue"
    elif any(keyword in error_str for keyword in ['calculation', 'math', 'division', 'zero']):
        return "Calculation Error"
    elif any(keyword in error_str for keyword in ['network', 'timeout', 'connection', '503', '500']):
        return "Network/Server Error"
    else:
        return "Other Error"

def generate_error_report(results: List[Dict[str, Any]]) -> Path:
    """Generate detailed error report."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_file = ERROR_REPORT_DIR / f"batch_error_report_{timestamp}.txt"
    
    successful = [r for r in results if r.get('success', False)]
    failed = [r for r in results if not r.get('success', False)]
    
    # Categorize errors
    error_categories = defaultdict(list)
    for result in failed:
        error_type = categorize_error(result.get('error', Exception('Unknown')))
        error_categories[error_type].append(result)
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("=" * 100 + "\n")
        f.write("BATCH PROCESSING ERROR REPORT\n")
        f.write("=" * 100 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        # Summary
        f.write("SUMMARY\n")
        f.write("-" * 100 + "\n")
        f.write(f"Total Clients: {len(results)}\n")
        f.write(f"Successful: {len(successful)} ({len(successful)/len(results)*100:.1f}%)\n")
        f.write(f"Failed: {len(failed)} ({len(failed)/len(results)*100:.1f}%)\n\n")
        
        # Error breakdown by category
        f.write("ERROR BREAKDOWN BY CATEGORY\n")
        f.write("-" * 100 + "\n")
        for category, errors in sorted(error_categories.items()):
            f.write(f"{category}: {len(errors)} clients\n")
        f.write("\n")
        
        # Failed clients details
        if failed:
            f.write("FAILED CLIENTS DETAILS\n")
            f.write("-" * 100 + "\n")
            for result in failed:
                f.write(f"\nClient: {result.get('client_name', 'Unknown')}\n")
                f.write(f"Error Type: {categorize_error(result.get('error', Exception('Unknown')))}\n")
                f.write(f"Error Message: {str(result.get('error', 'Unknown error'))}\n")
                f.write(f"Timestamp: {result.get('timestamp', 'Unknown')}\n")
        
        # Successful clients
        if successful:
            f.write("\n\nSUCCESSFUL CLIENTS\n")
            f.write("-" * 100 + "\n")
            for result in successful:
                f.write(f"{result.get('client_name', 'Unknown')}\n")
    
    return report_file

###############################################################################
# MAIN PROCESSING FUNCTION
###############################################################################


def process_client(client_info: Dict[str, Optional[str]]) -> bool:
    """Process a single client through the full analysis pipeline.
    
    Args:
        client_info: Dictionary with keys: name, merchant_id, customer_id, ga4_id
        
    Returns:
        True if successful, False otherwise
    """
    client_name = client_info["name"]
    merchant_id = client_info.get("merchant_id")
    customer_id = client_info.get("customer_id")
    ga4_id = client_info.get("ga4_id")
    
    print("\n" + "=" * 80)
    print(f"PROCESSING CLIENT: {client_name}")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Merchant ID: {merchant_id}")
    print(f"Customer ID: {customer_id}")
    print(f"GA4 ID: {ga4_id}\n")
    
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
        
        # analysis_module.RESULTS_DIR = results_base / "FOLDER1_COS"  # Folder 1 - COMMENTED OUT
        # analysis_module.RESULTS_DIR_V2 = results_base / "FOLDER2_METADATA"  # Folder 2 - COMMENTED OUT
        analysis_module.RESULTS_DIR_V3 = results_base / "FOLDER3_ML"  # Folder 3 - ACTIVE
        analysis_module.RESULTS_DIR_V4 = results_base / "FOLDER4_ROI"  # Folder 4 - ACTIVE
        # analysis_module.RESULTS_DIR_V5 = results_base / "FOLDER5_ML_ROI_PREDICTION"  # Folder 5 - COMMENTED OUT
        # analysis_module.RESULTS_DIR_V6 = results_base / "FOLDER6_UNIFIED_PRODUCT_COMPARISON"  # Folder 6 - COMMENTED OUT
        
        # Create directories (only for active folders)
        for dir_path in [
                        # analysis_module.RESULTS_DIR,  # Folder 1 - COMMENTED OUT
                        # analysis_module.RESULTS_DIR_V2,  # Folder 2 - COMMENTED OUT
                        analysis_module.RESULTS_DIR_V3,  # Folder 3 - ACTIVE
                        analysis_module.RESULTS_DIR_V4,  # Folder 4 - ACTIVE
                        # analysis_module.RESULTS_DIR_V5,  # Folder 5 - COMMENTED OUT
                        # analysis_module.RESULTS_DIR_V6  # Folder 6 - COMMENTED OUT
                        ]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # Step 0: Determine date range from available GMC and Google Ads data
        print(f"STEP 0: Determining available date range from GMC and Google Ads data for {client_name}...")
        start_date = None
        end_date = None
        
        try:
            config = None
            access_token = None
            
            if customer_id:
                config = analysis_module.load_oauth_config()
                access_token = analysis_module.fetch_access_token(config)
            
            # Find the combined date range from both GMC and Google Ads
            start_date, end_date = analysis_module.find_combined_date_range(
                merchant_id,
                customer_id,
                config,
                access_token
            )
            # Data period = 1.5 years (548 days) - fixed
            data_period_days = 548  # 1.5 years
            print(f"  ✓ Using combined date range: {start_date:%Y-%m-%d} to {end_date:%Y-%m-%d} (1.5 years / {data_period_days} days)")
        except Exception as e:
            print(f"  ⚠️  Failed to determine date range: {e}")
            # Fallback to default range (1.5 years)
            from datetime import timedelta
            today = date.today()
            start_date = today - timedelta(days=548)  # 1.5 years
            end_date = today
            data_period_days = 548  # 1.5 years
            print(f"  ⚠️  Using fallback date range: {start_date:%Y-%m-%d} to {end_date:%Y-%m-%d}")
        print()
        
        # Step 1: Fetch GMC products (if merchant_id available)
        print(f"STEP 1: Fetching GMC products for {client_name}...")
        gmc_products_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_products_df = analysis_module.fetch_gmc_products()
                print(f"  ✓ Retrieved {len(gmc_products_df)} GMC products")
            except Exception as e:
                print(f"  ⚠️  GMC products fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC products")
        print()
        
        # Step 2: Fetch GMC product statuses (if merchant_id available)
        print(f"STEP 2: Fetching GMC product statuses for {client_name}...")
        gmc_statuses_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_statuses_df = analysis_module.fetch_gmc_productstatuses()
                print(f"  ✓ Retrieved {len(gmc_statuses_df)} GMC product statuses")
            except Exception as e:
                print(f"  ⚠️  GMC product statuses fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC product statuses")
        print()
        
        # Step 3: Fetch GMC inventory (if merchant_id available)
        print(f"STEP 3: Fetching GMC inventory for {client_name}...")
        gmc_inventory_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_inventory_df = analysis_module.fetch_gmc_inventory()
                print(f"  ✓ Retrieved {len(gmc_inventory_df)} GMC inventory records")
            except Exception as e:
                print(f"  ⚠️  GMC inventory fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC inventory")
        print()
        
        # Step 4: Fetch GMC regional inventory (if merchant_id available)
        print(f"STEP 4: Fetching GMC regional inventory for {client_name}...")
        gmc_regional_inventory_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_regional_inventory_df = analysis_module.fetch_gmc_regional_inventory()
                print(f"  ✓ Retrieved {len(gmc_regional_inventory_df)} GMC regional inventory records")
            except Exception as e:
                print(f"  ⚠️  GMC regional inventory fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC regional inventory")
        print()
        
        # Step 5: Fetch GMC local inventory (if merchant_id available)
        print(f"STEP 5: Fetching GMC local inventory for {client_name}...")
        gmc_local_inventory_df = pd.DataFrame()
        if merchant_id:
            try:
                gmc_local_inventory_df = analysis_module.fetch_gmc_local_inventory()
                print(f"  ✓ Retrieved {len(gmc_local_inventory_df)} GMC local inventory records")
            except Exception as e:
                print(f"  ⚠️  GMC local inventory fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC local inventory")
        print()
        
        # Step 6: Fetch GMC reports (if merchant_id available)
        print(f"STEP 6: Fetching GMC reports for {client_name}...")
        gmc_reports = {}
        if merchant_id:
            try:
                gmc_reports = analysis_module.fetch_gmc_reports(start_date, end_date)
                print(f"  ✓ Retrieved {len(gmc_reports)} GMC report types")
            except Exception as e:
                print(f"  ⚠️  GMC reports fetch failed: {e}")
        else:
            print("  ⚠️  No merchant_id - skipping GMC reports")
        print()
        
        # Step 7: Load Google Ads configuration
        print(f"STEP 7: Loading Google Ads configuration for {client_name}...")
        config = None
        access_token = None
        if customer_id:
            try:
                config = analysis_module.load_oauth_config()
                access_token = analysis_module.fetch_access_token(config)
                print("  ✓ Google Ads access token obtained")
            except Exception as e:
                print(f"  ✗ ERROR: Failed to load Google Ads configuration: {e}")
                raise
        else:
            print("  ⚠️  No customer_id - skipping Google Ads configuration")
        print()
        
        # Step 8: Fetch Google Ads data (if customer_id available)
        print(f"STEP 8: Fetching Google Ads shopping performance data for {client_name}...")
        googleads_df = pd.DataFrame()
        if customer_id and config and access_token:
            try:
                googleads_df = analysis_module.fetch_google_ads_shopping_performance(
                    customer_id, config, access_token, start_date, end_date
                )
                print(f"  ✓ Retrieved {len(googleads_df)} Google Ads rows")
            except Exception as e:
                print(f"  ⚠️  Google Ads fetch failed: {e}")
        else:
            print("  ⚠️  No customer_id or config - skipping Google Ads data")
        print()
        
        # Step 9: Fetch GA4 data (if ga4_id available)
        print(f"STEP 9: Fetching GA4 product data for {client_name}...")
        ga4_df = pd.DataFrame()
        if ga4_id and analysis_module.GA4_AVAILABLE:
            try:
                from google.api_core import exceptions as api_exceptions
                ga4_client = analysis_module.ga4_authenticate()
                if ga4_client:
                    ga4_df = analysis_module.fetch_ga4_product_data(
                        ga4_id, ga4_client, start_date, end_date
                    )
                    print(f"  ✓ Retrieved {len(ga4_df)} GA4 rows")
            except Exception as e:
                print(f"  ⚠️  GA4 fetch failed: {e}")
        else:
            if not ga4_id:
                print("  ⚠️  No GA4 ID - skipping GA4 data")
            else:
                print("  ⚠️  GA4 not available - skipping GA4 data")
        print()
        
        # Step 10: Join all data
        print(f"STEP 10: Joining GMC products with Google Ads data for {client_name}...")
        joined_df = pd.DataFrame()
        try:
            # Check for empty DataFrames before joining
            if googleads_df.empty:
                print("  ⚠️  WARNING: Google Ads DataFrame is empty - join may produce empty results")
            if gmc_products_df.empty:
                print("  ⚠️  WARNING: GMC products DataFrame is empty - join may have limited product metadata")
            
            joined_df = analysis_module.join_gmc_googleads_with_ga4(
                gmc_products_df,
                gmc_statuses_df,
                gmc_inventory_df,
                gmc_regional_inventory_df,
                gmc_local_inventory_df,
                gmc_reports,
                googleads_df,
                ga4_df,
                start_date,
                end_date,
            )
            
            if joined_df.empty:
                print("  ⚠️  WARNING: Joined DataFrame is empty - analysis functions may skip processing")
            else:
                print(f"  ✓ Joined data: {len(joined_df)} rows")
        except Exception as e:
            print(f"  ✗ ERROR: Join failed: {e}")
            raise
        print()
        
        # Step 10.5: Generate Exploratory Data Analysis (EDA) Report
        print(f"STEP 10.5: Generating Exploratory Data Analysis (EDA) Report for {client_name}...")
        try:
            if joined_df.empty:
                print("  ⚠️  WARNING: Joined DataFrame is empty - cannot generate EDA report")
            elif hasattr(analysis_module, 'generate_eda_report'):
                analysis_module.generate_eda_report(joined_df)
                print("  ✓ EDA Report completed")
            else:
                print("  ⚠️  generate_eda_report function not found - skipping")
        except Exception as e:
            print(f"  ⚠️  EDA Report generation failed: {e}")
            import traceback
            traceback.print_exc()
        print()
        
        # # Step 11: Run COS Analysis (Folder 1) - COMMENTED OUT
        # print(f"STEP 11: Running COS Analysis (Folder 1) for {client_name}...")
        # try:
        #     if joined_df.empty:
        #         print("  ⚠️  WARNING: Joined DataFrame is empty - COS analysis will be skipped")
        #     elif hasattr(analysis_module, 'run_cos_analysis'):
        #         analysis_module.run_cos_analysis(joined_df, googleads_df, data_period_days)
        #         print("  ✓ COS Analysis completed")
        #     else:
        #         print("  ⚠️  run_cos_analysis function not found - skipping")
        # except Exception as e:
        #     print(f"  ⚠️  COS Analysis failed: {e}")
        #     import traceback
        #     traceback.print_exc()
        # print()
        
        # # Step 12: Run Metadata Analysis (Folder 2) - COMMENTED OUT
        # print(f"STEP 12: Running Metadata Analysis (Folder 2) for {client_name}...")
        # try:
        #     if joined_df.empty:
        #         print("  ⚠️  WARNING: Joined DataFrame is empty - Metadata analysis will be skipped")
        #     elif hasattr(analysis_module, 'run_metadata_analysis'):
        #         analysis_module.run_metadata_analysis(joined_df, googleads_df)
        #         print("  ✓ Metadata Analysis completed")
        #     else:
        #         print("  ⚠️  run_metadata_analysis function not found - skipping")
        # except Exception as e:
        #     print(f"  ⚠️  Metadata Analysis failed: {e}")
        #     import traceback
        #     traceback.print_exc()
        # print()
        
        # Step 13: Run ML Analysis (Folder 3)
        print(f"STEP 13: Running ML Analysis (Folder 3) for {client_name}...")
        try:
            if joined_df.empty:
                print("  ⚠️  WARNING: Joined DataFrame is empty - ML analysis will be skipped")
            elif hasattr(analysis_module, 'run_ml_analysis'):
                analysis_module.run_ml_analysis(joined_df, googleads_df)
                print("  ✓ ML Analysis completed")
            else:
                print("  ⚠️  run_ml_analysis function not found - skipping")
        except Exception as e:
            print(f"  ⚠️  ML Analysis failed: {e}")
            import traceback
            traceback.print_exc()
        print()
        
        # Step 14: Run ROI Analysis (Folder 4)
        print(f"STEP 14: Running ROI Analysis (Folder 4) for {client_name}...")
        try:
            if joined_df.empty:
                print("  ⚠️  WARNING: Joined DataFrame is empty - ROI analysis will be skipped")
            elif hasattr(analysis_module, 'run_roi_analysis'):
                analysis_module.run_roi_analysis(joined_df, googleads_df, data_period_days)
                print("  ✓ ROI Analysis completed")
            else:
                print("  ⚠️  run_roi_analysis function not found - skipping")
        except Exception as e:
            print(f"  ⚠️  ROI Analysis failed: {e}")
            import traceback
            traceback.print_exc()
        print()
        
        # # Step 15: Run ML-Based Prediction Analysis (Folder 5) - COMMENTED OUT
        # print(f"STEP 15: Running ML-Based Prediction Analysis (Folder 5) for {client_name}...")
        # try:
        #     if joined_df.empty:
        #         print("  ⚠️  WARNING: Joined DataFrame is empty - ML prediction analysis will be skipped")
        #     elif hasattr(analysis_module, 'run_ml_roi_prediction_analysis'):
        #         analysis_module.run_ml_roi_prediction_analysis(joined_df, googleads_df, data_period_days)
        #         print("  ✓ ML Prediction Analysis completed")
        #     else:
        #         print("  ⚠️  run_ml_roi_prediction_analysis function not found - skipping")
        # except Exception as e:
        #     print(f"  ⚠️  ML Prediction Analysis failed: {e}")
        #     import traceback
        #     traceback.print_exc()
        
        # # Step 16: Run Unified Product Comparison Analysis (Folder 6) - COMMENTED OUT
        # print(f"STEP 16: Running Unified Product Comparison Analysis (Folder 6) for {client_name}...")
        # try:
        #     if hasattr(analysis_module, 'run_unified_product_comparison'):
        #         analysis_module.run_unified_product_comparison()
        #         print("  ✓ Unified Product Comparison Analysis completed")
        #     else:
        #         print("  ⚠️  run_unified_product_comparison function not found - skipping")
        # except Exception as e:
        #     print(f"  ⚠️  Unified Product Comparison Analysis failed: {e}")
        #     import traceback
        #     traceback.print_exc()
        print()
        
        print("=" * 80)
        print(f"✓ SUCCESS: {client_name} processing completed")
        print("=" * 80)
        print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        return True
        
    except Exception as e:
        print("\n" + "=" * 80)
        print(f"✗ ERROR: {client_name} processing failed")
        print("=" * 80)
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        print(f"Continuing to next client...\n")
        return False


def process_client_with_tracking(client_info: Dict[str, Optional[str]], state: Dict[str, Any], 
                                  force_reprocess: bool = False) -> Dict[str, Any]:
    """Process a client with tracking and error handling.
    
    Returns:
        Dict with 'success', 'client_name', 'error', 'timestamp'
    """
    client_name = client_info["name"]
    timestamp = datetime.now().isoformat()
    
    # Check if already completed (unless force reprocess)
    if not force_reprocess and is_client_completed(client_name, state):
        print(f"  ⏭️  Skipping {client_name} (already completed)")
        return {
            'success': True,
            'client_name': client_name,
            'skipped': True,
            'timestamp': timestamp
        }
    
    start_time = time.time()
    try:
        success = process_client(client_info)
        elapsed = time.time() - start_time
        
        if success:
            mark_client_completed(client_name, state, timestamp)
            save_batch_state(state)
            return {
                'success': True,
                'client_name': client_name,
                'elapsed_time': elapsed,
                'timestamp': timestamp
            }
        else:
            error = Exception("Process returned False")
            mark_client_failed(client_name, state, error, timestamp)
            save_batch_state(state)
            return {
                'success': False,
                'client_name': client_name,
                'error': error,
                'elapsed_time': elapsed,
                'timestamp': timestamp
            }
    except Exception as e:
        elapsed = time.time() - start_time
        mark_client_failed(client_name, state, e, timestamp)
        save_batch_state(state)
        return {
            'success': False,
            'client_name': client_name,
            'error': e,
            'elapsed_time': elapsed,
            'timestamp': timestamp
        }

def main():
    """Main function to process all clients with enhanced features."""
    print("\n" + "=" * 80)
    print("ALL CLIENTS - GMC + GOOGLE ADS JOINED ANALYSIS PIPELINE")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Load batch state for resume capability
    state = load_batch_state()
    if state.get('completed_clients'):
        print(f"📋 Resume Mode: {len(state['completed_clients'])} clients already completed")
        print(f"   Completed: {', '.join(state['completed_clients'][:5])}")
        if len(state['completed_clients']) > 5:
            print(f"   ... and {len(state['completed_clients']) - 5} more")
    
    # Filter out already completed clients (verify results exist)
    clients_to_process = CLIENTS_LIST_FILTERED.copy()
    if state.get('completed_clients'):
        # Only skip clients that are both in state AND have actual results
        clients_to_process = [c for c in clients_to_process 
                             if not is_client_completed(c['name'], state)]
    
    total_clients = len(CLIENTS_LIST_FILTERED)
    remaining_clients = len(clients_to_process)
    
    print(f"Total Clients: {total_clients}")
    print(f"Remaining to Process: {remaining_clients}")
    print(f"Parallel Processing: {'Enabled' if ENABLE_PARALLEL and PARALLEL_AVAILABLE else 'Disabled'}")
    print("Date Range: Will be determined dynamically for each client (last 1.5 years)\n")
    
    if remaining_clients == 0:
        print("✅ All clients already completed!")
        print("   To reprocess, clear the state file or modify the code.")
        return
    
    start_time = time.time()
    results = []
    
    # Initialize batch state if needed
    if 'start_time' not in state:
        state['start_time'] = datetime.now().isoformat()
        state['completed_clients'] = state.get('completed_clients', [])
        state['failed_clients'] = state.get('failed_clients', {})
        save_batch_state(state)
    
    # Process clients
    if ENABLE_PARALLEL and PARALLEL_AVAILABLE and remaining_clients > 1:
        # Parallel processing mode
        print(f"🚀 Processing {remaining_clients} clients in parallel (max {MAX_WORKERS} workers)...\n")
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit all tasks
            future_to_client = {
                executor.submit(process_client_with_tracking, client_info, state): client_info
                for client_info in clients_to_process
            }
            
            # Process with progress bar
            with tqdm(total=remaining_clients, desc="Processing clients", disable=not TQDM_AVAILABLE) as pbar:
                for future in as_completed(future_to_client):
                    result = future.result()
                    results.append(result)
                    pbar.update(1)
                    
                    # Update progress description
                    success_count = sum(1 for r in results if r.get('success'))
                    pbar.set_description(f"Processing ({success_count}/{len(results)} successful)")
    else:
        # Sequential processing with progress tracking
        print(f"📊 Processing {remaining_clients} clients sequentially...\n")
        
        with tqdm(total=remaining_clients, desc="Processing clients", disable=not TQDM_AVAILABLE) as pbar:
            for i, client_info in enumerate(clients_to_process, 1):
                client_name = client_info["name"]
                pbar.set_description(f"Processing {client_name}")
                
                result = process_client_with_tracking(client_info, state)
                results.append(result)
                pbar.update(1)
                
                # Update description with progress
                success_count = sum(1 for r in results if r.get('success'))
                elapsed_total = time.time() - start_time
                avg_time = elapsed_total / len(results) if results else 0
                remaining = remaining_clients - len(results)
                eta = avg_time * remaining if remaining > 0 else 0
                
                pbar.set_description(
                    f"Processing ({success_count}/{len(results)} successful, "
                    f"ETA: {timedelta(seconds=int(eta))})"
                )
    
    # Calculate final statistics
    total_elapsed = time.time() - start_time
    successful = [r for r in results if r.get('success', False)]
    failed = [r for r in results if not r.get('success', False)]
    
    # Generate error report
    all_results = results.copy()
    if state.get('failed_clients'):
        # Add previously failed clients to report
        for client_name, error_info in state['failed_clients'].items():
            all_results.append({
                'success': False,
                'client_name': client_name,
                'error': Exception(error_info.get('error', 'Unknown')),
                'timestamp': error_info.get('timestamp')
            })
    
    error_report_path = generate_error_report(all_results)
    
    # Final summary
    print("\n" + "=" * 80)
    print("ALL CLIENTS PROCESSING COMPLETE")
    print("=" * 80)
    print(f"Total Clients: {total_clients}")
    print(f"Processed This Run: {remaining_clients}")
    print(f"Successful: {len(successful)} ({len(successful)/len(results)*100:.1f}% of this run)")
    print(f"Failed: {len(failed)} ({len(failed)/len(results)*100:.1f}% of this run)")
    print(f"Total Elapsed Time: {timedelta(seconds=int(total_elapsed))}")
    if results:
        avg_time = sum(r.get('elapsed_time', 0) for r in results) / len(results)
        print(f"Average Time per Client: {timedelta(seconds=int(avg_time))}")
    print(f"\nError Report: {error_report_path}")
    print(f"Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)
    
    # Save final state
    state['last_run'] = datetime.now().isoformat()
    state['last_run_results'] = {
        'successful': len(successful),
        'failed': len(failed),
        'total_elapsed': total_elapsed
    }
    save_batch_state(state)


if __name__ == "__main__":
    main()

