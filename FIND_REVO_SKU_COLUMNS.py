##############################################################################
# FIND REVO SKU-RELATED COLUMNS
# Tests various SKU-related dimensions to see which ones have data for Revo
##############################################################################

import pandas as pd
from datetime import datetime, timedelta
import os
import pickle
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
# TEST SKU DIMENSION
##############################################################################

def test_sku_dimension(client, property_id, dimension_name, date_range):
    """Test if a SKU-related dimension returns actual data"""
    try:
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[
                Dimension(name="itemName"),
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
        
        if len(response.rows) == 0:
            return False, "No rows returned", []
        
        # Check if dimension values are not empty/NA
        unique_values = set()
        has_data = False
        sample_values = []
        
        for row in response.rows:
            sku_value = row.dimension_values[1].value  # Second dimension (the SKU one)
            item_name = row.dimension_values[0].value
            
            if sku_value and sku_value.strip() and sku_value != "(not set)" and sku_value != "(not provided)":
                # Also check if metrics have values
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                purchases = float(row.metric_values[1].value) if row.metric_values[1].value else 0
                if revenue > 0 or purchases > 0:
                    has_data = True
                    unique_values.add(sku_value)
                    if len(sample_values) < 10:
                        sample_values.append({
                            'itemName': item_name,
                            'sku': sku_value,
                            'revenue': revenue,
                            'purchases': purchases
                        })
        
        if not has_data:
            return False, "All values are empty/NA or metrics are zero", []
        
        return True, f"{len(response.rows)} rows, {len(unique_values)} unique values", sample_values
        
    except Exception as e:
        error_msg = str(e)
        if "INVALID_DIMENSION" in error_msg or "dimension" in error_msg.lower():
            return False, f"Invalid dimension: {error_msg[:100]}", []
        else:
            return False, f"Error: {error_msg[:100]}", []

##############################################################################
# MAIN PROCESSING
##############################################################################

REVO_GA4_ID = "325627509"

print("\n" + "="*80)
print("FINDING REVO SKU-RELATED COLUMNS")
print("="*80)
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")

# Authenticate
print("Authenticating with GA4...")
try:
    client = ga4_authenticate()
    print("  ✓ Authentication successful\n")
except Exception as e:
    print(f"  ❌ Authentication failed: {e}\n")
    exit(1)

# Date range (last 90 days)
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=90)
date_range = DateRange(
    start_date=start_date.strftime("%Y-%m-%d"),
    end_date=end_date.strftime("%Y-%m-%d")
)

print(f"Date range: {start_date} to {end_date}\n")

# List of potential SKU-related dimensions to test
sku_dimensions = [
    "itemId",
    "itemSku",
    "itemCode",
    "productSku",
    "sku",
    "itemVariant",
    "itemBrand",
    "itemCategory",
    "itemCategory2",
    "itemCategory3",
    "itemCategory4",
    "itemCategory5",
    "itemListId",
    "itemListName",
    "itemListPosition",
    "productId",
    "productSku",
    "productVariant",
]

print("Testing SKU-related dimensions...\n")
print("="*80)

results = []

for dim_name in sku_dimensions:
    print(f"Testing: {dim_name}...", end=" ", flush=True)
    success, message, samples = test_sku_dimension(client, REVO_GA4_ID, dim_name, date_range)
    
    if success:
        print(f"✓ {message}")
        results.append({
            'dimension': dim_name,
            'status': 'SUCCESS',
            'message': message,
            'samples': samples
        })
    else:
        print(f"✗ {message}")
        results.append({
            'dimension': dim_name,
            'status': 'FAILED',
            'message': message,
            'samples': []
        })

print("\n" + "="*80)

# Get all available dimensions from metadata to find any we might have missed
print("\nChecking metadata for additional SKU-related dimensions...\n")

