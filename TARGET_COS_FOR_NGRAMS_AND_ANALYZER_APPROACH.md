# Target COS: Data-Driven Approach (COS Analyzer Style) and Granularity (Per Product × Per Campaign)

## 1. How Target COS is computed in the COS Overspend/Underspend Analyzer

Target COS is **derived from the data** using several candidate methods; we then **keep only the more reliable** and pick the best per entity.

### 1.1 Variables and data

- **Predictor:** Spend (e.g. **Cost (USD)** from Google Ads).
- **Response:** Revenue (e.g. **Conversion Value (USD)** or **GA4 Revenue**).
- **Granularity for modeling:** One row per **entity** (product or brand) per **date**. So we have a time series: (Date, Entity) → (Spend, Revenue). We do **not** use date as a predictor; we model **Revenue = f(Spend)** per entity.

### 1.2 Three candidate methods (per entity)

| Method | How it’s calculated | Reliability / use when |
|--------|----------------------|-------------------------|
| **Mathematical** | Formula: margin, AOV, shipping %, processing %, other fees. Target COS = (1 − total_expenses) × … (with optional LTV/revenue basis and /2 split). | Always available; reliability from input quality (margin from data vs override). |
| **ML-Optimized** | Fit Revenue = f(Spend) with multiple model forms (linear, quadratic, logarithmic, power law, exponential decay, Hill, sigmoid). Find spend that **maximizes profit** (revenue − spend). **Target COS = optimal_spend / predicted_revenue_at_optimal**. | Depends on model fit: R², holdout R², residual checks. High R² → more weight. |
| **Hybrid** | Weighted average of Mathematical and ML-Optimized. Weights depend on ML confidence (R²) and math input reliability. | Used when ML is medium confidence; blends formula with data. |

### 1.3 Selecting the “more reliable” method (keep only reliable ones)

- For each entity we have: **Mathematical COS**, **ML-Optimized COS**, **Hybrid COS**, and **Actual COS** (Spend/Revenue × 100).
- **Reliability rules (conceptually):**
  - **ML:** Only use when model is reliable: e.g. R² above a threshold (e.g. ≥ 0.15–0.30), sufficient sample size (e.g. ≥ 8–12 points), and optionally holdout R² ≥ 0 and no strong residual issues. If not reliable → do not use ML-Optimized (or use only inside Hybrid with low weight).
  - **Mathematical:** Reliable when margin (or COGS override) is present; reliability score reflects input quality.
  - **Hybrid:** Reliable when at least one of Math or ML is reliable; weight reflects confidence.
- **Selection:** Compare **error vs Actual COS** for each method (|Method_COS − Actual_COS|). Choose the method with **lowest error**, subject to the reliability rules (e.g. never choose ML when holdout R² < 0 or residual caution; prefer Hybrid or Mathematical in those cases). So we “check multiple models and variables that can calculate it and then keep only the more reliable ones” and use the best of those.

Result: **one Target COS per entity** (product or brand), with a label for which method was used (Mathematical, ML-Optimized, Hybrid).

---

## 2. Granularity: per product, per campaign, or per product × per campaign

### 2.1 What the analyzer does today

- **Entity** = product (when product-level join is available) or **brand** (Option 3: Date+Brand only).
- Aggregation is by **Brand** or by **Product**; the time series is **(Date, Entity)** → (Spend, Revenue).
- Target COS is computed **per entity** (per brand or per product). **Campaign is not part of the aggregation** in the current analyzer.

### 2.2 Per product

- **Data:** (Product, Date) with Spend and Revenue. Product from GMC/join (e.g. product title / ID).
- **Process:** For each product, build (Date → Spend, Revenue), fit Revenue = f(Spend), get ML Target COS; compute Mathematical (if margin per product or per brand); Hybrid; select best and keep only reliable.
- **Output:** One **Target COS per product**.

### 2.3 Per campaign

- **Data:** (Campaign, Date) with Spend and Revenue. Campaign from Google Ads (Campaign ID or name).
- **Process:** For each campaign, build (Date → Spend, Revenue), fit Revenue = f(Spend), get ML Target COS. Mathematical Target COS typically needs margin at campaign or brand/site level (campaigns don’t have their own margin unless we assign one). So we’d often have **ML (and maybe Hybrid) per campaign**; Mathematical might be at brand/site level and applied to campaigns.
- **Output:** One **Target COS per campaign**.

### 2.4 Per product × per campaign

