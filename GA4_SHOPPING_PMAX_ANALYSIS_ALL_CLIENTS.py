import os
import pickle
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
import matplotlib.pyplot as plt
from time import sleep
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Filter,
    FilterExpression,
    GetMetadataRequest,
    Metric,
    RunReportRequest,
)
from google.api_core.exceptions import InternalServerError, InvalidArgument, ResourceExhausted
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

###############################################################################
# CONFIGURATION
###############################################################################

CLIENT_CATALOG: Dict[str, str] = {
    "HockeyMonkey": "338496321",
    "GoalieMonkey": "314709220",
    "BaseballMonkey": "314681190",
    "LacrosseMonkey": "314664061",
    "HockeyMonkey CA": "314721579",
    "Dungarees": "321286219",
    "TackleDirect": "306388981",
    "Outdoor Research": "359642707",
    "RoyalSwimmingPools.com": "333681847",
    "Skid Steer Solutions": "347386050",
    "MojoMotoSport": "385380170",
    "Grovemade": "316843262",
    "People's Choice Beef Jerky": "320579204",
    "Weaver Leather Supply": "316832699",
    "123Inkjets.com": "375678135",
    "QuickShipToner.com": "376174326",
    "orchardvalleysupply.com": "312463414",
    "Chantelle US": "330975747",
    "Adventure Wagon": "336199735",
    "ScaffoldMart": "378355568",
    "Daniel House Club": "341449667",
    "Revo": "325627509",
    "Taylor Toolworks": "343877510",
    "Kangol": "330702011",
    "Simply Seattle": "314888812",
    "Weaver Livestock": "316836036",
    "Weaver Equine": "316893385",
    "Microscope.com": "332946043",
}

DEFAULT_LOOKBACK_DAYS = 180
GA4_OUTPUT_ROOT = Path(r"C:\Users\User\Documents\GeoStatbidPython") / "GA4_exports"
GA4_OUTPUT_ROOT.mkdir(exist_ok=True)

CAMPAIGN_DIMENSIONS = [
    "sessionCampaignName",
    "sessionCampaignId",
    "sessionSource",
    "sessionMedium",
]

COUNTRY_OVERRIDES = {
    "HockeyMonkey CA": "Canada",
}
DEFAULT_COUNTRY = "United States"

###############################################################################
# HELPERS
###############################################################################


def slugify_client(name: str) -> str:
    return name.replace(" ", "").replace("-", "").replace(".", "").upper()


def ga4_authenticate() -> BetaAnalyticsDataClient:
    scopes = ["https://www.googleapis.com/auth/analytics.readonly"]
    creds: Optional[Credentials] = None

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


MAX_METRICS_PER_REQUEST = 9

INITIAL_METRICS: List[str] = [
    "itemRevenue",
    "itemsPurchased",
    "purchaseRevenue",
    "advertiserAdImpressions",
    "advertiserAdClicks",
    "advertiserAdCost",
    "returnOnAdSpend",
    "sessionKeyEventRate",
    "sessionKeyEventRate:purchase",
]


def chunk_list(values: List[str], chunk_size: int) -> List[List[str]]:
    return [values[i : i + chunk_size] for i in range(0, len(values), chunk_size)]


def fetch_all_metric_names(
    client: BetaAnalyticsDataClient, property_id: str
) -> List[str]:
    metadata = client.get_metadata(
        GetMetadataRequest(name=f"properties/{property_id}/metadata")
    )
    names = sorted({metric.api_name for metric in metadata.metrics})
    return names


