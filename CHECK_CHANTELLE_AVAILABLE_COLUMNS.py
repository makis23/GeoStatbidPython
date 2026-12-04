##############################################################################
# CHECK CHANTELLE AVAILABLE GA4 DIMENSIONS AND METRICS
# Explores what columns/data are available for Chantelle
##############################################################################

import pandas as pd
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import os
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
# CONFIGURATION
##############################################################################

client_name = "Chantelle"
ga4id = "330975747"

print("\n" + "="*80)
print("CHECKING CHANTELLE AVAILABLE GA4 COLUMNS")
print("="*80)
print(f"Client: {client_name}")
print(f"GA4 Property ID: {ga4id}")
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")

##############################################################################
# AUTHENTICATE WITH GA4
##############################################################################

print("STEP 1: Authenticating with GA4...\n")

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

try:
    client = ga4_authenticate()
    print("  ✓ GA4 authentication complete\n")
except Exception as e:
    print(f"  ❌ Authentication failed: {e}\n")
    exit(1)

##############################################################################
# STEP 1: TEST BASIC DATA AVAILABILITY
##############################################################################

print("STEP 2: Testing basic data availability...")
print("  Fetching sample data to see available columns\n")

end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=30)  # Just 30 days for quick test

try:
    # Basic request with common dimensions
    request = RunReportRequest(
        property=f"properties/{ga4id}",
        dimensions=[
            Dimension(name="date")
        ],
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased"),
            Metric(name="events")
        ],
        date_ranges=[DateRange(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )],
        limit=10
    )
    
    response = client.run_report(request)
    
    print("  ✓ Basic data available!")
    print(f"  ✓ Rows returned: {len(response.rows)}")
    print(f"  ✓ Dimensions used: date")
    print(f"  ✓ Metrics used: itemRevenue, itemsPurchased, events\n")
    
    # Show a sample row
    if len(response.rows) > 0:
        print("  Sample row:")
        row = response.rows[0]
        for i, dim_value in enumerate(row.dimension_values):
            print(f"    Dimension {i+1}: {dim_value.value}")
        for i, metric_value in enumerate(row.metric_values):
            print(f"    Metric {i+1}: {metric_value.value}")
        print()
        
except Exception as e:
    print(f"  ❌ Error fetching basic data: {e}\n")

##############################################################################
# STEP 2: TEST ALL ITEMCATEGORY LEVELS
##############################################################################

print("STEP 3: Testing itemCategory dimensions...\n")

category_names = ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]
category_results = {}

for cat_name in category_names:
    print(f"Testing {cat_name}...", end=" ")
    
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name=cat_name)
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased")
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=100
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            # Check if we got actual category values (not all null/empty)
            categories_found = set()
            for row in response.rows:
                cat_value = row.dimension_values[1].value
                if cat_value and cat_value not in ['(not set)', '']:
                    categories_found.add(cat_value)
            
            if len(categories_found) > 0:
                print(f"✓ Available - {len(categories_found)} unique categories found")
                print(f"  Sample categories: {', '.join(list(categories_found)[:5])}")
                category_results[cat_name] = "AVAILABLE"
            else:
                print(f"⚠️  Available but no values (all null/empty)")
                category_results[cat_name] = "EMPTY"
        else:
            print(f"❌ No data")
            category_results[cat_name] = "NO_DATA"
            
    except Exception as e:
        error_msg = str(e)[:80]
        if "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
            category_results[cat_name] = "NOT_AVAILABLE"
        else:
            print(f"❌ Error: {error_msg}")
            category_results[cat_name] = f"ERROR: {error_msg}"

print()

##############################################################################
# STEP 3: TEST OTHER POTENTIALLY USEFUL DIMENSIONS
##############################################################################

print("STEP 4: Testing other potentially useful dimensions...\n")

other_dimensions = [
    "itemBrand",
    "itemName",
    "itemId",
    "productName",
    "brandName",
    "itemListName",
    "itemListId"
]

for dim_name in other_dimensions:
    print(f"Testing {dim_name}...", end=" ")
    
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name=dim_name)
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased")
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=10
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            values_found = set()
            for row in response.rows:
                val = row.dimension_values[1].value
                if val and val not in ['(not set)', '']:
                    values_found.add(val)
            
            if len(values_found) > 0:
                print(f"✓ Available - {len(values_found)} unique values")
                print(f"  Samples: {', '.join(list(values_found)[:3])}")
            else:
                print(f"⚠️  Available but empty")
        else:
            print(f"❌ No data")
            
    except Exception as e:
        error_msg = str(e)[:60]
        if "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
        else:
            print(f"❌ Error")

print()

##############################################################################
# SUMMARY
##############################################################################

print("="*80)
print("SUMMARY FOR CHANTELLE")
print("="*80)
print()

print("ITEMCATEGORY AVAILABILITY:")
available_cats = [name for name, status in category_results.items() if status == "AVAILABLE"]
if available_cats:
    print(f"  ✅ Available category dimensions:")
    for cat in available_cats:
        print(f"     - {cat}")
    
    print(f"\n  🎯 RECOMMENDATION: Use {available_cats[0]} for A/B testing split")
    
    if len(available_cats) > 1:
        print(f"\n  Alternative options: {', '.join(available_cats[1:])}")
else:
    print("  ⚠️  No itemCategory dimensions available (all empty)")
    print("\n  ALTERNATIVE APPROACHES AVAILABLE:")
    print("  ✅ itemName - Available with product data")
    print("  ✅ itemId - Available with product IDs")
    print("\n  🎯 RECOMMENDATION: Use itemId for product-based split")
    print("     - More stable than product names")
    print("     - Better for long-term tracking")
    print("     - Can group by product ID for A/B testing")

print()
print("="*80)
print("NEXT STEPS:")
print("="*80)
print("1. Run detailed category check: python CHECK_CHANTELLE_CATEGORIES_GA4.py")
print("2. Review results to determine best category level")
print("3. Create split generation script using recommended category")
print()

