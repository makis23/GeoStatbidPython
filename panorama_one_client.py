"""
Panorama — One-client data download + combined EDA.

Runs all main Google Ads data downloads used across the project for a single client,
then writes one combined EDA so you can see a full picture of that client's data.

Downloads (same methods as in each script):
  • WastedSpendApp: search_term_view, geographic_view, keyword_view,
    shopping_performance_view (Rule D), asset_group (PMax list)
  • ngrams: campaigns (SEARCH) list
  • pmax_channel_report: PMax campaign×channel, ad_type, asset_group×channel, asset×channel
  • COS analyzer: GMC products (Content API), GA4 product data (Data API) — when client has merchant_id/ga4_id

Output:
  • data/Panorama_Snapshots/<Client>_<date_range>_<ts>.pkl — raw datasets (re-run EDA with --load)
  • results/Panorama_OneClient/Panorama_EDA_<Client>_<ts>.txt — single combined EDA

Usage:
  python panorama_one_client.py "Simply Seattle" [--days 30]
  python panorama_one_client.py "Simply Seattle" --start 2025-01-01 --end 2025-01-31
  python panorama_one_client.py "Simply Seattle" --load  # re-run EDA from last snapshot (no API calls)
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

# Config file for Spyder / %runfile (no CLI args): client_name, optional days
PANORAMA_CONFIG_NAME = "panorama_one_client_config.json"
ENV_CLIENT = "PANORAMA_CLIENT"

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
PANORAMA_SNAPSHOTS = BASE_DIR / "data" / "Panorama_Snapshots"
PANORAMA_REPORTS = BASE_DIR / "results" / "Panorama_OneClient"
PANORAMA_SNAPSHOTS.mkdir(parents=True, exist_ok=True)
PANORAMA_REPORTS.mkdir(parents=True, exist_ok=True)


def _load_client_ids() -> Dict[str, str]:
    """Client name -> 10-digit customer_id (no dashes). Same source as WastedSpend / PMax."""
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


CLIENT_IDS = _load_client_ids()

# COS analyzer client config: merchant_id (GMC) and ga4_id (GA4) per client. Same set as COS script.
COS_CLIENT_IDS: Dict[str, Dict[str, Optional[str]]] = {
    "Microscope": {"merchant_id": "9032503", "ga4_id": "332946043"},
    "Simply Seattle": {"merchant_id": "145364643", "ga4_id": "314888812"},
    "Grovemade": {"merchant_id": "112090882", "ga4_id": "316843262"},
    "HockeyMonkey": {"merchant_id": "5630726", "ga4_id": "338496321"},
    "GoalieMonkey": {"merchant_id": "6027366", "ga4_id": "314709220"},
    "BaseballMonkey": {"merchant_id": "6153786", "ga4_id": "314681190"},
    "LacrosseMonkey": {"merchant_id": "5630446", "ga4_id": "314664061"},
    "HockeyMonkey CA": {"merchant_id": "123140838", "ga4_id": "314721579"},
    "Dungarees": {"merchant_id": "1162823", "ga4_id": "321286219"},
    "TackleDirect": {"merchant_id": None, "ga4_id": "306388981"},
    "Outdoor Research": {"merchant_id": "10093030", "ga4_id": "359642707"},
    "RoyalSwimmingPools.com": {"merchant_id": "385770", "ga4_id": "333681847"},
    "Skid Steer Solutions": {"merchant_id": "100003059", "ga4_id": "347386050"},
    "MojoMotoSport": {"merchant_id": "7189068", "ga4_id": "385380170"},
    "People's Choice Beef Jerky": {"merchant_id": "100835897", "ga4_id": "320579204"},
    "Weaver Leather Supply": {"merchant_id": "11022658", "ga4_id": "316832699"},
    "123Inkjets.com": {"merchant_id": "5289177", "ga4_id": "375678135"},
    "QuickShipToner.com": {"merchant_id": "2798429", "ga4_id": "376174326"},
    "orchardvalleysupply.com": {"merchant_id": "319563374", "ga4_id": "312463414"},
    "Chantelle US": {"merchant_id": "9478567", "ga4_id": "330975747"},
    "ScaffoldMart": {"merchant_id": "100542550", "ga4_id": "378355568"},
    "Daniel House Club": {"merchant_id": "528306214", "ga4_id": "341449667"},
    "Revo": {"merchant_id": "134557187", "ga4_id": "325627509"},
    "Taylor Toolworks": {"merchant_id": "142439541", "ga4_id": "343877510"},
    "Weaver Livestock": {"merchant_id": "125924953", "ga4_id": "316836036"},
    "Weaver Equine": {"merchant_id": "571127580", "ga4_id": "316893385"},
    "LocalMonkey": {"merchant_id": None, "ga4_id": None},
}


def _load_panorama_config() -> Dict[str, Any]:
    """Load optional config from script directory (for Spyder %runfile)."""
    for base in (BASE_DIR, Path.cwd()):
        path = base / PANORAMA_CONFIG_NAME
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
    return {}


def _safe_label(s: str, max_len: int = 50) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(s).strip()).strip("_")[:max_len] or "client"


def _ensure_df(x: Any) -> pd.DataFrame:
    return x if isinstance(x, pd.DataFrame) else pd.DataFrame()


# -----------------------------------------------------------------------------
# Auth (reuse WastedSpendApp so one google-ads.yaml)
# -----------------------------------------------------------------------------
def _get_oauth_config_and_token():
    """Load config and access token from WastedSpendApp (shared google-ads.yaml)."""
    from WastedSpendApp import load_oauth_config, fetch_access_token
    config = load_oauth_config()
    token = fetch_access_token(config)
    return config, token


# -----------------------------------------------------------------------------
# 1) WastedSpend data (search, geo, keywords, shopping, asset groups)
# -----------------------------------------------------------------------------
def _fetch_wasted_spend_data(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_label: str,
) -> Dict[str, Any]:
    from WastedSpendApp import gather_all_data
    return gather_all_data(
        customer_id, config, access_token, start_date, end_date, client_label=client_label
    )


# -----------------------------------------------------------------------------
# 2) SEARCH campaigns list (ngrams)
# -----------------------------------------------------------------------------
def _fetch_campaigns(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
) -> tuple[pd.DataFrame, Optional[str]]:
    from ngrams import fetch_campaigns
    return fetch_campaigns(customer_id, config, access_token)


# -----------------------------------------------------------------------------
# 3) PMax channel data (campaign×channel, ad type, asset group, asset level)
# -----------------------------------------------------------------------------
def _fetch_pmax_data(
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    client_name: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    from pmax_channel_report import run_portfolio
    return run_portfolio(
        config, access_token, start_date, end_date, client_filter=[client_name]
    )


# -----------------------------------------------------------------------------
# 4) GMC + GA4 (from COS overspend/underspend analyzer)
# -----------------------------------------------------------------------------
COS_SCRIPT_NAME = "COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py"


def _load_cos_module():
    """Load COS analyzer module to use its GMC/GA4 fetch functions (same auth/cache as COS)."""
    import importlib.util
    cos_path = BASE_DIR / COS_SCRIPT_NAME
    if not cos_path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location("cos_analyzer", cos_path)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def _fetch_gmc_and_ga4(
    client_name: str,
    start_date: date,
    end_date: date,
) -> tuple[Optional[pd.DataFrame], Optional[str], Optional[pd.DataFrame], Optional[str]]:
    """
    Fetch GMC products and GA4 product data using COS analyzer's functions.
    Returns (gmc_df, gmc_error, ga4_df, ga4_error). Uses COS cache when available.
    """
    cos_ids = COS_CLIENT_IDS.get(client_name)
    if not cos_ids:
        return None, "client not in COS_CLIENT_IDS", None, "client not in COS_CLIENT_IDS"
    merchant_id = cos_ids.get("merchant_id") if isinstance(cos_ids, dict) else None
    ga4_id = cos_ids.get("ga4_id") if isinstance(cos_ids, dict) else None

    cos = _load_cos_module()
    if cos is None:
        return None, "COS script not loadable", None, "COS script not loadable"

    gmc_df, gmc_err = None, None
    if merchant_id:
        try:
            gmc_df = cos.fetch_gmc_products_standalone(
                merchant_id=merchant_id,
                use_cache=True,
                client_label=client_name,
                gmc_cfg_from_yaml=None,
            )
            if gmc_df is None:
                gmc_err = "GMC fetch returned None (check gmc_credentials.json or YAML)"
        except Exception as e:
            gmc_err = str(e)
    else:
        gmc_err = "no merchant_id for this client"

    ga4_df, ga4_err = None, None
    if ga4_id:
        try:
            ga4_client = cos.ga4_authenticate_standalone()
            if ga4_client is None:
                ga4_err = "GA4 auth failed (check google-ads.yaml ga4 section)"
            else:
                ga4_df = cos.fetch_ga4_product_data_standalone(
                    ga4_id=ga4_id,
                    client=ga4_client,
                    start_date=start_date,
                    end_date=end_date,
                    use_cache=True,
                    client_label=client_name,
                )
                if ga4_df is None:
                    ga4_err = "GA4 fetch returned None"
        except Exception as e:
            ga4_err = str(e)
    else:
        ga4_err = "no ga4_id for this client"

    return gmc_df, gmc_err, ga4_df, ga4_err


# -----------------------------------------------------------------------------
# Add ngrams-derived columns to search_terms_df (Brand / Ngram) for panorama EDA
# -----------------------------------------------------------------------------
def _add_ngrams_derived(panorama: Dict[str, Any], client_label: str) -> None:
    from ngrams import add_derived_columns
    # add_derived_columns expects data dict with "search_terms_df"
    data = {"search_terms_df": _ensure_df(panorama.get("wasted_spend", {}).get("search_terms_df"))}
    add_derived_columns(data, client_label)
    if data["search_terms_df"] is not None and not data["search_terms_df"].empty:
        panorama.setdefault("wasted_spend", {})["search_terms_df"] = data["search_terms_df"]


# -----------------------------------------------------------------------------
# Build combined EDA text
# -----------------------------------------------------------------------------
def _section_header(title: str, char: str = "=") -> List[str]:
    return ["", char * 80, title, char * 80, ""]


def _build_panorama_eda(panorama: Dict[str, Any], client_label: str) -> str:
    """Build one combined EDA from all fetched datasets."""
    lines: List[str] = [
        "=" * 80,
        "PANORAMA — ONE-CLIENT DATA OVERVIEW (all download sources)",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Client: {client_label}",
        f"Customer ID: {panorama.get('customer_id', 'N/A')}",
        f"Date range: {panorama.get('start_date')} to {panorama.get('end_date')}",
        "",
        "This report summarizes every dataset we download for this client (WastedSpend views,",
        "SEARCH campaigns, PMax channel breakdown, GMC products, GA4 product data). Use it to see grain, columns, and row counts.",
        "",
    ]
    ws = panorama.get("wasted_spend") or {}
    errors = ws.get("errors") or {}

    # ----- 1. Search terms -----
    lines.extend(_section_header("1. SEARCH TERMS (search_term_view — Rule A, ngrams)"))
    df_st = _ensure_df(ws.get("search_terms_df"))
    lines.append(f"   Rows: {len(df_st):,}")
    if errors.get("search_terms"):
        lines.append(f"   Error: {errors['search_terms']}")
    elif not df_st.empty:
        lines.append(f"   Columns: {list(df_st.columns)}")
        for col in ("Cost (USD)", "Clicks", "Conversions", "Conversion Value (USD)"):
            if col in df_st.columns:
                s = df_st[col].sum()
                if "USD" in col or "Value" in col:
                    lines.append(f"   Sum {col}: ${s:,.2f}")
                else:
                    lines.append(f"   Sum {col}: {s:,.0f}")
        if "Search Term" in df_st.columns:
            lines.append(f"   Unique search terms: {df_st['Search Term'].nunique():,}")
        if "Campaign Name" in df_st.columns:
            lines.append(f"   Unique campaigns: {df_st['Campaign Name'].nunique():,}")
        if "Is_Brand" in df_st.columns and "Ngram_Label" in df_st.columns:
            n_brand = df_st["Is_Brand"].sum()
            lines.append(f"   Brand rows: {n_brand:,} ({100*n_brand/len(df_st):.1f}%) | Non-brand: {len(df_st)-n_brand:,}")
            def _ngram_sort_key(lab):
                m = re.match(r"^(\d+)-word$", str(lab).strip())
                return int(m.group(1)) if m else 9999
            for lab in sorted(df_st["Ngram_Label"].dropna().unique(), key=_ngram_sort_key):
                n = (df_st["Ngram_Label"] == lab).sum()
                lines.append(f"     {lab}: {n:,} rows")
    else:
        lines.append("   No rows (search_term_view empty for account/date range).")
    lines.append("")

    # ----- 2. Geographic -----
    lines.extend(_section_header("2. GEOGRAPHIC (geographic_view — Rule B)"))
    df_geo = _ensure_df(ws.get("geographic_df"))
    lines.append(f"   Rows: {len(df_geo):,}")
    if errors.get("geographic"):
        lines.append(f"   Error: {errors['geographic']}")
    elif not df_geo.empty:
        lines.append(f"   Columns: {list(df_geo.columns)}")
        if "Cost (USD)" in df_geo.columns:
            lines.append(f"   Total cost: ${df_geo['Cost (USD)'].sum():,.2f}")
        if "Country Code" in df_geo.columns:
            lines.append(f"   Countries: {sorted(df_geo['Country Code'].dropna().unique().tolist())}")
    else:
        lines.append("   No rows.")
    lines.append("")

    # ----- 3. Keywords -----
    lines.extend(_section_header("3. KEYWORDS (keyword_view — Rule C)"))
    df_kw = _ensure_df(ws.get("keywords_df"))
    lines.append(f"   Rows: {len(df_kw):,}")
    if errors.get("keywords"):
        lines.append(f"   Error: {errors['keywords']}")
    elif not df_kw.empty:
        lines.append(f"   Columns: {list(df_kw.columns)}")
        if "Cost (USD)" in df_kw.columns:
            lines.append(f"   Total cost: ${df_kw['Cost (USD)'].sum():,.2f}")
        if "Keyword" in df_kw.columns:
            lines.append(f"   Unique keywords: {df_kw['Keyword'].nunique():,}")
    else:
        lines.append("   No rows.")
    lines.append("")

    # ----- 4. Shopping (Rule D) -----
    lines.extend(_section_header("4. SHOPPING PRODUCT (shopping_performance_view — Rule D)"))
    df_shop = _ensure_df(ws.get("shopping_df"))
    lines.append(f"   Rows: {len(df_shop):,}")
    if errors.get("shopping"):
        lines.append(f"   Error: {errors['shopping']}")
    elif not df_shop.empty:
        lines.append(f"   Columns: {list(df_shop.columns)}")
        if "Cost (USD)" in df_shop.columns:
            lines.append(f"   Total cost: ${df_shop['Cost (USD)'].sum():,.2f}")
        if "Product Item ID" in df_shop.columns:
            lines.append(f"   Unique product item IDs: {df_shop['Product Item ID'].replace('', pd.NA).dropna().nunique():,}")
    else:
        lines.append("   No rows.")
    lines.append("")

    # ----- 5. Asset groups (PMax list) -----
    lines.extend(_section_header("5. ASSET GROUPS (PMax campaign/asset group list)"))
    df_ag = _ensure_df(ws.get("asset_groups_df"))
    lines.append(f"   Rows: {len(df_ag):,}")
    if errors.get("asset_groups"):
        lines.append(f"   Error: {errors['asset_groups']}")
    elif not df_ag.empty:
        lines.append(f"   Columns: {list(df_ag.columns)}")
        if "Cost (USD)" in df_ag.columns:
            lines.append(f"   Total cost (asset groups): ${df_ag['Cost (USD)'].sum():,.2f}")
    else:
        lines.append("   No rows.")
    lines.append("")

    # ----- 6. SEARCH campaigns list (ngrams) -----
    lines.extend(_section_header("6. CAMPAIGNS (SEARCH — campaign list from ngrams)"))
    df_camp = _ensure_df(panorama.get("campaigns_df"))
    camp_err = panorama.get("campaigns_error")
    lines.append(f"   Rows: {len(df_camp):,}")
    if camp_err:
        lines.append(f"   Error: {camp_err}")
    elif not df_camp.empty:
        lines.append(f"   Columns: {list(df_camp.columns)}")
        if "Campaign Name" in df_camp.columns:
            lines.append(f"   Unique campaign names: {df_camp['Campaign Name'].nunique():,}")
    else:
        lines.append("   No rows.")
    lines.append("")

    # ----- 7. PMax channel (from pmax_channel_report) -----
    lines.extend(_section_header("7. PMAX CHANNEL BREAKDOWN (ad_network_type)"))
    dc = _ensure_df(panorama.get("pmax_df_campaign"))
    da = _ensure_df(panorama.get("pmax_df_ad_type"))
    dg = _ensure_df(panorama.get("pmax_df_asset_group"))
    dl = _ensure_df(panorama.get("pmax_df_asset_level"))
    start_date = panorama.get("start_date")
    end_date = panorama.get("end_date")
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date) if start_date else date.today()
    if isinstance(end_date, str):
        end_date = date.fromisoformat(end_date) if end_date else date.today()
    from pmax_channel_report import build_pmax_eda_text, _pmax_filter_by_client
    dc_c, da_c, dg_c, dl_c = _pmax_filter_by_client(dc, da, dg, dl, client_label)
    pmax_eda = build_pmax_eda_text(
        client_label, dc_c, da_c, dg_c, dl_c, start_date, end_date
    )
    # Append PMax EDA body (skip its top banner)
    pmax_lines = pmax_eda.split("\n")
    started = False
    for line in pmax_lines:
        if "1. CAMPAIGN × CHANNEL" in line:
            started = True
        if started:
            lines.append(line)
    lines.append("")

    # ----- 8. GMC products (COS analyzer) -----
    lines.extend(_section_header("8. GMC PRODUCTS (Content API — COS overspend/underspend)"))
    df_gmc = _ensure_df(panorama.get("gmc_df"))
    gmc_err = panorama.get("gmc_error")
    lines.append(f"   Rows: {len(df_gmc):,}")
    if gmc_err:
        lines.append(f"   Error / note: {gmc_err}")
    elif not df_gmc.empty:
        lines.append(f"   Columns: {list(df_gmc.columns)}")
        id_col = next((c for c in df_gmc.columns if "offerId" in c or (c == "id") or "offer_id" in c.lower()), None)
        title_col = next((c for c in df_gmc.columns if c == "title" or "title" in c.lower()), None)
        brand_col = next((c for c in df_gmc.columns if c == "brand" or "brand" in c.lower()), None)
        if id_col is not None:
            lines.append(f"   Unique product/offer ID ({id_col}): {df_gmc[id_col].astype(str).nunique():,}")
        if title_col is not None:
            lines.append(f"   Unique titles ({title_col}): {df_gmc[title_col].fillna('').astype(str).nunique():,}")
        if brand_col is not None:
            lines.append(f"   Unique brands ({brand_col}): {df_gmc[brand_col].fillna('').astype(str).nunique():,}")
    else:
        lines.append("   No rows (no merchant_id for client or GMC fetch skipped).")
    lines.append("")

    # ----- 9. GA4 product data (COS analyzer) -----
    lines.extend(_section_header("9. GA4 PRODUCT DATA (Data API — COS overspend/underspend)"))
    df_ga4 = _ensure_df(panorama.get("ga4_df"))
    ga4_err = panorama.get("ga4_error")
    lines.append(f"   Rows: {len(df_ga4):,}")
    if ga4_err:
        lines.append(f"   Error / note: {ga4_err}")
    elif not df_ga4.empty:
        lines.append(f"   Columns: {list(df_ga4.columns)}")
        for col in ("GA4 Revenue", "GA4 Purchases"):
            if col in df_ga4.columns:
                s = pd.to_numeric(df_ga4[col], errors="coerce").fillna(0).sum()
                lines.append(f"   Sum {col}: {s:,.2f}")
        if "Product Name" in df_ga4.columns:
            lines.append(f"   Unique product names: {df_ga4['Product Name'].fillna('').nunique():,}")
    else:
        lines.append("   No rows (no ga4_id for client or GA4 fetch skipped).")
    lines.append("")

    lines.append("=" * 80)
    lines.append("END OF PANORAMA EDA")
    lines.append("=" * 80)
    return "\n".join(lines)


def gather_all_panorama_data(
    client_name: str,
    start_date: date,
    end_date: date,
) -> Dict[str, Any]:
    """Resolve client, run all downloads, return single panorama dict."""
    cid = CLIENT_IDS.get(client_name)
    if not cid:
        cid = str(client_name).replace("-", "").strip()
        if len(cid) != 10 or not cid.isdigit():
            raise ValueError(f"Unknown client {client_name!r} and not a valid 10-digit customer ID.")
    print(f"Panorama: {client_name} ({cid}) | {start_date} to {end_date}")
    config, token = _get_oauth_config_and_token()

    # 1. WastedSpend
    print("  [1/4] WastedSpend: search, geo, keywords, shopping, asset groups...")
    ws = _fetch_wasted_spend_data(cid, config, token, start_date, end_date, client_name)
    panorama = {
        "client_label": client_name,
        "customer_id": cid,
        "start_date": start_date,
        "end_date": end_date,
        "wasted_spend": ws,
    }

    # 2. Campaigns (ngrams)
    print("  [2/4] ngrams: SEARCH campaigns list...")
    df_camp, camp_err = _fetch_campaigns(cid, config, token)
    panorama["campaigns_df"] = df_camp
    panorama["campaigns_error"] = camp_err

    # 3. PMax
    print("  [3/4] PMax: campaign×channel, ad type, asset group, asset level...")
    dc, da, dg, dl = _fetch_pmax_data(config, token, start_date, end_date, client_name)
    panorama["pmax_df_campaign"] = dc
    panorama["pmax_df_ad_type"] = da
    panorama["pmax_df_asset_group"] = dg
    panorama["pmax_df_asset_level"] = dl

    # 4. GMC + GA4 (COS analyzer — same methods as overspend/underspend script)
    if COS_CLIENT_IDS.get(client_name):
        print("  [4/4] GMC + GA4 (COS analyzer)...")
        gmc_df, gmc_err, ga4_df, ga4_err = _fetch_gmc_and_ga4(client_name, start_date, end_date)
        panorama["gmc_df"] = gmc_df if gmc_df is not None else pd.DataFrame()
        panorama["gmc_error"] = gmc_err
        panorama["ga4_df"] = ga4_df if ga4_df is not None else pd.DataFrame()
        panorama["ga4_error"] = ga4_err
        if gmc_err:
            print(f"       ⚠️  GMC: {gmc_err}")
        elif gmc_df is not None and not gmc_df.empty:
            print(f"       ✅ GMC: {len(gmc_df):,} products")
        else:
            print("       GMC: no data")
        if ga4_err:
            print(f"       ⚠️  GA4: {ga4_err}")
        elif ga4_df is not None and not ga4_df.empty:
            print(f"       ✅ GA4: {len(ga4_df):,} rows")
        else:
            print("       GA4: no data")
    else:
        panorama["gmc_df"] = pd.DataFrame()
        panorama["gmc_error"] = "client not in COS_CLIENT_IDS"
        panorama["ga4_df"] = pd.DataFrame()
        panorama["ga4_error"] = "client not in COS_CLIENT_IDS"

    # Add Brand/Ngram to search_terms for EDA
    _add_ngrams_derived(panorama, client_name)
    return panorama


def save_panorama_snapshot(panorama: Dict[str, Any]) -> Path:
    """Save panorama dict to data/Panorama_Snapshots. Returns path to .pkl."""
    client = panorama.get("client_label", "client")
    start = panorama.get("start_date")
    end = panorama.get("end_date")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = f"Panorama_{_safe_label(client)}_{start}_{end}_{ts}"
    pkl_path = PANORAMA_SNAPSHOTS / f"{stem}.pkl"
    meta_path = PANORAMA_SNAPSHOTS / f"{stem}.json"
    with open(pkl_path, "wb") as f:
        pickle.dump(panorama, f, protocol=pickle.HIGHEST_PROTOCOL)
    meta = {
        "client_label": client,
        "customer_id": panorama.get("customer_id"),
        "start_date": str(start),
        "end_date": str(end),
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"  Snapshot: {pkl_path}")
    return pkl_path


def load_latest_panorama_snapshot(client_name: str) -> Optional[Dict[str, Any]]:
    """Load most recent panorama .pkl for this client (by mtime)."""
    safe = _safe_label(client_name)
    candidates = list(PANORAMA_SNAPSHOTS.glob(f"Panorama_{safe}_*.pkl"))
    if not candidates:
        return None
    best = max(candidates, key=lambda p: p.stat().st_mtime)
    with open(best, "rb") as f:
        return pickle.load(f)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download all project data for one client and write a combined EDA (panorama)."
    )
    parser.add_argument(
        "client",
        nargs="?",
        default=None,
        help="Client name (e.g. 'Simply Seattle') or 10-digit customer ID",
    )
    parser.add_argument("--days", type=int, default=30, help="Last N days ending yesterday (default 30)")
    parser.add_argument("--start", type=str, metavar="YYYY-MM-DD", help="Start date (with --end)")
    parser.add_argument("--end", type=str, metavar="YYYY-MM-DD", help="End date (with --start)")
    parser.add_argument(
        "--load",
        action="store_true",
        help="Skip fetch; load latest panorama snapshot for client and regenerate EDA only",
    )
    # parse_known_args so Spyder's %runfile ... --wdir does not break (unknown args ignored)
    args, _ = parser.parse_known_args()

    # Resolve client: CLI → env PANORAMA_CLIENT → config file (Spyder-friendly)
    client = (args.client or "").strip()
    if not client:
        client = (os.environ.get(ENV_CLIENT) or "").strip()
    if not client:
        cfg = _load_panorama_config()
        client = (cfg.get("client_name") or cfg.get("client") or "").strip()
    if not client:
        print("Usage: python panorama_one_client.py <client_name> [--days 30]")
        print("       python panorama_one_client.py <client_name> --load   # EDA from last snapshot")
        print("  Or set client without CLI (e.g. Spyder %runfile):")
        print(f"     env {ENV_CLIENT}=Simply Seattle   or   create {PANORAMA_CONFIG_NAME} with \"client_name\": \"Simply Seattle\"")
        print(f"Known clients (first 10): {list(CLIENT_IDS.keys())[:10]}")
        return 2

    # Days: CLI overrides config
    if args.days is not None and (args.start or args.end):
        pass  # date range from --start/--end
    else:
        cfg = _load_panorama_config()
        if args.days == 30 and cfg.get("days") is not None:
            try:
                args.days = int(cfg["days"])
            except (TypeError, ValueError):
                pass

    # Resolve client label (for display and snapshot)
    if client in CLIENT_IDS:
        client_label = client
    else:
        cid = client.replace("-", "").strip()
        client_label = next((n for n, v in CLIENT_IDS.items() if v == cid), client)

    # Date range
    if args.start and args.end:
        start_date = date.fromisoformat(args.start)
        end_date = date.fromisoformat(args.end)
    else:
        end_date = date.today() - timedelta(days=1)
        start_date = end_date - timedelta(days=args.days - 1)

    if args.load:
        panorama = load_latest_panorama_snapshot(client_label)
        if not panorama:
            print(f"No panorama snapshot found for {client_label}. Run without --load to fetch.")
            return 1
        print(f"Loaded snapshot for {panorama.get('client_label')} ({panorama.get('start_date')}–{panorama.get('end_date')})")
    else:
        panorama = gather_all_panorama_data(client_label, start_date, end_date)
        save_panorama_snapshot(panorama)

    # Write EDA
    eda_text = _build_panorama_eda(panorama, client_label)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = _safe_label(client_label)
    report_path = PANORAMA_REPORTS / f"Panorama_EDA_{safe}_{ts}.txt"
    report_path.write_text(eda_text, encoding="utf-8")
    print(f"  EDA: {report_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
