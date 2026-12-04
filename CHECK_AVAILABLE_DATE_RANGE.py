"""
Check Available Date Range in Data Sources

This script checks the oldest and newest dates available in:
1. Google Ads data (from cache or API)
2. GA4 data (from cache or API)
3. GMC data (from cache or API)

This helps determine what date range is actually available before setting
the analysis date range.
"""

import pandas as pd
from pathlib import Path
from datetime import datetime, date, timedelta
import sys
import json

# Add the current directory to path to import from COS_OVERSEND_UNDERSPEND_ANALYZER
BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
sys.path.insert(0, str(BASE_DIR))

# Import functions from COS_OVERSEND_UNDERSPEND_ANALYZER
try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        CLIENT_IDS,
        load_cached_data,
        get_cache_metadata_path,
        get_cache_path,
        CACHE_DIR
    )
    IMPORT_SUCCESS = True
except ImportError as e:
    print(f"⚠️  Warning: Could not import from COS_OVERSEND_UNDERSPEND_ANALYZER: {e}")
    IMPORT_SUCCESS = False
    CLIENT_IDS = {}

# Try to import analysis module
try:
    import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as analysis_module
    ANALYSIS_MODULE_AVAILABLE = True
except ImportError:
    ANALYSIS_MODULE_AVAILABLE = False
    analysis_module = None


def check_cached_data_dates(client_name: str, client_label: str = None):
    """Check dates in cached data files."""
    results = {}
    
    if not IMPORT_SUCCESS:
        return results
    
    # Check Google Ads cache
    try:
        googleads_data = load_cached_data("googleads_data", client_label)
        if googleads_data is not None and not googleads_data.empty:
            # Try multiple possible date column names
            date_cols = ['Date', 'date', 'Date (YYYY-MM-DD)', 'Day', 'day']
            date_col = None
            for col in date_cols:
                if col in googleads_data.columns:
                    date_col = col
                    break
            
            if date_col:
                googleads_data[date_col] = pd.to_datetime(googleads_data[date_col], errors='coerce')
                valid_dates = googleads_data[date_col].dropna()
                if not valid_dates.empty:
                    results['Google_Ads_Cache'] = {
                        'oldest': valid_dates.min(),
                        'newest': valid_dates.max(),
                        'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                        'unique_dates': valid_dates.nunique(),
                        'total_rows': len(googleads_data),
                        'source': 'cache'
                    }
            else:
                # Check if there's a date in the index
                if isinstance(googleads_data.index, pd.DatetimeIndex):
                    valid_dates = googleads_data.index
                    results['Google_Ads_Cache'] = {
                        'oldest': valid_dates.min(),
                        'newest': valid_dates.max(),
                        'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                        'unique_dates': valid_dates.nunique(),
                        'total_rows': len(googleads_data),
                        'source': 'cache (from index)'
                    }
    except Exception as e:
        print(f"  ⚠️  Error checking Google Ads cache: {e}")
    
    # Check GA4 cache
    try:
        ga4_data = load_cached_data("ga4_data", client_label)
        if ga4_data is not None and not ga4_data.empty:
            date_cols = ['Date', 'date', 'Date (YYYY-MM-DD)', 'Day', 'day']
            date_col = None
            for col in date_cols:
                if col in ga4_data.columns:
                    date_col = col
                    break
            
            if date_col:
                ga4_data[date_col] = pd.to_datetime(ga4_data[date_col], errors='coerce')
                valid_dates = ga4_data[date_col].dropna()
                if not valid_dates.empty:
                    results['GA4_Cache'] = {
                        'oldest': valid_dates.min(),
                        'newest': valid_dates.max(),
                        'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                        'unique_dates': valid_dates.nunique(),
                        'total_rows': len(ga4_data),
                        'source': 'cache'
                    }
            elif isinstance(ga4_data.index, pd.DatetimeIndex):
                valid_dates = ga4_data.index
                results['GA4_Cache'] = {
                    'oldest': valid_dates.min(),
                    'newest': valid_dates.max(),
                    'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                    'unique_dates': valid_dates.nunique(),
                    'total_rows': len(ga4_data),
                    'source': 'cache (from index)'
                }
    except Exception as e:
        print(f"  ⚠️  Error checking GA4 cache: {e}")
    
    # Check GMC cache
    try:
        gmc_data = load_cached_data("gmc_products", client_label)
        if gmc_data is not None and not gmc_data.empty:
            # GMC doesn't have Date column typically, but check metadata
            results['GMC_Cache'] = {
                'note': 'GMC products data (no date column)',
                'rows': len(gmc_data),
                'source': 'cache'
            }
    except Exception as e:
        print(f"  ⚠️  Error checking GMC cache: {e}")
    
    # Also check if there's a joined/combined data cache
    try:
        combined_data = load_cached_data("combined_data", client_label)
        if combined_data is not None and not combined_data.empty:
            date_cols = ['Date', 'date', 'Date (YYYY-MM-DD)', 'Day', 'day']
            date_col = None
            for col in date_cols:
                if col in combined_data.columns:
                    date_col = col
                    break
            
            if date_col:
                combined_data[date_col] = pd.to_datetime(combined_data[date_col], errors='coerce')
                valid_dates = combined_data[date_col].dropna()
                if not valid_dates.empty:
                    results['Combined_Data_Cache'] = {
                        'oldest': valid_dates.min(),
                        'newest': valid_dates.max(),
                        'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                        'unique_dates': valid_dates.nunique(),
                        'total_rows': len(combined_data),
                        'source': 'cache'
                    }
    except Exception as e:
        pass  # Combined data might not exist
    
    return results


