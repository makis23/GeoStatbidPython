# COS Overspend/Underspend Analyzer — Step-by-Step Code Walkthrough

This document walks through **COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py** in execution order: from startup and config through data fetch, join, modeling, COS calculation, and report generation.

---

## STEP 0: Imports and Optional Libraries (Lines 1–115)

- **Standard library**: `sys`, `os`, `json`, `shutil`, `yaml`, `pickle`, `re`, `html`, `logging`, `time`, `warnings`, `pathlib`, `datetime`, `typing`, `collections`.
- **Data**: `pandas`, `numpy`.
- **Optional** (graceful fallback if missing):
  - **sklearn**: `train_test_split`, `LinearRegression`, `Ridge`, `Lasso`, `RandomForestRegressor`, `GradientBoostingRegressor`, `r2_score`, `mean_squared_error`, `StandardScaler`, `KMeans`, `silhouette_score` → sets `SKLEARN_AVAILABLE`.
  - **scipy**: `stats`, `curve_fit`, `f_dist` → sets `SCIPY_AVAILABLE`.
  - **Google APIs**: `google.oauth2.service_account`, `googleapiclient.discovery` (GMC); `google.analytics.data_v1beta` (GA4) → sets `GMC_AVAILABLE`, `GA4_AVAILABLE`.
  - **Visualization**: `matplotlib`, `seaborn` (Agg backend) → sets `MATPLOTLIB_AVAILABLE`.
- **Requests**: used for Google OAuth token and Google Ads REST API.

---

## STEP 1: Constants and Configuration (Lines 116–263)

- **Paths**: `BASE_DIR`, `RESULTS_DIR`, `CACHE_DIR`, `REPORTS_DIR`, `EXCEL_DIR`, `SAVED_COS_DIR`, `WHOLISTIC_SAVED_PATH`.
- **Labels**: `UNMATCHED_BRAND_LABEL = "#N/A (Missing Brand)"`.
- **Credentials**: `CREDENTIALS_PATH`, `CONFIG_PATH`, `GMC_CREDENTIALS`; API `TOKEN_URL`, `GOOGLE_ADS_BASE`, `GMC_SCOPE`.
- **CLIENT_IDS**: dict of client name → `merchant_id`, `customer_id`, `ga4_id` (Microscope, Simply Seattle, Grovemade, Monkey brands, Dungarees, etc.).
- **Limited / cache behavior**: `LIMITED_FIELDS_CUSTOMERS`, `SKIP_CACHE_ONCE_CLIENTS`, `RE_GATHER_ONCE_CLIENTS`.
- **Google Ads**: `GOOGLE_ADS_MAX_DAYS`, `GOOGLE_ADS_CHUNK_DAYS`, `GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS`, `LOOKBACK_DAYS`, `OLDEST_DATE_BY_CLIENT`, `ADS_EDA_CHUNK_DAYS`.
- **HTML report**: `HTML_MIN_REVENUE_*`, `HTML_MAX_ACTUAL_COS_*`, percentiles for data-driven thresholds.
- **ROAS buckets**: `ROAS_BUCKET_N_CLUSTERS`, `ROAS_BUCKET_*`, `PREFER_NONLINEAR_OVER_LINEAR`, `MIN_SPEND_VARIANCE_CV`, `MIN_MODEL_RELIABILITY_PCT`, `EXPECTED_COS_*`, `ROAS_BUCKET_USE_REVENUE_WEIGHTED_TARGET`.
- **Business logic**: `BREAK_EVEN_COS_SAFETY_FACTOR`, `EFFICIENCY_FRONTIER_PERCENTILE`, `INDUSTRY_BENCHMARK_COS`, `INDUSTRY_BY_CLIENT`, `COSTS_CALCULATED`, `COSTS_FROM_CLIENT`.
- Directories are created with `RESULTS_DIR.mkdir(...)` etc.

---

## STEP 2: Logging and Column/Structure Helpers (Lines 265–400)

