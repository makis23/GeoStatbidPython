# COS Overspend/Underspend Analyzer — Every Step's Code Reference

This document maps each pipeline step to its function(s) and line numbers in  
`COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py`.

---

## STEP 1: LOADING MARGIN DATA

**Where it runs:** `main()` (around 10717).

**Functions:**

| Function | Lines | What it does |
|----------|-------|----------------|
| `load_margin_data(client_name)` | 7038–7162 | Loads `{Client Name} Margin.csv` (Brand, Margin_Pct). Tries fallbacks: HockeyMonkey CA → HockeyMonkeyCA Margin.csv; HockeyMonkey → HockeyMonkeyUS Margin.csv. If no margin file, tries `{Client Name} Product Feed.tsv/.csv` and calls `load_margin_data_from_product_feed()`. Standardizes Brand and Margin_Pct columns (handles "Average of Net Marg", "Margin %", etc.). Drops "Grand Total" rows. |
| `load_business_metrics(client_name, margin_data)` | 7198–7271 | Loads `cos_business_metrics.json` or `{Client}_business_metrics.json`. Maps keys (aov, ltv, cogs_pct, shipping_pct, processing_pct, other_pct, desired_profit_pct, optimize_for_lifetime). When JSON has no COGS, computes from margin file via `_compute_default_cogs_from_margin_file()`. |
| `_compute_default_cogs_from_margin_file(client_name)` | 7164–7195 | COGS% = 100 − mean(Margin_Pct) from margin file; used when no JSON override. |

---

## STEP 2: FETCHING DATA FROM APIs

**Where it runs:** `main()` (around 10723).

**Functions:**

| Function | Lines | What it does |
|----------|-------|----------------|
| `fetch_gmc_products_standalone(merchant_id, use_cache, client_label, gmc_cfg_from_yaml)` | 1968–2080 | Uses Content API v2.1 (products.list). Cache: `get_cache_path("gmc_products", client_label, merchant_id)`. Auth: service account from YAML `gmc` or `GMC_CREDENTIALS`. Paginates (maxResults=250), retries on 500/503/429. Flattens with `flatten_dict()`, saves to cache. |
| `fetch_google_ads_eda_style(customer_id, config, access_token, start_date, end_date, client_label)` | 2757–2812 | Used when `use_cache=False`. Single GAQL (shopping_performance_view: campaign, date, device, product_item_id, product_title, clicks, impressions, cost_micros, conversions, conversions_value, ctr, average_cpc). Chunks by `ADS_EDA_CHUNK_DAYS` (~186 days). Uses `_fetch_google_ads_eda_style_single()` per chunk. Saves to cache after fetch. |
| `_fetch_google_ads_eda_style_single(...)` | 2699–2754 | One POST to `googleAds:searchStream`; returns (DataFrame, None) or (empty, error dict). |
| `fetch_google_ads_shopping_performance_standalone(customer_id, config, access_token, start_date, end_date, use_cache, client_label)` | 2814–3392 | Used when `use_cache=True`. Cache key: `googleads`, client_label, `customer_id_start_end`. SIMPLIFIED GAQL only (no full-query probe). Chunks by `GOOGLE_ADS_CHUNK_DAYS` (180), cap range `GOOGLE_ADS_MAX_DAYS` (3.5 years). Parses camelCase/snake_case. If shopping returns 0 rows: fallback campaign (SHOPPING/PMax) → campaign (all types) → customer-level; builds synthetic rows with "All (campaign-level)". |
| `ga4_authenticate_standalone()` | 3395–3426 | Builds GA4 client from `google-ads.yaml` → `ga4` (refresh_token, client_id, client_secret). |
| `fetch_ga4_product_data_standalone(ga4_id, client, start_date, end_date, use_cache, client_label)` | 3429–3589 | Cache: `ga4_product`, client_label, `ga4_id_start_end`. RunReportRequest: dimensions date + itemName, metrics itemRevenue + itemsPurchased. If all itemName = "Uncategorized", falls back to date-only report. On permission/error, retries with date-only report. Saves to cache. |

