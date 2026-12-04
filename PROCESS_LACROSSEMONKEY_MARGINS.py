"""
Process LacrosseMonkey raw data to create a margin CSV file.
This script extracts cost, price, and margin data and formats it for the COS analyzer.
"""

import pandas as pd
import numpy as np
from pathlib import Path

# File paths
RAW_DATA_PATH = r"C:\Users\User\Documents\GeoStatbidPython\lacrossemonkey_rawdata.txt"
OUTPUT_PATH = r"C:\Users\User\Documents\GeoStatbidPython\LacrosseMonkey Margin.csv"

print("=" * 80)
print("LACROSSEMONKEY MARGIN PROCESSING")
print("=" * 80)

# Read raw data
print(f"\nReading raw data from: {RAW_DATA_PATH}")
df = pd.read_csv(
    RAW_DATA_PATH,
    sep='\t',
    quotechar='"',
    low_memory=False,
    encoding='utf-8'
)
print(f"✅ Loaded {len(df):,} rows")

# Process the data
print("\nProcessing data...")

# Convert cost to numeric
df['cost'] = pd.to_numeric(df['cost'], errors='coerce')

# Use price or sale_price (prefer sale_price if available, otherwise price)
df['price'] = pd.to_numeric(df['price'], errors='coerce')
df['sale_price'] = pd.to_numeric(df['sale_price'], errors='coerce')
df['final_price'] = df['sale_price'].fillna(df['price'])

# Calculate margin if not present or if we want to recalculate
# Margin = (Price - Cost) / Price * 100
df['calculated_margin'] = ((df['final_price'] - df['cost']) / df['final_price'] * 100).round(2)

# Use existing margin if available, otherwise use calculated
if 'margin' in df.columns:
    df['margin_existing'] = pd.to_numeric(df['margin'], errors='coerce')
    # Convert from decimal (0.5) to percentage (50) if needed
    # Check if values are already percentages (>1) or decimals (<1)
    if df['margin_existing'].notna().any():
        sample_margin = df['margin_existing'].dropna().iloc[0] if len(df['margin_existing'].dropna()) > 0 else 1
        if sample_margin > 1:
            # Already in percentage format
            df['margin_pct'] = df['margin_existing'].fillna(df['calculated_margin'])
        else:
            # In decimal format, convert to percentage
            df['margin_pct'] = (df['margin_existing'] * 100).fillna(df['calculated_margin'])
    else:
        df['margin_pct'] = df['calculated_margin']
else:
    df['margin_pct'] = df['calculated_margin']

# Get product identifier - prefer product_name, then title, then sku
df['product_identifier'] = df['product_name'].fillna(df['title']).fillna(df['sku'])

# Get brand
df['brand'] = df['brand'].fillna('Unknown')

# Create the margin CSV structure
# Format should match other clients: Brand, Margin_Pct, (optional: Gross_Sales)
margin_df = pd.DataFrame({
    'Brand': df['brand'],
    'Margin_Pct': df['margin_pct'],
    'Product': df['product_identifier'],
    'SKU': df['sku'],
    'Cost': df['cost'],
    'Price': df['final_price'],
    'Client': 'LacrosseMonkey'
})

# Filter out rows with missing critical data
print(f"\nBefore filtering: {len(margin_df):,} rows")
margin_df = margin_df[margin_df['Margin_Pct'].notna()]
margin_df = margin_df[margin_df['Brand'].notna()]

# Filter out invalid margins (negative or >100% are likely data errors)
# But keep them for review - we'll just flag them
margin_df['is_valid_margin'] = (margin_df['Margin_Pct'] >= 0) & (margin_df['Margin_Pct'] <= 100)
invalid_count = (~margin_df['is_valid_margin']).sum()
print(f"After filtering: {len(margin_df):,} rows")
print(f"  Valid margins (0-100%): {(margin_df['is_valid_margin']).sum():,}")
print(f"  Invalid margins (flagged): {invalid_count:,}")

