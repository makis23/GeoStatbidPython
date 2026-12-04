#!/usr/bin/env python3
"""
Mini export: Google Ads search_term_view → CSV (same logic as ngrams.py).

For engineers: documents exactly how the search-terms dataset is pulled.

Requirements:
  pip install requests pyyaml pandas

Setup:
  - Place google-ads.yaml next to this script (or set GOOGLE_ADS_YAML env).
  - customer_id: 10 digits, no dashes (MCC uses login_customer_id in yaml).

Usage:
  python export_search_terms_for_engineer.py 2230355745 --start 2025-01-01 --end 2025-03-17
  python export_search_terms_for_engineer.py 2230355745 --days 90 -o search_terms.csv

  Spyder / %runfile (no CLI args): create export_search_terms_config.json next to this script:
    {"customer_id": "2230355745"}
  Or set env GOOGLE_ADS_CUSTOMER_ID. Defaults to last 30 days unless config sets "days".

Output columns (API → DataFrame):
  Search Term, Campaign Name, Campaign ID, Date,
  Impressions, Clicks, Conversions, Conversion Value (USD), Cost (USD)

Optional --client-name adds: Is_Brand, Ngram_Length, Ngram_Label (same as ngrams pipeline).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import requests
import yaml

# Match ngrams.py
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"
CHUNK_DAYS_SEARCH_TERM = 14

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_YAML = SCRIPT_DIR / "google-ads.yaml"
LOCAL_EXPORT_CONFIG = SCRIPT_DIR / "export_search_terms_config.json"


def _load_local_export_config() -> Dict[str, Any]:
    """Spyder-friendly: customer_id (+ optional days, client_name, output) in JSON next to script."""
    if not LOCAL_EXPORT_CONFIG.exists():
        return {}
    try:
        with open(LOCAL_EXPORT_CONFIG, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_oauth_config() -> Dict[str, str]:
    path = Path(os.environ.get("GOOGLE_ADS_YAML", str(DEFAULT_YAML)))
    if not path.exists():
        raise FileNotFoundError(f"Missing {path} (or set GOOGLE_ADS_YAML)")
    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}
    ads = config.get("ads") or {}
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    client_id = ads.get("client_id") or config.get("client_id")
    client_secret = ads.get("client_secret") or config.get("client_secret")
    if not developer_token:
        raise RuntimeError("google-ads.yaml: missing developer_token")
    if not refresh_token or "NEED_TO_RUN" in refresh_token.upper():
        raise RuntimeError("google-ads.yaml: missing valid refresh_token")
    if not client_id or not client_secret:
        raise RuntimeError("google-ads.yaml: missing client_id or client_secret")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    resp = requests.post(
        TOKEN_URL,
        data={
            "refresh_token": config["refresh_token"],
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _ads_headers(config: Dict[str, str], access_token: str) -> Dict[str, str]:
    h = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        h["login-customer-id"] = str(config["login_customer_id"]).replace("-", "")
    return h


def _ads_search(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    query: str,
    page_token: Optional[str] = None,
) -> Tuple[Optional[requests.Response], Optional[str]]:
    cid = customer_id.replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:search"
    payload: Dict[str, Any] = {"query": query}
    if page_token:
        payload["pageToken"] = page_token
    for attempt in range(6):
        try:
            r = requests.post(
                url,
                json=payload,
                headers=_ads_headers(config, access_token),
                timeout=120,
            )
        except Exception as e:
            if attempt < 5:
                time.sleep(5 + 2 * (2**attempt))
                continue
            return None, str(e)
        if r.status_code in (500, 503) and attempt < 5:
            time.sleep(5 + 2 * (2**attempt))
            continue
        if r.status_code != 200:
            return None, f"HTTP {r.status_code}: {r.text[:800]}"
        return r, None
    return None, "Max retries"


def _parse_micros(v: Any) -> int:
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return int(v)
    if isinstance(v, str) and v.isdigit():
        return int(v)
    return 0


def _parse_float(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except ValueError:
            return 0.0
    return 0.0


def fetch_search_terms(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Same GAQL and row shape as ngrams.fetch_search_terms.
    Chunks by CHUNK_DAYS_SEARCH_TERM to avoid timeouts / row limits.
    """
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=CHUNK_DAYS_SEARCH_TERM), end_date)
        q = f"""
        SELECT
            search_term_view.search_term,
            campaign.name,
            campaign.id,
            segments.date,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM search_term_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
        """
        page_token: Optional[str] = None
        while True:
            resp, err = _ads_search(customer_id, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            data = resp.json()
            for x in data.get("results", []):
                stv = x.get("searchTermView", {}) or x.get("search_term_view", {})
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append(
                    {
                        "Search Term": (stv.get("searchTerm") or stv.get("search_term") or "").strip(),
                        "Campaign Name": camp.get("name", ""),
                        "Campaign ID": camp.get("id", ""),
                        "Date": seg.get("date", ""),
                        "Impressions": int(m.get("impressions", 0) or 0),
                        "Clicks": int(m.get("clicks", 0) or 0),
                        "Conversions": _parse_float(m.get("conversions", 0)),
                        "Conversion Value (USD)": _parse_float(
                            m.get("conversionsValue") or m.get("conversions_value", 0)
                        ),
                        "Cost (USD)": cost_micros / 1_000_000.0,
                    }
                )
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)

    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def add_ngrams_derived(df: pd.DataFrame, client_label: str) -> pd.DataFrame:
    if df.empty or "Search Term" not in df.columns:
        return df
    df = df.copy()
    term_series = df["Search Term"].fillna("").astype(str).str.strip()
    term_lower = term_series.str.lower()
    cl = (client_label or "").strip().lower()
    df["Is_Brand"] = term_lower.str.contains(cl, regex=False) if cl else False
    wc = term_series.str.split().str.len().fillna(0).astype(int)
    df["Ngram_Length"] = wc.clip(lower=1)
    df["Ngram_Label"] = df["Ngram_Length"].astype(str) + "-word"
    return df


