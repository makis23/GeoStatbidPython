##############################################################################
# CHECK OUTDOOR RESEARCH AVAILABLE GA4 DIMENSIONS AND METRICS
# Explores what columns/data are available for Outdoor Research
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

client_name = "Outdoor Research"
ga4id = "359642707"

print("\n" + "="*80)
print("CHECKING OUTDOOR RESEARCH AVAILABLE GA4 COLUMNS")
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
# STEP 2: TEST BASIC DATA AVAILABILITY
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
            Metric(name="itemsPurchased")
        ],
        date_ranges=[DateRange(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )],
        limit=100
    )
    
    response = client.run_report(request)
    print("  ✓ Basic data fetch successful\n")
except Exception as e:
    print(f"  ❌ Error fetching basic data: {e}\n")
    print("  Continuing with category tests...\n")

##############################################################################
# STEP 3: TEST ITEMCATEGORY DIMENSIONS
##############################################################################

print("STEP 3: Testing itemCategory dimensions...")
print("  Testing itemCategory, itemCategory2, itemCategory3, itemCategory4, itemCategory5\n")

category_results = {}
category_names = ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]

for cat_name in category_names:
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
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
        
        # Check if we have data
        values = []
        total_revenue = 0
        total_purchases = 0
        
        for row in response.rows:
            cat_value = row.dimension_values[0].value
            if cat_value and cat_value != "(not set)":
                values.append(cat_value)
                total_revenue += float(row.metric_values[0].value)
                total_purchases += float(row.metric_values[1].value)
        
        if values:
            category_results[cat_name] = {
                "status": "✓ Available with data",
                "unique_count": len(set(values)),
                "samples": values[:5],
                "revenue": total_revenue,
                "purchases": total_purchases
            }
        else:
            category_results[cat_name] = {
                "status": "⚠️ Available but no values (all null/empty)",
                "unique_count": 0,
                "samples": [],
                "revenue": 0,
                "purchases": 0
            }
            
    except Exception as e:
        category_results[cat_name] = {
            "status": f"❌ Error: {str(e)[:80]}",
            "unique_count": 0,
            "samples": [],
            "revenue": 0,
            "purchases": 0
        }

# Print results
for cat_name in category_names:
    result = category_results[cat_name]
    print(f"Testing {cat_name}...")
    print(f"  {result['status']}")
    if result['unique_count'] > 0:
        print(f"  • Unique values: {result['unique_count']}")
        print(f"  • Sample values: {', '.join(result['samples'])}")
        print(f"  • Total Revenue (30 days): ${result['revenue']:,.0f}")
        print(f"  • Total Purchases (30 days): {result['purchases']:,.0f}")
    print()

##############################################################################
# STEP 4: TEST OTHER POTENTIALLY USEFUL DIMENSIONS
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

other_results = {}

for dim_name in other_dimensions:
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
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
            limit=50
        )
        
        response = client.run_report(request)
        
        values = []
        total_revenue = 0
        total_purchases = 0
        
        for row in response.rows:
            value = row.dimension_values[0].value
            if value and value != "(not set)":
                values.append(value)
                total_revenue += float(row.metric_values[0].value)
                total_purchases += float(row.metric_values[1].value)
        
        if values:
            other_results[dim_name] = {
                "status": "✓ Available",
                "unique_count": len(set(values)),
                "samples": list(set(values))[:5],
                "revenue": total_revenue,
                "purchases": total_purchases
            }
        else:
            other_results[dim_name] = {
                "status": "⚠️ Available but empty",
                "unique_count": 0,
                "samples": [],
                "revenue": 0,
                "purchases": 0
            }
            
    except Exception as e:
        other_results[dim_name] = {
            "status": f"❌ Error",
            "unique_count": 0,
            "samples": [],
            "revenue": 0,
            "purchases": 0
        }

# Print results
for dim_name in other_dimensions:
    result = other_results[dim_name]
    print(f"Testing {dim_name}...")
    print(f"  {result['status']}")
    if result['unique_count'] > 0:
        print(f"  • Unique values: {result['unique_count']}")
        print(f"  • Samples: {', '.join(result['samples'])}")
        print(f"  • Total Revenue (30 days): ${result['revenue']:,.0f}")
        print(f"  • Total Purchases (30 days): {result['purchases']:,.0f}")
    print()

