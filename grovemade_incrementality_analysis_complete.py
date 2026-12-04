"""
Grovemade Complete Incrementality Analysis
Combines GSC and Google Ads data to determine if mobile branded shopping ads are incremental.

This single script:
1. Loads GSC baseline data (already collected)
2. Fetches GSC test period data
3. Fetches Google Ads test period data
4. Compares baseline vs test period
5. Determines incrementality (incremental vs cannibalization)
6. Generates comprehensive report

Run this script AFTER mobile shopping ads have launched.
"""

import os
import pandas as pd
import numpy as np
import yaml
from datetime import datetime, date, timedelta
from pathlib import Path
import sys
import requests
from typing import Dict, List, Optional

# Import GSC functions
from pathlib import Path as PathLib
script_dir = PathLib(__file__).parent
sys.path.insert(0, str(script_dir))

try:
    from gsc_export_grovemade import get_gsc_service, fetch_search_analytics
except ImportError:
    # Fallback if import fails
    def get_gsc_service():
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        # Credentials are read from environment variables — never hardcode secrets here.
        # Set GSC_CLIENT_ID / GSC_CLIENT_SECRET / GSC_REFRESH_TOKEN before running.
        CLIENT_ID = os.getenv('GSC_CLIENT_ID')
        CLIENT_SECRET = os.getenv('GSC_CLIENT_SECRET')
        REFRESH_TOKEN = os.getenv('GSC_REFRESH_TOKEN')
        if not all([CLIENT_ID, CLIENT_SECRET, REFRESH_TOKEN]):
            raise RuntimeError(
                "Missing GSC credentials. Set GSC_CLIENT_ID, GSC_CLIENT_SECRET and "
                "GSC_REFRESH_TOKEN environment variables (or ensure gsc_export_grovemade imports)."
            )
        creds = Credentials(
            None,
            refresh_token=REFRESH_TOKEN,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            scopes=['https://www.googleapis.com/auth/webmasters.readonly']
        )
        return build('searchconsole', 'v1', credentials=creds)
    
    def fetch_search_analytics(service, site_url, start_date, end_date, dimensions=None, row_limit=25000):
        """Fetches search analytics data from GSC API."""
        if dimensions is None:
            dimensions = []
        
        request_body = {
            'startDate': start_date.strftime('%Y-%m-%d'),
            'endDate': end_date.strftime('%Y-%m-%d'),
            'dimensions': dimensions,
            'rowLimit': min(row_limit, 25000),
            'startRow': 0
        }
        
        all_rows = []
        
        try:
            while True:
                response = service.searchanalytics().query(
                    siteUrl=site_url,
                    body=request_body
                ).execute()
                
                if 'rows' not in response:
                    break
                
                rows = response.get('rows', [])
                if not rows:
                    break
                
                for row in rows:
                    row_data = {
                        'clicks': row.get('clicks', 0),
                        'impressions': row.get('impressions', 0),
                        'ctr': row.get('ctr', 0),
                        'position': row.get('position', 0)
                    }
                    
                    keys = row.get('keys', [])
                    for i, dim in enumerate(dimensions):
                        row_data[dim] = keys[i] if i < len(keys) else ''
                    
                    all_rows.append(row_data)
                    
                    if len(all_rows) >= row_limit:
                        break
                
                if len(all_rows) >= row_limit:
                    break
                
                if len(rows) < request_body['rowLimit']:
                    break
                
                request_body['startRow'] += len(rows)
                print(f"  ✓ Fetched {len(all_rows):,} rows so far...")
            
            return pd.DataFrame(all_rows)
        except Exception as e:
            print(f"  ⚠️  Error fetching data: {e}")
            return pd.DataFrame()

# -------------------------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------------------------
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\Grovemade_GSC_Analysis")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

GROVEMADE_GSC_URL = 'https://grovemade.com/'
GROVEMADE_CUSTOMER_ID = "7628371067"

# Google Ads API configuration
CONFIG_PATH = Path(r"C:\Users\User\Documents\GeoStatbidPython\google-ads.yaml")
CREDENTIALS_PATH = Path(r"C:\Users\User\Documents\GeoStatbidPython\credentials.json")
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v21"

# ============================================================================
# DATE CONFIGURATION - INCREMENTALITY ANALYSIS METHODOLOGY
# ============================================================================
# 
# METHODOLOGY EXPLANATION:
# 
# 1. BASELINE PERIOD (Before Ads):
#    - Purpose: Establish organic performance BEFORE ads launched
#    - Duration: Long period (16 months) for statistical significance
#    - Data Source: GSC only (organic search data)
#    - Must end BEFORE test period starts (no overlap!)
# 
# 2. TEST PERIOD (During Ads):
#    - Purpose: Measure performance DURING ads to compare with baseline
#    - Duration: Short period (30 days, or from ads launch to now)
#    - Data Sources: GSC (organic) + Google Ads (paid)
#    - Must start AFTER baseline ends (no overlap!)
# 
# COMPARISON:
#    - Baseline organic clicks/day vs Test period organic clicks/day
#    - Baseline organic clicks/day vs Test period total clicks/day (organic + paid)
#    - If organic drops >20%: CANNIBALIZATION
#    - If organic stays same/increases: INCREMENTAL
# 
# ============================================================================

# IMPORTANT: Update TEST_PERIOD_START when mobile shopping ads launched
# These dates MUST match for both GSC and Google Ads in test period
TEST_PERIOD_END = datetime.now().date()
TEST_PERIOD_START = TEST_PERIOD_END - timedelta(days=30)  # Last 30 days - UPDATE when ads launch!

# Baseline period (from previous analysis)
# CRITICAL: Baseline must end BEFORE test period starts (no overlap!)
# The baseline data file may contain dates up to today, but we'll filter it
# 
# OPTION 1: Long baseline (16 months) - More reliable, accounts for seasonality
# BASELINE_START = datetime.now().date() - timedelta(days=480)  # ~16 months ago
# 
# OPTION 2: Shorter baseline (3 months) - More recent, closer to test period length
# BASELINE_START = TEST_PERIOD_START - timedelta(days=90)  # 3 months before test period
# 
# OPTION 3: Same length as test period (30 days) - Most balanced comparison
# BASELINE_START = TEST_PERIOD_START - timedelta(days=30)  # 30 days before test period
# 
# CURRENT: Using 3 months baseline (more balanced with 30-day test period)
BASELINE_START = TEST_PERIOD_START - timedelta(days=90)  # 3 months before test period
BASELINE_END = TEST_PERIOD_START - timedelta(days=1)  # End 1 day before test period starts

# -------------------------------------------------------------------------
# GOOGLE ADS API FUNCTIONS
# -------------------------------------------------------------------------
def get_access_token(config: Dict[str, str]) -> Optional[str]:
    """Get OAuth2 access token from refresh token."""
    try:
        token_url = "https://oauth2.googleapis.com/token"
        data = {
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "refresh_token": config["refresh_token"],
            "grant_type": "refresh_token"
        }
        response = requests.post(token_url, data=data, timeout=30)
        response.raise_for_status()
        return response.json()["access_token"]
    except Exception as e:
        print(f"  ⚠️  Error getting access token: {e}")
        return None

def google_ads_request(
    endpoint: str,
    access_token: str,
    developer_token: str,
    login_customer_id: Optional[str],
    payload: Dict,
    timeout: int = 1800
) -> Dict:
    """Make request to Google Ads API."""
    url = f"{GOOGLE_ADS_BASE}/{endpoint}"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": developer_token,
        "Content-Type": "application/json"
    }
    if login_customer_id:
        headers["login-customer-id"] = login_customer_id
    
    response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    response.raise_for_status()
    return response.json()

