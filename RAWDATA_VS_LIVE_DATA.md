# Rawdata vs Live Data — What “cost” and “revenue” mean

Rawdata files (e.g. `baseballmonkey_rawdata.txt`) and live data (GMC + Google Ads + GA4) use the same word “cost” (and “revenue”) for **different things**. This doc clarifies the difference so both can be used correctly in the COS pipeline.

---

## 1. Two different “costs”

| | **Rawdata files** (`*_rawdata.txt`) | **Live data** (Google Ads) |
|---|--------------------------------------|----------------------------|
| **Column** | `cost` | `Cost (USD)` |
| **Meaning** | **Product cost / COGS** — what you pay to buy the product (wholesale, landed cost). | **Ad spend** — money spent on Google Ads (clicks, impressions). |
| **Source** | Catalog / inventory / ERP export (e.g. BigCommerce, Shopify, internal DB). | Google Ads API. |
| **Granularity** | One row per product (or SKU). **No date** — snapshot of catalog. | One row per product (or campaign) **per date** — time series. |
| **Used for in COS** | Margin: `(price - cost) / price` → **Margin_Pct** → **Ideal_COS** (target). | **Actual_COS** = Cost (USD) / Revenue (spend vs revenue). |

So:

- **Rawdata `cost`** = cost of the **product** (economics of what you sell).
- **Live `Cost (USD)`** = cost of **advertising** (what you spend on ads).

They are different concepts; both are needed for COS target vs actual.

---

## 2. Two different “revenues” / “prices”

| | **Rawdata** | **Live data** |
|---|-------------|----------------|
| **Columns** | `price`, `sale_price`, sometimes `revenue`, `profit` | **GMC:** `price.value` (product price). **Ads:** `Conversion Value (USD)`. **GA4:** `GA4 Revenue`. |
| **Meaning** | **Selling price** (and optional revenue/profit) from your catalog or P&amp;L. | **Observed performance:** attributed conversion value (Ads) or actual purchase revenue (GA4). |
| **Source** | Same as rawdata (catalog/ERP). | GMC feed, Google Ads API, GA4 API. |
| **Used for in COS** | With rawdata `cost` → margin → **Ideal_COS**. | With `Cost (USD)` → **Actual_COS** and **Revenue (USD)** (unified). |

So:

- **Rawdata** = product economics (cost, price, margin) for **target** (Ideal_COS).
- **Live** = ad spend and attributed/actual revenue for **actual** (Actual_COS).

---

## 3. How they fit in the COS pipeline

```
RAWDATA (*_rawdata.txt)                    LIVE DATA (APIs / cache)
────────────────────────                   ─────────────────────────
cost     = product cost (COGS)             Cost (USD)  = ad spend
price    = selling price                   Conversion Value (USD), GA4 Revenue
margin   = (price - cost) / price           Revenue (USD) = unified revenue

        │                                           │
        ▼                                           ▼
   Margin CSV                                    Joined DataFrame
   (Brand, Margin_Pct)                           (Brand, Date, Cost (USD), Revenue (USD), …)
        │                                           │
        ▼                                           ▼
   Ideal_COS (target)     vs      Actual_COS = Cost (USD) / Revenue (USD)
   “What % of revenue we             “What % of revenue we
    should spend on ads”              did spend on ads”
```

- **Rawdata** feeds the **COS target** (Ideal_COS) via margin.
- **Live data** feeds **actual spend and revenue** and thus Actual_COS.

So rawdata and live data are **different kinds of data**; both are needed, and they are combined in the COS comparison (target vs actual), not replaced by each other.

---

## 4. Why the same word “cost” is confusing

- In **rawdata**, “cost” = **product cost** (COGS).
- In **live (Ads)**, “Cost (USD)” = **advertising cost** (spend).

So:

- Rawdata **cost** ≠ Live **Cost (USD)**.
- Rawdata has **no** ad spend; live has **no** product COGS (unless you bring it in from GMC `costOfGoodsSold` or from rawdata/margin).

Using both:

1. **Rawdata** → margin file (e.g. `PROCESS_*_MARGINS.py`) → **Ideal_COS** (target).
2. **Live** → join (GMC + Ads + GA4) → **Cost (USD)**, **Revenue (USD)** → **Actual_COS** (actual).

That’s how rawdata (product cost/price/margin) and live data (ad cost and revenue) work together for COS target vs actual.
