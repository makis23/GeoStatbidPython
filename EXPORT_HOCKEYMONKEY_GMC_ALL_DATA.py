"""Export ALL available Google Merchant Center data for HockeyMonkey.

This script discovers and downloads ALL possible data types/resources
from GMC Content API and Reports API, creating separate Excel sheets
for each data type with actual rows of data.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from google.oauth2 import service_account
from googleapiclient.discovery import build

###############################################################################
# CONFIGURATION
###############################################################################

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
GMC_CREDENTIALS_PATH = OUTPUT_DIR / "gmc_credentials.json"
GMC_ACCOUNTS_PATH = OUTPUT_DIR / "gmc_accounts.txt"

# HockeyMonkey Merchant ID
HOCKEYMONKEY_MERCHANT_ID = "5630726"

# Date range for Reports API (October 2024 - assuming user meant 2024, not 2025)
START_DATE = date(2024, 10, 1)
END_DATE = date(2024, 10, 31)

# GMC API Configuration
GMC_API_SCOPE = "https://www.googleapis.com/auth/content"
GMC_CONTENT_API_VERSION = "v2.1"
GMC_REPORTS_API_VERSION = "v2"

###############################################################################
# HELPERS
###############################################################################


def load_gmc_accounts() -> List[Dict[str, str]]:
    """Load GMC accounts from gmc_accounts.txt."""
    if not GMC_ACCOUNTS_PATH.exists():
        raise FileNotFoundError(
            f"Missing gmc_accounts.txt file at {GMC_ACCOUNTS_PATH}"
        )
    
    accounts_json = GMC_ACCOUNTS_PATH.read_text()
    accounts = json.loads(accounts_json)
    return accounts


def authenticate_gmc() -> Dict[str, Any]:
    """Authenticate with Google Merchant Center API using service account."""
    if not GMC_CREDENTIALS_PATH.exists():
        raise FileNotFoundError(
            f"Missing gmc_credentials.json file at {GMC_CREDENTIALS_PATH}"
        )
    
    print(f"  Loading credentials from: {GMC_CREDENTIALS_PATH}")
    
    try:
        credentials = service_account.Credentials.from_service_account_file(
            str(GMC_CREDENTIALS_PATH),
            scopes=[GMC_API_SCOPE]
        )
        print(f"  ✓ Credentials loaded (service account: {credentials.service_account_email})")
    except Exception as e:
        print(f"  ✗ Error loading credentials: {e}")
        raise
    
    try:
        content_service = build("content", GMC_CONTENT_API_VERSION, credentials=credentials)
        print(f"  ✓ Content API service built (version: {GMC_CONTENT_API_VERSION})")
        
        # Try Reports API
        reports_service = None
        try:
            reports_service = build("merchantapi", GMC_REPORTS_API_VERSION, credentials=credentials)
            print(f"  ✓ Reports API service built (version: {GMC_REPORTS_API_VERSION})")
        except Exception as e:
            print(f"  ⚠️  Reports API not available: {e}")
        
    except Exception as e:
        print(f"  ✗ Error building GMC API service: {e}")
        raise
    
    return {
        "content": content_service,
        "reports": reports_service,
        "credentials": credentials,
    }


def fetch_all_from_resource(
    service: Any,
    resource_name: str,
    merchant_id: str,
    list_method_name: str = None,
) -> List[Dict[str, Any]]:
    """Generic function to fetch all data from any GMC resource."""
    if list_method_name is None:
        list_method_name = resource_name.lower() + "().list"
    
    print(f"  Fetching {resource_name}...")
    
    try:
        # Get the resource and list method
        resource = getattr(service, resource_name.lower() if hasattr(service, resource_name.lower()) else resource_name, None)
        if resource is None:
            print(f"    ⚠️  Resource '{resource_name}' not found in API")
            return []
        
        list_method = getattr(resource, "list", None)
        if list_method is None:
            print(f"    ⚠️  List method not found for '{resource_name}'")
            return []
        
        all_data: List[Dict[str, Any]] = []
        request = list_method(merchantId=merchant_id)
        
        page_num = 1
        while request is not None:
            try:
                response = request.execute()
                resources = response.get("resources", [])
                if not resources:
                    # Try other response formats
                    if isinstance(response, list):
                        resources = response
                    elif "items" in response:
                        resources = response["items"]
                    elif "results" in response:
                        resources = response["results"]
                
                all_data.extend(resources)
                
                print(f"    Fetched page {page_num}: {len(resources)} items (total: {len(all_data)})")
                
                # Try to get next page
                list_next_method = getattr(resource, "list_next", None)
                if list_next_method:
                    request = list_next_method(request, response)
                else:
                    request = None
                
                page_num += 1
                
            except Exception as e:
                error_msg = str(e)
                print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
                break
        
        print(f"  ✓ Retrieved {len(all_data)} {resource_name} items")
        return all_data
        
    except Exception as e:
        print(f"  ⚠️  Error fetching {resource_name}: {e}")
        return []


def flatten_dict(data: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Recursively flatten a nested dictionary."""
    result: Dict[str, Any] = {}
    
    for key, value in data.items():
        new_key = f"{prefix}.{key}" if prefix else key
        
        if isinstance(value, dict):
            result.update(flatten_dict(value, new_key))
        elif isinstance(value, list):
            if len(value) > 0:
                if isinstance(value[0], dict):
                    # List of dicts - convert to JSON string or extract keys
                    result[new_key] = json.dumps(value)
                else:
                    result[new_key] = ", ".join(str(v) for v in value)
            else:
                result[new_key] = ""
        else:
            result[new_key] = value
    
    return result