##############################################################################
# STEP 5: TEST ALL AVAILABLE COLUMNS INDIVIDUALLY
##############################################################################

print("="*80)
print("STEP 5: Testing ALL available GA4 dimensions and metrics...")
print("="*80)
print()

end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=7)  # Just 7 days for quick test

# Comprehensive list of common GA4 dimensions
all_dimensions = [
    # Date/Time
    "date", "year", "month", "week", "day", "hour", "minute",
    # User
    "userId", "userPseudoId", "sessionId",
    # Traffic Source
    "sessionSource", "sessionMedium", "sessionCampaign", "sessionDefaultChannelGroup",
    "sessionSourceMedium", "firstUserSource", "firstUserMedium", "firstUserCampaign",
    # Geographic
    "country", "region", "city", "continent", "subContinent",
    # Device
    "deviceCategory", "operatingSystem", "operatingSystemVersion", 
    "browser", "browserVersion", "mobileModelName", "mobileBranding",
    # Platform
    "platform", "appVersion",
    # Event
    "eventName",
    # E-commerce Item
    "itemName", "itemId", "itemBrand", "itemVariant", "itemCategory",
    "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5",
    # E-commerce Additional
    "productName", "productSku", "productBrand", "productCategoryHierarchy",
    "productCategoryLevel1", "productCategoryLevel2", "productCategoryLevel3",
    "productCategoryLevel4", "productCategoryLevel5", "productBrandId",
    # E-commerce Transaction
    "transactionId", "affiliation", "coupon", "currency",
    # Custom Dimensions (common ones)
    "customEvent:custom_dimension_1", "customEvent:custom_dimension_2",
    # List
    "itemListName", "itemListId", "itemListPosition",
    # Other
    "pageTitle", "pagePath", "pageLocation", "hostName",
    "contentGroup1", "contentGroup2", "contentGroup3",
    "landingPage", "exitPage",
    # Audience
    "audienceName", "audienceId"
]

# Comprehensive list of common GA4 metrics
all_metrics = [
    # E-commerce
    "itemRevenue", "itemsPurchased", "itemQuantity", 
    "purchaseRevenue", "purchases", "totalUsers", "totalRevenue",
    # Engagement
    "sessions", "engagedSessions", "engagementRate", "averageSessionDuration",
    "bounceRate", "eventCount", "conversions", "totalItems",
    # User
    "activeUsers", "newUsers", "returningUsers",
    # E-commerce details
    "addToCarts", "checkouts", "cartToViewRate",
    "purchaseToViewRate", "addToCartRate"
]

print("  Testing dimensions individually for availability...\n")
print("  (This may take a minute - testing each column)\n")

available_dimensions = []
unavailable_dimensions = []

for dim_name in all_dimensions:
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name=dim_name)],
            metrics=[Metric(name="itemRevenue")],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=10
        )
        response = client.run_report(request)
        
        # Check if we got data
        has_data = False
        unique_values = set()
        sample_values = []
        
        for row in response.rows:
            value = row.dimension_values[0].value
            if value and value != "(not set)":
                has_data = True
                unique_values.add(value)
                if len(sample_values) < 3:
                    sample_values.append(value[:40])
        
        if has_data:
            available_dimensions.append({
                "name": dim_name,
                "unique_count": len(unique_values),
                "samples": sample_values
            })
            status = "✓"
        else:
            status = "⚠️"
            
        print(f"    {status} {dim_name}")
        
    except Exception as e:
        unavailable_dimensions.append(dim_name)
        print(f"    ❌ {dim_name} - Not available")

print("\n" + "="*80)
print("  TESTING METRICS...")
print("="*80 + "\n")

available_metrics = []
unavailable_metrics = []

for metric_name in all_metrics:
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date")],
            metrics=[Metric(name=metric_name)],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=10
        )
        response = client.run_report(request)
        
        # Check if we got data
        total_value = 0
        for row in response.rows:
            value = float(row.metric_values[0].value)
            if value > 0:
                total_value += value
        
        if total_value > 0:
            available_metrics.append({
                "name": metric_name,
                "total": total_value
            })
            status = "✓"
        else:
            status = "⚠️"
            
        print(f"    {status} {metric_name}")
        
    except Exception as e:
        unavailable_metrics.append(metric_name)
        print(f"    ❌ {metric_name} - Not available")

print("\n" + "="*80)
print("  SUMMARY: AVAILABLE COLUMNS WITH DATA")
print("="*80)

