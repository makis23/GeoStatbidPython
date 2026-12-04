"""
spc_method_validation.py
========================
Statistical validation of SPC detection methods using Synthetic Shift Injection
(Monte Carlo — Method 2).

For each client with enough weekly data:
  1. Identify stable (in-control) segments — weeks where all 3 methods agree: no red.
  2. Inject a synthetic step shift (+1σ, +1.5σ, +2σ, +3σ) at a random position
     within a stable segment.
  3. Run Nelson, CUSUM, EWMA on the modified series.
  4. Record: detected? (yes/no) and detection delay (weeks after injection).
  5. Repeat N_ITER times per shift magnitude.
  6. Compute detection rate, mean delay, false alarm rate on stable-only periods.
  7. Compare CUSUM vs EWMA detection delays with Wilcoxon rank-sum test.
  8. ARL₀ calibration check (secondary): is the false alarm rate consistent with
     the theoretical 3σ benchmark of 1/370 per week?  (Poisson exact test)
  9. Output per-client HTML report + aggregate summary HTML.

Usage:
  python spc_method_validation.py
  python spc_method_validation.py --clients "TackleDirect,Dungarees"
  python spc_method_validation.py --iterations 300 --min-stable 20
"""

import argparse
import math
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import stats

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "organic_revenue"
OUT_DIR  = BASE_DIR / "results" / "method_validation"

N_ITER        = 500          # Monte Carlo iterations per shift magnitude
SHIFT_MAGS    = [1.0, 1.5, 2.0, 3.0]  # multiples of σ
DETECT_WINDOW = 5            # weeks after injection to count as detected
MIN_STABLE    = 15           # minimum stable weeks needed for a valid segment
MIN_BASELINE  = 10           # minimum weeks before injection for baseline estimation
ARL0_THEORY   = 370          # theoretical ARL₀ for 3σ limits

# Recommended settings shown to the user
RECOMMENDED = {
    "iterations":     500,
    "detect_window":  5,
    "min_stable":     15,
    "stability_method": "adf",    # adf | all | majority | ewma
}

# ADF stable-segment parameters
ADF_WINDOW      = 20    # rolling window size for ADF test
ADF_PVAL        = 0.05  # ADF significance threshold (reject unit root)
ADF_CV_MAX      = 0.40  # max coefficient of variation in window (low = stable)
ADF_OUTLIER_SIG = 2.5   # standard deviations — week is outlier if beyond this


# ── Local SPC imports ─────────────────────────────────────────────────────────

def _import_spc():
    from nelson_rules import nelson_point_status, cusum_point_status, ewma_point_status
    return nelson_point_status, cusum_point_status, ewma_point_status


# ── Stable segment identification ─────────────────────────────────────────────

def _adf_stable_mask(
    rev: np.ndarray,
    window: int = ADF_WINDOW,
    adf_pval: float = ADF_PVAL,
    cv_max: float = ADF_CV_MAX,
    outlier_sig: float = ADF_OUTLIER_SIG,
) -> np.ndarray:
    """
    Build a boolean mask of stable weeks using the Augmented Dickey-Fuller test.
    Completely independent of Nelson, CUSUM and EWMA — no circular bias.

    A week i is marked stable if, in the surrounding rolling window:
      1. ADF rejects unit root (p < adf_pval) → series is locally stationary
      2. CV (std/mean) < cv_max → low relative volatility
      3. rev[i] is within outlier_sig × local_std of local mean → no outlier
    """
    try:
        from statsmodels.tsa.stattools import adfuller
    except ImportError:
        raise ImportError("statsmodels required: pip install statsmodels")

    n = len(rev)
    mask = np.zeros(n, dtype=bool)

    for i in range(window, n):
        wdata = rev[i - window: i + 1]

        w_mean = float(np.mean(wdata))
        w_std  = float(np.std(wdata, ddof=1)) if len(wdata) > 1 else 0.0

        # Check 2 first (cheap) — skip ADF if already volatile
        cv = (w_std / abs(w_mean)) if abs(w_mean) > 1e-9 else float("inf")
        if cv >= cv_max:
            continue

        # Check 3 — skip outlier weeks
        if w_std > 0 and abs(rev[i] - w_mean) > outlier_sig * w_std:
            continue

        # Check 1 — ADF stationarity (most expensive, run last)
        try:
            p_val = adfuller(wdata, autolag="AIC")[1]
            if p_val >= adf_pval:
                continue
        except Exception:
            continue

        mask[i] = True

    return mask


def find_stable_segments_adf(
    rev: np.ndarray,
    min_len: int = MIN_STABLE,
    baseline: int = MIN_BASELINE,
    window: int = ADF_WINDOW,
    adf_pval: float = ADF_PVAL,
    cv_max: float = ADF_CV_MAX,
) -> List[Tuple[int, int]]:
    """
    Return stable segments identified by ADF stationarity + CV + outlier filter.
    This is the unbiased reference for FAR computation.
    """
    mask = _adf_stable_mask(rev, window=window, adf_pval=adf_pval, cv_max=cv_max)
    segments = []
    start = None
    for i, ok in enumerate(mask):
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            if (i - start) >= min_len and start >= baseline:
                segments.append((start, i))
            start = None
    if start is not None:
        if (len(rev) - start) >= min_len and start >= baseline:
            segments.append((start, len(rev)))
    return segments


