"""
Check HockeyMonkey for all available dimensions that have data
Simple check: get metadata, test each dimension for data availability
"""

import os
import pickle
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
    GetMetadataRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

# Client configuration
CLIENT_NAME = "HockeyMonkey"
PROPERTY_ID = "338496321"

# Authentication function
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

# Date range - last 6 months (like batch script)
end_date = datetime.now() - timedelta(days=1)  # Yesterday to avoid incomplete data
start_date = end_date - relativedelta(months=6)
date_range = DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))

def test_dimension_has_data(client, property_id, dim_name, date_range):
    """Quick test if dimension exists and has data"""
    # Try multiple metric combinations like the batch script uses
    metrics_to_try = [
        [Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
        [Metric(name="itemRevenue")],
        [Metric(name="totalRevenue")],
        [Metric(name="purchaseRevenue")],
        [Metric(name="sessions")],
        [Metric(name="activeUsers")]
    ]
    
    for metrics in metrics_to_try:
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=dim_name)],
                metrics=metrics,
                date_ranges=[date_range],
                limit=10
            )
            response = client.run_report(request)
            
            if response.rows:
                # Check if we have actual non-empty data
                for row in response.rows:
                    dim_value = row.dimension_values[0].value
                    # Check if any metric has non-zero value
                    has_data = False
                    for metric_val in row.metric_values:
                        val = float(metric_val.value) if metric_val.value else 0
                        if val > 0:
                            has_data = True
                            break
                    
                    if dim_value and dim_value != "(not set)" and dim_value.strip() and has_data:
                        return True
        except Exception:
            # Try next metric combination
            continue
    
    # If all metric combinations failed, dimension might not exist or have no data
    return False

