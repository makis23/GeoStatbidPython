# Simplified COS: Two Formulas, Product Level, Limitations, Join

## 1. Current method vs simplified

**Current method (script today):**
- **Actual COS:** Cost (USD) / Revenue × 100, with Revenue from Conversion Value (USD) or GA4 Revenue or Revenue (USD) (unified). Computed at product or brand level after aggregation.
- **Target COS (Ideal_COS):** Multiple candidates: Mathematical (from margin), ML_Optimized (brand model), Multivariate_Optimized (global model), Hybrid (Math+Multi). Then `select_best_cos_method_math_multi_hybrid` picks one per row. So the process is mathematical + ML/multivariate + selection rules.

**Simplified method (what we use now):**
- **Actual COS (product level):**  
  `Actual COS (%) = ( Cost (USD) / Revenue ) × 100`  
  One value per product (or product/date). Revenue = Revenue (USD) or Conversion Value (USD) or GA4 Revenue.
- **Target COS (product level):**  
  `Target COS (%) = ( 1 − total_expenses ) × 100`  
  with `total_expenses = COGS + shipping_pct/100 + processing_pct/100 + other_pct/100`, `COGS = (100 − margin_pct)/100`.  
  One value per product from margin (rawdata/margin file) + business_metrics (shipping, processing, other). No ML, no Multivariate, no Hybrid selection — only the mathematical formula from margin.

So we **clear** the current ML/Multivariate/Hybrid/selection logic and **only** use these two formulas at product level. Good starting point; in many cases something may be missing (see limitations below).

---

## 2. Join and GA4: keep all products

- **Join today:** GMC + Google Ads are joined (Option 1: by product name; Option 3: by date+brand). GA4 is merged with **left** join on `[Date, Normalized_Product_Name]`. So we **already keep all products** from the main join; no rows are dropped when adding GA4.
- **Issue:** GA4 product names often don’t match GMC/Ads product names (different IDs or naming). So many products get **no** GA4 Revenue (NaN/0) even though GA4 has revenue at site level. So “we have nothing” for those rows not because we drop them, but because there is no common product name match.
- **Options:**
  1. **Keep as is:** All products remain; GA4 revenue only where (Date, Product) matches. Document low overlap.
  2. **Use GA4 at date (or date+brand) for non-matches:** For rows that didn’t get a product-level GA4 match, fill revenue from GA4 aggregated by date (or by date+brand) so more products get some revenue. Script already has `augment_ga4_revenue_by_date_brand` for this; ensure it runs and consider applying GA4-by-date when product-level match rate is low.

  3. **Join GA4 and keep all products:** The script already does a **left** merge of GA4 on [Date, Normalized_Product_Name], so no rows are dropped. Only common product names get GA4 Revenue filled; products not in GA4 keep revenue from Conversion Value (USD) or price×conversions or estimated.

So: **join and keep all products** is already the case; the limitation is low name overlap (many products get no GA4 revenue), not row loss.

---

## 3. Limitations per client (from EDAs)

### 3.1 Live data (Actual COS)

Cost (USD), Conversions, Conversion Value (USD) from Google Ads are **over 90% zeros** in the EDAs. So at product/date level we often have no spend and no Ads revenue; Actual COS then depends on:
- GA4 Revenue (where product name matches), or
- Aggregation (e.g. by product across dates, or by brand) so that some rows get non-zero Cost and Revenue.

**Per-client (from EDA_5Clients_Reports / Pre-Join style):**

| Client          | Cost (USD) zeros | Conversion Value zeros | GA4 rows | Note |
|-----------------|------------------|-------------------------|----------|------|
| BaseballMonkey  | ~94%             | ~99.7%                  | 9,461    | Actual COS mostly from GA4 or aggregation. |
| LacrosseMonkey  | ~95%             | ~99.7%                  | 10,002   | Same. |
| GoalieMonkey    | ~95%             | ~99.6%                  | 18,513   | Same. |
| HockeyMonkey    | ~93%             | ~99.5%                  | 49,699   | Same. |
| HockeyMonkey CA | ~94%             | ~99.8%                  | 7,354    | Same; smallest GA4. |

**Common limitations (live):**
- Product name overlap (GMC vs Ads vs GA4) is often low → many products get no GA4 Revenue after join.
- When both Cost (USD) and Conversion Value (USD) are zero for a product, Actual COS is 0 or N/A unless GA4 or estimated revenue is used.

### 3.2 Rawdata (Target COS)

**Per-client (from EDA_All_5_RawData style):**

| Client          | cost non-null   | margin / calculated margin | Note |
|-----------------|-----------------|----------------------------|------|
| BaseballMonkey  | ~81%            | margin 100%; calculated min = -1200% | ~19% no cost; invalid margins. |
| GoalieMonkey    | ~82%            | margin 100%                | ~18% no cost. |
| (others)        | similar         | check EDA                  | Same pattern: missing cost, invalid margin possible. |

**Common limitations (rawdata):**
- **cost** missing for ~18–19% of rows → no (price − cost) margin for those; need existing `margin` column or exclude.
- **Calculated margin** can be invalid (e.g. −1200%) → must exclude or cap when building margin file / Target COS.
- **sale_price** often all null → use `price` and cost or existing margin.

---

## 4. Implementation summary

1. **Actual COS:** Keep formula `( Cost (USD) / Revenue ) × 100` at product level. Revenue = Revenue (USD) (unified, including GA4 override) or Conversion Value (USD) or GA4 Revenue. No change to join; we already keep all products.
2. **Target COS:** Use only the mathematical formula from margin: `(1 − total_expenses) × 100` with COGS from margin_pct and shipping/processing/other from business_metrics. Set `Ideal_COS = Mathematical_COS` only; remove ML, Multivariate, Hybrid, and `select_best_cos_method_math_multi_hybrid` from the comparison step.
3. **Product level:** Keep aggregation by product when product names exist (current behavior); comparison and overspend/underspend at product level.
4. **Limitations:** Add a short per-client limitations summary (e.g. in report or log): % zeros Cost/Conversion Value, GA4 overlap note, rawdata cost/margin limitations.
5. **GA4:** Optionally ensure GA4-by-date or GA4-by-date-brand is used when product-level GA4 match is low, so more products get some revenue (still keeping all products in the join).