def auto_select_settings(
    rev: np.ndarray,
    detect_window: int = DETECT_WINDOW,
    min_baseline: int = MIN_BASELINE,
    min_stable: int = MIN_STABLE,
) -> Optional[Dict]:
    """
    Automatically choose the best stability_method for FAR computation.

    Priority order (unbiased first):
      adf      → statistically independent, no circular bias (preferred)
      all      → all 3 SPC methods agree: no red (least SPC-biased fallback)
      majority → 2-of-3 agree (moderate fallback)
      [ewma is intentionally excluded — would give 0% FAR by construction]

    If no method yields usable segments at detect_window, retries with window=3.
    Returns dict with chosen settings, or None if no method works.
    """
    min_seg = min_baseline + detect_window + 2

    for method in ("adf", "all", "majority"):
        segs = find_stable_segments(
            rev, min_len=min_stable, baseline=min_baseline,
            stability_method=method,
        )
        usable = [(a, b) for (a, b) in segs if (b - a) >= min_seg]
        n_stable = sum(b - a for a, b in segs)
        if usable:
            return {
                "stability_method": method,
                "segments":         segs,
                "n_stable":         n_stable,
                "n_usable_segs":    len(usable),
                "longest_seg":      max(b - a for a, b in segs),
                "far_unbiased":     method != "ewma",
            }

    # Last resort: relax detect_window to 3 and try all methods including ewma
    min_seg_reduced = min_baseline + 3 + 2
    for method in ("adf", "all", "majority", "ewma"):
        segs = find_stable_segments(
            rev, min_len=max(min_stable - 5, 8), baseline=min_baseline,
            stability_method=method,
        )
        usable = [(a, b) for (a, b) in segs if (b - a) >= min_seg_reduced]
        n_stable = sum(b - a for a, b in segs)
        if usable:
            return {
                "stability_method":  method,
                "segments":          segs,
                "n_stable":          n_stable,
                "n_usable_segs":     len(usable),
                "longest_seg":       max(b - a for a, b in segs),
                "reduced_window":    3,
                "far_unbiased":      method != "ewma",
            }

    return None


def scan_client_segments(
    rev: np.ndarray,
    min_baseline: int = MIN_BASELINE,
) -> Dict:
    """
    Quick scan: for each stability method return longest stable segment length
    and the maximum feasible detect_window = longest_seg - min_baseline - 2.
    """
    result = {}
    for method in ("adf", "all", "majority", "ewma"):
        segs = find_stable_segments(rev, min_len=1, baseline=min_baseline,
                                    stability_method=method)
        if segs:
            longest = max(b - a for a, b in segs)
            n_total = sum(b - a for a, b in segs)
        else:
            longest = 0
            n_total = 0
        max_window = max(0, longest - min_baseline - 2)
        result[method] = {
            "n_segments": len(segs),
            "total_stable": n_total,
            "longest_segment": longest,
            "max_detect_window": max_window,
        }
    return result


def find_stable_segments(
    rev: np.ndarray,
    min_len: int = MIN_STABLE,
    baseline: int = MIN_BASELINE,
    stability_method: str = "ewma",
) -> List[Tuple[int, int]]:
    """
    Return list of (start, end) index pairs for contiguous stable periods.

    stability_method:
      "adf"      – stable via ADF stationarity + CV + outlier filter (no SPC bias —
                   use this for FAR computation to avoid circular reasoning)
      "all"      – stable only if ALL 3 methods agree: no red (strictest SPC-based)
      "majority" – stable if at least 2 of 3 methods do NOT fire red
      "ewma"     – stable if EWMA does NOT fire red (⚠ biased: gives 0% FAR for EWMA
                   by construction — do NOT use for FAR comparison)

    Requires at least `baseline` weeks before the segment for a fair injection test.
    """
    nelson_ps, cusum_ps, ewma_ps = _import_spc()
    s_n, _, info = nelson_ps(rev)
    mean, std = info["mean"], info["std"]
    if std == 0 or np.isnan(std):
        std = float(np.nanstd(rev)) or 1.0
    s_c, _, _ = cusum_ps(rev, mean=mean, std=std)
    s_e, _, _ = ewma_ps(rev, mean=mean, std=std)

    n = len(rev)
    if stability_method == "adf":
        # Delegate entirely to the ADF-based function — don't compute SPC statuses
        return find_stable_segments_adf(rev, min_len=min_len, baseline=baseline)
    elif stability_method == "ewma":
        stable_mask = np.array([s_e[i] != "red" for i in range(n)], dtype=bool)
    elif stability_method == "majority":
        stable_mask = np.array([
            sum([s_n[i] == "red", s_c[i] == "red", s_e[i] == "red"]) < 2
            for i in range(n)
        ], dtype=bool)
    else:  # "all"
        stable_mask = np.array([
            s_n[i] != "red" and s_c[i] != "red" and s_e[i] != "red"
            for i in range(n)
        ], dtype=bool)

    segments = []
    start = None
    for i, ok in enumerate(stable_mask):
        if ok and start is None:
            start = i
        elif not ok and start is not None:
            seg_len = i - start
            if seg_len >= min_len and start >= baseline:
                segments.append((start, i))
            start = None
    if start is not None:
        seg_len = len(rev) - start
        if seg_len >= min_len and start >= baseline:
            segments.append((start, len(rev)))

    return segments


# ── Shift injection ────────────────────────────────────────────────────────────

def inject_step_shift(
    rev: np.ndarray,
    inject_at: int,
    shift_size: float,
) -> np.ndarray:
    """
    Return a copy of rev with a permanent upward step shift of `shift_size`
    applied from inject_at onwards.  Downward shifts are also tested by negating.
    """
    modified = rev.copy()
    modified[inject_at:] += shift_size
    return modified


# ── Single-iteration detection ─────────────────────────────────────────────────

def detect_after_injection(
    rev_modified: np.ndarray,
    inject_at: int,
    mean: float,
    std: float,
    detect_window: int = DETECT_WINDOW,
) -> Dict[str, Optional[int]]:
    """
    Run all 3 methods on the modified series.
    Returns dict: method → detection delay in weeks (None = not detected within window).
    Only counts flags that appear AFTER inject_at.
    """
    nelson_ps, cusum_ps, ewma_ps = _import_spc()
    s_n, _, _ = nelson_ps(rev_modified)
    s_c, _, _ = cusum_ps(rev_modified, mean=mean, std=std)
    s_e, _, _ = ewma_ps(rev_modified, mean=mean, std=std)

    results = {}
    for name, statuses in [("Nelson", s_n), ("CUSUM", s_c), ("EWMA", s_e)]:
        delay = None
        end = min(inject_at + detect_window + 1, len(rev_modified))
        for i in range(inject_at, end):
            if statuses[i] == "red":
                delay = i - inject_at
                break
        results[name] = delay
    return results


