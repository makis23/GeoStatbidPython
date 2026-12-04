# abtesting.py — Every Code Step and Its Purpose

Step-by-step explanation of what each part of the script does.

---

## 1. Module docstring and imports (Lines 1–23)

| Step | Code / Area | Purpose |
|------|-------------|--------|
| 1.1 | Docstring | Describes the script: standalone A/B testing data extraction, 1-year data like COS analyzer, EDA reports. Data sources: Google Ads (impressions, clicks, conversions, conversion value), GA4 (revenue, transactions by item/state). Run: `python abtesting.py`; Simply Seattle; Ads cache preferred. |
| 1.2 | `pathlib`, `datetime`, `typing` | Paths, dates, type hints. |
| 1.3 | `sys`, `json`, `yaml`, `pickle`, `time`, `requests`, `pandas` | CLI, config/credentials, cache, HTTP, data frames. |

---

## 2. Optional dependencies (Lines 25–52)

| Step | Code | Purpose |
|------|------|--------|
| 2.1 | `try: import numpy, scipy.stats` | A/B tests need numpy/scipy; set `NUMPY_AVAILABLE` and fallback to `None` if missing. |
| 2.2 | `try: dateutil.relativedelta` | Exact 6‑month split (baseline/test); fallback to `timedelta` if missing. |
| 2.3 | `try: matplotlib` + `use("Agg")` | Non-interactive backend for saving PNGs; set `MATPLOTLIB_AVAILABLE`. |
| 2.4 | `try: google.oauth2.service_account`, `googleapiclient.discovery` | GMC Content API; set `GMC_AVAILABLE`. |

---

## 3. Paths and constants (Lines 54–86)

| Step | Code | Purpose |
|------|------|--------|
| 3.1 | `BASE_DIR`, `CONFIG_PATH`, `CREDENTIALS_PATH`, `GMC_CREDENTIALS`, `TOKEN_URL`, `CACHE_DIR` | Where config, OAuth, GMC creds, token URL, and cache live. |
| 3.2 | `GOOGLE_ADS_BASE`, `LIMITED_FIELDS_CUSTOMERS`, `GOOGLE_ADS_MAX_DAYS`, `GOOGLE_ADS_CHUNK_DAYS`, `GOOGLE_ADS_CHUNK_DAYS_LIMITED_FIELDS` | Ads API base URL; customer IDs that get simplified queries and 14‑day chunks; max range 3 years; chunk sizes (180 vs 14 days). |
| 3.3 | `CLIENT_IDS` | Per-client `merchant_id`, `customer_id`, `ga4_id` (e.g. Simply Seattle, Dungarees). |
| 3.4 | `US_STATES` | Set of US state names (+ DC) for “Per State” A/B mode and GA4 region filter. |

---

## 4. Google Ads cache helpers (Lines 88–118)

| Step | Function | Purpose |
|------|----------|--------|
| 4.1 | `_ads_cache_path(client_label, customer_id, start_date, end_date)` | Build cache file path: `cache/{Client}_googleads_{customer_id}_{start}_{end}.pkl`. |
| 4.2 | `_ads_load_cache(cache_path)` | Load DataFrame from pickle; return `None` if missing or error. |
| 4.3 | `_ads_find_any_cache(client_label, customer_id)` | Find any existing Ads cache for that client/customer (e.g. from COS); return newest by mtime. Used when API returns 500 to fall back to any cache. |
| 4.4 | `_ads_save_cache(data, cache_path)` | Save DataFrame to pickle; create parent dir; log on error. |

---

## 5. Dict flattening and GMC cache (Lines 121–166)

| Step | Function | Purpose |
|------|----------|--------|
| 5.1 | `_flatten_dict(d, prefix)` | Recursively flatten nested dict for DataFrame: nested keys become `prefix.key`, lists of dicts → JSON string, other lists → comma‑sep string. Same as COS. |
| 5.2 | `_gmc_cache_path(client_label, merchant_id)` | Path for GMC products cache: `cache/{Client}_gmc_products_{merchant_id}.pkl`. |
| 5.3 | `_gmc_load_cache` / `_gmc_save_cache` | Load/save GMC products DataFrame to pickle. |

---

## 6. GMC products fetch (Lines 163–224)

| Step | Code | Purpose |
|------|------|--------|
| 6.1 | `fetch_gmc_products_standalone(merchant_id, use_cache, client_label)` | If cache and file exists, load and return. |
| 6.2 | | If GMC libs or `gmc_credentials.json` missing, return empty DataFrame. |
| 6.3 | | Build Content API client from service account; `products().list(merchantId, maxResults=250)`. |
| 6.4 | | Paginate with `list_next`; retry on 500/503/429 with exponential backoff; log every 10 pages. |
| 6.5 | | Flatten each product with `_flatten_dict`, build DataFrame, optionally save cache. |

