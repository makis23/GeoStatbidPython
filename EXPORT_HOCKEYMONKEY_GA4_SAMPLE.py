from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List

import pandas as pd
from dateutil.relativedelta import relativedelta
from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest

import BATCH_ALL_CLIENTS_PRODUCT_GA4 as base


PROPERTY_ID = "338496321"  # HockeyMonkey GA4 property ID
DIMENSION_NAMES: List[str] = ["date", "itemName"]
METRIC_NAMES: List[str] = [
    "itemRevenue",
    "itemsPurchased",
    "advertiserAdImpressions",
    "advertiserAdClicks",
    "advertiserAdCost",
]
OUTPUT_DIR = Path("GA4_exports")


def fetch_ga4_dataframe() -> pd.DataFrame:
    client = base.ga4_authenticate()

    end_date = date.today() - timedelta(days=1)
    start_date = end_date - relativedelta(months=6)

    request = RunReportRequest(
        property=f"properties/{PROPERTY_ID}",
        dimensions=[Dimension(name=name) for name in DIMENSION_NAMES],
        metrics=[Metric(name=name) for name in METRIC_NAMES],
        date_ranges=[
            DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )
        ],
        limit=100000,
    )

    response = client.run_report(request)

    rows = []
    for row in response.rows:
        row_dict = {
            DIMENSION_NAMES[idx]: row.dimension_values[idx].value
            for idx in range(len(DIMENSION_NAMES))
        }
        for midx, metric_name in enumerate(METRIC_NAMES):
            value = row.metric_values[midx].value
            row_dict[metric_name] = float(value) if value not in ("", None) else 0.0
        rows.append(row_dict)

    if not rows:
        return pd.DataFrame(columns=DIMENSION_NAMES + METRIC_NAMES)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["date", "itemName"]).reset_index(drop=True)
    return df


def export_sample(df: pd.DataFrame) -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = OUTPUT_DIR / f"HOCKEYMONKEY_GA4_SAMPLE_{timestamp}.xlsx"

    first_slice = df.head(20)
    last_slice = df.tail(20) if len(df) > 20 else pd.DataFrame(columns=df.columns)

    with pd.ExcelWriter(output_path, engine="xlsxwriter") as writer:
        df.to_excel(writer, index=False, sheet_name="full_data")
        first_slice.to_excel(writer, index=False, sheet_name="first_20")
        if not last_slice.empty:
            last_slice.to_excel(writer, index=False, sheet_name="last_20")

    return output_path


def main() -> None:
    print("Fetching GA4 data for HockeyMonkey...")
    df = fetch_ga4_dataframe()
    if df.empty:
        print("No GA4 data returned; nothing to export.")
        return

    output_path = export_sample(df)
    print(f"✓ Export complete: {output_path}")
    print(f"   Rows fetched: {len(df)} (full data saved to 'full_data' sheet)")


if __name__ == "__main__":
    main()