def main() -> int:
    p = argparse.ArgumentParser(description="Export search_term_view to CSV (ngrams.py parity).")
    p.add_argument(
        "customer_id",
        nargs="?",
        default=None,
        help="10-digit Google Ads customer ID, or set env GOOGLE_ADS_CUSTOMER_ID",
    )
    p.add_argument("--start", type=str, metavar="DATE", help="Start YYYY-MM-DD (with --end)")
    p.add_argument("--end", type=str, metavar="DATE", help="End YYYY-MM-DD (with --start)")
    p.add_argument(
        "--days",
        type=int,
        metavar="N",
        default=None,
        help="Last N days ending yesterday (default 30 if no date range given)",
    )
    p.add_argument("-o", "--output", default="search_terms_export.csv", help="Output CSV path")
    p.add_argument(
        "--client-name",
        type=str,
        default="",
        help="If set, adds Is_Brand / Ngram_Length / Ngram_Label like ngrams.py",
    )
    args = p.parse_args()
    local_cfg = _load_local_export_config()
    raw_id = (
        args.customer_id
        or os.environ.get("GOOGLE_ADS_CUSTOMER_ID")
        or str(local_cfg.get("customer_id") or "")
    ).strip()
    cid = raw_id.replace("-", "").strip()
    if len(cid) != 10 or not cid.isdigit():
        print(
            f"Missing customer_id. Easiest for Spyder: create\n  {LOCAL_EXPORT_CONFIG}\n"
            'with: {"customer_id": "2230355745"}  (your 10-digit Ads ID, no dashes)\n'
            "Or: python export_search_terms_for_engineer.py 2230355745 --days 30\n"
            "Or: set env GOOGLE_ADS_CUSTOMER_ID\n",
            file=sys.stderr,
        )
        try:
            line = input("Enter customer ID now (10 digits) or press Enter to quit: ").strip()
            cid = line.replace("-", "")
        except EOFError:
            return 1
    if len(cid) != 10 or not cid.isdigit():
        return 1

    if args.start or args.end:
        if args.days is not None:
            p.error("Use either --days or --start/--end, not both")
        if not (args.start and args.end):
            p.error("--start and --end must be used together")
        start = date.fromisoformat(args.start)
        end = date.fromisoformat(args.end)
    else:
        days = args.days
        if days is None and local_cfg.get("days") is not None:
            try:
                days = int(local_cfg["days"])
            except (TypeError, ValueError):
                days = None
        if days is None:
            days = 30
        end = date.today() - timedelta(days=1)
        start = end - timedelta(days=days - 1)

    print(f"Fetching search_term_view: {start} .. {end} (chunks of {CHUNK_DAYS_SEARCH_TERM} days)")
    cfg = load_oauth_config()
    token = fetch_access_token(cfg)
    df, err = fetch_search_terms(cid, cfg, token, start, end)
    if err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    print(f"Rows: {len(df):,}")
    client_name = (args.client_name or str(local_cfg.get("client_name") or "")).strip()
    if client_name:
        df = add_ngrams_derived(df, client_name)
    out = Path(args.output)
    if args.output == "search_terms_export.csv" and local_cfg.get("output"):
        out = Path(str(local_cfg["output"]))
    df.to_csv(out, index=False)
    print(f"Wrote {out.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
