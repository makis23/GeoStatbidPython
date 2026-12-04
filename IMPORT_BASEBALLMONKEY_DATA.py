"""
Script to import and inspect BaseballMonkey raw data file.
This script loads the tab-separated file and provides basic data exploration.
"""

import pandas as pd
import numpy as np
from pathlib import Path

# File path
FILE_PATH = r"C:\Users\User\Documents\GeoStatbidPython\baseballmonkey_rawdata.txt"

print("=" * 80)
print("BASEBALLMONKEY RAW DATA IMPORT")
print("=" * 80)
print(f"\nReading file: {FILE_PATH}\n")

# Read the file (tab-separated, with quotes)
try:
    df = pd.read_csv(
        FILE_PATH,
        sep='\t',
        quotechar='"',
        low_memory=False,
        encoding='utf-8'
    )
    print(f"✅ Successfully loaded {len(df):,} rows and {len(df.columns)} columns")
except Exception as e:
    print(f"❌ Error loading file: {e}")
    raise

# Basic info
print("\n" + "=" * 80)
print("FILE INFORMATION")
print("=" * 80)
print(f"Total rows: {len(df):,}")
print(f"Total columns: {len(df.columns)}")
print(f"Memory usage: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")

# Display column names
print("\n" + "=" * 80)
print("COLUMN NAMES")
print("=" * 80)
print(f"\nTotal columns: {len(df.columns)}")
print("\nAll columns:")
for i, col in enumerate(df.columns, 1):
    print(f"{i:3d}. {col}")

# Check for key columns
print("\n" + "=" * 80)
print("KEY COLUMNS CHECK")
print("=" * 80)
key_columns = ['sku', 'cost', 'revenue', 'profit', 'margin', 'price', 'sale_price', 
               'brand', 'product_name', 'title', 'category', 'sub_category']
for col in key_columns:
    if col in df.columns:
        print(f"✅ '{col}' - Found")
    else:
        print(f"❌ '{col}' - NOT FOUND")

# Display first few rows
print("\n" + "=" * 80)
print("FIRST 5 ROWS (Key Columns Only)")
print("=" * 80)
key_cols_to_show = [col for col in key_columns if col in df.columns]
if key_cols_to_show:
    print(df[key_cols_to_show].head().to_string())
else:
    print("No key columns found, showing first 5 rows of all data:")
    print(df.head().to_string())

# Data types
print("\n" + "=" * 80)
print("DATA TYPES")
print("=" * 80)
print(df.dtypes)

# Check for cost column specifically
print("\n" + "=" * 80)
print("COST COLUMN ANALYSIS")
print("=" * 80)
if 'cost' in df.columns:
    print(f"✅ Cost column found")
    print(f"   Non-null values: {df['cost'].notna().sum():,} / {len(df):,}")
    print(f"   Null values: {df['cost'].isna().sum():,}")
    
    # Try to convert to numeric
    df['cost_numeric'] = pd.to_numeric(df['cost'], errors='coerce')
    numeric_count = df['cost_numeric'].notna().sum()
    print(f"   Numeric values: {numeric_count:,}")
    
    if numeric_count > 0:
        print(f"\n   Cost Statistics:")
        print(f"   Min: ${df['cost_numeric'].min():.2f}")
        print(f"   Max: ${df['cost_numeric'].max():.2f}")
        print(f"   Mean: ${df['cost_numeric'].mean():.2f}")
        print(f"   Median: ${df['cost_numeric'].median():.2f}")
        print(f"   Std Dev: ${df['cost_numeric'].std():.2f}")
        
        print(f"\n   Sample cost values:")
        print(df[['sku', 'cost', 'cost_numeric']].head(10).to_string())
else:
    print("❌ Cost column NOT FOUND")

# Check for margin column
print("\n" + "=" * 80)
print("MARGIN COLUMN ANALYSIS")
print("=" * 80)
if 'margin' in df.columns:
    print(f"✅ Margin column found")
    print(f"   Non-null values: {df['margin'].notna().sum():,} / {len(df):,}")
    
    # Try to convert to numeric
    df['margin_numeric'] = pd.to_numeric(df['margin'], errors='coerce')
    numeric_count = df['margin_numeric'].notna().sum()
    print(f"   Numeric values: {numeric_count:,}")
    
    if numeric_count > 0:
        print(f"\n   Margin Statistics:")
        print(f"   Min: {df['margin_numeric'].min():.4f} ({df['margin_numeric'].min()*100:.2f}%)")
        print(f"   Max: {df['margin_numeric'].max():.4f} ({df['margin_numeric'].max()*100:.2f}%)")
        print(f"   Mean: {df['margin_numeric'].mean():.4f} ({df['margin_numeric'].mean()*100:.2f}%)")
        print(f"   Median: {df['margin_numeric'].median():.4f} ({df['margin_numeric'].median()*100:.2f}%)")
        
        print(f"\n   Sample margin values:")
        sample_cols = ['sku', 'cost', 'price', 'margin', 'margin_numeric']
        available_cols = [col for col in sample_cols if col in df.columns]
        print(df[available_cols].head(10).to_string())
else:
    print("❌ Margin column NOT FOUND")
    print("   Note: We can calculate margin from cost and price if needed")

# Check for revenue and profit
print("\n" + "=" * 80)
print("REVENUE & PROFIT COLUMNS")
print("=" * 80)
for col in ['revenue', 'profit']:
    if col in df.columns:
        print(f"\n✅ {col.upper()} column:")
        print(f"   Non-null: {df[col].notna().sum():,} / {len(df):,}")
        df[f'{col}_numeric'] = pd.to_numeric(df[col], errors='coerce')
        numeric_count = df[f'{col}_numeric'].notna().sum()
        if numeric_count > 0:
            print(f"   Numeric values: {numeric_count:,}")
            print(f"   Mean: ${df[f'{col}_numeric'].mean():.2f}")

# Check brand distribution
print("\n" + "=" * 80)
print("BRAND DISTRIBUTION")
print("=" * 80)
if 'brand' in df.columns:
    brand_counts = df['brand'].value_counts()
    print(f"Total unique brands: {df['brand'].nunique()}")
    print(f"\nTop 10 brands:")
    print(brand_counts.head(10).to_string())
else:
    print("❌ Brand column NOT FOUND")

# Check category distribution
print("\n" + "=" * 80)
print("CATEGORY DISTRIBUTION")
print("=" * 80)
if 'category' in df.columns:
    cat_counts = df['category'].value_counts()
    print(f"Total unique categories: {df['category'].nunique()}")
    print(f"\nTop 10 categories:")
    print(cat_counts.head(10).to_string())

# Summary
print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)
print(f"✅ File loaded successfully")
print(f"✅ Total products: {len(df):,}")
if 'cost' in df.columns:
    cost_coverage = (df['cost'].notna().sum() / len(df)) * 100
    print(f"✅ Cost data coverage: {cost_coverage:.1f}%")
if 'margin' in df.columns:
    margin_coverage = (df['margin'].notna().sum() / len(df)) * 100
    print(f"✅ Margin data coverage: {margin_coverage:.1f}%")

print("\n" + "=" * 80)
print("DATA READY FOR PROCESSING")
print("=" * 80)
print("\nThe dataframe 'df' is now available in your workspace.")
print("You can access it with: df")