def determine_compatible_metrics(
    client: BetaAnalyticsDataClient,
    property_id: str,
    dimensions: List[str],
    metric_candidates: List[str],
    start_date: date,
    end_date: date,
    dimension_filter: Optional[FilterExpression] = None,
    base_metrics: Optional[List[str]] = None,
    progress_label: Optional[str] = None,
) -> List[str]:
    base_metrics = base_metrics or []
    compatible: List[str] = []

    if progress_label:
        print(
            f"{progress_label}: checking compatibility for {len(metric_candidates)} metrics...",
            flush=True,
        )

    unique_base: List[str] = []
    for metric in base_metrics:
        if metric not in unique_base:
            unique_base.append(metric)

    quota_exhausted = False

    if unique_base:
        valid_base: List[str] = []
        for metric in unique_base:
            try:
                request = RunReportRequest(
                    property=f"properties/{property_id}",
                    dimensions=[Dimension(name=name) for name in dimensions],
                    metrics=[Metric(name=metric)],
                    date_ranges=[
                        DateRange(
                            start_date=start_date.strftime("%Y-%m-%d"),
                            end_date=end_date.strftime("%Y-%m-%d"),
                        )
                    ],
                    dimension_filter=dimension_filter,
                    limit=10,
                )
                client.run_report(request)
                valid_base.append(metric)
            except ResourceExhausted:
                quota_exhausted = True
                valid_base.append(metric)
                if progress_label:
                    print(
                        f"  ! Quota exhausted while validating base metric '{metric}'. Using collected metrics so far.",
                        flush=True,
                    )
                break
            except (InvalidArgument, InternalServerError):
                if progress_label:
                    print(
                        f"  ! Base metric '{metric}' incompatible with {dimensions}; skipping.",
                        flush=True,
                    )
            sleep(0.2)
        if not valid_base:
            raise RuntimeError(
                f"No baseline metrics remained compatible for dimensions {dimensions}."
            )
        unique_base = valid_base
        compatible.extend(unique_base)

    chunk_size = max(1, MAX_METRICS_PER_REQUEST - len(unique_base))
    metric_chunks = chunk_list(metric_candidates, chunk_size)

    processed = 0
    total = len(metric_candidates)
    for chunk_index, chunk in enumerate(metric_chunks, start=1):
        if quota_exhausted:
            break
        pending = [metric for metric in chunk if metric not in compatible]
        if not pending:
            processed += len(chunk)
            continue

        metrics_to_try = unique_base + pending

        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name=name) for name in dimensions],
                metrics=[Metric(name=name) for name in metrics_to_try],
                date_ranges=[
                    DateRange(
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=end_date.strftime("%Y-%m-%d"),
                    )
                ],
                dimension_filter=dimension_filter,
                limit=10,
            )
            client.run_report(request)
            compatible.extend(metric for metric in pending if metric not in compatible)
        except ResourceExhausted:
            quota_exhausted = True
            if progress_label:
                print(
                    "  ! Quota exhausted during compatibility checks; keeping metrics gathered so far.",
                    flush=True,
                )
            break
        except (InvalidArgument, InternalServerError):
            if len(pending) == 1:
                pass
            else:
                for metric in pending:
                    try:
                        request = RunReportRequest(
                            property=f"properties/{property_id}",
                            dimensions=[Dimension(name=name) for name in dimensions],
                            metrics=[Metric(name=name) for name in unique_base + [metric]],
                            date_ranges=[
                                DateRange(
                                    start_date=start_date.strftime("%Y-%m-%d"),
                                    end_date=end_date.strftime("%Y-%m-%d"),
                                )
                            ],
                            dimension_filter=dimension_filter,
                            limit=10,
                        )
                        client.run_report(request)
                        compatible.append(metric)
                    except ResourceExhausted:
                        quota_exhausted = True
                        if progress_label:
                            print(
                                "  ! Quota exhausted during compatibility checks; keeping metrics gathered so far.",
                                flush=True,
                            )
                        break
                    except (InvalidArgument, InternalServerError):
                        continue
                    finally:
                        sleep(0.2)
            sleep(0.2)
            if quota_exhausted:
                break

        processed += len(chunk)
        sleep(0.2)
        if progress_label:
            print(
                f"  ...batch {chunk_index}/{len(metric_chunks)} complete ({processed}/{total} metrics)",
                flush=True,
            )

    if quota_exhausted and not compatible:
        if progress_label:
            print(
                f"  ! No compatible metrics collected before quota exhaustion for dimensions {dimensions}.",
                flush=True,
            )
    if quota_exhausted:
        print(
            "⚠️ GA4 quota limit reached; downstream analysis will use the subset of metrics gathered so far.",
            flush=True,
        )

    if progress_label:
        print(
            f"{progress_label}: {len(compatible)} metrics confirmed compatible.",
            flush=True,
        )

    return compatible


def _fetch_item_level_data(
    client: BetaAnalyticsDataClient,
    property_id: str,
    start_date: date,
    end_date: date,
    country_filter: Optional[str],
    metrics: List[str],
) -> pd.DataFrame:
    dimension_filter = None
    if country_filter:
        dimension_filter = FilterExpression(
            filter=Filter(
                field_name="country",
                string_filter=Filter.StringFilter(value=country_filter),
            )
        )

    if not metrics:
        return pd.DataFrame(columns=["itemName"])

    print(
        f"Loading item-level data across {len(metrics)} compatible metrics...",
        flush=True,
    )

    records: Dict[str, Dict[str, float]] = {}
    metric_chunks = chunk_list(metrics, MAX_METRICS_PER_REQUEST)

    for chunk_index, chunk in enumerate(metric_chunks, start=1):
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name="itemName")],
            metrics=[Metric(name=m) for m in chunk],
            date_ranges=[
                DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                )
            ],
            limit=100000,
            dimension_filter=dimension_filter,
        )

        response = client.run_report(request)
        for row in response.rows:
            name = row.dimension_values[0].value or "(not set)"
            if name in {"(not set)", ""}:
                continue
            record = records.setdefault(name, {"itemName": name})
            for idx, metric in enumerate(chunk):
                raw = row.metric_values[idx].value
                try:
                    record[metric] = float(raw) if raw not in (None, "") else 0.0
                except ValueError:
                    record[metric] = 0.0

        if len(metric_chunks) > 1:
            print(
                f"  • Completed item metric batch {chunk_index}/{len(metric_chunks)}",
                flush=True,
            )

    if not records:
        return pd.DataFrame(columns=["itemName"] + metrics)

    df = pd.DataFrame(records.values())
    columns = ["itemName"] + [metric for metric in metrics if metric in df.columns]
    return df[columns]


