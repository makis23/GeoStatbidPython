"""
EDA: All clients – columns BEFORE joins (GMC, Google Ads, GA4) and AFTER join.
Saves one text file for you to pass to an AI to decide the best join strategy per client.

Run: python EDA_ALL_CLIENTS_BEFORE_AFTER_JOINS.py

Output: results/COS_Analysis/Reports/EDA_All_Clients_Before_After_Joins_{timestamp}.txt
"""

from __future__ import annotations

import pickle
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

# -----------------------------------------------------------------------------
# Paths and client list (aligned with COS analyzer)
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache"
ALLCLIENTS_CACHE_DIR = BASE_DIR / "allclients_cache"
REPORTS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports"

# Import CLIENT_IDS from the COS analyzer (same source of truth)
try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import CLIENT_IDS, BASE_DIR as _base
    BASE_DIR = _base
    CACHE_DIR = BASE_DIR / "cache"
    ALLCLIENTS_CACHE_DIR = BASE_DIR / "allclients_cache"
    REPORTS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports"
except Exception as e:
    # Fallback if analyzer not importable: use a minimal CLIENT_IDS or exit
    print(f"Warning: Could not import from COS_OVERSEND_UNDERSPEND_ANALYZER: {e}")
    CLIENT_IDS = {}


def _load_cached_data_eda(data_type: str, client_label: str) -> Optional[pd.DataFrame]:
    """
    Load cached DataFrame for EDA. Uses same paths as COS analyzer but does NOT
    delete on expiration (read-only). Tries: cache/{slug}_{type}.pkl, then
    allclients_cache/{slug}_{merchant}_{customer}_{type}.pkl.
    """
    slug = client_label.replace(" ", "_").replace("/", "_")
    # 1) cache/
    p = CACHE_DIR / f"{slug}_{data_type}.pkl"
    if p.exists():
        try:
            with open(p, "rb") as f:
                data = pickle.load(f)
            if isinstance(data, pd.DataFrame):
                return data
        except Exception:
            pass
    # 2) allclients_cache/
    if client_label in CLIENT_IDS:
        c = CLIENT_IDS[client_label]
        mid = c.get("merchant_id", "unknown")
        cid = c.get("customer_id", "unknown")
        q = ALLCLIENTS_CACHE_DIR / f"{slug}_{mid}_{cid}_{data_type}.pkl"
        if ALLCLIENTS_CACHE_DIR.exists() and q.exists():
            try:
                with open(q, "rb") as f:
                    data = pickle.load(f)
                if isinstance(data, pd.DataFrame):
                    return data
            except Exception:
                pass
    return None


# Keys to always treat as "key columns" (show non-null, unique, sample or sum)
_KEY_PATTERNS = (
    "date", "id", "title", "name", "brand", "product", "gtin", "offer",
    "cost", "conversion", "revenue", "price", "item", "click", "impression",
)
def _is_key_column(col: str) -> bool:
    c = str(col).lower()
    for p in _KEY_PATTERNS:
        if p in c:
            return True
    return False


def _format_eda_block(name: str, df: pd.DataFrame) -> str:
    """Produce an EDA text block for one DataFrame."""
    lines = []
    lines.append(f"  Rows: {len(df):,},  Columns: {len(df.columns)}")
    lines.append(f"  All columns: {list(df.columns)}")
    lines.append("  Key columns (non-null, unique, sample or sum):")

    key_cols = [c for c in df.columns if _is_key_column(c)]
    if not key_cols:
        key_cols = list(df.columns)[:15]

    for col in key_cols:
        if col not in df.columns:
            continue
        s = df[col]
        nn = s.notna().sum()
        u = s.nunique()
        # For numeric-looking metrics (cost, revenue, conversion, etc.) also show sum
        is_metric = any(
            x in str(col).lower() for x in ("cost", "revenue", "conversion", "click", "impression")
        )
        if is_metric and pd.api.types.is_numeric_dtype(s):
            try:
                tot = s.sum()
                lines.append(f"    {col}: non-null={nn:,}, unique={u:,}, sum={tot:,.2f}")
            except Exception:
                lines.append(f"    {col}: non-null={nn:,}, unique={u:,}, sample={list(s.dropna().head(3).astype(str))}")
        else:
            sample = list(s.dropna().astype(str).unique()[:5])
            if len(sample) == 0:
                sample = ["(all null)"]
            lines.append(f"    {col}: non-null={nn:,}, unique={u:,}, sample={sample}")

    # Date range if a Date-like column exists
    for dcol in ["Date", "date", "segments.date"]:
        if dcol in df.columns:
            try:
                d = pd.to_datetime(df[dcol], errors="coerce").dt.date.dropna()
                if len(d) > 0:
                    lines.append(f"  Date range ({dcol}): {d.min()} to {d.max()} ({d.nunique()} unique dates)")
            except Exception:
                pass
            break

    return "\n".join(lines)


