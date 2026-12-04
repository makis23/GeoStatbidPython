"""Pilot runner for the Product Detail enrichment experiment (Kangol)."""
from __future__ import annotations

from datetime import datetime

from RUN_PRODUCT_DETAIL_ENRICHMENT_BATCH import (
    REPORT_SUFFIX,
    get_google_ads_client,
    build_date_ranges,
    collect_ads_metrics,
    save_ads_metrics,
)

import BATCH_ALL_CLIENTS_PRODUCT_GA4 as batch

PILOT_CLIENT_NAME = "Kangol"


def run_pilot() -> None:
    print("\n" + "=" * 80)
    print("PRODUCT DETAIL ENRICHMENT PILOT")
    print("=" * 80)
    print(f"Client: {PILOT_CLIENT_NAME}")
    print(f"Report suffix: {REPORT_SUFFIX}")
    print(f"Started: {datetime.now():%B %d, %Y %H:%M:%S}\n")

    pilot_client = next((c for c in batch.CLIENTS if c["name"] == PILOT_CLIENT_NAME), None)
    if pilot_client is None:
        raise ValueError(f"Client {PILOT_CLIENT_NAME} not found in CLIENTS list.")

    print("Authenticating with GA4 API...")
    ga4_client = batch.ga4_authenticate()
    print("✓ Authentication successful\n")

    ads_client = get_google_ads_client()

    batch.AUTO_FILTER_OUTLIERS = False

    success = batch.process_client(
        client_info=pilot_client,
        client_num=1,
        total_clients=1,
        client=ga4_client,
        report_suffix=REPORT_SUFFIX,
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if success:
        print("\nPilot processing completed successfully.")
        print(f"Outputs saved under: {PILOT_CLIENT_NAME.replace(' ', '').replace('.', '').replace('-', '').upper()}{REPORT_SUFFIX}")

        if ads_client:
            date_ranges = build_date_ranges()
            ads_metrics = collect_ads_metrics(ads_client, PILOT_CLIENT_NAME, date_ranges)
            if ads_metrics:
                output_base = batch.Path(batch.__file__).resolve().parent / f"{PILOT_CLIENT_NAME.replace(' ', '').replace('.', '').replace('-', '').upper()}{REPORT_SUFFIX}"
                save_ads_metrics(output_base, ads_metrics, timestamp)
    else:
        print("\nPilot processing failed.")


if __name__ == "__main__":
    run_pilot()
