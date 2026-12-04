"""Export actual Google Ads data for HockeyMonkey - October 2025.

This script queries actual Google Ads data with comprehensive dimensions
and metrics for October 2025 and exports to Excel with multiple sheets.
Joins with GA4 data to add product names (itemName).
"""

from __future__ import annotations

import json
import pickle
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import requests
import yaml
try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False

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

# HockeyMonkey GA4 Property ID (for product names) - from unified pipeline
HOCKEYMONKEY_GA4_ID = "338496321"

# Date range: October 2024 (use dates that have data - same as unified pipeline)
# Using dates up to Oct 27, 2024 (unified pipeline uses end_date = date(2024, 10, 28) - timedelta(days=1))
START_DATE = date(2024, 10, 1)
END_DATE = date(2024, 10, 27)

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
    
    # Better error handling
    if response.status_code != 200:
        try:
            error_detail = response.json()
            print(f"    ✗ API Error: {error_detail}")
        except:
            print(f"    ✗ API Error: {response.text[:500]}")
    
    response.raise_for_status()
    return response.json()


def fetch_campaign_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch campaign-level data with comprehensive dimensions and metrics."""
    
    query = f"""
        SELECT
          campaign.id,
          campaign.name,
          campaign.status,
          campaign.advertising_channel_type,
          campaign.advertising_channel_sub_type,
          segments.date,
          segments.device,
          metrics.impressions,
          metrics.clicks,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM campaign
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
    """
    
    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching campaign data for {start_date} to {end_date}...")
    
    while True:
        payload: Dict[str, object] = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            
            rows.append({
                "Date": segments.get("date"),
                "Campaign ID": campaign.get("id"),
                "Campaign Name": campaign.get("name", ""),
                "Campaign Status": campaign.get("status"),
                "Channel Type": campaign.get("advertisingChannelType"),
                "Channel Sub Type": campaign.get("advertisingChannelSubType"),
                "Device": segments.get("device"),
                "Impressions": float(metrics.get("impressions", 0) or 0),
                "Clicks": float(metrics.get("clicks", 0) or 0),
                "Cost (USD)": float(metrics.get("costMicros", 0) or 0) / 1_000_000,
                "Conversions": float(metrics.get("conversions", 0) or 0.0),
                "Conversion Value (USD)": float(metrics.get("conversionsValue", 0) or 0.0),
                "CTR (%)": float(metrics.get("ctr", 0) or 0.0) * 100 if metrics.get("ctr") else 0.0,
                "Avg CPC (USD)": float(metrics.get("averageCpc", 0) or 0.0) / 1_000_000 if metrics.get("averageCpc") else 0.0,
            })
        
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        
        print(f"    Fetched {len(rows)} rows...")
    
    print(f"  ✓ Retrieved {len(rows)} campaign rows")
    return pd.DataFrame(rows)


def fetch_shopping_performance_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch shopping performance view data."""
    
    query = f"""
        SELECT
          campaign.name,
          segments.date,
          segments.device,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
    """
    
    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching shopping performance data for {start_date} to {end_date}...")
    
    while True:
        payload: Dict[str, object] = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            
            rows.append({
                "Date": segments.get("date"),
                "Campaign Name": campaign.get("name", ""),
                "Device": segments.get("device"),
                "Impressions": float(metrics.get("impressions", 0) or 0),
                "Clicks": float(metrics.get("clicks", 0) or 0),
                "Cost (USD)": float(metrics.get("costMicros", 0) or 0) / 1_000_000,
                "Conversions": float(metrics.get("conversions", 0) or 0.0),
                "Conversion Value (USD)": float(metrics.get("conversionsValue", 0) or 0.0),
                "CTR (%)": float(metrics.get("ctr", 0) or 0.0) * 100,
                "Avg CPC (USD)": float(metrics.get("averageCpc", 0) or 0.0) / 1_000_000,
            })
        
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        
        print(f"    Fetched {len(rows)} rows...")
    
    print(f"  ✓ Retrieved {len(rows)} shopping performance rows")
    return pd.DataFrame(rows)


