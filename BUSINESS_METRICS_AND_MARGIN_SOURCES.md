# Business Metrics (AOV, Shipping %, Processing %, Other %) – Who Defines Them & What We Can Compute

## Summary

- **Average Order Value ($), Average Shipping (%), CC/Processing (%), Other Per-Transaction (%)** are **defined by the user/client** (e.g. at brand or product category level; some clients have them at item level in Shopify).
- **Simply Seattle:** We already have **margin data** (`Simply Seattle Margin.csv`) used in the model. AOV, shipping, processing, and other % are currently taken from **`cos_business_metrics.json`** (global defaults) unless you add **`Simply_Seattle_business_metrics.json`** with client-specific values.
- **Other clients:** We can **compute AOV** from our data (revenue ÷ conversions) when the client doesn’t provide it. **Shipping %, processing %, other %** are **not** in our data (Ads/GMC/GA4); they must be provided (e.g. brand/category level or from Shopify if we have that feed).

---

## 1. Who defines the metrics?

As Shilo said: most clients have this at **brand or product category level**; some have it at **item level in Shopify**. In the COS analyzer:

- These inputs are **client-defined** (or from a client file), not inferred from Ads/GMC/GA4 alone.
- They are loaded from:
  - **Per-client override:** `{Client_Name}_business_metrics.json` (e.g. `Simply_Seattle_business_metrics.json`)
  - **Global fallback:** `cos_business_metrics.json`
- Current keys (and common aliases) in JSON:
  - **Average Order Value ($):** `average_order_value` / `aov`
  - **Average Shipping (%):** `average_shipping_pct` / `shipping_pct`
  - **CC / Processing (%):** `average_processing_pct` / `processing_pct`
  - **Other Per-Transaction (%):** `other_per_transaction_pct` / `other_pct`
  - Plus: `average_cogs_pct` (or COGS from margin file), LTV, etc.

So: **yes, those four are intended to be defined by the user/client** (via JSON or future Shopify/brand-level source).

---

## 2. Simply Seattle – what we have

- **Margin data:** **Yes.**  
  - File: **`Simply Seattle Margin.csv`**  
  - Used for **margin/COGS by brand** in the model (Target COS / Ideal COS).
- **AOV, shipping %, processing %, other %:**  
  - We do **not** have a **Simply Seattle–specific** business-metrics file.  
  - So the script uses **`cos_business_metrics.json`** (global defaults: AOV=200, shipping=12%, processing=2.9%, other=0%).
- **To use Shilo’s Simply Seattle values:**  
  - Add **`Simply_Seattle_business_metrics.json`** in the project base directory with the four metrics (and any others you want to override).  
  - The script will load it first (before `cos_business_metrics.json`) and use those values in the model and in the COS Calculator in the HTML report.

So for Simply Seattle we already have margin in the model; the rest would be “defined by the client” by adding that JSON (or by you populating it from what Shilo provided).

---

## 3. Other clients – do we have the data? Can we calculate and feed into the models?

### What we have in the data (Ads, GMC, GA4)

- **Revenue:** Conversion Value (USD), GA4 Revenue.
- **Conversions / transactions:** Count of conversions or items purchased.
- **Price:** GMC `price.value` (selling price).
- **We do not have:** product cost/COGS, shipping cost, processing fee, or “other” per-transaction cost in our pipelines.

So:

- **Average Order Value ($)**  
  - **Can be computed** from our data: e.g. **Revenue ÷ Conversions** (or ÷ transactions) at brand or product level.  
  - We could add a fallback in `load_business_metrics` (or a separate step) to compute AOV from joined data when the client does not provide it, and feed that into the models.

- **Average Shipping (%), CC/Processing (%), Other Per-Transaction (%)**  
  - **Cannot be computed** from Ads/GMC/GA4; those sources don’t contain these cost components.  
  - They have to be **provided** (e.g. in `{Client}_business_metrics.json`, or at brand/category level from Shopify or another client file).  
  - If we later have a Shopify (or similar) feed with per-item or per-category shipping/processing/other, we could compute averages and feed them in the same way we do margin.

### Margin / COGS

- **Margin (or COGS)** for other clients: same as today – either from **`{Client} Margin.csv`** (or product feed) or from a **business_metrics** override.  
- We **cannot** compute true product margin from our data (we have revenue and price but not product cost); see **`MARGIN_CALCULATION_DATA_AVAILABILITY.md`**.

---

## 4. Summary table

| Metric                     | Defined by client? | In our data? | Can we calculate from our data? | How to get into the model |
|----------------------------|--------------------|--------------|----------------------------------|----------------------------|
| Average Order Value ($)    | Yes (or we can)    | Indirect     | Yes (revenue ÷ conversions)      | Client JSON or computed fallback |
| Average Shipping (%)       | Yes                | No           | No                               | Client JSON (or future Shopify/brand file) |
| CC/Processing (%)         | Yes                | No           | No                               | Client JSON (or future feed) |
| Other Per-Transaction (%)  | Yes                | No           | No                               | Client JSON (or future feed) |
| Margin/COGS (for Target COS)| Yes               | No (no COGS) | No                               | Margin CSV or product feed (or JSON override) |

---

## 5. Suggested next steps for “analysis → action → monitoring” (Simply Seattle)

1. **Simply Seattle:**  
   - Add **`Simply_Seattle_business_metrics.json`** with the AOV, shipping %, processing %, and other % Shilo provided, so the model and report use client-specific values instead of global defaults.

2. **Other clients:**  
   - Keep AOV, shipping, processing, other as **client-defined** where possible (brand/category or item level).  
   - Optionally **add AOV-from-data** as a fallback when the client doesn’t provide AOV (compute from joined revenue/conversions and pass into the model).  
   - Shipping/processing/other: document that they must be provided (or come from a future Shopify/brand-level source); we cannot derive them from current data.

If you want, the next step can be: (1) a template for `Simply_Seattle_business_metrics.json`, and/or (2) a small code change to compute AOV from joined data when the client has no AOV in JSON.
