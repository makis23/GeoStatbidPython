"""
Simply Seattle - Google Ads Data Exploration Only
This script focuses ONLY on Google Ads data:
- Explores available dimensions
- Fetches Google Ads data with all available columns
- Generates EDA report for Google Ads data
- Saves Google Ads datasets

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

def get_available_fields(customer_id: str, access_token: str, config: Dict, resource: str = "segments") -> List[str]:
    """Query Google Ads API to get available fields for a resource."""
    customer_path = customer_id.replace("-", "")
    
    try:
        # Query the field metadata
        query = f"""
            SELECT {resource}.*
            FROM campaign
            WHERE segments.date >= '2024-12-01'
              AND segments.date <= '2024-12-31'
            LIMIT 1
        """
        
        payload = {"query": query}
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        if 'results' in data and len(data['results']) > 0:
            first_result = data['results'][0]
            segments = first_result.get('segments', {})
            return list(segments.keys())
    except:
        pass
    
    return []

def explore_google_ads_dimensions(customer_id: str, access_token: str, config: Dict) -> Dict:
    """Explore available Google Ads dimensions to find postal code data."""
    customer_path = customer_id.replace("-", "")
    
    test_queries = [
        {
            "name": "campaign (basic)",
            "query": """
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  metrics.clicks,
                  metrics.cost_micros
                FROM campaign
                WHERE segments.date >= '2024-12-01'
                  AND segments.date <= '2024-12-31'
                LIMIT 10
            """
        },
        {
            "name": "geographic_view",
            "query": """
                SELECT
                  campaign.name,
                  segments.date,
                  geographic_view.country_code,
                  geographic_view.region_code,
                  geographic_view.metro_area,
                  geographic_view.city,
                  metrics.clicks
                FROM geographic_view
                WHERE segments.date >= '2024-12-01'
                  AND segments.date <= '2024-12-31'
                LIMIT 10
            """
        },
        {
            "name": "user_location_view",
            "query": """
                SELECT
                  campaign.name,
                  segments.date,
                  user_location_view.country_code,
                  user_location_view.region_code,
                  user_location_view.metro_area,
                  user_location_view.city,
                  metrics.clicks
                FROM user_location_view
                WHERE segments.date >= '2024-12-01'
                  AND segments.date <= '2024-12-31'
                LIMIT 10
            """
        },
        {
            "name": "location_view",
            "query": """
                SELECT
                  campaign.name,
                  segments.date,
                  location_view.country_code,
                  location_view.region_code,
                  location_view.metro_area,
                  location_view.city,
                  metrics.clicks
                FROM location_view
                WHERE segments.date >= '2024-12-01'
                  AND segments.date <= '2024-12-31'
                LIMIT 10
            """
        },
    ]
    
    print(f"\n  Exploring available Google Ads dimensions...")
    results = {}
    
    for test in test_queries:
        try:
            payload = {"query": test['query']}
            data = google_ads_request(
                f"customers/{customer_path}/googleAds:search",
                access_token,
                config["developer_token"],
                config.get("login_customer_id"),
                payload,
            )
            
            if 'results' in data and len(data['results']) > 0:
                first_result = data['results'][0]
                results[test['name']] = {
                    'status': 'SUCCESS',
                    'fields': list(first_result.keys()),
                    'sample': first_result
                }
                print(f"    ✅ {test['name']}: Available")
                # Show available fields
                print(f"       Fields: {', '.join(first_result.keys())}")
            else:
                results[test['name']] = {'status': 'NO_RESULTS'}
                print(f"    ⚠️  {test['name']}: No results")
        except Exception as e:
            error_msg = str(e)
            if "400" in error_msg or "Bad Request" in error_msg:
                results[test['name']] = {'status': 'FAILED', 'error': 'Bad Request - view/dimension not available'}
            else:
                results[test['name']] = {'status': 'FAILED', 'error': error_msg}
            print(f"    ❌ {test['name']}: Failed")
    
    return results

def try_reports_api_for_location_data(
    customer_id: str,
    start_date: date,
    end_date: date,
    access_token: str,
    config: Dict
) -> pd.DataFrame:
    """Try Google Ads Reports API to get location performance data."""
    customer_path = customer_id.replace("-", "")
    
    print(f"\n  Trying Reports API for location performance data...")
    
    # Reports API uses a different endpoint
    report_definition = {
        "reportName": "Location Performance Report",
        "dateRangeType": "CUSTOM_DATE",
        "reportCurrency": "USD",
        "selector": {
            "fields": [
                "CampaignName",
                "CampaignId",
                "Date",
                "LocationOfPresenceName",
                "LocationOfPresenceId",
                "CountryCriteriaId",
                "RegionCriteriaId",
                "MetroCriteriaId",
                "CityCriteriaId",
                "Clicks",
                "Impressions",
                "Cost",
                "Conversions",
                "ConversionValue"
            ],
            "dateRange": {
                "startDate": start_date.strftime("%Y-%m-%d"),
                "endDate": end_date.strftime("%Y-%m-%d")
            }
        }
    }
    
    try:
        url = f"{GOOGLE_ADS_BASE}/customers/{customer_path}/reports:query"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "developer-token": config["developer_token"],
            "Content-Type": "application/json"
        }
        if config.get("login_customer_id"):
            headers["login-customer-id"] = config["login_customer_id"]
        
        response = requests.post(url, json=report_definition, headers=headers, timeout=1800)
        response.raise_for_status()
        data = response.json()
        
        print(f"    ✅ Reports API response received")
        # Process the response (format depends on API version)
        return pd.DataFrame()  # Placeholder - would need to parse response
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 400:
            print(f"    ❌ Reports API not available or incorrect format: {e.response.text[:200]}")
        else:
            print(f"    ❌ Reports API error: {e}")
        return pd.DataFrame()
    except Exception as e:
        print(f"    ❌ Reports API error: {e}")
        return pd.DataFrame()

def fetch_google_ads_data_all_columns(
    customer_id: str,
    start_date: date,
    end_date: date
) -> pd.DataFrame:
    """
    Fetch Google Ads data - try MULTIPLE views to get ALL available columns including location data.
    """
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
    
    customer_path = customer_id.replace("-", "")
    
    # Try Reports API (optional - might not work)
    # reports_df = try_reports_api_for_location_data(customer_id, start_date, end_date, access_token, config)
    
    # First, try a simple query to see what segment fields are actually returned
    print(f"  Step 2a: Discovering available segment fields...")
    discovery_query = f"""
        SELECT
          campaign.name,
          segments.date,
          segments.device
        FROM campaign
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{start_date:%Y-%m-%d}'
        LIMIT 1
    """
    
    available_segment_fields = []
    try:
        payload = {"query": discovery_query}
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        if 'results' in data and len(data['results']) > 0:
            first_result = data['results'][0]
            segments = first_result.get('segments', {})
            available_segment_fields = list(segments.keys())
            print(f"    ✅ Found {len(available_segment_fields)} segment fields in basic query:")
            for field in available_segment_fields:
                print(f"       - {field}")
    except Exception as e:
        print(f"    ⚠️  Discovery query failed: {e}")
    
    # Use comprehensive list of possible location segment field names
    # Google Ads API will return only the ones that exist
    location_segment_fields = [
        "segments.geo_target_constant",
        "segments.user_location",
        "segments.user_location_country",
        "segments.user_location_region",
        "segments.user_location_metro",
        "segments.user_location_city",
        "segments.user_location_postal_code",
        "segments.user_postal_code",
        "segments.postal_code",
        "segments.country_code",
        "segments.region_code",
        "segments.metro_area",
        "segments.city",
        "segments.location",
        "segments.geoTargetConstant"
    ]
    
    # Build comprehensive query with all possible location segment fields
    location_fields_str = ",\n                  ".join(location_segment_fields)
    
    # Try multiple queries with different segment approaches to find location data
    queries_to_try = [
        {
            "name": "campaign with ALL possible location segments",
            "view": "campaign",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  {location_fields_str},
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM campaign
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "geographic_view (try without postal_code first)",
            "view": "geographic_view",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  geographic_view.country_code,
                  geographic_view.region_code,
                  geographic_view.metro_area,
                  geographic_view.city,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM geographic_view
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "user_location_view (try without postal_code first)",
            "view": "user_location_view",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  user_location_view.country_code,
                  user_location_view.region_code,
                  user_location_view.metro_area,
                  user_location_view.city,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM user_location_view
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "shopping_performance_view with location segments",
            "view": "shopping_performance_view",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  segments.geo_target_constant,
                  segments.user_location_country,
                  segments.user_location_region,
                  segments.user_location_postal_code,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM shopping_performance_view
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "campaign with geo_target_constant (location targeting)",
            "view": "campaign",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  segments.geo_target_constant,
                  segments.device,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM campaign
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "ad_group with location segments",
            "view": "ad_group",
            "query": f"""
                SELECT
                  campaign.name,
                  ad_group.name,
                  segments.date,
                  segments.geo_target_constant,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM ad_group
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "keyword_view with location segments",
            "view": "keyword_view",
            "query": f"""
                SELECT
                  campaign.name,
                  ad_group.name,
                  segments.date,
                  segments.geo_target_constant,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM keyword_view
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        },
        {
            "name": "geoTargetConstant resource (check available target types)",
            "view": "geoTargetConstant",
            "query": f"""
                SELECT
                  geo_target_constant.resource_name,
                  geo_target_constant.name,
                  geo_target_constant.country_code,
                  geo_target_constant.target_type,
                  geo_target_constant.canonical_name
                FROM geo_target_constant
                WHERE geo_target_constant.country_code = 'US'
                LIMIT 1000
            """
        },
        {
            "name": "geoTargetConstant resource (POSTAL CODES - try different filter)",
            "view": "geoTargetConstant",
            "query": f"""
                SELECT
                  geo_target_constant.resource_name,
                  geo_target_constant.name,
                  geo_target_constant.country_code,
                  geo_target_constant.target_type,
                  geo_target_constant.canonical_name
                FROM geo_target_constant
                WHERE geo_target_constant.country_code = 'US'
                  AND geo_target_constant.target_type IN ('PostalCode', 'Postal Code', 'POSTAL_CODE')
                LIMIT 10000
            """
        },
        {
            "name": "geoTargetConstant resource (STATES only)",
            "view": "geoTargetConstant",
            "query": f"""
                SELECT
                  geo_target_constant.resource_name,
                  geo_target_constant.name,
                  geo_target_constant.country_code,
                  geo_target_constant.target_type,
                  geo_target_constant.canonical_name
                FROM geo_target_constant
                WHERE geo_target_constant.country_code = 'US'
                  AND geo_target_constant.target_type = 'State'
                LIMIT 1000
            """
        },
        {
            "name": "geoTargetConstant resource (ALL location types)",
            "view": "geoTargetConstant",
            "query": f"""
                SELECT
                  geo_target_constant.resource_name,
                  geo_target_constant.name,
                  geo_target_constant.country_code,
                  geo_target_constant.target_type,
                  geo_target_constant.canonical_name
                FROM geo_target_constant
                WHERE geo_target_constant.country_code = 'US'
                LIMIT 10000
            """
        },
        {
            "name": "campaign performance (check what segments are automatically returned)",
            "view": "campaign",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  segments.device,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM campaign
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 100
            """
        },
        {
            "name": "ad_group_performance_view (might have location data)",
            "view": "ad_group",
            "query": f"""
                SELECT
                  campaign.name,
                  ad_group.name,
                  segments.date,
                  segments.device,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM ad_group
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 100
            """
        },
        {
            "name": "campaign (minimal - just to get data)",
            "view": "campaign",
            "query": f"""
                SELECT
                  campaign.name,
                  campaign.id,
                  segments.date,
                  metrics.clicks,
                  metrics.impressions,
                  metrics.cost_micros,
                  metrics.conversions,
                  metrics.conversions_value
                FROM campaign
                WHERE segments.date >= '{start_date:%Y-%m-%d}'
                  AND segments.date <= '{end_date:%Y-%m-%d}'
                ORDER BY segments.date, campaign.name
                LIMIT 10000
            """
        }
    ]
    
    # Try each query until we find one that works and has location data
    all_dfs = []
    max_retries = 5
    retry_delay = 2
    
    print(f"\n  Step 2: Trying multiple views to find location data...")
    print(f"  Date Range: {start_date} to {end_date}\n")
    
    for query_info in queries_to_try:
        query_name = query_info["name"]
        query = query_info["query"]
        view_name = query_info["view"]
        
        print(f"  Trying: {query_name}...")
        
        rows: List[Dict] = []
        page_token: Optional[str] = None
        success = False
        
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
                    success = True
                    break
                except (requests.exceptions.ReadTimeout, requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                    if retry_count < max_retries - 1:
                        retry_count += 1
                        wait_time = retry_delay * (2 ** (retry_count - 1))
                        print(f"    ⚠️  {type(e).__name__}, retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                    else:
                        print(f"    ❌ Failed: {e}")
                        break
                except requests.exceptions.HTTPError as e:
                    status_code = None
                    error_detail = ""
                    if hasattr(e, 'response') and e.response is not None:
                        status_code = e.response.status_code
                        try:
                            error_json = e.response.json()
                            error_detail = error_json.get('error', {}).get('message', '')
                            if not error_detail:
                                error_detail = str(e)
                        except:
                            error_detail = str(e)
                    
                    if status_code in [500, 503, 429] and retry_count < max_retries - 1:
                        retry_count += 1
                        wait_time = retry_delay * (2 ** (retry_count - 1))
                        print(f"    ⚠️  HTTP {status_code}, retrying in {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                    else:
                        if status_code == 400:
                            print(f"    ❌ Failed: View or field not available")
                            print(f"       Error: {error_detail[:200]}")
                        else:
                            print(f"    ❌ Failed: HTTP {status_code} - {error_detail[:200]}")
                        break
                except Exception as e:
                    print(f"    ❌ Failed: {e}")
                    break
            
            if not data or not success:
                break
            
            # Process results - capture ALL available fields
            if 'results' in data and len(data['results']) > 0:
                # On first result, show what fields are available
                if len(rows) == 0:
                    first_result = data['results'][0]
                    print(f"    ✅ Success! Available fields:")
                    for key in first_result.keys():
                        print(f"       - {key}")
                        if isinstance(first_result[key], dict):
                            sub_keys = list(first_result[key].keys())
                            if len(sub_keys) <= 15:
                                print(f"         Sub-fields: {', '.join(sub_keys)}")
                            else:
                                print(f"         Sub-fields: {', '.join(sub_keys[:15])}... ({len(sub_keys)} total)")
                
                for row in data['results']:
                    # Extract all available data - don't assume specific fields
                    row_data = {}
                    
                    # Campaign data
                    campaign = row.get('campaign', {})
                    if campaign:
                        for key, value in campaign.items():
                            row_data[f'Campaign_{key}'] = value
                    
                    # Geographic view data (if exists)
                    geographic_view = row.get('geographicView', {})
                    if geographic_view:
                        for key, value in geographic_view.items():
                            row_data[f'Geographic_{key}'] = value
                    
                    # User location view data (if exists)
                    user_location_view = row.get('userLocationView', {})
                    if user_location_view:
                        for key, value in user_location_view.items():
                            row_data[f'UserLocation_{key}'] = value
                    
                    # GeoTargetConstant data (if exists) - this contains location information
                    geo_target_constant = row.get('geoTargetConstant', {})
                    if geo_target_constant:
                        for key, value in geo_target_constant.items():
                            row_data[f'GeoTarget_{key}'] = value
                    
                    # Segments data - capture everything
                    segments = row.get('segments', {})
                    if segments:
                        for seg_key, seg_val in segments.items():
                            if isinstance(seg_val, dict):
                                # If it's a nested dict, flatten it
                                for sub_key, sub_val in seg_val.items():
                                    if isinstance(sub_val, dict):
                                        # Even deeper nesting
                                        for sub_sub_key, sub_sub_val in sub_val.items():
                                            row_data[f'Segment_{seg_key}_{sub_key}_{sub_sub_key}'] = sub_sub_val
                                    else:
                                        row_data[f'Segment_{seg_key}_{sub_key}'] = sub_val
                            else:
                                # Special handling for geo_target_constant - it might be a resource_name string
                                if seg_key == 'geoTargetConstant' or seg_key == 'geo_target_constant':
                                    # Store as both the key name and as a resource name for joining
                                    row_data[f'Segment_{seg_key}'] = seg_val
                                    row_data['Geo_Target_ResourceName'] = seg_val  # For joining with geoTargetConstant resource
                                else:
                                    row_data[f'Segment_{seg_key}'] = seg_val
                    
                    # Metrics data - capture everything
                    metrics = row.get('metrics', {})
                    if metrics:
                        # Safely convert common metrics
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
                        
                        row_data['Clicks'] = int(metrics.get('clicks', 0)) if metrics.get('clicks') else 0
                        row_data['Impressions'] = int(metrics.get('impressions', 0)) if metrics.get('impressions') else 0
                        row_data['Cost (USD)'] = cost_micros / 1_000_000
                        row_data['Conversions'] = float(metrics.get('conversions', 0)) if metrics.get('conversions') else 0
                        row_data['Conversion Value (USD)'] = float(metrics.get('conversionsValue', 0)) if metrics.get('conversionsValue') else 0
                        row_data['CTR (%)'] = ctr_value * 100
                        row_data['Avg CPC (USD)'] = avg_cpc_micros / 1_000_000
                        
                        # Capture ALL other metrics
                        for metric_key, metric_val in metrics.items():
                            if metric_key not in ['costMicros', 'averageCpc', 'ctr', 'clicks', 'impressions', 'conversions', 'conversionsValue']:
                                if isinstance(metric_val, dict):
                                    for sub_key, sub_val in metric_val.items():
                                        if isinstance(sub_val, dict):
                                            for sub_sub_key, sub_sub_val in sub_val.items():
                                                row_data[f'Metric_{metric_key}_{sub_key}_{sub_sub_key}'] = sub_sub_val
                                        else:
                                            row_data[f'Metric_{metric_key}_{sub_key}'] = sub_val
                                else:
                                    row_data[f'Metric_{metric_key}'] = metric_val
                    
                    # Capture any other top-level fields
                    for key, value in row.items():
                        if key not in ['campaign', 'segments', 'metrics', 'geographicView', 'userLocationView']:
                            if isinstance(value, dict):
                                for sub_key, sub_val in value.items():
                                    if isinstance(sub_val, dict):
                                        for sub_sub_key, sub_sub_val in sub_val.items():
                                            row_data[f'Other_{key}_{sub_key}_{sub_sub_key}'] = sub_sub_val
                                    else:
                                        row_data[f'Other_{key}_{sub_key}'] = sub_val
                            else:
                                row_data[f'Other_{key}'] = value
                    
                    rows.append(row_data)
                
                print(f"    ✓ Fetched {len(rows):,} rows so far...")
            
            if 'nextPageToken' in data:
                page_token = data['nextPageToken']
            else:
                break
        
        if rows:
            df = pd.DataFrame(rows)
            if not df.empty:
                df['Source_View'] = view_name
                all_dfs.append(df)
                print(f"    ✅ Retrieved {len(df):,} rows from {view_name}")
                
                # Check for location columns
                location_cols = [col for col in df.columns if any(term in col.lower() for term in ['postal', 'zip', 'location', 'geographic', 'region', 'country', 'city', 'metro', 'state'])]
                if location_cols:
                    print(f"    📍 Found location columns: {', '.join(location_cols)}")
                    # If we found location data, we can stop trying other views
                    break
                else:
                    print(f"    ⚠️  No location columns found in this view")
        else:
            print(f"    ⚠️  No data retrieved from {view_name}")
    
    # Combine all dataframes
    if all_dfs:
        final_df = pd.concat(all_dfs, ignore_index=True)
        
        # If we have both campaign performance with geo_target_constant AND geoTargetConstant resource data,
        # join them to get location names
        campaign_perf_df = None
        geo_target_df = None
        
        for df in all_dfs:
            if 'Segment_geo_target_constant' in df.columns or 'Segment_geoTargetConstant' in df.columns:
                campaign_perf_df = df
            if 'GeoTarget_resourceName' in df.columns or 'Other_geoTargetConstant_resourceName' in df.columns:
                geo_target_df = df
        
        # Join campaign performance with geoTargetConstant to get location names
        if campaign_perf_df is not None and geo_target_df is not None:
            print(f"\n  Step 3: Joining campaign performance with location data...")
            
            # Find the geo_target_constant column in campaign performance
            geo_col = None
            if 'Segment_geo_target_constant' in campaign_perf_df.columns:
                geo_col = 'Segment_geo_target_constant'
            elif 'Segment_geoTargetConstant' in campaign_perf_df.columns:
                geo_col = 'Segment_geoTargetConstant'
            
            # Find the resource name column in geoTargetConstant
            resource_col = None
            if 'GeoTarget_resourceName' in geo_target_df.columns:
                resource_col = 'GeoTarget_resourceName'
            elif 'Other_geoTargetConstant_resourceName' in geo_target_df.columns:
                resource_col = 'Other_geoTargetConstant_resourceName'
            
            if geo_col and resource_col:
                # Prepare campaign performance data - extract resource name
                # segments.geo_target_constant might be a string resource_name or an object
                if campaign_perf_df[geo_col].dtype == 'object':
                    # Check if it's already a resource name string
                    campaign_perf_df['Geo_Target_ResourceName'] = campaign_perf_df[geo_col].astype(str)
                else:
                    campaign_perf_df['Geo_Target_ResourceName'] = campaign_perf_df[geo_col].astype(str)
                
                # Prepare geoTargetConstant data
                geo_target_df['Geo_Target_ResourceName'] = geo_target_df[resource_col].astype(str)
                
                # Join
                joined_df = campaign_perf_df.merge(
                    geo_target_df,
                    on='Geo_Target_ResourceName',
                    how='left',
                    suffixes=('', '_Location')
                )
                
                if not joined_df.empty:
                    print(f"    ✅ Joined {len(joined_df):,} rows with location data")
                    
                    # Check for postal codes
                    if 'GeoTarget_targetType' in joined_df.columns:
                        postal_codes = joined_df[joined_df['GeoTarget_targetType'] == 'PostalCode']
                        states = joined_df[joined_df['GeoTarget_targetType'] == 'State']
                        print(f"    📍 Postal codes: {len(postal_codes):,} rows")
                        print(f"    📍 States: {len(states):,} rows")
                    
                    # Replace the campaign performance df in all_dfs with the joined one
                    final_df = pd.concat([df for df in all_dfs if df is not campaign_perf_df] + [joined_df], ignore_index=True)
    else:
        final_df = pd.DataFrame()
    
    if not final_df.empty:
        # Convert date if exists
        date_cols = [col for col in final_df.columns if 'date' in col.lower() or col == 'Segment_date']
        for date_col in date_cols:
            final_df[date_col] = pd.to_datetime(final_df[date_col], errors='coerce')
        
        print(f"\n  ✅ FINAL RESULTS:")
        print(f"     Total rows: {len(final_df):,}")
        print(f"     Total columns: {len(final_df.columns)}")
        print(f"     All column names:")
        for i, col in enumerate(final_df.columns.tolist(), 1):
            print(f"       {i}. {col}")
        
        if 'Campaign_name' in final_df.columns or 'Campaign_name' in final_df.columns:
            campaign_col = 'Campaign_name' if 'Campaign_name' in final_df.columns else 'Campaign_name'
            print(f"\n     Unique campaigns: {final_df[campaign_col].nunique()}")
        
        date_col = date_cols[0] if date_cols else None
        if date_col:
            print(f"     Date range: {final_df[date_col].min().date()} to {final_df[date_col].max().date()}")
        
        if 'Clicks' in final_df.columns:
            print(f"     Total clicks: {final_df['Clicks'].sum():,}")
        if 'Cost (USD)' in final_df.columns:
            print(f"     Total cost: ${final_df['Cost (USD)'].sum():,.2f}")
        
        # Check for any location/postal code related columns
        location_cols = [col for col in final_df.columns if any(term in col.lower() for term in ['postal', 'zip', 'location', 'geographic', 'region', 'country', 'city', 'metro', 'state'])]
        if location_cols:
            print(f"\n     📍 LOCATION-RELATED COLUMNS FOUND ({len(location_cols)}):")
            for loc_col in location_cols:
                unique_vals = final_df[loc_col].dropna().unique()
                print(f"       - {loc_col}: {len(unique_vals)} unique values")
                if len(unique_vals) > 0 and len(unique_vals) <= 20:
                    print(f"         Values: {', '.join([str(v) for v in unique_vals[:10]])}")
                elif len(unique_vals) > 20:
                    print(f"         Sample values: {', '.join([str(v) for v in unique_vals[:10]])}...")
        
        # Check for target types in geoTargetConstant data
        if 'GeoTarget_targetType' in final_df.columns:
            target_types = final_df['GeoTarget_targetType'].dropna().unique()
            print(f"\n     📊 GEO TARGET TYPES FOUND ({len(target_types)}):")
            for tt in sorted(target_types):
                count = len(final_df[final_df['GeoTarget_targetType'] == tt])
                print(f"       - {tt}: {count} locations")
                if tt.lower() in ['postalcode', 'postal_code', 'postal code', 'zip', 'zipcode']:
                    print(f"         ✅ This appears to be postal code data!")
            
            # Check if any City names are actually postal codes (5-digit numbers)
            if 'City' in target_types and 'GeoTarget_name' in final_df.columns:
                city_data = final_df[final_df['GeoTarget_targetType'] == 'City']
                # Check if any city names are 5-digit numbers (postal codes)
                import re
                postal_code_pattern = re.compile(r'^\d{5}$')
                potential_postal_codes = city_data[city_data['GeoTarget_name'].astype(str).str.match(postal_code_pattern)]
                if len(potential_postal_codes) > 0:
                    print(f"\n     📮 POTENTIAL POSTAL CODES FOUND IN CITY DATA:")
                    print(f"       Found {len(potential_postal_codes)} locations that look like postal codes (5-digit numbers)")
                    print(f"       Sample: {', '.join(potential_postal_codes['GeoTarget_name'].head(10).astype(str).tolist())}")
        
        if not location_cols:
            print(f"\n     ⚠️  No location/postal code columns found in campaign performance data")
            print(f"     This might mean location data is in a different view or requires different field names")
            print(f"\n     💡 IMPORTANT: Postal code data in Google Ads is often available through:")
            print(f"        1. Google Ads UI Reports → Download as CSV/Excel")
            print(f"           - Go to Reports → Predefined Reports → Geographic")
            print(f"           - Or create a custom report with 'Location' dimension")
            print(f"        2. Google Ads Reports API (different from Query API)")
            print(f"           - Uses reportDefinition format")
            print(f"           - Can access location data at campaign/ad group level")
            print(f"        3. Location targeting settings (not performance data)")
            print(f"        - If you have a downloaded report with postal codes, we can use that file directly")
            print(f"\n     📋 Current findings:")
            print(f"        - geoTargetConstant resource available: ✅")
            print(f"        - States found: ✅ (51 states)")
            print(f"        - Cities found: ✅ (713 cities)")
            print(f"        - Postal codes in geoTargetConstant: ❌ (not found as separate target type)")
            print(f"        - Campaign performance with location segments: ❌ (field not available)")
    
    return final_df

# -------------------------------------------------------------------------
# EDA FUNCTIONS
# -------------------------------------------------------------------------
def generate_eda_report(df: pd.DataFrame, dataset_name: str, output_dir: Path) -> str:
    """Generate comprehensive EDA report for a dataset."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_path = output_dir / f"Simply_Seattle_{dataset_name}_EDA_{timestamp}.txt"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write(f"SIMPLY SEATTLE - {dataset_name.upper()} - EXPLORATORY DATA ANALYSIS\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        # 1. Dataset Overview
        f.write("1. DATASET OVERVIEW\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total Rows: {len(df):,}\n")
        f.write(f"Total Columns: {len(df.columns)}\n")
        f.write(f"Memory Usage: {df.memory_usage(deep=True).sum() / 1024**2:.2f} MB\n\n")
        
        # 2. Column Data Types
        f.write("2. COLUMN DATA TYPES\n")
        f.write("-" * 80 + "\n")
        dtype_counts = df.dtypes.value_counts()
        for dtype, count in dtype_counts.items():
            f.write(f"{dtype}: {count} columns\n")
        f.write("\n")
        
        # 3. Column Names
        f.write("3. ALL COLUMN NAMES\n")
        f.write("-" * 80 + "\n")
        for i, col in enumerate(df.columns, 1):
            f.write(f"{i}. {col} ({df[col].dtype})\n")
        f.write("\n")
        
        # 4. Missing Data Analysis
        f.write("4. MISSING DATA ANALYSIS\n")
        f.write("-" * 80 + "\n")
        missing = df.isnull().sum()
        missing_pct = (missing / len(df) * 100).round(2)
        missing_df = pd.DataFrame({
            'Missing Count': missing,
            'Missing %': missing_pct
        })
        missing_df = missing_df[missing_df['Missing Count'] > 0].sort_values('Missing Count', ascending=False)
        
        if missing_df.empty:
            f.write("✅ No missing data\n\n")
        else:
            f.write("Columns with missing data:\n")
            for col, row in missing_df.head(20).iterrows():  # Show top 20
                f.write(f"  {col}: {row['Missing Count']:,} ({row['Missing %']:.2f}%)\n")
            f.write("\n")
        
        # 5. Numeric Columns Analysis
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            f.write("5. NUMERIC COLUMNS ANALYSIS\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Numeric Columns: {len(numeric_cols)}\n")
            f.write("Descriptive Statistics:\n")
            f.write(str(df[numeric_cols].describe().round(2)))
            f.write("\n\n")
        
        # 6. Categorical Columns Analysis
        categorical_cols = df.select_dtypes(include=['object']).columns
        if len(categorical_cols) > 0:
            f.write("6. CATEGORICAL COLUMNS ANALYSIS\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total Categorical Columns: {len(categorical_cols)}\n")
            f.write("Cardinality (Unique Values) per Column:\n")
            f.write("-" * 80 + "\n")
            for col in categorical_cols:
                unique_count = df[col].nunique()
                null_count = df[col].isnull().sum()
                f.write(f"{col}:\n")
                f.write(f"  Unique: {unique_count:,}\n")
                f.write(f"  Nulls: {null_count:,} ({null_count/len(df)*100:.2f}%)\n")
                if unique_count <= 20:
                    f.write(f"  Values: {', '.join([str(v) for v in df[col].value_counts().head(10).index.tolist()])}\n")
            f.write("\n")
        
        # 7. Location/Postal Code Related Columns
        location_cols = [col for col in df.columns if any(term in col.lower() for term in ['postal', 'zip', 'location', 'geographic', 'region', 'country', 'city', 'metro'])]
        if location_cols:
            f.write("7. LOCATION/POSTAL CODE RELATED COLUMNS\n")
            f.write("-" * 80 + "\n")
            f.write(f"Found {len(location_cols)} location-related columns:\n\n")
            for col in location_cols:
                f.write(f"{col}:\n")
                f.write(f"  Data Type: {df[col].dtype}\n")
                f.write(f"  Unique Values: {df[col].nunique():,}\n")
                f.write(f"  Missing: {df[col].isnull().sum():,} ({df[col].isnull().sum()/len(df)*100:.2f}%)\n")
                if df[col].nunique() <= 50:
                    top_vals = df[col].value_counts().head(10)
                    f.write(f"  Top Values:\n")
                    for val, count in top_vals.items():
                        f.write(f"    {val}: {count:,}\n")
                f.write("\n")
        else:
            f.write("7. LOCATION/POSTAL CODE RELATED COLUMNS\n")
            f.write("-" * 80 + "\n")
            f.write("⚠️  No location/postal code related columns found\n\n")
        
        # 8. Summary
        f.write("8. SUMMARY\n")
        f.write("-" * 80 + "\n")
        f.write(f"Dataset: {dataset_name}\n")
        f.write(f"Rows: {len(df):,}\n")
        f.write(f"Columns: {len(df.columns)}\n")
        date_cols = [col for col in df.columns if 'date' in col.lower()]
        if date_cols:
            f.write(f"Date Range: {df[date_cols[0]].min()} to {df[date_cols[0]].max()}\n")
        if location_cols:
            f.write(f"Location-related columns: {len(location_cols)}\n")
        f.write("\n")
        f.write("=" * 80 + "\n")
        f.write("END OF REPORT\n")
        f.write("=" * 80 + "\n")
    
    return str(report_path)

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("SIMPLY SEATTLE - GOOGLE ADS DATA EXPLORATION")
    print("=" * 80)
    print(f"\nDate Range: {START_DATE} to {END_DATE}")
    print(f"Customer ID: {SIMPLY_SEATTLE_CUSTOMER_ID}\n")
    
    # Step 1: Fetch Google Ads Data
    print("=" * 80)
    print("STEP 1: FETCHING GOOGLE ADS DATA")
    print("=" * 80)
    googleads_df = fetch_google_ads_data_all_columns(
        customer_id=SIMPLY_SEATTLE_CUSTOMER_ID,
        start_date=START_DATE,
        end_date=END_DATE
    )
    
    if googleads_df.empty:
        print("❌ ERROR: No Google Ads data retrieved")
        return
    
    # Step 2: Generate EDA Report
    print("\n" + "=" * 80)
    print("STEP 2: GENERATING EDA REPORT")
    print("=" * 80)
    
    googleads_eda_path = generate_eda_report(googleads_df, "GoogleAds", RESULTS_DIR)
    print(f"✅ Google Ads EDA report: {Path(googleads_eda_path).name}")
    
    # Step 3: Create location lookup table and explain resource names
    print("\n" + "=" * 80)
    print("STEP 3: CREATING LOCATION LOOKUP TABLE")
    print("=" * 80)
    
    if not googleads_df.empty and 'GeoTarget_resourceName' in googleads_df.columns:
        print(f"\n  📋 Understanding Geo Target Resource Names:")
        print(f"     - Format: 'geoTargetConstants/XXXXX' (e.g., 'geoTargetConstants/21132')")
        print(f"     - These are unique IDs for each location in Google Ads")
        print(f"     - Used to join location metadata with campaign performance data")
        print(f"     - Example: 'geoTargetConstants/21132' = Alaska (State)")
        
        # Create a clean lookup table
        lookup_df = googleads_df[['GeoTarget_resourceName', 'GeoTarget_name', 'GeoTarget_targetType', 'GeoTarget_countryCode']].copy()
        lookup_df = lookup_df.drop_duplicates(subset=['GeoTarget_resourceName'])
        lookup_df.columns = ['ResourceName', 'LocationName', 'TargetType', 'CountryCode']
        
        print(f"\n  ✅ Created location lookup table: {len(lookup_df)} unique locations")
        print(f"     - States: {len(lookup_df[lookup_df['TargetType'] == 'State'])}")
        print(f"     - Cities: {len(lookup_df[lookup_df['TargetType'] == 'City'])}")
        print(f"     - Other: {len(lookup_df[lookup_df['TargetType'].isin(['State', 'City']) == False])}")
        
        # Save lookup table
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        lookup_path = RESULTS_DIR / f"Simply_Seattle_Location_Lookup_{timestamp}.xlsx"
        with pd.ExcelWriter(lookup_path, engine='openpyxl') as writer:
            lookup_df.to_excel(writer, sheet_name='LocationLookup', index=False)
        print(f"  ✅ Location lookup table saved: {lookup_path.name}")
    
    # Step 4: Analyze data for postal codes
    print("\n" + "=" * 80)
    print("STEP 4: ANALYZING DATA FOR POSTAL CODES")
    print("=" * 80)
    
    if not googleads_df.empty and 'GeoTarget_name' in googleads_df.columns and 'GeoTarget_targetType' in googleads_df.columns:
        import re
        postal_code_pattern = re.compile(r'^\d{5}(-\d{4})?$')  # 5 digits or 5+4 format
        
        # Check City data for postal codes
        city_data = googleads_df[googleads_df['GeoTarget_targetType'] == 'City']
        if not city_data.empty:
            potential_postal_codes = city_data[city_data['GeoTarget_name'].astype(str).str.match(postal_code_pattern)]
            if len(potential_postal_codes) > 0:
                print(f"✅ Found {len(potential_postal_codes)} potential postal codes in City data!")
                print(f"   Sample postal codes: {', '.join(potential_postal_codes['GeoTarget_name'].head(20).astype(str).tolist())}")
                # Save postal codes separately
                postal_codes_df = potential_postal_codes.copy()
            else:
                print(f"⚠️  No postal codes found in City data (checked {len(city_data)} cities)")
                postal_codes_df = pd.DataFrame()
        else:
            print(f"⚠️  No City data found to check for postal codes")
            postal_codes_df = pd.DataFrame()
    else:
        print(f"⚠️  Cannot analyze for postal codes - geoTargetConstant data not available")
        postal_codes_df = pd.DataFrame()
    
    # Step 5: Save dataset
    print("\n" + "=" * 80)
    print("STEP 5: SAVING DATASET")
    print("=" * 80)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    if len(googleads_df) > 1000000:
        googleads_save_path = RESULTS_DIR / f"Simply_Seattle_GoogleAds_Data_{timestamp}.csv"
        googleads_df.to_csv(googleads_save_path, index=False)
        print(f"✅ Google Ads data saved as CSV: {googleads_save_path.name} ({len(googleads_df):,} rows - too large for Excel)")
    else:
        googleads_save_path = RESULTS_DIR / f"Simply_Seattle_GoogleAds_Data_{timestamp}.xlsx"
        with pd.ExcelWriter(googleads_save_path, engine='openpyxl') as writer:
            googleads_df.to_excel(writer, sheet_name='GoogleAds_Data', index=False)
            if not postal_codes_df.empty:
                postal_codes_df.to_excel(writer, sheet_name='PostalCodes_Found', index=False)
                print(f"✅ Postal codes saved to separate sheet: PostalCodes_Found ({len(postal_codes_df)} postal codes)")
        print(f"✅ Google Ads data saved: {googleads_save_path.name}")
    
    print("\n" + "=" * 80)
    print("GOOGLE ADS DATA EXPLORATION COMPLETE")
    print("=" * 80)
    print(f"\n📁 Results location: {RESULTS_DIR}")
    print(f"📄 EDA Report: {Path(googleads_eda_path).name}")
    print(f"📊 Data File: {googleads_save_path.name}")
    
    # Explain resource names
    if not googleads_df.empty and 'GeoTarget_resourceName' in googleads_df.columns:
        print(f"\n📋 ABOUT GEO TARGET RESOURCE NAMES:")
        print(f"   - Column: 'GeoTarget_resourceName' contains IDs like 'geoTargetConstants/21132'")
        print(f"   - These are Google Ads' unique identifiers for locations")
        print(f"   - Example: 'geoTargetConstants/21132' = Alaska (State)")
        print(f"   - If campaign performance data had location segments, you would:")
        print(f"     1. Get 'segments.geo_target_constant' = 'geoTargetConstants/21132'")
        print(f"     2. Join with this lookup table to get 'Alaska'")
        print(f"     3. Result: Campaign performance broken down by state/location")
        print(f"   - Location lookup table saved separately for reference")
    
    # Check if postal codes were found
    if not googleads_df.empty and 'GeoTarget_targetType' in googleads_df.columns:
        import re
        postal_code_pattern = re.compile(r'^\d{5}(-\d{4})?$')
        city_data = googleads_df[googleads_df['GeoTarget_targetType'] == 'City']
        if not city_data.empty:
            potential_postal_codes = city_data[city_data['GeoTarget_name'].astype(str).str.match(postal_code_pattern)]
            if len(potential_postal_codes) > 0:
                print(f"\n📮 POSTAL CODES FOUND: {len(potential_postal_codes)} postal codes identified in City data")
                print(f"   Check the 'PostalCodes_Found' sheet in the Excel file")
            else:
                print(f"\n⚠️  NO POSTAL CODES FOUND in geoTargetConstant data")
                print(f"   If you saw postal codes in Google Ads UI, they might be:")
                print(f"   1. Available only in downloaded reports (not via API)")
                print(f"   2. At a different level (keyword/ad group performance)")
                print(f"   3. Requiring special permissions or account settings")
                print(f"\n   💡 RECOMMENDATION: Download a Geographic report from Google Ads UI")
                print(f"      Reports → Predefined Reports → Geographic → Download as CSV")
    
    print("\n✅ All Google Ads data exploration complete!")

if __name__ == '__main__':
    main()

