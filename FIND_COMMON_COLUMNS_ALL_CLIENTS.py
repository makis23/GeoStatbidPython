##############################################################################
# FIND COMMON GA4 COLUMNS ACROSS ALL CLIENTS
# Tests all dimensions/metrics for all clients and finds common columns
# that are available AND contain data (no NAs/empty) for ALL clients
##############################################################################

import pandas as pd
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import os
import json
from collections import defaultdict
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
# CLIENT LIST - 28 GA4 CLIENTS
##############################################################################

CLIENTS = [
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

##############################################################################
# AUTHENTICATION FUNCTION
##############################################################################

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

##############################################################################
# TEST COLUMN FOR DATA AVAILABILITY
##############################################################################

def test_dimension_has_data(client, property_id, dimension_name, date_range):
    """Test if a dimension returns actual data (not empty/NA)"""
    try:
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name=dimension_name)
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased")
            ],
            date_ranges=[date_range],
            limit=100
        )
        
        response = client.run_report(request)
        
        # Check if we got rows with actual data
        if len(response.rows) == 0:
            return False, "No rows returned"
        
        # Check if dimension values are not empty/NA
        has_data = False
        for row in response.rows:
            dim_value = row.dimension_values[1].value  # Second dimension (the one we're testing)
            if dim_value and dim_value.strip() and dim_value != "(not set)" and dim_value != "(not provided)":
                # Also check if metrics have values
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                purchases = float(row.metric_values[1].value) if row.metric_values[1].value else 0
                if revenue > 0 or purchases > 0:
                    has_data = True
                    break
        
        if not has_data:
            return False, "All values are empty/NA or metrics are zero"
        
        return True, f"{len(response.rows)} rows with data"
        
    except Exception as e:
        error_msg = str(e)
        # Check for common error types
        if "INVALID_DIMENSION" in error_msg or "dimension" in error_msg.lower():
            return False, f"Invalid dimension: {error_msg[:100]}"
        elif "INVALID_METRIC" in error_msg or "metric" in error_msg.lower():
            return False, f"Invalid metric: {error_msg[:100]}"
        else:
            return False, f"Error: {error_msg[:100]}"

def test_metric_has_data(client, property_id, metric_name, date_range):
    """Test if a metric returns actual data (not empty/zero/NA)"""
    try:
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[
                Dimension(name="date")
            ],
            metrics=[
                Metric(name=metric_name)
            ],
            date_ranges=[date_range],
            limit=100
        )
        
        response = client.run_report(request)
        
        # Check if we got rows
        if len(response.rows) == 0:
            return False, "No rows returned"
        
        # Check if metric has non-zero values
        has_data = False
        total_value = 0
        for row in response.rows:
            metric_value = row.metric_values[0].value
            if metric_value:
                try:
                    value = float(metric_value)
                    if value > 0:
                        has_data = True
                        total_value += value
                except:
                    pass
        
        if not has_data:
            return False, "All values are zero/empty"
        
        return True, f"{len(response.rows)} rows, total={total_value}"
        
    except Exception as e:
        error_msg = str(e)
        if "INVALID_METRIC" in error_msg or "metric" in error_msg.lower():
            return False, f"Invalid metric: {error_msg[:100]}"
        else:
            return False, f"Error: {error_msg[:100]}"

##############################################################################
# MAIN PROCESSING
##############################################################################

print("\n" + "="*80)
print("FINDING COMMON GA4 COLUMNS ACROSS ALL CLIENTS")
print("="*80)
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
print(f"Testing {len(CLIENTS)} clients...\n")

# Authenticate
print("STEP 1: Authenticating with GA4...")
try:
    client = ga4_authenticate()
    print("  ✓ Authentication successful\n")
except Exception as e:
    print(f"  ❌ Authentication failed: {e}\n")
    exit(1)

# Date range for testing (last 90 days)
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=90)
date_range = DateRange(
    start_date=start_date.strftime("%Y-%m-%d"),
    end_date=end_date.strftime("%Y-%m-%d")
)

print(f"STEP 2: Using date range: {start_date} to {end_date}\n")

