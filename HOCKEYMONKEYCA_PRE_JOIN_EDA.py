"""
HockeyMonkey CA Pre-Join EDA Script

This script performs Exploratory Data Analysis (EDA) on each dataset
BEFORE they are joined together. This helps understand:
1. What data is available in each source
2. Data quality and completeness
3. Potential join issues
4. Data distributions and patterns

Data Sources:
- GMC (Google Merchant Center) Products
- Google Ads Performance Data
- GA4 (Google Analytics 4) Revenue Data
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import date, timedelta
import sys
import warnings
warnings.filterwarnings('ignore')

# Add the current directory to path to import from analyzer
BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

# Import functions from the main analyzer
try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        fetch_gmc_products_standalone,
        fetch_google_ads_shopping_performance_standalone,
        fetch_ga4_product_data_standalone,
        load_cached_data,
        CONFIG_PATH,
        GMC_AVAILABLE,
        GA4_AVAILABLE
    )
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.oauth2.credentials import Credentials
    import yaml
    import requests
except ImportError as e:
    print(f"❌ Error importing required modules: {e}")
    print("   Make sure COS_OVERSEND_UNDERSPEND_ANALYZER.py is in the same directory")
    sys.exit(1)

# ============================================================================
# CONFIGURATION - HockeyMonkey CA
# ============================================================================
CLIENT_NAME = "HockeyMonkey CA"
MERCHANT_ID = "123140838"
GOOGLE_ADS_CUSTOMER_ID = "7378211911"
GA4_PROPERTY_ID = "314721579"

# Date range (use a reasonable range - adjust as needed)
END_DATE = date.today()
START_DATE = END_DATE - timedelta(days=365)  # Last year

# Output directory
OUTPUT_DIR = BASE_DIR / "results" / "COS_Analysis"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Create output file
from datetime import datetime
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_file = OUTPUT_DIR / f"{CLIENT_NAME.replace(' ', '_')}_Pre_Join_EDA_{timestamp}.txt"

# Redirect all output to file
class TeeOutput:
    def __init__(self, *files):
        self.files = files
    def write(self, obj):
        for f in self.files:
            f.write(obj)
            f.flush()
    def flush(self):
        for f in self.files:
            f.flush()

# Open file and create TeeOutput
f = open(output_file, 'w', encoding='utf-8')
original_stdout = sys.stdout
sys.stdout = TeeOutput(sys.stdout, f)

print("="*80)
print(f"HOCKEYMONKEY CA PRE-JOIN EXPLORATORY DATA ANALYSIS")
print("="*80)
print(f"Date Range: {START_DATE} to {END_DATE}")
print(f"Output File: {output_file}")
print(f"⚠️  FRESH FETCH MODE: All data will be fetched from APIs (no cache)")
print("="*80)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def print_section(title):
    """Print a formatted section header."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)


def print_subsection(title):
    """Print a formatted subsection header."""
    print(f"\n  {'-'*76}")
    print(f"  {title}")
    print(f"  {'-'*76}")


