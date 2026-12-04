##############################################################################
# CHECK REVO AVAILABLE GA4 DIMENSIONS AND METRICS
# Explores ALL columns/data available for Revo client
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

client_name = "Revo"
ga4id = "325627509"

output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_COLUMNS_REPORT.txt"
)

print("\n" + "="*80)
print("CHECKING REVO AVAILABLE GA4 COLUMNS - COMPREHENSIVE REPORT")
print("="*80)
print(f"Client: {client_name}")
print(f"GA4 Property ID: {ga4id}")
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")

# Store results
results = {
    "itemCategories": {},
    "productDimensions": {},
    "metrics": {},
    "otherDimensions": {},
    "sampleData": []
}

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
# STEP 1: GET ALL AVAILABLE DIMENSIONS AND METRICS FROM METADATA API
##############################################################################

print("STEP 2: Fetching ALL available dimensions and metrics from GA4 metadata API...")
print("  This will retrieve the complete list of all available columns\n")

all_dimensions = []
all_metrics = []

try:
    # Get metadata for this property
    metadata = client.get_metadata(name=f"properties/{ga4id}/metadata")
    
    print(f"  ✓ Metadata retrieved successfully!\n")
    
    # Extract all dimensions
    print("  Extracting dimensions...")
    for dimension in metadata.dimensions:
        all_dimensions.append({
            "name": dimension.api_name,
            "ui_name": dimension.ui_name,
            "description": dimension.description,
            "category": dimension.category
        })
    
    print(f"  ✓ Found {len(all_dimensions)} total dimensions\n")
    
    # Extract all metrics
    print("  Extracting metrics...")
    for metric in metadata.metrics:
        all_metrics.append({
            "name": metric.api_name,
            "ui_name": metric.ui_name,
            "description": metric.description,
            "type": metric.type_.name if hasattr(metric.type_, 'name') else str(metric.type_),
            "category": metric.category
        })
    
    print(f"  ✓ Found {len(all_metrics)} total metrics\n")
    
    results["metadata"] = {
        "dimensions": all_dimensions,
        "metrics": all_metrics,
        "total_dimensions": len(all_dimensions),
        "total_metrics": len(all_metrics)
    }
    
except Exception as e:
    print(f"  ⚠️  Could not fetch metadata API: {e}")
    print(f"  Will test using known dimension/metric lists instead\n")
    all_dimensions = []
    all_metrics = []

##############################################################################
# STEP 1B: TEST BASIC DATA AVAILABILITY
##############################################################################

print("STEP 2B: Testing basic data availability...")
print("  Fetching sample data to verify connection\n")

end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=90)  # 90 days for more comprehensive check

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
# STEP 3: TEST ALL AVAILABLE DIMENSIONS
##############################################################################

print("STEP 3: Testing ALL available dimensions for Revo...")
print(f"  Testing {len(all_dimensions) if all_dimensions else 'known'} dimensions\n")

