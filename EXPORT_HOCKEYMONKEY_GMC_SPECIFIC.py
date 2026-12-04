"""Export specific Google Merchant Center data for HockeyMonkey.

Fetches the exact resources requested:
- products
- productstatuses (with itemLevelIssues)
- inventory
- regionalinventory
- localinventory
- reports (price_competitiveness_product_view, best_sellers_product_cluster_view)
"""

from __future__ import annotations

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

###############################################################################
# MAIN
###############################################################################


def flatten_dict(d: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Flatten nested dictionary."""
    result: Dict[str, Any] = {}
    for key, value in d.items():
        new_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten_dict(value, new_key))
        elif isinstance(value, list):
            if value and isinstance(value[0], dict):
                result[new_key] = json.dumps(value)
            else:
                result[new_key] = ", ".join(str(v) for v in value) if value else ""
        else:
            result[new_key] = value
    return result


def fetch_all_pages(resource_method, **kwargs):
    """Fetch all pages from a list method."""
    all_items = []
    request = resource_method(**kwargs)
    page_num = 1
    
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
            
            all_items.extend(items)
            print(f"    Page {page_num}: {len(items)} items (total: {len(all_items)})")
            
            # Try next page
            if hasattr(resource_method, "__self__"):
                resource = resource_method.__self__
                if hasattr(resource, "list_next"):
                    request = resource.list_next(request, response)
                else:
                    request = None
            else:
                request = None
            
            page_num += 1
            
        except Exception as e:
            print(f"    Error on page {page_num}: {e}")
            break
    
    return all_items


def main():
    print("=" * 80)
    print("GMC - FETCHING SPECIFIC RESOURCES")
    print("=" * 80)
    print(f"Merchant ID: {HOCKEYMONKEY_MERCHANT_ID}")
    print(f"Date Range: {START_DATE} to {END_DATE}")
    print()
    
    # Authenticate
    print("STEP 1: Authenticating...")
    credentials = service_account.Credentials.from_service_account_file(
        str(GMC_CREDENTIALS_PATH),
        scopes=[GMC_API_SCOPE]
    )
    content_service = build("content", "v2.1", credentials=credentials)
    print("✓ Authenticated\n")
    
    all_data = {}
    
    # 1. PRODUCTS
    print("STEP 2: Fetching products...")
    try:
        products = []
        request = content_service.products().list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
        while request is not None:
            try:
                response = request.execute()
                items = response.get("resources", [])
                products.extend(items)
                print(f"  Fetched {len(items)} products (total: {len(products)})")
                request = content_service.products().list_next(request, response)
            except Exception as e:
                print(f"  Error: {e}")
                break
        if products:
            all_data["products"] = products
            print(f"✓ Total products: {len(products)}\n")
        else:
            print("⚠️  No products found\n")
    except Exception as e:
        print(f"✗ Error fetching products: {e}\n")
    
    # 2. PRODUCT STATUSES (includes itemLevelIssues)
    print("STEP 3: Fetching product statuses...")
    try:
        statuses = []
        request = content_service.productstatuses().list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
        while request is not None:
            try:
                response = request.execute()
                items = response.get("resources", [])
                statuses.extend(items)
                print(f"  Fetched {len(items)} statuses (total: {len(statuses)})")
                request = content_service.productstatuses().list_next(request, response)
            except Exception as e:
                print(f"  Error: {e}")
                break
        if statuses:
            all_data["productstatuses"] = statuses
            print(f"✓ Total product statuses: {len(statuses)}\n")
        else:
            print("⚠️  No product statuses found\n")
    except Exception as e:
        print(f"✗ Error fetching product statuses: {e}\n")
    
    # 3. INVENTORY
    print("STEP 4: Fetching inventory...")
    try:
        inventory = []
        request = content_service.inventory().list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
        while request is not None:
            try:
                response = request.execute()
                items = response.get("resources", [])
                inventory.extend(items)
                print(f"  Fetched {len(items)} inventory items (total: {len(inventory)})")
                request = content_service.inventory().list_next(request, response)
            except Exception as e:
                print(f"  Error: {e}")
                break
        if inventory:
            all_data["inventory"] = inventory
            print(f"✓ Total inventory items: {len(inventory)}\n")
        else:
            print("⚠️  No inventory found\n")
    except Exception as e:
        print(f"✗ Error fetching inventory: {e}\n")
    
    # 4. REGIONAL INVENTORY
    print("STEP 5: Fetching regional inventory...")
    try:
        regional = []
        request = content_service.regionalinventory().list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
        while request is not None:
            try:
                response = request.execute()
                items = response.get("resources", [])
                regional.extend(items)
                print(f"  Fetched {len(items)} regional items (total: {len(regional)})")
                request = content_service.regionalinventory().list_next(request, response)
            except Exception as e:
                print(f"  Error: {e}")
                break
        if regional:
            all_data["regionalinventory"] = regional
            print(f"✓ Total regional inventory items: {len(regional)}\n")
        else:
            print("⚠️  No regional inventory found\n")
    except Exception as e:
        print(f"✗ Error fetching regional inventory: {e}\n")
    
    # 5. LOCAL INVENTORY
    print("STEP 6: Fetching local inventory...")
    try:
        local = []
        request = content_service.localinventory().list(merchantId=HOCKEYMONKEY_MERCHANT_ID)
        while request is not None:
            try:
                response = request.execute()
                items = response.get("resources", [])
                local.extend(items)
                print(f"  Fetched {len(items)} local items (total: {len(local)})")
                request = content_service.localinventory().list_next(request, response)
            except Exception as e:
                print(f"  Error: {e}")
                break
        if local:
            all_data["localinventory"] = local
            print(f"✓ Total local inventory items: {len(local)}\n")
        else:
            print("⚠️  No local inventory found\n")
    except Exception as e:
        print(f"✗ Error fetching local inventory: {e}\n")
    
    # 6. REPORTS API - Price Competitiveness & Best Sellers
    print("STEP 7: Fetching Reports API data...")
    try:
        reports_service = build("merchantapi", "v2", credentials=credentials)
        print("  ✓ Reports API service built")
        
        # Price Competitiveness Product View
        print("\n  Fetching price_competitiveness_product_view...")
        try:
            query = f"SELECT * FROM price_competitiveness_product_view WHERE segments.date BETWEEN '{START_DATE:%Y-%m-%d}' AND '{END_DATE:%Y-%m-%d}'"
            request = reports_service.reports().search(
                merchantId=HOCKEYMONKEY_MERCHANT_ID,
                body={"query": query, "pageSize": 10000}
            )
            price_comp = []
            while request is not None:
                try:
                    response = request.execute()
                    results = response.get("results", [])
                    price_comp.extend(results)
                    print(f"    Fetched {len(results)} rows (total: {len(price_comp)})")
                    request = reports_service.reports().search_next(request, response)
                except Exception as e:
                    print(f"    Error: {e}")
                    break
            if price_comp:
                all_data["Reports_price_competitiveness"] = price_comp
                print(f"  ✓ Price competitiveness: {len(price_comp)} rows")
            else:
                print("  ⚠️  No price competitiveness data")
        except Exception as e:
            print(f"  ✗ Error fetching price competitiveness: {e}")
        
        # Best Sellers Product Cluster View
        print("\n  Fetching best_sellers_product_cluster_view...")
        try:
            query = f"SELECT * FROM best_sellers_product_cluster_view WHERE segments.date BETWEEN '{START_DATE:%Y-%m-%d}' AND '{END_DATE:%Y-%m-%d}'"
            request = reports_service.reports().search(
                merchantId=HOCKEYMONKEY_MERCHANT_ID,
                body={"query": query, "pageSize": 10000}
            )
            best_sellers = []
            while request is not None:
                try:
                    response = request.execute()
                    results = response.get("results", [])
                    best_sellers.extend(results)
                    print(f"    Fetched {len(results)} rows (total: {len(best_sellers)})")
                    request = reports_service.reports().search_next(request, response)
                except Exception as e:
                    print(f"    Error: {e}")
                    break
            if best_sellers:
                all_data["Reports_best_sellers"] = best_sellers
                print(f"  ✓ Best sellers: {len(best_sellers)} rows")
            else:
                print("  ⚠️  No best sellers data")
        except Exception as e:
            print(f"  ✗ Error fetching best sellers: {e}")
        
        print()
    except Exception as e:
        print(f"✗ Reports API not available: {e}\n")
    
    # Export to Excel
    print("=" * 80)
    print("EXPORTING TO EXCEL")
    print("=" * 80)
    
    if not all_data:
        print("⚠️  No data to export!")
        return
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_path = OUTPUT_DIR / f"HockeyMonkey_GMC_Specific_{timestamp}.xlsx"
    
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
                print(f"  ✓ {safe_name}: {len(df)} rows, {len(df.columns)} columns")
            except Exception as e:
                print(f"  ✗ {sheet_name}: {e}")
        
        # Summary
        summary = pd.DataFrame({
            "Resource": list(all_data.keys()),
            "Rows": [len(v) for v in all_data.values()],
        })
        summary = summary[summary["Rows"] > 0].sort_values("Rows", ascending=False)
        summary.to_excel(writer, sheet_name="Summary", index=False)
        print(f"  ✓ Summary: {len(summary)} resources with data")
    
    print(f"\n✓ File saved: {excel_path}")
    print(f"  Total resources: {len([k for k, v in all_data.items() if v])}")
    print(f"  Total rows: {sum(len(v) for v in all_data.values()):,}")


if __name__ == "__main__":
    main()



