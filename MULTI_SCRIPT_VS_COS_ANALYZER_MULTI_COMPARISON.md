# Multivariate logic: Multi script vs COS analyzer (ML multi section)

Comparison of **multivariate_feature_selection_standalone.py** (multi script) with the **multivariate / ML multi** logic in **COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py**.

---

## Why Expected COS is not the same for every product (same client, same global model)

With a **single global model** per client, each product/entity still gets a **different Expected COS** because:

- The model predicts **revenue per row** from that row’s features (cost, clicks, impressions, brand, category, price, etc.).
- **Product A**: e.g. Cost $500, Clicks 200, Brand X, Category Gloves → model predicts $800 revenue → Expected COS = 500/800 = **62.5%**.
- **Product B**: same Cost $500, but Clicks 50, Brand Y, Category Sticks → model predicts $400 revenue → Expected COS = 500/400 = **125%**.

So the **same equation** (Cost / predicted revenue) and the **same model** produce different Expected COS per product because **inputs (and thus predicted revenue) differ by row**. Only in the trivial case (e.g. a single global two-variable “spend only” model with no other features) would every product with the same spend get the same prediction.

---

## 1. Data source and feature matrix

| Aspect | Multi script | COS analyzer |
|--------|--------------|---------------|
| **Input** | Cached `joined_data.pkl` (from same join pipeline) | `joined_df` in memory (same join, often same as cache) |
| **Target** | Conversion Value (USD) or Revenue (USD), rows with positive revenue only | Revenue (USD) or Conversion Value (USD), rows with positive revenue only |
| **Feature build** | Own `build_feature_matrix_and_meta`: numeric + one-hot (brand, category, etc.), zero-var dropped | `prepare_product_level_data_for_modeling`: keyword-based numeric + one-hot (brand, category, color, sizes, ageGroup, shippingLabel, etc.), top **25** levels per categorical, zero-var dropped |
| **Extra in analyzer** | — | **COGS%** (from margin_data/business_metrics) added as feature; Target COS/margin not in multi script |
| **Scaling** | **Yes**: `StandardScaler` on train, transform test (for global multi) | **No**: raw X passed to all models |

---

## 2. Global multivariate model(s)

| Aspect | Multi script | COS analyzer |
|--------|--------------|---------------|
| **Feature selection** | **At runtime**: Ridge \|coef\| on **train** → top **50** features → use that set for all models | **None**: uses **all** features from `prepare_product_level_data_for_modeling` |
| **Models run** | Ridge (α=1), Lasso (α=0.01), **RF** (n_est=50, max_depth=8), **GBM** (n_est=50, max_depth=4) | **LinearRegression**, Ridge (α=1), Lasso (α=0.01), **RF** (n_est=**100**, max_depth=**10**), **GBM** (n_est=**100**, max_depth=**6**) |
| **Best model** | **None**: all four (Ridge, Lasso, RF, GBM) reported; user/AI chooses | **One** best by **holdout R²**; that model is refit on **full (X, y)** and used for COS |
| **Train/test split** | Time-based 80/20 when n≥100 and dates; else random 80/20 | Time-based 80/20 when dates and enough samples; else random 80/20 |
| **Min samples** | Effectively 10 (for split) | **≥30** or multi skipped |

---

## 3. Per-entity (per-product) and per-brand multi

| Aspect | Multi script | COS analyzer |
|--------|--------------|---------------|
| **Global → per-entity** | Not used for selection; by-brand and per-product use a **fixed** small set | **Top-K from best global model**: importance from best model → **top 20** feature names |
| **Per-entity features** | **Fixed**: `Cost (USD)`, `Clicks`, `Impressions` only (up to 3) | **Top 20** from global model importance (same 20 for every entity) |
| **Per-entity models** | Ridge, Lasso, RF, GBM **and** two-var (linear, quadratic, log) per entity; **pooled** R²/MAE reported | **Ridge only** (α=1), top-20 features; entity → (COS, R²); min_n=**30** |
| **Per-brand features** | Same fixed 3 (Cost, Clicks, Impressions) | Same top 20 from global model |
| **Per-brand models** | Ridge, Lasso, RF, GBM + two-var per brand; pooled R²/MAE | **Ridge only**, top-20; aggregate by Brand+Date then fit; brand → (COS, R²); min_n=**30** |
| **Min rows per entity/brand** | By-brand: **10**; per-product: **20** | **30** for both per-entity and per-brand top-K fits |

---

## 4. How COS is computed from predictions

| Aspect | Multi script | COS analyzer |
|--------|--------------|---------------|
| **Purpose** | Reporting only (Section 9/11); no COS written to comparison table | **Expected COS / Multivariate COS**: predictions → aggregate by Entity/Brand → COS = Cost / pred_revenue × 100, capped by mathematical max when margin available |
| **Prediction input** | — | **Full X** (all rows), using refit **best** model on full (X, y) |
| **Capping** | — | Model COS capped by **Target (mathematical max)** when margin_map + business_metrics exist |

---

## 5. Summary of main differences

1. **Feature set for global multi**  
   - **Multi script**: runtime **top 50** by Ridge \|coef\| on train; **scaled**.  
   - **Analyzer**: **all** features from prep (no selection); **unscaled**; can include **COGS%**.

2. **Which model is used for COS**  
   - **Multi script**: does not choose one; reports all four (Ridge, Lasso, RF, GBM) for you to pick.  
   - **Analyzer**: picks **one** best by holdout R², refits on full data, uses it for Multivariate COS and for importance → top 20.

3. **Per-entity / per-brand**  
   - **Multi script**: **fixed 3** features (Cost, Clicks, Impressions); **all** multi + two-var methods; min 10/20 rows.  
   - **Analyzer**: **top 20** from best global model; **Ridge only**; min **30** rows.

4. **Hyperparameters**  
   - **Analyzer**: LinearRegression included; RF/GBM use n_est=100, max_depth=10/6.  
   - **Multi script**: no LinearRegression; RF/GBM use n_est=50, max_depth=8/4.

5. **Scaling**  
   - **Multi script**: StandardScaler for global multi (and for Ridge-based feature selection).  
   - **Analyzer**: no scaling.

6. **Target COS / margin**  
   - **Multi script**: no COGS/margin in features; report states “no Target COS staff”.  
   - **Analyzer**: COGS% as feature when margin/business_metrics exist; model COS capped by mathematical max when margin available.

---

## 6. Aligning the analyzer with the multi script (optional)

If you want the **COS analyzer’s ML multi section** to follow the **multi script** logic more closely, you could:

- Add **runtime feature selection**: Ridge on train → top 50 (or top M) features, then fit all models on that set.
- **Scale** X (e.g. StandardScaler on train, transform test and full X for refit).
- **Report all** of Ridge, Lasso, RF, GBM (and optionally keep “best by holdout R²” only for the single model used for COS and for top-K).
- For per-entity/per-brand: either keep “top 20 from best model” or switch to the multi script’s **fixed 3** features and/or allow Ridge + Lasso + RF + GBM (and two-var) with pooled metrics; and optionally lower min_n to 10/20 to match the script.

This file is for reference only; no code changes were made.
