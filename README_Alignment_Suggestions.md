# Ways to Align the Script With Manager Feedback (Gemini + 4 Definitions)

Concrete, actionable suggestions. Each item states **what** to do, **where** in the script, and **how** (config flag + logic).

---

## 1. Prefer non-linear (diminishing-returns) curves over linear (Gemini)

**Goal:** When a valid non-linear model exists, prefer it over linear so the model doesn’t suggest “spend to the top of the range.” Linear can still be used if it’s the only valid model.

**Where:** `test_all_models_for_case` (around line 5949). After building `valid_models`, before `best_model = min(valid_models, key=...)`.

**How:**

- Add a config constant, e.g. at the top with other ROAS/HTML constants:
  - `PREFER_NONLINEAR_OVER_LINEAR = True  # If True, choose best by AIC among non-linear only when at least one valid non-linear exists; else use best overall (Gemini alignment).`
- In `test_all_models_for_case`:
  - Define `NONLINEAR_TYPES = {'quadratic', 'logarithmic', 'power_law', 'exponential_decay', 'hill_function', 'sigmoid'}` (exclude `'linear'`).
  - After building `valid_models`, if `PREFER_NONLINEAR_OVER_LINEAR`:
    - `valid_nonlinear = [m for m in valid_models if m.get('model_type') in NONLINEAR_TYPES]`
    - If `valid_nonlinear` is non-empty: set `best_model = min(valid_nonlinear, key=lambda m: m.get('aic', float('inf')))`.
    - Else: keep current behavior `best_model = min(valid_models, key=...)`.
  - Log when linear was skipped in favor of a non-linear model (e.g. “SELECTED: power_law (linear had lower AIC but preferring non-linear)”).

**Result:** Same logic and formulas; only model selection changes so that diminishing-returns curves are preferred when available.

---

## 2. Low spend variance → use baseline (Mathematical) Target COS only (Gemini)

**Goal:** If an entity has almost no historical spend variance (e.g. always ~$15/day), don’t trust a modeled optimal at very different spend levels; use **Mathematical COS** (baseline) for that entity.

**Where:** In the entity-level loop that calls `test_all_models_for_case` (around 6306–6315). Before calling `test_all_models_for_case`, compute spend variance for that entity.

**How:**

- Add config constants, e.g.:
  - `MIN_SPEND_VARIANCE_CV = 0.15   # Min coefficient of variation (std/mean) of spend to allow curve model; below this use Mathematical only. 0 = disable check.`
  - Or: `MIN_SPEND_RANGE_RATIO = 0.5  # Min (max - min) / (mean) of spend to allow curve; below this use Mathematical only. 0 = disable.`
- For each entity, before `if n_valid >= 8:` and the call to `test_all_models_for_case`:
  - On `spend_v` (entity’s spend array): compute mean, std, min, max.
  - `cv = std / mean` if mean > 0 else 0 (or use range ratio).
  - If `MIN_SPEND_VARIANCE_CV > 0` and `cv < MIN_SPEND_VARIANCE_CV`: **do not** call `test_all_models_for_case` for this entity; do not add to `brand_models`. Later, when building the comparison table, that entity will get **Mathematical COS only** (same as “no valid model” path).
- Ensure the pipeline already assigns Mathematical COS to entities that never get a curve model (they should today when `brand_models` has no entry for that entity). If not, add an explicit “use Mathematical only” branch when the entity was skipped for low variance.

**Result:** Entities with flat spend get baseline Target COS (Calculator / Mathematical); entities with enough variance keep curve-based Target COS.

---

## 3. Revenue-weighted bucket target (Gemini)

**Goal:** For each ROAS bucket, set **Bucket Target ROAS %** = revenue-weighted average of suggested tROAS in that bucket (instead of simple mean), so high-volume products pull the target toward their needs.

**Where:** `compute_roas_buckets_kmeans` (around 7898–7946). Today bucket target = `km.cluster_centers_.flatten()` (mean). Change to optional revenue-weighted mean per cluster.

**How:**

- Add a config constant, e.g.:
  - `ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET = True  # If True, bucket target = revenue-weighted mean of suggested tROAS in cluster (Gemini).`
- Add an optional parameter to `compute_roas_buckets_kmeans`:
  - `revenue_col: Optional[str] = None  # If set and ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET, bucket target = revenue-weighted mean.`
- After `km.fit(X)` and you have `km.labels_` and the row indices in `valid_idx`:
  - For each cluster label `c` (0..k-1): get the subset of `valid_idx` (and corresponding `df` rows) that belong to cluster `c`.
  - If `ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET` and `revenue_col` is not None and `revenue_col` in `df.columns`:
    - For that cluster, get suggested tROAS and revenue for each row; `weighted_mean = (tROAS * revenue).sum() / revenue.sum()` (with safe handling for zero revenue).
    - Use that as the cluster’s target instead of `km.cluster_centers_[c]`.
  - Else: keep current behavior (center from K-means, then round and clip).
