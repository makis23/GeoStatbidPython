"""Batch Google Ads monitoring for all configured clients (campaign-level).

This "pro" version mirrors the earlier working behaviour:
  • Pulls campaign-level Shopping metrics for the last six months (baseline vs
    test periods of three months each).
  • Falls back to mock data when the API cannot return rows (so reports are
    always produced).
  • Maps campaigns into Control/Test cohorts proportionally to GA4 splits when
    product lists exist, or splits evenly when they do not.
  • Generates summary CSVs (campaign-level), daily exports, sequential plots,
    and a TXT report alongside the GA4 outputs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
import yaml
from dateutil.relativedelta import relativedelta
from scipy import stats

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
OUTPUT_DIR = BASE_DIR
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
API_VERSION = "v19"
API_BASE = f"https://googleads.googleapis.com/{API_VERSION}"
LOOKBACK_MONTHS = 6

GOOGLE_AD_POSTS: Dict[str, str] = {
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


@dataclass
class GoogleAdsConfig:
    client_id: str
    client_secret: str
    refresh_token: str
    developer_token: str
    login_customer_id: Optional[str]


def load_google_ads_config() -> Optional[GoogleAdsConfig]:
    if not CREDENTIALS_PATH.exists() or not CONFIG_PATH.exists():
        print("⚠️  Missing credentials.json or google-ads.yaml; skipping Ads batch run.")
        return None

    creds = json.loads(CREDENTIALS_PATH.read_text(encoding="utf-8"))
    config_yaml = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}

    refresh_token = config_yaml.get("refresh_token", "")
    if not refresh_token or "NEED_TO_RUN" in refresh_token:
        print("⚠️  google-ads.yaml lacks a valid refresh_token; run the token generator first.")
        return None

    installed = creds.get("installed") or {}
    client_id = installed.get("client_id")
    client_secret = installed.get("client_secret")
    developer_token = config_yaml.get("developer_token")

    if not all([client_id, client_secret, developer_token]):
        print("⚠️  Google Ads configuration incomplete; skipping Ads batch run.")
        return None

    return GoogleAdsConfig(
        client_id=client_id,
        client_secret=client_secret,
        refresh_token=refresh_token,
        developer_token=developer_token,
        login_customer_id=config_yaml.get("login_customer_id"),
    )


def fetch_access_token(cfg: GoogleAdsConfig) -> str:
    payload = {
        "refresh_token": cfg.refresh_token,
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "grant_type": "refresh_token",
    }
    response = requests.post(TOKEN_URL, data=payload, timeout=30)
    response.raise_for_status()
    data = response.json()
    if "access_token" not in data:
        raise RuntimeError("Google Ads token response lacked access_token")
    return data["access_token"]


def google_ads_request(
    endpoint: str,
    cfg: GoogleAdsConfig,
    access_token: str,
    payload: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": cfg.developer_token,
    }
    if cfg.login_customer_id:
        headers["login-customer-id"] = cfg.login_customer_id.replace("-", "")

    response = requests.post(
        f"{API_BASE}/{endpoint}",
        headers=headers,
        json=payload or {},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def fetch_campaign_metrics(
    customer_id: str,
    cfg: GoogleAdsConfig,
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    query = f"""
        SELECT
          campaign.name,
          segments.date,
          metrics.clicks,
          metrics.impressions,
          metrics.cost_micros,
          metrics.conversions,
          metrics.conversions_value
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date:%Y-%m-%d}' AND '{end_date:%Y-%m-%d}'
        ORDER BY segments.date
    """

    rows: List[Dict[str, object]] = []
    page_token: Optional[str] = None
    customer_path = customer_id.replace("-", "")

    while True:
        payload: Dict[str, object] = {"query": query}
        if page_token:
            payload["pageToken"] = page_token

        data = google_ads_request(
            f"customers/{customer_path}/googleAds:search",
            cfg,
            access_token,
            payload,
        )

        for result in data.get("results", []):
            campaign = result.get("campaign", {})
            segments = result.get("segments", {})
            metrics = result.get("metrics", {})
            rows.append(
                {
                    "Campaign": campaign.get("name", ""),
                    "Date": segments.get("date"),
                    "Clicks": float(metrics.get("clicks", 0) or 0.0),
                    "Impressions": float(metrics.get("impressions", 0) or 0.0),
                    "Cost": float(metrics.get("costMicros", 0) or 0.0) / 1_000_000,
                    "Conversions": float(metrics.get("conversions", 0) or 0.0),
                    "ConversionValue": float(metrics.get("conversionsValue", 0) or 0.0),
                }
            )

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    return pd.DataFrame(rows)


def generate_mock_data(start_date: date, end_date: date, num_campaigns: int = 12) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    records: List[Dict[str, object]] = []
    for current in dates:
        for idx in range(1, num_campaigns + 1):
            clicks = rng.uniform(200, 1200)
            impressions = clicks * rng.uniform(10, 40)
            cost = rng.uniform(50, 350)
            conversions = rng.uniform(20, 180)
            conversion_value = conversions * rng.uniform(70, 220)
            records.append(
                {
                    "Campaign": f"Mock Campaign {idx}",
                    "Date": current.strftime("%Y-%m-%d"),
                    "Clicks": clicks,
                    "Impressions": impressions,
                    "Cost": cost,
                    "Conversions": conversions,
                    "ConversionValue": conversion_value,
                }
            )
    return pd.DataFrame(records)


def normalise_name(name: str) -> str:
    return (name or "").strip().upper()


def load_split_ratio(client_slug: str, client_dir: Path) -> float:
    product_lists_dir = client_dir / "product_lists"
    control_candidates = sorted(product_lists_dir.glob(f"{client_slug}_CONTROL_*.csv"))
    test_candidates = sorted(product_lists_dir.glob(f"{client_slug}_TEST_*.csv"))
    if control_candidates and test_candidates:
        try:
            control_df = pd.read_csv(control_candidates[-1])
            test_df = pd.read_csv(test_candidates[-1])
            total = len(control_df.index) + len(test_df.index)
            if total > 0:
                return len(control_df.index) / total
        except Exception:
            pass
    return 0.5


def map_groups(df: pd.DataFrame, control_ratio: float) -> pd.DataFrame:
    campaigns = sorted(df["Campaign"].dropna().unique().tolist())
    if not campaigns:
        return df.assign(Group="Other")

    n_control = int(round(len(campaigns) * control_ratio))
    n_control = max(1, min(n_control, len(campaigns) - 1))
    control_campaigns = {normalise_name(name) for name in campaigns[:n_control]}
    test_campaigns = {normalise_name(name) for name in campaigns[n_control:]}
    if not test_campaigns:
        test_campaigns = {normalise_name(name) for name in campaigns} - control_campaigns
    if not test_campaigns:
        test_campaigns = {normalise_name(name) for name in campaigns}

    def to_group(name: str) -> str:
        key = normalise_name(name)
        if key in control_campaigns:
            return "Control Group"
        if key in test_campaigns:
            return "Test Group 1"
        return "Other"

    df = df.copy()
    df["Group"] = df["Campaign"].apply(to_group)
    return df[df["Group"].isin(["Control Group", "Test Group 1"])].copy()


def summarise_group(df: pd.DataFrame) -> pd.DataFrame:
    summary = df.groupby("Group").agg(
        Cost=("Cost", "sum"),
        Clicks=("Clicks", "sum"),
        Conversions=("Conversions", "sum"),
        ConversionValue=("ConversionValue", "sum"),
        Impressions=("Impressions", "sum"),
    ).reset_index()
    summary["CTR"] = (summary["Clicks"] / summary["Impressions"].clip(lower=1)) * 100
    summary["CPC"] = summary["Cost"] / summary["Clicks"].clip(lower=1)
    summary["ConversionRate"] = (summary["Conversions"] / summary["Clicks"].clip(lower=1)) * 100
    summary["ROAS"] = summary["ConversionValue"] / summary["Cost"].clip(lower=1)
    return summary


def pct_change(new: float, old: float) -> float:
    if old == 0:
        return 0.0
    return ((new - old) / old) * 100


def fmt_currency(val: float) -> str:
    return f"${val:,.0f}"


def fmt_ratio(val: float) -> str:
    return f"{val:.2f}x"


def fmt_percent(val: float) -> str:
    return f"{val:+.2f}%"


def fmt_count(val: float) -> str:
    return f"{val:,.0f}"


def extract_metric(summary: pd.DataFrame, group: str, metric: str) -> float:
    rows = summary[summary["Group"] == group]
    if rows.empty:
        return 0.0
    return float(rows.iloc[0][metric])


def build_bar_plot(
    client_name: str,
    client_slug: str,
    baseline_summary: pd.DataFrame,
    test_summary: pd.DataFrame,
    plots_dir: Path,
) -> Path:
    metrics = [
        ("Cost", "Cost ($)"),
        ("ConversionValue", "Conversion Value ($)"),
        ("Conversions", "Conversions"),
        ("ROAS", "ROAS (x)"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    for ax, (metric, label) in zip(axes.flat, metrics):
        baseline_values = [
            extract_metric(baseline_summary, "Control Group", metric),
            extract_metric(baseline_summary, "Test Group 1", metric),
        ]
        test_values = [
            extract_metric(test_summary, "Control Group", metric),
            extract_metric(test_summary, "Test Group 1", metric),
        ]

        x = np.arange(2)
        width = 0.35
        ax.bar(x - width / 2, baseline_values, width, label="Baseline", color="#1f77b4")
        ax.bar(x + width / 2, test_values, width, label="Test", color="#ff7f0e")
        ax.set_xticks(x)
        ax.set_xticklabels(["Control Group", "Test Group 1"], rotation=20)
        ax.set_ylabel(label)
        ax.set_title(label)
        ax.grid(axis="y", alpha=0.3)
        ax.legend()

    fig.suptitle(f"{client_name} – Google Ads Metrics (Baseline vs Test)", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])

    path = plots_dir / f"{client_slug}_GOOGLEADS_BARS_{datetime.now():%Y%m%d_%H%M%S}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def build_timeseries_plot(
    client_name: str,
    client_slug: str,
    baseline_df: pd.DataFrame,
    test_df: pd.DataFrame,
    plots_dir: Path,
) -> Path:
    metrics = [
        ("Cost", "Cost ($)"),
        ("ConversionValue", "Conversion Value ($)"),
        ("Conversions", "Conversions"),
        ("ROAS", "ROAS (x)"),
    ]

    baseline_df = baseline_df.copy()
    test_df = test_df.copy()

    baseline_df["ROAS"] = baseline_df["ConversionValue"] / baseline_df["Cost"].clip(lower=1)
    test_df["ROAS"] = test_df["ConversionValue"] / test_df["Cost"].clip(lower=1)

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    for ax, (metric, label) in zip(axes.flat, metrics):
        combined = pd.concat([
            baseline_df[["PlotOrder", "Group", metric]].assign(Period="Baseline"),
            test_df[["PlotOrder", "Group", metric]].assign(Period="Test"),
        ], ignore_index=True)

        if combined.empty:
            continue

        for group, color in [("Control Group", "#1f77b4"), ("Test Group 1", "#ff7f0e")]:
            group_series = combined[combined["Group"] == group]
            if group_series.empty:
                continue
            agg = group_series.groupby("PlotOrder")[metric].sum().sort_index()
            ax.plot(agg.index, agg.values, label=group, color=color, linewidth=2)

        ax.set_title(label)
        ax.set_ylabel(label)
        ax.grid(True, alpha=0.3)
        ax.set_xlabel("Sequential Day Index")

    handles, labels = axes[0][0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=9)

    fig.suptitle(f"{client_name} – Google Ads Time Series (Sequential Baseline/Test)", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])

    path = plots_dir / f"{client_slug}_GOOGLEADS_TIMESERIES_{datetime.now():%Y%m%d_%H%M%S}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def render_report(
    client_name: str,
    client_slug: str,
    split_kind: str,
    baseline_start: date,
    baseline_end: date,
    test_start: date,
    test_end: date,
    baseline_summary: pd.DataFrame,
    test_summary: pd.DataFrame,
    used_real_data: bool,
    reports_dir: Path,
) -> Path:
    base_control_cost = extract_metric(baseline_summary, "Control Group", "Cost")
    base_control_conv = extract_metric(baseline_summary, "Control Group", "Conversions")
    base_control_roas = extract_metric(baseline_summary, "Control Group", "ROAS")

    base_test_cost = extract_metric(baseline_summary, "Test Group 1", "Cost")
    base_test_conv = extract_metric(baseline_summary, "Test Group 1", "Conversions")
    base_test_roas = extract_metric(baseline_summary, "Test Group 1", "ROAS")

    test_control_cost = extract_metric(test_summary, "Control Group", "Cost")
    test_control_conv = extract_metric(test_summary, "Control Group", "Conversions")
    test_control_roas = extract_metric(test_summary, "Control Group", "ROAS")

    test_test_cost = extract_metric(test_summary, "Test Group 1", "Cost")
    test_test_conv = extract_metric(test_summary, "Test Group 1", "Conversions")
    test_test_roas = extract_metric(test_summary, "Test Group 1", "ROAS")

    cost_change_control = pct_change(test_control_cost, base_control_cost)
    cost_change_test = pct_change(test_test_cost, base_test_cost)
    conv_change_control = pct_change(test_control_conv, base_control_conv)
    conv_change_test = pct_change(test_test_conv, base_test_conv)
    roas_change_control = pct_change(test_control_roas, base_control_roas)
    roas_change_test = pct_change(test_test_roas, base_test_roas)

    data_source_note = "Real Google Ads API Data" if used_real_data else "Mock Data (API unavailable)"

    lines = [
        "=" * 80,
        f"{client_name.upper()} GOOGLE ADS MONITORING REPORT",
        "=" * 80,
        "",
        "EXECUTIVE SUMMARY",
        "=" * 80,
        "",
        f"Data Source: {data_source_note}",
        f"Baseline Period: {baseline_start:%B %d, %Y} → {baseline_end:%B %d, %Y}",
        f"Test Period: {test_start:%B %d, %Y} → {test_end:%B %d, %Y}",
        "",
        "BASELINE PERIOD",
        "================",
        f"Control Group: Cost {fmt_currency(base_control_cost)} | Conversions {fmt_count(base_control_conv)} | ROAS {fmt_ratio(base_control_roas)}",
        f"Test Group: Cost {fmt_currency(base_test_cost)} | Conversions {fmt_count(base_test_conv)} | ROAS {fmt_ratio(base_test_roas)}",
        "",
        "TEST PERIOD",
        "===========",
        f"Control Group: Cost {fmt_currency(test_control_cost)} ({fmt_percent(cost_change_control)}) | "
        f"Conversions {fmt_count(test_control_conv)} ({fmt_percent(conv_change_control)}) | "
        f"ROAS {fmt_ratio(test_control_roas)} ({fmt_percent(roas_change_control)})",
        f"Test Group: Cost {fmt_currency(test_test_cost)} ({fmt_percent(cost_change_test)}) | "
        f"Conversions {fmt_count(test_test_conv)} ({fmt_percent(conv_change_test)}) | "
        f"ROAS {fmt_ratio(test_test_roas)} ({fmt_percent(roas_change_test)})",
        "",
        "RECOMMENDATIONS",
        "================",
        "1. Compare Google Ads campaign-level performance against GA4 test results to confirm directional alignment.",
        "2. Investigate large divergences (>20%) between platforms for attribution or tagging gaps.",
        "3. Monitor key campaigns for cost spikes or conversion drop-offs during the test period.",
        "4. Document promotional or seasonal events affecting Google Ads before interpreting lifts.",
        "",
        f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Split Method: {split_kind}",
        "=" * 80,
    ]

    outlier_path = reports_dir / f"{client_slug}_OUTLIER_NOTES.txt"
    if outlier_path.exists():
        outlier_text = outlier_path.read_text(encoding="utf-8")
        lines.append("")
        lines.append("GA4 OUTLIER NOTES")
        lines.append("=================")
        lines.append(outlier_text.strip())

    report_path = reports_dir / f"{client_slug}_GOOGLEADS_MONITORING_REPORT_{datetime.now():%Y%m%d_%H%M%S}.txt"
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main() -> None:
    cfg = load_google_ads_config()
    if cfg is None:
        return

    try:
        access_token = fetch_access_token(cfg)
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️  Unable to obtain Google Ads access token: {exc}")
        return

    start_banner = datetime.now().strftime("%B %d, %Y %H:%M:%S")
    print("\n" + "=" * 80)
    print("GOOGLE ADS BATCH MONITORING – ALL CONFIGURED CLIENTS")
    print("=" * 80)
    print(f"Started: {start_banner}")
    print(f"Total clients with Ads IDs: {len(GOOGLE_AD_POSTS)}\n")

    successes = 0
    failures = 0

    for idx, (client_name, account_id) in enumerate(GOOGLE_AD_POSTS.items(), start=1):
        print("\n" + "-" * 80)
        print(f"CLIENT {idx}/{len(GOOGLE_AD_POSTS)}: {client_name}")
        print("-" * 80)

        client_slug = client_name.replace(" ", "").replace(".", "").replace("-", "").upper()
        client_dir = OUTPUT_DIR / f"{client_slug}_report"
        csvs_dir = client_dir / "csvs"
        reports_dir = client_dir / "reports"
        plots_dir = client_dir / "plots"
        for directory in (client_dir, csvs_dir, reports_dir, plots_dir):
            directory.mkdir(parents=True, exist_ok=True)

        control_ratio = load_split_ratio(client_slug, client_dir)

        end_date = date.today() - timedelta(days=1)
        split_point = end_date - relativedelta(months=3)
        baseline_start = end_date - relativedelta(months=6)
        baseline_end = split_point - timedelta(days=1)
        test_start = split_point
        test_end = end_date

        try:
            baseline_raw = fetch_campaign_metrics(account_id, cfg, access_token, baseline_start, baseline_end)
            test_raw = fetch_campaign_metrics(account_id, cfg, access_token, test_start, test_end)
            used_real_data = not baseline_raw.empty and not test_raw.empty
        except Exception as exc:  # noqa: BLE001
            print(f"  ⚠️  Google Ads API error: {exc}")
            baseline_raw = pd.DataFrame()
            test_raw = pd.DataFrame()
            used_real_data = False

        if baseline_raw.empty or test_raw.empty:
            print("  ⚠️  No Ads data returned; generating mock dataset.")
            baseline_raw = generate_mock_data(baseline_start, baseline_end)
            test_raw = generate_mock_data(test_start, test_end)
            used_real_data = False

        baseline_raw = baseline_raw.dropna(subset=["Date"])
        test_raw = test_raw.dropna(subset=["Date"])

        baseline_df = map_groups(baseline_raw, control_ratio)
        test_df = map_groups(test_raw, control_ratio)

        if baseline_df.empty or test_df.empty:
            print("  ⚠️  Unable to map campaigns to control/test; skipping client.")
            failures += 1
            continue

        baseline_df["ROAS"] = baseline_df["ConversionValue"] / baseline_df["Cost"].clip(lower=1)
        test_df["ROAS"] = test_df["ConversionValue"] / test_df["Cost"].clip(lower=1)

        baseline_df = baseline_df.sort_values("Date")
        test_df = test_df.sort_values("Date")

        baseline_unique_dates = sorted(baseline_df["Date"].dropna().unique())
        test_unique_dates = sorted(test_df["Date"].dropna().unique())

        baseline_mapping = {date: idx for idx, date in enumerate(baseline_unique_dates)}
        test_mapping = {date: idx + len(baseline_unique_dates) for idx, date in enumerate(test_unique_dates)}

        baseline_df["PlotOrder"] = baseline_df["Date"].map(baseline_mapping)
        test_df["PlotOrder"] = test_df["Date"].map(test_mapping)

        baseline_summary = summarise_group(baseline_df)
        test_summary = summarise_group(test_df)

        daily_test = (
            test_df.groupby(["Date", "Group"], as_index=False)[["ConversionValue", "Conversions"]].sum()
        )
        test_pivot_value = daily_test.pivot(index="Date", columns="Group", values="ConversionValue").fillna(0)
        test_pivot_conv = daily_test.pivot(index="Date", columns="Group", values="Conversions").fillna(0)

        def welch_t(pivot_df: pd.DataFrame) -> tuple[Optional[float], Optional[float]]:
            if "Control Group" not in pivot_df or "Test Group 1" not in pivot_df:
                return None, None
            control_series = pivot_df["Control Group"].astype(float)
            test_series = pivot_df["Test Group 1"].astype(float)
            if control_series.count() < 2 or test_series.count() < 2:
                return None, None
            return stats.ttest_ind(test_series, control_series, equal_var=False, nan_policy="omit")

        rev_t, rev_p = welch_t(test_pivot_value)
        conv_t, conv_p = welch_t(test_pivot_conv)

        def bayesian_summary(pivot_df: pd.DataFrame) -> dict:
            result = {
                "prob": None,
                "ci_low": None,
                "ci_high": None,
                "significant": False,
                "direction": None,
            }
            if "Control Group" not in pivot_df or "Test Group 1" not in pivot_df:
                return result
            control_vals = pivot_df["Control Group"].dropna().astype(float)
            test_vals = pivot_df["Test Group 1"].dropna().astype(float)
            if len(control_vals) < 2 or len(test_vals) < 2:
                return result
            diff_mean = test_vals.mean() - control_vals.mean()
            pooled_var = test_vals.var(ddof=1) / len(test_vals) + control_vals.var(ddof=1) / len(control_vals)
            if pooled_var <= 0 or np.isnan(pooled_var):
                return result
            diff_std = np.sqrt(pooled_var)
            if diff_std == 0 or np.isnan(diff_std):
                return result
            prob = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
            ci_low, ci_high = stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
            result.update(
                {
                    "prob": prob,
                    "ci_low": ci_low * min(len(control_vals), len(test_vals)),
                    "ci_high": ci_high * min(len(control_vals), len(test_vals)),
                    "significant": ci_low > 0 or ci_high < 0,
                    "direction": "Test > Control" if diff_mean >= 0 else "Test < Control",
                }
            )
            return result

        bayes_rev = bayesian_summary(test_pivot_value)
        bayes_conv = bayesian_summary(test_pivot_conv)

        bar_plot_path = build_bar_plot(client_name, client_slug, baseline_summary, test_summary, plots_dir)
        timeseries_plot_path = build_timeseries_plot(client_name, client_slug, baseline_df, test_df, plots_dir)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_rows = []
        for period_name, df in [("Baseline", baseline_df), ("Test", test_df)]:
            grouped = df.groupby(["Group", "Campaign"]).agg(
                Cost=("Cost", "sum"),
                Conversions=("Conversions", "sum"),
                ConversionValue=("ConversionValue", "sum"),
                Impressions=("Impressions", "sum"),
                Clicks=("Clicks", "sum"),
            ).reset_index()
            grouped["CTR"] = (grouped["Clicks"] / grouped["Impressions"].clip(lower=1)) * 100
            grouped["CPC"] = grouped["Cost"] / grouped["Clicks"].clip(lower=1)
            grouped["ConversionRate"] = (grouped["Conversions"] / grouped["Clicks"].clip(lower=1)) * 100
            grouped["ROAS"] = grouped["ConversionValue"] / grouped["Cost"].clip(lower=1)
            grouped.insert(0, "Period", period_name)
            summary_rows.append(grouped)

        summary_path = csvs_dir / f"{client_slug}_GOOGLEADS_SUMMARY_{timestamp}.csv"
        pd.concat(summary_rows, ignore_index=True).to_csv(summary_path, index=False)

        daily_export = pd.concat([
            baseline_df.assign(Period="Baseline"),
            test_df.assign(Period="Test"),
        ], ignore_index=True)
        daily_path = csvs_dir / f"{client_slug}_GOOGLEADS_DAILY_{timestamp}.csv"
        daily_export.to_csv(daily_path, index=False)

        report_path = render_report(
            client_name=client_name,
            client_slug=client_slug,
            split_kind="Product-Based",
            baseline_start=baseline_start,
            baseline_end=baseline_end,
            test_start=test_start,
            test_end=test_end,
            baseline_summary=baseline_summary,
            test_summary=test_summary,
            used_real_data=used_real_data,
            reports_dir=reports_dir,
        )

        if report_path.exists():
            extra_lines = []
            extra_lines.append("")
            extra_lines.append("FREQUENTIST SIGNIFICANCE (TEST PERIOD)")
            extra_lines.append("======================================")
            if rev_t is not None and rev_p is not None:
                extra_lines.append(f"  • Revenue Welch t-test: t={rev_t:.2f}, p={rev_p:.4f}")
            else:
                extra_lines.append("  • Revenue Welch t-test: Not enough data.")
            if conv_t is not None and conv_p is not None:
                extra_lines.append(f"  • Conversions Welch t-test: t={conv_t:.2f}, p={conv_p:.4f}")
            else:
                extra_lines.append("  • Conversions Welch t-test: Not enough data.")

            extra_lines.append("")
            extra_lines.append("BAYESIAN SUMMARY (TEST PERIOD)")
            extra_lines.append("==============================")
            if bayes_rev["prob"] is not None:
                extra_lines.append(
                    f"  • Revenue: P(Test > Control)={bayes_rev['prob']:.3f}, 95% CI="
                    f"[{bayes_rev['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}]"
                    f" ({'SIGNIFICANT' if bayes_rev['significant'] else 'not significant'}, {bayes_rev['direction']})"
                )
            else:
                extra_lines.append("  • Revenue: Not enough data for Bayesian estimate.")
            if bayes_conv["prob"] is not None:
                extra_lines.append(
                    f"  • Conversions: P(Test > Control)={bayes_conv['prob']:.3f}, 95% CI="
                    f"[{bayes_conv['ci_low']:,.2f}, {bayes_conv['ci_high']:,.2f}]"
                    f" ({'SIGNIFICANT' if bayes_conv['significant'] else 'not significant'}, {bayes_conv['direction']})"
                )
            else:
                extra_lines.append("  • Conversions: Not enough data for Bayesian estimate.")

            with report_path.open("a", encoding="utf-8") as handle:
                handle.write("\n" + "\n".join(extra_lines) + "\n")

        print(f"  ✓ Google Ads summary CSV: {summary_path}")
        print(f"  ✓ Google Ads daily CSV:   {daily_path}")
        print(f"  ✓ Google Ads bar plot:    {bar_plot_path}")
        print(f"  ✓ Google Ads timeseries:  {timeseries_plot_path}")
        print(f"  ✓ Google Ads report:      {report_path}")
        successes += 1

    print("\n" + "=" * 80)
    print("GOOGLE ADS BATCH COMPLETE")
    print("=" * 80)
    print(f"Successful clients: {successes}/{len(GOOGLE_AD_POSTS)}")
    print(f"Failures: {failures}")
    print(f"Finished: {datetime.now():%B %d, %Y %H:%M:%S}\n")


if __name__ == "__main__":
    main()