if all_dimensions:
    # Test each dimension from metadata
    tested_dimensions = {}
    successful_dimensions = []
    failed_dimensions = []
    
    # Group by category for better organization
    dimensions_by_category = {}
    for dim in all_dimensions:
        category = dim.get("category", "UNCATEGORIZED")
        if category not in dimensions_by_category:
            dimensions_by_category[category] = []
        dimensions_by_category[category].append(dim)
    
    print(f"  Dimensions organized into {len(dimensions_by_category)} categories\n")
    
    # Test dimensions by category (sample from each category to avoid timeout)
    total_to_test = min(100, len(all_dimensions))  # Test up to 100 dimensions
    tested_count = 0
    
    for category, dims in dimensions_by_category.items():
        if tested_count >= total_to_test:
            break
            
        print(f"  Testing category: {category} ({len(dims)} dimensions)")
        # Test first few from each category
        for dim in dims[:min(10, len(dims))]:
            if tested_count >= total_to_test:
                break
                
            dim_name = dim["name"]
            print(f"    Testing {dim_name}...", end=" ")
            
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
                        print(f"✓ AVAILABLE ({len(values_found)} unique values)")
                        successful_dimensions.append({
                            "name": dim_name,
                            "ui_name": dim.get("ui_name", ""),
                            "description": dim.get("description", ""),
                            "category": category,
                            "values_found": len(values_found),
                            "samples": list(values_found)[:5]
                        })
                    else:
                        print(f"⚠️  Available but empty")
                        successful_dimensions.append({
                            "name": dim_name,
                            "ui_name": dim.get("ui_name", ""),
                            "description": dim.get("description", ""),
                            "category": category,
                            "values_found": 0,
                            "samples": []
                        })
                else:
                    print(f"⚠️  No data")
                    successful_dimensions.append({
                        "name": dim_name,
                        "ui_name": dim.get("ui_name", ""),
                        "description": dim.get("description", ""),
                        "category": category,
                        "values_found": 0,
                        "samples": []
                    })
                
                tested_dimensions[dim_name] = "AVAILABLE"
                
            except Exception as e:
                error_msg = str(e)
                if "not a valid dimension" in error_msg.lower():
                    print(f"❌ Not available")
                    failed_dimensions.append({
                        "name": dim_name,
                        "ui_name": dim.get("ui_name", ""),
                        "category": category,
                        "reason": "Not valid dimension"
                    })
                    tested_dimensions[dim_name] = "NOT_AVAILABLE"
                else:
                    print(f"❌ Error")
                    failed_dimensions.append({
                        "name": dim_name,
                        "ui_name": dim.get("ui_name", ""),
                        "category": category,
                        "reason": error_msg[:100]
                    })
                    tested_dimensions[dim_name] = "ERROR"
            
            tested_count += 1
        
        print()
    
    results["all_dimensions"] = {
        "total": len(all_dimensions),
        "tested": len(tested_dimensions),
        "successful": successful_dimensions,
        "failed": failed_dimensions,
        "by_category": dimensions_by_category
    }
    
    print(f"\n  ✓ Tested {len(tested_dimensions)} dimensions")
    print(f"  ✓ {len(successful_dimensions)} available")
    print(f"  ✓ {len(failed_dimensions)} not available/failed\n")
else:
    print("  ⚠️  No metadata available, will test known dimensions only\n")

##############################################################################
# STEP 4: TEST ALL AVAILABLE METRICS
##############################################################################

print("STEP 4: Testing ALL available metrics for Revo...")
print(f"  Testing {len(all_metrics) if all_metrics else 'known'} metrics\n")

