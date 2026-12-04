"""Export all Google Ads dimensions and metrics for HockeyMonkey to Excel.

This script queries actual Google Ads API data from multiple resources
(campaigns, shopping performance, keywords, etc.) and extracts all available
dimensions and metrics from the API responses. This approach works better than
querying the field catalog directly.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set

import pandas as pd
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

# Resources to query (each will reveal available dimensions/metrics)
RESOURCES_TO_QUERY = [
    "campaign",
    "shopping_performance_view",
    "keyword_view",
    "ad_group",
    "ad_group_ad",
    "ad_group_criterion",
    "customer",
    "metrics",
    "segments",
]

###############################################################################
# HELPERS
###############################################################################


@dataclass
class FieldInfo:
    name: str
    field_type: str  # 'dimension', 'metric', or 'segment'
    resource: str  # Which resource it came from
    data_type: Optional[str] = None
    sample_value: Optional[str] = None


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
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def extract_fields_recursive(
    obj: object,
    prefix: str,
    resource: str,
    all_fields: Dict[str, FieldInfo],
    visited: Set[str]
) -> None:
    """Recursively extract all fields from nested objects."""
    
    if obj is None:
        return
    
    if isinstance(obj, dict):
        for key, value in obj.items():
            field_name = f"{prefix}.{key}" if prefix else key
            
            # Skip if already visited (to avoid infinite recursion)
            if field_name in visited:
                continue
            visited.add(field_name)
            
            # Determine field type based on prefix
            if key.startswith("campaign") or key.startswith("adGroup") or key.startswith("adGroupAd") or key.startswith("adGroupCriterion") or key.startswith("customer"):
                field_type = "dimension"
            elif key.startswith("metrics") or "metric" in key.lower():
                field_type = "metric"
            elif key.startswith("segments") or "segment" in key.lower():
                field_type = "segment"
            else:
                # Infer from value type
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    field_type = "metric"
                else:
                    field_type = "dimension"
            
            # Determine data type
            if value is None:
                data_type = "NULL"
            elif isinstance(value, bool):
                data_type = "BOOLEAN"
            elif isinstance(value, int):
                data_type = "INT64"
            elif isinstance(value, float):
                data_type = "DOUBLE"
            elif isinstance(value, str):
                data_type = "STRING"
            elif isinstance(value, dict):
                data_type = "OBJECT"
                # Recursively extract nested fields
                extract_fields_recursive(value, field_name, resource, all_fields, visited)
                continue
            elif isinstance(value, list):
                data_type = "ARRAY"
                # If list has items, extract from first item
                if value and isinstance(value[0], dict):
                    extract_fields_recursive(value[0], field_name, resource, all_fields, visited)
                continue
            else:
                data_type = str(type(value).__name__)
            
            # Get sample value (truncate if too long)
            sample = str(value)[:100] if value is not None and not isinstance(value, (dict, list)) else ""
            
            # Store field (update if exists to capture all resources where it appears)
            if field_name not in all_fields:
                all_fields[field_name] = FieldInfo(
                    name=field_name,
                    field_type=field_type,
                    resource=resource,
                    data_type=data_type,
                    sample_value=sample,
                )
            else:
                # Update resource list if not already included
                existing = all_fields[field_name]
                if resource not in existing.resource:
                    all_fields[field_name] = FieldInfo(
                        name=field_name,
                        field_type=field_type,
                        resource=f"{existing.resource}, {resource}",
                        data_type=data_type,
                        sample_value=sample,
                    )


def extract_fields_from_response(
    data: Dict[str, object], 
    resource: str,
    all_fields: Dict[str, FieldInfo]
) -> None:
    """Extract all dimensions and metrics from a Google Ads API response."""
    
    results = data.get("results", [])
    if not results:
        return
    
    # Process all results to extract fields (some fields might only appear in certain records)
    visited: Set[str] = set()
    
    for result in results:
        extract_fields_recursive(result, "", resource, all_fields, visited)


def query_resource_for_fields(
    resource: str,
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    all_fields: Dict[str, FieldInfo],
) -> None:
    """Query a Google Ads resource and extract all available fields."""
    
    # Build a comprehensive query for each resource type
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=30)  # Last 30 days for sample data
    
    queries = {
        "campaign": f"""
            SELECT
              campaign.id,
              campaign.name,
              campaign.status,
              campaign.advertising_channel_type,
              campaign.advertising_channel_sub_type,
              campaign.start_date,
              campaign.end_date,
              campaign.bidding_strategy_type,
              metrics.impressions,
              metrics.clicks,
              metrics.cost_micros,
              metrics.conversions,
              metrics.conversions_value,
              segments.date
            FROM campaign
            WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
            LIMIT 10
        """,
        "shopping_performance_view": f"""
            SELECT
              campaign.name,
              segments.date,
              metrics.clicks,
              metrics.impressions,
              metrics.cost_micros,
              metrics.conversions,
              metrics.conversions_value,
              metrics.ctr,
              metrics.average_cpc
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
            LIMIT 10
        """,
        "keyword_view": f"""
            SELECT
              campaign.name,
              ad_group.name,
              ad_group_criterion.keyword.text,
              ad_group_criterion.keyword.match_type,
              metrics.impressions,
              metrics.clicks,
              metrics.cost_micros,
              metrics.ctr,
              segments.date
            FROM keyword_view
            WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
            LIMIT 10
        """,
        "ad_group": f"""
            SELECT
              campaign.name,
              ad_group.id,
              ad_group.name,
              ad_group.status,
              ad_group.type,
              metrics.impressions,
              metrics.clicks,
              metrics.cost_micros,
              segments.date
            FROM ad_group
            WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
            LIMIT 10
        """,
    }
    
    # Use specific query if available, otherwise try a generic one
    query = queries.get(resource)
    
    if not query:
        # For other resources, try a simple query
        if resource == "metrics" or resource == "segments":
            # These are not standalone resources
            return
        
        # Try a basic query
        try:
            query = f"""
                SELECT *
                FROM {resource}
                WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
                LIMIT 5
            """
        except:
            return
    
    try:
        print(f"    Querying {resource}...")
        
        customer_path = customer_id.replace("-", "")
        payload = {"query": query}
        
        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )
        
        extract_fields_from_response(data, resource, all_fields)
        print(f"      ✓ Extracted fields from {resource}")
        
    except Exception as e:
        print(f"      ⚠️  Could not query {resource}: {e}")
        # Continue with other resources


def fetch_all_fields_from_actual_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
) -> List[FieldInfo]:
    """Fetch all fields by querying actual Google Ads data."""
    
    all_fields: Dict[str, FieldInfo] = {}
    
    print("  Querying Google Ads resources to extract available fields...")
    
    # Query each resource to extract fields
    for resource in RESOURCES_TO_QUERY:
        query_resource_for_fields(resource, customer_id, config, access_token, all_fields)
    
    # Return as sorted list
    return sorted(all_fields.values(), key=lambda f: (f.field_type, f.name))


def categorize_fields(fields: List[FieldInfo]) -> Dict[str, List[FieldInfo]]:
    """Organize fields into categories."""
    
    categorized: Dict[str, List[FieldInfo]] = {
        "Dimensions": [],
        "Metrics": [],
        "Segments": [],
        "Other": [],
    }
    
    for field in fields:
        if field.field_type == "dimension":
            categorized["Dimensions"].append(field)
        elif field.field_type == "metric":
            categorized["Metrics"].append(field)
        elif field.field_type == "segment":
            categorized["Segments"].append(field)
        else:
            categorized["Other"].append(field)
    
    return categorized


def field_to_dict(field: FieldInfo) -> Dict[str, object]:
    """Convert FieldInfo to dictionary for DataFrame."""
    return {
        "Field Name": field.name,
        "Type": field.field_type,
        "Resource": field.resource,
        "Data Type": field.data_type or "",
        "Sample Value": field.sample_value or "",
    }


def export_to_excel(
    categorized_fields: Dict[str, List[FieldInfo]],
    output_path: Path,
) -> None:
    """Export categorized fields to Excel with separate sheets for each category."""
    print(f"\n  Exporting to Excel: {output_path.name}")
    
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # All fields sheet
        all_fields_list = []
        for category_fields in categorized_fields.values():
            all_fields_list.extend(category_fields)
        
        if all_fields_list:
            all_fields_df = pd.DataFrame([field_to_dict(f) for f in all_fields_list])
            all_fields_df = all_fields_df.sort_values(["Type", "Field Name"])
            all_fields_df.to_excel(writer, sheet_name="All Fields", index=False)
            print(f"    ✓ Created sheet: All Fields ({len(all_fields_df)} fields)")
        
        # Category sheets
        for category_name, fields in categorized_fields.items():
            if not fields:
                continue
            
            df = pd.DataFrame([field_to_dict(f) for f in fields])
            df = df.sort_values("Field Name")
            df.to_excel(writer, sheet_name=category_name, index=False)
            print(f"    ✓ Created sheet: {category_name} ({len(df)} fields)")
        
        # By Resource sheet
        resource_groups: Dict[str, List[FieldInfo]] = {}
        for field in all_fields_list:
            resource = field.resource
            if resource not in resource_groups:
                resource_groups[resource] = []
            resource_groups[resource].append(field)
        
        for resource, fields in sorted(resource_groups.items()):
            df = pd.DataFrame([field_to_dict(f) for f in fields])
            df = df.sort_values("Field Name")
            # Excel sheet names can't contain: : \ / ? * [ ]
            sheet_name = f"Resource-{resource}".replace(":", "-").replace("\\", "-").replace("/", "-").replace("?", "").replace("*", "").replace("[", "").replace("]", "")[:31]  # Excel sheet name limit
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            print(f"    ✓ Created sheet: {sheet_name} ({len(df)} fields)")
        
        # Summary sheet
        summary_data = []
        for category_name, fields in categorized_fields.items():
            if fields:
                summary_data.append({
                    "Category": category_name,
                    "Total Fields": len(fields),
                    "Resources": ", ".join(sorted(set(f.resource for f in fields))),
                })
        
        if summary_data:
            summary_df = pd.DataFrame(summary_data)
            summary_df = summary_df.sort_values("Category")
            summary_df.to_excel(writer, sheet_name="Summary", index=False)
            print(f"    ✓ Created sheet: Summary")
    
    print(f"\n  ✓ Excel file created successfully!")


def main():
    """Main function to export all Google Ads dimensions and metrics."""
    print("\n" + "=" * 80)
    print("GOOGLE ADS DIMENSIONS & METRICS EXPORT - HOCKEYMONKEY")
    print("=" * 80)
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Customer ID: {HOCKEYMONKEY_CUSTOMER_ID}")
    print("\nNote: This script extracts fields from actual API responses,")
    print("      not from the field catalog.\n")
    
    try:
        # Load configuration
        print("STEP 1: Loading Google Ads configuration...")
        config = load_oauth_config()
        print("  ✓ Configuration loaded\n")
        
        # Fetch access token
        print("STEP 2: Authenticating with Google Ads API...")
        access_token = fetch_access_token(config)
        print("  ✓ Access token obtained\n")
        
        # Fetch all fields from actual data
        print("STEP 3: Querying Google Ads resources to extract fields...")
        all_fields = fetch_all_fields_from_actual_data(
            HOCKEYMONKEY_CUSTOMER_ID,
            config,
            access_token,
        )
        print(f"\n  ✓ Retrieved {len(all_fields)} unique fields\n")
        
        # Categorize fields
        print("STEP 4: Organizing fields by category...")
        categorized_fields = categorize_fields(all_fields)
        
        print("\n  Category breakdown:")
        for category_name, fields in categorized_fields.items():
            if fields:
                print(f"    {category_name}: {len(fields)} fields")
        print()
        
        # Export to Excel
        print("STEP 5: Exporting to Excel...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_path = OUTPUT_DIR / f"HockeyMonkey_GoogleAds_All_Dimensions_Metrics_{timestamp}.xlsx"
        
        export_to_excel(categorized_fields, excel_path)
        
        print("\n" + "=" * 80)
        print("EXPORT COMPLETE")
        print("=" * 80)
        print(f"File: {excel_path}")
        print(f"Total Fields: {len(all_fields)}")
        print(f"Categories: {sum(1 for fields in categorized_fields.values() if fields)}")
        print(f"Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    main()