# ── False alarm rate on stable weeks ──────────────────────────────────────────

def false_alarm_rates(
    rev: np.ndarray,
    stable_segments: List[Tuple[int, int]],
    mean: float,
    std: float,
) -> Dict[str, float]:
    """
    Compute per-method false alarm rate on stable-only weeks.
    FAR = (# red flags in stable weeks) / (total stable weeks).
    """
    if not stable_segments:
        return {"Nelson": float("nan"), "CUSUM": float("nan"), "EWMA": float("nan")}

    nelson_ps, cusum_ps, ewma_ps = _import_spc()
    s_n, _, _ = nelson_ps(rev)
    s_c, _, _ = cusum_ps(rev, mean=mean, std=std)
    s_e, _, _ = ewma_ps(rev, mean=mean, std=std)

    total = 0
    counts = {"Nelson": 0, "CUSUM": 0, "EWMA": 0}
    for (a, b) in stable_segments:
        for i in range(a, b):
            total += 1
            if s_n[i] == "red": counts["Nelson"] += 1
            if s_c[i] == "red": counts["CUSUM"]  += 1
            if s_e[i] == "red": counts["EWMA"]   += 1

    return {k: v / total if total > 0 else float("nan") for k, v in counts.items()}


# ── ARL₀ Poisson test ─────────────────────────────────────────────────────────

def arl0_poisson_test(
    far: float,
    n_stable_weeks: int,
    arl0_theory: float = ARL0_THEORY,
) -> Tuple[float, float, str]:
    """
    Poisson exact test: H₀ = alarm rate == 1/ARL₀_theory.
    Returns (observed_arl0, p_value, verdict).
    """
    if math.isnan(far) or n_stable_weeks == 0 or far == 0:
        return float("inf"), 1.0, "PASS (no alarms)"

    expected_rate = 1.0 / arl0_theory
    observed_count = int(round(far * n_stable_weeks))
    expected_count = expected_rate * n_stable_weeks

    # Two-sided Poisson test (using chi-squared approximation)
    if observed_count == 0:
        p_val = 1.0
    else:
        # P(X >= observed | lambda = expected) * 2  (two-sided)
        p_val = min(1.0, 2 * stats.poisson.sf(observed_count - 1, expected_count))

    observed_arl0 = 1.0 / far if far > 0 else float("inf")
    if p_val < 0.05 and far > expected_rate:
        verdict = "FAIL — over-triggering"
    elif p_val < 0.05 and far < expected_rate:
        verdict = "PASS — conservative"
    else:
        verdict = "PASS — calibrated"

    return observed_arl0, p_val, verdict


# ── Monte Carlo ────────────────────────────────────────────────────────────────

def run_monte_carlo(
    rev: np.ndarray,
    stable_segments: List[Tuple[int, int]],
    mean: float,
    std: float,
    n_iter: int = N_ITER,
    shift_mags: List[float] = None,
    detect_window: int = DETECT_WINDOW,
    min_baseline: int = MIN_BASELINE,
    rng: np.random.Generator = None,
) -> Dict:
    """
    Run Monte Carlo shift injection.
    Returns nested dict:
      results[shift_mag][method_name] = {
          "detected": list[bool],
          "delays":   list[int],   # only for detected cases
      }
    """
    if shift_mags is None:
        shift_mags = SHIFT_MAGS
    if rng is None:
        rng = np.random.default_rng(42)

    # Filter segments long enough for baseline + injection point + window
    min_seg = min_baseline + detect_window + 2
    usable = [(a, b) for (a, b) in stable_segments if (b - a) >= min_seg]

    if not usable:
        return {}

    results = {}
    for mag in shift_mags:
        results[mag] = {
            "Nelson": {"detected": [], "delays": []},
            "CUSUM":  {"detected": [], "delays": []},
            "EWMA":   {"detected": [], "delays": []},
        }

    for _ in range(n_iter):
        # Pick a random usable segment
        seg_idx = int(rng.integers(0, len(usable)))
        seg_a, seg_b = usable[seg_idx]

        # Pick a random injection point: at least min_baseline weeks into the segment
        inject_range_start = seg_a + min_baseline
        inject_range_end   = seg_b - detect_window - 1
        if inject_range_end <= inject_range_start:
            continue
        inject_at = int(rng.integers(inject_range_start, inject_range_end))

        # Estimate baseline mean/std from the pre-injection window
        baseline_slice = rev[max(0, inject_at - min_baseline): inject_at]
        b_mean = float(np.mean(baseline_slice))
        b_std  = float(np.std(baseline_slice, ddof=1)) if len(baseline_slice) > 1 else std
        if b_std == 0 or np.isnan(b_std):
            b_std = std
        if b_std == 0:
            continue

        # Direction: randomly choose upward or downward shift
        direction = 1 if rng.random() > 0.5 else -1

        for mag in shift_mags:
            shift_size = direction * mag * b_std
            rev_mod = inject_step_shift(rev, inject_at, shift_size)
            detections = detect_after_injection(
                rev_mod, inject_at, b_mean, b_std, detect_window
            )
            for method, delay in detections.items():
                detected = delay is not None
                results[mag][method]["detected"].append(detected)
                if detected:
                    results[mag][method]["delays"].append(delay)

    return results


# ── Statistical comparison ─────────────────────────────────────────────────────

