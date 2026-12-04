"""
Standalone script to discover oldest available dates for each client and each data source.
Prints a table: Client | GA4 Oldest | GA4 Newest | Google Ads Oldest | Google Ads Newest

Uses lightweight queries: date-only for GA4, date+impressions (no product) for Ads.
Run from the GeoStatbidPython directory:
    python oldest_dates_discovery.py
"""
import sys
import importlib.util
import requests
from pathlib import Path
from datetime import date

# Load COS analyzer module (handles filename with space)
BASE_DIR = Path(__file__).resolve().parent
cos_path = BASE_DIR / "COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py"
spec = importlib.util.spec_from_file_location("cos_analyzer", cos_path)
cos = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(BASE_DIR))
spec.loader.exec_module(cos)

# Reuse COS config and functions
CLIENT_IDS = cos.CLIENT_IDS
CONFIG_PATH = cos.CONFIG_PATH
load_oauth_config = cos.load_oauth_config
fetch_access_token = cos.fetch_access_token
GOOGLE_ADS_BASE = getattr(cos, "GOOGLE_ADS_BASE", "https://googleads.googleapis.com/v19")
TOKEN_URL = "https://oauth2.googleapis.com/token"

# GA4 imports
try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import (
        DateRange,
        Dimension,
        Metric,
        RunReportRequest,
    )
    from google.oauth2.credentials import Credentials
    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False

OLDEST_START = date(2015, 1, 1)
TODAY = date.today()


def get_ga4_oldest_newest(ga4_id: str, client_label: str) -> tuple:
    """Run a date-only GA4 report and return (oldest_date, newest_date) or (None, None) on error."""
    import re
    from datetime import timedelta

    if not GA4_AVAILABLE:
        return None, None
    if not CONFIG_PATH.exists():
        print(f"  [GA4] Config not found: {CONFIG_PATH}")
        return None, None
    try:
        import yaml
        config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
        ga4_config = config.get("ga4", {})
        if not ga4_config.get("refresh_token"):
            return None, None
        creds = Credentials(
            token=None,
            refresh_token=ga4_config.get("refresh_token"),
            token_uri=TOKEN_URL,
            client_id=ga4_config.get("client_id"),
            client_secret=ga4_config.get("client_secret"),
            scopes=["https://www.googleapis.com/auth/analytics.readonly"],
        )
        client = BetaAnalyticsDataClient(credentials=creds)
        start_date = OLDEST_START
        for attempt in range(2):
            try:
                request = RunReportRequest(
                    property=f"properties/{ga4_id}",
                    dimensions=[Dimension(name="date")],
                    metrics=[Metric(name="itemRevenue")],
                    date_ranges=[DateRange(
                        start_date=start_date.strftime("%Y-%m-%d"),
                        end_date=TODAY.strftime("%Y-%m-%d"),
                    )],
                )
                response = client.run_report(request)
                dates = []
                for row in response.rows:
                    d = row.dimension_values[0].value
                    if d and len(d) == 8:  # YYYYMMDD
                        dates.append(f"{d[:4]}-{d[4:6]}-{d[6:8]}")
                if not dates:
                    return None, None
                return min(dates), max(dates)
            except Exception as e:
                err_str = str(e)
                # GA4 returns: "start_date = X must be greater than Y and less than Z"
                match = re.search(r"greater than (\d{4}-\d{2}-\d{2})", err_str)
                if match and attempt == 0:
                    min_date_str = match.group(1)
                    y, m, d = int(min_date_str[:4]), int(min_date_str[5:7]), int(min_date_str[8:10])
                    start_date = date(y, m, d) + timedelta(days=1)
                else:
                    print(f"  [GA4] Error for {client_label}: {e}")
                    return None, None
    except Exception as e:
        print(f"  [GA4] Error for {client_label}: {e}")
        return None, None


def get_ads_oldest_newest(customer_id: str, config: dict, access_token: str, client_label: str) -> tuple:
    """Lightweight query: date + impressions only (no product breakdown). Single request, ~4K rows max."""
    cid = str(customer_id).replace("-", "")
    q = f"""
        SELECT segments.date, metrics.impressions
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{OLDEST_START:%Y-%m-%d}' AND '{TODAY:%Y-%m-%d}'
        ORDER BY segments.date
    """
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config.get("developer_token", ""),
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        headers["login-customer-id"] = str(config.get("login_customer_id", "")).replace("-", "")
    try:
        r = requests.post(url, json={"query": q}, headers=headers, timeout=120)
        r.raise_for_status()
        data = r.json()
        dates = []
        for batch in (data if isinstance(data, list) else [data]):
            for x in (batch.get("results") or []):
                s = x.get("segments", {})
                d = s.get("date")
                if d:
                    dates.append(d)
        if not dates:
            return None, None
        return min(dates), max(dates)
    except Exception as e:
        print(f"  [Ads] Error for {client_label}: {e}")
        return None, None


def main():
    print("=" * 90)
    print("OLDEST AVAILABLE DATES BY CLIENT AND SOURCE")
    print("=" * 90)
    print(f"Discovery range: {OLDEST_START} to {TODAY}")
    print()

    # Load OAuth config for Google Ads
    try:
        oauth_config = load_oauth_config()
        access_token = fetch_access_token(oauth_config)
        ads_config = {
            "developer_token": oauth_config.get("developer_token"),
            "login_customer_id": oauth_config.get("login_customer_id"),
        }
    except Exception as e:
        print(f"Failed to load OAuth config: {e}")
        ads_config = None
        access_token = None

    results = []
    for client_name, ids in CLIENT_IDS.items():
        ga4_id = ids.get("ga4_id")
        customer_id = ids.get("customer_id")

        ga4_oldest, ga4_newest = None, None
        ads_oldest, ads_newest = None, None

        # GA4
        if ga4_id:
            ga4_oldest, ga4_newest = get_ga4_oldest_newest(ga4_id, client_name)

        # Google Ads
        if customer_id and ads_config and access_token:
            ads_oldest, ads_newest = get_ads_oldest_newest(
                customer_id, ads_config, access_token, client_name
            )

        results.append({
            "client": client_name,
            "ga4_oldest": ga4_oldest or "—",
            "ga4_newest": ga4_newest or "—",
            "ads_oldest": ads_oldest or "—",
            "ads_newest": ads_newest or "—",
        })

    # Print table
    fmt = "{:<18} | {:<12} | {:<12} | {:<14} | {:<14}"
    print(fmt.format("Client", "GA4 Oldest", "GA4 Newest", "Ads Oldest", "Ads Newest"))
    print("-" * 90)
    for r in results:
        print(fmt.format(
            r["client"],
            r["ga4_oldest"],
            r["ga4_newest"],
            r["ads_oldest"],
            r["ads_newest"],
        ))
    print("=" * 90)
    print("Note: GMC (Google Merchant Center) has no date dimension — product catalog snapshot only.")
    print("      — = no data or error fetching")


if __name__ == "__main__":
    main()
