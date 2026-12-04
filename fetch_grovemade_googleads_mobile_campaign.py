"""
Fetch Google Ads Data for Grovemade Mobile Branded Shopping Campaign
Fetches mobile shopping campaign data for incrementality analysis.

This script fetches Google Ads data for the mobile branded shopping campaign.
You'll need the campaign name/ID from your manager.
"""

import pandas as pd
import yaml
from datetime import datetime, date, timedelta
from pathlib import Path
import requests
from typing import Dict, List, Optional

# -------------------------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------------------------
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\Grovemade_GSC_Analysis")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Grovemade Google Ads Customer ID (from ALLCLIENTS.py)
GROVEMADE_CUSTOMER_ID = "7628371067"

# IMPORTANT: Update these when you get campaign info from manager
# CAMPAIGN_NAME_FILTER = "mobile branded shopping"  # Update with actual campaign name
# Or use campaign ID if you have it
# CAMPAIGN_ID = "123456789"  # Update with actual campaign ID

# Date range: Match GSC incrementality analysis TEST PERIOD exactly
# IMPORTANT: These dates MUST match gsc_incrementality_analysis_grovemade.py TEST_PERIOD dates

# For test period (during ads - same as GSC test period):
# Update these to match gsc_incrementality_analysis_grovemade.py TEST_PERIOD
TEST_PERIOD_END = datetime.now().date()  # Current date
TEST_PERIOD_START = TEST_PERIOD_END - timedelta(days=30)  # Last 30 days

# IMPORTANT: Google Ads should fetch TEST PERIOD only (not baseline)
# This matches the GSC test period for fair comparison
START_DATE = TEST_PERIOD_START  # Same as GSC test period start
END_DATE = TEST_PERIOD_END  # Same as GSC test period end

# Google Ads API configuration
CONFIG_PATH = Path(r"C:\Users\User\Documents\GeoStatbidPython\google-ads.yaml")
CREDENTIALS_PATH = Path(r"C:\Users\User\Documents\GeoStatbidPython\credentials.json")
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"

