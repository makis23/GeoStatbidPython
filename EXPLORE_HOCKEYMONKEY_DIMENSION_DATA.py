"""
Explore actual data values in product-related dimensions for HockeyMonkey
Shows sample values and statistics for each dimension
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
from dateutil.relativedelta import relativedelta
from collections import Counter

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

# Date range - last 6 months
end_date = datetime.now() - timedelta(days=1)
start_date = end_date - relativedelta(months=6)
date_range = DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))

# ALL dimensions that have data (from the report)
ALL_DIMENSIONS = [
    "audienceId",
    "audienceName",
    "audienceResourceName",
    "brandingInterest",
    "browser",
    "continent",
    "continentId",
    "country",
    "countryId",
    "currencyCode",
    "customEvent:currency",
    "customEvent:shipping",
    "customEvent:tax",
    "customEvent:transaction_id",
    "customEvent:value",
    "customItem:ClearanceItem",
    "customItem:FreeShippingItem",
    "customItem:MAPItem",
    "customItem:item_stock_status",
    "date",
    "dateHour",
    "dateHourMinute",
    "day",
    "dayOfWeek",
    "dayOfWeekName",
    "deviceCategory",
    "eventName",
    "firstUserCampaignName",
    "firstUserDefaultChannelGroup",
    "firstUserDv360Medium",
    "firstUserDv360SourceMedium",
    "firstUserGoogleAdsQuery",
    "firstUserManualCampaignName",
    "firstUserManualMedium",
    "firstUserManualSource",
    "firstUserManualSourceMedium",
    "firstUserMedium",
    "firstUserPrimaryChannelGroup",
    "firstUserSa360CreativeFormat",
    "firstUserSa360Medium",
    "firstUserSa360SourceMedium",
    "firstUserSource",
    "firstUserSourceMedium",
    "fullPageUrl",
    "hostName",
    "hour",
    "isKeyEvent",
    "isoWeek",
    "isoYear",
    "isoYearIsoWeek",
    "itemAffiliation",
    "itemBrand",
    "itemCategory",
    "itemCategory2",
    "itemCategory3",
    "itemId",
    "itemListId",
    "itemListName",
    "itemName",
    "landingPage",
    "landingPagePlusQueryString",
    "language",
    "languageCode",
    "minute",
    "mobileDeviceBranding",
    "month",
    "newVsReturning",
    "nthDay",
    "nthHour",
    "nthMinute",
    "nthMonth",
    "nthWeek",
    "nthYear",
    "operatingSystem",
    "operatingSystemVersion",
    "operatingSystemWithVersion",
    "pageLocation",
    "pagePath",
    "pagePathPlusQueryString",
    "pageReferrer",
    "pageTitle",
    "platform",
    "platformDeviceCategory",
    "region",
    "screenResolution",
    "sessionCampaignName",
    "sessionDefaultChannelGroup",
    "sessionDv360Medium",
    "sessionDv360SourceMedium",
    "sessionGoogleAdsQuery",
    "sessionManualCampaignName",
    "sessionManualMedium",
    "sessionManualSource",
    "sessionManualSourceMedium",
    "sessionManualTerm",
    "sessionMedium",
    "sessionPrimaryChannelGroup",
    "sessionSa360CreativeFormat",
    "sessionSa360Medium",
    "sessionSa360SourceMedium",
    "sessionSource",
    "sessionSourceMedium",
    "sessionSourcePlatform",
    "streamId",
    "streamName",
    "transactionId",
    "unifiedPagePathScreen",
    "unifiedPageScreen",
    "unifiedScreenClass",
    "unifiedScreenName",
    "userAgeBracket",
    "userGender",
    "week",
    "year",
    "yearMonth",
    "yearWeek",
]

def explore_dimension(client, property_id, dim_name, date_range):
    """Explore a dimension to see what data exists"""
    # Try different metrics based on dimension type
    metrics_to_try = [
        ([Metric(name="itemRevenue"), Metric(name="itemsPurchased")], True, True),
        ([Metric(name="totalRevenue")], False, False),
        ([Metric(name="purchaseRevenue")], False, False),
        ([Metric(name="sessions")], False, False),
        ([Metric(name="activeUsers")], False, False),
        ([Metric(name="eventCount")], False, False),
    ]
    
    response = None
    used_metrics = None
    has_item_revenue = False
    has_items_purchased = False
    
    for metrics, is_item_rev, is_items_purch in metrics_to_try:
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=dim_name)],
                metrics=metrics,
                date_ranges=[date_range],
                limit=1000  # Get up to 1000 rows
            )
            response = client.run_report(request)
            used_metrics = metrics
            has_item_revenue = is_item_rev
            has_items_purchased = is_items_purch
            break  # If successful, break out of loop
        except Exception:
            continue  # Try next metric combination
    
    if response is None:
        # If all metric combinations failed
        return {
            "status": "ERROR",
            "error": "Could not find compatible metrics",
            "unique_values": 0,
            "total_revenue": 0,
            "total_items": 0,
            "sample_values": [],
            "top_values": []
        }
    
    try:
        if not response.rows:
            return {
                "status": "NO_DATA",
                "unique_values": 0,
                "total_revenue": 0,
                "total_items": 0,
                "sample_values": [],
                "top_values": []
            }
        
        # Process rows
        values_data = {}
        total_revenue = 0
        total_items = 0
        
        for row in response.rows:
            dim_value = row.dimension_values[0].value
            
            # Skip empty values
            if not dim_value or dim_value == "(not set)" or not dim_value.strip():
                continue
            
            # Get metric values (adapt based on what we have)
            if has_item_revenue:
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                items = float(row.metric_values[1].value) if has_items_purchased and len(row.metric_values) > 1 and row.metric_values[1].value else 0
            else:
                # Use first metric as "value" indicator
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                items = 0  # Not applicable for non-ecommerce metrics
            
            if dim_value not in values_data:
                values_data[dim_value] = {
                    "revenue": 0,
                    "items": 0
                }
            
            values_data[dim_value]["revenue"] += revenue
            values_data[dim_value]["items"] += items
            total_revenue += revenue
            total_items += items
        
        # Sort by revenue
        sorted_values = sorted(
            values_data.items(),
            key=lambda x: x[1]["revenue"],
            reverse=True
        )
        
        # Get top 20 values
        top_values = [
            {
                "value": val,
                "revenue": data["revenue"],
                "items": int(data["items"]),
                "revenue_pct": (data["revenue"] / total_revenue * 100) if total_revenue > 0 else 0
            }
            for val, data in sorted_values[:20]
        ]
        
        # Get sample values (first 10 unique)
        sample_values = [val for val, _ in sorted_values[:10]]
        
        return {
            "status": "SUCCESS",
            "unique_values": len(values_data),
            "total_revenue": total_revenue,
            "total_items": int(total_items),
            "sample_values": sample_values,
            "top_values": top_values
        }
        
    except Exception as e:
        return {
            "status": "ERROR",
            "error": str(e),
            "unique_values": 0,
            "total_revenue": 0,
            "total_items": 0,
            "sample_values": [],
            "top_values": []
        }

def main():
    """Main execution"""
    print("="*80)
    print(f"EXPLORING DIMENSION DATA - {CLIENT_NAME}")
    print("="*80)
    print(f"Property ID: {PROPERTY_ID}")
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print("="*80)
    print()
    
    # Authenticate
    print("Authenticating with GA4...")
    client = ga4_authenticate()
    print("✓ Authenticated\n")
    
    # Explore each dimension
    results = {}
    
    for i, dim_name in enumerate(ALL_DIMENSIONS, 1):
        print(f"[{i}/{len(ALL_DIMENSIONS)}] Exploring {dim_name}...")
        result = explore_dimension(client, PROPERTY_ID, dim_name, date_range)
        results[dim_name] = result
        
        if result["status"] == "SUCCESS":
            print(f"  ✓ Found {result['unique_values']} unique values")
            print(f"  ✓ Total Revenue: ${result['total_revenue']:,.2f}")
            print(f"  ✓ Total Items: {result['total_items']:,}")
            if result['top_values']:
                print(f"  ✓ Top value: {result['top_values'][0]['value']} (${result['top_values'][0]['revenue']:,.2f})")
        elif result["status"] == "NO_DATA":
            print(f"  ○ Dimension exists but no data found")
        else:
            print(f"  ✗ Error: {result.get('error', 'Unknown error')}")
        print()
    
    # Print detailed report
    print("\n" + "="*80)
    print("DETAILED RESULTS")
    print("="*80)
    
    for dim_name, result in results.items():
        if result["status"] != "SUCCESS":
            continue
        
        print(f"\n{'='*80}")
        print(f"DIMENSION: {dim_name}")
        print(f"{'='*80}\n")
        print(f"Unique Values: {result['unique_values']:,}")
        print(f"Total Revenue: ${result['total_revenue']:,.2f}")
        print(f"Total Items Purchased: {result['total_items']:,}")
        
        print(f"\nSample Values (first 10):")
        for i, val in enumerate(result['sample_values'], 1):
            print(f"  {i}. {val}")
        
        if result['top_values']:
            print(f"\nTop 20 Values by Revenue:")
            print(f"{'Rank':<6} {'Value':<50} {'Revenue':<15} {'Items':<10} {'% of Total':<10}")
            print("-" * 95)
            for i, top in enumerate(result['top_values'], 1):
                value_display = top['value'][:48] + ".." if len(top['value']) > 50 else top['value']
                print(f"{i:<6} {value_display:<50} ${top['revenue']:>12,.2f} {top['items']:>8,} {top['revenue_pct']:>8.2f}%")
    
    # Save to file
    output_file = rf"C:\Users\User\Documents\GeoStatbidPython\{CLIENT_NAME}_DIMENSION_DATA_EXPLORATION.txt"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write(f"DIMENSION DATA EXPLORATION - {CLIENT_NAME}\n")
        f.write("="*80 + "\n")
        f.write(f"Property ID: {PROPERTY_ID}\n")
        f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*80 + "\n\n")
        
        for dim_name, result in results.items():
            if result["status"] != "SUCCESS":
                continue
            
            f.write(f"\n{'='*80}\n")
            f.write(f"DIMENSION: {dim_name}\n")
            f.write(f"{'='*80}\n\n")
            f.write(f"Unique Values: {result['unique_values']:,}\n")
            f.write(f"Total Revenue: ${result['total_revenue']:,.2f}\n")
            f.write(f"Total Items Purchased: {result['total_items']:,}\n")
            
            f.write(f"\nSample Values (first 10):\n")
            for i, val in enumerate(result['sample_values'], 1):
                f.write(f"  {i}. {val}\n")
            
            if result['top_values']:
                f.write(f"\nTop 20 Values by Revenue:\n")
                f.write(f"{'Rank':<6} {'Value':<60} {'Revenue':<15} {'Items':<10} {'% of Total':<10}\n")
                f.write("-" * 105 + "\n")
                for i, top in enumerate(result['top_values'], 1):
                    f.write(f"{i:<6} {top['value']:<60} ${top['revenue']:>12,.2f} {top['items']:>8,} {top['revenue_pct']:>8.2f}%\n")
            
            # Show ALL unique values if not too many
            if result['unique_values'] <= 100:
                f.write(f"\nAll Unique Values ({result['unique_values']} total):\n")
                for i, val in enumerate(sorted(result['sample_values']), 1):
                    f.write(f"  {i}. {val}\n")
            else:
                f.write(f"\n(Too many unique values ({result['unique_values']}) to list all)\n")
            
            f.write("\n")
    
    print(f"\n{'='*80}")
    print(f"Report saved to: {output_file}")
    print("="*80)

if __name__ == "__main__":
    main()

