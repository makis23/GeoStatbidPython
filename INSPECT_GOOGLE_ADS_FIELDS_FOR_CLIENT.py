"""List available Google Ads columns and preview campaign metrics for a client.

This script mirrors the manual REST workflow used in the RoyalSwimmingPools
Google Ads monitoring scripts: it authenticates with the OAuth client + refresh
token stored in `credentials.json` / `google-ads.yaml`, queries the
`googleAdsFields` catalog to enumerate every selectable column, and then pulls a
sample of campaign metrics for the specified account (default: HockeyMonkey).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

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

GOOGLE_ADS_ACCOUNTS: Dict[str, str] = {
    "123Inkjets.com": "2601934797",
    "Adventure Wagon": "8049072258",
    "BaseballMonkey": "8050129282",
    "Burts Powersports": "8178348435",
    "Chantelle US": "7815676732",
    "Daniel House Club": "8879181709",
    "Dungarees": "7768735979",
    "GoalieMonkey": "6278923025",
    "Grovemade": "7628371067",
    "HockeyMonkey": "8349021709",
    "HockeyMonkey CA": "7378211911",
    "LacrosseMonkey": "8730313021",
    "LocalMonkey": "1038901390",
    "MojoMotoSport": "4627964051",
    "orchardvalleysupply.com": "4656339546",
    "People's Choice Beef Jerky": "9100328406",
    "QuickShipToner.com": "8793810935",
    "Revo": "4680780528",
    "RoyalSwimmingPools.com": "9744442392",
    "ScaffoldMart": "3672071092",
    "Skid Steer Solutions": "5299282160",
    "TackleDirect": "2535347594",
    "Taylor Toolworks": "1908446271",
    "Simply Seattle": "2230355745",
    "Weaver Leather Supply": "4247630085",
    "Weaver Livestock": "4247630085",
    "Weaver Equine": "4247630085",
    "Outdoor Research": "3071397038",
    "Microscope.com": "1317845210",
}

FIELD_PREFIXES = (
    "campaign.",
    "metrics.",
    "segments.",
    "customer.",
)

PAGE_SIZE = 1000

###############################################################################
# HELPERS
###############################################################################


def load_oauth_config() -> Dict[str, str]:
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
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    response = requests.post(TOKEN_URL, data=payload, timeout=30)
    response.raise_for_status()
    return response.json()["access_token"]


@dataclass
class FieldInfo:
    name: str
    category: str
    data_type: str
    selectable: bool
    filterable: bool
    sortable: bool


def google_ads_request(
    endpoint: str,
    access_token: str,
    developer_token: str,
    login_customer_id: Optional[str] = None,
    payload: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": developer_token,
    }
    if login_customer_id:
        headers["login-customer-id"] = login_customer_id.replace("-", "")

    response = requests.post(
        f"{GOOGLE_ADS_BASE}/{endpoint}",
        headers=headers,
        json=payload or {},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def fetch_all_fields(
    access_token: str,
    config: Dict[str, str],
    prefix: Optional[str] = None,
) -> List[FieldInfo]:
    where_clause = "WHERE selectable = TRUE"
    if prefix:
        where_clause += f" AND name LIKE '{prefix}%'"

    query = (
        "SELECT name, category, data_type, selectable, filterable, sortable "
        f"{where_clause} ORDER BY name"
    )

    results: List[FieldInfo] = []
    page_token: Optional[str] = None

    while True:
        payload: Dict[str, object] = {"query": query, "pageSize": PAGE_SIZE}
        if page_token:
            payload["pageToken"] = page_token

        data = google_ads_request(
            "googleAdsFields:search",
            access_token,
            config["developer_token"],
            config.get("login_customer_id"),
            payload,
        )

        for row in data.get("results", []):
            field = row.get("googleAdsField", {})
            results.append(
                FieldInfo(
                    name=field.get("name", ""),
                    category=field.get("category", ""),
                    data_type=field.get("dataType", ""),
                    selectable=field.get("selectable", False),
                    filterable=field.get("filterable", False),
                    sortable=field.get("sortable", False),
                )
            )

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    return results


def fetch_campaign_sample(
    access_token: str,
    config: Dict[str, str],
    customer_id: str,
    lookback_days: int,
    limit: int = 25,
) -> pd.DataFrame:
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=lookback_days)

    query = f"""
        SELECT
          campaign.id,
          campaign.name,
          campaign.status,
          campaign.advertising_channel_type,
          campaign.advertising_channel_sub_type,
          metrics.impressions,
          metrics.clicks,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value
        FROM campaign
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY metrics.conversions_value DESC
        LIMIT {limit}
    """

    payload = {"query": query}

    data = google_ads_request(
        f"customers/{customer_id.replace('-', '')}/googleAds:search",
        access_token,
        config["developer_token"],
        config.get("login_customer_id"),
        payload,
    )

    rows: List[Dict[str, object]] = []
    for batch in data.get("results", []):
        campaign = batch.get("campaign", {})
        metrics = batch.get("metrics", {})
        rows.append(
            {
                "campaign.id": campaign.get("id"),
                "campaign.name": campaign.get("name"),
                "campaign.status": campaign.get("status"),
                "campaign.channel": campaign.get("advertisingChannelType"),
                "campaign.sub_type": campaign.get("advertisingChannelSubType"),
                "metrics.impressions": metrics.get("impressions", 0),
                "metrics.clicks": metrics.get("clicks", 0),
                "metrics.cost": metrics.get("costMicros", 0) / 1_000_000,
                "metrics.conversions": metrics.get("conversions", 0.0),
                "metrics.conversions_value": metrics.get("conversionsValue", 0.0),
            }
        )

    return pd.DataFrame(rows)


def print_field_table(fields: List[FieldInfo], prefix: str) -> None:
    if not fields:
        print(f"No selectable fields found for prefix '{prefix}'.\n")
        return
    df = pd.DataFrame(
        [
            {
                "name": field.name,
                "category": field.category,
                "data_type": field.data_type,
                "selectable": field.selectable,
                "filterable": field.filterable,
                "sortable": field.sortable,
            }
            for field in fields
        ]
    )
    print(f"Selectable fields starting with '{prefix}' ({len(df)} results):")
    print(df.to_string(index=False))
    print()


def inspect_client(client_name: str, lookback_days: int = 30) -> None:
    customer_id = GOOGLE_ADS_ACCOUNTS.get(client_name)
    if not customer_id:
        raise ValueError(f"No Google Ads customer ID configured for '{client_name}'.")

    print("\n" + "=" * 80)
    print(f"GOOGLE ADS FIELD INSPECTION – {client_name}")
    print("=" * 80)
    print(f"Customer ID: {customer_id}")
    print(f"Lookback window for sample metrics: {lookback_days} days\n")

    config = load_oauth_config()
    access_token = fetch_access_token(config)

    all_fields = fetch_all_fields(access_token, config)
    print(f"Total selectable fields in catalog: {len(all_fields)}\n")

    slug = client_name.replace(" ", "").replace(".", "").replace("-", "").upper()
    fields_df = pd.DataFrame(
        [
            {
                "name": field.name,
                "category": field.category,
                "data_type": field.data_type,
                "selectable": field.selectable,
                "filterable": field.filterable,
                "sortable": field.sortable,
            }
            for field in all_fields
        ]
    )
    fields_path = OUTPUT_DIR / f"{slug}_GOOGLEADS_FIELDS_FULL.csv"
    fields_df.to_csv(fields_path, index=False)
    print(f"Full field catalog saved to: {fields_path}\n")

    for prefix in FIELD_PREFIXES:
        matched = [field for field in all_fields if field.name.startswith(prefix)]
        print_field_table(matched, prefix)

    sample_df = fetch_campaign_sample(access_token, config, customer_id, lookback_days)
    if sample_df.empty:
        print("⚠️  No campaign metrics returned for the requested window.")
    else:
        print("Sample campaign metrics:")
        print(sample_df.head(20).to_string(index=False))


if __name__ == "__main__":
    inspect_client("HockeyMonkey", lookback_days=30)
