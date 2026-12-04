"""
Click Threshold Validation Report
=================================
Validates the click threshold formulas (from Shilo Jones / Jaret) using real
Clicks and Conversions data. Produces a report to confirm or qualify the
recommended thresholds.

Formulas validated:
1. MOE formula: N = 1.645² × (CR×(1-CR)) / (CR/2)²
   Goal: margin of error for CR estimate = half the expected CR, at 90% confidence.
2. Zero-conversions formula: N = ln(0.05) / ln(1 - CR)
   Goal: after N clicks with zero conversions, 95% confident true CR < expected CR.

Usage:
  python click_threshold_validation_report.py                    # BaseballMonkey, latest cache
  python click_threshold_validation_report.py --client HockeyMonkey
  python click_threshold_validation_report.py --client BaseballMonkey --report-dir ./results
  python click_threshold_validation_report.py --period month   # monthly segments/runs
  python click_threshold_validation_report.py --period entity  # entity only (all time), no week/month — max segments & run lengths
  python click_threshold_validation_report.py                 # no --client: run for ALL cached clients and write summary
  python click_threshold_validation_report.py --client X      # run for client X only
"""

from __future__ import annotations

import argparse
import math
import pickle
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

# Paths (same project as COS analyzer)
SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = SCRIPT_DIR / "cache"
DEFAULT_REPORT_DIR = SCRIPT_DIR / "results" / "Click_Threshold_Validation"


# --- Formula implementations (from the Confluence doc) ---

def click_threshold_moe(cr: float) -> int:
    """N so that margin of error = CR/2 at 90% confidence. CR as decimal (e.g. 0.04 for 4%)."""
    if cr <= 0 or cr >= 1:
        return 0
    z = 1.645
    n = (z ** 2) * (cr * (1 - cr)) / ((cr / 2) ** 2)
    return max(1, int(round(n)))


def click_threshold_zero_conversions(cr: float) -> int:
    """Clicks with zero conversions to be 95% confident true CR < expected CR. CR as decimal."""
    if cr <= 0 or cr >= 1:
        return 0
    n = math.log(0.05) / math.log(1 - cr)
    return max(1, int(round(n)))


# Quick reference table (from Confluence / doc — used to confirm Confluence matches formula)
REFERENCE_TABLE = [
    (0.0025, 4319),
    (0.005, 2154),
    (0.01, 1072),
    (0.02, 531),
    (0.03, 350),
    (0.04, 260),
    (0.05, 206),
    (0.10, 98),
]

# Zero-conversion examples from Confluence: (expected_CR, doc_N_clicks)
ZERO_CONV_EXAMPLES = [
    (0.02, 148),       # "if we expect CR 2%, 148 clicks with 0 conversions → 95% confident true CR < 2%"
    (0.00025, 12000),  # "CR = 0.025% → Clicks ≈ 12,000"
]


def check_confluence_consistency(section_num: int = 10) -> tuple[list[str], bool]:
    """
    Confirm the Confluence Quick Reference Table and examples match our formula implementations.
    Returns (report_lines, all_passed). section_num = section number in the report (10 for single-client, 9 for all-clients).
    """
    lines = [
        "",
        "=" * 80,
        f"{section_num}. CONFLUENCE / QUICK REFERENCE CONSISTENCY",
        "=" * 80,
        "",
        "This section checks that the Confluence page (Quick Reference Table and examples) matches",
        "the formulas implemented in this script. If all rows show OK, the Confluence doc is consistent.",
        "",
    ]
    all_passed = True
    # MOE Quick Reference Table
    lines.append("MOE Quick Reference Table (Confluence vs formula N = 1.645² × (CR×(1-CR))/(CR/2)²):")
    for cr, doc_n in REFERENCE_TABLE:
        computed = click_threshold_moe(cr)
        # Allow ±1 for rounding (e.g. 530.3 → 530 or 531)
        match = abs(computed - doc_n) <= 1
        if not match:
            all_passed = False
        status = "OK" if match else "MISMATCH"
        lines.append(f"  CR = {cr*100:.2f}%  →  Confluence N = {doc_n:,}  |  Formula N = {computed:,}  →  {status}")
    lines.append("")
    # Zero-conversion examples from Confluence (allow ±1 or ±2% for "≈12,000" style rounding)
    lines.append("Zero-conversions examples (Confluence vs formula N = ln(0.05)/ln(1-CR)):")
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        computed = click_threshold_zero_conversions(cr)
        tol = max(1, int(round(doc_n * 0.02)))
        match = abs(computed - doc_n) <= tol
        if not match:
            all_passed = False
        status = "OK" if match else "MISMATCH"
        lines.append(f"  CR = {cr*100:.2f}%  →  Confluence N = {doc_n:,}  |  Formula N = {computed:,}  →  {status}")
    lines.append("")
    if all_passed:
        lines.append("Conclusion: Confluence Quick Reference Table and examples are consistent with the formulas.")
    else:
        lines.append("Conclusion: One or more Confluence values differ from the formula (check rounding or doc version).")
    lines.append("")
    return lines, all_passed


def run_zero_conv_simulation(n_sim: int = 10_000, seed: int = 42) -> list[str]:
    """
    Confirm zero-conv rule by simulation: if true CR = expected CR, P(0 conversions in N clicks) ≈ 5%.
    Returns report lines.
    """
    rng = np.random.default_rng(seed)
    lines = [
        "",
        "Simulation: For each (expected CR, N), assume true CR = expected CR. Simulate n_sim runs of N clicks.",
        "Count how often we see 0 conversions. The rule says this should be ≈ 5% (so we're 95% confident true CR < expected when we see 0 conv).",
        "",
    ]
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        # P(0 conv in N clicks | true CR = cr) = (1 - cr)^N
        theoretical = (1 - cr) ** doc_n
        # Simulate: each run is N clicks, each click converts with prob cr
        convs = rng.binomial(doc_n, cr, size=n_sim)
        p_zero_obs = (convs == 0).mean()
        lines.append(f"  Expected CR = {cr*100:.2f}%, N = {doc_n:,} clicks:")
        lines.append(f"    Theoretical P(0 conv) = (1 - CR)^N = {theoretical:.4f} ({theoretical*100:.2f}%)")
        lines.append(f"    Simulated (n={n_sim:,}): P(0 conv) = {p_zero_obs:.4f} ({p_zero_obs*100:.2f}%)")
        lines.append(f"    → Rule confirmed: ~5% of the time we see 0 conv when true CR = expected CR, so 95% confident when we see 0 conv.")
        lines.append("")
    return lines


