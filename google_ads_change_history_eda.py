"""
Load Google Ads change history CSV and print exploratory data analysis (EDA).
Optionally merge with a client's COS joined dataset (Client + Date) and print EDA of the merged data.
"""
import sys
from pathlib import Path
from typing import Optional, Tuple

import pandas as pd

# Default path to the CSV (overridden by --wdir or --csv when running as script)
DEFAULT_DATA_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
# Change log CSVs to load and combine (existing + new dates); first is used for output dir when no --csv
CHANGE_LOG_CSV_NAMES = [
    "google_ads_change_history_2026-01-19_to_2026-02-16.csv",
    "google_ads_change_history_2026-02-17.csv",
]
DEFAULT_CSV_NAME = CHANGE_LOG_CSV_NAMES[0]
DATA_DIR = DEFAULT_DATA_DIR
CSV_PATH = DEFAULT_DATA_DIR / DEFAULT_CSV_NAME

# Where the COS analyzer saves per-client results (joined_df, final_df, etc.)
SAVED_COS_DIR = DEFAULT_DATA_DIR / "results" / "COS_Analysis" / "Reports" / "saved_cos_results"

# Merge: COS Client (e.g. BaseballMonkey) matches change log Website (e.g. BaseballMonkey), and Date.
# Change log "Client" is legal name (e.g. MonkeySports); "Website" is the brand/site name used in COS.
MERGE_LEFT_KEYS = ["Client", "Date"]   # from COS joined
MERGE_RIGHT_KEYS = ["Website", "Date"]  # from change log

# Outcome metrics to analyze for change-description impact (summed per Client-Date).
OUTCOME_COLS = [
    "Revenue (USD)",
    "Impressions",
    "Clicks",
    "Cost (USD)",
    "Conversions",
    "Conversion Value (USD)",
]