if all_metrics:
    # Test each metric from metadata
    tested_metrics = {}
    successful_metrics = []
    failed_metrics = []
    
    # Group by category
    metrics_by_category = {}
    for metric in all_metrics:
        category = metric.get("category", "UNCATEGORIZED")
        if category not in metrics_by_category:
            metrics_by_category[category] = []
        metrics_by_category[category].append(metric)
    
    print(f"  Metrics organized into {len(metrics_by_category)} categories\n")
    
    # Test metrics by category (sample from each)
    total_to_test = min(100, len(all_metrics))
    tested_count = 0
    
    for category, metrics in metrics_by_category.items():
        if tested_count >= total_to_test:
            break
            
        print(f"  Testing category: {category} ({len(metrics)} metrics)")
        for metric in metrics[:min(10, len(metrics))]:
            if tested_count >= total_to_test:
                break
                
            metric_name = metric["name"]
            print(f"    Testing {metric_name}...", end=" ")
            
            try:
                request = RunReportRequest(
                    property=f"properties/{ga4id}",
                    dimensions=[
                        Dimension(name="date")
                    ],
                    metrics=[
                        Metric(name=metric_name)
                    ],
                    date_ranges=[DateRange(
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=end_date.strftime("%Y-%m-%d")
                    )],
                    limit=10
                )
                
                response = client.run_report(request)
                
                if len(response.rows) > 0:
                    total_value = 0
                    for row in response.rows:
                        try:
                            total_value += float(row.metric_values[0].value)
                        except:
                            pass
                    
                    print(f"✓ AVAILABLE (Total: {total_value:,.2f})")
                    successful_metrics.append({
                        "name": metric_name,
                        "ui_name": metric.get("ui_name", ""),
                        "description": metric.get("description", ""),
                        "type": metric.get("type", ""),
                        "category": category,
                        "total_value": total_value
                    })
                else:
                    print(f"⚠️  Available but no data")
                    successful_metrics.append({
                        "name": metric_name,
                        "ui_name": metric.get("ui_name", ""),
                        "description": metric.get("description", ""),
                        "type": metric.get("type", ""),
                        "category": category,
                        "total_value": 0
                    })
                
                tested_metrics[metric_name] = "AVAILABLE"
                
            except Exception as e:
                error_msg = str(e)
                if "not a valid metric" in error_msg.lower():
                    print(f"❌ Not available")
                    failed_metrics.append({
                        "name": metric_name,
                        "ui_name": metric.get("ui_name", ""),
                        "category": category,
                        "reason": "Not valid metric"
                    })
                    tested_metrics[metric_name] = "NOT_AVAILABLE"
                else:
                    print(f"❌ Error")
                    failed_metrics.append({
                        "name": metric_name,
                        "ui_name": metric.get("ui_name", ""),
                        "category": category,
                        "reason": error_msg[:100]
                    })
                    tested_metrics[metric_name] = "ERROR"
            
            tested_count += 1
        
        print()
    
    results["all_metrics"] = {
        "total": len(all_metrics),
        "tested": len(tested_metrics),
        "successful": successful_metrics,
        "failed": failed_metrics,
        "by_category": metrics_by_category
    }
    
    print(f"\n  ✓ Tested {len(tested_metrics)} metrics")
    print(f"  ✓ {len(successful_metrics)} available")
    print(f"  ✓ {len(failed_metrics)} not available/failed\n")
else:
    print("  ⚠️  No metadata available, will test known metrics only\n")

##############################################################################
# STEP 5: TEST ALL ITEMCATEGORY LEVELS
##############################################################################

print("STEP 5: Testing specific itemCategory dimensions (detailed check)...\n")

category_names = ["itemCategory", "itemCategory2", "itemCategory3", "itemCategory4", "itemCategory5"]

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
            limit=1000  # Get more samples
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            # Check if we got actual category values (not all null/empty)
            categories_found = set()
            total_revenue = 0
            total_purchases = 0
            
            for row in response.rows:
                cat_value = row.dimension_values[1].value
                if cat_value and cat_value not in ['(not set)', '']:
                    categories_found.add(cat_value)
                    # Sum revenue
                    try:
                        total_revenue += float(row.metric_values[0].value)
                        total_purchases += int(row.metric_values[1].value)
                    except:
                        pass
            
            if len(categories_found) > 0:
                print(f"✓ AVAILABLE - {len(categories_found)} unique categories found")
                print(f"  Total Revenue: ${total_revenue:,.2f}")
                print(f"  Total Purchases: {total_purchases:,}")
                print(f"  Sample categories: {', '.join(list(categories_found)[:10])}")
                
                results["itemCategories"][cat_name] = {
                    "status": "AVAILABLE",
                    "count": len(categories_found),
                    "revenue": total_revenue,
                    "purchases": total_purchases,
                    "samples": list(categories_found)[:20]
                }
            else:
                print(f"⚠️  Available but no values (all null/empty)")
                results["itemCategories"][cat_name] = {"status": "EMPTY"}
        else:
            print(f"❌ No data")
            results["itemCategories"][cat_name] = {"status": "NO_DATA"}
            
    except Exception as e:
        error_msg = str(e)
        if "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
            results["itemCategories"][cat_name] = {"status": "NOT_AVAILABLE", "error": error_msg[:100]}
        else:
            print(f"❌ Error: {error_msg[:80]}")
            results["itemCategories"][cat_name] = {"status": "ERROR", "error": error_msg[:100]}

