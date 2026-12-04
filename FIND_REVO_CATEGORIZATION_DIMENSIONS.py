##############################################################################
# FIND REVO CATEGORIZATION DIMENSIONS
# Identifies which dimensions can be used for product categorization/splitting
##############################################################################

import pandas as pd
from datetime import datetime, timedelta
import os
import pickle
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
# TEST CATEGORIZATION DIMENSION
##############################################################################

def test_categorization_dimension(client, property_id, dimension_name, date_range):
    """Test a dimension for categorization potential"""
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
            limit=10000  # Get more rows to better understand the dimension
        )
        
        response = client.run_report(request)
        
        if len(response.rows) == 0:
            return False, "No rows returned", {}, []
        
        # Analyze the dimension values
        category_data = defaultdict(lambda: {'revenue': 0, 'purchases': 0, 'items': set(), 'count': 0})
        sample_items = []
        
        for row in response.rows:
            item_name = row.dimension_values[0].value
            category_value = row.dimension_values[1].value
            
            if category_value and category_value.strip() and category_value != "(not set)" and category_value != "(not provided)":
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                purchases = float(row.metric_values[1].value) if row.metric_values[1].value else 0
                
                category_data[category_value]['revenue'] += revenue
                category_data[category_value]['purchases'] += purchases
                category_data[category_value]['items'].add(item_name)
                category_data[category_value]['count'] += 1
                
                # Collect samples
                if len(sample_items) < 20:
                    sample_items.append({
                        'itemName': item_name,
                        'category': category_value,
                        'revenue': revenue,
                        'purchases': purchases
                    })
        
        if len(category_data) == 0:
            return False, "All values are empty/NA", {}, []
        
        # Convert to list and calculate stats
        categories = []
        total_revenue = sum(data['revenue'] for data in category_data.values())
        total_purchases = sum(data['purchases'] for data in category_data.values())
        
        for cat_name, data in category_data.items():
            categories.append({
                'name': cat_name,
                'revenue': data['revenue'],
                'purchases': data['purchases'],
                'unique_items': len(data['items']),
                'count': data['count'],
                'revenue_pct': (data['revenue'] / total_revenue * 100) if total_revenue > 0 else 0,
                'purchases_pct': (data['purchases'] / total_purchases * 100) if total_purchases > 0 else 0
            })
        
        # Sort by revenue
        categories.sort(key=lambda x: x['revenue'], reverse=True)
        
        message = f"{len(categories)} unique values, {len(response.rows)} rows"
        
        return True, message, categories, sample_items
        
    except Exception as e:
        error_msg = str(e)
        if "INVALID_DIMENSION" in error_msg or "dimension" in error_msg.lower():
            return False, f"Invalid dimension: {error_msg[:100]}", {}, []
        else:
            return False, f"Error: {error_msg[:100]}", {}, []

##############################################################################
# MAIN PROCESSING
##############################################################################

REVO_GA4_ID = "325627509"

print("\n" + "="*80)
print("FINDING REVO CATEGORIZATION DIMENSIONS")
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

# Date range (last 12 months for comprehensive analysis)
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=365)
date_range = DateRange(
    start_date=start_date.strftime("%Y-%m-%d"),
    end_date=end_date.strftime("%Y-%m-%d")
)

print(f"Date range: {start_date} to {end_date}\n")

# List of potential categorization dimensions
categorization_dimensions = [
    # Category dimensions (hierarchical)
    "itemCategory",
    "itemCategory2",
    "itemCategory3",
    "itemCategory4",
    "itemCategory5",
    
    # Product attributes
    "itemBrand",
    "itemVariant",
    "itemId",
    "itemSku",
    "itemCode",
    
    # List/collection dimensions
    "itemListName",
    "itemListId",
    "itemListPosition",
    
    # Other product dimensions
    "productId",
    "productSku",
    "productVariant",
    "productBrand",
    "productCategory",
    
    # Custom dimensions (if any)
    "customEvent:product_type",
    "customEvent:collection",
    "customEvent:category",
]

print("Testing categorization dimensions...\n")
print("="*80)

results = []