- **setup_logger**: configures a logger with console and optional file handler; used as `logger = setup_logger("COS_OVERSEND")`.
- **_print_dataset_columns_and_samples**: prints DataFrame columns and sample values; optional write to file.
- **write_joined_with_rawdata_structure_report**: writes a .txt report of the joined dataset (GMC+Ads+GA4+rawdata): row/column counts, join-key coverage (Normalized_Product_ID, GA4 Revenue, etc.), then column list and samples.

---

## STEP 3: Dynamic Column Detection (Lines 402–646)

- **detect_product_columns**: regex on column names for product title/name and product ID; returns `product_name_col`, `product_id_col`, `all_candidates`.
- **detect_brand_columns**: regex for brand-like columns; returns `brand_col`, `all_candidates`.
- **detect_date_columns**: finds date column (including `segments.date`), validates with `pd.to_datetime`; fallback to `"Date"` if present.
- **detect_metric_columns**: categorizes columns into cost, revenue, click, conversion, impression; returns dict of lists and `all_metrics`.
- **log_data_source_columns**: full EDA-style log for a source: row/column counts, per-column dtype/null/unique/sample or range, then calls the detect_* functions and logs detected product/brand/date/metric columns.

---

## STEP 4: Product Name Overlap and EDA Reports (Lines 775–1917)

- **log_product_name_overlap**: normalizes product names (lowercase, strip) in GMC, Ads, GA4; logs unique counts and overlaps (GA4∩GMC, GA4∩Ads, GA4∩(GMC∪Ads)).
- **generate_pre_join_eda_report**: builds a .txt report **before** join:
  - Section 1: GMC — rows/columns, column list with coverage, detected product/brand/date, costOfGoodsSold, price coverage.
  - Section 2: Google Ads — same structure; query type and diagnostics (FULL/SIMPLIFIED, fallbacks); Cost/Conversion Value presence and COS impact when both zero.
  - Section 3: GA4 — rows/columns, product/date/metrics.
  - Summary, data source status, key findings, “DATA SOURCES: COST AND CONVERSION VALUE”, “DATA LIMITATIONS”, “NOTE FOR MODELING”, “NO VALID MODEL AND N/A ACTUAL COS”.
  - (Report writing to file is commented out; function returns `output_file`.)
- **generate_post_join_eda_report**: after join and revenue enrichment; reports shape, date coverage, entity (brand/product) coverage, “WHY EMPTIES AFTER THE JOIN?”, metric health (cost, conversions, conversion value, revenue), price coverage, revenue source distribution, top entities by cost/revenue, column inventory, sample rows.
- **generate_post_join_with_rawdata_eda_report**: after rawdata margin merge; join-key coverage, rawdata merge (Margin_Pct_Product, Cost_Product), date/entity coverage, metric health, price coverage, column inventory, sample rows.

---

## STEP 5: API and Cache Helpers (Lines 1919–2194)

- **flatten_dict**: recursively flattens nested dicts for DataFrame conversion (used for GMC API response).
- **load_oauth_config**: reads `google-ads.yaml`; requires `refresh_token`, `developer_token`, `client_id`, `client_secret` (ads or top-level); returns dict for Ads API.
- **fetch_access_token**: POST to `TOKEN_URL` with refresh_token; returns `access_token`.
- **get_cache_path** / **get_cache_metadata_path**: build paths under `CACHE_DIR` for a data type and client (and optional identifier).
- **load_cached_data** / **save_cached_data**: pickle load/save for DataFrames.
- **check_cache_for_all_clients**: for each client, checks existence of GMC, Ads, GA4, Joined_Base, Joined cache files; returns a status DataFrame.
- **fetch_gmc_products_standalone**: 
  - If `use_cache`, tries cache for `gmc_products_{merchant_id}`.
  - Else: authenticates via service account (YAML `gmc` or `GMC_CREDENTIALS`), calls Content API `products().list()`, paginates (250 per page), retries on 500/503/429, flattens with `flatten_dict`, builds DataFrame, saves to cache.

