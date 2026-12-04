"""
Diagnostic script to investigate why LIMITED_FIELDS accounts 
(GoalieMonkey, HockeyMonkey CA, HockeyMonkey US) cannot get spend/revenue data.

This script will:
1. Check what data is actually in the cached Google Ads files
2. Check what data is in the joined cache
3. Check if GA4 revenue is available and could be used
4. Check if fallback mechanisms are working
5. Verify Actual_COS calculation logic
"""

import sys
import pickle
import pandas as pd
from pathlib import Path
from datetime import date, timedelta

BASE_DIR = Path(__file__).parent
CACHE_DIR = BASE_DIR / "cache"
RESULTS_DIR = BASE_DIR / "results" / "COS_Analysis"

LIMITED_FIELDS_CUSTOMERS = {
    "6278923025",  # GoalieMonkey
    "7378211911",  # HockeyMonkeyCA
    "8349021709"   # HockeyMonkeyUS
}

CLIENT_NAMES = {
    "6278923025": "GoalieMonkey",
    "7378211911": "HockeyMonkey CA",
    "8349021709": "HockeyMonkey"
}

def find_cached_googleads_file(customer_id: str, start_date: date, end_date: date) -> Path:
    """Find cached Google Ads file for customer."""
    customer_id_clean = customer_id.replace("-", "")
    pattern = f"*{customer_id_clean}*googleads*.pkl"
    
    for cache_file in CACHE_DIR.glob(pattern):
        return cache_file
    
    # Try with date range in filename
    date_str = f"{start_date}_{end_date}"
    pattern2 = f"*{customer_id_clean}*{date_str}*.pkl"
    for cache_file in CACHE_DIR.glob(pattern2):
        return cache_file
    
    return None

def find_cached_joined_file(client_name: str) -> Path:
    """Find cached joined data file."""
    # Try different naming patterns
    patterns = [
        f"*{client_name}*joined*.pkl",
        f"*{client_name.lower()}*joined*.pkl",
        f"*{client_name.replace(' ', '_')}*joined*.pkl",
    ]
    
    for pattern in patterns:
        for cache_file in CACHE_DIR.glob(pattern):
            return cache_file
    
    return None

def analyze_googleads_cache(customer_id: str, client_name: str):
    """Analyze cached Google Ads data."""
    print(f"\n{'='*80}")
    print(f"ANALYZING GOOGLE ADS CACHE: {client_name} (Customer ID: {customer_id})")
    print(f"{'='*80}")
    
    # Try to find cache file
    cache_file = find_cached_googleads_file(customer_id, date(2023, 1, 1), date(2026, 1, 28))
    
    if not cache_file:
        print(f"  ❌ No cached Google Ads file found for {customer_id}")
        print(f"     Searched in: {CACHE_DIR}")
        return None
    
    print(f"  ✅ Found cache file: {cache_file.name}")
    
    try:
        with open(cache_file, 'rb') as f:
            df = pickle.load(f)
        
        print(f"\n  📊 DataFrame Info:")
        print(f"     • Rows: {len(df):,}")
        print(f"     • Columns: {list(df.columns)[:10]}...")
        
        # Check Cost (USD)
        if 'Cost (USD)' in df.columns:
            cost_col = 'Cost (USD)'
        elif 'Cost' in df.columns:
            cost_col = 'Cost'
        else:
            cost_col = None
        
        if cost_col:
            cost_total = pd.to_numeric(df[cost_col], errors='coerce').fillna(0).sum()
            cost_nonzero = (pd.to_numeric(df[cost_col], errors='coerce').fillna(0) > 0).sum()
            cost_unique = pd.to_numeric(df[cost_col], errors='coerce').fillna(0).nunique()
            print(f"\n  💰 Cost Analysis:")
            print(f"     • Total Cost: ${cost_total:,.2f}")
            print(f"     • Non-zero rows: {cost_nonzero:,} ({cost_nonzero/len(df)*100:.1f}%)")
            print(f"     • Unique values: {cost_unique}")
            print(f"     • Mean: ${pd.to_numeric(df[cost_col], errors='coerce').fillna(0).mean():,.2f}")
            print(f"     • Max: ${pd.to_numeric(df[cost_col], errors='coerce').fillna(0).max():,.2f}")
        else:
            print(f"\n  ❌ No Cost column found!")
            print(f"     Available columns: {list(df.columns)}")
        
        # Check Conversion Value (USD)
        if 'Conversion Value (USD)' in df.columns:
            conv_col = 'Conversion Value (USD)'
        elif 'Conversion Value' in df.columns:
            conv_col = 'Conversion Value'
        else:
            conv_col = None
        
        if conv_col:
            conv_total = pd.to_numeric(df[conv_col], errors='coerce').fillna(0).sum()
            conv_nonzero = (pd.to_numeric(df[conv_col], errors='coerce').fillna(0) > 0).sum()
            conv_unique = pd.to_numeric(df[conv_col], errors='coerce').fillna(0).nunique()
            print(f"\n  💵 Conversion Value Analysis:")
            print(f"     • Total Conversion Value: ${conv_total:,.2f}")
            print(f"     • Non-zero rows: {conv_nonzero:,} ({conv_nonzero/len(df)*100:.1f}%)")
            print(f"     • Unique values: {conv_unique}")
            print(f"     • Mean: ${pd.to_numeric(df[conv_col], errors='coerce').fillna(0).mean():,.2f}")
            print(f"     • Max: ${pd.to_numeric(df[conv_col], errors='coerce').fillna(0).max():,.2f}")
        else:
            print(f"\n  ❌ No Conversion Value column found!")
        
        # Check Product Title
        if 'Product Title' in df.columns:
            pt_nonempty = (df['Product Title'].astype(str).str.strip() != '').sum()
            pt_unique = df['Product Title'].astype(str).str.strip().nunique()
            print(f"\n  📦 Product Title Analysis:")
            print(f"     • Non-empty rows: {pt_nonempty:,} ({pt_nonempty/len(df)*100:.1f}%)")
            print(f"     • Unique values: {pt_unique}")
            if pt_unique <= 5:
                print(f"     • Sample values: {df['Product Title'].astype(str).str.strip().unique()[:5].tolist()}")
        
        # Check Date
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
            date_range = df['Date'].min(), df['Date'].max()
            print(f"\n  📅 Date Range:")
            print(f"     • From: {date_range[0]}")
            print(f"     • To: {date_range[1]}")
            print(f"     • Unique dates: {df['Date'].nunique()}")
        
        return df
        
    except Exception as e:
        print(f"  ❌ Error loading cache file: {e}")
        import traceback
        traceback.print_exc()
        return None

