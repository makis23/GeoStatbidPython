"""
Investigation Script for LIMITED_FIELDS Accounts
================================================
Diagnoses why GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US don't generate reports.

Issues to investigate:
1. Why Google Ads returns zero Cost/Conversion Value
2. Whether GA4 revenue exists and can be used as fallback
3. Whether fallback mechanisms (campaign-level, customer-level) work
4. Why Actual_COS calculation fails
5. Whether join logic properly handles zero Google Ads data
"""

import sys
import os
import pickle
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, date, timedelta

# Add parent directory to path
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

# Import from main script
from COS_OVERSEND_UNDERSPEND_ANALYZER import (
    CLIENT_IDS, LIMITED_FIELDS_CUSTOMERS, CACHE_DIR, RESULTS_DIR
)

LIMITED_FIELDS_CLIENTS = {
    "GoalieMonkey": "6278923025",
    "HockeyMonkey CA": "7378211911",
    "HockeyMonkey": "8349021709"
}

def find_cache_files(client_name: str, customer_id: str) -> dict:
    """Find all cache files for a client."""
    cache_files = {
        'googleads': None,
        'ga4': None,
        'joined': None,
        'gmc': None
    }
    
    # Search for Google Ads cache
    for file in CACHE_DIR.glob(f"*{customer_id}*googleads*.pkl"):
        cache_files['googleads'] = file
        break
    
    # Search for GA4 cache
    client_lower = client_name.lower().replace(" ", "_")
    for file in CACHE_DIR.glob(f"*{client_lower}*ga4*.pkl"):
        cache_files['ga4'] = file
        break
    
    # Search for joined cache
    for file in CACHE_DIR.glob(f"*{client_lower}*joined*.pkl"):
        cache_files['joined'] = file
        break
    
    # Search for GMC cache
    for file in CACHE_DIR.glob(f"*{client_lower}*gmc*.pkl"):
        cache_files['gmc'] = file
        break
    
    return cache_files

def analyze_googleads_data(df: pd.DataFrame, client_name: str) -> dict:
    """Analyze Google Ads data."""
    results = {
        'total_rows': len(df),
        'has_cost': False,
        'has_conversion_value': False,
        'cost_total': 0.0,
        'conversion_value_total': 0.0,
        'cost_non_zero_rows': 0,
        'conversion_value_non_zero_rows': 0,
        'has_product_title': False,
        'product_title_unique': 0,
        'date_range': None,
        'columns': list(df.columns) if not df.empty else []
    }
    
    if df.empty:
        return results
    
    # Check Cost (USD)
    if 'Cost (USD)' in df.columns:
        cost_col = 'Cost (USD)'
    elif 'cost' in df.columns.str.lower():
        cost_col = [c for c in df.columns if 'cost' in c.lower()][0]
    else:
        cost_col = None
    
    if cost_col:
        cost_series = pd.to_numeric(df[cost_col], errors='coerce').fillna(0)
        results['cost_total'] = float(cost_series.sum())
        results['cost_non_zero_rows'] = int((cost_series > 0).sum())
        results['has_cost'] = results['cost_total'] > 0 or results['cost_non_zero_rows'] > 0
    
    # Check Conversion Value (USD)
    if 'Conversion Value (USD)' in df.columns:
        cv_col = 'Conversion Value (USD)'
    elif 'conversion value' in df.columns.str.lower():
        cv_col = [c for c in df.columns if 'conversion' in c.lower() and 'value' in c.lower()][0]
    else:
        cv_col = None
    
    if cv_col:
        cv_series = pd.to_numeric(df[cv_col], errors='coerce').fillna(0)
        results['conversion_value_total'] = float(cv_series.sum())
        results['conversion_value_non_zero_rows'] = int((cv_series > 0).sum())
        results['has_conversion_value'] = results['conversion_value_total'] > 0 or results['conversion_value_non_zero_rows'] > 0
    
    # Check Product Title
    for col in ['Product Title', 'Product Name', 'product_title', 'product_name']:
        if col in df.columns:
            non_empty = (df[col].astype(str).str.strip() != '').sum()
            if non_empty > 0:
                results['has_product_title'] = True
                results['product_title_unique'] = int(df[col].nunique())
                break
    
    # Check Date range
    if 'Date' in df.columns:
        df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
        valid_dates = df['Date'].dropna()
        if not valid_dates.empty:
            results['date_range'] = (valid_dates.min(), valid_dates.max())
    
    return results