def _section(client: str, gmc: Optional[pd.DataFrame], ga: Optional[pd.DataFrame],
             ga4: Optional[pd.DataFrame], joined: Optional[pd.DataFrame]) -> str:
    """One client's full section: BEFORE (GMC, Google Ads, GA4) and AFTER (Joined)."""
    lines = []
    lines.append("")
    lines.append("#" * 80)
    lines.append(f"# CLIENT: {client}")
    lines.append("#" * 80)
    lines.append("")
    lines.append("--- BEFORE JOINS ---")
    lines.append("")

    # 1) GMC
    lines.append("### 1. GMC products")
    if gmc is None or gmc.empty:
        lines.append("  NOT IN CACHE (or empty). Run COS analyzer to populate.")
    else:
        lines.append(_format_eda_block("GMC", gmc))
    lines.append("")

    # 2) Google Ads
    lines.append("### 2. Google Ads")
    if ga is None or ga.empty:
        lines.append("  NOT IN CACHE (or empty). Run COS analyzer to populate.")
    else:
        lines.append(_format_eda_block("Google Ads", ga))
    lines.append("")

    # 3) GA4
    lines.append("### 3. GA4")
    if ga4 is None or ga4.empty:
        lines.append("  NOT IN CACHE (or empty). Run COS analyzer to populate.")
    else:
        lines.append(_format_eda_block("GA4", ga4))
    lines.append("")

    lines.append("--- AFTER JOIN ---")
    lines.append("")
    lines.append("### 4. Joined (GMC + Google Ads + GA4)")
    if joined is None or joined.empty:
        lines.append("  NOT IN CACHE (or empty). Run COS analyzer to populate.")
    else:
        lines.append(_format_eda_block("Joined", joined))
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = REPORTS_DIR / f"EDA_All_Clients_Before_After_Joins_{ts}.txt"

    parts = [
        "=" * 80,
        "EDA: ALL CLIENTS – COLUMNS BEFORE JOINS & AFTER JOIN",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Purpose: Review columns per source (GMC, Google Ads, GA4) and after the join",
        "to decide the best join strategy for each client.",
        "=" * 80,
    ]

    clients = list(CLIENT_IDS.keys()) if CLIENT_IDS else []
    if not clients:
        parts.append("\nNo CLIENT_IDS available. Check COS_OVERSEND_UNDERSPEND_ANALYZER import.")
    else:
        for client in clients:
            print(f"  EDA: {client} ...")
            gmc = _load_cached_data_eda("gmc_products", client)
            ga = _load_cached_data_eda("googleads_data", client)
            ga4 = _load_cached_data_eda("ga4_data", client)
            joined = _load_cached_data_eda("joined_data", client)
            parts.append(_section(client, gmc, ga, ga4, joined))

    text = "\n".join(parts)
    out_path.write_text(text, encoding="utf-8")
    print(f"\nSaved: {out_path}")
    print(f"  Clients: {len(clients)}")
    print(f"  Lines:  {len(text.splitlines())}")


if __name__ == "__main__":
    main()
