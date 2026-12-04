"""
Nelson rules — process control checks for out-of-control or non-random conditions.

Applies the 8 Nelson rules (Lloyd S. Nelson, 1984) to a control chart series:
values plotted in order; rules use the mean and standard deviation of the samples.

Usage:
  python nelson_rules.py                    # demo with random data
  python nelson_rules.py --file data.csv --col "Revenue"   # from CSV column
  python nelson_rules.py --values 1,2,3,4,5,...            # from list
"""

import argparse
from pathlib import Path
from typing import List, Tuple, Optional, Union

import numpy as np

# Optional pandas for CSV input
try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


def _mean_std(data: np.ndarray) -> Tuple[float, float]:
    """Sample mean and standard deviation (ddof=1)."""
    if len(data) == 0:
        return float("nan"), float("nan")
    return float(np.mean(data)), float(np.std(data, ddof=1)) if len(data) > 1 else (float(np.mean(data)), 0.0)


def rule1_one_point_beyond_3_sigma(
    values: np.ndarray, mean: float, std: float
) -> List[Tuple[int, float, str]]:
    """Rule 1: One point is more than 3 standard deviations from the mean."""
    if std == 0 or np.isnan(std):
        return []
    violations = []
    for i, x in enumerate(values):
        z = (x - mean) / std if std != 0 else 0
        if abs(z) > 3:
            side = "above" if z > 0 else "below"
            violations.append((i, x, f"point {i + 1} is {abs(z):.2f}σ {side} mean"))
    return violations


def rule2_n_points_same_side(
    values: np.ndarray, mean: float, n: int = 9
) -> List[Tuple[int, str]]:
    """Rule 2: N (or more) points in a row on the same side of the mean."""
    violations = []
    i = 0
    while i <= len(values) - n:
        window = values[i : i + n]
        above = np.sum(window > mean)
        below = np.sum(window < mean)
        if above == n or below == n:
            side = "above" if above == n else "below"
            violations.append((i, f"{n}+ points in a row {side} mean (starting at point {i + 1})"))
            i += n  # skip past this run
        else:
            i += 1
    return violations


def rule3_n_points_trend(
    values: np.ndarray, n: int = 6
) -> List[Tuple[int, str]]:
    """Rule 3: N (or more) points in a row continually increasing or decreasing."""
    violations = []
    i = 0
    while i <= len(values) - n:
        window = values[i : i + n]
        diffs = np.diff(window)
        if np.all(diffs > 0):
            violations.append((i, f"{n}+ points strictly increasing (starting at point {i + 1})"))
            i += n
        elif np.all(diffs < 0):
            violations.append((i, f"{n}+ points strictly decreasing (starting at point {i + 1})"))
            i += n
        else:
            i += 1
    return violations


def rule4_fourteen_alternating(
    values: np.ndarray, n: int = 14
) -> List[Tuple[int, str]]:
    """Rule 4: N (or more) points in a row alternate in direction (up, down, up, down...)."""
    violations = []
    i = 0
    while i <= len(values) - n:
        window = values[i : i + n]
        diffs = np.diff(window)
        # Alternating: +, -, +, -, ... or -, +, -, +, ... (compare pairs so lengths match)
        k = min(len(diffs[0::2]), len(diffs[1::2]))
        if k >= 1:
            alt1 = np.all((diffs[0::2][:k] > 0) & (diffs[1::2][:k] < 0))
            alt2 = np.all((diffs[0::2][:k] < 0) & (diffs[1::2][:k] > 0))
        else:
            alt1 = alt2 = False
        if alt1 or alt2:
            violations.append((i, f"{n}+ points alternating in direction (starting at point {i + 1})"))
            i += n
        else:
            i += 1
    return violations


def rule5_two_of_three_beyond_2_sigma(
    values: np.ndarray, mean: float, std: float,
    window_size: int = 3, k: int = 2, sigma: float = 2.0
) -> List[Tuple[int, str]]:
    """Rule 5: Two (or three) out of three points > 2σ from mean in the same direction."""
    if std == 0 or np.isnan(std):
        return []
    violations = []
    for i in range(len(values) - window_size + 1):
        window = values[i : i + window_size]
        above = np.sum(window > mean + sigma * std)
        below = np.sum(window < mean - sigma * std)
        if above >= k:
            violations.append((i, f"{k}+ of {window_size} points > {sigma}σ above mean (at point {i + 1})"))
        if below >= k:
            violations.append((i, f"{k}+ of {window_size} points > {sigma}σ below mean (at point {i + 1})"))
    return violations