print()

##############################################################################
# STEP 6: TEST PRODUCT-RELATED DIMENSIONS (KNOWN ONES)
##############################################################################

print("STEP 6: Testing specific product-related dimensions (detailed check)...\n")

product_dimensions = [
    "itemBrand",
    "itemName",
    "itemId",
    "productName",
    "productId",
    "brandName",
    "itemListName",
    "itemListId",
    "itemVariant",
    "itemCategoryHierarchy",
    "productBrand",
    "productCategory",
    "productCategoryHierarchy"
]

for dim_name in product_dimensions:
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
            limit=100
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            values_found = set()
            total_revenue = 0
            total_purchases = 0
            
            for row in response.rows:
                val = row.dimension_values[1].value
                if val and val not in ['(not set)', '']:
                    values_found.add(val)
                    try:
                        total_revenue += float(row.metric_values[0].value)
                        total_purchases += int(row.metric_values[1].value)
                    except:
                        pass
            
            if len(values_found) > 0:
                print(f"✓ AVAILABLE - {len(values_found)} unique values")
                print(f"  Revenue: ${total_revenue:,.2f}, Purchases: {total_purchases:,}")
                print(f"  Samples: {', '.join(list(values_found)[:3])}")
                
                results["productDimensions"][dim_name] = {
                    "status": "AVAILABLE",
                    "count": len(values_found),
                    "revenue": total_revenue,
                    "purchases": total_purchases,
                    "samples": list(values_found)[:10]
                }
            else:
                print(f"⚠️  Available but empty")
                results["productDimensions"][dim_name] = {"status": "EMPTY"}
        else:
            print(f"❌ No data")
            results["productDimensions"][dim_name] = {"status": "NO_DATA"}
            
    except Exception as e:
        error_msg = str(e)
        if "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
            results["productDimensions"][dim_name] = {"status": "NOT_AVAILABLE"}
        else:
            print(f"❌ Error: {error_msg[:60]}")
            results["productDimensions"][dim_name] = {"status": "ERROR", "error": error_msg[:100]}

print()

##############################################################################
# STEP 7: TEST KNOWN METRICS (IF METADATA NOT AVAILABLE)
##############################################################################

print("STEP 7: Testing specific metrics (detailed check)...\n")

test_metrics = [
    "itemRevenue",
    "itemsPurchased",
    "itemListClickEvents",
    "itemListViews",
    "itemPromotionClickEvents",
    "itemPromotionViews",
    "itemViewEvents",
    "itemQuantity",
    "itemRefundAmount",
    "itemRefundQuantity",
    "events",
    "totalUsers",
    "sessions",
    "conversions",
    "totalRevenue",
    "purchaseRevenue",
    "ecommercePurchases"
]

