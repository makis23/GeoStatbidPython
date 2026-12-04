"""
Check all clients for product feed-related dimensions
Based on manager comments:
1. Product detail fields in the feed (richer attributes)
2. Product type tree expansion (deeper category levels)
3. Google Product Category (GPC) corrections
4. Title changes (brand, gender, sport, use case)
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
import json

# Clients list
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

# Dimensions to check based on manager comments
PRODUCT_FEED_DIMENSIONS = {
    # Product Detail Fields (richer attributes)
    "product_details": [
        "itemCategory",      # Main category
        "itemCategory2",     # Sub-category level 1
        "itemCategory3",     # Sub-category level 2
        "itemCategory4",     # Sub-category level 3
        "itemCategory5",     # Sub-category level 4
        "itemVariant",       # Product variants/attributes
        "itemBrand",         # Brand information
        "itemId",            # Product ID
        "itemName",          # Product name/title
        "itemSku",           # SKU (if available)
    ],
    
    # Product Type Tree (deeper levels)
    "product_type_tree": [
        "itemCategory",
        "itemCategory2",
        "itemCategory3",
        "itemCategory4",
        "itemCategory5",
    ],
    
    # Google Product Category (GPC)
    "google_product_category": [
        "googleProductCategory",      # Standard GPC dimension (if exists)
        "customEvent:google_product_category",
        "customEvent:gpc",
        "customEvent:product_category_google",
    ],
    
    # Title/Name Fields
    "title_fields": [
        "itemName",                   # Main product name
        "itemVariant",                # Variant info (may include details)
        # Check if itemName contains brand, gender, sport, use case info
    ],
    
    # Brand Information
    "brand_fields": [
        "itemBrand",                  # Standard brand dimension
        "customEvent:brand",
        "customEvent:product_brand",
    ],
    
    # Gender Information
    "gender_fields": [
        "customEvent:gender",
        "customEvent:product_gender",
        # Often in itemCategory or itemName
    ],
    
    # Sport/Use Case Information
    "sport_use_case_fields": [
        "customEvent:sport",
        "customEvent:use_case",
        "customEvent:product_use",
        # Often in itemCategory or itemName
    ],
}

# Date range - last 90 days
end_date = datetime.now()
start_date = end_date - timedelta(days=90)
date_range = DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))

def test_dimension(client, property_id, dim_name, date_range):
    """Test if a dimension exists and has data"""
    try:
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name=dim_name)],
            metrics=[Metric(name="itemRevenue"), Metric(name="purchases")],
            date_ranges=[date_range],
            limit=10
        )
        response = client.run_report(request)
        
        if response.rows:
            # Check if we have actual data
            has_data = False
            total_revenue = 0
            unique_values = set()
            sample_values = []
            
            for row in response.rows:
                dim_value = row.dimension_values[0].value
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                
                if dim_value and dim_value != "(not set)" and dim_value.strip():
                    unique_values.add(dim_value)
                    if len(sample_values) < 5:
                        sample_values.append(dim_value)
                    if revenue > 0:
                        has_data = True
                        total_revenue += revenue
            
            if has_data and len(unique_values) > 0:
                return {
                    "status": "SUCCESS",
                    "unique_values": len(unique_values),
                    "total_revenue": total_revenue,
                    "sample_values": sample_values
                }
            else:
                return {
                    "status": "NO_DATA",
                    "unique_values": 0,
                    "total_revenue": 0,
                    "sample_values": []
                }
        else:
            return {
                "status": "NO_ROWS",
                "unique_values": 0,
                "total_revenue": 0,
                "sample_values": []
            }
            
    except Exception as e:
        error_msg = str(e)
        if "400" in error_msg or "Invalid" in error_msg or "not a valid" in error_msg:
            return {
                "status": "INVALID",
                "unique_values": 0,
                "total_revenue": 0,
                "sample_values": [],
                "error": "Dimension does not exist"
            }
        else:
            return {
                "status": "ERROR",
                "unique_values": 0,
                "total_revenue": 0,
                "sample_values": [],
                "error": error_msg
            }

def analyze_client(client_obj, client_api):
    """Analyze a single client for product feed dimensions"""
    client_name = client_obj["name"]
    property_id = client_obj["ga4"]
    
    print(f"\n{'='*80}")
    print(f"CLIENT: {client_name} (GA4: {property_id})")
    print(f"{'='*80}")
    
    results = {
        "client_name": client_name,
        "property_id": property_id,
        "product_details": {},
        "product_type_tree": {},
        "google_product_category": {},
        "title_fields": {},
        "brand_fields": {},
        "gender_fields": {},
        "sport_use_case_fields": {}
    }
    
    # Collect all unique dimensions to test
    all_dimensions = set()
    for category, dims in PRODUCT_FEED_DIMENSIONS.items():
        all_dimensions.update(dims)
    
    # Test each dimension
    for dim_name in sorted(all_dimensions):
        # Determine which category this dimension belongs to
        category = None
        for cat, dims in PRODUCT_FEED_DIMENSIONS.items():
            if dim_name in dims:
                category = cat
                break
        
        if category:
            print(f"Testing {dim_name} ({category})...", end=" ")
            result = test_dimension(client_api, property_id, dim_name, date_range)
            results[category][dim_name] = result
            
            if result["status"] == "SUCCESS":
                print(f"✓ {result['unique_values']} values, ${result['total_revenue']:,.2f} revenue")
            elif result["status"] == "NO_DATA":
                print(f"○ Exists but no data")
            elif result["status"] == "INVALID":
                print(f"✗ Invalid")
            else:
                print(f"✗ {result.get('error', 'Error')}")
    
    return results

def print_summary(all_results):
    """Print summary of all clients"""
    print("\n" + "="*80)
    print("SUMMARY - PRODUCT FEED DIMENSIONS BY CLIENT")
    print("="*80)
    
    # Summary by category
    categories = {
        "product_details": "Product Detail Fields",
        "product_type_tree": "Product Type Tree (Category Levels)",
        "google_product_category": "Google Product Category (GPC)",
        "title_fields": "Title/Name Fields",
        "brand_fields": "Brand Information",
        "gender_fields": "Gender Information",
        "sport_use_case_fields": "Sport/Use Case Information"
    }
    
    for category, category_name in categories.items():
        print(f"\n{category_name.upper()}:")
        print("-"*80)
        
        # Collect all dimensions for this category
        dims_to_check = PRODUCT_FEED_DIMENSIONS[category]
        
        for client_result in all_results:
            client_name = client_result["client_name"]
            category_results = client_result[category]
            
            available_dims = []
            for dim_name in dims_to_check:
                if dim_name in category_results:
                    result = category_results[dim_name]
                    if result["status"] == "SUCCESS":
                        available_dims.append(f"{dim_name} ({result['unique_values']} values)")
            
            if available_dims:
                print(f"  {client_name}: {', '.join(available_dims)}")
            else:
                print(f"  {client_name}: None available")

def main():
    """Main execution"""
    print("="*80)
    print("PRODUCT FEED DIMENSIONS ANALYSIS")
    print("="*80)
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"Total Clients: {len(CLIENTS)}")
    print("="*80)
    
    # Authenticate
    print("\nAuthenticating with GA4...")
    client_api = ga4_authenticate()
    print("✓ Authenticated")
    
    # Analyze each client
    all_results = []
    
    for i, client_obj in enumerate(CLIENTS, 1):
        print(f"\n[{i}/{len(CLIENTS)}] Processing {client_obj['name']}...")
        try:
            results = analyze_client(client_obj, client_api)
            all_results.append(results)
        except Exception as e:
            print(f"✗ Error processing {client_obj['name']}: {e}")
            continue
    
    # Print summary
    print_summary(all_results)
    
    # Save detailed results to JSON
    output_file = r"C:\Users\User\Documents\GeoStatbidPython\PRODUCT_FEED_DIMENSIONS_ANALYSIS.json"
    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2)
    print(f"\n{'='*80}")
    print(f"Detailed results saved to: {output_file}")
    print("="*80)
    
    # Generate detailed report
    generate_detailed_report(all_results)

def generate_detailed_report(all_results):
    """Generate a detailed text report"""
    report_file = r"C:\Users\User\Documents\GeoStatbidPython\PRODUCT_FEED_DIMENSIONS_REPORT.txt"
    
    with open(report_file, 'w') as f:
        f.write("="*80 + "\n")
        f.write("PRODUCT FEED DIMENSIONS - DETAILED ANALYSIS REPORT\n")
        f.write("="*80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
        f.write("="*80 + "\n\n")
        
        for client_result in all_results:
            client_name = client_result["client_name"]
            property_id = client_result["property_id"]
            
            f.write(f"\n{'='*80}\n")
            f.write(f"CLIENT: {client_name} (GA4: {property_id})\n")
            f.write(f"{'='*80}\n\n")
            
            # Product Detail Fields
            f.write("PRODUCT DETAIL FIELDS (Richer Attributes):\n")
            f.write("-"*80 + "\n")
            for dim_name, result in client_result["product_details"].items():
                if result["status"] == "SUCCESS":
                    f.write(f"  ✓ {dim_name}:\n")
                    f.write(f"    - Unique Values: {result['unique_values']}\n")
                    f.write(f"    - Revenue: ${result['total_revenue']:,.2f}\n")
                    f.write(f"    - Sample: {', '.join(result['sample_values'][:5])}\n")
                elif result["status"] == "NO_DATA":
                    f.write(f"  ○ {dim_name}: Exists but no data\n")
                else:
                    f.write(f"  ✗ {dim_name}: Not available\n")
            f.write("\n")
            
            # Product Type Tree
            f.write("PRODUCT TYPE TREE (Category Levels):\n")
            f.write("-"*80 + "\n")
            available_levels = []
            for dim_name in ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]:
                if dim_name in client_result["product_type_tree"]:
                    result = client_result["product_type_tree"][dim_name]
                    if result["status"] == "SUCCESS":
                        available_levels.append(f"{dim_name} ({result['unique_values']} categories)")
                        f.write(f"  ✓ {dim_name}: {result['unique_values']} categories\n")
                        if result['sample_values']:
                            f.write(f"    Sample: {', '.join(result['sample_values'][:5])}\n")
            if not available_levels:
                f.write("  ✗ No category levels available\n")
            else:
                f.write(f"\n  Depth: {len(available_levels)} levels available\n")
            f.write("\n")
            
            # Google Product Category
            f.write("GOOGLE PRODUCT CATEGORY (GPC):\n")
            f.write("-"*80 + "\n")
            gpc_found = False
            for dim_name, result in client_result["google_product_category"].items():
                if result["status"] == "SUCCESS":
                    gpc_found = True
                    f.write(f"  ✓ {dim_name}:\n")
                    f.write(f"    - Unique Values: {result['unique_values']}\n")
                    f.write(f"    - Sample: {', '.join(result['sample_values'][:5])}\n")
            if not gpc_found:
                f.write("  ✗ No GPC dimensions found\n")
            f.write("\n")
            
            # Title Fields
            f.write("TITLE/NAME FIELDS:\n")
            f.write("-"*80 + "\n")
            for dim_name, result in client_result["title_fields"].items():
                if result["status"] == "SUCCESS":
                    f.write(f"  ✓ {dim_name}: {result['unique_values']} unique values\n")
                    f.write(f"    Sample: {', '.join(result['sample_values'][:3])}\n")
                else:
                    f.write(f"  ✗ {dim_name}: Not available\n")
            f.write("\n")
            
            # Brand Fields
            f.write("BRAND INFORMATION:\n")
            f.write("-"*80 + "\n")
            brand_found = False
            for dim_name, result in client_result["brand_fields"].items():
                if result["status"] == "SUCCESS":
                    brand_found = True
                    f.write(f"  ✓ {dim_name}: {result['unique_values']} brands\n")
                    f.write(f"    Sample: {', '.join(result['sample_values'][:5])}\n")
            if not brand_found:
                f.write("  ✗ No brand dimensions found\n")
            f.write("\n")
            
            # Gender Fields
            f.write("GENDER INFORMATION:\n")
            f.write("-"*80 + "\n")
            gender_found = False
            for dim_name, result in client_result["gender_fields"].items():
                if result["status"] == "SUCCESS":
                    gender_found = True
                    f.write(f"  ✓ {dim_name}: {', '.join(result['sample_values'])}\n")
            if not gender_found:
                f.write("  ○ No dedicated gender dimensions (may be in itemCategory/itemName)\n")
            f.write("\n")
            
            # Sport/Use Case Fields
            f.write("SPORT/USE CASE INFORMATION:\n")
            f.write("-"*80 + "\n")
            sport_found = False
            for dim_name, result in client_result["sport_use_case_fields"].items():
                if result["status"] == "SUCCESS":
                    sport_found = True
                    f.write(f"  ✓ {dim_name}: {', '.join(result['sample_values'])}\n")
            if not sport_found:
                f.write("  ○ No dedicated sport/use case dimensions (may be in itemCategory/itemName)\n")
            f.write("\n")
    
    print(f"Detailed report saved to: {report_file}")

if __name__ == "__main__":
    main()






















