"""
Script to check what columns/fields are available in GMC (Google Merchant Center) data.
This will help us identify if we have access to price, inventory status, and other useful fields.
"""

import sys
import pandas as pd
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

try:
    import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as gmc_module
    
    print("="*80)
    print("CHECKING GMC (Google Merchant Center) DATA COLUMNS")
    print("="*80)
    print()
    
    # Try to fetch GMC products (will use cache if available)
    print("Fetching GMC products data...")
    try:
        gmc_df = gmc_module.fetch_gmc_products(use_cache=True)
        
        if gmc_df.empty:
            print("\n⚠️  GMC DataFrame is empty - cannot check columns")
            sys.exit(1)
        
        print(f"\n✅ Successfully loaded GMC data")
        print(f"   Total rows: {len(gmc_df):,}")
        print(f"   Total columns: {len(gmc_df.columns)}")
        print()
        
        # Show all columns
        print("="*80)
        print("ALL GMC COLUMNS (sorted alphabetically)")
        print("="*80)
        print()
        
        # Sort columns alphabetically
        sorted_columns = sorted(gmc_df.columns)
        
        # Group columns by potential category (for better readability)
        price_related = [col for col in sorted_columns if 'price' in col.lower()]
        inventory_related = [col for col in sorted_columns if any(x in col.lower() for x in ['availability', 'inventory', 'stock', 'quantity'])]
        category_related = [col for col in sorted_columns if 'categor' in col.lower()]
        product_related = [col for col in sorted_columns if any(x in col.lower() for x in ['product', 'item', 'title', 'name', 'description', 'brand'])]
        other_columns = [col for col in sorted_columns if col not in price_related + inventory_related + category_related + product_related]
        
        # Print categorized columns
        if price_related:
            print(f"💰 PRICE-RELATED COLUMNS ({len(price_related)}):")
            for i, col in enumerate(price_related, 1):
                non_null = gmc_df[col].notna().sum()
                unique = gmc_df[col].nunique()
                print(f"  {i:2d}. {col:50s} (non-null: {non_null:,}, unique: {unique:,})")
            print()
        
        if inventory_related:
            print(f"📦 INVENTORY-RELATED COLUMNS ({len(inventory_related)}):")
            for i, col in enumerate(inventory_related, 1):
                non_null = gmc_df[col].notna().sum()
                unique = gmc_df[col].nunique()
                print(f"  {i:2d}. {col:50s} (non-null: {non_null:,}, unique: {unique:,})")
            print()
        
        if category_related:
            print(f"🏷️  CATEGORY-RELATED COLUMNS ({len(category_related)}):")
            for i, col in enumerate(category_related, 1):
                non_null = gmc_df[col].notna().sum()
                unique = gmc_df[col].nunique()
                print(f"  {i:2d}. {col:50s} (non-null: {non_null:,}, unique: {unique:,})")
            print()
        
        if product_related:
            print(f"📋 PRODUCT-RELATED COLUMNS ({len(product_related)}):")
            for i, col in enumerate(product_related, 1):
                non_null = gmc_df[col].notna().sum()
                unique = gmc_df[col].nunique()
                print(f"  {i:2d}. {col:50s} (non-null: {non_null:,}, unique: {unique:,})")
            print()
        
        if other_columns:
            print(f"📊 OTHER COLUMNS ({len(other_columns)}):")
            # Show first 30 other columns
            for i, col in enumerate(other_columns[:30], 1):
                non_null = gmc_df[col].notna().sum()
                unique = gmc_df[col].nunique()
                print(f"  {i:2d}. {col:50s} (non-null: {non_null:,}, unique: {unique:,})")
            if len(other_columns) > 30:
                print(f"  ... and {len(other_columns) - 30} more columns")
            print()
        
        # Show sample data for key columns
        print("="*80)
        print("SAMPLE DATA (First Row)")
        print("="*80)
        print()
        
        # Show sample values for price-related columns
        if price_related:
            print("💰 Price-Related Values:")
            for col in price_related[:5]:  # Show first 5 price columns
                if col in gmc_df.columns:
                    sample_val = gmc_df[col].iloc[0] if len(gmc_df) > 0 else None
                    print(f"  {col}: {sample_val}")
            print()
        
        # Show sample values for inventory-related columns
        if inventory_related:
            print("📦 Inventory-Related Values:")
            for col in inventory_related[:5]:  # Show first 5 inventory columns
                if col in gmc_df.columns:
                    sample_val = gmc_df[col].iloc[0] if len(gmc_df) > 0 else None
                    print(f"  {col}: {sample_val}")
            print()
        
        # Show all columns in a single list (for reference)
        print("="*80)
        print("COMPLETE COLUMN LIST (All Columns)")
        print("="*80)
        print()
        for i, col in enumerate(sorted_columns, 1):
            non_null = gmc_df[col].notna().sum()
            pct_non_null = (non_null / len(gmc_df) * 100) if len(gmc_df) > 0 else 0
            unique = gmc_df[col].nunique()
            dtype = gmc_df[col].dtype
            print(f"{i:3d}. {col:60s} | dtype: {str(dtype):15s} | non-null: {non_null:7,} ({pct_non_null:5.1f}%) | unique: {unique:6,}")
        
        print()
        print("="*80)
        print("SUMMARY")
        print("="*80)
        print(f"Total columns: {len(sorted_columns)}")
        print(f"Price-related columns: {len(price_related)}")
        print(f"Inventory-related columns: {len(inventory_related)}")
        print(f"Category-related columns: {len(category_related)}")
        print(f"Product-related columns: {len(product_related)}")
        print(f"Other columns: {len(other_columns)}")
        
    except Exception as e:
        print(f"\n❌ Error fetching GMC data: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
except ImportError as e:
    print(f"❌ Error importing GMC module: {e}")
    sys.exit(1)