---

## STEP 3: JOINING DATA SOURCES

**Where it runs:** `run_cos_pipeline_from_data()` (around 10167).

**Function:** `join_gmc_googleads_with_ga4_standalone(gmc_products, googleads_data, ga4_data, client_label, use_cache, save_to_cache)` — **3728–4131**

**Logic:**

- **Cache:** `get_cache_path("joined_data", client_label)`. If hit, return (cached_df, True).
- **Column detection:** `detect_product_columns`, `detect_brand_columns`, `detect_date_columns` on GMC, Ads, GA4.
- **Path choice:**
  - **Option 1 (product-level):** Google Ads has non-empty Product Name/Title.
    - Normalize product name and Product Item ID on Ads; aggregate Ads by Date + Normalized_Product_Name (sum metrics).
    - Merge GMC: first on Normalized_Product_ID (offerId = Product Item ID), then product name for unmatched.
    - Merge GA4 on (Date, Normalized_Product_Name) or Date only if GA4 is date-only.
    - Merge rawdata margin: `load_rawdata_product_margin(client_label)` then `merge_rawdata_margin_into_joined()`.
  - **Option 3 (date+brand):** Ads product names empty but GMC has brand.
    - Aggregate Ads by Date only; build Date×Brand grid from GMC brands; distribute metrics evenly per brand; merge GA4 by Date and distribute.
- **Cache:** Saves `joined_base` then `joined_data` (with rawdata when Option 1). Returns (joined_df, False).

**Also used in pipeline:**

- `enrich_revenue_with_ga4(joined_df, ga4_df)` — 4135–4251: Sets `Revenue (USD)` from Conversion Value (USD), overwrites with GA4 where matched; adds `Revenue Source`.
- `add_grouping_columns(joined_df)` — 4252–4298: Adds Price_Range, PT1–PT4 for grouping.

---

## STEP 4: AGGREGATING BY BRAND

**Where it runs:** `run_cos_pipeline_from_data()` (around 10269).

**Function:** `aggregate_by_brand(joined_df, client_label)` — **4444–4710**

**Logic:**

- Detects product vs brand: product key = Product Name / Product Title / Normalized_Product_Name if non-empty; else Option 3 (brand only). Brand column from `detect_brand_columns` or Brand/brand.
- `normalize_brand_names(joined_df, brand_col)`.
- Coerces numeric metrics (Cost, Conversion Value, Conversions, Clicks, Impressions, GA4 Revenue, GA4 Purchases, Revenue (USD)) to numeric.
- Builds agg dict: Date=first, metrics=sum, others first/sum; if product-level keeps Margin_Pct_Product, Cost_Product.
- **Product-level:** `groupby(product_key)` → renames to `Product`, sets `Entity = Product`, fills missing brand with `UNMATCHED_BRAND_LABEL`.
- **Brand-level:** `groupby(brand_col)` → `Entity = brand`; if Margin_Pct_Product in joined, revenue-weighted `Margin_Pct_From_Rawdata` per brand and merges.
- Rows with missing brand are kept as "No brand" in main result. Returns (aggregated_df, empty DataFrame).

---

## STEP 5: PREPARING HISTORICAL DATA FOR MODELING

**Where it runs:** `run_cos_pipeline_from_data()` (around 10319).

**Function:** `prepare_historical_data_for_modeling(raw_data, client_label)` — **5226–5365**

**Logic:**

- Uses **joined** (raw) data with Date. Finds product column (Normalized_Product_Name, Product Name, Product Title) and brand column.
- Normalizes brand names. Converts Date to datetime.
- Finds spend column (e.g. Cost (USD)) and revenue column (Conversion Value (USD) or GA4 Revenue).
- Entity = product if product data else brand. Aggregates by (entity_col, Date): sum spend, revenue, Clicks, Conversions, Impressions, GA4 Revenue, GA4 Purchases; keeps brand when product-level.
- Drops empty product names; sets `Entity`. Adds seasonality: month, month_sin, month_cos, revenue_deseason, spend_deseason. Returns grouped DataFrame for modeling.