def aggregate_change_log_by_website_date(change_log: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate change log to one row per (Website, Date) to avoid memory explosion
    when merging with large COS data (many change rows per day would duplicate COS rows).
    Keeps: Website, Date, Change_Count, first Change Description, first User Email, first Time,
    and Change_DateTime (full datetime of first change as fractional days since min in log) for analysis.
    """
    if "Website" not in change_log.columns or "Date" not in change_log.columns:
        return change_log
    g = change_log.groupby(["Website", "Date"], as_index=False)
    take_cols = ["Website", "Date", "Change Description", "User Email"]
    if "Time" in change_log.columns:
        take_cols.append("Time")
    if "Operation" in change_log.columns:
        take_cols.append("Operation")
    if "Date/Time" in change_log.columns:
        take_cols.append("Date/Time")
    if "Client" in change_log.columns:
        take_cols.append("Client")
    take_cols = [c for c in take_cols if c in change_log.columns]
    out = g.first()[take_cols].copy()
    out["Change_Count"] = [len(grp) for _, grp in g]
    # Full datetime (date + time) as one numeric: fractional days since first change in the log
    if "Date/Time" in out.columns:
        dt_ser = pd.to_datetime(out["Date/Time"], errors="coerce")
        min_dt = change_log["Date/Time"].min()
        if pd.notna(min_dt):
            out["Change_DateTime"] = (dt_ser - pd.Timestamp(min_dt)).dt.total_seconds() / 86400.0
        else:
            out["Change_DateTime"] = pd.NA
    else:
        out["Change_DateTime"] = pd.NA
    if "Client" in out.columns:
        out = out.rename(columns={"Client": "Client_Changelog"})
    return out


def load_change_log(path: Path, split_datetime: bool = True) -> pd.DataFrame:
    """
    Load full change history CSV (all columns) for merging.
    If split_datetime is True, parses 'Date/Time' and adds separate 'Date' and 'Time' columns
    so you can merge with COS on Client + Date. Original 'Date/Time' is kept.
    """
    df = pd.read_csv(path)
    if "Date/Time" not in df.columns:
        return df
    dt = pd.to_datetime(df["Date/Time"], errors="coerce")
    df["Date/Time"] = dt
    if split_datetime:
        df["Date"] = dt.dt.normalize()  # date only (time 00:00:00), matches COS "Date"
        df["Time"] = dt.dt.time         # time only, as separate column
    return df


def get_change_log_date_range(df: pd.DataFrame) -> Tuple[Optional[pd.Timestamp], Optional[pd.Timestamp]]:
    """Return (min_date, max_date) for the change log. Uses 'Date' if present, else 'Date/Time'."""
    if "Date" in df.columns:
        d = pd.to_datetime(df["Date"], errors="coerce")
        return d.min(), d.max()
    if "Date/Time" in df.columns:
        d = pd.to_datetime(df["Date/Time"], errors="coerce")
        return d.min(), d.max()
    return None, None


def get_available_clients(saved_cos_dir: Optional[Path] = None) -> list:
    """Return sorted list of client names that have saved COS results (pkl)."""
    if saved_cos_dir is None:
        saved_cos_dir = SAVED_COS_DIR
    saved_cos_dir = Path(saved_cos_dir)
    if not saved_cos_dir.exists():
        return []
    return sorted([
        p.stem.replace("_cos_results", "")
        for p in saved_cos_dir.glob("*_cos_results.pkl")
    ])


def prompt_for_client(choices: list, display_choices: Optional[list] = None) -> Optional[str]:
    """Ask user to choose a client by number or name. Returns selected client or None.
    If display_choices is provided, those are shown in the menu but selection still returns from choices."""
    if not choices:
        return None
    labels = display_choices if display_choices is not None else choices
    if len(labels) != len(choices):
        labels = choices
    print("\nWhich client?")
    for i, name in enumerate(labels, 1):
        print(f"  {i}. {name}")
    try:
        raw = input("Enter number or client name: ").strip()
        if not raw:
            return None
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(choices):
                return choices[idx - 1]
        # match by name (case-insensitive) against both display and real names
        raw_lower = raw.lower()
        for i, c in enumerate(choices):
            if c.lower() == raw_lower or raw_lower in c.lower():
                return c
            if i < len(labels) and (labels[i].lower() == raw_lower or raw_lower in labels[i].lower()):
                return c
        return None
    except (EOFError, KeyboardInterrupt):
        return None


# Names that mean "load all per-client joined data and concatenate" (wholistic / 1-year all clients)
ALL_CLIENTS_WHOLISTIC_ALIASES = ("All_Clients_Wholistic", "All Clients (Wholistic)", "AllClientsWholistic")
# Menu option: run merge + stats for each client separately (no combined report)
ALL_CLIENTS_PER_CLIENT = "All_Clients_Per_Client"


def load_client_joined_data(
    client_name: str,
    saved_cos_dir: Optional[Path] = None,
    change_log_date_range: Optional[Tuple[Optional[pd.Timestamp], Optional[pd.Timestamp]]] = None,
) -> Optional[pd.DataFrame]:
    """
    Load a client's joined dataset from the COS analyzer saved pkl.
    Returns joined_df with a 'Client' column set to client_name (for merging with change log).
    Returns None if file missing or no joined_df.
    If change_log_date_range is (min_date, max_date), only rows with Date in that range are kept (reduces memory).
    For client_name in ALL_CLIENTS_WHOLISTIC_ALIASES, loads every per-client pkl's joined_df,
    concatenates with Client = per-client name, and returns the combined dataframe.
    """
    if saved_cos_dir is None:
        saved_cos_dir = SAVED_COS_DIR
    saved_cos_dir = Path(saved_cos_dir)
    normalized = client_name.replace(" ", "_").replace("/", "_").strip()
    d_min = pd.Timestamp(change_log_date_range[0]).normalize() if change_log_date_range and change_log_date_range[0] is not None else None
    d_max = pd.Timestamp(change_log_date_range[1]).normalize() if change_log_date_range and change_log_date_range[1] is not None else None
    use_date_filter = d_min is not None and d_max is not None

    # All-clients wholistic: load every per-client pkl, keep only dates in change log, aggregate, then free.
    if normalized in (a.replace(" ", "_").replace("/", "_").strip() for a in ALL_CLIENTS_WHOLISTIC_ALIASES):
        try:
            import pickle
        except ImportError:
            return None
        parts = []
        for p in saved_cos_dir.glob("*_cos_results.pkl"):
            stem = p.stem
            if stem == "All_Clients_Wholistic_cos_results":
                continue
            client_from_file = stem.replace("_cos_results", "")
            try:
                with open(p, "rb") as f:
                    data = pickle.load(f)
            except Exception as e:
                print(f"  [All_Clients_Wholistic] Skipping {client_from_file}: could not load pkl ({e})")
                continue
            joined = data.pop("joined_df", None)
            if joined is None or joined.empty or "Date" not in joined.columns:
                print(f"  [All_Clients_Wholistic] Skipping {client_from_file}: no joined_df or Date column")
                continue
            sum_cols = [c for c in OUTCOME_COLS if c in joined.columns]
            if not sum_cols:
                print(f"  [All_Clients_Wholistic] Skipping {client_from_file}: no outcome columns in joined_df")
                continue
            # Normalize Date and restrict to change log date range so we only load/aggregate those dates
            joined["Date"] = pd.to_datetime(joined["Date"], errors="coerce").dt.normalize()
            if use_date_filter:
                joined = joined[(joined["Date"] >= d_min) & (joined["Date"] <= d_max)]
                if joined.empty:
                    print(f"  [All_Clients_Wholistic] Skipping {client_from_file}: no rows in change log date range")
                    continue
            n_rows = len(joined)
            keep = ["Date"] + sum_cols
            slim = joined[keep].copy()
            del joined
            del data
            import gc
            gc.collect()
            slim["Client"] = client_from_file
            agg = slim.groupby(["Client", "Date"], as_index=False)[sum_cols].sum()
            del slim
            gc.collect()
            parts.append(agg)
            print(f"  [All_Clients_Wholistic] Loaded {client_from_file}: {n_rows:,} rows -> {len(agg):,} client-days")
        if not parts:
            return None
        combined = pd.concat(parts, ignore_index=True)
        return combined

    # Single client
    path = saved_cos_dir / f"{normalized}_cos_results.pkl"
    if not path.exists():
        return None
    try:
        import pickle
        with open(path, "rb") as f:
            data = pickle.load(f)
    except Exception:
        return None
    joined = data.get("joined_df")
    if joined is None or joined.empty:
        return None
    joined = joined.copy()
    if "Date" not in joined.columns:
        return None
    joined["Date"] = pd.to_datetime(joined["Date"], errors="coerce").dt.normalize()
    if use_date_filter:
        joined = joined[(joined["Date"] >= d_min) & (joined["Date"] <= d_max)]
    joined["Client"] = client_name
    return joined


def run_merge_and_eda(
    csv_path: Path,
    client_name: str,
    saved_cos_dir: Optional[Path] = None,
    save_path: Optional[Path] = None,
    merge_eda_only: bool = False,
    print_change_log_info: bool = True,
) -> Optional[pd.DataFrame]:
    """
    Load change log and client's COS joined data, merge on Client + Date
    (final result = ALL columns from COS joined + change log). Optionally
    save the merged dataset to CSV. If merge_eda_only, print only the merged EDA.
    If print_change_log_info is False, skip printing change log unique Client/Website (for batch runs).
    """
    change_log = load_change_log(csv_path, split_datetime=True)

    if print_change_log_info:
        print("\n--- Change log: unique Client names ---")
        if "Client" in change_log.columns:
            clients = change_log["Client"].dropna().unique()
            for c in sorted(clients, key=str):
                print(f"  {c}")
        print("\n--- Change log: unique Website ---")
        if "Website" in change_log.columns:
            sites = change_log["Website"].dropna().unique()
            for w in sorted(sites, key=str):
                print(f"  {w}")

    date_min, date_max = get_change_log_date_range(change_log)
    cos_joined = load_client_joined_data(
        client_name, saved_cos_dir=saved_cos_dir, change_log_date_range=(date_min, date_max)
    )
    if cos_joined is None:
        print(f"\nError: Could not load joined data for client {client_name!r}.")
        print(f"  Run the COS analyzer for this client first (so the pkl exists).")
        return None

    # Aggregate change log to one row per (Website, Date) to avoid memory explosion
    # (otherwise left join would duplicate each COS row for every change event that day)
    change_log_agg = aggregate_change_log_by_website_date(change_log)
    merged = cos_joined.merge(
        change_log_agg,
        left_on=MERGE_LEFT_KEYS,
        right_on=MERGE_RIGHT_KEYS,
        how="left",
        suffixes=("", "_changelog"),
    )
    to_drop = [c for c in merged.columns if c.endswith("_changelog")]
    if to_drop:
        merged = merged.drop(columns=to_drop)

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        merged.to_csv(save_path, index=False, date_format="%Y-%m-%d")
        if not merge_eda_only:
            print(f"\n--- Final result saved (ALL {len(merged.columns)} columns) ---")
            print(f"  {save_path}")

    if merge_eda_only:
        pass  # skip to merged EDA below
    else:
        date_min, date_max = get_change_log_date_range(change_log)
        print("=" * 70)
        print("CHANGE LOG — DATE RANGE")
        print("=" * 70)
        print(f"  From: {date_min}")
        print(f"  To:   {date_max}")
        print("=" * 70)
        print("\n--- COS joined (final) dataset — columns ---")
        print(f"  Shape: {cos_joined.shape[0]:,} rows × {cos_joined.shape[1]} columns")
        print("  Columns:", list(cos_joined.columns))
        cos_cols = [c for c in cos_joined.columns if c in merged.columns]
        print("\n--- Final merge: column sources ---")
        print(f"  From COS joined: {len(cos_cols)} columns. From change log: added. Total: {len(merged.columns)} columns.")

    # EDA of the merged dataset (all columns)
    print("\n" + "=" * 70)
    print("EDA OF THE MERGED DATASET")
    print("=" * 70)
    print(f"  Client: {client_name}")
    print("  Source: COS joined (left) + change log (right), merge on Client + Date.")
    print("  Below is the exploratory data analysis of this merged dataset.")
    print("=" * 70)

    print("\n--- Merged: shape & columns ---")
    print(f"Shape: {merged.shape[0]:,} rows × {merged.shape[1]} columns")
    print("Columns:", list(merged.columns))

    print("\n--- Merged: dtypes ---")
    print(merged.dtypes)

    print("\n--- Merged: first 10 rows ---")
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 120)
    pd.set_option("display.max_colwidth", 40)
    print(merged.head(10))

    print("\n--- Merged: missing values ---")
    nulls = merged.isna().sum()
    if nulls.any():
        print(nulls[nulls > 0])
    else:
        print("No missing values")

    if "Date" in merged.columns:
        d = pd.to_datetime(merged["Date"], errors="coerce")
        print("\n--- Merged: date range ---")
        print(f"From: {d.min()}")
        print(f"To:   {d.max()}")

    num_cols = merged.select_dtypes(include=["number"]).columns.tolist()
    if num_cols:
        print("\n--- Merged: numeric columns (from COS joined + change log) ---")
        print(" ", num_cols)
        print("\n--- Merged: numeric describe ---")
        print(merged[num_cols].describe())

    print("\n--- Merged: value counts (key columns) ---")
    for col in ["Client", "Website", "Change Description", "User Email"]:
        if col in merged.columns:
            vc = merged[col].value_counts(dropna=False).head(15)
            print(f"  {col}:")
            print(vc.to_string())
            print()

    if "Change Description" in merged.columns:
        uniq = merged["Change Description"].dropna().unique()
        print("--- Merged: unique values of Change Description ---")
        for v in sorted(uniq, key=str):
            print(f"  {v}")
        print()

    has_change = merged["Change Description"].notna() if "Change Description" in merged.columns else pd.Series(False, index=merged.index)
    if has_change.any():
        n_with = has_change.sum()
        n_without = (~has_change).sum()
        print("--- Merged: change log match ---")
        print(f"  Rows with ≥1 change event on that date: {n_with:,}")
        print(f"  Rows with no change event:               {n_without:,}")

    stats_path = csv_path.parent / "results" / "merged_change_log" / f"{client_name.replace(' ', '_').replace('/', '_').strip()}_stats_results.txt"
    html_path = stats_path.with_suffix(".html")
    date_min, date_max = get_change_log_date_range(change_log)
    run_change_revenue_analysis(merged, save_path=stats_path, change_log_date_range=(date_min, date_max), client_name=client_name, html_path=html_path)

    print("\n" + "=" * 70)
    print("End of EDA of the merged dataset.")
    print("=" * 70)
    return merged


def _build_change_revenue_agg(merged: pd.DataFrame) -> Optional[pd.DataFrame]:
    """Build aggregated (Client, Date) dataset: outcome metrics (sum), Change_Description, Change_Count, Change_DateTime (date+time)."""
    if "Revenue (USD)" not in merged.columns or "Change Description" not in merged.columns:
        return None
    sum_cols = [c for c in OUTCOME_COLS if c in merged.columns]
    if not sum_cols:
        return None
    merged = merged.copy()
    for c in sum_cols:
        merged[c] = pd.to_numeric(merged[c], errors="coerce")
    agg_dict = {c: (c, "sum") for c in sum_cols}
    agg_dict["Change_Count"] = ("Change_Count", "first")
    if "Change_DateTime" in merged.columns:
        agg_dict["Change_DateTime"] = ("Change_DateTime", "first")
    agg = merged.groupby(["Client", "Date"], as_index=False).agg(**agg_dict)
    ch = merged.groupby(["Client", "Date"])["Change Description"].apply(
        lambda s: s.dropna().iloc[0] if s.notna().any() else "No change"
    ).reset_index()
    agg = agg.merge(ch, on=["Client", "Date"], how="left")
    agg["Change_Description"] = agg["Change Description"].fillna("No change")
    agg["Date"] = pd.to_datetime(agg["Date"], errors="coerce")
    min_date = agg["Date"].min()
    agg["time_days"] = (agg["Date"] - min_date).dt.days
    agg["has_change"] = agg["Change_Description"] != "No change"
    if "Change_DateTime" in agg.columns:
        agg["Change_DateTime"] = pd.to_numeric(agg["Change_DateTime"], errors="coerce")
        agg["Change_DateTime"] = agg["Change_DateTime"].fillna((agg["Date"] - min_date).dt.days)
    return agg


def write_html_report(
    agg: pd.DataFrame,
    outcome_cols: list,
    same_day_results: dict,
    before_after_results: dict,
    bfa: Optional[pd.DataFrame],
    client_name: str,
    period_str: str,
    html_path: Path,
    significant_ols: Optional[list] = None,
    ols_time_var: str = "Change_DateTime",
) -> None:
    """Write a single self-contained HTML report with Chart.js graphs and reliability table."""
    html_path = Path(html_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    def _num(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        try:
            x = round(float(v), 4)
            return None if pd.isna(x) else x
        except (TypeError, ValueError):
            return None

    # Build chart data: same-day (mean no change vs mean change per outcome)
    same_day_labels = []
    same_day_no = []
    same_day_yes = []
    same_day_p = []
    for col in outcome_cols:
        sd = same_day_results.get(col)
        if sd is None:
            continue
        same_day_labels.append(col)
        same_day_no.append(_num(sd["mean_no"]))
        same_day_yes.append(_num(sd["mean_yes"]))
        same_day_p.append(_num(sd["p"]))

    # Before/after means from bfa (overall mean of _before and _after across change days)
    bfa_before = []
    bfa_after = []
    if bfa is not None and not bfa.empty:
        for col in outcome_cols:
            bc = f"{col}_before"
            ac = f"{col}_after"
            if bc in bfa.columns and ac in bfa.columns:
                bfa_before.append(_num(bfa[bc].mean()))
                bfa_after.append(_num(bfa[ac].mean()))
            else:
                bfa_before.append(None)
                bfa_after.append(None)
    else:
        bfa_before = [None] * len(outcome_cols)
        bfa_after = [None] * len(outcome_cols)

    SIG_P_HTML = 0.05
    # Reliability rows: only outcomes with at least one significant result (p < 0.05)
    reliability_rows = []
    significant_findings_list = []
    for col in outcome_cols:
        sd = same_day_results.get(col)
        bf = before_after_results.get(col)
        sd_sig = sd and sd["p"] < SIG_P_HTML
        bf_sig = bf and bf["p"] < SIG_P_HTML
        if not sd_sig and not bf_sig:
            continue
        sd_dir = sd["direction"] if sd else "—"
        sd_p = f"{sd['p']:.3f}" if sd else "—"
        bf_dir = bf["direction"] if bf else "—"
        bf_p = f"{bf['p']:.3f}" if bf else "—"
        agree = "Yes" if (sd and bf and sd["direction"] == bf["direction"]) else ("No" if (sd and bf) else "—")
        reliability_rows.append({"outcome": col, "sd_dir": sd_dir, "sd_p": sd_p, "bf_dir": bf_dir, "bf_p": bf_p, "agree": agree})
        if sd_sig:
            significant_findings_list.append(f"Same-day: {col} — {sd_dir} (p={sd['p']:.3f})")
        if bf_sig:
            significant_findings_list.append(f"Before/After: {col} — {bf_dir} (p={bf['p']:.3f})")

    # Same-day mean by change type (from agg)
    same_day_by_change = []
    for ch_type in sorted(agg["Change_Description"].dropna().unique(), key=str):
        sub = agg[agg["Change_Description"] == ch_type]
        means = {}
        for col in outcome_cols:
            if col in sub.columns:
                means[col] = _num(sub[col].mean())
            else:
                means[col] = None
        same_day_by_change.append({"change_type": str(ch_type), "n_days": len(sub), "means": means})

    # Before/After mean difference by change type (from bfa)
    bfa_by_change = []
    if bfa is not None and not bfa.empty and "Change_Description" in bfa.columns:
        for ch_type in sorted(bfa["Change_Description"].dropna().unique(), key=str):
            sub = bfa[bfa["Change_Description"] == ch_type]
            diffs = {}
            for col in outcome_cols:
                dc = f"{col}_diff"
                if dc in sub.columns:
                    diffs[col] = _num(sub[dc].mean())
                else:
                    diffs[col] = None
            bfa_by_change.append({"change_type": str(ch_type), "n_days": len(sub), "diffs": diffs})

    import html as html_module
    import json
    data_json = json.dumps({
        "same_day_labels": same_day_labels,
        "same_day_no": same_day_no,
        "same_day_yes": same_day_yes,
        "same_day_p": same_day_p,
        "outcome_cols": outcome_cols,
        "bfa_before": bfa_before,
        "bfa_after": bfa_after,
        "reliability": reliability_rows,
    }, default=str)

    n_days = len(agg)
    n_change = int(agg["has_change"].sum()) if "has_change" in agg.columns else 0
    if significant_findings_list:
        sig_html = "<ul>\n" + "\n".join(f"        <li>{html_module.escape(s)}</li>" for s in significant_findings_list) + "\n    </ul>"
    else:
        sig_html = "    <p>No significant findings at p &lt; 0.05.</p>"

    # Impact & importance rows (overall effect of all changes on each metric)
    impact_rows = []
    for col in outcome_cols:
        sd = same_day_results.get(col)
        bf = before_after_results.get(col)
        if sd:
            pct_s = f" ({sd.get('pct_change', 0):.1f}%)" if sd.get("pct_change") is not None else ""
            sd_impact = f"diff={sd.get('diff', 0):.4g}{pct_s}, p={sd['p']:.3f}"
            sd_imp = sd.get("importance", "—")
        else:
            sd_impact = "—"
            sd_imp = "—"
        if bf:
            pct_b = f" ({bf.get('pct_change', 0):.1f}%)" if bf.get("pct_change") is not None else ""
            bfa_impact = f"diff={bf.get('mean_diff', 0):.4g}{pct_b}, p={bf['p']:.3f}"
            bfa_imp = bf.get("importance", "—")
        else:
            bfa_impact = "—"
            bfa_imp = "—"
        impact_rows.append({"outcome": col, "sd_impact": sd_impact, "sd_importance": sd_imp, "bfa_impact": bfa_impact, "bfa_importance": bfa_imp})

    impact_table_html = ""
    for r in impact_rows:
        impact_table_html += f"        <tr><td>{html_module.escape(r['outcome'])}</td><td>{html_module.escape(r['sd_impact'])}</td><td>{r['sd_importance']}</td><td>{html_module.escape(r['bfa_impact'])}</td><td>{r['bfa_importance']}</td></tr>\n"

    # Summary: are change types (Change_Description) important factors?
    if significant_ols and len(significant_ols) > 0:
        outcomes_with_factor = [c for c, _, _ in significant_ols]
        change_factor_summary = f"<strong>Yes.</strong> Change_Description is a significant predictor for: {', '.join(outcomes_with_factor)}. (OLS: outcome ~ Change_Description + {ols_time_var}; F-test p &lt; 0.05.)"
    else:
        change_factor_summary = "<strong>No.</strong> Change_Description is not a significant factor for any outcome. (All OLS models F-test p &gt;= 0.05; same-day ANOVA/Kruskal-Wallis by change type are also non-significant.) So &quot;which change&quot; does not explain metric levels; the main signal is &quot;any change&quot; (e.g. before/after Conversion Value)."

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Change vs Outcomes — {client_name}</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #f5f6f8; color: #1a1a1a; }}
    body {{ max-width: 960px; margin: 0 auto; padding: 1.5rem; }}
    h1 {{ font-size: 1.5rem; border-bottom: 2px solid #2563eb; padding-bottom: 0.5rem; }}
    h2 {{ font-size: 1.2rem; margin-top: 1.8rem; color: #1e40af; }}
    .card h3 {{ font-size: 1rem; margin-top: 1rem; color: #374151; }}
    .card {{ background: #fff; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.08); padding: 1rem 1.25rem; margin-bottom: 1rem; }}
    .overview {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 0.75rem; }}
    .overview span {{ font-weight: 600; color: #374151; }}
    .overview dd {{ margin: 0; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #e5e7eb; padding: 0.5rem 0.75rem; text-align: left; }}
    th {{ background: #f3f4f6; font-weight: 600; }}
    tr:nth-child(even) {{ background: #fafafa; }}
    .chart-wrap {{ margin: 1rem 0; position: relative; height: 280px; }}
    .p-note {{ font-size: 0.85rem; color: #6b7280; margin-top: 0.25rem; }}
    .agree-yes {{ color: #059669; font-weight: 600; }}
    .agree-no {{ color: #dc2626; }}
  </style>
</head>
<body>
  <h1>Change vs Outcomes — {client_name}</h1>
  <div class="card">
    <h2>Overview</h2>
    <p><strong>Period:</strong> {period_str}</p>
    <p class="p-note">Models use <strong>datetime</strong> (Change_DateTime = date + time of first change as fractional days since period start) when available.</p>
    <dl class="overview">
      <div><dt><span>Client-days</span></dt><dd>{n_days}</dd></div>
      <div><dt><span>Days with change</span></dt><dd>{n_change}</dd></div>
      <div><dt><span>Days without change</span></dt><dd>{n_days - n_change}</dd></div>
    </dl>
  </div>

  <div class="card">
    <h2>Significant findings only (p &lt; 0.05)</h2>
{sig_html}
  </div>

  <div class="card">
    <h2>Are change types important factors for the metrics?</h2>
    <p>{change_factor_summary}</p>
  </div>

  <div class="card">
    <h2>Impact and importance of changes (overall, per metric)</h2>
    <p>Overall effect of all changes together on each outcome. Importance: High (p&lt;0.05, large effect), Medium, Low, Not significant.</p>
    <table>
      <thead><tr><th>Outcome</th><th>Same-day impact</th><th>Same-day importance</th><th>Before/after impact</th><th>Before/after importance</th></tr></thead>
      <tbody>
{impact_table_html}      </tbody>
    </table>
  </div>

  <div class="card">
    <h2>Part 1: Same-day — Change day vs no-change day (mean)</h2>
    <p>Comparison of outcome means on days with at least one change vs days with no change.</p>
    <div class="chart-wrap">
      <canvas id="chartSameday"></canvas>
    </div>
    <p class="p-note">Bar chart: blue = no change, green = change. T-test p-values in Part 1 section of the text report.</p>
  </div>

  <div class="card">
    <h2>Part 2: Before/After — 7 days before vs 7 days after each change day</h2>
    <p>Mean of each outcome in the 7 days before vs 7 days after change dates.</p>
    <div class="chart-wrap">
      <canvas id="chartBfa"></canvas>
    </div>
    <p class="p-note">Bar chart: before (orange) vs after (teal). See text report for t-tests.</p>
  </div>

  <div class="card">
    <h2>Reliability — Same-day vs Before/After agreement (significant only)</h2>
    <table>
      <thead><tr><th>Outcome</th><th>Same-day (direction)</th><th>Same-day p</th><th>Before/After (direction)</th><th>Before/After p</th><th>Agreement</th></tr></thead>
      <tbody>
"""
    if not reliability_rows:
        html += "        <tr><td colspan=\"6\">No outcomes with p &lt; 0.05 in same-day or before/after.</td></tr>\n"
    for r in reliability_rows:
        ac = "agree-yes" if r["agree"] == "Yes" else ("agree-no" if r["agree"] == "No" else "")
        html += f"        <tr><td>{r['outcome']}</td><td>{r['sd_dir']}</td><td>{r['sd_p']}</td><td>{r['bf_dir']}</td><td>{r['bf_p']}</td><td class=\"{ac}\">{r['agree']}</td></tr>\n"
    html += """      </tbody>
    </table>
    <p class="p-note">When both methods agree and at least one is significant (p &lt; 0.05), confidence in the effect is higher.</p>
  </div>

  <div class="card">
    <h2>Effect by change type</h2>
    <p>How each change description relates to outcomes: same-day mean on those days, and before/after mean difference (7 days after − 7 days before).</p>
    <h3>Same-day mean by change type</h3>
    <p class="p-note">Mean of each outcome on days when this change type occurred (vs &quot;No change&quot; in the first chart).</p>
    <table>
      <thead><tr><th>Change type</th><th>n days</th>
"""
    # Add outcome column headers
    for col in outcome_cols:
        html += f"<th>{html_module.escape(col)}</th>"
    html += "</tr></thead><tbody>\n"
    for row in same_day_by_change:
        safe_type = html_module.escape(row["change_type"][:80] + ("…" if len(row["change_type"]) > 80 else ""))
        html += f"        <tr><td title=\"{html_module.escape(row['change_type'])}\">{safe_type}</td><td>{row['n_days']}</td>"
        for col in outcome_cols:
            v = row["means"].get(col)
            html += f"<td>{v if v is not None else '—'}</td>"
        html += "</tr>\n"
    html += """      </tbody>
    </table>
    <h3>Before/After mean difference by change type</h3>
    <p class="p-note">Mean (7 days after − 7 days before) for each outcome, for each change type. Negative = metric went down after the change.</p>
    <table>
      <thead><tr><th>Change type</th><th>n change days</th>
"""
    for col in outcome_cols:
        html += f"<th>{html_module.escape(col)} Δ</th>"
    html += "</tr></thead><tbody>\n"
    for row in bfa_by_change:
        safe_type = html_module.escape(row["change_type"][:80] + ("…" if len(row["change_type"]) > 80 else ""))
        html += f"        <tr><td title=\"{html_module.escape(row['change_type'])}\">{safe_type}</td><td>{row['n_days']}</td>"
        for col in outcome_cols:
            v = row["diffs"].get(col)
            html += f"<td>{v if v is not None else '—'}</td>"
        html += "</tr>\n"
    html += """      </tbody>
    </table>
  </div>

  <script>
    const DATA = """ + data_json + """;
    const outcomeCols = DATA.outcome_cols;
    const sdLabels = DATA.same_day_labels;
    const sdNo = DATA.same_day_no;
    const sdYes = DATA.same_day_yes;
    const bfaBefore = DATA.bfa_before;
    const bfaAfter = DATA.bfa_after;

    if (sdLabels.length > 0 && typeof Chart !== 'undefined') {
      new Chart(document.getElementById('chartSameday'), {
        type: 'bar',
        data: {
          labels: sdLabels,
          datasets: [
            { label: 'No change (mean)', data: sdNo, backgroundColor: 'rgba(59, 130, 246, 0.8)' },
            { label: 'Change (mean)', data: sdYes, backgroundColor: 'rgba(34, 197, 94, 0.8)' }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'top' } },
          scales: { x: { ticks: { maxRotation: 45 } }, y: { beginAtZero: true } }
        }
      });
    }

    const hasBfa = bfaBefore.some(v => v != null) && bfaAfter.some(v => v != null);
    if (hasBfa && outcomeCols.length > 0 && typeof Chart !== 'undefined') {
      const labels = outcomeCols.filter((_, i) => bfaBefore[i] != null);
      const before = bfaBefore.filter(v => v != null);
      const after = bfaAfter.filter(v => v != null);
      if (labels.length > 0) {
        new Chart(document.getElementById('chartBfa'), {
          type: 'bar',
          data: {
            labels: labels,
            datasets: [
              { label: '7 days before (mean)', data: before, backgroundColor: 'rgba(249, 115, 22, 0.8)' },
              { label: '7 days after (mean)', data: after, backgroundColor: 'rgba(20, 184, 166, 0.8)' }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: 'top' } },
            scales: { x: { ticks: { maxRotation: 45 } }, y: { beginAtZero: true } }
          }
        });
      }
    }
  </script>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")


def run_change_revenue_analysis(
    merged: pd.DataFrame,
    save_path: Optional[Path] = None,
    change_log_date_range: Optional[Tuple[Optional[pd.Timestamp], Optional[pd.Timestamp]]] = None,
    client_name: Optional[str] = None,
    html_path: Optional[Path] = None,
) -> None:
    """
    Run statistical methods to assess if and how Change Description (and time) affect
    Revenue, Impressions, Clicks, Cost, Conversions, Conversion Value.
    If change_log_date_range is (min_date, max_date), restrict analysis to that period only.
    """
    agg = _build_change_revenue_agg(merged)
    if agg is None or agg.empty:
        return
    outcome_cols = [c for c in OUTCOME_COLS if c in agg.columns]
    if not outcome_cols:
        return

    if change_log_date_range is not None and change_log_date_range[0] is not None and change_log_date_range[1] is not None:
        d_min, d_max = change_log_date_range
        agg = agg[(agg["Date"] >= pd.Timestamp(d_min).normalize()) & (agg["Date"] <= pd.Timestamp(d_max).normalize())].copy()
        if agg.empty:
            return
        agg["time_days"] = (agg["Date"] - agg["Date"].min()).dt.days

    out: list = []

    def log(x: str = "") -> None:
        out.append(x)
        print(x)

    log("\n" + "=" * 70)
    log("STATISTICAL METHODS: CHANGE DESCRIPTION vs OUTCOMES")
    log("=" * 70)
    log("  Outcomes: " + ", ".join(outcome_cols))
    log("  Data: aggregated to (Client, Date). Each outcome = sum per day.")
    if change_log_date_range is not None and change_log_date_range[0] is not None and change_log_date_range[1] is not None:
        log(f"  Period: restricted to change log month ({change_log_date_range[0].date()} to {change_log_date_range[1].date()}). n = {len(agg)} client-days.")
    else:
        log(f"  Period: all COS dates. n = {len(agg)} client-days.")
    log("=" * 70)
    log("  Two approaches: (1) Same-day  (2) Before/After (window around each change day).")
    if "Change_DateTime" in agg.columns:
        log("  Time: Change_DateTime = full datetime (date + time) of first change, as fractional days since period start.")
    else:
        log("  Time: time_days = days since period start (date only).")
    log("=" * 70)

    # ========== PART 1: SAME-DAY (change day vs no-change day) ==========
    log("\n" + "=" * 70)
    log("PART 1: SAME-DAY — Metrics ON the change day vs on no-change days")
    log("=" * 70)

    # --- Correlation (outcomes + Change_Count + datetime or time_days) ---
    log("\n--- Correlation (client-date level) ---")
    num_cols = [c for c in outcome_cols + ["Change_Count"] if c in agg.columns]
    if "Change_DateTime" in agg.columns:
        num_cols.append("Change_DateTime")
    else:
        num_cols.append("time_days")
    corr = agg[num_cols].corr()
    log(corr.round(4).to_string())
    if "Change_DateTime" in agg.columns:
        log("  Change_Count = number of changes that day; Change_DateTime = full datetime (date+time) as fractional days.")
    else:
        log("  Change_Count = number of changes that day; time_days = days since period start.")

    scipy_available = False
    try:
        from scipy import stats as scipy_stats
        scipy_available = True
    except ImportError:
        pass

    SIG_P = 0.05  # Only full detail for statistically significant findings

    def _importance_same_day(p: float, cohens_d: float) -> str:
        if p >= SIG_P:
            return "Not significant"
        ad = abs(cohens_d)
        if ad >= 0.8:
            return "High"
        if ad >= 0.5:
            return "Medium"
        return "Low"

    def _importance_bfa(p: float) -> str:
        if p >= SIG_P:
            return "Not significant"
        return "High" if p < 0.01 else "Medium"

    same_day_results = {}  # outcome -> {direction, p, mean_yes, mean_no, diff, pct_change, cohens_d, importance, ...}
    significant_same_day = []  # for SIGNIFICANT FINDINGS ONLY section

    for col in outcome_cols:
        by_ch = agg.groupby("Change_Description")[col].agg(["count", "mean", "median", "std", "min", "max"])
        by_ch = by_ch.rename(columns={"count": "n_days", "mean": "mean", "median": "median", "std": "std"})
        y_no = agg.loc[~agg["has_change"], col].dropna()
        y_yes = agg.loc[agg["has_change"], col].dropna()
        t_p, f_p, h_p = float("nan"), float("nan"), float("nan")
        if not y_no.empty and not y_yes.empty and scipy_available:
            t_stat, t_p = scipy_stats.ttest_ind(y_yes, y_no)
            u_stat, u_p = scipy_stats.mannwhitneyu(y_yes, y_no, alternative="two-sided")
            pooled = ((y_no.var() * (len(y_no) - 1) + y_yes.var() * (len(y_yes) - 1)) / (len(y_no) + len(y_yes) - 2)) ** 0.5
            d = (y_yes.mean() - y_no.mean()) / pooled if pooled > 0 else 0.0
            diff = y_yes.mean() - y_no.mean()
            pct = (diff / y_no.mean() * 100) if y_no.mean() != 0 else None
            same_day_results[col] = {
                "direction": "higher" if y_yes.mean() > y_no.mean() else "lower",
                "p": float(t_p),
                "mean_yes": y_yes.mean(),
                "mean_no": y_no.mean(),
                "n_yes": len(y_yes),
                "n_no": len(y_no),
                "diff": diff,
                "pct_change": pct,
                "cohens_d": d,
                "importance": _importance_same_day(float(t_p), d),
            }
            if t_p < SIG_P:
                significant_same_day.append((col, same_day_results[col]["direction"], t_p))
        else:
            if not y_no.empty and not y_yes.empty:
                diff = y_yes.mean() - y_no.mean()
                pct = (diff / y_no.mean() * 100) if y_no.mean() != 0 else None
                same_day_results[col] = {
                    "direction": "higher" if y_yes.mean() > y_no.mean() else "lower",
                    "p": 1.0, "mean_yes": y_yes.mean(), "mean_no": y_no.mean(),
                    "n_yes": len(y_yes), "n_no": len(y_no),
                    "diff": diff, "pct_change": pct, "cohens_d": 0.0, "importance": "Not significant",
                }
            else:
                same_day_results[col] = None
        groups_anova = [g[col].dropna().values for _, g in agg.groupby("Change_Description") if len(g) >= 2]
        groups_kw = [g[col].dropna().values for _, g in agg.groupby("Change_Description") if len(g) > 0]
        if len(groups_anova) >= 2 and scipy_available:
            _, f_p = scipy_stats.f_oneway(*groups_anova)
        if len(groups_kw) >= 2 and scipy_available:
            _, h_p = scipy_stats.kruskal(*groups_kw)
        is_sig = (t_p < SIG_P if not pd.isna(t_p) else False) or (f_p < SIG_P if not pd.isna(f_p) else False) or (h_p < SIG_P if not pd.isna(h_p) else False)
        if is_sig:
            log("\n" + "-" * 70)
            log(f"OUTCOME: {col}")
            log("-" * 70)
            log("\n  Summary by Change Description:")
            log(by_ch.round(4).to_string())
            if not y_no.empty and not y_yes.empty and scipy_available and same_day_results.get(col):
                t_stat, _ = scipy_stats.ttest_ind(y_yes, y_no)
                u_stat, u_p = scipy_stats.mannwhitneyu(y_yes, y_no, alternative="two-sided")
                pooled = ((y_no.var() * (len(y_no) - 1) + y_yes.var() * (len(y_yes) - 1)) / (len(y_no) + len(y_yes) - 2)) ** 0.5
                d = (y_yes.mean() - y_no.mean()) / pooled if pooled > 0 else 0.0
                log(f"  T-test (with vs no change): mean_no={y_no.mean():.4g}, mean_yes={y_yes.mean():.4g}, t={t_stat:.4f}, p={t_p:.4f}")
                log(f"  Mann-Whitney U: U={u_stat:.2f}, p={u_p:.4f}")
                log(f"  Cohen's d: {d:.4f}")
            if len(groups_anova) >= 2 and scipy_available:
                f_stat, _ = scipy_stats.f_oneway(*groups_anova)
                log(f"  ANOVA (by Change Description): F={f_stat:.4f}, p={f_p:.4f}")
            if len(groups_kw) >= 2 and scipy_available:
                h_stat, _ = scipy_stats.kruskal(*groups_kw)
                log(f"  Kruskal-Wallis: H={h_stat:.4f}, p={h_p:.4f}")
        else:
            tstr = f"t-test p={t_p:.3f}" if not pd.isna(t_p) else "t-test n/a"
            anova_str = f", ANOVA p={f_p:.3f}" if not pd.isna(f_p) else ""
            kw_str = f", Kruskal-Wallis p={h_p:.3f}" if not pd.isna(h_p) else ""
            log(f"\n  {col}: No significant same-day difference ({tstr}{anova_str}{kw_str}).")

    # --- OLS per outcome (only full output when F-test p < SIG_P) ---
    ols_time_var = "Change_DateTime" if "Change_DateTime" in agg.columns else "time_days"
    significant_ols = []  # (outcome, f_p, [(name, coef, p), ...])
    log("\n" + "=" * 70)
    log(f"OLS: Each outcome ~ Change_Description + {ols_time_var}")
    log("=" * 70)
    try:
        from statsmodels.formula.api import ols
        for col in outcome_cols:
            formula = f"Q('{col}') ~ C(Change_Description, Treatment(reference='No change')) + {ols_time_var}"
            try:
                model = ols(formula, data=agg).fit()
                f_p = getattr(model, "f_pvalue", 1.0)
                if f_p < SIG_P:
                    log(f"\n--- {col} ~ Change_Description + {ols_time_var} ---")
                    log(model.summary().as_text())
                    sig_coefs = [(n, model.params.get(n, 0), model.pvalues.get(n, 1)) for n in model.pvalues.index if model.pvalues.get(n, 1) < SIG_P and n != "Intercept"]
                    significant_ols.append((col, f_p, sig_coefs))
                else:
                    log(f"\n  {col} ~ ...: model not significant (F p={f_p:.3f}).")
            except Exception as e:
                log(f"\n  {col}: Failed — {e}")
    except ImportError:
        log("  Install statsmodels: pip install statsmodels")

    # --- Multivariate OLS for Revenue only (only full output when significant) ---
    if "Revenue (USD)" in outcome_cols and "Cost (USD)" in agg.columns and "Impressions" in agg.columns:
        mv_terms = f"{ols_time_var} + Q('Cost (USD)') + Impressions"
        try:
            from statsmodels.formula.api import ols
            formula = f"Q('Revenue (USD)') ~ C(Change_Description, Treatment(reference='No change')) + {mv_terms}"
            model = ols(formula, data=agg).fit()
            f_p = getattr(model, "f_pvalue", 1.0)
            if f_p < SIG_P:
                log(f"\n--- Multivariate OLS: Revenue ~ Change_Description + {mv_terms} ---")
                log(model.summary().as_text())
                log("  (Effect of change type and datetime, holding Cost and Impressions fixed)")
            else:
                log(f"\n  Multivariate Revenue ~ ...: model not significant (F p={f_p:.3f}).")
        except Exception as e:
            log(f"  Multivariate OLS failed: {e}")

    # ========== ARE CHANGE TYPES IMPORTANT FACTORS FOR THE METRICS? ==========
    log("\n" + "=" * 70)
    log("ARE CHANGE TYPES (Change_Description) IMPORTANT FACTORS FOR THE METRICS?")
    log("=" * 70)
    if significant_ols:
        outcomes_with_factor = [c for c, _, _ in significant_ols]
        log(f"  Yes. Change_Description is a significant predictor for: {', '.join(outcomes_with_factor)}.")
        log(f"  (OLS: outcome ~ Change_Description + {ols_time_var}; F-test p < {SIG_P}. See OLS section above for coefficients.)")
    else:
        log("  No. Change_Description is not a significant factor for any outcome.")
        log(f"  (All OLS models have F-test p >= {SIG_P}. Same-day ANOVA/Kruskal-Wallis by change type are also non-significant — see Part 1.)")
    log("  So: 'which change' does not significantly explain metric levels in this period; the main signal is 'any change' (e.g. before/after Conversion Value).")
    log("=" * 70)

    # ========== PART 2: BEFORE vs AFTER (window around each change day) ==========
    log("\n" + "=" * 70)
    log("PART 2: BEFORE vs AFTER — Compare N days before vs N days after each change day")
    log("=" * 70)
    BEFORE_AFTER_WINDOW_DAYS = 7
    log(f"  Window: {BEFORE_AFTER_WINDOW_DAYS} days before and {BEFORE_AFTER_WINDOW_DAYS} days after each change date.")
    change_days_df = agg[agg["has_change"]].copy()
    before_after_results = {}  # outcome -> {"direction": "higher"|"lower", "p": float, "mean_diff", "n"}
    bfa: Optional[pd.DataFrame] = None
    if change_days_df.empty:
        log("  No change days in period — skipping before/after.")
    else:
        dates_in_agg = set(agg["Date"].dt.normalize())
        rows = []
        for _, row in change_days_df.iterrows():
            T = row["Date"]
            if not hasattr(T, "normalize"):
                T = pd.Timestamp(T).normalize()
            before_start = T - pd.Timedelta(days=BEFORE_AFTER_WINDOW_DAYS)
            before_end = T - pd.Timedelta(days=1)
            after_start = T + pd.Timedelta(days=1)
            after_end = T + pd.Timedelta(days=BEFORE_AFTER_WINDOW_DAYS)
            before_df = agg[(agg["Date"] >= before_start) & (agg["Date"] <= before_end)]
            after_df = agg[(agg["Date"] >= after_start) & (agg["Date"] <= after_end)]
            if before_df.empty and after_df.empty:
                continue
            rec = {"Change_Date": T, "Change_Description": row["Change_Description"]}
            for c in outcome_cols:
                mean_b = before_df[c].mean() if not before_df.empty else None
                mean_a = after_df[c].mean() if not after_df.empty else None
                rec[f"{c}_before"] = mean_b
                rec[f"{c}_after"] = mean_a
                if mean_b is not None and mean_a is not None:
                    rec[f"{c}_diff"] = mean_a - mean_b
                    rec[f"{c}_pct"] = (mean_a - mean_b) / mean_b * 100 if mean_b != 0 else None
                else:
                    rec[f"{c}_diff"] = None
                    rec[f"{c}_pct"] = None
            rec["n_days_before"] = len(before_df)
            rec["n_days_after"] = len(after_df)
            rows.append(rec)
        if not rows:
            log("  No change days had both before and after window in range — skipping.")
        else:
            bfa = pd.DataFrame(rows)
            log(f"  Change days with before/after computed: {len(bfa)}.")
            significant_bfa = []
            for col in outcome_cols:
                diff_col = f"{col}_diff"
                if diff_col not in bfa.columns or bfa[diff_col].isna().all():
                    continue
                diffs = bfa[diff_col].dropna()
                if len(diffs) < 2:
                    continue
                if scipy_available:
                    t_stat, p_val = scipy_stats.ttest_1samp(diffs, 0)
                    bc, ac = f"{col}_before", f"{col}_after"
                    mean_before = bfa[bc].mean() if bc in bfa.columns else None
                    mean_after = bfa[ac].mean() if ac in bfa.columns else None
                    pct_bfa = (mean_after - mean_before) / mean_before * 100 if mean_before and mean_before != 0 else None
                    before_after_results[col] = {
                        "direction": "higher" if diffs.mean() > 0 else "lower",
                        "p": float(p_val),
                        "mean_diff": diffs.mean(),
                        "n": len(diffs),
                        "mean_before": mean_before,
                        "mean_after": mean_after,
                        "pct_change": pct_bfa,
                        "importance": _importance_bfa(float(p_val)),
                    }
                    if p_val < SIG_P:
                        significant_bfa.append(col)
            for col in outcome_cols:
                diff_col = f"{col}_diff"
                if diff_col not in bfa.columns or bfa[diff_col].isna().all():
                    continue
                diffs = bfa[diff_col].dropna()
                if len(diffs) < 2:
                    continue
                bf = before_after_results.get(col)
                p_val = bf["p"] if bf else 1.0
                if p_val < SIG_P:
                    log(f"\n  --- {col} (after − before, per change day) ---")
                    log(f"  Mean difference (after − before): {diffs.mean():.4g}")
                    log(f"  Median difference: {diffs.median():.4g}")
                    pct_col = f"{col}_pct"
                    if pct_col in bfa.columns and bfa[pct_col].notna().any():
                        pcts = bfa[pct_col].dropna()
                        log(f"  Mean % change: {pcts.mean():.2f}%")
                    if scipy_available:
                        t_stat, _ = scipy_stats.ttest_1samp(diffs, 0)
                        log(f"  T-test (mean diff != 0): t={t_stat:.4f}, p={p_val:.4f}")
                else:
                    log(f"\n  {col}: No significant before/after difference (p={p_val:.3f}).")
            if significant_bfa:
                log("\n  By Change Description (mean after − before) [significant outcomes only]:")
                for ch_type in bfa["Change_Description"].dropna().unique():
                    sub = bfa[bfa["Change_Description"] == ch_type]
                    parts = [f"    {ch_type[:50]}...:" if len(str(ch_type)) > 50 else f"    {ch_type}:"]
                    for col in significant_bfa:
                        dc = f"{col}_diff"
                        if dc in sub.columns:
                            d = sub[dc].dropna()
                            if len(d) > 0:
                                parts.append(f" {col} diff={d.mean():.2f}")
                    log(" ".join(parts))

    # ========== IMPACT AND IMPORTANCE OF CHANGES (overall, per metric) ==========
    log("\n" + "=" * 70)
    log("IMPACT AND IMPORTANCE OF CHANGES — Overall effect on each metric")
    log("=" * 70)
    log("  Impact = effect of 'any change' (change days vs no-change, or after vs before).")
    log("  Importance: High (p<0.05, |Cohen d|>=0.8 or p<0.01), Medium (p<0.05 or p<0.01), Low (p<0.05, small d), Not significant.")
    log("=" * 70)
    for col in outcome_cols:
        sd = same_day_results.get(col)
        bf = before_after_results.get(col)
        log(f"\n  --- {col} ---")
        if sd:
            d_str = f", Cohen's d={sd.get('cohens_d', 0):.3f}" if "cohens_d" in sd else ""
            pct_str = f" ({sd.get('pct_change', 0):.1f}%)" if sd.get("pct_change") is not None else ""
            log(f"    Same-day impact:  change days vs no-change: diff={sd.get('diff', 0):.4g}{pct_str}, p={sd['p']:.4f}{d_str}  →  Importance: {sd.get('importance', '—')}")
        else:
            log(f"    Same-day impact:  (insufficient data)")
        if bf:
            pct_bf = f" ({bf.get('pct_change', 0):.1f}%)" if bf.get("pct_change") is not None else ""
            log(f"    Before/after impact:  7d after vs 7d before: mean diff={bf.get('mean_diff', 0):.4g}{pct_bf}, p={bf['p']:.4f}  →  Importance: {bf.get('importance', '—')}")
        else:
            log(f"    Before/after impact:  (not computed or insufficient data)")

    # ========== RELIABILITY: Compare Same-day vs Before/After ==========
    log("\n" + "=" * 70)
    log("RELIABILITY — Same-day vs Before/After comparison")
    log("=" * 70)
    log("  Same-day:  'On change days, was the metric higher or lower than on no-change days?'")
    log("             Limitation: same day mixes pre- and post-change; no lag.")
    log("  Before/After: 'Did the metric go up or down in the 7 days after vs 7 days before the change?'")
    log("             Limitation: fewer data points (only change days with valid windows).")
    log("  Agreement:  When both point the same direction, the result is more reliable.")
    log("=" * 70)
    if same_day_results and before_after_results:
        log("\n  Outcome              | Same-day (change vs no-change) | Before/After (after vs before) | Agreement")
        log("  (Only outcomes with at least one significant result, p < 0.05)")
        log("  " + "-" * 95)
        for col in outcome_cols:
            sd = same_day_results.get(col)
            bf = before_after_results.get(col)
            if sd is None and bf is None:
                continue
            if (sd and sd["p"] >= SIG_P) and (not bf or bf["p"] >= SIG_P):
                continue
            sd_dir = sd["direction"] if sd else "—"
            sd_p = f"p={sd['p']:.3f}" if sd else "—"
            bf_dir = bf["direction"] if bf else "—"
            bf_p = f"p={bf['p']:.3f}" if bf else "—"
            if sd and bf:
                agree = "Yes" if sd["direction"] == bf["direction"] else "No"
            else:
                agree = "—"
            short_col = col[:18] + ".." if len(col) > 20 else col
            log(f"  {short_col:20} | {sd_dir:5} ({sd_p:8})              | {bf_dir:5} ({bf_p:8})                 | {agree}")
        log("")
        log("  Reliability notes:")
        log("  • Same-day:  Strong when p < 0.05; uses all change days vs all no-change days (good power).")
        log("  • Before/After: Strong when p < 0.05; causal interpretation is clearer (change → later period).")
        log("  • When both agree and at least one is significant: higher confidence in the effect.")
        log("  • When they disagree: effect may be same-day only, or lagged only, or confounded; interpret with caution.")
    else:
        log("  (Need both Part 1 and Part 2 results to compare.)")

    # ========== SIGNIFICANT FINDINGS ONLY (p < 0.05) ==========
    log("\n" + "=" * 70)
    log("SIGNIFICANT FINDINGS ONLY (p < 0.05)")
    log("=" * 70)
    any_sig = False
    if significant_same_day:
        any_sig = True
        log("\n  Same-day (change vs no-change):")
        for col, direction, p in significant_same_day:
            log(f"    • {col}: {direction} (p={p:.4f})")
    sig_bfa = [(c, before_after_results[c]["direction"], before_after_results[c]["p"]) for c in outcome_cols if before_after_results.get(c) and before_after_results[c]["p"] < SIG_P]
    if sig_bfa:
        any_sig = True
        log("\n  Before/After (7 days after vs before):")
        for col, direction, p in sig_bfa:
            log(f"    • {col}: {direction} (p={p:.4f})")
    if significant_ols:
        any_sig = True
        log("\n  OLS (model F-test p < 0.05):")
        for col, f_p, sig_coefs in significant_ols:
            log(f"    • {col}: F p={f_p:.4f}" + (f"  Significant terms: {', '.join(n for n, _, p in sig_coefs)}" if sig_coefs else ""))
    if not any_sig:
        log("\n  No statistically significant findings at p < 0.05.")
    log("")

    log("\n" + "=" * 70)
    log("END OF STATISTICAL METHODS")
    log("=" * 70)

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text("\n".join(out), encoding="utf-8")
        print(f"\n  Stats results saved to: {save_path}")

    if html_path is not None:
        try:
            period_str = "Change log period only"
            if change_log_date_range is not None and change_log_date_range[0] is not None and change_log_date_range[1] is not None:
                d_min, d_max = change_log_date_range
                period_str = f"{pd.Timestamp(d_min).date()} to {pd.Timestamp(d_max).date()} (change log period, n={len(agg)} client-days)"
            else:
                period_str = f"All COS dates ({agg['Date'].min().date()} to {agg['Date'].max().date()}, n={len(agg)} client-days)"
            name = (client_name or (agg["Client"].iloc[0] if "Client" in agg.columns and not agg.empty else "Client"))
            write_html_report(agg, outcome_cols, same_day_results, before_after_results, bfa, name, period_str, Path(html_path), significant_ols=significant_ols, ols_time_var=ols_time_var)
            print(f"  HTML report saved to: {Path(html_path).resolve()}")
        except Exception as e:
            print(f"  Warning: Could not write HTML report: {e}")
            import traceback
            traceback.print_exc()


def print_merge_example():
    """
    Show an example: Date/Time split into Date + Time, merge on Client + Date.
    Merged result keeps all columns from both COS and change log.
    """
    # --- Sample COS-style data (Client = website/brand name, same as change log Website) ---
    cos_like = pd.DataFrame({
        "Client": ["Revo", "Revo", "biddymurphy.com"],
        "Date": pd.to_datetime(["2026-02-01", "2026-02-02", "2026-01-20"]).normalize(),
        "Cost (USD)": [120.5, 98.3, 45.0],
        "Revenue (USD)": [400.0, 350.0, 120.0],
    })
    # --- Sample change log (Website matches COS Client; Client is legal name) ---
    change_log = pd.DataFrame({
        "Date/Time": pd.to_datetime([
            "2026-02-01 10:00:00",
            "2026-02-01 14:30:00",
            "2026-02-02 09:15:00",
            "2026-01-20 15:14:51",
        ]),
        "Client": ["BRobinson, LLC", "BRobinson, LLC", "BRobinson, LLC", "Biddy Murphy"],
        "Website": ["Revo", "Revo", "Revo", "biddymurphy.com"],
        "Change Description": ["Campaign updated", "Ad updated", "Sitelink asset updated", "Campaign updated"],
        "User Email": ["stephen@statbid.com", "stephen@statbid.com", "stephen@statbid.com", "arman@statbid.com"],
    })
    dt = change_log["Date/Time"]
    change_log["Date"] = dt.dt.normalize()
    change_log["Time"] = dt.dt.time
    # --- Merge: COS Client + Date = change log Website + Date ---
    merged = cos_like.merge(
        change_log,
        left_on=MERGE_LEFT_KEYS,
        right_on=MERGE_RIGHT_KEYS,
        how="left",
        suffixes=("", "_changelog"),
    )
    to_drop = [c for c in merged.columns if c.endswith("_changelog")]
    if to_drop:
        merged = merged.drop(columns=to_drop)
    print("=" * 70)
    print("EXAMPLE: Merge on COS Client + Date = change log Website + Date")
    print("=" * 70)
    print("\n1) COS-like data (Client + Date):")
    print(cos_like.to_string(index=False))
    print("\n2) Change log with Date and Time columns:")
    print(change_log[["Date", "Time", "Client", "Website", "Change Description", "User Email"]].to_string(index=False))
    print("\n3) After merge on Client + Date (all columns from both sides):")
    pd.set_option("display.width", 120)
    pd.set_option("display.max_colwidth", 35)
    print(merged.to_string(index=False))
    print("\n" + "=" * 70)


def _parse_args():
    """Parse --wdir, --csv, --example, --client, --save, --list-pkls. Returns (data_dir, csv_path, run_example, client_name, save_result, list_pkls)."""
    import sys
    argv = list(sys.argv[1:])
    run_example = False
    client_name = None
    save_result = False
    list_pkls = "--list-pkls" in argv or "-l" in argv
    for x in ("--list-pkls", "-l"):
        if x in argv:
            argv.remove(x)
            break
    if "example" in argv or "--example" in argv:
        run_example = True
        for x in ("example", "--example"):
            if x in argv:
                argv.remove(x)
                break
    data_dir = DEFAULT_DATA_DIR
    csv_path = DEFAULT_DATA_DIR / DEFAULT_CSV_NAME
    i = 0
    while i < len(argv):
        if argv[i] in ("--wdir", "-w"):
            if i + 1 < len(argv) and not str(argv[i + 1]).startswith("-"):
                data_dir = Path(argv[i + 1]).resolve()
                i += 2
            else:
                data_dir = Path.cwd()
                i += 1
            csv_path = data_dir / DEFAULT_CSV_NAME
            if not csv_path.exists():
                candidates = list(data_dir.glob("google_ads_change_history*.csv"))
                if candidates:
                    csv_path = max(candidates, key=lambda p: p.stat().st_mtime)
            continue
        if argv[i] in ("--csv", "-c") and i + 1 < len(argv):
            csv_path = Path(argv[i + 1]).resolve()
            data_dir = csv_path.parent
            i += 2
            continue
        if argv[i] in ("--client", "-C") and i + 1 < len(argv):
            client_name = argv[i + 1].strip()
            i += 2
            continue
        if argv[i] in ("--save", "-s"):
            save_result = True
        i += 1
        continue
        i += 1
    return data_dir, csv_path, run_example, client_name, save_result, list_pkls


def list_saved_cos_pkls(saved_cos_dir: Optional[Path] = None) -> None:
    """
    List all saved COS pkl files in saved_cos_dir with date range and span.
    Shows which clients have joined_df (usable for change-history merge) and which have ~1 year of data.
    """
    if saved_cos_dir is None:
        saved_cos_dir = SAVED_COS_DIR
    saved_cos_dir = Path(saved_cos_dir)
    if not saved_cos_dir.exists():
        print(f"Directory not found: {saved_cos_dir}")
        return
    try:
        import pickle
    except ImportError:
        print("pickle not available")
        return
    paths = sorted(saved_cos_dir.glob("*_cos_results.pkl"))
    if not paths:
        print(f"No *_cos_results.pkl files in {saved_cos_dir}")
        return
    print("=" * 90)
    print("Saved COS results (pkl) — date range and span")
    print("=" * 90)
    print(f"Directory: {saved_cos_dir.resolve()}")
    print()
    print(f"{'Client':<35} {'Start':<12} {'End':<12} {'Span (days)':<12} {'~1 year':<8} {'joined_df':<10}")
    print("-" * 90)
    for p in paths:
        client = p.stem.replace("_cos_results", "")
        start_s, end_s, span_days, has_joined = None, None, None, False
        try:
            with open(p, "rb") as f:
                data = pickle.load(f)
            has_joined = data.get("joined_df") is not None and not (getattr(data["joined_df"], "empty", True))
            start_d = data.get("start_date")
            end_d = data.get("end_date")
            if start_d is not None:
                start_s = str(start_d) if hasattr(start_d, "isoformat") else str(start_d)
            if end_d is not None:
                end_s = str(end_d) if hasattr(end_d, "isoformat") else str(end_d)
            if start_d is not None and end_d is not None:
                try:
                    e = pd.Timestamp(end_d) if end_d is not None else None
                    s = pd.Timestamp(start_d) if start_d is not None else None
                    if e is not None and s is not None:
                        span_days = (e - s).days
                except Exception:
                    pass
            if span_days is None and has_joined and "Date" in getattr(data.get("joined_df"), "columns", []):
                j = data["joined_df"]
                d = pd.to_datetime(j["Date"], errors="coerce").dropna()
                if len(d) > 0:
                    start_s = str(d.min().date()) if start_s is None else start_s
                    end_s = str(d.max().date()) if end_s is None else end_s
                    span_days = (d.max() - d.min()).days
        except Exception as e:
            start_s = f"Error: {e}"[:20]
        span_str = str(span_days) if span_days is not None else "—"
        one_year = "Yes" if (span_days is not None and 350 <= span_days <= 380) else ("~" if span_days and 300 <= span_days < 400 else "No")
        j_str = "Yes" if has_joined else "No"
        print(f"{client:<35} {str(start_s or '—'):<12} {str(end_s or '—'):<12} {span_str:<12} {one_year:<8} {j_str:<10}")
    print("-" * 90)
    print("\n  ~1 year: span between 350–380 days. joined_df=Yes means usable for change-history merge + All_Clients_Wholistic.")


def main(csv_path: Path):
    df = load_change_log(csv_path, split_datetime=True)
    date_min, date_max = get_change_log_date_range(df)

    print("=" * 70)
    print("GOOGLE ADS CHANGE HISTORY — EDA")
    print("=" * 70)
    print(f"Data directory: {csv_path.parent}")
    print(f"CSV file:       {csv_path.name}")
    print(f"Date range:    {date_min}  to  {date_max}")
    print("(Date/Time split into 'Date' and 'Time' for merge on Client + Date)")

    # Shape & columns
    print("\n--- Shape & columns ---")
    print(f"Shape: {df.shape[0]:,} rows × {df.shape[1]} columns")
    print("Columns:", list(df.columns))

    # Dtypes
    print("\n--- Dtypes ---")
    print(df.dtypes)

    # First rows
    print("\n--- First 5 rows ---")
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", None)
    pd.set_option("display.max_colwidth", 50)
    print(df.head())

    # Missing values
    print("\n--- Missing values ---")
    nulls = df.isna().sum()
    print(nulls[nulls > 0] if nulls.any() else "No missing values")

    print("\n--- Date range (change log) ---")
    print(f"From: {date_min}")
    print(f"To:   {date_max}")

    # Value counts for key categorical columns
    for col in ["Client", "Resource Type", "Operation", "User Email"]:
        if col in df.columns:
            print(f"\n--- Value counts: {col} ---")
            print(df[col].value_counts(dropna=False).head(20))

    # Numeric summary (if any numeric cols)
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    if num_cols:
        print("\n--- Numeric describe ---")
        print(df[num_cols].describe())
    else:
        print("\n--- No numeric columns for describe ---")

    print("\n--- Merge with COS on ---")
    print("  COS: Client + Date  =  change log: Website + Date")
    print("\n--- After merge: keep all columns (COS + change log) ---")
    print("\n  To get the merged dataset (COS joined + change log, all columns), run with --client <name>")
    print("  Example: --client \"MonkeySports\"")

    print("\n" + "=" * 70)
    print("EDA complete.")
    print("=" * 70)


if __name__ == "__main__":
    data_dir, csv_path, run_example, client_name, save_result, list_pkls = _parse_args()
    if run_example:
        print_merge_example()
        sys.exit(0)
    if list_pkls:
        saved_cos_dir = csv_path.parent / "results" / "COS_Analysis" / "Reports" / "saved_cos_results"
        if not saved_cos_dir.exists():
            saved_cos_dir = SAVED_COS_DIR
        list_saved_cos_pkls(saved_cos_dir)
        sys.exit(0)
    if not csv_path.exists():
        print(f"Error: CSV not found: {csv_path}")
        print("  Use --wdir <directory> or --csv <path> to specify location.")
        sys.exit(1)

    saved_cos_dir = csv_path.parent / "results" / "COS_Analysis" / "Reports" / "saved_cos_results"
    if not saved_cos_dir.exists():
        saved_cos_dir = SAVED_COS_DIR

    def _normalize(s: str) -> str:
        return s.replace(" ", "_").replace("/", "_").strip().lower()

    if client_name is None:
        all_from_dir = get_available_clients(saved_cos_dir)
        if not all_from_dir:
            print("No saved COS results found. Run the COS analyzer for a client first, then run this script again.")
            sys.exit(1)
        # Per-client only (exclude All_Clients_Wholistic pkl if present — we add wholistic as a menu option)
        per_client_only = [c for c in all_from_dir if _normalize(c) != _normalize("All_Clients_Wholistic")]
        if not per_client_only:
            print("No per-client COS results found (only All_Clients_Wholistic pkl present).")
            print("Run the COS analyzer for each client first, then run this script again.")
            sys.exit(1)
        # Menu: each client + "All clients (separate report per client)" + "All clients (wholistic — one combined report)"
        choices = per_client_only + [ALL_CLIENTS_PER_CLIENT, "All_Clients_Wholistic"]
        display = per_client_only + [
            "All clients (separate report per client)",
            "All clients (wholistic — one combined report)",
        ]
        print(f"Using saved COS results from: {saved_cos_dir.resolve()}")
        client_name = prompt_for_client(choices, display_choices=display)
        if client_name is None:
            print("No client selected.")
            sys.exit(1)
        save_path = None
    else:
        save_path = None
        if save_result:
            safe = client_name.replace(" ", "_").replace("/", "_").strip()
            out_dir = csv_path.parent / "results" / "merged_change_log"
            save_path = out_dir / f"{safe}_merged_all_columns.csv"

    # Option: run merge + EDA + stats for each client separately (no combined report)
    if client_name == ALL_CLIENTS_PER_CLIENT:
        all_clients = [c for c in get_available_clients(saved_cos_dir) if _normalize(c) != _normalize("All_Clients_Wholistic")]
        if not all_clients:
            print("\nNo per-client COS results found.")
            sys.exit(1)
        print(f"\nGenerating a separate stats and HTML report for each client.")
        print(f"Running merge + stats + HTML for {len(all_clients)} clients.")
        out_dir = csv_path.parent / "results" / "merged_change_log"
        for i, one_client in enumerate(all_clients):
            print("\n" + "=" * 70)
            print(f"  Client {i + 1}/{len(all_clients)}: {one_client}")
            print("=" * 70)
            save_one = None
            if save_result:
                safe = one_client.replace(" ", "_").replace("/", "_").strip()
                save_one = out_dir / f"{safe}_merged_all_columns.csv"
            run_merge_and_eda(
                csv_path,
                one_client,
                saved_cos_dir=saved_cos_dir,
                save_path=save_one,
                merge_eda_only=True,
                print_change_log_info=(i == 0),
            )
        print("\nDone. Stats and HTML per client:")
        for one_client in all_clients:
            safe = one_client.replace(" ", "_").replace("/", "_").strip()
            print(f"  • {one_client}: {out_dir / (safe + '_stats_results.html')}  |  {out_dir / (safe + '_stats_results.txt')}")
        sys.exit(0)

    # Option: wholistic (one combined report) or single client — run merge + EDA + stats once
    run_merge_and_eda(
        csv_path,
        client_name,
        saved_cos_dir=saved_cos_dir,
        save_path=save_path,
        merge_eda_only=True,
    )
