##############################################################################
# BATCH UNIFIED PRODUCT-BASED CATALOG PIPELINE - ALL CLIENTS
# Runs the unified pipeline (Split + GA4 Monitoring + Google Ads Monitoring) 
# for all clients with GA4 IDs and/or Google Ads account IDs
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
from pathlib import Path
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
    FilterExpression,
    Filter,
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import json
import urllib.request
import urllib.parse
import yaml
from collections import defaultdict

# Try to import optional utilities
try:
    import seasonality_utils as seasonality
except ImportError:
    seasonality = None

try:
    from slack_utils import send_slack_update
except ImportError:
    send_slack_update = None

##############################################################################
# CLIENT LISTS
##############################################################################

# Google Ads Account IDs
GOOGLE_ADS_CLIENTS = [
    {"name": "123Inkjets.com", "google_account_id": "2601934797"},
    {"name": "Adventure Wagon", "google_account_id": "8049072258"},
    {"name": "BaseballMonkey", "google_account_id": "8050129282"},
    {"name": "Burts Powersports", "google_account_id": "8178348435"},
    {"name": "Chantelle US", "google_account_id": "7815676732"},
    {"name": "Daniel House Club", "google_account_id": "8879181709"},
    {"name": "Dungarees", "google_account_id": "7768735979"},
    {"name": "GoalieMonkey", "google_account_id": "6278923025"},
    {"name": "Grovemade", "google_account_id": "7628371067"},
    {"name": "HockeyMonkey", "google_account_id": "8349021709"},
    {"name": "HockeyMonkey CA", "google_account_id": "7378211911"},
    {"name": "LacrosseMonkey", "google_account_id": "8730313021"},
    {"name": "LocalMonkey", "google_account_id": "1038901390"},
    {"name": "MojoMotoSport", "google_account_id": "4627964051"},
    {"name": "orchardvalleysupply.com", "google_account_id": "4656339546"},
    {"name": "People's Choice Beef Jerky", "google_account_id": "9100328406"},
    {"name": "QuickShipToner.com", "google_account_id": "8793810935"},
    {"name": "Revo", "google_account_id": "4680780528"},
    {"name": "RoyalSwimmingPools.com", "google_account_id": "9744442392"},
    {"name": "ScaffoldMart", "google_account_id": "3672071092"},
    {"name": "Skid Steer Solutions", "google_account_id": "5299282160"},
    {"name": "TackleDirect", "google_account_id": "2535347594"},
    {"name": "Taylor Toolworks", "google_account_id": "1908446271"},
    {"name": "Simply Seattle", "google_account_id": "2230355745"},
    {"name": "Weaver Leather Supply", "google_account_id": "4247630085"},
    {"name": "Weaver Livestock", "google_account_id": "4247630085"},
    {"name": "Weaver Equine", "google_account_id": "4247630085"},
    {"name": "Outdoor Research", "google_account_id": "3071397038"},
    {"name": "Microscope.com", "google_account_id": "1317845210"}
]

# GA4 Property IDs
GA4_CLIENTS = [
    {"name": "HockeyMonkey", "ga4": "338496321"},
    {"name": "GoalieMonkey", "ga4": "314709220"},
    {"name": "BaseballMonkey", "ga4": "314681190"},
    {"name": "LacrosseMonkey", "ga4": "314664061"},
    {"name": "HockeyMonkey CA", "ga4": "314721579"},
    {"name": "Dungarees", "ga4": "321286219"},
    {"name": "TackleDirect", "ga4": "306388981"},
    {"name": "Outdoor Research", "ga4": "359642707"},
    {"name": "RoyalSwimmingPools.com", "ga4": "333681847"},
    {"name": "Skid Steer Solutions", "ga4": "347386050"},
    {"name": "MojoMotoSport", "ga4": "385380170"},
    {"name": "Grovemade", "ga4": "316843262"},
    {"name": "People's Choice Beef Jerky", "ga4": "320579204"},
    {"name": "Weaver Leather Supply", "ga4": "316832699"},
    {"name": "123Inkjets.com", "ga4": "375678135"},
    {"name": "QuickShipToner.com", "ga4": "376174326"},
    {"name": "orchardvalleysupply.com", "ga4": "312463414"},
    {"name": "Chantelle US", "ga4": "330975747"},
    {"name": "Adventure Wagon", "ga4": "336199735"},
    {"name": "ScaffoldMart", "ga4": "378355568"},
    {"name": "Daniel House Club", "ga4": "341449667"},
    {"name": "Revo", "ga4": "325627509"},
    {"name": "Taylor Toolworks", "ga4": "343877510"},
    {"name": "Kangol", "ga4": "330702011"},
    {"name": "Simply Seattle", "ga4": "314888812"},
    {"name": "Weaver Livestock", "ga4": "316836036"},
    {"name": "Weaver Equine", "ga4": "316893385"},
    {"name": "Microscope.com", "ga4": "332946043"}
]

# Merge client lists
CLIENTS = {}
for client in GOOGLE_ADS_CLIENTS:
    name = client["name"]
    if name not in CLIENTS:
        CLIENTS[name] = {"name": name}
    CLIENTS[name]["google_account_id"] = client["google_account_id"]