def analyze_joined_cache(client_name: str):
    """Analyze cached joined data."""
    print(f"\n{'='*80}")
    print(f"ANALYZING JOINED CACHE: {client_name}")
    print(f"{'='*80}")
    
    cache_file = find_cached_joined_file(client_name)
    
    if not cache_file:
        print(f"  ❌ No cached joined file found for {client_name}")
        return None
    
    print(f"  ✅ Found cache file: {cache_file.name}")
    
    try:
        with open(cache_file, 'rb') as f:
            df = pickle.load(f)
        
        print(f"\n  📊 DataFrame Info:")
        print(f"     • Rows: {len(df):,}")
        print(f"     • Columns: {list(df.columns)[:15]}...")
        
        # Check Cost (USD)
        if 'Cost (USD)' in df.columns:
            cost_total = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0).sum()
            cost_nonzero = (pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0) > 0).sum()
            print(f"\n  💰 Cost (USD) in Joined Data:")
            print(f"     • Total: ${cost_total:,.2f}")
            print(f"     • Non-zero rows: {cost_nonzero:,} ({cost_nonzero/len(df)*100:.1f}%)")
        
        # Check Conversion Value (USD)
        if 'Conversion Value (USD)' in df.columns:
            conv_total = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
            conv_nonzero = (pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0) > 0).sum()
            print(f"\n  💵 Conversion Value (USD) in Joined Data:")
            print(f"     • Total: ${conv_total:,.2f}")
            print(f"     • Non-zero rows: {conv_nonzero:,} ({conv_nonzero/len(df)*100:.1f}%)")
        
        # Check GA4 Revenue
        if 'GA4 Revenue' in df.columns:
            ga4_total = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0).sum()
            ga4_nonzero = (pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0) > 0).sum()
            print(f"\n  📈 GA4 Revenue in Joined Data:")
            print(f"     • Total: ${ga4_total:,.2f}")
            print(f"     • Non-zero rows: {ga4_nonzero:,} ({ga4_nonzero/len(df)*100:.1f}%)")
            
            # Check if GA4 Revenue could be used as fallback
            if ga4_total > 0 and cost_total == 0:
                print(f"\n  ✅ POTENTIAL FIX: GA4 Revenue is available and could be used as fallback!")
                print(f"     • Current: Using 'Conversion Value (USD)' = ${conv_total:,.2f} (all zeros)")
                print(f"     • Alternative: Use 'GA4 Revenue' = ${ga4_total:,.2f} (has data)")
        
        # Check Brand
        brand_col = None
        for col in ['Brand', 'brand', 'product.brand']:
            if col in df.columns:
                brand_col = col
                break
        
        if brand_col:
            unique_brands = df[brand_col].nunique()
            print(f"\n  🏷️  Brand Analysis:")
            print(f"     • Unique brands: {unique_brands}")
            print(f"     • Sample brands: {df[brand_col].dropna().head(10).tolist()}")
        
        return df
        
    except Exception as e:
        print(f"  ❌ Error loading cache file: {e}")
        import traceback
        traceback.print_exc()
        return None