def generate_split_groups(items_df: pd.DataFrame) -> Tuple[set, set]:
    if items_df.empty:
        raise RuntimeError("No item-level data returned from GA4; cannot build split groups.")

    items_df = items_df.sort_values("itemRevenue", ascending=False).reset_index(drop=True)
    n = len(items_df)
    if n < 2:
        raise RuntimeError("Not enough distinct items to create control/test splits.")

    best_control: List[str] = []
    best_test: List[str] = []
    best_rmse = float("inf")
    rng = pd.Series(range(n))
    iterations = min(5000, 2 ** min(n, 15))

    for _ in range(iterations):
        shuffled = rng.sample(frac=1).to_numpy()
        split_point = n // 2
        control_idx = shuffled[:split_point]
        test_idx = shuffled[split_point:]

        control_revenue = items_df.loc[control_idx, "itemRevenue"].sum()
        test_revenue = items_df.loc[test_idx, "itemRevenue"].sum()
        control_purchases = items_df.loc[control_idx, "itemsPurchased"].sum()
        test_purchases = items_df.loc[test_idx, "itemsPurchased"].sum()

        total_revenue = control_revenue + test_revenue
        total_purchases = control_purchases + test_purchases
        if total_revenue == 0 or total_purchases == 0:
            continue

        control_revenue_pct = control_revenue / total_revenue
        control_purchases_pct = control_purchases / total_purchases

        revenue_rmse = (control_revenue_pct - 0.5) ** 2
        purchases_rmse = (control_purchases_pct - 0.5) ** 2
        combined_rmse = (revenue_rmse + purchases_rmse) ** 0.5

        if combined_rmse < best_rmse:
            best_rmse = combined_rmse
            best_control = items_df.loc[control_idx, "itemName"].tolist()
            best_test = items_df.loc[test_idx, "itemName"].tolist()

    if not best_control or not best_test:
        best_control = items_df.iloc[::2]["itemName"].tolist()
        best_test = items_df.iloc[1::2]["itemName"].tolist()

    return set(best_control), set(best_test)


def fetch_ga4_campaign_data(
    client: BetaAnalyticsDataClient,
    property_id: str,
    start_date: date,
    end_date: date,
    metrics: List[str],
) -> pd.DataFrame:
    if not metrics:
        return pd.DataFrame(columns=CAMPAIGN_DIMENSIONS)

    print(
        f"Loading campaign-level data across {len(metrics)} compatible metrics...",
        flush=True,
    )

    records: Dict[Tuple[str, str, str, str], Dict[str, float]] = {}
    metric_chunks = chunk_list(metrics, MAX_METRICS_PER_REQUEST)

    for chunk_index, chunk in enumerate(metric_chunks, start=1):
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name=d) for d in CAMPAIGN_DIMENSIONS],
            metrics=[Metric(name=m) for m in chunk],
            date_ranges=[
                DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d"),
                )
            ],
            limit=100000,
        )

        response = client.run_report(request)
        for row in response.rows:
            dims = [dv.value or "(not set)" for dv in row.dimension_values]
            key = tuple(dims)
            record = records.setdefault(
                key,
                {
                    dim_name: dim_value
                    for dim_name, dim_value in zip(CAMPAIGN_DIMENSIONS, dims)
                },
            )
            for idx, metric in enumerate(chunk):
                raw = row.metric_values[idx].value
                try:
                    record[metric] = float(raw) if raw not in (None, "") else 0.0
                except ValueError:
                    record[metric] = 0.0

        if len(metric_chunks) > 1:
            print(
                f"  • Completed campaign metric batch {chunk_index}/{len(metric_chunks)}",
                flush=True,
            )

    if not records:
        return pd.DataFrame(columns=CAMPAIGN_DIMENSIONS + metrics)

    df = pd.DataFrame(records.values())
    columns = CAMPAIGN_DIMENSIONS + [metric for metric in metrics if metric in df.columns]
    return df[columns]


