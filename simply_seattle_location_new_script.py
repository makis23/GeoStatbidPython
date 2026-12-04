"""
Simply Seattle - Google Ads Data Exploration (Dual Report)
This script generates TWO datasets:
1. Campaign Level: Daily metrics by campaign (Original functionality)
2. Location Level: Metrics broken down by Postal Code & Region

NO Shopify data handling in this script.
"""

import pandas as pd
import numpy as np
import yaml
from datetime import datetime, date, timedelta
from pathlib import Path
import requests
from typing import Dict, List, Optional
import time

# For EDA reports
try:
    import matplotlib.pyplot as plt
    import matplotlib
    matplotlib.use('Agg')
    PLOTS_AVAILABLE = True
except ImportError:
    PLOTS_AVAILABLE = False

# -------------------------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------------------------
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = OUTPUT_DIR / "Simply_Seattle_Incrementality"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Simply Seattle IDs
SIMPLY_SEATTLE_CUSTOMER_ID = "2230355745"

# Google Ads API configuration
CONFIG_PATH = OUTPUT_DIR / "google-ads.yaml"
CREDENTIALS_PATH = OUTPUT_DIR / "credentials.json"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"

# Date range (1 year)
START_DATE = date(2024, 12, 1)
END_DATE = date(2025, 11, 30)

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

def process_google_ads_row(row: Dict) -> Dict:
    """Helper to flatten a Google Ads API row into a flat dictionary."""
    row_data = {}
    
    # Campaign data
    campaign = row.get('campaign', {})
    if campaign:
        for key, value in campaign.items():
            row_data[f'Campaign_{key}'] = value
    
    # Segments data
    segments = row.get('segments', {})
    if segments:
        for seg_key, seg_val in segments.items():
            if isinstance(seg_val, dict):
                for sub_key, sub_val in seg_val.items():
                    row_data[f'Segment_{seg_key}_{sub_key}'] = sub_val
            else:
                row_data[f'Segment_{seg_key}'] = seg_val
                
    # User Location View (specific to location report)
    user_loc = row.get('userLocationView', {})
    if user_loc:
        for key, value in user_loc.items():
            row_data[f'UserLocation_{key}'] = value

    # Metrics data
    metrics = row.get('metrics', {})
    if metrics:
        # Cost
        cost_micros = float(metrics.get('costMicros', 0))
        row_data['Cost (USD)'] = cost_micros / 1_000_000
        
        # Avg CPC
        avg_cpc = metrics.get('averageCpc', 0)
        if isinstance(avg_cpc, dict): # sometimes it's a dict with 'micros'
             avg_cpc = float(avg_cpc.get('micros', 0))
        elif isinstance(avg_cpc, str):
             avg_cpc = float(avg_cpc)
        row_data['Avg CPC (USD)'] = avg_cpc / 1_000_000

        # Basic Integers
        row_data['Clicks'] = int(metrics.get('clicks', 0))
        row_data['Impressions'] = int(metrics.get('impressions', 0))
        
        # Conversions
        row_data['Conversions'] = float(metrics.get('conversions', 0))
        row_data['Conversion Value (USD)'] = float(metrics.get('conversionsValue', 0))
        
        # CTR
        ctr_val = metrics.get('ctr', 0)
        row_data['CTR (%)'] = float(ctr_val) * 100

        # Capture others
        for m_key, m_val in metrics.items():
             if m_key not in ['costMicros', 'averageCpc', 'clicks', 'impressions', 'conversions', 'conversionsValue', 'ctr']:
                  if not isinstance(m_val, dict):
                       row_data[f'Metric_{m_key}'] = m_val

    return row_data

def run_google_ads_query(
    customer_id: str,
    query: str,
    access_token: str,
    config: Dict
) -> pd.DataFrame:
    """Generic function to run a GAQL query and return a DataFrame."""
    customer_path = customer_id.replace("-", "")
    rows: List[Dict] = []
    page_token: Optional[str] = None
    
    max_retries = 5
    retry_delay = 2
    
    while True:
        payload: Dict = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        data = None
        retry_count = 0
        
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
            except Exception as e:
                if retry_count < max_retries - 1:
                    retry_count += 1
                    time.sleep(retry_delay * retry_count)
                    print(f"    ⚠️  Error (Retry {retry_count}): {e}")
                else:
                    print(f"    ❌ Final Error: {e}")
                    return pd.DataFrame()
        
        if not data:
            break
            
        if 'results' in data:
            for row in data['results']:
                rows.append(process_google_ads_row(row))
        
        if 'nextPageToken' in data:
            page_token = data['nextPageToken']
        else:
            break
            
    df = pd.DataFrame(rows)
    return df

# -------------------------------------------------------------------------
# FETCHING FUNCTIONS
# -------------------------------------------------------------------------

def fetch_campaign_data(customer_id: str, start_date: date, end_date: date, access_token: str, config: Dict) -> pd.DataFrame:
    """Fetch standard Campaign-level performance data."""
    print(f"\n  Step 2a: Fetching CAMPAIGN Data...")
    
    query = f"""
        SELECT
          campaign.name,
          campaign.id,
          campaign.status,
          segments.date,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM campaign
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
    """
    
    df = run_google_ads_query(customer_id, query, access_token, config)
    
    if not df.empty:
        print(f"    ✅ Retrieved {len(df):,} campaign rows")
        # Rename segments.date to specific column if needed, or keep generic
        if 'Segment_date' in df.columns:
            df['Date'] = pd.to_datetime(df['Segment_date'])
    return df

