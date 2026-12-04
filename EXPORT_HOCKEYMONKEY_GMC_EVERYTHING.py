"""Export EVERYTHING from Google Merchant Center for HockeyMonkey.

This script downloads ALL available data without filtering.
Just fetches everything that exists.
"""

from __future__ import annotations

import inspect
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from google.oauth2 import service_account
from googleapiclient.discovery import build

###############################################################################
# CONFIGURATION
###############################################################################

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
GMC_CREDENTIALS_PATH = OUTPUT_DIR / "gmc_credentials.json"
HOCKEYMONKEY_MERCHANT_ID = "5630726"

# October 2025
START_DATE = date(2025, 10, 1)
END_DATE = date(2025, 10, 31)

GMC_API_SCOPE = "https://www.googleapis.com/auth/content"
GMC_CONTENT_API_VERSION = "v2.1"

###############################################################################
# MAIN
###############################################################################


def authenticate():
    """Authenticate with GMC."""
    credentials = service_account.Credentials.from_service_account_file(
        str(GMC_CREDENTIALS_PATH),
        scopes=[GMC_API_SCOPE]
    )
    service = build("content", GMC_CONTENT_API_VERSION, credentials=credentials)
    return service


def flatten_dict(d: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Flatten nested dict."""
    result = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            result.update(flatten_dict(v, key))
        elif isinstance(v, list):
            if v and isinstance(v[0], dict):
                result[key] = json.dumps(v)
            else:
                result[key] = ", ".join(str(x) for x in v) if v else ""
        else:
            result[key] = v
    return result


def try_fetch_all(service, method_path, merchant_id, **kwargs):
    """Try to fetch all data from a method."""
    try:
        parts = method_path.split(".")
        obj = service
        for part in parts[:-1]:
            obj = getattr(obj, part, None)
            if obj is None:
                return []
        method = getattr(obj, parts[-1], None)
        if method is None:
            return []
        
        all_data = []
        request = method(merchantId=merchant_id, **kwargs)
        
        while request is not None:
            try:
                response = request.execute()
                
                # Try different response formats
                items = response.get("resources", [])
                if not items:
                    items = response.get("items", [])
                if not items:
                    items = response.get("results", [])
                if not items:
                    items = response.get("data", [])
                if not items and isinstance(response, list):
                    items = response
                
                all_data.extend(items)
                
                # Try next page
                if hasattr(obj, "list_next"):
                    request = obj.list_next(request, response)
                else:
                    request = None
            except:
                break
        
        return all_data
    except:
        return []


def main():
    print("=" * 80)
    print("GMC - DOWNLOADING EVERYTHING")
    print("=" * 80)
    print(f"Merchant ID: {HOCKEYMONKEY_MERCHANT_ID}")
    print(f"Date Range: {START_DATE} to {END_DATE}")
    print()
    
    service = authenticate()
    print("✓ Authenticated\n")
    
    # Discover all resources dynamically
    all_data = {}
    
    print("Discovering all available resources...")
    
    # Get all attributes of service
    for attr_name in dir(service):
        if not attr_name.startswith("_"):
            try:
                attr = getattr(service, attr_name)
                # Check if it has a list method
                if hasattr(attr, "list"):
                    print(f"  Trying {attr_name}...")
                    data = try_fetch_all(service, f"{attr_name}.list", HOCKEYMONKEY_MERCHANT_ID)
                    if data:
                        all_data[attr_name] = data
                        print(f"    ✓ Got {len(data)} items")
                    else:
                        print(f"    - No data")
            except:
                continue
    
    # Also try common resource names directly
    common_resources = [
        "products",
        "productstatuses",
        "inventory",
        "regionalinventory",
        "localinventory",
        "orders",
        "orderinvoices",
        "orderreturns",
        "promotions",
        "datafeeds",
        "datafeedstatuses",
        "accounts",
        "accountstatuses",
        "accounttax",
        "liasettings",
        "returnpolicy",
        "shippingsettings",
        "warehouses",
        "quotas",
        "repricingrules",
        "repricingreports",
        "settlementreports",
        "settlementtransactions",
        "pubsubnotificationsettings",
    ]
    
    print("\nTrying known resources...")
    for resource_name in common_resources:
        if resource_name in all_data:
            continue
        try:
            print(f"  Trying {resource_name}...")
            if hasattr(service, resource_name):
                resource = getattr(service, resource_name)
                if hasattr(resource, "list"):
                    request = resource.list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
                    items = []
                    while request is not None:
                        try:
                            response = request.execute()
                            resources = response.get("resources", [])
                            if not resources:
                                resources = response.get("items", [])
                            if not resources:
                                resources = response.get("results", [])
                            if not resources and isinstance(response, list):
                                resources = response
                            items.extend(resources)
                            if hasattr(resource, "list_next"):
                                request = resource.list_next(request, response)
                            else:
                                request = None
                        except:
                            break
                    if items:
                        all_data[resource_name] = items
                        print(f"    ✓ Got {len(items)} items")
                    else:
                        print(f"    - No data")
        except Exception as e:
            print(f"    ✗ Error: {e}")
    
    # Try Reports API if available
    print("\nTrying Reports API...")
    try:
        creds = service_account.Credentials.from_service_account_file(
            str(GMC_CREDENTIALS_PATH),
            scopes=[GMC_API_SCOPE]
        )
        reports_service = build("merchantapi", "v2", credentials=creds)
        print("  ✓ Reports API available")
        
        # Try all report views
        views = [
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
        
        for view in views:
            try:
                print(f"  Fetching {view}...")
                query = f"SELECT * FROM {view} WHERE segments.date BETWEEN '{START_DATE:%Y-%m-%d}' AND '{END_DATE:%Y-%m-%d}'"
                request = reports_service.reports().search(
                    merchantId=HOCKEYMONKEY_MERCHANT_ID,
                    body={"query": query, "pageSize": 10000}
                )
                items = []
                while request is not None:
                    try:
                        response = request.execute()
                        results = response.get("results", [])
                        items.extend(results)
                        request = reports_service.reports().search_next(request, response)
                    except:
                        break
                if items:
                    all_data[f"Reports_{view}"] = items
                    print(f"    ✓ Got {len(items)} rows")
                else:
                    print(f"    - No data")
            except Exception as e:
                print(f"    ✗ {view}: {e}")
    except Exception as e:
        print(f"  ⚠️  Reports API not available: {e}")
    
    # Export to Excel
    print("\n" + "=" * 80)
    print("EXPORTING TO EXCEL")
    print("=" * 80)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_path = OUTPUT_DIR / f"HockeyMonkey_GMC_Everything_{timestamp}.xlsx"
    
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for sheet_name, data in all_data.items():
            if not data:
                continue
            
            try:
                # Flatten all rows
                flattened = [flatten_dict(item) for item in data]
                df = pd.DataFrame(flattened)
                
                # Sanitize sheet name
                safe_name = sheet_name.replace(":", "-").replace("\\", "-").replace("/", "-").replace("?", "").replace("*", "").replace("[", "").replace("]", "")[:31]
                
                df.to_excel(writer, sheet_name=safe_name, index=False)
                print(f"  ✓ {safe_name}: {len(df)} rows, {len(df.columns)} cols")
            except Exception as e:
                print(f"  ✗ {sheet_name}: {e}")
        
        # Summary
        summary = pd.DataFrame({
            "Sheet": list(all_data.keys()),
            "Rows": [len(v) for v in all_data.values()],
        })
        summary = summary[summary["Rows"] > 0].sort_values("Rows", ascending=False)
        summary.to_excel(writer, sheet_name="Summary", index=False)
        print(f"  ✓ Summary: {len(summary)} sheets with data")
    
    print(f"\n✓ File saved: {excel_path}")
    print(f"  Total sheets: {len([k for k, v in all_data.items() if v])}")
    print(f"  Total rows: {sum(len(v) for v in all_data.values()):,}")


if __name__ == "__main__":
    main()