def summarise_items_by_group(items_df: pd.DataFrame, control: set, test: set, metrics: List[str]) -> pd.DataFrame:
    if items_df.empty:
        return pd.DataFrame()

    df = items_df.copy()
    df["group"] = df["itemName"].apply(
        lambda name: "Control" if name in control else ("Test" if name in test else "Other")
    )
    df = df[df["group"].isin({"Control", "Test"})]
    numeric_cols = [col for col in metrics if col in df.columns]
    return df.groupby("group")[numeric_cols].sum().reset_index()


def prune_zero_group_metrics(group_summary: pd.DataFrame) -> pd.DataFrame:
    if group_summary.empty:
        return group_summary

    if "group" not in group_summary.columns:
        return group_summary

    metric_cols = [col for col in group_summary.columns if col != "group"]
    keep_cols = [
        col for col in metric_cols if group_summary[col].abs().sum() > 0
    ]

    return group_summary[["group", *keep_cols]] if keep_cols else group_summary[["group"]]


def compute_group_differences(group_summary: pd.DataFrame) -> pd.DataFrame:
    if group_summary.empty or "group" not in group_summary.columns:
        return pd.DataFrame()

    grouped = group_summary.set_index("group")
    if "Control" not in grouped.index or "Test" not in grouped.index:
        return pd.DataFrame()

    control = grouped.loc["Control"]
    test = grouped.loc["Test"]

    records = []
    for metric in grouped.columns:
        control_val = float(control.get(metric, 0.0))
        test_val = float(test.get(metric, 0.0))
        diff = test_val - control_val
        pct_diff = None
        if control_val != 0:
            pct_diff = diff / control_val
        records.append(
            {
                "metric": metric,
                "control": control_val,
                "test": test_val,
                "absolute_diff": diff,
                "percent_diff": pct_diff,
            }
        )

    diff_df = pd.DataFrame(records)
    diff_df = diff_df.sort_values("absolute_diff", key=lambda s: s.abs(), ascending=False)
    return diff_df.reset_index(drop=True)


def fetch_control_test_timeseries(
    client: BetaAnalyticsDataClient,
    property_id: str,
    start_date: date,
    end_date: date,
    control_items: Set[str],
    test_items: Set[str],
    metrics: List[str],
    dimension_filter: Optional[FilterExpression] = None,
) -> pd.DataFrame:
    if not metrics or not control_items or not test_items:
        return pd.DataFrame()

    request = RunReportRequest(
        property=f"properties/{property_id}",
        dimensions=[Dimension(name="date"), Dimension(name="itemName")],
        metrics=[Metric(name=m) for m in metrics],
        date_ranges=[
            DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )
        ],
        limit=250000,
        dimension_filter=dimension_filter,
    )

    try:
        response = client.run_report(request)
    except (InvalidArgument, InternalServerError):
        return pd.DataFrame()

    rows: List[Dict[str, object]] = []
    for row in response.rows:
        date_str = row.dimension_values[0].value
        item_name = row.dimension_values[1].value or "(not set)"
        group = "Control" if item_name in control_items else "Test" if item_name in test_items else None
        if group is None:
            continue

        record: Dict[str, object] = {
            "date": pd.to_datetime(date_str),
            "group": group,
        }
        for idx, metric in enumerate(metrics):
            raw = row.metric_values[idx].value
            try:
                record[metric] = float(raw) if raw not in (None, "") else 0.0
            except ValueError:
                record[metric] = 0.0
        rows.append(record)

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    value_cols = [metric for metric in metrics if metric in df.columns]
    grouped = (
        df.groupby(["date", "group"])[value_cols]
        .sum()
        .reset_index()
        .sort_values("date")
    )
    return grouped


def _ensure_output_dirs(slug: str) -> Tuple[Path, Path, Path]:
    client_dir = GA4_OUTPUT_ROOT / slug
    reports_dir = client_dir / "reports"
    plots_dir = client_dir / "plots"
    for directory in (client_dir, reports_dir, plots_dir):
        directory.mkdir(parents=True, exist_ok=True)
    return client_dir, reports_dir, plots_dir