---

## STEP 6: Multivariate Modeling (Lines 2196–2828)

- **prepare_product_level_data_for_modeling**: from joined (unaggregated) DataFrame:
  - Picks revenue target (e.g. `Revenue (USD)`, `Conversion Value (USD)`), drops non-positive revenue.
  - Builds numeric features (cost, clicks, impressions, conversions, price, margin_pct_product, etc.) excluding leakage/IDs.
  - Optionally adds `cogs_pct` from margin_data/business_metrics.
  - Categoricals (brand, category, etc.) one-hot with top N levels; seasonal (month, dayofweek, year) from Date.
  - Drops zero-variance columns; returns `(X, y, feature_names, dates, df_meta)` and metadata (Brand, Cost, Entity, Cluster).
- **_select_top_features_by_ridge**: on scaled train data, selects top M features by Ridge |coefficient|.
- **test_multivariate_models**: 
  - IQR outlier removal on y; time-based or random 80/20 split.
  - Runtime feature selection (top M by Ridge), scaling, then fits LinearRegression, Ridge, Lasso, RandomForest, GradientBoosting; best by holdout R²; refits best on full data; computes feature importance.
  - Returns dict with `fitted_model`, `scaler`, `selected_indices`, `selected_feature_names`, holdout R², overfitting flag, etc.
- **compute_multivariate_cos_per_entity**: from fitted model predictions, aggregates by Entity (and by Brand); COS = cost / pred_revenue * 100; caps by mathematical max when margin_map/business_metrics available; returns entity→(cos, confidence) and brand→(cos, confidence).
- **compute_per_entity_multivariate_topk** / **compute_per_brand_multivariate_topk**: fit small Ridge (top-K features) per entity or per brand; return entity/brand → (cos, r2) for use in HTML/per-entity Multi COS.

---

## STEP 7: Google Ads and GA4 Fetch (Lines 2829–3754)

- **_fetch_google_ads_eda_style_single**: one chunk; GAQL on `shopping_performance_view` (campaign, segments.date, device, product_item_id, product_title, metrics); POST to searchStream; retries 500/503 with backoff; parses to DataFrame with Cost (USD), Conversion Value (USD), etc.
- **fetch_google_ads_eda_style**: splits date range into chunks (`ADS_EDA_CHUNK_DAYS`); calls single-chunk fetch per chunk; concatenates, dedupes, sorts; optionally saves to cache.
- **fetch_google_ads_shopping_performance_standalone**:
  - Cache: if `use_cache`, load by client and date range; return if hit.
  - FULL vs SIMPLIFIED: non-limited accounts try FULL first; on 400 switch to SIMPLIFIED. Limited accounts use SIMPLIFIED (optional 1-day FULL probe). Chunk size 14 days (limited) or 180 days.
  - _post_retry: every POST retries 500/503 with exponential backoff.
  - Parses searchStream response (camelCase/snake_case), builds rows with Cost (USD), Conversion Value (USD), Product Item ID, Product Title, etc.
  - If shopping returns 0 rows: build from campaign (SHOPPING/PERFORMANCE_MAX then all types) or customer report; same chunking.
  - If Shopping has rows but Cost/Conversion Value all zero: campaign/customer fallback to backfill by date.
  - Saves to cache when `use_cache`; returns (DataFrame, error_diagnostics).
- **ga4_authenticate_standalone**: builds GA4 client (service account or credentials).
- **fetch_ga4_product_data_standalone**: runs GA4 report (e.g. date, itemName, revenue, purchases); optional cache by client and date range; returns DataFrame with Date, Product Name, GA4 Revenue, GA4 Purchases.

---

## STEP 8: Cache and Oldest-Date Logic (Lines 3756–3780)

- **determine_oldest_available_date**: if joined_data cache exists, reads min Date from it; else uses `OLDEST_DATE_BY_CLIENT` or `end_date - timedelta(LOOKBACK_DAYS)`.

---

## STEP 9: GA4-by-Date-Brand and Join (Lines 3781–4304)