def rule6_four_of_five_beyond_1_sigma(
    values: np.ndarray, mean: float, std: float,
    window_size: int = 5, k: int = 4, sigma: float = 1.0
) -> List[Tuple[int, str]]:
    """Rule 6: Four (or five) out of five points > 1σ from mean in the same direction."""
    if std == 0 or np.isnan(std):
        return []
    violations = []
    for i in range(len(values) - window_size + 1):
        window = values[i : i + window_size]
        above = np.sum(window > mean + sigma * std)
        below = np.sum(window < mean - sigma * std)
        if above >= k:
            violations.append((i, f"{k}+ of {window_size} points > {sigma}σ above mean (at point {i + 1})"))
        if below >= k:
            violations.append((i, f"{k}+ of {window_size} points > {sigma}σ below mean (at point {i + 1})"))
    return violations


def rule7_fifteen_within_1_sigma(
    values: np.ndarray, mean: float, std: float, n: int = 15
) -> List[Tuple[int, str]]:
    """Rule 7: Fifteen points in a row all within 1σ of the mean (either side)."""
    if std == 0 or np.isnan(std):
        return []
    violations = []
    i = 0
    while i <= len(values) - n:
        window = values[i : i + n]
        if np.all(np.abs(window - mean) <= std):
            violations.append((i, f"{n} points in a row within 1σ of mean (starting at point {i + 1})"))
            i += n
        else:
            i += 1
    return violations


def rule8_eight_none_within_1_sigma_both_sides(
    values: np.ndarray, mean: float, std: float, n: int = 8
) -> List[Tuple[int, str]]:
    """Rule 8: Eight points in a row, none within 1σ of mean, and points on both sides of mean."""
    if std == 0 or np.isnan(std):
        return []
    violations = []
    for i in range(len(values) - n + 1):
        window = values[i : i + n]
        within_band = np.abs(window - mean) <= std
        if np.any(within_band):
            continue
        above = np.sum(window > mean)
        below = np.sum(window < mean)
        if above >= 1 and below >= 1:
            violations.append((i, f"{n} points in a row outside 1σ, both sides of mean (starting at point {i + 1})"))
    return violations


def run_nelson_rules(
    values: Union[List[float], np.ndarray],
    mean: Optional[float] = None,
    std: Optional[float] = None,
) -> dict:
    """
    Run all 8 Nelson rules on the series. Uses sample mean and std if not provided.

    Returns dict with keys: mean, std, n, rules (dict of rule_number -> list of violations).
    """
    data = np.asarray(values, dtype=float)
    n = len(data)
    if mean is None:
        mean, std = _mean_std(data)
    else:
        std = std if std is not None else (float(np.std(data, ddof=1)) if n > 1 else 0.0)

    results = {
        "mean": mean,
        "std": std,
        "n": n,
        "rules": {},
    }

    results["rules"][1] = rule1_one_point_beyond_3_sigma(data, mean, std)
    results["rules"][2] = rule2_n_points_same_side(data, mean, n=9)
    results["rules"][3] = rule3_n_points_trend(data, n=6)
    results["rules"][4] = rule4_fourteen_alternating(data, n=14)
    results["rules"][5] = rule5_two_of_three_beyond_2_sigma(data, mean, std)
    results["rules"][6] = rule6_four_of_five_beyond_1_sigma(data, mean, std)
    results["rules"][7] = rule7_fifteen_within_1_sigma(data, mean, std, n=15)
    results["rules"][8] = rule8_eight_none_within_1_sigma_both_sides(data, mean, std, n=8)

    return results


# Rule severity for control chart coloring: 1,2,3 = red (out of control); 4,5,6,7,8 = yellow (warning/small shift)
RED_RULES = {1, 2, 3}
YELLOW_RULES = {4, 5, 6, 7, 8}