def save_difference_report(
    slug: str,
    diff_df: pd.DataFrame,
    start_date: date,
    end_date: date,
) -> Tuple[Optional[Path], Optional[Path]]:
    if diff_df.empty:
        return None, None

    _, reports_dir, _ = _ensure_output_dirs(slug)
    timestamp = date.today().strftime("%Y%m%d_%H%M%S")

    csv_path = reports_dir / f"{slug}_CONTROL_TEST_DIFFERENCES_{timestamp}.csv"
    diff_df.to_csv(csv_path, index=False)

    txt_path = reports_dir / f"{slug}_CONTROL_TEST_SUMMARY_{timestamp}.txt"
    with txt_path.open("w", encoding="utf-8") as handle:
        handle.write(f"CONTROL vs TEST SUMMARY ({start_date} → {end_date})\n")
        handle.write("=" * 72 + "\n")
        for _, row in diff_df.iterrows():
            pct_display = (
                f"{row['percent_diff'] * 100:,.2f}%"
                if pd.notna(row["percent_diff"])
                else "n/a"
            )
            handle.write(
                f"{row['metric']}: Control={row['control']:,.2f} | "
                f"Test={row['test']:,.2f} | Diff={row['absolute_diff']:,.2f} "
                f"({pct_display})\n"
            )

    return csv_path, txt_path


def plot_metric_differences(slug: str, diff_df: pd.DataFrame) -> Optional[Path]:
    if diff_df.empty:
        return None

    _, _, plots_dir = _ensure_output_dirs(slug)
    timestamp = date.today().strftime("%Y%m%d_%H%M%S")
    output_path = plots_dir / f"{slug}_METRIC_DIFFERENCES_{timestamp}.png"

    sorted_df = diff_df.sort_values("absolute_diff", key=lambda s: s.abs(), ascending=True)

    fig_height = max(6, 0.35 * len(sorted_df))
    fig, ax = plt.subplots(figsize=(12, fig_height))
    ax.barh(sorted_df["metric"], sorted_df["absolute_diff"], color="#1f77b4")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("Test - Control (absolute difference)")
    ax.set_ylabel("Metric")
    ax.set_title("Control vs Test Differences by Metric")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    return output_path


def plot_metric_control_test_pairs(
    slug: str,
    group_summary: pd.DataFrame,
) -> List[Path]:
    if group_summary.empty or "group" not in group_summary.columns:
        return []

    control = group_summary[group_summary["group"] == "Control"].drop(columns=["group"], errors="ignore")
    test = group_summary[group_summary["group"] == "Test"].drop(columns=["group"], errors="ignore")
    if control.empty or test.empty:
        return []

    control_values = control.iloc[0]
    test_values = test.iloc[0]

    _, _, plots_dir = _ensure_output_dirs(slug)
    timestamp = date.today().strftime("%Y%m%d_%H%M%S")
    output_paths: List[Path] = []

    for metric in control_values.index:
        ctrl_val = float(control_values.get(metric, 0.0))
        test_val = float(test_values.get(metric, 0.0))

        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(["Control", "Test"], [ctrl_val, test_val], color=["#1f77b4", "#ff7f0e"])
        ax.set_title(f"Control vs Test: {metric}")
        ax.set_ylabel(metric)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        fig.tight_layout()

        metric_slug = metric.replace(":", "_").replace("/", "_")
        out_path = plots_dir / f"{slug}_{metric_slug}_CONTROL_TEST_{timestamp}.png"
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        output_paths.append(out_path)

    return output_paths


def plot_campaign_metric_bars(
    slug: str,
    campaign_df: pd.DataFrame,
    metric: str,
    top_n: int = 20,
) -> Optional[Path]:
    if campaign_df.empty or metric not in campaign_df.columns:
        return None

    filtered = campaign_df.copy()
    if "sessionCampaignName" not in filtered.columns:
        return None
    filtered = filtered[~filtered["sessionCampaignName"].str.contains(r"\(", na=False)]
    if filtered.empty:
        return None

    top = filtered.sort_values(metric, ascending=False).head(top_n)

    _, _, plots_dir = _ensure_output_dirs(slug)
    timestamp = date.today().strftime("%Y%m%d_%H%M%S")
    output_path = plots_dir / f"{slug}_CAMPAIGN_{metric}_{timestamp}.png"

    fig, ax = plt.subplots(figsize=(12, max(4, 0.4 * len(top))))
    ax.barh(top["sessionCampaignName"], top[metric], color="#2ca02c")
    ax.invert_yaxis()
    ax.set_xlabel(metric)
    ax.set_title(f"Top {len(top)} Campaigns by {metric}")
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    return output_path