- **_augment_joined_with_ga4_by_date_brand**: for rows that have no GA4 Revenue (e.g. unmatched product names), aggregates GA4 by Date+Brand and fills in GA4 Revenue so “Unmatched” rows still get revenue where possible.
- **join_gmc_googleads_with_ga4_standalone**:
  - If `use_cache` and joined_data cache exists: load and return (joined_df, True).
  - Else:
    - Log sources; detect product/brand/date columns in GMC, Ads, GA4.
    - **Option 1 (product-level)** if Ads has non-empty product names:
      - Normalize product name and Product Item ID in Ads; aggregate Ads by Date + Normalized_Product_Name.
      - GMC: normalize product name and offerId; merge Ads→GMC: first on Normalized_Product_ID, then fallback on Normalized_Product_Name for unmatched; then merge Ads (no ID) on name.
      - Merge GA4 on (Date, Normalized_Product_Name) or Date only.
      - Save joined_base; load rawdata margin and merge with **merge_rawdata_margin_into_joined** (on Normalized_Product_ID).
    - **Option 3 (date+brand)** if Ads product names empty but GMC has brand:
      - Aggregate Ads by Date only; build Date×Brand grid from GMC brands; distribute metrics (and GA4) equally across brands per date; merge with GMC one row per brand; merge GA4 by date and distribute.
  - Save joined_data to cache; return (joined_df, False).

---

## STEP 10: Revenue Enrichment and Grouping (Lines 4306–4610)

- **enrich_revenue_with_ga4**: builds unified revenue: prefer Conversion Value (USD); else Price×Conversions; then override with GA4 Revenue where (Date, Product) match; adds “Revenue Source” and “Revenue (USD)”.
- **add_grouping_columns**: adds price bands (e.g. under/over $100) and other grouping columns used later for clustering and reports.
- **normalize_brand_names**: standardizes brand strings (strip, lowercase, replace known variants); missing/empty → `UNMATCHED_BRAND_LABEL`.

---

## STEP 11: Aggregation by Brand (Lines 4612–4882)

- **aggregate_by_brand**: groups joined data by Brand (and optionally Date); sums Cost, Revenue, Clicks, Conversions, etc.; computes Actual_COS (cost/revenue*100), mean price, counts; used for brand-level COS table and modeling.

---

## STEP 12: Clustering (K-Means, Elbow, Silhouette) (Lines 4884–5379)

- **_get_entity_revenue_spend_filtered**: filters aggregated entity DataFrame to positive revenue and spend; returns filtered frame for clustering.
- **_choose_k_elbow_or_silhouette**: chooses number of clusters (k) via elbow or silhouette when `ROAS_BUCKET_USE_DATA_DRIVEN_K`; else uses `ROAS_BUCKET_N_CLUSTERS`.
- **_name_price_clusters_by_ranges**, **_name_1d_clusters_by_order**, **_name_clusters_by_centroids**: name clusters for display (price ranges, revenue/spend order, centroids).
- **cluster_entities_by_revenue_spend**: 2D K-Means on (revenue, spend) or 1D; assigns cluster labels and names.
- **cluster_entities_by_revenue_spend_separate**, **cluster_entities_by_revenue_only**, **cluster_entities_by_price**: variants (revenue-only, price-based) for different report views.

---

## STEP 13: Historical Data for Per-Entity ML (Lines 5380–5543)

- **prepare_historical_data_for_modeling**: from raw joined data (with Date):
  - Chooses entity = Product (if product names present) else Brand.
  - Aggregates by (Entity, Date): sum Cost, Revenue, Clicks, Conversions, etc.
  - Normalizes brand names; adds month, month_sin, month_cos; deseasonalizes revenue and spend (revenue_deseason, spend_deseason) for optional use in models.
  - Returns one row per (Entity, Date) for time-series modeling.

---

## STEP 14: Statistical / Curve Models (Lines 5545–6510)