for client in GA4_CLIENTS:
    name = client["name"]
    if name not in CLIENTS:
        CLIENTS[name] = {"name": name}
    CLIENTS[name]["ga4"] = client["ga4"]

# Convert to list (only clients with at least GA4 ID)
CLIENTS_LIST = [v for v in CLIENTS.values() if "ga4" in v]

##############################################################################
# IMPORT UNIFIED PIPELINE FUNCTIONS
# We'll import the logic from ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py
# by reading it and adapting it for batch processing
##############################################################################

# Import all functions from the unified script
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# We'll use exec to load the unified script's functions
# But first, let's create a wrapper that processes a single client

def process_client(client_info, ga4_client, client_num=0):
    """
    Process a single client through the unified pipeline.
    Directly executes the unified script logic with proper error handling.
    """
    from google.api_core import exceptions as api_exceptions
    
    client_name = client_info["name"]
    ga4id = client_info.get("ga4")
    google_account_id = client_info.get("google_account_id")
    
    print("\n" + "="*100)
    print(f"CLIENT: {client_name}")
    print("="*100)
    
    # Check prerequisites
    if not ga4id:
        print(f"⚠️  SKIPPING: {client_name} - No GA4 Property ID configured\n")
        return False
    
    print(f"GA4 Property ID: {ga4id}")
    if google_account_id:
        print(f"Google Ads Account ID: {google_account_id}")
    else:
        print(f"Google Ads Account ID: Not configured (GA4 only)")
    print()
    
    # Set up client-specific directories
    client_slug = client_name.replace(' ', '_').replace('.', '').replace('-', '_').upper()
    output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
    client_dir = os.path.join(output_dir, f"{client_slug}_report")
    csvs_dir = os.path.join(client_dir, "csvs")
    reports_dir = os.path.join(client_dir, "reports")
    plots_dir = os.path.join(client_dir, "plots")
    product_lists_dir = os.path.join(client_dir, "product_lists")
    
    for directory in [csvs_dir, reports_dir, plots_dir, product_lists_dir]:
        os.makedirs(directory, exist_ok=True)
    
    # Set up date ranges (same for all clients)
    end_date = date(2024, 10, 28) - timedelta(days=1)
    start_date = end_date - relativedelta(months=6)
    split_point = end_date - relativedelta(months=3)
    baseline_start_date = start_date
    baseline_end_date = split_point - timedelta(days=1)
    test_start_date = split_point
    test_end_date = end_date
    test_name = "Product-Based Catalog Split"
    
    try:
        # Import the unified script module
        import importlib.util
        import sys
        unified_script_path = os.path.join(os.path.dirname(__file__), "ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py")
        
        if not os.path.exists(unified_script_path):
            print(f"✗ ERROR: Unified script not found at {unified_script_path}\n")
            return False
        
        # Load the unified script as a module
        # Use a unique module name for each client to avoid caching issues
        module_name = f"unified_pipeline_{client_slug}_{client_num}"
        spec = importlib.util.spec_from_file_location(module_name, unified_script_path)
        
        # IMPORTANT: Remove from sys.modules if it exists to force fresh load
        if module_name in sys.modules:
            del sys.modules[module_name]
        
        unified_module = importlib.util.module_from_spec(spec)
        
        # Suppress print statements temporarily by redirecting stdout during module load
        import io
        from contextlib import redirect_stdout
        f = io.StringIO()
        
        # Execute the unified script (loads the module) while capturing output
        with redirect_stdout(f):
            spec.loader.exec_module(unified_module)
        
        # Patch the unified module's globals IMMEDIATELY AFTER loading
        # CRITICAL: All these globals are used by the functions, so they must be patched
        unified_module.client_name = client_name
        unified_module.client_slug = client_slug  # For filenames - CRITICAL for filenames!
        unified_module.ga4id = ga4id
        # Ensure google_account_id and customer_id are properly set
        # google_account_id can be None, empty string, or a valid ID string
        # CRITICAL: customer_id is used in fetch_google_ads_data_custom_api, so it must be set correctly
        unified_module.ga_account_id = str(google_account_id) if google_account_id else ""
        unified_module.customer_id = str(google_account_id) if google_account_id else ""
        
        # Debug: Verify the patch was applied correctly
        if google_account_id:
            print(f"  DEBUG: Patched unified_module.ga_account_id = {unified_module.ga_account_id}")
            print(f"  DEBUG: Patched unified_module.customer_id = {unified_module.customer_id}\n")
        unified_module.csvs_dir = csvs_dir
        unified_module.reports_dir = reports_dir
        unified_module.plots_dir = plots_dir
        unified_module.product_lists_dir = product_lists_dir
        unified_module.output_dir = output_dir  # Base output directory
        unified_module.royalpoools_dir = os.path.dirname(csvs_dir)  # Client-specific directory
        unified_module.end_date = end_date
        unified_module.start_date = start_date
        unified_module.baseline_start_date = baseline_start_date
        unified_module.baseline_end_date = baseline_end_date
        unified_module.test_start_date = test_start_date
        unified_module.test_end_date = test_end_date
        unified_module.test_name = test_name
        unified_module.script_start_time = datetime.now()  # Override script start time
        
        # Patch ga4_authenticate to return the pre-authenticated client
        # This must be patched BEFORE calling main() since main() calls ga4_authenticate()
        def patched_ga4_authenticate():
            return ga4_client
        unified_module.ga4_authenticate = patched_ga4_authenticate
        
        # Wrap the main execution in try-except to catch permission errors
        # Call main() directly - it will handle all three parts internally, including Slack
        try:
            # Call the unified script's main() function
            # It will use the patched ga4_authenticate() and the patched global variables
            # main() already handles Slack notifications internally using the patched client_name
            unified_module.main()
            
            print(f"✓ {client_name} COMPLETED successfully!\n")
            return True
            
        except api_exceptions.PermissionDenied as perm_e:
            print(f"✗ PERMISSION DENIED: {client_name}")
            print(f"  Error: User does not have sufficient permissions for GA4 Property ID {ga4id}")
            print(f"  Details: {str(perm_e)[:200]}\n")
            return False
        except Exception as e:
            error_msg = str(e)
            if "PERMISSION_DENIED" in error_msg or "PermissionDenied" in str(type(e).__name__):
                print(f"✗ PERMISSION DENIED: {client_name}")
                print(f"  Error: User does not have sufficient permissions for GA4 Property ID {ga4id}")
                print(f"  Details: {error_msg[:200]}\n")
                return False
            else:
                # Re-raise other exceptions
                raise
                    
    except Exception as e:
        print(f"\n✗ ERROR processing {client_name}: {str(e)[:200]}\n")
        import traceback
        traceback.print_exc()
        return False