for metric_name in test_metrics:
    print(f"Testing {metric_name}...", end=" ")
    
    try:
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[
                Dimension(name="date")
            ],
            metrics=[
                Metric(name=metric_name)
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=10
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            total_value = 0
            for row in response.rows:
                try:
                    total_value += float(row.metric_values[0].value)
                except:
                    pass
            
            print(f"✓ AVAILABLE - Total: {total_value:,.2f}")
            results["metrics"][metric_name] = {
                "status": "AVAILABLE",
                "total": total_value
            }
        else:
            print(f"⚠️  Available but no data")
            results["metrics"][metric_name] = {"status": "NO_DATA"}
            
    except Exception as e:
        error_msg = str(e)
        if "not a valid metric" in error_msg.lower() or "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
            results["metrics"][metric_name] = {"status": "NOT_AVAILABLE"}
        else:
            print(f"❌ Error: {error_msg[:60]}")
            results["metrics"][metric_name] = {"status": "ERROR", "error": error_msg[:100]}

print()

##############################################################################
# STEP 8: TEST OTHER KNOWN DIMENSIONS (IF METADATA NOT AVAILABLE)
##############################################################################

print("STEP 8: Testing other potentially useful dimensions (detailed check)...\n")

other_dimensions = [
    "country",
    "region",
    "city",
    "deviceCategory",
    "browser",
    "operatingSystem",
    "channelGroup",
    "source",
    "medium",
    "campaignName",
    "sessionSourceMedium",
    "eventName",
    "pageTitle",
    "pagePath",
    "landingPage",
    "transactionId",
    "currency",
    "unifiedPageScreen",
    "unifiedScreenClass",
    "unifiedPagePath",
    "unifiedPageScreenClass"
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
                print(f"✓ AVAILABLE - {len(values_found)} unique values")
                print(f"  Samples: {', '.join(list(values_found)[:3])}")
                results["otherDimensions"][dim_name] = {
                    "status": "AVAILABLE",
                    "count": len(values_found),
                    "samples": list(values_found)[:10]
                }
            else:
                print(f"⚠️  Available but empty")
                results["otherDimensions"][dim_name] = {"status": "EMPTY"}
        else:
            print(f"❌ No data")
            results["otherDimensions"][dim_name] = {"status": "NO_DATA"}
            
    except Exception as e:
        error_msg = str(e)
        if "not a valid dimension" in error_msg.lower():
            print(f"❌ Not available")
            results["otherDimensions"][dim_name] = {"status": "NOT_AVAILABLE"}
        else:
            print(f"❌ Error: {error_msg[:60]}")
            results["otherDimensions"][dim_name] = {"status": "ERROR", "error": error_msg[:100]}

print()

##############################################################################
# STEP 9: GET SAMPLE DATA WITH ALL AVAILABLE DIMENSIONS
##############################################################################

print("STEP 9: Fetching sample data with multiple dimensions...\n")

try:
    # Try to get a comprehensive sample with all key dimensions
    available_dims = []
    
    # Add available itemCategory
    for cat in category_names:
        if cat in results["itemCategories"] and results["itemCategories"][cat].get("status") == "AVAILABLE":
            available_dims.append(cat)
            break
    
    # Add other available dimensions
    if "itemBrand" in results["productDimensions"] and results["productDimensions"]["itemBrand"].get("status") == "AVAILABLE":
        available_dims.append("itemBrand")
    if "itemName" in results["productDimensions"] and results["productDimensions"]["itemName"].get("status") == "AVAILABLE":
        available_dims.append("itemName")
    
    if available_dims:
        dim_list = [Dimension(name="date")] + [Dimension(name=d) for d in available_dims[:3]]  # Max 4 dimensions
        
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=dim_list,
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased")
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=20
        )
        
        response = client.run_report(request)
        
        if len(response.rows) > 0:
            print(f"  ✓ Sample data with {len(dim_list)} dimensions:")
            print(f"    Dimensions: {[d.name for d in dim_list]}")
            print(f"    Sample rows: {len(response.rows)}\n")
            
            # Show first 3 rows
            for i, row in enumerate(response.rows[:3]):
                print(f"    Row {i+1}:")
                for j, dim_value in enumerate(row.dimension_values):
                    print(f"      {dim_list[j].name}: {dim_value.value}")
                print(f"      Revenue: ${row.metric_values[0].value}")
                print(f"      Purchases: {row.metric_values[1].value}")
                print()
            
            results["sampleData"] = {
                "dimensions": [d.name for d in dim_list],
                "row_count": len(response.rows)
            }
            
except Exception as e:
    print(f"  ⚠️  Error fetching sample data: {e}\n")

##############################################################################
# GENERATE COMPREHENSIVE REPORT
##############################################################################

print("="*80)
print("GENERATING COMPREHENSIVE REPORT...")
print("="*80)

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("REVO - COMPREHENSIVE GA4 COLUMNS REPORT\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"GA4 Property ID: {ga4id}\n")
    f.write(f"Analysis Period: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    # Metadata Summary Section
    if "metadata" in results:
        f.write("METADATA SUMMARY:\n")
        f.write("-"*80 + "\n")
        f.write(f"Total Dimensions Found: {results['metadata']['total_dimensions']}\n")
        f.write(f"Total Metrics Found: {results['metadata']['total_metrics']}\n")
        f.write("\n" + "-"*80 + "\n\n")
        
        # Complete list of ALL dimensions (from metadata)
        f.write("COMPLETE LIST OF ALL DIMENSIONS (from GA4 metadata):\n")
        f.write("-"*80 + "\n")
        dimensions_by_category_full = {}
        for dim in results['metadata']['dimensions']:
            category = dim.get('category', 'UNCATEGORIZED')
            if category not in dimensions_by_category_full:
                dimensions_by_category_full[category] = []
            dimensions_by_category_full[category].append(dim)
        
        for category, dims in sorted(dimensions_by_category_full.items()):
            f.write(f"\n{category} ({len(dims)} dimensions):\n")
            for dim in sorted(dims, key=lambda x: x['name']):
                f.write(f"  • {dim['name']}")
                if dim.get('ui_name') and dim['ui_name'] != dim['name']:
                    f.write(f" ({dim['ui_name']})")
                f.write("\n")
                if dim.get('description'):
                    f.write(f"    {dim['description'][:150]}\n")
        
        f.write("\n" + "-"*80 + "\n\n")
        
        # Complete list of ALL metrics (from metadata)
        f.write("COMPLETE LIST OF ALL METRICS (from GA4 metadata):\n")
        f.write("-"*80 + "\n")
        metrics_by_category_full = {}
        for metric in results['metadata']['metrics']:
            category = metric.get('category', 'UNCATEGORIZED')
            if category not in metrics_by_category_full:
                metrics_by_category_full[category] = []
            metrics_by_category_full[category].append(metric)
        
        for category, metrics in sorted(metrics_by_category_full.items()):
            f.write(f"\n{category} ({len(metrics)} metrics):\n")
            for metric in sorted(metrics, key=lambda x: x['name']):
                f.write(f"  • {metric['name']}")
                if metric.get('ui_name') and metric['ui_name'] != metric['name']:
                    f.write(f" ({metric['ui_name']})")
                if metric.get('type'):
                    f.write(f" [{metric['type']}]")
                f.write("\n")
                if metric.get('description'):
                    f.write(f"    {metric['description'][:150]}\n")
        
        f.write("\n" + "-"*80 + "\n\n")
    
    # All Dimensions Section (from metadata)
    if "all_dimensions" in results:
        f.write("ALL AVAILABLE DIMENSIONS (from GA4 metadata):\n")
        f.write("-"*80 + "\n")
        f.write(f"Total Dimensions: {results['all_dimensions']['total']}\n")
        f.write(f"Tested: {results['all_dimensions']['tested']}\n")
        f.write(f"Available: {len(results['all_dimensions']['successful'])}\n")
        f.write(f"Not Available/Failed: {len(results['all_dimensions']['failed'])}\n\n")
        
        # Group by category
        successful_by_category = {}
        for dim in results['all_dimensions']['successful']:
            cat = dim.get('category', 'UNCATEGORIZED')
            if cat not in successful_by_category:
                successful_by_category[cat] = []
            successful_by_category[cat].append(dim)
        
        for category, dims in successful_by_category.items():
            f.write(f"\n{category} ({len(dims)} dimensions):\n")
            for dim in dims:
                f.write(f"  • {dim['name']} ({dim.get('ui_name', 'N/A')})\n")
                if dim.get('description'):
                    f.write(f"    Description: {dim['description'][:100]}...\n")
                if dim.get('values_found', 0) > 0:
                    f.write(f"    Values: {dim['values_found']} unique")
                    if dim.get('samples'):
                        f.write(f" (Samples: {', '.join(dim['samples'][:3])})")
                    f.write("\n")
        
        f.write("\n" + "-"*80 + "\n\n")
    
    # All Metrics Section (from metadata)
    if "all_metrics" in results:
        f.write("ALL AVAILABLE METRICS (from GA4 metadata):\n")
        f.write("-"*80 + "\n")
        f.write(f"Total Metrics: {results['all_metrics']['total']}\n")
        f.write(f"Tested: {results['all_metrics']['tested']}\n")
        f.write(f"Available: {len(results['all_metrics']['successful'])}\n")
        f.write(f"Not Available/Failed: {len(results['all_metrics']['failed'])}\n\n")
        
        # Group by category
        successful_by_category = {}
        for metric in results['all_metrics']['successful']:
            cat = metric.get('category', 'UNCATEGORIZED')
            if cat not in successful_by_category:
                successful_by_category[cat] = []
            successful_by_category[cat].append(metric)
        
        for category, metrics in successful_by_category.items():
            f.write(f"\n{category} ({len(metrics)} metrics):\n")
            for metric in metrics:
                f.write(f"  • {metric['name']} ({metric.get('ui_name', 'N/A')})\n")
                if metric.get('description'):
                    f.write(f"    Description: {metric['description'][:100]}...\n")
                if metric.get('type'):
                    f.write(f"    Type: {metric['type']}\n")
                if metric.get('total_value', 0) > 0:
                    f.write(f"    Total Value: {metric['total_value']:,.2f}\n")
        
        f.write("\n" + "-"*80 + "\n\n")
    
    # ItemCategory Section
    f.write("ITEMCATEGORY DIMENSIONS:\n")
    f.write("-"*80 + "\n")
    available_cats = []
    for cat_name in category_names:
        status = results["itemCategories"].get(cat_name, {}).get("status", "NOT_TESTED")
        f.write(f"\n{cat_name}:\n")
        f.write(f"  Status: {status}\n")
        
        if status == "AVAILABLE":
            info = results["itemCategories"][cat_name]
            f.write(f"  ✓ Unique Categories: {info.get('count', 0)}\n")
            f.write(f"  ✓ Total Revenue: ${info.get('revenue', 0):,.2f}\n")
            f.write(f"  ✓ Total Purchases: {info.get('purchases', 0):,}\n")
            f.write(f"  Sample Categories: {', '.join(info.get('samples', [])[:20])}\n")
            available_cats.append(cat_name)
        elif status == "EMPTY":
            f.write(f"  ⚠️  Dimension exists but contains no values\n")
        elif status == "NOT_AVAILABLE":
            f.write(f"  ❌ Dimension not available in GA4\n")
        elif status == "ERROR":
            f.write(f"  ❌ Error: {results['itemCategories'][cat_name].get('error', 'Unknown error')}\n")
    
    f.write("\n" + "-"*80 + "\n\n")
    
    # Product Dimensions Section
    f.write("PRODUCT-RELATED DIMENSIONS:\n")
    f.write("-"*80 + "\n")
    available_product_dims = []
    for dim_name in product_dimensions:
        if dim_name in results["productDimensions"]:
            status = results["productDimensions"][dim_name].get("status", "NOT_TESTED")
            f.write(f"\n{dim_name}:\n")
            f.write(f"  Status: {status}\n")
            
            if status == "AVAILABLE":
                info = results["productDimensions"][dim_name]
                f.write(f"  ✓ Unique Values: {info.get('count', 0)}\n")
                f.write(f"  ✓ Total Revenue: ${info.get('revenue', 0):,.2f}\n")
                f.write(f"  ✓ Total Purchases: {info.get('purchases', 0):,}\n")
                f.write(f"  Samples: {', '.join(info.get('samples', [])[:10])}\n")
                available_product_dims.append(dim_name)
            elif status == "EMPTY":
                f.write(f"  ⚠️  Dimension exists but contains no values\n")
            elif status == "NOT_AVAILABLE":
                f.write(f"  ❌ Dimension not available\n")
    
    f.write("\n" + "-"*80 + "\n\n")
    
    # Metrics Section
    f.write("AVAILABLE METRICS:\n")
    f.write("-"*80 + "\n")
    available_metrics_list = []
    for metric_name in test_metrics:
        if metric_name in results["metrics"]:
            status = results["metrics"][metric_name].get("status", "NOT_TESTED")
            if status == "AVAILABLE":
                info = results["metrics"][metric_name]
                f.write(f"\n{metric_name}:\n")
                f.write(f"  ✓ Total Value: {info.get('total', 0):,.2f}\n")
                available_metrics_list.append(metric_name)
            elif status == "NOT_AVAILABLE":
                f.write(f"\n{metric_name}: ❌ Not available\n")
    
    f.write("\n" + "-"*80 + "\n\n")
    
    # Other Dimensions Section
    f.write("OTHER DIMENSIONS:\n")
    f.write("-"*80 + "\n")
    available_other_dims = []
    for dim_name in other_dimensions:
        if dim_name in results["otherDimensions"]:
            status = results["otherDimensions"][dim_name].get("status", "NOT_TESTED")
            if status == "AVAILABLE":
                info = results["otherDimensions"][dim_name]
                f.write(f"\n{dim_name}:\n")
                f.write(f"  ✓ Unique Values: {info.get('count', 0)}\n")
                f.write(f"  Samples: {', '.join(info.get('samples', [])[:5])}\n")
                available_other_dims.append(dim_name)
    
    f.write("\n" + "="*80 + "\n\n")
    
    # Recommendations
    f.write("RECOMMENDATIONS:\n")
    f.write("-"*80 + "\n\n")
    
    if available_cats:
        f.write(f"✅ RECOMMENDED FOR A/B TESTING SPLIT:\n")
        f.write(f"   Primary: {available_cats[0]}\n")
        if len(available_cats) > 1:
            f.write(f"   Alternatives: {', '.join(available_cats[1:])}\n")
        f.write("\n")
    else:
        f.write("⚠️  No itemCategory dimensions available\n")
        if available_product_dims:
            f.write(f"   Consider using: {', '.join(available_product_dims[:3])}\n")
        f.write("\n")
    
    f.write(f"✅ AVAILABLE METRICS FOR ANALYSIS:\n")
    f.write(f"   Primary: itemRevenue, itemsPurchased\n")
    if available_metrics_list:
        f.write(f"   Additional: {', '.join([m for m in available_metrics_list if m not in ['itemRevenue', 'itemsPurchased']][:5])}\n")
    f.write("\n")

print(f"\n✓ Report saved to: {output_file}\n")

##############################################################################
# SUMMARY
##############################################################################

print("="*80)
print("SUMMARY FOR REVO")
print("="*80)
print()

print("ITEMCATEGORY AVAILABILITY:")
available_cats = [name for name, info in results["itemCategories"].items() 
                  if info.get("status") == "AVAILABLE"]
if available_cats:
    print(f"  ✅ Available category dimensions:")
    for cat in available_cats:
        info = results["itemCategories"][cat]
        print(f"     - {cat}: {info.get('count', 0)} categories, "
              f"${info.get('revenue', 0):,.2f} revenue, "
              f"{info.get('purchases', 0):,} purchases")
    
    print(f"\n  🎯 RECOMMENDATION: Use {available_cats[0]} for A/B testing split")
    
    if len(available_cats) > 1:
        print(f"\n  Alternative options: {', '.join(available_cats[1:])}")
else:
    print("  ⚠️  No itemCategory dimensions available (all empty)")
    print("\n  ALTERNATIVE APPROACHES:")
    available_product_dims = [name for name, info in results["productDimensions"].items() 
                              if info.get("status") == "AVAILABLE"]
    if available_product_dims:
        for dim in available_product_dims[:3]:
            print(f"  ✅ {dim} - Available")
        print(f"\n  🎯 RECOMMENDATION: Use {available_product_dims[0]} for product-based split")

print()
print("="*80)
print("DETAILED REPORT SAVED TO:")
print(f"  {output_file}")
print("="*80)
print()