- **fit_linear_model**: `Revenue = a*Spend + b` via scipy `linregress`; R², AIC, p_value.
- **fit_quadratic_model**, **fit_logarithmic_model**, **fit_power_law_model**, **fit_exponential_decay_model**, **fit_hill_function_model**, **fit_sigmoid_model**: curve_fit for each; R², AIC, p_value, predict_func.
- **_pvalue_from_r2_np**: F-test p-value from R² and n, p.
- **validate_model_quality**: checks R², residual skew, normality (e.g. Shapiro); sets residual_caution when |skew|>2 or normality rejected.
- **remove_outliers_iqr**: IQR-based outlier removal on spend/revenue.
- **test_all_models_for_case**: for one entity’s (spend, revenue) series: optionally remove outliers, fit all 7 curves, choose best by AIC (with `PREFER_NONLINEAR_OVER_LINEAR`), time-based holdout R²; returns best_model, reliability, residual_caution.
- **perform_eda_analysis**: EDA on spend/revenue (summary stats, correlation).
- **calculate_model_reliability_score**: combines R², holdout, residual caution, sample size into a 0–100 reliability score.
- **analyze_historical_data_for_cos_improvement**: orchestrates per-entity: prepare historical data, test_all_models_for_case, calculate_ml_optimized_cos_target, reliability; returns brand/entity → model and COS results.

---

## STEP 15: COS Calculation Helpers (Lines 6512–6910+)

- **estimate_shipping_cost_pct**: AOV-based shipping % (e.g. &lt;50→17.5%, &lt;200→12.5%, …).
- **compute_aov_from_joined_data**: total Revenue / total Conversions.
- **calculate_margin_based_ltv_multiplier**: margin → LTV multiplier (e.g. ≥40%→1.5).
- **calculate_ml_optimized_cos_target**: from brand’s best model, searches spend range to maximize profit (Revenue*(1-total_expenses)-Spend or Revenue-Spend); optimal COS = optimal_spend/optimal_revenue*100; returns (ml_cos, confidence, model_type).
- **compute_mathematical_reliability**: 85 (margin from data), 70 (COGS override), 55 (fallback COGS).
- **calculate_hybrid_math_multi_cos_target**: blend Mathematical and Multivariate COS by math_reliability and multi_confidence.
- **calculate_hybrid_cos_target**: blend Mathematical and ML COS; reduces ML weight when holdout R²&lt;0 or residual_caution.
- **select_best_cos_method_math_multi_hybrid**: rules to pick Mathematical vs Multivariate vs Hybrid (overfitting, holdout R²&lt;0.30, no margin, etc.).
- **calculate_ideal_cos_target**: StatBid formula: total_expenses = COGS + shipping + processing + other + desired_profit; Target COS = (1 - total_expenses)*100 (or lifetime variant); uses AOV for dynamic shipping, margin for COGS/LTV when no override.
- **_get_revenue_from_row**, **_compute_total_expenses_frac**: helpers for revenue and COGS/expense from row and business_metrics.
- **compute_break_even_target_cos**: when margin missing; target = safety_factor * (spend/(AOV*conversions))*100.
- **get_benchmark_cos_for_client**: industry benchmark from `INDUSTRY_BY_CLIENT` and `INDUSTRY_BENCHMARK_COS`.

---

## STEP 16: Display Table, HTML, Excel, Statistical Report (Lines ~6785–~12150)