##############################################################################
# MAIN EXECUTION
##############################################################################

def main():
    """Run the unified pipeline for all clients"""
    overall_start = datetime.now()
    
    print("\n" + "="*100)
    print("UNIFIED PRODUCT PIPELINE BATCH - ALL CLIENTS")
    print("="*100)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(CLIENTS_LIST)}")
    print("="*100 + "\n")
    
    # Authenticate with GA4 (once for all clients)
    print("Authenticating with GA4 API...")
    try:
        ga4_client = ga4_authenticate()
        print("✓ Authentication successful\n")
    except Exception as e:
        print(f"✗ Authentication failed: {e}\n")
        return
    
    # Process each client
    successful = []
    failed = []
    skipped = []
    
    for idx, client_info in enumerate(CLIENTS_LIST, 1):
        client_name = client_info["name"]
        has_ga4 = "ga4" in client_info
        has_ads = "google_account_id" in client_info
        
        print(f"\n{'='*100}")
        print(f"CLIENT {idx}/{len(CLIENTS_LIST)} ({idx/len(CLIENTS_LIST)*100:.1f}% COMPLETE)")
        print(f"PROCESSING: {client_name}")
        print(f"{'='*100}")
        
        if not has_ga4:
            print(f"⚠️  SKIPPING: {client_name} - No GA4 Property ID configured\n")
            skipped.append(client_name)
            continue
        
        if not has_ads:
            print(f"⚠️  NOTE: {client_name} - No Google Ads Account ID configured (GA4 only)\n")
        
        client_start = datetime.now()
        
        try:
            # Pass idx to process_client so it can use it for unique module names
            success = process_client(client_info, ga4_client, idx)
            if success:
                successful.append(client_name)
            else:
                failed.append(client_name)
        except Exception as e:
            print(f"✗ ERROR: {e}\n")
            failed.append(client_name)
        
        client_elapsed = (datetime.now() - client_start).total_seconds()
        print(f"  Time taken: {client_elapsed:.1f}s\n")
    
    # Summary
    overall_elapsed = (datetime.now() - overall_start).total_seconds() / 60
    
    print("\n" + "="*100)
    print("BATCH COMPLETE")
    print("="*100)
    print(f"Total time: {overall_elapsed:.1f} minutes")
    print(f"Successful: {len(successful)}/{len(CLIENTS_LIST)}")
    print(f"Failed: {len(failed)}/{len(CLIENTS_LIST)}")
    print(f"Skipped: {len(skipped)}/{len(CLIENTS_LIST)}")
    
    if successful:
        print(f"\nSuccessful clients:")
        for name in successful:
            print(f"  ✓ {name}")
    
    if failed:
        print(f"\nFailed clients:")
        for name in failed:
            print(f"  ✗ {name}")
    
    if skipped:
        print(f"\nSkipped clients:")
        for name in skipped:
            print(f"  ⚠️  {name}")
    
    print()


##############################################################################
# GA4 AUTHENTICATION (from unified script)
##############################################################################

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    token_path = os.path.join(os.path.dirname(__file__), 'token_ga4.pickle')
    credentials_path = os.path.join(os.path.dirname(__file__), 'credentials.json')
    
    if os.path.exists(token_path):
        with open(token_path, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(credentials_path):
                raise FileNotFoundError(f"credentials.json not found at {credentials_path}")
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)


if __name__ == "__main__":
    main()

