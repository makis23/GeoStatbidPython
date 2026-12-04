# COS Overspend/Underspend Analyzer — Full Script Walkthrough

This document walks through **`COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py`** step by step, from top to bottom, after the questions we’ve covered (multi/ML models, wholistic vs per-client, HTML report creation).

---

## 1. Imports and Optional Dependencies (Lines ~1–112)

- **Standard:** `sys`, `os`, `json`, `yaml`, `pickle`, `re`, `html`, `logging`, `pathlib`, `datetime`, `typing`, `collections`, `pandas`, `numpy`.
- **Optional (sklearn):** `LinearRegression`, `Ridge`, `Lasso`, `RandomForestRegressor`, `GradientBoostingRegressor`, `train_test_split`, `r2_score`, `mean_squared_error`, `StandardScaler`, `KMeans`, `silhouette_score`. Sets `SKLEARN_AVAILABLE`.
- **Optional (scipy):** `stats`, `curve_fit`, `f_dist`. Sets `SCIPY_AVAILABLE`.
- **Optional (GMC):** `google.oauth2.service_account`, `googleapiclient.discovery`. Sets `GMC_AVAILABLE`.
- **Optional (GA4):** `BetaAnalyticsDataClient`, `RunReportRequest`, etc. Sets `GA4_AVAILABLE`.
- **Optional (viz):** `matplotlib`, `seaborn`. Sets `MATPLOTLIB_AVAILABLE`.
- **Required:** `requests`.
- Warnings are filtered to reduce noise.

---

## 2. Constants and Paths (Lines ~114–222)

- **Paths:** `BASE_DIR`, `RESULTS_DIR`, `CACHE_DIR`, `REPORTS_DIR`, `EXCEL_DIR`, `SAVED_COS_DIR`, `WHOLISTIC_SAVED_PATH`.
- **Wholistic:** `WHOLISTIC_LOOKBACK_DAYS = 365`.
- **Labels:** `UNMATCHED_BRAND_LABEL = "#N/A (Missing Brand)"`.
- **Config paths:** `CREDENTIALS_PATH`, `CONFIG_PATH`, `GMC_CREDENTIALS`, API URLs.
- **CLIENT_IDS:** Dict of client name → `{merchant_id, customer_id, ga4_id}` (same set as ALLCLIENTS.py).
- **LIMITED_FIELDS_CUSTOMERS:** Customer IDs that get simplified Ads query.
- **SKIP_CACHE_ONCE_CLIENTS / RE_GATHER_ONCE_CLIENTS:** One-time cache-clear / re-gather behavior.
- **Ads:** `GOOGLE_ADS_MAX_DAYS`, `GOOGLE_ADS_CHUNK_DAYS`, `LOOKBACK_DAYS`, `OLDEST_DATE_BY_CLIENT`, `ADS_EDA_CHUNK_DAYS`.
- **HTML filters:** `HTML_MIN_REVENUE_FALLBACK`, `HTML_MAX_ACTUAL_COS_FALLBACK`, percentiles for data-driven thresholds.
- Directories are created with `mkdir(parents=True, exist_ok=True)`.

---

## 3. Logging and Small Utilities (Lines ~224–735)

- **`setup_logger`:** Configures logger with console (and optional file) handler.
- **`_print_dataset_columns_and_samples`:** Logs DataFrame columns and sample values.
- **`write_joined_with_rawdata_structure_report`:** Writes joined-dataset structure report (implementation can be commented out).
- **Column detection:** `detect_product_columns`, `detect_brand_columns`, `detect_date_columns`, `detect_metric_columns` (regex-based).
- **`log_data_source_columns`:** Full EDA-style log of a data source (columns, types, samples, detected keys).
- **`log_product_name_overlap`:** Logs GA4 vs GMC/Ads product name overlap (normalized).
- **`generate_pre_join_eda_report`:** Builds pre-join EDA text report for GMC, Ads, GA4 (structure, key columns, coverage). Writing to file can be commented out.

---

## 4. Cache Helpers (Lines ~736–~900)

- **`get_cache_path(prefix, client_label, suffix)`:** Returns `CACHE_DIR / f"{safe_name}_{prefix}_{suffix}.pkl"` (or similar).
- **`load_cached_data(path)` / `save_cached_data(df, path)`:** Pickle load/save; returns `None` or DataFrame.

---

## 5. GMC Fetch (Lines ~901–~1200+)

- Uses **Content API (v2.1)** with service account or OAuth from `GMC_CREDENTIALS` / config.
- Fetches product feed; flattens to DataFrame (e.g. `id`, `title`, `brand`, `price.value`, `costOfGoodsSold`, etc.).
- Cache key includes client and date range when used.
- Returns DataFrame of GMC products for the merchant.

---

## 6. Google Ads Fetch (Lines ~1200–~3410)

