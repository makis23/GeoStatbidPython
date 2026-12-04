"""
Changelogs — EDA for Google Ads change history CSVs
Standalone: loads two change-history CSVs, unites them, optionally merges with saved COS joined data, writes EDA to .txt.
All changes and report logic live in this file only; do not modify other scripts.
Run: python changelogs.py  (or %runfile changelogs.py --wdir from project dir)
"""

import html as html_module
import html  # also needed as plain 'html' inside multivariate report generator
import json
import pickle
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional, Any

# Base = directory where this script lives (so it works with --wdir)
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR
SAVED_COS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports" / "saved_cos_results"
STATS_OUTPUT_DIR = BASE_DIR / "results" / "merged_change_log"

# Statistical analysis: use EDA script for .txt only; changelogs writes significant-only HTML
try:
    from google_ads_change_history_eda import (
        run_change_revenue_analysis,
        _build_change_revenue_agg,
        OUTCOME_COLS,
    )
except ImportError:
    run_change_revenue_analysis = None
    _build_change_revenue_agg = None
    OUTCOME_COLS = [
        "Revenue (USD)", "Impressions", "Clicks", "Cost (USD)",
        "Conversions", "Conversion Value (USD)",
    ]
MERGE_LEFT_KEYS = ["Client", "Date"]   # from COS joined
MERGE_RIGHT_KEYS = ["Website", "Date"]  # from change log
SIG_P = 0.05
BEFORE_AFTER_WINDOW_DAYS = 7

FILES = [
    "google_ads_change_history_2026-01-19_to_2026-02-16.csv",
    "google_ads_change_history_2026-01-27_to_2026-02-24.csv",
]


def load_csv(path: Path) -> pd.DataFrame:
    """Load a CSV; try common encodings and separators."""
    for enc in ("utf-8", "utf-8-sig", "cp1252", "latin1"):
        try:
            df = pd.read_csv(path, encoding=enc, low_memory=False)
            if df.shape[1] > 1:
                return df
        except Exception:
            continue
    return pd.read_csv(path, encoding="utf-8", sep="\t", low_memory=False)


def aggregate_change_log_by_website_date(change_log: pd.DataFrame) -> pd.DataFrame:
    """One row per (Website, Date) with Change_Count and first-change columns. Same logic as google_ads_change_history_eda."""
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


def get_available_cos_clients() -> list:
    """Return list of client names from saved COS pkl files (excludes All_Clients_Wholistic)."""
    if not SAVED_COS_DIR.exists():
        return []
    clients = []
    for p in sorted(SAVED_COS_DIR.glob("*_cos_results.pkl")):
        if p.stem == "All_Clients_Wholistic_cos_results":
            continue
        clients.append(p.stem.replace("_cos_results", ""))
    return clients


def load_cos_joined_for_client(
    client_name: str, date_min, date_max
) -> Optional[pd.DataFrame]:
    """Load one client's joined_df from saved pkl, filter to date range, add Client column. Returns None if no data."""
    if not SAVED_COS_DIR.exists():
        return None
    p = SAVED_COS_DIR / f"{client_name}_cos_results.pkl"
    if not p.exists():
        return None
    d_min = pd.Timestamp(date_min).normalize() if date_min is not None else None
    d_max = pd.Timestamp(date_max).normalize() if date_max is not None else None
    use_filter = d_min is not None and d_max is not None
    try:
        with open(p, "rb") as f:
            data = pickle.load(f)
    except Exception:
        return None
    joined = data.get("joined_df")
    if joined is None or joined.empty or "Date" not in joined.columns:
        return None
    joined = joined.copy()
    joined["Date"] = pd.to_datetime(joined["Date"], errors="coerce").dt.normalize()
    if use_filter:
        joined = joined[(joined["Date"] >= d_min) & (joined["Date"] <= d_max)]
    if joined.empty:
        return None
    joined["Client"] = client_name
    return joined


def load_all_cos_joined_for_merge(date_min, date_max) -> Optional[pd.DataFrame]:
    """Load all per-client joined_df from saved pkls, add Client column, filter to date range, concat. Returns None if no data."""
    if not SAVED_COS_DIR.exists():
        return None
    d_min = pd.Timestamp(date_min).normalize() if date_min is not None else None
    d_max = pd.Timestamp(date_max).normalize() if date_max is not None else None
    use_filter = d_min is not None and d_max is not None
    parts = []
    for p in sorted(SAVED_COS_DIR.glob("*_cos_results.pkl")):
        if p.stem == "All_Clients_Wholistic_cos_results":
            continue
        client_name = p.stem.replace("_cos_results", "")
        try:
            with open(p, "rb") as f:
                data = pickle.load(f)
        except Exception:
            continue
        joined = data.get("joined_df")
        if joined is None or joined.empty or "Date" not in joined.columns:
            continue
        joined = joined.copy()
        joined["Date"] = pd.to_datetime(joined["Date"], errors="coerce").dt.normalize()
        if use_filter:
            joined = joined[(joined["Date"] >= d_min) & (joined["Date"] <= d_max)]
        if joined.empty:
            continue
        joined["Client"] = client_name
        parts.append(joined)
    if not parts:
        return None
    return pd.concat(parts, ignore_index=True)


def eda_for_df(df: pd.DataFrame, name: str, lines: list) -> None:
    """Append EDA for one DataFrame to lines."""
    lines.append("")
    lines.append("=" * 80)
    lines.append(f"  {name}")
    lines.append("=" * 80)
    lines.append("")
    lines.append(f"  Shape: {df.shape[0]:,} rows × {df.shape[1]} columns")
    lines.append("")
    lines.append("  Columns and dtypes:")
    for i, col in enumerate(df.columns, 1):
        dtype = df[col].dtype
        non_null = df[col].notna().sum()
        nulls = df[col].isna().sum()
        uniq = df[col].nunique()
        lines.append(f"    {i:3d}. {col!r}  dtype={dtype}  non_null={non_null:,}  nulls={nulls:,}  unique={uniq:,}")
    lines.append("")
    lines.append("  Null counts per column:")
    for col in df.columns:
        n = df[col].isna().sum()
        if n > 0:
            lines.append(f"    {col!r}: {n:,}")
    lines.append("")
    # Sample values for object columns
    obj_cols = [c for c in df.columns if df[c].dtype == object or df[c].dtype.name == "string"]
    if obj_cols:
        lines.append("  Sample values (first 3 non-null) for object columns:")
        for col in obj_cols[:20]:  # limit to first 20
            sample = df[col].dropna().head(3).astype(str).tolist()
            lines.append(f"    {col!r}: {sample}")
        if len(obj_cols) > 20:
            lines.append(f"    ... and {len(obj_cols) - 20} more object columns")
    lines.append("")
    # Numeric summary for numeric columns
    num_cols = df.select_dtypes(include=["number"]).columns.tolist()
    if num_cols:
        lines.append("  Numeric columns — min / max / mean (where applicable):")
        for col in num_cols[:25]:
            s = pd.to_numeric(df[col], errors="coerce")
            valid = s.dropna()
            if len(valid) > 0:
                lines.append(f"    {col!r}: min={valid.min():.4g}  max={valid.max():.4g}  mean={valid.mean():.4g}")
        if len(num_cols) > 25:
            lines.append(f"    ... and {len(num_cols) - 25} more numeric columns")
    lines.append("")


def _get_significant_change_descriptions_from_ols(significant_ols: Optional[list]) -> set:
    """Extract change description levels with at least one significant OLS coefficient (p < 0.05)."""
    out = set()
    if not significant_ols:
        return out
    prefix = "[T."
    for _outcome, _f_p, sig_coefs in significant_ols:
        for name, _coef, p in sig_coefs:
            if p >= SIG_P or prefix not in str(name):
                continue
            idx = str(name).find(prefix)
            ch_desc = name[idx + len(prefix) :].rstrip("]")
            if ch_desc and ch_desc != "No change":
                out.add(ch_desc)
    return out