# Step 1: Get all dimensions/metrics from first client (Revo as reference)
print("STEP 3: Fetching all available dimensions and metrics from metadata API...")
print("  Using Revo (325627509) as reference for column list\n")

reference_client = CLIENTS[21]  # Revo
all_dimensions = []
all_metrics = []

try:
    metadata = client.get_metadata(name=f"properties/{reference_client['ga4']}/metadata")
    
    for dimension in metadata.dimensions:
        all_dimensions.append({
            "name": dimension.api_name,
            "ui_name": dimension.ui_name,
            "description": dimension.description,
            "category": dimension.category
        })
    
    for metric in metadata.metrics:
        all_metrics.append({
            "name": metric.api_name,
            "ui_name": metric.ui_name,
            "description": metric.description,
            "type": metric.type_.name if hasattr(metric.type_, 'name') else str(metric.type_),
            "category": metric.category
        })
    
    print(f"  ✓ Found {len(all_dimensions)} dimensions")
    print(f"  ✓ Found {len(all_metrics)} metrics\n")
    
except Exception as e:
    print(f"  ❌ Failed to fetch metadata: {e}\n")
    exit(1)

# Step 2: Test each column for each client
print("STEP 4: Testing columns for data availability across all clients...")
print("  This may take a while (testing all dimensions/metrics for all clients)...\n")
print("  Estimated time: ~2-4 hours for full scan\n")

# Track results per client
client_results = {}
for client_info in CLIENTS:
    client_results[client_info['name']] = {
        'dimensions': {},
        'metrics': {},
        'errors': []
    }

# Test dimensions
print("Testing DIMENSIONS...")
print(f"  Total dimensions to test: {len(all_dimensions)}")
print(f"  Total API calls for dimensions: {len(all_dimensions) * len(CLIENTS)}\n")

dimension_results = defaultdict(dict)  # {dimension_name: {client_name: (success, message)}}
total_dim_tests = len(all_dimensions) * len(CLIENTS)
completed_dim_tests = 0

for i, dim in enumerate(all_dimensions, 1):
    dim_name = dim['name']
    print(f"  [{i}/{len(all_dimensions)}] Testing dimension: {dim_name}...", end=" ", flush=True)
    
    # Test for each client
    success_count = 0
    for client_info in CLIENTS:
        success, message = test_dimension_has_data(
            client, client_info['ga4'], dim_name, date_range
        )
        dimension_results[dim_name][client_info['name']] = (success, message)
        client_results[client_info['name']]['dimensions'][dim_name] = (success, message)
        if success:
            success_count += 1
        completed_dim_tests += 1
        
        # Progress update every 10 tests
        if completed_dim_tests % 10 == 0:
            progress = (completed_dim_tests / total_dim_tests) * 100
            print(f"\r  [{i}/{len(all_dimensions)}] Testing dimension: {dim_name}... Progress: {progress:.1f}%", end="", flush=True)
    
    print(f"\r  [{i}/{len(all_dimensions)}] Testing dimension: {dim_name}... {success_count}/{len(CLIENTS)} clients have data")

# Test metrics
print("\n\nTesting METRICS...")
print(f"  Total metrics to test: {len(all_metrics)}")
print(f"  Total API calls for metrics: {len(all_metrics) * len(CLIENTS)}\n")

metric_results = defaultdict(dict)  # {metric_name: {client_name: (success, message)}}
total_metric_tests = len(all_metrics) * len(CLIENTS)
completed_metric_tests = 0

for i, metric in enumerate(all_metrics, 1):
    metric_name = metric['name']
    print(f"  [{i}/{len(all_metrics)}] Testing metric: {metric_name}...", end=" ", flush=True)
    
    # Test for each client
    success_count = 0
    for client_info in CLIENTS:
        success, message = test_metric_has_data(
            client, client_info['ga4'], metric_name, date_range
        )
        metric_results[metric_name][client_info['name']] = (success, message)
        client_results[client_info['name']]['metrics'][metric_name] = (success, message)
        if success:
            success_count += 1
        completed_metric_tests += 1
        
        # Progress update every 10 tests
        if completed_metric_tests % 10 == 0:
            progress = (completed_metric_tests / total_metric_tests) * 100
            print(f"\r  [{i}/{len(all_metrics)}] Testing metric: {metric_name}... Progress: {progress:.1f}%", end="", flush=True)
    
    print(f"\r  [{i}/{len(all_metrics)}] Testing metric: {metric_name}... {success_count}/{len(CLIENTS)} clients have data")

