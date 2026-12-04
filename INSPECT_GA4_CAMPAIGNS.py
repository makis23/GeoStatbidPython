"""Inspect GA4 campaign-level activity for a specific client.

Outputs a CSV and prints the top campaigns by revenue in the last 6 months.
"""
from __future__ import annotations

import csv
from datetime import date, timedelta
from pathlib import Path
from typing import Dict

from dateutil.relativedelta import relativedelta

import BATCH_ALL_CLIENTS_PRODUCT_GA4 as batch

CAMPAIGN_DIMENSIONS = [
    "sessionCampaignName",
    "sessionCampaignId",
    "sessionSource",
    "sessionMedium",
]

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython") / "campaign_inspection"
OUTPUT_DIR.mkdir(exist_ok=True)


def build_date_range() -> Dict[str, str]:
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - relativedelta(months=6)
    return {
        "start": start_date.strftime("%Y-%m-%d"),
        "end": end_date.strftime("%Y-%m-%d"),
    }


def get_client_info(name: str) -> Dict[str, str]:
    try:
        return next(c for c in batch.CLIENTS if c["name"].lower() == name.lower())
    except StopIteration as exc:  # pragma: no cover
        raise ValueError(f"Client '{name}' not found in batch.CLIENTS") from exc


def fetch_campaigns(client_name: str) -> None:
    client_info = get_client_info(client_name)
    ga4_client = batch.ga4_authenticate()
    date_range = build_date_range()

    request = batch.RunReportRequest(
        property=f"properties/{client_info['ga4']}",
        dimensions=[batch.Dimension(name=dim) for dim in CAMPAIGN_DIMENSIONS],
        metrics=[
            batch.Metric(name="itemRevenue"),
            batch.Metric(name="itemsPurchased"),
            batch.Metric(name="sessions"),
        ],
        date_ranges=[batch.DateRange(start_date=date_range["start"], end_date=date_range["end"])],
        limit=1000,
    )

    print(f"Fetching campaign data for {client_name} ({date_range['start']} → {date_range['end']})...")
    response = ga4_client.run_report(request)

    rows = []
    for row in response.rows:
        record = {
            "sessionCampaignName": row.dimension_values[0].value or "(not set)",
            "sessionCampaignId": row.dimension_values[1].value or "",
            "sessionSource": row.dimension_values[2].value or "",
            "sessionMedium": row.dimension_values[3].value or "",
            "itemRevenue": float(row.metric_values[0].value or 0.0),
            "itemsPurchased": float(row.metric_values[1].value or 0.0),
            "sessions": float(row.metric_values[2].value or 0.0),
        }
        rows.append(record)

    if not rows:
        print("No campaign data returned.")
        return

    output_path = OUTPUT_DIR / f"{client_name.replace(' ', '_').upper()}_GA4_CAMPAIGNS.csv"
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "sessionCampaignName",
                "sessionCampaignId",
                "sessionSource",
                "sessionMedium",
                "itemRevenue",
                "itemsPurchased",
                "sessions",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    rows.sort(key=lambda r: r["itemRevenue"], reverse=True)
    print(f"Top campaigns by revenue for {client_name}:")
    for record in rows[:10]:
        print(
            f"  {record['sessionCampaignName'][:60]:60} | "
            f"Revenue ${record['itemRevenue']:,.0f} | Purchases {record['itemsPurchased']:,.0f} | Sessions {record['sessions']:,.0f}"
        )
    print(f"\nFull export saved to: {output_path}")


if __name__ == "__main__":
    fetch_campaigns("Kangol")













