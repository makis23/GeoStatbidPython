"""Inspect Google Ads data availability for a given customer account.

The script fetches campaign type, labels, and basic performance to confirm
what we can leverage for experiments.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

try:
    from google.ads.googleads.client import GoogleAdsClient
    from google.ads.googleads.errors import GoogleAdsException
except ImportError:  # pragma: no cover
    GoogleAdsClient = None  # type: ignore
    GoogleAdsException = Exception  # type: ignore

CONFIG_PATH = Path("google-ads.yaml")
LOGIN_CUSTOMER_ID = None  # Set to MCC ID if needed

SAMPLE_QUERY = """
    SELECT
      campaign.id,
      campaign.name,
      campaign.advertising_channel_type,
      campaign.advertising_channel_sub_type,
      campaign.labels,
      metrics.impressions,
      metrics.clicks,
      metrics.cost_micros,
      metrics.conversions,
      metrics.conversions_value
    FROM campaign
    WHERE campaign.status = 'ENABLED'
    ORDER BY metrics.conversions_value DESC
    LIMIT 20
"""

SAMPLE_LABEL_QUERY = """
    SELECT label.resource_name, label.id, label.name
    FROM label
    ORDER BY label.name
    LIMIT 50
"""


def load_client() -> Optional[GoogleAdsClient]:
    if GoogleAdsClient is None:
        print("⚠️  google-ads library not installed.")
        return None
    if not CONFIG_PATH.exists():
        print(f"⚠️  Google Ads config not found at {CONFIG_PATH}.")
        return None
    client = GoogleAdsClient.load_from_storage(CONFIG_PATH)
    if LOGIN_CUSTOMER_ID:
        client.login_customer_id = LOGIN_CUSTOMER_ID
    return client


def inspect_campaigns(client: GoogleAdsClient, customer_id: str) -> None:
    service = client.get_service("GoogleAdsService")
    print(f"\nFetching campaigns for customer {customer_id}...")
    try:
        stream = service.search_stream(customer_id=customer_id, query=SAMPLE_QUERY)
        for batch in stream:
            for row in batch.results:
                cost = row.metrics.cost_micros / 1_000_000
                print(
                    f"Campaign {row.campaign.id} | {row.campaign.name} | "
                    f"Type: {row.campaign.advertising_channel_type.name} | "
                    f"SubType: {row.campaign.advertising_channel_sub_type.name} | "
                    f"Labels: {[label for label in row.campaign.labels]} | "
                    f"Conversions: {row.metrics.conversions:.2f} | Value: ${row.metrics.conversions_value:,.2f} | Cost: ${cost:,.2f}"
                )
    except GoogleAdsException as exc:  # pragma: no cover
        print(f"⚠️  Campaign query failed: {exc}")


def inspect_labels(client: GoogleAdsClient, customer_id: str) -> None:
    service = client.get_service("GoogleAdsService")
    print(f"\nFetching labels for customer {customer_id}...")
    try:
        results = service.search(customer_id=customer_id, query=SAMPLE_LABEL_QUERY)
        for row in results:
            print(f"Label {row.label.id} | {row.label.name} | {row.label.resource_name}")
    except GoogleAdsException as exc:  # pragma: no cover
        print(f"⚠️  Label query failed: {exc}")


def test_dates(client: GoogleAdsClient, customer_id: str, start_date: str, end_date: str) -> None:
    query = (
        "SELECT metrics.impressions FROM campaign "
        f"WHERE segments.date BETWEEN '{start_date}' AND '{end_date}' "
        "LIMIT 1"
    )
    service = client.get_service("GoogleAdsService")
    print(f"\nTesting date range {start_date} to {end_date}...")
    try:
        stream = service.search_stream(customer_id=customer_id, query=query)
        has_data = False
        for batch in stream:
            if batch.results:
                has_data = True
                break
        print("  ✓ Data exists in this range." if has_data else "  ✗ No data returned for this range.")
    except GoogleAdsException as exc:  # pragma: no cover
        print(f"⚠️  Date test failed: {exc}")


def inspect_account(customer_id: str) -> None:
    client = load_client()
    if client is None:
        return
    inspect_labels(client, customer_id)
    inspect_campaigns(client, customer_id)
    start = input("\nEnter start date (YYYY-MM-DD) to test or leave blank: ").strip()
    if start:
        end = input("Enter end date (YYYY-MM-DD): ").strip()
        if end:
            test_dates(client, customer_id, start, end)


if __name__ == "__main__":
    customer = input("Enter Google Ads customer ID (numbers only): ").strip().replace("-", "")
    if customer:
        inspect_account(customer)
    else:
        print("No customer ID provided; exiting.")