- **Token:** OAuth2 from `credentials.json` and/or `google-ads.yaml` (client_id, client_secret, refresh_token, etc.).
- **API:** REST `searchStream` (v19) or equivalent; chunked by `GOOGLE_ADS_CHUNK_DAYS` to avoid memory/timeouts.
- **Query:** Shopping performance (product-level) when possible; for **LIMITED_FIELDS_CUSTOMERS** or when Shopping returns nothing, uses **simplified** or **campaign** / **customer** level and builds rows (e.g. "All (campaign-level)" or "All (customer-level)").
- **Fallbacks:** If Shopping has all-zero Cost/Conversion Value, tries campaign-level (SHOPPING/PMax) then campaign (all types) then customer-level to backfill Cost and Conversion Value.
- **Output:** DataFrame with at least Date, Cost (USD), Conversion Value (USD), Product Title/Product Name, etc. Cached when `use_cache` and non-empty.

---

## 7. GA4 Fetch (Lines ~3412–~3700+)

- **`ga4_authenticate_standalone`:** Builds GA4 client from config (ga4 section: refresh_token, client_id, client_secret).
- **`fetch_ga4_product_data_standalone`:** Runs report with dimensions `date`, `itemName` (product-level); if product-level fails or returns empty, falls back to date-only report. Returns DataFrame with Date, Product Name, GA4 Revenue, GA4 Purchases. Cached when `use_cache`.

---

## 8. Join Logic (Lines ~3700–~4223)

- **Join GMC + Ads:** On product identifier and date (or equivalent keys); product-level when possible.
- **Option 3 (Date+Brand):** When product-level join isn’t viable (e.g. no product names in Ads), aggregates to Brand+Date and joins GA4 at date level, then distributes GA4 across brands.
- **Revenue:** Built from Ads Conversion Value (USD); fallback Price × Conversions; then **GA4 override** per product/date without dropping rows (see `enrich_revenue_with_ga4`).
- **Joined stages:** `joined_base` (GMC+Ads+GA4), then optionally rawdata margin merge → `joined_data`. Both can be cached; script “always saves joined_data to cache” when available so multivariate script stays in sync.

---

## 9. Revenue Enrichment and Grouping (Lines ~4226–~4408)

- **`enrich_revenue_with_ga4`:** Sets `Revenue (USD)` from Conversion Value (USD); fallback Price × Conversions; then GA4 override where (Date, Product Name) matches. Adds `Revenue Source` (Ads / Price×Conversions / GA4).
- **`add_grouping_columns`:** Adds `Price_Range` (from price breakpoints), `PT1`–`PT4` (from productTypes or googleProductCategory).
- **`normalize_brand_names`:** Cleans and normalizes brand column; merges very similar names (e.g. fuzzy); assigns `UNMATCHED_BRAND_LABEL` to empty/missing brands (“No brand” in reports).

---

## 10. Aggregation (Lines ~4410–~4800+)

- **`aggregate_by_brand`:** Option 3 detection (product names empty but Brand present). Aggregates by Brand (or Product when product-level exists). Numeric columns summed; Entity = Brand or Product. Rows with missing brand kept as “No brand.”
- **Output:** One row per entity (brand or product) with totals: Cost, Revenue, Clicks, Conversions, etc., and grouping columns (PT1, Price_Range, Cluster when present).

---

## 11. Multivariate Data Prep and Models (Lines ~2180–~2780)

- **`prepare_product_level_data_for_modeling`:** Builds design matrix from **joined, unaggregated** data: target = Revenue (USD); numeric and categorical (one-hot, top N levels) features; excludes leakage (revenue proxies, IDs). Adds COGS% from margin/business_metrics when available. Returns `(X, y, feature_names, dates, df_meta)`.
- **`_select_top_features_by_ridge`:** Top M features by Ridge(alpha=1.0) |coefficients| on scaled train.
- **`test_multivariate_models`:** Time-based or random 80/20 split; Ridge feature selection (top M); StandardScaler; fits **LinearRegression, Ridge, Lasso, RandomForest, GradientBoosting**; selects **best by holdout R²**; refits best on full data; computes feature importances and top-K names for per-entity/per-brand.
- **`compute_multivariate_cos_per_entity`:** Uses fitted model to predict revenue per row; COS = Cost / predicted_revenue; capped by mathematical max when margin/business_metrics exist. Returns per-entity (product/brand) COS and confidence.
- **`compute_per_entity_multivariate_topk` / `compute_per_brand_multivariate_topk`:** Ridge on **top-K** features only, per entity or per brand (aggregate by Brand+Date first for brand).

---

## 12. Clustering (Price Bands) (Lines ~4800–~5200+)

- **`build_entity_spend_revenue`:** Per-entity total spend and revenue from joined/aggregated data.
- **K-Means** on (spend, revenue) or similar to form clusters; cluster names from centroids.
- **`cluster_summary_df` / `cluster_weekly_df`** built for price-band grouping used in reports and wholistic.