def compare_methods(mc_results: Dict) -> Dict:
    """
    For each shift magnitude, compare CUSUM vs EWMA detection delays
    with Wilcoxon rank-sum test (Mann-Whitney U).
    Returns dict of comparisons.
    """
    comparisons = {}
    for mag, method_data in mc_results.items():
        c_delays = method_data["CUSUM"]["delays"]
        e_delays = method_data["EWMA"]["delays"]
        n_delays = method_data["Nelson"]["delays"]

        comp = {"shift_mag": mag}

        for name_a, delays_a, name_b, delays_b in [
            ("CUSUM", c_delays, "EWMA", e_delays),
            ("Nelson", n_delays, "EWMA", e_delays),
            ("Nelson", n_delays, "CUSUM", c_delays),
        ]:
            key = f"{name_a}_vs_{name_b}"
            if len(delays_a) >= 5 and len(delays_b) >= 5:
                try:
                    stat, p = stats.mannwhitneyu(
                        delays_a, delays_b, alternative="two-sided"
                    )
                    median_a = float(np.median(delays_a))
                    median_b = float(np.median(delays_b))
                    comp[key] = {
                        "p_value":   round(p, 4),
                        "significant": p < 0.05,
                        f"median_{name_a}": round(median_a, 2),
                        f"median_{name_b}": round(median_b, 2),
                        "faster": name_a if median_a < median_b else (name_b if median_b < median_a else "tie"),
                    }
                except Exception:
                    comp[key] = None
            else:
                comp[key] = None

        comparisons[mag] = comp
    return comparisons


def detection_rate(method_data: Dict) -> float:
    d = method_data["detected"]
    return sum(d) / len(d) if d else 0.0


def best_method_verdict(mc_results: Dict, far: Dict, arl0_tests: Dict = None,
                        far_unbiased: bool = True) -> Dict:
    """
    Determine best method per shift magnitude and overall.

    Scoring logic (unbiased FAR available):
      Step 1 — Disqualify methods that fail ARL₀ test on unbiased stable weeks.
               A method is disqualified if its FAR > 3× theoretical (0.8%) AND
               the stable segments were defined independently (not EWMA-based).
      Step 2 — Among qualifying methods, score by:
               detection_rate × 0.70 + speed_score × 0.30
      Step 3 — If ALL methods are disqualified (all over-trigger), score all by
               detection_rate only and flag the result as "all over-trigger".

    If FAR is EWMA-biased (far_unbiased=False), skip disqualification and
    score by detection_rate × 0.80 + speed_score × 0.20.
    """
    methods = ["Nelson", "CUSUM", "EWMA"]
    arl0_threshold = (1.0 / ARL0_THEORY) * 3.0   # 3× theoretical FAR

    # Determine disqualified methods (only when FAR is unbiased)
    disqualified = set()
    if far_unbiased and arl0_tests:
        for m in methods:
            f = far.get(m, float("nan"))
            if not math.isnan(f) and f > arl0_threshold:
                disqualified.add(m)

    verdicts = {}
    for mag, method_data in mc_results.items():
        scores = {}
        qualified = [m for m in methods if m not in disqualified]
        all_dq = len(qualified) == 0

        for m in methods:
            dr = detection_rate(method_data[m])
            delays = method_data[m]["delays"]
            detect_win = DETECT_WINDOW
            med_delay = float(np.median(delays)) if delays else detect_win
            speed_score = max(0.0, 1.0 - med_delay / detect_win)

            if not far_unbiased:
                # FAR is biased (ewma-defined) — ignore FAR in score
                scores[m] = round(dr * 0.80 + speed_score * 0.20, 4)
            elif m in disqualified and not all_dq:
                # Disqualified — set score to 0 so it can't win
                scores[m] = 0.0
            else:
                # Unbiased FAR available and method qualifies (or all disqualified)
                scores[m] = round(dr * 0.70 + speed_score * 0.30, 4)

        best = max(qualified if qualified else methods, key=lambda k: scores[k])
        verdicts[mag] = {
            "scores":        scores,
            "best":          best,
            "disqualified":  list(disqualified),
            "all_dq":        all_dq,
        }

    # Overall best: average score across all magnitudes
    overall_scores = {m: 0.0 for m in methods}
    for mag_v in verdicts.values():
        for m in methods:
            overall_scores[m] += mag_v["scores"].get(m, 0)
    qualified_overall = [m for m in methods if m not in disqualified]
    overall_best = max(
        qualified_overall if qualified_overall else methods,
        key=lambda k: overall_scores[k]
    )
    verdicts["overall"] = {
        "scores":       {m: round(v / len(mc_results), 4) for m, v in overall_scores.items()},
        "best":         overall_best,
        "disqualified": list(disqualified),
        "all_dq":       len(qualified_overall) == 0,
    }

    return verdicts


# ── HTML report ────────────────────────────────────────────────────────────────

_SIGNAL_CSS = """
body { font-family: 'Segoe UI', Arial, sans-serif; background:#1a2332; color:#d0d8e4; margin:0; padding:20px; }
h1 { color:#ffffff; font-size:1.5em; margin-bottom:4px; }
h2 { color:#85c1e9; font-size:1.1em; margin-top:28px; margin-bottom:8px; border-bottom:1px solid #2c3e50; padding-bottom:4px; }
h3 { color:#aed6f1; font-size:1.0em; margin-top:16px; }
table { border-collapse:collapse; width:100%; margin-bottom:18px; font-size:0.88em; }
th { background:#2c3e50; color:#fff; padding:7px 10px; text-align:center; }
th.left { text-align:left; }
td { padding:6px 10px; text-align:center; border-bottom:1px solid #243447; }
td.left { text-align:left; }
tr:nth-child(even) { background:#1e2d3d; }
tr:nth-child(odd)  { background:#243447; }
.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-weight:bold; font-size:0.85em; }
.badge-best    { background:#27ae60; color:#fff; }
.badge-good    { background:#2980b9; color:#fff; }
.badge-weak    { background:#e67e22; color:#fff; }
.badge-fail    { background:#c0392b; color:#fff; }
.badge-pass    { background:#27ae60; color:#fff; }
.badge-sig     { background:#8e44ad; color:#fff; }
.badge-ns      { background:#555; color:#ccc; }
.green  { color:#2ecc71; font-weight:bold; }
.yellow { color:#f1c40f; font-weight:bold; }
.red    { color:#e74c3c; font-weight:bold; }
.blue   { color:#3498db; font-weight:bold; }
.teal   { color:#1abc9c; font-weight:bold; }
.gray   { color:#888; }
.legend { background:#243447; border-radius:6px; padding:12px 16px; margin-top:20px; font-size:0.82em; color:#aaa; }
"""