- **Data:** (Product, Campaign, Date) with Spend and Revenue. So we need a dataset where **both product and campaign** are present (e.g. product-level Ads data with campaign, or shopping report with campaign).
- **Process:**
  - For each **(Product, Campaign)** pair, build the time series (Date → Spend, Revenue).
  - Fit **multiple models** (same as analyzer: linear, quadratic, log, power, etc.) for Revenue = f(Spend) **per (Product, Campaign)**.
  - **ML-Optimized Target COS** per (Product, Campaign) = optimal_spend / optimal_revenue from the best-fit model for that cell.
  - **Mathematical Target COS** per (Product, Campaign): use product-level margin when available (or brand/category margin); same formula as analyzer.
  - **Hybrid** per (Product, Campaign): blend Math and ML by confidence, as in the analyzer.
  - **Selection:** For each (Product, Campaign), compare errors vs **Actual COS** for that cell; choose the method with lowest error among **reliable** methods (e.g. ML only when R² and sample size are above threshold; otherwise Mathematical or Hybrid).
- **Reliability:** Keep only (Product, Campaign) cells where at least one method is reliable (e.g. enough data points, R² above threshold). Flag or exclude cells that are too volatile or too sparse.
- **Output:** One **Target COS per product per campaign**, plus a method label and reliability flag.

So: **per product per campaign** means we compute Target COS for each **(Product, Campaign)** cell using the same multi-model, reliability-filtering, and selection logic as the analyzer, but with the time series aggregated at (Product, Campaign, Date).

---

## 3. What we need to implement “per product per campaign”

1. **Data:** A table with **(Product, Campaign, Date)** and at least **Spend** (Cost) and **Revenue** (Conversion Value or GA4 Revenue). Product must come from a product-level source (e.g. GMC, product-level Ads or GA4); campaign from Ads (campaign id/name).
2. **Margin:** For Mathematical (and Hybrid), we need margin (or COGS) per product or per brand/category; same business inputs (shipping, processing, etc.) as the analyzer.
3. **Minimum volume:** Per (Product, Campaign) we need enough dates (e.g. ≥ 8–12) with non-zero spend/revenue to fit models and avoid overfitting. Cells with too few points should be marked “insufficient data” and not get an ML Target COS (fall back to Mathematical at product/brand level if available).
4. **Code:** Reuse the analyzer’s model fitting and selection logic (e.g. `test_all_models_for_case`, `calculate_ml_optimized_cos_target`, `calculate_hybrid_cos_target`, `select_best_cos_method_per_brand`) but keyed by **(Product, Campaign)** instead of by Brand (and aggregate time series by (Product, Campaign, Date)).

---

## 4. How this fits ngrams (Q3 Profitability Shield)

- **Ngrams** has search-term data with **Campaign** and **Category** (from campaign); it does **not** have **Product** in the search_term_view. So we **cannot** compute “per product per campaign” inside ngrams alone.
- **Options:**
  - **A. Use analyzer’s Target COS:** Run the COS analyzer at **per product** or **per brand** (and optionally extend it to **per product per campaign** if we have product+campaign data elsewhere). Then in ngrams, for the Profitability Shield (Q3), use a **Target COS** that is either site-level or category-level (e.g. from the analyzer’s product/brand output aggregated or mapped to category/campaign), and compare **Effective COS = Cost/Conversion Value** to that target.
  - **B. Target COS per campaign (or per category) inside ngrams:** Aggregate ngrams data by (Campaign, Date) or (Category, Date) → (Spend, Conversion Value). Fit Revenue = f(Spend) per campaign or per category; compute ML (and optionally Hybrid with a site-level Mathematical) Target COS per campaign or per category. Then we have a data-driven Target COS at campaign/category level for use in Q3, but still **not** per product (no product in ngrams).
  - **C. Per product per campaign in a separate pipeline:** Build a separate dataset (e.g. product-level Ads + campaign) and run the same multi-model, reliability-based Target COS logic at **(Product, Campaign)**. Export a table **Target_COS_per_Product_per_Campaign**. Use that table when we have product-level data (e.g. for shopping or for a future ngrams extension that joins to product).

**Summary:** Target COS should be **computed from the data** using the analyzer’s approach (multiple models, reliability filters, select best). **Per product per campaign** is the right granularity when we have (Product, Campaign, Date) data; the analyzer currently does per brand/product; we can extend it to (Product, Campaign) and keep only the more reliable (Product, Campaign) cells.