def check_actual_cos_calculation(df: pd.DataFrame):
    """Check how Actual_COS would be calculated."""
    print(f"\n{'='*80}")
    print(f"ACTUAL_COS CALCULATION SIMULATION")
    print(f"{'='*80}")
    
    if df is None or df.empty:
        print("  ❌ No data to analyze")
        return
    
    # Simulate the logic from compute_comparison_df_with_ideal_cos
    spend_col = next((c for c in df.columns if c == 'Cost (USD)' or 'Cost (USD)' in str(c)), None) or \
                next((c for c in df.columns if 'cost' in c.lower() or 'spend' in c.lower()), None)
    
    revenue_col = next((c for c in df.columns if c == 'Conversion Value (USD)' or 'Conversion Value (USD)' in str(c) or c == 'GA4 Revenue'), None) or \
                  next((c for c in df.columns if 'revenue' in c.lower() or 'conversion value' in c.lower()), None)
    
    print(f"\n  🔍 Column Detection:")
    print(f"     • Spend column: {spend_col}")
    print(f"     • Revenue column: {revenue_col}")
    
    if spend_col and revenue_col:
        spend = pd.to_numeric(df[spend_col], errors='coerce').fillna(0)
        revenue = pd.to_numeric(df[revenue_col], errors='coerce').replace(0, np.nan)
        
        actual_cos = (spend / revenue) * 100
        
        valid_cos = actual_cos.notna().sum()
        zero_cos = (actual_cos == 0).sum()
        nan_cos = actual_cos.isna().sum()
        
        print(f"\n  📊 Actual_COS Calculation Results:")
        print(f"     • Valid (non-NaN): {valid_cos:,} ({valid_cos/len(df)*100:.1f}%)")
        print(f"     • Zero: {zero_cos:,}")
        print(f"     • NaN (cannot calculate): {nan_cos:,} ({nan_cos/len(df)*100:.1f}%)")
        
        if nan_cos > 0:
            print(f"\n  ⚠️  ISSUE: {nan_cos:,} rows have NaN Actual_COS")
            print(f"     • Reason: Revenue is 0 or NaN, so division fails")
            print(f"     • These rows will be filtered out from HTML report")
        
        # Check if GA4 Revenue could help
        if 'GA4 Revenue' in df.columns and revenue_col != 'GA4 Revenue':
            ga4_revenue = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0)
            ga4_total = ga4_revenue.sum()
            
            if ga4_total > 0 and spend.sum() == 0:
                print(f"\n  💡 SUGGESTION: Use GA4 Revenue as fallback when Conversion Value is zero")
                print(f"     • Current revenue_col: {revenue_col} (total: ${pd.to_numeric(df[revenue_col], errors='coerce').fillna(0).sum():,.2f})")
                print(f"     • GA4 Revenue total: ${ga4_total:,.2f}")
                print(f"     • If we use GA4 Revenue, we could calculate Actual_COS for more rows")
    else:
        print(f"\n  ❌ Missing required columns for Actual_COS calculation")

def main():
    """Main diagnostic function."""
    print("="*80)
    print("LIMITED_FIELDS ACCOUNTS DIAGNOSTIC")
    print("="*80)
    print("\nThis script investigates why GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US")
    print("cannot get spend/revenue data from Google Ads API.")
    print("\nInvestigating 3 accounts:")
    for customer_id, client_name in CLIENT_NAMES.items():
        print(f"  • {client_name} (Customer ID: {customer_id})")
    
    for customer_id, client_name in CLIENT_NAMES.items():
        print(f"\n\n{'#'*80}")
        print(f"# {client_name}")
        print(f"{'#'*80}")
        
        # Analyze Google Ads cache
        googleads_df = analyze_googleads_cache(customer_id, client_name)
        
        # Analyze joined cache
        joined_df = analyze_joined_cache(client_name)
        
        # Check Actual_COS calculation
        if joined_df is not None:
            check_actual_cos_calculation(joined_df)
    
    print(f"\n\n{'='*80}")
    print("DIAGNOSTIC COMPLETE")
    print(f"{'='*80}")
    print("\nNext Steps:")
    print("1. Review the findings above")
    print("2. Check if GA4 Revenue can be used as fallback when Google Ads data is zero")
    print("3. Verify if campaign-level or customer-level fallbacks are working")
    print("4. Consider modifying Actual_COS calculation to use GA4 Revenue when Conversion Value is zero")

if __name__ == "__main__":
    import numpy as np
    main()
