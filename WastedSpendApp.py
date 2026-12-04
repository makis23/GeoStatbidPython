"""
WastedSpend App — PRD v3.0 (Feb 2026) aligned dashboard + data pipeline.

MVP (Rules A, B, D):
  Rule A: Zero-conv search term waste (search_term_view; statistical min-clicks; SQR coverage note in UI)
  Rule B: Geo waste outside target countries/states (geographic_view)
  Rule D: Zero-conv Shopping products — statistical min-clicks (same as A); raw pivot total also reported

V1.1 preview (Rule C): Low ROAS keywords — UI labels as non-MVP; official PRD uses 50%% non-brand baseline
(current code uses below-account ROAS until brand split ships).

Date presets: 7 / 30 / 90 / 180 (6 mo.) / 365 days; last 1 day excluded. HTML: MVP totals, drill-down anchors,
CSV download links, CTA (mailto + optional STATBID_CONTACT_EMAIL). Outputs under results/COS_Analysis/Reports.
"""

from __future__ import annotations

import csv
import html
import io
import json
import math
import pickle
import re
import sys
import time
import zipfile
import numbers
from pathlib import Path
from datetime import date, timedelta
from typing import Dict, Optional, Tuple, Any, List, Set

import requests
import pandas as pd
import yaml

# -----------------------------------------------------------------------------
# Paths and constants
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
# Use v23 (same as abtestingJ) — v19 was returning 500 for this account
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v23"

# Date presets (days). Last 1 day excluded per PRD (conversion lag). 180 ≈ 6 calendar months.
DATE_PRESETS = (7, 30, 90, 180, 365)
# PRD v3.0 (Feb 2026): MVP scope = Rules A, B, D. Rule C (50% non-brand ROAS) = V1.1.
STATBID_CONTACT_EMAIL = ""  # e.g. "hello@statbid.com" — prefilled as To: in CTA mailto
# Smaller chunks to reduce HTTP 500 from API; limited-field accounts use 14 already.
CHUNK_DAYS_SEARCH_TERM = 14
CHUNK_DAYS_GEO = 7  # geographic_view can be large; small chunks + searchStream to avoid timeout
CHUNK_DAYS_KEYWORD = 14
CHUNK_DAYS_SHOPPING = 30
CHUNK_DAYS_ASSET_GROUP = 14  # PMax asset_group_view-style pulls

REPORTS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
# Bump when dashboard layout or Rule A/D logic changes — shown in HTML so you know you opened the right file.
HTML_REPORT_BUILD = "v11-table-collapsible"

# Wrap data tables in <details> so full grid shows only after click (single + wholistic HTML).
HTML_REPORT_TABLE_FOLD_JS = r"""(function() {
  function foldTables(root) {
    if (!root) return;
    var tables = root.querySelectorAll("table");
    for (var i = 0; i < tables.length; i++) {
      var tbl = tables[i];
      if (tbl.closest(".cta")) continue;
      if (tbl.closest("details.report-table-fold")) continue;
      var parent = tbl.parentNode;
      if (!parent) continue;
      var label = "Show table";
      var p = tbl.previousElementSibling;
      for (var step = 0; p && step < 8; step++) {
        var tag = p.tagName;
        if (tag === "H3" || tag === "H2") {
          var t = p.textContent.replace(/\s+/g, " ").trim();
          if (t.length > 92) t = t.substring(0, 89) + "…";
          label = "Show: " + t;
          break;
        }
        p = p.previousElementSibling;
      }
      var det = document.createElement("details");
      det.className = "report-table-fold";
      var sum = document.createElement("summary");
      sum.textContent = label;
      var wrap = document.createElement("div");
      wrap.className = "report-table-inner";
      parent.insertBefore(det, tbl);
      det.appendChild(sum);
      wrap.appendChild(tbl);
      det.appendChild(wrap);
    }
  }
  foldTables(document.querySelector(".container") || document.body);
})();"""


def _is_na_like(val: Any) -> bool:
    try:
        return bool(pd.isna(val))
    except (TypeError, ValueError):
        return False


def _column_name_skip_decimal_format(col_name: str) -> bool:
    """True for identifier columns that should not be shown as e.g. 12345.00."""
    cl = str(col_name).lower().replace(" ", "_")
    if "customer_id" in cl or cl in ("customerid", "cid") or cl.endswith("_cid"):
        return True
    if "item_id" in cl or "product_item_id" in cl:
        return True
    if "postal" in cl:
        return True
    if cl in ("campaign_id", "ad_group_id", "adgroup_id", "keyword_id"):
        return True
    return False


def _format_report_table_cell(val: Any, col_name: str) -> str:
    """Format a dataframe cell for HTML tables: numeric metrics use 2 decimal places."""
    if _is_na_like(val):
        return ""
    if isinstance(val, str):
        return html.escape(val)
    if isinstance(val, (pd.Timestamp, date)):
        return html.escape(str(val))
    if isinstance(val, timedelta):
        return html.escape(str(val))
    if isinstance(val, bool):
        return html.escape(str(val))
    if _column_name_skip_decimal_format(col_name):
        if isinstance(val, numbers.Integral):
            return html.escape(str(int(val)))
        if isinstance(val, numbers.Real) and not isinstance(val, bool):
            if math.isnan(float(val)):
                return ""
            v = float(val)
            if v.is_integer():
                return html.escape(str(int(v)))
            return html.escape(str(val))
        return html.escape(str(val))
    if isinstance(val, numbers.Integral):
        return html.escape(f"{int(val):.2f}")
    if isinstance(val, numbers.Real) and not isinstance(val, bool):
        if math.isnan(float(val)):
            return ""
        return html.escape(f"{float(val):.2f}")
    return html.escape(str(val))


def _dataframe_numeric_two_decimals(df: pd.DataFrame) -> pd.DataFrame:
    """Copy with numeric columns rounded to 2 decimals (identifier columns unchanged)."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df
    out = df.copy()
    for c in out.columns:
        if _column_name_skip_decimal_format(str(c)):
            continue
        if pd.api.types.is_numeric_dtype(out[c]):
            out[c] = pd.to_numeric(out[c], errors="coerce").astype(float).round(2)
    return out


# Rule A (zero-conversion search terms): data-driven "statistical significance" threshold.
# Definition: "Spend on keywords/search terms with zero conversions." We only count a term as waste
# when it had enough clicks that 0 conversions is unlikely under the account's conversion rate:
# min_clicks = ceil(log(α) / log(1−p)) so P(0 conv | n clicks, p) < α. α = 0.05; if account has no
# conversions (p=0), use fallback min clicks so we don't flag every term.
RULE_A_ALPHA = 0.05
RULE_A_MIN_CLICKS_FALLBACK = 10  # when account CVR is 0 or missing
# Saved extracted data so you can re-run analysis without re-fetching from API
SNAPSHOTS_DIR = BASE_DIR / "data" / "WastedSpend_Snapshots"
SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
# Cache dir and path format aligned with abtestingJ so we can share cache for Rule D
CACHE_DIR = BASE_DIR / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Limited-field accounts (same as COS): use smaller chunks if needed
LIMITED_FIELDS_CUSTOMERS = {"6278923025", "7378211911", "8349021709"}

# All clients: use full list so menu and wholistic show every client (COS has only 5; ALLCLIENTS/others have full set).
def _load_all_client_ids() -> Dict[str, str]:
    """Return name -> customer_id (10-digit, no dashes). Uses full inline list so all clients appear in the menu."""
    # Try ALLCLIENTS first (full CLIENTS_LIST); else use inline full list.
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

DEFAULT_CLIENT_IDS = _load_all_client_ids()

# Target countries per account for Rule B. Extend per client; missing → DEFAULT_TARGET_COUNTRIES.
TARGET_COUNTRIES_BY_CLIENT: Dict[str, List[str]] = {
    "Simply Seattle": ["US"],
    "Microscope": ["US"],
    "Grovemade": ["US"],
    "HockeyMonkey": ["US", "CA"],
    "HockeyMonkey CA": ["CA"],
    "GoalieMonkey": ["US"],
    "Dungarees": ["US"],
}
# Optional: target US states only (2-letter codes). When set, Rule B uses state-level for US; when empty, country-only.
# WA = Washington, OR = Oregon (e.g. Pacific Northwest). Set to [] to treat all US as in-target (no state-level waste).
# Add your own state codes (e.g. ["CA", "NY"]) or leave [] to not restrict by state.
TARGET_STATES_BY_CLIENT: Dict[str, List[str]] = {
    "Simply Seattle": [],  # was ["WA", "OR"]; set to [] for all US, or ["WA","OR"] for Washington + Oregon only
    "Microscope": [],
    "Grovemade": [],
    "HockeyMonkey": [],
    "GoalieMonkey": [],
    "Dungarees": [],
}
# Optional: when state is missing, use postal/zip. List of geo target constant IDs (from Google geotargets CSV)
# that are "in target". Leave empty to not use zip. When both state and zip are missing, row is waste if state logic is on.
TARGET_POSTAL_CRITERION_IDS_BY_CLIENT: Dict[str, List[int]] = {
    "Simply Seattle": [],
    "Microscope": [],
    "Grovemade": [],
}
# Fallback when client not in map
DEFAULT_TARGET_COUNTRIES = ["US"]


def load_oauth_config() -> Dict[str, str]:
    """Load OAuth config from google-ads.yaml (same as COS)."""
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
        raise RuntimeError("google-ads.yaml missing client_id or client_secret (under ads or top-level)")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token using refresh token."""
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


def _ads_post(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    query: str,
    timeout_sec: int = 180,
    max_retries: int = 6,
) -> requests.Response:
    """POST GAQL to searchStream with retries on 500/503."""
    cid = (customer_id or "").replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:searchStream"
    headers = _ads_headers(config, access_token)
    last = None
    for attempt in range(max_retries):
        last = requests.post(url, json={"query": query}, headers=headers, timeout=timeout_sec)
        if last.status_code in (500, 503) and attempt < max_retries - 1:
            wait = 5 + (2 * (2 ** attempt))
            time.sleep(wait)
            continue
        break
    return last


def _ads_search(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    query: str,
    page_token: Optional[str] = None,
    timeout_sec: int = 120,
    max_retries: int = 6,
) -> Tuple[Optional[requests.Response], Optional[str]]:
    """
    POST GAQL to googleAds:search (paginated). Used by scripts that successfully
    pull data (e.g. EXPORT_HOCKEYMONKEY). Returns (response, None) or (None, error_msg).
    """
    cid = (customer_id or "").replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:search"
    headers = _ads_headers(config, access_token)
    payload: Dict[str, Any] = {"query": query}
    if page_token:
        payload["pageToken"] = page_token
    last = None
    last_exc: Optional[str] = None
    for attempt in range(max_retries):
        try:
            last = requests.post(url, json=payload, headers=headers, timeout=timeout_sec)
        except Exception as e:
            last_exc = str(e)
            last = None
            if attempt < max_retries - 1:
                time.sleep(5 + (2 * (2 ** attempt)))
            continue
        if last and last.status_code in (500, 503) and attempt < max_retries - 1:
            time.sleep(5 + (2 * (2 ** attempt)))
            continue
        break
    if last and last.status_code == 200:
        return last, None
    if last:
        return None, f"HTTP {last.status_code}: {last.text[:500]}"
    return None, last_exc or "No response (timeout or connection error)"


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