# For brand-level aggregation, use only valid margins
margin_df_valid = margin_df[margin_df['is_valid_margin']].copy()

# Remove duplicates (keep first occurrence)
margin_df = margin_df.drop_duplicates(subset=['SKU'], keep='first')
print(f"After removing duplicates: {len(margin_df):,} rows")

# Sort by Brand
margin_df = margin_df.sort_values('Brand')

# Display summary
print("\n" + "=" * 80)
print("MARGIN SUMMARY BY BRAND")
print("=" * 80)
brand_summary = margin_df.groupby('Brand').agg({
    'Margin_Pct': ['count', 'mean', 'min', 'max'],
    'Cost': 'mean',
    'Price': 'mean'
}).round(2)
brand_summary.columns = ['Product_Count', 'Avg_Margin_%', 'Min_Margin_%', 'Max_Margin_%', 'Avg_Cost', 'Avg_Price']
print(brand_summary.head(20).to_string())

print(f"\nTotal unique brands: {margin_df['Brand'].nunique()}")
print(f"Total products: {len(margin_df):,}")

# Check margin distribution
print("\n" + "=" * 80)
print("MARGIN DISTRIBUTION")
print("=" * 80)
print(f"Mean margin: {margin_df['Margin_Pct'].mean():.2f}%")
print(f"Median margin: {margin_df['Margin_Pct'].median():.2f}%")
print(f"Min margin: {margin_df['Margin_Pct'].min():.2f}%")
print(f"Max margin: {margin_df['Margin_Pct'].max():.2f}%")
print(f"Std dev: {margin_df['Margin_Pct'].std():.2f}%")

# Check for outliers (negative margins or >100%)
outliers = margin_df[(margin_df['Margin_Pct'] < 0) | (margin_df['Margin_Pct'] > 100)]
if len(outliers) > 0:
    print(f"\n⚠️  Found {len(outliers)} outliers (negative or >100% margin)")
    print("Sample outliers:")
    print(outliers[['Brand', 'SKU', 'Cost', 'Price', 'Margin_Pct']].head(10).to_string())

# Save to CSV
print("\n" + "=" * 80)
print("SAVING MARGIN CSV")
print("=" * 80)

# Create the standard format (Brand, Margin_Pct) matching other clients
# Group by Brand and calculate average margin (or we can keep product-level)
# Option 1: Product-level margins (more granular)
product_level_df = margin_df[['Brand', 'Margin_Pct']].copy()
product_level_df = product_level_df.drop_duplicates()  # Remove exact duplicates

# Option 2: Brand-level average margins (simpler, matches MyBinding format)
# Use only valid margins for brand-level calculation
brand_level_df = margin_df_valid.groupby('Brand')['Margin_Pct'].mean().reset_index()
brand_level_df['Margin_Pct'] = brand_level_df['Margin_Pct'].round(2)

# Save product-level version (more detailed)
product_output = OUTPUT_PATH.replace('.csv', '_ProductLevel.csv')
product_level_df.to_csv(product_output, index=False)
print(f"✅ Saved product-level margin data to: {product_output}")
print(f"   ({len(product_level_df):,} unique brand-product combinations)")

# Save brand-level version (simpler, matches MyBinding format)
brand_level_df.to_csv(OUTPUT_PATH, index=False)
print(f"✅ Saved brand-level margin data to: {OUTPUT_PATH}")
print(f"   ({len(brand_level_df):,} unique brands)")

# Display sample
print("\n" + "=" * 80)
print("SAMPLE DATA (First 10 rows)")
print("=" * 80)
print(margin_df[['Brand', 'Margin_Pct', 'Product', 'SKU']].head(10).to_string())

print("\n" + "=" * 80)
print("✅ PROCESSING COMPLETE")
print("=" * 80)
print(f"\nMargin CSV created: {OUTPUT_PATH}")
print(f"Ready to integrate into main COS analyzer script.")
