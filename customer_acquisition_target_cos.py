"""
Customer Acquisition — Suggested Target COS for Incremental Conversion Value

Uses the COS overspend/underspend analyzer's results (Expected_COS or Mathematical_COS)
to suggest a target COS for the Google Ads "two boxes" (incremental conversion value).
Then applies it to Shilo's examples: Bibs (incremental $50), T-shirt (incremental $100).

Usage:
  1. Run the COS analyzer for Dungarees first (so saved results exist):
       python "COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py" Dungarees
     Or load existing: same script, choose "Load historical results" and pick Dungarees.

  2. Run this script:
       python customer_acquisition_target_cos.py

  If no saved Dungarees results exist, the script suggests a fallback target COS (e.g. 25%)
  and still shows the two-box math.
"""

from pathlib import Path
from typing import Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results" / "COS_Analysis"
REPORTS_DIR = RESULTS_DIR / "Reports"
SAVED_COS_DIR = REPORTS_DIR / "saved_cos_results"


def load_saved_cos_results(client_name: str):
    """Load saved COS report data for a client. Returns None if not found."""
    safe = client_name.replace(" ", "_").replace("/", "_").strip()
    path = SAVED_COS_DIR / f"{safe}_cos_results.pkl"
    if not path.exists():
        return None
    try:
        import pickle
        with open(path, "rb") as f:
            return pickle.load(f)
    except Exception:
        return None


def get_suggested_target_cos(client_name: str) -> Tuple[Optional[float], Optional[float], str]:
    """
    Get a single suggested target COS (%) for the client from analyzer results.

    Returns:
        (suggested_target_cos_pct, fallback_math_cos_pct, source)
        - suggested: from Expected_COS when available (model-based), else from Mathematical_COS
        - fallback_math: median/mean Mathematical_COS for reference
        - source: "Expected_COS (model)" or "Mathematical_COS (margin)" or "not available"
    """
    data = load_saved_cos_results(client_name)
    if data is None:
        return None, None, "not available (no saved COS results)"

    final_df = data.get("final_df")
    if final_df is None or final_df.empty:
        return None, None, "not available (empty results)"

    import pandas as pd
    import numpy as np

    # Prefer Expected_COS (model-based target at profit-max)
    exp_col = "Expected_COS" if "Expected_COS" in final_df.columns else None
    math_col = "Mathematical_COS" if "Mathematical_COS" in final_df.columns else "Ideal_COS"
    math_vals = None
    if math_col in final_df.columns:
        math_vals = pd.to_numeric(final_df[math_col], errors="coerce").dropna()
        math_vals = math_vals[math_vals > 0]

    if exp_col and exp_col in final_df.columns:
        exp_vals = pd.to_numeric(final_df[exp_col], errors="coerce").dropna()
        exp_vals = exp_vals[exp_vals > 0]
        if len(exp_vals) > 0:
            suggested = float(np.median(exp_vals))
            fallback_math = float(np.median(math_vals)) if math_vals is not None and len(math_vals) > 0 else None
            return suggested, fallback_math, "Expected_COS (model)"
    # Fallback: use Mathematical_COS / Ideal_COS
    if math_vals is not None and len(math_vals) > 0:
        suggested = float(np.median(math_vals))
        return suggested, suggested, "Mathematical_COS (margin)"
    return None, None, "not available (no COS columns)"


def main():
    client = "Dungarees"
    # Shilo's examples: incremental conversion value = LTV - first order
    segments = [
        ("Bibs", 50.0),   # LTV $175 − first order $125 = $50
        ("T-shirt", 100.0),  # LTV $155 − first order $55 = $100
    ]

    print("=" * 60)
    print("Customer Acquisition — Suggested Target COS")
    print("=" * 60)
    print(f"Client: {client}")
    print()

    target_pct, fallback_math, source = get_suggested_target_cos(client)
    if target_pct is None:
        # No analyzer results: use a reasonable default and explain
        target_pct = 25.0
        print(f"  Target COS source: {source}")
        print(f"  Using fallback target COS: {target_pct}% (e.g. industry-style default).")
        print(f"  To get a data-driven target: run the COS analyzer for {client} first, then re-run this script.")
    else:
        print(f"  Target COS source: {source}")
        print(f"  Suggested target COS: {target_pct:.1f}%")
        if fallback_math is not None and abs(fallback_math - target_pct) > 0.5:
            print(f"  (Mathematical COS median: {fallback_math:.1f}%)")
    print()

    # Apply target COS to incremental value: max we're willing to spend = target_COS × incremental_value
    # tROAS % = 10000 / target_COS (e.g. 25% COS → 400% tROAS)
    troas_pct = 10000.0 / target_pct if target_pct > 0 else None  # same as analyzer: 25% COS → 400% tROAS
    print("  Apply target COS to incremental conversion value (two boxes):")
    print()
    for name, inc_value in segments:
        max_spend = (target_pct / 100.0) * inc_value
        print(f"    {name}: incremental value = ${inc_value:.2f}")
        print(f"         → Max spend on incremental (at {target_pct:.1f}% COS) = ${max_spend:.2f}")
        print(f"         → Equivalent tROAS on incremental = {troas_pct:.0f}%")
        print()
    if troas_pct is not None:
        print(f"  Summary: Set the two boxes to ${segments[0][1]:.0f} and ${segments[1][1]:.0f}.")
        print(f"           Use target COS {target_pct:.1f}% (tROAS {troas_pct:.0f}%) for the acquisition piece.")
    print("=" * 60)


if __name__ == "__main__":
    main()