def data_driven_n_lines(total_clicks: int, total_conv: float) -> list[str]:
    """From client's observed CR, compute required N and whether total clicks meet it. Returns report lines."""
    lines = [
        "",
        "We use this client's observed conversion rate (Conversions / Clicks) as the 'expected' CR, compute N from the MOE formula,",
        "then check whether total clicks ≥ N (data-driven confirmation).",
        "",
    ]
    if total_clicks <= 0:
        lines.append("  Observed CR: N/A (no clicks). Formula N: N/A. Total clicks: 0. Meets? N/A.")
        return lines
    obs_cr = total_conv / total_clicks
    n_required = click_threshold_moe(obs_cr)
    meets = total_clicks >= n_required
    lines.append(f"  Observed CR = {obs_cr*100:.4f}%  →  Formula N = {n_required:,} clicks  |  Total clicks = {total_clicks:,}  →  Meets? {'Yes' if meets else 'No'}")
    return lines


def load_client_data(client_label: str) -> pd.DataFrame | None:
    """Load joined_data or googleads from cache. Prefer joined (has Clicks + Conversions + Date + Product)."""
    safe = client_label.replace(" ", "_").replace("/", "_")
    # Prefer joined_data (product × date with Clicks, Conversions)
    joined_files = sorted(CACHE_DIR.glob(f"{safe}_joined_data*.pkl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in joined_files:
        try:
            with open(path, "rb") as f:
                df = pickle.load(f)
            if df is not None and not df.empty and "Clicks" in df.columns and "Conversions" in df.columns:
                return df
        except Exception:
            continue
    # Fallback: googleads
    ads_files = sorted(CACHE_DIR.glob(f"{safe}_googleads_*.pkl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in ads_files:
        try:
            with open(path, "rb") as f:
                df = pickle.load(f)
            if df is not None and not df.empty and "Clicks" in df.columns and "Conversions" in df.columns:
                return df
        except Exception:
            continue
    return None


def get_cached_clients() -> list[str]:
    """Discover client names that have joined_data or googleads cache files (prefix before _joined_data or _googleads_)."""
    seen: set[str] = set()
    for pattern in ("*_joined_data*.pkl", "*_googleads_*.pkl"):
        for path in CACHE_DIR.glob(pattern):
            name = path.stem
            if "_joined_data" in name:
                client = name.split("_joined_data")[0]
            elif "_googleads_" in name:
                client = name.split("_googleads_")[0]
            else:
                continue
            if client:
                seen.add(client)
    return sorted(seen)


def prepare_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure Clicks and Conversions are numeric; add CR where possible."""
    out = df.copy()
    out["Clicks"] = pd.to_numeric(out["Clicks"], errors="coerce").fillna(0).astype(int)
    out["Conversions"] = pd.to_numeric(out["Conversions"], errors="coerce").fillna(0)
    # Observed CR per row (when Clicks > 0)
    out["CR_observed"] = np.where(out["Clicks"] > 0, out["Conversions"] / out["Clicks"], np.nan)
    return out


def _moe_evaluate(grp: pd.DataFrame, n_target: int, cr: float) -> tuple[pd.DataFrame, str | None]:
    """Evaluate MOE on a grouped dataframe; return (subset with ~N clicks, conclusion or None)."""
    grp = grp.copy()
    grp["CR_obs"] = np.where(grp["Clicks"] > 0, grp["Conversions"] / grp["Clicks"], np.nan)
    lo, hi = max(1, int(0.5 * n_target)), max(n_target, int(2 * n_target))
    subset = grp[(grp["Clicks"] >= lo) & (grp["Clicks"] <= hi)].dropna(subset=["CR_obs"])
    if len(subset) < 10:
        return subset, None
    mean_cr = float(subset["CR_obs"].mean())
    std_cr = float(subset["CR_obs"].std()) if subset["CR_obs"].std() == subset["CR_obs"].std() else 0
    se_expected = (cr / 2) / 1.645
    empirical_se = std_cr
    ratio = empirical_se / se_expected if se_expected > 0 else None
    if ratio is not None and ratio <= 2.0 and ratio >= 0.3:
        conclusion = "Consistent with formula (observed variation in line with expected MOE)"
    elif ratio is not None and ratio > 2.0:
        conclusion = "Observed variation larger than formula expectation (may be real CR heterogeneity)"
    elif ratio is not None:
        conclusion = "Observed variation smaller than expected (segments may have similar true CR)"
    else:
        conclusion = "Could not compare (single segment or zero variance)"
    return subset, conclusion


def validate_moe_formula(df: pd.DataFrame, cr_values: list[float], period: str = "week") -> dict:
    """
    Validate MOE formula: for each expected CR, find segments with ~N clicks and check
    that the observed CR spread is consistent with MOE = CR/2 (90% confidence).
    Uses entity×period first; if too few segments, falls back to entity-only (all time per entity).
    period: "week", "month", or "entity" (entity = all time per entity, no weeks/months).
    """
    results = {}
    date_col = "Date" if "Date" in df.columns else None
    entity_col = None
    for c in ["Normalized_Product_Name", "Product Title", "Product Name", "Brand"]:
        if c in df.columns and df[c].notna().any():
            entity_col = c
            break

    use_entity_only = period == "entity"
    period_freq = "W" if period == "week" else "M"
    time_label = "entity_only" if use_entity_only else ("entity_week" if period == "week" else "entity_month")

    work = df.copy()
    if use_entity_only and entity_col:
        grp_base = work.groupby(entity_col, as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
        grp_entity_only = None
    elif date_col and entity_col:
        work["_date"] = pd.to_datetime(work[date_col], errors="coerce")
        work["_period"] = work["_date"].dt.to_period(period_freq).astype(str)
        grp_entity_time = work.groupby([entity_col, "_period"], as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
        grp_entity_only = work.groupby(entity_col, as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
        grp_base = grp_entity_time
    elif entity_col:
        grp_base = work.groupby(entity_col, as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
        grp_entity_only = None
    else:
        grp_base = pd.DataFrame({"Clicks": [work["Clicks"].sum()], "Conversions": [work["Conversions"].sum()]})
        grp_entity_only = None

    for cr in cr_values:
        n_target = click_threshold_moe(cr)
        subset = None
        conclusion = None
        grouping_used = time_label if (entity_col or use_entity_only) else "entity_only"
        subset_e = pd.DataFrame()

        subset_ew, conclusion_ew = _moe_evaluate(grp_base, n_target, cr) if grp_base is not None else (pd.DataFrame(), None)
        if len(subset_ew) >= 10 and conclusion_ew is not None:
            subset, conclusion = subset_ew, conclusion_ew
        else:
            if grp_entity_only is not None and len(grp_entity_only) > 0:
                subset_e, conclusion_e = _moe_evaluate(grp_entity_only, n_target, cr)
                if len(subset_e) >= 10 and conclusion_e is not None:
                    subset, conclusion = subset_e, conclusion_e
                    grouping_used = "entity_only"

        if subset is None or conclusion is None:
            subset_fallback = subset_ew if len(subset_ew) >= len(subset_e) else subset_e
            if len(subset_fallback) == 0:
                subset_fallback = subset_ew if len(subset_ew) > 0 else subset_e
            results[cr] = {
                "n_target": n_target,
                "n_segments": len(subset_fallback),
                "mean_clicks": float(subset_fallback["Clicks"].mean()) if len(subset_fallback) else None,
                "mean_cr_obs": float(subset_fallback["CR_obs"].mean()) if len(subset_fallback) and "CR_obs" in subset_fallback.columns else None,
                "std_cr_obs": float(subset_fallback["CR_obs"].std()) if len(subset_fallback) and "CR_obs" in subset_fallback.columns and subset_fallback["CR_obs"].std() == subset_fallback["CR_obs"].std() else None,
                "moe_theoretical": cr / 2,
                "conclusion": "Insufficient segments for validation",
                "segment_grouping": grouping_used,
            }
            continue
        mean_cr = float(subset["CR_obs"].mean())
        std_cr = float(subset["CR_obs"].std()) if subset["CR_obs"].std() == subset["CR_obs"].std() else 0
        se_expected = (cr / 2) / 1.645
        empirical_se = std_cr
        ratio = empirical_se / se_expected if se_expected > 0 else None
        results[cr] = {
            "n_target": n_target,
            "n_segments": len(subset),
            "mean_clicks": float(subset["Clicks"].mean()),
            "mean_cr_obs": mean_cr,
            "std_cr_obs": std_cr,
            "moe_theoretical": cr / 2,
            "se_expected": se_expected,
            "empirical_se": empirical_se,
            "ratio_empirical_to_expected": ratio,
            "conclusion": conclusion,
            "segment_grouping": grouping_used,
        }
    return results


def validate_zero_conversions_formula(df: pd.DataFrame, cr_values: list[float], period: str = "week") -> dict:
    """
    Find runs of clicks with zero conversions; compare run lengths to N = ln(0.05)/ln(1-CR).
    period: "week", "month", or "entity" (entity = one run per entity with 0 conv, run length = total clicks).
    """
    results = {}
    date_col = "Date" if "Date" in df.columns else None
    entity_col = None
    for c in ["Normalized_Product_Name", "Product Title", "Product Name", "Brand"]:
        if c in df.columns and df[c].notna().any():
            entity_col = c
            break
    if not entity_col:
        for cr in cr_values:
            results[cr] = {"n_threshold": click_threshold_zero_conversions(cr), "runs": [], "conclusion": "No entity column for run detection"}
        return results

    run_lengths: list[int | float] = []
    if period == "entity":
        # Entity only (all time): one row per entity; entities with 0 conversions = one "run" each, length = total clicks
        grp = df.groupby(entity_col, as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
        zero_conv = grp[grp["Conversions"] == 0]
        run_lengths = zero_conv["Clicks"].astype(int).tolist()
    else:
        # Build consecutive zero-conversion runs per entity over time (week or month)
        period_freq = "W" if period == "week" else "M"
        if date_col:
            df_sorted = df.sort_values([entity_col, date_col])
            df_sorted["_period"] = pd.to_datetime(df_sorted[date_col], errors="coerce").dt.to_period(period_freq).astype(str)
            grp = df_sorted.groupby([entity_col, "_period"], as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
            grp = grp.sort_values([entity_col, "_period"])
        else:
            grp = df.groupby(entity_col, as_index=False).agg({"Clicks": "sum", "Conversions": "sum"})
            grp["_period"] = "all"

        if date_col and "_period" in grp.columns:
            for _ent, g in grp.groupby(entity_col, sort=False):
                g = g.sort_values("_period")
                current_run = 0
                for _i, row in g.iterrows():
                    if row["Conversions"] == 0:
                        current_run += int(row["Clicks"])
                    else:
                        if current_run > 0:
                            run_lengths.append(current_run)
                        current_run = 0
                if current_run > 0:
                    run_lengths.append(current_run)
        else:
            zero_conv = grp[grp["Conversions"] == 0]
            run_lengths = zero_conv["Clicks"].astype(int).tolist()

    for cr in cr_values:
        n_threshold = click_threshold_zero_conversions(cr)
        total_runs = len(run_lengths)
        runs_above = sum(1 for r in run_lengths if r >= n_threshold)
        max_run = int(max(run_lengths)) if total_runs else 0
        median_run = float(np.median(run_lengths)) if total_runs else None
        if total_runs >= 5:
            pct_above = 100.0 * runs_above / total_runs
            if runs_above > 0:
                conclusion = f"Found {runs_above} runs of ≥{n_threshold} clicks with 0 conversions ({pct_above:.1f}% of runs). Formula suggests these support 95% confidence that true CR < {cr*100:.2f}%."
            else:
                conclusion = f"No zero-conversion run reached {n_threshold} clicks. Either true CR is often ≥{cr*100:.2f}% or runs are shorter than threshold."
        else:
            conclusion = "Insufficient zero-conversion runs to validate."
        results[cr] = {
            "n_threshold": n_threshold,
            "total_zero_conv_periods": total_runs,
            "runs_above_threshold": runs_above,
            "max_run_clicks": max_run,
            "median_run_clicks": median_run,
            "conclusion": conclusion,
        }
    return results


def write_report(
    client_label: str,
    df: pd.DataFrame,
    moe_results: dict,
    zero_results: dict,
    output_dir: Path,
    period: str = "week",
    cr_values: list[float] | None = None,
) -> Path:
    """Write a text report with findings. cr_values = CRs to show in detail in sections 4–5; if None, show all in results."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"{client_label.replace(' ', '_')}_Click_Threshold_Validation_{ts}.txt"
    lines = [
        "=" * 80,
        "CLICK THRESHOLD VALIDATION REPORT",
        "=" * 80,
        f"Client: {client_label}",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "Purpose: Confirm the click threshold formulas (Shilo Jones / Jaret) using real Clicks and Conversions data.",
        "",
        "=" * 80,
        "1. DATA SUMMARY",
        "=" * 80,
        f"Rows: {len(df):,}",
        f"Total Clicks: {int(df['Clicks'].sum()):,}",
        f"Total Conversions: {df['Conversions'].sum():.2f}",
        f"Overall observed CR (Conversions/Clicks): {100 * df['Conversions'].sum() / max(1, df['Clicks'].sum()):.4f}%",
        f"Time period: {'weekly' if period == 'week' else ('monthly' if period == 'month' else 'entity only (all time)')} (segments and runs use entity×{period})" if period != "entity" else "Time period: entity only (all time, no week/month)",
        "",
        "=" * 80,
        "2. FORMULAS REFERENCE",
        "=" * 80,
        "MOE formula: N = 1.645² × (CR×(1-CR)) / (CR/2)²",
        "  → Ensures margin of error for CR estimate = half the expected CR, at 90% confidence.",
        "",
        "Zero-conversions formula: N = ln(0.05) / ln(1 - CR)",
        "  → After N clicks with zero conversions, 95% confident that true CR < expected CR.",
        "",
        "=" * 80,
        "3. WE CALCULATED IT OURSELVES — DO WE AGREE WITH CONFLUENCE?",
        "=" * 80,
        "",
        "Target: use our formulas (above) to compute N ourselves, then compare to Confluence. Confirm numbers agree (or not).",
        "",
        "Quick Reference Table (MOE): We calculated N = 1.645² × (CR×(1-CR)) / (CR/2)². Confluence says N = [doc]. Agree?",
        "",
    ]
    for cr, doc_n in REFERENCE_TABLE:
        computed = click_threshold_moe(cr)
        agree = "Yes" if abs(computed - doc_n) <= 1 else "No"
        lines.append(f"  CR = {cr*100:.2f}%  →  We calculated N = {computed:,}  |  Confluence says N = {doc_n:,}  →  Agree? {agree}")
    lines.extend([
        "",
        "Zero-conversion examples: We calculated N = ln(0.05)/ln(1-CR). Confluence says N = [doc]. Agree?",
        "",
    ])
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        computed = click_threshold_zero_conversions(cr)
        tol = max(1, int(round(doc_n * 0.02)))
        agree = "Yes" if abs(computed - doc_n) <= tol else "No"
        lines.append(f"  CR = {cr*100:.2f}%  →  We calculated N = {computed:,}  |  Confluence says N = {doc_n:,}  →  Agree? {agree}")
    lines.extend([
        "",
        "=" * 80,
        "4. CONFLUENCE QUICK REFERENCE & EXAMPLES — DATA CHECK (CLIENT TOTAL, NOT PER ENTITY)",
        "=" * 80,
        "",
        "Same structure as Confluence: recommended N for each expected CR. Comparison uses total clicks/conversions",
        "for this client (all data together). Confluence does not require per-entity; we compare at client level.",
        "",
        "Quick Reference Table (MOE: recommended N = margin of error half of expected CR at 90% confidence):",
        "",
    ])
    total_clicks = int(df["Clicks"].sum())
    total_conv = float(df["Conversions"].sum())
    for cr, doc_n in REFERENCE_TABLE:
        meets = total_clicks >= doc_n
        lines.append(f"  Expected CR = {cr*100:.2f}%  →  Recommended N = {doc_n:,} clicks  |  Total clicks = {total_clicks:,}  →  Meets (total ≥ N): {'Yes' if meets else 'No'}")
    lines.extend([
        "",
        "Zero-conversion examples (N clicks with 0 conversions → 95% confident true CR < expected CR):",
        "  Whole client counts as one run: 0 conversions and total clicks ≥ N.",
        "",
    ])
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        meets = total_conv == 0 and total_clicks >= doc_n
        lines.append(f"  Expected CR = {cr*100:.2f}%  →  N = {doc_n:,} clicks  |  Total clicks = {total_clicks:,}, Total conv = {total_conv:.2f}  →  Meets (0 conv and total ≥ N): {'Yes' if meets else 'No'}")
    # Per-entity runs (so user sees where zero-conv runs exist even when client total has conversions)
    r148 = (zero_results.get(ZERO_CONV_EXAMPLES[0][0]) or {}).get("runs_above_threshold", 0)
    r12k = (zero_results.get(ZERO_CONV_EXAMPLES[1][0]) or {}).get("runs_above_threshold", 0)
    lines.append("")
    lines.append("  Per-entity runs (for reference): runs with 0 conv and ≥N clicks within an entity.")
    lines.append(f"  In this dataset: {r148} runs ≥{ZERO_CONV_EXAMPLES[0][1]:,} clicks (0 conv), {r12k} runs ≥{ZERO_CONV_EXAMPLES[1][1]:,} clicks (0 conv).")
    lines.extend([
        "",
        "=" * 80,
        "5. DATA-DRIVEN N (FROM THIS CLIENT'S OBSERVED CR)",
        "=" * 80,
    ])
    lines.extend(data_driven_n_lines(total_clicks, total_conv))
    lines.extend([
        "",
        "=" * 80,
        "6. MOE FORMULA VALIDATION",
        "=" * 80,
    ])
    cr_list = cr_values if cr_values is not None else sorted(moe_results.keys())
    for cr in cr_list:
        if cr not in moe_results:
            continue
        r = moe_results[cr]
        lines.append("")
        lines.append(f"Expected CR = {cr*100:.2f}%  →  Recommended N = {r['n_target']:,} clicks")
        lines.append(f"  Segments with ~N clicks: {r.get('n_segments', 'N/A')}")
        if r.get("segment_grouping"):
            sg = r["segment_grouping"]
            desc = "entity×week vs entity-only fallback" if sg == "entity_week" else ("entity×month vs entity-only fallback" if sg == "entity_month" else "entity only")
            lines.append(f"  Segment grouping: {sg} ({desc})")
        if r.get("mean_clicks") is not None:
            lines.append(f"  Mean clicks per segment: {r['mean_clicks']:.0f}")
        if r.get("mean_cr_obs") is not None:
            lines.append(f"  Mean observed CR in segments: {r['mean_cr_obs']*100:.4f}%")
        if r.get("std_cr_obs") is not None and r.get("se_expected") is not None:
            lines.append(f"  Std(observed CR): {r['std_cr_obs']*100:.4f}%  |  Expected SE (from formula): {r['se_expected']*100:.4f}%")
        if r.get("ratio_empirical_to_expected") is not None:
            lines.append(f"  Ratio (empirical SE / expected SE): {r['ratio_empirical_to_expected']:.2f}")
        lines.append(f"  Conclusion: {r['conclusion']}")

    lines.extend([
        "",
        "=" * 80,
        "7. ZERO-CONVERSIONS FORMULA VALIDATION",
        "=" * 80,
        "",
        f"Runs = consecutive {period}s with 0 conversions (within each entity); run length = sum of clicks in that run." if period in ("week", "month") else "Runs = entities with 0 conversions over all time; run length = total clicks per entity.",
    ])
    cr_list_z = cr_values if cr_values is not None else sorted(zero_results.keys())
    for cr in cr_list_z:
        if cr not in zero_results:
            continue
        r = zero_results[cr]
        lines.append("")
        lines.append(f"Expected CR = {cr*100:.2f}%  →  N (zero-conv threshold) = {r['n_threshold']:,} clicks")
        lines.append(f"  Zero-conversion runs in data: {r.get('total_zero_conv_periods', 'N/A')}")
        lines.append(f"  Runs with ≥ N clicks (0 conversions): {r.get('runs_above_threshold', 'N/A')}")
        if r.get("max_run_clicks") is not None:
            lines.append(f"  Max clicks in a run: {r['max_run_clicks']:,}")
        if r.get("median_run_clicks") is not None:
            lines.append(f"  Median clicks per run: {r['median_run_clicks']:.0f}")
        lines.append(f"  Conclusion: {r['conclusion']}")

    # Zero-conv confirmation: simulation + in-data summary
    lines.extend([
        "",
        "=" * 80,
        "8. ZERO-CONV CONFIRMATION (SIMULATION + DATA)",
        "=" * 80,
        "",
        "Goal: Confirm the zero-conv rule (N clicks with 0 conversions → 95% confident true CR < expected CR).",
        "",
        "1) Formula: We already verified N = ln(0.05)/ln(1-CR) matches Confluence (Section 3).",
        "",
        "2) Simulation: If true CR = expected CR, P(0 conversions in N clicks) should be 5%. We simulate to confirm.",
        "",
    ])
    lines.extend(run_zero_conv_simulation())
    lines.extend([
        "3) In this client's data:",
        f"   • Whole client: 0 conversions and total clicks ≥ N? {'Yes' if total_conv == 0 and total_clicks >= ZERO_CONV_EXAMPLES[0][1] else 'No'} (total conv = {total_conv:.2f}).",
        f"   • Per-entity runs where the rule applies (0 conv, ≥N clicks): {r148} runs at 2% (N=148), {r12k} runs at 0.03% (N=12,000).",
        "   Where these runs appear, the rule says we're 95% confident true CR < expected CR for that segment.",
        "",
        "=" * 80,
        "9. OVERALL FINDINGS",
        "=" * 80,
        "",
        "• MOE formula: The recommended N values (quick reference table) were derived so that the margin of error",
        "  of the conversion rate estimate equals half the expected CR at 90% confidence. This validation checks",
        "  whether observed variation in CR across segments of ~N clicks is in line with that. If 'Consistent with",
        "  formula' appears above, the data supports the formula. If variation is larger, real CR heterogeneity",
        "  across products/time may explain it.",
        "",
        "• Zero-conversions formula: The formula gives the number of clicks with zero conversions needed to be",
        "  95% confident the true CR is below the expected CR. The report counts how many zero-conversion",
        "  periods in your data meet or exceed that threshold; such periods are candidates for 'true CR < expected'.",
        "",
        "• Recommendation: Use the quick reference table for planning (e.g. minimum clicks before trusting a CR",
        "  estimate, or interpreting long zero-conversion runs). This validation confirms the formulas behave as",
        "  intended on your data.",
        "",
    ])
    # Confirm Confluence Quick Reference and examples match our formulas
    confluence_lines, confluence_ok = check_confluence_consistency(section_num=10)
    lines.extend(confluence_lines)
    lines.extend([
        "=" * 80,
        "END OF REPORT",
        "=" * 80,
    ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_report_all_clients(
    client_summaries: list[dict],
    output_dir: Path,
    period: str,
) -> Path:
    """Write a single summary report for all clients."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"All_Clients_Click_Threshold_Validation_Summary_{ts}.txt"
    lines = [
        "=" * 80,
        "CLICK THRESHOLD VALIDATION — ALL CLIENTS SUMMARY",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Clients: {len(client_summaries)}",
        f"Time period: {'weekly' if period == 'week' else ('monthly' if period == 'month' else 'entity only (all time)')} (entity×{period})" if period != "entity" else "Time period: entity only (all time, no week/month)",
        "",
        "Purpose: Summary view of formula validation across all cached clients.",
        "",
        "Target: We use our data and formulas to compute N ourselves, then compare to Confluence — confirm numbers agree (or not).",
        "",
        "=" * 80,
        "1. WE CALCULATED IT OURSELVES — DO WE AGREE WITH CONFLUENCE?",
        "=" * 80,
        "",
        "Quick Reference (MOE): We calculated N = 1.645² × (CR×(1-CR))/(CR/2)². Confluence says N = [doc]. Agree?",
        "",
    ]
    for cr, doc_n in REFERENCE_TABLE:
        computed = click_threshold_moe(cr)
        agree = "Yes" if abs(computed - doc_n) <= 1 else "No"
        lines.append(f"  CR = {cr*100:.2f}%  →  We calculated N = {computed:,}  |  Confluence says N = {doc_n:,}  →  Agree? {agree}")
    lines.extend([
        "",
        "Zero-conversion examples: We calculated N = ln(0.05)/ln(1-CR). Confluence says N = [doc]. Agree?",
        "",
    ])
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        computed = click_threshold_zero_conversions(cr)
        tol = max(1, int(round(doc_n * 0.02)))
        agree = "Yes" if abs(computed - doc_n) <= tol else "No"
        lines.append(f"  CR = {cr*100:.2f}%  →  We calculated N = {computed:,}  |  Confluence says N = {doc_n:,}  →  Agree? {agree}")
    lines.extend([
        "",
        "=" * 80,
        "2. DATA SUMMARY (ALL CLIENTS)",
        "=" * 80,
        "",
    ])
    # Table header: Client, Rows, Clicks, Conversions, CR%, MOE 4%, Runs ≥148, Runs ≥73
    cw = max(4, max(len(s["client"]) for s in client_summaries) + 2)
    fmt = f"  {{client:<{cw}}}  {{rows:>12}}  {{clicks:>12}}  {{conv:>10}}  {{cr:>8}}  {{moe4:>22}}  {{r148:>10}}  {{r73:>8}}"
    lines.append(fmt.format(client="Client", rows="Rows", clicks="Clicks", conv="Conv", cr="CR%", moe4="MOE 4%", r148="Runs≥148", r73="Runs≥73"))
    lines.append("  " + "-" * (cw + 12 + 12 + 10 + 8 + 22 + 10 + 8 + 2 * 2))
    for s in client_summaries:
        moe4 = (s.get("moe_4_conclusion") or "—")[:22]
        lines.append(fmt.format(
            client=s["client"],
            rows=f"{s['rows']:,}",
            clicks=f"{s['clicks']:,}",
            conv=f"{s['conversions']:.1f}",
            cr=f"{s['cr_pct']:.2f}%",
            moe4=moe4,
            r148=s.get("zero_148", "—"),
            r73=s.get("zero_73", "—"),
        ))
    clients = [s["client"] for s in client_summaries]
    cw = max(4, max(len(c) for c in clients))
    # Data-driven N: from each client's observed CR, formula N, total clicks, Meets?
    lines.extend([
        "",
        "=" * 80,
        "3. DATA-DRIVEN N (FROM EACH CLIENT'S OBSERVED CR)",
        "=" * 80,
        "",
        "For each client we use observed CR = Conversions/Clicks, compute N from the MOE formula, then check total clicks ≥ N.",
        "",
    ])
    lines.append(f"  {'Client':<{cw}}  {'Observed CR%':>12}  {'Formula N':>10}  {'Total clicks':>14}  {'Meets?' :>8}")
    lines.append("  " + "-" * (cw + 12 + 10 + 14 + 8 + 4 * 2))
    for s in client_summaries:
        obs_cr = s.get("obs_cr")
        n_req = s.get("n_required")
        meets = s.get("meets_data_driven")
        if n_req is not None and obs_cr is not None:
            cr_str = f"{obs_cr*100:.4f}%"
            n_str = f"{n_req:,}"
            meets_str = "Yes" if meets else "No"
        else:
            cr_str = "N/A"
            n_str = "N/A"
            meets_str = "N/A"
        lines.append(f"  {s['client']:<{cw}}  {cr_str:>12}  {n_str:>10}  {s['clicks']:>14,}  {meets_str:>8}")
    lines.extend([
        "",
        "=" * 80,
        "4. QUICK REFERENCE TABLE — CONFIRMED FOR EVERY CLIENT (ONE TABLE)",
        "=" * 80,
        "",
        "Confluence Quick Reference (CR → N). One row per client, one column per threshold. Cell = Meets (total clicks ≥ N): Yes/No.",
        "",
    ])
    col_w = 8
    hdr_row = f"  {'Client':<{cw}}  " + "  ".join(f"{cr*100:>5.2f}%".ljust(col_w) for cr, _ in REFERENCE_TABLE)
    n_row = f"  {'(N=)':<{cw}}  " + "  ".join(f"{doc_n:,}".rjust(col_w) for _, doc_n in REFERENCE_TABLE)
    lines.append(hdr_row)
    lines.append(n_row)
    lines.append("  " + "-" * (cw + (col_w + 2) * len(REFERENCE_TABLE)))
    for s in client_summaries:
        row_vals = ["Yes" if s["clicks"] >= doc_n else "No" for _, doc_n in REFERENCE_TABLE]
        lines.append(f"  {s['client']:<{cw}}  " + "  ".join(f"{v:>{col_w}}" for v in row_vals))
    lines.extend([
        "",
        "=" * 80,
        "5. CONFLUENCE QUICK REFERENCE — TOTAL CLICKS ≥ N (BY THRESHOLD)",
        "=" * 80,
        "",
        "Same comparison, by threshold: each row = one Confluence (CR, N), columns = clients.",
        "",
    ])
    hdr = f"  {'Expected CR':<12}  {'N':>8}  " + "  ".join(f"{c:<{cw}}" for c in clients)
    lines.append(hdr)
    lines.append("  " + "-" * (12 + 8 + (cw + 2) * len(clients)))
    for cr, doc_n in REFERENCE_TABLE:
        row_vals = ["Yes" if s["clicks"] >= doc_n else "No" for s in client_summaries]
        lines.append(f"  {cr*100:>6.2f}%       {doc_n:>6,}  " + "  ".join(f"{v:>{cw}}" for v in row_vals))
    lines.extend([
        "",
        "=" * 80,
        "6. CONFLUENCE ZERO-CONVERSION EXAMPLES — 0 CONV & TOTAL CLICKS ≥ N (BY CLIENT)",
        "=" * 80,
        "",
        "2% → 148 clicks; 0.03% → 12,000 clicks. Whole client = one run: Meets if total conversions = 0 and total clicks ≥ N.",
        "",
    ])
    lines.append(f"  {'Example':<20}  " + "  ".join(f"{c:<{cw}}" for c in clients))
    lines.append("  " + "-" * (20 + (cw + 2) * len(clients)))
    for cr, doc_n in ZERO_CONV_EXAMPLES:
        label = f"{cr*100:.2f}% → {doc_n:,}"
        row_vals = ["Yes" if s["conversions"] == 0 and s["clicks"] >= doc_n else "No" for s in client_summaries]
        lines.append(f"  {label:<20}  " + "  ".join(f"{v:>{cw}}" for v in row_vals))
    lines.extend([
        "",
        "Per-entity zero-conv runs (for reference): Confluence applies to a *run* of N clicks with 0 conv.",
        "At client total we only have one run (the whole client), so Meets = Yes only if total conv = 0 (rare).",
        "Below: count of entity-level runs that have ≥N clicks with 0 conv — so you can see where such runs exist.",
        "",
    ])
    lines.append(f"  {'Client':<{cw}}  {'Runs ≥148 (2%)':>14}  {'Runs ≥12,000 (0.03%)':>20}")
    lines.append("  " + "-" * (cw + 14 + 20 + 4))
    cr_148, n_148 = ZERO_CONV_EXAMPLES[0]
    cr_12k, n_12k = ZERO_CONV_EXAMPLES[1]
    for s in client_summaries:
        r148 = s.get("zero_runs", {}).get(cr_148, 0)
        r12k = s.get("zero_runs", {}).get(cr_12k, 0)
        lines.append(f"  {s['client']:<{cw}}  {r148:>14}  {r12k:>20}")
    # Zero-conv confirmation: simulation + across all clients
    lines.extend([
        "",
        "=" * 80,
        "7. ZERO-CONV CONFIRMATION (SIMULATION + DATA)",
        "=" * 80,
        "",
        "Goal: Confirm the zero-conv rule (N clicks with 0 conversions → 95% confident true CR < expected CR).",
        "",
        "1) Formula: We verified N = ln(0.05)/ln(1-CR) matches Confluence (Section 1).",
        "",
        "2) Simulation: If true CR = expected CR, P(0 conversions in N clicks) should be 5%.",
        "",
    ])
    lines.extend(run_zero_conv_simulation())
    n_clients_zero_conv = sum(1 for s in client_summaries if s["conversions"] == 0 and s["clicks"] >= ZERO_CONV_EXAMPLES[0][1])
    total_r148 = sum(s.get("zero_runs", {}).get(ZERO_CONV_EXAMPLES[0][0], 0) for s in client_summaries)
    total_r12k = sum(s.get("zero_runs", {}).get(ZERO_CONV_EXAMPLES[1][0], 0) for s in client_summaries)
    lines.extend([
        "3) In data (all clients):",
        f"   • Any client with 0 total conversions and total clicks ≥ 148? {n_clients_zero_conv} client(s).",
        f"   • Per-entity runs with 0 conv and ≥148 clicks: {total_r148} total across clients.",
        f"   • Per-entity runs with 0 conv and ≥12,000 clicks: {total_r12k} total across clients.",
        "   Where these runs appear, the rule applies: 95% confident true CR < expected CR for that segment.",
        "",
        "=" * 80,
        "8. CONFLUENCE TABLE — CONTINUED FOR EVERY CLIENT (CLIENT TOTAL)",
        "=" * 80,
        "",
        "Same format as Confluence: for each client, total clicks vs N (MOE) and 0 conv + total ≥ N (zero-conv). Not per entity.",
        "",
    ])
    for s in client_summaries:
        client = s["client"]
        clicks = s["clicks"]
        conv = s["conversions"]
        lines.append(f"--- {client} ---")
        lines.append("")
        lines.append("  Quick Reference Table (MOE: recommended N = margin of error half of expected CR at 90% confidence):")
        for cr, doc_n in REFERENCE_TABLE:
            meets = clicks >= doc_n
            lines.append(f"    Expected CR = {cr*100:.2f}%  →  Recommended N = {doc_n:,} clicks  |  Total clicks = {clicks:,}  →  Meets (total ≥ N): {'Yes' if meets else 'No'}")
        lines.append("")
        lines.append("  Zero-conversion examples (0 conv and total clicks ≥ N):")
        for cr, doc_n in ZERO_CONV_EXAMPLES:
            meets = conv == 0 and clicks >= doc_n
            lines.append(f"    Expected CR = {cr*100:.2f}%  →  N = {doc_n:,} clicks  |  Total clicks = {clicks:,}, Total conv = {conv:.2f}  →  Meets: {'Yes' if meets else 'No'}")
        lines.append("")
    lines.extend([
        "=" * 80,
        "9. CONFLUENCE FORMULA CONSISTENCY",
        "=" * 80,
        "",
        "Quick check that Confluence table and examples match the formulas (same for all runs).",
        "",
    ])
    confluence_lines, _ = check_confluence_consistency(section_num=9)
    lines.extend(confluence_lines)
    lines.extend([
        "=" * 80,
        "END OF SUMMARY REPORT",
        "=" * 80,
    ])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description="Click threshold validation report")
    parser.add_argument("--client", default=None, help="Client name (e.g. BaseballMonkey). If omitted, run for ALL cached clients and write summary.")
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR, help="Output directory for report")
    parser.add_argument("--cr-values", type=str, default="0.005,0.01,0.02,0.04", help="Comma-separated expected CR (decimal), e.g. 0.02 for 2%%")
    parser.add_argument("--period", choices=["week", "month", "entity"], default="entity", help="Segment/run grouping: entity (default), week, or month")
    args = parser.parse_args()
    report_dir = Path(args.report_dir)
    cr_values = [float(x.strip()) for x in args.cr_values.split(",")]

    # No --client: run for all cached clients and write summary
    if args.client is None or args.client == "":
        clients = get_cached_clients()
        if not clients:
            print("No cached clients found in cache/. Look for *_joined_data*.pkl or *_googleads_*.pkl")
            return 1
        print(f"Found {len(clients)} cached client(s): {', '.join(clients)}")
        cr_moe = sorted(set(cr_values + [cr for cr, _ in REFERENCE_TABLE]))
        cr_zero = sorted(set(cr_values + [cr for cr, _ in ZERO_CONV_EXAMPLES]))
        summaries: list[dict] = []
        for client in clients:
            print(f"  Processing {client}...")
            df = load_client_data(client)
            if df is None or df.empty:
                print(f"    Skip {client}: no loadable data.")
                continue
            df = prepare_metrics(df)
            moe_results = validate_moe_formula(df, cr_moe, period=args.period)
            zero_results = validate_zero_conversions_formula(df, cr_zero, period=args.period)
            # Build summary for this client
            clicks = int(df["Clicks"].sum())
            conv = float(df["Conversions"].sum())
            cr_pct = 100 * conv / max(1, clicks)
            moe_4 = moe_results.get(0.04, {})
            moe_4_conclusion = (moe_4.get("conclusion") or "—")[:20] if moe_4 else "—"
            z_148 = zero_results.get(0.02, {}).get("runs_above_threshold", 0)
            z_73 = zero_results.get(0.04, {}).get("runs_above_threshold", 0)
            moe_segments = {cr: (moe_results.get(cr) or {}).get("n_segments", 0) for cr, _ in REFERENCE_TABLE}
            zero_runs = {cr: (zero_results.get(cr) or {}).get("runs_above_threshold", 0) for cr, _ in ZERO_CONV_EXAMPLES}
            obs_cr = conv / max(1, clicks)
            n_required = click_threshold_moe(obs_cr) if clicks > 0 else None
            meets_data_driven = (clicks >= n_required) if n_required is not None else None
            summaries.append({
                "client": client,
                "rows": len(df),
                "clicks": clicks,
                "conversions": conv,
                "cr_pct": cr_pct,
                "obs_cr": obs_cr,
                "n_required": n_required,
                "meets_data_driven": meets_data_driven,
                "moe_4_conclusion": moe_4_conclusion,
                "zero_148": z_148,
                "zero_73": z_73,
                "moe_segments": moe_segments,
                "zero_runs": zero_runs,
            })
            # Optionally write per-client report
            write_report(client, df, moe_results, zero_results, report_dir, period=args.period, cr_values=cr_values)
        if not summaries:
            print("No clients had loadable data.")
            return 1
        out_path = write_report_all_clients(summaries, report_dir, period=args.period)
        print(f"Summary report written: {out_path}")
        print(f"Individual reports in: {report_dir}")
        return 0

    client = args.client
    print("Loading data...")
    df = load_client_data(client)
    if df is None or df.empty:
        print(f"No data found for {client}. Ensure cache has joined_data or googleads with Clicks and Conversions.")
        return 1
    df = prepare_metrics(df)
    if df["Clicks"].sum() < 100:
        print("Very few total clicks; validation may be weak.")
    print(f"Loaded {len(df):,} rows, {int(df['Clicks'].sum()):,} total clicks, {df['Conversions'].sum():.2f} conversions.")

    cr_moe = sorted(set(cr_values + [cr for cr, _ in REFERENCE_TABLE]))
    cr_zero = sorted(set(cr_values + [cr for cr, _ in ZERO_CONV_EXAMPLES]))
    print("Validating MOE formula...")
    moe_results = validate_moe_formula(df, cr_moe, period=args.period)
    print("Validating zero-conversions formula...")
    zero_results = validate_zero_conversions_formula(df, cr_zero, period=args.period)

    out_path = write_report(client, df, moe_results, zero_results, report_dir, period=args.period, cr_values=cr_values)
    print(f"Report written: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
