import os
import math
import pickle
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple, Dict, Any

import pandas as pd
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
)
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

EXPORT_ROOT = Path(r"C:\Users\User\Documents\GeoStatbidPython") / "GA4_exports"
EXPORT_ROOT.mkdir(exist_ok=True)

# HockeyMonkey GA4 property
HOCKEYMONKEY_GA4_PROPERTY_ID = "338496321"
DEFAULT_LOOKBACK_DAYS = 180
MAX_DIMENSIONS_PER_REQUEST = 6
MAX_METRICS_PER_REQUEST = 6


def chunk(sequence: Sequence[str], size: int) -> Iterable[List[str]]:
    for i in range(0, len(sequence), size):
        yield list(sequence[i : i + size])


def ga4_authenticate() -> BetaAnalyticsDataClient:
    scopes = ["https://www.googleapis.com/auth/analytics.readonly"]
    creds = None
    secrets_dir = Path(r"C:\Users\User\Documents\GeoStatbid") / ".secrets"
    secrets_dir.mkdir(exist_ok=True)
    token_path = secrets_dir / "python_ga4_token.pickle"

    if token_path.exists():
        with token_path.open("rb") as token_file:
            creds = pickle.load(token_file)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secret_path = (
                Path(r"C:\Users\User\Documents\GeoStatbid")
                / "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), scopes)
            creds = flow.run_local_server(port=0)
        with token_path.open("wb") as token_file:
            pickle.dump(creds, token_file)

    return BetaAnalyticsDataClient(credentials=creds)


def response_to_dataframe(response, dimensions: Sequence[str], metrics: Sequence[str]) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for row in response.rows:
        record: Dict[str, Any] = {}
        for idx, dim_name in enumerate(dimensions):
            record[dim_name] = row.dimension_values[idx].value
        for idx, metric_name in enumerate(metrics):
            raw_value = row.metric_values[idx].value
            try:
                record[metric_name] = float(raw_value) if raw_value not in (None, "") else 0.0
            except ValueError:
                record[metric_name] = raw_value
        rows.append(record)
    return pd.DataFrame(rows)


def try_run_report(client: BetaAnalyticsDataClient, property_id: str, dimensions: Sequence[str], metrics: Sequence[str], start_date: date, end_date: date):
    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[Dimension(name=name) for name in dimensions],
        metrics=[Metric(name=name) for name in metrics],
        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
        limit=100000,
    )
    return client.run_report(request)


def fetch_with_fallback(client: BetaAnalyticsDataClient, property_id: str, dimensions: Sequence[str], metrics: Sequence[str], start_date: date, end_date: date, errors: List[Dict[str, Any]], results: List[Dict[str, Any]]):
    queue: List[Tuple[List[str], List[str]]] = [(list(dimensions), list(metrics))]
    visited: set[Tuple[Tuple[str, ...], Tuple[str, ...]]] = set()

    while queue:
        dims, mets = queue.pop(0)
        combo_key = (tuple(dims), tuple(mets))
        if combo_key in visited:
            continue
        visited.add(combo_key)

        if not dims or not mets:
            continue

        try:
            response = try_run_report(client, property_id, dims, mets, start_date, end_date)
            df = response_to_dataframe(response, dims, mets)
            results.append({
                "dimensions": dims,
                "metrics": mets,
                "dataframe": df,
            })
        except Exception as exc:  # noqa: BLE001
            if len(mets) > 1:
                mid = math.ceil(len(mets) / 2)
                queue.append((dims, mets[:mid]))
                queue.append((dims, mets[mid:]))
                continue
            if len(dims) > 1:
                mid = math.ceil(len(dims) / 2)
                queue.append((dims[:mid], mets))
                queue.append((dims[mid:], mets))
                continue
            errors.append({
                "dimensions": dims,
                "metrics": mets,
                "error": str(exc),
            })


def main():
    start_date = date.today() - timedelta(days=DEFAULT_LOOKBACK_DAYS)
    end_date = date.today() - timedelta(days=1)

    client = ga4_authenticate()
    metadata = client.get_metadata(name=f"properties/{HOCKEYMONKEY_GA4_PROPERTY_ID}/metadata")

    dimensions = sorted({dim.api_name for dim in metadata.dimensions if dim.api_name})
    metrics = sorted({metric.api_name for metric in metadata.metrics if metric.api_name})

    results: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    for dim_chunk in chunk(dimensions, MAX_DIMENSIONS_PER_REQUEST):
        for metric_chunk in chunk(metrics, MAX_METRICS_PER_REQUEST):
            fetch_with_fallback(
                client,
                HOCKEYMONKEY_GA4_PROPERTY_ID,
                dim_chunk,
                metric_chunk,
                start_date,
                end_date,
                errors,
                results,
            )

    export_path = EXPORT_ROOT / "HOCKEYMONKEY_GA4_FULL_EXPORT.xlsx"
    with pd.ExcelWriter(export_path, engine="xlsxwriter") as writer:
        metadata_df = pd.DataFrame({
            "Dimension": dimensions,
        })
        metadata_df.to_excel(writer, sheet_name="Dimensions", index=False)

        metrics_df = pd.DataFrame({
            "Metric": metrics,
        })
        metrics_df.to_excel(writer, sheet_name="Metrics", index=False)

        summary_rows = []
        for idx, result in enumerate(results, start=1):
            df = result["dataframe"]
            if df.empty or len(df) <= 40:
                sample_df = df.copy()
            else:
                sample_df = pd.concat([df.head(20), df.tail(20)]).copy()
                head_count = min(len(df), 20)
                tail_count = min(len(df), 20)
                sample_df.insert(0, "__row_origin", ["head"] * head_count + ["tail"] * tail_count)

            sample_df["__dimensions"] = ", ".join(result["dimensions"])
            sample_df["__metrics"] = ", ".join(result["metrics"])

            sheet_name = f"Data_{idx:03d}"
            sample_df.to_excel(writer, sheet_name=sheet_name, index=False)

            summary_rows.append({
                "sheet": sheet_name,
                "dimensions": ", ".join(result["dimensions"]),
                "metrics": ", ".join(result["metrics"]),
                "rows": len(df),
            })

        summary_df = pd.DataFrame(summary_rows)
        summary_df.to_excel(writer, sheet_name="Summary", index=False)

        if errors:
            errors_df = pd.DataFrame(errors)
            errors_df.to_excel(writer, sheet_name="Errors", index=False)

    print(f"✓ Export complete: {export_path}")
    print(f"  Successful combinations: {len(results)}")
    print(f"  Failed combinations: {len(errors)}")
    if errors:
        print("  Some dimension/metric combinations could not be retrieved. See Errors sheet for details.")


if __name__ == "__main__":
    main()
