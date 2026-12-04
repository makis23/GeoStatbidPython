"""
PMax Channel Report — Portfolio-level Performance Max channel breakdown.

Uses Google Ads API v23 (channel-level reporting for PMax). Fetches all PERFORMANCE_MAX
campaigns with segments.ad_network_type to get cost/conversions by channel (YouTube,
Display, Google Search, Search Partners, Discover, Gmail, Maps).

Date limitation: Channel data is only available for dates on or after 2025-06-01.
Report checks that spend is not shifting heavily into Display/YouTube without a
corresponding lift in conversions.

Uses same auth as WastedSpend (google-ads.yaml). Output: results/PMax/Reports/.
EDA TXTs (dataset shape): PMax_EDA_Portfolio_*.txt + PMax_EDA_<Client>_*.txt on wholistic;
PMax_EDA_<Client>_*.txt on single-client. Snapshots: data/PMax_Snapshots/ (fetch saves; menu or --load replays).
"""

from __future__ import annotations

import bisect
import html as html_module
import json
import pickle
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import yaml
import requests

# -----------------------------------------------------------------------------
# Paths and constants
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"

# Channel data only available for dates on or after 2025-06-01 (API v23).
PMAX_CHANNEL_MIN_DATE = date(2025, 6, 1)

REPORTS_DIR = BASE_DIR / "results" / "PMax" / "Reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
SNAPSHOTS_DIR = BASE_DIR / "data" / "PMax_Snapshots"
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)

# Chunk date range to avoid timeouts (e.g. 90 days per request).
CHUNK_DAYS = 90

# Display/YouTube check: flag when their combined cost share is high but conversion share is low.
DISPLAY_YOUTUBE_COST_SHARE_THRESHOLD_PCT = 30.0   # flag if Display+YouTube > 30% of cost
DISPLAY_YOUTUBE_CONV_SHARE_FLOOR_PCT = 15.0       # and their conversion share < 15%
# Alternative: flag if cost_share / conv_share ratio for Display or YouTube > 2 (spend heavy, conv light).
RATIO_COST_TO_CONV_THRESHOLD = 2.0

# Heatmap: portfolio percentile of Actual COS (Cost÷CV) among client×channel cells.
HEATMAP_PCT_MIN_CV_USD = 100.0   # include in reference distribution + full color scale
HEATMAP_PCT_MIN_COST_USD = 1.0  # ignore near-zero spend noise

# Suggested actions: tier triggers (percentile = worse-than-X% of qualifying peer cells)
COS_ACTION_TIER_A_PCT = 0.75   # upper quartile of COS vs peers
COS_ACTION_TIER_B_PCT = 0.50
COS_ACTION_TIER_A_MIN_COST = 250.0  # material spend for “priority”
COS_ACTION_LOW_CV_MIN_COST = 40.0   # still flag low-CV cells if some spend


def _load_client_list() -> Dict[str, str]:
    """Return client name -> customer_id (10-digit, no dashes). Same source as WastedSpend."""
    try:
        from ALLCLIENTS import CLIENTS_LIST as ALL_CLIENTS_LIST
        out = {}
        for item in (ALL_CLIENTS_LIST or []):
            name = (item or {}).get("name")
            cid = (item or {}).get("customer_id")
            if name and cid:
                out[name] = str(cid).replace("-", "").strip()
        if out:
            return out
    except Exception:
        pass
    return {
        "Microscope": "1317845210",
        "Simply Seattle": "2230355745",
        "Grovemade": "7628371067",
        "HockeyMonkey": "8349021709",
        "GoalieMonkey": "6278923025",
        "BaseballMonkey": "8050129282",
        "LacrosseMonkey": "8730313021",
        "HockeyMonkey CA": "7378211911",
        "Dungarees": "7768735979",
        "TackleDirect": "2535347594",
        "Outdoor Research": "3071397038",
        "RoyalSwimmingPools.com": "9744442392",
        "Skid Steer Solutions": "5299282160",
        "MojoMotoSport": "4627964051",
        "People's Choice Beef Jerky": "9100328406",
        "Weaver Leather Supply": "4247630085",
        "123Inkjets.com": "2601934797",
        "QuickShipToner.com": "8793810935",
        "orchardvalleysupply.com": "4656339546",
        "Chantelle US": "7815676732",
        "ScaffoldMart": "3672071092",
        "Daniel House Club": "8879181709",
        "Revo": "4680780528",
        "Taylor Toolworks": "1908446271",
        "Weaver Livestock": "4247630085",
        "Weaver Equine": "4247630085",
        "LocalMonkey": "1038901390",
        "MyBinding": "2153825540",
    }


CLIENT_IDS = _load_client_list()


def _parse_args() -> Tuple[Optional[str], Optional[str]]:
    """
    Parse CLI args. Returns (mode, client_or_id).
    Skips --load / -l <path> (handled separately).
    """
    raw = [a.strip() for a in (sys.argv or [])[1:] if a.strip()]
    argv: List[str] = []
    i = 0
    while i < len(raw):
        if raw[i] in ("--load", "-l") and i + 1 < len(raw):
            i += 2
            continue
        argv.append(raw[i])
        i += 1
    if not argv:
        return None, None
    if len(argv) >= 1 and argv[0].lower() in ("all", "--all", "wholistic"):
        return "wholistic", None
    return "single", argv[0]


def _interactive_single_or_wholistic() -> str:
    """Ask to run single client or wholistic (all clients). Returns 'single' or 'wholistic'."""
    print()
    print("  Run:")
    print("    1. Single client (choose one client)")
    print("    2. Wholistic (all clients in portfolio)")
    try:
        choice = input("  Choice [1]: ").strip() or "1"
        return "wholistic" if choice == "2" else "single"
    except (EOFError, KeyboardInterrupt):
        return "single"


def _interactive_client_menu() -> Optional[str]:
    """Show client list; return selected client name or customer_id, or None to cancel."""
    clients = list(CLIENT_IDS.items())
    print()
    print("  Select client:")
    for i, (name, cid) in enumerate(clients, start=1):
        print(f"    {i}. {name}  ({cid})")
    print(f"    {len(clients) + 1}. Enter custom customer ID")
    print("    0. Cancel")
    try:
        choice = input("  Choice [1]: ").strip() or "1"
        idx = int(choice)
        if idx == 0:
            return None
        if 1 <= idx <= len(clients):
            return clients[idx - 1][0]
        if idx == len(clients) + 1:
            custom = input("  Customer ID (e.g. 223-035-5745): ").strip()
            return custom if custom else None
    except (ValueError, EOFError, KeyboardInterrupt):
        pass
    return None


def load_oauth_config() -> Dict[str, str]:
    """Load OAuth config from google-ads.yaml."""
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing {CONFIG_PATH}")
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    if not config:
        raise RuntimeError("google-ads.yaml is empty or invalid")
    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    client_id = ads.get("client_id") or config.get("client_id")
    client_secret = ads.get("client_secret") or config.get("client_secret")
    if not developer_token:
        raise RuntimeError("google-ads.yaml missing developer_token")
    if not refresh_token or "NEED_TO_RUN" in str(refresh_token).upper():
        raise RuntimeError("google-ads.yaml missing valid refresh_token")
    if not client_id or not client_secret:
        raise RuntimeError("google-ads.yaml missing client_id or client_secret")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token."""
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    resp = requests.post(TOKEN_URL, data=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


def _ads_headers(config: Dict[str, str], access_token: str) -> Dict[str, str]:
    h = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        h["login-customer-id"] = str(config.get("login_customer_id", "") or "").replace("-", "")
    return h


def _ads_search(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    query: str,
    page_token: Optional[str] = None,
    timeout_sec: int = 120,
    max_retries: int = 4,
) -> Tuple[Optional[requests.Response], Optional[str]]:
    """POST GAQL to googleAds:search (paginated). Returns (response, None) or (None, error_msg)."""
    cid = (customer_id or "").replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:search"
    headers = _ads_headers(config, access_token)
    payload: Dict[str, Any] = {"query": query}
    if page_token:
        payload["pageToken"] = page_token
    last = None
    for attempt in range(max_retries):
        try:
            last = requests.post(url, json=payload, headers=headers, timeout=timeout_sec)
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(5 + (2 ** attempt))
                continue
            return None, str(e)
        if last.status_code in (500, 503) and attempt < max_retries - 1:
            time.sleep(5 + (2 ** attempt))
            continue
        break
    if last and last.status_code == 200:
        return last, None
    if last:
        return None, f"HTTP {last.status_code}: {last.text[:500]}"
    return None, "No response"


def _parse_micros(v: Any) -> int:
    if v is None:
        return 0
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _parse_float(v: Any) -> float:
    if v is None:
        return 0.0
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def fetch_pmax_channel_breakdown(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch PMax campaign performance by channel (ad_network_type) for date range.
    Requires start_date >= 2025-06-01 (API v23 limitation).
    Returns (df with columns Client, Campaign ID, Campaign Name, Date, Channel, Cost, Conversions, Conversion Value, Impressions, Clicks; error_msg or None).
    """
    if start_date < PMAX_CHANNEL_MIN_DATE:
        start_date = PMAX_CHANNEL_MIN_DATE
    if start_date > end_date:
        return pd.DataFrame(), "Date range entirely before 2025-06-01 (channel data not available)."

    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS), end_date)
        q = f"""
        SELECT
            campaign.id,
            campaign.name,
            segments.date,
            segments.ad_network_type,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.impressions,
            metrics.clicks
        FROM campaign
        WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
          AND segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY campaign.name, segments.date, segments.ad_network_type
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                channel = seg.get("adNetworkType") or seg.get("ad_network_type") or "MIXED"
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Client": client_label,
                    "Campaign ID": camp.get("id", ""),
                    "Campaign Name": camp.get("name", ""),
                    "Date": seg.get("date", ""),
                    "Channel": channel,
                    "Cost (USD)": cost_micros / 1_000_000.0,
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def fetch_pmax_channel_breakdown_with_ad_type(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch PMax campaign performance by channel AND by ad type (video vs product data).
    Uses segments.ad_using_video and segments.ad_using_product_data (v22+).
    Returns df with Client, Campaign ID, Campaign Name, Date, Channel, Ad Using Video, Ad Using Product Data, Cost, Conversions, etc.
    """
    if start_date < PMAX_CHANNEL_MIN_DATE:
        start_date = PMAX_CHANNEL_MIN_DATE
    if start_date > end_date:
        return pd.DataFrame(), "Date range entirely before 2025-06-01."

    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS), end_date)
        q = f"""
        SELECT
            campaign.id,
            campaign.name,
            segments.date,
            segments.ad_network_type,
            segments.ad_using_video,
            segments.ad_using_product_data,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.impressions,
            metrics.clicks
        FROM campaign
        WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
          AND segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY campaign.name, segments.date, segments.ad_network_type
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                channel = seg.get("adNetworkType") or seg.get("ad_network_type") or "MIXED"
                video = seg.get("adUsingVideo") or seg.get("ad_using_video")
                product = seg.get("adUsingProductData") or seg.get("ad_using_product_data")
                video_bool = str(video).upper() == "TRUE" if video is not None else None
                product_bool = str(product).upper() == "TRUE" if product is not None else None
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Client": client_label,
                    "Campaign ID": camp.get("id", ""),
                    "Campaign Name": camp.get("name", ""),
                    "Date": seg.get("date", ""),
                    "Channel": channel,
                    "Ad Using Video": video_bool,
                    "Ad Using Product Data": product_bool,
                    "Cost (USD)": cost_micros / 1_000_000.0,
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def fetch_pmax_asset_group_channel_breakdown(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch PMax asset group performance by channel (v23: API-only, not in UI).
    FROM asset_group WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'.
    Returns df with Client, Campaign ID, Campaign Name, Asset Group ID, Asset Group Name, Date, Channel, Cost, etc.
    """
    if start_date < PMAX_CHANNEL_MIN_DATE:
        start_date = PMAX_CHANNEL_MIN_DATE
    if start_date > end_date:
        return pd.DataFrame(), "Date range entirely before 2025-06-01."

    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS), end_date)
        q = f"""
        SELECT
            campaign.id,
            campaign.name,
            asset_group.id,
            asset_group.name,
            segments.date,
            segments.ad_network_type,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.impressions,
            metrics.clicks
        FROM asset_group
        WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
          AND segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY campaign.name, asset_group.name, segments.date, segments.ad_network_type
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                camp = x.get("campaign", {})
                ag = x.get("assetGroup", {}) or x.get("asset_group", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                channel = seg.get("adNetworkType") or seg.get("ad_network_type") or "MIXED"
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Client": client_label,
                    "Campaign ID": camp.get("id", ""),
                    "Campaign Name": camp.get("name", ""),
                    "Asset Group ID": ag.get("id", ""),
                    "Asset Group Name": (ag.get("name") or "")[:80],
                    "Date": seg.get("date", ""),
                    "Channel": channel,
                    "Cost (USD)": cost_micros / 1_000_000.0,
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def fetch_pmax_asset_level_channel_breakdown(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch PMax asset-level performance by channel (v23).
    FROM asset_group_asset: per-asset (field_type + asset id) by channel.
    Returns df with Client, Campaign ID, Campaign Name, Asset Group ID, Asset Group Name, Asset ID, Field Type, Date, Channel, Cost, etc.
    """
    if start_date < PMAX_CHANNEL_MIN_DATE:
        start_date = PMAX_CHANNEL_MIN_DATE
    if start_date > end_date:
        return pd.DataFrame(), "Date range entirely before 2025-06-01."

    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS), end_date)
        q = f"""
        SELECT
            campaign.id,
            campaign.name,
            asset_group.id,
            asset_group.name,
            asset_group_asset.asset,
            asset_group_asset.field_type,
            segments.date,
            segments.ad_network_type,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.impressions,
            metrics.clicks
        FROM asset_group_asset
        WHERE campaign.advertising_channel_type = 'PERFORMANCE_MAX'
          AND segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
          AND asset_group_asset.status != 'REMOVED'
        ORDER BY campaign.name, asset_group.name, asset_group_asset.field_type, segments.date, segments.ad_network_type
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                camp = x.get("campaign", {})
                ag = x.get("assetGroup", {}) or x.get("asset_group", {})
                aga = x.get("assetGroupAsset", {}) or x.get("asset_group_asset", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                asset_res = aga.get("asset", "") or ""
                asset_id = asset_res.split("/")[-1] if asset_res and "/" in asset_res else asset_res
                channel = seg.get("adNetworkType") or seg.get("ad_network_type") or "MIXED"
                field_type = aga.get("fieldType") or aga.get("field_type") or ""
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Client": client_label,
                    "Campaign ID": camp.get("id", ""),
                    "Campaign Name": camp.get("name", ""),
                    "Asset Group ID": ag.get("id", ""),
                    "Asset Group Name": (ag.get("name") or "")[:80],
                    "Asset ID": asset_id,
                    "Field Type": field_type,
                    "Date": seg.get("date", ""),
                    "Channel": channel,
                    "Cost (USD)": cost_micros / 1_000_000.0,
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def run_portfolio(
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_filter: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Fetch PMax data: (1) campaign+channel, (2) campaign+channel+ad_type, (3) asset_group+channel, (4) asset-level+channel.
    Returns (df_campaign, df_ad_type, df_asset_group, df_asset_level). Any may be empty if API errors.
    """
    if client_filter:
        resolved: List[Tuple[str, str]] = []
        for c in client_filter:
            if c in CLIENT_IDS:
                cid = CLIENT_IDS[c].replace("-", "")
                resolved.append((cid, c))
            else:
                cid = str(c).replace("-", "").strip()
                label = c if "-" in str(c) else (f"{cid[:3]}-{cid[3:6]}-{cid[6:]}" if len(cid) == 10 else c)
                resolved.append((cid, label))
    else:
        resolved = [(CLIENT_IDS[name].replace("-", ""), name) for name in CLIENT_IDS]
    all_campaign: List[pd.DataFrame] = []
    all_ad_type: List[pd.DataFrame] = []
    all_asset_group: List[pd.DataFrame] = []
    all_asset_level: List[pd.DataFrame] = []
    for cid, label in resolved:
        df, err = fetch_pmax_channel_breakdown(
            cid, config, access_token, start_date, end_date, client_label=label
        )
        if err:
            print(f"  ⚠️  {label}: {err}")
            continue
        if df.empty:
            print(f"  ⚠️  {label}: no PMax data (or no campaigns in range)")
            continue
        all_campaign.append(df)
        df_at, err_at = fetch_pmax_channel_breakdown_with_ad_type(
            cid, config, access_token, start_date, end_date, client_label=label
        )
        if not err_at and not df_at.empty:
            all_ad_type.append(df_at)
        df_ag, err_ag = fetch_pmax_asset_group_channel_breakdown(
            cid, config, access_token, start_date, end_date, client_label=label
        )
        if not err_ag and not df_ag.empty:
            all_asset_group.append(df_ag)
        df_al, err_al = fetch_pmax_asset_level_channel_breakdown(
            cid, config, access_token, start_date, end_date, client_label=label
        )
        if not err_al and not df_al.empty:
            all_asset_level.append(df_al)
        print(f"  ✅ {label}: {len(df):,} rows" + (f" | ad_type: {len(df_at):,}" if not df_at.empty else "") + (f" | ag: {len(df_ag):,}" if not df_ag.empty else "") + (f" | assets: {len(df_al):,}" if not df_al.empty else ""))
    df_campaign = pd.concat(all_campaign, ignore_index=True) if all_campaign else pd.DataFrame()
    df_ad_type = pd.concat(all_ad_type, ignore_index=True) if all_ad_type else pd.DataFrame()
    df_asset_group = pd.concat(all_asset_group, ignore_index=True) if all_asset_group else pd.DataFrame()
    df_asset_level = pd.concat(all_asset_level, ignore_index=True) if all_asset_level else pd.DataFrame()
    return df_campaign, df_ad_type, df_asset_group, df_asset_level