def _run_changelog_stats_for_html(merged: pd.DataFrame, date_min, date_max):
    """Run same stats as EDA script (no log/txt), return dicts for significant-only HTML. Returns None if agg invalid."""
    if _build_change_revenue_agg is None:
        return None
    agg = _build_change_revenue_agg(merged)
    if agg is None or agg.empty:
        return None
    outcome_cols = [c for c in OUTCOME_COLS if c in agg.columns]
    if not outcome_cols:
        return None
    d_min = pd.Timestamp(date_min).normalize() if date_min is not None else None
    d_max = pd.Timestamp(date_max).normalize() if date_max is not None else None
    if d_min is not None and d_max is not None:
        agg = agg[(agg["Date"] >= d_min) & (agg["Date"] <= d_max)].copy()
        if agg.empty:
            return None
        agg["time_days"] = (agg["Date"] - agg["Date"].min()).dt.days
    ols_time_var = "Change_DateTime" if "Change_DateTime" in agg.columns else "time_days"
    same_day_results = {}
    try:
        from scipy import stats as scipy_stats
        scipy_available = True
    except ImportError:
        scipy_available = False
    for col in outcome_cols:
        y_no = agg.loc[~agg["has_change"], col].dropna()
        y_yes = agg.loc[agg["has_change"], col].dropna()
        if not y_no.empty and not y_yes.empty and scipy_available:
            t_stat, t_p = scipy_stats.ttest_ind(y_yes, y_no)
            pooled = ((y_no.var() * (len(y_no) - 1) + y_yes.var() * (len(y_yes) - 1)) / (len(y_no) + len(y_yes) - 2)) ** 0.5
            d = (y_yes.mean() - y_no.mean()) / pooled if pooled > 0 else 0.0
            same_day_results[col] = {
                "direction": "higher" if y_yes.mean() > y_no.mean() else "lower",
                "p": float(t_p), "mean_yes": y_yes.mean(), "mean_no": y_no.mean(),
                "n_yes": len(y_yes), "n_no": len(y_no),
                "diff": y_yes.mean() - y_no.mean(),
                "pct_change": (y_yes.mean() - y_no.mean()) / y_no.mean() * 100 if y_no.mean() != 0 else None,
                "cohens_d": d, "importance": "High" if d >= 0.8 else ("Medium" if d >= 0.5 else "Low") if t_p < SIG_P else "Not significant",
            }
        elif not y_no.empty and not y_yes.empty:
            same_day_results[col] = {
                "direction": "higher" if y_yes.mean() > y_no.mean() else "lower",
                "p": 1.0, "mean_yes": y_yes.mean(), "mean_no": y_no.mean(),
                "n_yes": len(y_yes), "n_no": len(y_no), "diff": y_yes.mean() - y_no.mean(),
                "pct_change": (y_yes.mean() - y_no.mean()) / y_no.mean() * 100 if y_no.mean() != 0 else None,
                "cohens_d": 0.0, "importance": "Not significant",
            }
        else:
            same_day_results[col] = None
    significant_ols = []
    try:
        from statsmodels.formula.api import ols
        for col in outcome_cols:
            formula = f"Q('{col}') ~ C(Change_Description, Treatment(reference='No change')) + {ols_time_var}"
            try:
                model = ols(formula, data=agg).fit()
                f_p = getattr(model, "f_pvalue", 1.0)
                if f_p < SIG_P:
                    sig_coefs = [(n, model.params.get(n, 0), model.pvalues.get(n, 1)) for n in model.pvalues.index if model.pvalues.get(n, 1) < SIG_P and n != "Intercept"]
                    significant_ols.append((col, f_p, sig_coefs))
            except Exception:
                pass
    except ImportError:
        pass
    change_days_df = agg[agg["has_change"]].copy()
    before_after_results = {}
    bfa = None
    if not change_days_df.empty:
        rows = []
        for _, row in change_days_df.iterrows():
            T = pd.Timestamp(row["Date"]).normalize() if hasattr(row["Date"], "normalize") else row["Date"]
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
                rec[f"{c}_diff"] = (mean_a - mean_b) if (mean_b is not None and mean_a is not None) else None
                rec[f"{c}_pct"] = (mean_a - mean_b) / mean_b * 100 if mean_b and mean_b != 0 else None
            rec["n_days_before"] = len(before_df)
            rec["n_days_after"] = len(after_df)
            rows.append(rec)
        if rows:
            bfa = pd.DataFrame(rows)
            if scipy_available:
                for col in outcome_cols:
                    diff_col = f"{col}_diff"
                    if diff_col not in bfa.columns or bfa[diff_col].isna().all():
                        continue
                    diffs = bfa[diff_col].dropna()
                    if len(diffs) < 2:
                        continue
                    t_stat, p_val = scipy_stats.ttest_1samp(diffs, 0)
                    bc, ac = f"{col}_before", f"{col}_after"
                    mean_before = bfa[bc].mean() if bc in bfa.columns else None
                    mean_after = bfa[ac].mean() if ac in bfa.columns else None
                    pct_bfa = (mean_after - mean_before) / mean_before * 100 if mean_before and mean_before != 0 else None
                    before_after_results[col] = {
                        "direction": "higher" if diffs.mean() > 0 else "lower",
                        "p": float(p_val), "mean_diff": diffs.mean(), "n": len(diffs),
                        "mean_before": mean_before, "mean_after": mean_after, "pct_change": pct_bfa,
                        "importance": "High" if p_val < 0.01 else "Medium" if p_val < SIG_P else "Not significant",
                    }
    return (agg, outcome_cols, same_day_results, before_after_results, significant_ols, bfa, ols_time_var)


