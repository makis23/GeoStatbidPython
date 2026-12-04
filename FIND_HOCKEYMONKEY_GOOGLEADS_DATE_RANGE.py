"""Find the date range of available Google Ads data for HockeyMonkey.

This script queries the Google Ads API to determine the earliest and latest
dates where data exists for HockeyMonkey.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import requests
import yaml

###############################################################################
# CONFIGURATION
###############################################################################

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
CREDENTIALS_PATH = OUTPUT_DIR / "credentials.json"
CONFIG_PATH = OUTPUT_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"

# HockeyMonkey Google Ads Customer ID
HOCKEYMONKEY_CUSTOMER_ID = "8349021709"

###############################################################################
# HELPERS
###############################################################################


def load_oauth_config() -> Dict[str, str]:
    """Load OAuth configuration from credentials.json and google-ads.yaml."""
    if not CREDENTIALS_PATH.exists() or not CONFIG_PATH.exists():
        raise FileNotFoundError(
            "Missing credentials.json or google-ads.yaml in GeoStatbidPython directory."
        )
    creds = json.loads(CREDENTIALS_PATH.read_text())
    config = yaml.safe_load(CONFIG_PATH.read_text())

    client_id = creds["installed"]["client_id"]
    client_secret = creds["installed"]["client_secret"]
    refresh_token = config.get("refresh_token", "")
    developer_token = config["developer_token"]
    login_customer_id = config.get("login_customer_id")

    if not refresh_token or "NEED_TO_RUN" in refresh_token:
        raise RuntimeError("google-ads.yaml is missing a valid refresh_token.")

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token using refresh token."""
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    response = requests.post(TOKEN_URL, data=payload, timeout=30)
    response.raise_for_status()
    return response.json()["access_token"]


def google_ads_request(
    endpoint: str,
    access_token: str,
    developer_token: str,
    login_customer_id: Optional[str] = None,
    payload: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    """Make a request to Google Ads API."""
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": developer_token,
        "Content-Type": "application/json",
    }
    if login_customer_id:
        headers["login-customer-id"] = login_customer_id.replace("-", "")

    url = f"{GOOGLE_ADS_BASE}/{endpoint}"
    
    response = requests.post(
        url,
        headers=headers,
        json=payload or {},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def find_earliest_date(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    resource: str = "campaign",
) -> Optional[date]:
    """Find the earliest date with data."""
    
    # Query with a very wide date range, ordered by date ascending, limit 1
    # Go back 5 years to find earliest data
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=5*365)
    
    query = f"""
        SELECT
          segments.date
        FROM {resource}
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND metrics.impressions > 0
        ORDER BY segments.date ASC
        LIMIT 1
    """
    
    customer_path = customer_id.replace("-", "")
    payload = {"query": query}
    
    try:
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        results = data.get("results", [])
        if results and len(results) > 0:
            segments = results[0].get("segments", {})
            date_str = segments.get("date")
            if date_str:
                return datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception as e:
        print(f"    ⚠️  Error finding earliest date: {e}")
    
    return None


def find_latest_date(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    resource: str = "campaign",
) -> Optional[date]:
    """Find the latest date with data."""
    
    # Query with a very wide date range, ordered by date descending, limit 1
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=5*365)
    
    query = f"""
        SELECT
          segments.date
        FROM {resource}
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND metrics.impressions > 0
        ORDER BY segments.date DESC
        LIMIT 1
    """
    
    customer_path = customer_id.replace("-", "")
    payload = {"query": query}
    
    try:
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        results = data.get("results", [])
        if results and len(results) > 0:
            segments = results[0].get("segments", {})
            date_str = segments.get("date")
            if date_str:
                return datetime.strptime(date_str, "%Y-%m-%d").date()
    except Exception as e:
        print(f"    ⚠️  Error finding latest date: {e}")
    
    return None


def get_all_unique_dates(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    resource: str = "campaign",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[date]:
    """Get all unique dates that have data."""
    
    if start_date is None:
        start_date = date.today() - timedelta(days=5*365)
    if end_date is None:
        end_date = date.today() - timedelta(days=1)
    
    query = f"""
        SELECT
          segments.date
        FROM {resource}
        WHERE segments.date >= '{start_date:%Y-%m-%d}'
          AND segments.date <= '{end_date:%Y-%m-%d}'
          AND metrics.impressions > 0
        ORDER BY segments.date ASC
    """
    
    dates: List[date] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    while True:
        payload: Dict[str, object] = {"query": query}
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
            
            for result in data.get("results", []):
                segments = result.get("segments", {})
                date_str = segments.get("date")
                if date_str:
                    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
                    if date_obj not in dates:
                        dates.append(date_obj)
            
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        
        except Exception as e:
            print(f"    ⚠️  Error fetching dates: {e}")
            break
    
    return sorted(dates)


def main():
    """Main function to find date range."""
    print("\n" + "=" * 80)
    print("FIND GOOGLE ADS DATE RANGE - HOCKEYMONKEY")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Customer ID: {HOCKEYMONKEY_CUSTOMER_ID}\n")
    
    try:
        # Load configuration
        print("STEP 1: Loading Google Ads configuration...")
        config = load_oauth_config()
        print("  ✓ Configuration loaded\n")
        
        # Fetch access token
        print("STEP 2: Authenticating with Google Ads API...")
        access_token = fetch_access_token(config)
        print("  ✓ Access token obtained\n")
        
        # Find date range for different resources
        resources = [
            ("Campaign", "campaign"),
            ("Shopping Performance", "shopping_performance_view"),
            ("Keyword View", "keyword_view"),
            ("Ad Group", "ad_group"),
        ]
        
        print("STEP 3: Finding date ranges for each resource...\n")
        
        results = {}
        
        for resource_name, resource_query in resources:
            print(f"  Analyzing {resource_name}...")
            
            earliest = find_earliest_date(
                HOCKEYMONKEY_CUSTOMER_ID, config, access_token, resource_query
            )
            latest = find_latest_date(
                HOCKEYMONKEY_CUSTOMER_ID, config, access_token, resource_query
            )
            
            if earliest and latest:
                days_span = (latest - earliest).days + 1
                results[resource_name] = {
                    "earliest": earliest,
                    "latest": latest,
                    "days": days_span,
                }
                print(f"    ✓ {resource_name}:")
                print(f"      Earliest: {earliest:%Y-%m-%d}")
                print(f"      Latest: {latest:%Y-%m-%d}")
                print(f"      Span: {days_span:,} days")
            else:
                print(f"    ⚠️  No data found for {resource_name}")
            
            print()
        
        # Overall summary
        print("=" * 80)
        print("SUMMARY")
        print("=" * 80)
        
        if results:
            all_earliest = min(r["earliest"] for r in results.values())
            all_latest = max(r["latest"] for r in results.values())
            total_days = (all_latest - all_earliest).days + 1
            
            print(f"\nOverall Date Range:")
            print(f"  Earliest Date: {all_earliest:%Y-%m-%d}")
            print(f"  Latest Date: {all_latest:%Y-%m-%d}")
            print(f"  Total Span: {total_days:,} days")
            print(f"  Years: {total_days / 365.25:.1f} years")
            
            print(f"\nBy Resource:")
            for resource_name, data in sorted(results.items()):
                print(f"  {resource_name}:")
                print(f"    {data['earliest']:%Y-%m-%d} to {data['latest']:%Y-%m-%d} ({data['days']:,} days)")
        
        print("\n" + "=" * 80)
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