---

## 7. Google Ads shopping performance fetch (Lines 226–420)

| Step | Code | Purpose |
|------|------|--------|
| 7.1 | `fetch_google_ads_shopping_performance_standalone(...)` | If cache path exists and `use_cache`, load cache and return. |
| 7.2 | | Cap date range to `GOOGLE_ADS_MAX_DAYS` (3 years) from end. |
| 7.3 | `_build_query(c_start, c_end, simplified)` | Build GAQL: **simplified** = fewer fields (for LIMITED_FIELDS customers); **full** adds `network_type`, search impression share metrics. From `shopping_performance_view`. |
| 7.4 | | Set URL, headers (Bearer, developer_token, optional login_customer_id). |
| 7.5 | `_post_retry(json_payload, ...)` | POST to searchStream; retry on 500/503 with backoff; return last response. |
| 7.6 | | For LIMITED_FIELDS: use 14‑day chunks; optionally probe 1‑day FULL query; if 200, use FULL; else SIMPLIFIED. |
| 7.7 | | Loop over date chunks; POST each query; on 400 with FULL, retry same chunk with SIMPLIFIED. |
| 7.8 | | Parse each result: campaign name, date, device, product_item_id, product_title, clicks, impressions, cost_micros→USD, conversions, conversions_value, ctr, average_cpc→USD; append to `rows`. |
| 7.9 | | If result empty and (LIMITED_FIELDS or SIMPLIFIED): fallback query `campaign` for SHOPPING/PERFORMANCE_MAX by date → cost and conversion value; build one row per date with "All (campaign)" product. |
| 7.10 | | If non-empty: parse Date, save cache if `use_cache`, return `(df, diagnostics)`. |
| 7.11 | | On HTTPError: if `use_cache`, try `_ads_find_any_cache` and return that DataFrame; else empty + diagnostics. |

---

## 8. GA4 import and OAuth (Lines 423–477)

| Step | Code | Purpose |
|------|------|--------|
| 8.1 | `try: google.analytics.data_v1beta`, `Credentials` | GA4 Data API; set `GA4_AVAILABLE`. |
| 8.2 | `load_oauth_config()` | Read `credentials.json` and `google-ads.yaml`; take refresh_token, developer_token, login_customer_id from config/ads; client_id/secret from config or `installed` in credentials. Raise if required fields missing. |
| 8.3 | `fetch_ads_access_token(oauth_cfg)` | POST to Google token URL with refresh_token, client_id, client_secret, grant_type=refresh_token; return `access_token`. |

---

## 9. GA4 auth and report fetchers (Lines 479–597)

| Step | Function | Purpose |
|------|----------|--------|
| 9.1 | `ga4_authenticate()` | Read `google-ads.yaml` → `ga4` section; build `Credentials` with refresh_token, client_id/secret, analytics.readonly scope; return `BetaAnalyticsDataClient(credentials=creds)` or None. |
| 9.2 | `fetch_ga4_product(ga4_id, client, start_date, end_date)` | RunReport: dimensions date, itemName; metrics itemRevenue, itemsPurchased. Return DataFrame with Date, Item Name, Revenue, Transactions; coerce dates, map "(not set)"/empty to "Uncategorized". |
| 9.3 | `fetch_ga4_region(...)` | Same but dimensions date, region (State). Return Date, State, Revenue, Transactions; normalize State. |
| 9.4 | `fetch_ga4_product_region(...)` | Dimensions date, itemName, region. Return Date, Item Name, State, Revenue, Transactions for full merge. |
| 9.5 | `_norm_product(s)` | Normalize product for join: strip, lower; NaN/None → `""`. |

---

## 10. Merge GA4 + Ads (Lines 606–801)

| Step | Function | Purpose |
|------|----------|--------|
| 10.1 | `merge_ga4_ads_only(ga4_product_df, ads_df)` | Single dataset: Date + Product (when Ads has product-level data) or Date-only. Add normalized product column; if Ads has real product titles (not just "All (campaign)"), aggregate both by (Date, _product_norm) and outer join; else aggregate GA4 by date, Ads by date, join on Date. Fill NaN with 0, coerce numeric. Return `(merged_df, used_product_level)`. |
| 10.2 | `merge_ga4_ads_state_only(ga4_region_df, ads_df)` | One row per (Date, State). GA4 has state; Ads does not → aggregate Ads by Date and attach to every (Date, State). Return merged DataFrame. |
| 10.3 | `merge_ga4_ads_full(ga4_product_region_df, ads_df)` | One row per (Date, Item Name, State). Join GA4 (Date, product_norm, State) with Ads aggregated by (Date, product_norm). Column order: Date, Item Name, State, then metrics. |