try:
    metadata = client.get_metadata(name=f"properties/{REVO_GA4_ID}/metadata")
    
    # Find dimensions with "sku", "id", "code", or "variant" in the name
    additional_sku_dims = []
    for dimension in metadata.dimensions:
        dim_name = dimension.api_name.lower()
        if any(keyword in dim_name for keyword in ['sku', 'id', 'code', 'variant', 'product']):
            if dimension.api_name not in sku_dimensions:
                additional_sku_dims.append(dimension.api_name)
    
    if additional_sku_dims:
        print(f"Found {len(additional_sku_dims)} additional potential SKU-related dimensions:")
        for dim_name in additional_sku_dims:
            print(f"  • {dim_name}")
        print()
        
        # Test the additional dimensions
        for dim_name in additional_sku_dims:
            print(f"Testing: {dim_name}...", end=" ", flush=True)
            success, message, samples = test_sku_dimension(client, REVO_GA4_ID, dim_name, date_range)
            
            if success:
                print(f"✓ {message}")
                results.append({
                    'dimension': dim_name,
                    'status': 'SUCCESS',
                    'message': message,
                    'samples': samples
                })
            else:
                print(f"✗ {message}")
                results.append({
                    'dimension': dim_name,
                    'status': 'FAILED',
                    'message': message,
                    'samples': []
                })
    else:
        print("No additional SKU-related dimensions found in metadata.\n")
        
except Exception as e:
    print(f"  ⚠ Could not fetch metadata: {e}\n")

# Generate report
output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_SKU_COLUMNS_REPORT.txt"
)

successful_dims = [r for r in results if r['status'] == 'SUCCESS']
failed_dims = [r for r in results if r['status'] == 'FAILED']

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("REVO SKU-RELATED COLUMNS REPORT\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"Date Range: {start_date} to {end_date}\n")
    f.write(f"Total Dimensions Tested: {len(results)}\n")
    f.write(f"Successful: {len(successful_dims)}\n")
    f.write(f"Failed: {len(failed_dims)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Successful dimensions
    f.write("SUCCESSFUL SKU-RELATED DIMENSIONS\n")
    f.write("="*80 + "\n\n")
    
    if successful_dims:
        for result in successful_dims:
            f.write(f"Dimension: {result['dimension']}\n")
            f.write(f"Status: {result['status']}\n")
            f.write(f"Message: {result['message']}\n")
            
            if result['samples']:
                f.write("\nSample Data (first 10 rows):\n")
                f.write("-"*80 + "\n")
                f.write(f"{'Item Name':<50} {'SKU Value':<30} {'Revenue':<15} {'Purchases':<10}\n")
                f.write("-"*80 + "\n")
                for sample in result['samples']:
                    item_name = sample['itemName'][:47] + "..." if len(sample['itemName']) > 50 else sample['itemName']
                    sku_val = sample['sku'][:27] + "..." if len(sample['sku']) > 30 else sample['sku']
                    f.write(f"{item_name:<50} {sku_val:<30} ${sample['revenue']:<14.2f} {sample['purchases']:<10.0f}\n")
            
            f.write("\n" + "="*80 + "\n\n")
    else:
        f.write("No successful SKU-related dimensions found.\n\n")
    
    # Failed dimensions
    f.write("\n" + "="*80 + "\n")
    f.write("FAILED SKU-RELATED DIMENSIONS\n")
    f.write("="*80 + "\n\n")
    
    if failed_dims:
        for result in failed_dims:
            f.write(f"Dimension: {result['dimension']}\n")
            f.write(f"Status: {result['status']}\n")
            f.write(f"Message: {result['message']}\n")
            f.write("\n")
    else:
        f.write("No failed dimensions.\n\n")

# Print summary
print("\n" + "="*80)
print("SUMMARY")
print("="*80)
print(f"\nTotal Dimensions Tested: {len(results)}")
print(f"Successful: {len(successful_dims)}")
print(f"Failed: {len(failed_dims)}")

if successful_dims:
    print("\n" + "="*80)
    print("SUCCESSFUL SKU-RELATED DIMENSIONS:")
    print("="*80)
    for result in successful_dims:
        print(f"\n✓ {result['dimension']}")
        print(f"  {result['message']}")
        if result['samples']:
            print(f"  Sample values:")
            for i, sample in enumerate(result['samples'][:5], 1):
                print(f"    {i}. Item: {sample['itemName'][:50]}")
                print(f"       SKU: {sample['sku']}")
                print(f"       Revenue: ${sample['revenue']:.2f}, Purchases: {sample['purchases']:.0f}")

print(f"\n\nDetailed report saved to: {output_file}")
print("\n" + "="*80 + "\n")