def main():
    """Main execution"""
    print("="*80)
    print(f"AVAILABLE DIMENSIONS WITH DATA - {CLIENT_NAME}")
    print("="*80)
    print(f"Property ID: {PROPERTY_ID}")
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print("="*80)
    print()
    
    # Authenticate
    print("Authenticating with GA4...")
    client = ga4_authenticate()
    print("✓ Authenticated\n")
    
    # Get metadata
    print("Fetching metadata...")
    try:
        metadata = client.get_metadata(name=f"properties/{PROPERTY_ID}/metadata")
        print(f"✓ Found {len(metadata.dimensions)} dimensions in metadata\n")
        
        # Show ALL dimensions first (just list them)
        print(f"ALL AVAILABLE DIMENSIONS ({len(metadata.dimensions)} total):")
        print("-"*80)
        
        # Group by category
        all_dims_by_category = {}
        for dim in metadata.dimensions:
            cat = dim.category
            if cat not in all_dims_by_category:
                all_dims_by_category[cat] = []
            all_dims_by_category[cat].append({
                "api_name": dim.api_name,
                "ui_name": dim.ui_name
            })
        
        for cat in sorted(all_dims_by_category.keys()):
            print(f"\n{cat.upper()} ({len(all_dims_by_category[cat])} dimensions):")
            for dim in sorted(all_dims_by_category[cat], key=lambda x: x["api_name"]):
                print(f"  - {dim['api_name']} ({dim['ui_name']})")
        
        print(f"\n{'='*80}\n")
        
        # First, identify product-related dimensions from metadata
        product_keywords = [
            'item', 'product', 'category', 'brand', 'sku', 'variant', 
            'name', 'title', 'google_product', 'gpc'
        ]
        
        # Filter product-related dimensions first
        product_dimensions_metadata = []
        for dim in metadata.dimensions:
            dim_name_lower = dim.api_name.lower()
            if any(keyword in dim_name_lower for keyword in product_keywords):
                product_dimensions_metadata.append(dim)
        
        print(f"Found {len(product_dimensions_metadata)} potentially product-related dimensions")
        print(f"Testing these dimensions for data availability...\n")
        
        dimensions_with_data = []
        total_to_test = len(product_dimensions_metadata)
        
        for i, dim in enumerate(product_dimensions_metadata, 1):
            dim_name = dim.api_name
            print(f"  [{i}/{total_to_test}] Testing {dim_name}...", end=" ")
            
            if test_dimension_has_data(client, PROPERTY_ID, dim_name, date_range):
                print("✓ HAS DATA")
                dimensions_with_data.append({
                    "api_name": dim.api_name,
                    "ui_name": dim.ui_name,
                    "description": dim.description,
                    "category": dim.category
                })
            else:
                print("✗ no data")
        
        # Test additional common dimensions that might have data
        print(f"\n\nTesting additional common dimensions...")
        common_dimensions_to_test = [
            "itemName", "itemCategory", "itemCategory2", "itemCategory3", 
            "itemCategory4", "itemCategory5", "itemBrand", "itemId", 
            "itemVariant", "itemSku", "transactionId", "date", "country",
            "city", "deviceCategory", "firstUserSource", "sessionSource"
        ]
        
        for dim_name in common_dimensions_to_test:
            # Check if already in results
            if any(d['api_name'] == dim_name for d in dimensions_with_data):
                continue
            # Check if it exists in metadata
            dim_meta = next((d for d in metadata.dimensions if d.api_name == dim_name), None)
            if dim_meta:
                print(f"  Testing {dim_name}...", end=" ")
                if test_dimension_has_data(client, PROPERTY_ID, dim_name, date_range):
                    print("✓ HAS DATA")
                    dimensions_with_data.append({
                        "api_name": dim_meta.api_name,
                        "ui_name": dim_meta.ui_name,
                        "description": dim_meta.description,
                        "category": dim_meta.category
                    })
                else:
                    print("✗ no data")
        
        # Print results
        print(f"\n{'='*80}")
        print(f"RESULTS: {len(dimensions_with_data)} dimensions with data found")
        print(f"{'='*80}\n")
        
        # Group by category
        by_category = {}
        for dim in dimensions_with_data:
            category = dim["category"]
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(dim)
        
        # Print grouped by category
        for category in sorted(by_category.keys()):
            dims = sorted(by_category[category], key=lambda x: x["api_name"])
            print(f"\n{category.upper()} ({len(dims)} dimensions):")
            print("-" * 80)
            for dim in dims:
                print(f"  ✓ {dim['api_name']}")
                print(f"    UI: {dim['ui_name']}")
                print(f"    Desc: {dim['description'][:80]}...")
                print()
        
        # Print summary list
        print(f"\n{'='*80}")
        print("SUMMARY - ALL DIMENSIONS WITH DATA:")
        print(f"{'='*80}\n")
        for dim in sorted(dimensions_with_data, key=lambda x: x["api_name"]):
            print(f"  {dim['api_name']}")
        
        # Save to file
        output_file = rf"C:\Users\User\Documents\GeoStatbidPython\{CLIENT_NAME}_AVAILABLE_DIMENSIONS.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("="*80 + "\n")
            f.write(f"AVAILABLE DIMENSIONS WITH DATA - {CLIENT_NAME}\n")
            f.write("="*80 + "\n")
            f.write(f"Property ID: {PROPERTY_ID}\n")
            f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("="*80 + "\n\n")
            
            f.write(f"TOTAL: {len(dimensions_with_data)} dimensions with data\n\n")
            
            # Grouped by category
            for category in sorted(by_category.keys()):
                dims = sorted(by_category[category], key=lambda x: x["api_name"])
                f.write(f"\n{category.upper()} ({len(dims)} dimensions):\n")
                f.write("-" * 80 + "\n")
                for dim in dims:
                    f.write(f"\nAPI Name: {dim['api_name']}\n")
                    f.write(f"UI Name: {dim['ui_name']}\n")
                    f.write(f"Description: {dim['description']}\n")
                    f.write(f"Category: {dim['category']}\n")
            
            # Simple list
            f.write(f"\n\n{'='*80}\n")
            f.write("SIMPLE LIST (API Names Only):\n")
            f.write("="*80 + "\n\n")
            for dim in sorted(dimensions_with_data, key=lambda x: x["api_name"]):
                f.write(f"{dim['api_name']}\n")
        
        print(f"\n{'='*80}")
        print(f"Report saved to: {output_file}")
        print("="*80)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