---

## STEP 6: STATISTICAL ANALYSIS

**Where it runs:** `run_cos_pipeline_from_data()` (around 10327).

**Functions:**

| Function | Lines | What it does |
|----------|-------|----------------|
| `analyze_historical_data_for_cos_improvement(historical_data, client_label, business_metrics)` | 6077–6277 | EDA via `perform_eda_analysis()`. Finds spend/revenue columns. Per entity (product or brand): if ≥8 valid (spend>0, revenue>0) points, runs `test_all_models_for_case()` (linear, quadratic, log, power, exponential, Hill, sigmoid); else for products uses brand-level fallback. Builds `brand_models`. Also fits brand-level and global (Date-only) models. Computes global ML COS via `calculate_ml_optimized_cos_target()`. Returns dict: eda_results, brand_models, brand_level_models, ml_global_cos, ml_global_rel, client_label. |
| Multivariate block (in pipeline, ~10338–10422) | — | `prepare_product_level_data_for_modeling(joined_df, ...)` → X, y, feature_names, dates, df_meta. If enough rows, `test_multivariate_models()`; then `compute_multivariate_cos_per_entity()`, per-cluster and per-entity/per-brand top-K. Fills `analysis_results['multivariate_*']`. |

**Supporting model functions (used inside Step 6):**

- `fit_linear_model`, `fit_quadratic_model`, `fit_logarithmic_model`, `fit_power_law_model`, `fit_exponential_decay_model`, `fit_hill_function_model`, `fit_sigmoid_model` — 5374–5695
- `test_all_models_for_case(spend, revenue, case_name, min_n, dates)` — 5756–5873
- `perform_eda_analysis(historical_data, client_label)` — 5875–6011
- `calculate_ml_optimized_cos_target(...)` — 6311–6405

---

## STEP 7: CALCULATING COS TARGETS AND COMPARING

**Where it runs:** `run_cos_pipeline_from_data()` (around 10425).

**Function:** `compute_comparison_df_with_ideal_cos(aggregated_df, margin_data, business_metrics, analysis_results, client_label)` — **9281–9692**

**Logic:**

- Merges margin (Brand → Margin_Pct); fallback when no margin file: use business_metrics COGS only. Margin priority: Margin_Pct_Product (rawdata) > Margin_Pct_From_Rawdata > Margin CSV.
- Revenue for Actual_COS: prefer Revenue (USD) > Conversion Value (USD) > GA4 Revenue.
- `Actual_COS` = (spend / revenue) * 100.
- `Mathematical_COS` = `_ideal_cos_for_row(row, business_metrics)` when margin or cogs available.
- Fills ML_Optimized_COS, ML_Confidence, ML_Method per entity from `brand_models` via `calculate_ml_optimized_cos_target()`.
- Fills Multivariate_Optimized_COS, Multi_Per_Product_COS/Rel, Multi_Per_Brand from `analysis_results` (multivariate_cos_per_entity, multivariate_per_brand_cos_rel, etc.).
- Target_COS / Ideal_COS = Mathematical_COS (economic ceiling). Expected_COS = best model (ML entity/brand/global or Multi) by Scale_Confidence; if best is global, use second-best non-global when available.
- Headroom = Expected_COS − Actual_COS. Sets COS_Method_Used, COS_Confidence_Pct, n_observations from EDA. Returns comparison_df.

---

## STEP 8: IDENTIFYING OVERSENDERS & UNDERSPENDERS

**Where it runs:** `run_cos_pipeline_from_data()` (around 10439).

**Function:** `identify_overspenders_underspenders(comparison_df, brand_models, client_label)` — **7274–7422**

**Logic:**

- If Actual_COS missing, computes from Cost (USD) / revenue column (Conversion Value or GA4).
- Status: benchmark = Expected_COS. Overspender = Actual_COS > Expected_COS; Underspender = Actual_COS < Expected_COS; else Not Profitable when Expected missing or ≤0.
- Money impact: Excess_Spend (overspenders) = cost − ideal_spend; Money_Left_on_Table (underspenders) = ideal_spend − cost; ideal_spend = revenue * (Expected_COS or Ideal_COS) / 100. Uses same revenue column as Actual_COS (Conversion Value or GA4 when Conversion Value zero). Returns result_df (final_df).

