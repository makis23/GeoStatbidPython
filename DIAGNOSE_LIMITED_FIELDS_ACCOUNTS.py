"""
Diagnostic script to investigate why LIMITED_FIELDS accounts 
(GoalieMonkey, HockeyMonkey CA, HockeyMonkey US) are not getting 
spend/revenue data from Google Ads.

This script will:
1. Check cached Google Ads data
2. Check joined data
3. Check GA4 revenue availability
4. Test fallback mechanisms
5. Identify where the data pipeline breaks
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
    "6278923025": "GoalieMonkey",
    "7378211911": "HockeyMonkey CA",
    "8349021709": "HockeyMonkey US"
}

def find_cache_files(customer_id: str) -> dict:
    """Find all cache files for a customer ID."""
    cache_files = {
        'googleads': None,
        'joined': None,
        'ga4': None
    }
    
    customer_id_clean = customer_id.replace("-", "")
    
    # Find Google Ads cache
    for file in CACHE_DIR.glob(f"*{customer_id_clean}*googleads*.pkl"):
        cache_files['googleads'] = file
        break
    
    # Find joined cache
    for file in CACHE_DIR.glob(f"*{customer_id_clean}*joined*.pkl"):
        cache_files['joined'] = file
        break
    
    # Find GA4 cache
    for file in CACHE_DIR.glob(f"*{customer_id_clean}*ga4*.pkl"):
        cache_files['ga4'] = file
        break
    
    return cache_files

def analyze_googleads_cache(file_path: Path) -> dict:
    """Analyze cached Google Ads data."""
    if not file_path or not file_path.exists():
        return {'error': 'File not found'}
    
    try:
        with open(file_path, 'rb') as f:
            df = pickle.load(f)
        
        result = {
            'rows': len(df),
            'columns': list(df.columns),
            'date_range': None,
            'cost_total': 0,
            'conversion_value_total': 0,
            'cost_non_zero_rows': 0,
            'conv_value_non_zero_rows': 0,
            'product_title_empty': 0,
            'query_type': 'Unknown'
        }
        
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
            date_min = df['Date'].min()
            date_max = df['Date'].max()
            result['date_range'] = f"{date_min} to {date_max}"
        
        if 'Cost (USD)' in df.columns:
            cost_col = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
            result['cost_total'] = float(cost_col.sum())
            result['cost_non_zero_rows'] = int((cost_col > 0).sum())
            result['cost_mean'] = float(cost_col.mean())
            result['cost_max'] = float(cost_col.max())
        
        if 'Conversion Value (USD)' in df.columns:
            conv_col = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0)
            result['conversion_value_total'] = float(conv_col.sum())
            result['conv_value_non_zero_rows'] = int((conv_col > 0).sum())
            result['conv_value_mean'] = float(conv_col.mean())
            result['conv_value_max'] = float(conv_col.max())
        
        if 'Product Title' in df.columns:
            result['product_title_empty'] = int((df['Product Title'].astype(str).str.strip() == '').sum())
            result['product_title_unique'] = int(df['Product Title'].nunique())
        
        # Check for diagnostic info
        if hasattr(df, 'attrs') and 'fetch_diagnostics' in df.attrs:
            diag = df.attrs['fetch_diagnostics']
            result['query_type'] = diag.get('query_type', 'Unknown')
            result['is_limited_fields'] = diag.get('is_limited_fields_account', False)
            result['campaign_fallback_applied'] = diag.get('campaign_fallback_applied', False)
            result['customer_fallback_applied'] = diag.get('customer_fallback_applied', False)
            result['built_from_campaign'] = diag.get('built_from_campaign_fallback', False)
            result['built_from_customer'] = diag.get('built_from_customer_fallback', False)
        
        return result
    except Exception as e:
        return {'error': str(e)}

def analyze_joined_cache(file_path: Path) -> dict:
    """Analyze cached joined data."""
    if not file_path or not file_path.exists():
        return {'error': 'File not found'}
    
    try:
        with open(file_path, 'rb') as f:
            df = pickle.load(f)
        
        result = {
            'rows': len(df),
            'columns': list(df.columns),
            'cost_total': 0,
            'ga4_revenue_total': 0,
            'conversion_value_total': 0,
            'cost_non_zero_rows': 0,
            'ga4_revenue_non_zero_rows': 0,
            'conv_value_non_zero_rows': 0,
            'brands_count': 0,
            'has_brand': False
        }
        
        if 'Cost (USD)' in df.columns:
            cost_col = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
            result['cost_total'] = float(cost_col.sum())
            result['cost_non_zero_rows'] = int((cost_col > 0).sum())
        
        if 'GA4 Revenue' in df.columns:
            ga4_col = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0)
            result['ga4_revenue_total'] = float(ga4_col.sum())
            result['ga4_revenue_non_zero_rows'] = int((ga4_col > 0).sum())
        
        if 'Conversion Value (USD)' in df.columns:
            conv_col = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0)
            result['conversion_value_total'] = float(conv_col.sum())
            result['conv_value_non_zero_rows'] = int((conv_col > 0).sum())
        
        # Check for brand column
        brand_cols = ['Brand', 'brand', 'product.brand']
        for col in brand_cols:
            if col in df.columns:
                result['has_brand'] = True
                result['brands_count'] = int(df[col].nunique())
                result['brand_column'] = col
                break
        
        return result
    except Exception as e:
        return {'error': str(e)}

def analyze_ga4_cache(file_path: Path) -> dict:
    """Analyze cached GA4 data."""
    if not file_path or not file_path.exists():
        return {'error': 'File not found'}
    
    try:
        with open(file_path, 'rb') as f:
            df = pickle.load(f)
        
        result = {
            'rows': len(df),
            'columns': list(df.columns),
            'revenue_total': 0,
            'revenue_non_zero_rows': 0,
            'has_product_level': False
        }
        
        # Find revenue column
        revenue_cols = [c for c in df.columns if 'revenue' in c.lower() or 'purchase' in c.lower()]
        if revenue_cols:
            rev_col = revenue_cols[0]
            rev_data = pd.to_numeric(df[rev_col], errors='coerce').fillna(0)
            result['revenue_total'] = float(rev_data.sum())
            result['revenue_non_zero_rows'] = int((rev_data > 0).sum())
            result['revenue_column'] = rev_col
        
        # Check if product-level
        product_cols = [c for c in df.columns if 'product' in c.lower() or 'item' in c.lower() or 'name' in c.lower()]
        if product_cols:
            result['has_product_level'] = True
            result['product_columns'] = product_cols
        
        return result
    except Exception as e:
        return {'error': str(e)}

def print_analysis(customer_id: str, customer_name: str):
    """Print full analysis for a customer."""
    print("\n" + "="*80)
    print(f"DIAGNOSTIC ANALYSIS: {customer_name} (Customer ID: {customer_id})")
    print("="*80)
    
    cache_files = find_cache_files(customer_id)
    
    print("\n📁 CACHE FILES FOUND:")
    for key, path in cache_files.items():
        if path:
            print(f"   ✅ {key}: {path.name}")
        else:
            print(f"   ❌ {key}: Not found")
    
    # Analyze Google Ads cache
    print("\n📊 GOOGLE ADS CACHE ANALYSIS:")
    if cache_files['googleads']:
        ads_analysis = analyze_googleads_cache(cache_files['googleads'])
        if 'error' in ads_analysis:
            print(f"   ❌ Error: {ads_analysis['error']}")
        else:
            print(f"   • Rows: {ads_analysis['rows']:,}")
            print(f"   • Date Range: {ads_analysis.get('date_range', 'N/A')}")
            print(f"   • Query Type: {ads_analysis.get('query_type', 'Unknown')}")
            print(f"   • Is LIMITED_FIELDS: {ads_analysis.get('is_limited_fields', False)}")
            print(f"   • Cost (USD) Total: ${ads_analysis['cost_total']:,.2f}")
            print(f"   • Cost Non-Zero Rows: {ads_analysis['cost_non_zero_rows']:,} / {ads_analysis['rows']:,}")
            print(f"   • Conversion Value Total: ${ads_analysis['conversion_value_total']:,.2f}")
            print(f"   • Conversion Value Non-Zero Rows: {ads_analysis['conv_value_non_zero_rows']:,} / {ads_analysis['rows']:,}")
            print(f"   • Product Title Empty: {ads_analysis.get('product_title_empty', 0):,}")
            print(f"   • Campaign Fallback Applied: {ads_analysis.get('campaign_fallback_applied', False)}")
            print(f"   • Customer Fallback Applied: {ads_analysis.get('customer_fallback_applied', False)}")
            print(f"   • Built From Campaign: {ads_analysis.get('built_from_campaign', False)}")
            print(f"   • Built From Customer: {ads_analysis.get('built_from_customer', False)}")
            
            if ads_analysis['cost_total'] == 0:
                print("\n   ⚠️  PROBLEM: Cost (USD) is ZERO!")
            if ads_analysis['conversion_value_total'] == 0:
                print("   ⚠️  PROBLEM: Conversion Value (USD) is ZERO!")
    else:
        print("   ❌ No Google Ads cache file found")
    
    # Analyze Joined cache
    print("\n📊 JOINED DATA CACHE ANALYSIS:")
    if cache_files['joined']:
        joined_analysis = analyze_joined_cache(cache_files['joined'])
        if 'error' in joined_analysis:
            print(f"   ❌ Error: {joined_analysis['error']}")
        else:
            print(f"   • Rows: {joined_analysis['rows']:,}")
            print(f"   • Cost (USD) Total: ${joined_analysis['cost_total']:,.2f}")
            print(f"   • Cost Non-Zero Rows: {joined_analysis['cost_non_zero_rows']:,} / {joined_analysis['rows']:,}")
            print(f"   • GA4 Revenue Total: ${joined_analysis['ga4_revenue_total']:,.2f}")
            print(f"   • GA4 Revenue Non-Zero Rows: {joined_analysis['ga4_revenue_non_zero_rows']:,} / {joined_analysis['rows']:,}")
            print(f"   • Conversion Value Total: ${joined_analysis['conversion_value_total']:,.2f}")
            print(f"   • Conversion Value Non-Zero Rows: {joined_analysis['conv_value_non_zero_rows']:,} / {joined_analysis['rows']:,}")
            print(f"   • Has Brand Column: {joined_analysis['has_brand']}")
            if joined_analysis['has_brand']:
                print(f"   • Brands Count: {joined_analysis['brands_count']}")
                print(f"   • Brand Column: {joined_analysis.get('brand_column', 'N/A')}")
            
            if joined_analysis['cost_total'] == 0 and joined_analysis['ga4_revenue_total'] > 0:
                print("\n   💡 OPPORTUNITY: GA4 Revenue is available but Cost is zero!")
                print("      → Could use GA4 Revenue for Actual_COS calculation if we had spend data")
            if joined_analysis['cost_total'] == 0:
                print("\n   ⚠️  PROBLEM: Cost (USD) is ZERO in joined data!")
    else:
        print("   ❌ No joined cache file found")
    
    # Analyze GA4 cache
    print("\n📊 GA4 CACHE ANALYSIS:")
    if cache_files['ga4']:
        ga4_analysis = analyze_ga4_cache(cache_files['ga4'])
        if 'error' in ga4_analysis:
            print(f"   ❌ Error: {ga4_analysis['error']}")
        else:
            print(f"   • Rows: {ga4_analysis['rows']:,}")
            print(f"   • Revenue Total: ${ga4_analysis['revenue_total']:,.2f}")
            print(f"   • Revenue Non-Zero Rows: {ga4_analysis['revenue_non_zero_rows']:,} / {ga4_analysis['rows']:,}")
            print(f"   • Has Product-Level Data: {ga4_analysis['has_product_level']}")
            if ga4_analysis['has_product_level']:
                print(f"   • Product Columns: {ga4_analysis.get('product_columns', [])}")
    else:
        print("   ❌ No GA4 cache file found")
    
    # Summary and recommendations
    print("\n🔍 DIAGNOSIS SUMMARY:")
    if cache_files['googleads']:
        ads_analysis = analyze_googleads_cache(cache_files['googleads'])
        if ads_analysis.get('cost_total', 0) == 0:
            print("   ❌ Google Ads Cost is ZERO")
            print("      → Root cause: LIMITED_FIELDS accounts cannot get cost from shopping_performance_view")
            print("      → Fallbacks tried but also returned zero")
            if cache_files['joined']:
                joined_analysis = analyze_joined_cache(cache_files['joined'])
                if joined_analysis.get('ga4_revenue_total', 0) > 0:
                    print("\n   💡 SOLUTION OPTIONS:")
                    print("      1. Use GA4 Revenue for Actual_COS calculation (but need spend from somewhere)")
                    print("      2. Try campaign-level or customer-level queries directly (not just as fallback)")
                    print("      3. Check if these accounts have spend in non-Shopping campaigns")
                    print("      4. Use GA4 Revenue as proxy when Google Ads Conversion Value is zero")

def main():
    """Run diagnostic for all LIMITED_FIELDS accounts."""
    print("="*80)
    print("LIMITED_FIELDS ACCOUNTS DIAGNOSTIC")
    print("="*80)
    print("\nThis script investigates why GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US")
    print("are not getting spend/revenue data from Google Ads.\n")
    
    for customer_id, customer_name in LIMITED_FIELDS_CUSTOMERS.items():
        print_analysis(customer_id, customer_name)
    
    print("\n" + "="*80)
    print("DIAGNOSTIC COMPLETE")
    print("="*80)
    print("\nNEXT STEPS:")
    print("1. Review the diagnostic output above")
    print("2. Check if GA4 revenue can be used as fallback")
    print("3. Investigate why campaign/customer-level fallbacks returned zero")
    print("4. Consider modifying Actual_COS calculation to use GA4 Revenue when Conversion Value is zero")

if __name__ == "__main__":
    main()
