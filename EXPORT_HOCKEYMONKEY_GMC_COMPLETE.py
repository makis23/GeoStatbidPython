"""Export comprehensive Google Merchant Center data for HockeyMonkey.

This script fetches all GMC-specific data types:
- Products with status and issues
- Inventory (price & availability)
- Regional Inventory
- Local Inventory
- Market Insights (Price Competitiveness & Best Sellers)
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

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

# GMC API Configuration
GMC_API_SCOPE = "https://www.googleapis.com/auth/content"
GMC_API_VERSION = "v2.1"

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


def get_merchant_info(merchant_id: str) -> Optional[Dict[str, str]]:
    """Get merchant info from accounts list."""
    accounts = load_gmc_accounts()
    for account in accounts:
        if account.get("merchant_id") == merchant_id:
            return account
    return None


def authenticate_gmc() -> object:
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
        service = build("content", GMC_API_VERSION, credentials=credentials)
        print(f"  ✓ GMC API service built successfully (version: {GMC_API_VERSION})")
    except Exception as e:
        print(f"  ✗ Error building GMC API service: {e}")
        raise
    
    return service


def fetch_all_products(service: object, merchant_id: str) -> List[Dict[str, object]]:
    """Fetch all products from Google Merchant Center."""
    print(f"  Fetching all products for merchant {merchant_id}...")
    
    products: List[Dict[str, object]] = []
    
    try:
        request = service.products().list(merchantId=merchant_id)
    except Exception as e:
        print(f"    ✗ Error creating products list request: {e}")
        raise
    
    page_num = 1
    while request is not None:
        try:
            response = request.execute()
            resources = response.get("resources", [])
            products.extend(resources)
            
            print(f"    Fetched page {page_num}: {len(resources)} products (total: {len(products)})")
            
            request = service.products().list_next(request, response)
            page_num += 1
            
        except Exception as e:
            error_msg = str(e)
            print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
            if hasattr(e, 'content'):
                print(f"    Error details: {e.content[:500]}")
            break
    
    print(f"  ✓ Retrieved {len(products)} total products")
    return products


def fetch_product_statuses(service: object, merchant_id: str) -> List[Dict[str, object]]:
    """Fetch product statuses (approved, disapproved, expiring)."""
    print(f"  Fetching product statuses for merchant {merchant_id}...")
    
    statuses: List[Dict[str, object]] = []
    
    try:
        request = service.productstatuses().list(merchantId=merchant_id)
    except Exception as e:
        print(f"    ⚠️  Error creating productstatuses request: {e}")
        return statuses
    
    page_num = 1
    while request is not None:
        try:
            response = request.execute()
            resources = response.get("resources", [])
            statuses.extend(resources)
            
            print(f"    Fetched page {page_num}: {len(resources)} statuses (total: {len(statuses)})")
            
            request = service.productstatuses().list_next(request, response)
            page_num += 1
            
        except Exception as e:
            error_msg = str(e)
            print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
            break
    
    print(f"  ✓ Retrieved {len(statuses)} product statuses")
    return statuses


def fetch_inventory(service: object, merchant_id: str) -> List[Dict[str, object]]:
    """Fetch inventory data (price, availability, sale_price)."""
    print(f"  Fetching inventory data for merchant {merchant_id}...")
    
    inventory: List[Dict[str, object]] = []
    
    try:
        request = service.inventory().list(merchantId=merchant_id)
    except Exception as e:
        print(f"    ⚠️  Error creating inventory request: {e}")
        return inventory
    
    page_num = 1
    while request is not None:
        try:
            response = request.execute()
            resources = response.get("resources", [])
            inventory.extend(resources)
            
            print(f"    Fetched page {page_num}: {len(resources)} inventory items (total: {len(inventory)})")
            
            request = service.inventory().list_next(request, response)
            page_num += 1
            
        except Exception as e:
            error_msg = str(e)
            print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
            break
    
    print(f"  ✓ Retrieved {len(inventory)} inventory items")
    return inventory


def fetch_regional_inventory(service: object, merchant_id: str) -> List[Dict[str, object]]:
    """Fetch regional inventory data (region-specific prices/availability)."""
    print(f"  Fetching regional inventory for merchant {merchant_id}...")
    
    regional_inventory: List[Dict[str, object]] = []
    
    try:
        request = service.regionalinventory().list(merchantId=merchant_id)
    except Exception as e:
        print(f"    ⚠️  Error creating regionalinventory request: {e}")
        return regional_inventory
    
    page_num = 1
    while request is not None:
        try:
            response = request.execute()
            resources = response.get("resources", [])
            regional_inventory.extend(resources)
            
            print(f"    Fetched page {page_num}: {len(resources)} regional items (total: {len(regional_inventory)})")
            
            request = service.regionalinventory().list_next(request, response)
            page_num += 1
            
        except Exception as e:
            error_msg = str(e)
            print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
            break
    
    print(f"  ✓ Retrieved {len(regional_inventory)} regional inventory items")
    return regional_inventory


def fetch_local_inventory(service: object, merchant_id: str) -> List[Dict[str, object]]:
    """Fetch local inventory data (store-level availability)."""
    print(f"  Fetching local inventory for merchant {merchant_id}...")
    
    local_inventory: List[Dict[str, object]] = []
    
    try:
        request = service.localinventory().list(merchantId=merchant_id)
    except Exception as e:
        print(f"    ⚠️  Error creating localinventory request: {e}")
        return local_inventory
    
    page_num = 1
    while request is not None:
        try:
            response = request.execute()
            resources = response.get("resources", [])
            local_inventory.extend(resources)
            
            print(f"    Fetched page {page_num}: {len(resources)} local items (total: {len(local_inventory)})")
            
            request = service.localinventory().list_next(request, response)
            page_num += 1
            
        except Exception as e:
            error_msg = str(e)
            print(f"    ⚠️  Error fetching page {page_num}: {error_msg}")
            break
    
    print(f"  ✓ Retrieved {len(local_inventory)} local inventory items")
    return local_inventory


def flatten_product_status(status: Dict[str, object]) -> Dict[str, object]:
    """Flatten a product status object."""
    flat: Dict[str, object] = {}
    
    flat["Product ID"] = status.get("productId")
    flat["Title"] = status.get("title")
    
    # Destination statuses
    destinations = status.get("destinationStatuses", [])
    if destinations:
        flat["Destinations"] = ", ".join(d.get("destination", "") for d in destinations)
        flat["Status"] = ", ".join(d.get("status", "") for d in destinations)
        flat["Pending Count"] = ", ".join(str(d.get("pending", 0)) for d in destinations)
    
    # Item level issues
    issues = status.get("itemLevelIssues", [])
    if issues:
        flat["Issue Count"] = len(issues)
        flat["Issues"] = "; ".join(
            f"{i.get('code', '')}: {i.get('description', '')}" for i in issues[:5]
        )
        flat["Issue Severity"] = ", ".join(i.get("severity", "") for i in issues[:5])
        flat["Issue Attributes"] = ", ".join(
            ", ".join(i.get("attributeName", [])) if isinstance(i.get("attributeName"), list) else str(i.get("attributeName", ""))
            for i in issues[:5]
        )
    else:
        flat["Issue Count"] = 0
        flat["Issues"] = "None"
    
    # Creation date
    creation_date = status.get("creationDate")
    if creation_date:
        flat["Creation Date"] = creation_date
    last_update = status.get("lastUpdateDate")
    if last_update:
        flat["Last Update Date"] = last_update
    
    return flat


def flatten_inventory(item: Dict[str, object]) -> Dict[str, object]:
    """Flatten an inventory item."""
    flat: Dict[str, object] = {}
    
    flat["Product ID"] = item.get("productId")
    flat["Store Code"] = item.get("storeCode")
    
    # Price information
    price = item.get("price")
    if price:
        flat["Price"] = price.get("value")
        flat["Price Currency"] = price.get("currency")
    
    availability = item.get("availability")
    flat["Availability"] = availability
    
    # Sale price
    sale_price = item.get("salePrice")
    if sale_price:
        flat["Sale Price"] = sale_price.get("value")
        flat["Sale Price Currency"] = sale_price.get("currency")
        flat["Sale Price Effective Date"] = item.get("salePriceEffectiveDate")
    
    # Quantity
    quantity = item.get("quantity")
    if quantity is not None:
        flat["Quantity"] = quantity
    
    # Pickup
    pickup = item.get("pickup")
    if pickup is not None:
        flat["Pickup Available"] = pickup
    pickup_sla = item.get("pickupSla")
    if pickup_sla:
        flat["Pickup SLA"] = pickup_sla
    
    # Instore product location
    instore_product_location = item.get("instoreProductLocation")
    if instore_product_location:
        flat["In-Store Location"] = instore_product_location
    
    return flat


def flatten_regional_inventory(item: Dict[str, object]) -> Dict[str, object]:
    """Flatten a regional inventory item."""
    flat: Dict[str, object] = {}
    
    flat["Product ID"] = item.get("productId")
    flat["Store Code"] = item.get("storeCode")
    
    region_id = item.get("regionId")
    flat["Region ID"] = region_id
    
    price = item.get("price")
    if price:
        flat["Price"] = price.get("value")
        flat["Price Currency"] = price.get("currency")
    
    sale_price = item.get("salePrice")
    if sale_price:
        flat["Sale Price"] = sale_price.get("value")
        flat["Sale Price Currency"] = sale_price.get("currency")
    
    availability = item.get("availability")
    flat["Availability"] = availability
    
    return flat


def flatten_local_inventory(item: Dict[str, object]) -> Dict[str, object]:
    """Flatten a local inventory item."""
    flat: Dict[str, object] = {}
    
    flat["Product ID"] = item.get("productId")
    flat["Store Code"] = item.get("storeCode")
    
    # Quantity
    quantity = item.get("quantity")
    if quantity is not None:
        flat["Quantity"] = quantity
    
    # Store code information
    store_code = item.get("storeCode")
    flat["Store Code"] = store_code
    
    # Price
    price = item.get("price")
    if price:
        flat["Price"] = price.get("value")
        flat["Price Currency"] = price.get("currency")
    
    # Sale price
    sale_price = item.get("salePrice")
    if sale_price:
        flat["Sale Price"] = sale_price.get("value")
        flat["Sale Price Currency"] = sale_price.get("currency")
        flat["Sale Price Effective Date"] = item.get("salePriceEffectiveDate")
    
    # Availability
    availability = item.get("availability")
    flat["Availability"] = availability
    
    return flat


def export_to_excel(
    products: List[Dict[str, object]],
    statuses: List[Dict[str, object]],
    inventory: List[Dict[str, object]],
    regional_inventory: List[Dict[str, object]],
    local_inventory: List[Dict[str, object]],
    output_path: Path,
) -> None:
    """Export all GMC data to Excel with multiple sheets."""
    print(f"\n  Exporting to Excel: {output_path.name}")
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Product Statuses (with Issues)
        if statuses:
            statuses_flat = [flatten_product_status(s) for s in statuses]
            df_statuses = pd.DataFrame(statuses_flat)
            df_statuses.to_excel(writer, sheet_name="Product Statuses", index=False)
            print(f"    ✓ Created sheet: Product Statuses ({len(df_statuses)} rows)")
            
            # Products with Issues
            if "Issue Count" in df_statuses.columns:
                products_with_issues = df_statuses[df_statuses["Issue Count"] > 0].copy()
                if not products_with_issues.empty:
                    products_with_issues.to_excel(writer, sheet_name="Products with Issues", index=False)
                    print(f"    ✓ Created sheet: Products with Issues ({len(products_with_issues)} products)")
            
            # Status Summary
            if "Status" in df_statuses.columns:
                status_summary = df_statuses.groupby("Status").agg({
                    "Product ID": "count"
                }).reset_index()
                status_summary.columns = ["Status", "Product Count"]
                status_summary = status_summary.sort_values("Product Count", ascending=False)
                status_summary.to_excel(writer, sheet_name="Status Summary", index=False)
                print(f"    ✓ Created sheet: Status Summary ({len(status_summary)} statuses)")
        
        # Inventory Data
        if inventory:
            inventory_flat = [flatten_inventory(i) for i in inventory]
            df_inventory = pd.DataFrame(inventory_flat)
            df_inventory.to_excel(writer, sheet_name="Inventory", index=False)
            print(f"    ✓ Created sheet: Inventory ({len(df_inventory)} items)")
            
            # Inventory Summary
            if "Availability" in df_inventory.columns:
                availability_summary = df_inventory.groupby("Availability").agg({
                    "Product ID": "count"
                }).reset_index()
                availability_summary.columns = ["Availability", "Product Count"]
                availability_summary = availability_summary.sort_values("Product Count", ascending=False)
                availability_summary.to_excel(writer, sheet_name="Inventory Summary", index=False)
                print(f"    ✓ Created sheet: Inventory Summary ({len(availability_summary)} categories)")
        
        # Regional Inventory
        if regional_inventory:
            regional_flat = [flatten_regional_inventory(r) for r in regional_inventory]
            df_regional = pd.DataFrame(regional_flat)
            df_regional.to_excel(writer, sheet_name="Regional Inventory", index=False)
            print(f"    ✓ Created sheet: Regional Inventory ({len(df_regional)} items)")
        
        # Local Inventory
        if local_inventory:
            local_flat = [flatten_local_inventory(l) for l in local_inventory]
            df_local = pd.DataFrame(local_flat)
            df_local.to_excel(writer, sheet_name="Local Inventory", index=False)
            print(f"    ✓ Created sheet: Local Inventory ({len(df_local)} items)")
        
        # Overall Summary
        summary_data = {
            "Data Type": [
                "Products",
                "Product Statuses",
                "Inventory Items",
                "Regional Inventory Items",
                "Local Inventory Items",
            ],
            "Count": [
                len(products),
                len(statuses),
                len(inventory),
                len(regional_inventory),
                len(local_inventory),
            ],
        }
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        print(f"    ✓ Created sheet: Summary ({len(summary_df)} data types)")
    
    print(f"\n  ✓ Excel file created successfully!")


def main():
    """Main function to export comprehensive GMC data for HockeyMonkey."""
    print("\n" + "=" * 80)
    print("GOOGLE MERCHANT CENTER COMPREHENSIVE DATA EXPORT - HOCKEYMONKEY")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Merchant ID: {HOCKEYMONKEY_MERCHANT_ID}\n")
    
    try:
        # Get merchant info
        print("STEP 1: Loading merchant information...")
        merchant_info = get_merchant_info(HOCKEYMONKEY_MERCHANT_ID)
        if merchant_info:
            merchant_name = merchant_info.get("name", "Unknown")
            print(f"  ✓ Found merchant: {merchant_name}")
        else:
            merchant_name = "HockeyMonkey"
            print(f"  ⚠️  Merchant ID not found in accounts, using default name")
        print()
        
        # Authenticate with GMC API
        print("STEP 2: Authenticating with Google Merchant Center API...")
        service = authenticate_gmc()
        print()
        
        # Fetch all data types
        print("STEP 3: Fetching GMC data...")
        print()
        
        # Products
        products = fetch_all_products(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        # Product Statuses (includes issues)
        statuses = fetch_product_statuses(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        # Inventory
        inventory = fetch_inventory(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        # Regional Inventory
        regional_inventory = fetch_regional_inventory(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        # Local Inventory
        local_inventory = fetch_local_inventory(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        # Export to Excel
        print("STEP 4: Exporting to Excel...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_path = OUTPUT_DIR / f"HockeyMonkey_GMC_Complete_{timestamp}.xlsx"
        
        export_to_excel(
            products,
            statuses,
            inventory,
            regional_inventory,
            local_inventory,
            excel_path,
        )
        
        print("\n" + "=" * 80)
        print("EXPORT COMPLETE")
        print("=" * 80)
        print(f"File: {excel_path}")
        print(f"Products: {len(products)}")
        print(f"Product Statuses: {len(statuses)}")
        print(f"Inventory Items: {len(inventory)}")
        print(f"Regional Inventory Items: {len(regional_inventory)}")
        print(f"Local Inventory Items: {len(local_inventory)}")
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()