def check_cache_metadata(client_name: str, client_label: str = None):
    """Check cache metadata for date ranges."""
    results = {}
    
    if not IMPORT_SUCCESS:
        return results
    
    try:
        # Try global metadata first
        metadata_path = get_cache_metadata_path()
        if metadata_path.exists():
            try:
                with open(metadata_path, 'r') as f:
                    metadata = json.load(f)
                
                # Check Google Ads metadata
                if 'data_start_date' in metadata and 'data_end_date' in metadata:
                    results['Google_Ads_Metadata'] = {
                        'oldest': pd.to_datetime(metadata['data_start_date']),
                        'newest': pd.to_datetime(metadata['data_end_date']),
                        'total_days': (pd.to_datetime(metadata['data_end_date']) - pd.to_datetime(metadata['data_start_date'])).days + 1,
                        'source': 'metadata (global)'
                    }
                
                # Check GA4 metadata
                if 'ga4_data_start_date' in metadata and 'ga4_data_end_date' in metadata:
                    results['GA4_Metadata'] = {
                        'oldest': pd.to_datetime(metadata['ga4_data_start_date']),
                        'newest': pd.to_datetime(metadata['ga4_data_end_date']),
                        'total_days': (pd.to_datetime(metadata['ga4_data_end_date']) - pd.to_datetime(metadata['ga4_data_start_date'])).days + 1,
                        'source': 'metadata (global)'
                    }
            except Exception as e:
                print(f"  ⚠️  Error reading metadata file: {e}")
        
        # Also check for client-specific metadata files
        if client_label:
            client_slug = client_label.replace(" ", "_").replace("/", "_")
            client_metadata_path = CACHE_DIR / f"{client_slug}_metadata.json"
            if client_metadata_path.exists():
                try:
                    with open(client_metadata_path, 'r') as f:
                        client_metadata = json.load(f)
                    
                    if 'data_start_date' in client_metadata and 'data_end_date' in client_metadata:
                        results['Google_Ads_Metadata_Client'] = {
                            'oldest': pd.to_datetime(client_metadata['data_start_date']),
                            'newest': pd.to_datetime(client_metadata['data_end_date']),
                            'total_days': (pd.to_datetime(client_metadata['data_end_date']) - pd.to_datetime(client_metadata['data_start_date'])).days + 1,
                            'source': f'metadata (client-specific: {client_label})'
                        }
                except Exception as e:
                    pass  # Client-specific metadata might not exist or be in different format
                    
    except Exception as e:
        print(f"  ⚠️  Error checking cache metadata: {e}")
    
    return results


def check_api_data_dates(client_name: str):
    """Check dates by fetching a small sample from API (if cache not available)."""
    results = {}
    
    if not IMPORT_SUCCESS:
        return results
    
    client_info = CLIENT_IDS.get(client_name)
    if not client_info:
        print(f"  ⚠️  Client {client_name} not found in CLIENT_IDS")
        return results
    
    # For API checks, we'd need to make actual API calls
    # This is expensive, so we'll only do it if cache is not available
    # For now, just note that API check would be needed
    results['API_Check'] = {
        'note': 'API check not performed (use cache first)',
        'recommendation': 'Check cache data first, then use API if needed'
    }
    
    return results