def fetch_all_content_api_resources(service: Any, merchant_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """Fetch all available Content API resources."""
    print("\n" + "=" * 80)
    print("FETCHING CONTENT API RESOURCES")
    print("=" * 80)
    
    all_data: Dict[str, List[Dict[str, Any]]] = {}
    
    # List of all known Content API resources
    content_resources = [
        "products",
        "productstatuses",
        "inventory",
        "regionalinventory",
        "localinventory",
        "accounts",
        "accountstatuses",
        "accounttax",
        "datafeeds",
        "datafeedstatuses",
        "liasettings",
        "orders",
        "orderinvoices",
        "orderreturns",
        "ordertrackingsignals",
        "promotions",
        "pubsubnotificationsettings",
        "quotas",
        "repricingrules",
        "repricingreports",
        "returnpolicy",
        "settlementreports",
        "settlementtransactions",
        "shippingsettings",
        "warehouses",
    ]
    
    for resource_name in content_resources:
        try:
            data = fetch_all_from_resource(service, resource_name, merchant_id)
            if data:
                all_data[resource_name] = data
            print()
        except Exception as e:
            print(f"  ⚠️  Could not fetch {resource_name}: {e}\n")
    
    return all_data


def fetch_all_reports_api_data(service: Any, merchant_id: str, start_date: date, end_date: date) -> Dict[str, List[Dict[str, Any]]]:
    """Fetch all available Reports API data for date range."""
    if service is None:
        print("\n" + "=" * 80)
        print("REPORTS API NOT AVAILABLE")
        print("=" * 80)
        return {}
    
    print("\n" + "=" * 80)
    print("FETCHING REPORTS API DATA")
    print("=" * 80)
    print(f"Date Range: {start_date} to {end_date}\n")
    
    all_data: Dict[str, List[Dict[str, Any]]] = {}
    
    # Known Reports API views
    report_views = [
        "MerchantPerformanceView",
        "ProductPerformanceView",
        "PriceCompetitivenessProductView",
        "BestSellersProductClusterView",
        "CompetitiveVisibilityBenchmarkView",
        "CompetitiveVisibilityTopMerchantView",
        "NonProductPerformanceView",
        "ProductView",
        "PriceInsightsProductView",
        "ShoppingAdsPerformanceView",
    ]
    
    for view_name in report_views:
        print(f"  Fetching {view_name}...")
        try:
            # Get all fields for this view
            request = service.reports().search(
                merchantId=merchant_id,
                body={
                    "query": f"SELECT * FROM {view_name} WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'",
                    "pageSize": 1000,
                }
            )
            
            all_rows: List[Dict[str, Any]] = []
            page_num = 1
            
            while request is not None:
                try:
                    response = request.execute()
                    results = response.get("results", [])
                    all_rows.extend(results)
                    
                    print(f"    Fetched page {page_num}: {len(results)} rows (total: {len(all_rows)})")
                    
                    request = service.reports().search_next(request, response)
                    page_num += 1
                    
                except Exception as e:
                    error_msg = str(e)
                    print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
                    break
            
            if all_rows:
                all_data[view_name] = all_rows
                print(f"  ✓ Retrieved {len(all_rows)} {view_name} rows")
            else:
                print(f"  ⚠️  No data found for {view_name}")
            
            print()
            
        except Exception as e:
            error_msg = str(e)
            print(f"  ⚠️  Could not fetch {view_name}: {error_msg}\n")
    
    return all_data


def export_to_excel(
    content_data: Dict[str, List[Dict[str, Any]]],
    reports_data: Dict[str, List[Dict[str, Any]]],
    output_path: Path,
) -> None:
    """Export all data to Excel with separate sheets for each resource/view."""
    print("\n" + "=" * 80)
    print("EXPORTING TO EXCEL")
    print("=" * 80)
    print(f"File: {output_path.name}\n")
    
    total_sheets = 0
    total_rows = 0
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Export Content API data
        print("Exporting Content API data...")
        for resource_name, data_list in content_data.items():
            if not data_list:
                continue
            
            try:
                # Flatten all dictionaries
                flattened_data = [flatten_dict(item) for item in data_list]
                df = pd.DataFrame(flattened_data)
                
                # Sanitize sheet name (Excel limit: 31 chars, no special chars)
                sheet_name = resource_name.replace(":", "-").replace("\\", "-").replace("/", "-").replace("?", "").replace("*", "").replace("[", "").replace("]", "")[:31]
                
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"  ✓ Sheet '{sheet_name}': {len(df)} rows, {len(df.columns)} columns")
                total_sheets += 1
                total_rows += len(df)
                
            except Exception as e:
                print(f"  ⚠️  Error exporting {resource_name}: {e}")
        
        print()
        
        # Export Reports API data
        if reports_data:
            print("Exporting Reports API data...")
            for view_name, data_list in reports_data.items():
                if not data_list:
                    continue
                
                try:
                    # Flatten all dictionaries
                    flattened_data = [flatten_dict(item) for item in data_list]
                    df = pd.DataFrame(flattened_data)
                    
                    # Sanitize sheet name
                    sheet_name = view_name.replace(":", "-").replace("\\", "-").replace("/", "-").replace("?", "").replace("*", "").replace("[", "").replace("]", "")[:31]
                    
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                    print(f"  ✓ Sheet '{sheet_name}': {len(df)} rows, {len(df.columns)} columns")
                    total_sheets += 1
                    total_rows += len(df)
                    
                except Exception as e:
                    print(f"  ⚠️  Error exporting {view_name}: {e}")
            
            print()
        
        # Create summary sheet
        summary_data = {
            "Data Type": list(content_data.keys()) + list(reports_data.keys()),
            "Row Count": [len(content_data.get(k, [])) for k in content_data.keys()] + [len(reports_data.get(k, [])) for k in reports_data.keys()],
            "Type": ["Content API"] * len(content_data) + ["Reports API"] * len(reports_data),
        }
        summary_df = pd.DataFrame(summary_data)
        summary_df = summary_df[summary_df["Row Count"] > 0]  # Only show sheets with data
        summary_df = summary_df.sort_values("Row Count", ascending=False)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        print(f"  ✓ Sheet 'Summary': {len(summary_df)} data types")
    
    print(f"\n✓ Excel file created successfully!")
    print(f"  Total sheets: {total_sheets}")
    print(f"  Total rows: {total_rows:,}")


