# COS Overspend/Underspend Analyzer — EDAs & Results Summary

## 1. What the script does (in one sentence)

It analyzes **Cost of Sale (COS)** using GMC, Google Ads, and GA4 data: computes **Actual COS** (spend/revenue) and **Target/Expected COS** (from margin and costs), identifies **overspenders** and **underspenders**, and produces **HTML**, **Excel**, and **Statistical Methods** reports (plus optional EDA reports when enabled).

---

## 2. EDA reports — what exists vs what is produced

### 2.1 EDA reports that are **defined but not produced** (writes/calls commented out)

| EDA report | Filename pattern | Purpose | Status |
|------------|------------------|---------|--------|
| **Pre-Join EDA** | `{Client}_Pre_Join_EDA_{timestamp}.txt` | Describes GMC, Google Ads, and GA4 **before** joining: row/column counts, key columns (product, brand, date), Cost/Conversion Value coverage, price coverage, GA4 usage note. | ❌ Not written (call and write commented) |
| **Post-Join EDA** | `{Client}_Post_Join_EDA_{timestamp}.txt` | Describes the **joined** dataset (after revenue enrichment): shape, date/entity coverage, “why empties?” (no GMC/GA4 match, no price, rawdata not merged), Cost/Conversions/Revenue health, price coverage, revenue source distribution, top entities by cost/revenue, column inventory, sample rows. | ❌ Not written |
| **Post-Join With Rawdata EDA** | `{Client}_Post_Join_With_Rawdata_EDA_{timestamp}.txt` | Same style as Post-Join EDA but for the dataset **after** merging rawdata margin (Margin_Pct_Product, Cost_Product). | ❌ Not written |
| **Rawdata EDA** | `{Client}_Rawdata_EDA_{timestamp}.txt` | Describes the client’s **rawdata file** (`*_rawdata.txt`): path, shape, separator, every column (dtype, nulls, sample, min/max/mean), key columns (sku, brand, margin, cost, revenue, price), top 10 brand counts. | ❌ Not written |
| **Joined With Rawdata Structure** | `{Client}_Joined_With_Rawdata_Structure_{timestamp}.txt` | Joined dataset **structure**: rows, columns, join-key coverage (Normalized_Product_ID, rawdata match %, etc.), sample values per column. | ❌ Not written |

**Location (if enabled):** `results/COS_Analysis/Reports/`

### 2.2 EDA-style content that **is produced**

| Output | Format | What it includes (EDA-style content) |
|--------|--------|-------------------------------------|
| **Statistical Methods Report** | `{Client}_Statistical_Methods_Report_{timestamp}.txt` | **EDA section:** total observations, number of brands, spend–revenue correlation (r, r²), date range, revenue calculation logic, cost sources for Target COS. Plus: suggested actions, HTML column docs, multivariate model summary, reliability table, per-entity ML notes. |
| **Run Comparison** | `{Client}_Run_Comparison_{timestamp}.txt` | Comparison of **current vs previous run**: n_rows, n_with_expected_cos, n_cos_method_curve, n_cos_method_math_only, mean_expected_cos_pct. (Only when a previous run summary exists.) |

**Location:** `results/COS_Analysis/Reports/`

---

## 3. Results the script produces

### 3.1 Per-client run (full pipeline)

| Result | Type | Location | Contents |
|--------|------|----------|----------|
| **HTML report** | `.html` | Reports | Summary cards, data period, data coverage, Top 10 bar charts (entities, PT1, price bands), COS evolution by brand/price band/PT1, COS Calculator (editable metrics), main Products/Brands table, price band table, PT1 table. |
| **Statistical Methods report** | `.txt` | Reports | EDA summary, suggested actions, column explanations, multivariate/model summary, reliability metrics table. |
| **Excel workbook** | `.xlsx` | Excel | Sheets: **Products and Brands**, **ROAS Buckets**, **Price Groups**, **Product Type Groups**. |
| **Run summary** | `.json` | saved_cos_results | client_name, run_timestamp, paths to HTML/Excel/stats, n_rows, n_with_expected_cos, n_cos_method_curve, n_cos_method_math_only, mean_expected_cos_pct. |
| **Run comparison** | `.txt` | Reports | Previous vs current run (same metrics as above). Only if previous run exists. |
| **Saved COS data** | `.pkl` | saved_cos_results | final_df, cluster/PT1 summaries and weekly, business_metrics, joined_df, etc. For “Load historical results” and wholistic combine. |

### 3.2 Wholistic run (all clients)

| Result | Type | Location | Contents |
|--------|------|----------|----------|
| **Wholistic HTML** | `.html` | Reports | Same layout but **no** main product/brand table; **no** brand COS evolution. Includes: summary cards, Top 10 (entity/PT1/price band) bar charts, COS evolution by price band and PT1, COS Calculator, price band table, PT1 table (labels like `Cameras-BaseballMonkey`). |
| **Wholistic Excel** | `.xlsx` | Excel | Single sheet **COS Analysis**: combined comparison table (all clients). |
| **Wholistic saved data** | `.pkl` | saved_cos_results | Combined final_df, cluster/PT1 summary and weekly, dates, business_metrics. |
| **Per-client .pkl** | `.pkl` | saved_cos_results | Each client’s `{Client}_cos_results.pkl` saved during wholistic (for later load-existing or change-history). |

### 3.3 Cache (not “reports” but outputs)

| Result | Type | Location |
|--------|------|----------|
| GMC, Ads, GA4, joined_base, joined_data | `.pkl` | `cache/` |

---

## 4. Key metrics in the results

- **Actual COS** = (Spend / Revenue) × 100 (per entity; revenue from Revenue (USD) or Conversion Value or GA4).
- **Target COS (Mathematical_COS)** = (1 − total_expenses) × 100; total_expenses = COGS + shipping + processing + other + desired profit (all as fractions).
- **Expected COS** = model-based target when reliable; else same as Target (pipeline is “Mathematical only” by default).
- **Status:** Overspender (Actual > Expected), Underspender (Actual < Expected), On Target, Not Profitable.
- **Headroom** = Expected − Actual (%).
- **Suggested tROAS %** = 10,000 / Expected_COS (capped 50–2000%; N/A when Expected COS < 2%).
- **ROAS Bucket / Bucket Target ROAS %** = rounded tROAS target for campaign-level use.

---

## 5. Where everything lives

```
BASE_DIR (e.g. .../GeoStatbidPython)
├── cache/                          # GMC, Ads, GA4, joined .pkl
├── results/COS_Analysis/
│   ├── Reports/                    # HTML, Statistical Methods .txt, Run Comparison .txt
│   │   └── saved_cos_results/      # Per-client & wholistic .pkl, run summary .json
│   └── Excel/                      # Per-client & wholistic .xlsx
```

---

## 6. Short summary

- **EDAs:** Five EDA-style reports (Pre-Join, Post-Join, Post-Join With Rawdata, Rawdata, Joined Structure) are **implemented but not produced** (commented out). The only **produced** EDA-style content is inside the **Statistical Methods** report (observations, brands, correlation, date range, revenue/cost logic) plus **Run Comparison** when a previous run exists.
- **Results:** The script’s main outputs are **one HTML report**, **one Statistical Methods .txt**, **one Excel workbook**, **run summary JSON**, optional **Run Comparison .txt**, and **saved .pkl** per client (and for wholistic: one combined HTML, one Excel, one wholistic .pkl). Cache stores raw and joined datasets for reuse.