def plot_timeseries(
    slug: str,
    timeseries_df: pd.DataFrame,
    metrics: List[str],
) -> List[Path]:
    if timeseries_df.empty:
        return []

    metrics = [metric for metric in metrics if metric in timeseries_df.columns]
    if not metrics:
        return []

    _, _, plots_dir = _ensure_output_dirs(slug)
    timestamp = date.today().strftime("%Y%m%d_%H%M%S")
    output_paths: List[Path] = []
    colors = {"Control": "#1f77b4", "Test": "#ff7f0e"}

    for metric in metrics:
        pivot = timeseries_df.pivot(index="date", columns="group", values=metric)
        if pivot.empty:
            continue

        dates = pivot.index.sort_values()
        if len(dates) < 2:
            continue

        split_idx = len(dates) // 2
        control_series = pivot.get("Control")
        test_series = pivot.get("Test")

        if control_series is not None:
            control_series = control_series.reindex(dates)
            control_series.iloc[split_idx:] = float("nan")

        if test_series is not None:
            test_series = test_series.reindex(dates)
            test_series.iloc[:split_idx] = float("nan")

        fig, ax = plt.subplots(figsize=(12, 4))
        if control_series is not None:
            ax.plot(
                dates,
                control_series,
                label="Control",
                color=colors.get("Control", "#1f77b4"),
                linewidth=2,
            )
        if test_series is not None:
            ax.plot(
                dates,
                test_series,
                label="Test",
                color=colors.get("Test", "#ff7f0e"),
                linewidth=2,
            )
        ax.set_title(f"Control vs Test Timeseries – {metric}")
        ax.set_xlabel("Date")
        ax.set_ylabel(metric)
        ax.legend()
        ax.grid(True, linestyle="--", alpha=0.3)
        fig.tight_layout()

        metric_slug = metric.replace(":", "_").replace("/", "_")
        out_path = plots_dir / f"{slug}_TIMESERIES_{metric_slug}_{timestamp}.png"
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        output_paths.append(out_path)

    return output_paths


def prune_zero_campaign_metrics(campaign_df: pd.DataFrame) -> pd.DataFrame:
    if campaign_df.empty:
        return campaign_df

    metric_cols = [col for col in campaign_df.columns if col not in CAMPAIGN_DIMENSIONS]
    keep_cols = [
        col for col in metric_cols if campaign_df[col].abs().sum() > 0
    ]

    return campaign_df[CAMPAIGN_DIMENSIONS + keep_cols] if keep_cols else campaign_df[CAMPAIGN_DIMENSIONS]


@dataclass
class AnalysisResult:
    raw_data: pd.DataFrame
    grouped_summary: pd.DataFrame
    group_differences: pd.DataFrame
    campaign_summary: pd.DataFrame
    item_metrics: List[str]
    campaign_metrics: List[str]
    control_items: Set[str]
    test_items: Set[str]
    timeseries: pd.DataFrame
    timeseries_metrics: List[str]


def run_analysis(
    client_name: str,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
    ga4_client: Optional[BetaAnalyticsDataClient] = None,
) -> AnalysisResult:
    if client_name not in CLIENT_CATALOG:
        raise ValueError(f"Unknown client '{client_name}'. Available: {', '.join(CLIENT_CATALOG)}")

    property_id = CLIENT_CATALOG[client_name]
    start_date = date.today() - timedelta(days=lookback_days)
    end_date = date.today() - timedelta(days=1)

    client = ga4_client or ga4_authenticate()
    country = COUNTRY_OVERRIDES.get(client_name, DEFAULT_COUNTRY)

    dimension_filter = None
    if country:
        dimension_filter = FilterExpression(
            filter=Filter(
                field_name="country",
                string_filter=Filter.StringFilter(value=country),
            )
        )

    metric_candidates = INITIAL_METRICS.copy()
    print(
        f"Checking compatibility for {len(metric_candidates)} predefined Shopping/PMax metrics...",
        flush=True,
    )

    item_base_metrics = ["itemRevenue", "itemsPurchased"]
    item_metrics = determine_compatible_metrics(
        client,
        property_id,
        dimensions=["itemName"],
        metric_candidates=metric_candidates,
        start_date=start_date,
        end_date=end_date,
        dimension_filter=dimension_filter,
        base_metrics=item_base_metrics,
        progress_label="Item-level metrics",
    )
    required_item_metrics = {"itemRevenue", "itemsPurchased"}
    missing_required = required_item_metrics - set(item_metrics)
    if missing_required:
        raise RuntimeError(
            f"Missing required item metrics for analysis: {', '.join(sorted(missing_required))}."
        )

    item_df = _fetch_item_level_data(
        client,
        property_id,
        start_date,
        end_date,
        country,
        item_metrics,
    )
    control_products, test_products = generate_split_groups(item_df)
    group_summary = summarise_items_by_group(item_df, control_products, test_products, item_metrics)
    group_summary = prune_zero_group_metrics(group_summary)
    filtered_metrics = [col for col in group_summary.columns if col != "group"]
    if filtered_metrics:
        item_metrics = [metric for metric in item_metrics if metric in filtered_metrics]
    else:
        item_metrics = []
    group_differences = compute_group_differences(group_summary)

    campaign_base_metrics = [metric for metric in ["itemRevenue", "itemsPurchased"] if metric in metric_candidates]
    if not campaign_base_metrics:
        campaign_base_metrics = ["itemRevenue"] if "itemRevenue" in metric_candidates else []
    campaign_candidates = metric_candidates.copy()
    for metric in campaign_base_metrics:
        if metric not in campaign_candidates:
            campaign_candidates.append(metric)

    campaign_metrics = determine_compatible_metrics(
        client,
        property_id,
        dimensions=CAMPAIGN_DIMENSIONS,
        metric_candidates=campaign_candidates,
        start_date=start_date,
        end_date=end_date,
        base_metrics=campaign_base_metrics,
        progress_label="Campaign-level metrics",
    )
    campaign_df = fetch_ga4_campaign_data(
        client,
        property_id,
        start_date,
        end_date,
        campaign_metrics,
    )
    campaign_df = prune_zero_campaign_metrics(campaign_df)
    if not campaign_df.empty:
        campaign_metrics = [
            metric for metric in campaign_metrics if metric in campaign_df.columns
        ]
    else:
        campaign_metrics = []

    timeseries_metrics = [metric for metric in ["itemRevenue", "itemsPurchased", "purchaseRevenue"] if metric in item_metrics]
    if not timeseries_metrics:
        timeseries_metrics = item_metrics[: min(2, len(item_metrics))]

    timeseries_df = fetch_control_test_timeseries(
        client,
        property_id,
        start_date,
        end_date,
        control_products,
        test_products,
        timeseries_metrics,
        dimension_filter=dimension_filter,
    )

    return AnalysisResult(
        raw_data=item_df,
        grouped_summary=group_summary,
        group_differences=group_differences,
        campaign_summary=campaign_df,
        item_metrics=item_metrics,
        campaign_metrics=campaign_metrics,
        control_items=control_products,
        test_items=test_products,
        timeseries=timeseries_df,
        timeseries_metrics=timeseries_metrics,
    )