# -----------------------------------------------------------------------------
# 1. Search terms (Rule A: zero-conversion search term waste)
# -----------------------------------------------------------------------------
def fetch_search_terms(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch search_term_view: search term, campaign, date, metrics.
    Chunked by CHUNK_DAYS_SEARCH_TERM. Returns (df, error_message or None).
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    chunk_days = CHUNK_DAYS_SEARCH_TERM
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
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
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                stv = x.get("searchTermView", {}) or x.get("search_term_view", {})
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Search Term": (stv.get("searchTerm") or stv.get("search_term") or "").strip(),
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


# v23 geographic_view has country_criterion_id (not country_code). Map to ISO country code for Rule B.
COUNTRY_CRITERION_ID_TO_CODE: Dict[int, str] = {
    2840: "US",  # United States
    2124: "CA",  # Canada
    2826: "GB",  # United Kingdom
    2276: "DE",  # Germany
    2250: "FR",  # France
    2036: "AU",  # Australia
    2752: "NL",  # Netherlands
    2380: "IT",  # Italy
    2724: "ES",  # Spain
    2392: "JP",  # Japan
    2158: "CN",  # China
    4840: "MX",  # Mexico
    2076: "BR",  # Brazil
    2104: "IN",  # India
}

# US state geo target criterion ID -> 2-letter state code (for Rule B by-state). Extend from geotargets CSV if needed.
US_STATE_CRITERION_ID_TO_CODE: Dict[int, str] = {
    1013962: "CA",  # California
    1013972: "ID",  # Idaho
    1014042: "WA",  # Washington
    1014043: "OR",  # Oregon
    1013963: "NV",  # Nevada
    1013964: "AZ",  # Arizona
    1013965: "MT",  # Montana
    1013966: "WY",  # Wyoming
    1013967: "UT",  # Utah
    1013968: "CO",  # Colorado
    1013969: "NM",  # New Mexico
    1013970: "TX",  # Texas
    1013971: "OK",  # Oklahoma
    1013973: "KS",  # Kansas
    1013974: "NE",  # Nebraska
    1013975: "SD",  # South Dakota
    1013976: "ND",  # North Dakota
    1013977: "MN",  # Minnesota
    1013978: "IA",  # Iowa
    1013979: "MO",  # Missouri
    1013980: "AR",  # Arkansas
    1013981: "LA",  # Louisiana
    1013982: "MS",  # Mississippi
    1013983: "AL",  # Alabama
    1013984: "TN",  # Tennessee
    1013985: "KY",  # Kentucky
    1013986: "SC",  # South Carolina
    1013987: "NC",  # North Carolina
    1013988: "GA",  # Georgia
    1013989: "FL",  # Florida
    1013990: "IL",  # Illinois
    1013991: "IN",  # Indiana
    1013992: "OH",  # Ohio
    1013993: "MI",  # Michigan
    1013994: "WI",  # Wisconsin
    1013995: "PA",  # Pennsylvania
    1013996: "NY",  # New York
    1013997: "VT",  # Vermont
    1013998: "NH",  # New Hampshire
    1013999: "ME",  # Maine
    1014000: "MA",  # Massachusetts
    1014001: "RI",  # Rhode Island
    1014002: "CT",  # Connecticut
    1014003: "NJ",  # New Jersey
    1014004: "DE",  # Delaware
    1014005: "MD",  # Maryland
    1014006: "DC",  # District of Columbia
    1014007: "VA",  # Virginia
    1014008: "WV",  # West Virginia
    1014009: "AK",  # Alaska
    1014010: "HI",  # Hawaii
    21167: "NY",   # New York (alternate ID)
}

# Geo targets CSV: resolve postal criterion IDs to state via parent chain. Optional.
GEO_TARGETS_URL = "https://developers.google.com/static/google-ads/api/data/geo/geotargets-2026-02-25.csv.zip"
GEO_TARGETS_LOCAL = BASE_DIR / "data" / "geotargets.csv"
_geotargets_cache: Optional[Dict[int, int]] = None  # criterion_id -> parent_id


def _load_geotargets_data() -> Optional[Dict[int, int]]:
    """Load geo targets: criterion_id -> parent_id. Tries local CSV then URL zip. Cached."""
    global _geotargets_cache
    if _geotargets_cache is not None:
        return _geotargets_cache
    # Try local file first
    if GEO_TARGETS_LOCAL.exists():
        try:
            with open(GEO_TARGETS_LOCAL, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                out: Dict[int, int] = {}
                for row in reader:
                    cid = _parse_criteria_id(row.get("Criteria ID") or row.get("criteria_id", ""))
                    pid = _parse_criteria_id(row.get("Parent ID") or row.get("parent_id", ""))
                    if cid and pid and pid != cid:
                        out[cid] = pid
                _geotargets_cache = out
                return _geotargets_cache
        except Exception:
            pass
    # Try download zip from Google
    try:
        r = requests.get(GEO_TARGETS_URL, timeout=60)
        if r.status_code == 200 and r.content:
            with zipfile.ZipFile(io.BytesIO(r.content), "r") as z:
                names = [n for n in z.namelist() if n.endswith(".csv")]
                if names:
                    with z.open(names[0]) as f:
                        text = f.read().decode("utf-8", errors="replace")
                    reader = csv.DictReader(io.StringIO(text))
                    out = {}
                    for row in reader:
                        cid = _parse_criteria_id(row.get("Criteria ID") or row.get("criteria_id", ""))
                        pid = _parse_criteria_id(row.get("Parent ID") or row.get("parent_id", ""))
                        if cid and pid and pid != cid:
                            out[cid] = pid
                    _geotargets_cache = out
                    return _geotargets_cache
    except Exception:
        pass
    return None


def _parse_criteria_id(s: str) -> Optional[int]:
    try:
        return int(str(s).strip()) if s not in (None, "") else None
    except (ValueError, TypeError):
        return None


def _resolve_postal_ids_to_states(
    unique_postal_ids: Set[int],
    id_to_parent: Dict[int, int],
    state_criterion_ids: Set[int],
) -> Dict[int, str]:
    """
    Resolve each postal criterion ID to state code by walking parent chain until we hit a state.
    Uses US_STATE_CRITERION_ID_TO_CODE for state code. Returns postal_id -> state_code (empty if not found).
    """
    state_ids = state_criterion_ids
    result: Dict[int, str] = {}
    for pid in unique_postal_ids:
        current = pid
        seen = set()
        while current and current not in seen:
            seen.add(current)
            if current in state_ids:
                result[pid] = US_STATE_CRITERION_ID_TO_CODE.get(current, "")
                break
            current = id_to_parent.get(current)
        if pid not in result:
            result[pid] = ""
    return result


# -----------------------------------------------------------------------------
# 2. Geographic (Rule B: spend outside target markets)
# -----------------------------------------------------------------------------
def _parse_state_code_from_segment(seg: Dict[str, Any]) -> str:
    """Parse segments.geo_target_state (resource name like geoTargetConstants/1014042) to 2-letter state code."""
    raw = seg.get("geoTargetState") or seg.get("geo_target_state") or ""
    if not raw or not isinstance(raw, str):
        return ""
    # Resource name format: geoTargetConstants/1014042
    if "/" in raw:
        try:
            state_id = int(raw.split("/")[-1].strip())
            return US_STATE_CRITERION_ID_TO_CODE.get(state_id, "")
        except (ValueError, TypeError):
            pass
    return ""


def _parse_postal_criterion_id_from_segment(seg: Dict[str, Any]) -> int:
    """Parse segments.geo_target_postal_code (resource name like geoTargetConstants/12345) to criterion ID. 0 if missing."""
    raw = seg.get("geoTargetPostalCode") or seg.get("geo_target_postal_code") or ""
    if not raw or not isinstance(raw, str) or "/" not in raw:
        return 0
    try:
        return int(raw.split("/")[-1].strip())
    except (ValueError, TypeError):
        return 0


def fetch_geographic(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch geographic_view (v23) with optional state-level segment.
    Uses searchStream with small chunks. If segments.geo_target_state is not supported (400),
    falls back to country-only (no State Code column).
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    chunk_days = CHUNK_DAYS_GEO
    use_state_segment = True
    use_postal_segment = True
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        if use_state_segment:
            sel_postal = ", segments.geo_target_postal_code" if use_postal_segment else ""
            order_postal = ", segments.geo_target_postal_code" if use_postal_segment else ""
            q = f"""
        SELECT
            segments.date,
            geographic_view.country_criterion_id,
            geographic_view.location_type,
            segments.geo_target_state{sel_postal},
            campaign.name,
            campaign.id,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM geographic_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, geographic_view.country_criterion_id, segments.geo_target_state{order_postal}
        """
        else:
            q = f"""
        SELECT
            segments.date,
            geographic_view.country_criterion_id,
            geographic_view.location_type,
            campaign.name,
            campaign.id,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM geographic_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, geographic_view.country_criterion_id
        """
        resp = _ads_post(cid, config, access_token, q, timeout_sec=180)
        if resp.status_code == 400:
            if use_postal_segment and ("postal" in resp.text.lower() or "UNRECOGNIZED" in resp.text.upper()):
                use_postal_segment = False
                continue
            if use_state_segment and ("geo_target_state" in resp.text or "UNRECOGNIZED" in resp.text.upper()):
                use_state_segment = False
                continue
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}: {resp.text[:500]}"
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"JSON parse: {e}"
        for batch in (data if isinstance(data, list) else [data]):
            for x in batch.get("results", []) if isinstance(batch, dict) else []:
                geo = x.get("geographicView", {}) or x.get("geographic_view", {})
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                cid_val = geo.get("countryCriterionId") or geo.get("country_criterion_id")
                try:
                    cid_int = int(cid_val) if cid_val not in (None, "") else 0
                except (TypeError, ValueError):
                    cid_int = 0
                country_code = COUNTRY_CRITERION_ID_TO_CODE.get(cid_int, f"Criterion_{cid_int}" if cid_int else "")
                state_code = _parse_state_code_from_segment(seg) if use_state_segment and country_code == "US" else ""
                postal_cid = _parse_postal_criterion_id_from_segment(seg) if use_postal_segment else 0
                rows.append({
                    "Date": seg.get("date", ""),
                    "Country Code": country_code,
                    "Country Criterion ID": cid_int,
                    "State Code": state_code,
                    "Postal Criterion ID": postal_cid,
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


# -----------------------------------------------------------------------------
# 3. Keywords (Rule C: low ROAS keyword waste — baseline / brand in analysis)
# -----------------------------------------------------------------------------
def fetch_keywords(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch keyword_view: keyword text, match type, campaign, ad group, date, metrics.
    Used for Rule C (ROAS vs account non-brand baseline). Chunked by CHUNK_DAYS_KEYWORD.
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    chunk_days = CHUNK_DAYS_KEYWORD
    if cid in LIMITED_FIELDS_CUSTOMERS:
        chunk_days = 14
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        q = f"""
        SELECT
            ad_group_criterion.keyword.text,
            ad_group_criterion.keyword.match_type,
            campaign.name,
            campaign.id,
            ad_group.name,
            ad_group.id,
            segments.date,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM keyword_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name, ad_group.name
        """
        page_token = None
        while True:
            resp, err = _ads_search(cid, config, access_token, q, page_token=page_token)
            if err:
                return pd.DataFrame(), err
            try:
                data = resp.json()
            except Exception as e:
                return pd.DataFrame(), f"JSON parse: {e}"
            for x in data.get("results", []):
                crit = x.get("adGroupCriterion", {}) or x.get("ad_group_criterion", {})
                kw = crit.get("keyword", {}) if isinstance(crit, dict) else {}
                camp = x.get("campaign", {})
                ag = x.get("adGroup", {}) or x.get("ad_group", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Keyword": (kw.get("text") or "").strip(),
                    "Match Type": kw.get("matchType") or kw.get("match_type", ""),
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Ad Group Name": ag.get("name", ""),
                    "Ad Group ID": ag.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


def fetch_asset_groups(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Performance Max asset groups: daily spend, conv, value. Empty if no PMax or API quirk.
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    chunk_days = CHUNK_DAYS_ASSET_GROUP
    if cid in LIMITED_FIELDS_CUSTOMERS:
        chunk_days = 7
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        q = f"""
        SELECT
            campaign.name,
            campaign.id,
            asset_group.name,
            asset_group.id,
            segments.date,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM asset_group
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name, asset_group.name
        """
        resp = _ads_post(customer_id, config, access_token, q, timeout_sec=240)
        if resp.status_code != 200:
            return pd.DataFrame(), f"asset_group {resp.status_code}: {resp.text[:350]}"
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"asset_group JSON: {e}"
        for batch in (data if isinstance(data, list) else [data]):
            for x in batch.get("results", []) if isinstance(batch, dict) else []:
                camp = x.get("campaign", {}) or {}
                ag = x.get("assetGroup", {}) or x.get("asset_group", {}) or {}
                seg = x.get("segments", {}) or {}
                m = x.get("metrics", {}) or {}
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Asset Group Name": (ag.get("name") or "").strip(),
                    "Asset Group ID": ag.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    return df, None


# -----------------------------------------------------------------------------
# 4. Shopping product (Rule D) — exact same path as abtestingJ (v23, cache, parsing)
# -----------------------------------------------------------------------------
def _shopping_cache_path(client_label: str, customer_id: str, start_date: date, end_date: date) -> Path:
    """Same path as abtestingJ so we share cache."""
    safe = client_label.replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{safe}_googleads_{customer_id}_{start_date}_{end_date}.pkl"


def fetch_shopping_abtesting_style(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    use_cache: bool = True,
    client_label: str = "Unknown",
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Exact same fetch as abtestingJ: v23, searchStream, same query/chunking/retries,
    snake_case parsing. Uses same cache path as abtestingJ. Returns (df, error_msg or None).
    """
    cache_path = _shopping_cache_path(client_label, customer_id, start_date, end_date)
    if use_cache and cache_path.exists():
        try:
            with open(cache_path, "rb") as f:
                df = pickle.load(f)
            if df is not None and isinstance(df, pd.DataFrame) and len(df) > 0:
                if "Product Title" in df.columns:
                    df = df.copy()
                    df["Product Name"] = df["Product Title"].fillna("")
                return df, None
        except Exception as e:
            print(f"       ⚠️  Cache load: {e}")
    cid = customer_id.replace("-", "")
    chunk_days = CHUNK_DAYS_SHOPPING
    if cid in LIMITED_FIELDS_CUSTOMERS:
        chunk_days = 14
    url = f"{GOOGLE_ADS_BASE}/customers/{cid}/googleAds:searchStream"
    headers = _ads_headers(config, access_token)

    # Use simplified query only: v23 returns UNRECOGNIZED_FIELD for search_impression_share / network_type on this view
    def _build_query(c_start: date, c_end: date) -> str:
        return f"""
            SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.campaign_budget,
            segments.date, segments.device, segments.product_item_id, segments.product_title,
            metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.ctr, metrics.average_cpc
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{c_start:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
            ORDER BY segments.date, campaign.name
        """

    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        q = _build_query(d, c_end)
        resp = requests.post(url, json={"query": q}, headers=headers, timeout=180)
        for attempt in range(5):
            if resp.status_code in (500, 503) and attempt < 4:
                time.sleep(2 * (2 ** attempt))
                resp = requests.post(url, json={"query": q}, headers=headers, timeout=180)
                continue
            break
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}: {resp.text[:400]}"
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"JSON: {e}"
        for batch in (data if isinstance(data, list) else [data]):
            for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("cost_micros") or m.get("costMicros"))
                cv = m.get("conversions_value") or m.get("conversionsValue") or 0
                acpc = m.get("average_cpc") or m.get("averageCpc")
                micros = acpc.get("micros", 0) if isinstance(acpc, dict) else _parse_micros(acpc) if isinstance(acpc, (int, float)) else 0
                rows.append({
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Product Item ID": seg.get("product_item_id") or seg.get("productItemId", ""),
                    "Product Title": seg.get("product_title") or seg.get("productTitle", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(cv),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
        d = c_end + timedelta(days=1) if c_end < end_date else end_date + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        df["Product Name"] = df["Product Title"].fillna("") if "Product Title" in df.columns else ""
    if use_cache and not df.empty:
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with open(cache_path, "wb") as f:
                pickle.dump(df, f)
        except Exception:
            pass
    return df, None


def fetch_shopping(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch shopping_performance_view: product_item_id, product_title, campaign, date, metrics.
    Same view as COS; simplified query. Chunked by CHUNK_DAYS_SHOPPING.
    """
    cid = customer_id.replace("-", "")
    chunk_days = CHUNK_DAYS_SHOPPING
    if cid in LIMITED_FIELDS_CUSTOMERS:
        chunk_days = 14
    rows: List[Dict[str, Any]] = []
    d = start_date
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        q = f"""
        SELECT
            campaign.name,
            campaign.id,
            segments.date,
            segments.product_item_id,
            segments.product_title,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
        ORDER BY segments.date, campaign.name
        """
        resp = _ads_post(customer_id, config, access_token, q)
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}: {resp.text[:500]}"
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"JSON parse: {e}"
        batches = data if isinstance(data, list) else [data]
        for batch in batches:
            for x in batch.get("results", []) if isinstance(batch, dict) else []:
                camp = x.get("campaign", {})
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Campaign Name": camp.get("name", ""),
                    "Campaign ID": camp.get("id", ""),
                    "Date": seg.get("date", ""),
                    "Product Item ID": seg.get("productItemId") or seg.get("product_item_id", ""),
                    "Product Title": seg.get("productTitle") or seg.get("product_title", ""),
                    "Impressions": int(m.get("impressions", 0) or 0),
                    "Clicks": int(m.get("clicks", 0) or 0),
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion Value (USD)": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost (USD)": cost_micros / 1_000_000.0,
                })
        d = c_end + timedelta(days=1)
    df = pd.DataFrame(rows)
    if not df.empty:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
        if "Product Title" in df.columns:
            df["Product Name"] = df["Product Title"].fillna("")
    return df, None


# -----------------------------------------------------------------------------
# Daily conversions (for Dungarees attribution correlation)
# -----------------------------------------------------------------------------
def fetch_daily_conversions(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
) -> Tuple[pd.DataFrame, Optional[str]]:
    """
    Fetch account-level daily conversion metrics (by click time) for correlation with
    Dungarees attribution. Returns DataFrame with columns: Date, Conversions, Conversion_Value_USD.
    Uses campaign + segments.date then aggregates by date.
    """
    cid = customer_id.replace("-", "")
    rows: List[Dict[str, Any]] = []
    d = start_date
    chunk_days = 30
    while d <= end_date:
        c_end = min(d + timedelta(days=chunk_days), end_date)
        q = f"""
        SELECT
            segments.date,
            metrics.conversions,
            metrics.conversions_value,
            metrics.cost_micros
        FROM campaign
        WHERE segments.date BETWEEN '{d:%Y-%m-%d}' AND '{c_end:%Y-%m-%d}'
          AND campaign.status = 'ENABLED'
        """
        resp = _ads_post(cid, config, access_token, q, timeout_sec=120)
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}: {resp.text[:500]}"
        try:
            data = resp.json()
        except Exception as e:
            return pd.DataFrame(), f"JSON: {e}"
        batches = data if isinstance(data, list) else [data]
        for batch in batches:
            if not isinstance(batch, dict):
                continue
            for x in batch.get("results", []):
                seg = x.get("segments", {})
                m = x.get("metrics", {})
                dt = seg.get("date", "")
                if not dt:
                    continue
                cost_micros = _parse_micros(m.get("costMicros") or m.get("cost_micros"))
                rows.append({
                    "Date": dt,
                    "Conversions": _parse_float(m.get("conversions", 0)),
                    "Conversion_Value_USD": _parse_float(m.get("conversionsValue") or m.get("conversions_value", 0)),
                    "Cost_USD": cost_micros / 1_000_000.0,
                })
        d = c_end + timedelta(days=1)
    if not rows:
        return pd.DataFrame(), None
    df = pd.DataFrame(rows)
    # Aggregate by date (one row per day)
    daily = df.groupby("Date", as_index=False).agg({
        "Conversions": "sum",
        "Conversion_Value_USD": "sum",
        "Cost_USD": "sum",
    })
    daily["Date"] = pd.to_datetime(daily["Date"], errors="coerce")
    return daily, None


# -----------------------------------------------------------------------------
# Gather all data
# -----------------------------------------------------------------------------
def gather_all_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str = "Unknown",
) -> Dict[str, Any]:
    """
    Fetch reports for Rules A–D plus PMax asset groups (investigation). Returns dict with:
      search_terms_df, geographic_df, keywords_df, shopping_df, asset_groups_df,
      errors per source,
      start_date, end_date, customer_id
    """
    out = {
        "search_terms_df": pd.DataFrame(),
        "geographic_df": pd.DataFrame(),
        "keywords_df": pd.DataFrame(),
        "shopping_df": pd.DataFrame(),
        "asset_groups_df": pd.DataFrame(),
        "errors": {
            "search_terms": None,
            "geographic": None,
            "keywords": None,
            "shopping": None,
            "asset_groups": None,
        },
        "start_date": start_date,
        "end_date": end_date,
        "customer_id": customer_id,
    }
    print("  [1/5] Fetching search_term_view (Rule A)...")
    df_st, err_st = fetch_search_terms(customer_id, config, access_token, start_date, end_date)
    out["search_terms_df"] = df_st
    out["errors"]["search_terms"] = err_st
    if err_st:
        print(f"       ⚠️  Search terms: {err_st}")
    else:
        print(f"       ✅ Search terms: {len(df_st):,} rows")
    print("  [2/5] Fetching geographic_view (Rule B)...")
    df_geo, err_geo = fetch_geographic(customer_id, config, access_token, start_date, end_date)
    out["geographic_df"] = df_geo
    out["errors"]["geographic"] = err_geo
    if err_geo:
        print(f"       ⚠️  Geographic: {err_geo}")
    else:
        print(f"       ✅ Geographic: {len(df_geo):,} rows")
    print("  [3/5] Fetching keyword_view (Rule C)...")
    df_kw, err_kw = fetch_keywords(customer_id, config, access_token, start_date, end_date)
    out["keywords_df"] = df_kw
    out["errors"]["keywords"] = err_kw
    if err_kw:
        print(f"       ⚠️  Keywords: {err_kw}")
    else:
        print(f"       ✅ Keywords: {len(df_kw):,} rows")
    print("  [4/5] Fetching shopping_performance_view (Rule D)...")
    # Exact same path as abtestingJ (v23, searchStream, same cache path)
    df_shop, err_shop = fetch_shopping_abtesting_style(
        customer_id, config, access_token, start_date, end_date,
        use_cache=True, client_label=client_label,
    )
    out["shopping_df"] = df_shop
    out["errors"]["shopping"] = err_shop
    if err_shop:
        print(f"       ⚠️  Shopping: {err_shop}")
    elif not df_shop.empty:
        print(f"       ✅ Shopping: {len(df_shop):,} rows")
    else:
        print(f"       ✅ Shopping: 0 rows")
    print("  [5/5] Fetching asset_group (PMax — campaigns / asset groups below blend)...")
    df_ag, err_ag = fetch_asset_groups(customer_id, config, access_token, start_date, end_date)
    out["asset_groups_df"] = df_ag
    out["errors"]["asset_groups"] = err_ag
    if err_ag:
        print(f"       ⚠️  Asset groups: {err_ag}")
    elif not df_ag.empty:
        print(f"       ✅ Asset groups: {len(df_ag):,} rows (PMax)")
    else:
        print(f"       ✅ Asset groups: 0 rows (no PMax data in range)")
    return out


# -----------------------------------------------------------------------------
# Saved data snapshots (run analysis without re-fetching)
# -----------------------------------------------------------------------------
def save_gathered_data(data: Dict[str, Any], client_label: str) -> Path:
    """
    Save the gathered data dict to a pickle + metadata JSON so analysis can be re-run without re-fetching.
    Returns path to the .pkl file.
    """
    data = dict(data)
    data["client_label"] = client_label
    start_date = data.get("start_date")
    end_date = data.get("end_date")
    if not start_date or not end_date:
        raise ValueError("data must contain start_date and end_date")
    ts = _report_timestamp()
    safe = _safe_client_label(client_label)
    stem = f"WastedSpend_Data_{safe}_{start_date}_{end_date}_{ts}"
    pkl_path = SNAPSHOTS_DIR / f"{stem}.pkl"
    meta_path = SNAPSHOTS_DIR / f"{stem}.json"
    with open(pkl_path, "wb") as f:
        pickle.dump(data, f)
    meta = {
        "client_label": client_label,
        "customer_id": data.get("customer_id", ""),
        "start_date": str(start_date),
        "end_date": str(end_date),
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return pkl_path


def find_latest_snapshot_for_client_date_range(
    client_label: str, start_date: date, end_date: date
) -> Optional[Path]:
    """
    Newest snapshot .pkl for exact client_label + date range (matches first fetch save).
    Used to reuse API data without re-fetching.
    """
    best_mtime: float = 0.0
    best_pkl: Optional[Path] = None
    s0, e0 = str(start_date), str(end_date)
    for meta_path in SNAPSHOTS_DIR.glob("WastedSpend_Data_*.json"):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if meta.get("client_label") != client_label:
                continue
            if str(meta.get("start_date")) != s0 or str(meta.get("end_date")) != e0:
                continue
            pkl_path = meta_path.with_suffix(".pkl")
            if not pkl_path.exists():
                continue
            mtime = meta_path.stat().st_mtime
            if mtime > best_mtime:
                best_mtime = mtime
                best_pkl = pkl_path
        except Exception:
            continue
    return best_pkl


def list_saved_snapshots() -> List[Tuple[Path, str, str, str]]:
    """
    List saved snapshots (newest first). Returns list of (pkl_path, client_label, date_range_str, customer_id).
    """
    result = []
    for meta_path in sorted(SNAPSHOTS_DIR.glob("WastedSpend_Data_*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            pkl_path = meta_path.with_suffix(".pkl")
            if not pkl_path.exists():
                continue
            client = meta.get("client_label", "?")
            start = meta.get("start_date", "?")
            end = meta.get("end_date", "?")
            date_range = f"{start} to {end}"
            cid = meta.get("customer_id", "?")
            result.append((pkl_path, client, date_range, cid))
        except Exception:
            continue
    return result


def load_saved_data(pkl_path: Path) -> Dict[str, Any]:
    """Load a saved data snapshot from a .pkl file. Returns the data dict (includes client_label)."""
    with open(pkl_path, "rb") as f:
        return pickle.load(f)


def _interactive_single_or_wholistic() -> Optional[str]:
    """
    When no args: ask to run single client or wholistic (all clients).
    Returns "single", "wholistic", or None (use single as default).
    """
    print()
    print("  Run:")
    print("    1. Single client (choose client, then fetch or load)")
    print("    2. Wholistic analysis (gather and analyze all clients, then combined report)")
    try:
        choice = input("  Choice [1]: ").strip() or "1"
        if choice == "2":
            return "wholistic"
        return "single"
    except (EOFError, KeyboardInterrupt):
        return "single"


def _interactive_wholistic_data_source() -> bool:
    """Ask whether to reuse per-client snapshots when date range matches. Returns True = reuse when available."""
    print()
    print("  Data source:")
    print("    1. Fetch fresh from Google Ads API for every client")
    print("    2. Reuse saved snapshot per client when it matches this date range (else fetch that client)")
    try:
        c = input("  Choice [1]: ").strip() or "1"
        return c.strip() == "2"
    except (EOFError, KeyboardInterrupt):
        return False


def _client_label_for_customer_id(customer_id: str, fallback_name: str) -> str:
    plain = (customer_id or "").replace("-", "")
    for n, c in DEFAULT_CLIENT_IDS.items():
        if str(c).replace("-", "") == plain:
            return n
    return (fallback_name or "").strip() or customer_id


def _interactive_single_data_source(client_label: str, start_date: date, end_date: date) -> Optional[Path]:
    """
    Returns Path to .pkl to load, or None to fetch fresh.
    Options: fetch / pick any snapshot / auto-use snapshot for this client + date range.
    """
    snapshots = list_saved_snapshots()
    snap_match = find_latest_snapshot_for_client_date_range(client_label, start_date, end_date)
    print()
    print("  Data:")
    print("    1. Fetch new data from Google Ads API (saves snapshot for later)")
    print("    2. Load saved — choose any snapshot from list")
    if snap_match is not None:
        print(f"    3. Use saved data for «{client_label}» + this date range  →  {snap_match.name}")
    else:
        print(f"    3. Use saved data for this client + range  (none yet — run 1 first, or choose 2)")
    try:
        choice = input("  Choice [3]: ").strip() or ("3" if snap_match else "1")
    except (EOFError, KeyboardInterrupt):
        return None
    if choice == "2":
        if not snapshots:
            print("  No snapshots. Fetch new (option 1) first.")
            return None
        print()
        for i, (path, client, date_range, cid) in enumerate(snapshots[:20], start=1):
            print(f"    {i}. {client} · {date_range}  ({path.name})")
        print("    0. Back → fetch new instead")
        try:
            pick = input("  Select [1]: ").strip() or "1"
            idx = int(pick)
            if idx == 0:
                return None
            if 1 <= idx <= len(snapshots):
                return snapshots[idx - 1][0]
        except (ValueError, EOFError, KeyboardInterrupt):
            pass
        return None
    if choice == "3" and snap_match is not None:
        return snap_match
    return None


def _interactive_fetch_or_load() -> Optional[Path]:
    """
    When interactive and no args: ask user to fetch new data or load saved.
    Returns None for 'fetch new', or Path to .pkl for 'load saved'. Exits or returns None on cancel.
    """
    snapshots = list_saved_snapshots()
    print()
    print("  Run on:")
    print("    1. Fetch new data from API (extract and save)")
    print("    2. Load saved data and run analysis (no re-fetch)")
    if not snapshots:
        print("  (No saved data yet. Choose 1 to fetch and save.)")
    try:
        choice = input("  Choice [1]: ").strip() or "1"
        if choice != "2":
            return None
        if not snapshots:
            print("  No saved snapshots found. Fetch new data first (option 1).")
            return None
        print()
        for i, (path, client, date_range, cid) in enumerate(snapshots[:20], start=1):
            print(f"    {i}. {client} · {date_range}  ({path.name})")
        print(f"    0. Back (fetch new instead)")
        pick = input("  Select snapshot [1]: ").strip() or "1"
        idx = int(pick)
        if idx == 0:
            return None
        if 1 <= idx <= len(snapshots):
            return snapshots[idx - 1][0]
        return None
    except (ValueError, EOFError, KeyboardInterrupt):
        return None
    return None


# -----------------------------------------------------------------------------
# EDA report
# -----------------------------------------------------------------------------
def run_eda(data: Dict[str, Any], client_label: str = "Unknown", report_timestamp: Optional[str] = None) -> Path:
    """
    Write EDA report for the gathered data sources. Returns path to report file.
    If report_timestamp is set (e.g. wholistic run id), EDA filename aligns with other outputs from that run.
    """
    ts = report_timestamp or (date.today().strftime("%Y%m%d") + "_" + pd.Timestamp.now().strftime("%H%M%S"))
    safe = _safe_client_label(client_label)
    report_path = REPORTS_DIR / f"WastedSpend_EDA_{safe}_{ts}.txt"
    lines = [
        "=" * 80,
        "WASTED SPEND APP — EXPLORATORY DATA ANALYSIS",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Customer ID: {data.get('customer_id', 'N/A')}",
        f"Client label: {client_label}",
        f"Date range: {data.get('start_date')} to {data.get('end_date')}",
        "",
        "Total wasted spend = Rule A + Rule B + Rule C + Rule D. The same spend can be counted in",
        "more than one rule (overlap); e.g. Search spend can be both zero-conv (A) and low ROAS (C).",
        "",
    ]
    errors = data.get("errors") or {}
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()
    # Search terms (Rule A)
    lines.append("=" * 80)
    lines.append("1. SEARCH TERMS (Rule A — zero-conversion search term waste)")
    lines.append("=" * 80)
    df_st = _ensure_df(data.get("search_terms_df"))
    lines.append(f"   Rows: {len(df_st):,}")
    if errors.get("search_terms"):
        lines.append(f"   Error: {errors['search_terms']}")
    else:
        if not df_st.empty:
            lines.append(f"   Columns: {list(df_st.columns)}")
            if "Cost (USD)" in df_st.columns:
                lines.append(f"   Total cost: ${df_st['Cost (USD)'].sum():,.2f}")
            if "Conversions" in df_st.columns:
                lines.append(f"   Total conversions: {df_st['Conversions'].sum():,.2f}")
            if "Search Term" in df_st.columns:
                lines.append(f"   Unique search terms: {df_st['Search Term'].nunique():,}")
            lines.append("   Note: Search query report coverage may be incomplete (Google may suppress some data).")
            lines.append("   Pivot vs app: Ads Search terms report + pivot (zero conversions) = 'Rule A (raw)' below — matches ~% of spend with no conv on *tracked* terms only.")
            lines.append("   Statistical Rule A (waste $ in summary cards) only counts terms with enough clicks that 0 conv is unlikely (α=0.05); that $ is usually much smaller than raw.")
            total_clicks_eda = pd.to_numeric(df_st["Clicks"], errors="coerce").fillna(0).sum() if "Clicks" in df_st.columns else 0
            conv_col_eda = "Conversions" if "Conversions" in df_st.columns else next((c for c in df_st.columns if "conversion" in c.lower()), None)
            total_conv_eda = pd.to_numeric(df_st[conv_col_eda], errors="coerce").fillna(0).sum() if conv_col_eda else 0
            min_clicks_eda, cvr_eda = _rule_a_min_clicks_from_cvr(total_clicks_eda, total_conv_eda)
            lines.append(f"   Rule A (data-driven): account CVR = {100*cvr_eda:.2f}% → min {min_clicks_eda} clicks for significance (α={RULE_A_ALPHA}); only terms with ≥{min_clicks_eda} clicks and 0 conversions count as waste.")
            rule_a_eda = compute_rule_a_waste(df_st)
            raw_spend = rule_a_eda.get("raw_zero_conv_search_spend")
            raw_pct = rule_a_eda.get("raw_zero_conv_search_pct")
            if raw_spend is not None and raw_pct is not None:
                lines.append(f"   Rule A (raw): ${raw_spend:,.2f} ({raw_pct:.1f}%) of search term spend had zero conversions (no min-clicks filter; matches Ads pivot).")
        else:
            lines.append("   No rows returned (search_term_view may be empty for this account/date range).")
    lines.append("")
    # Geographic (Rule B)
    lines.append("=" * 80)
    lines.append("2. GEOGRAPHIC (Rule B — spend outside target markets)")
    lines.append("=" * 80)
    lines.append("   Note: Rule B = Google Ads geographic_view (where Ads served / spend by country).")
    lines.append("   In abtesting.py, 'State' comes from GA4 region (where conversions happened), not Ads; different source.")
    df_geo = _ensure_df(data.get("geographic_df"))
    lines.append(f"   Rows: {len(df_geo):,}")
    if errors.get("geographic"):
        lines.append(f"   Error: {errors['geographic']}")
    else:
        if not df_geo.empty:
            lines.append(f"   Columns: {list(df_geo.columns)}")
            if "Cost (USD)" in df_geo.columns:
                lines.append(f"   Total cost: ${df_geo['Cost (USD)'].sum():,.2f}")
            if "Country Code" in df_geo.columns:
                lines.append(f"   Unique countries: {df_geo['Country Code'].nunique():,}")
                lines.append(f"   Countries: {sorted(df_geo['Country Code'].dropna().unique().tolist())}")
            if "State Code" in df_geo.columns:
                has_state = (df_geo["State Code"].fillna("").astype(str).str.strip() != "")
                n_with_state = has_state.sum()
                if n_with_state > 0:
                    states = df_geo.loc[has_state, "State Code"].dropna().unique().tolist()
                    lines.append(f"   State-level data: yes (rows with state: {n_with_state:,}, unique states: {len(states):,})")
                    if len(states) <= 20:
                        lines.append(f"   States: {sorted(states)}")
                else:
                    lines.append(f"   State-level data: no (all rows empty — API may not return state for this account)")
            if "Postal Criterion ID" in df_geo.columns:
                postal_nonzero = (df_geo["Postal Criterion ID"].fillna(0).astype(int) != 0)
                n_postal = postal_nonzero.sum()
                if n_postal > 0:
                    n_unique = df_geo.loc[postal_nonzero, "Postal Criterion ID"].nunique()
                    lines.append(f"   Postal-level data: yes (rows with postal ID: {n_postal:,}, unique postal criterion IDs: {n_unique:,})")
                    # Resolve postal IDs to states via geo targets CSV (parent chain)
                    unique_postal_ids = set(df_geo.loc[postal_nonzero, "Postal Criterion ID"].dropna().astype(int).tolist())
                    id_to_parent = _load_geotargets_data()
                    if id_to_parent and unique_postal_ids:
                        state_ids = set(US_STATE_CRITERION_ID_TO_CODE.keys())
                        postal_to_state = _resolve_postal_ids_to_states(unique_postal_ids, id_to_parent, state_ids)
                        states_from_postal = sorted({s for s in postal_to_state.values() if s})
                        if states_from_postal:
                            lines.append(f"   Unique states (implied by postal IDs, via geo targets lookup): {len(states_from_postal):,}")
                            if len(states_from_postal) <= 30:
                                lines.append(f"   States from postals: {states_from_postal}")
                            unresolved = sum(1 for s in postal_to_state.values() if not s)
                            if unresolved > 0:
                                lines.append(f"   (Postal IDs not resolved to state: {unresolved:,})")
                        else:
                            lines.append(f"   Unique states (implied by postal IDs): could not resolve (parent chain did not reach known state)")
                    elif unique_postal_ids:
                        lines.append(f"   Unique states (implied by postal IDs): lookup skipped (geo targets CSV not loaded — add data/geotargets.csv or allow download)")
                else:
                    lines.append(f"   Postal-level data: no (all zeros — API may not return postal for this account or segment not requested)")
        else:
            lines.append("   No rows returned.")
    lines.append("")
    # Shopping (Rule D)
    lines.append("=" * 80)
    lines.append("3. SHOPPING PRODUCT (Rule D — zero-conversion product waste)")
    lines.append("=" * 80)
    df_shop = _ensure_df(data.get("shopping_df"))
    lines.append(f"   Rows: {len(df_shop):,}")
    if errors.get("shopping"):
        lines.append(f"   Error: {errors['shopping']}")
    else:
        if not df_shop.empty:
            lines.append(f"   Columns: {list(df_shop.columns)}")
            if "Cost (USD)" in df_shop.columns:
                lines.append(f"   Total cost: ${df_shop['Cost (USD)'].sum():,.2f}")
            if "Conversions" in df_shop.columns:
                lines.append(f"   Total conversions: {df_shop['Conversions'].sum():,.2f}")
            if "Product Item ID" in df_shop.columns:
                lines.append(f"   Unique product item IDs: {df_shop['Product Item ID'].dropna().replace('', pd.NA).dropna().nunique():,}")
            if "Product Title" in df_shop.columns:
                lines.append(f"   Unique product titles: {df_shop['Product Title'].fillna('').nunique():,}")
            if "Product Name" in df_shop.columns:
                lines.append(f"   Unique product names: {df_shop['Product Name'].fillna('').nunique():,}")
            lines.append("   Rule D label: Product Name or Product Title when non-empty, else Product Item ID.")
            lines.append("   Rule D waste: statistical = zero-conv products with enough clicks (Shopping CVR, α=0.05); raw = all zero-conv product spend.")
        else:
            lines.append("   No rows returned (no Shopping/PMax in this account or date range).")
    lines.append("")
    # Keywords (Rule C)
    lines.append("=" * 80)
    lines.append("4. KEYWORDS (Rule C — low ROAS keyword waste)")
    lines.append("=" * 80)
    df_kw = _ensure_df(data.get("keywords_df"))
    lines.append(f"   Rows: {len(df_kw):,}")
    if errors.get("keywords"):
        lines.append(f"   Error: {errors['keywords']}")
    else:
        if not df_kw.empty:
            lines.append(f"   Columns: {list(df_kw.columns)}")
            if "Cost (USD)" in df_kw.columns:
                lines.append(f"   Total cost: ${df_kw['Cost (USD)'].sum():,.2f}")
            if "Conversion Value (USD)" in df_kw.columns and "Cost (USD)" in df_kw.columns:
                tot_cost = df_kw["Cost (USD)"].sum()
                tot_cv = df_kw["Conversion Value (USD)"].sum()
                if tot_cost > 0:
                    lines.append(f"   Account ROAS (revenue/cost): {tot_cv / tot_cost:.2f}x")
            if "Keyword" in df_kw.columns:
                lines.append(f"   Unique keywords: {df_kw['Keyword'].nunique():,}")
            lines.append("   Note: Rule C uses non-brand baseline ROAS; brand/non-brand split applied in analysis.")
            lines.append("   Caveat: A single non-brand baseline can flag false positives when non-brand has multiple segments with different target ROAS (e.g. high-margin 3x vs low-margin 10x, NCA 2x vs retargeting 4x). Review by campaign/segment when implementing.")
        else:
            lines.append("   No rows returned (no Search keywords in this account or date range).")
    lines.append("")
    lines.append("=" * 80)
    lines.append("5. ASSET GROUPS (PMax — campaign / asset group investigation)")
    lines.append("=" * 80)
    df_ag = _ensure_df(data.get("asset_groups_df"))
    lines.append(f"   Rows: {len(df_ag):,}")
    if errors.get("asset_groups"):
        lines.append(f"   Error: {errors['asset_groups']}")
    elif not df_ag.empty:
        lines.append(f"   Columns: {list(df_ag.columns)}")
        if "Cost (USD)" in df_ag.columns:
            lines.append(f"   Total PMax cost (asset groups): ${df_ag['Cost (USD)'].sum():,.2f}")
        agp = compute_asset_group_below_account(df_ag)
        lines.append(f"   Blended PMax ROAS (period): {agp.get('pmax_account_roas', 0):.2f}x")
        _bdf = agp.get("asset_groups_below_df")
        lines.append(f"   Asset groups below blend (≥$25 spend): {len(_bdf) if isinstance(_bdf, pd.DataFrame) else 0}")
    else:
        lines.append("   No rows (no Performance Max asset groups in this date range).")
    lines.append("")
    lines.append("=" * 80)
    lines.append("END OF EDA")
    lines.append("=" * 80)
    report_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  📄 EDA report written: {report_path}")
    return report_path


def run_wholistic_portfolio_eda(
    results: List[Dict[str, Any]],
    start_date: date,
    end_date: date,
    report_timestamp: str,
) -> Path:
    """Portfolio EDA index for wholistic run: row counts + errors per client; points to per-client EDA files."""
    path = REPORTS_DIR / f"WastedSpend_EDA_Wholistic_Portfolio_{report_timestamp}.txt"
    lines = [
        "=" * 80,
        "WASTED SPEND — WHOLISTIC PORTFOLIO EDA (INDEX)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Date range: {start_date} to {end_date}",
        f"Clients in this run: {len(results)}",
        "",
        f"Full EDA per client (same timestamp {report_timestamp}):",
        "  WastedSpend_EDA_<ClientName>_<timestamp>.txt",
        "",
        "-" * 80,
    ]
    for r in results:
        lbl = r.get("client_label", "?")
        safe = _safe_client_label(str(lbl))
        eda_fn = f"WastedSpend_EDA_{safe}_{report_timestamp}.txt"
        er = r.get("eda_errors") or {}
        rows = r.get("eda_row_counts") or {}
        lines.append(f"  {lbl}")
        lines.append(f"      EDA file: {eda_fn}")
        lines.append(
            f"      Rows — search_terms={rows.get('search_terms', 0):,}  geographic={rows.get('geographic', 0):,}  "
            f"keywords={rows.get('keywords', 0):,}  shopping={rows.get('shopping', 0):,}  asset_groups={rows.get('asset_groups', 0):,}"
        )
        err_parts = [f"{k}: {v}" for k, v in er.items() if v]
        if err_parts:
            lines.append(f"      Fetch notes: {'; '.join(err_parts)}")
        lines.append("")
    lines.extend(["=" * 80, "END OF WHOLISTIC PORTFOLIO EDA", "=" * 80])
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  📄 Wholistic portfolio EDA: {path}")
    return path


# -----------------------------------------------------------------------------
# Step 1: Waste logic (Rules A, B, D)
# -----------------------------------------------------------------------------
def _rule_a_min_clicks_from_cvr(
    total_clicks: float,
    total_conversions: float,
    alpha: float = RULE_A_ALPHA,
    fallback: int = RULE_A_MIN_CLICKS_FALLBACK,
) -> Tuple[int, float]:
    """
    Data-driven Rule A threshold: minimum clicks so that 0 conversions has P < alpha
    under the account conversion rate p = total_conversions / total_clicks.
    Returns (min_clicks, account_cvr). If p <= 0 or p >= 1, returns (fallback, p).
    """
    p = (total_conversions / total_clicks) if total_clicks > 0 else 0.0
    if p <= 0 or p >= 1:
        return fallback, p
    # P(0 conv in n clicks | p) = (1-p)^n. We want (1-p)^n < alpha => n >= log(alpha)/log(1-p)
    n = math.ceil(math.log(alpha) / math.log(1.0 - p))
    return max(1, n), p


def compute_rule_a_waste(search_terms_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Rule A: Zero-conversion search term waste.
    Aggregate by normalized search term; flag terms with zero conversions.
    - Statistically significant waste: only terms with >= min_clicks (from account CVR, α=0.05) so
      that 0 conversions is unlikely by chance. This avoids flagging low-volume noise.
    - Raw zero-conv spend: all spend on terms with 0 conversions (no min-clicks filter). Matches
      a manual pivot in Ads (e.g. "73% of search term spend had no conversions"). Search term
      report only covers a fraction of total spend; raw % is of that covered spend.
    Returns: total_waste_usd (significant), pct_of_search_spend, n_terms_waste, top_drivers_df,
    total_search_spend, rule_a_min_clicks_used, rule_a_account_cvr, waste_term_norms,
    raw_zero_conv_search_spend, raw_zero_conv_search_pct, n_terms_raw_zero_conv.
    """
    empty = {"total_waste_usd": 0.0, "pct_of_search_spend": 0.0, "n_terms_waste": 0, "top_drivers_df": pd.DataFrame(), "total_search_spend": 0.0, "rule_a_min_clicks_used": 0, "rule_a_account_cvr": 0.0, "waste_term_norms": set(), "raw_zero_conv_search_spend": 0.0, "raw_zero_conv_search_pct": 0.0, "n_terms_raw_zero_conv": 0}
    if search_terms_df is None or not isinstance(search_terms_df, pd.DataFrame) or search_terms_df.empty:
        return empty
    cost_col = "Cost (USD)"
    conv_col = "Conversions"
    term_col = "Search Term"
    if cost_col not in search_terms_df.columns or term_col not in search_terms_df.columns:
        return empty
    df = search_terms_df.copy()
    df["_term_norm"] = df[term_col].fillna("").astype(str).str.strip().str.lower()
    df = df[df["_term_norm"] != ""]
    if df.empty:
        return empty
    agg_map = {cost_col: "sum", "Impressions": "sum", "Clicks": "sum"}
    if conv_col in df.columns:
        agg_map[conv_col] = "sum"
    agg = df.groupby("_term_norm", as_index=False).agg(agg_map)
    total_search_spend = float(agg[cost_col].sum())
    conv_col_agg = conv_col if conv_col in agg.columns else next((c for c in agg.columns if "conversion" in c.lower()), None)
    if conv_col_agg is None:
        agg["_zero_conv"] = True
    else:
        agg["_zero_conv"] = (pd.to_numeric(agg[conv_col_agg], errors="coerce").fillna(0) <= 0)
    # Raw: all spend on terms with 0 conversions (matches Ads pivot: "X% of search term spend had no conversions")
    raw_zero_df = agg[agg["_zero_conv"]].copy()
    raw_zero_conv_search_spend = float(raw_zero_df[cost_col].sum())
    raw_zero_conv_search_pct = (100.0 * raw_zero_conv_search_spend / total_search_spend) if total_search_spend > 0 else 0.0
    n_terms_raw_zero_conv = len(raw_zero_df)
    # Statistically significant: only terms with >= min_clicks
    waste_df = raw_zero_df.copy()
    total_clicks = pd.to_numeric(agg["Clicks"], errors="coerce").fillna(0).sum() if "Clicks" in agg.columns else 0
    total_conv = pd.to_numeric(agg[conv_col_agg], errors="coerce").fillna(0).sum() if conv_col_agg else 0
    min_clicks, account_cvr = _rule_a_min_clicks_from_cvr(total_clicks, total_conv)
    if min_clicks > 0 and "Clicks" in waste_df.columns:
        waste_df = waste_df[pd.to_numeric(waste_df["Clicks"], errors="coerce").fillna(0) >= min_clicks].copy()
    waste_df["Search Term"] = waste_df["_term_norm"]
    total_waste_usd = float(waste_df[cost_col].sum())
    pct = (100.0 * total_waste_usd / total_search_spend) if total_search_spend > 0 else 0.0
    top_cols_a = ["Search Term", cost_col, "Clicks", "Impressions"] + ([conv_col_agg] if conv_col_agg and conv_col_agg in waste_df.columns else [])
    top_drivers = waste_df.nlargest(100, cost_col)[top_cols_a].copy() if not waste_df.empty else pd.DataFrame()
    if conv_col_agg and conv_col_agg != "Conversions" and conv_col_agg in top_drivers.columns:
        top_drivers = top_drivers.rename(columns={conv_col_agg: "Conversions"})
    waste_term_norms = set(waste_df["_term_norm"].astype(str).tolist()) if not waste_df.empty else set()
    return {
        "total_waste_usd": total_waste_usd,
        "pct_of_search_spend": pct,
        "n_terms_waste": len(waste_df),
        "top_drivers_df": top_drivers,
        "total_search_spend": total_search_spend,
        "rule_a_min_clicks_used": min_clicks,
        "rule_a_account_cvr": account_cvr,
        "waste_term_norms": waste_term_norms,
        "raw_zero_conv_search_spend": raw_zero_conv_search_spend,
        "raw_zero_conv_search_pct": raw_zero_conv_search_pct,
        "n_terms_raw_zero_conv": n_terms_raw_zero_conv,
    }


def compute_rule_b_waste(
    geographic_df: pd.DataFrame,
    target_countries: List[str],
    target_states: Optional[List[str]] = None,
    target_postal_criterion_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Rule B: Geography-based waste.
    - If target_states is set (e.g. ["WA", "OR"]): for US, waste = spend in states not in list; for non-US, waste = country not in target_countries.
    - For US rows with no state data: if target_postal_criterion_ids is set, in-target when Postal Criterion ID is in that list; else waste.
    - If target_states is empty/None: waste = spend where country not in target_countries (original behavior).
    Returns: total_waste_usd, pct_of_geo_spend, by_country_df, by_state_df, top_campaigns_df, total_geo_spend, target_states_used.
    """
    empty_geo = {"total_waste_usd": 0.0, "pct_of_geo_spend": 0.0, "by_country_df": pd.DataFrame(), "by_state_df": pd.DataFrame(), "top_campaigns_df": pd.DataFrame(), "total_geo_spend": 0.0, "target_states_used": [], "waste_by_campaign_date": pd.Series(dtype=float)}
    if geographic_df is None or not isinstance(geographic_df, pd.DataFrame) or geographic_df.empty:
        return empty_geo
    cost_col = "Cost (USD)"
    country_col = "Country Code"
    state_col = "State Code"
    postal_col = "Postal Criterion ID"
    if cost_col not in geographic_df.columns or country_col not in geographic_df.columns:
        return empty_geo
    target_country_set = {c.strip().upper() for c in (target_countries or []) if c and str(c).strip()}
    if not target_country_set:
        target_country_set = {c.upper() for c in DEFAULT_TARGET_COUNTRIES}
    target_state_set = {s.strip().upper() for s in (target_states or []) if s and str(s).strip()}
    target_postal_set = set(int(x) for x in (target_postal_criterion_ids or []) if x is not None)
    use_state_logic = bool(target_state_set) and state_col in geographic_df.columns
    use_postal_fallback = bool(target_postal_set) and postal_col in geographic_df.columns
    df = geographic_df.copy()
    df["_country_upper"] = df[country_col].fillna("").astype(str).str.strip().str.upper()
    df["_state_upper"] = df[state_col].fillna("").astype(str).str.strip().str.upper() if state_col in df.columns else ""
    df["_postal_cid"] = df[postal_col].fillna(0).astype(int) if postal_col in df.columns else 0
    if use_state_logic:
        # US rows: in target if state in target_states, or (state empty and postal in target_postal_criterion_ids)
        us_in_target = (df["_country_upper"] == "US") & (
            df["_state_upper"].isin(target_state_set)
            | (df["_state_upper"].eq("") & use_postal_fallback & df["_postal_cid"].isin(target_postal_set))
        )
        df["_outside"] = (
            ((df["_country_upper"] == "US") & ~us_in_target)
            | ((df["_country_upper"] != "US") & (~df["_country_upper"].isin(target_country_set)))
        )
    else:
        df["_outside"] = ~df["_country_upper"].isin(target_country_set)
    total_geo_spend = float(df[cost_col].sum())
    waste_df = df[df["_outside"]].copy()
    total_waste_usd = float(waste_df[cost_col].sum())
    pct = (100.0 * total_waste_usd / total_geo_spend) if total_geo_spend > 0 else 0.0
    by_country = waste_df.groupby(country_col, as_index=False)[cost_col].sum().sort_values(cost_col, ascending=False)
    by_state = pd.DataFrame()
    if use_state_logic and state_col in waste_df.columns:
        state_waste = waste_df[waste_df["_country_upper"] == "US"]
        if not state_waste.empty:
            by_state = state_waste.groupby(state_col, as_index=False)[cost_col].sum()
            by_state = by_state[by_state[state_col].str.strip().str.upper() != ""]
            by_state = by_state.sort_values(cost_col, ascending=False)
        if by_state.empty:
            by_state = pd.DataFrame(columns=[state_col, cost_col])
    top_campaigns = waste_df.groupby("Campaign Name", as_index=False)[cost_col].sum().sort_values(cost_col, ascending=False).head(50)
    waste_by_campaign_date = pd.Series(dtype=float)
    if "Campaign Name" in waste_df.columns and "Date" in waste_df.columns:
        waste_by_campaign_date = waste_df.groupby(["Campaign Name", "Date"])[cost_col].sum()
    return {
        "total_waste_usd": total_waste_usd,
        "pct_of_geo_spend": pct,
        "by_country_df": by_country,
        "by_state_df": by_state,
        "top_campaigns_df": top_campaigns,
        "total_geo_spend": total_geo_spend,
        "target_states_used": list(target_state_set) if use_state_logic else [],
        "waste_by_campaign_date": waste_by_campaign_date,
    }


def compute_rule_d_waste(shopping_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Rule D: Zero-conversion product waste (same logic as Rule A).
    - Raw: all spend on products with 0 conversions (pivot-style).
    - Statistical: only products with >= min_clicks (from Shopping CVR, α=0.05) so 0 conv is unlikely by chance.
    total_waste_usd / top_drivers_df / waste_product_keys = statistical slice.
    """
    empty_d = {
        "total_waste_usd": 0.0,
        "pct_of_product_spend": 0.0,
        "n_products_waste": 0,
        "top_drivers_df": pd.DataFrame(),
        "total_product_spend": 0.0,
        "waste_product_keys": set(),
        "raw_zero_conv_product_spend": 0.0,
        "raw_zero_conv_product_pct": 0.0,
        "n_products_raw_zero_conv": 0,
        "rule_d_min_clicks_used": 0,
    }
    if shopping_df is None or not isinstance(shopping_df, pd.DataFrame) or shopping_df.empty:
        return dict(empty_d)
    cost_col = "Cost (USD)"
    conv_col = "Conversions"
    pid_col = "Product Item ID"
    title_col = "Product Title"
    name_col = "Product Name"
    if cost_col not in shopping_df.columns:
        return dict(empty_d)
    df = shopping_df.copy()
    df["_product_key"] = df[pid_col].fillna("").astype(str).str.strip()
    df.loc[df["_product_key"] == "", "_product_key"] = df[title_col].fillna("").astype(str).str.strip()
    df["_display_name"] = df["_product_key"]
    if name_col in df.columns:
        n = df[name_col].fillna("").astype(str).str.strip()
        df.loc[n != "", "_display_name"] = n[n != ""]
    t = df[title_col].fillna("").astype(str).str.strip()
    mask = (t != "") & (df["_display_name"] == df["_product_key"])
    df.loc[mask, "_display_name"] = t.loc[mask]
    df = df[df["_product_key"] != ""]
    if df.empty:
        return dict(empty_d)
    agg_cols: Dict[str, Any] = {cost_col: "sum", "Clicks": "sum", "Impressions": "sum", "_display_name": "first"}
    if conv_col in df.columns:
        agg_cols[conv_col] = "sum"
    agg = df.groupby("_product_key", as_index=False).agg(agg_cols)
    total_product_spend = float(agg[cost_col].sum())
    if total_product_spend <= 0:
        return dict(empty_d)
    if conv_col in agg.columns:
        agg["_zero_conv"] = (pd.to_numeric(agg[conv_col], errors="coerce").fillna(0) <= 0)
    else:
        agg["_zero_conv"] = True
    raw_zero_df = agg[agg["_zero_conv"]].copy()
    raw_zero_conv_product_spend = float(raw_zero_df[cost_col].sum())
    raw_zero_conv_product_pct = (100.0 * raw_zero_conv_product_spend / total_product_spend) if total_product_spend > 0 else 0.0
    n_products_raw_zero_conv = len(raw_zero_df)
    total_clicks = pd.to_numeric(agg["Clicks"], errors="coerce").fillna(0).sum() if "Clicks" in agg.columns else 0.0
    total_conv = (
        pd.to_numeric(agg[conv_col], errors="coerce").fillna(0).sum() if conv_col in agg.columns else 0.0
    )
    min_clicks, _ = _rule_a_min_clicks_from_cvr(total_clicks, total_conv)
    waste_df = raw_zero_df.copy()
    if min_clicks > 0 and "Clicks" in waste_df.columns:
        waste_df = waste_df[pd.to_numeric(waste_df["Clicks"], errors="coerce").fillna(0) >= min_clicks].copy()
    waste_df["Product"] = waste_df["_display_name"]
    total_waste_usd = float(waste_df[cost_col].sum())
    pct = (100.0 * total_waste_usd / total_product_spend) if total_product_spend > 0 else 0.0
    top_cols = ["Product", cost_col, "Clicks", "Impressions"] + ([conv_col] if conv_col in waste_df.columns else [])
    top_drivers = waste_df.nlargest(100, cost_col)[top_cols].copy() if not waste_df.empty else pd.DataFrame()

    benchmark_cpc = None
    # Data-driven suggested actions: benchmark from converting products; per-product max CPC, cap, and pause N
    if not top_drivers.empty:
        # Benchmark CPC from products that convert (same Shopping feed, same period)
        agg_clk = pd.to_numeric(agg["Clicks"], errors="coerce").fillna(0)
        agg_cost = pd.to_numeric(agg[cost_col], errors="coerce").fillna(0)
        agg_conv = pd.to_numeric(agg[conv_col], errors="coerce").fillna(0) if conv_col in agg.columns else pd.Series(0.0, index=agg.index)
        converting = agg[(agg_clk > 0) & (agg_conv > 0)]
        if not converting.empty:
            cpc_converting = converting[cost_col].astype(float) / converting["Clicks"].astype(float)
            benchmark_cpc = float(cpc_converting.quantile(0.75))
        else:
            benchmark_cpc = total_product_spend / total_clicks if total_clicks > 0 else 0.0
        benchmark_cpc = max(0.05, min(15.0, benchmark_cpc))

        # Per-product: current CPC and clicks
        c = pd.to_numeric(top_drivers[cost_col], errors="coerce").fillna(0)
        clk = pd.to_numeric(top_drivers["Clicks"], errors="coerce").fillna(0)
        product_cpc = c / clk.replace(0, float("nan"))
        # Suggested max CPC = min(this product's CPC, benchmark) so we never suggest raising; clip
        suggested_max_cpc = product_cpc.combine(pd.Series(benchmark_cpc, index=product_cpc.index), min)
        suggested_max_cpc = suggested_max_cpc.clip(lower=0.05, upper=15.0).round(2)
        # Cap = min_clicks × this product's suggested max CPC (spend for one significant trial at that CPC)
        cap_per_product = (min_clicks * suggested_max_cpc).round(2)
        # Pause after N = max(min_clicks, this product's current clicks) — one more trial at least as long
        n_pause_per_product = clk.combine(pd.Series(min_clicks, index=clk.index), max).astype(int)

        def _row_action(row_idx: int) -> str:
            parts = [f"Max CPC ≤ ${suggested_max_cpc.iloc[row_idx]:.2f}"]
            parts.append(f"Cap ${cap_per_product.iloc[row_idx]:.2f} next period")
            parts.append(f"Pause if 0 conv after {int(n_pause_per_product.iloc[row_idx])} more clicks")
            return "; ".join(parts)

        top_drivers["Suggested action"] = [_row_action(i) for i in range(len(top_drivers))]

    waste_product_keys = set(waste_df["_product_key"].astype(str).tolist()) if not waste_df.empty else set()
    return {
        "total_waste_usd": total_waste_usd,
        "pct_of_product_spend": pct,
        "n_products_waste": len(waste_df),
        "top_drivers_df": top_drivers,
        "total_product_spend": total_product_spend,
        "waste_product_keys": waste_product_keys,
        "raw_zero_conv_product_spend": raw_zero_conv_product_spend,
        "raw_zero_conv_product_pct": raw_zero_conv_product_pct,
        "n_products_raw_zero_conv": n_products_raw_zero_conv,
        "rule_d_min_clicks_used": min_clicks,
        "rule_d_benchmark_cpc": benchmark_cpc if not top_drivers.empty else None,
    }


def compute_rule_c_waste(keywords_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Rule C: Low ROAS keyword waste (simple version).
    Waste = spend on keywords whose ROAS is below the account ROAS (total conversion value / total cost).
    No brand/non-brand or segment logic; single account baseline.
    Raw zero-conv: spend on keywords with 0 conversion value (like Rule A raw; period length affects this).
    Returns: total_waste_usd, pct_of_keyword_spend, n_keywords_waste, top_drivers_df, total_keyword_spend, account_roas,
    raw_zero_conv_keyword_spend, raw_zero_conv_keyword_pct.
    """
    cost_col = "Cost (USD)"
    cv_col = "Conversion Value (USD)"
    kw_col = "Keyword"
    empty = {
        "total_waste_usd": 0.0,
        "pct_of_keyword_spend": 0.0,
        "n_keywords_waste": 0,
        "top_drivers_df": pd.DataFrame(),
        "total_keyword_spend": 0.0,
        "account_roas": 0.0,
        "n_keywords_total": 0,
        "waste_keywords": set(),
        "raw_zero_conv_keyword_spend": 0.0,
        "raw_zero_conv_keyword_pct": 0.0,
    }
    if keywords_df is None or not isinstance(keywords_df, pd.DataFrame) or keywords_df.empty:
        return empty
    if cost_col not in keywords_df.columns or kw_col not in keywords_df.columns:
        return empty
    df = keywords_df.copy()
    df[kw_col] = df[kw_col].fillna("").astype(str).str.strip()
    df = df[df[kw_col] != ""]
    if df.empty:
        return empty
    agg_map = {cost_col: "sum"}
    if cv_col in df.columns:
        agg_map[cv_col] = "sum"
    agg = df.groupby(kw_col, as_index=False).agg(agg_map)
    total_keyword_spend = float(agg[cost_col].sum())
    if total_keyword_spend <= 0:
        return empty
    # Raw zero-conv: keywords with 0 conversion value (matches "X% of spend had no conversions")
    if cv_col in agg.columns:
        raw_zero = agg[(pd.to_numeric(agg[cv_col], errors="coerce").fillna(0) <= 0)]
        raw_zero_conv_keyword_spend = float(raw_zero[cost_col].sum())
    else:
        raw_zero_conv_keyword_spend = 0.0
    raw_zero_conv_keyword_pct = (100.0 * raw_zero_conv_keyword_spend / total_keyword_spend) if total_keyword_spend > 0 else 0.0
    total_cv = float(agg[cv_col].sum()) if cv_col in agg.columns else 0.0
    account_roas = total_cv / total_keyword_spend
    agg["_roas"] = 0.0
    mask = agg[cost_col] > 0
    if cv_col in agg.columns:
        agg.loc[mask, "_roas"] = agg.loc[mask, cv_col] / agg.loc[mask, cost_col]
    waste_df = agg[(agg[cost_col] > 0) & (agg["_roas"] < account_roas)].copy()
    waste_df["ROAS"] = waste_df["_roas"]
    total_waste_usd = float(waste_df[cost_col].sum())
    pct = (100.0 * total_waste_usd / total_keyword_spend) if total_keyword_spend > 0 else 0.0
    top_cols = [kw_col, cost_col, "ROAS"]
    if cv_col in waste_df.columns:
        top_cols.append(cv_col)
    top_drivers = waste_df.nlargest(100, cost_col)[top_cols].copy()
    waste_keywords = set(waste_df[kw_col].astype(str).tolist())
    return {
        "total_waste_usd": total_waste_usd,
        "pct_of_keyword_spend": pct,
        "n_keywords_waste": len(waste_df),
        "top_drivers_df": top_drivers,
        "total_keyword_spend": total_keyword_spend,
        "raw_zero_conv_keyword_spend": raw_zero_conv_keyword_spend,
        "raw_zero_conv_keyword_pct": raw_zero_conv_keyword_pct,
        "account_roas": account_roas,
        "n_keywords_total": len(agg),
        "waste_keywords": waste_keywords,
    }


def _add_cos_column(df: pd.DataFrame, cost_col: str = "Cost (USD)", rev_col: str = "Revenue") -> pd.DataFrame:
    """COS = cost / conversion value (higher = worse). Blank when no revenue."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df if df is not None else pd.DataFrame()
    if rev_col not in df.columns or cost_col not in df.columns:
        return df
    out = df.copy()
    r = pd.to_numeric(out[rev_col], errors="coerce").fillna(0)
    c = pd.to_numeric(out[cost_col], errors="coerce").fillna(0)
    out["COS (cost/value)"] = (c / r.replace(0, float("nan"))).where(r > 0).round(2)
    return out


def _add_relative_action_column(
    df: pd.DataFrame,
    target_roas: float,
    *,
    cost_col: str = "Cost (USD)",
    rev_col: str = "Revenue",
    roas_col: str = "ROAS",
    clicks_col: str = "Clicks",
) -> pd.DataFrame:
    """
    Add per-row, data-driven Suggested action text using relative performance vs target ROAS.
    Works for campaign/ad group/asset group tables.
    """
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df if isinstance(df, pd.DataFrame) else pd.DataFrame()
    if target_roas <= 0 or cost_col not in df.columns or roas_col not in df.columns:
        return df.copy()

    out = df.copy()
    cost = pd.to_numeric(out[cost_col], errors="coerce").fillna(0.0)
    roas = pd.to_numeric(out[roas_col], errors="coerce").fillna(0.0)
    revenue = (
        pd.to_numeric(out[rev_col], errors="coerce").fillna(0.0)
        if rev_col in out.columns
        else (cost * roas)
    )

    # Relative ratio vs target; spend/cpc levers scaled by this ratio.
    ratio = (roas / target_roas).clip(lower=0.0)
    factor = ratio.clip(lower=0.10, upper=1.00)  # never suggest >100% of current, floor avoids zeroing tiny rows
    spend_cap = (cost * factor).round(2)
    revenue_gap = ((cost * target_roas) - revenue).clip(lower=0.0).round(2)
    cut_pct = ((1.0 - factor) * 100.0).round(0).astype(int)

    clicks = (
        pd.to_numeric(out[clicks_col], errors="coerce").fillna(0.0)
        if clicks_col in out.columns
        else pd.Series(0.0, index=out.index)
    )
    cpc = (cost / clicks.replace(0, float("nan")))
    max_cpc = (cpc * factor).round(2)

    actions: List[str] = []
    for i in range(len(out)):
        parts: List[str] = [
            f"Target ROAS ≥ {target_roas:.2f}x (now {roas.iloc[i]:.2f}x)",
            f"Revenue gap ${revenue_gap.iloc[i]:.2f}",
        ]
        if pd.notna(max_cpc.iloc[i]) and clicks.iloc[i] > 0:
            parts.append(f"Reduce CPC ~{cut_pct.iloc[i]}% (max CPC ≤ ${max_cpc.iloc[i]:.2f})")
        else:
            parts.append(f"Reduce spend ~{cut_pct.iloc[i]}%")
        parts.append(f"Cap spend ${spend_cap.iloc[i]:.2f} next period")
        actions.append("; ".join(parts))
    out["Suggested action"] = actions
    return out


def compute_campaign_adgroup_below_account(keywords_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Identify campaigns and ad groups performing below account ROAS (waste can hide here).
    Uses keyword_view data aggregated by campaign and by ad group. Returns tables for HTML.
    """
    cost_col = "Cost (USD)"
    cv_col = "Conversion Value (USD)"
    out = {
        "campaigns_below_df": pd.DataFrame(),
        "ad_groups_below_df": pd.DataFrame(),
        "top_campaigns_df": pd.DataFrame(),
        "top_ad_groups_df": pd.DataFrame(),
        "account_roas": 0.0,
    }
    if keywords_df is None or not isinstance(keywords_df, pd.DataFrame) or keywords_df.empty:
        return out
    if cost_col not in keywords_df.columns:
        return out
    df = keywords_df.copy()
    total_spend = float(df[cost_col].sum())
    total_cv = float(df[cv_col].sum()) if cv_col in df.columns else 0.0
    account_roas = total_cv / total_spend if total_spend > 0 else 0.0
    out["account_roas"] = account_roas
    # Campaign level
    if "Campaign Name" in df.columns:
        camp_agg_map = {cost_col: "sum", "Clicks": "sum"}
        if cv_col in df.columns:
            camp_agg_map[cv_col] = "sum"
        camp_agg = df.groupby("Campaign Name", as_index=False).agg(camp_agg_map)
        if cv_col in camp_agg.columns:
            camp_agg["Revenue"] = camp_agg[cv_col]
            camp_agg["ROAS"] = camp_agg[cv_col] / camp_agg[cost_col].replace(0, float("nan"))
            camp_agg["Account ROAS"] = account_roas
            camp_agg["Below account"] = camp_agg["ROAS"] < account_roas
            below = camp_agg[(camp_agg[cost_col] > 0) & (camp_agg["ROAS"] < account_roas)].sort_values(cost_col, ascending=False).head(50)
            camp_below = _add_cos_column(below[["Campaign Name", cost_col, "Clicks", "Revenue", "ROAS", "Account ROAS"]].copy())
            out["campaigns_below_df"] = _add_relative_action_column(camp_below, account_roas)
            out["top_campaigns_df"] = _add_cos_column(
                camp_agg[camp_agg[cost_col] > 0].nlargest(30, cost_col)[["Campaign Name", cost_col, "Clicks", "Revenue", "ROAS"]].copy()
            )
        else:
            out["top_campaigns_df"] = camp_agg.nlargest(30, cost_col)[["Campaign Name", cost_col, "Clicks"]].copy()
    # Ad group level (within campaign)
    if "Ad Group Name" in df.columns and "Campaign Name" in df.columns:
        ag_agg_map = {cost_col: "sum", "Clicks": "sum"}
        if cv_col in df.columns:
            ag_agg_map[cv_col] = "sum"
        ag_agg = df.groupby(["Campaign Name", "Ad Group Name"], as_index=False).agg(ag_agg_map)
        if cv_col in ag_agg.columns:
            ag_agg["Revenue"] = ag_agg[cv_col]
            ag_agg["ROAS"] = ag_agg[cv_col] / ag_agg[cost_col].replace(0, float("nan"))
            ag_agg["Account ROAS"] = account_roas
            below_ag = ag_agg[(ag_agg[cost_col] > 0) & (ag_agg["ROAS"] < account_roas)].sort_values(cost_col, ascending=False).head(50)
            ag_below = _add_cos_column(
                below_ag[["Campaign Name", "Ad Group Name", cost_col, "Clicks", "Revenue", "ROAS", "Account ROAS"]].copy()
            )
            out["ad_groups_below_df"] = _add_relative_action_column(ag_below, account_roas)
            out["top_ad_groups_df"] = _add_cos_column(
                ag_agg[ag_agg[cost_col] > 0].nlargest(30, cost_col)[["Campaign Name", "Ad Group Name", cost_col, "Clicks", "Revenue", "ROAS"]].copy()
            )
        else:
            out["top_ad_groups_df"] = ag_agg.nlargest(30, cost_col)[["Campaign Name", "Ad Group Name", cost_col, "Clicks"]].copy()
    return out


def compute_asset_group_below_account(ag_df: pd.DataFrame) -> Dict[str, Any]:
    """PMax asset groups below blended PMax ROAS (same period). Min $25 spend to reduce noise."""
    cost_col, cv_col = "Cost (USD)", "Conversion Value (USD)"
    empty: Dict[str, Any] = {
        "asset_groups_below_df": pd.DataFrame(),
        "top_asset_groups_df": pd.DataFrame(),
        "pmax_account_roas": 0.0,
    }
    if ag_df is None or not isinstance(ag_df, pd.DataFrame) or ag_df.empty or cost_col not in ag_df.columns:
        return empty
    if "Asset Group Name" not in ag_df.columns or "Campaign Name" not in ag_df.columns:
        return empty
    df = ag_df.copy()
    total_spend = float(df[cost_col].sum())
    total_cv = float(df[cv_col].sum()) if cv_col in df.columns else 0.0
    blend_roas = total_cv / total_spend if total_spend > 0 else 0.0
    empty["pmax_account_roas"] = blend_roas
    agg_map: Dict[str, Any] = {cost_col: "sum", "Clicks": "sum"}
    if cv_col in df.columns:
        agg_map[cv_col] = "sum"
    agg = df.groupby(["Campaign Name", "Asset Group Name"], as_index=False).agg(agg_map)
    agg["Revenue"] = agg[cv_col] if cv_col in agg.columns else 0.0
    agg["ROAS"] = agg["Revenue"] / agg[cost_col].replace(0, float("nan"))
    agg["PMax blend ROAS"] = blend_roas
    min_spend = 25.0
    below = agg[(agg[cost_col] >= min_spend) & (agg["ROAS"] < blend_roas)].sort_values(cost_col, ascending=False).head(60)
    top_all = agg[agg[cost_col] >= min_spend].nlargest(40, cost_col)
    below_df = below[["Campaign Name", "Asset Group Name", cost_col, "Clicks", "Revenue", "ROAS", "PMax blend ROAS"]].copy()
    top_df = top_all[["Campaign Name", "Asset Group Name", cost_col, "Clicks", "Revenue", "ROAS"]].copy()
    ag_below = _add_cos_column(below_df)
    empty["asset_groups_below_df"] = _add_relative_action_column(ag_below, blend_roas)
    empty["top_asset_groups_df"] = _add_cos_column(top_df)
    return empty


def compute_top_keywords_by_spend(keywords_df: pd.DataFrame, n: int = 45) -> pd.DataFrame:
    """Top keywords by spend with Revenue, ROAS, COS — actionable investigation list."""
    cost_col, cv_col, kw_col = "Cost (USD)", "Conversion Value (USD)", "Keyword"
    if keywords_df is None or not isinstance(keywords_df, pd.DataFrame) or keywords_df.empty:
        return pd.DataFrame()
    if kw_col not in keywords_df.columns or cost_col not in keywords_df.columns:
        return pd.DataFrame()
    df = keywords_df[keywords_df[kw_col].astype(str).str.strip() != ""].copy()
    if df.empty:
        return pd.DataFrame()
    agg_map: Dict[str, Any] = {cost_col: "sum"}
    if "Clicks" in df.columns:
        agg_map["Clicks"] = "sum"
    if cv_col in df.columns:
        agg_map[cv_col] = "sum"
    g = df.groupby(kw_col, as_index=False).agg(agg_map)
    if cv_col in g.columns:
        g = g.rename(columns={cv_col: "Revenue"})
    else:
        g["Revenue"] = 0.0
    g["ROAS"] = pd.to_numeric(g["Revenue"], errors="coerce") / pd.to_numeric(g[cost_col], errors="coerce").replace(0, float("nan"))
    g = _add_cos_column(g, rev_col="Revenue")
    return g.nlargest(n, cost_col)


def build_investigation_tables(data: Dict[str, Any]) -> Dict[str, Any]:
    """Campaign / ad group / asset group / keyword tables for HTML + CSV."""
    kw = data.get("keywords_df") if isinstance(data.get("keywords_df"), pd.DataFrame) else pd.DataFrame()
    ag = data.get("asset_groups_df") if isinstance(data.get("asset_groups_df"), pd.DataFrame) else pd.DataFrame()
    ent = compute_campaign_adgroup_below_account(kw)
    agp = compute_asset_group_below_account(ag)
    return {
        "campaigns_below_df": ent.get("campaigns_below_df", pd.DataFrame()),
        "ad_groups_below_df": ent.get("ad_groups_below_df", pd.DataFrame()),
        "top_campaigns_df": ent.get("top_campaigns_df", pd.DataFrame()),
        "top_ad_groups_df": ent.get("top_ad_groups_df", pd.DataFrame()),
        "account_roas": ent.get("account_roas", 0.0),
        "asset_groups_below_df": agp.get("asset_groups_below_df", pd.DataFrame()),
        "top_asset_groups_df": agp.get("top_asset_groups_df", pd.DataFrame()),
        "pmax_account_roas": agp.get("pmax_account_roas", 0.0),
        "top_keywords_by_spend_df": compute_top_keywords_by_spend(kw),
    }


def compute_all_waste(data: Dict[str, Any], client_label: str = "Unknown") -> Dict[str, Any]:
    """Run Rule A, B, C, D waste logic; attach results to data and return waste summary."""
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    search_df = _ensure_df(data.get("search_terms_df"))
    geo_df = _ensure_df(data.get("geographic_df"))
    kw_df = _ensure_df(data.get("keywords_df"))
    shop_df = _ensure_df(data.get("shopping_df"))

    rule_a = compute_rule_a_waste(search_df)
    target_countries = TARGET_COUNTRIES_BY_CLIENT.get(client_label, DEFAULT_TARGET_COUNTRIES)
    target_states = TARGET_STATES_BY_CLIENT.get(client_label) or []
    target_postal_ids = TARGET_POSTAL_CRITERION_IDS_BY_CLIENT.get(client_label) or []
    rule_b = compute_rule_b_waste(geo_df, target_countries, target_states=target_states, target_postal_criterion_ids=target_postal_ids)
    rule_c = compute_rule_c_waste(kw_df)
    rule_d = compute_rule_d_waste(shop_df)

    data["waste"] = {
        "rule_a": rule_a,
        "rule_b": rule_b,
        "rule_c": rule_c,
        "rule_d": rule_d,
        "target_countries": target_countries,
    }
    total_waste = rule_a["total_waste_usd"] + rule_b["total_waste_usd"] + rule_c["total_waste_usd"] + rule_d["total_waste_usd"]
    data["waste"]["total_waste_usd"] = total_waste
    # Unique waste bounds (same spend can be in multiple rules; these bound the true unique total)
    data["waste"]["unique_waste_lower"], data["waste"]["unique_waste_upper"] = _compute_unique_waste_bounds(data, data["waste"])
    return data["waste"]


def _compute_unique_waste_bounds(data: Dict[str, Any], waste: Dict[str, Any]) -> Tuple[float, float]:
    """
    Compute lower and upper bounds for *unique* wasted spend (each dollar counted at most once).
    Rules use different reports so the same spend can appear in A, B, C, D; we aggregate by
    (Campaign Name, Date) and use:
      lower = sum over cells of max(waste_A, waste_B, waste_C, waste_D)  [at least this much is waste]
      upper = sum over cells of min(total_spend_in_cell, waste_A+...+waste_D)  [at most this much is waste]
    Returns (unique_lower, unique_upper).
    """
    def _ensure_df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    cost_col = "Cost (USD)"
    campaign_col = "Campaign Name"
    date_col = "Date"
    st = _ensure_df(data.get("search_terms_df"))
    geo = _ensure_df(data.get("geographic_df"))
    kw = _ensure_df(data.get("keywords_df"))
    shop = _ensure_df(data.get("shopping_df"))

    # Waste by (Campaign Name, Date) for each rule
    waste_a_cd = pd.Series(dtype=float)
    if not st.empty and campaign_col in st.columns and date_col in st.columns and cost_col in st.columns:
        terms = waste.get("rule_a", {}).get("waste_term_norms", set())
        min_clicks = waste.get("rule_a", {}).get("rule_a_min_clicks_used", 0)
        st = st.copy()
        st["_term_norm"] = st["Search Term"].fillna("").astype(str).str.strip().str.lower()
        clicks_ok = pd.to_numeric(st.get("Clicks", 0), errors="coerce").fillna(0) >= min_clicks
        st["_waste_a"] = st["_term_norm"].isin(terms) & clicks_ok
        waste_a_cd = st[st["_waste_a"]].groupby([campaign_col, date_col])[cost_col].sum()

    waste_b_cd = waste.get("rule_b", {}).get("waste_by_campaign_date", pd.Series(dtype=float))
    if not isinstance(waste_b_cd, pd.Series):
        waste_b_cd = pd.Series(dtype=float)

    waste_c_cd = pd.Series(dtype=float)
    if not kw.empty and campaign_col in kw.columns and date_col in kw.columns and cost_col in kw.columns:
        kws = waste.get("rule_c", {}).get("waste_keywords", set())
        waste_c_cd = kw[kw["Keyword"].astype(str).isin(kws)].groupby([campaign_col, date_col])[cost_col].sum()

    waste_d_cd = pd.Series(dtype=float)
    if not shop.empty and cost_col in shop.columns:
        shop = shop.copy()
        pid_col = "Product Item ID"
        title_col = "Product Title"
        shop["_product_key"] = shop[pid_col].fillna("").astype(str).str.strip()
        shop.loc[shop["_product_key"] == "", "_product_key"] = shop[title_col].fillna("").astype(str).str.strip()
        prods = waste.get("rule_d", {}).get("waste_product_keys", set())
        if campaign_col in shop.columns and date_col in shop.columns:
            waste_d_cd = shop[shop["_product_key"].astype(str).isin(prods)].groupby([campaign_col, date_col])[cost_col].sum()

    # Total spend by (campaign, date) from each source; use max per cell to avoid double-count
    total_geo = geo.groupby([campaign_col, date_col])[cost_col].sum() if not geo.empty and campaign_col in geo.columns and date_col in geo.columns else pd.Series(dtype=float)
    total_kw = kw.groupby([campaign_col, date_col])[cost_col].sum() if not kw.empty and campaign_col in kw.columns and date_col in kw.columns else pd.Series(dtype=float)
    total_st = st.groupby([campaign_col, date_col])[cost_col].sum() if not st.empty and campaign_col in st.columns and date_col in st.columns else pd.Series(dtype=float)
    total_shop = shop.groupby([campaign_col, date_col])[cost_col].sum() if not shop.empty and campaign_col in shop.columns and date_col in shop.columns else pd.Series(dtype=float)

    all_index = waste_a_cd.index.union(waste_b_cd.index).union(waste_c_cd.index).union(waste_d_cd.index).union(total_geo.index).union(total_kw.index).union(total_st.index).union(total_shop.index)
    all_index = all_index.drop_duplicates() if hasattr(all_index, "drop_duplicates") else all_index.unique()

    a = waste_a_cd.reindex(all_index).fillna(0)
    b = waste_b_cd.reindex(all_index).fillna(0)
    c = waste_c_cd.reindex(all_index).fillna(0)
    d = waste_d_cd.reindex(all_index).fillna(0)
    total_cell = pd.concat([
        total_geo.reindex(all_index).fillna(0),
        total_kw.reindex(all_index).fillna(0),
        total_st.reindex(all_index).fillna(0),
        total_shop.reindex(all_index).fillna(0),
    ], axis=1).max(axis=1)

    lower = float((pd.concat([a, b, c, d], axis=1).max(axis=1).fillna(0)).sum())
    sum_cell = pd.concat([a, b, c, d], axis=1).sum(axis=1).fillna(0)
    upper = float(sum_cell.clip(upper=total_cell.fillna(0)).sum())
    return (lower, upper)


# -----------------------------------------------------------------------------
# Wholistic analysis (all clients): gather + analyze each, then combined report
# -----------------------------------------------------------------------------
def _aggregate_wholistic_waste(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Aggregate per-client waste into one combined waste dict and aggregated DataFrames
    for use in wholistic summary, drill-down, and HTML dashboard.
    """
    if not results:
        return {}
    total_a = sum(r["waste"]["rule_a"]["total_waste_usd"] for r in results)
    total_b = sum(r["waste"]["rule_b"]["total_waste_usd"] for r in results)
    total_c = sum(r["waste"]["rule_c"]["total_waste_usd"] for r in results)
    total_d = sum(r["waste"]["rule_d"]["total_waste_usd"] for r in results)
    grand_total = total_a + total_b + total_c + total_d
    n_terms = sum(r["waste"]["rule_a"]["n_terms_waste"] for r in results)
    n_keywords_c = sum(r["waste"]["rule_c"]["n_keywords_waste"] for r in results)
    n_products = sum(r["waste"]["rule_d"]["n_products_waste"] for r in results)

    def _concat_and_agg(dfs: List[pd.DataFrame], group_col: str, cost_col: str = "Cost (USD)", top_n: int = 100) -> pd.DataFrame:
        out = [df for df in dfs if df is not None and isinstance(df, pd.DataFrame) and not df.empty and group_col in df.columns and cost_col in df.columns]
        if not out:
            return pd.DataFrame()
        combined = pd.concat(out, ignore_index=True)
        if cost_col not in combined.columns:
            return pd.DataFrame()
        agg = combined.groupby(group_col, as_index=False)[cost_col].sum()
        agg = agg.sort_values(cost_col, ascending=False).head(top_n)
        return agg

    dfs_a = [r["waste"]["rule_a"].get("top_drivers_df") for r in results]
    label_a = "Search Term" if dfs_a and any(df is not None and "Search Term" in (df.columns if hasattr(df, "columns") else []) for df in dfs_a) else (dfs_a[0].columns[0] if dfs_a and dfs_a[0] is not None and not dfs_a[0].empty else "Search Term")
    top_a = _concat_and_agg([d for d in dfs_a if d is not None and not d.empty], label_a, top_n=100)

    dfs_bc = [r["waste"]["rule_b"].get("by_country_df") for r in results]
    top_bc = _concat_and_agg([d for d in dfs_bc if d is not None and not d.empty], "Country Code", top_n=50)
    dfs_bs = [r["waste"]["rule_b"].get("by_state_df") for r in results]
    top_bs = _concat_and_agg([d for d in dfs_bs if d is not None and not d.empty], "State Code", top_n=50)
    dfs_bcamp = [r["waste"]["rule_b"].get("top_campaigns_df") for r in results]
    top_bcamp = _concat_and_agg([d for d in dfs_bcamp if d is not None and not d.empty], "Campaign Name", top_n=50)
    # When Rule B waste tables are empty, use total spend from all clients' geographic_df
    geo_dfs = [r.get("geographic_df") for r in results if r.get("geographic_df") is not None and isinstance(r.get("geographic_df"), pd.DataFrame) and not r.get("geographic_df").empty]
    if geo_dfs:
        combined_geo = pd.concat(geo_dfs, ignore_index=True)
        if "Cost (USD)" in combined_geo.columns:
            if top_bc.empty and "Country Code" in combined_geo.columns:
                top_bc = combined_geo.groupby("Country Code", as_index=False)["Cost (USD)"].sum().sort_values("Cost (USD)", ascending=False).head(50)
            if top_bs.empty and "State Code" in combined_geo.columns:
                has_state = (combined_geo["State Code"].fillna("").astype(str).str.strip() != "")
                if has_state.any():
                    top_bs = combined_geo.loc[has_state].groupby("State Code", as_index=False)["Cost (USD)"].sum()
                    top_bs = top_bs[top_bs["State Code"].astype(str).str.strip() != ""].sort_values("Cost (USD)", ascending=False).head(50)
            if top_bcamp.empty and "Campaign Name" in combined_geo.columns:
                top_bcamp = combined_geo.groupby("Campaign Name", as_index=False)["Cost (USD)"].sum().sort_values("Cost (USD)", ascending=False).head(50)

    dfs_d = [r["waste"]["rule_d"].get("top_drivers_df") for r in results]
    label_d = "Product" if dfs_d and any(df is not None and "Product" in (df.columns if hasattr(df, "columns") else []) for df in dfs_d) else (dfs_d[0].columns[0] if dfs_d and dfs_d[0] is not None and not dfs_d[0].empty else "Product")
    top_d = _concat_and_agg([d for d in dfs_d if d is not None and not d.empty], label_d, top_n=100)

    dfs_c = [r["waste"]["rule_c"].get("top_drivers_df") for r in results]
    top_c = _concat_and_agg([d for d in dfs_c if d is not None and not d.empty], "Keyword", top_n=100) if dfs_c else pd.DataFrame()

    # Build waste-like structure for report writers
    first = results[0]["waste"]
    return {
        "total_waste_usd": grand_total,
        "target_countries": first.get("target_countries", []),
        "rule_a": {
            "total_waste_usd": total_a,
            "pct_of_search_spend": 0.0,
            "n_terms_waste": n_terms,
            "top_drivers_df": top_a.rename(columns={label_a: "Search Term"}) if not top_a.empty and label_a != "Search Term" else top_a,
        },
        "rule_b": {
            "total_waste_usd": total_b,
            "pct_of_geo_spend": 0.0,
            "target_states_used": first["rule_b"].get("target_states_used", []),
            "by_country_df": top_bc,
            "by_state_df": top_bs,
            "top_campaigns_df": top_bcamp,
        },
        "rule_c": {
            "total_waste_usd": total_c,
            "pct_of_keyword_spend": 0.0,
            "n_keywords_waste": n_keywords_c,
            "top_drivers_df": top_c,
        },
        "rule_d": {
            "total_waste_usd": total_d,
            "pct_of_product_spend": 0.0,
            "n_products_waste": n_products,
            "top_drivers_df": top_d.rename(columns={label_d: "Product"}) if not top_d.empty and label_d != "Product" else top_d,
        },
    }


def _prefix_campaign_name_df(df: pd.DataFrame, client_label: str) -> pd.DataFrame:
    """Prefix Campaign Name so portfolio concat does not collapse different accounts."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return df if df is not None else pd.DataFrame()
    out = df.copy()
    if "Campaign Name" in out.columns:
        pref = f"[{client_label}] "
        out["Campaign Name"] = pref + out["Campaign Name"].astype(str)
    return out


def _concat_portfolio_source_data(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Merge per-client gathered data into one dict for the same HTML pipeline as single-client.
    Each result must include full 'data' from gather_all_data.
    """
    err_accum: Dict[str, List[str]] = {
        "search_terms": [],
        "geographic": [],
        "keywords": [],
        "shopping": [],
        "asset_groups": [],
    }
    st_l = []
    geo_l = []
    kw_l = []
    shop_l = []
    ag_l = []
    start_date = end_date = None
    customer_ids = []
    for r in results:
        lbl = str(r.get("client_label") or "Unknown")
        d = r.get("data")
        if not isinstance(d, dict):
            continue
        if start_date is None:
            start_date = d.get("start_date")
            end_date = d.get("end_date")
        cid = str(r.get("customer_id") or d.get("customer_id") or "")
        if cid:
            customer_ids.append(cid)
        for key, bucket in [
            ("search_terms_df", st_l),
            ("geographic_df", geo_l),
            ("keywords_df", kw_l),
            ("shopping_df", shop_l),
            ("asset_groups_df", ag_l),
        ]:
            df = d.get(key)
            if isinstance(df, pd.DataFrame) and not df.empty:
                bucket.append(_prefix_campaign_name_df(df, lbl))
        errs = d.get("errors") or {}
        for k in err_accum:
            e = (errs.get(k) if isinstance(errs, dict) else None) or ""
            if str(e).strip():
                err_accum[k].append(f"{lbl}: {e}")

    def _cat(parts: List[pd.DataFrame]) -> pd.DataFrame:
        if not parts:
            return pd.DataFrame()
        return pd.concat(parts, ignore_index=True)

    out: Dict[str, Any] = {
        "search_terms_df": _cat(st_l),
        "geographic_df": _cat(geo_l),
        "keywords_df": _cat(kw_l),
        "shopping_df": _cat(shop_l),
        "asset_groups_df": _cat(ag_l),
        "errors": {k: ("; ".join(v) if v else None) for k, v in err_accum.items()},
        "start_date": start_date,
        "end_date": end_date,
        "customer_id": ", ".join(customer_ids[:5]) + ("…" if len(customer_ids) > 5 else ""),
    }
    return out


def _build_portfolio_waste_for_html(
    results: List[Dict[str, Any]],
    data_combined: Dict[str, Any],
    waste_agg: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Waste dict compatible with write_html_report. Rule B uses per-client targets (aggregated);
    Rules A, C, D use combined data (prefixed campaigns) so charts/tables match single-client form.
    """
    def _df(x: Any) -> pd.DataFrame:
        return x if isinstance(x, pd.DataFrame) else pd.DataFrame()

    ra = compute_rule_a_waste(_df(data_combined.get("search_terms_df")))
    rb_agg = waste_agg.get("rule_b") or {}
    total_b = float(sum(float(r["waste"]["rule_b"]["total_waste_usd"]) for r in results))
    geo_df = data_combined.get("geographic_df")
    total_geo = float(geo_df["Cost (USD)"].sum()) if isinstance(geo_df, pd.DataFrame) and not geo_df.empty and "Cost (USD)" in geo_df.columns else 0.0
    pct_b = (100.0 * total_b / total_geo) if total_geo > 0 else 0.0

    wbd_parts: List[pd.Series] = []
    for r in results:
        lbl = str(r.get("client_label") or "?")
        wser = r.get("waste", {}).get("rule_b", {}).get("waste_by_campaign_date")
        if not isinstance(wser, pd.Series) or wser.empty:
            continue
        if isinstance(wser.index, pd.MultiIndex) and wser.index.nlevels >= 2:
            new_tuples = []
            for tup in wser.index:
                c0 = f"[{lbl}] {tup[0]}" if len(tup) > 0 else tup[0]
                rest = tuple([c0] + list(tup[1:]))
                new_tuples.append(rest)
            idx = pd.MultiIndex.from_tuples(new_tuples, names=wser.index.names)
            wbd_parts.append(pd.Series(wser.values, index=idx))
        else:
            wbd_parts.append(wser)
    waste_by_cd = pd.concat(wbd_parts) if wbd_parts else pd.Series(dtype=float)

    rule_b: Dict[str, Any] = {
        "total_waste_usd": total_b,
        "pct_of_geo_spend": pct_b,
        "by_country_df": rb_agg.get("by_country_df") if isinstance(rb_agg.get("by_country_df"), pd.DataFrame) else pd.DataFrame(),
        "by_state_df": rb_agg.get("by_state_df") if isinstance(rb_agg.get("by_state_df"), pd.DataFrame) else pd.DataFrame(),
        "top_campaigns_df": rb_agg.get("top_campaigns_df") if isinstance(rb_agg.get("top_campaigns_df"), pd.DataFrame) else pd.DataFrame(),
        "total_geo_spend": total_geo,
        "target_states_used": [],
        "waste_by_campaign_date": waste_by_cd,
    }
    rc = compute_rule_c_waste(_df(data_combined.get("keywords_df")))
    rd = compute_rule_d_waste(_df(data_combined.get("shopping_df")))

    waste: Dict[str, Any] = {
        "rule_a": ra,
        "rule_b": rule_b,
        "rule_c": rc,
        "rule_d": rd,
        "target_countries": ["(per account in Rule B)"],
    }
    waste["total_waste_usd"] = (
        float(ra["total_waste_usd"])
        + total_b
        + float(rc["total_waste_usd"])
        + float(rd["total_waste_usd"])
    )
    waste["unique_waste_lower"], waste["unique_waste_upper"] = _compute_unique_waste_bounds(data_combined, waste)
    return waste


def _wholistic_client_order_and_results_map(
    results: List[Dict[str, Any]],
) -> Tuple[List[Tuple[str, str]], Dict[str, Dict[str, Any]]]:
    """(label, customer_id) in DEFAULT_CLIENT_IDS order; map label -> result row."""
    results_by_label = {r["client_label"]: r for r in results}
    client_order: List[Tuple[str, str]] = []
    for label, cid_raw in DEFAULT_CLIENT_IDS.items():
        cid_disp = _resolve_customer_id(str(cid_raw)) or _resolve_customer_id(label) or str(cid_raw)
        client_order.append((label, cid_disp))
    return client_order, results_by_label


def _portfolio_by_client_table_html(
    ts_run: str,
    client_order: List[Tuple[str, str]],
    results_by_label: Dict[str, Dict[str, Any]],
) -> str:
    """
    Wholistic block: table + dropdown. Every configured client appears in the select;
    clients without a successful run show a disabled option. Per-client HTML must sit
    beside this file (WastedSpend_Report_<Client>_<ts>.html).
    """
    rows: List[str] = []
    opt_lines: List[str] = [
        '<option value="">Portfolio — all accounts merged (dashboard below)</option>',
    ]
    n_ok = 0
    for label, cid_disp in client_order:
        r = results_by_label.get(label)
        if r:
            n_ok += 1
            w = r["waste"]
            rows.append(
                f"<tr><td>{html.escape(label)}</td><td>{html.escape(str(r['customer_id']))}</td>"
                f"<td>${w['rule_a']['total_waste_usd']:,.2f}</td><td>${w['rule_b']['total_waste_usd']:,.2f}</td>"
                f"<td>${w['rule_c']['total_waste_usd']:,.2f}</td><td>${w['rule_d']['total_waste_usd']:,.2f}</td>"
                f"<td>${w['total_waste_usd']:,.2f}</td></tr>"
            )
            fn = f"WastedSpend_Report_{_safe_client_label(label)}_{ts_run}.html"
            opt_lines.append(
                f'<option value="{html.escape(fn)}">{html.escape(label)}</option>'
            )
        else:
            rows.append(
                f"<tr><td>{html.escape(label)}</td><td>{html.escape(str(cid_disp))}</td>"
                f'<td colspan="5" style="text-align:center;color:#a0aec0;font-size:12px;">'
                f"No report (skipped or error)</td></tr>"
            )
            opt_lines.append(
                f'<option disabled value="">{html.escape(label)} — no report this run</option>'
            )
    options_html = "\n        ".join(opt_lines)
    n_all = len(client_order)
    return f"""
    <section class="wholistic-portfolio-nav" style="background:#f7fafc;border:1px solid #e2e8f0;border-radius:8px;padding:16px 20px;margin-bottom:20px;">
      <h2 style="margin:0 0 8px 0;font-size:17px;color:#1a365d;">Wholistic — all clients</h2>
      <p style="font-size:13px;color:#4a5568;margin:0 0 12px 0;">
        <strong>{n_ok}</strong> of <strong>{n_all}</strong> configured clients have a report this run.
        Use the dropdown to open any account&apos;s full dashboard. The default view is the <strong>merged portfolio</strong> below.
      </p>
      <p style="font-size:13px;color:#4a5568;margin:0 0 12px 0;">Rule B in the merged view uses each account&apos;s geo targets; Rules A/C/D use combined data.</p>
      <div style="overflow-x:auto;">
      <table style="font-size:13px;"><thead><tr><th>Client</th><th>Customer ID</th><th>Rule A</th><th>Rule B</th><th>Rule C</th><th>Rule D</th><th>Total</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
      </div>
      <div style="margin-top:18px;padding:14px 16px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;">
        <label for="portfolioClientSelect" style="font-weight:600;color:#1a365d;display:block;margin-bottom:8px;font-size:14px;">Select client report</label>
        <select id="portfolioClientSelect" aria-label="Portfolio merged view or single-client report" style="font-size:15px;padding:10px 14px;min-width:min(100%,520px);max-width:100%;border:1px solid #cbd5e0;border-radius:6px;">
        {options_html}
        </select>
        <p style="font-size:12px;color:#718096;margin:10px 0 0 0;line-height:1.45;">
          <strong>Portfolio — all accounts merged</strong> shows the combined dashboard below.
          Choosing a client loads <code style="font-size:11px;">WastedSpend_Report_*.html</code> from this same folder (<code style="font-size:11px;">{html.escape(ts_run)}</code>).
        </p>
      </div>
    </section>"""


# Shared by wholistic HTML (main + fallback): toggle merged dashboard vs per-client iframe
PORTFOLIO_CLIENT_IFRAME_JS = r"""
    (function() {
      var pcs = document.getElementById('portfolioClientSelect');
      var pmd = document.getElementById('portfolio-merged-dashboard');
      var pcw = document.getElementById('portfolio-client-wrap');
      var ifr = document.getElementById('portfolioClientIframe');
      if (!pcs || !pmd || !pcw || !ifr) return;
      pcs.addEventListener('change', function() {
        var v = (pcs.value || '').trim();
        if (!v) {
          pmd.style.display = '';
          pcw.style.display = 'none';
          ifr.src = 'about:blank';
        } else {
          pmd.style.display = 'none';
          pcw.style.display = 'block';
          ifr.src = v;
        }
      });
    })();
"""


def _write_wholistic_fallback_html(
    path_html: Path,
    *,
    preamble_html: str,
    start_date: date,
    end_date: date,
    ts_run: str,
    error_msg: str,
) -> None:
    """When merged portfolio write_html_report fails: still ship wholistic page with client dropdown + iframe."""
    err_esc = html.escape(str(error_msg))
    path_html.write_text(
        f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Wasted Spend — Wholistic (all clients)</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 0; padding: 24px; background: #f5f5f5; color: #1a202c; }}
    .container {{ max-width: 1000px; margin: 0 auto; background: #fff; padding: 24px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
    h1 {{ margin: 0 0 8px 0; font-size: 22px; color: #1a365d; }}
    .meta {{ color: #4a5568; font-size: 14px; margin-bottom: 16px; }}
    .err {{ background: #fff5f5; border: 1px solid #feb2b2; color: #742a2a; padding: 14px 16px; border-radius: 8px; margin-bottom: 16px; font-size: 14px; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Wasted Spend — Wholistic (all clients)</h1>
    <p class="meta">Date range: {html.escape(str(start_date))} to {html.escape(str(end_date))} · Run ID {html.escape(ts_run)}</p>
    <div class="err"><strong>Merged portfolio dashboard failed to generate.</strong><br/>{err_esc}<br/><br/>Use the client dropdown below to open each account&apos;s report (if that client completed successfully).</div>
{preamble_html}
    <div id="portfolio-merged-dashboard">
      <p style="color:#718096;font-size:14px;">Select a client above to load that account&apos;s HTML in the frame.</p>
    </div>
    <div id="portfolio-client-wrap" style="display:none;margin-top:12px;">
      <p style="font-size:13px;color:#4a5568;margin:0 0 10px 0;">Client dashboard (embedded).</p>
      <iframe id="portfolioClientIframe" title="Selected client Wasted Spend report" style="width:100%;min-height:85vh;border:1px solid #cbd5e0;border-radius:8px;background:#fff;"></iframe>
    </div>
  </div>
  <script>
{PORTFOLIO_CLIENT_IFRAME_JS}
  </script>
</body>
</html>""",
        encoding="utf-8",
    )


def _write_wholistic_html_dashboard(
    waste_agg: Dict[str, Any],
    by_client: List[Dict[str, Any]],
    start_date: date,
    end_date: date,
    total_a: float,
    total_b: float,
    total_c: float,
    total_d: float,
    grand_total: float,
    path_html: Path,
    report_timestamp: str,
) -> None:
    """Write full wholistic HTML dashboard (portfolio roll-up). Per-client full dashboards are separate files."""
    wa = waste_agg["rule_a"]
    wb = waste_agg["rule_b"]
    wc = waste_agg["rule_c"]
    wd = waste_agg["rule_d"]

    def _top_n(df: Optional[pd.DataFrame], cost_col: str, label_col: str, n: int = 12) -> Tuple[List[str], List[float]]:
        if df is None or not isinstance(df, pd.DataFrame) or df.empty or cost_col not in df.columns:
            return [], []
        lcol = label_col if label_col in df.columns else (df.columns[0] if len(df.columns) else "")
        if not lcol:
            return [], []
        df = df.nlargest(n, cost_col)
        return [str(x)[:50] for x in df[lcol].tolist()], [round(float(x), 2) for x in df[cost_col].tolist()]

    labels_by_rule = ["Rule A", "Rule B", "Rule C", "Rule D"]
    values_by_rule = [round(wa["total_waste_usd"], 2), round(wb["total_waste_usd"], 2), round(wc["total_waste_usd"], 2), round(wd["total_waste_usd"], 2)]
    top_terms_labels, top_terms_values = _top_n(wa.get("top_drivers_df"), "Cost (USD)", "Search Term", 15)
    by_country_labels, by_country_values = _top_n(wb.get("by_country_df"), "Cost (USD)", "Country Code", 10)
    by_state_labels, by_state_values = _top_n(wb.get("by_state_df"), "Cost (USD)", "State Code", 10)
    top_c_labels, top_c_values = _top_n(wc.get("top_drivers_df"), "Cost (USD)", "Keyword", 15)
    top_products_labels, top_products_values = _top_n(wd.get("top_drivers_df"), "Cost (USD)", "Product", 12)

    chart_data = {
        "by_rule": {"labels": labels_by_rule, "values": values_by_rule},
        "rule_a_terms": {"labels": top_terms_labels, "values": top_terms_values},
        "rule_b_countries": {"labels": by_country_labels, "values": by_country_values},
        "rule_b_states": {"labels": by_state_labels, "values": by_state_values},
        "rule_b_geo_merged": _merge_rule_b_geo_chart(
            by_country_labels, by_country_values, by_state_labels, by_state_values
        ),
        "rule_c_keywords": {"labels": top_c_labels, "values": top_c_values},
        "rule_d_products": {"labels": top_products_labels, "values": top_products_values},
    }
    chart_data_js = json.dumps(chart_data)

    def _table_rows(df: Optional[pd.DataFrame], max_rows: int = 50) -> str:
        if df is None or not isinstance(df, pd.DataFrame) or df.empty:
            return "<tr><td colspan='10'>No data</td></tr>"
        df = df.head(max_rows)
        cols = list(df.columns)
        return "\n".join(
            "<tr>"
            + "".join(f"<td>{_format_report_table_cell(r[c], str(c))}</td>" for c in cols)
            + "</tr>"
            for _, r in df.iterrows()
        )

    def _table_header(df: pd.DataFrame) -> str:
        return "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)

    df_a = wa.get("top_drivers_df")
    df_bc = wb.get("by_country_df")
    df_bs = wb.get("by_state_df")
    df_bcamp = wb.get("top_campaigns_df")
    df_c = wc.get("top_drivers_df")
    df_d = wd.get("top_drivers_df")
    header_a = _table_header(df_a) if df_a is not None and not df_a.empty else "<th>Search Term</th><th>Cost (USD)</th>"
    header_bc = _table_header(df_bc) if df_bc is not None and not df_bc.empty else "<th>Country Code</th><th>Cost (USD)</th>"
    header_bs = _table_header(df_bs) if df_bs is not None and not df_bs.empty else "<th>State Code</th><th>Cost (USD)</th>"
    header_bcamp = _table_header(df_bcamp) if df_bcamp is not None and not df_bcamp.empty else "<th>Campaign Name</th><th>Cost (USD)</th>"
    header_c = _table_header(df_c) if df_c is not None and not df_c.empty else "<th>Keyword</th><th>Cost (USD)</th><th>ROAS</th>"
    header_d = _table_header(df_d) if df_d is not None and not df_d.empty else "<th>Product</th><th>Cost (USD)</th>"

    rows_by_client = "".join(
        f"<tr><td>{html.escape(r['client_label'])}</td><td>{r['customer_id']}</td>"
        f"<td>${r['waste']['rule_a']['total_waste_usd']:,.2f}</td><td>${r['waste']['rule_b']['total_waste_usd']:,.2f}</td>"
        f"<td>${r['waste']['rule_c']['total_waste_usd']:,.2f}</td><td>${r['waste']['rule_d']['total_waste_usd']:,.2f}</td><td>${r['waste']['total_waste_usd']:,.2f}</td></tr>"
        for r in by_client
    )

    def _safe_client_id(label: str, cid: Any) -> str:
        s = re.sub(r"[^a-zA-Z0-9]+", "_", str(label)).strip("_")
        return s or f"client_{cid}"

    # Per-view data for dropdown: "All" + one entry per client (cards, chart data, table HTML)
    views: Dict[str, Dict[str, Any]] = {}
    # All (combined)
    views["All"] = {
        "label": "All (combined)",
        "total": grand_total,
        "rule_a": wa["total_waste_usd"],
        "rule_b": wb["total_waste_usd"],
        "rule_c": wc["total_waste_usd"],
        "rule_d": wd["total_waste_usd"],
        "rule_a_meta": f"{wa['n_terms_waste']:,} terms (aggregated) · Data-driven threshold per client (α={RULE_A_ALPHA})",
        "rule_c_meta": f"{wc.get('n_keywords_waste', 0):,} keywords below account ROAS (aggregated)",
        "rule_d_meta": f"{wd['n_products_waste']:,} products (aggregated)",
        "chart": chart_data,
        "tables": {
            "rule_a": _table_rows(df_a),
            "rule_b_country": _table_rows(df_bc),
            "rule_b_state": _table_rows(df_bs),
            "rule_c": _table_rows(df_c),
            "rule_b_campaign": _table_rows(df_bcamp),
            "rule_d": _table_rows(df_d),
        },
    }
    for r in by_client:
        cid = _safe_client_id(r["client_label"], r["customer_id"])
        rw = r["waste"]
        ra, rb, rc, rd = rw["rule_a"], rw["rule_b"], rw["rule_c"], rw["rule_d"]
        top_terms_l, top_terms_v = _top_n(ra.get("top_drivers_df"), "Cost (USD)", "Search Term", 15)
        by_country_l, by_country_v = _top_n(rb.get("by_country_df"), "Cost (USD)", "Country Code", 10)
        by_state_l, by_state_v = _top_n(rb.get("by_state_df"), "Cost (USD)", "State Code", 10)
        top_ck_l, top_ck_v = _top_n(rc.get("top_drivers_df"), "Cost (USD)", "Keyword", 15)
        top_prod_l, top_prod_v = _top_n(rd.get("top_drivers_df"), "Cost (USD)", "Product", 12)
        views[cid] = {
            "label": r["client_label"],
            "total": rw["total_waste_usd"],
            "rule_a": ra["total_waste_usd"],
            "rule_b": rb["total_waste_usd"],
            "rule_c": rc["total_waste_usd"],
            "rule_d": rd["total_waste_usd"],
            "rule_a_meta": f"{ra.get('n_terms_waste', 0):,} terms · Data-driven threshold (α={RULE_A_ALPHA})",
            "rule_c_meta": f"{rc.get('n_keywords_waste', 0):,} keywords below account ROAS",
            "rule_d_meta": f"{rd.get('n_products_waste', 0):,} products",
            "chart": {
                "by_rule": {"labels": labels_by_rule, "values": [round(ra["total_waste_usd"], 2), round(rb["total_waste_usd"], 2), round(rc["total_waste_usd"], 2), round(rd["total_waste_usd"], 2)]},
                "rule_a_terms": {"labels": top_terms_l, "values": top_terms_v},
                "rule_b_countries": {"labels": by_country_l, "values": by_country_v},
                "rule_b_states": {"labels": by_state_l, "values": by_state_v},
                "rule_b_geo_merged": _merge_rule_b_geo_chart(by_country_l, by_country_v, by_state_l, by_state_v),
                "rule_c_keywords": {"labels": top_ck_l, "values": top_ck_v},
                "rule_d_products": {"labels": top_prod_l, "values": top_prod_v},
            },
            "tables": {
                "rule_a": _table_rows(ra.get("top_drivers_df")),
                "rule_b_country": _table_rows(rb.get("by_country_df")),
                "rule_b_state": _table_rows(rb.get("by_state_df")),
                "rule_c": _table_rows(rc.get("top_drivers_df")),
                "rule_b_campaign": _table_rows(rb.get("top_campaigns_df")),
                "rule_d": _table_rows(rd.get("top_drivers_df")),
            },
        }

    def _broad_wholistic_block(
        rw: Dict[str, Any],
        stat_chart: Dict[str, Any],
        stat_tables: Dict[str, Any],
        label: str,
    ) -> Dict[str, Any]:
        t, a, b, c, d = _wholistic_broad_dollars(rw)
        w = rw
        return {
            "label": label,
            "total": t,
            "rule_a": a,
            "rule_b": b,
            "rule_c": c,
            "rule_d": d,
            "rule_a_meta": f"{int(w['rule_a'].get('n_terms_raw_zero_conv') or 0):,} terms (all zero-conv)",
            "rule_c_meta": f"{int(w['rule_c'].get('n_keywords_waste') or 0):,} keywords below account ROAS",
            "rule_d_meta": f"{int(w['rule_d'].get('n_products_raw_zero_conv') or 0):,} products (all zero-conv)",
            "chart": {
                "by_rule": {
                    "labels": labels_by_rule,
                    "values": [round(a, 2), round(b, 2), round(c, 2), round(d, 2)],
                },
                "rule_a_terms": stat_chart["rule_a_terms"],
                "rule_b_countries": stat_chart["rule_b_countries"],
                "rule_b_states": stat_chart.get("rule_b_states") or {"labels": [], "values": []},
                "rule_b_geo_merged": stat_chart.get("rule_b_geo_merged")
                or _merge_rule_b_geo_chart(
                    stat_chart["rule_b_countries"]["labels"],
                    stat_chart["rule_b_countries"]["values"],
                    (stat_chart.get("rule_b_states") or {}).get("labels") or [],
                    (stat_chart.get("rule_b_states") or {}).get("values") or [],
                ),
                "rule_c_keywords": stat_chart.get("rule_c_keywords") or {"labels": [], "values": []},
                "rule_d_products": stat_chart["rule_d_products"],
            },
            "tables": stat_tables,
        }

    all_broad = [_wholistic_broad_dollars(r["waste"]) for r in by_client]

    def _sb(idx: int) -> float:
        return float(sum(x[idx] for x in all_broad)) if all_broad else 0.0

    stat_all = views["All"]
    broad_all: Dict[str, Any] = {
        "label": "All (combined)",
        "total": _sb(0),
        "rule_a": _sb(1),
        "rule_b": _sb(2),
        "rule_c": _sb(3),
        "rule_d": _sb(4),
        "rule_a_meta": f"{sum(int(r['waste']['rule_a'].get('n_terms_raw_zero_conv') or 0) for r in by_client):,} zero-conv term rows (aggregated)",
        "rule_c_meta": f"{wc.get('n_keywords_waste', 0):,} keywords below account ROAS (aggregated)",
        "rule_d_meta": f"{sum(int(r['waste']['rule_d'].get('n_products_raw_zero_conv') or 0) for r in by_client):,} zero-conv products (aggregated)",
        "chart": {
            "by_rule": {
                "labels": labels_by_rule,
                "values": [round(_sb(1), 2), round(_sb(2), 2), round(_sb(3), 2), round(_sb(4), 2)],
            },
            "rule_a_terms": stat_all["chart"]["rule_a_terms"],
            "rule_b_countries": stat_all["chart"]["rule_b_countries"],
            "rule_b_states": stat_all["chart"].get("rule_b_states") or {"labels": [], "values": []},
            "rule_b_geo_merged": stat_all["chart"].get("rule_b_geo_merged")
            or _merge_rule_b_geo_chart(
                stat_all["chart"]["rule_b_countries"]["labels"],
                stat_all["chart"]["rule_b_countries"]["values"],
                (stat_all["chart"].get("rule_b_states") or {}).get("labels") or [],
                (stat_all["chart"].get("rule_b_states") or {}).get("values") or [],
            ),
            "rule_c_keywords": stat_all["chart"].get("rule_c_keywords") or {"labels": [], "values": []},
            "rule_d_products": stat_all["chart"]["rule_d_products"],
        },
        "tables": stat_all["tables"],
    }
    client_flat = {cid: views[cid] for cid in views if cid != "All"}
    views_nested: Dict[str, Any] = {"All": {"stat": stat_all, "broad": broad_all}}
    for cid, sv in client_flat.items():
        r = next((x for x in by_client if _safe_client_id(x["client_label"], x["customer_id"]) == cid), None)
        if r:
            views_nested[cid] = {
                "stat": sv,
                "broad": _broad_wholistic_block(r["waste"], sv["chart"], sv["tables"], sv["label"]),
            }
        else:
            views_nested[cid] = {"stat": sv, "broad": sv}

    def _rule_b_active_flag(x: Any) -> bool:
        return float(x or 0) > 1e-6

    views = views_nested
    views["All"]["stat"]["rule_b_active"] = _rule_b_active_flag(wb["total_waste_usd"])
    views["All"]["broad"]["rule_b_active"] = _rule_b_active_flag(views["All"]["broad"]["rule_b"])
    for _cid in views:
        if _cid == "All":
            continue
        views[_cid]["stat"]["rule_b_active"] = _rule_b_active_flag(views[_cid]["stat"]["rule_b"])
        views[_cid]["broad"]["rule_b_active"] = _rule_b_active_flag(views[_cid]["broad"]["rule_b"])
    views_js = json.dumps(views)
    client_options_html = "".join(
        f'<option value="{html.escape(cid)}">{html.escape(views[cid]["stat"]["label"])}</option>'
        for cid in views if cid != "All"
    )
    date_esc = html.escape(f"{start_date} to {end_date}")
    ts_esc = html.escape(report_timestamp)

    def _per_client_report_filename(label: str) -> str:
        return f"WastedSpend_Report_{_safe_client_label(label)}_{report_timestamp}.html"

    per_client_links_html = "".join(
        f'<li style="margin:6px 0;"><a href="{html.escape(_per_client_report_filename(r["client_label"]))}">'
        f'{html.escape(r["client_label"])}</a>'
        f' <span style="color:#718096;font-size:12px;"> — full dashboard (daily charts, investigation, CSV links)</span></li>'
        for r in by_client
    )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Wasted Spend — Wholistic (All Clients)</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 24px; background: #f5f5f5; }}
    .container {{ max-width: 1000px; margin: 0 auto; }}
    h1 {{ color: #1a1a1a; margin-bottom: 8px; }}
    .meta {{ color: #666; font-size: 14px; margin-bottom: 24px; }}
    .cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 32px; }}
    .card {{ background: #fff; border-radius: 8px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,.1); min-width: 180px; }}
    .card h3 {{ margin: 0 0 8px 0; font-size: 14px; color: #666; }}
    .card .value {{ font-size: 24px; font-weight: 600; color: #c00; }}
    .card.total .value {{ color: #1a1a1a; }}
    .chart-row {{ display: flex; flex-wrap: wrap; gap: 24px; margin-bottom: 32px; }}
    .chart-box {{ background: #fff; border-radius: 8px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,.1); flex: 1; min-width: 280px; }}
    .chart-box h3 {{ margin: 0 0 16px 0; font-size: 16px; }}
    .chart-box canvas {{ max-height: 260px; }}
    section {{ background: #fff; border-radius: 8px; padding: 20px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    section h2 {{ margin: 0 0 16px 0; font-size: 18px; border-bottom: 1px solid #eee; padding-bottom: 8px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #eee; }}
    th {{ background: #f9f9f9; }}
    td:nth-child(n+3) {{ text-align: right; }}
    .total-row {{ font-weight: 600; background: #f9f9f9; }}
    .cta {{ background: #1a365d; color: #fff; border-radius: 8px; padding: 24px; margin-top: 24px; }}
    .cta h2 {{ color: #fff; border: none; }}
    .cta form {{ display: grid; gap: 12px; max-width: 400px; }}
    .cta label {{ display: block; font-size: 12px; opacity: .9; }}
    .cta input {{ padding: 8px 12px; border: none; border-radius: 4px; }}
    .cta button {{ padding: 12px 24px; background: #e53e3e; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; }}
    .cta button:hover {{ background: #c53030; }}
    #confirm {{ margin-top: 12px; padding: 12px; background: rgba(255,255,255,.2); border-radius: 6px; display: none; }}
    .report-table-fold {{ margin: 12px 0 16px 0; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; background: #fff; }}
    .report-table-fold > summary {{ list-style: none; cursor: pointer; padding: 12px 16px; font-weight: 600; color: #1a365d; background: #edf2f7; user-select: none; font-size: 14px; }}
    .report-table-fold > summary::-webkit-details-marker {{ display: none; }}
    .report-table-fold > summary::before {{ content: '▶ '; font-size: 10px; opacity: .65; margin-right: 6px; }}
    .report-table-fold[open] > summary::before {{ content: '▼ '; }}
    .report-table-fold[open] > summary {{ border-bottom: 1px solid #e2e8f0; margin-bottom: 0; }}
    .report-table-fold .report-table-inner {{ overflow-x: auto; padding: 4px 8px 12px 8px; }}
    .report-table-fold table {{ margin-top: 0; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>Wasted Spend Report — Wholistic (All Clients)</h1>
    <p class="meta">Date range: {date_esc} · {len(by_client)} clients · Aggregated totals and drill-downs</p>
    <p class="meta" style="font-size:13px;color:#2c5282;background:#ebf8ff;padding:12px 16px;border-radius:8px;border:1px solid #90cdf4;margin-bottom:16px;line-height:1.5;">
      <strong>Build {HTML_REPORT_BUILD}</strong><br/>
      This HTML is the <em>portfolio</em> view (combined metrics + client dropdown). Each account also gets a separate
      <strong>WastedSpend_Report_…_{ts_esc}.html</strong> in this folder with the same layout as a single-client run
      (Rule A/D over time, investigation tables, etc.). Use the links below if the wholistic page looks different — that is expected.
    </p>
    <section style="background:#f7fafc;border:1px solid #e2e8f0;border-radius:8px;padding:16px 20px;margin-bottom:20px;">
      <h2 style="margin:0 0 10px 0;font-size:16px;">Full dashboard per client (this run)</h2>
      <ul style="margin:0;padding-left:20px;">{per_client_links_html}</ul>
    </section>
    <p class="meta" style="margin-bottom:8px;">
      <label for="clientSelect">Client: </label>
      <select id="clientSelect" style="font-size:14px;padding:6px 10px;min-width:220px;">
        <option value="All">All (combined)</option>
        {client_options_html}
      </select>
    </p>
    <p class="meta" style="margin-bottom:16px;">
      <label for="spendTypeWholistic">Spend recognition: </label>
      <select id="spendTypeWholistic" style="font-size:14px;padding:6px 10px;min-width:280px;">
        <option value="stat" selected>Statistical — min-clicks / $0 conv. value</option>
        <option value="broad">Broad — raw zero-conv + below-ROAS keywords + geo</option>
      </select>
    </p>
    <p id="whNotesBroad" style="display:none;font-size:12px;color:#744210;margin:-8px 0 16px 0;padding:8px 12px;background:#fff8e6;border-radius:6px;border:1px solid #f6ad3a;">Cards and <strong>waste-by-rule</strong> bar use <strong>broad</strong> definitions. Term/product charts still show aggregated <strong>statistical</strong> drill-downs (same as single-client statistical charts).</p>

    <div class="cards">
      <div class="card total">
        <h3>Total (selected view)</h3>
        <div class="value" id="cardTotal">${grand_total:,.2f}</div>
        <p id="cardTotalSub" style="margin:8px 0 0 0;font-size:12px;color:#666;">Statistical: sum of Rules A–D (overlap across rules possible).</p>
      </div>
      <div class="card">
        <h3>Rule A (zero-conv search terms)</h3>
        <div class="value" id="cardA">${wa['total_waste_usd']:,.2f}</div>
        <p style="margin:8px 0 0 0;font-size:13px;color:#666;" id="cardAMeta">{wa['n_terms_waste']:,} terms (aggregated) · Data-driven threshold per client (α={RULE_A_ALPHA})</p>
      </div>
      <div class="card" id="whCardB" style="display:{'none' if float(wb['total_waste_usd'] or 0) <= 1e-6 else 'block'};">
        <h3>Rule B (outside target geos)</h3>
        <div class="value" id="cardB">${wb['total_waste_usd']:,.2f}</div>
        <p style="margin:8px 0 0 0;font-size:13px;color:#666;">Aggregated across clients</p>
      </div>
      <div class="card">
        <h3>Rule C (low ROAS keywords)</h3>
        <div class="value" id="cardC">${wc['total_waste_usd']:,.2f}</div>
        <p style="margin:8px 0 0 0;font-size:13px;color:#666;" id="cardCMeta">{wc.get('n_keywords_waste', 0):,} keywords below account ROAS (aggregated)</p>
      </div>
      <div class="card">
        <h3>Rule D (zero-conv products)</h3>
        <div class="value" id="cardD">${wd['total_waste_usd']:,.2f}</div>
        <p style="margin:8px 0 0 0;font-size:13px;color:#666;" id="cardDMeta">{wd['n_products_waste']:,} products (aggregated)</p>
      </div>
    </div>

    <div class="chart-row">
      <div class="chart-box"><h3>Waste by rule</h3><canvas id="chartByRule"></canvas></div>
      <div class="chart-box"><h3>Top zero-conversion search terms (Rule A, aggregated)</h3><canvas id="chartTerms"></canvas></div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:280px;"><h3>Rule C — Top keywords below account ROAS (aggregated)</h3><p style="font-size:11px;color:#666;margin:0 0 6px 0;">Spend on keywords below each account&apos;s ROAS threshold</p><canvas id="chartRuleCKeywords"></canvas></div>
    </div>
    <div class="chart-row">
      <div class="chart-box" id="whGeoWrap" style="flex:1 1 55%;min-width:280px;display:{'none' if float(wb['total_waste_usd'] or 0) <= 1e-6 else 'block'};"><h3>Rule B — Country &amp; state spend</h3><p style="font-size:11px;color:#666;margin:0 0 6px 0;">Orange = country · Dark red = state</p><canvas id="chartRuleBGeo"></canvas></div>
      <div class="chart-box"><h3>Top zero-conversion products (Rule D, aggregated)</h3><canvas id="chartProducts"></canvas></div>
    </div>

    <section>
      <h2>By client (wasted spend)</h2>
      <table><thead><tr><th>Client</th><th>Customer ID</th><th>Rule A ($)</th><th>Rule B ($)</th><th>Rule C ($)</th><th>Rule D ($)</th><th>Total ($)</th></tr></thead><tbody>{rows_by_client}<tr class="total-row"><td colspan="2">TOTAL</td><td>${total_a:,.2f}</td><td>${total_b:,.2f}</td><td>${total_c:,.2f}</td><td>${total_d:,.2f}</td><td>${grand_total:,.2f}</td></tr></tbody></table>
    </section>
    <section>
      <h2>Rule A — Top search terms (zero conversions)</h2>
      <table><thead><tr>{header_a}</tr></thead><tbody id="tbodyRuleA">{_table_rows(df_a)}</tbody></table>
    </section>
    <section id="whRuleBSections" style="display:{'none' if float(wb['total_waste_usd'] or 0) <= 1e-6 else 'block'};">
      <h2>Rule B — Spend by country & state</h2>
      <h3 style="margin:16px 0 8px 0;font-size:15px;">By country</h3>
      <table><thead><tr>{header_bc}</tr></thead><tbody id="tbodyRuleBC">{_table_rows(df_bc)}</tbody></table>
      <h3 style="margin:24px 0 8px 0;font-size:15px;">By state</h3>
      <table><thead><tr>{header_bs}</tr></thead><tbody id="tbodyRuleBS">{_table_rows(df_bs)}</tbody></table>
    </section>
    <section>
      <h2>Rule C — Keywords below account ROAS</h2>
      <table><thead><tr>{header_c}</tr></thead><tbody id="tbodyRuleC">{_table_rows(df_c)}</tbody></table>
    </section>
    <section id="whRuleBCampSection" style="display:{'none' if float(wb['total_waste_usd'] or 0) <= 1e-6 else 'block'};">
      <h2>Rule B — Top campaigns (wasted spend)</h2>
      <table><thead><tr>{header_bcamp}</tr></thead><tbody id="tbodyRuleBCamp">{_table_rows(df_bcamp)}</tbody></table>
    </section>
    <section>
      <h2>Rule D — Top products (zero conversions)</h2>
      <table><thead><tr>{header_d}</tr></thead><tbody id="tbodyRuleD">{_table_rows(df_d)}</tbody></table>
    </section>

    <section class="cta">
      <h2>Contact us</h2>
      <p>Get help to reduce wasted spend across accounts. Date range below.</p>
      <form id="ctaForm">
        <label>Date range (all clients)</label>
        <input type="text" name="daterange" value="{date_esc}" readonly>
        <button type="button" onclick="submitInquiry()">Send inquiry</button>
      </form>
      <div id="confirm">Thank you. If your email client did not open, copy the date range above and email us.</div>
    </section>
  </div>

  <script>
    const clientViews = {views_js};
    const opts = {{ responsive: true, maintainAspectRatio: true, plugins: {{ legend: {{ display: false }} }} }};
    function getSlice(viewKey) {{
      const sk = document.getElementById('spendTypeWholistic').value;
      const root = clientViews[viewKey] || clientViews.All;
      return root[sk] || root.stat || root;
    }}
    function getData(viewKey) {{ return getSlice(viewKey).chart; }}
    function applyView(viewKey) {{
      const spend = document.getElementById('spendTypeWholistic').value;
      const v = getSlice(viewKey);
      const rbA = !!v.rule_b_active;
      document.getElementById('cardTotal').textContent = '$' + Number(v.total).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      document.getElementById('cardA').textContent = '$' + Number(v.rule_a).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      if (document.getElementById('cardB')) document.getElementById('cardB').textContent = '$' + Number(v.rule_b).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      document.getElementById('cardC').textContent = '$' + Number(v.rule_c).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      document.getElementById('cardD').textContent = '$' + Number(v.rule_d).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }});
      const whB = document.getElementById('whCardB');
      if (whB) whB.style.display = rbA ? 'block' : 'none';
      const gw = document.getElementById('whGeoWrap');
      if (gw) gw.style.display = rbA ? 'block' : 'none';
      const rs = document.getElementById('whRuleBSections');
      if (rs) rs.style.display = rbA ? 'block' : 'none';
      const rcmp = document.getElementById('whRuleBCampSection');
      if (rcmp) rcmp.style.display = rbA ? 'block' : 'none';
      const sub = document.getElementById('cardTotalSub');
      if (sub) {{
        if (rbA) {{
          sub.textContent = spend === 'broad'
            ? 'Broad: A/D = all zero-conv; C = below-account ROAS; B = geo. Simple sum (overlap possible).'
            : 'Statistical: A/D = min-clicks zero-conv; C = below ROAS in this rollup; B = geo. Sum A+B+C+D (overlap possible).';
        }} else {{
          sub.textContent = spend === 'broad'
            ? 'Broad: A/D = all zero-conv; C = below-account ROAS. No off-target geo waste (Rule B $0).'
            : 'Statistical: A/D = min-clicks zero-conv; C = below ROAS. Rule B hidden when geo waste is $0.';
        }}
      }}
      const note = document.getElementById('whNotesBroad');
      if (note) note.style.display = spend === 'broad' ? 'block' : 'none';
      if (v.rule_a_meta && document.getElementById('cardAMeta')) document.getElementById('cardAMeta').textContent = v.rule_a_meta;
      if (v.rule_c_meta && document.getElementById('cardCMeta')) document.getElementById('cardCMeta').textContent = v.rule_c_meta;
      if (v.rule_d_meta && document.getElementById('cardDMeta')) document.getElementById('cardDMeta').textContent = v.rule_d_meta;
      const t = v.tables || {{}};
      if (t.rule_a !== undefined) document.getElementById('tbodyRuleA').innerHTML = t.rule_a;
      if (t.rule_b_country !== undefined) document.getElementById('tbodyRuleBC').innerHTML = t.rule_b_country;
      if (t.rule_b_state !== undefined) document.getElementById('tbodyRuleBS').innerHTML = t.rule_b_state;
      if (t.rule_c !== undefined) document.getElementById('tbodyRuleC').innerHTML = t.rule_c;
      if (t.rule_b_campaign !== undefined) document.getElementById('tbodyRuleBCamp').innerHTML = t.rule_b_campaign;
      if (t.rule_d !== undefined) document.getElementById('tbodyRuleD').innerHTML = t.rule_d;
      const data = getData(viewKey);
      if (window.wholisticCharts && window.wholisticCharts.byRule) {{
        if (rbA) {{
          window.wholisticCharts.byRule.data.labels = ['Rule A','Rule B','Rule C','Rule D'];
          window.wholisticCharts.byRule.data.datasets[0].data = [v.rule_a, v.rule_b, v.rule_c, v.rule_d];
          window.wholisticCharts.byRule.data.datasets[0].backgroundColor = ['#e53e3e','#dd6b20','#9ca3af','#d69e2e'];
        }} else {{
          window.wholisticCharts.byRule.data.labels = ['Rule A','Rule C','Rule D'];
          window.wholisticCharts.byRule.data.datasets[0].data = [v.rule_a, v.rule_c, v.rule_d];
          window.wholisticCharts.byRule.data.datasets[0].backgroundColor = ['#e53e3e','#9ca3af','#d69e2e'];
        }}
        window.wholisticCharts.byRule.update();
        window.wholisticCharts.terms.data.labels = data.rule_a_terms.labels; window.wholisticCharts.terms.data.datasets[0].data = data.rule_a_terms.values; if (window.wholisticCharts.terms.update) window.wholisticCharts.terms.update();
        const g = data.rule_b_geo_merged || {{ labels: [], values: [], backgroundColor: [] }};
        const glen = (g.labels || []).length;
        if (rbA && glen) {{
          if (window.wholisticCharts.geo) {{
            window.wholisticCharts.geo.data.labels = g.labels || [];
            window.wholisticCharts.geo.data.datasets[0].data = g.values || [];
            window.wholisticCharts.geo.data.datasets[0].backgroundColor = (g.backgroundColor && g.backgroundColor.length === glen) ? g.backgroundColor : '#dd6b20';
            window.wholisticCharts.geo.update();
          }} else {{
            window.wholisticCharts.geo = new Chart(document.getElementById('chartRuleBGeo'), {{
              type: 'bar',
              data: {{
                labels: g.labels || [],
                datasets: [{{
                  label: 'Cost (USD)',
                  data: g.values || [],
                  backgroundColor: (g.backgroundColor && g.backgroundColor.length === glen) ? g.backgroundColor : '#dd6b20'
                }}]
              }},
              options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }}
            }});
          }}
        }} else {{
          if (window.wholisticCharts.geo) {{
            window.wholisticCharts.geo.destroy();
            window.wholisticCharts.geo = null;
          }}
        }}
        window.wholisticCharts.products.data.labels = data.rule_d_products.labels; window.wholisticCharts.products.data.datasets[0].data = data.rule_d_products.values; if (window.wholisticCharts.products.update) window.wholisticCharts.products.update();
        const rck = data.rule_c_keywords || {{ labels: [], values: [] }};
        const rckLen = (rck.labels || []).length;
        if (rckLen) {{
          if (window.wholisticCharts.ruleCKw) {{
            window.wholisticCharts.ruleCKw.data.labels = rck.labels;
            window.wholisticCharts.ruleCKw.data.datasets[0].data = rck.values;
            window.wholisticCharts.ruleCKw.update();
          }} else {{
            window.wholisticCharts.ruleCKw = new Chart(document.getElementById('chartRuleCKeywords'), {{
              type: 'bar',
              data: {{ labels: rck.labels, datasets: [{{ label: 'Cost (USD)', data: rck.values, backgroundColor: '#68d391' }}] }},
              options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }}
            }});
          }}
        }} else if (window.wholisticCharts.ruleCKw) {{
          window.wholisticCharts.ruleCKw.destroy();
          window.wholisticCharts.ruleCKw = null;
        }}
      }}
    }}
    document.getElementById('spendTypeWholistic').addEventListener('change', function() {{ applyView(document.getElementById('clientSelect').value); }});
    const v0 = getSlice('All');
    const rb0 = !!v0.rule_b_active;
    const data0 = getData('All');
    const lbl0 = rb0 ? ['Rule A','Rule B','Rule C','Rule D'] : ['Rule A','Rule C','Rule D'];
    const dat0 = rb0 ? [v0.rule_a, v0.rule_b, v0.rule_c, v0.rule_d] : [v0.rule_a, v0.rule_c, v0.rule_d];
    const col0 = rb0 ? ['#e53e3e','#dd6b20','#9ca3af','#d69e2e'] : ['#e53e3e','#9ca3af','#d69e2e'];
    window.wholisticCharts = {{}};
    window.wholisticCharts.byRule = new Chart(document.getElementById('chartByRule'), {{ type: 'bar', data: {{ labels: lbl0, datasets: [{{ label: 'Wasted ($)', data: dat0, backgroundColor: col0 }}] }}, options: {{ ...opts, scales: {{ y: {{ beginAtZero: true }} }} }} }});
    window.wholisticCharts.terms = new Chart(document.getElementById('chartTerms'), {{ type: 'bar', data: {{ labels: data0.rule_a_terms.labels || [], datasets: [{{ label: 'Cost (USD)', data: data0.rule_a_terms.values || [], backgroundColor: '#e53e3e' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    const g0 = data0.rule_b_geo_merged || {{ labels: [], values: [], backgroundColor: [] }};
    window.wholisticCharts.geo = (rb0 && (g0.labels || []).length) ? new Chart(document.getElementById('chartRuleBGeo'), {{
      type: 'bar',
      data: {{
        labels: g0.labels || [],
        datasets: [{{
          label: 'Cost (USD)',
          data: g0.values || [],
          backgroundColor: (g0.backgroundColor && g0.backgroundColor.length === (g0.labels || []).length) ? g0.backgroundColor : '#dd6b20'
        }}]
      }},
      options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }}
    }}) : null;
    window.wholisticCharts.products = new Chart(document.getElementById('chartProducts'), {{ type: 'bar', data: {{ labels: data0.rule_d_products.labels || [], datasets: [{{ label: 'Cost (USD)', data: data0.rule_d_products.values || [], backgroundColor: '#d69e2e' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    const rc0 = data0.rule_c_keywords || {{ labels: [], values: [] }};
    window.wholisticCharts.ruleCKw = (rc0.labels || []).length ? new Chart(document.getElementById('chartRuleCKeywords'), {{
      type: 'bar',
      data: {{ labels: rc0.labels, datasets: [{{ label: 'Cost (USD)', data: rc0.values, backgroundColor: '#68d391' }}] }},
      options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }}
    }}) : null;
    document.getElementById('clientSelect').addEventListener('change', function() {{ applyView(this.value); }});
    applyView(document.getElementById('clientSelect').value);
    function submitInquiry() {{ const daterange = document.querySelector('input[name="daterange"]').value; const subject = encodeURIComponent('Wasted Spend inquiry — Wholistic'); const body = encodeURIComponent('Date range: ' + daterange + '\\n\\nI would like to discuss reducing wasted spend across accounts.'); window.location.href = 'mailto:?subject=' + subject + '&body=' + body; document.getElementById('confirm').style.display = 'block'; }}
  </script>
  <script>
{HTML_REPORT_TABLE_FOLD_JS}
  </script>
</body>
</html>"""
    path_html.write_text(html_content, encoding="utf-8")


def run_wholistic_analysis(preset_days: int, reuse_snapshots_when_available: bool = False) -> None:
    """
    For each client in DEFAULT_CLIENT_IDS: gather data (or load saved snapshot if chosen),
    save snapshot on fetch, compute waste, EDA per client, then per-client reports.
    At the end: wholistic summary + portfolio EDA index + combined HTML.
    """
    start_date, end_date = get_date_range_from_preset(preset_days)
    ts_run = _report_timestamp()
    print()
    print(f"  Wholistic analysis: last {preset_days} days → {start_date} to {end_date}")
    print(f"  Clients: {len(DEFAULT_CLIENT_IDS)}")
    if reuse_snapshots_when_available:
        print("  Data: reuse saved snapshot per client when date range matches; otherwise API fetch.")
    print()
    config = load_oauth_config()
    print(
        "  OAuth: fresh access token before each API fetch (tokens expire ~1h; "
        "skipped when loading from snapshot for that client)."
    )
    print()
    results: List[Dict[str, Any]] = []
    clients_list = list(DEFAULT_CLIENT_IDS.items())

    def _row_counts(d: Dict[str, Any]) -> Dict[str, int]:
        def n(k: str) -> int:
            x = d.get(k)
            return len(x) if isinstance(x, pd.DataFrame) else 0

        return {
            "search_terms": n("search_terms_df"),
            "geographic": n("geographic_df"),
            "keywords": n("keywords_df"),
            "shopping": n("shopping_df"),
            "asset_groups": n("asset_groups_df"),
        }

    for idx, (client_label, cid_raw) in enumerate(clients_list, 1):
        customer_id = _resolve_customer_id(str(cid_raw)) or _resolve_customer_id(client_label)
        if not customer_id:
            print(f"  [{idx}/{len(clients_list)}] {client_label}: skip (no customer_id)")
            continue
        print(f"  [{idx}/{len(clients_list)}] {client_label} ({customer_id})...")
        try:
            data: Dict[str, Any]
            loaded_snap = False
            if reuse_snapshots_when_available:
                snap = find_latest_snapshot_for_client_date_range(client_label, start_date, end_date)
                if snap is not None:
                    print(f"       📂 Loaded saved data: {snap.name}")
                    data = load_saved_data(snap)
                    loaded_snap = True
                    data["client_label"] = client_label
                    data["customer_id"] = customer_id
                    data["start_date"] = start_date
                    data["end_date"] = end_date
                else:
                    print(f"       (No snapshot for this client + range — fetching API)")
            if not loaded_snap:
                access_token = fetch_access_token(config)
                data = gather_all_data(customer_id, config, access_token, start_date, end_date, client_label=client_label)
                data["client_label"] = client_label
                try:
                    save_gathered_data(data, client_label)
                except Exception:
                    pass
            waste = compute_all_waste(data, client_label=client_label)
            results.append({
                "client_label": client_label,
                "customer_id": customer_id,
                "start_date": start_date,
                "end_date": end_date,
                "waste": waste,
                "data": data,
                "geographic_df": data.get("geographic_df") if isinstance(data.get("geographic_df"), pd.DataFrame) else None,
                "eda_row_counts": _row_counts(data),
                "eda_errors": dict(data.get("errors") or {}),
            })
            print(f"       Total waste: ${waste['total_waste_usd']:,.2f}")
            try:
                run_eda(data, client_label=client_label, report_timestamp=ts_run)
            except Exception as ex_eda:
                print(f"       ⚠️  EDA failed: {ex_eda}")
            # Per-client reports (same as single-client run)
            try:
                write_summary_txt(waste, client_label, customer_id, start_date, end_date, timestamp=ts_run)
                write_drilldown_txt(waste, client_label, timestamp=ts_run)
                csv_pc = write_csv_exports(waste, client_label, timestamp=ts_run)
                inv_pc = build_investigation_tables(data)
                inv_csv = write_investigation_csv_exports(inv_pc, client_label, timestamp=ts_run)
                for p in inv_csv:
                    print(f"       📄 CSV: {p}")
                write_html_report(
                    data, waste, client_label, customer_id, start_date, end_date,
                    timestamp=ts_run, csv_paths=csv_pc + inv_csv, preset_days=preset_days,
                    investigation=inv_pc,
                )
                print(f"       📄 Per-client reports written (summary, drill-down, CSVs, HTML)")
            except Exception as ex:
                print(f"       ⚠️  Could not write per-client reports: {ex}")
        except Exception as e:
            print(f"       ⚠️  Error: {e}")
            print(f"       Skipping this client; continuing with next.")
    if not results:
        print("  No client data gathered. Check config and API access.")
        return
    try:
        run_wholistic_portfolio_eda(results, start_date, end_date, ts_run)
    except Exception as ex_pf:
        print(f"  ⚠️  Wholistic portfolio EDA failed: {ex_pf}")
    # Write wholistic summary TXT (same timestamp as per-client reports from this run)
    path_txt = REPORTS_DIR / f"WastedSpend_Wholistic_Summary_{ts_run}.txt"
    lines = [
        "=" * 80,
        "WASTED SPEND — WHOLISTIC SUMMARY (ALL CLIENTS)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Date range: {start_date} to {end_date}",
        f"Clients: {len(results)}",
        "",
        "TOTALS (all clients)",
        "-" * 40,
    ]
    total_a = sum(r["waste"]["rule_a"]["total_waste_usd"] for r in results)
    total_b = sum(r["waste"]["rule_b"]["total_waste_usd"] for r in results)
    total_c = sum(r["waste"]["rule_c"]["total_waste_usd"] for r in results)
    total_d = sum(r["waste"]["rule_d"]["total_waste_usd"] for r in results)
    grand_total = total_a + total_b + total_c + total_d
    lines.append(f"  Rule A (zero-conv search terms): ${total_a:,.2f}")
    lines.append(f"  Rule B (outside target geos):    ${total_b:,.2f}")
    lines.append(f"  Rule C (low ROAS keywords):      ${total_c:,.2f}")
    lines.append(f"  Rule D (zero-conv products):     ${total_d:,.2f}")
    lines.append(f"  Total wasted spend:              ${grand_total:,.2f}")
    lines.append("  (Sum of A+B+C+D; same spend may be counted in more than one rule — overlap possible.)")
    lines.append("")
    n_terms = sum(r["waste"]["rule_a"]["n_terms_waste"] for r in results)
    n_keywords_c = sum(r["waste"]["rule_c"]["n_keywords_waste"] for r in results)
    n_products = sum(r["waste"]["rule_d"]["n_products_waste"] for r in results)
    lines.append("RULE A — Zero-conversion search terms")
    lines.append("-" * 40)
    lines.append(f"  Wasted: ${total_a:,.2f}")
    lines.append(f"  Terms with zero conversions: {n_terms:,}")
    lines.append("")
    lines.append("RULE B — Spend outside target geos")
    lines.append("-" * 40)
    lines.append(f"  Wasted: ${total_b:,.2f}")
    lines.append("")
    lines.append("RULE C — Low ROAS keywords")
    lines.append("-" * 40)
    lines.append(f"  Wasted: ${total_c:,.2f}")
    lines.append(f"  Keywords below account ROAS: {n_keywords_c:,}")
    lines.append("")
    lines.append("RULE D — Zero-conversion products")
    lines.append("-" * 40)
    lines.append(f"  Wasted: ${total_d:,.2f}")
    lines.append(f"  Products with zero conversions: {n_products:,}")
    lines.append("")
    lines.append("BY CLIENT (sorted by total waste)")
    lines.append("-" * 80)
    by_client = sorted(results, key=lambda r: r["waste"]["total_waste_usd"], reverse=True)
    lines.append(f"  {'Client':<35} {'Rule A':>12} {'Rule B':>12} {'Rule C':>12} {'Rule D':>12} {'Total':>12}")
    lines.append("  " + "-" * 97)
    for r in by_client:
        w = r["waste"]
        lines.append(f"  {r['client_label']:<35} ${w['rule_a']['total_waste_usd']:>10,.2f} ${w['rule_b']['total_waste_usd']:>10,.2f} ${w['rule_c']['total_waste_usd']:>10,.2f} ${w['rule_d']['total_waste_usd']:>10,.2f} ${w['total_waste_usd']:>10,.2f}")
    lines.append("  " + "-" * 97)
    lines.append(f"  {'TOTAL':<35} ${total_a:>10,.2f} ${total_b:>10,.2f} ${total_c:>10,.2f} ${total_d:>10,.2f} ${grand_total:>10,.2f}")
    lines.append("")
    lines.append("=" * 80)
    path_txt.write_text("\n".join(lines), encoding="utf-8")
    print(f"  📄 Wholistic summary (TXT): {path_txt}")
    # Aggregated waste for drill-down, CSVs, and full HTML dashboard
    waste_agg = _aggregate_wholistic_waste(results)
    # Wholistic drill-down TXT (same form as per-client)
    path_drill = REPORTS_DIR / f"WastedSpend_Wholistic_DrillDown_{ts_run}.txt"
    if waste_agg:
        lines_dd = [
            "=" * 80,
            "WASTED SPEND — WHOLISTIC DRILL-DOWN (ALL CLIENTS, AGGREGATED)",
            "=" * 80,
            f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Date range: {start_date} to {end_date} · {len(results)} clients",
            "",
        ]
        for title, df_key, header in [
            ("RULE A — Top zero-conversion search terms (aggregated)", ("rule_a", "top_drivers_df"), "Search Term"),
            ("RULE B — Wasted spend by country (aggregated)", ("rule_b", "by_country_df"), "Country Code"),
            ("RULE B — Wasted spend by state (aggregated)", ("rule_b", "by_state_df"), "State Code"),
            ("RULE B — Top campaigns by wasted spend (aggregated)", ("rule_b", "top_campaigns_df"), "Campaign Name"),
            ("RULE C — Keywords below account ROAS (aggregated)", ("rule_c", "top_drivers_df"), "Keyword"),
            ("RULE D — Top zero-conversion products (aggregated)", ("rule_d", "top_drivers_df"), "Product"),
        ]:
            lines_dd.append(title)
            lines_dd.append("-" * 80)
            df = waste_agg.get(df_key[0], {}).get(df_key[1])
            if df is not None and isinstance(df, pd.DataFrame) and not df.empty:
                lines_dd.append(_dataframe_numeric_two_decimals(df.head(100)).to_string(index=False))
            else:
                lines_dd.append("(no data)")
            lines_dd.append("")
        lines_dd.append("=" * 80)
        path_drill.write_text("\n".join(lines_dd), encoding="utf-8")
        print(f"  📄 Wholistic drill-down (TXT): {path_drill}")
        # Wholistic CSVs (aggregated)
        wholistic_csv_paths: List[Path] = []
        for key, filename, df_key in [
            ("rule_a", "WastedSpend_Wholistic_RuleA_Terms", "top_drivers_df"),
            ("rule_b", "WastedSpend_Wholistic_RuleB_ByCountry", "by_country_df"),
            ("rule_b", "WastedSpend_Wholistic_RuleB_ByState", "by_state_df"),
            ("rule_b", "WastedSpend_Wholistic_RuleB_Campaigns", "top_campaigns_df"),
            ("rule_c", "WastedSpend_Wholistic_RuleC_Keywords", "top_drivers_df"),
            ("rule_d", "WastedSpend_Wholistic_RuleD_Products", "top_drivers_df"),
        ]:
            df = waste_agg.get(key, {}).get(df_key)
            if df is not None and isinstance(df, pd.DataFrame) and not df.empty:
                p = REPORTS_DIR / f"{filename}_{ts_run}.csv"
                _dataframe_numeric_two_decimals(df).to_csv(
                    p, index=False, encoding="utf-8", float_format="%.2f"
                )
                wholistic_csv_paths.append(p)
                print(f"  📄 Wholistic CSV: {p}")
    else:
        wholistic_csv_paths = []
    path_html = REPORTS_DIR / f"WastedSpend_Wholistic_Report_{ts_run}.html"
    client_order, results_by_label = _wholistic_client_order_and_results_map(results)
    wholistic_preamble = _portfolio_by_client_table_html(ts_run, client_order, results_by_label)
    if waste_agg and results:
        try:
            data_pf = _concat_portfolio_source_data(results)
            waste_pf = _build_portfolio_waste_for_html(results, data_pf, waste_agg)
            inv_pf = build_investigation_tables(data_pf)
            write_html_report(
                data_pf,
                waste_pf,
                "Portfolio (all clients)",
                data_pf.get("customer_id") or "Multiple accounts",
                start_date,
                end_date,
                timestamp=ts_run,
                csv_paths=wholistic_csv_paths,
                preset_days=preset_days,
                investigation=inv_pf,
                output_html_path=path_html,
                portfolio_preamble_html=wholistic_preamble,
            )
            print(f"  📄 Wholistic report (HTML with all-clients dropdown + merged dashboard): {path_html}")
        except Exception as ex_wh:
            print(f"  ⚠️  Portfolio HTML (write_html_report) failed: {ex_wh}")
            _write_wholistic_fallback_html(
                path_html,
                preamble_html=wholistic_preamble,
                start_date=start_date,
                end_date=end_date,
                ts_run=ts_run,
                error_msg=str(ex_wh),
            )
            print(f"  📄 Wholistic HTML (client dropdown + iframe; merged dashboard failed): {path_html}")
    elif not waste_agg:
        _write_wholistic_fallback_html(
            path_html,
            preamble_html=wholistic_preamble,
            start_date=start_date,
            end_date=end_date,
            ts_run=ts_run,
            error_msg="No aggregated portfolio data; open per-client reports from the dropdown.",
        )
        print(f"  📄 Wholistic HTML (client dropdown): {path_html}")
    print()
    print("  Wholistic analysis done. Open the HTML report for the combined view.")


# -----------------------------------------------------------------------------
# Step 3–5: Result files (TXT summary, TXT drill-down, CSV, HTML dashboard)
# -----------------------------------------------------------------------------
def _report_timestamp() -> str:
    return date.today().strftime("%Y%m%d") + "_" + pd.Timestamp.now().strftime("%H%M%S")


def _safe_client_label(client_label: str) -> str:
    """Return a filesystem-safe version of the client name for use in filenames."""
    if not client_label or not str(client_label).strip():
        return "Unknown"
    s = str(client_label).strip()
    for char in r'\/:*?"<>|':
        s = s.replace(char, "_")
    s = s.replace(" ", "_").replace("'", "_")
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_") or "Unknown"


def write_summary_txt(
    waste: Dict[str, Any],
    client_label: str,
    customer_id: str,
    start_date: date,
    end_date: date,
    timestamp: Optional[str] = None,
) -> Path:
    """Write WastedSpend_Summary_{client}_{timestamp}.txt with totals and per-rule summary."""
    ts = timestamp or _report_timestamp()
    safe = _safe_client_label(client_label)
    path = REPORTS_DIR / f"WastedSpend_Summary_{safe}_{ts}.txt"
    lines = [
        "=" * 80,
        "WASTED SPEND — SUMMARY",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Customer ID: {customer_id}",
        f"Client: {client_label}",
        f"Date range: {start_date} to {end_date}",
        "",
        "TOTALS",
        "-" * 40,
        f"Total wasted spend: ${waste['total_waste_usd']:,.2f}",
        "  (Sum of A+B+C+D; same spend may be counted in more than one rule — overlap possible.)",
        "",
        "TOTALS EXPLAINED (matches HTML card rows)",
        "-" * 40,
        f"  Broad C (below ROAS): ${waste['rule_c']['total_waste_usd']:,.2f}",
        f"  Stat row C ($0 conv. value keywords): ${waste['rule_c'].get('raw_zero_conv_keyword_spend', 0):,.2f}",
        f"  Stat row sum (A min-clicks + D min-clicks + C $0): ${float(waste['rule_a']['total_waste_usd']) + float(waste['rule_d']['total_waste_usd']) + float(waste['rule_c'].get('raw_zero_conv_keyword_spend', 0)):,.2f}",
        f"  All four rules sum (legacy): ${waste['total_waste_usd']:,.2f}",
    ]
    ul, uu = waste.get("unique_waste_lower"), waste.get("unique_waste_upper", waste["total_waste_usd"])
    if ul is not None and uu is not None:
        if abs(float(uu) - float(ul)) < 0.01:
            lines.append(f"  Unique wasted spend (no double-count): ${float(ul):,.2f}")
        else:
            lines.append(f"  Unique wasted spend (no double-count): ${float(ul):,.2f} – ${float(uu):,.2f}")
    lines.extend([
        "",
        "RULE A — Zero-conversion search terms",
        "-" * 40,
        f"  Wasted (statistically significant): ${waste['rule_a']['total_waste_usd']:,.2f}",
        f"  % of search spend: {waste['rule_a']['pct_of_search_spend']:.1f}%",
        f"  Terms with zero conversions (significant): {waste['rule_a']['n_terms_waste']:,}",
        f"  Raw zero-conv spend (all terms, no min-clicks): ${waste['rule_a'].get('raw_zero_conv_search_spend', 0):,.2f} ({waste['rule_a'].get('raw_zero_conv_search_pct', 0):.1f}% of search term data)",
        "",
        "RULE B — Spend outside target geos",
        "-" * 40,
        f"  Target countries: {waste['target_countries']}",
    ])
    _ts = waste["rule_b"].get("target_states_used", [])
    if isinstance(_ts, (list, tuple)) and len(_ts) > 0:
        lines.append(f"  Target states (US): {_ts}")
    lines.extend([
        f"  Wasted: ${waste['rule_b']['total_waste_usd']:,.2f}",
        f"  % of geo spend: {waste['rule_b']['pct_of_geo_spend']:.1f}%",
        "",
        "RULE C — Low ROAS keywords",
        "-" * 40,
        f"  Wasted: ${waste['rule_c']['total_waste_usd']:,.2f}",
        f"  % of keyword spend: {waste['rule_c']['pct_of_keyword_spend']:.1f}%",
        f"  Keywords below account ROAS: {waste['rule_c']['n_keywords_waste']:,}",
        f"  Raw zero-conv keyword spend (pivot-style): ${waste['rule_c'].get('raw_zero_conv_keyword_spend', 0):,.2f} ({waste['rule_c'].get('raw_zero_conv_keyword_pct', 0):.1f}% of keyword spend)",
        "",
        "RULE D — Zero-conversion products",
        "-" * 40,
        f"  Wasted (statistical): ${waste['rule_d']['total_waste_usd']:,.2f}",
        f"  % of product spend (statistical): {waste['rule_d']['pct_of_product_spend']:.1f}%",
        f"  Products (statistical, min-clicks): {waste['rule_d']['n_products_waste']:,}",
        f"  Raw zero-conv products (pivot-style): ${waste['rule_d'].get('raw_zero_conv_product_spend', 0):,.2f} ({waste['rule_d'].get('raw_zero_conv_product_pct', 0):.1f}% of product spend) — {waste['rule_d'].get('n_products_raw_zero_conv', 0):,} products",
        "",
        "=" * 80,
    ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_drilldown_txt(waste: Dict[str, Any], client_label: str, timestamp: Optional[str] = None) -> Path:
    """Write WastedSpend_DrillDown_{client}_{timestamp}.txt with top drivers as text tables."""
    ts = timestamp or _report_timestamp()
    safe = _safe_client_label(client_label)
    path = REPORTS_DIR / f"WastedSpend_DrillDown_{safe}_{ts}.txt"
    lines = [
        "=" * 80,
        "WASTED SPEND — DRILL-DOWN TABLES (sorted by wasted spend)",
        "=" * 80,
        f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    # Rule A: top terms
    lines.append("RULE A — Top zero-conversion search terms (up to 100)")
    lines.append("-" * 80)
    df_a = waste["rule_a"].get("top_drivers_df")
    if df_a is not None and isinstance(df_a, pd.DataFrame) and not df_a.empty:
        lines.append(_dataframe_numeric_two_decimals(df_a.head(100)).to_string(index=False))
    else:
        lines.append("(no data)")
    lines.append("")
    # Rule B: by country
    lines.append("RULE B — Wasted spend by country (outside target)")
    lines.append("-" * 80)
    df_bc = waste["rule_b"].get("by_country_df")
    if df_bc is not None and isinstance(df_bc, pd.DataFrame) and not df_bc.empty:
        lines.append(_dataframe_numeric_two_decimals(df_bc).to_string(index=False))
    else:
        lines.append("(no data)")
    lines.append("")
    df_bs = waste["rule_b"].get("by_state_df")
    if df_bs is not None and isinstance(df_bs, pd.DataFrame) and not df_bs.empty:
        lines.append("RULE B — Wasted spend by state (US, outside target states)")
        lines.append("-" * 80)
        lines.append(_dataframe_numeric_two_decimals(df_bs).to_string(index=False))
        lines.append("")
    lines.append("RULE B — Top campaigns by wasted spend (outside target)")
    lines.append("-" * 80)
    df_bcamp = waste["rule_b"].get("top_campaigns_df")
    if df_bcamp is not None and isinstance(df_bcamp, pd.DataFrame) and not df_bcamp.empty:
        lines.append(_dataframe_numeric_two_decimals(df_bcamp).to_string(index=False))
    else:
        lines.append("(no data)")
    lines.append("")
    # Rule C: keywords below account ROAS
    lines.append("RULE C — Keywords below account ROAS (up to 100)")
    lines.append("-" * 80)
    df_c = waste["rule_c"].get("top_drivers_df")
    if df_c is not None and isinstance(df_c, pd.DataFrame) and not df_c.empty:
        lines.append(_dataframe_numeric_two_decimals(df_c.head(100)).to_string(index=False))
    else:
        lines.append("(no data)")
    lines.append("")
    # Rule D: top products
    lines.append("RULE D — Top products (statistical: zero conv + min clicks; up to 100)")
    lines.append("-" * 80)
    df_d = waste["rule_d"].get("top_drivers_df")
    if df_d is not None and isinstance(df_d, pd.DataFrame) and not df_d.empty:
        lines.append(_dataframe_numeric_two_decimals(df_d.head(100)).to_string(index=False))
    else:
        lines.append("(no data)")
    lines.append("")
    lines.append("=" * 80)
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_csv_exports(waste: Dict[str, Any], client_label: str, timestamp: Optional[str] = None) -> List[Path]:
    """Write CSV files for Rule A terms, Rule B by country/campaigns, Rule D products. Returns paths."""
    ts = timestamp or _report_timestamp()
    safe = _safe_client_label(client_label)
    paths = []
    for key, filename, df_key in [
        ("rule_a", "WastedSpend_RuleA_Terms", "top_drivers_df"),
        ("rule_b", "WastedSpend_RuleB_ByCountry", "by_country_df"),
        ("rule_b", "WastedSpend_RuleB_ByState", "by_state_df"),
        ("rule_b", "WastedSpend_RuleB_Campaigns", "top_campaigns_df"),
        ("rule_c", "WastedSpend_RuleC_Keywords", "top_drivers_df"),
        ("rule_d", "WastedSpend_RuleD_Products", "top_drivers_df"),
    ]:
        df = waste.get(key, {}).get(df_key)
        if df is not None and isinstance(df, pd.DataFrame) and not df.empty:
            p = REPORTS_DIR / f"{filename}_{safe}_{ts}.csv"
            _dataframe_numeric_two_decimals(df).to_csv(
                p, index=False, encoding="utf-8", float_format="%.2f"
            )
            paths.append(p)
    return paths


def write_investigation_csv_exports(
    inv: Dict[str, Any], client_label: str, timestamp: Optional[str] = None
) -> List[Path]:
    """CSV exports for PMax asset groups + top keywords by spend (actionable investigation)."""
    ts = timestamp or _report_timestamp()
    safe = _safe_client_label(client_label)
    paths: List[Path] = []
    for fname, key in [
        ("Investigation_AssetGroupsBelowPMax", "asset_groups_below_df"),
        ("Investigation_TopAssetGroupsPMax", "top_asset_groups_df"),
        ("Investigation_TopKeywordsBySpend", "top_keywords_by_spend_df"),
    ]:
        df = inv.get(key)
        if isinstance(df, pd.DataFrame) and not df.empty:
            p = REPORTS_DIR / f"WastedSpend_{fname}_{safe}_{ts}.csv"
            _dataframe_numeric_two_decimals(df).to_csv(
                p, index=False, encoding="utf-8", float_format="%.2f"
            )
            paths.append(p)
    return paths


def _chart_rule_c_broad_keywords(df: Any, n: int = 15) -> Dict[str, Any]:
    """Top keywords by spend for Rule C below-ROAS table (broad row)."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        return {"labels": [], "values": []}
    if "Keyword" not in df.columns or "Cost (USD)" not in df.columns:
        return {"labels": [], "values": []}
    d = df.nlargest(n, "Cost (USD)")
    return {
        "labels": [str(x)[:50] for x in d["Keyword"].tolist()],
        "values": [round(float(x), 2) for x in d["Cost (USD)"].tolist()],
    }


def _merge_rule_b_geo_chart(
    country_labels: List[str],
    country_values: List[float],
    state_labels: List[str],
    state_values: List[float],
    max_items: int = 22,
) -> Dict[str, Any]:
    """Single horizontal bar series: countries + states merged by spend (top N)."""
    items: List[Tuple[str, float, str]] = []
    for a, b in zip(country_labels or [], country_values or []):
        items.append((f"{a} · country", float(b), "c"))
    for a, b in zip(state_labels or [], state_values or []):
        items.append((f"{a} · state", float(b), "s"))
    items.sort(key=lambda x: -x[1])
    items = items[:max_items]
    if not items:
        return {"labels": [], "values": [], "backgroundColor": []}
    col_c, col_s = "#dd6b20", "#9c4221"
    return {
        "labels": [x[0] for x in items],
        "values": [round(x[1], 2) for x in items],
        "backgroundColor": [col_c if x[2] == "c" else col_s for x in items],
    }


def _chart_rule_c_stat_zero_keywords(kw_df: Any, n: int = 15) -> Dict[str, Any]:
    """Top keywords by spend where total conversion value is $0 (stat row Rule C)."""
    out: Dict[str, Any] = {"labels": [], "values": []}
    if kw_df is None or not isinstance(kw_df, pd.DataFrame) or kw_df.empty:
        return out
    if "Keyword" not in kw_df.columns or "Cost (USD)" not in kw_df.columns:
        return out
    cv_col = "Conversion Value (USD)"
    if cv_col not in kw_df.columns:
        return out
    g = kw_df.groupby("Keyword", as_index=False).agg({"Cost (USD)": "sum", cv_col: "sum"})
    g = g[pd.to_numeric(g[cv_col], errors="coerce").fillna(0) <= 1e-6]
    if g.empty:
        return out
    g = g.nlargest(n, "Cost (USD)")
    out["labels"] = [str(x)[:50] for x in g["Keyword"].tolist()]
    out["values"] = [round(float(x), 2) for x in g["Cost (USD)"].tolist()]
    return out


def _df_broad_zero_conv_search_terms(data: Dict[str, Any], max_rows: int = 100) -> pd.DataFrame:
    st = data.get("search_terms_df")
    if st is None or not isinstance(st, pd.DataFrame) or st.empty:
        return pd.DataFrame()
    df = st.copy()
    if "Conversions" in df.columns:
        df = df[pd.to_numeric(df["Conversions"], errors="coerce").fillna(0) <= 1e-6]
    if "Search Term" not in df.columns or "Cost (USD)" not in df.columns:
        return pd.DataFrame()
    g = (
        df.groupby("Search Term", as_index=False)["Cost (USD)"]
        .sum()
        .sort_values("Cost (USD)", ascending=False)
        .head(max_rows)
    )
    return g


def _df_broad_zero_conv_products_table(data: Dict[str, Any], max_rows: int = 100) -> pd.DataFrame:
    shop = data.get("shopping_df")
    if shop is None or not isinstance(shop, pd.DataFrame) or shop.empty or "Cost (USD)" not in shop.columns:
        return pd.DataFrame()
    df = shop.copy()
    pid_c, title_c, name_c = "Product Item ID", "Product Title", "Product Name"
    if pid_c not in df.columns:
        df[pid_c] = ""
    df["_pk"] = df[pid_c].fillna("").astype(str).str.strip()
    df.loc[df["_pk"] == "", "_pk"] = df[title_c].fillna("").astype(str).str.strip() if title_c in df.columns else ""
    df["_name"] = df["_pk"]
    if name_c in df.columns:
        n = df[name_c].fillna("").astype(str).str.strip()
        df.loc[n != "", "_name"] = n[n != ""]
    df = df[df["_pk"] != ""]
    if df.empty:
        return pd.DataFrame()
    agg: Dict[str, Any] = {"Cost (USD)": "sum", "_name": "first"}
    if "Conversions" in df.columns:
        agg["Conversions"] = "sum"
    if "Clicks" in df.columns:
        agg["Clicks"] = "sum"
    g = df.groupby("_pk", as_index=False).agg(agg)
    if "Conversions" not in g.columns:
        return pd.DataFrame()
    g = g[pd.to_numeric(g["Conversions"], errors="coerce").fillna(0) <= 1e-6]
    if g.empty:
        return pd.DataFrame()
    out = g.rename(columns={"_name": "Product"}).nlargest(max_rows, "Cost (USD)")
    return out[["Product", "Cost (USD)"] + ([c for c in ["Clicks", "Conversions"] if c in out.columns])]


def _df_stat_c_zero_conv_value_keywords(data: Dict[str, Any], max_rows: int = 100) -> pd.DataFrame:
    kw = data.get("keywords_df")
    if kw is None or not isinstance(kw, pd.DataFrame) or kw.empty:
        return pd.DataFrame()
    if "Keyword" not in kw.columns or "Cost (USD)" not in kw.columns:
        return pd.DataFrame()
    cv_col = "Conversion Value (USD)"
    if cv_col not in kw.columns:
        return pd.DataFrame()
    g = kw.groupby("Keyword", as_index=False).agg({"Cost (USD)": "sum", cv_col: "sum"})
    g = g[pd.to_numeric(g[cv_col], errors="coerce").fillna(0) <= 1e-6]
    if g.empty:
        return pd.DataFrame()
    return g.sort_values("Cost (USD)", ascending=False).head(max_rows)


def _wholistic_broad_dollars(waste: Dict[str, Any]) -> Tuple[float, float, float, float, float]:
    """Returns (total, a_raw, b, c_below_roas, d_raw)."""
    ra = float(waste["rule_a"].get("raw_zero_conv_search_spend") or 0)
    rb = float(waste["rule_b"]["total_waste_usd"])
    rc = float(waste["rule_c"]["total_waste_usd"])
    rd = float(waste["rule_d"].get("raw_zero_conv_product_spend") or 0)
    return ra + rb + rc + rd, ra, rb, rc, rd


def write_html_report(
    data: Dict[str, Any],
    waste: Dict[str, Any],
    client_label: str,
    customer_id: str,
    start_date: date,
    end_date: date,
    timestamp: Optional[str] = None,
    csv_paths: Optional[List[Path]] = None,
    preset_days: Optional[int] = None,
    investigation: Optional[Dict[str, Any]] = None,
    output_html_path: Optional[Path] = None,
    portfolio_preamble_html: str = "",
) -> Path:
    """Write HTML dashboard with summary cards, charts, drill-down tables, CSV links, and CTA (PRD v3)."""
    ts = timestamp or _report_timestamp()
    safe = _safe_client_label(client_label)
    path = Path(output_html_path) if output_html_path else (REPORTS_DIR / f"WastedSpend_Report_{safe}_{ts}.html")
    preset_label = f"Last {preset_days} days" if preset_days and preset_days in DATE_PRESETS else f"{start_date} to {end_date}"

    # Chart data (safe for JSON)
    total_waste = waste["total_waste_usd"]
    rule_a_waste = waste["rule_a"]["total_waste_usd"]
    rule_b_waste = waste["rule_b"]["total_waste_usd"]
    rule_b_active = float(rule_b_waste or 0) > 1e-6
    rule_c_waste = waste["rule_c"]["total_waste_usd"]
    rule_d_waste = waste["rule_d"]["total_waste_usd"]
    labels_by_rule = ["Rule A", "Rule B", "Rule C", "Rule D"]
    values_by_rule = [round(rule_a_waste, 2), round(rule_b_waste, 2), round(rule_c_waste, 2), round(rule_d_waste, 2)]

    def _top_n(df: Optional[pd.DataFrame], cost_col: str, label_col: str, n: int = 12) -> Tuple[List[str], List[float]]:
        if df is None or not isinstance(df, pd.DataFrame) or df.empty or cost_col not in df.columns:
            return [], []
        label_col = label_col if label_col in df.columns else df.columns[0]
        df = df.nlargest(n, cost_col)
        labels = [str(x)[:50] for x in df[label_col].tolist()]
        values = [round(float(x), 2) for x in df[cost_col].tolist()]
        return labels, values

    top_terms_labels, top_terms_values = _top_n(
        waste["rule_a"].get("top_drivers_df"), "Cost (USD)", "Search Term", 15
    )
    by_country_labels, by_country_values = _top_n(
        waste["rule_b"].get("by_country_df"), "Cost (USD)", "Country Code", 10
    )
    by_state_labels, by_state_values = _top_n(
        waste["rule_b"].get("by_state_df"), "Cost (USD)", "State Code", 10
    )
    country_chart_title = "Wasted spend by country (Rule B)"
    state_chart_title = "Wasted spend by state (Rule B)"
    # When Rule B waste breakdown is empty, show total spend by country/state so geo charts are not empty
    df_geo = data.get("geographic_df") if isinstance(data.get("geographic_df"), pd.DataFrame) else None
    if rule_b_active and (not by_country_labels or not by_country_values) and df_geo is not None and not df_geo.empty and "Country Code" in df_geo.columns and "Cost (USD)" in df_geo.columns:
        agg_country = df_geo.groupby("Country Code", as_index=False)["Cost (USD)"].sum()
        by_country_labels, by_country_values = _top_n(agg_country, "Cost (USD)", "Country Code", 10)
        if by_country_labels:
            country_chart_title = "Spend by country (geo)"
    if rule_b_active and (not by_state_labels or not by_state_values) and df_geo is not None and not df_geo.empty and "State Code" in df_geo.columns and "Cost (USD)" in df_geo.columns:
        has_state = (df_geo["State Code"].fillna("").astype(str).str.strip() != "")
        if has_state.any():
            agg_state = df_geo.loc[has_state].groupby("State Code", as_index=False)["Cost (USD)"].sum()
            agg_state = agg_state[agg_state["State Code"].astype(str).str.strip() != ""]
            if not agg_state.empty:
                by_state_labels, by_state_values = _top_n(agg_state, "Cost (USD)", "State Code", 10)
                if by_state_labels:
                    state_chart_title = "Spend by state (geo)"
    top_products_labels, top_products_values = _top_n(
        waste["rule_d"].get("top_drivers_df"), "Cost (USD)", "Product", 12
    )

    date_range_str = f"{start_date} to {end_date}"
    client_esc = html.escape(client_label)
    customer_esc = html.escape(customer_id)
    date_esc = html.escape(date_range_str)

    # Daily: SQR spend, statistical Rule A waste $, and pivot-style % of spend with 0 conv
    waste_over_time_dates = []
    waste_over_time_spend = []
    waste_over_time_waste = []
    waste_over_time_pct_raw = []
    waste_over_time_raw_zero_spend: List[float] = []
    st_df = data.get("search_terms_df") if isinstance(data.get("search_terms_df"), pd.DataFrame) else None
    if st_df is not None and not st_df.empty and "Date" in st_df.columns and "Cost (USD)" in st_df.columns and "Search Term" in st_df.columns:
        terms_waste = waste.get("rule_a", {}).get("waste_term_norms", set())
        st_df = st_df.copy()
        st_df["_term_norm"] = st_df["Search Term"].fillna("").astype(str).str.strip().str.lower()
        st_df["_date"] = pd.to_datetime(st_df["Date"], errors="coerce").dt.date
        daily_total = st_df.groupby("_date", as_index=False)["Cost (USD)"].sum()
        daily_waste = st_df[st_df["_term_norm"].isin(terms_waste)].groupby("_date", as_index=False)["Cost (USD)"].sum()
        conv_col = "Conversions" if "Conversions" in st_df.columns else None
        if conv_col:
            st_z = pd.to_numeric(st_df[conv_col], errors="coerce").fillna(0) <= 1e-6
            daily_raw_zero = st_df[st_z].groupby("_date")["Cost (USD)"].sum()
        else:
            daily_raw_zero = pd.Series(dtype=float)
        daily_total = daily_total.sort_values("_date")
        for _, r in daily_total.iterrows():
            dt = r["_date"]
            tot = float(r["Cost (USD)"])
            waste_over_time_dates.append(str(dt))
            waste_over_time_spend.append(round(tot, 2))
            w = daily_waste[daily_waste["_date"] == dt]["Cost (USD)"].sum()
            waste_over_time_waste.append(round(float(w), 2))
            rz = float(daily_raw_zero.loc[dt]) if dt in daily_raw_zero.index else 0.0
            waste_over_time_pct_raw.append(round(100.0 * rz / tot, 1) if tot > 0 else 0.0)
            waste_over_time_raw_zero_spend.append(round(rz, 2))

    # Daily Shopping: same shape as Rule A — total spend, $ on statistical Rule D products, % on 0-conv rows
    waste_over_time_d_dates: List[str] = []
    waste_over_time_d_spend: List[float] = []
    waste_over_time_d_waste: List[float] = []
    waste_over_time_d_pct_raw: List[float] = []
    waste_over_time_d_raw_zero_spend: List[float] = []
    shop_ot = data.get("shopping_df") if isinstance(data.get("shopping_df"), pd.DataFrame) else None
    if (
        shop_ot is not None
        and not shop_ot.empty
        and "Date" in shop_ot.columns
        and "Cost (USD)" in shop_ot.columns
    ):
        pid_c, title_c = "Product Item ID", "Product Title"
        if pid_c in shop_ot.columns or title_c in shop_ot.columns:
            df_d = shop_ot.copy()
            if pid_c not in df_d.columns:
                df_d[pid_c] = ""
            if title_c not in df_d.columns:
                df_d[title_c] = ""
            df_d["_product_key"] = df_d[pid_c].fillna("").astype(str).str.strip()
            df_d.loc[df_d["_product_key"] == "", "_product_key"] = (
                df_d[title_c].fillna("").astype(str).str.strip()
            )
            df_d = df_d[df_d["_product_key"] != ""]
            if not df_d.empty:
                prods_waste = waste.get("rule_d", {}).get("waste_product_keys") or set()
                if not isinstance(prods_waste, set):
                    prods_waste = set(prods_waste)
                df_d["_date"] = pd.to_datetime(df_d["Date"], errors="coerce").dt.date
                df_d = df_d[df_d["_date"].notna()]
                if not df_d.empty:
                    daily_total_d = df_d.groupby("_date", as_index=False)["Cost (USD)"].sum()
                    daily_waste_d = (
                        df_d[df_d["_product_key"].astype(str).isin(prods_waste)]
                        .groupby("_date", as_index=False)["Cost (USD)"]
                        .sum()
                    )
                    conv_d = "Conversions" if "Conversions" in df_d.columns else None
                    if conv_d:
                        zd = pd.to_numeric(df_d[conv_d], errors="coerce").fillna(0) <= 1e-6
                        daily_raw_zero_d = df_d[zd].groupby("_date")["Cost (USD)"].sum()
                    else:
                        daily_raw_zero_d = pd.Series(dtype=float)
                    daily_total_d = daily_total_d.sort_values("_date")
                    for _, r in daily_total_d.iterrows():
                        dt = r["_date"]
                        tot_d = float(r["Cost (USD)"])
                        waste_over_time_d_dates.append(str(dt))
                        waste_over_time_d_spend.append(round(tot_d, 2))
                        w_d = daily_waste_d[daily_waste_d["_date"] == dt]["Cost (USD)"].sum()
                        waste_over_time_d_waste.append(round(float(w_d), 2))
                        rz_d = (
                            float(daily_raw_zero_d.loc[dt])
                            if dt in daily_raw_zero_d.index
                            else 0.0
                        )
                        waste_over_time_d_pct_raw.append(
                            round(100.0 * rz_d / tot_d, 1) if tot_d > 0 else 0.0
                        )
                        waste_over_time_d_raw_zero_spend.append(round(rz_d, 2))

    raw_a_spend = float(waste["rule_a"].get("raw_zero_conv_search_spend") or 0)
    raw_a_pct = float(waste["rule_a"].get("raw_zero_conv_search_pct") or 0)
    raw_d_spend = float(waste["rule_d"].get("raw_zero_conv_product_spend") or 0)
    raw_d_pct = float(waste["rule_d"].get("raw_zero_conv_product_pct") or 0)
    total_st_spend = float(waste["rule_a"].get("total_search_spend") or 0)
    # Compare apples to apples: statistical A+D vs pivot A+D vs B+C vs full sum
    raw_c_kw_spend = float(waste["rule_c"].get("raw_zero_conv_keyword_spend") or 0)
    raw_c_kw_pct = float(waste["rule_c"].get("raw_zero_conv_keyword_pct") or 0)
    top_terms_broad_l: List[str] = []
    top_terms_broad_v: List[float] = []
    stx = data.get("search_terms_df") if isinstance(data.get("search_terms_df"), pd.DataFrame) else None
    if (
        stx is not None
        and not stx.empty
        and "Search Term" in stx.columns
        and "Cost (USD)" in stx.columns
        and "Conversions" in stx.columns
    ):
        stx = stx.copy()
        stx = stx[pd.to_numeric(stx["Conversions"], errors="coerce").fillna(0) <= 1e-6]
        if not stx.empty:
            gx = stx.groupby("Search Term", as_index=False)["Cost (USD)"].sum().nlargest(15, "Cost (USD)")
            top_terms_broad_l = [str(x)[:50] for x in gx["Search Term"].tolist()]
            top_terms_broad_v = [round(float(x), 2) for x in gx["Cost (USD)"].tolist()]
    top_prod_broad_l: List[str] = []
    top_prod_broad_v: List[float] = []
    shopx = data.get("shopping_df") if isinstance(data.get("shopping_df"), pd.DataFrame) else None
    if shopx is not None and not shopx.empty and "Cost (USD)" in shopx.columns:
        dpp = shopx.copy()
        pid_c, title_c = "Product Item ID", "Product Title"
        if pid_c not in dpp.columns:
            dpp[pid_c] = ""
        if title_c not in dpp.columns:
            dpp[title_c] = ""
        dpp["_pk"] = dpp[pid_c].fillna("").astype(str).str.strip()
        dpp.loc[dpp["_pk"] == "", "_pk"] = dpp[title_c].fillna("").astype(str).str.strip()
        dpp = dpp[dpp["_pk"] != ""]
        if not dpp.empty:
            conv_c = "Conversions" if "Conversions" in dpp.columns else None
            if conv_c:
                ggp = dpp.groupby("_pk", as_index=False).agg(
                    {"Cost (USD)": "sum", conv_c: "sum", title_c: "first"}
                )
                ggp = ggp[pd.to_numeric(ggp[conv_c], errors="coerce").fillna(0) <= 1e-6]
            else:
                ggp = dpp.groupby("_pk", as_index=False).agg({"Cost (USD)": "sum", title_c: "first"})
            if not ggp.empty:
                ggp = ggp.nlargest(15, "Cost (USD)")
                for _, rr in ggp.iterrows():
                    lbl = str(rr.get(title_c, "") or "").strip() or str(rr["_pk"])
                    top_prod_broad_l.append(lbl[:50])
                    top_prod_broad_v.append(round(float(rr["Cost (USD)"]), 2))
    _broad_lbl = (
        ["A: 0-conv terms", "B: outside geo", "C: below ROAS", "D: 0-conv products"]
        if rule_b_active
        else ["A: 0-conv terms", "C: below ROAS", "D: 0-conv products"]
    )
    _broad_val = (
        [
            round(raw_a_spend, 2),
            round(float(rule_b_waste), 2),
            round(float(rule_c_waste), 2),
            round(raw_d_spend, 2),
        ]
        if rule_b_active
        else [round(raw_a_spend, 2), round(float(rule_c_waste), 2), round(raw_d_spend, 2)]
    )
    _stat_lbl = (
        [
            "A: min-clicks 0-conv",
            "B: geo (stat N/A)",
            "C: $0 conv. value kw",
            "D: min-clicks 0-conv",
        ]
        if rule_b_active
        else ["A: min-clicks 0-conv", "C: $0 conv. value kw", "D: min-clicks 0-conv"]
    )
    _stat_val = (
        [
            round(float(rule_a_waste), 2),
            0.0,
            round(raw_c_kw_spend, 2),
            round(float(rule_d_waste), 2),
        ]
        if rule_b_active
        else [
            round(float(rule_a_waste), 2),
            round(raw_c_kw_spend, 2),
            round(float(rule_d_waste), 2),
        ]
    )
    chart_data = {
        "rule_b_active": rule_b_active,
        "by_rule_broad": {"labels": _broad_lbl, "values": _broad_val},
        "by_rule_stat": {"labels": _stat_lbl, "values": _stat_val},
        "by_rule": {"labels": labels_by_rule, "values": values_by_rule},
        "rule_a_terms": {"labels": top_terms_labels, "values": top_terms_values},
        "rule_b_countries": {"labels": by_country_labels, "values": by_country_values},
        "rule_b_states": {"labels": by_state_labels, "values": by_state_values},
        "rule_b_geo_merged": (
            _merge_rule_b_geo_chart(
                by_country_labels, by_country_values, by_state_labels, by_state_values
            )
            if rule_b_active
            else {"labels": [], "values": [], "backgroundColor": []}
        ),
        "rule_d_products": {"labels": top_products_labels, "values": top_products_values},
        "waste_over_time": {
            "dates": waste_over_time_dates,
            "spend": waste_over_time_spend,
            "waste": waste_over_time_waste,
            "pct_raw_zero": waste_over_time_pct_raw,
            "raw_zero_spend": waste_over_time_raw_zero_spend,
        },
        "waste_over_time_d": {
            "dates": waste_over_time_d_dates,
            "spend": waste_over_time_d_spend,
            "waste": waste_over_time_d_waste,
            "pct_raw_zero": waste_over_time_d_pct_raw,
            "raw_zero_spend": waste_over_time_d_raw_zero_spend,
        },
        "rule_a_terms_broad": {"labels": top_terms_broad_l, "values": top_terms_broad_v},
        "rule_d_products_broad": {"labels": top_prod_broad_l, "values": top_prod_broad_v},
        "rule_c_keywords_broad": _chart_rule_c_broad_keywords(waste["rule_c"].get("top_drivers_df")),
        "rule_c_keywords_stat_zero": _chart_rule_c_stat_zero_keywords(data.get("keywords_df")),
    }
    chart_data_js = json.dumps(chart_data)
    csv_rows = ""
    if csv_paths:
        for p in csv_paths:
            if p.exists():
                name = html.escape(p.name)
                csv_rows += f'<li><a href="{name}" download>{name}</a></li>'
    if not csv_rows:
        csv_rows = "<li>Run analysis to generate CSVs alongside this HTML (same folder).</li>"

    # Build table rows for drill-downs
    def _table_rows(df: Optional[pd.DataFrame], max_rows: int = 50) -> str:
        if df is None or not isinstance(df, pd.DataFrame) or df.empty:
            return "<tr><td colspan='10'>No data</td></tr>"
        df = df.head(max_rows)
        cols = list(df.columns)
        rows = []
        for _, r in df.iterrows():
            cells = "".join(f"<td>{_format_report_table_cell(r[c], str(c))}</td>" for c in cols)
            rows.append(f"<tr>{cells}</tr>")
        return "\n".join(rows)

    def _table_header(df: pd.DataFrame) -> str:
        return "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)

    df_a = waste["rule_a"].get("top_drivers_df")
    df_bc = waste["rule_b"].get("by_country_df")
    df_bs = waste["rule_b"].get("by_state_df")
    df_bcamp = waste["rule_b"].get("top_campaigns_df")
    title_bc = "Rule B — Wasted spend by country"
    title_bs = "Rule B — Wasted spend by state (US)"
    title_bcamp = "Rule B — Top campaigns (wasted spend)"
    # When Rule B waste tables are empty, use total spend from geographic_df so tables are not empty
    if rule_b_active and df_geo is not None and not df_geo.empty and "Cost (USD)" in df_geo.columns:
        if (df_bc is None or df_bc.empty) and "Country Code" in df_geo.columns:
            df_bc = df_geo.groupby("Country Code", as_index=False)["Cost (USD)"].sum().sort_values("Cost (USD)", ascending=False)
            title_bc = "Rule B — Spend by country (geo)"
        if (df_bs is None or df_bs.empty) and "State Code" in df_geo.columns:
            has_state = (df_geo["State Code"].fillna("").astype(str).str.strip() != "")
            if has_state.any():
                df_bs = df_geo.loc[has_state].groupby("State Code", as_index=False)["Cost (USD)"].sum()
                df_bs = df_bs[df_bs["State Code"].astype(str).str.strip() != ""].sort_values("Cost (USD)", ascending=False)
                title_bs = "Rule B — Spend by state (geo)"
        if (df_bcamp is None or df_bcamp.empty) and "Campaign Name" in df_geo.columns:
            df_bcamp = df_geo.groupby("Campaign Name", as_index=False)["Cost (USD)"].sum().sort_values("Cost (USD)", ascending=False).head(50)
            title_bcamp = "Rule B — Spend by campaign (geo)"
    df_c = waste["rule_c"].get("top_drivers_df")
    if df_c is None or not isinstance(df_c, pd.DataFrame):
        df_c = pd.DataFrame()
    df_d = waste["rule_d"].get("top_drivers_df")
    table_a = _table_rows(df_a) if df_a is not None and not df_a.empty else "<tr><td>No data</td></tr>"
    header_a = _table_header(df_a) if df_a is not None and not df_a.empty else "<th>Search Term</th><th>Cost (USD)</th>"
    table_bc = _table_rows(df_bc)
    header_bc = _table_header(df_bc) if df_bc is not None and not df_bc.empty else "<th>Country Code</th><th>Cost (USD)</th>"
    table_bs = _table_rows(df_bs)
    header_bs = _table_header(df_bs) if df_bs is not None and not df_bs.empty else "<th>State Code</th><th>Cost (USD)</th>"
    table_bcamp = _table_rows(df_bcamp)
    header_bcamp = _table_header(df_bcamp) if df_bcamp is not None and not df_bcamp.empty else "<th>Campaign Name</th><th>Cost (USD)</th>"
    table_c = _table_rows(df_c, max_rows=100)
    header_c = _table_header(df_c) if df_c is not None and not df_c.empty else "<th>Keyword</th><th>Cost (USD)</th><th>Conversions</th>"
    table_d = _table_rows(df_d)
    header_d = _table_header(df_d) if df_d is not None and not df_d.empty else "<th>Product</th><th>Cost (USD)</th>"

    df_a_broad = _df_broad_zero_conv_search_terms(data)
    df_d_broad_tbl = _df_broad_zero_conv_products_table(data)
    df_c_stat_tbl = _df_stat_c_zero_conv_value_keywords(data)
    table_a_broad = _table_rows(df_a_broad)
    header_a_broad = _table_header(df_a_broad) if not df_a_broad.empty else "<th>Search Term</th><th>Cost (USD)</th>"
    table_d_broad = _table_rows(df_d_broad_tbl)
    header_d_broad = _table_header(df_d_broad_tbl) if not df_d_broad_tbl.empty else "<th>Product</th><th>Cost (USD)</th>"
    table_c_stat = _table_rows(df_c_stat_tbl, max_rows=100)
    header_c_stat = _table_header(df_c_stat_tbl) if not df_c_stat_tbl.empty else "<th>Keyword</th><th>Cost (USD)</th>"

    inv = investigation if investigation is not None else build_investigation_tables(data)

    def _safe_df(x: Any) -> pd.DataFrame:
        return x if (x is not None and isinstance(x, pd.DataFrame)) else pd.DataFrame()

    df_camp_below = _safe_df(inv.get("campaigns_below_df"))
    df_ag_search_below = _safe_df(inv.get("ad_groups_below_df"))
    df_top_camp = _safe_df(inv.get("top_campaigns_df"))
    df_top_ag = _safe_df(inv.get("top_ad_groups_df"))
    df_ag_pmax_below = _safe_df(inv.get("asset_groups_below_df"))
    df_top_ag_pmax = _safe_df(inv.get("top_asset_groups_df"))
    df_top_kw_spend = _safe_df(inv.get("top_keywords_by_spend_df"))
    account_roas_entity = float(inv.get("account_roas") or 0)
    pmax_blend_roas = float(inv.get("pmax_account_roas") or 0)
    table_campaigns_below = _table_rows(df_camp_below)
    header_campaigns_below = _table_header(df_camp_below) if not df_camp_below.empty else "<th>Campaign</th><th>Cost</th><th>Revenue</th><th>ROAS</th><th>COS</th>"
    table_ad_groups_below = _table_rows(df_ag_search_below)
    header_ad_groups_below = _table_header(df_ag_search_below) if not df_ag_search_below.empty else "<th>Campaign</th><th>Ad Group</th><th>Cost</th><th>Revenue</th><th>ROAS</th>"
    table_top_campaigns = _table_rows(df_top_camp)
    header_top_campaigns = _table_header(df_top_camp) if not df_top_camp.empty else "<th>Campaign</th><th>Cost</th><th>Revenue</th><th>ROAS</th><th>COS</th>"
    table_top_ad_groups = _table_rows(df_top_ag)
    header_top_ad_groups = _table_header(df_top_ag) if not df_top_ag.empty else "<th>Campaign</th><th>Ad Group</th><th>Cost</th><th>Revenue</th><th>ROAS</th>"
    table_ag_pmax_below = _table_rows(df_ag_pmax_below, max_rows=50)
    header_ag_pmax_below = _table_header(df_ag_pmax_below) if not df_ag_pmax_below.empty else "<th>Campaign</th><th>Asset Group</th><th>Cost</th><th>Revenue</th><th>ROAS</th>"
    table_top_ag_pmax = _table_rows(df_top_ag_pmax, max_rows=40)
    header_top_ag_pmax = _table_header(df_top_ag_pmax) if not df_top_ag_pmax.empty else header_ag_pmax_below
    table_top_kw = _table_rows(df_top_kw_spend, max_rows=45)
    header_top_kw = _table_header(df_top_kw_spend) if not df_top_kw_spend.empty else "<th>Keyword</th><th>Cost</th><th>Revenue</th><th>ROAS</th><th>COS</th>"

    if not df_ag_pmax_below.empty:
        html_pmax_below = (
            "<h3 style='font-size:15px;'>Below PMax blend</h3>"
            f"<table><thead><tr>{header_ag_pmax_below}</tr></thead><tbody>{table_ag_pmax_below}</tbody></table>"
        )
    else:
        html_pmax_below = "<p style='color:#888;'>No PMax asset group rows in this date range (or no groups below blend).</p>"
    html_top_ag_pmax = (
        f"<table><thead><tr>{header_top_ag_pmax}</tr></thead><tbody>{table_top_ag_pmax}</tbody></table>"
        if not df_top_ag_pmax.empty
        else "<p style='color:#888;'>No PMax asset group data.</p>"
    )
    html_top_kw = (
        f"<table><thead><tr>{header_top_kw}</tr></thead><tbody>{table_top_kw}</tbody></table>"
        if not df_top_kw_spend.empty
        else "<p style='color:#888;'>No keyword rows.</p>"
    )

    _js_contact = json.dumps(STATBID_CONTACT_EMAIL.strip())
    _lbl_broad = (
        "Broad — Zero-conv search terms (A) · Target geos (B) · Below-account ROAS keywords (C) · Zero-conv products (D)"
        if rule_b_active
        else "Broad — Zero-conv search terms (A) · Below-account ROAS keywords (C) · Zero-conv products (D)"
    )
    _lbl_stat = "Statistical — A · B · C · D" if rule_b_active else "Statistical — A · C · D"
    _ctx_stat = (
        "<p><strong>Statistical view</strong> — For terms and products we only count no-conversion spend after enough clicks that zero is unlikely to be random. Rule C here is keywords with <strong>$0</strong> conversion value. <strong>Rule B (geo)</strong> is in the charts section below (same data as Broad). Dollar amounts are usually smaller than Broad.</p>"
        if rule_b_active
        else "<p><strong>Statistical view</strong> — For terms and products we only count no-conversion spend after enough clicks that zero is unlikely to be random. Rule C here is keywords with <strong>$0</strong> conversion value. Dollar amounts are usually smaller than Broad.</p>"
    )
    _frag_jump_b = '      <a href="#rule-b">Rule B</a>\n' if rule_b_active else ""
    _frag_card_b_broad = (
        f"""
      <div class="card">
        <h3>Rule B — Spend outside target geos</h3>
        <div class="value">${rule_b_waste:,.2f}</div>
      </div>"""
        if rule_b_active
        else ""
    )
    _frag_card_b_stat = (
        f"""
      <div class="card mvp">
        <h3>Rule B — Spend outside target geos</h3>
        <div class="value">$0.00</div>
        <p class="card-sub">No statistical B — use <strong>Broad</strong> for geo.</p>
      </div>"""
        if rule_b_active
        else ""
    )
    _frag_broad_chart_b = (
        """
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule B — geo</h3>
        <p style="font-size:13px;color:#718096;margin:24px 0;line-height:1.5;">Country &amp; state charts are <strong>below</strong> (same in both views).</p>
      </div>"""
        if rule_b_active
        else ""
    )
    _frag_stat_chart_b = (
        """
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule B — statistical row</h3>
        <p style="font-size:13px;color:#718096;margin:24px 0;line-height:1.5;">No chart — geo waste is only in the <strong>broad</strong> row (Rule B). Placeholder to match A–B–C–D card order.</p>
      </div>"""
        if rule_b_active
        else ""
    )
    _frag_geo_section = (
        f"""
    <p class="section-label">Rule B — Geo (both views)</p>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:280px;">
        <h3>Country &amp; state spend (one chart)</h3>
        <p style="font-size:12px;color:#718096;margin:0 0 10px 0;">Top geos by spend (countries and states/regions merged, sorted). <strong style="color:#dd6b20;">Orange</strong> = country · <strong style="color:#9c4221;">Dark red</strong> = state/region.</p>
        <canvas id="chartRuleBGeo"></canvas>
      </div>
    </div>"""
        if rule_b_active
        else ""
    )
    _frag_rule_b_drill = (
        f"""
    <section id="rule-b">
      <h2>Rule B — Spend by country & state (geo)</h2>
      <h3 style="margin:16px 0 8px 0;font-size:15px;">By country</h3>
      <table><thead><tr>{header_bc}</tr></thead><tbody>{table_bc}</tbody></table>
      <h3 style="margin:24px 0 8px 0;font-size:15px;">By state</h3>
      <table><thead><tr>{header_bs}</tr></thead><tbody>{table_bs}</tbody></table>
    </section>
    <section>
      <h2>{html.escape(title_bcamp)}</h2>
      <table><thead><tr>{header_bcamp}</tr></thead><tbody>{table_bcamp}</tbody></table>
    </section>"""
        if rule_b_active
        else ""
    )
    _pf = bool((portfolio_preamble_html or "").strip())
    _jump_block = f"""    <p class="jump">
      <a href="#rule-a">Rule A</a>
{_frag_jump_b}      <a href="#rule-c">Rule C (V1.1)</a>
      <a href="#rule-d">Rule D</a>
      <a href="#investigate-entities">Campaigns/AGs</a>
      <a href="#investigate-pmax">PMax AGs</a>
      <a href="#investigate-keywords">Top keywords</a>
      <a href="#csv-export">CSV export</a>
      <a href="#cta">Contact</a>
    </p>
"""
    if _pf:
        _after_header_block = f"""{portfolio_preamble_html}
    <div id="portfolio-merged-dashboard">
{_jump_block}"""
    else:
        _after_header_block = f"""{_jump_block}{portfolio_preamble_html}"""
    _portfolio_client_js = PORTFOLIO_CLIENT_IFRAME_JS if _pf else ""
    _close_container_block = (
        """    </div>
    <div id="portfolio-client-wrap" style="display:none;margin-top:12px;">
      <p style="font-size:13px;color:#4a5568;margin:0 0 10px 0;">Client dashboard (embedded). Scroll inside the frame.</p>
      <iframe id="portfolioClientIframe" title="Selected client Wasted Spend report" style="width:100%;min-height:85vh;border:1px solid #cbd5e0;border-radius:8px;background:#fff;"></iframe>
    </div>
  </div>"""
        if _pf
        else """  </div>"""
    )
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="generator" content="WastedSpend-dashboard-v3">
  <title>Wasted Spend — {("Wholistic (all clients)" if _pf else client_esc)}</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 24px; background: #f5f5f5; }}
    .container {{ max-width: 1000px; margin: 0 auto; }}
    h1 {{ color: #1a1a1a; margin-bottom: 4px; }}
    .prd {{ font-size: 13px; color: #4a5568; margin-bottom: 8px; }}
    .meta {{ color: #666; font-size: 14px; margin-bottom: 16px; }}
    .jump {{ font-size: 13px; margin-bottom: 20px; }}
    .jump a {{ margin-right: 14px; color: #1a365d; }}
    .cards {{ display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 32px; }}
    .card {{ background: #fff; border-radius: 8px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,.1); min-width: 140px; flex: 1 1 160px; }}
    .card h3 {{ margin: 0 0 8px 0; font-size: 12px; color: #666; line-height: 1.3; }}
    .card .card-sub {{ font-size: 11px; color: #718096; margin: 6px 0 0 0; line-height: 1.35; }}
    .section-label {{ font-size: 14px; font-weight: 700; color: #1a365d; margin: 24px 0 12px 0; padding-bottom: 8px; border-bottom: 2px solid #cbd5e0; }}
    .card .value {{ font-size: 22px; font-weight: 600; color: #c00; }}
    .card.total .value {{ color: #1a1a1a; }}
    .card.mvp {{ border: 2px solid #1a365d; }}
    .card.v11 {{ background: #fafafa; border: 1px dashed #a0aec0; }}
    .card-line {{ margin: 6px 0 0 0; font-size: 15px; color: #333; }}
    .card-label {{ display: block; font-size: 12px; color: #888; font-weight: 600; margin-bottom: 2px; }}
    .card-hint {{ font-size: 11px; color: #718096; line-height: 1.35; margin: 10px 0 0 0; padding-top: 8px; border-top: 1px solid #edf2f7; }}
    .chart-row {{ display: flex; flex-wrap: wrap; gap: 24px; margin-bottom: 32px; }}
    .chart-box {{ background: #fff; border-radius: 8px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,.1); flex: 1; min-width: 280px; }}
    .chart-box h3 {{ margin: 0 0 16px 0; font-size: 16px; }}
    .chart-box canvas {{ max-height: 260px; }}
    section {{ background: #fff; border-radius: 8px; padding: 20px; margin-bottom: 24px; box-shadow: 0 1px 3px rgba(0,0,0,.1); }}
    section h2 {{ margin: 0 0 16px 0; font-size: 18px; border-bottom: 1px solid #eee; padding-bottom: 8px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 8px 12px; border-bottom: 1px solid #eee; }}
    th {{ background: #f9f9f9; }}
    .csv-box {{ background: #edf2f7; border-radius: 8px; padding: 16px 20px; margin-bottom: 24px; }}
    .csv-box ul {{ margin: 8px 0 0 18px; }}
    .cta {{ background: #1a365d; color: #fff; border-radius: 8px; padding: 24px; margin-top: 24px; }}
    .cta h2 {{ color: #fff; border: none; }}
    .cta form {{ display: grid; gap: 12px; max-width: 480px; }}
    .cta label {{ display: block; font-size: 12px; opacity: .9; }}
    .cta input, .cta textarea {{ padding: 8px 12px; border: none; border-radius: 4px; width: 100%; box-sizing: border-box; }}
    .cta textarea {{ min-height: 72px; font-family: inherit; }}
    .cta button {{ padding: 12px 24px; background: #e53e3e; color: #fff; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; width: fit-content; }}
    .cta button:hover {{ background: #c53030; }}
    #confirm {{ margin-top: 12px; padding: 12px; background: rgba(255,255,255,.2); border-radius: 6px; display: none; }}
    .spend-context {{ background: #f7fafc; border-left: 4px solid #3182ce; padding: 14px 18px; margin: 16px 0 20px 0; font-size: 14px; line-height: 1.55; color: #2d3748; border-radius: 0 8px 8px 0; }}
    .spend-context p {{ margin: 0 0 12px 0; }}
    .spend-context p:last-child {{ margin-bottom: 0; }}
    .spend-context strong {{ color: #1a365d; }}
    .spend-type-picker {{ margin: 12px 0 16px 0; padding: 12px 14px; background: #fff; border-radius: 8px; border: 1px solid #cbd5e0; }}
    .spend-type-picker label {{ font-weight: 600; color: #1a365d; }}
    .spend-type-picker select {{ font-size: 14px; padding: 8px 12px; margin-left: 10px; min-width: 300px; max-width: 100%; }}
    .report-table-fold {{ margin: 12px 0 16px 0; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; background: #fff; }}
    .report-table-fold > summary {{ list-style: none; cursor: pointer; padding: 12px 16px; font-weight: 600; color: #1a365d; background: #edf2f7; user-select: none; font-size: 14px; }}
    .report-table-fold > summary::-webkit-details-marker {{ display: none; }}
    .report-table-fold > summary::before {{ content: '▶ '; font-size: 10px; opacity: .65; margin-right: 6px; }}
    .report-table-fold[open] > summary::before {{ content: '▼ '; }}
    .report-table-fold[open] > summary {{ border-bottom: 1px solid #e2e8f0; margin-bottom: 0; }}
    .report-table-fold .report-table-inner {{ overflow-x: auto; padding: 4px 8px 12px 8px; }}
    .report-table-fold table {{ margin-top: 0; }}
  </style>
</head>
<body>
  <div class="container">
    <h1>{"Wasted Spend — Wholistic (all clients)" if _pf else "Wasted Spend"}</h1>
    <p class="meta">{client_esc} · {customer_esc} · {html.escape(preset_label)} · {date_esc}</p>
    <p style="font-size:12px;color:#38a169;background:#f0fff4;padding:8px 12px;border-radius:6px;border:1px solid #9ae6b4;margin-bottom:8px;"><strong>New report</strong> — generated {html.escape(pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"))}. Open only the file path printed in the console after this run.</p>
{_after_header_block}    <div class="spend-type-picker">
      <label for="spendTypeSelect">Spend recognition</label>
      <select id="spendTypeSelect" aria-label="Broad or statistical spend view">
        <option value="stat" selected>Statistical — higher-confidence slice</option>
        <option value="broad">Broad — full-rule spend</option>
      </select>
    </div>

    <div id="spendCtxStat" class="spend-context">
{_ctx_stat}
    </div>
    <div id="spendCtxBroad" class="spend-context" style="display:none;">
      <p><strong>Broad view</strong> — All spend that matches each rule in a straightforward way: zero-conv search terms and shopping products, spend outside target geos, keywords below account ROAS. The wide net; numbers are usually larger than Statistical.</p>
    </div>

    <div id="panel-broad" class="spend-type-panel" style="display:none;">
    <p class="section-label">{_lbl_broad}</p>
    <div class="cards">
      <div class="card">
        <h3>Rule A — All zero-conv search terms</h3>
        <div class="value">${raw_a_spend:,.2f}</div>
        <p class="card-sub">{raw_a_pct:.1f}% of search-term spend</p>
      </div>{_frag_card_b_broad}
      <div class="card">
        <h3>Rule C — Below account ROAS (keywords)</h3>
        <div class="value">${waste['rule_c']['total_waste_usd']:,.2f}</div>
        <p class="card-sub">{waste['rule_c']['pct_of_keyword_spend']:.1f}% of keyword spend · {waste['rule_c']['n_keywords_waste']:,} keywords (see table)</p>
      </div>
      <div class="card">
        <h3>Rule D — All zero-conv shopping products</h3>
        <div class="value">${raw_d_spend:,.2f}</div>
        <p class="card-sub">{raw_d_pct:.1f}% of product spend</p>
      </div>
    </div>

    <p class="section-label">Charts — Broad view (same A–D rules as the first card row)</p>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:280px;">
        <h3>Broad $ (cards row 1)</h3>
        <canvas id="chartByRuleBroad"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule A — top terms (all 0-conv, pivot)</h3>
        <canvas id="chartTermsBroad"></canvas>
      </div>{_frag_broad_chart_b}
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule C — top keywords (below account ROAS)</h3>
        <canvas id="chartKeywordsCBroad"></canvas>
      </div>
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule D — top products (all 0-conv, pivot)</h3>
        <canvas id="chartProductsBroad"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:100%;">
        <h3>Rule A — over time, pivot (both $: total vs 0-conv rows)</h3>
        <canvas id="chartWasteOverTimePivotA"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:100%;">
        <h3>Rule D — over time, pivot (both $: total vs 0-conv rows)</h3>
        <canvas id="chartWasteOverTimePivotD"></canvas>
        <p id="chartWasteOverTimePivotDEmpty" style="display:none;font-size:13px;color:#888;">No daily Shopping data for pivot time chart.</p>
      </div>
    </div>
    </div>

    <div id="panel-stat" class="spend-type-panel">
    <p class="section-label">{_lbl_stat}</p>
    <div class="cards">
      <div class="card mvp">
        <h3>Rule A — Min-clicks, zero-conv terms</h3>
        <div class="value">${rule_a_waste:,.2f}</div>
        <p class="card-sub">{waste['rule_a']['n_terms_waste']:,} terms</p>
      </div>{_frag_card_b_stat}
      <div class="card mvp">
        <h3>Rule C — $0 conv. value (keywords)</h3>
        <div class="value">${raw_c_kw_spend:,.2f}</div>
        <p class="card-sub">{raw_c_kw_pct:.1f}% of keyword spend (pivot)</p>
      </div>
      <div class="card mvp">
        <h3>Rule D — Min-clicks, zero-conv products</h3>
        <div class="value">${rule_d_waste:,.2f}</div>
        <p class="card-sub">{waste['rule_d']['n_products_waste']:,} products</p>
      </div>
    </div>

    <p class="section-label">Charts — Statistical view (same A–D layout as the second card row)</p>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:280px;">
        <h3>Statistical $ (cards row 2)</h3>
        <canvas id="chartByRuleStat"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule A — top terms (min-clicks 0-conv)</h3>
        <canvas id="chartTerms"></canvas>
      </div>{_frag_stat_chart_b}
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule C — top keywords ($0 conv. value)</h3>
        <canvas id="chartKeywordsCStat"></canvas>
      </div>
      <div class="chart-box" style="flex:1 1 260px;min-width:220px;">
        <h3>Rule D — top products (min-clicks 0-conv)</h3>
        <canvas id="chartProducts"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:280px;">
        <h3>Rule C — Top keywords below account ROAS</h3>
        <p style="font-size:12px;color:#718096;margin:0 0 10px 0;">Main Rule C chart: wasted spend on keywords under account ROAS. The chart in the row above shows only <strong>$0 conversion value</strong> keywords (often empty).</p>
        <canvas id="chartRuleCBelowRoasStatPanel"></canvas>
        <p id="chartRuleCBelowRoasStatEmpty" style="display:none;font-size:13px;color:#888;margin-top:8px;">No below-ROAS keyword rows for this report.</p>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:100%;">
        <h3>Rule A — over time, statistical</h3>
        <canvas id="chartWasteOverTimeStatA"></canvas>
      </div>
    </div>
    <div class="chart-row">
      <div class="chart-box" style="flex:1 1 100%;min-width:100%;">
        <h3>Rule D — over time, statistical</h3>
        <canvas id="chartWasteOverTimeStatD"></canvas>
        <p id="chartWasteOverTimeStatDEmpty" style="display:none;font-size:13px;color:#888;">No daily Shopping data.</p>
      </div>
    </div>
    </div>

{_frag_geo_section}
    <div class="csv-box" id="csv-export">
      <strong>CSV export</strong> (same folder as this HTML — click to download)
      <ul>{csv_rows}</ul>
    </div>

    <div id="drill-broad" class="spend-type-panel" style="display:none;">
    <section id="rule-a-broad">
      <h2>Rule A — All zero-conversion search terms (broad)</h2>
      <p style="color:#666;font-size:13px;">Pivot-style: any term with no conversions in period. Sort by spend.</p>
      <table><thead><tr>{header_a_broad}</tr></thead><tbody>{table_a_broad}</tbody></table>
    </section>
    <section id="rule-c">
      <h2>Rule C — Below account ROAS (broad)</h2>
      <p style="color:#666;font-size:14px;margin-bottom:12px;">V1.1 preview — below <strong>account</strong> ROAS.</p>
      <table><thead><tr>{header_c}</tr></thead><tbody>{table_c}</tbody></table>
    </section>
    <section id="rule-d-broad">
      <h2>Rule D — All zero-conversion products (broad)</h2>
      <p style="color:#666;font-size:13px;">Shopping: any product with no conversions.</p>
      <table><thead><tr>{header_d_broad}</tr></thead><tbody>{table_d_broad}</tbody></table>
    </section>
    </div>

    <div id="drill-stat" class="spend-type-panel">
    <section id="rule-a">
      <h2>Rule A — Min-clicks zero-conv terms (statistical)</h2>
      <p style="color:#666;font-size:13px;">Spend on terms with zero conversions after enough clicks for a reliable signal.</p>
      <table><thead><tr>{header_a}</tr></thead><tbody>{table_a}</tbody></table>
    </section>
    <section id="rule-c-stat">
      <h2>Rule C — $0 conversion value keywords (statistical)</h2>
      <p style="color:#666;font-size:14px;margin-bottom:12px;">Keywords whose tracked conversion value is $0 in period.</p>
      <table><thead><tr>{header_c_stat}</tr></thead><tbody>{table_c_stat}</tbody></table>
    </section>
    <section id="rule-d">
      <h2>Rule D — Min-clicks zero-conv products (statistical)</h2>
      <p style="color:#666;font-size:13px;">Products with zero conversions after min-clicks threshold.</p>
      <table><thead><tr>{header_d}</tr></thead><tbody>{table_d}</tbody></table>
    </section>
    </div>

{_frag_rule_b_drill}
    <p class="meta" style="margin:8px 0 16px 0;font-size:12px;color:#718096;"><strong>Rule C (jump link):</strong> below-account ROAS table is under <strong>Broad</strong> drill-downs; $0 conversion-value keywords under <strong>Statistical</strong>.</p>

    <section id="investigate-entities">
      <h2>Where waste hides — campaigns & ad groups (Search) vs account ROAS</h2>
      <p style="color:#666;font-size:14px;margin-bottom:12px;">Compare to <strong>account ROAS {account_roas_entity:.2f}x</strong> from keyword data. <strong>COS</strong> = cost ÷ conversion value (higher = worse). Use longer windows (90–365d) for stabler calls.</p>
      <h3 style="margin:16px 0 8px 0;font-size:15px;">Campaigns below account ROAS</h3>
      <table><thead><tr>{header_campaigns_below}</tr></thead><tbody>{table_campaigns_below}</tbody></table>
      <h3 style="margin:24px 0 8px 0;font-size:15px;">Ad groups below account ROAS</h3>
      <table><thead><tr>{header_ad_groups_below}</tr></thead><tbody>{table_ad_groups_below}</tbody></table>
      <h3 style="margin:24px 0 8px 0;font-size:15px;">Top campaigns by spend (Spend, Revenue, ROAS)</h3>
      <table><thead><tr>{header_top_campaigns}</tr></thead><tbody>{table_top_campaigns}</tbody></table>
      <h3 style="margin:24px 0 8px 0;font-size:15px;">Top ad groups by spend (Spend, Revenue, ROAS, COS)</h3>
      <table><thead><tr>{header_top_ad_groups}</tr></thead><tbody>{table_top_ad_groups}</tbody></table>
    </section>

    <section id="investigate-pmax">
      <h2>Performance Max — asset groups below blended ROAS</h2>
      <p style="color:#666;font-size:14px;margin-bottom:12px;">Blended PMax ROAS for period: <strong>{pmax_blend_roas:.2f}x</strong>. Asset groups with spend ≥$25 and ROAS below that blend.</p>
      {html_pmax_below}
      <h3 style="margin:24px 0 8px 0;font-size:15px;">Top PMax asset groups by spend</h3>
      {html_top_ag_pmax}
    </section>

    <section id="investigate-keywords">
      <h2>Top keywords by spend (revenue, ROAS, COS)</h2>
      <p style="color:#666;font-size:14px;margin-bottom:12px;">Largest keyword spend in period — review match types and negatives. Use 90–365d for Rule C–style stability.</p>
      {html_top_kw}
    </section>

    <section class="cta" id="cta">
      <h2>Want help tackling your wasted spend?</h2>
      <p>Contact StatBid. Account ID and date preset are prefilled (PRD §6).</p>
      <form id="ctaForm">
        <label>Google Ads customer ID</label>
        <input type="text" name="account" id="fldAccount" value="{customer_esc}" readonly>
        <label>Date range / preset</label>
        <input type="text" name="daterange" id="fldRange" value="{html.escape(preset_label)} · {date_esc}" readonly>
        <label>Your message (optional)</label>
        <textarea name="message" id="fldMsg" placeholder="What would you like to focus on?"></textarea>
        <button type="button" onclick="submitInquiry()">Open email to StatBid</button>
      </form>
      <div id="confirm">Thanks — if your mail app didn’t open, copy the details above and email StatBid directly.</div>
{_close_container_block}

  <script>
    const data = {chart_data_js};
    const opts = {{ responsive: true, maintainAspectRatio: true, plugins: {{ legend: {{ display: false }} }} }};
    const colors5 = ['#e53e3e','#dd6b20','#718096','#d69e2e','#1a365d'];
    const colors4 = ['#e53e3e','#d69e2e','#9ca3af','#1a365d'];
    const colBroad = (data.rule_b_active) ? ['#e53e3e','#dd6b20','#718096','#d69e2e'] : ['#e53e3e','#718096','#d69e2e'];
    const colStat = (data.rule_b_active) ? ['#e53e3e','#d69e2e','#9ca3af','#1a365d'] : ['#e53e3e','#9ca3af','#1a365d'];
    if (data.by_rule_broad && data.by_rule_broad.labels && data.by_rule_broad.labels.length) {{
      new Chart(document.getElementById('chartByRuleBroad'), {{ type: 'bar', data: {{ labels: data.by_rule_broad.labels, datasets: [{{ label: '$', data: data.by_rule_broad.values, backgroundColor: colBroad }}] }}, options: {{ ...opts, plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true }} }} }} }});
    }}
    if (data.by_rule_stat && data.by_rule_stat.labels && data.by_rule_stat.labels.length) {{
      new Chart(document.getElementById('chartByRuleStat'), {{ type: 'bar', data: {{ labels: data.by_rule_stat.labels, datasets: [{{ label: '$', data: data.by_rule_stat.values, backgroundColor: colStat }}] }}, options: {{ ...opts, plugins: {{ legend: {{ display: false }} }}, scales: {{ y: {{ beginAtZero: true }} }} }} }});
    }}
    if (data.rule_a_terms_broad && data.rule_a_terms_broad.labels && data.rule_a_terms_broad.labels.length) {{
      new Chart(document.getElementById('chartTermsBroad'), {{ type: 'bar', data: {{ labels: data.rule_a_terms_broad.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_a_terms_broad.values, backgroundColor: '#fc8181' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    }}
    if (data.rule_d_products_broad && data.rule_d_products_broad.labels && data.rule_d_products_broad.labels.length) {{
      new Chart(document.getElementById('chartProductsBroad'), {{ type: 'bar', data: {{ labels: data.rule_d_products_broad.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_d_products_broad.values, backgroundColor: '#f6e05e' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    }}
    if (data.rule_c_keywords_broad && data.rule_c_keywords_broad.labels && data.rule_c_keywords_broad.labels.length) {{
      new Chart(document.getElementById('chartKeywordsCBroad'), {{ type: 'bar', data: {{ labels: data.rule_c_keywords_broad.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_c_keywords_broad.values, backgroundColor: '#68d391' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    }}
    if (data.rule_c_keywords_stat_zero && data.rule_c_keywords_stat_zero.labels && data.rule_c_keywords_stat_zero.labels.length) {{
      new Chart(document.getElementById('chartKeywordsCStat'), {{ type: 'bar', data: {{ labels: data.rule_c_keywords_stat_zero.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_c_keywords_stat_zero.values, backgroundColor: '#a0aec0' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    }}
    (function() {{
      var el = document.getElementById('chartRuleCBelowRoasStatPanel');
      var em = document.getElementById('chartRuleCBelowRoasStatEmpty');
      if (data.rule_c_keywords_broad && data.rule_c_keywords_broad.labels && data.rule_c_keywords_broad.labels.length) {{
        new Chart(el, {{ type: 'bar', data: {{ labels: data.rule_c_keywords_broad.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_c_keywords_broad.values, backgroundColor: '#68d391' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
        if (em) em.style.display = 'none';
      }} else if (em) {{ em.style.display = 'block'; }}
    }})();
    if (data.rule_a_terms.labels.length) new Chart(document.getElementById('chartTerms'), {{ type: 'bar', data: {{ labels: data.rule_a_terms.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_a_terms.values, backgroundColor: '#e53e3e' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    (function() {{
      var g = data.rule_b_geo_merged || {{ labels: [], values: [], backgroundColor: [] }};
      if (data.rule_b_active && g.labels && g.labels.length) {{
        new Chart(document.getElementById('chartRuleBGeo'), {{
          type: 'bar',
          data: {{
            labels: g.labels,
            datasets: [{{
              label: 'Cost (USD)',
              data: g.values,
              backgroundColor: (g.backgroundColor && g.backgroundColor.length === g.labels.length) ? g.backgroundColor : '#dd6b20'
            }}]
          }},
          options: {{
            ...opts,
            indexAxis: 'y',
            plugins: {{ legend: {{ display: false }} }},
            scales: {{ x: {{ beginAtZero: true, title: {{ display: true, text: 'USD' }} }} }}
          }}
        }});
      }}
    }})();
    if (data.rule_d_products.labels.length) new Chart(document.getElementById('chartProducts'), {{ type: 'bar', data: {{ labels: data.rule_d_products.labels, datasets: [{{ label: 'Cost (USD)', data: data.rule_d_products.values, backgroundColor: '#d69e2e' }}] }}, options: {{ ...opts, indexAxis: 'y', scales: {{ x: {{ beginAtZero: true }} }} }} }});
    function _lineChartPivotUsd(canvasId, dates, spend, rawZeroSpend, totalLab, zeroLab) {{
      const z = (rawZeroSpend && rawZeroSpend.length === dates.length) ? rawZeroSpend : dates.map(function() {{ return 0; }});
      return new Chart(document.getElementById(canvasId), {{
        type: 'line',
        data: {{
          labels: dates,
          datasets: [
            {{ label: totalLab, data: spend, borderColor: '#4a5568', fill: false, tension: 0.15 }},
            {{ label: zeroLab, data: z, borderColor: '#805ad5', fill: false, tension: 0.15 }}
          ]
        }},
        options: {{
          responsive: true, maintainAspectRatio: true,
          interaction: {{ mode: 'index', intersect: false }},
          plugins: {{ legend: {{ display: true, position: 'bottom' }} }},
          scales: {{ y: {{ beginAtZero: true, title: {{ display: true, text: 'USD' }} }} }}
        }}
      }});
    }}
    function _lineChartStat(canvasId, dates, spend, waste, sLab, wLab) {{
      const w = (waste && waste.length === dates.length) ? waste : dates.map(function() {{ return 0; }});
      return new Chart(document.getElementById(canvasId), {{
        type: 'line',
        data: {{
          labels: dates,
          datasets: [
            {{ label: sLab, data: spend, borderColor: '#4a5568', fill: false, tension: 0.15 }},
            {{ label: wLab, data: w, borderColor: '#e53e3e', fill: false, tension: 0.15 }}
          ]
        }},
        options: {{
          responsive: true, maintainAspectRatio: true,
          interaction: {{ mode: 'index', intersect: false }},
          plugins: {{ legend: {{ display: true, position: 'bottom' }} }},
          scales: {{ y: {{ beginAtZero: true, title: {{ display: true, text: 'USD' }} }} }}
        }}
      }});
    }}
    if (data.waste_over_time && data.waste_over_time.dates && data.waste_over_time.dates.length) {{
      _lineChartPivotUsd('chartWasteOverTimePivotA', data.waste_over_time.dates, data.waste_over_time.spend, data.waste_over_time.raw_zero_spend, 'Total search-term spend ($)', 'Spend on 0-conv rows ($)');
      _lineChartStat('chartWasteOverTimeStatA', data.waste_over_time.dates, data.waste_over_time.spend, data.waste_over_time.waste, 'Total search-term spend ($)', 'Statistical Rule A waste ($)');
    }}
    const wtd = data.waste_over_time_d || {{}};
    if (wtd.dates && wtd.dates.length) {{
      _lineChartPivotUsd('chartWasteOverTimePivotD', wtd.dates, wtd.spend, wtd.raw_zero_spend, 'Total shopping spend ($)', 'Spend on 0-conv rows ($)');
      _lineChartStat('chartWasteOverTimeStatD', wtd.dates, wtd.spend, wtd.waste, 'Shopping spend ($)', 'Statistical Rule D waste ($)');
    }} else {{
      ['chartWasteOverTimePivotD','chartWasteOverTimeStatD'].forEach(function(id) {{ const el = document.getElementById(id); if (el) el.style.display = 'none'; }});
      const em = document.getElementById('chartWasteOverTimePivotDEmpty');
      const em2 = document.getElementById('chartWasteOverTimeStatDEmpty');
      if (em) em.style.display = 'block';
      if (em2) em2.style.display = 'block';
    }}

    (function() {{
      var sel = document.getElementById('spendTypeSelect');
      if (!sel) return;
      function applySpendView() {{
        var broad = sel.value === 'broad';
        var pb = document.getElementById('panel-broad');
        var ps = document.getElementById('panel-stat');
        var db = document.getElementById('drill-broad');
        var dst = document.getElementById('drill-stat');
        var cb = document.getElementById('spendCtxBroad');
        var cs = document.getElementById('spendCtxStat');
        if (pb) pb.style.display = broad ? 'block' : 'none';
        if (ps) ps.style.display = broad ? 'none' : 'block';
        if (db) db.style.display = broad ? 'block' : 'none';
        if (dst) dst.style.display = broad ? 'none' : 'block';
        if (cb) cb.style.display = broad ? 'block' : 'none';
        if (cs) cs.style.display = broad ? 'none' : 'block';
        try {{ localStorage.setItem('wastedSpendView', sel.value); }} catch (e) {{}}
      }}
      sel.addEventListener('change', applySpendView);
      try {{
        var v = localStorage.getItem('wastedSpendView');
        if (v === 'stat' || v === 'broad') sel.value = v;
      }} catch (e) {{}}
      applySpendView();
    }})();
{_portfolio_client_js}
    function submitInquiry() {{
      const account = document.getElementById('fldAccount').value;
      const daterange = document.getElementById('fldRange').value;
      const msg = (document.getElementById('fldMsg') || {{}}).value || '';
      const to = {_js_contact};
      const subject = encodeURIComponent('Wasted Spend — ' + account);
      let body = 'Account: ' + account + '\\nDate range: ' + daterange + '\\n\\n';
      body += msg ? msg : 'I would like help reducing wasted spend.';
      const q = 'subject=' + subject + '&body=' + encodeURIComponent(body);
      window.location.href = to ? ('mailto:' + to + '?' + q) : ('mailto:?' + q);
      document.getElementById('confirm').style.display = 'block';
    }}
  </script>
  <script>
{HTML_REPORT_TABLE_FOLD_JS}
  </script>
</body>
</html>"""
    path.write_text(html_content, encoding="utf-8")
    try:
        abs_path = path.resolve()
        script_path = Path(__file__).resolve()
        print("  >>> HTML report — open THIS path in your browser (not an older WastedSpend_Report_*.html):")
        print(f"      {abs_path}")
        print(f"      Build: {HTML_REPORT_BUILD} | Script used: {script_path}")
    except Exception:
        print("  📄 HTML report:", path)
    return path


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def get_date_range_from_preset(preset_days: int) -> Tuple[date, date]:
    """Return (start_date, end_date) for 'last N days'. End = yesterday (exclude today)."""
    if preset_days not in DATE_PRESETS:
        raise ValueError(f"Preset must be one of {DATE_PRESETS}, got {preset_days}")
    end_date = date.today() - timedelta(days=1)
    start_date = end_date - timedelta(days=preset_days - 1)
    return start_date, end_date


def _preset_days_from_saved_range(start_date: Any, end_date: Any) -> Optional[int]:
    """If saved snapshot range matches a PRD preset length, return it for dashboard labeling."""
    try:
        s = pd.to_datetime(start_date).date()
        e = pd.to_datetime(end_date).date()
        n = (e - s).days + 1
        return n if n in DATE_PRESETS else None
    except Exception:
        return None


def _parse_args() -> Tuple[Optional[str], int]:
    """Parse sys.argv: ignore flags (--*), first non-flag = customer_id or client name, second = preset_days."""
    args = [a for a in sys.argv[1:] if a.strip() and not a.strip().startswith("--")]
    customer_id = args[0].strip() if args else None
    preset_days = 30
    if len(args) >= 2:
        try:
            preset_days = int(args[1])
        except ValueError:
            pass
    if preset_days not in DATE_PRESETS:
        preset_days = 30
    return customer_id, preset_days


def _interactive_client_menu() -> Tuple[Optional[str], int]:
    """
    Show client selection menu in the console. Always prints the menu; waits for input only if stdin is a tty.
    Returns (customer_id_or_client_name, preset_days). Returns (None, 30) if not interactive or user cancels.
    """
    clients = list(DEFAULT_CLIENT_IDS.items())
    print()
    print("  Select client:")
    for i, (name, cid) in enumerate(clients, start=1):
        print(f"    {i}. {name}  ({cid})")
    print(f"    {len(clients) + 1}. Enter custom customer ID")
    print("    0. Cancel (use default client)")
    try:
        choice = input("  Choice [1]: ").strip() or "1"
        idx = int(choice)
        if idx == 0:
            return None, 30
        if 1 <= idx <= len(clients):
            name = clients[idx - 1][0]
            if choice == "" or choice == "1":
                print(f"  Using: {idx}. {name}")
            return name, 30
        if idx == len(clients) + 1:
            custom = input("  Customer ID (e.g. 223-035-5745): ").strip()
            if custom:
                return custom, 30
            return None, 30
    except (ValueError, EOFError, KeyboardInterrupt):
        return None, 30
    return None, 30


def _interactive_preset_menu(default_preset: int = 30) -> int:
    """Ask for date preset when in interactive mode. Returns preset_days."""
    menu = (
        (7, "Last 7 days"),
        (30, "Last 30 days"),
        (90, "Last 90 days"),
        (180, "Last 6 months (~180 days)"),
        (365, "Last 365 days"),
    )
    print("  Date range preset:")
    for i, (days, label) in enumerate(menu, 1):
        suffix = " (default)" if days == default_preset else ""
        print(f"    {i}. {label}{suffix}")
    try:
        p = input(
            "  Choice: 1–5, or type days (7/30/90/180/365) "
            f"[{default_preset}]: "
        ).strip()
        if not p:
            return default_preset
        if p.isdigit():
            n = int(p)
            if 1 <= n <= len(menu):
                return menu[n - 1][0]
            if n in DATE_PRESETS:
                return n
    except (ValueError, EOFError, KeyboardInterrupt):
        pass
    return default_preset


def _resolve_customer_id(customer_id_or_name: Optional[str]) -> Optional[str]:
    """Return 10-digit customer_id (with dashes). Accepts ID or client name from DEFAULT_CLIENT_IDS."""
    if not customer_id_or_name or not str(customer_id_or_name).strip():
        return None
    raw = str(customer_id_or_name).strip().replace("-", "")
    # Client name lookup
    if raw not in "0123456789" and raw.isdigit() is False:
        cid = DEFAULT_CLIENT_IDS.get(customer_id_or_name.strip())
        if cid:
            raw = str(cid).replace("-", "")
    if len(raw) == 10 and raw.isdigit():
        return f"{raw[:3]}-{raw[3:6]}-{raw[6:]}"
    if len(raw) == 10:
        return customer_id_or_name.strip()
    return None


def main() -> None:
    """Load config, get token, gather data, run EDA. Optionally run on saved data without re-fetching."""
    print("WastedSpend App — Data gathering & EDA")
    print("=" * 60)
    print(f"  Running script: {Path(__file__).resolve()}")
    print(f"  HTML dashboard build: {HTML_REPORT_BUILD}")
    # Parse args (ignore --wdir and similar flags)
    customer_id_or_name, preset_days = _parse_args()
    # When no args: ask single vs wholistic; if wholistic run and return; if single show client menu, preset, fetch vs load
    if customer_id_or_name is None:
        mode = _interactive_single_or_wholistic()
        if mode == "wholistic":
            preset_days = _interactive_preset_menu(30)
            run_wholistic_analysis(preset_days)
            return
        customer_id_or_name, preset_days = _interactive_client_menu()
        if customer_id_or_name is None and not sys.stdin.isatty():
            print("  No client selected. Run from a terminal to choose and run.")
            return
        if customer_id_or_name is not None:
            preset_days = _interactive_preset_menu(preset_days)
        saved_path = _interactive_fetch_or_load()
        if saved_path is not None:
            data = load_saved_data(saved_path)
            client_label = data.get("client_label", "Unknown")
            customer_id = data.get("customer_id", "")
            start_date = data.get("start_date")
            end_date = data.get("end_date")
            print()
            print(f"  Loaded: {client_label} · {start_date} to {end_date}")
            print()
            run_eda(data, client_label=client_label)
            waste = compute_all_waste(data, client_label=client_label)
            print()
            print("  Waste summary (Rules A, B, C, D):")
            print(f"    Rule A (zero-conv search terms): ${waste['rule_a']['total_waste_usd']:,.2f} waste ({waste['rule_a']['pct_of_search_spend']:.1f}% of search spend) — {waste['rule_a']['n_terms_waste']:,} terms (raw zero-conv: ${waste['rule_a'].get('raw_zero_conv_search_spend', 0):,.2f}, {waste['rule_a'].get('raw_zero_conv_search_pct', 0):.1f}%)")
            rule_b_desc = f"outside {waste['target_countries']}"
            _ts = waste["rule_b"].get("target_states_used", [])
            if isinstance(_ts, (list, tuple)) and len(_ts) > 0:
                rule_b_desc = f"outside target states {_ts} (US)"
            print(f"    Rule B ({rule_b_desc}): ${waste['rule_b']['total_waste_usd']:,.2f} waste ({waste['rule_b']['pct_of_geo_spend']:.1f}% of geo spend)")
            print(f"    Rule C (low ROAS keywords):    ${waste['rule_c']['total_waste_usd']:,.2f} waste ({waste['rule_c']['pct_of_keyword_spend']:.1f}% of keyword spend) — {waste['rule_c']['n_keywords_waste']:,} keywords")
            print(
                f"    Rule D: raw (all 0-conv products) ${waste['rule_d'].get('raw_zero_conv_product_spend', 0):,.2f} | "
                f"statistical ${waste['rule_d']['total_waste_usd']:,.2f} ({waste['rule_d']['n_products_waste']:,} products, min-clicks)"
            )
            print(f"    Total wasted spend:            ${waste['total_waste_usd']:,.2f}")
            print()
            print("  Writing result files...")
            ts = _report_timestamp()
            summary_txt = write_summary_txt(waste, client_label, customer_id, start_date, end_date, timestamp=ts)
            print(f"  📄 Summary (TXT): {summary_txt}")
            drilldown_txt = write_drilldown_txt(waste, client_label, timestamp=ts)
            print(f"  📄 Drill-down (TXT): {drilldown_txt}")
            csv_paths = write_csv_exports(waste, client_label, timestamp=ts)
            inv = build_investigation_tables(data)
            csv_paths = csv_paths + write_investigation_csv_exports(inv, client_label, timestamp=ts)
            for p in csv_paths:
                print(f"  📄 CSV: {p}")
            pd_saved = _preset_days_from_saved_range(start_date, end_date)
            html_path = write_html_report(
                data, waste, client_label, customer_id, start_date, end_date,
                timestamp=ts, csv_paths=csv_paths, preset_days=pd_saved,
                investigation=inv,
            )
            print(f"  📄 HTML report (dashboard): {html_path}")
            print()
            print("  Done (analysis from saved data). Open the HTML report in a browser for charts and CTA.")
            return
        # User chose fetch new: we already have customer_id_or_name and preset_days from client menu above
    customer_id = _resolve_customer_id(customer_id_or_name)
    if not customer_id:
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)
            for key in ("default_customer_id", "customer_id"):
                candidate = (cfg.get(key) or (cfg.get("ads") or {}).get(key) or "").strip()
                customer_id = _resolve_customer_id(candidate)
                if customer_id:
                    break
        except Exception:
            pass
    if not customer_id:
        # Default to first known client when non-interactive (e.g. %runfile with no args)
        first_cid = next(iter(DEFAULT_CLIENT_IDS.values()), None)
        customer_id = _resolve_customer_id(first_cid) if first_cid else None
    if not customer_id:
        print("  Usage: python WastedSpendApp.py [customer_id_or_client_name] [preset_days]")
        print("  Example: python WastedSpendApp.py 223-035-5745 30")
        print("  Example: python WastedSpendApp.py \"Simply Seattle\" 30")
        print("  Preset days: 7, 30, 90, 180 (6 months), 365 (default 30). Excludes last 1 day.")
        print("  With no args (interactive), shows client menu. With no args (non-interactive), uses default.")
        sys.exit(1)
    start_date, end_date = get_date_range_from_preset(preset_days)
    print(f"  Customer ID: {customer_id}")
    print(f"  Date range: last {preset_days} days → {start_date} to {end_date}")
    print()
    config = load_oauth_config()
    access_token = fetch_access_token(config)
    # Resolve client label for COS cache key (Rule D)
    cid_plain = customer_id.replace("-", "")
    client_label = next((n for n, c in DEFAULT_CLIENT_IDS.items() if str(c).replace("-", "") == cid_plain), customer_id)
    data = gather_all_data(customer_id, config, access_token, start_date, end_date, client_label=client_label)
    try:
        snapshot_path = save_gathered_data(data, client_label)
        print(f"  💾 Data saved: {snapshot_path}")
        print("     (Choose 'Load saved data' next run to re-run analysis without re-fetching.)")
    except Exception as e:
        print(f"  ⚠️  Could not save snapshot: {e}")
    run_eda(data, client_label=client_label)
    waste = compute_all_waste(data, client_label=client_label)
    print()
    print("  Waste summary (Rules A, B, C, D):")
    print(f"    Rule A (zero-conv search terms): ${waste['rule_a']['total_waste_usd']:,.2f} waste ({waste['rule_a']['pct_of_search_spend']:.1f}% of search spend) — {waste['rule_a']['n_terms_waste']:,} terms (raw zero-conv: ${waste['rule_a'].get('raw_zero_conv_search_spend', 0):,.2f}, {waste['rule_a'].get('raw_zero_conv_search_pct', 0):.1f}%)")
    rule_b_desc = f"outside {waste['target_countries']}"
    _ts = waste["rule_b"].get("target_states_used", [])
    if isinstance(_ts, (list, tuple)) and len(_ts) > 0:
        rule_b_desc = f"outside target states {_ts} (US)"
    print(f"    Rule B ({rule_b_desc}): ${waste['rule_b']['total_waste_usd']:,.2f} waste ({waste['rule_b']['pct_of_geo_spend']:.1f}% of geo spend)")
    print(f"    Rule C (low ROAS keywords):    ${waste['rule_c']['total_waste_usd']:,.2f} waste ({waste['rule_c']['pct_of_keyword_spend']:.1f}% of keyword spend) — {waste['rule_c']['n_keywords_waste']:,} keywords")
    print(
        f"    Rule D: raw (all 0-conv products) ${waste['rule_d'].get('raw_zero_conv_product_spend', 0):,.2f} | "
        f"statistical ${waste['rule_d']['total_waste_usd']:,.2f} ({waste['rule_d']['n_products_waste']:,} products, min-clicks)"
    )
    print(f"    Total wasted spend:            ${waste['total_waste_usd']:,.2f}")
    print()
    print("  Writing result files...")
    ts = _report_timestamp()
    summary_txt = write_summary_txt(waste, client_label, customer_id, start_date, end_date, timestamp=ts)
    print(f"  📄 Summary (TXT): {summary_txt}")
    drilldown_txt = write_drilldown_txt(waste, client_label, timestamp=ts)
    print(f"  📄 Drill-down (TXT): {drilldown_txt}")
    csv_paths = write_csv_exports(waste, client_label, timestamp=ts)
    inv = build_investigation_tables(data)
    csv_paths = csv_paths + write_investigation_csv_exports(inv, client_label, timestamp=ts)
    for p in csv_paths:
        print(f"  📄 CSV: {p}")
    html_path = write_html_report(
        data, waste, client_label, customer_id, start_date, end_date,
        timestamp=ts, csv_paths=csv_paths, preset_days=preset_days,
        investigation=inv,
    )
    print(f"  📄 HTML report (dashboard): {html_path}")
    print()
    print("  Done. Open the HTML report in a browser for charts and CTA.")


if __name__ == "__main__":
    main()