def main():
    """Main function to export ALL GMC data for HockeyMonkey."""
    print("\n" + "=" * 80)
    print("GOOGLE MERCHANT CENTER - COMPLETE DATA EXPORT")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Merchant ID: {HOCKEYMONKEY_MERCHANT_ID}")
    print(f"Date Range: {START_DATE:%Y-%m-%d} to {END_DATE:%Y-%m-%d}")
    print()
    
    try:
        # Authenticate
        print("STEP 1: Authenticating with Google Merchant Center API...")
        services = authenticate_gmc()
        print()
        
        # Fetch all Content API resources
        print("STEP 2: Fetching all Content API resources...")
        content_data = fetch_all_content_api_resources(services["content"], HOCKEYMONKEY_MERCHANT_ID)
        
        # Fetch all Reports API data
        print("STEP 3: Fetching all Reports API data...")
        reports_data = fetch_all_reports_api_data(services["reports"], HOCKEYMONKEY_MERCHANT_ID, START_DATE, END_DATE)
        
        # Export to Excel
        print("STEP 4: Exporting to Excel...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_path = OUTPUT_DIR / f"HockeyMonkey_GMC_All_Data_{timestamp}.xlsx"
        
        export_to_excel(content_data, reports_data, excel_path)
        
        print("\n" + "=" * 80)
        print("EXPORT COMPLETE")
        print("=" * 80)
        print(f"File: {excel_path}")
        print(f"Content API Resources: {len([k for k, v in content_data.items() if v])}")
        print(f"Reports API Views: {len([k for k, v in reports_data.items() if v])}")
        print(f"Total Sheets: {len([k for k, v in content_data.items() if v]) + len([k for k, v in reports_data.items() if v])}")
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()