---

## 11. Derive A/B inputs from full merge (Lines 803–852)

| Step | Function | Purpose |
|------|----------|--------|
| 11.1 | `full_merged_to_product_inputs(full_merged)` | From full (Date × Product × State): (1) GA4 product = groupby (Date, Item Name), sum Revenue & Transactions over State; (2) Ads = groupby (Date, Item Name), take max of Ads metrics (one value per Date+Product). Return `(ga4_product_df, ads_df)` for product A/B. |
| 11.2 | `full_merged_to_state_inputs(full_merged)` | Groupby (Date, State), sum Revenue & Transactions over Product; keep only rows where State in `US_STATES`. Return ga4_region_df for state A/B. |

---

## 12. EDA report writers (Lines 855–952)

| Step | Function | Purpose |
|------|----------|--------|
| 12.1 | `write_ga4_ads_merged_eda_report(out_path, merged_df, start_date, end_date, client_name, merge_level_label)` | Write .txt: header (client, range, merge level); row/column counts; date range in data; match rates (rows with GA4/Ads/both); null counts; totals for Revenue, Transactions, Impressions, Clicks, Cost, Conversions, Conversion Value; note when Ads totals are inflated (state/full merge); sample 10 rows. |
| 12.2 | `write_eda_report(out_path, start_date, end_date, client_name, ads_df, gmc_df, ga4_product_df, ga4_region_df)` | Single EDA file: section 1 = Google Ads (rows, columns, date range, metric totals, sample); section 2 = GMC (rows, columns, non-null for title/productId/brand/offerId, sample); section 3 = GA4 by Item Name and by State (rows, revenue/transactions, unique items/states, samples). |

---

## 13. Product A/B test — `run_ab_test_per_product` (Lines 1055–~1710)

| Step | Code | Purpose |
|------|------|--------|
| 13.1 | Guard | Require numpy/scipy; if no GA4 product data, exit. |
| 13.2 | [1/7] | Normalize Item Name; drop Uncategorized; aggregate GA4 by product → Revenue, Purchases (full year). |
| 13.3 | [2/7] | Coerce Ads numerics; aggregate Ads by Product Title (Impressions, Clicks, Cost, Conversions, Conversion Value); left-join to products; fill missing Ads with 0. |
| 13.4 | [3/7] RMSE split | Random seed 42; up to 5000 (or 2^min(n,15)) permutations; each time split products 50/50; compute revenue and purchase share of control; RMSE = sqrt((c_rev/tot-0.5)² + (c_pur/tot-0.5)²); keep split with smallest RMSE. Assign Group "Control Group" / "Test Group 1". Compute balance score (100 minus avg of revenue and purchase diff %). |
| 13.5 | [4/7] Periods | Baseline = first 6 months (relativedelta or 182 days), test = second 6 months. Filter GA4 to baseline and test; tag each row by product group (Control/Test/Other); drop Other. Aggregate by group → baseline_summary, test_summary; by (Date, group) → baseline_daily, test_daily. |
| 13.6 | [5/7] Stats | Welch t-test (equal_var=False) on test-period daily Revenue and Purchases (Control vs Test). Bayesian: daily difference mean/var, P(Test>Control), 95% CI. Slice Ads by baseline/test; sum by period; optionally by Control/Test products for per-group Ads. Same Welch + Bayesian for Impressions, Clicks, Cost, Conversions, Conv. value (test period daily by group). |
| 13.7 | [6/7] Outputs | Write CSVs: output_CONTROL_PRODUCTS_{date}, output_TEST_PRODUCTS_{date}, output_PRODUCT_BASED_SPLIT_{date}. Write unified .txt report: Part 1 (split generation, balance), Part 2 (baseline vs test totals and lift, Welch/Bayesian for Revenue/Purchases and Ads metrics), "Google Shopping Feed Title Test" metrics table. |
| 13.8 | HTML report | Same info in HTML: cards, split table, Part 2 table (baseline/test, Welch t/p, sig, P(Test>Control), 95% CI, direction). Save as report .html. |
| 13.9 | [7/7] Plots | If matplotlib: 2×3 bar charts Baseline vs Test for Revenue, Purchases, Impressions, Clicks, Conversions, Conversion Value; save PNG in plots_dir. |

---

## 14. State A/B test — `run_ab_test_per_state` (Lines 1711–~2264)

