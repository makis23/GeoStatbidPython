# Where Margin CSVs Are Used in the Script

## 1. Loading margin data

**Function:** `load_margin_data(client_name: str) -> pd.DataFrame`  
**Location:** ~lines 5018–5125

- **File path:** `BASE_DIR / f"{client_name} Margin.csv"`  
  Examples: `BaseballMonkey Margin.csv`, `LacrosseMonkey Margin.csv`, `GoalieMonkey Margin.csv`, `HockeyMonkey Margin.csv`, `HockeyMonkey CA Margin.csv`.
- **Fallback:** For `"HockeyMonkey CA"`, also tries `HockeyMonkeyCA Margin.csv` (no space).
- **Expected columns:**  
  - **Brand** (or Row Labels, Brand Name, Product, Product Name).  
  - **Margin_Pct** (or Average of Net Marg, Margin %, Margin, Net Margin, margin_pct, margin).  
  Script maps these to `Brand` and `Margin_Pct` and strips "Grand Total" rows.
- **When:** Called in **Step 1** of the main run: `margin_data = load_margin_data(client_name)` (~line 7303). Result is passed into `run_cos_pipeline_from_data(..., margin_data=margin_data, ...)`.

---

## 2. Merging margin into the comparison (Target COS)

**Function:** `compute_comparison_df_with_ideal_cos(aggregated_df, margin_data, business_metrics, analysis_results, client_label)`  
**Location:** ~lines 6678–6858

- **Merge:**  
  `comparison_df = aggregated_df.merge(margin_data[['Brand_Normalized', 'Margin_Pct']], on='Brand_Normalized', how='left')`  
  So each row in the aggregated data (product or brand) gets a **Margin_Pct** from the margin CSV by matching **Brand** (normalized: lowercased, stripped).
- **Target COS (Ideal_COS):**  
  For each row, **Mathematical_COS** is computed with `_ideal_cos_for_row(row, business_metrics)`, which uses **row['Margin_Pct']** (from the margin merge).  
  Formula: `Target COS = (1 - total_expenses) * 100`, with `COGS = (100 - margin_pct) / 100`.  
  So the margin CSV is the source of **margin_pct** (and thus COGS) for the **Target COS** formula.  
  After the simplification, **Ideal_COS = Mathematical_COS** only (no ML/Multivariate/Hybrid).
- **When margin is missing:**  
  If a row has no match in the margin file, `Margin_Pct` is NaN. Then `_ideal_cos_for_row` can use **business_metrics['cogs_pct']** (COGS override) if present; otherwise Mathematical_COS is 0 or fallback.

**Summary:** Margin CSV → **Brand** + **Margin_Pct** → merged by brand into aggregated data → **Target COS (Ideal_COS)** = mathematical formula from margin (and shipping/processing/other from business_metrics).

---

## 3. Multivariate model (skipped)

Multivariate modeling is now **skipped**; we stick with math-only Target COS. `analysis_results['multivariate_model']` is set to `None`, so no margin_map or multivariate COS is computed. See COS_SIMPLIFIED_DESIGN.md.

---

## 4. HTML report text

**Location:** ~line 5605 (inside `generate_html_report`)

- **Text:** “Excel Mathematical uses margin file when available. COS Target and Target ROAS depend on: COGS, Shipping, Processing, Other.”  
  So the report states that the **COS Target** (and target ROAS) use the margin file when available (via the merge above).

---

## 5. End-to-end flow

| Step | Where | Use of margin CSV |
|------|--------|--------------------|
| 1 | Main run (~7303) | `load_margin_data(client_name)` → `margin_data` (DataFrame with Brand, Margin_Pct). |
| 2 | `run_cos_pipeline_from_data(..., margin_data=margin_data)` | `margin_data` passed in. |
| 3 | `compute_comparison_df_with_ideal_cos(..., margin_data)` | Merge `margin_data` into aggregated data on **Brand_Normalized**; each row gets **Margin_Pct**. |
| 4 | Same function | **Mathematical_COS** (and thus **Ideal_COS**) = `_ideal_cos_for_row(row, business_metrics)` using **row['Margin_Pct']** from the merge. |
| 5 | Multivariate block (~7073–7088) | Build **margin_map** from `margin_data`; pass to `compute_multivariate_cos_per_entity` (not used for Ideal_COS after simplification). |

---

## 6. Summary

- **Margin CSVs** are loaded as **`{Client Name} Margin.csv`** in the project base directory.
- They are used to attach **Margin_Pct** per **Brand** to the aggregated (product- or brand-level) data.
- That **Margin_Pct** is the input to the **Target COS** formula:  
  `Target COS = (1 - total_expenses) * 100` with `COGS = (100 - margin_pct) / 100`.
- So: **margin CSV → Brand + Margin_Pct → merge by brand → Target COS (Ideal_COS)**.  
  They are also used to build **margin_map** for the multivariate step (which no longer sets Ideal_COS).
