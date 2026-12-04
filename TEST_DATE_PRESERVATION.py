"""
Test script to check Date column preservation through the data joining process.
This will help identify where Date is being lost.
"""

import pandas as pd
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add parent directory to path to import functions
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

# Import the necessary functions from COS_OVERSEND_UNDERSPEND_ANALYZER
from COS_OVERSEND_UNDERSPEND_ANALYZER import (
    fetch_google_ads_shopping_performance_standalone,
    fetch_gmc_products_standalone,
    fetch_ga4_product_data_standalone,
    ga4_authenticate_standalone,
    load_oauth_config,
    fetch_access_token,
    CLIENT_IDS
)

def print_dataframe_info(df, step_name, include_sample=True):
    """Print detailed information about a DataFrame."""
    print("\n" + "="*80)
    print(f"📊 {step_name}")
    print("="*80)
    
    if df is None or df.empty:
        print(f"  ❌ DataFrame is None or empty")
        return
    
    print(f"  ✅ DataFrame shape: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"  📋 Columns: {list(df.columns)[:20]}...")  # Show first 20 columns
    
    # Check for Date column specifically
    if 'Date' in df.columns:
        print(f"  ✅ Date column EXISTS")
        date_count = df['Date'].notna().sum()
        unique_dates = df['Date'].nunique()
        date_min = df['Date'].min()
        date_max = df['Date'].max()
        print(f"     - Non-null dates: {date_count}/{len(df)} ({date_count/len(df)*100:.1f}%)")
        print(f"     - Unique dates: {unique_dates}")
        print(f"     - Date range: {date_min} to {date_max}")
        
        # Show sample dates
        sample_dates = df['Date'].dropna().unique()[:5]
        print(f"     - Sample dates: {list(sample_dates)}")
    else:
        print(f"  ❌ Date column MISSING")
        print(f"     - Looking for: 'Date' (case-sensitive)")
        print(f"     - Available columns: {list(df.columns)}")
    
    # Show sample data if requested
    if include_sample and not df.empty:
        print(f"\n  📄 Sample rows (first 3):")
        print(df.head(3).to_string())
    
    print("="*80)


def test_date_preservation(client_name="Simply Seattle"):
    """Test Date preservation through the entire data joining process."""
    
    print("\n" + "="*100)
    print("🔍 TESTING DATE COLUMN PRESERVATION")
    print("="*100)
    print(f"Client: {client_name}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*100)
    
    # Get client IDs
    if client_name not in CLIENT_IDS:
        print(f"❌ Error: Client '{client_name}' not found in CLIENT_IDS")
        print(f"Available clients: {list(CLIENT_IDS.keys())}")
        return
    
    client_ids = CLIENT_IDS[client_name]
    print(f"\nClient IDs:")
    print(f"  - Merchant ID: {client_ids.get('merchant_id', 'N/A')}")
    print(f"  - Customer ID: {client_ids.get('customer_id', 'N/A')}")
    print(f"  - GA4 ID: {client_ids.get('ga4_id', 'N/A')}")
    
    # Date range (last 30 days)
    end_date = datetime.now() - timedelta(days=1)
    start_date = end_date - timedelta(days=30)
    
    print(f"\nDate Range:")
    print(f"  - Start: {start_date.date()}")
    print(f"  - End: {end_date.date()}")
    
    # STEP 1: Load OAuth config and get access token
    print("\n" + "="*100)
    print("STEP 1: AUTHENTICATING FOR GOOGLE ADS")
    print("="*100)
    
    try:
        oauth_config = load_oauth_config()
        access_token = fetch_access_token(oauth_config)
        print(f"  ✅ OAuth config loaded")
        print(f"  ✅ Access token obtained")
    except Exception as e:
        print(f"❌ Error authenticating: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # STEP 2: Fetch Google Ads data
    print("\n" + "="*100)
    print("STEP 2: FETCHING GOOGLE ADS DATA")
    print("="*100)
    
    try:
        googleads_df = fetch_google_ads_shopping_performance_standalone(
            customer_id=client_ids['customer_id'],
            config=oauth_config,
            access_token=access_token,
            start_date=start_date.date(),
            end_date=end_date.date(),
            use_cache=False,  # Force fresh fetch
            client_label=client_name
        )
        
        # Additional debugging
        if googleads_df is not None and not googleads_df.empty:
            print(f"\n  ✅ DataFrame created successfully")
            print(f"     Shape: {googleads_df.shape}")
            print(f"     Columns: {list(googleads_df.columns)}")
            if 'Date' in googleads_df.columns:
                print(f"     Date column exists: {googleads_df['Date'].notna().sum()} non-null dates")
        elif googleads_df is not None:
            print(f"\n  ⚠️  DataFrame is empty (shape: {googleads_df.shape})")
        else:
            print(f"\n  ❌ DataFrame is None")
        
        print_dataframe_info(googleads_df, "Google Ads Data (Raw - After Fetch)", include_sample=True)
    except Exception as e:
        print(f"❌ Error fetching Google Ads data: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # STEP 3: Prepare Google Ads data (normalize product name)
    print("\n" + "="*100)
    print("STEP 3: PREPARING GOOGLE ADS DATA (Normalize Product Name)")
    print("="*100)
    
    # Initialize googleads_prepared (will be empty DataFrame if googleads_df is empty)
    googleads_prepared = pd.DataFrame()
    
    if not googleads_df.empty:
        googleads_prepared = googleads_df.copy()
        
        # Normalize product name
        if "Product Title" in googleads_prepared.columns:
            googleads_prepared["Normalized_Product_Name"] = (
                googleads_prepared["Product Title"]
                .astype(str)
                .str.lower()
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True)
            )
            googleads_prepared["Product Name"] = googleads_prepared["Product Title"]
        
        print_dataframe_info(googleads_prepared, "Google Ads Data (After Normalization)", include_sample=False)
    else:
        print("  ⚠️  Google Ads data is empty - skipping normalization")
    
    # STEP 4: Aggregate Google Ads by Date + Product
    print("\n" + "="*100)
    print("STEP 4: AGGREGATING GOOGLE ADS DATA (By Date + Product)")
    print("="*100)
    
    # Initialize googleads_by_product (will be empty DataFrame if googleads_prepared is empty)
    googleads_by_product = pd.DataFrame()
    
    if not googleads_prepared.empty and "Normalized_Product_Name" in googleads_prepared.columns:
        # Aggregate columns
        agg_dict = {
            "Clicks": "sum",
            "Impressions": "sum",
            "Cost (USD)": "sum",
            "Conversions": "sum",
            "Conversion Value (USD)": "sum",
            "Campaign Name": "first",
            "Device": "first",
        }
        if "Product Name" in googleads_prepared.columns:
            agg_dict["Product Name"] = "first"
        if "Product Title" in googleads_prepared.columns:
            agg_dict["Product Title"] = "first"
        if "Product Item ID" in googleads_prepared.columns:
            agg_dict["Product Item ID"] = "first"
        
        if "Date" in googleads_prepared.columns:
            # Aggregate by Date + Product to preserve daily granularity
            googleads_by_product = googleads_prepared.groupby(["Date", "Normalized_Product_Name"]).agg(agg_dict).reset_index()
            print(f"  ✅ Aggregated by Date + Product")
        else:
            # Fallback: aggregate by Product only
            googleads_by_product = googleads_prepared.groupby("Normalized_Product_Name").agg(agg_dict).reset_index()
            print(f"  ⚠️  No Date column - aggregated by Product only")
        
        print_dataframe_info(googleads_by_product, "Google Ads Data (After Aggregation)", include_sample=False)
    
    # STEP 5: Fetch GMC products
    print("\n" + "="*100)
    print("STEP 5: FETCHING GMC PRODUCTS")
    print("="*100)
    
    try:
        gmc_products = fetch_gmc_products_standalone(
            merchant_id=client_ids['merchant_id'],
            use_cache=False,  # Force fresh fetch
            client_label=client_name
        )
        print_dataframe_info(gmc_products, "GMC Products (Raw - After Fetch)", include_sample=False)
    except Exception as e:
        print(f"❌ Error fetching GMC products: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # STEP 6: Prepare GMC products (normalize product name)
    print("\n" + "="*100)
    print("STEP 6: PREPARING GMC PRODUCTS (Normalize Product Name)")
    print("="*100)
    
    if not gmc_products.empty:
        gmc_products_clean = gmc_products.copy()
        
        # Find title column
        title_col = None
        for col in ['title', 'name', 'product.title', 'product.name']:
            if col in gmc_products_clean.columns:
                title_col = col
                break
        
        if title_col:
            gmc_products_clean["Normalized_Product_Name"] = (
                gmc_products_clean[title_col]
                .astype(str)
                .str.lower()
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True)
            )
            print(f"  ✅ Normalized GMC product names using column: {title_col}")
        else:
            print(f"  ❌ No title column found in GMC products")
            print(f"     Available columns: {list(gmc_products_clean.columns)}")
        
        print_dataframe_info(gmc_products_clean, "GMC Products (After Normalization)", include_sample=False)
    else:
        print("  ⚠️  GMC products data is empty - skipping normalization")
    
    # STEP 7: Join Google Ads with GMC
    print("\n" + "="*100)
    print("STEP 7: JOINING GOOGLE ADS WITH GMC")
    print("="*100)
    
    # Initialize joined_df (will be empty DataFrame if cannot join)
    joined_df = pd.DataFrame()
    
    if not googleads_by_product.empty and not gmc_products_clean.empty and "Normalized_Product_Name" in gmc_products_clean.columns:
        print(f"  Before merge:")
        print(f"    - Google Ads rows: {len(googleads_by_product)}")
        print(f"    - GMC products: {len(gmc_products_clean)}")
        print(f"    - Date in Google Ads: {'Date' in googleads_by_product.columns}")
        print(f"    - Date in GMC: {'Date' in gmc_products_clean.columns}")
        
        joined_df = googleads_by_product.merge(
            gmc_products_clean,
            on="Normalized_Product_Name",
            how="left",
            suffixes=("", "_GMC")
        )
        
        print(f"\n  After merge:")
        print(f"    - Joined rows: {len(joined_df)}")
        print(f"    - Date in joined: {'Date' in joined_df.columns}")
        
        if "Normalized_Product_Name" in joined_df.columns:
            joined_df = joined_df.drop(columns=["Normalized_Product_Name"])
        
        print_dataframe_info(joined_df, "Joined Data (Google Ads + GMC)", include_sample=False)
    else:
        print(f"  ❌ Cannot join - missing required data or columns")
        if googleads_by_product.empty:
            print(f"     - Google Ads data is empty")
        if gmc_products_clean.empty:
            print(f"     - GMC products data is empty")
        if "Normalized_Product_Name" not in gmc_products_clean.columns:
            print(f"     - GMC products missing 'Normalized_Product_Name' column")
    
    # STEP 8: Fetch GA4 data
    print("\n" + "="*100)
    print("STEP 8: FETCHING GA4 DATA")
    print("="*100)
    
    try:
        ga4_client = ga4_authenticate_standalone()
        if ga4_client:
            ga4_df = fetch_ga4_product_data_standalone(
                ga4_id=client_ids['ga4_id'],
                client=ga4_client,
                start_date=start_date.date(),
                end_date=end_date.date(),
                use_cache=False,  # Force fresh fetch
                client_label=client_name
            )
            print_dataframe_info(ga4_df, "GA4 Data (Raw - After Fetch)", include_sample=False)
        else:
            print(f"  ⚠️  Could not authenticate GA4 - skipping GA4 data")
            ga4_df = pd.DataFrame()
    except Exception as e:
        print(f"❌ Error fetching GA4 data: {e}")
        import traceback
        traceback.print_exc()
        ga4_df = pd.DataFrame()
    
    # STEP 9: Prepare GA4 data (normalize product name)
    print("\n" + "="*100)
    print("STEP 9: PREPARING GA4 DATA (Normalize Product Name)")
    print("="*100)
    
    # Initialize ga4_by_product (will be empty DataFrame if ga4_df is empty or missing)
    ga4_by_product = pd.DataFrame()
    
    if ga4_df is not None and not ga4_df.empty and "Product Name" in ga4_df.columns:
        ga4_normalized = ga4_df.copy()
        ga4_normalized["Normalized_Product_Name"] = (
            ga4_normalized["Product Name"]
            .astype(str)
            .str.lower()
            .str.strip()
            .str.replace(r'\s+', ' ', regex=True)
        )
        
        # Aggregate GA4 by product (preserve Date if available)
        if "Date" in ga4_normalized.columns:
            ga4_by_product = ga4_normalized.groupby(["Date", "Normalized_Product_Name"]).agg({
                "GA4 Revenue": "sum",
                "GA4 Purchases": "sum"
            }).reset_index()
            print(f"  ✅ Aggregated by Date + Product")
        else:
            ga4_by_product = ga4_normalized.groupby("Normalized_Product_Name").agg({
                "GA4 Revenue": "sum",
                "GA4 Purchases": "sum"
            }).reset_index()
            print(f"  ⚠️  No Date column - aggregated by Product only")
        
        print_dataframe_info(ga4_by_product, "GA4 Data (After Normalization & Aggregation)", include_sample=False)
    else:
        if ga4_df is None or ga4_df.empty:
            print(f"  ⚠️  GA4 data is empty or None - skipping normalization")
            print(f"  ✅ Will proceed with joined_df (Google Ads + GMC) only")
        else:
            print(f"  ⚠️  GA4 data missing 'Product Name' column - skipping normalization")
            print(f"     Available columns: {list(ga4_df.columns)[:10]}...")
    
    # STEP 10: Join GA4 with joined data
    print("\n" + "="*100)
    print("STEP 10: JOINING GA4 WITH JOINED DATA")
    print("="*100)
    
    # Initialize final_joined_df (default to joined_df if cannot join with GA4)
    final_joined_df = joined_df.copy() if 'joined_df' in locals() and not joined_df.empty else pd.DataFrame()
    
    if 'joined_df' in locals() and not joined_df.empty and 'ga4_by_product' in locals() and not ga4_by_product.empty:
        # Normalize joined_df product name for merge
        if "Product Name" in joined_df.columns:
            joined_df_normalized = joined_df.copy()
            joined_df_normalized["Normalized_Product_Name"] = (
                joined_df_normalized["Product Name"]
                .astype(str)
                .str.lower()
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True)
            )
            
            print(f"  Before merge:")
            print(f"    - Joined data rows: {len(joined_df_normalized)}")
            print(f"    - GA4 data rows: {len(ga4_by_product)}")
            print(f"    - Date in joined data: {'Date' in joined_df_normalized.columns}")
            print(f"    - Date in GA4: {'Date' in ga4_by_product.columns}")
            
            # Merge GA4 data
            ga4_merge_cols = ["Normalized_Product_Name", "GA4 Revenue", "GA4 Purchases"]
            if "Date" in ga4_by_product.columns and "Date" in joined_df_normalized.columns:
                ga4_merge_cols.append("Date")
                # Merge on Date + Product Name to preserve daily granularity
                final_joined_df = joined_df_normalized.merge(
                    ga4_by_product[ga4_merge_cols],
                    on=["Date", "Normalized_Product_Name"],
                    how="left"
                )
                print(f"    ✅ Merged on Date + Product Name")
            else:
                # Fallback: merge on Product Name only
                final_joined_df = joined_df_normalized.merge(
                    ga4_by_product[ga4_merge_cols],
                    on="Normalized_Product_Name",
                    how="left"
                )
                if "Date" in joined_df_normalized.columns:
                    print(f"    ⚠️  Merged on Product Name only (GA4 has no Date) - Date should be preserved from left")
                else:
                    print(f"    ⚠️  Merged on Product Name only (neither has Date)")
            
            if "Normalized_Product_Name" in final_joined_df.columns:
                final_joined_df = final_joined_df.drop(columns=["Normalized_Product_Name"])
            
            print(f"\n  After merge:")
            print(f"    - Final joined rows: {len(final_joined_df)}")
            print(f"    - Date in final joined: {'Date' in final_joined_df.columns}")
            
            print_dataframe_info(final_joined_df, "Final Joined Data (Google Ads + GMC + GA4)", include_sample=True)
        else:
            print(f"  ❌ Joined data missing 'Product Name' column - cannot merge with GA4")
            print(f"  ✅ Final result will be joined_df (Google Ads + GMC) without GA4")
            if 'joined_df' in locals() and not joined_df.empty:
                final_joined_df = joined_df.copy()
                print(f"     Date in final result (without GA4): {'Date' in final_joined_df.columns}")
                print_dataframe_info(final_joined_df, "Final Joined Data (Google Ads + GMC, No GA4)", include_sample=True)
    else:
        # GA4 join failed or not available - use joined_df as final result
        if 'joined_df' not in locals() or joined_df.empty:
            print(f"  ⚠️  Cannot join GA4 - joined_df is empty or missing")
            final_joined_df = pd.DataFrame()
        elif 'ga4_by_product' not in locals() or ga4_by_product.empty:
            print(f"  ⚠️  Cannot join GA4 - GA4 data is empty or missing")
            print(f"  ✅ Final result will be joined_df (Google Ads + GMC) without GA4")
            if 'joined_df' in locals() and not joined_df.empty:
                final_joined_df = joined_df.copy()
                print(f"     Date in final result (without GA4): {'Date' in final_joined_df.columns}")
                print_dataframe_info(final_joined_df, "Final Joined Data (Google Ads + GMC, No GA4)", include_sample=True)
        else:
            print(f"  ⚠️  Cannot join GA4 - unknown reason")
            if 'joined_df' in locals() and not joined_df.empty:
                final_joined_df = joined_df.copy()
                print(f"  ✅ Using joined_df (Google Ads + GMC) as final result")
                print(f"     Date in final result: {'Date' in final_joined_df.columns}")
                print_dataframe_info(final_joined_df, "Final Joined Data (Google Ads + GMC, No GA4)", include_sample=True)
    
    # FINAL SUMMARY
    print("\n" + "="*100)
    print("📋 FINAL SUMMARY")
    print("="*100)
    
    steps = [
        ("Google Ads (Raw)", googleads_df),
        ("Google Ads (After Aggregation)", googleads_by_product if not googleads_prepared.empty else pd.DataFrame()),
        ("After GMC Join", joined_df if 'joined_df' in locals() else pd.DataFrame()),
        ("Final (After GA4 Join)", final_joined_df if 'final_joined_df' in locals() else pd.DataFrame())
    ]
    
    print(f"\n{'Step':<40} {'Has Date':<15} {'Rows':<15} {'Unique Dates':<15}")
    print("-" * 100)
    
    for step_name, df in steps:
        if df is not None and not df.empty:
            has_date = "Date" in df.columns
            rows = len(df)
            unique_dates = df['Date'].nunique() if has_date else 0
            status = "✅ YES" if has_date else "❌ NO"
            print(f"{step_name:<40} {status:<15} {rows:<15} {unique_dates:<15}")
        else:
            print(f"{step_name:<40} {'N/A':<15} {'0':<15} {'0':<15}")
    
    print("="*100)
    
    # Conclusion
    print("\n🎯 CONCLUSION:")
    if final_joined_df is not None and not final_joined_df.empty and "Date" in final_joined_df.columns:
        print("  ✅ SUCCESS: Date column is preserved through the entire joining process!")
        print(f"     Final data has {final_joined_df['Date'].nunique()} unique dates")
    else:
        print("  ❌ FAILURE: Date column was lost during the joining process")
        print("     Check the steps above to identify where Date was lost")
    
    print("="*100)


if __name__ == "__main__":
    # Test with Simply Seattle
    test_date_preservation("Simply Seattle")
    
    print("\n\n")
    
    # Test with Daniel House Club
    test_date_preservation("Daniel House Club")