def write_html_report_significant_only(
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
    """Write HTML report with only statistically significant findings (tables and bar charts)."""
    html_path = Path(html_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    def _num(v: Any):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        try:
            x = round(float(v), 4)
            return None if pd.isna(x) else x
        except (TypeError, ValueError):
            return None

    def _num_chart(v: Any):
        """Coerce to float for Chart.js; use 0 if missing so bars render."""
        n = _num(v)
        return 0.0 if n is None else n

    sig_changes = _get_significant_change_descriptions_from_ols(significant_ols)
    same_day_labels = [c for c in outcome_cols if same_day_results.get(c) and same_day_results[c]["p"] < SIG_P]
    same_day_no = [_num_chart(same_day_results[c]["mean_no"]) for c in same_day_labels]
    same_day_yes = [_num_chart(same_day_results[c]["mean_yes"]) for c in same_day_labels]
    bfa_sig_outcomes = [c for c in outcome_cols if before_after_results.get(c) and before_after_results[c]["p"] < SIG_P]
    bfa_before = []
    bfa_after = []
    if bfa is not None and not bfa.empty:
        for c in bfa_sig_outcomes:
            bc, ac = f"{c}_before", f"{c}_after"
            bfa_before.append(_num_chart(bfa[bc].mean()) if bc in bfa.columns else 0.0)
            bfa_after.append(_num_chart(bfa[ac].mean()) if ac in bfa.columns else 0.0)
    reliability_rows = []
    significant_findings_list = []
    for col in outcome_cols:
        sd = same_day_results.get(col)
        bf = before_after_results.get(col)
        if not (sd and sd["p"] < SIG_P) and not (bf and bf["p"] < SIG_P):
            continue
        sd_dir = sd["direction"] if sd else "—"
        sd_p = f"{sd['p']:.3f}" if sd else "—"
        bf_dir = bf["direction"] if bf else "—"
        bf_p = f"{bf['p']:.3f}" if bf else "—"
        agree = "Yes" if (sd and bf and sd["direction"] == bf["direction"]) else ("No" if (sd and bf) else "—")
        reliability_rows.append({"outcome": col, "sd_dir": sd_dir, "sd_p": sd_p, "bf_dir": bf_dir, "bf_p": bf_p, "agree": agree})
        if sd and sd["p"] < SIG_P:
            significant_findings_list.append(f"Same-day: {col} — {sd_dir} (p={sd['p']:.3f})")
        if bf and bf["p"] < SIG_P:
            significant_findings_list.append(f"Before/After: {col} — {bf_dir} (p={bf['p']:.3f})")
    same_day_by_change = []
    for ch_type in sorted(agg["Change_Description"].dropna().unique(), key=str):
        if ch_type == "No change" or ch_type not in sig_changes:
            continue
        sub = agg[agg["Change_Description"] == ch_type]
        means = {col: _num(sub[col].mean()) if col in sub.columns else None for col in outcome_cols}
        same_day_by_change.append({"change_type": str(ch_type), "n_days": len(sub), "means": means})
    bfa_by_change = []
    if bfa is not None and not bfa.empty and "Change_Description" in bfa.columns:
        for ch_type in sorted(bfa["Change_Description"].dropna().unique(), key=str):
            if ch_type == "No change" or ch_type not in sig_changes:
                continue
            sub = bfa[bfa["Change_Description"] == ch_type]
            diffs = {col: _num(sub[f"{col}_diff"].mean()) if f"{col}_diff" in sub.columns else None for col in outcome_cols}
            bfa_by_change.append({"change_type": str(ch_type), "n_days": len(sub), "diffs": diffs})
    impact_rows = []
    for col in outcome_cols:
        sd = same_day_results.get(col)
        bf = before_after_results.get(col)
        if not (sd and sd["p"] < SIG_P) and not (bf and bf["p"] < SIG_P):
            continue
        sd_impact = f"diff={sd.get('diff', 0):.4g}, p={sd['p']:.3f}" if sd else "—"
        sd_imp = sd.get("importance", "—") if sd else "—"
        bfa_impact = f"diff={bf.get('mean_diff', 0):.4g}, p={bf['p']:.3f}" if bf else "—"
        bfa_imp = bf.get("importance", "—") if bf else "—"
        impact_rows.append({"outcome": col, "sd_impact": sd_impact, "sd_importance": sd_imp, "bfa_impact": bfa_impact, "bfa_importance": bfa_imp})
    n_outcome_cols = len(outcome_cols)
    if significant_ols:
        change_factor_summary = f"<strong>Yes.</strong> Change_Description significant for: {', '.join(c for c, _, _ in significant_ols)}."
    else:
        change_factor_summary = "<strong>No.</strong> Change_Description not a significant factor for any outcome."
    sig_html = "<ul>\n" + "\n".join(f"        <li>{html_module.escape(s)}</li>" for s in significant_findings_list) + "\n    </ul>" if significant_findings_list else "    <p>No significant findings at p &lt; 0.05.</p>"
    impact_table_html = ""
    if not impact_rows:
        impact_table_html = "        <tr><td colspan=\"5\">No outcomes with p &lt; 0.05.</td></tr>\n"
    for r in impact_rows:
        impact_table_html += f"        <tr><td>{html_module.escape(r['outcome'])}</td><td>{html_module.escape(r['sd_impact'])}</td><td>{r['sd_importance']}</td><td>{html_module.escape(r['bfa_impact'])}</td><td>{r['bfa_importance']}</td></tr>\n"
    rel_table = ""
    if not reliability_rows:
        rel_table = "        <tr><td colspan=\"6\">No outcomes with p &lt; 0.05.</td></tr>\n"
    for r in reliability_rows:
        ac = "agree-yes" if r["agree"] == "Yes" else ("agree-no" if r["agree"] == "No" else "")
        rel_table += f"        <tr><td>{html_module.escape(r['outcome'])}</td><td>{r['sd_dir']}</td><td>{r['sd_p']}</td><td>{r['bf_dir']}</td><td>{r['bf_p']}</td><td class=\"{ac}\">{r['agree']}</td></tr>\n"
    n_days = len(agg)
    n_change = int(agg["has_change"].sum()) if "has_change" in agg.columns else 0
    # Ensure chart arrays are plain Python floats for JSON (Chart.js needs numbers)
    same_day_no_json = [float(x) for x in same_day_no]
    same_day_yes_json = [float(x) for x in same_day_yes]
    bfa_before_json = [float(x) for x in bfa_before]
    bfa_after_json = [float(x) for x in bfa_after]
    data_json = json.dumps({
        "same_day_labels": same_day_labels,
        "same_day_no": same_day_no_json,
        "same_day_yes": same_day_yes_json,
        "bfa_sig_labels": bfa_sig_outcomes,
        "bfa_before": bfa_before_json,
        "bfa_after": bfa_after_json,
    })
    sd_table_rows = ""
    if not same_day_by_change:
        sd_table_rows = f"        <tr><td colspan=\"{2 + n_outcome_cols}\">No change types with significant OLS coefficients.</td></tr>\n"
    for row in same_day_by_change:
        safe_type = html_module.escape(row["change_type"][:80] + ("…" if len(row["change_type"]) > 80 else ""))
        sd_table_rows += f"        <tr><td title=\"{html_module.escape(row['change_type'])}\">{safe_type}</td><td>{row['n_days']}</td>"
        for col in outcome_cols:
            v = row["means"].get(col)
            sd_table_rows += f"<td>{v if v is not None else '—'}</td>"
        sd_table_rows += "</tr>\n"
    bfa_table_rows = ""
    if not bfa_by_change:
        bfa_table_rows = f"        <tr><td colspan=\"{2 + n_outcome_cols}\">No change types with significant OLS coefficients.</td></tr>\n"
    for row in bfa_by_change:
        safe_type = html_module.escape(row["change_type"][:80] + ("…" if len(row["change_type"]) > 80 else ""))
        bfa_table_rows += f"        <tr><td title=\"{html_module.escape(row['change_type'])}\">{safe_type}</td><td>{row['n_days']}</td>"
        for col in outcome_cols:
            v = row["diffs"].get(col)
            bfa_table_rows += f"<td>{v if v is not None else '—'}</td>"
        bfa_table_rows += "</tr>\n"
    outcome_headers = "".join(f"<th>{html_module.escape(c)}</th>" for c in outcome_cols)
    outcome_headers_delta = "".join(f"<th>{html_module.escape(c)} Δ</th>" for c in outcome_cols)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Change vs Outcomes (significant only) — {client_name}</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #f5f6f8; color: #1a1a1a; }}
    body {{ max-width: 960px; margin: 0 auto; padding: 1.5rem; }}
    h1 {{ font-size: 1.5rem; border-bottom: 2px solid #2563eb; padding-bottom: 0.5rem; }}
    h2 {{ font-size: 1.2rem; margin-top: 1.8rem; color: #1e40af; }}
    .card {{ background: #fff; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,.08); padding: 1rem 1.25rem; margin-bottom: 1rem; }}
    .overview span {{ font-weight: 600; color: #374151; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
    th, td {{ border: 1px solid #e5e7eb; padding: 0.5rem 0.75rem; text-align: left; }}
    th {{ background: #f3f4f6; font-weight: 600; }}
    .chart-wrap {{ margin: 1rem 0; position: relative; height: 280px; }}
    .p-note {{ font-size: 0.85rem; color: #6b7280; margin-top: 0.25rem; }}
    .agree-yes {{ color: #059669; font-weight: 600; }} .agree-no {{ color: #dc2626; }}
  </style>
</head>
<body>
  <h1>Change vs Outcomes — {client_name} (significant only, p &lt; 0.05)</h1>
  <div class="card">
    <h2>Overview</h2>
    <p><strong>Period:</strong> {period_str}</p>
    <dl class="overview">
      <div><dt><span>Client-days</span></dt><dd>{n_days}</dd></div>
      <div><dt><span>Days with change</span></dt><dd>{n_change}</dd></div>
    </dl>
  </div>
  <div class="card"><h2>Significant findings only (p &lt; 0.05)</h2>{sig_html}</div>
  <div class="card"><h2>Are change types important?</h2><p>{change_factor_summary}</p></div>
  <div class="card">
    <h2>Impact and importance (significant only)</h2>
    <table><thead><tr><th>Outcome</th><th>Same-day impact</th><th>Same-day importance</th><th>Before/after impact</th><th>Before/after importance</th></tr></thead><tbody>
{impact_table_html}      </tbody></table>
  </div>
  <div class="card">
    <h2>Part 1: Same-day (significant only)</h2>
    <div class="chart-wrap"><canvas id="chartSameday"></canvas></div>
    <p id="samedayPlaceholder" class="p-note" style="display:none;">No same-day significant outcomes.</p>
    <p id="samedayNote" class="p-note">Blue = no change, green = change.</p>
  </div>
  <div class="card">
    <h2>Part 2: Before/After (significant only)</h2>
    <div class="chart-wrap"><canvas id="chartBfa"></canvas></div>
    <p id="bfaPlaceholder" class="p-note" style="display:none;">No before/after significant outcomes.</p>
    <p id="bfaNote" class="p-note">Before (orange) vs after (teal).</p>
  </div>
  <div class="card">
    <h2>Reliability (significant only)</h2>
    <table><thead><tr><th>Outcome</th><th>Same-day</th><th>Same-day p</th><th>Before/After</th><th>B/A p</th><th>Agreement</th></tr></thead><tbody>{rel_table}      </tbody></table>
  </div>
  <div class="card">
    <h2>Effect by change type (significant change types only)</h2>
    <h3>Same-day mean by change type</h3>
    <table><thead><tr><th>Change type</th><th>n days</th>{outcome_headers}</tr></thead><tbody>{sd_table_rows}      </tbody></table>
    <h3>Before/After mean difference by change type</h3>
    <table><thead><tr><th>Change type</th><th>n days</th>{outcome_headers_delta}</tr></thead><tbody>{bfa_table_rows}      </tbody></table>
  </div>
  <script>
    (function() {{
      const DATA = """ + data_json + """;
      const sdLabels = Array.isArray(DATA.same_day_labels) ? DATA.same_day_labels : [];
      const sdNo = Array.isArray(DATA.same_day_no) ? DATA.same_day_no.map(Number) : [];
      const sdYes = Array.isArray(DATA.same_day_yes) ? DATA.same_day_yes.map(Number) : [];
      const bfaSigLabels = Array.isArray(DATA.bfa_sig_labels) ? DATA.bfa_sig_labels : [];
      const bfaBefore = Array.isArray(DATA.bfa_before) ? DATA.bfa_before.map(Number) : [];
      const bfaAfter = Array.isArray(DATA.bfa_after) ? DATA.bfa_after.map(Number) : [];

      function initCharts() {{
        if (sdLabels.length > 0 && typeof Chart !== 'undefined') {{
          document.getElementById('samedayPlaceholder').style.display = 'none';
          document.getElementById('samedayNote').style.display = 'block';
          new Chart(document.getElementById('chartSameday'), {{
            type: 'bar',
            data: {{ labels: sdLabels, datasets: [
              {{ label: 'No change (mean)', data: sdNo, backgroundColor: 'rgba(59, 130, 246, 0.8)' }},
              {{ label: 'Change (mean)', data: sdYes, backgroundColor: 'rgba(34, 197, 94, 0.8)' }}
            ] }},
            options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top' }} }}, scales: {{ x: {{ ticks: {{ maxRotation: 45 }} }}, y: {{ beginAtZero: true }} }} }}
          }});
        }} else {{
          document.getElementById('samedayPlaceholder').style.display = 'block';
          document.getElementById('samedayNote').style.display = 'none';
        }}

        const hasBfa = bfaSigLabels.length > 0 && bfaBefore.length === bfaSigLabels.length && bfaAfter.length === bfaSigLabels.length && typeof Chart !== 'undefined';
        if (hasBfa) {{
          document.getElementById('bfaPlaceholder').style.display = 'none';
          document.getElementById('bfaNote').style.display = 'block';
          new Chart(document.getElementById('chartBfa'), {{
            type: 'bar',
            data: {{ labels: bfaSigLabels, datasets: [
              {{ label: '7 days before (mean)', data: bfaBefore, backgroundColor: 'rgba(249, 115, 22, 0.8)' }},
              {{ label: '7 days after (mean)', data: bfaAfter, backgroundColor: 'rgba(20, 184, 166, 0.8)' }}
            ] }},
            options: {{ responsive: true, maintainAspectRatio: false, plugins: {{ legend: {{ position: 'top' }} }}, scales: {{ x: {{ ticks: {{ maxRotation: 45 }} }}, y: {{ beginAtZero: true }} }} }}
          }});
        }} else {{
          document.getElementById('bfaPlaceholder').style.display = 'block';
          document.getElementById('bfaNote').style.display = 'none';
        }}
      }}
      if (document.readyState === 'loading') {{
        document.addEventListener('DOMContentLoaded', initCharts);
      }} else {{
        initCharts();
      }}
    }})();
  </script>
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")


# ============================================================================
# MULTIVARIATE IMPACT ANALYSIS
# ============================================================================

def build_multivariate_features(merged_df: pd.DataFrame, client_name: str) -> pd.DataFrame:
    """
    Aggregate a product-level merged DataFrame to (client, date) level and
    engineer a rich feature matrix for multivariate modelling.

    Returns a DataFrame where each row is one calendar day.
    """
    df = merged_df.copy()

    # Ensure Date is datetime normalised to midnight
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    df = df.dropna(subset=["Date"])

    # ── numeric coercions ────────────────────────────────────────────────────
    for col in ["Clicks", "Impressions", "Cost (USD)", "Conversions",
                "Conversion Value (USD)", "Revenue (USD)"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
            # Drop astronomically wrong impressions (data artefact seen in EDA)
            if col == "Impressions":
                df.loc[df[col] > 1e12, col] = float("nan")

    if "price.value" in df.columns:
        df["price.value"] = pd.to_numeric(df["price.value"], errors="coerce")
    if "Margin_Pct_Product" in df.columns:
        df["Margin_Pct_Product"] = pd.to_numeric(df["Margin_Pct_Product"], errors="coerce")

    # ── aggregate to (client, date) ──────────────────────────────────────────
    agg: dict = {
        "Revenue (USD)": "sum",
        "Cost (USD)": "sum",
        "Conversions": "sum",
        "Conversion Value (USD)": "sum",
    }
    if "Clicks" in df.columns:
        agg["Clicks"] = "sum"
    if "Impressions" in df.columns:
        agg["Impressions"] = "sum"
    if "price.value" in df.columns:
        agg["price.value"] = "mean"
    if "Margin_Pct_Product" in df.columns:
        agg["Margin_Pct_Product"] = "mean"

    # Change fields come in from the merge; aggregate separately
    change_cols = [c for c in ["Change_Count", "Change_DateTime",
                                "Change Description", "Operation"]
                   if c in df.columns]

    # Per-day change summary (only from rows that have a change)
    has_change_col = "Change Description" in df.columns
    if has_change_col:
        chg_rows = df[df["Change Description"].notna()].copy()
        chg_per_day = (
            chg_rows.groupby("Date")
            .agg(
                has_change=("Change Description", lambda x: 1),
                change_count=("Change Description", "count"),
                n_create=("Operation", lambda x: (x == "CREATE").sum()),
                n_update=("Operation", lambda x: (x == "UPDATE").sum()),
                n_remove=("Operation", lambda x: (x == "REMOVE").sum()),
            )
            .reset_index()
        )
        # Change type category flags (budget / bid / asset / keyword / campaign)
        def _flag(series, keyword):
            return series.str.contains(keyword, case=False, na=False).sum()
        chg_type = (
            chg_rows.groupby("Date")["Change Description"]
            .apply(lambda s: pd.Series({
                "budget_changes": _flag(s, "budget"),
                "bid_changes": _flag(s, "bid"),
                "asset_changes": _flag(s, "asset"),
                "keyword_changes": _flag(s, "keyword"),
                "campaign_changes": _flag(s, "campaign"),
            }))
            .reset_index()
        )
    else:
        chg_per_day = None
        chg_type = None

    # Core aggregate
    core = df.groupby("Date").agg(**{k: (k, v) for k, v in agg.items()}).reset_index()

    # Merge change info
    if chg_per_day is not None:
        core = core.merge(chg_per_day, on="Date", how="left")
        core["has_change"] = core["has_change"].fillna(0).astype(int)
        for c in ["change_count", "n_create", "n_update", "n_remove"]:
            if c in core.columns:
                core[c] = core[c].fillna(0)
    else:
        core["has_change"] = 0
        core["change_count"] = 0
        core["n_create"] = 0
        core["n_update"] = 0
        core["n_remove"] = 0

    if chg_type is not None:
        core = core.merge(chg_type, on="Date", how="left")
        for c in ["budget_changes", "bid_changes", "asset_changes",
                  "keyword_changes", "campaign_changes"]:
            if c in core.columns:
                core[c] = core[c].fillna(0)

    # ── derived / ratio features ─────────────────────────────────────────────
    clicks = core.get("Clicks", pd.Series(0, index=core.index))
    impr = core.get("Impressions", pd.Series(float("nan"), index=core.index))
    cost = core["Cost (USD)"]
    conv = core["Conversions"]
    conv_val = core["Conversion Value (USD)"]

    core["ctr"] = (clicks / impr.replace(0, float("nan"))).fillna(0.0)
    core["cpc"] = (cost / clicks.replace(0, float("nan"))).fillna(0.0)
    core["conv_rate"] = (conv / clicks.replace(0, float("nan"))).fillna(0.0)
    core["roas"] = (conv_val / cost.replace(0, float("nan"))).fillna(0.0)
    core["aov"] = (conv_val / conv.replace(0, float("nan"))).fillna(0.0)

    # ── time features ────────────────────────────────────────────────────────
    core = core.sort_values("Date").reset_index(drop=True)
    min_date = core["Date"].min()
    core["days_since_start"] = (core["Date"] - min_date).dt.days
    core["day_of_week"] = core["Date"].dt.dayofweek          # 0=Mon … 6=Sun
    core["is_weekend"] = (core["day_of_week"] >= 5).astype(int)
    # Cyclical encoding of day-of-week so distance Mon↔Sun is small
    core["dow_sin"] = (2 * 3.14159 * core["day_of_week"] / 7).apply(__import__("math").sin)
    core["dow_cos"] = (2 * 3.14159 * core["day_of_week"] / 7).apply(__import__("math").cos)

    # ── lag features (1 day) ─────────────────────────────────────────────────
    for col in ["Conversion Value (USD)", "Revenue (USD)", "Cost (USD)",
                "Conversions", "roas"]:
        if col in core.columns:
            safe = col.replace(" ", "_").replace("(", "").replace(")", "").replace("/", "").lower()
            core[f"lag1_{safe}"] = core[col].shift(1)

    # Drop the first row which has NaN lags
    core = core.dropna(subset=["lag1_conversion_value_usd"]).reset_index(drop=True)

    return core


def run_multivariate_models(
    feat_df: pd.DataFrame,
    target_col: str = "Conversion Value (USD)",
    n_splits: int = 3,
) -> dict:
    """
    Fit Ridge, Lasso, and Random Forest on feat_df with TimeSeriesSplit CV.
    Returns a results dict with coefficients, feature importances, CV scores,
    and the partial coefficient / importance of has_change.
    """
    try:
        from sklearn.linear_model import Ridge, Lasso
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import TimeSeriesSplit, cross_val_score
        from sklearn.metrics import r2_score
        import numpy as np
    except ImportError:
        return {"error": "scikit-learn not installed — pip install scikit-learn"}

    # ── feature selection ────────────────────────────────────────────────────
    exclude = {"Date", target_col, "Client", "Website", "Change Description",
               "Operation", "User Email", "day_of_week"}
    # Keep only numeric columns that are complete enough (< 30 % NaN)
    candidates = [
        c for c in feat_df.columns
        if c not in exclude
        and pd.api.types.is_numeric_dtype(feat_df[c])
        and feat_df[c].isna().mean() < 0.30
    ]
    # Drop target if accidentally in candidates
    candidates = [c for c in candidates if c != target_col]

    if not candidates:
        return {"error": "No usable numeric features after filtering"}

    if target_col not in feat_df.columns:
        return {"error": f"Target column '{target_col}' not in DataFrame"}

    X_raw = feat_df[candidates].copy()
    y = feat_df[target_col].copy()

    # Fill any remaining NaNs with column median
    X_raw = X_raw.fillna(X_raw.median())

    # Drop infinite values
    X_raw = X_raw.replace([float("inf"), float("-inf")], float("nan"))
    X_raw = X_raw.fillna(X_raw.median())

    n = len(y)
    if n < 10:
        return {"error": f"Too few samples ({n}) for modelling — need at least 10 days"}

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_raw)

    tscv = TimeSeriesSplit(n_splits=min(n_splits, max(2, n // 5)))
    results: dict = {"features": candidates, "n_samples": n, "target": target_col}

    # ── Ridge ─────────────────────────────────────────────────────────────────
    ridge = Ridge(alpha=1.0)
    ridge_cv = cross_val_score(ridge, X_scaled, y, cv=tscv, scoring="r2")
    ridge.fit(X_scaled, y)
    ridge_coefs = dict(zip(candidates, ridge.coef_))
    results["ridge"] = {
        "cv_r2_mean": float(ridge_cv.mean()),
        "cv_r2_std": float(ridge_cv.std()),
        "coefs": {k: float(v) for k, v in sorted(ridge_coefs.items(), key=lambda x: abs(x[1]), reverse=True)},
        "has_change_coef": float(ridge_coefs.get("has_change", float("nan"))),
        "in_sample_r2": float(r2_score(y, ridge.predict(X_scaled))),
    }

    # ── Lasso ─────────────────────────────────────────────────────────────────
    lasso = Lasso(alpha=0.1, max_iter=5000)
    lasso_cv = cross_val_score(lasso, X_scaled, y, cv=tscv, scoring="r2")
    lasso.fit(X_scaled, y)
    lasso_coefs = dict(zip(candidates, lasso.coef_))
    nonzero_lasso = {k: v for k, v in lasso_coefs.items() if abs(v) > 1e-8}
    results["lasso"] = {
        "cv_r2_mean": float(lasso_cv.mean()),
        "cv_r2_std": float(lasso_cv.std()),
        "coefs": {k: float(v) for k, v in sorted(nonzero_lasso.items(), key=lambda x: abs(x[1]), reverse=True)},
        "n_nonzero": len(nonzero_lasso),
        "has_change_coef": float(lasso_coefs.get("has_change", float("nan"))),
        "in_sample_r2": float(r2_score(y, lasso.predict(X_scaled))),
    }

    # ── Random Forest ─────────────────────────────────────────────────────────
    rf = RandomForestRegressor(n_estimators=200, max_depth=5, random_state=42, n_jobs=-1)
    rf_cv = cross_val_score(rf, X_raw.values, y, cv=tscv, scoring="r2")
    rf.fit(X_raw.values, y)
    rf_importances = dict(zip(candidates, rf.feature_importances_))
    results["random_forest"] = {
        "cv_r2_mean": float(rf_cv.mean()),
        "cv_r2_std": float(rf_cv.std()),
        "importances": {k: float(v) for k, v in sorted(rf_importances.items(), key=lambda x: x[1], reverse=True)},
        "has_change_importance": float(rf_importances.get("has_change", float("nan"))),
        "in_sample_r2": float(r2_score(y, rf.predict(X_raw.values))),
    }

    # ── Best model recommendation ─────────────────────────────────────────────
    model_cv = {
        "Ridge": results["ridge"]["cv_r2_mean"],
        "Lasso": results["lasso"]["cv_r2_mean"],
        "Random Forest": results["random_forest"]["cv_r2_mean"],
    }
    best_model = max(model_cv, key=lambda k: model_cv[k] if model_cv[k] == model_cv[k] else -9999)
    results["best_model"] = best_model
    results["model_cv_r2"] = model_cv

    # ── has_change verdict ────────────────────────────────────────────────────
    hc_ridge = results["ridge"]["has_change_coef"]
    hc_lasso = results["lasso"]["has_change_coef"]
    hc_rf = results["random_forest"]["has_change_importance"]
    directions = []
    if hc_ridge == hc_ridge:   # not NaN
        directions.append("positive" if hc_ridge > 0 else "negative")
    if hc_lasso == hc_lasso and abs(hc_lasso) > 1e-8:
        directions.append("positive" if hc_lasso > 0 else "negative")
    positive_count = directions.count("positive")
    negative_count = directions.count("negative")
    if positive_count > negative_count:
        hc_direction = "positive"
    elif negative_count > positive_count:
        hc_direction = "negative"
    elif not directions:
        hc_direction = "unknown"
    else:
        hc_direction = "mixed"

    # RF rank of has_change
    rf_ranked = sorted(rf_importances.items(), key=lambda x: x[1], reverse=True)
    hc_rank = next((i + 1 for i, (k, _) in enumerate(rf_ranked) if k == "has_change"), None)
    total_features = len(candidates)
    results["has_change_summary"] = {
        "ridge_coef": hc_ridge,
        "lasso_coef": hc_lasso,
        "rf_importance": hc_rf,
        "rf_rank": hc_rank,
        "total_features": total_features,
        "direction": hc_direction,
    }

    return results


def write_multivariate_html_report(
    results_by_target: dict,
    client_name: str,
    period_str: str,
    html_path: "Path",
) -> None:
    """
    Write an HTML report comparing Ridge / Lasso / RF results across targets.
    Highlights the partial effect of has_change after controlling for all other features.
    """
    import json as _json

    html_path = Path(html_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)

    def _fmt(v, decimals=3):
        if v is None or (isinstance(v, float) and v != v):
            return "—"
        try:
            return f"{float(v):.{decimals}f}"
        except Exception:
            return str(v)

    def _r2_color(v):
        try:
            f = float(v)
            if f >= 0.6:
                return "#059669"   # green
            if f >= 0.3:
                return "#d97706"   # amber
            return "#dc2626"       # red
        except Exception:
            return "#6b7280"

    # Build per-target sections
    sections_html = ""
    for target, res in results_by_target.items():
        if "error" in res:
            sections_html += f'<div class="card"><h2>{html_module.escape(target)}</h2><p class="error">{html_module.escape(res["error"])}</p></div>\n'
            continue

        safe_target = target.replace(" ", "_").replace("(", "").replace(")", "").replace("/", "")
        hcs = res.get("has_change_summary", {})
        best = res.get("best_model", "—")
        model_cv = res.get("model_cv_r2", {})

        # Direction badge
        direction = hcs.get("direction", "unknown")
        dir_color = {"positive": "#059669", "negative": "#dc2626",
                     "mixed": "#d97706", "unknown": "#6b7280"}.get(direction, "#6b7280")
        dir_label = {"positive": "↑ Positive partial effect",
                     "negative": "↓ Negative partial effect",
                     "mixed": "⇄ Mixed across models",
                     "unknown": "? No signal"}.get(direction, direction)

        # Model comparison table
        model_rows = ""
        for mname, mkey in [("Ridge", "ridge"), ("Lasso", "lasso"), ("Random Forest", "random_forest")]:
            m = res.get(mkey, {})
            cv_mean = m.get("cv_r2_mean", float("nan"))
            cv_std = m.get("cv_r2_std", float("nan"))
            inr2 = m.get("in_sample_r2", float("nan"))
            if mkey in ("ridge", "lasso"):
                hc_val = f"{_fmt(m.get('has_change_coef'))} (coef)"
            else:
                hc_val = f"{_fmt(m.get('has_change_importance'))} (importance)"
            best_mark = " ★" if mname == best else ""
            model_rows += (
                f'<tr><td><strong>{html.escape(mname)}{best_mark}</strong></td>'
                f'<td style="color:{_r2_color(cv_mean)}">{_fmt(cv_mean)} ± {_fmt(cv_std)}</td>'
                f'<td>{_fmt(inr2)}</td>'
                f'<td>{hc_val}</td></tr>\n'
            )

        # Top features (from best model)
        best_key = {"Ridge": "ridge", "Lasso": "lasso", "Random Forest": "random_forest"}.get(best, "ridge")
        best_m = res.get(best_key, {})
        feat_dict = best_m.get("coefs", best_m.get("importances", {}))
        top_feats = list(feat_dict.items())[:12]

        feat_rows = ""
        for fname, fval in top_feats:
            highlight = ' style="background:#fef3c7;font-weight:600"' if fname == "has_change" else ""
            feat_rows += f'<tr{highlight}><td>{html.escape(str(fname))}</td><td>{_fmt(fval, 4)}</td></tr>\n'

        # Chart data for top features (bar chart)
        chart_labels = _json.dumps([f[0] for f in top_feats])
        chart_values = _json.dumps([float(f[1]) for f in top_feats])
        chart_colors = _json.dumps([
            "rgba(251,191,36,0.9)" if f[0] == "has_change" else "rgba(59,130,246,0.7)"
            for f in top_feats
        ])

        sections_html += f"""
<div class="card">
  <h2>Target: {html.escape(target)}</h2>
  <div class="badge-row">
    <span class="badge" style="background:{dir_color}">{dir_label}</span>
    <span class="badge" style="background:#4b5563">Best model: {html.escape(best)}</span>
    <span class="badge" style="background:#1e40af">n = {res.get('n_samples','?')} days</span>
  </div>
  <h3>Model comparison (CV = TimeSeriesSplit R²)</h3>
  <table>
    <thead><tr><th>Model</th><th>CV R² (mean ± std)</th><th>In-sample R²</th><th>has_change</th></tr></thead>
    <tbody>{model_rows}</tbody>
  </table>
  <p class="p-note">CV R² &lt; 0 means the model does worse than a mean baseline on held-out time windows.
  This is common with small samples (~30 days). Focus on the direction and rank of <em>has_change</em>.</p>
  <h3>Top features from best model ({html.escape(best)})</h3>
  <p class="p-note">
    has_change rank: <strong>{hcs.get('rf_rank','?')}/{hcs.get('total_features','?')}</strong> (Random Forest) &nbsp;|&nbsp;
    Ridge coef: <strong>{_fmt(hcs.get('ridge_coef'))}</strong> &nbsp;|&nbsp;
    Lasso coef: <strong>{_fmt(hcs.get('lasso_coef'))}</strong>
  </p>
  <div class="chart-wrap"><canvas id="chart_{safe_target}"></canvas></div>
  <table>
    <thead><tr><th>Feature</th><th>Value (coef / importance)</th></tr></thead>
    <tbody>{feat_rows}</tbody>
  </table>
  <script>
  (function(){{
    var labels={chart_labels};
    var vals={chart_values};
    var colors={chart_colors};
    function draw(){{
      if(typeof Chart==='undefined'){{setTimeout(draw,200);return;}}
      new Chart(document.getElementById('chart_{safe_target}'),{{
        type:'bar',
        data:{{labels:labels,datasets:[{{label:'Coefficient / Importance',data:vals,backgroundColor:colors}}]}},
        options:{{indexAxis:'y',responsive:true,maintainAspectRatio:false,
          plugins:{{legend:{{display:false}},tooltip:{{callbacks:{{label:function(c){{return c.parsed.x.toFixed(4);}}}}
          }}}},scales:{{x:{{beginAtZero:false}}}}}}
      }});
    }}
    if(document.readyState==='complete')draw();else window.addEventListener('load',draw);
  }})();
  </script>
</div>
"""

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Multivariate Impact — {html.escape(client_name)}</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
  <style>
    :root{{font-family:'Segoe UI',system-ui,sans-serif;background:#f5f6f8;color:#1a1a1a}}
    body{{max-width:1000px;margin:0 auto;padding:1.5rem}}
    h1{{font-size:1.5rem;border-bottom:2px solid #2563eb;padding-bottom:.5rem}}
    h2{{font-size:1.2rem;margin-top:1.8rem;color:#1e40af}}
    h3{{font-size:1rem;color:#374151;margin-top:1rem}}
    .card{{background:#fff;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.08);padding:1rem 1.25rem;margin-bottom:1rem}}
    table{{border-collapse:collapse;width:100%;font-size:.88rem}}
    th,td{{border:1px solid #e5e7eb;padding:.45rem .7rem;text-align:left}}
    th{{background:#f3f4f6;font-weight:600}}
    .chart-wrap{{margin:.75rem 0;position:relative;height:260px}}
    .p-note{{font-size:.82rem;color:#6b7280;margin:.25rem 0}}
    .badge-row{{display:flex;gap:.5rem;flex-wrap:wrap;margin:.5rem 0}}
    .badge{{padding:.25rem .75rem;border-radius:9999px;color:#fff;font-size:.8rem;font-weight:600}}
    .error{{color:#dc2626}}
  </style>
</head>
<body>
  <h1>Multivariate Impact Analysis — {html.escape(client_name)}</h1>
  <div class="card">
    <h2>Overview</h2>
    <p><strong>Period:</strong> {html.escape(period_str)}</p>
    <p>Models: Ridge · Lasso · Random Forest &nbsp;|&nbsp; Validation: TimeSeriesSplit CV</p>
    <p>Key question: <em>After controlling for all other features (spend, clicks, lags, time patterns…),
    does <strong>has_change</strong> still explain variance in the target metric?</em></p>
    <p class="p-note">Yellow highlighted rows = has_change feature. ★ = best CV model.</p>
  </div>
  {sections_html}
</body>
</html>"""

    html_path.write_text(full_html, encoding="utf-8")


def run_multivariate_for_client(
    merged_df: pd.DataFrame,
    client_name: str,
    date_min,
    date_max,
    output_dir: "Path",
) -> Optional[Path]:
    """
    Build features, run models, write HTML report for one client (or wholistic).
    Returns path to generated HTML or None on failure.
    """
    print(f"  [Multivariate] Building features for: {client_name}...")
    try:
        feat_df = build_multivariate_features(merged_df, client_name)
    except Exception as e:
        print(f"  [Multivariate] Feature engineering failed: {e}")
        return None

    if feat_df.empty or len(feat_df) < 10:
        print(f"  [Multivariate] Not enough rows ({len(feat_df)}) after feature engineering; skipping.")
        return None

    targets = ["Conversion Value (USD)", "Revenue (USD)"]
    results_by_target = {}
    for tgt in targets:
        if tgt not in feat_df.columns:
            continue
        print(f"  [Multivariate] Fitting models for target: {tgt}...")
        results_by_target[tgt] = run_multivariate_models(feat_df, target_col=tgt)

    if not results_by_target:
        print("  [Multivariate] No valid targets found.")
        return None

    period_str = (
        f"{pd.Timestamp(date_min).date()} to {pd.Timestamp(date_max).date()} "
        f"(n={len(feat_df)} days)"
    )
    safe = client_name.replace(" ", "_").replace("/", "_").strip()
    html_path = output_dir / f"{safe}_multivariate.html"
    print(f"  [Multivariate] Writing report: {html_path}")
    write_multivariate_html_report(results_by_target, client_name, period_str, html_path)
    print(f"  [Multivariate] Done → {html_path}")
    return html_path


def main():
    lines = []
    lines.append("Google Ads Change History — EDA Report")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Base directory: {BASE_DIR}")
    lines.append("")

    dfs = []
    for filename in FILES:
        path = BASE_DIR / filename
        if not path.exists():
            lines.append(f"  WARNING: File not found: {path}")
            lines.append("")
            continue
        try:
            df = load_csv(path)
            dfs.append((filename, df))
            eda_for_df(df, filename, lines)
        except Exception as e:
            lines.append(f"  ERROR loading {filename}: {e}")
            lines.append("")

    # Unite both CSVs: concat, sort by Date/Time, drop duplicates to cover full date range
    united_df = None
    if len(dfs) >= 1:
        all_dfs = [d[1] for d in dfs]
        combined = pd.concat(all_dfs, ignore_index=True)
        if "Date/Time" in combined.columns:
            combined["Date/Time"] = pd.to_datetime(combined["Date/Time"], errors="coerce")
            combined = combined.sort_values("Date/Time").reset_index(drop=True)
        # Dedupe: same event = same Date/Time + Website + Resource ID + Change Description
        dedup_cols = [c for c in ["Date/Time", "Website", "Resource ID", "Change Description"] if c in combined.columns]
        if dedup_cols:
            n_before = len(combined)
            combined = combined.drop_duplicates(subset=dedup_cols, keep="first").reset_index(drop=True)
            united_df = combined
            if "Date/Time" in united_df.columns:
                united_df = united_df.copy()
                united_df["Date"] = pd.to_datetime(united_df["Date/Time"], errors="coerce").dt.normalize()
            lines.append("")
            lines.append("=" * 80)
            lines.append("  UNITED (combined, sorted by Date/Time, deduped)")
            lines.append("=" * 80)
            lines.append("")
            lines.append(f"  Rows after concat: {n_before:,}  →  after dedup: {len(united_df):,}")
            lines.append("")
            eda_for_df(united_df, "United change log (full date range)", lines)
        else:
            united_df = combined
            if "Date/Time" in united_df.columns:
                united_df = united_df.copy()
                united_df["Date"] = pd.to_datetime(united_df["Date/Time"], errors="coerce").dt.normalize()
            lines.append("")
            lines.append("=" * 80)
            lines.append("  UNITED (combined, sorted by Date/Time)")
            lines.append("=" * 80)
            lines.append("")
            eda_for_df(united_df, "United change log (full date range)", lines)

    # Brief comparison if both files loaded
    if len(dfs) == 2:
        lines.append("")
        lines.append("=" * 80)
        lines.append("  Comparison (both files)")
        lines.append("=" * 80)
        lines.append("")
        n1, n2 = dfs[0][1].shape[0], dfs[1][1].shape[0]
        c1, c2 = set(dfs[0][1].columns), set(dfs[1][1].columns)
        common = c1 & c2
        only1 = c1 - c2
        only2 = c2 - c1
        lines.append(f"  Rows: {dfs[0][0]} = {n1:,}  |  {dfs[1][0]} = {n2:,}")
        if united_df is not None:
            lines.append(f"  United (deduped) rows: {len(united_df):,}")
        lines.append(f"  Columns in common: {len(common)}")
        if only1:
            lines.append(f"  Only in first file: {list(only1)[:15]}{'...' if len(only1) > 15 else ''}")
        if only2:
            lines.append(f"  Only in second file: {list(only2)[:15]}{'...' if len(only2) > 15 else ''}")
        lines.append("")

    # Merge united change log with saved COS joined data — menu to pick one client or all
    if united_df is not None and "Date" in united_df.columns and "Website" in united_df.columns:
        date_min = united_df["Date"].min()
        date_max = united_df["Date"].max()
        print("  Loading list of available clients (from saved COS results)...")
        clients = get_available_cos_clients()
        if not clients:
            lines.append("")
            lines.append("=" * 80)
            lines.append("  MERGED (skipped: no saved COS data)")
            lines.append("=" * 80)
            lines.append("")
            lines.append("  No saved_cos_results pkl files found.")
            lines.append("  Run the COS analyzer for at least one client to enable merge.")
            lines.append("")
        else:
            # ── Analysis mode selection ──────────────────────────────────────
            print("")
            print("  ┌─────────────────────────────────────────────────────────┐")
            print("  │  SELECT ANALYSIS MODE                                   │")
            print("  │                                                         │")
            print("  │  1. Standard  — EDA + same-day t-test + before/after   │")
            print("  │  2. Multivariate — Ridge / Lasso / RF with CV          │")
            print("  │  3. Both      — run standard first, then multivariate  │")
            print("  └─────────────────────────────────────────────────────────┘")
            print("")
            try:
                mode_choice = input("  Analysis mode [1/2/3, default=1]: ").strip()
            except EOFError:
                mode_choice = "1"
            if mode_choice == "":
                mode_choice = "1"
            run_standard = mode_choice in ("1", "3")
            run_multivariate = mode_choice in ("2", "3")
            if not run_standard and not run_multivariate:
                run_standard = True   # fallback

            print("")
            print("  Available clients / websites for merge:")
            for i, c in enumerate(clients, 1):
                print(f"    {i}. {c}")
            print(f"    0. All (merge each client separately → one EDA section + one stats/HTML report per client)")
            print(f"    W. Wholistic (merge each client, then reunite into one dataset → single wholistic stats/HTML report only)")
            print("")
            try:
                choice = input("  Select client (number), 0 for all, or W for wholistic: ").strip()
            except EOFError:
                choice = "0"
            merge_all = choice == "0" or choice.lower() == "all"
            merge_wholistic = choice.upper() == "W" or choice.lower() == "wholistic"
            try:
                if not merge_wholistic and choice.isdigit() and int(choice) == len(clients) + 1:
                    merge_wholistic = True
            except ValueError:
                pass
            selected_client = None
            if not merge_all and not merge_wholistic:
                try:
                    idx = int(choice)
                    if 1 <= idx <= len(clients):
                        selected_client = clients[idx - 1]
                except ValueError:
                    pass
                if selected_client is None:
                    merge_all = True
                    print("  Invalid choice; merging all clients separately.")
            if merge_wholistic:
                # Merge each client one by one, then concat into one wholistic dataset
                print("  Aggregating change log by Website and Date...")
                change_log_agg = aggregate_change_log_by_website_date(united_df)
                lines.append("")
                lines.append("=" * 80)
                lines.append("  MERGED — Wholistic (each client merged, then reunited)")
                lines.append("=" * 80)
                lines.append("")
                merged_parts = []
                for client in clients:
                    print(f"  Loading COS data for: {client}...")
                    cos_one = load_cos_joined_for_client(client, date_min, date_max)
                    if cos_one is None or cos_one.empty:
                        print(f"    No data for {client} in date range; skipping.")
                        continue
                    print(f"  Merging for: {client}...")
                    merged_one = cos_one.merge(
                        change_log_agg,
                        left_on=MERGE_LEFT_KEYS,
                        right_on=MERGE_RIGHT_KEYS,
                        how="left",
                        suffixes=("", "_changelog"),
                    )
                    to_drop = [c for c in merged_one.columns if c.endswith("_changelog")]
                    if to_drop:
                        merged_one = merged_one.drop(columns=to_drop)
                    merged_parts.append(merged_one)
                if merged_parts:
                    merged_wholistic_df = pd.concat(merged_parts, ignore_index=True)
                    lines.append(f"  Clients merged: {len(merged_parts)}  |  Total merged rows: {len(merged_wholistic_df):,}")
                    lines.append("")
                    eda_for_df(merged_wholistic_df, "Merged — Wholistic (all clients reunited)", lines)
                    STATS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                    if run_standard and run_change_revenue_analysis is not None:
                        stats_path = STATS_OUTPUT_DIR / "All_Clients_Wholistic_stats_results.txt"
                        html_path = stats_path.with_suffix(".html")
                        print("  Running standard statistical analysis (wholistic)...")
                        run_change_revenue_analysis(
                            merged_wholistic_df,
                            save_path=stats_path,
                            change_log_date_range=(date_min, date_max),
                            client_name="All_Clients_Wholistic",
                            html_path=None,
                        )
                        res = _run_changelog_stats_for_html(merged_wholistic_df, date_min, date_max)
                        if res is not None:
                            agg, outcome_cols, same_day_results, before_after_results, significant_ols, bfa, ols_time_var = res
                            period_str_s = f"{pd.Timestamp(date_min).date()} to {pd.Timestamp(date_max).date()} (n={len(agg)} client-days)"
                            write_html_report_significant_only(agg, outcome_cols, same_day_results, before_after_results, bfa, "All_Clients_Wholistic", period_str_s, html_path, significant_ols=significant_ols, ols_time_var=ols_time_var)
                            print(f"  HTML report (significant only) saved: {html_path}")
                    if run_multivariate:
                        run_multivariate_for_client(merged_wholistic_df, "All_Clients_Wholistic", date_min, date_max, STATS_OUTPUT_DIR)
                else:
                    lines.append("  No COS data in date range for any client; wholistic merge empty.")
                    lines.append("")
            elif merge_all:
                # One merged dataset per client, each with its own EDA section
                print("  Aggregating change log by Website and Date...")
                change_log_agg = aggregate_change_log_by_website_date(united_df)
                lines.append("")
                lines.append("=" * 80)
                lines.append("  MERGED (per client: COS joined × united change log, on Client=Website & Date)")
                lines.append("=" * 80)
                lines.append("")
                for client in clients:
                    print(f"  Loading COS data for: {client}...")
                    cos_one = load_cos_joined_for_client(client, date_min, date_max)
                    if cos_one is None or cos_one.empty:
                        print(f"    No data for {client} in date range; skipping.")
                        lines.append(f"  [{client}] No COS data in date range; skipped.")
                        lines.append("")
                        continue
                    print(f"  Merging for: {client}...")
                    merged_one = cos_one.merge(
                        change_log_agg,
                        left_on=MERGE_LEFT_KEYS,
                        right_on=MERGE_RIGHT_KEYS,
                        how="left",
                        suffixes=("", "_changelog"),
                    )
                    to_drop = [c for c in merged_one.columns if c.endswith("_changelog")]
                    if to_drop:
                        merged_one = merged_one.drop(columns=to_drop)
                    lines.append(f"  --- Client: {client} ---")
                    lines.append(f"  COS rows: {len(cos_one):,}  |  Merged rows: {len(merged_one):,}")
                    lines.append("")
                    eda_for_df(merged_one, f"Merged — Client: {client}", lines)
                    STATS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                    safe = client.replace(" ", "_").replace("/", "_").strip()
                    if run_standard and run_change_revenue_analysis is not None:
                        stats_path = STATS_OUTPUT_DIR / f"{safe}_stats_results.txt"
                        html_path = stats_path.with_suffix(".html")
                        print(f"  Running standard statistical analysis for: {client}...")
                        run_change_revenue_analysis(
                            merged_one,
                            save_path=stats_path,
                            change_log_date_range=(date_min, date_max),
                            client_name=client,
                            html_path=None,
                        )
                        res = _run_changelog_stats_for_html(merged_one, date_min, date_max)
                        if res is not None:
                            agg, outcome_cols, same_day_results, before_after_results, significant_ols, bfa, ols_time_var = res
                            period_str_s = f"{pd.Timestamp(date_min).date()} to {pd.Timestamp(date_max).date()} (n={len(agg)} client-days)"
                            write_html_report_significant_only(agg, outcome_cols, same_day_results, before_after_results, bfa, client, period_str_s, html_path, significant_ols=significant_ols, ols_time_var=ols_time_var)
                            print(f"  HTML report (significant only) saved: {html_path}")
                    if run_multivariate:
                        run_multivariate_for_client(merged_one, client, date_min, date_max, STATS_OUTPUT_DIR)
            else:
                # Single client
                print(f"  Aggregating change log by Website and Date...")
                change_log_agg = aggregate_change_log_by_website_date(united_df)
                print(f"  Loading COS data for: {selected_client}...")
                cos_joined = load_cos_joined_for_client(selected_client, date_min, date_max)
                if cos_joined is None or cos_joined.empty:
                    lines.append("")
                    lines.append("=" * 80)
                    lines.append("  MERGED (skipped: no COS data for selected client)")
                    lines.append("=" * 80)
                    lines.append("")
                    lines.append(f"  No COS data for '{selected_client}' in change log date range.")
                    lines.append("")
                else:
                    print("  Merging...")
                    merged_df = cos_joined.merge(
                        change_log_agg,
                        left_on=MERGE_LEFT_KEYS,
                        right_on=MERGE_RIGHT_KEYS,
                        how="left",
                        suffixes=("", "_changelog"),
                    )
                    to_drop = [c for c in merged_df.columns if c.endswith("_changelog")]
                    if to_drop:
                        merged_df = merged_df.drop(columns=to_drop)
                    lines.append("")
                    lines.append("=" * 80)
                    lines.append(f"  MERGED — Client: {selected_client} (COS joined × united change log)")
                    lines.append("=" * 80)
                    lines.append("")
                    lines.append(f"  COS joined rows: {len(cos_joined):,}  |  Change log agg rows: {len(change_log_agg):,}  |  Merged rows: {len(merged_df):,}")
                    lines.append("")
                    eda_for_df(merged_df, f"Merged dataset — Client: {selected_client}", lines)
                    STATS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                    safe = selected_client.replace(" ", "_").replace("/", "_").strip()
                    if run_standard and run_change_revenue_analysis is not None:
                        stats_path = STATS_OUTPUT_DIR / f"{safe}_stats_results.txt"
                        html_path = stats_path.with_suffix(".html")
                        print("  Running standard statistical analysis...")
                        run_change_revenue_analysis(
                            merged_df,
                            save_path=stats_path,
                            change_log_date_range=(date_min, date_max),
                            client_name=selected_client,
                            html_path=None,
                        )
                        res = _run_changelog_stats_for_html(merged_df, date_min, date_max)
                        if res is not None:
                            agg, outcome_cols, same_day_results, before_after_results, significant_ols, bfa, ols_time_var = res
                            period_str_s = f"{pd.Timestamp(date_min).date()} to {pd.Timestamp(date_max).date()} (n={len(agg)} client-days)"
                            write_html_report_significant_only(agg, outcome_cols, same_day_results, before_after_results, bfa, selected_client, period_str_s, html_path, significant_ols=significant_ols, ols_time_var=ols_time_var)
                            print(f"  HTML report (significant only) saved: {html_path}")
                    if run_multivariate:
                        run_multivariate_for_client(merged_df, selected_client, date_min, date_max, STATS_OUTPUT_DIR)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Save united CSV if we built it
    if united_df is not None:
        united_path = OUTPUT_DIR / f"google_ads_change_history_united_{timestamp}.csv"
        united_df.to_csv(united_path, index=False, encoding="utf-8")
        print(f"  United CSV saved: {united_path}")
    out_path = OUTPUT_DIR / f"changelogs_EDA_{timestamp}.txt"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  EDA report saved: {out_path}")
    return out_path


if __name__ == "__main__":
    main()