- Call site: when `compute_roas_buckets_kmeans` is called (e.g. from `get_html_display_table`), pass `revenue_col` if the dataframe has a revenue column (e.g. `'Revenue (USD)'` or `'Conversion Value (USD)'`). If the call site doesn’t have revenue, keep `revenue_col=None` so behavior stays mean-based.

**Result:** Bucket targets can reflect volume; high-revenue entities in a bucket have more influence on the bucket target.

---

## 4. Four definitions — documentation and naming (no code logic change)

**Goal:** Keep the script’s behavior consistent with your four definitions; clarify in docs and (optionally) in UI text.

**What:**

- **Target COS:** Script already computes “Target COS” from the model (optimal spend / predicted revenue × 100) and uses it for status and ROAS. Align naming in README and report text so “Target COS” is clearly the agreed/ recommended % (Ad Spend / Revenue) and the script’s output is the “recommended Target COS” from the model (or baseline).
- **Target ROAS:** Script outputs Suggested tROAS % = 10,000 / Target_COS and Bucket Target ROAS %; these are the targets you push to Google. Add a short line in the report or README: “Target ROAS is the inverse of Target COS; we set it higher than baseline to protect margin.”
- **Average Target ROAS / Actual ROAS:** These are Google Ads interface metrics. Script doesn’t compute them; it computes Actual COS and Suggested/Bucket tROAS. In the README or a “Definitions” section, state that “Actual ROAS” = Conv. Value / Cost in Google Ads and “Average Target ROAS” = volume-weighted average of targets the campaign was optimizing toward; the script’s outputs are designed to be compared with those in the interface.

**Where:** `README_Target_COS_Logic.md` and/or `README_COS_Methodology_Comparison.md`; optionally one short “Definitions” block in the HTML report or Statistical Methods report.

**Result:** Same script logic; clearer alignment with the four definitions for anyone reading the docs or reports.

---

## 5. Summary table

| # | Suggestion | Config / switch | Script location | Effect |
|---|------------|------------------|------------------|--------|
| 1 | Prefer non-linear over linear | `PREFER_NONLINEAR_OVER_LINEAR` | `test_all_models_for_case` | Best model chosen among non-linear when at least one is valid; else best overall. |
| 2 | Low spend variance → baseline only | `MIN_SPEND_VARIANCE_CV` (or range ratio) | Entity loop before `test_all_models_for_case` | Entities with flat spend get Mathematical COS only. |
| 3 | Revenue-weighted bucket target | `ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET` + `revenue_col` in `compute_roas_buckets_kmeans` | `compute_roas_buckets_kmeans` and its call site(s) | Bucket target = revenue-weighted mean of suggested tROAS in cluster when enabled and revenue available. |
| 4 | Definitions in docs | — | READMEs and optionally report text | Clear link between script outputs and your 4 definitions. |

---

## 6. Suggested order of implementation

1. **Definitions (4)** — Update READMEs and any report copy (no code change).
2. **Prefer non-linear (1)** — One constant and a small change in model selection; low risk, high alignment with Gemini.
3. **Spend variance gate (2)** — Add constant(s) and a variance check before calling the curve model; ensures “no variance → baseline” without changing the rest of the pipeline.
4. **Revenue-weighted buckets (3)** — Optional parameter and branch in `compute_roas_buckets_kmeans`; call site must pass revenue when available.

---

## Implementation status (applied in script)

- **1. Prefer non-linear:** Implemented. Config `PREFER_NONLINEAR_OVER_LINEAR = True`; in `test_all_models_for_case` the best model is chosen among non-linear only when at least one valid non-linear exists.
- **2. Spend variance gate:** Implemented. Config `MIN_SPEND_VARIANCE_CV = 0.15`; in the entity loop (and brand fallback), if spend CV &lt; threshold the entity is skipped for curve fitting and gets Mathematical COS only.
- **3. Revenue-weighted bucket target:** Implemented. Config `ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET = True`; `compute_roas_buckets_kmeans` accepts optional `revenue_col` and uses revenue-weighted mean per cluster when enabled.
- **4. Definitions:** Document in READMEs/report text as needed.

**Run summary and comparison:** Each run saves a JSON run summary under `Reports/saved_cos_results/`: `{Client}_run_summary_{timestamp}.json` and `{Client}_run_summary_latest.json`. The previous run is copied to `{Client}_run_summary_previous.json` before saving the new one. After each run, if a previous summary exists, a short comparison is logged and written to `Reports/{Client}_Run_Comparison_{timestamp}.txt`. The Statistical Methods report `.txt` is written to disk so all stats reports are saved and re-readable.