- **get_html_display_table**: builds the main table for HTML/Excel (Actual COS, Expected COS, Headroom, Scale Confidence, Suggested tROAS, etc.) from final comparison DataFrame.
- **generate_html_report**: produces the main HTML report (products/brands, filters, charts, ROAS buckets, price bands, product type groups); uses data-driven min revenue / max Actual COS thresholds; excludes unreliable products per config.
- **build_roas_buckets_sheet**: builds ROAS bucket table (bucket ID, target tROAS, count, etc.) for Excel.
- **generate_statistical_methods_report**: .txt report describing methods (EDA, models, Mathematical vs ML vs Multivariate vs Hybrid, reliability, “No valid model”, “N/A Actual COS”).
- **run_cos_pipeline_from_data**: core pipeline function: load margin and business metrics, join (GMC+Ads+GA4, rawdata), enrich revenue, normalize brands, add grouping columns, aggregate by brand, run multivariate (prepare_product_level_data_for_modeling, test_multivariate_models, compute_multivariate_cos_per_entity), prepare historical data, analyze_historical_data_for_cos_improvement (per-entity ML), compute Actual/Expected COS and select best method (Math/Multi/Hybrid), build comparison table, cluster (revenue/spend, price, PT1), generate HTML/Excel/statistical report, save results and optional wholistic pickle.

---

## STEP 17: main() and CLI (Lines 12151–12708)

- **main(client_name, start_date, end_date, use_cache, load_existing, skip_reports, log_file)**:
  - If **load_existing**: load saved COS results (final_df, cluster tables, etc.); regenerate HTML, Statistical Methods report, Excel (Products/Brands, ROAS Buckets, Price Groups, Product Type Groups); return.
  - Else: resolve dates (cache oldest or `OLDEST_DATE_BY_CLIENT` or 1-year lookback), load margin data and business metrics, **prompt_user_costs_menu** (processing_pct, other_pct, desired_profit_pct), load config and fetch access token, fetch GMC (if merchant_id), fetch Google Ads (cached or fresh), fetch GA4 (if ga4_id), then call **run_cos_pipeline_from_data** with gmc_df, googleads_df, **ga4_df=empty** (GA4 not used in join to avoid reducing rows), and **ga4_original_df** for revenue enrichment.
- **if __name__ == "__main__"**:
  - Parses CLI: `--cache`/`--use-cache`, `--no-cache`/`--fresh`, `--clear-cache`, `--load-existing`, `--wholistic-load`, `--check-cache`.
  - **--check-cache**: runs check_cache_for_all_clients and exits.
  - **--wholistic-load**: run_wholistic_analysis(load_existing_only=True) and exit.
  - Client list: from args or “all” or interactive.
  - One-time: clear cache for SKIP_CACHE_ONCE_CLIENTS; create sentinel so next run uses cache. Same for RE_GATHER_ONCE_CLIENTS (force fresh once).
  - **run_one_client**: calls main(client_name, use_cache, load_existing); handles RE_GATHER_ONCE sentinel.
  - **Interactive**: loop — choose Wholistic (1) vs Per-client (2). If Wholistic: run_wholistic_analysis. If Per-client: choose Run new (1) vs Load historical (2); if new and cache not set by CLI, ask cached vs new data; then client menu (number, A=all, B=from N to end, C=comma-separated), then run_one_client for each selected client.

---

## Data Flow Summary

1. **Config & clients** → paths, CLIENT_IDS, constants.
2. **Credentials** → OAuth from google-ads.yaml; GMC from YAML or gmc_credentials.json.
3. **Fetch** → GMC products, Google Ads (FULL/SIMPLIFIED, chunked, fallbacks), GA4 (product/date).
4. **Join** → Option 1 (product-level: Ads×GMC on ID/name, then GA4) or Option 3 (date×brand); merge rawdata margin.
5. **Enrich** → Revenue (USD), Revenue Source; normalize brands; add grouping columns.
6. **Aggregate** → By brand (and date where needed) for Actual COS and inputs to ML.
7. **Multivariate** → Product-level X,y; feature selection; train/test; best model; per-entity/brand Multi COS.
8. **Per-entity ML** → Historical (Entity, Date); 7 curves; best by AIC; ML-optimized COS; reliability.
9. **COS selection** → Mathematical (ideal_cos from margin/COGS), Multivariate, Hybrid; select_best_cos_method_math_multi_hybrid.
10. **Output** → Comparison table, clustering (revenue/spend, price, PT1), HTML report, Excel, Statistical Methods .txt, optional wholistic save.

This is the full step-by-step flow of the script from top to bottom and from run start to reports.