# -----------------------------------------------------------------------------
# Snapshots (re-run reports / EDA without re-fetching)
# -----------------------------------------------------------------------------
def save_pmax_snapshot(
    df_campaign: pd.DataFrame,
    df_ad_type: pd.DataFrame,
    df_asset_group: pd.DataFrame,
    df_asset_level: pd.DataFrame,
    start_date: date,
    end_date: date,
    mode: str,
    single_client: Optional[str],
    timestamp: str,
) -> Path:
    """Save fetched data to pickle + small JSON meta."""
    stem = f"PMax_Snapshot_{timestamp}"
    pkl = SNAPSHOTS_DIR / f"{stem}.pkl"
    bundle = {
        "df_campaign": df_campaign,
        "df_ad_type": df_ad_type,
        "df_asset_group": df_asset_group,
        "df_asset_level": df_asset_level,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "mode": mode,
        "single_client": single_client,
    }
    with open(pkl, "wb") as f:
        pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)
    clients = sorted(df_campaign["Client"].dropna().unique().tolist()) if not df_campaign.empty and "Client" in df_campaign.columns else []
    meta = {
        "pkl": pkl.name,
        "start_date": bundle["start_date"],
        "end_date": bundle["end_date"],
        "mode": mode,
        "single_client": single_client,
        "n_clients_in_data": len(clients),
        "clients": clients[:50],
        "rows_campaign": len(df_campaign),
    }
    (SNAPSHOTS_DIR / f"{stem}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return pkl


def list_pmax_snapshots() -> List[Tuple[Path, Dict[str, Any]]]:
    out: List[Tuple[Path, Dict[str, Any]]] = []
    for meta_path in sorted(SNAPSHOTS_DIR.glob("PMax_Snapshot_*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            pkl = SNAPSHOTS_DIR / meta.get("pkl", meta_path.name.replace(".json", ".pkl"))
            if pkl.exists():
                out.append((pkl, meta))
        except Exception:
            continue
    return out


def load_pmax_snapshot(pkl_path: Path) -> Dict[str, Any]:
    with open(pkl_path, "rb") as f:
        return pickle.load(f)


def _bundle_df(bundle: Dict[str, Any], key: str) -> pd.DataFrame:
    """Snapshot may omit keys or use None; never use `x or DataFrame()` (ambiguous bool)."""
    v = bundle.get(key)
    return v if isinstance(v, pd.DataFrame) else pd.DataFrame()


def _pmax_filter_by_client(
    df_campaign: pd.DataFrame,
    df_ad_type: pd.DataFrame,
    df_asset_group: pd.DataFrame,
    df_asset_level: pd.DataFrame,
    client: str,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    def _f(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty or "Client" not in df.columns:
            return df.iloc[0:0].copy() if not df.empty else df
        return df[df["Client"].astype(str) == str(client)].copy()

    return _f(df_campaign), _f(df_ad_type), _f(df_asset_group), _f(df_asset_level)


def _pmax_eda_dataset_block(name: str, csv_name: str, description: str, df: pd.DataFrame) -> List[str]:
    lines = [
        "=" * 80,
        name,
        f"   (Same rows as CSV: {csv_name})",
        f"   {description}",
        "=" * 80,
    ]
    if df is None or df.empty:
        lines.append("   Rows: 0  —  empty (no API data or client has no PMax in range)")
        lines.append("")
        return lines
    n = len(df)
    lines.append(f"   Rows: {n:,}")
    lines.append(f"   Columns ({len(df.columns)}): {list(df.columns)}")
    lines.append("")
    lines.append("   Per-column: dtype | non-null % | notes")
    for c in df.columns:
        s = df[c]
        nn = int(s.notna().sum())
        pct = 100.0 * nn / n if n else 0.0
        note = ""
        if pd.api.types.is_numeric_dtype(s):
            try:
                note = f"min={pd.to_numeric(s, errors='coerce').min():.4g} max={pd.to_numeric(s, errors='coerce').max():.4g}"
            except Exception:
                pass
        elif c == "Date" and pd.api.types.is_datetime64_any_dtype(s):
            note = f"min={s.min()} max={s.max()}"
        elif s.dtype == object or s.dtype.name == "string":
            nu = s.nunique()
            note = f"unique_values≈{nu:,}"
        lines.append(f"     {c!r}: {s.dtype} | {pct:.1f}% non-null | {note}")
    lines.append("")
    if "Channel" in df.columns:
        lines.append("   Channel (value counts, top 15):")
        for ch, cnt in df["Channel"].value_counts().head(15).items():
            lines.append(f"     {ch}: {cnt:,}")
        lines.append("")
    if "Client" in df.columns:
        lines.append(f"   Unique Client labels in this slice: {df['Client'].nunique():,}")
        lines.append("")
    money_cols = [c for c in ("Cost (USD)", "Conversion Value (USD)") if c in df.columns]
    for mc in money_cols:
        try:
            tot = float(pd.to_numeric(df[mc], errors="coerce").fillna(0).sum())
            lines.append(f"   Sum of {mc}: ${tot:,.2f}")
        except Exception:
            pass
    if money_cols:
        lines.append("")
    return lines


def build_pmax_eda_text(
    scope_label: str,
    df_campaign: pd.DataFrame,
    df_ad_type: pd.DataFrame,
    df_asset_group: pd.DataFrame,
    df_asset_level: pd.DataFrame,
    start_date: date,
    end_date: date,
) -> str:
    """Single EDA document for one scope (one client or PORTFOLIO)."""
    lines = [
        "=" * 80,
        "PMAX CHANNEL REPORT — EXPLORATORY DATA ANALYSIS (dataset shape for analysis)",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Scope: {scope_label}",
        f"Date range: {start_date} to {end_date}",
        "(API channel segmentation available from 2025-06-01 onward.)",
        "",
        "Use this file to understand row grain, columns, and joins before analyzing the CSV exports.",
        "",
    ]
    lines.extend(
        _pmax_eda_dataset_block(
            "1. CAMPAIGN × CHANNEL",
            "PMax_Channel_Data_*.csv",
            "One row per Client × Campaign × Date × Channel (ad_network_type).",
            df_campaign,
        )
    )
    lines.extend(
        _pmax_eda_dataset_block(
            "2. CAMPAIGN × CHANNEL × AD TYPE",
            "PMax_AdType_Data_*.csv",
            "Adds Ad Using Video / Ad Using Product Data (Search channel product vs non-product decomposition).",
            df_ad_type,
        )
    )
    lines.extend(
        _pmax_eda_dataset_block(
            "3. ASSET GROUP × CHANNEL",
            "PMax_AssetGroup_Data_*.csv",
            "One row per Client × Campaign × Asset Group × Date × Channel.",
            df_asset_group,
        )
    )
    lines.extend(
        _pmax_eda_dataset_block(
            "4. ASSET (field) × CHANNEL",
            "PMax_AssetLevel_Data_*.csv",
            "Finer grain: asset within asset group, by channel.",
            df_asset_level,
        )
    )
    # Suggested actions table (disabled for now)
    # if not df_campaign.empty and "Client" in df_campaign.columns and "Channel" in df_campaign.columns:
    #     _cm = _pmax_cos_matrix_from_df(df_campaign)
    #     if _cm:
    #         lines.extend(
    #             _pmax_format_cos_actions_txt(_pmax_collect_cos_action_rows(_cm[0], _cm[1], _cm[2], _cm[3]))
    #         )
    lines.append("=" * 80)
    lines.append("END OF EDA")
    lines.append("=" * 80)
    return "\n".join(lines)


def _safe_eda_filename_part(label: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(label).strip()).strip("_")
    return (s or "client")[:45]


def write_pmax_eda_reports(
    df_campaign: pd.DataFrame,
    df_ad_type: pd.DataFrame,
    df_asset_group: pd.DataFrame,
    df_asset_level: pd.DataFrame,
    start_date: date,
    end_date: date,
    timestamp: str,
    portfolio_run: bool,
    single_client_name: Optional[str],
) -> List[Path]:
    """
    Write EDA TXTs: for wholistic — Portfolio + one file per client with data.
    For single-client run — one EDA for that client only.
    """
    written: List[Path] = []
    if df_campaign.empty and df_ad_type.empty and df_asset_group.empty and df_asset_level.empty:
        return written

    if portfolio_run and not df_campaign.empty and "Client" in df_campaign.columns:
        txt = build_pmax_eda_text(
            "PORTFOLIO (all clients combined)",
            df_campaign,
            df_ad_type,
            df_asset_group,
            df_asset_level,
            start_date,
            end_date,
        )
        p = REPORTS_DIR / f"PMax_EDA_Portfolio_{timestamp}.txt"
        p.write_text(txt, encoding="utf-8")
        written.append(p)
        for client in sorted(df_campaign["Client"].dropna().astype(str).unique()):
            dc, da, dg, dl = _pmax_filter_by_client(df_campaign, df_ad_type, df_asset_group, df_asset_level, client)
            if dc.empty and da.empty and dg.empty and dl.empty:
                continue
            txt_c = build_pmax_eda_text(client, dc, da, dg, dl, start_date, end_date)
            safe = _safe_eda_filename_part(client)
            pc = REPORTS_DIR / f"PMax_EDA_{safe}_{timestamp}.txt"
            pc.write_text(txt_c, encoding="utf-8")
            written.append(pc)
    else:
        scope = single_client_name or (
            df_campaign["Client"].iloc[0] if not df_campaign.empty and "Client" in df_campaign.columns else "Client"
        )
        dc, da, dg, dl = (
            df_campaign,
            df_ad_type,
            df_asset_group,
            df_asset_level,
        )
        if single_client_name and not df_campaign.empty and "Client" in df_campaign.columns:
            dc, da, dg, dl = _pmax_filter_by_client(df_campaign, df_ad_type, df_asset_group, df_asset_level, single_client_name)
        txt = build_pmax_eda_text(str(scope), dc, da, dg, dl, start_date, end_date)
        safe = _safe_eda_filename_part(scope)
        p = REPORTS_DIR / f"PMax_EDA_{safe}_{timestamp}.txt"
        p.write_text(txt, encoding="utf-8")
        written.append(p)
    return written


def _interactive_fetch_or_load_snapshot() -> Optional[Path]:
    """Returns Path to .pkl to load, or None to fetch fresh."""
    snaps = list_pmax_snapshots()
    print()
    print("  Data source:")
    print("    1. Fetch from Google Ads API (saves a snapshot for later)")
    print("    2. Load saved PMax snapshot (no API — reports/EDA from cached data)")
    if not snaps:
        print("    (No snapshots yet — use 1 first.)")
    try:
        c = input("  Choice [1]: ").strip() or "1"
    except (EOFError, KeyboardInterrupt):
        return None
    if c != "2":
        return None
    if not snaps:
        print("  No saved snapshots. Run with option 1 first.")
        sys.exit(1)
    print()
    for i, (pkl, meta) in enumerate(snaps[:25], start=1):
        print(
            f"    {i}. {meta.get('start_date')} → {meta.get('end_date')} | "
            f"{meta.get('n_clients_in_data', '?')} clients | {meta.get('rows_campaign', 0):,} campaign-rows | {pkl.name}"
        )
    try:
        pick = input("  Select [1]: ").strip() or "1"
        idx = int(pick)
        if 1 <= idx <= len(snaps):
            return snaps[idx - 1][0]
    except (ValueError, EOFError, KeyboardInterrupt):
        pass
    print("  Invalid selection.")
    sys.exit(1)


def _cli_snapshot_load_path() -> Optional[Path]:
    for i, a in enumerate(sys.argv):
        if a in ("--load", "-l") and i + 1 < len(sys.argv):
            return Path(sys.argv[i + 1]).expanduser().resolve()
    return None


def _pmax_ratio_to_t(ratio: float, ref_sorted: List[float]) -> float:
    if not ref_sorted:
        return 0.5
    n = len(ref_sorted)
    if n == 1:
        return 0.5
    lo = bisect.bisect_left(ref_sorted, ratio)
    hi = bisect.bisect_right(ref_sorted, ratio)
    rank_mid = (lo + hi - 1) / 2.0
    return rank_mid / (n - 1)


def _pmax_cos_matrix_from_df(df: pd.DataFrame) -> Optional[Tuple[List[str], List[str], Dict[str, Dict[str, Dict[str, Any]]], List[float]]]:
    """Client × channel cell meta + sorted qualifying COS ratios for percentile coloring."""
    if df.empty or "Client" not in df.columns or "Channel" not in df.columns:
        return None
    agg_cc = df.groupby(["Client", "Channel"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    clients_for_hm = sorted(df["Client"].dropna().astype(str).unique().tolist())
    channels_for_hm = sorted(agg_cc["Channel"].dropna().astype(str).unique().tolist())
    cell_meta: Dict[str, Dict[str, Dict[str, Any]]] = {}
    ref_ratios: List[float] = []
    for cl in clients_for_hm:
        cell_meta[cl] = {}
        for ch in channels_for_hm:
            row = agg_cc[(agg_cc["Client"] == cl) & (agg_cc["Channel"] == ch)]
            if row.empty:
                cell_meta[cl][ch] = {"kind": "empty"}
                continue
            ch_cost = float(row["Cost (USD)"].sum())
            ch_cv = float(row["Conversion Value (USD)"].sum())
            if ch_cv <= 0 and ch_cost <= 0:
                cell_meta[cl][ch] = {"kind": "zero"}
            elif ch_cv <= 0 < ch_cost:
                cell_meta[cl][ch] = {"kind": "spend_no_cv", "cost": ch_cost, "cv": ch_cv}
            else:
                ratio = ch_cost / ch_cv
                qual = ch_cv >= HEATMAP_PCT_MIN_CV_USD and ch_cost >= HEATMAP_PCT_MIN_COST_USD
                cell_meta[cl][ch] = {
                    "kind": "ok",
                    "ratio": ratio,
                    "cv": ch_cv,
                    "cost": ch_cost,
                    "qualified": qual,
                }
                if qual:
                    ref_ratios.append(ratio)
    return clients_for_hm, channels_for_hm, cell_meta, sorted(ref_ratios)


def _pmax_channel_bucket(ch: str) -> str:
    u = str(ch).upper().replace(" ", "_")
    if "SEARCH_PARTNER" in u:
        return "SEARCH_PARTNERS"
    if "YOUTUBE" in u:
        return "YOUTUBE"
    if "DISCOVER" in u:
        return "DISCOVER"
    if "GMAIL" in u:
        return "GMAIL"
    if "MAP" in u:
        return "MAPS"
    if "CONTENT" in u or "DISPLAY" in u:
        return "CONTENT"
    if "SEARCH" in u:
        return "SEARCH"
    return "OTHER"


def _pmax_channel_action_bullets(channel_name: str) -> List[str]:
    """Directional levers to improve Cost ÷ Conversion value for this inventory type."""
    b = _pmax_channel_bucket(channel_name)
    common = [
        "Reduce Cost ÷ CV by cutting spend that does not add attributed value, and/or by improving conversion value (AOV, feed quality, landing pages, tracking).",
    ]
    by_bucket: Dict[str, List[str]] = {
        "SEARCH": [
            "Search (PMax): tighten asset groups / audience signals so queries match high-value intent; align Shopping feed + LP with search themes.",
            "Review ROAS or conversion-value rules so spend chases margin, not just volume.",
        ],
        "SEARCH_PARTNERS": [
            "Search Partners often runs hotter COS than Google Search — test pulling back or narrowing if spend is large vs value.",
        ],
        "YOUTUBE": [
            "YouTube: refresh creative to lift conversion value; narrow audiences if spend is broad; consider capping if COS stays worse than other channels.",
        ],
        "CONTENT": [
            "Display/Content: audit placements and audiences; reduce reach where CV is weak; improve creative-to-offer match.",
        ],
        "DISCOVER": [
            "Discover: strengthen feed and creative; ensure conversion value reflects true revenue for Discover traffic.",
        ],
        "GMAIL": [
            "Gmail: tighten lists/audiences and creative; often a small slice — confirm value attribution is complete.",
        ],
        "MAPS": [
            "Maps: verify local conversion value (e.g. direction clicks vs purchases); align bids with store/revenue goals.",
        ],
        "OTHER": [
            "Review this channel’s role in the PMax mix; test budget shifts toward better-COS channels after measurement is sound.",
        ],
    }
    return by_bucket.get(b, by_bucket["OTHER"]) + common


def _pmax_collect_cos_action_rows(
    clients_for_hm: List[str],
    channels_for_hm: List[str],
    cell_meta: Dict[str, Dict[str, Dict[str, Any]]],
    ref_sorted: List[float],
) -> List[Dict[str, Any]]:
    """Rows for HTML/TXT suggested actions (COS improvement)."""
    min_cv_s = f"{HEATMAP_PCT_MIN_CV_USD:.0f}"
    out: List[Dict[str, Any]] = []
    for cl in clients_for_hm:
        for ch in channels_for_hm:
            m = cell_meta.get(cl, {}).get(ch, {"kind": "empty"})
            kind = m.get("kind", "empty")
            if kind in ("empty", "zero"):
                continue
            ch_escaped = str(ch)
            if kind == "spend_no_cv":
                cost = float(m.get("cost") or 0)
                out.append({
                    "client": cl,
                    "channel": ch_escaped,
                    "tier": "C — Measurement",
                    "cos_pct_s": "—",
                    "rank_s": "—",
                    "cost": cost,
                    "cv": 0.0,
                    "bullets": [
                        f"${cost:,.2f} spend with $0 conversion value — fix value tracking, conversion actions, or lag before optimizing bids.",
                        "Confirm primary conversion uses transaction value; check tag and modeled conversions.",
                    ],
                })
                continue
            ratio = float(m["ratio"])
            cost = float(m["cost"])
            cv = float(m["cv"])
            cos_pct_s = f"{100.0 * ratio:.1f}%"
            bullets_ch = _pmax_channel_action_bullets(ch_escaped)

            if m.get("qualified") and ref_sorted:
                t = _pmax_ratio_to_t(ratio, ref_sorted)
                pct_worse = int(round(100 * t))
                nq = len(ref_sorted)
                rank_s = f"~{pct_worse}%ile vs peers (n={nq}, CV≥${min_cv_s})"
                head = [
                    f"Actual COS {cos_pct_s}. Versus this report’s qualifying cells: worse than ~{pct_worse}% on Cost ÷ CV (higher = worse).",
                ]
                if t >= COS_ACTION_TIER_A_PCT and cost >= COS_ACTION_TIER_A_MIN_COST:
                    tier = "A — Priority review"
                elif t >= COS_ACTION_TIER_B_PCT:
                    tier = "B — Monitor / optimize"
                else:
                    continue
                out.append({
                    "client": cl,
                    "channel": ch_escaped,
                    "tier": tier,
                    "cos_pct_s": cos_pct_s,
                    "rank_s": rank_s,
                    "cost": cost,
                    "cv": cv,
                    "bullets": head + bullets_ch,
                })
            elif m.get("qualified") and not ref_sorted:
                if cost < 100:
                    continue
                out.append({
                    "client": cl,
                    "channel": ch_escaped,
                    "tier": "B — Limited peer set",
                    "cos_pct_s": cos_pct_s,
                    "rank_s": "n<2 qualifying peers",
                    "cost": cost,
                    "cv": cv,
                    "bullets": [f"Actual COS {cos_pct_s}. Few peer cells for percentile — use judgment."] + bullets_ch,
                })
            else:
                if cost < COS_ACTION_LOW_CV_MIN_COST:
                    continue
                out.append({
                    "client": cl,
                    "channel": ch_escaped,
                    "tier": "C — Low CV volume",
                    "cos_pct_s": cos_pct_s,
                    "rank_s": f"CV ${cv:,.0f} < ${min_cv_s}",
                    "cost": cost,
                    "cv": cv,
                    "bullets": [
                        f"Actual COS {cos_pct_s} but conversion value only ${cv:,.0f} — metric is volatile; extend window or aggregate before large moves.",
                    ] + bullets_ch[:2],
                })

    tier_order = {"A — Priority review": 0, "B — Monitor / optimize": 1, "B — Limited peer set": 2, "C — Measurement": 3, "C — Low CV volume": 4}
    out.sort(key=lambda r: (tier_order.get(r["tier"], 9), -r["cost"]))
    return out


def _pmax_format_cos_actions_html(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return (
            "<p style='color:#718096;font-size:13px;'>No cells met the criteria for suggested actions "
            "(tiers A/B: elevated COS vs peers with enough CV; tier C: measurement or low-CV noise).</p>"
        )
    trs = []
    for r in rows:
        bli = "".join(f"<li>{html_module.escape(b)}</li>" for b in r["bullets"])
        n_b = len(r["bullets"])
        trs.append(
            "<tr>"
            f"<td>{html_module.escape(r['client'])}</td>"
            f"<td>{html_module.escape(r['channel'])}</td>"
            f"<td><strong>{html_module.escape(r['tier'])}</strong></td>"
            f"<td>{html_module.escape(r['cos_pct_s'])}</td>"
            f"<td style='font-size:12px;color:#4a5568;'>{html_module.escape(r['rank_s'])}</td>"
            f"<td>${r['cost']:,.0f} / ${r['cv']:,.0f}</td>"
            "<td style='vertical-align:top;max-width:320px;'>"
            "<details class=\"pmax-cos-actions\">"
            f"<summary>Suggested actions ({n_b})</summary>"
            f"<ul style='margin:8px 0 0 0;padding-left:18px;font-size:12px;line-height:1.45;'>{bli}</ul>"
            "</details></td>"
            "</tr>"
        )
    return (
        "<p style='margin:0 0 10px 0;font-size:12px;color:#555;line-height:1.45;'>"
        "<strong>Suggested actions</strong> are directional (improve Cost ÷ CV by lowering cost and/or raising conversion value), "
        "not guarantees. <strong>A</strong> = high COS vs peers + material spend; <strong>B</strong> = elevated vs peers; "
        "<strong>C</strong> = measurement ($0 CV) or low CV volume.</p>"
        "<div style='overflow-x:auto;'><table class='data-table' style='font-size:12px;'>"
        "<thead><tr><th>Client</th><th>Channel</th><th>Tier</th><th>Actual COS</th><th>vs peers</th><th>Cost / CV</th>"
        "<th>Suggested actions</th></tr></thead><tbody>"
        + "".join(trs)
        + "</tbody></table></div>"
    )


def _pmax_format_cos_actions_txt(rows: List[Dict[str, Any]]) -> List[str]:
    lines = [
        "",
        "=" * 80,
        "SUGGESTED ACTIONS — COS (Cost ÷ Conversion value) improvement",
        "=" * 80,
        "Tiers: A = high COS vs peer cells in this report + material spend ($≥"
        f"{COS_ACTION_TIER_A_MIN_COST:.0f}); B = elevated COS vs peers; "
        "C = $0 conversion value (measurement) or low CV (noisy COS).",
        "Peer comparison uses client×channel cells with CV≥$"
        f"{HEATMAP_PCT_MIN_CV_USD:.0f} in the same data slice as the heatmap.",
        "Actions are directional (reduce wasted cost / improve value tracking and conversion value), not statistical guarantees.",
        "-" * 80,
    ]
    if not rows:
        lines.append("  (No cells met tier criteria — all qualifying cells in the better half vs peers, or insufficient volume.)")
        lines.append("")
        return lines
    for r in rows:
        lines.append(
            f"  [{r['client']} | {r['channel']}]  {r['tier']}  |  COS {r['cos_pct_s']}  |  {r['rank_s']}  |  "
            f"Cost ${r['cost']:,.2f}  CV ${r['cv']:,.2f}"
        )
        for b in r["bullets"]:
            lines.append(f"      • {b}")
        lines.append("")
    return lines


def _portfolio_scatter_and_heatmap(df: pd.DataFrame) -> Tuple[Dict[str, Any], str, str]:
    """
    Build data for portfolio one-screen view:
    - Scatter: X = Cost (USD), Y = Conversion Value (USD) per client × channel (not conversion count).
    - Heatmap: Cost ÷ Conversion value per client × channel (dollar ratio; shown as COS % = 100×ratio; not share-based).
    Only meaningful when multiple clients (wholistic); same function feeds per-client dropdown view.
    Returns (scatter_data_dict for JSON, heatmap_html, cos_actions_html) — third str currently "" (actions table off).
    """
    if df.empty or "Client" not in df.columns or "Channel" not in df.columns:
        return {}, "<p>No data.</p>", ""

    total_cost = float(df["Cost (USD)"].sum())
    total_cv = float(df["Conversion Value (USD)"].sum())
    portfolio_k = total_cv / total_cost if total_cost > 0 else 0.0  # reference line: y = k*x

    agg_cc = df.groupby(["Client", "Channel"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })

    # Scatter: one point per (client, channel). Group by channel for coloring.
    channels_ordered = agg_cc["Channel"].dropna().unique().tolist()
    channel_colors = [
        "rgba(26,54,93,0.8)",   # SEARCH
        "rgba(220,53,69,0.8)",  # YOUTUBE
        "rgba(40,167,69,0.8)",  # CONTENT
        "rgba(253,126,20,0.8)", # DISCOVER
        "rgba(111,66,193,0.8)", # GMAIL
        "rgba(32,201,151,0.8)", # SEARCH_PARTNERS
        "rgba(102,16,242,0.8)", # MAPS
    ]
    scatter_datasets: List[Dict[str, Any]] = []
    for i, ch in enumerate(channels_ordered):
        sub = agg_cc[agg_cc["Channel"] == ch]
        points = [
            {"x": round(float(r["Cost (USD)"]), 2), "y": round(float(r["Conversion Value (USD)"]), 2), "client": str(r["Client"]), "channel": str(ch)}
            for _, r in sub.iterrows()
        ]
        if points:
            scatter_datasets.append({
                "label": ch,
                "data": points,
                "backgroundColor": channel_colors[i % len(channel_colors)],
                "pointRadius": 6,
            })

    scatter_data_js = {
        "datasets": scatter_datasets,
        "portfolioK": round(portfolio_k, 4),
        "maxCost": round(float(agg_cc["Cost (USD)"].max() or 0), 2),
        "maxCv": round(float(agg_cc["Conversion Value (USD)"].max() or 0), 2),
    }

    # Heatmap: Cost ÷ CV; color = portfolio percentile among qualifying cells.
    _mat = _pmax_cos_matrix_from_df(df)
    assert _mat is not None
    clients_for_hm, channels_for_hm, cell_meta, ref_sorted = _mat
    # Suggested actions HTML table disabled for now
    # action_rows = _pmax_collect_cos_action_rows(clients_for_hm, channels_for_hm, cell_meta, ref_sorted)
    # cos_actions_html = _pmax_format_cos_actions_html(action_rows)

    def _heatmap_style_t(t: float) -> str:
        t = min(1.0, max(0.0, t))
        r0, g0, b0 = 198, 246, 213
        r1, g1, b1 = 254, 178, 178
        r = int(r0 + (r1 - r0) * t)
        g = int(g0 + (g1 - g0) * t)
        b = int(b0 + (b1 - b0) * t)
        return f"background:rgb({r},{g},{b});color:#1a202c;"

    min_cv_s = f"{HEATMAP_PCT_MIN_CV_USD:.0f}"
    heatmap_rows: List[str] = []
    heatmap_rows.append("<tr><th>Client</th>" + "".join(f"<th>{html_module.escape(ch)}</th>" for ch in channels_for_hm) + "</tr>")
    for cl in clients_for_hm:
        cells = []
        for ch in channels_for_hm:
            m = cell_meta[cl].get(ch, {"kind": "empty"})
            kind = m.get("kind", "empty")
            if kind == "empty":
                cells.append("<td style=\"background:#f7fafc;color:#999;\" title=\"No data\">—</td>")
            elif kind == "zero":
                cells.append("<td style=\"background:#f7fafc;color:#999;\" title=\"No spend, no CV\">—</td>")
            elif kind == "spend_no_cv":
                cells.append(
                    "<td style=\"background:rgb(185,50,50);color:#fff;font-weight:600;\" "
                    "title=\"Spend with $0 conversion value — worst case\">—</td>"
                )
            else:
                ratio = float(m["ratio"])
                text = f"{100.0 * ratio:.1f}%"
                if m.get("qualified") and ref_sorted:
                    t = _pmax_ratio_to_t(ratio, ref_sorted)
                    style = _heatmap_style_t(t)
                    nq = len(ref_sorted)
                    pct_worse = int(round(100 * t))
                    title = (
                        f"Actual COS {text}. Portfolio rank: worse than ~{pct_worse}% of "
                        f"client×channel cells with CV≥${min_cv_s} (n={nq}). Greener = better vs peers."
                    )
                elif m.get("qualified") and not ref_sorted:
                    style = "background:#edf2f7;color:#2d3748;"
                    title = "Qualifying cell but no peer reference for percentile."
                else:
                    style = "background:#e8edf3;color:#4a5568;"
                    title = (
                        f"Actual COS {text}. CV ${m['cv']:,.0f} below ${min_cv_s} — "
                        "percentile scale not applied (noisy at low CV)."
                    )
                cells.append(f"<td style=\"{style}\" title=\"{html_module.escape(title)}\">{html_module.escape(text)}</td>")
        heatmap_rows.append("<tr><td>" + html_module.escape(cl) + "</td>" + "".join(cells) + "</tr>")

    legend_grad = (
        "<div style=\"display:flex;align-items:center;gap:14px;margin:14px 0 10px 0;flex-wrap:wrap;"
        "padding:12px 14px;background:#fafbfc;border:1px solid #e2e8f0;border-radius:8px;max-width:920px;\">"
        "<strong style=\"font-size:12px;color:#2d3748;white-space:nowrap;\">Color legend</strong>"
        "<div style=\"flex:1;min-width:200px;max-width:420px;height:16px;border-radius:6px;"
        "border:1px solid #cbd5e0;background:linear-gradient(90deg,rgb(198,246,213) 0%,rgb(226,232,240) 50%,rgb(254,178,178) 100%);\"></div>"
        "<span style=\"font-size:11px;color:#4a5568;line-height:1.35;max-width:380px;\">"
        "<strong>Better COS</strong> (green) → <strong>worse COS</strong> (red). "
        f"Based on <strong>percentile rank</strong> vs all other client×channel cells in this report "
        f"that have <strong>≥${min_cv_s}</strong> conversion value and ≥$1 spend. "
        "Mid-gray cells: CV under threshold (value shown; color not percentile-scaled). "
        "Dark red <strong>—</strong>: spend with $0 CV.</span></div>"
    )

    heatmap_html = (
        "<p style='margin:0 0 10px 0;color:#555;font-size:13px;line-height:1.45;'>"
        "<strong>Cost ÷ Conversion value</strong> for each client × channel (period totals). "
        "<strong>100 × (Cost ÷ CV)</strong> = Actual COS %. "
        "Color compares each cell to <em>peers in this report</em> (portfolio percentile), not to a fixed % target."
        "</p>"
        + legend_grad
        + "<div style='overflow-x:auto;'><table class='data-table' style='font-size:12px;'>" + "".join(heatmap_rows) + "</table></div>"
        # + "<h4 ...>Suggested actions ...</h4>" + cos_actions_html  # disabled
    )

    return scatter_data_js, heatmap_html, ""


def _display_youtube_flags(agg: pd.DataFrame) -> List[str]:
    """Return list of flags for Display/YouTube heavy spend without conversion lift."""
    flags: List[str] = []
    total_cost = agg["Cost (USD)"].sum()
    total_conv = agg["Conversions"].sum()
    total_cv = agg["Conversion Value (USD)"].sum()
    if total_cost <= 0:
        return flags

    display = agg[agg["Channel"].str.upper().str.contains("DISPLAY", na=False)]
    youtube = agg[agg["Channel"].str.upper().str.contains("YOUTUBE", na=False)]
    cost_d = display["Cost (USD)"].sum()
    cost_y = youtube["Cost (USD)"].sum()
    conv_d = display["Conversions"].sum()
    conv_y = youtube["Conversions"].sum()
    cv_d = display["Conversion Value (USD)"].sum()
    cv_y = youtube["Conversion Value (USD)"].sum()

    cost_share_dy_pct = 100.0 * (cost_d + cost_y) / total_cost
    conv_share_dy = conv_d + conv_y
    conv_share_dy_pct = 100.0 * conv_share_dy / total_conv if total_conv > 0 else 0.0

    if cost_share_dy_pct >= DISPLAY_YOUTUBE_COST_SHARE_THRESHOLD_PCT and conv_share_dy_pct < DISPLAY_YOUTUBE_CONV_SHARE_FLOOR_PCT:
        flags.append(
            f"Display+YouTube cost share is {cost_share_dy_pct:.1f}% but conversion share only {conv_share_dy_pct:.1f}% — review whether spend is shifting without conversion lift."
        )
    if total_conv > 0 and cost_d > 0:
        ratio_d = (cost_d / total_cost) / (conv_d / total_conv) if conv_d > 0 else 999
        if ratio_d >= RATIO_COST_TO_CONV_THRESHOLD:
            flags.append(f"Display: cost/conversion share ratio = {ratio_d:.1f}x (spend heavy vs conversions).")
    if total_conv > 0 and cost_y > 0:
        ratio_y = (cost_y / total_cost) / (conv_y / total_conv) if conv_y > 0 else 999
        if ratio_y >= RATIO_COST_TO_CONV_THRESHOLD:
            flags.append(f"YouTube: cost/conversion share ratio = {ratio_y:.1f}x (spend heavy vs conversions).")
    return flags


def _search_decomposition_agg(
    df_ad_type: pd.DataFrame, client_key: Optional[str] = None
) -> Tuple[List[Tuple[str, float, float, float, float]], float]:
    """
    Decompose Search channel into Product ads vs Non-product ads using Ad Using Product Data.
    Returns (rows, search_total_cost) where each row is (label, cost, conv, cv, share_pct); search_total_cost is sum of Search cost.
    """
    if df_ad_type is None or df_ad_type.empty or "Ad Using Product Data" not in df_ad_type.columns or "Channel" not in df_ad_type.columns:
        return [], 0.0
    sub = df_ad_type if client_key is None else df_ad_type[df_ad_type["Client"] == client_key]
    if sub.empty:
        return [], 0.0
    search_mask = sub["Channel"].astype(str).str.upper().str.contains("SEARCH", na=False)
    search_df = sub.loc[search_mask]
    if search_df.empty:
        return [], 0.0
    search_total = float(search_df["Cost (USD)"].sum())
    if search_total <= 0:
        return [], 0.0
    product_mask = (search_df["Ad Using Product Data"] == True) | (
        search_df["Ad Using Product Data"].astype(str).str.upper() == "TRUE"
    )
    agg_cols = {"Cost (USD)": "sum", "Conversions": "sum", "Conversion Value (USD)": "sum"}
    product_agg = search_df.loc[product_mask].agg(agg_cols).fillna(0)
    non_product_agg = search_df.loc[~product_mask].agg(agg_cols).fillna(0)
    cost_p = float(product_agg.get("Cost (USD)", 0) or 0)
    conv_p = float(product_agg.get("Conversions", 0) or 0)
    cv_p = float(product_agg.get("Conversion Value (USD)", 0) or 0)
    cost_n = float(non_product_agg.get("Cost (USD)", 0) or 0)
    conv_n = float(non_product_agg.get("Conversions", 0) or 0)
    cv_n = float(non_product_agg.get("Conversion Value (USD)", 0) or 0)
    share_p = 100.0 * cost_p / search_total if search_total else 0.0
    share_n = 100.0 * cost_n / search_total if search_total else 0.0
    rows = [
        ("Product ads (Shopping)", cost_p, conv_p, cv_p, share_p),
        ("Non-product ads", cost_n, conv_n, cv_n, share_n),
    ]
    return rows, search_total


def _append_search_decomposition_txt(lines: List[str], df_ad_type: Optional[pd.DataFrame], client_key: Optional[str] = None) -> None:
    """Append 'SEARCH CHANNEL: PRODUCT ADS VS NON-PRODUCT ADS' section to TXT report."""
    lines.append("SEARCH CHANNEL: PRODUCT ADS VS NON-PRODUCT ADS")
    lines.append("-" * 40)
    rows, search_total = _search_decomposition_agg(df_ad_type, client_key)
    if not rows:
        lines.append("  (No Search channel data with ad-type segment, or date range has no Search spend.)")
    else:
        lines.append(f"  Search total cost: ${search_total:,.2f}. Decomposition by Ad Using Product Data (Shopping vs other).")
        for label, cost, conv, cv, share in rows:
            cos_pct = (100.0 * cost / cv) if cv and cv > 0 else None
            cos_s = f"{cos_pct:.1f}%" if cos_pct is not None else "—"
            lines.append(f"  {label:25}  Cost: ${cost:>10,.2f}  ({share:>5.1f}%)  Conv: {conv:>8,.2f}  CV: ${cv:,.2f}  Actual COS: {cos_s}")
    lines.append("")


def _append_ad_type_section(lines: List[str], df_ad_type: pd.DataFrame) -> None:
    """Append 'BY CHANNEL AND AD TYPE (Video vs Product Data)' section — separated by client."""
    lines.append("BY CHANNEL AND AD TYPE (Video vs Product Data) — BY CLIENT")
    lines.append("-" * 40)
    lines.append("  Segment: ad_using_video, ad_using_product_data (v22+). Splits Shopping vs video by channel, per client.")
    if df_ad_type.empty or "Ad Using Video" not in df_ad_type.columns or "Ad Using Product Data" not in df_ad_type.columns:
        lines.append("  (No ad-type segment data available.)")
        lines.append("")
        return
    def _ad_type_label(row: pd.Series) -> str:
        try:
            p = row["Ad Using Product Data"] if "Ad Using Product Data" in row.index else None
            v = row["Ad Using Video"] if "Ad Using Video" in row.index else None
            if p is True or (isinstance(p, str) and p.upper() == "TRUE"):
                return "Product data (Shopping)"
            if v is True or (isinstance(v, str) and v.upper() == "TRUE"):
                return "Video"
        except Exception:
            pass
        return "Other"
    df_ad_type = df_ad_type.copy()
    df_ad_type["Ad Type"] = df_ad_type.apply(_ad_type_label, axis=1)
    for client in sorted(df_ad_type["Client"].dropna().unique()):
        sub = df_ad_type[df_ad_type["Client"] == client]
        c_cost = sub["Cost (USD)"].sum()
        if c_cost <= 0:
            continue
        agg = sub.groupby(["Channel", "Ad Type"], as_index=False).agg({
            "Cost (USD)": "sum",
            "Conversions": "sum",
            "Conversion Value (USD)": "sum",
        })
        agg = agg.sort_values(["Channel", "Cost (USD)"], ascending=[True, False])
        lines.append(f"  {client}  (Total: ${c_cost:,.2f})")
        for ch in agg["Channel"].unique():
            ch_sub = agg[agg["Channel"] == ch]
            for _, r in ch_sub.iterrows():
                pct = 100.0 * r["Cost (USD)"] / c_cost
                lines.append(f"      {ch:18}  {r['Ad Type']:25}  ${r['Cost (USD)']:>10,.2f}  ({pct:.1f}%)  Conv: {r['Conversions']:,.2f}")
        lines.append("")
    lines.append("")


def _append_asset_group_section(lines: List[str], df_asset_group: pd.DataFrame) -> None:
    """Append 'ASSET GROUP LEVEL (Channel Breakdown)' section — separated by client."""
    lines.append("ASSET GROUP LEVEL (Channel Breakdown) — BY CLIENT")
    lines.append("-" * 40)
    lines.append("  API-only (not in Google Ads UI). Per client: top asset groups and channel mix.")
    if df_asset_group.empty:
        lines.append("  (No asset group data available.)")
        lines.append("")
        return
    agg_ag = df_asset_group.groupby(["Client", "Campaign Name", "Asset Group ID", "Asset Group Name"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    agg_ag = agg_ag.sort_values(["Client", "Cost (USD)"], ascending=[True, False])
    for client in sorted(agg_ag["Client"].unique()):
        client_ags = agg_ag[agg_ag["Client"] == client].head(15)
        c_cost = client_ags["Cost (USD)"].sum()
        lines.append(f"  {client}  (PMax cost: ${c_cost:,.2f})")
        for _, r in client_ags.iterrows():
            name = (r["Asset Group Name"] or "")[:45]
            camp = (r["Campaign Name"] or "")[:38]
            lines.append(f"      {camp:38}  {name:45}  ${r['Cost (USD)']:>10,.2f}  {r['Conversions']:,.2f} conv")
        # Channel mix for top 3 asset groups of this client
        top_ag_ids = client_ags.head(3)["Asset Group ID"].tolist()
        df_client = df_asset_group[(df_asset_group["Client"] == client) & (df_asset_group["Asset Group ID"].isin(top_ag_ids))]
        for ag_id in top_ag_ids:
            df_ag_sub = df_client[df_client["Asset Group ID"] == ag_id]
            if df_ag_sub.empty:
                continue
            ch_agg = df_ag_sub.groupby("Channel", as_index=False)["Cost (USD)"].sum()
            total_ag = ch_agg["Cost (USD)"].sum()
            if total_ag <= 0:
                continue
            ag_name = (df_ag_sub["Asset Group Name"].iloc[0] or "")[:40]
            lines.append(f"      → {ag_name}:")
            for _, r in ch_agg.iterrows():
                pct = 100.0 * r["Cost (USD)"] / total_ag
                lines.append(f"          {r['Channel']:18}  ${r['Cost (USD)']:>10,.2f}  ({pct:.1f}%)")
        lines.append("")
    lines.append("")


def _append_asset_level_section(lines: List[str], df_asset_level: pd.DataFrame) -> None:
    """Append 'ASSET LEVEL (Channel Breakdown)' section — by client, top assets and channel mix."""
    lines.append("ASSET LEVEL (Channel Breakdown) — BY CLIENT")
    lines.append("-" * 40)
    lines.append("  API v23: asset_group_asset with segments.ad_network_type. Per-asset (field type + id) by channel.")
    if df_asset_level.empty:
        lines.append("  (No asset-level data available.)")
        lines.append("")
        return
    required = ["Client", "Asset Group Name", "Asset ID", "Field Type", "Channel", "Cost (USD)"]
    if not all(c in df_asset_level.columns for c in required):
        lines.append("  (Missing columns for asset-level breakdown.)")
        lines.append("")
        return
    agg_asset = df_asset_level.groupby(
        ["Client", "Campaign Name", "Asset Group Name", "Asset ID", "Field Type"], as_index=False
    ).agg({"Cost (USD)": "sum", "Conversions": "sum", "Conversion Value (USD)": "sum"})
    agg_asset = agg_asset.sort_values(["Client", "Cost (USD)"], ascending=[True, False])
    for client in sorted(agg_asset["Client"].unique()):
        client_assets = agg_asset[agg_asset["Client"] == client].head(12)
        c_cost = client_assets["Cost (USD)"].sum()
        lines.append(f"  {client}  (asset-level cost: ${c_cost:,.2f})")
        for _, r in client_assets.iterrows():
            camp = (r["Campaign Name"] or "")[:32]
            ag_name = (r["Asset Group Name"] or "")[:28]
            lines.append(f"      {r['Field Type']:18}  asset {r['Asset ID']:12}  {ag_name:28}  ${r['Cost (USD)']:>10,.2f}  {r['Conversions']:,.2f} conv")
        # Channel mix for top 3 assets of this client
        top_keys = client_assets[["Asset Group Name", "Asset ID", "Field Type"]].drop_duplicates().head(3)
        df_client = df_asset_level[df_asset_level["Client"] == client]
        for _, key_row in top_keys.iterrows():
            ag_name, aid, ftype = key_row["Asset Group Name"], str(key_row["Asset ID"]), key_row["Field Type"]
            df_a = df_client[
                (df_client["Asset Group Name"] == ag_name)
                & (df_client["Asset ID"].astype(str) == aid)
                & (df_client["Field Type"] == ftype)
            ]
            if df_a.empty:
                continue
            ch_agg = df_a.groupby("Channel", as_index=False)["Cost (USD)"].sum()
            total_a = ch_agg["Cost (USD)"].sum()
            if total_a <= 0:
                continue
            lines.append(f"      → {ftype} asset {aid}:")
            for _, r in ch_agg.iterrows():
                pct = 100.0 * r["Cost (USD)"] / total_a
                lines.append(f"          {r['Channel']:18}  ${r['Cost (USD)']:>10,.2f}  ({pct:.1f}%)")
        lines.append("")
    lines.append("")


def build_report(
    df: pd.DataFrame,
    single_client_name: Optional[str] = None,
    df_ad_type: Optional[pd.DataFrame] = None,
    df_asset_group: Optional[pd.DataFrame] = None,
    df_asset_level: Optional[pd.DataFrame] = None,
) -> str:
    """Build TXT report: portfolio channel breakdown, per-client and per-campaign tables, Display/YouTube check.
    Optional: df_ad_type, df_asset_group, df_asset_level (asset-level by channel).
    """
    lines: List[str] = []
    lines.append("=" * 80)
    title = f"PMAX CHANNEL REPORT — {single_client_name}" if single_client_name else "PMAX CHANNEL REPORT — Portfolio"
    lines.append(title)
    lines.append("=" * 80)
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("Data: Google Ads API v23 — channel-level reporting for PERFORMANCE_MAX (dates >= 2025-06-01).")
    lines.append("")

    if df.empty:
        lines.append("No PMax channel data returned. Check date range (>= 2025-06-01) and that accounts have PMax campaigns.")
        if any(
            _ is not None and not _.empty
            for _ in (df_ad_type, df_asset_group, df_asset_level)
            if _ is not None
        ):
            lines.append("(Ad-type / asset group / asset-level data may appear below if returned.)")
        lines.append("")
        if df_ad_type is not None and not df_ad_type.empty:
            _append_ad_type_section(lines, df_ad_type)
        if df_asset_group is not None and not df_asset_group.empty:
            _append_asset_group_section(lines, df_asset_group)
        if df_asset_level is not None and not df_asset_level.empty:
            _append_asset_level_section(lines, df_asset_level)
        lines.append("END OF PMAX CHANNEL REPORT")
        lines.append("=" * 80)
        return "\n".join(lines)

    # Portfolio totals
    total_cost = df["Cost (USD)"].sum()
    total_conv = df["Conversions"].sum()
    total_cv = df["Conversion Value (USD)"].sum()
    total_imp = df["Impressions"].sum()
    total_clicks = df["Clicks"].sum()
    lines.append("PORTFOLIO TOTALS")
    lines.append("-" * 40)
    lines.append(f"  Cost (USD):           {total_cost:,.2f}")
    lines.append(f"  Conversions:          {total_conv:,.2f}")
    lines.append(f"  Conversion Value:     {total_cv:,.2f}")
    lines.append(f"  Impressions:           {total_imp:,}")
    lines.append(f"  Clicks:                {total_clicks:,}")
    lines.append("")

    # Channel breakdown (portfolio)
    agg_ch = df.groupby("Channel", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
        "Impressions": "sum",
        "Clicks": "sum",
    })
    agg_ch["Cost Share (%)"] = (100.0 * agg_ch["Cost (USD)"] / total_cost).round(1) if total_cost > 0 else 0
    agg_ch["Conversion Share (%)"] = (100.0 * agg_ch["Conversions"] / total_conv).round(1) if total_conv > 0 else 0
    agg_ch["Actual COS (%)"] = agg_ch.apply(
        lambda r: (100.0 * r["Cost (USD)"] / r["Conversion Value (USD)"]) if r["Conversion Value (USD)"] and float(r["Conversion Value (USD)"]) > 0 else None,
        axis=1,
    )
    agg_ch = agg_ch.sort_values("Cost (USD)", ascending=False)
    lines.append("CHANNEL BREAKDOWN (Portfolio)")
    lines.append("-" * 40)
    for _, r in agg_ch.iterrows():
        cos_s = f"{r['Actual COS (%)']:.1f}%" if r.get("Actual COS (%)") is not None and pd.notna(r.get("Actual COS (%)")) else "—"
        lines.append(f"  {r['Channel']:20}  Cost: ${r['Cost (USD)']:>12,.2f}  ({r['Cost Share (%)']:>5.1f}%)  |  Conv: {r['Conversions']:>8,.2f}  ({r['Conversion Share (%)']:>5.1f}%)  |  CV: ${r['Conversion Value (USD)']:,.2f}  |  Actual COS: {cos_s}")
    lines.append("")

    # Search channel: Product ads vs Non-product ads (from ad-type segment)
    if df_ad_type is not None:
        _append_search_decomposition_txt(lines, df_ad_type, client_key=single_client_name)

    # Display/YouTube check (portfolio)
    flags = _display_youtube_flags(df)
    lines.append("DISPLAY / YOUTUBE CHECK")
    lines.append("-" * 40)
    if not flags:
        lines.append("  ✅ No flag: Display/YouTube spend is not heavily disproportionate to conversions at portfolio level.")
    else:
        for f in flags:
            lines.append(f"  ⚠️  {f}")
    lines.append("")

    # Per-client summary
    agg_client = df.groupby("Client", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    agg_client = agg_client.sort_values("Cost (USD)", ascending=False)
    lines.append("BY CLIENT (Cost, Conversions, Conversion Value)")
    lines.append("-" * 40)
    for _, r in agg_client.iterrows():
        lines.append(f"  {r['Client']:30}  Cost: ${r['Cost (USD)']:>12,.2f}  Conv: {r['Conversions']:>8,.2f}  CV: ${r['Conversion Value (USD)']:,.2f}")
    lines.append("")

    # Per-client channel breakdown (top clients)
    lines.append("CHANNEL BREAKDOWN BY CLIENT (top 10 by cost)")
    lines.append("-" * 40)
    top_clients = agg_client.head(10)["Client"].tolist()
    for client in top_clients:
        sub = df[df["Client"] == client]
        c_cost = sub["Cost (USD)"].sum()
        c_conv = sub["Conversions"].sum()
        ch_agg = sub.groupby("Channel", as_index=False)["Cost (USD)"].sum()
        ch_agg["Share (%)"] = (100.0 * ch_agg["Cost (USD)"] / c_cost).round(1) if c_cost > 0 else 0
        ch_agg = ch_agg.sort_values("Cost (USD)", ascending=False)
        lines.append(f"  {client}  (Total: ${c_cost:,.2f}, {c_conv:,.2f} conv)")
        for _, r in ch_agg.iterrows():
            lines.append(f"      {r['Channel']:18}  ${r['Cost (USD)']:>10,.2f}  ({r['Share (%)']:>5.1f}%)")
        # Per-client Display/YouTube flag
        client_flags = _display_youtube_flags(sub)
        for f in client_flags:
            lines.append(f"      ⚠️  {f}")
        lines.append("")

    # Campaign-level table (sample: top 20 campaigns by cost)
    agg_camp = df.groupby(["Client", "Campaign Name", "Campaign ID"], as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    agg_camp = agg_camp.sort_values("Cost (USD)", ascending=False).head(20)
    lines.append("TOP 20 PMAX CAMPAIGNS BY COST (Portfolio)")
    lines.append("-" * 40)
    for _, r in agg_camp.iterrows():
        cv = float(r["Conversion Value (USD)"] or 0)
        cost = float(r["Cost (USD)"] or 0)
        cos_s = f"{100.0 * cost / cv:.1f}%" if cv > 0 else "—"
        cname = (r["Campaign Name"] or "")[:38]
        lines.append(
            f"  {r['Client']:22}  {cname:38}  ${cost:>10,.2f}  {r['Conversions']:>8,.2f} conv  CV ${cv:>11,.2f}  COS {cos_s}"
        )
    lines.append("")

    if df_ad_type is not None and not df_ad_type.empty:
        _append_ad_type_section(lines, df_ad_type)
    if df_asset_group is not None and not df_asset_group.empty:
        _append_asset_group_section(lines, df_asset_group)
    if df_asset_level is not None and not df_asset_level.empty:
        _append_asset_level_section(lines, df_asset_level)

    # Suggested actions TXT section (disabled for now)
    # if not df.empty and "Client" in df.columns and "Channel" in df.columns:
    #     _cmat = _pmax_cos_matrix_from_df(df)
    #     if _cmat:
    #         _ar = _pmax_collect_cos_action_rows(_cmat[0], _cmat[1], _cmat[2], _cmat[3])
    #         lines.extend(_pmax_format_cos_actions_txt(_ar))

    lines.append("END OF PMAX CHANNEL REPORT")
    lines.append("=" * 80)
    return "\n".join(lines)


def _build_one_view_payload(
    df: pd.DataFrame,
    client_key: Optional[str],
    df_ad_type: Optional[pd.DataFrame],
    df_asset_group: Optional[pd.DataFrame],
    df_asset_level: Optional[pd.DataFrame],
) -> Dict[str, Any]:
    """Build one view's data for JSON (All or single client). Used for client dropdown in wholistic report."""
    sub = df if client_key is None else df[df["Client"] == client_key]
    if sub.empty and client_key is not None:
        return {"totals": {"cost": 0, "conv": 0, "cv": 0, "imp": 0, "clicks": 0}, "flags": [], "channel": {"labels": [], "values": [], "costValues": [], "cvValues": [], "cosValues": []}, "channelTable": "", "byClientTable": "", "campTable": "", "channelByClientHtml": "", "searchDecompositionHtml": "", "adTypeHtml": "", "agHtml": "", "alHtml": "", "scatterData": {}, "heatmapHtml": "<p>No data.</p>"}

    total_cost = sub["Cost (USD)"].sum()
    total_conv = sub["Conversions"].sum()
    total_cv = sub["Conversion Value (USD)"].sum()
    total_imp = int(sub["Impressions"].sum())
    total_clicks = int(sub["Clicks"].sum())
    flags = _display_youtube_flags(sub)
    agg_ch = sub.groupby("Channel", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    agg_ch["Cost Share (%)"] = (100.0 * agg_ch["Cost (USD)"] / total_cost).round(1) if total_cost > 0 else 0
    agg_ch["Actual COS (%)"] = agg_ch.apply(
        lambda r: (100.0 * r["Cost (USD)"] / r["Conversion Value (USD)"]) if r["Conversion Value (USD)"] and float(r["Conversion Value (USD)"]) > 0 else None,
        axis=1,
    )
    agg_ch = agg_ch.sort_values("Cost (USD)", ascending=False)
    channel_labels = [html_module.escape(str(x)) for x in agg_ch["Channel"].tolist()]
    channel_values = [round(float(x), 2) for x in agg_ch["Cost (USD)"].tolist()]
    ch_rows = []
    for _, r in agg_ch.iterrows():
        cos_val = r.get("Actual COS (%)")
        cos_str = f"{cos_val:.1f}%" if cos_val is not None and pd.notna(cos_val) else "—"
        ch_rows.append([r["Channel"], f"${r['Cost (USD)']:,.2f}", f"{r['Cost Share (%)']:.1f}%", f"{r['Conversions']:,.2f}", f"${r['Conversion Value (USD)']:,.2f}", cos_str])

    def _tab(rows: List[List[Any]], headers: List[str]) -> str:
        h = "".join(f"<th>{html_module.escape(str(h))}</th>" for h in headers)
        trs = "".join("<tr>" + "".join(f"<td>{html_module.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
        return f"<thead><tr>{h}</tr></thead><tbody>{trs}</tbody>"

    channel_table = _tab(ch_rows, ["Channel", "Cost (USD)", "Share", "Conversions", "Conversion Value", "Actual COS %"])
    agg_client = sub.groupby("Client", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    }).sort_values("Cost (USD)", ascending=False)
    client_rows = []
    for _, r in agg_client.head(20).iterrows():
        cvv = float(r["Conversion Value (USD)"] or 0)
        cst = float(r["Cost (USD)"] or 0)
        cos_str = f"{100.0 * cst / cvv:.1f}%" if cvv > 0 else "—"
        client_rows.append(
            [r["Client"], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}", f"${r['Conversion Value (USD)']:,.2f}", cos_str]
        )
    by_client_table = (
        _tab(client_rows, ["Client", "Cost (USD)", "Conversions", "Conversion Value", "Actual COS %"])
        if client_rows
        else "<tbody><tr><td colspan='5'>No data</td></tr></tbody>"
    )
    agg_camp = (
        sub.groupby(["Client", "Campaign Name"], as_index=False)
        .agg({"Cost (USD)": "sum", "Conversions": "sum", "Conversion Value (USD)": "sum"})
        .sort_values("Cost (USD)", ascending=False)
        .head(20)
    )
    camp_rows = []
    for _, r in agg_camp.iterrows():
        cvv = float(r["Conversion Value (USD)"] or 0)
        cst = float(r["Cost (USD)"] or 0)
        cos_pct = (100.0 * cst / cvv) if cvv > 0 else None
        cos_str = f"{cos_pct:.1f}%" if cos_pct is not None else "—"
        camp_rows.append(
            [
                r["Client"],
                (r["Campaign Name"] or "")[:42],
                f"${cst:,.2f}",
                f"{r['Conversions']:,.2f}",
                f"${cvv:,.2f}",
                cos_str,
            ]
        )
    camp_table = (
        _tab(camp_rows, ["Client", "Campaign", "Cost (USD)", "Conversions", "Conv. Value", "Actual COS %"])
        if camp_rows
        else "<tbody><tr><td colspan='6'>No data</td></tr></tbody>"
    )

    # Channel breakdown by client (top 10) — omitted from HTML per product request

    ad_type_html = ""
    if df_ad_type is not None and not df_ad_type.empty and "Ad Using Video" in df_ad_type.columns and "Ad Using Product Data" in df_ad_type.columns:
        def _at_label(row: pd.Series) -> str:
            try:
                p = row.get("Ad Using Product Data") if hasattr(row, "get") else (row["Ad Using Product Data"] if "Ad Using Product Data" in row.index else None)
                v = row.get("Ad Using Video") if hasattr(row, "get") else (row["Ad Using Video"] if "Ad Using Video" in row.index else None)
                if p is True or (isinstance(p, str) and p.upper() == "TRUE"):
                    return "Product data (Shopping)"
                if v is True or (isinstance(v, str) and v.upper() == "TRUE"):
                    return "Video"
            except Exception:
                pass
            return "Other"
        df_at = (df_ad_type if client_key is None else df_ad_type[df_ad_type["Client"] == client_key]).copy()
        if not df_at.empty:
            df_at["Ad Type"] = df_at.apply(_at_label, axis=1)
            at_agg = df_at.groupby(["Channel", "Ad Type"], as_index=False)["Cost (USD)"].sum().sort_values("Cost (USD)", ascending=False)
            rows = [[r["Channel"], r["Ad Type"], f"${r['Cost (USD)']:,.2f}"] for _, r in at_agg.head(15).iterrows()]
            ad_type_html = f"<div class='client-block'><h4>{html_module.escape(client_key or 'All')}</h4><table class='data-table'>{_tab(rows, ['Channel', 'Ad Type', 'Cost (USD)'])}</table></div>"
    ag_html = ""
    if df_asset_group is not None and not df_asset_group.empty:
        sg = df_asset_group if client_key is None else df_asset_group[df_asset_group["Client"] == client_key]
        if not sg.empty:
            agg_ag = sg.groupby(["Client", "Campaign Name", "Asset Group Name"], as_index=False).agg({"Cost (USD)": "sum", "Conversions": "sum"}).sort_values("Cost (USD)", ascending=False).head(10)
            rows = [[(r["Campaign Name"] or "")[:35], (r["Asset Group Name"] or "")[:40], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}"] for _, r in agg_ag.iterrows()]
            ag_html = f"<div class='client-block'><h4>{html_module.escape(client_key or 'All')}</h4><table class='data-table'>{_tab(rows, ['Campaign', 'Asset Group', 'Cost (USD)', 'Conversions'])}</table></div>"
    al_html = ""
    if df_asset_level is not None and not df_asset_level.empty:
        sl = df_asset_level if client_key is None else df_asset_level[df_asset_level["Client"] == client_key]
        if not sl.empty:
            agg_al = sl.groupby(["Client", "Field Type", "Asset ID", "Asset Group Name"], as_index=False).agg({"Cost (USD)": "sum", "Conversions": "sum"}).sort_values("Cost (USD)", ascending=False).head(8)
            rows = [[r["Field Type"], r["Asset ID"], (r["Asset Group Name"] or "")[:30], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}"] for _, r in agg_al.iterrows()]
            al_html = f"<div class='client-block'><h4>{html_module.escape(client_key or 'All')}</h4><table class='data-table'>{_tab(rows, ['Field Type', 'Asset ID', 'Asset Group', 'Cost (USD)', 'Conversions'])}</table></div>"

    # Search channel: Product ads vs Non-product ads (with Actual COS %)
    search_decomp_rows, _ = _search_decomposition_agg(df_ad_type, client_key)
    search_decomposition_html = ""
    if search_decomp_rows:
        trs_parts = []
        for (label, cost, conv, cv, share) in search_decomp_rows:
            cos_pct = (100.0 * cost / cv) if cv and cv > 0 else None
            cos_str = f"{cos_pct:.1f}%" if cos_pct is not None else "—"
            trs_parts.append(
                f"<tr><td>{html_module.escape(label)}</td><td>${cost:,.2f}</td><td>{share:.1f}%</td><td>{conv:,.2f}</td><td>${cv:,.2f}</td><td>{cos_str}</td></tr>"
            )
        trs = "".join(trs_parts)
        search_decomposition_html = f"<table class='data-table'><thead><tr><th>Type</th><th>Cost (USD)</th><th>Share of Search</th><th>Conversions</th><th>Conversion Value</th><th>Actual COS %</th></tr></thead><tbody>{trs}</tbody></table>"
    else:
        search_decomposition_html = "<p>No Search channel data with ad-type segment, or no Search spend in range.</p>"

    channel_cv_values = [round(float(x), 2) for x in agg_ch["Conversion Value (USD)"].tolist()]
    channel_cos_values = [round(float(x), 1) if x is not None and pd.notna(x) else None for x in agg_ch["Actual COS (%)"].tolist()]
    scatter_dict, heatmap_html, _ = _portfolio_scatter_and_heatmap(sub)
    return {
        "totals": {"cost": total_cost, "conv": total_conv, "cv": total_cv, "imp": total_imp, "clicks": total_clicks},
        "flags": flags,
        "channel": {
            "labels": channel_labels,
            "values": channel_values,
            "costValues": channel_values,
            "cvValues": channel_cv_values,
            "cosValues": channel_cos_values,
        },
        "channelTable": channel_table,
        "byClientTable": by_client_table,
        "campTable": camp_table,
        "channelByClientHtml": "",
        "searchDecompositionHtml": search_decomposition_html,
        "adTypeHtml": ad_type_html,
        "agHtml": ag_html,
        "alHtml": al_html,
        "scatterData": scatter_dict,
        "heatmapHtml": heatmap_html,
    }


def build_html_report(
    df: pd.DataFrame,
    single_client_name: Optional[str] = None,
    df_ad_type: Optional[pd.DataFrame] = None,
    df_asset_group: Optional[pd.DataFrame] = None,
    df_asset_level: Optional[pd.DataFrame] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> str:
    """Build HTML report for wholistic or single-client. Same data as TXT, rendered for browser."""
    title = f"PMax Channel Report — {html_module.escape(single_client_name or 'Portfolio')}"
    date_range = ""
    if start_date and end_date:
        date_range = f"{start_date} to {end_date}"
    gen = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if df.empty:
        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:system-ui,sans-serif;margin:24px;background:#f5f5f5;}} .box{{background:#fff;padding:24px;border-radius:8px;max-width:600px;}}</style>
</head>
<body><div class="box"><h1>{title}</h1><p>Generated: {gen}</p><p>No PMax channel data returned. Check date range (>= 2025-06-01) and that accounts have PMax campaigns.</p></div></body>
</html>"""

    total_cost = df["Cost (USD)"].sum()
    total_conv = df["Conversions"].sum()
    total_cv = df["Conversion Value (USD)"].sum()
    total_imp = int(df["Impressions"].sum())
    total_clicks = int(df["Clicks"].sum())
    flags = _display_youtube_flags(df)
    flag_ok = len(flags) == 0

    # Channel breakdown for chart and table
    agg_ch = df.groupby("Channel", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    })
    agg_ch["Cost Share (%)"] = (100.0 * agg_ch["Cost (USD)"] / total_cost).round(1) if total_cost > 0 else 0
    agg_ch["Actual COS (%)"] = agg_ch.apply(
        lambda r: (100.0 * r["Cost (USD)"] / r["Conversion Value (USD)"]) if r["Conversion Value (USD)"] and float(r["Conversion Value (USD)"]) > 0 else None,
        axis=1,
    )
    agg_ch = agg_ch.sort_values("Cost (USD)", ascending=False)
    channel_labels = [html_module.escape(str(x)) for x in agg_ch["Channel"].tolist()]
    channel_values = [round(float(x), 2) for x in agg_ch["Cost (USD)"].tolist()]
    channel_cv_values = [round(float(x), 2) for x in agg_ch["Conversion Value (USD)"].tolist()]
    channel_cos_values = [round(float(x), 1) if x is not None and pd.notna(x) else None for x in agg_ch["Actual COS (%)"].tolist()]
    chart_data_js = json.dumps({
        "labels": channel_labels,
        "costValues": channel_values,
        "cvValues": channel_cv_values,
        "cosValues": channel_cos_values,
    })

    def _tab(rows: List[List[Any]], headers: List[str]) -> str:
        h = "".join(f"<th>{html_module.escape(str(h))}</th>" for h in headers)
        trs = []
        for r in rows:
            trs.append("".join(f"<td>{html_module.escape(str(c))}</td>" for c in r))
        return f"<thead><tr>{h}</tr></thead><tbody>" + "".join(f"<tr>{t}</tr>" for t in trs) + "</tbody>"

    # By client (for wholistic)
    agg_client = df.groupby("Client", as_index=False).agg({
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    }).sort_values("Cost (USD)", ascending=False)
    client_rows = []
    for _, r in agg_client.head(20).iterrows():
        cvv = float(r["Conversion Value (USD)"] or 0)
        cst = float(r["Cost (USD)"] or 0)
        cos_str = f"{100.0 * cst / cvv:.1f}%" if cvv > 0 else "—"
        client_rows.append(
            [r["Client"], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}", f"${r['Conversion Value (USD)']:,.2f}", cos_str]
        )
    by_client_table = (
        _tab(client_rows, ["Client", "Cost (USD)", "Conversions", "Conversion Value", "Actual COS %"])
        if client_rows
        else "<tbody><tr><td colspan='5'>No data</td></tr></tbody>"
    )

    # Portfolio one-screen: scatter + heatmap (only when multiple clients)
    scatter_data_js = "{}"
    portfolio_section_html = ""
    use_client_filter = single_client_name is None and df["Client"].nunique() > 1
    if use_client_filter:
        scatter_dict, heatmap_html, _cos_act_port = _portfolio_scatter_and_heatmap(df)
        scatter_data_js = json.dumps(scatter_dict).replace("</", "<\\/") if scatter_dict else "{}"
        scatter_block = ""
        if scatter_dict and scatter_dict.get("datasets"):
            scatter_block = (
                '<p style="margin:0 0 8px 0;font-size:12px;color:#555;">Scatter: <strong>scroll</strong> to zoom in/out · '
                '<strong>drag</strong> to pan · <button type="button" id="scatterZoomReset" '
                'style="cursor:pointer;padding:4px 10px;border-radius:6px;border:1px solid #cbd5e0;background:#fff;font-size:12px;">Reset zoom</button></p>'
                '<div class="chart-wrap" style="max-width:700px;margin-bottom:24px;"><canvas id="chartPortfolioScatter" height="380"></canvas></div>'
            )
        portfolio_section_html = f"""
  <div class="section" id="portfolioOneScreenSection">
    <h2>Portfolio: Efficiency outlier view (all clients on one screen)</h2>
    <p style="margin:0 0 12px 0;color:#555;font-size:13px;"><strong>Scatter (all clients or current view):</strong> each point = one client × channel —
    <strong>X = Cost (USD)</strong>, <strong>Y = Conversion Value (USD)</strong> (revenue attributed, not conversion count).
    Orange line = portfolio average efficiency (conv. value per $ spend); points below = worse than that benchmark.
    <strong>Client dropdown:</strong> switching to one client keeps the same scatter axes (that client&apos;s channels only).
    <strong>Heatmap below:</strong> Cost ÷ Conversion value per client × channel (COS %), not share-based ratios.</p>
    {scatter_block}
    <h3 style="font-size:15px;margin:20px 0 10px 0;">Cost ÷ conversion value (COS %) by client × channel</h3>
    <div id="portfolioHeatmapContent" class="portfolio-heatmap-always">{heatmap_html}</div>
  </div>"""
    else:
        sc_single, hm_single, _ = _portfolio_scatter_and_heatmap(df)
        scatter_data_js = json.dumps(sc_single).replace("</", "<\\/") if sc_single else "{}"
        scatter_block_sc = ""
        if sc_single and sc_single.get("datasets"):
            scatter_block_sc = (
                '<p style="margin:0 0 8px 0;font-size:12px;color:#555;">Scatter: <strong>scroll</strong> to zoom · '
                '<strong>drag</strong> to pan · <button type="button" id="scatterZoomReset" '
                'style="cursor:pointer;padding:4px 10px;border-radius:6px;border:1px solid #cbd5e0;background:#fff;font-size:12px;">Reset zoom</button></p>'
                '<div class="chart-wrap" style="max-width:700px;margin-bottom:24px;"><canvas id="chartPortfolioScatter" height="380"></canvas></div>'
            )
        portfolio_section_html = f"""
  <div class="section" id="portfolioOneScreenSection">
    <h2>COS % heatmap &amp; suggested actions</h2>
    <p style="margin:0 0 12px 0;color:#555;font-size:13px;">Each point = client × channel (<strong>Cost</strong> vs <strong>Conversion value</strong>). Line = average efficiency for this slice. Heatmap: Actual COS % with percentile coloring vs cells with CV≥${HEATMAP_PCT_MIN_CV_USD:.0f} in this report.</p>
    {scatter_block_sc}
    <h3 style="font-size:15px;margin:20px 0 10px 0;">Cost ÷ conversion value (COS %) by channel</h3>
    <div id="portfolioHeatmapContent" class="portfolio-heatmap-always">{hm_single}</div>
  </div>"""

    # Client dropdown for wholistic report (multiple clients)
    filter_bar_html = ""
    filter_data_script = ""
    if use_client_filter:
        client_list = ["All"] + sorted(df["Client"].dropna().unique().tolist())
        filter_payload: Dict[str, Any] = {"clients": client_list}
        for c in client_list:
            filter_payload[c] = _build_one_view_payload(
                df, None if c == "All" else c, df_ad_type, df_asset_group, df_asset_level
            )
        filter_data_script = json.dumps(filter_payload).replace("</", "<\\/")
        opts = "".join(f'<option value="{html_module.escape(c)}">{html_module.escape(c)}</option>' for c in client_list)
        filter_bar_html = (
            '<div class="filter-bar" style="margin-bottom:20px;display:flex;align-items:center;gap:10px;">'
            '<label for="clientFilter" style="font-weight:600;">View:</label>'
            f'<select id="clientFilter" style="padding:8px 12px;font-size:14px;min-width:200px;">{opts}</select>'
            '</div>'
        )

    # Channel breakdown table (with Actual COS %)
    ch_rows = []
    for _, r in agg_ch.iterrows():
        cos_val = r.get("Actual COS (%)")
        cos_str = f"{cos_val:.1f}%" if cos_val is not None and pd.notna(cos_val) else "—"
        ch_rows.append([r["Channel"], f"${r['Cost (USD)']:,.2f}", f"{r['Cost Share (%)']:.1f}%", f"{r['Conversions']:,.2f}", f"${r['Conversion Value (USD)']:,.2f}", cos_str])
    channel_table = _tab(ch_rows, ["Channel", "Cost (USD)", "Share", "Conversions", "Conversion Value", "Actual COS %"])

    # Top campaigns (COS = cost / conversion value across channels for that campaign)
    agg_camp = (
        df.groupby(["Client", "Campaign Name"], as_index=False)
        .agg({"Cost (USD)": "sum", "Conversions": "sum", "Conversion Value (USD)": "sum"})
        .sort_values("Cost (USD)", ascending=False)
        .head(20)
    )
    camp_rows = []
    for _, r in agg_camp.iterrows():
        cvv = float(r["Conversion Value (USD)"] or 0)
        cst = float(r["Cost (USD)"] or 0)
        cos_pct = (100.0 * cst / cvv) if cvv > 0 else None
        cos_str = f"{cos_pct:.1f}%" if cos_pct is not None else "—"
        camp_rows.append(
            [
                r["Client"],
                (r["Campaign Name"] or "")[:42],
                f"${cst:,.2f}",
                f"{r['Conversions']:,.2f}",
                f"${cvv:,.2f}",
                cos_str,
            ]
        )
    camp_table = (
        _tab(camp_rows, ["Client", "Campaign", "Cost (USD)", "Conversions", "Conv. Value", "Actual COS %"])
        if camp_rows
        else "<tbody><tr><td colspan='6'>No data</td></tr></tbody>"
    )

    # Search channel: Product ads vs Non-product ads (initial for report, with Actual COS %)
    search_decomp_rows, _ = _search_decomposition_agg(df_ad_type, single_client_name)
    search_decomposition_html_initial = ""
    if search_decomp_rows:
        _trs_parts = []
        for (label, cost, conv, cv, share) in search_decomp_rows:
            cos_pct = (100.0 * cost / cv) if cv and cv > 0 else None
            cos_str = f"{cos_pct:.1f}%" if cos_pct is not None else "—"
            _trs_parts.append(
                f"<tr><td>{html_module.escape(label)}</td><td>${cost:,.2f}</td><td>{share:.1f}%</td><td>{conv:,.2f}</td><td>${cv:,.2f}</td><td>{cos_str}</td></tr>"
            )
        _trs = "".join(_trs_parts)
        search_decomposition_html_initial = f"<table class='data-table'><thead><tr><th>Type</th><th>Cost (USD)</th><th>Share of Search</th><th>Conversions</th><th>Conversion Value</th><th>Actual COS %</th></tr></thead><tbody>{_trs}</tbody></table>"
    else:
        search_decomposition_html_initial = "<p>No Search channel data with ad-type segment, or no Search spend in range.</p>"

    # Ad type by client (simplified: first client's summary if single, else top 5 clients)
    ad_type_html = ""
    if df_ad_type is not None and not df_ad_type.empty and "Ad Using Video" in df_ad_type.columns and "Ad Using Product Data" in df_ad_type.columns:
        def _at_label(row: pd.Series) -> str:
            try:
                p = row.get("Ad Using Product Data") if hasattr(row, "get") else (row["Ad Using Product Data"] if "Ad Using Product Data" in row.index else None)
                v = row.get("Ad Using Video") if hasattr(row, "get") else (row["Ad Using Video"] if "Ad Using Video" in row.index else None)
                if p is True or (isinstance(p, str) and p.upper() == "TRUE"):
                    return "Product data (Shopping)"
                if v is True or (isinstance(v, str) and v.upper() == "TRUE"):
                    return "Video"
            except Exception:
                pass
            return "Other"
        df_at = df_ad_type.copy()
        df_at["Ad Type"] = df_at.apply(_at_label, axis=1)
        at_clients = df_at["Client"].dropna().unique()[:10]
        for cl in at_clients:
            sub = df_at[df_at["Client"] == cl]
            at_agg = sub.groupby(["Channel", "Ad Type"], as_index=False)["Cost (USD)"].sum()
            at_agg = at_agg.sort_values("Cost (USD)", ascending=False)
            rows = [[r["Channel"], r["Ad Type"], f"${r['Cost (USD)']:,.2f}"] for _, r in at_agg.head(15).iterrows()]
            ad_type_html += f"<div class='client-block'><h4>{html_module.escape(str(cl))}</h4><table class='data-table'>" + _tab(rows, ["Channel", "Ad Type", "Cost (USD)"]) + "</table></div>"

    # Asset group by client (top 10 per client)
    ag_html = ""
    if df_asset_group is not None and not df_asset_group.empty:
        agg_ag = df_asset_group.groupby(["Client", "Campaign Name", "Asset Group Name"], as_index=False).agg({"Cost (USD)": "sum", "Conversions": "sum"})
        agg_ag = agg_ag.sort_values(["Client", "Cost (USD)"], ascending=[True, False])
        for cl in agg_ag["Client"].unique()[:10]:
            sub = agg_ag[agg_ag["Client"] == cl].head(10)
            rows = [[(r["Campaign Name"] or "")[:35], (r["Asset Group Name"] or "")[:40], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}"] for _, r in sub.iterrows()]
            ag_html += f"<div class='client-block'><h4>{html_module.escape(str(cl))}</h4><table class='data-table'>" + _tab(rows, ["Campaign", "Asset Group", "Cost (USD)", "Conversions"]) + "</table></div>"

    # Asset level by client (top 5 assets per client)
    al_html = ""
    if df_asset_level is not None and not df_asset_level.empty:
        agg_al = df_asset_level.groupby(["Client", "Field Type", "Asset ID", "Asset Group Name"], as_index=False).agg({"Cost (USD)": "sum", "Conversions": "sum"})
        agg_al = agg_al.sort_values(["Client", "Cost (USD)"], ascending=[True, False])
        for cl in agg_al["Client"].unique()[:10]:
            sub = agg_al[agg_al["Client"] == cl].head(8)
            rows = [[r["Field Type"], r["Asset ID"], (r["Asset Group Name"] or "")[:30], f"${r['Cost (USD)']:,.2f}", f"{r['Conversions']:,.2f}"] for _, r in sub.iterrows()]
            al_html += f"<div class='client-block'><h4>{html_module.escape(str(cl))}</h4><table class='data-table'>" + _tab(rows, ["Field Type", "Asset ID", "Asset Group", "Cost (USD)", "Conversions"]) + "</table></div>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/hammerjs@2.0.8/hammer.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-zoom@2.2.0/dist/chartjs-plugin-zoom.min.js"></script>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 24px; background: #f0f4f8; color: #1a1a1a; }}
  .container {{ max-width: 1100px; margin: 0 auto; }}
  h1 {{ margin: 0 0 8px 0; font-size: 24px; }}
  .meta {{ color: #555; font-size: 14px; margin-bottom: 24px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 24px; }}
  .card {{ background: #fff; border-radius: 10px; padding: 20px; box-shadow: 0 2px 8px rgba(0,0,0,.08); min-width: 140px; }}
  .card h3 {{ margin: 0 0 6px 0; font-size: 12px; color: #666; text-transform: uppercase; letter-spacing: .5px; }}
  .card .value {{ font-size: 22px; font-weight: 600; color: #1a365d; }}
  .section {{ background: #fff; border-radius: 10px; padding: 24px; margin-bottom: 24px; box-shadow: 0 2px 8px rgba(0,0,0,.08); }}
  .section h2 {{ margin: 0 0 16px 0; font-size: 18px; border-bottom: 1px solid #e2e8f0; padding-bottom: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #e2e8f0; }}
  th {{ background: #f7fafc; color: #4a5568; font-weight: 600; }}
  .client-block {{ margin-bottom: 20px; }}
  .client-block h4 {{ margin: 0 0 8px 0; font-size: 15px; color: #2d3748; }}
  .check-ok {{ background: #f0fff4; border-left: 4px solid #38a169; padding: 14px; border-radius: 6px; margin-bottom: 24px; }}
  .check-warn {{ background: #fffaf0; border-left: 4px solid #dd6b20; padding: 14px; border-radius: 6px; margin-bottom: 24px; }}
  .chart-wrap {{ max-width: 500px; margin: 0 auto 24px; }}
  details.report-table-fold {{ margin-top: 14px; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; background: #fafafa; }}
  details.report-table-fold summary {{ cursor: pointer; padding: 12px 16px; font-weight: 600; font-size: 14px; color: #2d3748; background: #edf2f7; user-select: none; list-style: none; }}
  details.report-table-fold summary::-webkit-details-marker {{ display: none; }}
  details.report-table-fold summary::before {{ content: '▶ '; display: inline-block; transition: transform 0.15s; font-size: 10px; opacity: 0.8; }}
  details.report-table-fold[open] summary::before {{ transform: rotate(90deg); }}
  details.report-table-fold .table-fold-inner {{ padding: 14px 16px; background: #fff; overflow-x: auto; }}
  details.pmax-cos-actions {{ margin: 0; }}
  details.pmax-cos-actions summary {{
    cursor: pointer; font-size: 12px; font-weight: 600; color: #2b6cb0; list-style: none; user-select: none; padding: 4px 0;
  }}
  details.pmax-cos-actions summary::-webkit-details-marker {{ display: none; }}
  details.pmax-cos-actions summary::before {{
    content: '▶ '; display: inline-block; transition: transform 0.15s; font-size: 9px; opacity: 0.85; margin-right: 2px;
  }}
  details.pmax-cos-actions[open] summary::before {{ transform: rotate(90deg); }}
  details.pmax-cos-actions[open] summary {{ color: #2c5282; }}
</style>
</head>
<body>
<div class="container">
  <h1>{title}</h1>
  <p class="meta">Generated: {gen} · Data: Google Ads API v23 (PMax channel reporting, dates &ge; 2025-06-01){' · ' + html_module.escape(date_range) if date_range else ''}</p>

  {filter_bar_html}

  <div class="cards" id="cardsContainer">
    <div class="card"><h3>Cost (USD)</h3><div class="value">${total_cost:,.2f}</div></div>
    <div class="card"><h3>Conversions</h3><div class="value">{total_conv:,.2f}</div></div>
    <div class="card"><h3>Conversion Value</h3><div class="value">${total_cv:,.2f}</div></div>
    <div class="card"><h3>Impressions</h3><div class="value">{total_imp:,}</div></div>
    <div class="card"><h3>Clicks</h3><div class="value">{total_clicks:,}</div></div>
  </div>

  <div id="checkDiv" class="{'check-ok' if flag_ok else 'check-warn'}">
    <strong>Display / YouTube check:</strong> {'No flag — spend not heavily disproportionate to conversions.' if flag_ok else '; '.join(html_module.escape(f) for f in flags)}
  </div>

  {portfolio_section_html}

  <div class="section">
    <h2>Channel breakdown</h2>
    <p style="margin:0 0 12px 0;color:#555;font-size:13px;">Single view: Cost, Conversion Value, and Actual COS % by channel. Actual COS = Cost ÷ Conversion Value (%).</p>
    <div class="chart-wrap" style="max-width:700px;"><canvas id="chartChannelCombo" height="320"></canvas></div>
    <details class="report-table-fold">
      <summary>Channel breakdown — data table (click to expand)</summary>
      <div class="table-fold-inner" id="channelTableWrap"><table class="data-table">{channel_table}</table></div>
    </details>
  </div>

  <div class="section" id="searchDecompositionSection">
    <h2>Search channel: Product ads vs Non-product ads</h2>
    <details class="report-table-fold">
      <summary>Search product vs non-product — data table (click to expand)</summary>
      <div class="table-fold-inner" id="searchDecompositionContent">{search_decomposition_html_initial}</div>
    </details>
  </div>

  <div class="section" id="byClientSection">
    <h2>By client</h2>
    <details class="report-table-fold">
      <summary>By client — data table (click to expand)</summary>
      <div class="table-fold-inner" id="byClientTableInner"><table class="data-table">{by_client_table}</table></div>
    </details>
  </div>

  <div class="section" id="campSection">
    <h2>Top 20 PMax campaigns by cost</h2>
    <details class="report-table-fold">
      <summary>Top 20 campaigns — data table (click to expand)</summary>
      <div class="table-fold-inner" id="campTableInner"><table class="data-table">{camp_table}</table></div>
    </details>
  </div>

  {f'<div class="section" id="adTypeSection"><h2>By channel and ad type (Video vs Product Data)</h2><details class="report-table-fold"><summary>Ad type tables by client (click to expand)</summary><div class="table-fold-inner" id="adTypeContent">{ad_type_html}</div></details></div>' if ad_type_html else ''}

  {f'<div class="section" id="agSection"><h2>Asset group level (top per client)</h2><details class="report-table-fold"><summary>Asset group tables (click to expand)</summary><div class="table-fold-inner" id="agContent">{ag_html}</div></details></div>' if ag_html else ''}

  {f'<div class="section" id="alSection"><h2>Asset level (top per client)</h2><details class="report-table-fold"><summary>Asset-level tables (click to expand)</summary><div class="table-fold-inner" id="alContent">{al_html}</div></details></div>' if al_html else ''}

</div>
<script type="application/json" id="portfolioScatterData">{scatter_data_js}</script>
<script type="application/json" id="filterDataPayload">{filter_data_script}</script>
<script>
  if (typeof ChartZoom !== 'undefined' && typeof Chart !== 'undefined') {{
    try {{ Chart.register(ChartZoom); }} catch (e) {{}}
  }}
  var d = {chart_data_js};
  var ctxCombo = document.getElementById('chartChannelCombo').getContext('2d');
  var costArr = d.costValues || d.values || [];
  var cvArr = d.cvValues || [];
  var cosArr = (d.cosValues || []).map(function(x) {{ return x != null ? x : null; }});
  var chartChannelCombo = new Chart(ctxCombo, {{
    type: 'bar',
    data: {{
      labels: d.labels || [],
      datasets: [
        {{ label: 'Cost (USD)', data: costArr, backgroundColor: 'rgba(26,54,93,0.7)', xAxisID: 'x' }},
        {{ label: 'Conversion Value (USD)', data: cvArr, backgroundColor: 'rgba(56,161,105,0.6)', xAxisID: 'x' }},
        {{ label: 'Actual COS %', data: cosArr, type: 'line', borderColor: 'rgba(221,107,32,1)', backgroundColor: 'rgba(221,107,32,0.1)', fill: false, tension: 0.2, pointRadius: 4, xAxisID: 'x1' }}
      ]
    }},
    options: {{
      indexAxis: 'y',
      responsive: true,
      plugins: {{ legend: {{ display: true, position: 'top' }} }},
      scales: {{
        x: {{ beginAtZero: true, position: 'bottom', title: {{ display: true, text: 'USD' }} }},
        x1: {{ type: 'linear', position: 'top', min: 0, title: {{ display: true, text: 'Actual COS %' }}, grid: {{ drawOnChartArea: false }} }},
        y: {{ title: {{ display: false }} }}
      }}
    }}
  }});
  var chartPortfolioScatterInst = null;
  function renderPortfolioScatter(psData) {{
    var el = document.getElementById('chartPortfolioScatter');
    if (!el) return;
    if (chartPortfolioScatterInst) {{ chartPortfolioScatterInst.destroy(); chartPortfolioScatterInst = null; }}
    if (!psData || !psData.datasets || psData.datasets.length === 0) return;
    var maxCost = psData.maxCost || 1000;
    var k = psData.portfolioK || 0;
    var refLineData = [{{ x: 0, y: 0 }}, {{ x: maxCost, y: k * maxCost }}];
    var scatterDatasets = psData.datasets.map(function(ds) {{
      return {{ label: ds.label, data: ds.data.map(function(p) {{ return {{ x: p.x, y: p.y, client: p.client, channel: p.channel }}; }}), backgroundColor: ds.backgroundColor, pointRadius: ds.pointRadius || 6 }};
    }});
    scatterDatasets.push({{ label: 'Avg line (below = worse)', data: refLineData, type: 'line', borderColor: 'rgba(221,107,32,0.9)', borderWidth: 2, fill: false, pointRadius: 0, pointHoverRadius: 0 }});
    chartPortfolioScatterInst = new Chart(el.getContext('2d'), {{
      type: 'scatter',
      data: {{ datasets: scatterDatasets }},
      options: {{
        responsive: true,
        plugins: {{
          legend: {{ display: true, position: 'top' }},
          zoom: {{
            pan: {{ enabled: true, mode: 'xy' }},
            zoom: {{
              wheel: {{ enabled: true }},
              pinch: {{ enabled: true }},
              mode: 'xy',
            }},
          }},
          tooltip: {{ callbacks: {{ label: function(ctx) {{ var p = ctx.raw; if (!p || p.x == null) return ctx.dataset.label || ''; return (p.client ? p.client + ' · ' + p.channel : ctx.dataset.label) + ': Cost $' + Number(p.x).toLocaleString('en-US', {{maximumFractionDigits:0}}) + ' · Conversion value $' + Number(p.y).toLocaleString('en-US', {{maximumFractionDigits:0}}); }} }} }}
        }},
        scales: {{ x: {{ title: {{ display: true, text: 'Cost (USD)' }}, beginAtZero: true }}, y: {{ title: {{ display: true, text: 'Conversion Value (USD)' }}, beginAtZero: true }} }}
      }}
    }});
    var resetScatterZoom = document.getElementById('scatterZoomReset');
    if (resetScatterZoom) {{
      resetScatterZoom.onclick = function() {{
        if (chartPortfolioScatterInst && typeof chartPortfolioScatterInst.resetZoom === 'function')
          chartPortfolioScatterInst.resetZoom('xy');
      }};
    }}
  }}
  var portfolioScatterPayload = document.getElementById('portfolioScatterData');
  if (portfolioScatterPayload) {{ var psData = JSON.parse(portfolioScatterPayload.textContent); renderPortfolioScatter(psData); }}

  var elFilter = document.getElementById('clientFilter');
  if (elFilter && document.getElementById('filterDataPayload')) {{
    var filterData = JSON.parse(document.getElementById('filterDataPayload').textContent);
    function applyClientFilter(key) {{
      var v = filterData[key];
      if (!v) return;
      var t = v.totals;
      document.getElementById('cardsContainer').innerHTML =
        '<div class="card"><h3>Cost (USD)</h3><div class="value">$' + (t.cost || 0).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }}) + '</div></div>' +
        '<div class="card"><h3>Conversions</h3><div class="value">' + (t.conv || 0).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }}) + '</div></div>' +
        '<div class="card"><h3>Conversion Value</h3><div class="value">$' + (t.cv || 0).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }}) + '</div></div>' +
        '<div class="card"><h3>Impressions</h3><div class="value">' + (t.imp || 0).toLocaleString() + '</div></div>' +
        '<div class="card"><h3>Clicks</h3><div class="value">' + (t.clicks || 0).toLocaleString() + '</div></div>';
      var checkEl = document.getElementById('checkDiv');
      checkEl.className = (v.flags && v.flags.length) ? 'check-warn' : 'check-ok';
      function esc(s) {{ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }}
      var flagText = (v.flags && v.flags.length) ? v.flags.map(esc).join('; ') : 'No flag — spend not heavily disproportionate to conversions.';
      checkEl.innerHTML = '<strong>Display / YouTube check:</strong> ' + flagText;
      var ch = v.channel || {{}};
      chartChannelCombo.data.labels = ch.labels || [];
      if (chartChannelCombo.data.datasets[0]) chartChannelCombo.data.datasets[0].data = ch.costValues || ch.values || [];
      if (chartChannelCombo.data.datasets[1]) chartChannelCombo.data.datasets[1].data = ch.cvValues || [];
      if (chartChannelCombo.data.datasets[2]) chartChannelCombo.data.datasets[2].data = (ch.cosValues || []).map(function(x) {{ return x != null ? x : null; }});
      chartChannelCombo.update();
      var chWrap = document.getElementById('channelTableWrap');
      if (chWrap) chWrap.innerHTML = '<table class="data-table">' + (v.channelTable || '') + '</table>';
      var heatmapDiv = document.getElementById('portfolioHeatmapContent');
      if (heatmapDiv && v.heatmapHtml !== undefined) heatmapDiv.innerHTML = v.heatmapHtml || '';
      if (typeof renderPortfolioScatter === 'function' && v.scatterData) renderPortfolioScatter(v.scatterData);
      var byClientInner = document.getElementById('byClientTableInner');
      if (byClientInner) byClientInner.innerHTML = '<table class="data-table">' + (v.byClientTable || '') + '</table>';
      var searchDecomp = document.getElementById('searchDecompositionContent');
      if (searchDecomp) searchDecomp.innerHTML = v.searchDecompositionHtml || '<p>No data</p>';
      var campInner = document.getElementById('campTableInner');
      if (campInner) campInner.innerHTML = '<table class="data-table">' + (v.campTable || '') + '</table>';
      var adTypeContent = document.getElementById('adTypeContent');
      if (adTypeContent) adTypeContent.innerHTML = v.adTypeHtml || '';
      var agContent = document.getElementById('agContent');
      if (agContent) agContent.innerHTML = v.agHtml || '';
      var alContent = document.getElementById('alContent');
      if (alContent) alContent.innerHTML = v.alHtml || '';
    }}
    elFilter.addEventListener('change', function() {{ applyClientFilter(this.value); }});
  }}
</script>
</body>
</html>"""


def main() -> None:
    """Run PMax channel fetch and report. Single client or wholistic (all clients)."""
    print("PMax Channel Report")
    print("=" * 60)
    end_date = date.today() - timedelta(days=1)
    start_date = PMAX_CHANNEL_MIN_DATE
    print(f"  Date range: {start_date} to {end_date} (channel data available from 2025-06-01 only)")
    print()

    mode, client_or_id = _parse_args()
    client_filter: Optional[List[str]] = None
    single_label: Optional[str] = None

    if mode is not None:
        if mode == "wholistic":
            client_filter = None
            print("  Mode: Wholistic (all clients)")
        else:
            client_filter = [client_or_id] if client_or_id else None
            single_label = client_or_id
            print(f"  Mode: Single client — {client_or_id}")
    else:
        run_type = _interactive_single_or_wholistic()
        if run_type == "wholistic":
            client_filter = None
            print("  Mode: Wholistic (all clients)")
        else:
            choice = _interactive_client_menu()
            if choice is None:
                print("  No client selected. Exiting.")
                return
            client_filter = [choice]
            single_label = choice
            print(f"  Selected: {choice}")
    print()

    load_pkl: Optional[Path] = _cli_snapshot_load_path()
    if load_pkl is not None and not load_pkl.is_file():
        print(f"  Snapshot not found: {load_pkl}")
        sys.exit(1)
    # Always offer fetch vs load when --load not used (Spyder/Jupyter often report isatty()=False
    # and would skip this menu — %runfile users still get input() working.)
    if load_pkl is None:
        picked = _interactive_fetch_or_load_snapshot()
        if picked is not None:
            load_pkl = picked

    if load_pkl is not None:
        print(f"  Loading snapshot: {load_pkl}")
        bundle = load_pmax_snapshot(load_pkl)
        start_date = date.fromisoformat(bundle["start_date"])
        end_date = date.fromisoformat(bundle["end_date"])
        df_campaign = _bundle_df(bundle, "df_campaign")
        df_ad_type = _bundle_df(bundle, "df_ad_type")
        df_asset_group = _bundle_df(bundle, "df_asset_group")
        df_asset_level = _bundle_df(bundle, "df_asset_level")
        if client_filter is not None and len(client_filter) == 1:
            sel = client_filter[0]
            lab = sel if sel in CLIENT_IDS else next(
                (n for n, v in CLIENT_IDS.items() if str(v).replace("-", "") == str(sel).replace("-", "")),
                sel,
            )
            df_campaign, df_ad_type, df_asset_group, df_asset_level = _pmax_filter_by_client(
                df_campaign, df_ad_type, df_asset_group, df_asset_level, str(lab)
            )
            if df_campaign.empty and df_ad_type.empty:
                print(f"  ⚠️  No rows for client {lab} in this snapshot.")
        print(f"  Loaded: {len(df_campaign):,} campaign-channel rows")
    else:
        config = load_oauth_config()
        access_token = fetch_access_token(config)
        print("  Fetching PMax channel breakdown (campaign + ad type + asset group + asset level)...")
        df_campaign, df_ad_type, df_asset_group, df_asset_level = run_portfolio(
            config, access_token, start_date, end_date, client_filter=client_filter
        )
        print()
        try:
            ts_snap = datetime.now().strftime("%Y%m%d_%H%M%S")
            sp = save_pmax_snapshot(
                df_campaign,
                df_ad_type,
                df_asset_group,
                df_asset_level,
                start_date,
                end_date,
                "wholistic" if client_filter is None else "single",
                single_label,
                ts_snap,
            )
            print(f"  💾 Snapshot saved: {sp}")
        except Exception as ex:
            print(f"  ⚠️  Could not save snapshot: {ex}")

    print()

    report_txt = build_report(
        df_campaign,
        single_client_name=single_label,
        df_ad_type=df_ad_type if not df_ad_type.empty else None,
        df_asset_group=df_asset_group if not df_asset_group.empty else None,
        df_asset_level=df_asset_level if not df_asset_level.empty else None,
    )
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = (single_label or "Portfolio").replace(" ", "_")[:30]
    portfolio_run = client_filter is None
    eda_paths = write_pmax_eda_reports(
        df_campaign,
        df_ad_type,
        df_asset_group,
        df_asset_level,
        start_date,
        end_date,
        timestamp,
        portfolio_run=portfolio_run,
        single_client_name=single_label,
    )
    for ep in eda_paths:
        print(f"  📄 EDA: {ep}")

    out_path = REPORTS_DIR / f"PMax_Channel_Report_{suffix}_{timestamp}.txt"
    out_path.write_text(report_txt, encoding="utf-8")
    print(f"  📄 Report (TXT): {out_path}")

    html_report = build_html_report(
        df_campaign,
        single_client_name=single_label,
        df_ad_type=df_ad_type if not df_ad_type.empty else None,
        df_asset_group=df_asset_group if not df_asset_group.empty else None,
        df_asset_level=df_asset_level if not df_asset_level.empty else None,
        start_date=start_date,
        end_date=end_date,
    )
    html_path = REPORTS_DIR / f"PMax_Channel_Report_{suffix}_{timestamp}.html"
    html_path.write_text(html_report, encoding="utf-8")
    print(f"  📄 Report (HTML): {html_path}")

    if not df_campaign.empty:
        csv_path = REPORTS_DIR / f"PMax_Channel_Data_{suffix}_{timestamp}.csv"
        df_campaign.to_csv(csv_path, index=False, encoding="utf-8")
        print(f"  📄 Data (CSV): {csv_path}")
    if not df_ad_type.empty:
        csv_at = REPORTS_DIR / f"PMax_AdType_Data_{suffix}_{timestamp}.csv"
        df_ad_type.to_csv(csv_at, index=False, encoding="utf-8")
        print(f"  📄 Ad type (CSV): {csv_at}")
    if not df_asset_group.empty:
        csv_ag = REPORTS_DIR / f"PMax_AssetGroup_Data_{suffix}_{timestamp}.csv"
        df_asset_group.to_csv(csv_ag, index=False, encoding="utf-8")
        print(f"  📄 Asset group (CSV): {csv_ag}")
    if not df_asset_level.empty:
        csv_al = REPORTS_DIR / f"PMax_AssetLevel_Data_{suffix}_{timestamp}.csv"
        df_asset_level.to_csv(csv_al, index=False, encoding="utf-8")
        print(f"  📄 Asset level (CSV): {csv_al}")
    print()
    print("  Done.")


if __name__ == "__main__":
    main()