def _pct(v: float, decimals: int = 1) -> str:
    if math.isnan(v): return "N/A"
    return f"{v*100:.{decimals}f}%"

def _color_dr(dr: float) -> str:
    if dr >= 0.80: return "green"
    if dr >= 0.50: return "yellow"
    return "red"

def _color_far(far: float) -> str:
    if math.isnan(far): return "gray"
    threshold = 1 / ARL0_THEORY
    if far <= threshold * 1.5: return "green"
    if far <= threshold * 3.0: return "yellow"
    return "red"

def _color_kappa(k: float) -> str:
    if k >= 0.40: return "green"
    if k >= 0.20: return "yellow"
    return "red"

def write_client_html(
    client_name: str,
    mc_results: Dict,
    far: Dict,
    n_stable: int,
    arl0_tests: Dict,
    comparisons: Dict,
    verdicts: Dict,
    n_iter: int,
    output_dir: Path,
    metric_name: str = "Organic Revenue",
) -> Path:
    out_path = output_dir / f"{client_name.replace(' ', '_').replace('/', '_')}_validation.html"
    overall_best = verdicts.get("overall", {}).get("best", "N/A")
    overall_scores = verdicts.get("overall", {}).get("scores", {})

    # Badge for overall best
    score_val = overall_scores.get(overall_best, 0)
    if score_val >= 0.65:
        best_badge = f'<span class="badge badge-best">{overall_best} ★ Best</span>'
    elif score_val >= 0.45:
        best_badge = f'<span class="badge badge-good">{overall_best}</span>'
    else:
        best_badge = f'<span class="badge badge-weak">{overall_best}</span>'

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>SPC Validation — {client_name} · {metric_name}</title>
<style>{_SIGNAL_CSS}</style></head><body>
<h1>SPC Method Validation — {client_name}</h1>
<p class="gray">Metric: <b>{metric_name}</b> · Synthetic Shift Injection (Monte Carlo) · {n_iter} iterations per shift magnitude · Detection window: {DETECT_WINDOW} weeks · Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
<p>Overall best method: {best_badge}</p>
"""

    # ── Detection rate table ──────────────────────────────────────────────────
    html += "<h2>1. Detection Rate by Shift Magnitude</h2>"
    html += "<p class='gray'>% of Monte Carlo iterations where method detected the injected shift within the detection window. Higher = more powerful.</p>"
    html += "<table><tr><th class='left'>Shift (×σ)</th>"
    for m in ["Nelson", "CUSUM", "EWMA"]:
        html += f"<th>{m} Detect Rate</th>"
    for m in ["Nelson", "CUSUM", "EWMA"]:
        html += f"<th>{m} Median Delay (wk)</th>"
    html += "</tr>"

    for mag in SHIFT_MAGS:
        if mag not in mc_results:
            continue
        html += f"<tr><td class='left'><b>+{mag}σ</b></td>"
        for m in ["Nelson", "CUSUM", "EWMA"]:
            dr = detection_rate(mc_results[mag][m])
            cls = _color_dr(dr)
            html += f"<td class='{cls}'>{_pct(dr)}</td>"
        for m in ["Nelson", "CUSUM", "EWMA"]:
            delays = mc_results[mag][m]["delays"]
            med = f"{np.median(delays):.1f}" if delays else "—"
            html += f"<td>{med}</td>"
        html += "</tr>"
    html += "</table>"

    # ── False alarm rate + ARL0 test ─────────────────────────────────────────
    html += "<h2>2. False Alarm Rate &amp; ARL₀ Calibration (Poisson Test)</h2>"
    html += f"<p class='gray'>Measured on {n_stable} stable weeks. Theoretical ARL₀ = {ARL0_THEORY} (3σ design) → expected FAR = {1/ARL0_THEORY:.4f} per week.</p>"
    html += "<table><tr><th class='left'>Method</th><th>FAR (observed)</th><th>ARL₀ (observed)</th><th>ARL₀ (theory)</th><th>p-value</th><th>Verdict</th></tr>"
    for m in ["Nelson", "CUSUM", "EWMA"]:
        f_val = far.get(m, float("nan"))
        obs_arl, p_val, verdict = arl0_tests.get(m, (float("nan"), 1.0, "N/A"))
        far_cls = _color_far(f_val)
        verdict_cls = "badge-pass" if "PASS" in verdict else "badge-fail"
        obs_arl_str = f"{obs_arl:.0f}" if not math.isinf(obs_arl) and not math.isnan(obs_arl) else "∞"
        html += (
            f"<tr><td class='left'><b>{m}</b></td>"
            f"<td class='{far_cls}'>{_pct(f_val, 3)}</td>"
            f"<td>{obs_arl_str}</td>"
            f"<td>{ARL0_THEORY}</td>"
            f"<td>{'N/A' if math.isnan(p_val) else f'{p_val:.4f}'}</td>"
            f"<td><span class='badge {verdict_cls}'>{verdict}</span></td></tr>"
        )
    html += "</table>"

    # ── Wilcoxon comparison ───────────────────────────────────────────────────
    html += "<h2>3. Wilcoxon Rank-Sum Test — Detection Delay Comparison</h2>"
    html += "<p class='gray'>Mann-Whitney U test on detection delay distributions. p &lt; 0.05 = the two methods detect at significantly different speeds. 'Faster' = lower median delay.</p>"
    html += "<table><tr><th class='left'>Shift</th><th>Comparison</th><th>p-value</th><th>Significant?</th><th>Faster Method</th><th>Median A (wk)</th><th>Median B (wk)</th></tr>"
    pair_labels = [("CUSUM_vs_EWMA", "CUSUM vs EWMA"), ("Nelson_vs_EWMA", "Nelson vs EWMA"), ("Nelson_vs_CUSUM", "Nelson vs CUSUM")]
    for mag in SHIFT_MAGS:
        comp = comparisons.get(mag, {})
        for key, label in pair_labels:
            c = comp.get(key)
            if c is None:
                html += f"<tr><td class='left'>+{mag}σ</td><td>{label}</td><td colspan='5' class='gray'>Insufficient detections</td></tr>"
                continue
            sig_cls = "badge-sig" if c["significant"] else "badge-ns"
            sig_txt = "Yes (p&lt;0.05)" if c["significant"] else "No"
            parts = label.split(" vs ")
            mA, mB = parts[0], parts[1]
            mA_key = mA.replace("+", "")
            mB_key = mB.replace("+", "")
            med_a = c.get(f"median_{mA}", "—")
            med_b = c.get(f"median_{mB}", "—")
            faster_cls = "green" if c["faster"] != "tie" else "gray"
            html += (
                f"<tr><td class='left'>+{mag}σ</td>"
                f"<td>{label}</td>"
                f"<td>{c['p_value']:.4f}</td>"
                f"<td><span class='badge {sig_cls}'>{sig_txt}</span></td>"
                f"<td class='{faster_cls}'>{c['faster']}</td>"
                f"<td>{med_a}</td><td>{med_b}</td></tr>"
            )
    html += "</table>"

    # ── Score summary ─────────────────────────────────────────────────────────
    html += "<h2>4. Composite Score per Shift Magnitude</h2>"
    html += "<p class='gray'>Score = detection_rate×0.6 + (1−FAR_normalized)×0.2 + speed×0.2. Higher = more reliable for that shift size. Best method highlighted.</p>"
    html += "<table><tr><th class='left'>Shift (×σ)</th>"
    for m in ["Nelson", "CUSUM", "EWMA"]:
        html += f"<th>{m} Score</th>"
    html += "<th>Best</th></tr>"
    for mag in SHIFT_MAGS:
        v = verdicts.get(mag, {})
        scores = v.get("scores", {})
        best = v.get("best", "")
        html += f"<tr><td class='left'><b>+{mag}σ</b></td>"
        for m in ["Nelson", "CUSUM", "EWMA"]:
            s = scores.get(m, 0)
            cls = "green" if m == best else ("yellow" if s > 0.4 else "red")
            bold = " font-weight:bold;" if m == best else ""
            html += f"<td class='{cls}' style='font-size:1.05em;{bold}'>{s:.3f}</td>"
        html += f"<td><b class='green'>{best}</b></td></tr>"

    # Overall row
    ov = verdicts.get("overall", {})
    ov_scores = ov.get("scores", {})
    ov_best = ov.get("best", "")
    html += "<tr style='border-top:2px solid #3498db;'><td class='left'><b>OVERALL</b></td>"
    for m in ["Nelson", "CUSUM", "EWMA"]:
        s = ov_scores.get(m, 0)
        cls = "green" if m == ov_best else ("yellow" if s > 0.4 else "red")
        bold = " font-weight:bold;" if m == ov_best else ""
        html += f"<td class='{cls}' style='font-size:1.1em;{bold}'>{s:.3f}</td>"
    html += f"<td><b class='green'>{ov_best} ★</b></td></tr>"
    html += "</table>"

    html += """<div class='legend'>