def nelson_point_status(
    values: Union[List[float], np.ndarray],
    mean: Optional[float] = None,
    std: Optional[float] = None,
) -> Tuple[List[str], List[str], dict]:
    """
    For each point index, return status 'red', 'yellow', or 'in_control' and optional violation label.

    Returns:
      statuses: list of length n with 'red' | 'yellow' | 'in_control'
      labels: list of length n with short label (e.g. "Small Shift", "Out of control") or ""
      results: same dict as run_nelson_rules (mean, std, n, rules)
    """
    results = run_nelson_rules(values, mean=mean, std=std)
    data = np.asarray(values, dtype=float)
    n = len(data)
    red_indices = set()
    yellow_indices = set()
    label_by_index = {}

    def mark_red(start: int, length: int, msg: str) -> None:
        for j in range(start, min(start + length, n)):
            red_indices.add(j)
            label_by_index[j] = msg

    def mark_yellow(start: int, length: int, msg: str) -> None:
        for j in range(start, min(start + length, n)):
            yellow_indices.add(j)
            if j not in label_by_index:
                label_by_index[j] = msg

    # Rule 1: single point
    for v in results["rules"][1]:
        i = v[0]
        red_indices.add(i)
        label_by_index[i] = "Out of control (>3σ)"

    # Rule 2: 9 points
    for v in results["rules"][2]:
        mark_red(v[0], 9, "Run (9+ same side of mean)")

    # Rule 3: 6 points
    for v in results["rules"][3]:
        mark_red(v[0], 6, "Trend (6+ increasing/decreasing)")

    # Rules 4–8: yellow
    for v in results["rules"][4]:
        mark_yellow(v[0], 14, "Oscillation (14+ alternating)")
    for v in results["rules"][5]:
        mark_yellow(v[0], 3, "Small shift (2/3 beyond 2σ)")
    for v in results["rules"][6]:
        mark_yellow(v[0], 5, "Small shift (4/5 beyond 1σ)")
    for v in results["rules"][7]:
        mark_yellow(v[0], 15, "Too little variation")
    for v in results["rules"][8]:
        mark_yellow(v[0], 8, "Outside 1σ both sides")

    statuses = []
    labels = []
    for i in range(n):
        if i in red_indices:
            statuses.append("red")
            labels.append(label_by_index.get(i, "Out of control"))
        elif i in yellow_indices:
            statuses.append("yellow")
            labels.append(label_by_index.get(i, "Small shift"))
        else:
            statuses.append("in_control")
            labels.append("")
    return statuses, labels, results


# ---------------------------------------------------------------------------
# CUSUM (Cumulative Sum) — good at detecting small sustained shifts
# ---------------------------------------------------------------------------


def cusum_point_status(
    values: Union[List[float], np.ndarray],
    mean: Optional[float] = None,
    std: Optional[float] = None,
    k: float = 0.5,
    h: float = 4.0,
    h_warning: Optional[float] = None,
) -> Tuple[List[str], List[str], dict]:
    """
    Two-sided CUSUM. Flags points where C+ or C- exceeds threshold (shift from target).

    Returns:
      statuses: 'red' | 'yellow' | 'in_control'
      labels: short label per point
      info: dict with mean, std, n, cusum_plus, cusum_minus, params
    """
    data = np.asarray(values, dtype=float)
    n = len(data)
    m, s = _mean_std(data)
    if mean is not None:
        m = mean
    if std is not None:
        s = std
    if s == 0 or np.isnan(s):
        s = np.nanstd(data) if n > 1 else 0.0
    if h_warning is None:
        h_warning = h * 0.5

    k_sigma = k * s
    h_sigma = h * s
    h_warn_sigma = h_warning * s

    c_plus = np.zeros(n)
    c_minus = np.zeros(n)
    for i in range(1, n):
        c_plus[i] = max(0.0, c_plus[i - 1] + data[i] - m - k_sigma)
        c_minus[i] = max(0.0, c_minus[i - 1] + m - data[i] - k_sigma)

    statuses = []
    labels = []
    for i in range(n):
        if c_plus[i] >= h_sigma or c_minus[i] >= h_sigma:
            statuses.append("red")
            labels.append("CUSUM shift" if c_plus[i] >= h_sigma else "CUSUM shift (low)")
        elif (h_warn_sigma > 0 and (c_plus[i] >= h_warn_sigma or c_minus[i] >= h_warn_sigma)):
            statuses.append("yellow")
            labels.append("CUSUM building")
        else:
            statuses.append("in_control")
            labels.append("")
    info = {
        "mean": m, "std": s, "n": n,
        "cusum_plus": c_plus, "cusum_minus": c_minus,
        "params": {"k": k, "h": h, "h_warning": h_warning},
    }
    return statuses, labels, info


# ---------------------------------------------------------------------------
# EWMA (Exponentially Weighted Moving Average) — smooths and detects small shifts
# ---------------------------------------------------------------------------