def fetch_location_data(customer_id: str, start_date: date, end_date: date, access_token: str, config: Dict) -> pd.DataFrame:
    """Fetch granular User Location (Postal Code) data."""
    print(f"\n  Step 2b: Fetching POSTAL CODE / LOCATION Data...")
    print(f"    ℹ️ Note: Filtering for Cost > 0 to reduce file size.")

    # Using user_location_view to get postal codes
    query = f"""
        SELECT
          campaign.name,
          segments.date,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.clicks,
          metrics.impressions,
          user_location_view.country_criterion_id,
          segments.geo_target_postal_code,
          segments.geo_target_city,
          segments.geo_target_region, 
          segments.geo_target_metro
        FROM user_location_view
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND metrics.cost_micros > 0
        ORDER BY segments.date, campaign.name
    """
    
    df = run_google_ads_query(customer_id, query, access_token, config)
    
    if not df.empty:
        print(f"    ✅ Retrieved {len(df):,} location rows")
        
        # Helper: Clean up column names for readability
        rename_map = {
            'Segment_geoTargetPostalCode': 'Postal Code',
            'Segment_geoTargetCity': 'City',
            'Segment_geoTargetRegion': 'Region/State',
            'Segment_geoTargetMetro': 'Metro Area',
            'Segment_date': 'Date'
        }
        df.rename(columns=rename_map, inplace=True)
        
        if 'Date' in df.columns:
            df['Date'] = pd.to_datetime(df['Date'])
            
    return df

# -------------------------------------------------------------------------
# EDA FUNCTIONS
# -------------------------------------------------------------------------
def generate_eda_report(df: pd.DataFrame, dataset_name: str, output_dir: Path) -> str:
    """Generate comprehensive EDA report for a dataset."""
    if df.empty:
        return f"No data for {dataset_name}"

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_path = output_dir / f"Simply_Seattle_{dataset_name}_EDA_{timestamp}.txt"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write(f"SIMPLY SEATTLE - {dataset_name.upper()} - EXPLORATORY DATA ANALYSIS\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write(f"Total Rows: {len(df):,}\n")
        f.write(f"Columns: {', '.join(df.columns)}\n\n")
        
        # Check specific columns of interest
        f.write("KEY METRICS SUMMARY:\n")
        metrics = ['Clicks', 'Cost (USD)', 'Conversions', 'Conversion Value (USD)']
        for m in metrics:
            if m in df.columns:
                f.write(f"  Total {m}: {df[m].sum():,.2f}\n")
        f.write("\n")

        # Location specifics
        if 'Postal Code' in df.columns:
            f.write("LOCATION SPECIFICS:\n")
            f.write(f"  Unique Postal Codes: {df['Postal Code'].nunique():,}\n")
            f.write(f"  Unique Cities: {df['City'].nunique():,}\n")
            f.write(f"  Unique Regions: {df['Region/State'].nunique():,}\n")
            
            top_regions = df.groupby('Region/State')['Cost (USD)'].sum().sort_values(ascending=False).head(5)
            f.write("\n  Top 5 Regions by Spend:\n")
            for reg, spend in top_regions.items():
                f.write(f"    {reg}: ${spend:,.2f}\n")

    return str(report_path)

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("SIMPLY SEATTLE - GOOGLE ADS DUAL DATA EXPLORATION")
    print("=" * 80)
    print(f"\nDate Range: {START_DATE} to {END_DATE}")
    
    # Load Config & Token once
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return

    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    
    access_token = get_access_token(config)
    if not access_token:
        print("❌ Failed to get access token")
        return

    # -----------------------------------------------------
    # 1. ORIGINAL LOGIC: Campaign Level Data
    # -----------------------------------------------------
    campaign_df = fetch_campaign_data(SIMPLY_SEATTLE_CUSTOMER_ID, START_DATE, END_DATE, access_token, config)
    
    if not campaign_df.empty:
        # Save Campaign Data
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        camp_path = RESULTS_DIR / f"Simply_Seattle_Campaign_Data_{ts}.csv"
        campaign_df.to_csv(camp_path, index=False)
        print(f"    💾 Saved Campaign Data: {camp_path.name}")
        
        # EDA
        eda_path = generate_eda_report(campaign_df, "CampaignLevel", RESULTS_DIR)
        print(f"    📄 Generated Campaign EDA: {Path(eda_path).name}")
    else:
        print("    ⚠️ No Campaign data found.")

    # -----------------------------------------------------
    # 2. NEW LOGIC: Postal Code / Location Data
    # -----------------------------------------------------
    location_df = fetch_location_data(SIMPLY_SEATTLE_CUSTOMER_ID, START_DATE, END_DATE, access_token, config)
    
    if not location_df.empty:
        # Save Location Data
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        # Use a descriptive name as requested
        loc_path = RESULTS_DIR / f"Simply_Seattle_PostalCode_Location_Data_{ts}.csv"
        location_df.to_csv(loc_path, index=False)
        print(f"    💾 Saved Location Data: {loc_path.name}")
        
        # EDA
        eda_path_loc = generate_eda_report(location_df, "LocationLevel", RESULTS_DIR)
        print(f"    📄 Generated Location EDA: {Path(eda_path_loc).name}")
    else:
        print("    ⚠️ No Location data found.")

    print("\n" + "=" * 80)
    print("DONE")
    print("=" * 80)

if __name__ == '__main__':
    main()