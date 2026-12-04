#!/usr/bin/env python3
"""
EDA for GoalieMonkey, HockeyMonkey (US), HockeyMonkeyCA — SINGLE FILE, NO EXTERNAL DEPS ON PROJECT
=================================================================================================
Self-contained: fetches FRESH data (no cache) from GMC, Google Ads, and GA4; runs EDA; writes
one consolidated TXT. No import from COS_OVERSEND_UNDERSPEND_ANALYZER.

Run: python EDA_ThreeClients_Single.py
Requires: credentials.json, google-ads.yaml, gmc_credentials.json, client_secret_*.json (GA4)
          in the same folder as this script. pip: pandas pyyaml requests google-api-python-client
          google-auth-httplib2 google-auth-oauthlib google-analytics-data
"""

from __future__ import annotations

import json
import os
import pickle
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

try:
    import requests
except ImportError:
    requests = None
try:
    import yaml
except ImportError:
    yaml = None

# Suppress "file_cache is only supported with oauth2client<4.0.0 is it ok?" and similar
import logging
for _n in ("googleapiclient.discovery_cache", "oauth2client", "googleapiclient"):
    logging.getLogger(_n).setLevel(logging.ERROR)

# --- Paths (script's folder = project root) ---
BASE = Path(__file__).resolve().parent
CREDENTIALS_JSON = BASE / "credentials.json"
GOOGLE_ADS_YAML = BASE / "google-ads.yaml"
GMC_CREDENTIALS = BASE / "gmc_credentials.json"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"
GMC_SCOPE = "https://www.googleapis.com/auth/content"

