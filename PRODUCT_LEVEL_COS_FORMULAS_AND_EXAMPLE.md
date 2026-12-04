# Product-Level COS: Two Formulas and Worked Example

Both **Actual COS** and **Target COS** must be at **product level** (one value per product, or per product/date). Below are the two formulas and a concrete calculation using your data structure.

---

## 1. Product level (not brand level)

- **Actual COS:** For each **product** (or product/date): use that product’s **Cost (USD)** and **Revenue** (Conversion Value or GA4 Revenue).
- **Target COS:** For each **product**: use that product’s **margin** (or cost/price from rawdata) and apply the target formula.

So every row in the comparison is one product (or product/date); aggregation by brand is only for reporting/summary, not for defining the two metrics.

---

## 2. Formula 1 — Actual COS (product level)

**Definition**

```
Actual COS (%) = ( Cost (USD) / Revenue ) × 100
```

- **Cost (USD)** = ad spend for that product (from Google Ads).
- **Revenue** = revenue for that product: **Revenue (USD)** (unified), or **Conversion Value (USD)**, or **GA4 Revenue** when Ads conversion value is zero.

**Source of data:** Live data (Google Ads + GA4, joined with GMC so you have product identifier). One row per product (or product/date).

**Product-level example (using your data structure)**

Take one product, e.g. **"Wilson A2K 1679SS 12.5 Baseball First Base Mitt"**:

| Field            | Source        | Example value |
|------------------|---------------|---------------|
| Product          | GMC / Ads     | Wilson A2K 1679SS 12.5 Baseball First Base Mitt |
| Cost (USD)       | Google Ads    | 31.29         |
| Revenue (USD)    | GA4 override or Conversion Value | 90.00   |

Calculation:

```
Actual COS = ( Cost (USD) / Revenue ) × 100
           = ( 31.29 / 90.00 ) × 100
           = 34.77%
```

So for this product, **Actual COS = 34.77%** (product level).

If you use **product/date** (one row per product per day), same formula with that row’s Cost (USD) and Revenue for that date.

---

## 3. Formula 2 — Target COS (product level)

**Definition (marginal / initial, from your script)**

```
Target COS (%) = ( 1 − total_expenses ) × 100
```

with

```
total_expenses = COGS + (shipping_pct/100) + (processing_pct/100) + (other_pct/100)
COGS          = ( 100 − margin_pct ) / 100
```

- **margin_pct** = net margin % for that product (from rawdata or margin file).
- **shipping_pct**, **processing_pct**, **other_pct** = business inputs (e.g. 12%, 2.9%, 0%). Script default: processing 2.9%, other 0%; shipping 12% or from AOV.

**Source of data:** Rawdata (cost, price, margin, product/brand) or margin file built from it. One row per product.

**Product-level example (using your rawdata structure)**

Same product, from **rawdata** (e.g. `baseballmonkey_rawdata.txt`):

| Field     | Source  | Example value |
|----------|---------|----------------|
| product  | rawdata | Wilson A2K 1679SS 12.5 Baseball First Base Mitt |
| cost     | rawdata | 60.00          |
| price    | rawdata | 99.99          |
| margin   | rawdata | 0.40 (40%) or use (price−cost)/price |

Margin from cost/price:

```
margin_pct = ( price − cost ) / price × 100
           = ( 99.99 − 60.00 ) / 99.99 × 100
           ≈ 40.01%
```

Or use existing `margin` column (if 0.40, then margin_pct = 40%).

Then:

```
COGS             = ( 100 − margin_pct ) / 100
                 = ( 100 − 40 ) / 100
                 = 0.60

total_expenses   = COGS + shipping_pct/100 + processing_pct/100 + other_pct/100
                 = 0.60 + 12/100 + 2.9/100 + 0/100
                 = 0.60 + 0.12 + 0.029 + 0
                 = 0.749

Target COS       = ( 1 − total_expenses ) × 100
                 = ( 1 − 0.749 ) × 100
                 = 25.1%
```

So for this product, **Target COS = 25.1%** (product level).

---

## 4. One product: both formulas and comparison

**Product:** Wilson A2K 1679SS 12.5 Baseball First Base Mitt  

**From live data (product level):**

- Cost (USD) = 31.29  
- Revenue = 90.00  

**From rawdata (product level):**

- cost = 60.00, price = 99.99 → margin_pct = 40%  
- shipping_pct = 12%, processing_pct = 2.9%, other_pct = 0%

**Calculations:**

| Metric       | Formula                                      | Calculation           | Result    |
|-------------|-----------------------------------------------|------------------------|-----------|
| Actual COS  | ( Cost (USD) / Revenue ) × 100                | ( 31.29 / 90.00 ) × 100| **34.77%** |
| Target COS  | ( 1 − total_expenses ) × 100, COGS from margin| ( 1 − 0.749 ) × 100    | **25.1%**  |

**Comparison (product level):**

- Actual COS (34.77%) > Target COS (25.1%) → this product is an **overspender** at product level (spending a higher % of revenue on ads than the target allows).

---

## 5. Summary

| Item            | Actual COS (product level)           | Target COS (product level)                    |
|-----------------|--------------------------------------|-----------------------------------------------|
| Formula         | ( Cost (USD) / Revenue ) × 100       | ( 1 − total_expenses ) × 100                  |
| Inputs          | Cost (USD), Revenue (Ads or GA4)      | margin_pct (or cost/price), shipping%, processing%, other% |
| Data source     | Live (Ads + GA4, joined by product)  | Rawdata (cost, price, margin) or margin file   |
| Granularity     | One row per product (or product/date)| One row per product                           |

Both formulas are applied **at product level**; your EDAs’ limitations (e.g. zeros in Ads, missing cost in rawdata) affect how many products get a valid Actual or Target COS, not the formulas themselves.