# Step 3: Find common columns (available for at least 20 clients)
print("\n" + "="*80)
print("STEP 5: Finding columns available for at least 20 clients...")
print("="*80 + "\n")

MIN_THRESHOLD = 20  # Minimum number of clients that must have data

common_dimensions = []
common_metrics = []

# Check dimensions
for dim_name, client_results_dict in dimension_results.items():
    success_count = sum(1 for result in client_results_dict.values() if result[0])
    
    # Only include if available for at least MIN_THRESHOLD clients
    if success_count >= MIN_THRESHOLD:
        dim_info = next((d for d in all_dimensions if d['name'] == dim_name), None)
        common_dimensions.append({
            'name': dim_name,
            'ui_name': dim_info['ui_name'] if dim_info else dim_name,
            'description': dim_info['description'] if dim_info else '',
            'category': dim_info['category'] if dim_info else '',
            'client_count': success_count
        })

# Check metrics
for metric_name, client_results_dict in metric_results.items():
    success_count = sum(1 for result in client_results_dict.values() if result[0])
    
    # Only include if available for at least MIN_THRESHOLD clients
    if success_count >= MIN_THRESHOLD:
        metric_info = next((m for m in all_metrics if m['name'] == metric_name), None)
        common_metrics.append({
            'name': metric_name,
            'ui_name': metric_info['ui_name'] if metric_info else metric_name,
            'description': metric_info['description'] if metric_info else '',
            'type': metric_info['type'] if metric_info else '',
            'category': metric_info['category'] if metric_info else '',
            'client_count': success_count
        })

# Step 4: Generate report
output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "COMMON_COLUMNS_ALL_CLIENTS_REPORT.txt"
)