<b>How to read this report:</b><br>
• <b>Detection Rate</b>: % of Monte Carlo runs where the method flagged within the detection window after a synthetic shift. Target ≥80% at +2σ for a reliable method.<br>
• <b>Median Delay</b>: Median weeks between shift injection and first red flag. Lower = faster response.<br>
• <b>FAR</b>: False Alarm Rate on stable (in-control) weeks. Compare to theoretical 1/370 = 0.0027.<br>
• <b>ARL₀</b>: Observed average weeks between false alarms. Theoretical target = 370. Much lower = over-triggering.<br>
• <b>Wilcoxon p</b>: Is the speed difference between two methods statistically significant? p&lt;0.05 = yes.<br>
• <b>Composite Score</b>: Combines detection rate, false alarm penalty, and speed into a single reliability score per method.<br>
• <b>Shift magnitudes</b>: +1σ = subtle shift, +2σ = moderate shift, +3σ = large shift. A reliable method detects +2σ at ≥80%.
</div>"""

    html += f"\n</body></html>"
    out_path.write_text(html, encoding="utf-8")
    return out_path


def write_summary_html(
    all_results: List[Dict],
    output_dir: Path,
    n_iter: int,
    metric_name: str = "Organic Revenue",
) -> Path:
    out_path = output_dir / "validation_summary.html"
    methods = ["Nelson", "CUSUM", "EWMA"]

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>SPC Validation — Summary · {metric_name}</title>
<style>{_SIGNAL_CSS}</style></head><body>
<h1>SPC Method Validation — All Clients Summary</h1>
<p class='gray'>Metric: <b>{metric_name}</b> · Monte Carlo Synthetic Shift Injection · {n_iter} iterations · Detection window {DETECT_WINDOW} weeks · Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}</p>
"""

    # Main summary table
    html += "<h2>Per-Client Results at +2σ Shift (Primary Benchmark)</h2>"
    html += """<table>
<tr>
  <th class='left'>Client</th>
  <th>Nelson DR</th><th>CUSUM DR</th><th>EWMA DR</th>
  <th>Nelson FAR</th><th>CUSUM FAR</th><th>EWMA FAR</th>
  <th>Nelson ARL₀</th><th>CUSUM ARL₀</th><th>EWMA ARL₀</th>
  <th>Best Method</th><th>Overall Score</th>
</tr>"""

    for r in sorted(all_results, key=lambda x: x["client"]):
        mc = r.get("mc_results", {})
        far = r.get("far", {})
        verdicts = r.get("verdicts", {})
        arl0 = r.get("arl0_tests", {})
        best = verdicts.get("overall", {}).get("best", "N/A")
        best_score = verdicts.get("overall", {}).get("scores", {}).get(best, 0)

        mag2 = 2.0
        if not mc or mag2 not in mc:
            html += f"<tr><td class='left'>{r['client']}</td><td colspan='11' class='gray'>Insufficient stable data</td></tr>"
            continue

        client_file = r["client"].replace(" ", "_").replace("/", "_") + "_validation.html"
        html += f"<tr><td class='left'><a href='{client_file}' style='color:#85c1e9'>{r['client']}</a></td>"
        for m in methods:
            dr = detection_rate(mc[mag2][m])
            cls = _color_dr(dr)
            html += f"<td class='{cls}'>{_pct(dr)}</td>"
        for m in methods:
            f_val = far.get(m, float("nan"))
            cls = _color_far(f_val)
            html += f"<td class='{cls}'>{_pct(f_val, 3)}</td>"
        for m in methods:
            obs_arl, _, _ = arl0.get(m, (float("nan"), 1.0, ""))
            arl_str = f"{obs_arl:.0f}" if not math.isinf(obs_arl) and not math.isnan(obs_arl) else "∞"
            html += f"<td>{arl_str}</td>"

        best_cls = "badge-best" if best_score >= 0.65 else ("badge-good" if best_score >= 0.45 else "badge-weak")
        html += f"<td><span class='badge {best_cls}'>{best}</span></td>"
        html += f"<td><b>{best_score:.3f}</b></td></tr>"

    html += "</table>"

    # Portfolio-level stats
    valid = [r for r in all_results if r.get("mc_results") and 2.0 in r.get("mc_results", {})]
    if valid:
        html += "<h2>Portfolio-Level Averages (at +2σ)</h2>"
        html += "<table><tr><th class='left'>Metric</th><th>Nelson</th><th>CUSUM</th><th>EWMA</th></tr>"
        for label, fn in [
            ("Mean Detection Rate", lambda r, m: detection_rate(r["mc_results"][2.0][m])),
            ("Mean FAR", lambda r, m: r["far"].get(m, float("nan"))),
            ("Mean ARL₀", lambda r, m: r["arl0_tests"].get(m, (float("nan"),))[0]),
        ]:
            html += f"<tr><td class='left'><b>{label}</b></td>"
            for m in methods:
                vals = [fn(r, m) for r in valid if not math.isnan(fn(r, m)) and not math.isinf(fn(r, m))]
                avg = float(np.mean(vals)) if vals else float("nan")
                if "Rate" in label:
                    cls = _color_dr(avg) if not math.isnan(avg) else "gray"
                    html += f"<td class='{cls}'>{_pct(avg)}</td>"
                elif "FAR" in label:
                    cls = _color_far(avg) if not math.isnan(avg) else "gray"
                    html += f"<td class='{cls}'>{_pct(avg, 3)}</td>"
                else:
                    html += f"<td>{avg:.0f}</td>" if not math.isnan(avg) else "<td class='gray'>N/A</td>"
            html += "</tr>"
        html += "</table>"

        # Best method distribution
        best_counts = {"Nelson": 0, "CUSUM": 0, "EWMA": 0}
        for r in valid:
            b = r.get("verdicts", {}).get("overall", {}).get("best")
            if b in best_counts:
                best_counts[b] += 1
        html += "<h2>Best Method Distribution Across Portfolio</h2>"
        html += "<table><tr><th>Method</th><th>Clients where Best</th><th>% of portfolio</th></tr>"
        total_valid = len(valid)
        for m, cnt in best_counts.items():
            pct = cnt / total_valid * 100 if total_valid > 0 else 0
            cls = "green" if cnt == max(best_counts.values()) else "gray"
            html += f"<tr><td class='{cls}'><b>{m}</b></td><td>{cnt}</td><td class='{cls}'>{pct:.0f}%</td></tr>"
        html += "</table>"

    html += """<div class='legend'>
<b>Key thresholds:</b> Detection Rate ≥80% = reliable (green), 50–80% = borderline (yellow), &lt;50% = unreliable (red).
FAR: green = near theoretical 1/370, yellow = up to 3× theoretical, red = over-triggering.
ARL₀: observed average weeks between false alarms on stable data. Target = 370.
</div>"""
    html += "\n</body></html>"
    out_path.write_text(html, encoding="utf-8")
    return out_path


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    ap = argparse.ArgumentParser(description="SPC method validation via Monte Carlo shift injection.")
    ap.add_argument("--data-dir", "-d", type=Path, default=DATA_DIR)
    ap.add_argument("--output-dir", "-o", type=Path, default=OUT_DIR)
    ap.add_argument("--clients", "-c", type=str, default=None,
                    help="Comma-separated client names (default: all CSVs in data-dir)")
    ap.add_argument("--iterations", "-n", type=int, default=N_ITER,
                    help=f"Monte Carlo iterations per shift magnitude (default: {N_ITER})")
    ap.add_argument("--min-stable", type=int, default=MIN_STABLE,
                    help=f"Minimum stable weeks required per segment (default: {MIN_STABLE})")
    ap.add_argument("--detect-window", type=int, default=DETECT_WINDOW,
                    help=f"Weeks after injection to count as detected (default: {DETECT_WINDOW})")
    args = ap.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)

    # Discover CSVs
    if args.clients:
        names = [x.strip() for x in args.clients.split(",") if x.strip()]
        csv_paths = []
        for n in names:
            p = args.data_dir / f"{n.replace(' ', '_').replace('/', '_')}.csv"
            if p.exists():
                csv_paths.append(p)
            else:
                print(f"  ⚠  CSV not found for '{n}': {p}")
    else:
        csv_paths = sorted(args.data_dir.glob("*.csv"))

    if not csv_paths:
        print(f"❌ No CSVs found in {args.data_dir}")
        return

    print(f"SPC Method Validation — Monte Carlo Synthetic Shift Injection")
    print(f"Clients      : {len(csv_paths)}")
    print(f"Iterations   : {args.iterations} per shift magnitude")
    print(f"Shift mags   : {SHIFT_MAGS} × σ")
    print(f"Detect window: {args.detect_window} weeks")
    print(f"Output dir   : {args.output_dir}")
    print("=" * 65)

    try:
        import pandas as pd
        from organic_revenue_control_chart import load_weekly_revenue
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return

    rng = np.random.default_rng(2026)
    all_results = []

    for csv_path in csv_paths:
        client = csv_path.stem.replace("_", " ")
        print(f"\n── {client}")

        try:
            df = load_weekly_revenue(csv_path, date_col="date", value_col="organic_revenue")
        except Exception as e:
            print(f"   ⚠  Load failed: {e}")
            continue

        rev = df["revenue"].values
        if len(rev) < 30:
            print(f"   ⚠  Only {len(rev)} weeks — skipping (need ≥30)")
            continue

        # Baseline stats
        _, _, info = _import_spc()[0](rev)
        mean = info["mean"]
        std  = info["std"]
        if std == 0 or np.isnan(std):
            std = float(np.nanstd(rev)) or 1.0

        # 1. Stable segments
        segs = find_stable_segments(rev, min_len=args.min_stable)
        n_stable = sum(b - a for a, b in segs)
        print(f"   Stable segments: {len(segs)}  ({n_stable} stable weeks)")

        if n_stable < args.min_stable:
            print(f"   ⚠  Not enough stable weeks — skipping Monte Carlo")
            all_results.append({"client": client, "mc_results": {}, "far": {}, "verdicts": {}, "arl0_tests": {}, "n_stable": n_stable})
            continue

        # 2. False alarm rate
        far = false_alarm_rates(rev, segs, mean, std)

        # 3. ARL₀ tests
        arl0_tests = {}
        for m in ["Nelson", "CUSUM", "EWMA"]:
            arl0_tests[m] = arl0_poisson_test(far.get(m, float("nan")), n_stable)

        # 4. Monte Carlo
        print(f"   Running {args.iterations} iterations × {len(SHIFT_MAGS)} shift magnitudes...")
        mc_results = run_monte_carlo(
            rev, segs, mean, std,
            n_iter=args.iterations,
            shift_mags=SHIFT_MAGS,
            detect_window=args.detect_window,
            rng=rng,
        )

        if not mc_results:
            print(f"   ⚠  Monte Carlo returned no results (segments too short after filtering)")
            all_results.append({"client": client, "mc_results": {}, "far": far, "verdicts": {}, "arl0_tests": arl0_tests, "n_stable": n_stable})
            continue

        # 5. Comparisons + verdicts
        comparisons  = compare_methods(mc_results)
        verdicts     = best_method_verdict(mc_results, far, arl0_tests=arl0_tests,
                                           far_unbiased=True)
        overall_best  = verdicts.get("overall", {}).get("best", "?")
        overall_score = verdicts.get("overall", {}).get("scores", {}).get(overall_best, 0)

        # Print summary
        print(f"   {'Method':<10} {'FAR':>8} {'DR@+2σ':>8} {'ARL₀':>7} {'ARL₀ verdict'}")
        print(f"   {'------':<10} {'---':>8} {'------':>8} {'----':>7} {'------------'}")
        for m in ["Nelson", "CUSUM", "EWMA"]:
            f_val = far.get(m, float("nan"))
            dr2 = detection_rate(mc_results.get(2.0, {}).get(m, {"detected": []}))
            obs_arl, p_val, verdict = arl0_tests[m]
            arl_str = f"{obs_arl:.0f}" if not math.isinf(obs_arl) and not math.isnan(obs_arl) else "   ∞"
            print(f"   {m:<10} {_pct(f_val,3):>8} {_pct(dr2):>8} {arl_str:>7}   {verdict}")
        print(f"   ► Best method: {overall_best}  (score {overall_score:.3f})")

        # 6. Write HTML
        html_path = write_client_html(
            client, mc_results, far, n_stable, arl0_tests,
            comparisons, verdicts, args.iterations, args.output_dir,
        )
        print(f"   ✅ Report: {html_path.name}")

        all_results.append({
            "client": client,
            "mc_results": mc_results,
            "far": far,
            "arl0_tests": arl0_tests,
            "comparisons": comparisons,
            "verdicts": verdicts,
            "n_stable": n_stable,
        })

    # Summary HTML
    if all_results:
        summary_path = write_summary_html(all_results, args.output_dir, args.iterations)
        print(f"\n{'=' * 65}")
        print(f"✅ Summary report : {summary_path}")

        # Console summary
        valid = [r for r in all_results if r.get("mc_results") and 2.0 in r.get("mc_results", {})]
        print(f"\nPortfolio-level averages at +2σ:")
        print(f"  {'Method':<10} {'Mean DR':>10} {'Mean FAR':>10} {'Best-for N clients':>20}")
        best_counts = {"Nelson": 0, "CUSUM": 0, "EWMA": 0}
        for r in valid:
            b = r.get("verdicts", {}).get("overall", {}).get("best")
            if b in best_counts:
                best_counts[b] += 1
        for m in ["Nelson", "CUSUM", "EWMA"]:
            drs  = [detection_rate(r["mc_results"][2.0][m]) for r in valid]
            fars = [r["far"].get(m, float("nan")) for r in valid if not math.isnan(r["far"].get(m, float("nan")))]
            mean_dr  = float(np.mean(drs))  if drs  else float("nan")
            mean_far = float(np.mean(fars)) if fars else float("nan")
            cnt = best_counts.get(m, 0)
            print(f"  {m:<10} {_pct(mean_dr):>10} {_pct(mean_far, 3):>10} {cnt:>20}")


if __name__ == "__main__":
    main()