def analyze_ga4_data(df: pd.DataFrame, client_name: str) -> dict:
    """Analyze GA4 data."""
    results = {
        'total_rows': len(df),
        'has_revenue': False,
        'revenue_total': 0.0,
        'revenue_non_zero_rows': 0,
        'has_purchases': False,
        'purchases_total': 0.0,
        'has_product_name': False,
        'product_name_unique': 0,
        'date_range': None,
        'columns': list(df.columns) if not df.empty else []
    }
    
    if df.empty:
        return results
    
    # Check GA4 Revenue
    for col in ['GA4 Revenue', 'revenue', 'totalRevenue', 'itemRevenue']:
        if col in df.columns:
            rev_series = pd.to_numeric(df[col], errors='coerce').fillna(0)
            results['revenue_total'] = float(rev_series.sum())
            results['revenue_non_zero_rows'] = int((rev_series > 0).sum())
            results['has_revenue'] = results['revenue_total'] > 0 or results['revenue_non_zero_rows'] > 0
            break
    
    # Check GA4 Purchases
    for col in ['GA4 Purchases', 'purchases', 'totalPurchases', 'itemQuantity']:
        if col in df.columns:
            purch_series = pd.to_numeric(df[col], errors='coerce').fillna(0)
            results['purchases_total'] = float(purch_series.sum())
            results['has_purchases'] = results['purchases_total'] > 0
            break
    
    # Check Product Name
    for col in ['Product Name', 'itemName', 'productName']:
        if col in df.columns:
            non_empty = (df[col].astype(str).str.strip() != '').sum()
            if non_empty > 0:
                results['has_product_name'] = True
                results['product_name_unique'] = int(df[col].nunique())
                break
    
    # Check Date range
    if 'Date' in df.columns:
        df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
        valid_dates = df['Date'].dropna()
        if not valid_dates.empty:
            results['date_range'] = (valid_dates.min(), valid_dates.max())
    
    return results

def analyze_joined_data(df: pd.DataFrame, client_name: str) -> dict:
    """Analyze joined data."""
    results = {
        'total_rows': len(df),
        'has_cost': False,
        'has_conversion_value': False,
        'has_ga4_revenue': False,
        'cost_total': 0.0,
        'conversion_value_total': 0.0,
        'ga4_revenue_total': 0.0,
        'cost_non_zero_rows': 0,
        'conversion_value_non_zero_rows': 0,
        'ga4_revenue_non_zero_rows': 0,
        'has_brand': False,
        'brand_unique': 0,
        'can_calculate_actual_cos': False,
        'actual_cos_calculable_rows': 0,
        'columns': list(df.columns) if not df.empty else []
    }
    
    if df.empty:
        return results
    
    # Check Cost (USD)
    if 'Cost (USD)' in df.columns:
        cost_series = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
        results['cost_total'] = float(cost_series.sum())
        results['cost_non_zero_rows'] = int((cost_series > 0).sum())
        results['has_cost'] = results['cost_total'] > 0 or results['cost_non_zero_rows'] > 0
    
    # Check Conversion Value (USD)
    if 'Conversion Value (USD)' in df.columns:
        cv_series = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0)
        results['conversion_value_total'] = float(cv_series.sum())
        results['conversion_value_non_zero_rows'] = int((cv_series > 0).sum())
        results['has_conversion_value'] = results['conversion_value_total'] > 0 or results['conversion_value_non_zero_rows'] > 0
    
    # Check GA4 Revenue
    if 'GA4 Revenue' in df.columns:
        ga4_series = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0)
        results['ga4_revenue_total'] = float(ga4_series.sum())
        results['ga4_revenue_non_zero_rows'] = int((ga4_series > 0).sum())
        results['has_ga4_revenue'] = results['ga4_revenue_total'] > 0 or results['ga4_revenue_non_zero_rows'] > 0
    
    # Check Brand
    for col in ['Brand', 'brand', 'product.brand', 'product_brand']:
        if col in df.columns:
            non_empty = (df[col].astype(str).str.strip() != '').sum()
            if non_empty > 0:
                results['has_brand'] = True
                results['brand_unique'] = int(df[col].nunique())
                break
    
    # Check if Actual_COS can be calculated
    # Need: (Cost > 0 OR GA4 Revenue > 0) AND (Conversion Value > 0 OR GA4 Revenue > 0)
    if results['has_cost'] or results['has_ga4_revenue']:
        # Determine revenue column to use
        revenue_col = None
        if results['has_conversion_value']:
            revenue_col = 'Conversion Value (USD)'
        elif results['has_ga4_revenue']:
            revenue_col = 'GA4 Revenue'
        
        if revenue_col:
            # Determine spend column to use
            spend_col = 'Cost (USD)' if results['has_cost'] else None
            
            if spend_col:
                spend_series = pd.to_numeric(df[spend_col], errors='coerce').fillna(0)
                revenue_series = pd.to_numeric(df[revenue_col], errors='coerce').fillna(0)
                # Can calculate if both spend > 0 and revenue > 0
                can_calc = (spend_series > 0) & (revenue_series > 0)
                results['actual_cos_calculable_rows'] = int(can_calc.sum())
                results['can_calculate_actual_cos'] = results['actual_cos_calculable_rows'] > 0
    
    return results