def ewma_point_status(
    values: Union[List[float], np.ndarray],
    mean: Optional[float] = None,
    std: Optional[float] = None,
    lam: float = 0.2,
    L: float = 3.0,
    L_warning: float = 2.0,
) -> Tuple[List[str], List[str], dict]:
    """
    EWMA control chart. Flags points where EWMA exceeds control limits.

    Returns:
      statuses: 'red' | 'yellow' | 'in_control'
      labels: short label per point
      info: dict with mean, std, n, ewma, ucl, lcl, params
    """
    data = np.asarray(values, dtype=float)
    n = len(data)
    m, s = _mean_std(data)
    if mean is not None:
        m = mean
    if std is not None:
        s = std
    if s == 0 or np.isnan(s):
        s = np.nanstd(data) if n > 1 else 0.0

    # EWMA: z_0 = mean, z_i = lam*x_i + (1-lam)*z_{i-1}
    z = np.zeros(n)
    z[0] = m
    for i in range(1, n):
        z[i] = lam * data[i] + (1 - lam) * z[i - 1]
    # Asymptotic control limits: mean ± L * sigma * sqrt(lam/(2-lam))
    sigma_ewma = s * np.sqrt(lam / (2 - lam))
    ucl = m + L * sigma_ewma
    lcl = m - L * sigma_ewma
    ucl_warn = m + L_warning * sigma_ewma
    lcl_warn = m - L_warning * sigma_ewma

    statuses = []
    labels = []
    for i in range(n):
        if z[i] >= ucl or z[i] <= lcl:
            statuses.append("red")
            labels.append("EWMA out of control")
        elif z[i] >= ucl_warn or z[i] <= lcl_warn:
            statuses.append("yellow")
            labels.append("EWMA warning")
        else:
            statuses.append("in_control")
            labels.append("")
    info = {
        "mean": m, "std": s, "n": n,
        "ewma": z, "ucl": ucl, "lcl": lcl,
        "params": {"lam": lam, "L": L, "L_warning": L_warning},
    }
    return statuses, labels, info


def print_results(results: dict, title: str = "Nelson rules") -> None:
    """Print mean, std, and any rule violations."""
    print(f"\n{'='*60}\n{title}\n{'='*60}")
    print(f"  n = {results['n']},  mean = {results['mean']:.4g},  std = {results['std']:.4g}\n")
    for r in range(1, 9):
        violations = results["rules"][r]
        if violations:
            print(f"  Rule {r} — VIOLATION(S):")
            for v in violations:
                if len(v) == 3:
                    print(f"    index {v[0] + 1}: value={v[1]:.4g} — {v[2]}")
                else:
                    print(f"    {v[1]}")
            print()
    any_v = any(results["rules"][r] for r in range(1, 9))
    if not any_v:
        print("  No rule violations detected.\n")


def main() -> None:
    ap = argparse.ArgumentParser(description="Apply Nelson rules to a control chart series.")
    ap.add_argument("--file", "-f", type=Path, help="CSV file path")
    ap.add_argument("--col", "-c", type=str, help="Column name for values (if --file)")
    ap.add_argument("--values", "-v", type=str, help="Comma-separated numbers")
    ap.add_argument("--demo", action="store_true", help="Run demo with random data")
    args = ap.parse_args()

    if args.demo:
        np.random.seed(42)
        # Add a few out-of-control points for demo
        data = np.random.randn(60) * 10 + 100
        data[10] = 100 + 4 * 10   # Rule 1
        data[20:29] = 100 + 5    # Rule 2 (9 above mean)
        data[35:41] = 100 + np.arange(6) * 3  # Rule 3 (6 increasing)
        values = data.tolist()
        title = "Nelson rules (demo: 60 points, mean=100, std≈10; seeded violations)"
    elif args.file is not None:
        if not HAS_PANDAS:
            raise SystemExit("pandas required for --file. Install with: pip install pandas")
        path = Path(args.file)
        if not path.exists():
            raise SystemExit(f"File not found: {path}")
        df = pd.read_csv(path)
        col = args.col or df.columns[0]
        if col not in df.columns:
            raise SystemExit(f"Column {col!r} not in {list(df.columns)}")
        values = df[col].dropna().astype(float).tolist()
        title = f"Nelson rules — {path.name} / {col}"
    elif args.values:
        values = [float(x.strip()) for x in args.values.split(",") if x.strip()]
        title = "Nelson rules — from --values"
    else:
        # Default: small demo
        np.random.seed(123)
        values = (np.random.randn(30) * 5 + 50).tolist()
        title = "Nelson rules (default demo: 30 points)"

    if not values:
        raise SystemExit("No data to analyze.")

    results = run_nelson_rules(values)
    print_results(results, title=title)


if __name__ == "__main__":
    main()
