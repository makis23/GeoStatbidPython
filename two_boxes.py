"""
2 Boxes — Customer Acquisition Incremental Conversion Value

Calculates values for the Google Ads "Customer acquisition" two boxes:
  • New customers — Incremental conversion value
  • New customers (high value) — Incremental conversion value

Formula (per segment): Incremental = LTV − average first order value.
Optional: discount to present value; apply target COS for a conservative value.

Based on COS analyzer concepts. All inputs (LTV, first order, years, target COS, etc.)
are entered via menu when you run the script.

Usage:
  python two_boxes.py
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
RESULTS_DIR = BASE_DIR / "results" / "COS_Analysis"
REPORTS_DIR = RESULTS_DIR / "Reports"
SAVED_COS_DIR = REPORTS_DIR / "saved_cos_results"


def _parse_float(s: str, default: float) -> float:
    s = (s or "").strip()
    if s == "":
        return default
    try:
        return float(s)
    except ValueError:
        return default


def _parse_int(s: str, default: int) -> int:
    s = (s or "").strip()
    if s == "":
        return default
    try:
        return int(s)
    except ValueError:
        return default


def load_target_cos_from_analyzer(client_name: str) -> Optional[float]:
    """Load suggested target COS (%) from saved COS analyzer results, if available."""
    safe = client_name.replace(" ", "_").replace("/", "_").strip()
    path = SAVED_COS_DIR / f"{safe}_cos_results.pkl"
    if not path.exists():
        return None
    try:
        import pickle
        import numpy as np
        import pandas as pd
        with open(path, "rb") as f:
            data = pickle.load(f)
        final_df = data.get("final_df")
        if final_df is None or final_df.empty:
            return None
        for col in ("Expected_COS", "Multivariate_Optimized_COS", "Mathematical_COS", "Ideal_COS"):
            if col in final_df.columns:
                vals = pd.to_numeric(final_df[col], errors="coerce").dropna()
                vals = vals[vals > 0]
                if len(vals) > 0:
                    return float(np.median(vals))
    except Exception:
        pass
    return None


def calculate_target_cos_from_margin(
    cogs_pct: float,
    shipping_pct: float,
    processing_pct: float,
    other_pct: float,
    desired_profit_pct: float,
) -> float:
    """
    Calculate target COS % from business metrics (same formula as COS analyzer).
    Target COS = 100 − (COGS + shipping + processing + other + desired profit) %.
    """
    total_expenses_pct = cogs_pct + shipping_pct + processing_pct + other_pct + desired_profit_pct
    return max(0.1, min(99.9, 100.0 - total_expenses_pct))


def prompt_target_cos() -> Tuple[float, Optional[str]]:
    """
    Ask how to get target COS: (1) Enter %, (2) Load from analyzer, (3) Calculate from margin.
    Returns (target_cos_pct, source_description for display).
    """
    print()
    print("  --- Target COS (%) — choose how to set it ---")
    print("    1 = Enter target COS % manually")
    print("    2 = Load from COS analyzer (saved results for a client)")
    print("    3 = Calculate from margin (COGS, shipping, processing, other, desired profit %)")
    choice = input("  Choice [1]: ").strip() or "1"

    if choice == "2":
        client_name = input("  Client name (as in analyzer) [Dungarees]: ").strip() or "Dungarees"
        target = load_target_cos_from_analyzer(client_name)
        if target is not None:
            print(f"    → Loaded from COS analyzer: {target:.1f}%")
            return target, f"Loaded from analyzer ({client_name})"
        print("    → No saved results found; enter target COS manually below.")
        manual = max(0.1, min(99.9, _parse_float(input("  Target COS (%) [25]: "), 25.0)))
        return manual, "Entered (analyzer not found)"

    if choice == "3":
        print("  Enter business metrics (%). Target COS = 100 − sum of these.")
        cogs_pct = max(0, min(100, _parse_float(input("    COGS (%) [50]: "), 50.0)))
        shipping_pct = max(0, min(100, _parse_float(input("    Shipping (%) [12]: "), 12.0)))
        processing_pct = max(0, min(100, _parse_float(input("    Processing / CC (%) [0]: "), 0.0)))
        other_pct = max(0, min(100, _parse_float(input("    Other per transaction (%) [0]: "), 0.0)))
        desired_profit_pct = max(0, min(100, _parse_float(input("    Desired profit (%) [0]: "), 0.0)))
        target = calculate_target_cos_from_margin(
            cogs_pct, shipping_pct, processing_pct, other_pct, desired_profit_pct
        )
        print(f"    → Calculated target COS: {target:.1f}%")
        return target, "Calculated from margin (100 − COGS − shipping − processing − other − profit)"

    # choice == "1" or default
    manual = max(0.1, min(99.9, _parse_float(input("  Target COS (%) [25]: "), 25.0)))
    return manual, "Entered manually"


def prompt_menu() -> Dict[str, Any]:
    """
    Interactive menu for all inputs. Returns dict with:
    segment1_name, segment1_ltv, segment1_first_order,
    segment2_name, segment2_ltv, segment2_first_order,
    target_cos_pct, use_pv, years, discount_rate_pct, conservative_value,
    optional client_name (for loading target COS from analyzer).
    """
    print()
    print("=" * 60)
    print("  2 BOXES — Customer Acquisition Incremental Value")
    print("=" * 60)
    print()
    print("  Formula: Incremental = LTV − average first order value")
    print("  Optional: discount to present value; apply target COS for conservative value.")
    print()

    out: Dict[str, Any] = {}

    # ----- Target COS first (so we calculate/load it before segments) -----
    out["target_cos_pct"], out["target_cos_source"] = prompt_target_cos()

    # ----- Segment 1 -----
    print()
    print("  --- Segment 1 (e.g. Bibs) ---")
    out["segment1_name"] = input("  Segment 1 label [Bibs]: ").strip() or "Bibs"
    out["segment1_ltv"] = max(0.0, _parse_float(input("  Segment 1 — LTV ($) [175]: "), 175.0))
    out["segment1_first_order"] = max(0.0, _parse_float(input("  Segment 1 — Average first order value ($) [125]: "), 125.0))

    # ----- Segment 2 -----
    print()
    print("  --- Segment 2 (e.g. T-shirt) ---")
    out["segment2_name"] = input("  Segment 2 label [T-shirt]: ").strip() or "T-shirt"
    out["segment2_ltv"] = max(0.0, _parse_float(input("  Segment 2 — LTV ($) [155]: "), 155.0))
    out["segment2_first_order"] = max(0.0, _parse_float(input("  Segment 2 — Average first order value ($) [55]: "), 55.0))

    # ----- Present value -----
    print()
    print("  --- Present value (optional) ---")
    use_pv_raw = input("  Discount incremental to present value? (Y/N) [N]: ").strip().upper()
    out["use_pv"] = use_pv_raw in ("Y", "YES", "1", "T", "TRUE")
    if out["use_pv"]:
        out["years"] = max(1, _parse_int(input("  Years for LTV horizon [2]: "), 2))
        out["discount_rate_pct"] = max(0.0, _parse_float(input("  Annual discount rate (%) [10]: "), 10.0))
    else:
        out["years"] = 2
        out["discount_rate_pct"] = 10.0

    # ----- Conservative value -----
    print()
    conservative_raw = input("  Use conservative value? (value × (1 − target COS)) for box entry (Y/N) [N]: ").strip().upper()
    out["conservative_value"] = conservative_raw in ("Y", "YES", "1", "T", "TRUE")

    print()
    print("  -----------------------------------------------------------")
    return out


def compute_incremental(ltv: float, first_order: float) -> float:
    """Incremental = LTV − first order value."""
    return max(0.0, ltv - first_order)


def compute_pv(future_value: float, years: int, annual_rate_pct: float) -> float:
    """Present value of a lump sum: PV = FV / (1 + r)^t."""
    if years <= 0 or annual_rate_pct < 0:
        return future_value
    r = annual_rate_pct / 100.0
    return future_value / ((1.0 + r) ** years)


def run_calculation(params: Dict[str, Any]) -> Tuple[float, float, str]:
    """
    Compute value for Box 1 and Box 2. Returns (value_box1, value_box2, summary_text).
    Box 1 = lower incremental segment; Box 2 = higher.
    """
    inc1 = compute_incremental(params["segment1_ltv"], params["segment1_first_order"])
    inc2 = compute_incremental(params["segment2_ltv"], params["segment2_first_order"])

    if params["use_pv"]:
        inc1 = compute_pv(inc1, params["years"], params["discount_rate_pct"])
        inc2 = compute_pv(inc2, params["years"], params["discount_rate_pct"])

    target_cos = params["target_cos_pct"] / 100.0
    if params["conservative_value"]:
        inc1 = inc1 * (1.0 - target_cos)
        inc2 = inc2 * (1.0 - target_cos)

    # Box 1 = lower, Box 2 = higher (New customers vs New customers (high value))
    value_box1 = min(inc1, inc2)
    value_box2 = max(inc1, inc2)

    label1 = params["segment1_name"] if inc1 <= inc2 else params["segment2_name"]
    label2 = params["segment2_name"] if inc1 <= inc2 else params["segment1_name"]

    summary = (
        f"Box 1 (New customers): {label1} → ${value_box1:.2f}\n"
        f"Box 2 (New customers (high value)): {label2} → ${value_box2:.2f}"
    )
    return value_box1, value_box2, summary


def print_results(params: Dict[str, Any], value_box1: float, value_box2: float, summary: str) -> None:
    """Print full summary and formula recap."""
    print()
    print("=" * 60)
    print("  RESULTS — Values for the 2 boxes")
    print("=" * 60)
    print()

    inc1_raw = compute_incremental(params["segment1_ltv"], params["segment1_first_order"])
    inc2_raw = compute_incremental(params["segment2_ltv"], params["segment2_first_order"])
    print("  Incremental (LTV − first order) before optional adjustments:")
    print(f"    {params['segment1_name']}: ${params['segment1_ltv']:.2f} − ${params['segment1_first_order']:.2f} = ${inc1_raw:.2f}")
    print(f"    {params['segment2_name']}: ${params['segment2_ltv']:.2f} − ${params['segment2_first_order']:.2f} = ${inc2_raw:.2f}")
    print()

    if params["use_pv"]:
        pv1 = compute_pv(inc1_raw, params["years"], params["discount_rate_pct"])
        pv2 = compute_pv(inc2_raw, params["years"], params["discount_rate_pct"])
        print(f"  After PV ({params['years']} years, {params['discount_rate_pct']}% discount): ${pv1:.2f}, ${pv2:.2f}")
        if params["conservative_value"]:
            print(f"  After conservative (× (1 − {params['target_cos_pct']}%)): ${value_box1:.2f}, ${value_box2:.2f}")
        print()
    elif params["conservative_value"]:
        print(f"  After conservative (× (1 − target COS {params['target_cos_pct']}%)): ${value_box1:.2f}, ${value_box2:.2f}")
        print()

    print("  --- Enter in Google Ads Customer acquisition ---")
    print()
    print(f"  {summary}")
    print()
    print(f"  Target COS used: {params['target_cos_pct']:.1f}%")
    src = params.get("target_cos_source")
    if src:
        print(f"  Source: {src}")
    print()
    print("=" * 60)


def main() -> None:
    params = prompt_menu()
    value_box1, value_box2, summary = run_calculation(params)
    print_results(params, value_box1, value_box2, summary)


if __name__ == "__main__":
    main()