# --- Clients and windows ---
CLIENTS = [
    {"name": "GoalieMonkey", "merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    {"name": "HockeyMonkey", "merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    {"name": "HockeyMonkeyCA", "merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
]
# SIMPLIFIED Google Ads query for these 3 (no network_type, no search impression share metrics)
EDA_ADS_DAYS = 30
EDA_GA4_DAYS = 365


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _log(buf: List[str], s: str) -> None:
    buf.append(s)


def _flatten(d: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        elif isinstance(v, list):
            out[key] = json.dumps(v) if v and isinstance(v[0], dict) else (", ".join(str(x) for x in v) if v else "")
        else:
            out[key] = v
    return out


def _series_stats(ser, name: str) -> List[str]:
    out: List[str] = []
    if ser is None or (hasattr(ser, "empty") and ser.empty):
        out.append(f"      {name}: N/A (missing or empty)")
        return out
    n, u = ser.count(), ser.nunique()
    out.append(f"      {name}: non-null={n:,}, unique={u}")
    if u <= 20 and n > 0:
        s = ser.dropna().astype(str).head(10).tolist()
        out.append(f"         sample: {s[:5]}{'...' if len(s) > 5 else ''}")
    elif n > 0:
        s = ser.dropna().astype(str).head(3).tolist()
        out.append(f"         sample: {s}")
    return out


# ---------------------------------------------------------------------------
# GMC
# ---------------------------------------------------------------------------
def _fetch_gmc(merchant_id: str) -> pd.DataFrame:
    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
    except ImportError:
        return pd.DataFrame()
    if not GMC_CREDENTIALS.exists():
        return pd.DataFrame()
    try:
        creds = service_account.Credentials.from_service_account_file(str(GMC_CREDENTIALS), scopes=[GMC_SCOPE])
        api = build("content", "v2.1", credentials=creds)
        products = []
        req = api.products().list(merchantId=merchant_id)
        _progress("GMC: starting paginated list (first request can take 10–30 s, large catalogs 2–5+ min)...")
        page = 0
        while req:
            try:
                resp = req.execute()
                items = resp.get("resources", [])
                products.extend(items)
                page += 1
                if page == 1 or page % 10 == 0:
                    _progress("GMC: %d products after %d pages" % (len(products), page))
                req = api.products().list_next(req, resp)
            except Exception as e:
                if "resp" in dir(e) and getattr(getattr(e, "resp", None), "status", None) in (500, 503, 429):
                    time.sleep(2)
                    continue
                raise
        if not products:
            return pd.DataFrame()
        return pd.DataFrame([_flatten(p) for p in products])
    except Exception:
        return pd.DataFrame()


# ---------------------------------------------------------------------------
# Google Ads (OAuth + REST, SIMPLIFIED query, no cache)
# ---------------------------------------------------------------------------
def _load_oauth() -> Dict[str, str]:
    """
    Load OAuth configuration from google-ads.yaml (and credentials.json if needed).
    
    Supports two YAML layouts (same as main analyzer):
    - Legacy: refresh_token, developer_token, login_customer_id at top level; client_id/secret from credentials.json.
    - Unified: ads.client_id, ads.client_secret, ads.refresh_token, ads.developer_token, ads.login_customer_id.
      When ads has client_id and client_secret, credentials.json is optional.
    """
    if not GOOGLE_ADS_YAML.exists():
        raise FileNotFoundError(f"Missing google-ads.yaml (expected at: {GOOGLE_ADS_YAML})")
    if not yaml:
        raise RuntimeError("yaml module not available. Install with: pip install pyyaml")
    
    try:
        cfg = yaml.safe_load(GOOGLE_ADS_YAML.read_text())
    except Exception as e:
        raise RuntimeError(f"Failed to parse google-ads.yaml: {e}")
    
    if not cfg:
        raise RuntimeError("google-ads.yaml is empty or invalid")
    
    # Check for unified format (ads section) or legacy format
    ads = cfg.get("ads") or {}
    
    # refresh_token, developer_token, login_customer_id: top-level or ads section
    refresh_token = (cfg.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = cfg.get("developer_token") or ads.get("developer_token")
    login_customer_id = cfg.get("login_customer_id") or ads.get("login_customer_id")
    
    if not developer_token:
        raise RuntimeError("google-ads.yaml is missing developer_token (top-level or under ads).")
    if not refresh_token or "NEED_TO_RUN" in str(refresh_token).upper():
        raise RuntimeError(
            f"google-ads.yaml is missing a valid refresh_token (top-level or under ads).\n"
            f"Current value: '{refresh_token[:50] if refresh_token else 'MISSING'}...' (truncated)"
        )
    
    # client_id, client_secret: from ads section if present, else credentials.json
    if ads.get("client_id") and ads.get("client_secret"):
        # Unified format: credentials in google-ads.yaml
        client_id = ads["client_id"]
        client_secret = ads["client_secret"]
    else:
        # Legacy format: credentials from credentials.json
        if not CREDENTIALS_JSON.exists():
            raise FileNotFoundError(
                f"Missing credentials.json (expected at: {CREDENTIALS_JSON}).\n"
                f"Either provide credentials.json, or use ads.client_id and ads.client_secret in google-ads.yaml."
            )
        try:
            c = json.loads(CREDENTIALS_JSON.read_text())
        except Exception as e:
            raise RuntimeError(f"Failed to parse credentials.json: {e}")
        
        if "installed" not in c:
            raise RuntimeError("credentials.json missing 'installed' section")
        
        client_id = c["installed"].get("client_id")
        client_secret = c["installed"].get("client_secret")
        if not client_id or not client_secret:
            raise RuntimeError("credentials.json missing client_id or client_secret in 'installed' section")
    
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def _get_access_token(cfg: Dict[str, str]) -> str:
    if not requests:
        raise RuntimeError("pip install requests")
    r = requests.post(TOKEN_URL, data={
        "refresh_token": cfg["refresh_token"],
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "grant_type": "refresh_token",
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def _fetch_ads(customer_id: str, cfg: Dict[str, str], tok: str, start: date, end: date) -> pd.DataFrame:
    if not requests:
        return pd.DataFrame()
    cid = str(customer_id).replace("-", "")
    # SIMPLIFIED: no network_type, no search_impression_share, search_rank_lost, search_budget_lost
    q = f"""
        SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type,
               segments.date, segments.device, segments.product_item_id, segments.product_title,
               metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value,
               metrics.ctr, metrics.average_cpc
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start:%Y-%m-%d}' AND '{end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
    """
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {tok}",
        "developer-token": cfg["developer_token"],
        "Content-Type": "application/json",
    }
    if cfg.get("login_customer_id"):
        headers["login-customer-id"] = str(cfg["login_customer_id"]).replace("-", "")
    rows: List[Dict[str, Any]] = []
    for attempt in range(3):
        try:
            _progress("Sending Google Ads searchStream request (blocking, can take 5–15 min for large accounts)...")
            r = requests.post(url, json={"query": q}, headers=headers, timeout=180)
            r.raise_for_status()
            data = r.json()
            for batch in (data if isinstance(data, list) else [data]):
                res = batch.get("results", []) if isinstance(batch, dict) else []
                for x in res:
                    row = {}
                    camp = x.get("campaign") or {}
                    row["Campaign Name"] = camp.get("name", "")
                    row["Campaign Status"] = camp.get("status", "")
                    row["Campaign Type"] = camp.get("advertising_channel_type", "")
                    row["Bidding Strategy"] = camp.get("bidding_strategy_type", "")
                    seg = x.get("segments") or {}
                    row["Date"] = seg.get("date", "")
                    row["Device"] = seg.get("device", "")
                    row["Network Type"] = seg.get("network_type", "")
                    row["Product Item ID"] = seg.get("product_item_id", "")
                    row["Product Title"] = seg.get("product_title", "")
                    m = x.get("metrics") or {}
                    row["Clicks"] = m.get("clicks", 0) or 0
                    row["Impressions"] = m.get("impressions", 0) or 0
                    cost_micros = m.get("cost_micros", 0) or 0
                    row["Cost (USD)"] = cost_micros / 1_000_000 if cost_micros else 0
                    row["Conversions"] = m.get("conversions", 0) or 0
                    cv = m.get("conversions_value", 0) or 0
                    row["Conversion Value (USD)"] = float(cv) if cv else 0
                    row["CTR (%)"] = (m.get("ctr") or 0) * 100
                    acpc = m.get("average_cpc") or {}
                    micros = acpc.get("micros", 0) if isinstance(acpc, dict) else 0
                    row["Avg CPC (USD)"] = micros / 1_000_000 if micros else 0
                    row["Search Impression Share"] = m.get("search_impression_share")
                    row["Search Rank Lost Impression Share"] = m.get("search_rank_lost_impression_share")
                    row["Search Budget Lost Impression Share"] = m.get("search_budget_lost_impression_share")
                    rows.append(row)
            break
        except Exception as e:
            if attempt < 2 and ("503" in str(e) or "500" in str(e) or "429" in str(e) or "timed out" in str(e).lower()):
                time.sleep(2 * (attempt + 1))
                continue
            return pd.DataFrame()
    df = pd.DataFrame(rows)
    if not df.empty and "Product Title" in df.columns:
        df["Product Name"] = df["Product Title"]
    return df


# ---------------------------------------------------------------------------
# GA4 (auth + fetch, no cache)
# ---------------------------------------------------------------------------
def _ga4_client() -> Any:
    """
    Authenticate with GA4 API (same approach as main analyzer).
    
    Tries, in order:
    1. ga4 section in google-ads.yaml (refresh_token, client_id, client_secret) — no browser.
    2. .secrets/python_ga4_token.pickle + client_secret_*.json (browser on first run).
    """
    try:
        from google.analytics.data_v1beta import BetaAnalyticsDataClient
        from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
    except ImportError as e:
        _progress(f"GA4 libraries not available: {e}. Install with: pip install google-analytics-data google-auth-oauthlib")
        return None
    
    SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]
    
    # 1) GA4 from google-ads.yaml (ga4 section) — same as main analyzer
    if GOOGLE_ADS_YAML.exists() and yaml:
        try:
            cfg = yaml.safe_load(GOOGLE_ADS_YAML.read_text()) or {}
            ga4_section = cfg.get("ga4") or {}
            if isinstance(ga4_section, dict) and ga4_section.get("refresh_token") and ga4_section.get("client_id") and ga4_section.get("client_secret"):
                try:
                    creds = Credentials(
                        token=None,
                        refresh_token=ga4_section["refresh_token"],
                        token_uri=TOKEN_URL,
                        client_id=ga4_section["client_id"],
                        client_secret=ga4_section["client_secret"],
                        scopes=SCOPES,
                    )
                    creds.refresh(Request())
                    _progress("GA4: using credentials from google-ads.yaml (ga4 section)")
                    return BetaAnalyticsDataClient(credentials=creds)
                except Exception as e:
                    _progress(f"GA4: ga4 section in YAML failed ({e}), falling back to pickle/client_secret")
        except Exception as e:
            _progress(f"GA4: Failed to read google-ads.yaml ({e}), falling back to pickle/client_secret")
    
    # 2) Pickle + client_secret (browser on first run) — same as main analyzer
    secrets = BASE / ".secrets"
    secrets.mkdir(parents=True, exist_ok=True)
    token_path = secrets / "python_ga4_token.pickle"
    
    candidates = list(BASE.glob("client_secret_*.json")) or ([BASE / "client_secret.json"] if (BASE / "client_secret.json").exists() else [])
    if not candidates:
        _progress(f"GA4: No client_secret_*.json files found in {BASE}. GA4 fetches will be skipped.")
        _progress(f"  To enable GA4: Either add ga4 section to google-ads.yaml, or download OAuth 2.0 client credentials")
        _progress(f"  from Google Cloud Console and save as client_secret_*.json in the script directory.")
        return None
    
    creds = None
    if token_path.exists():
        try:
            with open(token_path, "rb") as f:
                creds = pickle.load(f)
        except Exception as e:
            _progress(f"GA4: Failed to load token from {token_path}: {e}")
    
    if not creds or not getattr(creds, "valid", False):
        if creds and getattr(creds, "expired", False) and getattr(creds, "refresh_token", None):
            try:
                creds.refresh(Request())
            except Exception as e:
                _progress(f"GA4: Token refresh failed ({e}), will re-authenticate")
                creds = None
        
        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(str(candidates[0]), SCOPES)
            _progress("Opening browser for GA4 OAuth. Complete the login in the browser; script continues after.")
            creds = flow.run_local_server(port=0)
        
        try:
            with open(token_path, "wb") as f:
                pickle.dump(creds, f)
        except Exception as e:
            _progress(f"GA4: Failed to save token to {token_path}: {e}")
    
    return BetaAnalyticsDataClient(credentials=creds)


def _fetch_ga4(ga4_id: str, client: Any, start: date, end: date) -> pd.DataFrame:
    if client is None:
        return pd.DataFrame()
    try:
        from google.analytics.data_v1beta.types import DateRange, Dimension, Metric, RunReportRequest
    except ImportError:
        return pd.DataFrame()
    start_s, end_s = start.isoformat(), end.isoformat()
    # 1) itemName
    try:
        req = RunReportRequest(
            property=f"properties/{ga4_id}",
            date_ranges=[DateRange(start_date=start_s, end_date=end_s)],
            dimensions=[Dimension(name="date"), Dimension(name="itemName")],
            metrics=[Metric(name="purchaseRevenue"), Metric(name="itemPurchaseQuantity")],
        )
        resp = client.run_report(req)
    except Exception:
        # 2) itemId
        try:
            req = RunReportRequest(
                property=f"properties/{ga4_id}",
                date_ranges=[DateRange(start_date=start_s, end_date=end_s)],
                dimensions=[Dimension(name="date"), Dimension(name="itemId")],
                metrics=[Metric(name="purchaseRevenue"), Metric(name="itemPurchaseQuantity")],
            )
            resp = client.run_report(req)
        except Exception:
            # 3) date-only purchaseRevenue
            try:
                req = RunReportRequest(
                    property=f"properties/{ga4_id}",
                    date_ranges=[DateRange(start_date=start_s, end_date=end_s)],
                    dimensions=[Dimension(name="date")],
                    metrics=[Metric(name="purchaseRevenue"), Metric(name="eventCount")],
                )
                resp = client.run_report(req)
            except Exception:
                try:
                    req = RunReportRequest(
                        property=f"properties/{ga4_id}",
                        date_ranges=[DateRange(start_date=start_s, end_date=end_s)],
                        dimensions=[Dimension(name="date")],
                        metrics=[Metric(name="totalRevenue"), Metric(name="eventCount")],
                    )
                    resp = client.run_report(req)
                except Exception:
                    return pd.DataFrame()

    dims = [h.name for h in getattr(resp, "dimension_headers", [])]
    mets = [h.name for h in getattr(resp, "metric_headers", [])]
    is_date_only = dims == ["date"]
    rows = []
    for r in getattr(resp, "rows", []) or []:
        d = {}
        for i, dv in enumerate(getattr(r, "dimension_values", []) or []):
            if i < len(dims):
                if dims[i] == "date":
                    d["Date"] = getattr(dv, "value", None) or ""
                elif dims[i] in ("itemName", "itemId"):
                    d["Product Name"] = getattr(dv, "value", None)
        for i, mv in enumerate(getattr(r, "metric_values", []) or []):
            if i < len(mets):
                n = mets[i]
                v = getattr(mv, "value", None)
                if n in ("purchaseRevenue", "totalRevenue"):
                    d["GA4 Revenue"] = float(v) if v else 0.0
                elif n in ("itemPurchaseQuantity", "eventCount"):
                    d["GA4 Purchases"] = int(float(v)) if v else 0
        if is_date_only and "Product Name" not in d:
            d["Product Name"] = None
        if "GA4 Revenue" not in d:
            d["GA4 Revenue"] = 0.0
        if "GA4 Purchases" not in d:
            d["GA4 Purchases"] = 0
        rows.append(d)
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["Date", "Product Name", "GA4 Revenue", "GA4 Purchases"])


# ---------------------------------------------------------------------------
# EDA
# ---------------------------------------------------------------------------
def _eda_gmc(df: Optional[pd.DataFrame], label: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{label}] GMC PRODUCTS")
    _log(lines, "  " + "-" * 60)
    if df is None or (getattr(df, "empty", True) and (not hasattr(df, "columns") or len(getattr(df, "columns", [])) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {len(df):,} rows x {len(df.columns)} cols")
    dc = df.dtypes.astype(str).to_dict()
    _log(lines, "    dtypes (first 20): " + ", ".join([f"{k}={v}" for k, v in list(dc.items())[:20]]) + (" ..." if len(dc) > 20 else ""))
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    for c in ["offerId", "id", "title", "brand", "price.value", "availability"]:
        if c in df.columns:
            for L in _series_stats(df[c], c):
                _log(lines, L)
    nullp = (df.isnull().sum() / len(df) * 100).round(1)
    top = nullp.nlargest(15)
    _log(lines, "    null % (top 15): " + ", ".join([f"{k}={v}%" for k, v in top.items()]))
    kc = [c for c in ["id", "offerId", "title", "brand", "price.value"] if c in df.columns]
    if kc:
        _log(lines, "    sample row (key): " + str(df[kc].iloc[0].to_dict()))
    _log(lines, "")
    return lines


def _eda_ads(df: Optional[pd.DataFrame], label: str, dr: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{label}] GOOGLE ADS (SHOPPING)")
    _log(lines, "  " + "-" * 60)
    _log(lines, f"    requested date range: {dr}")
    if df is None or (getattr(df, "empty", True) and (not hasattr(df, "columns") or len(getattr(df, "columns", [])) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {len(df):,} rows x {len(df.columns)} cols")
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    if "Date" in df.columns:
        d = df["Date"].dropna()
        if len(d) > 0:
            _log(lines, f"    Date: non-null={d.count():,}, unique={d.nunique()}, range≈ {d.astype(str).min()} .. {d.astype(str).max()}")
        else:
            _log(lines, "    Date: all null or empty")
    else:
        _log(lines, "    Date: column missing")
    for c in ["Product Title", "Product Name", "Product Item ID"]:
        if c in df.columns:
            for L in _series_stats(df[c], c):
                _log(lines, L)
    for c in ["Cost (USD)", "Conversion Value (USD)", "Impressions", "Clicks", "Conversions"]:
        if c in df.columns:
            s = df[c]
            tot = float(pd.to_numeric(s, errors="coerce").sum())
            nn = s.notna().sum()
            _log(lines, f"      {c}: sum={tot:,.2f}, non-null={nn:,}")
    if "Cost (USD)" in df.columns and "Conversion Value (USD)" in df.columns:
        _log(lines, f"    >>> Cost sum={pd.to_numeric(df['Cost (USD)'], errors='coerce').sum():,.2f}, Conversion Value sum={pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').sum():,.2f}")
    if "Product Title" in df.columns and len(df) > 0:
        pt = df["Product Title"].fillna("").astype(str).str.strip()
        _log(lines, f"    >>> Product Title: unique={pt.replace('', '{{empty}}').nunique()}, effectively_all_empty={bool((pt == '').all())}")
    _log(lines, "")
    return lines


def _eda_ga4(df: Optional[pd.DataFrame], label: str, dr: str) -> List[str]:
    lines: List[str] = []
    _log(lines, f"  [{label}] GA4")
    _log(lines, "  " + "-" * 60)
    _log(lines, f"    requested date range: {dr}")
    if df is None or (getattr(df, "empty", True) and (not hasattr(df, "columns") or len(getattr(df, "columns", [])) == 0)):
        _log(lines, "    (empty or failed)")
        return lines
    _log(lines, f"    shape: {len(df):,} rows x {len(df.columns)} cols")
    cols = list(df.columns)
    _log(lines, f"    columns ({len(cols)}): " + ", ".join(cols[:25]) + (" ..." if len(cols) > 25 else ""))
    if "Date" in df.columns:
        d = df["Date"].dropna()
        if len(d) > 0:
            _log(lines, f"    Date: non-null={d.count():,}, unique={d.nunique()}, range≈ {str(d.min())} .. {str(d.max())}")
        else:
            _log(lines, "    Date: all null")
    if "Product Name" in df.columns:
        for L in _series_stats(df["Product Name"], "Product Name"):
            _log(lines, L)
        _log(lines, f"    >>> Product Name all-null (date-only): {df['Product Name'].isna().all()}")
    for c in ["GA4 Revenue", "GA4 Purchases"]:
        if c in df.columns:
            tot = float(pd.to_numeric(df[c], errors="coerce").sum())
            _log(lines, f"      {c}: sum={tot:,.2f}")
    _log(lines, "")
    return lines


def _how_to(gmc: Optional[pd.DataFrame], ads: Optional[pd.DataFrame], ga4: Optional[pd.DataFrame], name: str, lines: List[str]) -> None:
    _log(lines, f"  HOW TO WORK WITH [{name}]")
    _log(lines, "  " + "-" * 60)
    gok = gmc is not None and not getattr(gmc, "empty", True)
    _log(lines, "    GMC: title for join=%s, offerId for join=%s" % (
        "OK" if (gok and "title" in gmc.columns and gmc["title"].notna().sum() > 0) else "weak/missing",
        "OK" if (gok and "offerId" in gmc.columns and gmc["offerId"].notna().sum() > 0) else "weak/missing"))
    aok = ads is not None and not getattr(ads, "empty", True)
    a_pt = bool(aok and "Product Title" in ads.columns and (ads["Product Title"].astype(str).str.strip().replace("", pd.NA).dropna()).shape[0] > 0)
    a_pid = bool(aok and "Product Item ID" in ads.columns and (ads["Product Item ID"].astype(str).str.strip().replace("", pd.NA).dropna()).shape[0] > 0)
    a_cost = float(pd.to_numeric(ads["Cost (USD)"], errors="coerce").sum()) if (aok and "Cost (USD)" in ads.columns) else 0.0
    a_cv = float(pd.to_numeric(ads["Conversion Value (USD)"], errors="coerce").sum()) if (aok and "Conversion Value (USD)" in ads.columns) else 0.0
    _log(lines, "    Google Ads: Product Title usable=%s, Product Item ID usable=%s" % ("yes" if a_pt else "NO (empty/single)", "yes" if a_pid else "NO"))
    _log(lines, "               Cost sum=%.2f, Conversion Value sum=%.2f => has_spend=%s" % (a_cost, a_cv, a_cost > 0 or a_cv > 0))
    g4ok = ga4 is not None and not getattr(ga4, "empty", True)
    g4_prod = bool(g4ok and "Product Name" in ga4.columns and ga4["Product Name"].notna().any())
    g4_rev = float(pd.to_numeric(ga4["GA4 Revenue"], errors="coerce").sum()) if (g4ok and "GA4 Revenue" in ga4.columns) else 0.0
    _log(lines, "    GA4: product-level=%s, GA4 Revenue sum=%.2f" % ("yes" if g4_prod else "NO (date-only)", g4_rev))
    _log(lines, "    Join: GMC<>Ads on Product Title (or Product Item ID→offerId if Title empty); GA4 on Date+Product if product-level, else Date-only.")
    _log(lines, "    has_performance_data: (Cost+ConversionValue>0) OR (GA4 Revenue>0).")
    _log(lines, "")


def _progress(msg: str) -> None:
    """Print to stderr so it shows up immediately even when stdout is buffered (e.g. %runfile)."""
    print("[EDA] " + msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    _progress("Starting EDA (GMC, Ads, GA4 for 3 clients). Total time 15–45+ min.")
    _progress("BASE=%s  cwd=%s" % (BASE, os.getcwd()))

    out: List[str] = []
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    _log(out, "=" * 100)
    _log(out, "EDA: GOALIEMONKEY, HOCKEYMONKEY (US), HOCKEYMONKEYCA — GMC, GOOGLE ADS, GA4 (FRESH, NO CACHE) — SINGLE FILE")
    _log(out, "=" * 100)
    _log(out, "Generated: %s" % datetime.now().isoformat())
    _log(out, "Project root: %s" % BASE)
    _log(out, "Google Ads: last %d days | GA4: last %d days" % (EDA_ADS_DAYS, EDA_GA4_DAYS))
    _log(out, "")

    end = date.today()
    ads_start = end - timedelta(days=EDA_ADS_DAYS)
    ga4_start = end - timedelta(days=EDA_GA4_DAYS)
    ads_range = "%s to %s" % (ads_start, end)
    ga4_range = "%s to %s" % (ga4_start, end)

    ga4_cli = None
    _progress("Setting up GA4 client... (first run may open a browser to log in)")
    ga4_cli = None
    try:
        ga4_cli = _ga4_client()
        if ga4_cli:
            _progress("GA4 client ready.")
        else:
            _progress("GA4 client not available - check for client_secret_*.json files")
            _log(out, "GA4: Client not available (missing client_secret_*.json or authentication failed). GA4 fetches skipped.")
    except Exception as e:
        _log(out, "GA4 auth failed: %s. GA4 fetches skipped." % e)
        _progress("GA4 auth failed: %s" % e)
        _log(out, "")

    oauth_cfg = None
    tok = None
    _progress("Loading OAuth (credentials.json + google-ads.yaml) for Google Ads...")
    oauth_cfg = None
    tok = None
    try:
        oauth_cfg = _load_oauth()
        tok = _get_access_token(oauth_cfg)
        _progress("Google Ads OAuth ready.")
    except FileNotFoundError as e:
        _log(out, "OAuth/Google Ads config failed: %s. Ads fetches will fail." % e)
        _progress("OAuth failed: %s" % e)
        _progress("  Required files: credentials.json and google-ads.yaml in script directory")
        _log(out, "")
    except RuntimeError as e:
        _log(out, "OAuth/Google Ads config failed: %s. Ads fetches will fail." % e)
        _progress("OAuth failed: %s" % e)
        _log(out, "")
    except Exception as e:
        _log(out, "OAuth/Google Ads config failed: %s. Ads fetches will fail." % e)
        _progress("OAuth failed: %s" % e)
        _log(out, "")

    for c in CLIENTS:
        name = c["name"]
        _log(out, "=" * 100)
        _log(out, "CLIENT: %s" % name)
        _log(out, "  merchant_id=%s, customer_id=%s, ga4_id=%s" % (c["merchant_id"], c["customer_id"], c["ga4_id"]))
        _log(out, "")

        _progress("[%s] Fetching GMC..." % name)
        gmc = _fetch_gmc(c["merchant_id"])
        if gmc is not None and getattr(gmc, "empty", True):
            gmc = None
        _progress("[%s] GMC done: %s rows." % (name, len(gmc) if gmc is not None and hasattr(gmc, "__len__") else 0))
        out.extend(_eda_gmc(gmc, name))

        ads = pd.DataFrame()
        if oauth_cfg and tok:
            _progress("[%s] Fetching Google Ads (can take 5–15 min for large accounts)..." % name)
            try:
                ads = _fetch_ads(c["customer_id"], oauth_cfg, tok, ads_start, end)
                _progress("[%s] Google Ads done: %s rows." % (name, len(ads)))
            except Exception as e:
                _log(out, "  Google Ads fetch error: %s" % e)
                _progress("[%s] Google Ads error: %s" % (name, e))
        else:
            _progress("[%s] Google Ads skipped (no OAuth)." % name)
        out.extend(_eda_ads(ads, name, ads_range))

        ga4 = None
        if ga4_cli:
            _progress("[%s] Fetching GA4..." % name)
            try:
                ga4 = _fetch_ga4(c["ga4_id"], ga4_cli, ga4_start, end)
                _progress("[%s] GA4 done: %s rows." % (name, len(ga4) if ga4 is not None and hasattr(ga4, "__len__") else 0))
            except Exception as e:
                _log(out, "  GA4 fetch error: %s" % e)
                _progress("[%s] GA4 error: %s" % (name, e))
        else:
            _progress("[%s] GA4 skipped (no client)." % name)
            _log(out, "  [%s] GA4: skipped (no client)" % name)
        out.extend(_eda_ga4(ga4, name, ga4_range))

        _how_to(gmc, ads, ga4, name, out)

    _progress("Writing report...")
    out_dir = BASE / "results" / "COS_Analysis"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ("EDA_ThreeClients_Single_%s.txt" % ts)
    path.write_text("\n".join(out), encoding="utf-8")
    print("EDA report written: %s" % path)


if __name__ == "__main__":
    main()
