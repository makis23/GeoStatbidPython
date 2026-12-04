"""
COS financial exposure — investigation script
============================================
Pulls **Google Ads account-level spend** (daily) and **GA4 purchase revenue** (daily),
joins by date, and reports **COS = cost / revenue** vs a configurable target.

Use this for: month-to-date exposure, gap vs target, cumulative trajectory (not full COS analyzer).

Run:
  python cos_financial_exposure_investigation.py --client "Simply Seattle"
  python cos_financial_exposure_investigation.py --customer-id 2230355745 --ga4-id 314888812 --start 2026-03-01 --end 2026-03-27

Spyder: %runfile does not pass CLI args — use cos_financial_exposure_config.json {"default_client": "Your Client"}
  or the script defaults to "Simply Seattle" (same idea as abtesting.py).

Optional:
  cos_financial_exposure_config.json  (default_client, target_cos)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
import yaml

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
OPTIONAL_CONFIG = BASE_DIR / "cos_financial_exposure_config.json"
RESULTS_ROOT = BASE_DIR / "results" / "COS_Financial_Exposure"
# When no --client (e.g. Spyder %runfile), match abtesting.py interactive default.
SPYDER_DEFAULT_CLIENT = "Simply Seattle"

# Match google_ads_fetch_cos.py (same cache / API behavior)
from google_ads_fetch_cos import (
    GOOGLE_ADS_CHUNK_DAYS,
    GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS,
    LIMITED_FIELDS_CUSTOMERS,
)

# Use v23 like COS/abtestingJ/abtesting.py. (google_ads_fetch_cos.py still references v19.)
GOOGLE_ADS_BASE_V23 = "https://googleads.googleapis.com/v23"

try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest
    from google.oauth2.credentials import Credentials

    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False


def _import_client_ids() -> Dict[str, Dict[str, str]]:
    """Reuse the same registry as abtesting.py (single source of truth)."""
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    import abtesting as ab

    return ab.CLIENT_IDS


def load_oauth_config() -> Dict[str, str]:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {CONFIG_PATH}")
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    client_id = ads.get("client_id") or config.get("client_id")
    client_secret = ads.get("client_secret") or config.get("client_secret")
    if not developer_token or not refresh_token:
        raise RuntimeError("google-ads.yaml: missing developer_token or refresh_token")
    if not client_id or not client_secret:
        raise RuntimeError("google-ads.yaml: missing client_id or client_secret under ads")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": str(developer_token),
        "login_customer_id": str(login_customer_id) if login_customer_id else "",
    }


def fetch_ads_access_token(oauth_cfg: Dict[str, str]) -> str:
    r = requests.post(
        TOKEN_URL,
        data={
            "refresh_token": oauth_cfg["refresh_token"],
            "client_id": oauth_cfg["client_id"],
            "client_secret": oauth_cfg["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def ga4_client_from_yaml() -> Optional[Any]:
    if not GA4_AVAILABLE or not CONFIG_PATH.exists():
        return None
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    ga4 = config.get("ga4", {})
    if not ga4.get("refresh_token"):
        return None
    creds = Credentials(
        token=None,
        refresh_token=ga4.get("refresh_token"),
        token_uri=TOKEN_URL,
        client_id=ga4.get("client_id"),
        client_secret=ga4.get("client_secret"),
        scopes=["https://www.googleapis.com/auth/analytics.readonly"],
    )
    return BetaAnalyticsDataClient(credentials=creds)


def fetch_ga4_daily_purchase_revenue(
    ga4_property_id: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """One row per day: Date, Revenue (GA4 purchaseRevenue)."""
    client = ga4_client_from_yaml()
    if client is None:
        print("  ⚠️  GA4 not available (install google-analytics-data or fix ga4 section in google-ads.yaml).")
        return pd.DataFrame()
    req = RunReportRequest(
        property=f"properties/{ga4_property_id}",
        dimensions=[Dimension(name="date")],
        metrics=[Metric(name="purchaseRevenue")],
        date_ranges=[
            DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )
        ],
        limit=100000,
    )
    try:
        resp = client.run_report(req)
    except Exception as e:
        print(f"  ⚠️  GA4 purchaseRevenue report failed: {e}")
        return pd.DataFrame()
    rows = []
    for row in resp.rows:
        d = row.dimension_values[0].value
        rev = float(row.metric_values[0].value or 0)
        rows.append({"Date": d, "Revenue": rev})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["Date"] = pd.to_datetime(df["Date"], format="%Y%m%d", errors="coerce")
    return df.dropna(subset=["Date"])


def fetch_google_ads_account_daily_cost(
    customer_id: str,
    oauth_cfg: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """
    Account-level cost by day (all campaigns). Same chunking strategy as COS fetch helpers.
    """
    customer_id_clean = customer_id.replace("-", "")
    url = f"{GOOGLE_ADS_BASE_V23}/customers/{customer_id_clean}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": oauth_cfg["developer_token"],
        "Content-Type": "application/json",
    }
    if oauth_cfg.get("login_customer_id"):
        headers["login-customer-id"] = str(oauth_cfg["login_customer_id"]).replace("-", "")

    chunk_days = GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS if customer_id_clean in LIMITED_FIELDS_CUSTOMERS else GOOGLE_ADS_CHUNK_DAYS
    rows: List[Dict[str, Any]] = []

    def post_retry(payload: dict, max_retries: int = 4):
        for attempt in range(max_retries):
            resp = requests.post(url, json=payload, headers=headers, timeout=180)
            if resp.status_code in (500, 503) and attempt < max_retries - 1:
                time.sleep(2 * (2**attempt))
                continue
            return resp
        return resp

    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days - 1), end_date)
        q = f"""
            SELECT segments.date, metrics.cost_micros
            FROM customer
            WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        """
        resp = post_retry({"query": q})
        if resp.status_code != 200:
            try:
                snippet = (resp.text or "").strip().replace("\r", " ").replace("\n", " ")
                if len(snippet) > 300:
                    snippet = snippet[:300] + "…"
            except Exception:
                snippet = ""
            msg = f"  ⚠️  Ads customer cost chunk {d}–{c_end}: HTTP {resp.status_code}"
            if snippet:
                msg += f" | {snippet}"
            print(msg)
            d = c_end + timedelta(days=1)
            continue
        data = resp.json()
        for batch in (data if isinstance(data, list) else [data]):
            for x in batch.get("results", []) if isinstance(batch, dict) else []:
                seg = x.get("segments", {}) or {}
                m = x.get("metrics", {}) or {}
                raw = m.get("cost_micros") or m.get("costMicros") or 0
                try:
                    micros = float(raw)
                except (TypeError, ValueError):
                    micros = 0.0
                rows.append(
                    {
                        "Date": seg.get("date") or "",
                        "Cost_USD": micros / 1_000_000.0,
                    }
                )
        d = c_end + timedelta(days=1)

    if not rows:
        return pd.DataFrame(columns=["Date", "Cost_USD"])
    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"])
    return df.groupby(df["Date"].dt.normalize(), as_index=False)["Cost_USD"].sum()


def merge_and_metrics(
    cost_df: pd.DataFrame,
    revenue_df: pd.DataFrame,
    target_cos: float,
) -> pd.DataFrame:
    cost_df = cost_df.copy()
    revenue_df = revenue_df.copy()
    cost_df["Date"] = pd.to_datetime(cost_df["Date"]).dt.normalize()
    revenue_df["Date"] = pd.to_datetime(revenue_df["Date"]).dt.normalize()
    merged = pd.merge(cost_df, revenue_df, on="Date", how="outer").sort_values("Date")
    merged["Cost_USD"] = pd.to_numeric(merged.get("Cost_USD", 0), errors="coerce").fillna(0.0)
    merged["Revenue"] = pd.to_numeric(merged.get("Revenue", 0), errors="coerce").fillna(0.0)
    merged["COS"] = merged.apply(
        lambda r: (r["Cost_USD"] / r["Revenue"]) if r["Revenue"] and r["Revenue"] > 0 else float("nan"),
        axis=1,
    )
    merged["cum_cost"] = merged["Cost_USD"].cumsum()
    merged["cum_revenue"] = merged["Revenue"].cumsum()
    merged["COS_cumulative"] = merged.apply(
        lambda r: (r["cum_cost"] / r["cum_revenue"]) if r["cum_revenue"] and r["cum_revenue"] > 0 else float("nan"),
        axis=1,
    )
    merged["gap_vs_target"] = merged["COS_cumulative"] - target_cos
    return merged


def write_report(
    out_dir: Path,
    client_label: str,
    merged: pd.DataFrame,
    target_cos: float,
    start_date: date,
    end_date: date,
) -> Tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = out_dir / f"cos_exposure_daily_{ts}.csv"
    txt_path = out_dir / f"cos_exposure_report_{ts}.txt"
    merged.to_csv(csv_path, index=False)

    last = merged.iloc[-1] if len(merged) else None
    lines = [
        "COS FINANCIAL EXPOSURE — INVESTIGATION",
        f"Client: {client_label}",
        f"Range: {start_date} to {end_date}",
        f"Target COS (cost/revenue): {target_cos:.4f}",
        "",
        "Notes:",
        "- Cost = Google Ads API account-level spend (customer resource), daily.",
        "- Revenue = GA4 purchaseRevenue (ecommerce), daily — aligns with common COS numerators/denominators;",
        "  if your contract uses a different revenue definition, replace or filter in GA4 / adjust exports.",
        "",
        "=== End-of-range snapshot ===",
    ]
    if last is not None:
        lines.extend(
            [
                f"  Cumulative cost:    ${last.get('cum_cost', 0):,.2f}",
                f"  Cumulative revenue: ${last.get('cum_revenue', 0):,.2f}",
                f"  Cumulative COS:      {last.get('COS_cumulative', float('nan')):.4f}"
                if pd.notna(last.get("COS_cumulative"))
                else "  Cumulative COS:      (no revenue)",
                f"  Gap vs target:       {last.get('gap_vs_target', float('nan')):+.4f}"
                if pd.notna(last.get("gap_vs_target"))
                else "",
                "",
            ]
        )
    lines.append("=== Interpretation ===")
    lines.append(
        "If cumulative COS is above target, spend is high relative to GA4 purchase revenue for the period — "
        "investigate mix, promos, attribution lag, and non-Google spend if relevant."
    )
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    return csv_path, txt_path


def load_optional_config() -> Dict[str, Any]:
    if not OPTIONAL_CONFIG.exists():
        return {}
    try:
        return json.loads(OPTIONAL_CONFIG.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  ⚠️  Could not read {OPTIONAL_CONFIG.name}: {e}")
        return {}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="COS financial exposure investigation (Ads cost vs GA4 revenue).")
    p.add_argument("--client", type=str, default=None, help="Client name (see abtesting CLIENT_IDS)")
    p.add_argument("--customer-id", type=str, default=None, help="Google Ads customer ID (overrides client map)")
    p.add_argument("--ga4-id", type=str, default=None, help="GA4 property numeric ID (overrides client map)")
    p.add_argument("--start", type=str, default=None, help="Start date YYYY-MM-DD (default: first day of current month)")
    p.add_argument("--end", type=str, default=None, help="End date YYYY-MM-DD (default: yesterday)")
    p.add_argument("--target-cos", type=float, default=None, help="Target COS (e.g. 0.25 for 25%%). Overrides config file.")
    # Ignore unknown args (Spyder / IPython sometimes append extra argv entries).
    args, _unknown = p.parse_known_args()
    return args


def main() -> None:
    args = parse_args()
    cfg = load_optional_config()
    target_cos = args.target_cos if args.target_cos is not None else float(cfg.get("target_cos", 0.25))

    CLIENT_IDS = _import_client_ids()
    customer_id = (args.customer_id or "").strip() or None
    ga4_id = (args.ga4_id or "").strip() or None

    client_name = (args.client or cfg.get("default_client") or SPYDER_DEFAULT_CLIENT).strip()

    if not customer_id or not ga4_id:
        if client_name not in CLIENT_IDS:
            print(
                f"Unknown client '{client_name}'. "
                f"Use --client <name>, set \"default_client\" in {OPTIONAL_CONFIG.name}, "
                "or pass both --customer-id and --ga4-id.\n"
                "Client names match abtesting.py CLIENT_IDS."
            )
            sys.exit(1)
        ids = CLIENT_IDS[client_name]
        if not customer_id:
            customer_id = (ids.get("customer_id") or "").strip() or None
        if not ga4_id:
            ga4_id = (ids.get("ga4_id") or "").strip() or None

    client_label = client_name

    if not customer_id:
        print(
            f"Missing Google Ads customer_id for '{client_name}'. "
            "Pass --customer-id or fix CLIENT_IDS in abtesting.py."
        )
        sys.exit(1)
    if not ga4_id:
        print(
            f"Missing GA4 property id for '{client_name}'. "
            "Pass --ga4-id or fix ga4_id in CLIENT_IDS."
        )
        sys.exit(1)

    # If both IDs came from CLI but no --client, avoid labeling results "Simply Seattle".
    if args.customer_id and args.ga4_id and not args.client:
        client_label = str(cfg.get("default_client") or "Custom_CLI_Client")

    today = date.today()
    yesterday = today - timedelta(days=1)
    if args.end:
        end_date = date.fromisoformat(args.end)
    else:
        end_date = yesterday
    if args.start:
        start_date = date.fromisoformat(args.start)
    else:
        start_date = end_date.replace(day=1)

    if start_date > end_date:
        print("start must be on or before end.")
        sys.exit(1)

    if not args.client:
        src = f"{OPTIONAL_CONFIG.name} default_client" if cfg.get("default_client") else "SPYDER_DEFAULT_CLIENT (abtesting-style)"
        print(f"  (No --client in argv; resolved client name '{client_name}' from {src})")
    print(f"Client: {client_label}")
    print(f"Date range: {start_date} to {end_date}")
    print(f"Target COS: {target_cos:.4f}")
    print()

    oauth = load_oauth_config()
    token = fetch_ads_access_token(oauth)

    print("[1/2] Google Ads account-level daily cost...")
    cost_df = fetch_google_ads_account_daily_cost(customer_id, oauth, token, start_date, end_date)
    print(f"      Rows: {len(cost_df):,}, total cost ${cost_df['Cost_USD'].sum():,.2f}")

    print("[2/2] GA4 daily purchase revenue...")
    revenue_df = fetch_ga4_daily_purchase_revenue(str(ga4_id).strip(), start_date, end_date)
    print(f"      Rows: {len(revenue_df):,}, total revenue ${revenue_df['Revenue'].sum():,.2f}")

    merged = merge_and_metrics(cost_df, revenue_df, target_cos)
    slug = client_label.replace(" ", "_").replace("/", "_")
    out_dir = RESULTS_ROOT / slug
    csv_path, txt_path = write_report(out_dir, client_label, merged, target_cos, start_date, end_date)
    print()
    print(f"  ✓ CSV:   {csv_path}")
    print(f"  ✓ Report: {txt_path}")


if __name__ == "__main__":
    main()