for dim_name in categorization_dimensions:
    print(f"Testing: {dim_name}...", end=" ", flush=True)
    success, message, categories, samples = test_categorization_dimension(
        client, REVO_GA4_ID, dim_name, date_range
    )
    
    if success:
        print(f"✓ {message}")
        results.append({
            'dimension': dim_name,
            'status': 'SUCCESS',
            'message': message,
            'categories': categories,
            'samples': samples,
            'category_count': len(categories)
        })
    else:
        print(f"✗ {message}")
        results.append({
            'dimension': dim_name,
            'status': 'FAILED',
            'message': message,
            'categories': [],
            'samples': [],
            'category_count': 0
        })

print("\n" + "="*80)

# Get all available dimensions from metadata to find any we might have missed
print("\nChecking metadata for additional categorization dimensions...\n")

try:
    metadata = client.get_metadata(name=f"properties/{REVO_GA4_ID}/metadata")
    
    # Find dimensions that might be useful for categorization
    tested_dims = set(categorization_dimensions)
    additional_dims = []
    
    for dimension in metadata.dimensions:
        dim_name = dimension.api_name.lower()
        dim_api = dimension.api_name
        
        # Look for category, brand, type, collection, group, etc.
        if any(keyword in dim_name for keyword in [
            'category', 'brand', 'type', 'collection', 'group', 
            'class', 'segment', 'division', 'line', 'series'
        ]):
            if dim_api not in tested_dims:
                additional_dims.append(dim_api)
    
    if additional_dims:
        print(f"Found {len(additional_dims)} additional potential categorization dimensions:")
        for dim_name in additional_dims[:10]:  # Show first 10
            print(f"  • {dim_name}")
        if len(additional_dims) > 10:
            print(f"  ... and {len(additional_dims) - 10} more")
        print()
        
        # Test the additional dimensions (limit to first 20 to avoid too many API calls)
        for dim_name in additional_dims[:20]:
            print(f"Testing: {dim_name}...", end=" ", flush=True)
            success, message, categories, samples = test_categorization_dimension(
                client, REVO_GA4_ID, dim_name, date_range
            )
            
            if success:
                print(f"✓ {message}")
                results.append({
                    'dimension': dim_name,
                    'status': 'SUCCESS',
                    'message': message,
                    'categories': categories,
                    'samples': samples,
                    'category_count': len(categories)
                })
            else:
                print(f"✗ {message}")
                results.append({
                    'dimension': dim_name,
                    'status': 'FAILED',
                    'message': message,
                    'categories': [],
                    'samples': [],
                    'category_count': 0
                })
    else:
        print("No additional categorization dimensions found in metadata.\n")
        
except Exception as e:
    print(f"  ⚠ Could not fetch metadata: {e}\n")

# Generate report
output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_CATEGORIZATION_DIMENSIONS_REPORT.txt"
)

successful_dims = [r for r in results if r['status'] == 'SUCCESS']
failed_dims = [r for r in results if r['status'] == 'FAILED']