# -------------------------------------------------------------------------
# GOOGLE ADS API FUNCTIONS
# -------------------------------------------------------------------------
def get_access_token(config: Dict[str, str]) -> Optional[str]:
    """Get OAuth2 access token from refresh token."""
    try:
        import requests
        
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
    campaign_name_filter: Optional[str] = None,
    campaign_id: Optional[str] = None
) -> pd.DataFrame:
    """
    Fetch Google Ads data for mobile shopping campaign.
    
    Args:
        customer_id: Google Ads customer ID
        start_date: Start date for data
        end_date: End date for data
        campaign_name_filter: Campaign name to filter (e.g., "mobile branded shopping")
        campaign_id: Campaign ID to filter (if available)
    
    Returns:
        DataFrame with campaign performance data
    """
    # Load config
    if not CONFIG_PATH.exists():
        print(f"❌ Config file not found: {CONFIG_PATH}")
        return pd.DataFrame()
    
    with open(CONFIG_PATH, 'r') as f:
        config = yaml.safe_load(f)
    
    if not config or 'refresh_token' not in config:
        print("❌ Invalid config file or missing refresh_token")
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
          segments.product_item_id,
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
    
    # Add campaign filter if provided (optional)
    if campaign_name_filter:
        query += f"          AND campaign.name LIKE '%{campaign_name_filter}%'\n"
    elif campaign_id:
        query += f"          AND campaign.id = {campaign_id}\n"
    # If neither filter provided, get ALL mobile shopping campaigns
    
    query += "        ORDER BY segments.date, campaign.name\n"
    
    # Fetch data
    rows: List[Dict] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching Google Ads mobile shopping campaign data...")
    print(f"  Date Range: {start_date} to {end_date}")
    print(f"  Device: Mobile only")
    if campaign_name_filter:
        print(f"  Campaign Filter: {campaign_name_filter}")
    elif campaign_id:
        print(f"  Campaign ID: {campaign_id}")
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
                    print(f"    ⚠️  {type(e).__name__}, retrying in {wait_time}s (attempt {retry_count}/{max_retries})...")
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
                    print(f"    ⚠️  HTTP {status_code}, retrying in {wait_time}s (attempt {retry_count}/{max_retries})...")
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
                
                # Safely convert metrics to numbers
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
                    'Product Item ID': segments.get('productItemId', ''),
                    'Clicks': int(metrics.get('clicks', 0)) if metrics.get('clicks') else 0,
                    'Impressions': int(metrics.get('impressions', 0)) if metrics.get('impressions') else 0,
                    'Cost (USD)': cost_micros / 1_000_000,
                    'Conversions': float(metrics.get('conversions', 0)) if metrics.get('conversions') else 0,
                    'Conversion Value (USD)': float(metrics.get('conversionsValue', 0)) if metrics.get('conversionsValue') else 0,
                    'CTR (%)': ctr_value * 100,
                    'Avg CPC (USD)': avg_cpc_micros / 1_000_000
                })
            
            print(f"    ✓ Fetched {len(rows):,} rows so far...")
        
        # Check for next page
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

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("FETCH GROVEMADE GOOGLE ADS - MOBILE SHOPPING CAMPAIGN DATA")
    print("=" * 80)
    print(f"\nCustomer ID: {GROVEMADE_CUSTOMER_ID}")
    print(f"\n📊 Fetching ALL mobile shopping campaigns (no filter)")
    print(f"   This will show you all available mobile shopping campaigns")
    print(f"\n📅 Date Range: {START_DATE} to {END_DATE}")
    print(f"   ⚠️  This should match GSC TEST PERIOD (not baseline)")
    print(f"   Current: Last 30 days (update in script to match GSC test period)\n")
    
    # Fetch ALL mobile shopping campaigns (no filter)
    # Using same date range as GSC baseline (16 months) for comparison
    df = fetch_google_ads_mobile_shopping_campaign(
        customer_id=GROVEMADE_CUSTOMER_ID,
        start_date=START_DATE,  # Same as GSC baseline
        end_date=END_DATE,  # Same as GSC baseline
        campaign_name_filter=None,  # No filter - get all campaigns
        campaign_id=None  # No filter - get all campaigns
    )
    
    if df.empty:
        print("\n❌ No data retrieved. Possible reasons:")
        print("   1. Campaign hasn't launched yet")
        print("   2. Campaign name/ID filter is incorrect")
        print("   3. No mobile shopping campaigns in date range")
        print("   4. API access issue")
        return
    
    # Save data
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    excel_path = OUTPUT_DIR / f"Grovemade_GoogleAds_Mobile_Campaign_{timestamp}.xlsx"
    
    with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
        # Full dataset
        df.to_excel(writer, sheet_name='Campaign_Data', index=False)
        
        # Daily aggregated
        daily_agg = df.groupby('Date').agg({
            'Clicks': 'sum',
            'Impressions': 'sum',
            'Cost (USD)': 'sum',
            'Conversions': 'sum',
            'Conversion Value (USD)': 'sum'
        }).reset_index()
        daily_agg['CTR (%)'] = (daily_agg['Clicks'] / daily_agg['Impressions'].clip(lower=1)) * 100
        daily_agg.to_excel(writer, sheet_name='Daily_Aggregated', index=False)
        
        # Campaign summary
        campaign_summary = df.groupby('Campaign Name').agg({
            'Clicks': 'sum',
            'Impressions': 'sum',
            'Cost (USD)': 'sum',
            'Conversions': 'sum',
            'Conversion Value (USD)': 'sum'
        }).reset_index()
        campaign_summary['CTR (%)'] = (campaign_summary['Clicks'] / campaign_summary['Impressions'].clip(lower=1)) * 100
        campaign_summary['ROI (%)'] = ((campaign_summary['Conversion Value (USD)'] - campaign_summary['Cost (USD)']) / campaign_summary['Cost (USD)'].clip(lower=0.01)) * 100
        campaign_summary = campaign_summary.sort_values('Clicks', ascending=False)
        campaign_summary.to_excel(writer, sheet_name='Campaign_Summary', index=False)
    
    print(f"\n✅ Data saved: {excel_path.name}")
    print(f"📁 Location: {OUTPUT_DIR}\n")
    
    # Show campaign list
    if 'Campaign Name' in df.columns:
        campaigns = df['Campaign Name'].unique()
        print("Campaigns found:")
        for i, campaign in enumerate(campaigns, 1):
            campaign_clicks = df[df['Campaign Name'] == campaign]['Clicks'].sum()
            print(f"  {i}. {campaign} ({campaign_clicks:,} clicks)")
        print("\n💡 TIP: Use one of these campaign names to filter in the script")

if __name__ == '__main__':
    main()