def fetch_google_ads_mobile_shopping_campaign(
    customer_id: str,
    start_date: date,
    end_date: date,
    campaign_name_filter: Optional[str] = None
) -> pd.DataFrame:
    """Fetch Google Ads data for mobile shopping campaigns."""
    # Load config
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return pd.DataFrame()
    
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    
    if not config or 'refresh_token' not in config:
        print("❌ Invalid config file")
        return pd.DataFrame()
    
    # Get access token
    access_token = get_access_token(config)
    if not access_token:
        return pd.DataFrame()
    
    # Build query
    query = f"""
        SELECT
          campaign.name,
          campaign.id,
          segments.date,
          segments.device,
          segments.product_title,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM shopping_performance_view
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND segments.device = 'MOBILE'
    """
    
    if campaign_name_filter:
        query += f"          AND campaign.name LIKE '%{campaign_name_filter}%'\n"
    
    query += "        ORDER BY segments.date, campaign.name\n"
    
    # Fetch data
    rows: List[Dict] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching Google Ads mobile shopping campaign data...")
    print(f"  Date Range: {start_date} to {end_date}")
    if campaign_name_filter:
        print(f"  Campaign Filter: {campaign_name_filter}")
    else:
        print(f"  Campaign Filter: ALL mobile shopping campaigns")
    print()
    
    import time
    max_retries = 5
    retry_delay = 2
    
    while True:
        payload: Dict = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        retry_count = 0
        data = None
        
        while retry_count < max_retries:
            try:
                data = google_ads_request(
                    f"customers/{customer_path}/googleAds:search",
                    access_token,
                    config["developer_token"],
                    config.get("login_customer_id"),
                    payload,
                )
                break
            except (requests.exceptions.ReadTimeout, requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                if retry_count < max_retries - 1:
                    retry_count += 1
                    wait_time = retry_delay * (2 ** (retry_count - 1))
                    print(f"    ⚠️  {type(e).__name__}, retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"    ⚠️  Error: {e}")
                    break
            except requests.exceptions.HTTPError as e:
                status_code = None
                if hasattr(e, 'response') and e.response is not None:
                    status_code = e.response.status_code
                
                if status_code in [500, 503, 429] and retry_count < max_retries - 1:
                    retry_count += 1
                    wait_time = retry_delay * (2 ** (retry_count - 1))
                    print(f"    ⚠️  HTTP {status_code}, retrying in {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"    ⚠️  HTTP Error {status_code}: {e}")
                    break
            except Exception as e:
                print(f"    ⚠️  Error: {e}")
                break
        
        if not data:
            break
        
        # Process results
        if 'results' in data:
            for row in data['results']:
                campaign = row.get('campaign', {})
                segments = row.get('segments', {})
                metrics = row.get('metrics', {})
                
                # Safely convert metrics
                cost_micros = metrics.get('costMicros', 0)
                if isinstance(cost_micros, str):
                    cost_micros = float(cost_micros) if cost_micros else 0
                else:
                    cost_micros = float(cost_micros) if cost_micros else 0
                
                avg_cpc = metrics.get('averageCpc', {})
                avg_cpc_micros = 0
                if avg_cpc and isinstance(avg_cpc, dict):
                    avg_cpc_micros = avg_cpc.get('micros', 0)
                    if isinstance(avg_cpc_micros, str):
                        avg_cpc_micros = float(avg_cpc_micros) if avg_cpc_micros else 0
                    else:
                        avg_cpc_micros = float(avg_cpc_micros) if avg_cpc_micros else 0
                
                ctr_value = metrics.get('ctr', 0)
                if isinstance(ctr_value, str):
                    ctr_value = float(ctr_value) if ctr_value else 0
                else:
                    ctr_value = float(ctr_value) if ctr_value else 0
                
                rows.append({
                    'Campaign Name': campaign.get('name', ''),
                    'Campaign ID': str(campaign.get('id', '')),
                    'Date': segments.get('date', ''),
                    'Device': segments.get('device', ''),
                    'Product Title': segments.get('productTitle', ''),
                    'Clicks': int(metrics.get('clicks', 0)) if metrics.get('clicks') else 0,
                    'Impressions': int(metrics.get('impressions', 0)) if metrics.get('impressions') else 0,
                    'Cost (USD)': cost_micros / 1_000_000,
                    'Conversions': float(metrics.get('conversions', 0)) if metrics.get('conversions') else 0,
                    'Conversion Value (USD)': float(metrics.get('conversionsValue', 0)) if metrics.get('conversionsValue') else 0,
                    'CTR (%)': ctr_value * 100,
                    'Avg CPC (USD)': avg_cpc_micros / 1_000_000
                })
            
            print(f"    ✓ Fetched {len(rows):,} rows so far...")
        
        if 'nextPageToken' in data:
            page_token = data['nextPageToken']
        else:
            break
    
    df = pd.DataFrame(rows)
    
    if not df.empty:
        df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
        print(f"\n  ✅ Retrieved {len(df):,} rows")
        print(f"     Unique campaigns: {df['Campaign Name'].nunique()}")
        print(f"     Date range: {df['Date'].min().date()} to {df['Date'].max().date()}")
        print(f"     Total clicks: {df['Clicks'].sum():,}")
        print(f"     Total cost: ${df['Cost (USD)'].sum():,.2f}")
        print(f"     Total conversions: {df['Conversions'].sum():,.2f}")
        print(f"     Total revenue: ${df['Conversion Value (USD)'].sum():,.2f}")
    
    return df

def fetch_google_ads_search_terms(
    customer_id: str,
    start_date: date,
    end_date: date,
    campaign_name_filter: Optional[str] = None,
    min_impressions: int = 1,
) -> pd.DataFrame:
    """Fetch search terms that triggered ads for a campaign (mobile only)."""
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return pd.DataFrame()

    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)

    if not config or 'refresh_token' not in config:
        print("❌ Invalid config file")
        return pd.DataFrame()

    access_token = get_access_token(config)
    if not access_token:
        return pd.DataFrame()

    query = f"""
        SELECT
          search_term_view.search_term,
          campaign.name,
          segments.date,
          segments.device,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value
        FROM search_term_view
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND segments.device = 'MOBILE'
    """
    if campaign_name_filter:
        query += f"          AND campaign.name LIKE '%{campaign_name_filter}%'\n"
    query += "        ORDER BY segments.date, search_term_view.search_term\n"

    rows: List[Dict] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")

    print(f"  Fetching Google Ads search terms...")
    print(f"  Date Range: {start_date} to {end_date}")
    if campaign_name_filter:
        print(f"  Campaign Filter: {campaign_name_filter}")

    while True:
        payload: Dict = {"query": query}
        if page_token:
            payload["pageToken"] = page_token

        try:
            data = google_ads_request(
                f"customers/{customer_path}/googleAds:search",
                access_token,
                config["developer_token"],
                config.get("login_customer_id"),
                payload,
            )
        except Exception as e:
            print(f"    ⚠️  Error: {e}")
            break

        if not data:
            break

        for row in data.get('results', []):
            stv = row.get('searchTermView', row.get('search_term_view', {}))
            campaign = row.get('campaign', {})
            segments = row.get('segments', {})
            metrics = row.get('metrics', {})

            cost_micros = metrics.get('costMicros', 0)
            if isinstance(cost_micros, str):
                cost_micros = float(cost_micros) if cost_micros else 0
            else:
                cost_micros = float(cost_micros) if cost_micros else 0

            rows.append({
                'Search Term': stv.get('searchTerm', stv.get('search_term', '')),
                'Campaign Name': campaign.get('name', ''),
                'Date': segments.get('date', ''),
                'Device': segments.get('device', ''),
                'Clicks': int(metrics.get('clicks', 0)) if metrics.get('clicks') else 0,
                'Impressions': int(metrics.get('impressions', 0)) if metrics.get('impressions') else 0,
                'Cost (USD)': cost_micros / 1_000_000,
                'Conversions': float(metrics.get('conversions', 0)) if metrics.get('conversions') else 0,
                'Conversion Value (USD)': float(metrics.get('conversionsValue', 0)) if metrics.get('conversionsValue') else 0,
            })

        if rows:
            print(f"    ✓ Fetched {len(rows):,} rows so far...")

        page_token = data.get('nextPageToken')
        if not page_token:
            break

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
    if min_impressions > 0:
        df = df[df['Impressions'] >= min_impressions].copy()

    print(f"\n  ✅ Retrieved {len(df):,} search-term rows")
    print(f"     Unique search terms: {df['Search Term'].nunique():,}")
    print(f"     Total clicks: {df['Clicks'].sum():,}")
    print(f"     Total impressions: {df['Impressions'].sum():,}")
    return df

# -------------------------------------------------------------------------
# GSC FUNCTIONS
# -------------------------------------------------------------------------
def find_baseline_data():
    """Finds the baseline incrementality data file."""
    baseline_files = list(OUTPUT_DIR.glob("Grovemade_GSC_Mobile_Branded_Product_Queries_*.xlsx"))
    if not baseline_files:
        return None
    return max(baseline_files, key=lambda f: f.stat().st_mtime)

def load_baseline_query_list():
    """
    Loads the baseline query list from the latest baseline forecast Excel file.
    This ensures we ONLY track the baseline queries during the test period.
    
    Returns:
        Set of baseline queries (or None if file not found)
    """
    # Look for the latest baseline forecast file
    forecast_files = list(OUTPUT_DIR.glob("Grovemade_Baseline_Forecast_Data_*.xlsx"))
    
    if not forecast_files:
        print("⚠️  WARNING: No baseline forecast file found.")
        print("   Will use generic branded + product query filter (may include new queries)")
        return None
    
    # Get the latest file
    latest_file = max(forecast_files, key=lambda p: p.stat().st_mtime)
    
    try:
        # Try to load the Baseline_Query_List sheet
        query_df = pd.read_excel(latest_file, sheet_name='Baseline_Query_List', engine='openpyxl')
        
        if 'Query' in query_df.columns:
            baseline_queries = set(query_df['Query'].str.strip().str.lower())
            print(f"✅ Loaded baseline query list from: {latest_file.name}")
            print(f"   Baseline queries: {len(baseline_queries):,}")
            return baseline_queries
        else:
            print("⚠️  WARNING: Baseline_Query_List sheet found but 'Query' column missing")
            return None
    except Exception as e:
        print(f"⚠️  WARNING: Could not load baseline query list: {e}")
        print("   Will use generic branded + product query filter (may include new queries)")
        return None

def fetch_baseline_data(service):
    """Fetches GSC mobile branded + product query data for baseline period."""
    print(f"\nFetching GSC BASELINE data...")
    print(f"  Date Range: {BASELINE_START} to {BASELINE_END}")
    print(f"  Device: Mobile only")
    print(f"  Query Type: Branded + Product queries\n")
    
    # Fetch Query + Device + Date data
    df = fetch_search_analytics(
        service, GROVEMADE_GSC_URL, BASELINE_START, BASELINE_END,
        dimensions=['query', 'device', 'date'], row_limit=25000
    )
    
    if df.empty:
        return pd.DataFrame()
    
    # Filter for mobile only
    if 'device' in df.columns:
        df = df[df['device'] == 'MOBILE'].copy()
    
    # Filter for branded + product queries
    if 'query' in df.columns:
        branded_product_mask = (
            df['query'].str.lower().str.contains('grovemade', case=False, na=False) &
            (df['query'].str.lower().str.strip() != 'grovemade') &
            (df['query'].str.lower().str.strip() != 'grovemade.com')
        )
        df = df[branded_product_mask].copy()
    
    # Convert date to datetime
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.sort_values(['query', 'date'])
    
    return df

def fetch_gsc_test_period_data(service, baseline_query_list=None):
    """
    Fetches GSC mobile branded + product query data for test period.
    
    IMPORTANT: If baseline_query_list is provided, ONLY queries from that list
    will be included. This ensures we only track the baseline query set during
    the test period (no new queries).
    
    Args:
        service: GSC API service
        baseline_query_list: Set of baseline queries to filter by (optional)
    
    Returns:
        DataFrame with filtered test period data
    """
    print(f"\nFetching GSC TEST PERIOD data...")
    print(f"  Date Range: {TEST_PERIOD_START} to {TEST_PERIOD_END}")
    print(f"  Device: Mobile only")
    
    if baseline_query_list:
        print(f"  Query Filter: ONLY baseline queries ({len(baseline_query_list):,} queries)")
        print(f"  ⚠️  New queries during test will be EXCLUDED\n")
    else:
        print(f"  Query Type: Branded + Product queries (generic filter)")
        print(f"  ⚠️  May include new queries not in baseline\n")
    
    # Fetch Query + Device + Date data
    df = fetch_search_analytics(
        service, GROVEMADE_GSC_URL, TEST_PERIOD_START, TEST_PERIOD_END,
        dimensions=['query', 'device', 'date'], row_limit=25000
    )
    
    if df.empty:
        return pd.DataFrame()
    
    # Filter for mobile only
    if 'device' in df.columns:
        df = df[df['device'] == 'MOBILE'].copy()
    
    # Filter queries
    if 'query' in df.columns:
        if baseline_query_list:
            # CRITICAL: Only include queries from baseline list
            # Normalize queries for comparison (lowercase, strip whitespace)
            df['query_normalized'] = df['query'].str.strip().str.lower()
            baseline_query_set = {q.strip().lower() for q in baseline_query_list}
            
            # Filter to only baseline queries
            df = df[df['query_normalized'].isin(baseline_query_set)].copy()
            
            # Drop the normalized column
            df = df.drop(columns=['query_normalized'])
            
            print(f"  ✅ Filtered to baseline queries only")
            if len(df) > 0:
                unique_queries = df['query'].nunique()
                print(f"  ✅ Test period queries matching baseline: {unique_queries:,}")
        else:
            # Fallback: Generic branded + product filter
            branded_product_mask = (
                df['query'].str.lower().str.contains('grovemade', case=False, na=False) &
                (df['query'].str.lower().str.strip() != 'grovemade') &
                (df['query'].str.lower().str.strip() != 'grovemade.com')
            )
            df = df[branded_product_mask].copy()
            print(f"  ⚠️  Using generic filter (may include new queries)")
    
    # Convert date to datetime
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.sort_values(['query', 'date'])
    
    return df

# -------------------------------------------------------------------------
# STATISTICAL TESTING FUNCTIONS (FREQUENTIST & BAYESIAN)
# -------------------------------------------------------------------------

def perform_frequentist_test(baseline_daily_clicks, test_daily_clicks, baseline_days, test_days, alpha=0.05):
    """
    Perform frequentist statistical test (two-sample t-test) to determine if change is statistically significant.
    
    Args:
        baseline_daily_clicks: Daily average clicks in baseline period
        test_daily_clicks: Daily average clicks in test period
        baseline_days: Number of days in baseline period
        test_days: Number of days in test period
        alpha: Significance level (default 0.05)
    
    Returns:
        Dict with test results: p_value, is_significant, confidence_interval, test_statistic
    """
    try:
        from scipy import stats
        has_scipy = True
    except ImportError:
        has_scipy = False
        print("  ⚠️  SciPy not available - using approximate Z-test")
    
    # Calculate daily click arrays (simulate from means for t-test)
    # We use the daily averages as point estimates and estimate variance from the data
    # For proper t-test, we'd need actual daily data, but we can approximate
    
    # Estimate standard deviation from daily averages (conservative estimate)
    # Assume coefficient of variation of 0.3 (30% daily variation)
    baseline_std = baseline_daily_clicks * 0.3 if baseline_daily_clicks > 0 else 1.0
    test_std = test_daily_clicks * 0.3 if test_daily_clicks > 0 else 1.0
    
    if has_scipy:
        # Two-sample t-test (Welch's t-test for unequal variances)
        t_stat, p_value = stats.ttest_ind_from_stats(
            mean1=baseline_daily_clicks,
            std1=baseline_std,
            nobs1=baseline_days,
            mean2=test_daily_clicks,
            std2=test_std,
            nobs2=test_days,
            equal_var=False  # Welch's t-test
        )
        
        # Calculate confidence interval for difference
        se_diff = np.sqrt((baseline_std**2 / baseline_days) + (test_std**2 / test_days))
        df = min(baseline_days - 1, test_days - 1)  # Conservative degrees of freedom
        t_critical = stats.t.ppf(1 - alpha/2, df)
        diff = test_daily_clicks - baseline_daily_clicks
        ci_lower = diff - t_critical * se_diff
        ci_upper = diff + t_critical * se_diff
        
        is_significant = p_value < alpha
        
        return {
            'method': 'Frequentist (Welch\'s t-test)',
            'p_value': p_value,
            'is_significant': is_significant,
            'test_statistic': t_stat,
            'confidence_interval': (ci_lower, ci_upper),
            'confidence_level': (1 - alpha) * 100,
            'alpha': alpha,
            'mean_difference': diff,
            'standard_error': se_diff
        }
    else:
        # Fallback: Z-test approximation
        se_diff = np.sqrt((baseline_std**2 / baseline_days) + (test_std**2 / test_days))
        z_stat = (test_daily_clicks - baseline_daily_clicks) / se_diff if se_diff > 0 else 0
        p_value = 2 * (1 - stats.norm.cdf(abs(z_stat))) if has_scipy else 0.05  # Approximate
        is_significant = abs(z_stat) > 1.96  # 95% confidence
        
        diff = test_daily_clicks - baseline_daily_clicks
        ci_lower = diff - 1.96 * se_diff
        ci_upper = diff + 1.96 * se_diff
        
        return {
            'method': 'Frequentist (Z-test approximation)',
            'p_value': p_value,
            'is_significant': is_significant,
            'test_statistic': z_stat,
            'confidence_interval': (ci_lower, ci_upper),
            'confidence_level': 95.0,
            'alpha': 0.05,
            'mean_difference': diff,
            'standard_error': se_diff
        }

def perform_bayesian_analysis(baseline_daily_clicks, test_daily_clicks, baseline_days, test_days):
    """
    Perform Bayesian analysis to calculate posterior probability of incrementality.
    
    Uses Beta-Binomial conjugate prior for click rates.
    
    Args:
        baseline_daily_clicks: Daily average clicks in baseline period
        test_daily_clicks: Daily average clicks in test period
        baseline_days: Number of days in baseline period
        test_days: Number of days in test period
    
    Returns:
        Dict with Bayesian results: posterior_prob_incremental, credible_interval, etc.
    """
    try:
        from scipy import stats
        has_scipy = True
    except ImportError:
        has_scipy = False
        print("  ⚠️  SciPy not available - Bayesian analysis limited")
    
    # Convert daily averages to total clicks (for Beta-Binomial)
    baseline_total_clicks = baseline_daily_clicks * baseline_days
    test_total_clicks = test_daily_clicks * test_days
    
    # Use Beta-Binomial conjugate prior
    # Prior: Beta(alpha=1, beta=1) - uniform prior (non-informative)
    alpha_prior = 1
    beta_prior = 1
    
    # Posterior for baseline: Beta(alpha_prior + baseline_clicks, beta_prior + baseline_impressions - baseline_clicks)
    # For simplicity, assume impressions are proportional to clicks (CTR ~ constant)
    # We'll use clicks as successes and estimate impressions from CTR
    baseline_ctr = 0.05  # Assume 5% CTR (can be calculated from actual data)
    baseline_impressions = baseline_total_clicks / baseline_ctr if baseline_ctr > 0 else baseline_total_clicks * 20
    
    test_ctr = 0.05  # Assume same CTR
    test_impressions = test_total_clicks / test_ctr if test_ctr > 0 else test_total_clicks * 20
    
    # Posterior parameters
    alpha_baseline = alpha_prior + baseline_total_clicks
    beta_baseline = beta_prior + (baseline_impressions - baseline_total_clicks)
    
    alpha_test = alpha_prior + test_total_clicks
    beta_test = beta_prior + (test_impressions - test_total_clicks)
    
    if has_scipy:
        # Sample from posterior distributions
        n_samples = 10000
        baseline_samples = stats.beta.rvs(alpha_baseline, beta_baseline, size=n_samples)
        test_samples = stats.beta.rvs(alpha_test, beta_test, size=n_samples)
        
        # Calculate probability that test > baseline (incremental)
        incremental_samples = test_samples > baseline_samples
        posterior_prob_incremental = incremental_samples.mean()
        
        # Calculate credible interval for difference
        diff_samples = test_samples - baseline_samples
        credible_interval = np.percentile(diff_samples, [2.5, 97.5])
        
        # Calculate probability of significant increase (>10%)
        significant_increase = (test_samples > baseline_samples * 1.1).mean()
        
        # Calculate probability of cannibalization (test < baseline)
        cannibalization_prob = (test_samples < baseline_samples).mean()
        
        return {
            'method': 'Bayesian (Beta-Binomial)',
            'posterior_prob_incremental': posterior_prob_incremental,
            'posterior_prob_cannibalization': cannibalization_prob,
            'posterior_prob_significant_increase': significant_increase,
            'credible_interval': credible_interval,
            'credible_level': 95.0,
            'mean_difference': diff_samples.mean(),
            'median_difference': np.median(diff_samples)
        }
    else:
        # Fallback: Use normal approximation
        baseline_mean = alpha_baseline / (alpha_baseline + beta_baseline)
        test_mean = alpha_test / (alpha_test + beta_test)
        
        baseline_var = (alpha_baseline * beta_baseline) / ((alpha_baseline + beta_baseline)**2 * (alpha_baseline + beta_baseline + 1))
        test_var = (alpha_test * beta_test) / ((alpha_test + beta_test)**2 * (alpha_test + beta_test + 1))
        
        diff_mean = test_mean - baseline_mean
        diff_std = np.sqrt(baseline_var + test_var)
        
        # Approximate probability that test > baseline
        if has_scipy:
            posterior_prob_incremental = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
        else:
            # Fallback: Use z-score approximation
            z_score = diff_mean / diff_std if diff_std > 0 else 0
            # Approximate using standard normal CDF (68% within 1 std, 95% within 2 std)
            if z_score > 2:
                posterior_prob_incremental = 0.95
            elif z_score > 1:
                posterior_prob_incremental = 0.84
            elif z_score > 0:
                posterior_prob_incremental = 0.5 + (z_score * 0.17)  # Linear interpolation
            else:
                posterior_prob_incremental = 0.5 - (abs(z_score) * 0.17)
        
        return {
            'method': 'Bayesian (Normal approximation)',
            'posterior_prob_incremental': posterior_prob_incremental,
            'posterior_prob_cannibalization': 1 - posterior_prob_incremental,
            'credible_interval': (diff_mean - 1.96*diff_std, diff_mean + 1.96*diff_std),
            'credible_level': 95.0,
            'mean_difference': diff_mean
        }

def make_stop_fast_decision(baseline_df, gsc_test_df, statistical_test_results, method='frequentist', alpha=0.05, min_days=7):
    """
    Make stop-fast decision based on statistical testing.
    
    Uses either frequentist (p-value) or Bayesian (posterior probability) methods.
    
    Args:
        baseline_df: Baseline period data
        gsc_test_df: Test period GSC data
        statistical_test_results: Results from perform_frequentist_test or perform_bayesian_analysis
        method: 'frequentist' or 'bayesian'
        alpha: Significance level for frequentist (default 0.05)
        min_days: Minimum days before making stop-fast decision (default 7)
    
    Returns:
        Dict with decision: should_stop, decision_reason, confidence_level
    """
    test_days = (gsc_test_df['date'].max() - gsc_test_df['date'].min()).days + 1 if not gsc_test_df.empty else 0
    
    if test_days < min_days:
        return {
            'should_stop': False,
            'decision': 'CONTINUE',
            'reason': f'Test period too short ({test_days} days < {min_days} days minimum)',
            'confidence': 'LOW',
            'method': method
        }
    
    if method == 'frequentist':
        p_value = statistical_test_results.get('p_value', 1.0)
        is_significant = statistical_test_results.get('is_significant', False)
        mean_difference = statistical_test_results.get('mean_difference', 0)
        ci_lower, ci_upper = statistical_test_results.get('confidence_interval', (0, 0))
        
        # Decision logic:
        # STOP if: Significant decrease (p < alpha) AND mean difference is negative AND CI doesn't include 0
        # CONTINUE if: Not significant OR positive change
        
        if is_significant and mean_difference < 0 and ci_upper < 0:
            # Statistically significant decrease (cannibalization)
            return {
                'should_stop': True,
                'decision': 'STOP',
                'reason': f'Statistically significant decrease detected (p={p_value:.4f}, mean diff={mean_difference:.2f})',
                'confidence': 'HIGH' if p_value < 0.01 else 'MEDIUM',
                'p_value': p_value,
                'method': method
            }
        elif is_significant and mean_difference > 0 and ci_lower > 0:
            # Statistically significant increase (incremental)
            return {
                'should_stop': False,
                'decision': 'CONTINUE',
                'reason': f'Statistically significant increase detected (p={p_value:.4f}, mean diff={mean_difference:.2f})',
                'confidence': 'HIGH' if p_value < 0.01 else 'MEDIUM',
                'p_value': p_value,
                'method': method
            }
        else:
            # Not statistically significant
            return {
                'should_stop': False,
                'decision': 'CONTINUE',
                'reason': f'Change not statistically significant (p={p_value:.4f}) - need more data',
                'confidence': 'LOW',
                'p_value': p_value,
                'method': method
            }
    
    elif method == 'bayesian':
        prob_incremental = statistical_test_results.get('posterior_prob_incremental', 0.5)
        prob_cannibalization = statistical_test_results.get('posterior_prob_cannibalization', 0.5)
        
        # Decision logic:
        # STOP if: High probability of cannibalization (>80%)
        # CONTINUE if: High probability of incrementality (>80%)
        # UNCERTAIN if: Probabilities are close (40-60%)
        
        if prob_cannibalization > 0.8:
            return {
                'should_stop': True,
                'decision': 'STOP',
                'reason': f'High posterior probability of cannibalization ({prob_cannibalization:.1%})',
                'confidence': 'HIGH' if prob_cannibalization > 0.9 else 'MEDIUM',
                'posterior_prob_cannibalization': prob_cannibalization,
                'method': method
            }
        elif prob_incremental > 0.8:
            return {
                'should_stop': False,
                'decision': 'CONTINUE',
                'reason': f'High posterior probability of incrementality ({prob_incremental:.1%})',
                'confidence': 'HIGH' if prob_incremental > 0.9 else 'MEDIUM',
                'posterior_prob_incremental': prob_incremental,
                'method': method
            }
        else:
            return {
                'should_stop': False,
                'decision': 'CONTINUE (UNCERTAIN)',
                'reason': f'Uncertain outcome (incremental: {prob_incremental:.1%}, cannibalization: {prob_cannibalization:.1%}) - need more data',
                'confidence': 'LOW',
                'posterior_prob_incremental': prob_incremental,
                'posterior_prob_cannibalization': prob_cannibalization,
                'method': method
            }
    
    else:
        return {
            'should_stop': False,
            'decision': 'CONTINUE',
            'reason': f'Unknown method: {method}',
            'confidence': 'LOW',
            'method': method
        }

# -------------------------------------------------------------------------
# ANALYSIS FUNCTIONS
# -------------------------------------------------------------------------
def compare_baseline_vs_test(baseline_df, gsc_test_df, googleads_test_df):
    """Compares baseline vs test period to determine incrementality."""
    
    print("\n" + "=" * 80)
    print("COMPARING BASELINE VS TEST PERIOD")
    print("=" * 80)
    
    # GSC Baseline
    baseline_clicks = baseline_df['clicks'].sum()
    baseline_impressions = baseline_df['impressions'].sum()
    baseline_ctr = (baseline_clicks / baseline_impressions * 100) if baseline_impressions > 0 else 0
    baseline_avg_position = baseline_df['position'].mean()
    baseline_days = (baseline_df['date'].max() - baseline_df['date'].min()).days + 1
    
    # GSC Test Period
    gsc_test_clicks = gsc_test_df['clicks'].sum()
    gsc_test_impressions = gsc_test_df['impressions'].sum()
    gsc_test_ctr = (gsc_test_clicks / gsc_test_impressions * 100) if gsc_test_impressions > 0 else 0
    gsc_test_avg_position = gsc_test_df['position'].mean()
    gsc_test_days = (gsc_test_df['date'].max() - gsc_test_df['date'].min()).days + 1
    
    # Google Ads Test Period
    googleads_test_clicks = googleads_test_df['Clicks'].sum() if not googleads_test_df.empty else 0
    googleads_test_cost = googleads_test_df['Cost (USD)'].sum() if not googleads_test_df.empty else 0
    googleads_test_conversions = googleads_test_df['Conversions'].sum() if not googleads_test_df.empty else 0
    googleads_test_revenue = googleads_test_df['Conversion Value (USD)'].sum() if not googleads_test_df.empty else 0
    
    # Normalize to daily averages
    baseline_daily_clicks = baseline_clicks / baseline_days
    gsc_test_daily_clicks = gsc_test_clicks / gsc_test_days
    googleads_test_daily_clicks = googleads_test_clicks / gsc_test_days if gsc_test_days > 0 else 0
    
    # Calculate total test period (organic + paid)
    total_test_daily_clicks = gsc_test_daily_clicks + googleads_test_daily_clicks
    
    # Calculate change
    organic_click_change = gsc_test_daily_clicks - baseline_daily_clicks
    organic_click_change_pct = (organic_click_change / baseline_daily_clicks * 100) if baseline_daily_clicks > 0 else 0
    
    total_click_change = total_test_daily_clicks - baseline_daily_clicks
    total_click_change_pct = (total_click_change / baseline_daily_clicks * 100) if baseline_daily_clicks > 0 else 0
    
    print(f"\nBASELINE PERIOD ({baseline_days} days):")
    print(f"  GSC Organic Clicks: {baseline_clicks:,}")
    print(f"  Daily Average: {baseline_daily_clicks:.1f} clicks/day")
    print(f"  Average CTR: {baseline_ctr:.2f}%")
    print(f"  Average Position: {baseline_avg_position:.2f}")
    
    print(f"\nTEST PERIOD ({gsc_test_days} days):")
    print(f"  GSC Organic Clicks: {gsc_test_clicks:,}")
    print(f"  Daily Average: {gsc_test_daily_clicks:.1f} clicks/day")
    print(f"  Change: {organic_click_change:+.1f} ({organic_click_change_pct:+.1f}%)")
    
    if not googleads_test_df.empty:
        print(f"\n  Google Ads Paid Clicks: {googleads_test_clicks:,}")
        print(f"  Daily Average: {googleads_test_daily_clicks:.1f} clicks/day")
        print(f"  Total Cost: ${googleads_test_cost:,.2f}")
        print(f"  Total Conversions: {googleads_test_conversions:,.2f}")
        print(f"  Total Revenue: ${googleads_test_revenue:,.2f}")
        
        print(f"\n  TOTAL (Organic + Paid): {gsc_test_clicks + googleads_test_clicks:,}")
        print(f"  Daily Average: {total_test_daily_clicks:.1f} clicks/day")
        print(f"  Change vs Baseline: {total_click_change:+.1f} ({total_click_change_pct:+.1f}%)")

    # ------------------------------------------------------------------
    # SEASONALITY CHECK: compare test organic to the RECENT run-rate
    # (same-length window immediately before the test), not only the full
    # baseline average. A full baseline that reaches back into a seasonal
    # spike can manufacture an apparent "decline" that is really pre-launch
    # normalization. This surfaces that artifact so the verdict isn't fooled.
    # ------------------------------------------------------------------
    recent_daily_clicks = None
    recent_change_pct = None
    # Cap the recent window at 30 days so it captures the immediate pre-launch run-rate
    # and does NOT reach back into an earlier seasonal spike (which would reintroduce the
    # very artifact this check exists to catch). Short tests just use their own length.
    recent_window_days = min(30, gsc_test_days)
    recent_start = pd.Timestamp(TEST_PERIOD_START) - pd.Timedelta(days=recent_window_days)
    recent_df = baseline_df[baseline_df['date'] >= recent_start]
    if not recent_df.empty:
        recent_days = (recent_df['date'].max() - recent_df['date'].min()).days + 1
        recent_daily_clicks = recent_df['clicks'].sum() / recent_days
        recent_change_pct = ((gsc_test_daily_clicks - recent_daily_clicks) / recent_daily_clicks * 100) if recent_daily_clicks > 0 else 0
        print(f"\nRECENT RUN-RATE (last {recent_days} days before test — seasonality check):")
        print(f"  Daily Average: {recent_daily_clicks:.1f} clicks/day")
        print(f"  Test vs recent run-rate: {gsc_test_daily_clicks - recent_daily_clicks:+.1f} ({recent_change_pct:+.1f}%)")
        if organic_click_change_pct < -5 and recent_change_pct > -5:
            print(f"  ⚠️  SEASONAL ARTIFACT: organic is down vs the full baseline but FLAT vs the recent")
            print(f"     run-rate — the full-baseline 'decline' reflects pre-launch normalization, not ad")
            print(f"     cannibalization. Treat the run-rate comparison as the primary counterfactual.")

    # Perform statistical testing (FREQUENTIST & BAYESIAN)
    print(f"\n" + "=" * 80)
    print("STATISTICAL TESTING (FREQUENTIST & BAYESIAN)")
    print("=" * 80)
    
    # Frequentist test (t-test)
    frequentist_results = perform_frequentist_test(
        baseline_daily_clicks, gsc_test_daily_clicks, baseline_days, gsc_test_days, alpha=0.05
    )
    
    print(f"\nFREQUENTIST TEST ({frequentist_results['method']}):")
    print(f"  P-value: {frequentist_results['p_value']:.4f}")
    print(f"  Statistically Significant: {'Yes' if frequentist_results['is_significant'] else 'No'} (α=0.05)")
    print(f"  Mean Difference: {frequentist_results['mean_difference']:+.2f} clicks/day")
    print(f"  {frequentist_results['confidence_level']:.0f}% Confidence Interval: [{frequentist_results['confidence_interval'][0]:+.2f}, {frequentist_results['confidence_interval'][1]:+.2f}]")
    
    # Bayesian analysis
    bayesian_results = perform_bayesian_analysis(
        baseline_daily_clicks, gsc_test_daily_clicks, baseline_days, gsc_test_days
    )
    
    print(f"\nBAYESIAN ANALYSIS ({bayesian_results['method']}):")
    print(f"  Posterior Probability (Incremental): {bayesian_results['posterior_prob_incremental']:.1%}")
    print(f"  Posterior Probability (Cannibalization): {bayesian_results['posterior_prob_cannibalization']:.1%}")
    if 'posterior_prob_significant_increase' in bayesian_results:
        print(f"  Posterior Probability (>10% Increase): {bayesian_results['posterior_prob_significant_increase']:.1%}")
    print(f"  {bayesian_results['credible_level']:.0f}% Credible Interval: [{bayesian_results['credible_interval'][0]:+.4f}, {bayesian_results['credible_interval'][1]:+.4f}]")
    
    # Make stop-fast decision using both methods
    print(f"\n" + "=" * 80)
    print("STOP-FAST DECISION (STATISTICALLY CONFIDENT)")
    print("=" * 80)
    
    stop_fast_frequentist = make_stop_fast_decision(
        baseline_df, gsc_test_df, frequentist_results, method='frequentist', alpha=0.05, min_days=7
    )
    
    stop_fast_bayesian = make_stop_fast_decision(
        baseline_df, gsc_test_df, bayesian_results, method='bayesian', min_days=7
    )
    
    print(f"\nFREQUENTIST DECISION:")
    print(f"  Decision: {stop_fast_frequentist['decision']}")
    print(f"  Reason: {stop_fast_frequentist['reason']}")
    print(f"  Confidence: {stop_fast_frequentist['confidence']}")
    
    print(f"\nBAYESIAN DECISION:")
    print(f"  Decision: {stop_fast_bayesian['decision']}")
    print(f"  Reason: {stop_fast_bayesian['reason']}")
    print(f"  Confidence: {stop_fast_bayesian['confidence']}")
    
    # Combined decision (use Bayesian if both agree, otherwise use more conservative)
    if stop_fast_frequentist['decision'] == stop_fast_bayesian['decision']:
        combined_decision = stop_fast_frequentist['decision']
        combined_confidence = 'HIGH' if (stop_fast_frequentist['confidence'] == 'HIGH' and stop_fast_bayesian['confidence'] == 'HIGH') else 'MEDIUM'
        combined_reason = f"Both methods agree: {stop_fast_frequentist['reason']}"
    else:
        # Methods disagree - use more conservative (CONTINUE)
        combined_decision = 'CONTINUE'
        combined_confidence = 'LOW'
        combined_reason = f"Methods disagree - Frequentist: {stop_fast_frequentist['decision']}, Bayesian: {stop_fast_bayesian['decision']}. Need more data."
    
    print(f"\nCOMBINED DECISION:")
    print(f"  Decision: {combined_decision}")
    print(f"  Reason: {combined_reason}")
    print(f"  Confidence: {combined_confidence}")
    
    # Determine incrementality (using statistical results)
    print(f"\n" + "=" * 80)
    print("INCREMENTALITY DETERMINATION (STATISTICALLY-BASED)")
    print("=" * 80)
    
    # Use Bayesian posterior probability as primary indicator
    if bayesian_results['posterior_prob_cannibalization'] > 0.7:
        conclusion = "CANNIBALIZATION (Not Incremental)"
        interpretation = f"Bayesian analysis shows {bayesian_results['posterior_prob_cannibalization']:.1%} probability of cannibalization. Organic clicks likely being replaced by paid."
        recommendation = "Consider pausing or reducing mobile shopping ads."
    elif bayesian_results['posterior_prob_incremental'] > 0.7:
        conclusion = "INCREMENTAL"
        interpretation = f"Bayesian analysis shows {bayesian_results['posterior_prob_incremental']:.1%} probability of incrementality. Ads are capturing new customers."
        recommendation = "Continue mobile shopping ads - they appear to be incremental."
    elif (frequentist_results['is_significant'] and frequentist_results['mean_difference'] < 0
          and recent_change_pct is not None and recent_change_pct > -5):
        # Significant decline vs the full baseline, but organic is flat/up vs the recent
        # run-rate -> the drop is a seasonal/baseline-window artifact, not cannibalization.
        conclusion = "LIKELY INCREMENTAL (seasonally adjusted)"
        interpretation = (f"Organic is down vs the full baseline (p={frequentist_results['p_value']:.4f}) but FLAT vs the "
                          f"recent run-rate ({recent_change_pct:+.1f}%). The full-baseline drop reflects pre-launch seasonal "
                          f"normalization, not cannibalization — paid clicks add on top of a stable organic base.")
        recommendation = "Continue. The apparent decline is a baseline-window/seasonality artifact, not ad-driven."
    elif frequentist_results['is_significant'] and frequentist_results['mean_difference'] < 0:
        conclusion = "LIKELY CANNIBALIZATION"
        interpretation = f"Frequentist test shows statistically significant decrease (p={frequentist_results['p_value']:.4f}), confirmed vs the recent run-rate. Some cannibalization occurring."
        recommendation = "Monitor closely. May need to adjust campaign strategy."
    elif frequentist_results['is_significant'] and frequentist_results['mean_difference'] > 0:
        conclusion = "LIKELY INCREMENTAL"
        interpretation = f"Frequentist test shows statistically significant increase (p={frequentist_results['p_value']:.4f}). Ads may be incremental."
        recommendation = "Continue monitoring. Early signs are positive."
    else:
        conclusion = "UNCERTAIN (Need More Data)"
        interpretation = f"Statistical tests are inconclusive (p={frequentist_results['p_value']:.4f}, Bayesian: {bayesian_results['posterior_prob_incremental']:.1%} incremental). Need more test data."
        recommendation = "Continue test. Collect more data before making final decision."
    
    print(f"\nCONCLUSION: {conclusion}")
    print(f"\nINTERPRETATION:")
    print(f"  {interpretation}")
    print(f"\nRECOMMENDATION:")
    print(f"  {recommendation}")
    
    return {
        'conclusion': conclusion,
        'interpretation': interpretation,
        'recommendation': recommendation,
        'baseline_daily_clicks': baseline_daily_clicks,
        'gsc_test_daily_clicks': gsc_test_daily_clicks,
        'googleads_test_daily_clicks': googleads_test_daily_clicks,
        'total_test_daily_clicks': total_test_daily_clicks,
        'organic_click_change_pct': organic_click_change_pct,
        'total_click_change_pct': total_click_change_pct,
        'googleads_test_cost': googleads_test_cost,
        'googleads_test_conversions': googleads_test_conversions,
        'googleads_test_revenue': googleads_test_revenue,
        # Statistical test results
        'frequentist_results': frequentist_results,
        'bayesian_results': bayesian_results,
        'stop_fast_frequentist': stop_fast_frequentist,
        'stop_fast_bayesian': stop_fast_bayesian,
        'combined_decision': combined_decision,
        'combined_confidence': combined_confidence,
        'combined_reason': combined_reason
    }

def generate_complete_report(baseline_df, gsc_test_df, googleads_test_df, analysis_results):
    """Generates comprehensive incrementality analysis report."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_path = OUTPUT_DIR / f"Grovemade_Complete_Incrementality_Analysis_{timestamp}.txt"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("GROVEMADE - MOBILE BRANDED SHOPPING ADS INCREMENTALITY ANALYSIS\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"\nBASELINE PERIOD: {baseline_df['date'].min().date()} to {baseline_df['date'].max().date()}\n")
        f.write(f"TEST PERIOD: {TEST_PERIOD_START} to {TEST_PERIOD_END}\n")
        f.write(f"⚠️  NOTE: Baseline filtered to exclude test period dates (no overlap)\n")
        f.write(f"Device: Mobile only\n")
        f.write(f"Query Type: Branded + Product queries\n")
        f.write(f"⚠️  IMPORTANT: Test period data filtered to ONLY baseline queries\n")
        f.write(f"   (New queries during test are excluded for controlled comparison)\n\n")
        
        f.write("EXECUTIVE SUMMARY\n")
        f.write("-" * 80 + "\n")
        f.write(f"CONCLUSION: {analysis_results['conclusion']}\n\n")
        f.write(f"INTERPRETATION:\n")
        f.write(f"  {analysis_results['interpretation']}\n\n")
        f.write(f"RECOMMENDATION:\n")
        f.write(f"  {analysis_results['recommendation']}\n\n")
        
        f.write("DETAILED COMPARISON\n")
        f.write("-" * 80 + "\n")
        f.write(f"Baseline Daily Average (Organic): {analysis_results['baseline_daily_clicks']:.1f} clicks/day\n")
        f.write(f"Test Period Daily Average (Organic): {analysis_results['gsc_test_daily_clicks']:.1f} clicks/day\n")
        f.write(f"Test Period Daily Average (Paid): {analysis_results['googleads_test_daily_clicks']:.1f} clicks/day\n")
        f.write(f"Test Period Daily Average (Total): {analysis_results['total_test_daily_clicks']:.1f} clicks/day\n")
        f.write(f"Organic Change: {analysis_results['organic_click_change_pct']:+.1f}%\n")
        f.write(f"Total Change: {analysis_results['total_click_change_pct']:+.1f}%\n\n")
        
        if not googleads_test_df.empty:
            f.write("GOOGLE ADS PERFORMANCE\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Clicks: {googleads_test_df['Clicks'].sum():,}\n")
            f.write(f"Total Cost: ${analysis_results['googleads_test_cost']:,.2f}\n")
            f.write(f"Total Conversions: {analysis_results['googleads_test_conversions']:,.2f}\n")
            f.write(f"Total Revenue: ${analysis_results['googleads_test_revenue']:,.2f}\n")
            if analysis_results['googleads_test_cost'] > 0:
                roi = ((analysis_results['googleads_test_revenue'] - analysis_results['googleads_test_cost']) / analysis_results['googleads_test_cost']) * 100
                f.write(f"ROI: {roi:.1f}%\n")
            f.write("\n")
        
        # Add statistical testing section
        if 'frequentist_results' in analysis_results and 'bayesian_results' in analysis_results:
            f.write("STATISTICAL TESTING (FREQUENTIST & BAYESIAN)\n")
            f.write("-" * 80 + "\n")
            f.write("\nFREQUENTIST TEST:\n")
            freq = analysis_results['frequentist_results']
            f.write(f"  Method: {freq['method']}\n")
            f.write(f"  P-value: {freq['p_value']:.4f}\n")
            f.write(f"  Statistically Significant: {'Yes' if freq['is_significant'] else 'No'} (α={freq['alpha']:.2f})\n")
            f.write(f"  Mean Difference: {freq['mean_difference']:+.2f} clicks/day\n")
            ci = freq['confidence_interval']
            f.write(f"  {freq['confidence_level']:.0f}% Confidence Interval: [{ci[0]:+.2f}, {ci[1]:+.2f}]\n")
            f.write(f"  Test Statistic: {freq['test_statistic']:.4f}\n")
            
            f.write("\nBAYESIAN ANALYSIS:\n")
            bayes = analysis_results['bayesian_results']
            f.write(f"  Method: {bayes['method']}\n")
            f.write(f"  Posterior Probability (Incremental): {bayes['posterior_prob_incremental']:.1%}\n")
            f.write(f"  Posterior Probability (Cannibalization): {bayes['posterior_prob_cannibalization']:.1%}\n")
            if 'posterior_prob_significant_increase' in bayes:
                f.write(f"  Posterior Probability (>10% Increase): {bayes['posterior_prob_significant_increase']:.1%}\n")
            ci_bayes = bayes['credible_interval']
            f.write(f"  {bayes['credible_level']:.0f}% Credible Interval: [{ci_bayes[0]:+.4f}, {ci_bayes[1]:+.4f}]\n")
            f.write("\n")
            
            # Stop-fast decision
            f.write("STOP-FAST DECISION (STATISTICALLY CONFIDENT)\n")
            f.write("-" * 80 + "\n")
            if 'stop_fast_frequentist' in analysis_results:
                sf_freq = analysis_results['stop_fast_frequentist']
                f.write(f"\nFREQUENTIST DECISION:\n")
                f.write(f"  Decision: {sf_freq['decision']}\n")
                f.write(f"  Reason: {sf_freq['reason']}\n")
                f.write(f"  Confidence: {sf_freq['confidence']}\n")
            if 'stop_fast_bayesian' in analysis_results:
                sf_bayes = analysis_results['stop_fast_bayesian']
                f.write(f"\nBAYESIAN DECISION:\n")
                f.write(f"  Decision: {sf_bayes['decision']}\n")
                f.write(f"  Reason: {sf_bayes['reason']}\n")
                f.write(f"  Confidence: {sf_bayes['confidence']}\n")
            if 'combined_decision' in analysis_results:
                f.write(f"\nCOMBINED DECISION:\n")
                f.write(f"  Decision: {analysis_results['combined_decision']}\n")
                f.write(f"  Reason: {analysis_results['combined_reason']}\n")
                f.write(f"  Confidence: {analysis_results['combined_confidence']}\n")
            f.write("\n")
            f.write("METHODOLOGY:\n")
            f.write("  Stop-fast decisions use statistical testing (frequentist p-values or Bayesian posterior probabilities)\n")
            f.write("  to make confident decisions about whether to stop the test early.\n")
            f.write("  - Frequentist: Stop if p < 0.05 AND significant decrease detected\n")
            f.write("  - Bayesian: Stop if posterior probability of cannibalization > 80%\n")
            f.write("  - Minimum test period: 7 days (to ensure statistical power)\n")
            f.write("\n")
        
        f.write("=" * 80 + "\n")
    
    return report_path

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("GROVEMADE - COMPLETE INCREMENTALITY ANALYSIS")
    print("=" * 80)
    print(f"\n⚠️  IMPORTANT: Update TEST_PERIOD_START in script to match when ads launched!")
    print(f"   Current test period: {TEST_PERIOD_START} to {TEST_PERIOD_END}\n")
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # ========================================================================
    # STEP 1: Load or Fetch Baseline Data
    # ========================================================================
    print("=" * 80)
    print("STEP 1: LOADING OR FETCHING BASELINE DATA")
    print("=" * 80)
    
    # Try to find existing baseline file first
    baseline_file = find_baseline_data()
    gsc_service = None  # Initialize for later use
    
    if baseline_file:
        # Load existing baseline file
        print(f"✅ Found existing baseline: {baseline_file.name}")
        baseline_df = pd.read_excel(baseline_file, sheet_name='Mobile_Branded_Product_Queries', engine='openpyxl')
        baseline_df['date'] = pd.to_datetime(baseline_df['date'], errors='coerce')
        
        # CRITICAL: Clamp baseline to the FIXED, defined window [BASELINE_START, BASELINE_END].
        # Previously only the upper bound (< TEST_PERIOD_START) was applied, so baseline_days
        # depended on whichever cached file happened to be newest (90d one run, 63d the next).
        # That shifted the baseline average enough to flip the p-value across 0.05 and the
        # verdict run-to-run. Applying BOTH bounds makes the baseline window deterministic.
        baseline_df = baseline_df[
            (baseline_df['date'] >= pd.Timestamp(BASELINE_START)) &
            (baseline_df['date'] <= pd.Timestamp(BASELINE_END))
        ].copy()

        if baseline_df.empty:
            print("⚠️  Existing baseline file doesn't cover baseline period, fetching new data...")
            baseline_file = None  # Force fetch new data
        else:
            covered_start = baseline_df['date'].min().date()
            if covered_start > BASELINE_START + timedelta(days=3):
                # Cached file starts inside the window -> it can't produce the full fixed
                # baseline. Refetch so every run uses the same [BASELINE_START, BASELINE_END].
                print(f"⚠️  Cached baseline starts {covered_start} but the fixed window opens {BASELINE_START}.")
                print(f"   Refetching to guarantee full, reproducible baseline coverage...")
                baseline_file = None  # Force fetch new data
    
    if not baseline_file:
        # No existing file or file doesn't cover needed period - fetch baseline data
        print("📥 No existing baseline found or insufficient coverage - fetching baseline data...")
        
        gsc_service = get_gsc_service()
        if not gsc_service:
            print("❌ GSC authentication failed - cannot fetch baseline data")
            return
        
        baseline_df = fetch_baseline_data(gsc_service)
        
        if baseline_df.empty:
            print("❌ ERROR: No baseline data retrieved")
            return
        
        # Save baseline data for future use
        baseline_filename = OUTPUT_DIR / f"Grovemade_GSC_Mobile_Branded_Product_Queries_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        with pd.ExcelWriter(baseline_filename, engine='openpyxl') as writer:
            baseline_df.to_excel(writer, sheet_name='Mobile_Branded_Product_Queries', index=False)
        print(f"✅ Baseline data saved: {baseline_filename.name}")
    
    baseline_days = (baseline_df['date'].max() - baseline_df['date'].min()).days + 1
    test_days = (TEST_PERIOD_END - TEST_PERIOD_START).days + 1
    
    print(f"   Baseline rows: {len(baseline_df):,}")
    print(f"   Baseline date range: {baseline_df['date'].min().date()} to {baseline_df['date'].max().date()}")
    print(f"   Baseline duration: {baseline_days} days")
    print(f"   Test period duration: {test_days} days")
    print(f"   Ratio: {baseline_days/test_days:.1f}x longer baseline")
    
    # ========================================================================
    # STEP 1.5: Load Baseline Query List (for filtering test period data)
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 1.5: LOADING BASELINE QUERY LIST")
    print("=" * 80)
    
    baseline_query_list = load_baseline_query_list()
    
    if baseline_query_list:
        print(f"✅ Will filter test period data to ONLY baseline queries")
    else:
        print(f"⚠️  Will use generic query filter (may include new queries)")
    
    # ========================================================================
    # STEP 2: Fetch GSC Test Period Data
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 2: FETCHING GSC TEST PERIOD DATA")
    print("=" * 80)
    
    # Get GSC service (reuse if already fetched in step 1, otherwise get new)
    if gsc_service is None:
        gsc_service = get_gsc_service()
        if not gsc_service:
            print("❌ GSC authentication failed")
            return
    
    gsc_test_df = fetch_gsc_test_period_data(gsc_service, baseline_query_list=baseline_query_list)
    
    if gsc_test_df.empty:
        print("❌ No GSC test period data retrieved")
        return
    
    print(f"✅ GSC test period rows: {len(gsc_test_df):,}")
    print(f"   Test date range: {gsc_test_df['date'].min().date()} to {gsc_test_df['date'].max().date()}")
    
    # ========================================================================
    # STEP 3: Fetch Google Ads Test Period Data
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 3: FETCHING GOOGLE ADS TEST PERIOD DATA")
    print("=" * 80)
    
    googleads_test_df = fetch_google_ads_mobile_shopping_campaign(
        customer_id=GROVEMADE_CUSTOMER_ID,
        start_date=TEST_PERIOD_START,
        end_date=TEST_PERIOD_END,
        campaign_name_filter=None  # Get all mobile shopping campaigns
    )
    
    if googleads_test_df.empty:
        print("⚠️  No Google Ads data retrieved (ads may not have launched yet)")
        googleads_test_df = pd.DataFrame()  # Continue with empty DataFrame
    
    # ========================================================================
    # STEP 4: Compare and Analyze
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 4: ANALYZING INCREMENTALITY")
    print("=" * 80)
    
    analysis_results = compare_baseline_vs_test(baseline_df, gsc_test_df, googleads_test_df)
    
    # ========================================================================
    # STEP 5: Generate Report
    # ========================================================================
    print("\n" + "=" * 80)
    print("STEP 5: GENERATING REPORT")
    print("=" * 80)
    
    report_path = generate_complete_report(baseline_df, gsc_test_df, googleads_test_df, analysis_results)
    
    # Save all data
    excel_path = OUTPUT_DIR / f"Grovemade_Complete_Incrementality_Data_{timestamp}.xlsx"
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        baseline_df.to_excel(writer, sheet_name='GSC_Baseline', index=False)
        gsc_test_df.to_excel(writer, sheet_name='GSC_Test_Period', index=False)
        if not googleads_test_df.empty:
            googleads_test_df.to_excel(writer, sheet_name='GoogleAds_Test_Period', index=False)
    
    print(f"\n✅ Analysis complete!")
    print(f"📄 Report: {report_path.name}")
    print(f"📊 Data: {excel_path.name}")
    print(f"📁 Location: {OUTPUT_DIR}\n")
    
    # Show campaigns found
    if not googleads_test_df.empty and 'Campaign Name' in googleads_test_df.columns:
        campaigns = googleads_test_df['Campaign Name'].unique()
        print("Google Ads Campaigns Found:")
        for i, campaign in enumerate(campaigns, 1):
            campaign_clicks = googleads_test_df[googleads_test_df['Campaign Name'] == campaign]['Clicks'].sum()
            print(f"  {i}. {campaign} ({campaign_clicks:,} clicks)")

if __name__ == '__main__':
    main()

