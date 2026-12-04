"""Quick script to check Simply Seattle cached joined data structure"""
import pickle
import pandas as pd
from pathlib import Path

cache_file = Path(__file__).parent / "cache" / "Simply_Seattle_joined_data.pkl"

if cache_file.exists():
    df = pd.read_pickle(cache_file)
    print(f"Shape: {df.shape}")
    print(f"\nColumns ({len(df.columns)}):")
    for i, col in enumerate(df.columns, 1):
        print(f"  {i:2d}. {col}")
    
    print(f"\nKey Checks:")
    print(f"  - Has Date: {'Date' in df.columns}")
    print(f"  - Has title: {'title' in df.columns}")
    print(f"  - Has brand: {'brand' in df.columns}")
    print(f"  - Has Product Title: {'Product Title' in df.columns}")
    print(f"  - Has Product Name: {'Product Name' in df.columns}")
    
    if 'Date' in df.columns:
        print(f"\nDate Column:")
        print(f"  - Non-null: {df['Date'].notna().sum():,}")
        print(f"  - Unique dates: {df['Date'].nunique():,}")
    
    if 'title' in df.columns:
        print(f"\nGMC title Column:")
        print(f"  - Non-null: {df['title'].notna().sum():,}")
        print(f"  - Unique titles: {df['title'].nunique():,}")
        print(f"  - Sample: {df['title'].dropna().head(3).tolist()}")
    
    if 'brand' in df.columns:
        print(f"\nBrand Column:")
        print(f"  - Non-null: {df['brand'].notna().sum():,}")
        print(f"  - Unique brands: {df['brand'].nunique():,}")
        print(f"  - Sample: {df['brand'].dropna().head(5).tolist()}")
    
    if 'Product Title' in df.columns:
        print(f"\nGoogle Ads Product Title Column:")
        non_empty = (df['Product Title'].astype(str).str.strip() != "").sum()
        print(f"  - Non-empty: {non_empty:,}")
        print(f"  - Empty: {len(df) - non_empty:,}")
    
    if 'GA4 Revenue' in df.columns:
        print(f"\nGA4 Revenue:")
        print(f"  - Non-null: {df['GA4 Revenue'].notna().sum():,}")
        print(f"  - Total: ${df['GA4 Revenue'].sum():,.2f}")
        print(f"  - Non-zero: {(df['GA4 Revenue'] > 0).sum():,}")
    
    print(f"\nSample rows (first 2):")
    print(df.head(2).to_string())
else:
    print(f"Cache file not found: {cache_file}")