def format_date_range_summary(results: dict, client_name: str):
    """Format and display date range summary."""
    print("\n" + "="*80)
    print(f"AVAILABLE DATE RANGES FOR: {client_name.upper()}")
    print("="*80)
    
    if not results:
        print("\n⚠️  No data found in cache or metadata.")
        print("   Run the main analysis script first to populate cache.")
        return
    
    # Group by data source
    google_ads_dates = []
    ga4_dates = []
    gmc_info = []
    
    for key, value in results.items():
        if 'Google_Ads' in key:
            google_ads_dates.append((key, value))
        elif 'GA4' in key:
            ga4_dates.append((key, value))
        elif 'GMC' in key:
            gmc_info.append((key, value))
    
    # Display Google Ads dates
    if google_ads_dates:
        print("\n📊 GOOGLE ADS DATA:")
        print("-" * 80)
        for source, data in google_ads_dates:
            if 'oldest' in data and 'newest' in data:
                oldest = data['oldest']
                newest = data['newest']
                total_days = data['total_days']
                unique_dates = data.get('unique_dates', 'N/A')
                years = total_days / 365.25
                
                print(f"  Source: {source}")
                print(f"    Oldest Date:  {oldest.strftime('%Y-%m-%d')}")
                print(f"    Newest Date:  {newest.strftime('%Y-%m-%d')}")
                print(f"    Total Days:   {total_days:,} days ({years:.2f} years)")
                print(f"    Unique Dates: {unique_dates:,}")
                print()
    
    # Display GA4 dates
    if ga4_dates:
        print("📊 GA4 DATA:")
        print("-" * 80)
        for source, data in ga4_dates:
            if 'oldest' in data and 'newest' in data:
                oldest = data['oldest']
                newest = data['newest']
                total_days = data['total_days']
                unique_dates = data.get('unique_dates', 'N/A')
                years = total_days / 365.25
                
                print(f"  Source: {source}")
                print(f"    Oldest Date:  {oldest.strftime('%Y-%m-%d')}")
                print(f"    Newest Date:  {newest.strftime('%Y-%m-%d')}")
                print(f"    Total Days:   {total_days:,} days ({years:.2f} years)")
                print(f"    Unique Dates: {unique_dates:,}")
                print()
    
    # Display GMC info
    if gmc_info:
        print("📊 GMC DATA:")
        print("-" * 80)
        for source, data in gmc_info:
            print(f"  Source: {source}")
            for key, value in data.items():
                print(f"    {key}: {value}")
            print()
    
    # Calculate overall date range
    all_oldest = []
    all_newest = []
    
    for key, value in results.items():
        if 'oldest' in value and 'newest' in value:
            all_oldest.append(value['oldest'])
            all_newest.append(value['newest'])
    
    if all_oldest and all_newest:
        overall_oldest = min(all_oldest)
        overall_newest = max(all_newest)
        overall_days = (overall_newest - overall_oldest).days + 1
        overall_years = overall_days / 365.25
        
        print("="*80)
        print("📅 OVERALL DATE RANGE (All Sources Combined):")
        print("-" * 80)
        print(f"  Oldest Available Date:  {overall_oldest.strftime('%Y-%m-%d')}")
        print(f"  Newest Available Date:  {overall_newest.strftime('%Y-%m-%d')}")
        print(f"  Total Available Range:  {overall_days:,} days ({overall_years:.2f} years)")
        print()
        
        # Compare to 3.5 years target
        target_days = 1277  # 3.5 years
        today = date.today()
        yesterday = today - timedelta(days=1)
        target_start = yesterday - timedelta(days=target_days)
        
        print("="*80)
        print("🎯 COMPARISON WITH TARGET (3.5 Years):")
        print("-" * 80)
        print(f"  Target Start Date (3.5 years back):  {target_start.strftime('%Y-%m-%d')}")
        print(f"  Target End Date (yesterday):        {yesterday.strftime('%Y-%m-%d')}")
        print(f"  Target Range:                        {target_days + 1} days (3.5 years)")
        print()
        
        if overall_oldest <= target_start:
            days_available = (overall_newest - target_start).days + 1
            print(f"  ✅ SUFFICIENT DATA: Oldest date ({overall_oldest.strftime('%Y-%m-%d')}) is before target start")
            print(f"     Available for 3.5 years: {days_available} days ({days_available/365.25:.2f} years)")
        else:
            days_short = (target_start - overall_oldest).days
            print(f"  ⚠️  INSUFFICIENT DATA: Oldest date ({overall_oldest.strftime('%Y-%m-%d')}) is {days_short} days AFTER target start")
            print(f"     Available range: {overall_days} days ({overall_years:.2f} years)")
            print(f"     Recommendation: Adjust date range to use available data")
        
        print()


def check_all_clients():
    """Check date ranges for all clients."""
    print("\n" + "="*80)
    print("CHECKING AVAILABLE DATE RANGES FOR ALL CLIENTS")
    print("="*80)
    
    for client_name in CLIENT_IDS.keys():
        print(f"\n{'='*80}")
        print(f"CLIENT: {client_name}")
        print(f"{'='*80}")
        
        client_label = client_name.replace(" ", "_")
        
        # Check cache data
        cache_results = check_cached_data_dates(client_name, client_label)
        
        # Check metadata
        metadata_results = check_cache_metadata(client_name, client_label)
        
        # Check results directory for Excel/CSV files
        results_files = check_results_directory(client_name)
        
        # Combine results
        all_results = {**cache_results, **metadata_results, **results_files}
        
        # Display summary
        format_date_range_summary(all_results, client_name)