---

## 13. ML Spend–Revenue Curves (Lines ~5310–~5935)

- **`prepare_historical_data_for_modeling`:** From **raw joined** (with Date): aggregate by Entity (product or brand) + Date; spend and revenue columns identified; deseasonalization (month, Fourier) applied for optional use.
- **`fit_linear_model`:** linregress(Spend, Revenue); R², AIC, p-value.
- **`fit_quadratic_model`**, **`fit_logarithmic_model`**, **`fit_power_law_model`**, **`fit_exponential_decay_model`**, **`fit_hill_function_model`**, **`fit_sigmoid_model`:** Each fits Revenue = f(Spend) via `curve_fit` (or equivalent), returns R², AIC, p_value, `predict_func`.
- **`test_all_models_for_case`:** For one entity (product/brand), runs all **7** curve types on (spend_fit, revenue_fit); validates (min R², min n); selects **best by lowest AIC**; computes holdout R²/MAE when time-based holdout exists.
- **`calculate_ml_optimized_cos_target`:** From best model’s `predict_func`, finds spend that maximizes profit (Revenue − Spend, or Revenue×(1−total_expenses)−Spend); ML target COS = optimal_spend / optimal_revenue × 100.

---

## 14. Mathematical COS and Hybrid Selection (Lines ~6380–~6550)

- **`compute_mathematical_reliability`:** 85 (margin from data), 70 (COGS override), 55 (fallback 50% COGS).
- **`calculate_ideal_cos_target`:** StatBid-style: COGS, shipping, processing, other, desired profit; Target Marginal COS or Target Paid COS (revenue_basis, no LTV in practice).
- **`calculate_hybrid_math_multi_cos_target`** / **`calculate_hybrid_cos_target`:** Blend Math and Multi or Math and ML by confidence weights.
- **`select_best_cos_method_math_multi_hybrid`:** Rule-based choice among Mathematical, Multivariate, Hybrid (Math+Multi) using overfitting, holdout R², margin presence.

---

## 15. Comparison DataFrame and Overspenders/Underspenders (Lines ~6700–~7600+)

- **`compute_comparison_df_with_ideal_cos`:** For each entity: Actual_COS (spend/revenue); Ideal_COS (margin-based target); ML_Optimized_COS, ML_Confidence; Multi per-entity/per-brand; global multi when applicable. Picks **Expected_COS** and **COS_Method_Used** (best non-global when global would win); **Scale_Confidence** (model reliability); caps by economic ceiling. Adds Target_COS, Headroom, etc.
- **`identify_overspenders_underspenders`:** Status = Overspender (Actual > Expected), Underspender (Actual < Expected), Efficient but Capped, Not Profitable. Computes Excess_Spend, Money_Left_on_Table, suggested tROAS (when applicable).

---

## 16. HTML Report Generation (Lines ~7800–~9250)

- **`get_html_display_table`:** Filters comparison DataFrame for HTML: drop Not Profitable; drop N/A Actual_COS; drop “N/A (both Math & Multi)”; n_observations ≥ 8; revenue above percentile threshold; Actual_COS below percentile cap; Target_COS > 0; **Scale_Confidence (or COS_Confidence_Pct) > 65%**.
- **`generate_html_report`:**  
  - **Inputs:** comparison_df, client_label, output_dir, optional: unmatched_df, business_metrics, brand_weekly_df, joined_df, cluster_summary_df, cluster_weekly_df, group_pt1_summary_df, group_pt1_weekly_df, show_main_table.  
  - **Steps:** Filter via `get_html_display_table`; restrict brand_weekly to brands in display table; detect Option 3 (brand-only); build summary cards (overspenders, underspenders, money left, excess spend, avg expected COS); data period and data coverage block; PT1 and price-band top-10 bar charts (JSON + Chart.js); revenue-only note when all Actual COS = 0%; cluster and PT1 evolution (dropdown + line chart); business metrics section (COS calculator); main table (if show_main_table: product/brand rows with Status, Actual/Expected COS, Headroom, Scale Conf.); cluster (price band) and PT1 summary tables; embed comparison JSON and JS (sort, recalc from business metrics).  
  - **Output:** Single HTML file written with `output_file.write_text(html_content, encoding='utf-8')`.

---

## 17. Excel and Saved Report Data (Lines ~11454–~11520)

- **Excel:** When not `skip_reports`, writes Price Groups and Product Type Groups sheets (columns aligned with HTML tables 2 and 3).
- **`save_cos_report_data`:** Pickles final_df, cluster_summary_df, cluster_weekly_df, group_pt1_*, business_metrics, unmatched_df, brand_weekly_df, joined_df, client_name, dates to `SAVED_COS_DIR` per client. Used for `--load-existing` and for wholistic combination.