def ga4_authenticate():
    """Authenticate with GA4 API."""
    SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]
    creds = None
    
    secrets_dir = Path(r"C:\Users\User\Documents\GeoStatbid") / ".secrets"
    secrets_dir.mkdir(exist_ok=True)
    python_token_path = secrets_dir / "python_ga4_token.pickle"
    
    if python_token_path.exists():
        with open(python_token_path, "rb") as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets = Path(r"C:\Users\User\Documents\GeoStatbid") / "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(python_token_path, "wb") as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)


def fetch_ga4_product_data(
    ga4_id: str,
    client: BetaAnalyticsDataClient,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch GA4 product data with itemName for the date range."""
    from google.api_core import exceptions as api_exceptions
    
    print(f"  Fetching GA4 product data (itemName) for {start_date} to {end_date}...")
    
    try:
        request = RunReportRequest(
            property=f"properties/{ga4_id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name="itemName"),
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased"),
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=100000
        )
        
        response = client.run_report(request)
        
        rows = []
        for row in response.rows:
            rows.append({
                "Date": row.dimension_values[0].value,
                "Product Name": row.dimension_values[1].value,
                "Item Revenue": float(row.metric_values[0].value),
                "Items Purchased": float(row.metric_values[1].value),
            })
        
        df = pd.DataFrame(rows)
        df["Date"] = pd.to_datetime(df["Date"]).dt.strftime("%Y-%m-%d")
        df["Product Name"] = df["Product Name"].replace(["(not set)", "", None], "Uncategorized")
        df["Product Name"] = df["Product Name"].fillna("Uncategorized")
        
        print(f"  ✓ Retrieved {len(df)} GA4 product rows")
        return df
        
    except api_exceptions.PermissionDenied as e:
        print(f"  ⚠️  Permission denied for GA4 property {ga4_id}: {e}")
        print(f"  Returning empty DataFrame")
        return pd.DataFrame()
    except Exception as e:
        print(f"  ⚠️  Error fetching GA4 product data: {e}")
        print(f"  Returning empty DataFrame")
        return pd.DataFrame()


def fetch_product_performance_data_with_ga4_join(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    ga4_id: str,
    ga4_client: BetaAnalyticsDataClient,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch Google Ads shopping performance data and join with GA4 product names."""
    
    # Step 1: Fetch Google Ads shopping performance data (campaign level)
    query = f"""
        SELECT
          campaign.name,
          segments.date,
          segments.device,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
    """
    
    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Step 1: Fetching Google Ads shopping performance data...")
    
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
        except Exception as e:
            print(f"    ⚠️  Error fetching Google Ads data: {e}")
            break
        
        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            
            rows.append({
                "Date": segments.get("date"),
                "Campaign Name": campaign.get("name", ""),
                "Device": segments.get("device"),
                "Impressions": float(metrics.get("impressions", 0) or 0),
                "Clicks": float(metrics.get("clicks", 0) or 0),
                "Cost (USD)": float(metrics.get("costMicros", 0) or 0) / 1_000_000,
                "Conversions": float(metrics.get("conversions", 0) or 0.0),
                "Conversion Value (USD)": float(metrics.get("conversionsValue", 0) or 0.0),
                "CTR (%)": float(metrics.get("ctr", 0) or 0.0) * 100 if metrics.get("ctr") else 0.0,
                "Avg CPC (USD)": float(metrics.get("averageCpc", 0) or 0.0) / 1_000_000 if metrics.get("averageCpc") else 0.0,
            })
        
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        
        print(f"    Fetched {len(rows)} Google Ads rows...")
    
    print(f"  ✓ Retrieved {len(rows)} Google Ads shopping performance rows")
    
    if not rows:
        return pd.DataFrame()
    
    googleads_df = pd.DataFrame(rows)
    
    # Step 2: Fetch GA4 product data
    print(f"\n  Step 2: Fetching GA4 product data...")
    try:
        ga4_df = fetch_ga4_product_data(ga4_id, ga4_client, start_date, end_date)
    except Exception as e:
        print(f"  ⚠️  Failed to fetch GA4 product data: {e}")
        ga4_df = pd.DataFrame()
    
    if ga4_df.empty:
        print(f"  ⚠️  No GA4 product data found - returning Google Ads data only")
        return googleads_df
    
    # Step 3: Join on Date (aggregate GA4 by date to get product list per date)
    print(f"\n  Step 3: Joining Google Ads data with GA4 product names...")
    
    # Aggregate GA4 by date to get all products that had purchases that day
    ga4_by_date = ga4_df.groupby("Date").agg({
        "Product Name": lambda x: ", ".join(x.unique()),
        "Item Revenue": "sum",
        "Items Purchased": "sum",
    }).reset_index()
    ga4_by_date.columns = ["Date", "Products", "GA4 Revenue", "GA4 Purchases"]
    
    # Join with Google Ads data
    merged_df = googleads_df.merge(ga4_by_date, on="Date", how="left")
    
    print(f"  ✓ Joined {len(merged_df)} rows with product names")
    
    return merged_df


def fetch_keyword_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch keyword view data."""
    
    query = f"""
        SELECT
          campaign.name,
          ad_group.name,
          ad_group_criterion.keyword.text,
          ad_group_criterion.keyword.match_type,
          segments.date,
          segments.device,
          metrics.impressions,
          metrics.clicks,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM keyword_view
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name, ad_group.name
    """
    
    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching keyword data for {start_date} to {end_date}...")
    
    while True:
        payload: Dict[str, object] = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            ad_group = result.get("adGroup", {})
            criterion = result.get("adGroupCriterion", {})
            keyword = criterion.get("keyword", {}) if criterion else {}
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            
            rows.append({
                "Date": segments.get("date"),
                "Campaign Name": campaign.get("name", ""),
                "Ad Group Name": ad_group.get("name", ""),
                "Keyword": keyword.get("text", ""),
                "Match Type": keyword.get("matchType"),
                "Device": segments.get("device"),
                "Impressions": float(metrics.get("impressions", 0) or 0),
                "Clicks": float(metrics.get("clicks", 0) or 0),
                "Cost (USD)": float(metrics.get("costMicros", 0) or 0) / 1_000_000,
                "Conversions": float(metrics.get("conversions", 0) or 0.0),
                "Conversion Value (USD)": float(metrics.get("conversionsValue", 0) or 0.0),
                "CTR (%)": float(metrics.get("ctr", 0) or 0.0) * 100,
                "Avg CPC (USD)": float(metrics.get("averageCpc", 0) or 0.0) / 1_000_000,
            })
        
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        
        print(f"    Fetched {len(rows)} rows...")
    
    print(f"  ✓ Retrieved {len(rows)} keyword rows")
    return pd.DataFrame(rows)


def fetch_ad_group_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Fetch ad group-level data."""
    
    query = f"""
        SELECT
          campaign.name,
          ad_group.id,
          ad_group.name,
          ad_group.status,
          ad_group.type,
          segments.date,
          segments.device,
          metrics.impressions,
          metrics.clicks,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value,
          metrics.ctr,
          metrics.average_cpc
        FROM ad_group
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name, ad_group.name
    """
    
    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")
    
    print(f"  Fetching ad group data for {start_date} to {end_date}...")
    
    while True:
        payload: Dict[str, object] = {"query": query}
        if page_token:
            payload["pageToken"] = page_token
        
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            ad_group = result.get("adGroup", {})
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            
            rows.append({
                "Date": segments.get("date"),
                "Campaign Name": campaign.get("name", ""),
                "Ad Group ID": ad_group.get("id"),
                "Ad Group Name": ad_group.get("name", ""),
                "Ad Group Status": ad_group.get("status"),
                "Ad Group Type": ad_group.get("type"),
                "Device": segments.get("device"),
                "Impressions": float(metrics.get("impressions", 0) or 0),
                "Clicks": float(metrics.get("clicks", 0) or 0),
                "Cost (USD)": float(metrics.get("costMicros", 0) or 0) / 1_000_000,
                "Conversions": float(metrics.get("conversions", 0) or 0.0),
                "Conversion Value (USD)": float(metrics.get("conversionsValue", 0) or 0.0),
                "CTR (%)": float(metrics.get("ctr", 0) or 0.0) * 100,
                "Avg CPC (USD)": float(metrics.get("averageCpc", 0) or 0.0) / 1_000_000,
            })
        
        page_token = data.get("nextPageToken")
        if not page_token:
            break
        
        print(f"    Fetched {len(rows)} rows...")
    
    print(f"  ✓ Retrieved {len(rows)} ad group rows")
    return pd.DataFrame(rows)


def export_to_excel(
    campaign_df: pd.DataFrame,
    shopping_df: pd.DataFrame,
    keyword_df: pd.DataFrame,
    ad_group_df: pd.DataFrame,
    product_df: pd.DataFrame,
    output_path: Path,
) -> None:
    """Export all data to Excel with separate sheets."""
    print(f"\n  Exporting to Excel: {output_path.name}")
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Campaign data
        if not campaign_df.empty:
            campaign_df.to_excel(writer, sheet_name="Campaign Data", index=False)
            print(f"    ✓ Created sheet: Campaign Data ({len(campaign_df)} rows)")
        
        # Shopping performance data
        if not shopping_df.empty:
            shopping_df.to_excel(writer, sheet_name="Shopping Performance", index=False)
            print(f"    ✓ Created sheet: Shopping Performance ({len(shopping_df)} rows)")
        
        # Keyword data
        if not keyword_df.empty:
            keyword_df.to_excel(writer, sheet_name="Keyword Data", index=False)
            print(f"    ✓ Created sheet: Keyword Data ({len(keyword_df)} rows)")
        
        # Ad group data
        if not ad_group_df.empty:
            ad_group_df.to_excel(writer, sheet_name="Ad Group Data", index=False)
            print(f"    ✓ Created sheet: Ad Group Data ({len(ad_group_df)} rows)")
        
        # Product-level performance data with GA4 product names (new)
        if not product_df.empty:
            product_df.to_excel(writer, sheet_name="Product Performance", index=False)
            print(f"    ✓ Created sheet: Product Performance ({len(product_df)} rows)")
            
            # Summary by Date (showing products per day)
            if "Products" in product_df.columns:
                daily_product_summary = product_df.groupby("Date").agg({
                    "Impressions": "sum",
                    "Clicks": "sum",
                    "Cost (USD)": "sum",
                    "Conversions": "sum",
                    "Conversion Value (USD)": "sum",
                    "Products": "first",  # Show products for that day
                }).reset_index()
                daily_product_summary["CTR (%)"] = (daily_product_summary["Clicks"] / daily_product_summary["Impressions"].clip(lower=1)) * 100
                daily_product_summary["Avg CPC (USD)"] = daily_product_summary["Cost (USD)"] / daily_product_summary["Clicks"].clip(lower=1)
                daily_product_summary["ROAS"] = daily_product_summary["Conversion Value (USD)"] / daily_product_summary["Cost (USD)"].clip(lower=0.01)
                daily_product_summary.to_excel(writer, sheet_name="Daily with Products", index=False)
                print(f"    ✓ Created sheet: Daily with Products ({len(daily_product_summary)} days)")
            
            # Create expanded product-level sheet by splitting product names
            if "Products" in product_df.columns and product_df["Products"].notna().any():
                # Split products column and create one row per product
                expanded_rows = []
                for _, row in product_df.iterrows():
                    if pd.notna(row.get("Products")) and row.get("Products"):
                        products = str(row["Products"]).split(", ")
                        for product in products:
                            if product and product != "Uncategorized":
                                new_row = row.copy()
                                new_row["Product Name"] = product
                                expanded_rows.append(new_row)
                
                if expanded_rows:
                    expanded_df = pd.DataFrame(expanded_rows)
                    expanded_df = expanded_df.drop(columns=["Products"], errors="ignore")
                    
                    # Summary by Product Name
                    product_summary = expanded_df.groupby("Product Name").agg({
                        "Impressions": "sum",
                        "Clicks": "sum",
                        "Cost (USD)": "sum",
                        "Conversions": "sum",
                        "Conversion Value (USD)": "sum",
                    }).reset_index()
                    product_summary["CTR (%)"] = (product_summary["Clicks"] / product_summary["Impressions"].clip(lower=1)) * 100
                    product_summary["Avg CPC (USD)"] = product_summary["Cost (USD)"] / product_summary["Clicks"].clip(lower=1)
                    product_summary["ROAS"] = product_summary["Conversion Value (USD)"] / product_summary["Cost (USD)"].clip(lower=0.01)
                    product_summary["Conversion Rate (%)"] = (product_summary["Conversions"] / product_summary["Clicks"].clip(lower=1)) * 100
                    product_summary = product_summary.sort_values("Conversion Value (USD)", ascending=False)
                    product_summary.to_excel(writer, sheet_name="By Product Name", index=False)
                    print(f"    ✓ Created sheet: By Product Name ({len(product_summary)} products)")
                    
                    # Detailed expanded data
                    expanded_df.to_excel(writer, sheet_name="Product Performance Detail", index=False)
                    print(f"    ✓ Created sheet: Product Performance Detail ({len(expanded_df)} rows)")
        
        # Summary by date
        if not campaign_df.empty:
            daily_summary = campaign_df.groupby("Date").agg({
                "Impressions": "sum",
                "Clicks": "sum",
                "Cost (USD)": "sum",
                "Conversions": "sum",
                "Conversion Value (USD)": "sum",
            }).reset_index()
            daily_summary["CTR (%)"] = (daily_summary["Clicks"] / daily_summary["Impressions"].clip(lower=1)) * 100
            daily_summary["Avg CPC (USD)"] = daily_summary["Cost (USD)"] / daily_summary["Clicks"].clip(lower=1)
            daily_summary["ROAS"] = daily_summary["Conversion Value (USD)"] / daily_summary["Cost (USD)"].clip(lower=0.01)
            daily_summary.to_excel(writer, sheet_name="Daily Summary", index=False)
            print(f"    ✓ Created sheet: Daily Summary ({len(daily_summary)} rows)")
        
        # Summary by campaign
        if not campaign_df.empty:
            campaign_summary = campaign_df.groupby("Campaign Name").agg({
                "Impressions": "sum",
                "Clicks": "sum",
                "Cost (USD)": "sum",
                "Conversions": "sum",
                "Conversion Value (USD)": "sum",
            }).reset_index()
            campaign_summary["CTR (%)"] = (campaign_summary["Clicks"] / campaign_summary["Impressions"].clip(lower=1)) * 100
            campaign_summary["Avg CPC (USD)"] = campaign_summary["Cost (USD)"] / campaign_summary["Clicks"].clip(lower=1)
            campaign_summary["ROAS"] = campaign_summary["Conversion Value (USD)"] / campaign_summary["Cost (USD)"].clip(lower=0.01)
            campaign_summary = campaign_summary.sort_values("Cost (USD)", ascending=False)
            campaign_summary.to_excel(writer, sheet_name="Campaign Summary", index=False)
            print(f"    ✓ Created sheet: Campaign Summary ({len(campaign_summary)} campaigns)")
    
    print(f"\n  ✓ Excel file created successfully!")


def main():
    """Main function to export Google Ads data for October."""
    print("\n" + "=" * 80)
    print("GOOGLE ADS DATA EXPORT - HOCKEYMONKEY - OCTOBER 2024")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Customer ID: {HOCKEYMONKEY_CUSTOMER_ID}")
    print(f"Date Range: {START_DATE:%Y-%m-%d} to {END_DATE:%Y-%m-%d}\n")
    
    try:
        # Load configuration
        print("STEP 1: Loading Google Ads configuration...")
        config = load_oauth_config()
        print("  ✓ Configuration loaded\n")
        
        # Fetch access token
        print("STEP 2: Authenticating with Google Ads API...")
        access_token = fetch_access_token(config)
        print("  ✓ Access token obtained\n")
        
        # Authenticate with GA4 for product names (optional - will skip if fails)
        ga4_client = None
        print("STEP 2b: Authenticating with GA4 API...")
        try:
            from google.api_core import exceptions as api_exceptions
            ga4_client = ga4_authenticate()
            print("  ✓ GA4 client authenticated\n")
        except (api_exceptions.PermissionDenied, Exception) as e:
            print(f"  ⚠️  GA4 authentication failed: {e}")
            print("  Continuing without GA4 product names (Google Ads data only)\n")
            ga4_client = None
        
        # Fetch all data
        print("STEP 3: Fetching Google Ads data...")
        print()
        
        campaign_df = fetch_campaign_data(
            HOCKEYMONKEY_CUSTOMER_ID, config, access_token, START_DATE, END_DATE
        )
        print()
        
        shopping_df = fetch_shopping_performance_data(
            HOCKEYMONKEY_CUSTOMER_ID, config, access_token, START_DATE, END_DATE
        )
        print()
        
        keyword_df = fetch_keyword_data(
            HOCKEYMONKEY_CUSTOMER_ID, config, access_token, START_DATE, END_DATE
        )
        print()
        
        ad_group_df = fetch_ad_group_data(
            HOCKEYMONKEY_CUSTOMER_ID, config, access_token, START_DATE, END_DATE
        )
        print()
        
        # Fetch product-level performance data with GA4 join (if GA4 available)
        product_df = pd.DataFrame()
        if ga4_client:
            try:
                product_df = fetch_product_performance_data_with_ga4_join(
                    HOCKEYMONKEY_CUSTOMER_ID, config, access_token, HOCKEYMONKEY_GA4_ID, ga4_client, START_DATE, END_DATE
                )
                print()
            except Exception as e:
                print(f"  ⚠️  Failed to fetch product data with GA4 join: {e}")
                print("  Continuing without product names\n")
                product_df = pd.DataFrame()
        else:
            print("  ⚠️  Skipping product-level data (GA4 not available)\n")
        
        # Export to Excel
        print("STEP 4: Exporting to Excel...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_path = OUTPUT_DIR / f"HockeyMonkey_GoogleAds_October_2024_{timestamp}.xlsx"
        
        export_to_excel(campaign_df, shopping_df, keyword_df, ad_group_df, product_df, excel_path)
        
        print("\n" + "=" * 80)
        print("EXPORT COMPLETE")
        print("=" * 80)
        print(f"File: {excel_path}")
        print(f"Campaign Rows: {len(campaign_df)}")
        print(f"Shopping Performance Rows: {len(shopping_df)}")
        print(f"Keyword Rows: {len(keyword_df)}")
        print(f"Ad Group Rows: {len(ad_group_df)}")
        print(f"Product Performance Rows: {len(product_df)}")
        print(f"Total Rows: {len(campaign_df) + len(shopping_df) + len(keyword_df) + len(ad_group_df) + len(product_df)}")
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()

