# Margin CSV vs Rawdata Margin — Difference and Using Them Together

## 1. Margin CSV (what the script uses)

**Format:** One row per **brand**, two columns: **Brand**, **Margin_Pct**.

**Example (from your data):**

```csv
Brand,Margin_Pct
96193,53.64
A&R,57.95
Absolute Filth,59.94
Adidas,48.22
...
Stadium,3.26
...
```

- **Source:** Built by scripts like `PROCESS_*_MARGINS.py` (e.g. `PROCESS_LACROSSEMONKEY_MARGINS.py`) from rawdata, or maintained by hand.
- **Use in script:** Loaded as `margin_data`; merged into aggregated data by **Brand** (normalized). Each product/brand row gets a **Margin_Pct** → used in the **Target COS** formula: `Target COS = (1 - total_expenses) * 100` with `COGS = (100 - margin_pct) / 100`.
- **Granularity:** **Brand level** (one margin per brand). Products under the same brand share that brand’s margin.

---

## 2. Rawdata margin (what you have in rawdata files)

**Format:** One row per **product** (or SKU), with columns such as: **cost**, **price**, **sale_price**, **margin**, **brand**, **product_name**, **title**, etc.

- **Source:** Catalog / inventory / ERP export (e.g. `baseballmonkey_rawdata.txt`, `goaliemonkey_rawdata.txt`).
- **Margin in rawdata:** Either an existing **margin** column (e.g. 0.40 for 40%) or computed as `(price - cost) / price * 100` (or decimal).
- **Granularity:** **Product level** (one margin per product). Different products of the same brand can have different margins.

---

## 3. Difference

| | **Margin CSV** | **Rawdata margin** |
|---|----------------|---------------------|
| **Granularity** | Brand (one row per brand) | Product (one row per product/SKU) |
| **Columns** | Brand, Margin_Pct | cost, price, (sale_price), margin, brand, product_name, ... |
| **Used by** | COS script directly (`load_margin_data` → merge by brand → Target COS) | Not read by the COS script; used to **build** the margin CSV (e.g. PROCESS_*_MARGINS.py) |
| **Example** | `Bauer,47.52` (one margin for all Bauer products) | Many rows for Bauer products, each with its own cost/price/margin |

So: **margin CSV** = brand-level, script-ready. **Rawdata margin** = product-level, source data to derive or update the margin CSV.

---

## 4. Using them in combination

**Recommended flow:**

1. **From rawdata:** Compute or take margin per product: `margin_pct = (price - cost) / price * 100` (or use existing `margin` column; handle invalid values).
2. **Aggregate by brand:** For each brand, compute a single **Margin_Pct** (e.g. mean or weighted average of product margins, or use one row per brand). That gives you a table: Brand, Margin_Pct.
3. **Save as margin CSV:** Write that table to `{Client Name} Margin.csv` (Brand, Margin_Pct). Filter/cap invalid margins (e.g. negative or >100%).
4. **Script uses margin CSV:** The COS script loads `{Client Name} Margin.csv` and merges it by brand → Target COS uses that Margin_Pct.

So: **rawdata margin** (product-level) → aggregate by brand → **margin CSV** (brand-level) → COS script. The scripts `PROCESS_LACROSSEMONKEY_MARGINS.py`, `PROCESS_BASEBALLMONKEY_MARGINS.py`, etc. do exactly this: they read rawdata (cost, price, margin, brand), build Brand + Margin_Pct (with optional validation), and write the margin CSV. You can run those whenever rawdata is updated so the margin CSV stays in sync with rawdata.

**Optional:** If you later want **product-level** Target COS, you could merge rawdata margin (or a product-level margin file) by product identifier instead of aggregating by brand; the current script only merges margin by brand.

---

## 5. Example: your margin CSV

Your example has **Brand** and **Margin_Pct** (e.g. 96193 → 53.64, A&R → 57.95, Stadium → 3.26). The script normalizes brand names (lowercase, strip) for the merge. So a product with brand `"Bauer"` in the joined data gets **Margin_Pct = 47.52** from the margin CSV and then **Target COS = (1 - 0.4752 - shipping/100 - processing/100 - other/100) * 100**. That’s the only place margin CSV is used: **Brand → Margin_Pct → Target COS formula**.