---

## 18. Pipeline Orchestration — `run_cos_pipeline_from_data` (Lines ~11018–~11430)

High-level steps:

1. **Margin:** Load margin CSV (Brand, Margin_Pct); build margin_map.
2. **Business metrics:** From JSON/config (aov, ltv, cogs_pct, shipping_pct, etc.).
3. **Join:** Already done by caller; optionally add_grouping_columns, normalize_brand_names.
4. **K-Means clustering:** On entity spend/revenue; cluster_id_to_name for price bands.
5. **Aggregation:** aggregate_by_brand (or product-level when present) → aggregated_df.
6. **Multivariate:** prepare_product_level_data_for_modeling → test_multivariate_models → compute_multivariate_cos_per_entity; per-cluster and per-entity/per-brand top-K Ridge.
7. **ML (spend–revenue):** prepare_historical_data_for_modeling; per entity test_all_models_for_case; brand_level_models for per-brand ML; calculate_ml_optimized_cos_target; results in analysis_results (entity_models, brand_models, brand_level_models, multi results, etc.).
8. **Comparison:** compute_comparison_df_with_ideal_cos(aggregated_df, margin_data, business_metrics, analysis_results) → comparison_df.
9. **Overspenders/Underspenders:** identify_overspenders_underspenders(comparison_df, brand_models) → final_df; drop rows with neither Actual nor Target COS.
10. **Reports:** build_brand_weekly_for_html; build_group_summary_from_per_product (cluster + PT1); build_cluster_weekly_for_html; generate_html_report; generate_statistical_methods_report; Excel; save_cos_report_data. If skip_reports, only save pkl (no HTML/Excel).

---

## 19. Main and CLI (Lines ~11536–~11975)

- **`main(client_name, start_date, end_date, use_cache, load_existing, skip_reports)`:**  
  - Validates client in CLIENT_IDS.  
  - If **load_existing:** load_saved_cos_results → generate_html_report → return.  
  - Else: resolve start/end (cache-based or OLDEST_DATE_BY_CLIENT or LOOKBACK_DAYS); load margin and business_metrics; fetch GMC, Ads, GA4 (with cache); join; optionally pre-join EDA; run_cos_pipeline_from_data(..., skip_reports=skip_reports).

- **CLI (if __name__ == '__main__'):**  
  - **--no-cache / --fresh:** use_cache = False.  
  - **--clear-cache:** Delete cache files for clients that will run.  
  - **--load-existing:** load_existing = True (regenerate HTML only).  
  - **--wholistic-load / --load-wholistic:** run_wholistic_analysis(load_existing_only=True) then exit.  
  - **--check-cache:** Print cache status per client then exit.  
  - **Client list:** From args (or "all") vs interactive.  
  - **Interactive:** Loop: ask **1. Wholistic** or **2. Per-client**. If 1 → run_wholistic_analysis(); if 2 → then ask load vs run and show client menu (single client, range, or all).  
  - **Wholistic run:** For each client, main(..., skip_reports=True) with fixed 1-year window; save per-client pkl and optional per-client HTML; load all pkls; combine PT1/cluster summaries and final_dfs (with PT1-Client / Cluster-Client for wholistic); save_wholistic_report_data; generate_html_report(show_main_table=False) and one Excel.  
  - **Per-client run:** main(..., skip_reports=False) for selected client(s).

---

## 20. Wholistic vs Per-Client Summary

| Aspect | Wholistic | Per-Client |
|--------|-----------|------------|
| **Entry** | Menu option 1 or `--wholistic-load` | Menu option 2 or CLI client name(s) |
| **Date range** | Last 365 days (WHOLISTIC_LOOKBACK_DAYS) | From cache / OLDEST_DATE_BY_CLIENT / LOOKBACK_DAYS |
| **main() calls** | All clients with skip_reports=True | Selected client(s) with skip_reports=False |
| **Output** | One combined HTML + Excel; per-client pkls | HTML + Excel per client; per-client pkl |
| **Saved file** | All_Clients_Wholistic_cos_results.pkl | {ClientName}_cos_results.pkl |

---

## 21. Model Summary (Quick Reference)

- **Multivariate (global):** Feature selection = Ridge |coef|; models = LinearRegression, Ridge, Lasso, RandomForest, GradientBoosting; best by **holdout R²**; per-entity/per-brand = **Ridge on top-K**.
- **ML (spend–revenue):** **7 curves:** linear, quadratic, logarithmic, power_law, exponential_decay, hill_function, sigmoid; best by **AIC**; ML_Optimized_COS = optimal_spend / optimal_revenue × 100.

This walkthrough matches the script structure and ties together imports, config, data fetch, join, aggregation, multivariate and ML modeling, comparison, reporting, and main/CLI behavior in one place.
