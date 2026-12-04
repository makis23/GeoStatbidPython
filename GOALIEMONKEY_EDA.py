"""
GoalieMonkey Raw Data EDA (Exploratory Data Analysis)
======================================================
This script loads the GoalieMonkey raw data file and performs comprehensive EDA.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime

# Setup
BASE_DIR = Path(__file__).parent
RAW_DATA_PATH = BASE_DIR / "goaliemonkey_rawdata.txt"

print("="*80)
print("GOALIEMONKEY RAW DATA - EXPLORATORY DATA ANALYSIS")
print("="*80)
print(f"File: {RAW_DATA_PATH.name}")
print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print("="*80)

# ============================================================================
# 1. LOAD DATA
# ============================================================================
print("\n" + "="*80)
print("STEP 1: LOADING DATA")
print("="*80)

try:
    print(f"  📖 Reading raw data file: {RAW_DATA_PATH.name}...")
    df = pd.read_csv(
        RAW_DATA_PATH,
        sep='\t',
        quotechar='"',
        low_memory=False,
        encoding='utf-8'
    )
    print(f"  ✅ Successfully loaded {len(df):,} rows")
    print(f"  ✅ Total columns: {len(df.columns)}")
except Exception as e:
    print(f"  ❌ Error loading file: {e}")
    raise

# ============================================================================
# 2. BASIC INFORMATION
# ============================================================================
print("\n" + "="*80)
print("STEP 2: BASIC INFORMATION")
print("="*80)

print(f"\n  📊 Dataset Shape:")
print(f"     Rows: {len(df):,}")
print(f"     Columns: {len(df.columns)}")

print(f"\n  📋 Column Names (first 20):")
for i, col in enumerate(df.columns[:20], 1):
    print(f"     {i:2d}. {col}")
if len(df.columns) > 20:
    print(f"     ... and {len(df.columns) - 20} more columns")

print(f"\n  📊 Data Types Summary:")
dtype_counts = df.dtypes.value_counts()
for dtype, count in dtype_counts.items():
    print(f"     {dtype}: {count} columns")

# ============================================================================
# 3. MISSING VALUES
# ============================================================================
print("\n" + "="*80)
print("STEP 3: MISSING VALUES ANALYSIS")
print("="*80)

missing = df.isnull().sum()
missing_pct = (missing / len(df) * 100).round(2)
missing_df = pd.DataFrame({
    'Column': missing.index,
    'Missing_Count': missing.values,
    'Missing_Pct': missing_pct.values
})
missing_df = missing_df[missing_df['Missing_Count'] > 0].sort_values('Missing_Count', ascending=False)

if len(missing_df) > 0:
    print(f"\n  ⚠️  Columns with missing values: {len(missing_df)}")
    print(f"\n  Top 20 columns with most missing values:")
    for idx, row in missing_df.head(20).iterrows():
        print(f"     {row['Column']:40s} | {row['Missing_Count']:8,} ({row['Missing_Pct']:6.2f}%)")
else:
    print(f"\n  ✅ No missing values found")

# ============================================================================
# 4. KEY COLUMNS ANALYSIS
# ============================================================================
print("\n" + "="*80)
print("STEP 4: KEY COLUMNS ANALYSIS")
print("="*80)

key_columns = ['cost', 'price', 'sale_price', 'brand', 'margin', 'profit', 'revenue']

for col in key_columns:
    if col in df.columns:
        print(f"\n  📊 {col.upper()}:")
        print(f"     Data type: {df[col].dtype}")
        
        # Convert to numeric if possible
        if df[col].dtype == 'object':
            df[f'{col}_numeric'] = pd.to_numeric(df[col], errors='coerce')
            numeric_col = f'{col}_numeric'
        else:
            numeric_col = col
        
        # Count non-null
        non_null = df[numeric_col].notna().sum()
        print(f"     Non-null values: {non_null:,} ({non_null/len(df)*100:.2f}%)")
        
        # Count non-zero (if numeric)
        if df[numeric_col].dtype in ['int64', 'float64']:
            non_zero = (df[numeric_col] != 0).sum()
            print(f"     Non-zero values: {non_zero:,} ({non_zero/len(df)*100:.2f}%)")
            
            if non_zero > 0:
                valid_values = df[numeric_col][df[numeric_col] != 0].dropna()
                if len(valid_values) > 0:
                    print(f"     Min: {valid_values.min():.2f}")
                    print(f"     Max: {valid_values.max():.2f}")
                    print(f"     Mean: {valid_values.mean():.2f}")
                    print(f"     Median: {valid_values.median():.2f}")
                    
                    # Show sample values
                    sample_values = valid_values.head(5).tolist()
                    print(f"     Sample values: {sample_values}")
        else:
            # For non-numeric, show unique values count
            unique_count = df[col].nunique()
            print(f"     Unique values: {unique_count}")
            if unique_count <= 20:
                print(f"     Unique values: {df[col].unique().tolist()}")
            else:
                print(f"     Sample values: {df[col].dropna().head(10).tolist()}")
    else:
        print(f"\n  ❌ {col.upper()}: Column not found")

# ============================================================================
# 5. BRAND ANALYSIS
# ============================================================================
print("\n" + "="*80)
print("STEP 5: BRAND ANALYSIS")
print("="*80)

if 'brand' in df.columns:
    brand_counts = df['brand'].value_counts()
    print(f"\n  📊 Total unique brands: {brand_counts.nunique()}")
    print(f"\n  Top 20 brands by product count:")
    for brand, count in brand_counts.head(20).items():
        pct = (count / len(df) * 100)
        print(f"     {brand:40s} | {count:6,} products ({pct:5.2f}%)")
    
    # Brand with cost/price data
    if 'cost' in df.columns and 'price' in df.columns:
        df['cost_num'] = pd.to_numeric(df['cost'], errors='coerce')
        df['price_num'] = pd.to_numeric(df['price'], errors='coerce')
        
        brands_with_data = df[(df['cost_num'] > 0) & (df['price_num'] > 0)]['brand'].value_counts()
        print(f"\n  📊 Brands with cost AND price data: {brands_with_data.nunique()}")
        print(f"\n  Top 20 brands with cost/price data:")
        for brand, count in brands_with_data.head(20).items():
            pct = (count / len(df) * 100)
            print(f"     {brand:40s} | {count:6,} products ({pct:5.2f}%)")
else:
    print(f"\n  ❌ Brand column not found")

# ============================================================================
# 6. MARGIN CALCULATION ANALYSIS
# ============================================================================
print("\n" + "="*80)
print("STEP 6: MARGIN CALCULATION ANALYSIS")
print("="*80)

if 'cost' in df.columns and 'price' in df.columns:
    # Convert to numeric
    df['cost_num'] = pd.to_numeric(df['cost'], errors='coerce')
    df['price_num'] = pd.to_numeric(df['price'], errors='coerce')
    
    # Use sale_price if available, otherwise price
    if 'sale_price' in df.columns:
        df['sale_price_num'] = pd.to_numeric(df['sale_price'], errors='coerce')
        df['final_price'] = df['sale_price_num'].fillna(df['price_num'])
    else:
        df['final_price'] = df['price_num']
    
    # Calculate margin
    valid_mask = (df['cost_num'] > 0) & (df['final_price'] > 0)
    df['calculated_margin'] = np.nan
    df.loc[valid_mask, 'calculated_margin'] = (
        (df.loc[valid_mask, 'final_price'] - df.loc[valid_mask, 'cost_num']) / 
        df.loc[valid_mask, 'final_price'] * 100
    ).round(2)
    
    valid_margins = df['calculated_margin'].dropna()
    
    print(f"\n  📊 Margin Calculation Results:")
    print(f"     Products with valid cost AND price: {valid_mask.sum():,}")
    print(f"     Products with calculated margins: {len(valid_margins):,}")
    
    if len(valid_margins) > 0:
        print(f"\n  📊 Calculated Margin Statistics:")
        print(f"     Min: {valid_margins.min():.2f}%")
        print(f"     Max: {valid_margins.max():.2f}%")
        print(f"     Mean: {valid_margins.mean():.2f}%")
        print(f"     Median: {valid_margins.median():.2f}%")
        print(f"     Std Dev: {valid_margins.std():.2f}%")
        
        # Margin distribution
        print(f"\n  📊 Margin Distribution:")
        print(f"     Negative margins: {(valid_margins < 0).sum():,} ({(valid_margins < 0).sum()/len(valid_margins)*100:.2f}%)")
        print(f"     0-25% margins: {((valid_margins >= 0) & (valid_margins < 25)).sum():,} ({((valid_margins >= 0) & (valid_margins < 25)).sum()/len(valid_margins)*100:.2f}%)")
        print(f"     25-50% margins: {((valid_margins >= 25) & (valid_margins < 50)).sum():,} ({((valid_margins >= 25) & (valid_margins < 50)).sum()/len(valid_margins)*100:.2f}%)")
        print(f"     50-75% margins: {((valid_margins >= 50) & (valid_margins < 75)).sum():,} ({((valid_margins >= 50) & (valid_margins < 75)).sum()/len(valid_margins)*100:.2f}%)")
        print(f"     75-100% margins: {((valid_margins >= 75) & (valid_margins <= 100)).sum():,} ({((valid_margins >= 75) & (valid_margins <= 100)).sum()/len(valid_margins)*100:.2f}%)")
        print(f"     >100% margins: {(valid_margins > 100).sum():,} ({(valid_margins > 100).sum()/len(valid_margins)*100:.2f}%)")
        
        # Brand-level margin summary
        if 'brand' in df.columns:
            brand_margins = df[df['calculated_margin'].notna()].groupby('brand')['calculated_margin'].agg(['count', 'mean', 'min', 'max']).round(2)
            brand_margins = brand_margins.sort_values('mean', ascending=False)
            
            print(f"\n  📊 Brand-Level Margin Summary (Top 20):")
            print(f"     {'Brand':<40} | Count | Mean % | Min % | Max %")
            print(f"     {'-'*40} | {'-'*5} | {'-'*6} | {'-'*5} | {'-'*5}")
            for brand, row in brand_margins.head(20).iterrows():
                print(f"     {brand:<40} | {int(row['count']):5,} | {row['mean']:6.2f} | {row['min']:5.2f} | {row['max']:5.2f}")
    else:
        print(f"\n  ⚠️  No valid margins could be calculated")
else:
    print(f"\n  ❌ Cannot calculate margins: missing 'cost' or 'price' column")

# ============================================================================
# 7. EXISTING MARGIN COLUMN ANALYSIS
# ============================================================================
print("\n" + "="*80)
print("STEP 7: EXISTING MARGIN COLUMN ANALYSIS")
print("="*80)

if 'margin' in df.columns:
    df['margin_num'] = pd.to_numeric(df['margin'], errors='coerce')
    margin_nonzero = (df['margin_num'].notna() & (df['margin_num'] != 0)).sum()
    
    print(f"\n  📊 Existing Margin Column:")
    print(f"     Non-null values: {df['margin_num'].notna().sum():,}")
    print(f"     Non-zero values: {margin_nonzero:,}")
    
    if margin_nonzero > 0:
        valid_margins = df['margin_num'][df['margin_num'] != 0].dropna()
        print(f"     Min: {valid_margins.min():.2f}")
        print(f"     Max: {valid_margins.max():.2f}")
        print(f"     Mean: {valid_margins.mean():.2f}")
        print(f"     Format: {'Percentage' if valid_margins.max() > 1 else 'Decimal'}")
    else:
        print(f"     ⚠️  All values are 0 or NaN - will use calculated margins")
else:
    print(f"\n  ℹ️  No existing margin column - will use calculated margins")

# ============================================================================
# 8. SAMPLE DATA
# ============================================================================
print("\n" + "="*80)
print("STEP 8: SAMPLE DATA")
print("="*80)

print(f"\n  📊 First 5 rows (key columns only):")
key_cols = [col for col in ['sku', 'brand', 'cost', 'price', 'sale_price', 'margin', 'calculated_margin'] if col in df.columns]
if key_cols:
    print(df[key_cols].head().to_string())
else:
    print(df.head().to_string())

# ============================================================================
# 9. SUMMARY
# ============================================================================
print("\n" + "="*80)
print("SUMMARY")
print("="*80)

print(f"\n  ✅ Data loaded successfully: {len(df):,} rows, {len(df.columns)} columns")
print(f"  ✅ Key columns found:")
if 'cost' in df.columns:
    cost_valid = (pd.to_numeric(df['cost'], errors='coerce') > 0).sum()
    print(f"     - cost: {cost_valid:,} rows with cost > 0")
if 'price' in df.columns:
    price_valid = (pd.to_numeric(df['price'], errors='coerce') > 0).sum()
    print(f"     - price: {price_valid:,} rows with price > 0")
if 'brand' in df.columns:
    print(f"     - brand: {df['brand'].nunique()} unique brands")
if 'margin' in df.columns:
    margin_valid = (pd.to_numeric(df['margin'], errors='coerce').notna() & (pd.to_numeric(df['margin'], errors='coerce') != 0)).sum()
    print(f"     - margin: {margin_valid:,} rows with non-zero margin (will use calculated if 0)")

if 'calculated_margin' in df.columns:
    calc_margin_count = df['calculated_margin'].notna().sum()
    if calc_margin_count > 0:
        avg_margin = df['calculated_margin'].mean()
        print(f"\n  ✅ Margin calculation: {calc_margin_count:,} products with calculated margins")
        print(f"     Average margin: {avg_margin:.2f}%")
    else:
        print(f"\n  ⚠️  Margin calculation: No valid margins calculated")

print("\n" + "="*80)
print("STEP 9: GENERATING MARGIN CSV")
print("="*80)

# ============================================================================
# 9. GENERATE MARGIN CSV
# ============================================================================

MARGIN_CSV_PATH = BASE_DIR / "GoalieMonkey Margin.csv"

print(f"\n  📊 Generating brand-level margin CSV...")

try:
    # Ensure we have calculated margins
    if 'calculated_margin' not in df.columns:
        print(f"  ⚠️  Calculated margins not found - recalculating...")
        # Recalculate if needed
        df['cost_num'] = pd.to_numeric(df['cost'], errors='coerce')
        df['price_num'] = pd.to_numeric(df['price'], errors='coerce')
        if 'sale_price' in df.columns:
            df['sale_price_num'] = pd.to_numeric(df['sale_price'], errors='coerce')
            df['final_price'] = df['sale_price_num'].fillna(df['price_num'])
        else:
            df['final_price'] = df['price_num']
        
        valid_mask = (df['cost_num'] > 0) & (df['final_price'] > 0)
        df['calculated_margin'] = np.nan
        df.loc[valid_mask, 'calculated_margin'] = (
            (df.loc[valid_mask, 'final_price'] - df.loc[valid_mask, 'cost_num']) / 
            df.loc[valid_mask, 'final_price'] * 100
        ).round(2)
    
    # Use calculated margins (ignore all-zero margin column)
    df['margin_pct'] = df['calculated_margin']
    
    # Get brand column
    if 'brand' not in df.columns:
        print(f"  ❌ Brand column not found - cannot generate margin CSV")
    else:
        df['brand'] = df['brand'].fillna('Unknown')
        
        # Filter out rows with missing critical data
        df_valid = df[df['margin_pct'].notna() & df['brand'].notna()].copy()
        
        # Filter out invalid margins (negative or >100% are likely data errors)
        df_valid['is_valid_margin'] = (df_valid['margin_pct'] >= 0) & (df_valid['margin_pct'] <= 100)
        df_valid = df_valid[df_valid['is_valid_margin']].copy()
        
        print(f"  ✅ Valid products for margin calculation: {len(df_valid):,}")
        print(f"     (Filtered out {len(df) - len(df_valid):,} products with invalid margins)")
        
        if len(df_valid) > 0:
            # Create brand-level average margins
            brand_level_df = df_valid.groupby('brand')['margin_pct'].agg(['mean', 'count']).reset_index()
            brand_level_df.columns = ['Brand', 'Margin_Pct', 'Product_Count']
            brand_level_df['Margin_Pct'] = brand_level_df['Margin_Pct'].round(2)
            
            # Sort by Brand
            brand_level_df = brand_level_df.sort_values('Brand')
            
            # Remove Product_Count column (not needed in final CSV, just for info)
            brand_level_df_output = brand_level_df[['Brand', 'Margin_Pct']].copy()
            
            # Save to file
            brand_level_df_output.to_csv(MARGIN_CSV_PATH, index=False)
            
            print(f"\n  ✅ Margin CSV created successfully!")
            print(f"     File: {MARGIN_CSV_PATH.name}")
            print(f"     Location: {MARGIN_CSV_PATH}")
            print(f"     Total brands: {len(brand_level_df)}")
            print(f"     Margin range: {brand_level_df['Margin_Pct'].min():.2f}% - {brand_level_df['Margin_Pct'].max():.2f}%")
            print(f"     Average margin: {brand_level_df['Margin_Pct'].mean():.2f}%")
            print(f"     Median margin: {brand_level_df['Margin_Pct'].median():.2f}%")
            
            print(f"\n  📊 Top 20 brands by margin:")
            print(f"     {'Brand':<40} | Margin % | Products")
            print(f"     {'-'*40} | {'-'*8} | {'-'*8}")
            for idx, row in brand_level_df.sort_values('Margin_Pct', ascending=False).head(20).iterrows():
                print(f"     {row['Brand']:<40} | {row['Margin_Pct']:7.2f}% | {int(row['Product_Count']):8,}")
            
            print(f"\n  📊 Bottom 10 brands by margin:")
            print(f"     {'Brand':<40} | Margin % | Products")
            print(f"     {'-'*40} | {'-'*8} | {'-'*8}")
            for idx, row in brand_level_df.sort_values('Margin_Pct', ascending=True).head(10).iterrows():
                print(f"     {row['Brand']:<40} | {row['Margin_Pct']:7.2f}% | {int(row['Product_Count']):8,}")
        else:
            print(f"  ❌ No valid products found - cannot generate margin CSV")
            
except Exception as e:
    print(f"  ❌ Error generating margin CSV: {e}")
    import traceback
    print(traceback.format_exc())

print("\n" + "="*80)
print("EDA COMPLETE")
print("="*80)