# Sort successful by category count (descending)
successful_dims.sort(key=lambda x: x['category_count'], reverse=True)

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("REVO CATEGORIZATION DIMENSIONS REPORT\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"Date Range: {start_date} to {end_date}\n")
    f.write(f"Total Dimensions Tested: {len(results)}\n")
    f.write(f"Successful: {len(successful_dims)}\n")
    f.write(f"Failed: {len(failed_dims)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Summary of successful dimensions
    f.write("SUMMARY - SUCCESSFUL CATEGORIZATION DIMENSIONS\n")
    f.write("="*80 + "\n\n")
    f.write(f"{'Dimension':<30} {'Categories':<15} {'Status':<20}\n")
    f.write("-"*80 + "\n")
    for result in successful_dims:
        f.write(f"{result['dimension']:<30} {result['category_count']:<15} {result['message']:<20}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Detailed results for each successful dimension
    for result in successful_dims:
        f.write(f"DIMENSION: {result['dimension']}\n")
        f.write("="*80 + "\n")
        f.write(f"Status: {result['status']}\n")
        f.write(f"Message: {result['message']}\n")
        f.write(f"Total Categories: {result['category_count']}\n\n")
        
        if result['categories']:
            f.write("CATEGORIES (sorted by revenue):\n")
            f.write("-"*80 + "\n")
            f.write(f"{'Category Name':<40} {'Revenue':<15} {'Revenue %':<12} {'Purchases':<12} {'Items':<10}\n")
            f.write("-"*80 + "\n")
            
            for cat in result['categories']:
                cat_name = cat['name'][:38] + "..." if len(cat['name']) > 40 else cat['name']
                f.write(f"{cat_name:<40} ${cat['revenue']:<14.2f} {cat['revenue_pct']:<11.2f}% {cat['purchases']:<12.0f} {cat['unique_items']:<10}\n")
            
            f.write("\n")
            
            # Show sample items
            if result['samples']:
                f.write("SAMPLE ITEMS:\n")
                f.write("-"*80 + "\n")
                f.write(f"{'Item Name':<50} {'Category':<30} {'Revenue':<15} {'Purchases':<10}\n")
                f.write("-"*80 + "\n")
                for sample in result['samples'][:20]:
                    item_name = sample['itemName'][:48] + "..." if len(sample['itemName']) > 50 else sample['itemName']
                    cat_name = sample['category'][:28] + "..." if len(sample['category']) > 30 else sample['category']
                    f.write(f"{item_name:<50} {cat_name:<30} ${sample['revenue']:<14.2f} {sample['purchases']:<10.0f}\n")
        
        f.write("\n" + "="*80 + "\n\n")
    
    # Failed dimensions
    if failed_dims:
        f.write("\n" + "="*80 + "\n")
        f.write("FAILED DIMENSIONS\n")
        f.write("="*80 + "\n\n")
        for result in failed_dims:
            f.write(f"Dimension: {result['dimension']}\n")
            f.write(f"Status: {result['status']}\n")
            f.write(f"Message: {result['message']}\n")
            f.write("\n")

# Print summary
print("\n" + "="*80)
print("SUMMARY")
print("="*80)
print(f"\nTotal Dimensions Tested: {len(results)}")
print(f"Successful: {len(successful_dims)}")
print(f"Failed: {len(failed_dims)}")

if successful_dims:
    print("\n" + "="*80)
    print("ALL SUCCESSFUL CATEGORIZATION DIMENSIONS")
    print("="*80)
    print(f"\nTotal Successful Dimensions: {len(successful_dims)}\n")
    
    # Show ALL categories for ALL successful dimensions
    for result in successful_dims:
        print("\n" + "="*80)
        print(f"DIMENSION: {result['dimension']}")
        print("="*80)
        print(f"Total Categories: {result['category_count']}")
        print(f"Status: {result['message']}\n")
        
        if result['categories']:
            print("ALL CATEGORIES (sorted by revenue):")
            print("-"*80)
            print(f"{'#':<5} {'Category Name':<50} {'Revenue':<20} {'Revenue %':<12} {'Purchases':<15} {'Items':<10}")
            print("-"*80)
            
            total_revenue = sum(cat['revenue'] for cat in result['categories'])
            total_purchases = sum(cat['purchases'] for cat in result['categories'])
            
            for i, cat in enumerate(result['categories'], 1):
                cat_name = cat['name'][:48] + "..." if len(cat['name']) > 50 else cat['name']
                print(f"{i:<5} {cat_name:<50} ${cat['revenue']:<19,.2f} {cat['revenue_pct']:<11.2f}% {cat['purchases']:<15,.0f} {cat['unique_items']:<10}")
            
            print("-"*80)
            print(f"{'TOTAL':<5} {'':<50} ${total_revenue:<19,.2f} {'100.00%':<12} {total_purchases:<15,.0f} {'':<10}")
        else:
            print("No categories found.")
    
    print("\n" + "="*80)
    print("\nRECOMMENDATIONS FOR A/B TEST SPLITS:")
    print("="*80)
    
    # Analyze which dimensions are best for splitting
    good_for_splitting = []
    for result in successful_dims:
        if result['category_count'] >= 2 and result['category_count'] <= 50:  # Good range for splitting
            # Check balance potential
            if result['categories']:
                top_cat_revenue_pct = result['categories'][0]['revenue_pct']
                # Good if no single category dominates too much
                if top_cat_revenue_pct < 60:  # No category > 60% of revenue
                    good_for_splitting.append(result)
    
    if good_for_splitting:
        print("\nDimensions suitable for A/B test splits (2-50 categories, balanced revenue):")
        for result in good_for_splitting:
            print(f"\n✓ {result['dimension']} ({result['category_count']} categories)")
            print(f"  All categories by revenue:")
            for i, cat in enumerate(result['categories'], 1):
                print(f"    {i}. {cat['name']}: ${cat['revenue']:,.2f} ({cat['revenue_pct']:.1f}%)")
    else:
        print("\nNote: Review the detailed report to identify dimensions suitable for splitting.")

print(f"\n\nDetailed report saved to: {output_file}")
print("\n" + "="*80 + "\n")