def export_results(client_name: str, result: AnalysisResult, start_date: date, end_date: date) -> Path:
    slug = slugify_client(client_name)
    timestamp = date.today().strftime("%Y%m%d")
    client_dir, _, _ = _ensure_output_dirs(slug)
    export_path = client_dir / f"{slug}_SHOPPING_PMAX_ANALYSIS_{timestamp}.xlsx"

    with pd.ExcelWriter(export_path) as writer:
        metadata_df = pd.DataFrame({
            "client": [client_name],
            "start_date": [start_date],
            "end_date": [end_date],
            "rows": [len(result.raw_data)],
        })
        metadata_df.to_excel(writer, sheet_name="Metadata", index=False)

        result.raw_data.to_excel(writer, sheet_name="Item_Level", index=False)
        result.grouped_summary.to_excel(writer, sheet_name="Group_Summary", index=False)
        result.campaign_summary.to_excel(writer, sheet_name="Campaign_Summary", index=False)

        if not result.group_differences.empty:
            result.group_differences.to_excel(writer, sheet_name="Group_Differences", index=False)

        if not result.timeseries.empty:
            result.timeseries.to_excel(writer, sheet_name="Control_Test_Timeseries", index=False)

        metrics_sheet = pd.DataFrame(
            {
                "item_metrics": [", ".join(result.item_metrics)],
                "campaign_metrics": [", ".join(result.campaign_metrics)],
            }
        )
        metrics_sheet.to_excel(writer, sheet_name="Metrics_Used", index=False)

    return export_path