def analyze_dataframe(df, name, key_columns=None):
    """Perform comprehensive EDA on a DataFrame."""
    print_subsection(f"Dataset: {name}")
    
    if df is None or df.empty:
        print(f"  ⚠️  {name} is EMPTY or None")
        return
    
    print(f"  Shape: {df.shape[0]:,} rows × {df.shape[1]} columns")
    print(f"  Memory Usage: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")
    
    # Column information
    print(f"\n  Columns ({len(df.columns)}):")
    for i, col in enumerate(df.columns, 1):
        dtype = str(df[col].dtype)
        non_null = df[col].notna().sum()
        null_pct = (df[col].isna().sum() / len(df)) * 100
        unique = df[col].nunique()
        print(f"    {i:2d}. {col:<40} {dtype:<15} {non_null:>8,} non-null ({null_pct:5.1f}% null, {unique:>8,} unique)")
    
    # Key columns analysis
    if key_columns:
        print(f"\n  Key Columns Analysis:")
        for col in key_columns:
            if col in df.columns:
                print(f"    {col}:")
                non_null = df[col].notna().sum()
                null_pct = (df[col].isna().sum() / len(df)) * 100
                unique = df[col].nunique()
                print(f"      - Non-null: {non_null:,} ({100-null_pct:.1f}%)")
                print(f"      - Unique values: {unique:,}")
                if unique <= 20:
                    value_counts = df[col].value_counts().head(10)
                    print(f"      - Top values:")
                    for val, count in value_counts.items():
                        print(f"        • {val}: {count:,}")
                elif df[col].dtype in ['int64', 'float64']:
                    print(f"      - Min: {df[col].min()}")
                    print(f"      - Max: {df[col].max()}")
                    print(f"      - Mean: {df[col].mean():.2f}")
                    print(f"      - Median: {df[col].median():.2f}")
                elif df[col].dtype == 'object':
                    # For object columns, show sample values
                    sample_vals = df[col].dropna().head(5).tolist()
                    print(f"      - Sample values: {sample_vals}")
    
    # Date column analysis
    date_cols = [col for col in df.columns if 'date' in col.lower() or col == 'Date']
    if date_cols:
        print(f"\n  Date Column Analysis:")
        for date_col in date_cols:
            print(f"    {date_col}:")
            try:
                dates = pd.to_datetime(df[date_col], errors='coerce')
                valid_dates = dates.dropna()
                if len(valid_dates) > 0:
                    print(f"      - Valid dates: {len(valid_dates):,}")
                    print(f"      - Date range: {valid_dates.min()} to {valid_dates.max()}")
                    print(f"      - Unique dates: {valid_dates.nunique():,}")
                    print(f"      - Missing dates: {df[date_col].isna().sum():,}")
                else:
                    print(f"      - ⚠️  No valid dates found")
            except Exception as e:
                print(f"      - ⚠️  Error parsing dates: {e}")
    
    # Numeric columns summary
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if numeric_cols:
        print(f"\n  Numeric Columns Summary:")
        print(df[numeric_cols].describe().to_string())
    
    # Sample rows
    print(f"\n  Sample Rows (first 3):")
    print(df.head(3).to_string())


def get_google_ads_config():
    """Load Google Ads configuration."""
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return None
    
    try:
        config = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8'))
        ads_config = config.get("ads", {})
        return ads_config
    except Exception as e:
        print(f"❌ Error loading config: {e}")
        return None


def get_google_ads_access_token(ads_config):
    """Get Google Ads access token."""
    TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
    
    payload = {
        "refresh_token": ads_config.get("refresh_token"),
        "client_id": ads_config.get("client_id"),
        "client_secret": ads_config.get("client_secret"),
        "grant_type": "refresh_token",
    }
    
    try:
        response = requests.post(TOKEN_URL, data=payload, timeout=30)
        if response.status_code == 200:
            return response.json()["access_token"]
        else:
            print(f"❌ Token fetch failed: {response.text}")
            return None
    except Exception as e:
        print(f"❌ Error getting access token: {e}")
        return None


def get_ga4_client():
    """Get GA4 client."""
    if not GA4_AVAILABLE:
        print("❌ GA4 libraries not available")
        return None
    
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return None
    
    try:
        config = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8'))
        ga4_config = config.get("ga4", {})
        
        if not ga4_config.get("refresh_token"):
            print("❌ GA4 config missing refresh_token")
            return None
        
        TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
        creds = Credentials(
            token=None,
            refresh_token=ga4_config.get("refresh_token"),
            token_uri=TOKEN_URL,
            client_id=ga4_config.get("client_id"),
            client_secret=ga4_config.get("client_secret"),
            scopes=["https://www.googleapis.com/auth/analytics.readonly"]
        )
        
        return BetaAnalyticsDataClient(credentials=creds)
    except Exception as e:
        print(f"❌ Error creating GA4 client: {e}")
        return None


# ============================================================================
# MAIN EDA ANALYSIS
# ============================================================================

