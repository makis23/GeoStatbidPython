"""
Check HockeyMonkey (first client) for product feed-related dimensions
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
    Metric
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from datetime import datetime, timedelta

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

# Date range - last 90 days
end_date = datetime.now()
start_date = end_date - timedelta(days=90)
date_range = DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))

# Dimensions to check based on manager comments
DIMENSIONS_TO_CHECK = {
    # 1. Product Detail Fields (richer attributes)
    "Product Detail Fields": [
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
    
    # 2. Product Type Tree (deeper levels)
    "Product Type Tree": [
        "itemCategory",
        "itemCategory2",
        "itemCategory3",
        "itemCategory4",
        "itemCategory5",
    ],
    
    # 3. Google Product Category (GPC)
    "Google Product Category (GPC)": [
        "googleProductCategory",              # Standard GPC dimension (if exists)
        "customEvent:google_product_category",
        "customEvent:gpc",
        "customEvent:product_category_google",
        "customDimension:google_product_category",
    ],
    
    # 4. Title Fields (for brand, gender, sport, use case analysis)
    "Title/Name Fields": [
        "itemName",          # Main product name
        "itemVariant",       # Variant info (may include details)
    ],
    
    # 5. Brand Information
    "Brand Information": [
        "itemBrand",                         # Standard brand dimension
        "customEvent:brand",
        "customEvent:product_brand",
        "customDimension:brand",
    ],
    
    # 6. Gender Information
    "Gender Information": [
        "customEvent:gender",
        "customEvent:product_gender",
        "customDimension:gender",
        # Often in itemCategory or itemName
    ],
    
    # 7. Sport/Use Case Information
    "Sport/Use Case Information": [
        "customEvent:sport",
        "customEvent:use_case",
        "customEvent:product_use",
        "customDimension:sport",
        # Often in itemCategory or itemName
    ],
}

def test_dimension(client, property_id, dim_name, date_range):
    """Test if a dimension exists and has data"""
    try:
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name=dim_name)],
            metrics=[Metric(name="itemRevenue"), Metric(name="purchases")],
            date_ranges=[date_range],
            limit=20  # Get more samples
        )
        response = client.run_report(request)
        
        if response.rows:
            # Check if we have actual data
            has_data = False
            total_revenue = 0
            total_purchases = 0
            unique_values = set()
            sample_values = []
            value_details = []  # Store value, revenue, purchases
            
            for row in response.rows:
                dim_value = row.dimension_values[0].value
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                purchases = int(row.metric_values[1].value) if row.metric_values[1].value else 0
                
                if dim_value and dim_value != "(not set)" and dim_value.strip():
                    unique_values.add(dim_value)
                    if len(sample_values) < 10:
                        sample_values.append(dim_value)
                    if revenue > 0:
                        has_data = True
                        total_revenue += revenue
                        total_purchases += purchases
                        if len(value_details) < 5:
                            value_details.append({
                                "value": dim_value,
                                "revenue": revenue,
                                "purchases": purchases
                            })
            
            if has_data and len(unique_values) > 0:
                return {
                    "status": "SUCCESS",
                    "unique_values": len(unique_values),
                    "total_revenue": total_revenue,
                    "total_purchases": total_purchases,
                    "sample_values": sample_values,
                    "value_details": value_details
                }
            else:
                return {
                    "status": "NO_DATA",
                    "unique_values": 0,
                    "total_revenue": 0,
                    "total_purchases": 0,
                    "sample_values": [],
                    "value_details": []
                }
        else:
            return {
                "status": "NO_ROWS",
                "unique_values": 0,
                "total_revenue": 0,
                "total_purchases": 0,
                "sample_values": [],
                "value_details": []
            }
            
    except Exception as e:
        error_msg = str(e)
        if "400" in error_msg or "Invalid" in error_msg or "not a valid" in error_msg:
            return {
                "status": "INVALID",
                "unique_values": 0,
                "total_revenue": 0,
                "total_purchases": 0,
                "sample_values": [],
                "value_details": [],
                "error": "Dimension does not exist"
            }
        else:
            return {
                "status": "ERROR",
                "unique_values": 0,
                "total_revenue": 0,
                "total_purchases": 0,
                "sample_values": [],
                "value_details": [],
                "error": error_msg
            }

def main():
    """Main execution"""
    print("="*80)
    print(f"PRODUCT FEED DIMENSIONS ANALYSIS - {CLIENT_NAME}")
    print("="*80)
    print(f"Property ID: {PROPERTY_ID}")
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print("="*80)
    print()
    
    # Authenticate
    print("Authenticating with GA4...")
    client = ga4_authenticate()
    print("✓ Authenticated\n")
    
    # Test each category of dimensions
    all_results = {}
    
    for category_name, dimensions in DIMENSIONS_TO_CHECK.items():
        print(f"\n{'='*80}")
        print(f"CATEGORY: {category_name}")
        print(f"{'='*80}\n")
        
        category_results = {}
        
        for dim_name in dimensions:
            print(f"Testing: {dim_name}...", end=" ")
            result = test_dimension(client, PROPERTY_ID, dim_name, date_range)
            category_results[dim_name] = result
            
            if result["status"] == "SUCCESS":
                print(f"✓")
                print(f"  - Unique Values: {result['unique_values']}")
                print(f"  - Total Revenue: ${result['total_revenue']:,.2f}")
                print(f"  - Total Purchases: {result['total_purchases']:,}")
                print(f"  - Sample Values: {', '.join(result['sample_values'][:5])}")
                if result['value_details']:
                    print(f"  - Top Values by Revenue:")
                    for detail in result['value_details'][:3]:
                        print(f"    • {detail['value']}: ${detail['revenue']:,.2f} ({detail['purchases']} purchases)")
            elif result["status"] == "NO_DATA":
                print(f"○ Exists but no data")
            elif result["status"] == "INVALID":
                print(f"✗ Invalid dimension")
            else:
                print(f"✗ Error: {result.get('error', 'Unknown error')}")
            print()
        
        all_results[category_name] = category_results
    
    # Print summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    
    for category_name, category_results in all_results.items():
        print(f"\n{category_name}:")
        print("-"*80)
        available = []
        for dim_name, result in category_results.items():
            if result["status"] == "SUCCESS":
                available.append(f"{dim_name} ({result['unique_values']} values)")
        if available:
            for item in available:
                print(f"  ✓ {item}")
        else:
            print(f"  ✗ No dimensions available")
    
    # Special analysis for itemName (check if it contains brand, gender, sport info)
    print("\n" + "="*80)
    print("SPECIAL ANALYSIS: itemName Content")
    print("="*80)
    
    if "itemName" in all_results.get("Title/Name Fields", {}):
        item_name_result = all_results["Title/Name Fields"]["itemName"]
        if item_name_result["status"] == "SUCCESS":
            print(f"\nAnalyzing {len(item_name_result['sample_values'])} sample product names...")
            print("\nSample Product Names:")
            for i, name in enumerate(item_name_result['sample_values'][:10], 1):
                print(f"  {i}. {name}")
            
            # Try to identify patterns
            print("\nPattern Analysis:")
            names_lower = [name.lower() for name in item_name_result['sample_values']]
            
            # Check for common brand patterns
            brand_keywords = ['brand', 'company', 'manufacturer']
            print("  - Checking for brand information in names...")
            
            # Check for gender patterns
            gender_keywords = ['men', 'mens', 'women', 'womens', 'male', 'female', 'unisex']
            gender_found = [name for name in names_lower if any(kw in name for kw in gender_keywords)]
            if gender_found:
                print(f"    ✓ Gender indicators found in {len(gender_found)} names")
                print(f"      Examples: {', '.join([item_name_result['sample_values'][names_lower.index(g)] for g in gender_found[:3]])}")
            else:
                print(f"    ○ No obvious gender indicators in product names")
            
            # Check for sport patterns (hockey-specific)
            sport_keywords = ['hockey', 'ice', 'rink', 'skate', 'stick', 'puck', 'helmet', 'pad', 'glove']
            sport_found = [name for name in names_lower if any(kw in name for kw in sport_keywords)]
            if sport_found:
                print(f"    ✓ Sport/use case indicators found in {len(sport_found)} names")
                print(f"      Examples: {', '.join([item_name_result['sample_values'][names_lower.index(s)] for s in sport_found[:3]])}")
            else:
                print(f"    ○ No obvious sport/use case indicators in product names")
    
    # Save results
    output_file = rf"C:\Users\User\Documents\GeoStatbidPython\{CLIENT_NAME}_FEED_DIMENSIONS_REPORT.txt"
    with open(output_file, 'w') as f:
        f.write("="*80 + "\n")
        f.write(f"PRODUCT FEED DIMENSIONS ANALYSIS - {CLIENT_NAME}\n")
        f.write("="*80 + "\n")
        f.write(f"Property ID: {PROPERTY_ID}\n")
        f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*80 + "\n\n")
        
        for category_name, category_results in all_results.items():
            f.write(f"\n{'='*80}\n")
            f.write(f"{category_name.upper()}\n")
            f.write(f"{'='*80}\n\n")
            
            for dim_name, result in category_results.items():
                f.write(f"Dimension: {dim_name}\n")
                f.write(f"Status: {result['status']}\n")
                
                if result["status"] == "SUCCESS":
                    f.write(f"  - Unique Values: {result['unique_values']}\n")
                    f.write(f"  - Total Revenue: ${result['total_revenue']:,.2f}\n")
                    f.write(f"  - Total Purchases: {result['total_purchases']:,}\n")
                    f.write(f"  - Sample Values: {', '.join(result['sample_values'][:10])}\n")
                    if result['value_details']:
                        f.write(f"  - Top Values by Revenue:\n")
                        for detail in result['value_details']:
                            f.write(f"    • {detail['value']}: ${detail['revenue']:,.2f} ({detail['purchases']} purchases)\n")
                elif result["status"] == "NO_DATA":
                    f.write(f"  - Dimension exists but has no data\n")
                elif result["status"] == "INVALID":
                    f.write(f"  - Dimension does not exist\n")
                else:
                    f.write(f"  - Error: {result.get('error', 'Unknown error')}\n")
                f.write("\n")
    
    print(f"\n{'='*80}")
    print(f"Report saved to: {output_file}")
    print("="*80)

if __name__ == "__main__":
    main()