def process_client(
    client_name: str,
    ga4_client: BetaAnalyticsDataClient,
    lookback_days: int,
    position: int,
    total: int,
) -> bool:
    start_date = date.today() - timedelta(days=lookback_days)
    end_date = date.today() - timedelta(days=1)

    print("\n" + "-" * 80)
    print(f"CLIENT {position}/{total}: {client_name}")
    print("-" * 80)
    print(f"Running GA4 Shopping/PMax analysis for {client_name} ({start_date} → {end_date})")

    try:
        result = run_analysis(client_name, lookback_days, ga4_client)
    except Exception as exc:  # noqa: BLE001
        print(f"✗ ERROR processing {client_name}: {exc}")
        return False

    print("\nGrouped Summary (Control vs Test):")
    print(result.grouped_summary)

    print("\nMetrics used (item-level):", ", ".join(result.item_metrics) or "None")
    print("Metrics used (campaign-level):", ", ".join(result.campaign_metrics) or "None")

    if not result.campaign_summary.empty and "itemRevenue" in result.campaign_summary.columns:
        print("\nTop Campaigns by itemRevenue (overall):")
        top_campaigns = result.campaign_summary.sort_values("itemRevenue", ascending=False).head(20)
        columns_to_show = [
            col
            for col in ["sessionCampaignName", "itemRevenue", "itemsPurchased", "purchaseRevenue"]
            if col in top_campaigns.columns
        ]
        print(top_campaigns[columns_to_show])
    else:
        print("\nCampaign summary returned no compatible metrics.")

    export_path = export_results(client_name, result, start_date, end_date)
    print(f"\n✓ Exported analysis to {export_path}")

    slug = slugify_client(client_name)
    diff_csv_path, diff_txt_path = save_difference_report(slug, result.group_differences, start_date, end_date)
    diff_plot_path = plot_metric_differences(slug, result.group_differences)
    control_test_plot_paths = plot_metric_control_test_pairs(slug, result.grouped_summary)
    timeseries_plot_paths = plot_timeseries(slug, result.timeseries, result.timeseries_metrics)
    campaign_revenue_plot = plot_campaign_metric_bars(slug, result.campaign_summary, "itemRevenue")
    campaign_purchases_plot = plot_campaign_metric_bars(slug, result.campaign_summary, "itemsPurchased")

    if diff_csv_path:
        print(f"  • Control/Test differences CSV: {diff_csv_path}")
    if diff_txt_path:
        print(f"  • Control/Test summary: {diff_txt_path}")
    if diff_plot_path:
        print(f"  • Metric differences plot: {diff_plot_path}")
    for path in control_test_plot_paths:
        print(f"  • Control/Test bar plot: {path}")
    for path in timeseries_plot_paths:
        print(f"  • Control/Test timeseries plot: {path}")
    if campaign_revenue_plot:
        print(f"  • Campaign itemRevenue plot: {campaign_revenue_plot}")
    if campaign_purchases_plot:
        print(f"  • Campaign itemsPurchased plot: {campaign_purchases_plot}")

    if diff_txt_path:
        with diff_txt_path.open("a", encoding="utf-8") as handle:
            handle.write("\nGENERATED ARTIFACTS\n")
            handle.write("-" * 72 + "\n")
            if diff_csv_path:
                handle.write(f"Differences CSV: {diff_csv_path}\n")
            if diff_plot_path:
                handle.write(f"Overall differences plot: {diff_plot_path}\n")
            for path in control_test_plot_paths:
                handle.write(f"Per-metric control/test plot: {path}\n")
            for path in timeseries_plot_paths:
                handle.write(f"Timeseries plot: {path}\n")
            if campaign_revenue_plot:
                handle.write(f"Campaign itemRevenue plot: {campaign_revenue_plot}\n")
            if campaign_purchases_plot:
                handle.write(f"Campaign itemsPurchased plot: {campaign_purchases_plot}\n")

    return True


def main(target_client: Optional[str] = None, lookback_days: int = DEFAULT_LOOKBACK_DAYS) -> None:
    if target_client:
        if target_client not in CLIENT_CATALOG:
            raise ValueError(
                f"Unknown client '{target_client}'. Available: {', '.join(sorted(CLIENT_CATALOG))}"
            )
        clients = [target_client]
    else:
        clients = sorted(CLIENT_CATALOG.keys())

    total_clients = len(clients)
    start_ts = datetime.now()

    print("\n" + "=" * 80)
    print("GA4 SHOPPING/PMAX ANALYSIS – PORTFOLIO RUN")
    print("=" * 80)
    print(f"Total clients: {total_clients}")
    print(f"Lookback period: {lookback_days} days")
    print(f"Started: {start_ts:%B %d, %Y %H:%M:%S}\n")

    print("Authenticating with GA4 API...")
    ga4_client = ga4_authenticate()
    print("✓ Authentication successful\n")

    successes = 0
    failures = 0

    for idx, client_name in enumerate(clients, start=1):
        if process_client(client_name, ga4_client, lookback_days, idx, total_clients):
            successes += 1
        else:
            failures += 1

    duration = datetime.now() - start_ts

    print("\n" + "=" * 80)
    print("GA4 SHOPPING/PMAX ANALYSIS – SUMMARY")
    print("=" * 80)
    print(f"Successful: {successes}/{total_clients}")
    print(f"Failed: {failures}/{total_clients}")
    print(f"Total runtime: {duration.total_seconds() / 60:.1f} minutes")
    if failures:
        print("⚠️  Review errors above for failed clients.")
    else:
        print("✓ All clients processed successfully.")
    print("Outputs stored in client folders under 'GA4_exports'.")


if __name__ == "__main__":
    main()