def main():
    """Run EDA on all datasets before join."""
    # Initialize variables
    gmc_df = pd.DataFrame()
    googleads_df = pd.DataFrame()
    ga4_df = pd.DataFrame()
    error_diagnostics = None
    
    try:
        # ========================================================================
        # 1. GMC PRODUCTS
        # ========================================================================
        print_section("1. GMC (Google Merchant Center) Products")
        
        print("  Fetching GMC products (FRESH - no cache)...")
        try:
            gmc_df = fetch_gmc_products_standalone(
                merchant_id=MERCHANT_ID,
                use_cache=False,  # Force fresh fetch to see actual columns
                client_label=CLIENT_NAME
            )
            
            if gmc_df is not None and not gmc_df.empty:
                # Key columns for GMC
                key_cols = ['title', 'brand', 'offerId', 'id', 'price.value', 'availability']
                analyze_dataframe(
                    gmc_df,
                    "GMC Products",
                    key_columns=key_cols
                )
                
                # Additional GMC-specific analysis
                print_subsection("GMC-Specific Analysis")
                if 'brand' in gmc_df.columns:
                    brand_counts = gmc_df['brand'].value_counts()
                    print(f"  Top 10 Brands by Product Count:")
                    for brand, count in brand_counts.head(10).items():
                        print(f"    • {brand}: {count:,} products")
                
                if 'price.value' in gmc_df.columns:
                    prices = pd.to_numeric(gmc_df['price.value'], errors='coerce')
                    print(f"\n  Price Statistics:")
                    print(f"    - Products with price: {prices.notna().sum():,}")
                    print(f"    - Min price: ${prices.min():.2f}")
                    print(f"    - Max price: ${prices.max():.2f}")
                    print(f"    - Mean price: ${prices.mean():.2f}")
                    print(f"    - Median price: ${prices.median():.2f}")
            else:
                print("  ⚠️  No GMC products retrieved")
        except Exception as e:
            print(f"  ❌ Error fetching GMC products: {e}")
            import traceback
            traceback.print_exc()
            gmc_df = pd.DataFrame()
        
        # ========================================================================
        # 2. GOOGLE ADS DATA
        # ========================================================================
        print_section("2. Google Ads Performance Data")
        
        ads_config = get_google_ads_config()
        if not ads_config:
            print("  ⚠️  Cannot fetch Google Ads data - config not available")
            googleads_df = pd.DataFrame()
            error_diagnostics = None
        else:
            access_token = get_google_ads_access_token(ads_config)
            if not access_token:
                print("  ⚠️  Cannot fetch Google Ads data - access token failed")
                googleads_df = pd.DataFrame()
                error_diagnostics = None
            else:
                print("  Fetching Google Ads data (FRESH - no cache)...")
                try:
                    googleads_df, error_diagnostics = fetch_google_ads_shopping_performance_standalone(
                        customer_id=GOOGLE_ADS_CUSTOMER_ID,
                        config=ads_config,
                        access_token=access_token,
                        start_date=START_DATE,
                        end_date=END_DATE,
                        use_cache=False,  # Force fresh fetch to see actual columns
                        client_label=CLIENT_NAME
                    )
                    
                    if error_diagnostics:
                        print(f"  ⚠️  Error Diagnostics:")
                        for key, value in error_diagnostics.items():
                            print(f"    - {key}: {value}")
                except Exception as e:
                    print(f"  ❌ Error fetching Google Ads data: {e}")
                    import traceback
                    traceback.print_exc()
                    googleads_df = pd.DataFrame()
                    error_diagnostics = {'error': str(e)}
        
        if googleads_df is not None and not googleads_df.empty:
            # Key columns for Google Ads
            key_cols = ['Date', 'Product Title', 'Product Item ID', 'Campaign Name', 
                       'Clicks', 'Impressions', 'Cost (USD)', 'Conversions', 'Conversion Value (USD)']
            analyze_dataframe(
                googleads_df,
                "Google Ads Performance",
                key_columns=key_cols
            )
            
            # Additional Google Ads-specific analysis
            print_subsection("Google Ads-Specific Analysis")
            if 'Date' in googleads_df.columns:
                dates = pd.to_datetime(googleads_df['Date'], errors='coerce')
                print(f"  Date Coverage:")
                print(f"    - Total rows: {len(googleads_df):,}")
                print(f"    - Unique dates: {dates.nunique():,}")
                print(f"    - Date range: {dates.min()} to {dates.max()}")
            
            # Check Product Title/Item ID
            for col in ['Product Title', 'Product Item ID', 'Product Name']:
                if col in googleads_df.columns:
                    non_empty = (googleads_df[col].astype(str).str.strip() != "").sum()
                    empty = len(googleads_df) - non_empty
                    unique = googleads_df[col].nunique()
                    print(f"\n  {col}:")
                    print(f"    - Non-empty: {non_empty:,} ({100*non_empty/len(googleads_df):.1f}%)")
                    print(f"    - Empty: {empty:,} ({100*empty/len(googleads_df):.1f}%)")
                    print(f"    - Unique values: {unique:,}")
                    if non_empty > 0:
                        sample = googleads_df[googleads_df[col].astype(str).str.strip() != ""][col].head(3).tolist()
                        print(f"    - Sample non-empty values: {sample}")
            
            numeric_cols = ['Clicks', 'Impressions', 'Cost (USD)', 'Conversions', 'Conversion Value (USD)']
            for col in numeric_cols:
                if col in googleads_df.columns:
                    values = pd.to_numeric(googleads_df[col], errors='coerce')
                    print(f"\n  {col}:")
                    print(f"    - Total: {values.sum():,.2f}")
                    print(f"    - Mean per row: {values.mean():.2f}")
                    print(f"    - Non-zero rows: {(values > 0).sum():,}")
        else:
            print("  ⚠️  No Google Ads data retrieved (may be empty or failed)")
        
        # ========================================================================
        # 3. GA4 DATA
        # ========================================================================
        print_section("3. GA4 (Google Analytics 4) Revenue Data")
        
        ga4_client = get_ga4_client()
        if not ga4_client:
            print("  ⚠️  Cannot fetch GA4 data - client not available")
            ga4_df = pd.DataFrame()
        else:
            print("  Fetching GA4 data (FRESH - no cache)...")
            try:
                ga4_df = fetch_ga4_product_data_standalone(
                    ga4_id=GA4_PROPERTY_ID,
                    client=ga4_client,
                    start_date=START_DATE,
                    end_date=END_DATE,
                    use_cache=False,  # Force fresh fetch to see actual columns
                    client_label=CLIENT_NAME
                )
            except Exception as e:
                print(f"  ❌ Error fetching GA4 data: {e}")
                import traceback
                traceback.print_exc()
                ga4_df = pd.DataFrame()
        
        if ga4_df is not None and not ga4_df.empty:
            # Key columns for GA4
            key_cols = ['Date', 'Product Name', 'GA4 Revenue', 'GA4 Purchases']
            analyze_dataframe(
                ga4_df,
                "GA4 Revenue Data",
                key_columns=key_cols
            )
            
            # Additional GA4-specific analysis
            print_subsection("GA4-Specific Analysis")
            if 'Date' in ga4_df.columns:
                dates = pd.to_datetime(ga4_df['Date'], errors='coerce')
                print(f"  Date Coverage:")
                print(f"    - Total rows: {len(ga4_df):,}")
                print(f"    - Unique dates: {dates.nunique():,}")
                print(f"    - Date range: {dates.min()} to {dates.max()}")
            
            if 'GA4 Revenue' in ga4_df.columns:
                revenue = pd.to_numeric(ga4_df['GA4 Revenue'], errors='coerce')
                print(f"\n  Revenue Statistics:")
                print(f"    - Total Revenue: ${revenue.sum():,.2f}")
                print(f"    - Mean per row: ${revenue.mean():.2f}")
                print(f"    - Non-zero rows: {(revenue > 0).sum():,}")
            
            if 'Product Name' in ga4_df.columns:
                product_name_null = ga4_df['Product Name'].isna().sum()
                product_name_not_null = ga4_df['Product Name'].notna().sum()
                print(f"\n  Product Name Analysis:")
                print(f"    - Rows with Product Name: {product_name_not_null:,}")
                print(f"    - Rows without Product Name (date-only): {product_name_null:,}")
                if product_name_not_null > 0:
                    unique_products = ga4_df['Product Name'].nunique()
                    print(f"    - Unique products: {unique_products:,}")
        else:
            print("  ⚠️  No GA4 data retrieved")
        
        # ========================================================================
        # 4. JOIN COMPATIBILITY ANALYSIS
        # ========================================================================
        print_section("4. Join Compatibility Analysis")
        
        print_subsection("Potential Join Keys")
        
        # GMC join keys
        if gmc_df is not None and not gmc_df.empty:
            print("  GMC Products:")
            if 'title' in gmc_df.columns:
                print(f"    - 'title' column: {gmc_df['title'].notna().sum():,} non-null values")
            if 'offerId' in gmc_df.columns:
                print(f"    - 'offerId' column: {gmc_df['offerId'].notna().sum():,} non-null values")
            if 'id' in gmc_df.columns:
                print(f"    - 'id' column: {gmc_df['id'].notna().sum():,} non-null values")
        
        # Google Ads join keys
        if googleads_df is not None and not googleads_df.empty:
            print("  Google Ads:")
            for col in ['Product Title', 'Product Item ID', 'Product Name']:
                if col in googleads_df.columns:
                    non_empty = (googleads_df[col].astype(str).str.strip() != "").sum()
                    print(f"    - '{col}' column: {non_empty:,} non-empty values")
                    if non_empty == 0:
                        print(f"      ⚠️  All values are empty - cannot join by product")
        
        # GA4 join keys
        if ga4_df is not None and not ga4_df.empty:
            print("  GA4:")
            if 'Product Name' in ga4_df.columns:
                product_name_count = ga4_df['Product Name'].notna().sum()
                print(f"    - 'Product Name' column: {product_name_count:,} non-null values")
                if product_name_count == 0:
                    print(f"      ⚠️  GA4 is DATE-ONLY (no product-level data)")
                    print(f"      ⚠️  Will merge by Date only (revenue distributed across all products)")
            if 'Date' in ga4_df.columns:
                print(f"    - 'Date' column: {ga4_df['Date'].notna().sum():,} non-null values")
        
        # Date overlap analysis
        print_subsection("Date Range Overlap")
        date_ranges = {}
        
        if googleads_df is not None and not googleads_df.empty and 'Date' in googleads_df.columns:
            try:
                ads_dates = pd.to_datetime(googleads_df['Date'], errors='coerce').dt.date.dropna()
                if len(ads_dates) > 0:
                    date_ranges['Google Ads'] = (ads_dates.min(), ads_dates.max())
            except:
                pass
        
        if ga4_df is not None and not ga4_df.empty and 'Date' in ga4_df.columns:
            try:
                ga4_dates = pd.to_datetime(ga4_df['Date'], errors='coerce').dt.date.dropna()
                if len(ga4_dates) > 0:
                    date_ranges['GA4'] = (ga4_dates.min(), ga4_dates.max())
            except:
                pass
        
        if date_ranges:
            print("  Date Ranges:")
            for source, (start, end) in date_ranges.items():
                print(f"    - {source}: {start} to {end}")
            
            # Check overlap
            if len(date_ranges) == 2:
                ads_range = date_ranges.get('Google Ads')
                ga4_range = date_ranges.get('GA4')
                if ads_range and ga4_range:
                    overlap_start = max(ads_range[0], ga4_range[0])
                    overlap_end = min(ads_range[1], ga4_range[1])
                    if overlap_start <= overlap_end:
                        overlap_days = (overlap_end - overlap_start).days + 1
                        print(f"\n  Overlap: {overlap_start} to {overlap_end} ({overlap_days} days)")
                    else:
                        print(f"\n  ⚠️  No date overlap between Google Ads and GA4")
        else:
            print("  ⚠️  Cannot determine date ranges (missing Date columns)")
        
        # ========================================================================
        # SUMMARY
        # ========================================================================
        print_section("Summary")
        
        print("  Dataset Status:")
        print(f"    - GMC Products: {'✅ Available' if (gmc_df is not None and not gmc_df.empty) else '❌ Empty/Missing'}")
        print(f"    - Google Ads: {'✅ Available' if (googleads_df is not None and not googleads_df.empty) else '❌ Empty/Missing'}")
        print(f"    - GA4 Data: {'✅ Available' if (ga4_df is not None and not ga4_df.empty) else '❌ Empty/Missing'}")
        
        print(f"\n  📁 EDA results saved to: {output_file}")
        print("\n" + "="*80)
        print("EDA COMPLETE")
        print("="*80)
    except Exception as e:
        print(f"\n❌ Error during EDA: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Close file and restore stdout
        f.close()
        sys.stdout = original_stdout
        print(f"\n✅ EDA results saved to: {output_file}")


if __name__ == "__main__":
    main()
