"""
Check if Revo has a product type column/dimension in GA4
"""
import os
import pickle
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import RunReportRequest, DateRange, Dimension, Metric
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from datetime import datetime, timedelta

# Configuration
PROPERTY_ID = "325627509"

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

# Initialize client
client = ga4_authenticate()

print("="*80)
print("CHECKING FOR PRODUCT TYPE DIMENSIONS IN REVO GA4")
print("="*80)
print(f"Property ID: {PROPERTY_ID}")
print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
print("="*80)
print()

# List of product type related dimensions to test
product_type_dimensions = [
    "itemType",
    "productType", 
    "product_type",
    "item_type",
    "customEvent:product_type",
    "customEvent:item_type",
    "customEvent:productType",
    "customEvent:itemType",
    # Also check if there are any custom dimensions that might be product type
    # Note: Custom dimensions need to be accessed differently, but let's try common patterns
]

# Also check standard item dimensions that might contain type information
standard_dimensions_to_check = [
    "itemCategory",  # We know this exists
    "itemCategory2",
    "itemCategory3", 
    "itemCategory4",
    "itemCategory5",
    "itemName",
    "itemId",
    "itemVariant",
    "itemBrand",
]

print("Testing Product Type Related Dimensions:")
print("-"*80)

results = []

for dim_name in product_type_dimensions:
    try:
        request = RunReportRequest(
            property=f"properties/{PROPERTY_ID}",
            dimensions=[Dimension(name=dim_name)],
            metrics=[Metric(name="itemRevenue"), Metric(name="purchases")],
            date_ranges=[date_range],
            limit=10
        )
        response = client.run_report(request)
        
        if response.rows:
            # Check if we have actual data (not all empty)
            has_data = False
            total_revenue = 0
            unique_values = set()
            
            for row in response.rows:
                dim_value = row.dimension_values[0].value
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                
                if dim_value and dim_value != "(not set)" and dim_value.strip():
                    unique_values.add(dim_value)
                    if revenue > 0:
                        has_data = True
                        total_revenue += revenue
            
            if has_data and len(unique_values) > 0:
                results.append({
                    "dimension": dim_name,
                    "status": "SUCCESS",
                    "unique_values": len(unique_values),
                    "sample_values": list(unique_values)[:5],
                    "total_revenue": total_revenue
                })
                print(f"✓ {dim_name}: SUCCESS - {len(unique_values)} unique values, ${total_revenue:,.2f} revenue")
                print(f"  Sample values: {', '.join(list(unique_values)[:5])}")
            else:
                results.append({
                    "dimension": dim_name,
                    "status": "NO_DATA",
                    "message": "Dimension exists but has no data"
                })
                print(f"✗ {dim_name}: NO DATA - Dimension exists but all values are empty/NA")
        else:
            results.append({
                "dimension": dim_name,
                "status": "NO_ROWS",
                "message": "No rows returned"
            })
            print(f"✗ {dim_name}: NO ROWS - No data returned")
            
    except Exception as e:
        error_msg = str(e)
        if "400" in error_msg or "Invalid" in error_msg or "not a valid" in error_msg:
            results.append({
                "dimension": dim_name,
                "status": "INVALID",
                "message": "Dimension does not exist"
            })
            print(f"✗ {dim_name}: INVALID - Dimension does not exist")
        else:
            results.append({
                "dimension": dim_name,
                "status": "ERROR",
                "message": error_msg
            })
            print(f"✗ {dim_name}: ERROR - {error_msg}")

print()
print("="*80)
print("SUMMARY")
print("="*80)

successful = [r for r in results if r["status"] == "SUCCESS"]
if successful:
    print(f"\n✓ Found {len(successful)} product type dimension(s):")
    for r in successful:
        print(f"  - {r['dimension']}: {r['unique_values']} unique values, ${r['total_revenue']:,.2f} revenue")
        print(f"    Sample: {', '.join(r['sample_values'])}")
else:
    print("\n✗ No product type dimensions found in Revo GA4 data")
    print("\nNote: Revo uses 'itemCategory' for product categorization instead.")
    print("      This is the standard GA4 dimension for product categories.")

print()
print("="*80)
print("Checking if itemCategory contains type-like information:")
print("-"*80)

# Check itemCategory to see what categories exist (we know this works)
try:
    request = RunReportRequest(
        property=f"properties/{PROPERTY_ID}",
        dimensions=[Dimension(name="itemCategory")],
        metrics=[Metric(name="itemRevenue"), Metric(name="purchases")],
        date_ranges=[date_range],
        limit=50
    )
    response = client.run_report(request)
    
    if response.rows:
        print("\nitemCategory values (this is what Revo uses for product categorization):")
        for i, row in enumerate(response.rows[:20], 1):
            category = row.dimension_values[0].value
            revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
            purchases = int(row.metric_values[1].value) if row.metric_values[1].value else 0
            if category and category != "(not set)":
                print(f"  {i}. {category}: ${revenue:,.2f} ({purchases} purchases)")
except Exception as e:
    print(f"Error checking itemCategory: {e}")

print()
print("="*80)

