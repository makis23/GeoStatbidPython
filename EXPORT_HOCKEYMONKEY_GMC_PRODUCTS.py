"""Export Google Merchant Center product data for HockeyMonkey.

This script connects to Google Merchant Center API using service account
authentication and downloads all product data for HockeyMonkey, exporting
it to an Excel file with multiple sheets.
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

# HockeyMonkey Merchant ID (from gmc_accounts.txt)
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
            # Print more details if available
            if hasattr(e, 'content'):
                print(f"    Error details: {e.content[:500]}")
            break
    
    print(f"  ✓ Retrieved {len(products)} total products")
    return products


def flatten_product(product: Dict[str, object]) -> Dict[str, object]:
    """Flatten a product object into a flat dictionary for DataFrame."""
    flat: Dict[str, object] = {}
    
    # Basic fields
    flat["Channel"] = product.get("channel")
    flat["Content Language"] = product.get("contentLanguage")
    flat["Offer ID"] = product.get("offerId")
    flat["Target Country"] = product.get("targetCountry")
    
    # Product data
    product_data = product.get("product", {})
    
    # Product ID fields
    if "productId" in product_data:
        flat["Product ID"] = product_data.get("productId")
    if "channelExclusivity" in product_data:
        flat["Channel Exclusivity"] = product_data.get("channelExclusivity")
    
    # Product attributes
    attributes = product_data.get("attributes", {})
    
    # Common product attributes
    common_fields = [
        "brand", "condition", "description", "gtin", "imageLink", "itemGroupId",
        "link", "mpn", "price", "productType", "title", "availability",
        "color", "size", "material", "pattern", "gender", "ageGroup",
        "shipping", "shippingWeight", "shippingLength", "shippingWidth",
        "shippingHeight", "salePrice", "salePriceEffectiveDate", "costOfGoodsSold",
        "expirationDate", "includedDestination", "excludedDestination",
        "installment", "loyaltyPoints", "multipack", "customLabel0", "customLabel1",
        "customLabel2", "customLabel3", "customLabel4", "promotionId", "tax",
        "unitPricingBaseMeasure", "unitPricingMeasure", "mobileLink", "adult",
        "bundle", "energyEfficiencyClass", "minEnergyEfficiencyClass",
        "maxEnergyEfficiencyClass", "productHeight", "productLength", "productWeight",
        "productWidth", "sizeSystem", "sizeType", "additionalImageLink",
        "additionalSizeType", "adsGrouping", "adsLabels", "adsRedirect",
        "adwordsGrouping", "adwordsLabels", "adwordsRedirect", "ageGroup",
        "applink", "availabilityDate", "averageReviewRating", "brand",
        "canonicalLink", "color", "condition", "contentLanguage",
        "costOfGoodsSold", "customLabel0", "customLabel1", "customLabel2",
        "customLabel3", "customLabel4", "customNumber0", "customNumber1",
        "customNumber2", "customNumber3", "customNumber4", "description",
        "displayAdsId", "displayAdsLink", "displayAdsSimilarIds",
        "displayAdsTitle", "displayAdsValue", "energyEfficiencyClass",
        "excludedDestination", "expirationDate", "gender", "googleProductCategory",
        "gtin", "id", "identifierExists", "imageLink", "includedDestination",
        "installment", "isBundle", "itemGroupId", "link", "loyaltyPoints",
        "material", "maxHandlingTime", "minHandlingTime", "mobileLink",
        "mpn", "multipack", "offerId", "pattern", "pause", "pickupMethod",
        "pickupSla", "price", "productHeight", "productLength", "productLine",
        "productType", "productWeight", "productWidth", "promotionIds",
        "salePrice", "salePriceEffectiveDate", "sellOnGoogleQuantity",
        "shipping", "shippingHeight", "shippingLabel", "shippingLength",
        "shippingWeight", "shippingWidth", "shoppingAdsExcludedCountries",
        "size", "sizeSystem", "sizeType", "source", "structuredDescription",
        "structuredTitle", "tax", "taxCategory", "title", "transitTimeLabel",
        "unitPricingBaseMeasure", "unitPricingMeasure", "virtualModelLink"
    ]
    
    for field in common_fields:
        if field in attributes:
            value = attributes[field]
            # Handle nested structures
            if isinstance(value, dict):
                flat[field.capitalize()] = json.dumps(value)
            elif isinstance(value, list):
                flat[field.capitalize()] = ", ".join(str(v) for v in value)
            else:
                flat[field.capitalize()] = value
    
    # Shipping information (can be a list)
    if "shipping" in attributes:
        shipping = attributes["shipping"]
        if isinstance(shipping, list) and len(shipping) > 0:
            flat["Shipping"] = json.dumps(shipping)
        else:
            flat["Shipping"] = shipping
    
    # Additional image links (can be a list)
    if "additionalImageLink" in attributes:
        additional_images = attributes["additionalImageLink"]
        if isinstance(additional_images, list):
            flat["Additional Image Links"] = ", ".join(additional_images)
        else:
            flat["Additional Image Links"] = additional_images
    
    # Dates
    if "expirationDate" in attributes:
        flat["Expiration Date"] = attributes.get("expirationDate")
    if "salePriceEffectiveDate" in attributes:
        flat["Sale Price Effective Date"] = attributes.get("salePriceEffectiveDate")
    if "availabilityDate" in attributes:
        flat["Availability Date"] = attributes.get("availabilityDate")
    
    return flat


def export_to_excel(
    products: List[Dict[str, object]],
    output_path: Path,
    merchant_name: str,
) -> None:
    """Export product data to Excel with multiple sheets."""
    print(f"\n  Exporting to Excel: {output_path.name}")
    
    if not products:
        print("    ⚠️  No products to export")
        return
    
    # Flatten all products
    flattened_products = [flatten_product(p) for p in products]
    df_all = pd.DataFrame(flattened_products)
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # All Products
        df_all.to_excel(writer, sheet_name="All Products", index=False)
        print(f"    ✓ Created sheet: All Products ({len(df_all)} rows, {len(df_all.columns)} columns)")
        
        # Products by Availability
        if "Availability" in df_all.columns:
            availability_df = df_all.groupby("Availability").agg({
                "Offer ID": "count",
            }).reset_index()
            availability_df.columns = ["Availability", "Product Count"]
            availability_df = availability_df.sort_values("Product Count", ascending=False)
            availability_df.to_excel(writer, sheet_name="By Availability", index=False)
            print(f"    ✓ Created sheet: By Availability ({len(availability_df)} categories)")
        
        # Products by Condition
        if "Condition" in df_all.columns:
            condition_df = df_all.groupby("Condition").agg({
                "Offer ID": "count",
            }).reset_index()
            condition_df.columns = ["Condition", "Product Count"]
            condition_df = condition_df.sort_values("Product Count", ascending=False)
            condition_df.to_excel(writer, sheet_name="By Condition", index=False)
            print(f"    ✓ Created sheet: By Condition ({len(condition_df)} categories)")
        
        # Products by Brand (if available)
        if "Brand" in df_all.columns:
            brand_df = df_all.groupby("Brand").agg({
                "Offer ID": "count",
            }).reset_index()
            brand_df.columns = ["Brand", "Product Count"]
            brand_df = brand_df.sort_values("Product Count", ascending=False)
            brand_df.to_excel(writer, sheet_name="By Brand", index=False)
            print(f"    ✓ Created sheet: By Brand ({len(brand_df)} brands)")
        
        # Products by Product Type (if available)
        if "ProductType" in df_all.columns:
            type_df = df_all.groupby("ProductType").agg({
                "Offer ID": "count",
            }).reset_index()
            type_df.columns = ["Product Type", "Product Count"]
            type_df = type_df.sort_values("Product Count", ascending=False)
            type_df.to_excel(writer, sheet_name="By Product Type", index=False)
            print(f"    ✓ Created sheet: By Product Type ({len(type_df)} types)")
        
        # Summary statistics
        summary_data = {
            "Metric": [
                "Total Products",
                "Unique Offer IDs",
                "Unique Brands",
                "Unique Product Types",
                "Products with Price",
                "Products with Sale Price",
                "Products with Images",
                "Products with GTIN",
                "Products with MPN",
            ],
            "Value": [
                len(df_all),
                df_all["Offer ID"].nunique() if "Offer ID" in df_all.columns else 0,
                df_all["Brand"].nunique() if "Brand" in df_all.columns else 0,
                df_all["ProductType"].nunique() if "ProductType" in df_all.columns else 0,
                df_all["Price"].notna().sum() if "Price" in df_all.columns else 0,
                df_all["SalePrice"].notna().sum() if "SalePrice" in df_all.columns else 0,
                df_all["ImageLink"].notna().sum() if "ImageLink" in df_all.columns else 0,
                df_all["Gtin"].notna().sum() if "Gtin" in df_all.columns else 0,
                df_all["Mpn"].notna().sum() if "Mpn" in df_all.columns else 0,
            ],
        }
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        print(f"    ✓ Created sheet: Summary ({len(summary_df)} metrics)")
        
        # Products with missing critical fields
        missing_fields = []
        if "Title" in df_all.columns:
            missing_title = df_all[df_all["Title"].isna()].copy()
            if not missing_title.empty:
                missing_fields.append(("Missing Title", missing_title))
        
        if "Price" in df_all.columns:
            missing_price = df_all[df_all["Price"].isna()].copy()
            if not missing_price.empty:
                missing_fields.append(("Missing Price", missing_price))
        
        if "ImageLink" in df_all.columns:
            missing_image = df_all[df_all["ImageLink"].isna()].copy()
            if not missing_image.empty:
                missing_fields.append(("Missing Image", missing_image))
        
        if missing_fields:
            for sheet_name, df_missing in missing_fields:
                df_missing.to_excel(writer, sheet_name=sheet_name[:31], index=False)
                print(f"    ✓ Created sheet: {sheet_name[:31]} ({len(df_missing)} products)")
    
    print(f"\n  ✓ Excel file created successfully!")


def main():
    """Main function to export GMC product data for HockeyMonkey."""
    print("\n" + "=" * 80)
    print("GOOGLE MERCHANT CENTER PRODUCT EXPORT - HOCKEYMONKEY")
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
        print("  ✓ Authenticated successfully\n")
        
        # Fetch all products
        print("STEP 3: Fetching product data...")
        print()
        products = fetch_all_products(service, HOCKEYMONKEY_MERCHANT_ID)
        print()
        
        if not products:
            print("  ⚠️  No products found for this merchant")
            return
        
        # Export to Excel
        print("STEP 4: Exporting to Excel...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_path = OUTPUT_DIR / f"HockeyMonkey_GMC_Products_{timestamp}.xlsx"
        
        export_to_excel(products, excel_path, merchant_name)
        
        print("\n" + "=" * 80)
        print("EXPORT COMPLETE")
        print("=" * 80)
        print(f"File: {excel_path}")
        print(f"Total Products: {len(products)}")
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()