---

## STEP 9: GENERATING REPORTS

**Where it runs:** `run_cos_pipeline_from_data()` (around 10478).

**Functions:**

| Function | Lines | What it does |
|----------|-------|----------------|
| `build_brand_weekly_for_html(joined_df, final_df, client_label)` | 9743–9785 | Builds Brand × Week series for time chart; used for HTML. |
| `get_html_display_table(comparison_df)` | 7426–7492 | Applies HTML table filters (min revenue percentile, max Actual COS percentile, reliability, etc.); returns filtered DataFrame. |
| `generate_html_report(comparison_df, client_label, output_dir, unmatched_df, business_metrics, brand_weekly_df, joined_df, cluster_summary_df, cluster_weekly_df, group_pt1_summary_df, group_pt1_weekly_df)` | 7494–8635 | Writes interactive HTML: Option 3 detection, dynamic Product/Brand labels, summary stats, main COS table, business metrics block, data coverage, price-band and PT1 tables/charts, time series. Saves to REPORTS_DIR with timestamp. |
| `generate_statistical_methods_report(...)` | 8636–9261 | Optional detailed statistical methods report. |
| `save_cos_report_data(client_name, start_date, end_date, final_df, cluster_summary_df, cluster_weekly_df, group_pt1_summary_df, group_pt1_weekly_df, business_metrics, unmatched_df, brand_weekly_df, joined_df)` | 10063–10096 | Pickles report data to `SAVED_COS_DIR / {client}_cos_results.pkl` for `--load-existing` regeneration. |
| `load_saved_cos_results(client_name)` | 10100–10110 | Loads pickle for HTML-only regeneration. |

---

## Pipeline entry points

| Function | Lines | Role |
|----------|-------|------|
| `main(client_name, start_date, end_date, use_cache, load_existing)` | 10622–10820+ | If load_existing: load saved COS results and regenerate HTML only. Else: Step 1 (margin + business_metrics), Step 2 (GMC, Ads, GA4), then `run_cos_pipeline_from_data()`. |
| `run_cos_pipeline_from_data(client_name, gmc_df, googleads_df, ga4_df, start_date, end_date, margin_data, business_metrics, use_cache, log_file, pre_join_eda_path, ga4_original_df)` | 10117–10617 | Steps 3 → 4 → 5 → 6 (incl. multivariate) → 7 → 8 → 9 (brand weekly, display table, cluster/PT1 tables, HTML, Excel, save_cos_report_data). Incremental append when from_cache and end_date > max cached date. |

---

## Key constants (used across steps)

- **Paths:** BASE_DIR, RESULTS_DIR, CACHE_DIR, REPORTS_DIR, EXCEL_DIR, SAVED_COS_DIR, CONFIG_PATH, GMC_CREDENTIALS.
- **Clients:** CLIENT_IDS (merchant_id, customer_id, ga4_id); LIMITED_FIELDS_CUSTOMERS; SKIP_CACHE_ONCE_CLIENTS; RE_GATHER_ONCE_CLIENTS.
- **Dates:** GOOGLE_ADS_MAX_DAYS, GOOGLE_ADS_CHUNK_DAYS, ADS_EDA_CHUNK_DAYS, LOOKBACK_DAYS, OLDEST_DATE_BY_CLIENT.
- **HTML:** HTML_MIN_REVENUE_FALLBACK, HTML_MAX_ACTUAL_COS_FALLBACK, HTML_MIN_REVENUE_PERCENTILE, HTML_MAX_ACTUAL_COS_PERCENTILE.
- **Labels:** UNMATCHED_BRAND_LABEL = "#N/A (Missing Brand)".

---

*Generated from COS_OVERSEND_UNDERSPEND_ANALYZER_UPDATED (2).py — line numbers may shift if the file is edited.*
