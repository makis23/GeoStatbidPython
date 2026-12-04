"""
Split Optimization Algorithm — A/B Testing Tool spec §5
Implements snake-draft seeding, composite RMSE with Pearson independence
weighting + parabolic errAdj + 2× primary boost, outlier trimming j=0..3
with (10+j)/10 penalty, and 10,000-sample bootstrap MOE.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Optional
from scipy import stats


@dataclass
class SplitResult:
    best_assignment: dict           # unit_id -> group_name or None
    second_best_assignment: Optional[dict]
    best_rmse: float
    second_best_rmse: float
    moe: dict                       # {'30d': float, '60d': float, '90d': float}
    outliers_trimmed: int           # j value of winning split
    n_iterations_run: int


def compute_err_adj(n_weeks: int) -> np.ndarray:
    """
    Spec §5.3 recency weights.
    errAdj[i] = ((i/4) + 1.5 * |i - n/2|) / n  →  squared  →  normalised to mean=1
    i=0 is oldest week, i=n-1 is newest.
    """
    i = np.arange(n_weeks, dtype=float)
    raw = (i / 4.0 + 1.5 * np.abs(i - n_weeks / 2.0)) / n_weeks
    sq = raw ** 2
    mean_sq = sq.mean()
    return sq / mean_sq if mean_sq > 0 else np.ones(n_weeks)


def compute_metric_weights(unit_totals: dict, primary_metric: str) -> dict:
    """
    Spec §5.3 Pearson independence weighting.
    For each non-primary metric: w = 1 - |pearson(metric_totals, primary_totals)|.
    Primary gets 2× boost. All weights normalised to mean=1.
    unit_totals: {metric: 1-D array of per-unit totals, aligned by unit order}
    """
    primary_vals = unit_totals[primary_metric].astype(float)
    weights = {}
    for m, vals in unit_totals.items():
        if m == primary_metric:
            weights[m] = 2.0
        else:
            vals_f = vals.astype(float)
            if len(vals_f) > 1 and np.std(vals_f) > 0 and np.std(primary_vals) > 0:
                r, _ = stats.pearsonr(vals_f, primary_vals)
                weights[m] = 1.0 - abs(r)
            else:
                weights[m] = 1.0

    mean_w = np.mean(list(weights.values()))
    if mean_w > 0:
        weights = {m: w / mean_w for m, w in weights.items()}
    return weights


def optimize_split(
    analysis_weekly: dict,
    bootstrap_daily: dict,
    primary_metric: str,
    unit_ranks: list,
    group_names: list = None,
    holdout_pct: float = 0.1,
    n_iterations: int = 4000,
    n_bootstrap_moe: int = 10000,
    seed: int = 42,
) -> SplitResult:
    """
    Full A/B split optimizer per spec §5.2–§5.6.

    analysis_weekly : {metric: DataFrame(index=ISO-week-dates, columns=unit_ids)}
                      12-month window, aggregated to weekly.
    bootstrap_daily : {metric: DataFrame(index=dates, columns=unit_ids)}
                      bootstrap period (data before the 12-month window), daily.
    primary_metric  : column name to use as primary (2× boost, MOE metric).
    unit_ranks      : list of unit_ids sorted by primary metric DESC.
    group_names     : ['Control Group', 'Test Group 1'] by default.
    holdout_pct     : fraction of units held out (not assigned to any group).
    n_iterations    : iterations per j-level (4 levels → 4×n_iterations total).
    n_bootstrap_moe : bootstrap samples for MOE at each horizon.
    seed            : RNG seed.

    Returns SplitResult with best/second_best assignments and MOE.
    """
    if group_names is None:
        group_names = ['Control Group', 'Test Group 1']

    n_groups = len(group_names)
    if n_groups < 2:
        raise ValueError("At least 2 groups required")

    rng = np.random.default_rng(seed)
    n_units = len(unit_ranks)
    n_base = int((1 - holdout_pct) * n_units)
    n_base = (n_base // n_groups) * n_groups  # round to multiple of n_groups

    # Pre-build matrices shape (n_weeks, n_units) — columns in unit_ranks order
    metric_matrices = {}
    for m, df in analysis_weekly.items():
        metric_matrices[m] = df.reindex(columns=unit_ranks).fillna(0.0).values.astype(float)

    n_weeks = next(iter(metric_matrices.values())).shape[0]
    err_adj = compute_err_adj(n_weeks)

    # Compute unit-level totals for independence weights (sum over weeks)
    unit_totals = {m: mat.sum(axis=0) for m, mat in metric_matrices.items()}
    metric_weights = compute_metric_weights(unit_totals, primary_metric)
    print(f"  Metric weights: { {m: round(w, 3) for m, w in metric_weights.items()} }")

    best_rmse = float('inf')
    best_assignment = None
    best_masks = None
    second_best_rmse = float('inf')
    second_best_assignment = None
    best_j = 0
    total_iters = 0

    # Snake-draft block: forward + backward (e.g. 4 groups → [0,1,2,3,3,2,1,0])
    snake_block = list(range(n_groups)) + list(range(n_groups - 1, -1, -1))

    for j in range(4):
        # Top j units (highest revenue) are excluded when j > 0
        n_assign = n_base - j
        n_assign = (n_assign // n_groups) * n_groups
        if n_assign < n_groups:
            continue

        per_group = n_assign // n_groups
        j_penalty = (10 + j) / 10.0
        print(f"  j={j}: {n_assign} units assigned, penalty*{j_penalty:.1f}")

        for k in range(n_iterations):
            # Build group index list for each of the n_assign slots
            if j == 0 and k == 0:
                # Snake-draft seed
                g_indices = (snake_block * (n_assign // len(snake_block) + 1))[:n_assign]
            else:
                g_indices = []
                for gi in range(n_groups):
                    g_indices += [gi] * per_group
                rng.shuffle(g_indices)

            # Map onto unit_ranks: top j units excluded, next n_assign assigned
            masks = [np.zeros(n_units, dtype=float) for _ in range(n_groups)]
            for slot, g_idx in enumerate(g_indices):
                unit_pos = j + slot
                if unit_pos < n_units:
                    masks[g_idx][unit_pos] = 1.0

            # Composite RMSE — variance across all groups (generalises 2-group formula)
            weighted_sum = 0.0
            total_weight = 0.0
            for m, mat in metric_matrices.items():
                totals = np.stack([mat.dot(mask) for mask in masks], axis=1)  # (n_weeks, n_groups)
                group_mean = totals.mean(axis=1)                               # (n_weeks,)
                denom = np.maximum(group_mean ** 2, 1.0)
                variance = np.mean((totals - group_mean[:, None]) ** 2, axis=1)
                mse = variance / denom
                wmse = float(np.mean(err_adj * mse))
                w = metric_weights.get(m, 1.0)
                weighted_sum += w * wmse
                total_weight += w

            if total_weight == 0:
                continue

            score = float(np.sqrt(weighted_sum / total_weight)) * j_penalty
            total_iters += 1

            if score < best_rmse:
                second_best_rmse = best_rmse
                second_best_assignment = best_assignment
                best_rmse = score
                best_j = j
                best_masks = [m.copy() for m in masks]
                best_assignment = _masks_to_assignment(unit_ranks, masks, group_names)
            elif score < second_best_rmse:
                second_best_rmse = score
                second_best_assignment = _masks_to_assignment(unit_ranks, masks, group_names)

            if k % 1000 == 0 and k > 0:
                print(f"    k={k}: running best = {best_rmse:.4f}")

    print(f"\n  Done: best RMSE = {best_rmse:.4f} (j={best_j}, {total_iters} iterations total)")
    print("  Computing bootstrap MOE...")

    moe = _compute_moe(
        bootstrap_daily, best_assignment, group_names,
        primary_metric, n_bootstrap_moe, rng
    )

    return SplitResult(
        best_assignment=best_assignment,
        second_best_assignment=second_best_assignment,
        best_rmse=best_rmse,
        second_best_rmse=second_best_rmse,
        moe=moe,
        outliers_trimmed=best_j,
        n_iterations_run=total_iters,
    )


def _masks_to_assignment(unit_ranks, masks, group_names):
    assignment = {}
    for i, u in enumerate(unit_ranks):
        assigned = False
        for mask, name in zip(masks, group_names):
            if mask[i] == 1.0:
                assignment[u] = name
                assigned = True
                break
        if not assigned:
            assignment[u] = None
    return assignment


def _compute_moe(daily_data, assignment, group_names, primary_metric, n_bootstrap, rng):
    """
    Spec §5.6: bootstrap MOE.
    Draw n_bootstrap contiguous windows of each horizon length from bootstrap_daily.
    MOE = std(% differences across windows) for groups[0] vs groups[1].
    For 4-group designs this is the primary comparison (e.g. Google Only vs No Ads).
    """
    df = daily_data[primary_metric]
    units_a = [u for u in df.columns if assignment.get(u) == group_names[0]]
    units_b = [u for u in df.columns if assignment.get(u) == group_names[1]]

    if not units_a or not units_b:
        return {'30d': None, '60d': None, '90d': None}

    series_a = df[units_a].sum(axis=1).values.astype(float)
    series_b = df[units_b].sum(axis=1).values.astype(float)
    n_days = len(series_a)

    result = {}
    for h in [30, 60, 90]:
        key = f'{h}d'
        if n_days < h:
            result[key] = None
            continue

        max_start = n_days - h
        starts = rng.integers(0, max_start + 1, size=n_bootstrap)

        # Vectorised window sums
        indices = starts[:, None] + np.arange(h)[None, :]  # (n_bootstrap, h)
        a_sums = series_a[indices].sum(axis=1)
        b_sums = series_b[indices].sum(axis=1)
        mean_vals = (a_sums + b_sums) / 2.0
        valid = mean_vals > 0
        pct_diffs = np.where(
            valid,
            (a_sums - b_sums) / np.where(valid, mean_vals, 1.0),
            np.nan
        )
        result[key] = float(np.nanstd(pct_diffs)) if np.any(valid) else None

    return result