print(f"Generating report: {output_file}\n")

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("COMMON GA4 COLUMNS ACROSS ALL CLIENTS\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"Date Range Tested: {start_date} to {end_date}\n")
    f.write(f"Total Clients Tested: {len(CLIENTS)}\n")
    f.write(f"Total Dimensions Tested: {len(all_dimensions)}\n")
    f.write(f"Total Metrics Tested: {len(all_metrics)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Summary
    f.write("SUMMARY\n")
    f.write("-"*80 + "\n")
    f.write(f"Common Dimensions (available with data for at least {MIN_THRESHOLD} clients): {len(common_dimensions)}\n")
    f.write(f"Common Metrics (available with data for at least {MIN_THRESHOLD} clients): {len(common_metrics)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Common Dimensions
    f.write(f"COMMON DIMENSIONS (Available for at least {MIN_THRESHOLD}/{len(CLIENTS)} Clients)\n")
    f.write("="*80 + "\n\n")
    
    if common_dimensions:
        # Group by category
        by_category = defaultdict(list)
        for dim in common_dimensions:
            category = dim.get('category', 'UNCATEGORIZED')
            by_category[category].append(dim)
        
        for category, dims in sorted(by_category.items()):
            f.write(f"\n{category} ({len(dims)} dimensions)\n")
            f.write("-"*80 + "\n")
            # Sort by client_count (descending) then by name
            for dim in sorted(dims, key=lambda x: (-x['client_count'], x['name'])):
                f.write(f"  • {dim['name']} ({dim['client_count']}/{len(CLIENTS)} clients)\n")
                f.write(f"    UI Name: {dim['ui_name']}\n")
                if dim['description']:
                    f.write(f"    Description: {dim['description']}\n")
                f.write("\n")
    else:
        f.write("  No common dimensions found.\n\n")
    
    # Common Metrics
    f.write("\n" + "="*80 + "\n")
    f.write(f"COMMON METRICS (Available for at least {MIN_THRESHOLD}/{len(CLIENTS)} Clients)\n")
    f.write("="*80 + "\n\n")
    
    if common_metrics:
        # Group by category
        by_category = defaultdict(list)
        for metric in common_metrics:
            category = metric.get('category', 'UNCATEGORIZED')
            by_category[category].append(metric)
        
        for category, metrics in sorted(by_category.items()):
            f.write(f"\n{category} ({len(metrics)} metrics)\n")
            f.write("-"*80 + "\n")
            # Sort by client_count (descending) then by name
            for metric in sorted(metrics, key=lambda x: (-x['client_count'], x['name'])):
                f.write(f"  • {metric['name']} ({metric['client_count']}/{len(CLIENTS)} clients)\n")
                f.write(f"    UI Name: {metric['ui_name']}\n")
                if metric['description']:
                    f.write(f"    Description: {metric['description']}\n")
                if metric['type']:
                    f.write(f"    Type: {metric['type']}\n")
                f.write("\n")
    else:
        f.write("  No common metrics found.\n\n")
    
    # Detailed per-client breakdown
    f.write("\n" + "="*80 + "\n")
    f.write("PER-CLIENT BREAKDOWN\n")
    f.write("="*80 + "\n\n")
    
    for client_info in CLIENTS:
        client_name = client_info['name']
        results = client_results[client_name]
        
        working_dims = [name for name, (success, _) in results['dimensions'].items() if success]
        working_metrics = [name for name, (success, _) in results['metrics'].items() if success]
        
        f.write(f"{client_name} ({client_info['ga4']})\n")
        f.write("-"*80 + "\n")
        f.write(f"  Working Dimensions: {len(working_dims)}\n")
        f.write(f"  Working Metrics: {len(working_metrics)}\n")
        f.write("\n")

# Also create a simple list file
simple_list_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "COMMON_COLUMNS_SIMPLE_LIST.txt"
)

with open(simple_list_file, 'w', encoding='utf-8') as f:
    f.write(f"COMMON COLUMNS (Available for at least {MIN_THRESHOLD}/{len(CLIENTS)} Clients)\n")
    f.write("="*80 + "\n\n")
    
    f.write(f"DIMENSIONS ({len(common_dimensions)} total)\n")
    f.write("-"*80 + "\n")
    for dim in sorted(common_dimensions, key=lambda x: (-x['client_count'], x['name'])):
        f.write(f"{dim['name']} ({dim['client_count']}/{len(CLIENTS)} clients)\n")
    
    f.write(f"\n\nMETRICS ({len(common_metrics)} total)\n")
    f.write("-"*80 + "\n")
    for metric in sorted(common_metrics, key=lambda x: (-x['client_count'], x['name'])):
        f.write(f"{metric['name']} ({metric['client_count']}/{len(CLIENTS)} clients)\n")

print("="*80)
print("ANALYSIS COMPLETE")
print("="*80)
print(f"\nCommon Dimensions (at least {MIN_THRESHOLD} clients): {len(common_dimensions)}")
print(f"Common Metrics (at least {MIN_THRESHOLD} clients): {len(common_metrics)}")
print(f"\nDetailed report: {output_file}")
print(f"Simple list: {simple_list_file}")
print("\n" + "="*80 + "\n")

# Print summary
print(f"COLUMNS AVAILABLE FOR AT LEAST {MIN_THRESHOLD}/{len(CLIENTS)} CLIENTS")
print("="*80)
print(f"\nDIMENSIONS ({len(common_dimensions)} total):")
print("-"*80)
for dim in sorted(common_dimensions, key=lambda x: (-x['client_count'], x['name']))[:30]:
    print(f"  • {dim['name']} ({dim['client_count']}/{len(CLIENTS)} clients)")

if len(common_dimensions) > 30:
    print(f"  ... and {len(common_dimensions) - 30} more")

print(f"\nMETRICS ({len(common_metrics)} total):")
print("-"*80)
for metric in sorted(common_metrics, key=lambda x: (-x['client_count'], x['name']))[:30]:
    print(f"  • {metric['name']} ({metric['client_count']}/{len(CLIENTS)} clients)")

if len(common_metrics) > 30:
    print(f"  ... and {len(common_metrics) - 30} more")

print("\n" + "="*80 + "\n")