| Step | Code | Purpose |
|------|------|--------|
| 14.1 | Guard | Require numpy/scipy; require GA4 region data; filter to `US_STATES` only. |
| 14.2 | [1/5] | Aggregate by State → Revenue, Purchases; add placeholder 0 for Ads columns (Ads not by state). Treat "states" as "products" for same RMSE loop. |
| 14.3 | [2/5] | Same RMSE optimization: 50/50 split on states to balance revenue and purchases; assign Control / Test Group 1. |
| 14.4 | [3/5] | Baseline = first 6 months, test = second 6 months; tag rows by state group; Welch t-test and Bayesian on test-period daily Revenue and Purchases. Ads: slice by baseline/test for account-level totals only (no state split). |
| 14.5 | [4/5] | Write output_CONTROL_STATES_{date}, output_TEST_STATES_{date}, output_STATE_BASED_SPLIT_{date} (Product=State, Revenue, Purchases only). Write .txt report: split, balance, baseline/test GA4 by group, account-level Ads, Welch/Bayesian for Revenue/Purchases, metrics table. |
| 14.6 | HTML + plot | Same structure as product report (HTML + 6-panel Baseline vs Test PNG). |

---

## 15. `main()` (Lines 2266–2616)

| Step | Code | Purpose |
|------|------|--------|
| 15.1 | Args | `use_cache = "--no-cache" not in sys.argv`; first non-flag arg = client name (default "Simply Seattle"); must be in CLIENT_IDS. |
| 15.2 | Menu | Print "1. Per Product / 2. Per State"; input choice; set `ab_mode` = "product" or "state". |
| 15.3 | IDs | Get customer_id, merchant_id, ga4_id from CLIENT_IDS[client_name]. |
| 15.4 | Date menu | Options 1–9: last 7/30/90/365 days, this month, last month, this year, last year, custom (YYYY-MM-DD). Set start_date, end_date. |
| 15.5 | Dirs | results/{Client}/, csvs/, plots/, reports/. |
| 15.6 | Ads diagnostics | If customer_id: check config/credentials exist; load OAuth; get access token; optional probe request (1 day, customer resource) and print HTTP status/snippet. |
| 15.7 | Fetch Ads | load_oauth_config; fetch_ads_access_token; fetch_google_ads_shopping_performance_standalone (cache preferred; fallback on 500). |
| 15.8 | Fetch GMC | If merchant_id: fetch_gmc_products_standalone (use_cache). |
| 15.9 | Fetch GA4 | If ga4_id: ga4_authenticate; fetch_ga4_product, fetch_ga4_region, fetch_ga4_product_region. |
| 15.10 | Filter dates | Restrict ads_df, ga4_product_df, ga4_region_df, ga4_product_region_df to [start_date, end_date]; print row counts before/after. |
| 15.11 | EDA | write_eda_report (Ads + GMC + GA4). |
| 15.12 | Merges | product_merged = merge_ga4_ads_only; state_merged = merge_ga4_ads_state_only; full_merged = merge_ga4_ads_full. Write three GA4+Ads merged EDA reports (product, state, full). |
| 15.13 | A/B | If ab_mode == "product": if full_merged non-empty, full_merged_to_product_inputs → run_ab_test_per_product (else use raw ga4_product_df + ads_df). If ab_mode == "state": if full_merged non-empty, full_merged_to_state_inputs → run_ab_test_per_state (else raw ga4_region_df + ads). |
| 15.14 | Done | Print "Done." |

---

## 16. Entry point (Lines 2618–2619)

| Step | Code | Purpose |
|------|------|--------|
| 16.1 | `if __name__ == "__main__": main()` | Run main when script is executed directly. |

---

## Summary flow

1. **Setup**: Imports, optional libs, paths, constants, client/state lists.  
2. **Cache**: Ads and GMC cache path/load/save and Ads “any cache” fallback.  
3. **Data**: Fetch GMC products, Google Ads shopping performance (with chunking/retry/fallback), GA4 product/region/product+region.  
4. **Auth**: OAuth for Ads (config + refresh token → access token), GA4 client from config.  
5. **Merge**: GA4+Ads at product-only, state-only, and full (Date×Product×State).  
6. **EDA**: One report for raw sources, three for merged datasets.  
7. **A/B**: From full merge (or raw) → product or state inputs → RMSE split, baseline vs test, Welch + Bayesian, CSVs, .txt report, HTML report, plots.  
8. **main**: CLI (client, cache flag), menu (product/state, date range), fetch all, filter dates, EDA, merges, then run the chosen A/B mode.