print(f"\n  ✓ AVAILABLE DIMENSIONS ({len(available_dimensions)}):")
print("  " + "-"*76)
for dim in available_dimensions:
    print(f"    • {dim['name']}")
    print(f"      - Unique values: {dim['unique_count']}")
    if dim['samples']:
        print(f"      - Samples: {', '.join(dim['samples'])}")
    print()

if unavailable_dimensions:
    print(f"\n  ❌ UNAVAILABLE DIMENSIONS ({len(unavailable_dimensions)}):")
    print("  " + "-"*76)
    for dim in unavailable_dimensions[:20]:  # Show first 20
        print(f"    • {dim}")
    if len(unavailable_dimensions) > 20:
        print(f"    ... and {len(unavailable_dimensions) - 20} more")

print(f"\n  ✓ AVAILABLE METRICS ({len(available_metrics)}):")
print("  " + "-"*76)
for metric in available_metrics:
    print(f"    • {metric['name']} (Total: {metric['total']:,.2f})")

if unavailable_metrics:
    print(f"\n  ❌ UNAVAILABLE METRICS ({len(unavailable_metrics)}):")
    print("  " + "-"*76)
    for metric in unavailable_metrics[:20]:  # Show first 20
        print(f"    • {metric}")
    if len(unavailable_metrics) > 20:
        print(f"    ... and {len(unavailable_metrics) - 20} more")

##############################################################################
# STEP 6: RECOMMENDATION
##############################################################################

print("\n" + "="*80)
print("SUMMARY FOR OUTDOOR RESEARCH")
print("="*80)

# Find best category level
best_category = None
best_category_revenue = 0

for cat_name in category_names:
    if category_results[cat_name]['revenue'] > best_category_revenue:
        best_category = cat_name
        best_category_revenue = category_results[cat_name]['revenue']

if best_category and best_category_revenue > 0:
    print(f"\nITEMCATEGORY AVAILABILITY:")
    print(f"  ✓ Best category level: {best_category}")
    print(f"  • Unique categories: {category_results[best_category]['unique_count']}")
    print(f"  • Revenue (30 days): ${best_category_revenue:,.0f}")
    print(f"\n  RECOMMENDATION: Use {best_category} for split generation")
else:
    print("\n  ⚠️  No itemCategory dimensions available (all empty)")
    print("\n  ALTERNATIVE APPROACHES AVAILABLE:")
    if other_results.get("itemName", {}).get("unique_count", 0) > 0:
        print(f"  ✅ itemName - Available with {other_results['itemName']['unique_count']} unique products")
        print(f"     Revenue (30 days): ${other_results['itemName']['revenue']:,.0f}")
    if other_results.get("itemId", {}).get("unique_count", 0) > 0:
        print(f"  ✅ itemId - Available with {other_results['itemId']['unique_count']} unique product IDs")
        print(f"     Revenue (30 days): ${other_results['itemId']['revenue']:,.0f}")
    if other_results.get("itemBrand", {}).get("unique_count", 0) > 0:
        print(f"  ✅ itemBrand - Available with {other_results['itemBrand']['unique_count']} unique brands")
        print(f"     Revenue (30 days): ${other_results['itemBrand']['revenue']:,.0f}")
    
    print("\n  🎯 RECOMMENDATION:")
    if other_results.get("itemBrand", {}).get("unique_count", 0) > 5:
        print("     Use itemBrand for brand-based split")
        print("     - Good for A/B testing different brand strategies")
    elif other_results.get("itemName", {}).get("unique_count", 0) > 0:
        print("     Use itemName or itemId for product-based split")
        print("     - More stable than product names")
        print("     - Better for long-term tracking")
        print("     - Can group by product ID for A/B testing")

print("\n" + "="*80)
print("NEXT STEPS:")
print("="*80)

if best_category and best_category_revenue > 0:
    print(f"1. Create split generation script using {best_category}")
    print(f"2. Test with small sample first")
    print(f"3. Generate full 6-month split")
else:
    print("1. Consider product-based or brand-based split")
    print("2. Create diagnostic to analyze product/brand distribution")
    print("3. Test grouping strategy")
    if other_results.get("itemBrand", {}).get("unique_count", 0) > 0:
        print("4. Consider brand-based split if brand distribution is balanced")

print("\n" + "="*80)





