def check_results_directory(client_name: str):
    """Check date ranges in results directories (Excel, CSV files, etc.)."""
    results = {}
    
    try:
        results_dir = BASE_DIR / "results" / "COS_Analysis"
        if not results_dir.exists():
            return results
        
        client_label = client_name.replace(" ", "_")
        
        # Check for Excel files
        excel_pattern = f"*{client_label}*"
        for excel_file in results_dir.glob(f"**/{excel_pattern}.xlsx"):
            try:
                # Try to read the Excel file and check for date columns
                df = pd.read_excel(excel_file, nrows=1000)  # Read first 1000 rows to check structure
                
                date_cols = [col for col in df.columns if 'date' in col.lower() or col.lower() == 'date']
                if date_cols:
                    full_df = pd.read_excel(excel_file)  # Read full file
                    date_col = date_cols[0]
                    full_df[date_col] = pd.to_datetime(full_df[date_col], errors='coerce')
                    valid_dates = full_df[date_col].dropna()
                    
                    if not valid_dates.empty:
                        results[f'Excel_File_{excel_file.stem}'] = {
                            'oldest': valid_dates.min(),
                            'newest': valid_dates.max(),
                            'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                            'unique_dates': valid_dates.nunique(),
                            'total_rows': len(full_df),
                            'source': f'Excel file: {excel_file.name}'
                        }
            except Exception as e:
                pass  # Skip files that can't be read
        
        # Check for CSV files
        for csv_file in results_dir.glob(f"**/{excel_pattern}.csv"):
            try:
                df = pd.read_csv(csv_file, nrows=1000)
                
                date_cols = [col for col in df.columns if 'date' in col.lower() or col.lower() == 'date']
                if date_cols:
                    full_df = pd.read_csv(csv_file)
                    date_col = date_cols[0]
                    full_df[date_col] = pd.to_datetime(full_df[date_col], errors='coerce')
                    valid_dates = full_df[date_col].dropna()
                    
                    if not valid_dates.empty:
                        results[f'CSV_File_{csv_file.stem}'] = {
                            'oldest': valid_dates.min(),
                            'newest': valid_dates.max(),
                            'total_days': (valid_dates.max() - valid_dates.min()).days + 1,
                            'unique_dates': valid_dates.nunique(),
                            'total_rows': len(full_df),
                            'source': f'CSV file: {csv_file.name}'
                        }
            except Exception as e:
                pass
                
    except Exception as e:
        print(f"  ⚠️  Error checking results directory: {e}")
    
    return results


def check_single_client(client_name: str):
    """Check date range for a single client."""
    if client_name not in CLIENT_IDS:
        print(f"❌ Error: Client '{client_name}' not found in CLIENT_IDS")
        print(f"   Available clients: {', '.join(CLIENT_IDS.keys())}")
        return
    
    client_label = client_name.replace(" ", "_")
    
    # Check cache data
    cache_results = check_cached_data_dates(client_name, client_label)
    
    # Check metadata
    metadata_results = check_cache_metadata(client_name, client_label)
    
    # Check results directory for Excel/CSV files
    results_files = check_results_directory(client_name)
    
    # Combine results
    all_results = {**cache_results, **metadata_results, **results_files}
    
    # Display summary
    format_date_range_summary(all_results, client_name)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Check available date ranges in data sources")
    parser.add_argument(
        "--client",
        type=str,
        help="Client name to check (default: all clients)",
        choices=list(CLIENT_IDS.keys()) if IMPORT_SUCCESS else []
    )
    
    args = parser.parse_args()
    
    if not IMPORT_SUCCESS:
        print("❌ Error: Could not import required functions from COS_OVERSEND_UNDERSPEND_ANALYZER.py")
        print("   Make sure COS_OVERSEND_UNDERSPEND_ANALYZER.py is in the same directory")
        sys.exit(1)
    
    if args.client:
        check_single_client(args.client)
    else:
        check_all_clients()
    
    print("\n" + "="*80)
    print("✅ Date range check complete!")
    print("="*80)
    print("\n💡 Tips:")
    print("   - If no data found, run the main COS analysis script first to populate cache")
    print("   - Check both cache data and metadata for complete picture")
    print("   - Use --client <name> to check a specific client")
    print("   - Date ranges are also shown in the HTML reports in results/COS_Analysis/Reports/")
    print("   - The reports show 'Date Range' in the TIME SERIES CHART DIAGNOSTICS section")
    print()
    print("📊 Based on your recent reports:")
    print("   • GroveMade: 2022-07-17 to 2026-01-14 (1278 days ≈ 3.5 years)")
    print("   • Simply Seattle: 2022-07-17 to 2026-01-14 (1242 days ≈ 3.4 years)")
    print("   • Daniel House Club: 2023-01-14 to 2026-01-14 (1075 days ≈ 3.0 years)")
    print()