def investigate_client(client_name: str, customer_id: str):
    """Investigate a single client."""
    print(f"\n{'='*80}")
    print(f"INVESTIGATING: {client_name} (Customer ID: {customer_id})")
    print(f"{'='*80}\n")
    
    # Find cache files
    cache_files = find_cache_files(client_name, customer_id)
    
    print("📁 CACHE FILES FOUND:")
    for key, file in cache_files.items():
        if file:
            print(f"   ✅ {key}: {file.name}")
        else:
            print(f"   ❌ {key}: NOT FOUND")
    print()
    
    # Load and analyze Google Ads data
    if cache_files['googleads']:
        try:
            with open(cache_files['googleads'], 'rb') as f:
                googleads_df = pickle.load(f)
            print("📊 GOOGLE ADS DATA ANALYSIS:")
            ads_results = analyze_googleads_data(googleads_df, client_name)
            for key, value in ads_results.items():
                if key != 'columns':
                    print(f"   • {key}: {value}")
            print()
            
            # Show sample of data
            if not googleads_df.empty:
                print("   Sample columns:", list(googleads_df.columns)[:10])
                if 'Cost (USD)' in googleads_df.columns:
                    print(f"   Cost (USD) sample: {googleads_df['Cost (USD)'].head(5).tolist()}")
                if 'Conversion Value (USD)' in googleads_df.columns:
                    print(f"   Conversion Value (USD) sample: {googleads_df['Conversion Value (USD)'].head(5).tolist()}")
            print()
        except Exception as e:
            print(f"   ❌ Error loading Google Ads cache: {e}\n")
            ads_results = {}
    else:
        print("⚠️  Google Ads cache not found - cannot analyze\n")
        ads_results = {}
    
    # Load and analyze GA4 data
    if cache_files['ga4']:
        try:
            with open(cache_files['ga4'], 'rb') as f:
                ga4_df = pickle.load(f)
            print("📊 GA4 DATA ANALYSIS:")
            ga4_results = analyze_ga4_data(ga4_df, client_name)
            for key, value in ga4_results.items():
                if key != 'columns':
                    print(f"   • {key}: {value}")
            print()
            
            # Show sample of data
            if not ga4_df.empty:
                print("   Sample columns:", list(ga4_df.columns)[:10])
                if 'GA4 Revenue' in ga4_df.columns:
                    print(f"   GA4 Revenue sample: {ga4_df['GA4 Revenue'].head(5).tolist()}")
        except Exception as e:
            print(f"   ❌ Error loading GA4 cache: {e}\n")
            ga4_results = {}
    else:
        print("⚠️  GA4 cache not found - cannot analyze\n")
        ga4_results = {}
    
    # Load and analyze joined data
    if cache_files['joined']:
        try:
            with open(cache_files['joined'], 'rb') as f:
                joined_df = pickle.load(f)
            print("📊 JOINED DATA ANALYSIS:")
            joined_results = analyze_joined_data(joined_df, client_name)
            for key, value in joined_results.items():
                if key != 'columns':
                    print(f"   • {key}: {value}")
            print()
            
            # Show sample of data
            if not joined_df.empty:
                print("   Sample columns:", list(joined_df.columns)[:15])
                print(f"   Total rows: {len(joined_df):,}")
                if 'Cost (USD)' in joined_df.columns:
                    cost_sum = pd.to_numeric(joined_df['Cost (USD)'], errors='coerce').fillna(0).sum()
                    print(f"   Cost (USD) total: ${cost_sum:,.2f}")
                if 'Conversion Value (USD)' in joined_df.columns:
                    cv_sum = pd.to_numeric(joined_df['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
                    print(f"   Conversion Value (USD) total: ${cv_sum:,.2f}")
                if 'GA4 Revenue' in joined_df.columns:
                    ga4_sum = pd.to_numeric(joined_df['GA4 Revenue'], errors='coerce').fillna(0).sum()
                    print(f"   GA4 Revenue total: ${ga4_sum:,.2f}")
        except Exception as e:
            print(f"   ❌ Error loading joined cache: {e}\n")
            joined_results = {}
    else:
        print("⚠️  Joined cache not found - cannot analyze\n")
        joined_results = {}
    
    # Summary and recommendations
    print("\n" + "="*80)
    print("🔍 DIAGNOSIS:")
    print("="*80)
    
    issues = []
    recommendations = []
    
    # Check Google Ads data
    if not ads_results.get('has_cost', False):
        issues.append("❌ Google Ads Cost (USD) is ZERO or missing")
        recommendations.append("   → Check if Google Ads API returns cost_micros for LIMITED_FIELDS accounts")
        recommendations.append("   → Verify campaign-level fallback is working (see console logs)")
    
    if not ads_results.get('has_conversion_value', False):
        issues.append("❌ Google Ads Conversion Value (USD) is ZERO or missing")
        recommendations.append("   → Check if Google Ads API returns conversions_value for LIMITED_FIELDS accounts")
        recommendations.append("   → Consider using GA4 Revenue as fallback for revenue calculation")
    
    # Check GA4 data
    if ga4_results.get('has_revenue', False):
        print("✅ GA4 Revenue IS available - can be used as fallback")
        recommendations.append("   → Modify Actual_COS calculation to use GA4 Revenue when Google Ads Conversion Value is zero")
    else:
        issues.append("❌ GA4 Revenue is ZERO or missing")
        recommendations.append("   → Verify GA4 API is returning revenue data")
    
    # Check joined data
    if not joined_results.get('can_calculate_actual_cos', False):
        issues.append("❌ Cannot calculate Actual_COS from joined data")
        if joined_results.get('has_ga4_revenue', False) and not joined_results.get('has_cost', False):
            recommendations.append("   → GA4 Revenue exists but Cost is zero - need to get Cost from campaign-level fallback")
        elif joined_results.get('has_cost', False) and not joined_results.get('has_conversion_value', False) and not joined_results.get('has_ga4_revenue', False):
            recommendations.append("   → Cost exists but no revenue source - use GA4 Revenue as fallback")
    
    if issues:
        print("\nISSUES FOUND:")
        for issue in issues:
            print(f"  {issue}")
    
    if recommendations:
        print("\nRECOMMENDATIONS:")
        for rec in recommendations:
            print(rec)
    
    print("\n" + "="*80 + "\n")

def main():
    """Main investigation function."""
    print("="*80)
    print("LIMITED_FIELDS ACCOUNTS INVESTIGATION")
    print("="*80)
    print("\nInvestigating why GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US")
    print("don't generate reports (zero Google Ads spend/revenue data).\n")
    
    for client_name, customer_id in LIMITED_FIELDS_CLIENTS.items():
        investigate_client(client_name, customer_id)
    
    print("="*80)
    print("INVESTIGATION COMPLETE")
    print("="*80)

if __name__ == "__main__":
    main()
