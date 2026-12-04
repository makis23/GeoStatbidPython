# Data Limitations Based on the EDAs

Summary of limitations from the **live data EDAs** (EDA_5Clients_Reports / Pre-Join style) and **rawdata EDAs** (EDA_All_5_RawData), and how they affect **Actual COS** and **Target COS**.

---

## 1. Live data limitations (impact on **Actual COS**)

Actual COS = Cost (USD) / Revenue. So we need non-zero spend and revenue at the right granularity (product/date or brand/date).

### 1.1 Google Ads

| Issue | From EDA | Impact on Actual COS |
|-------|----------|------------------------|
| **Cost (USD) mostly zero** | ~94% of rows are zero (e.g. BaseballMonkey 2,162,614 of 2,300,986). | Most product/date rows have no spend → Actual COS is 0 or N/A for those rows unless aggregated (e.g. Option 3 Date+Brand). |
| **Conversion Value (USD) mostly zero** | ~99.7% zeros (e.g. BaseballMonkey 2,295,220 of 2,300,986). | Revenue from Ads is missing for almost all rows → must use **GA4 Revenue** (or price×conversions) for Actual COS. |
| **Product Item ID / Product Title blank** | Small % blank (e.g. 6 and 804 for BaseballMonkey). | Join to GMC/GA4 may fail for those rows → fewer rows with both spend and revenue. |

**Bottom line:** From live EDAs, you **can** calculate Actual COS only where you have non-zero Cost (USD) and a revenue source (Conversion Value or GA4 Revenue). The EDAs show that most rows have zero Ads cost and zero conversion value, so **Actual COS depends heavily on GA4 Revenue** and/or aggregation (brand-level, campaign-level fallback).

### 1.2 GMC (product feed)

| Issue | From EDA | Impact on Actual COS |
|-------|----------|------------------------|
| **Brand null** | Usually &lt;1% (e.g. 61 null for BaseballMonkey). | Rows with missing brand are excluded before aggregation → fewer entities for brand-level Actual COS. |
| **googleProductCategory / itemGroupId missing** | Varies by client (e.g. LacrosseMonkey 40.5% null googleProductCategory). | Affects categorization and join quality, not direct Actual COS formula. |
| **No costOfGoodsSold** | Not listed in EDA column inventory. | Target COS uses margin file / config, not GMC for COGS. |
| **price.value** | ~99–100% non-null; a few null. | Used for revenue fallback (price×conversions) when Conversion Value and GA4 are missing. |

**Bottom line:** GMC gives brand and price for join and fallbacks; limitations mainly affect **who** gets an Actual COS (excluded if no brand) and **revenue fallback** when Ads/GA4 revenue is missing.

### 1.3 GA4

| Issue | From EDA | Impact on Actual COS |
|-------|----------|------------------------|
| **Product Name vs GMC/Ads title** | Different naming conventions. | Match rate determines how many joined rows get GA4 Revenue override; low match → more rows with zero revenue → N/A or 0 Actual COS. |
| **Date coverage** | 186–187 unique dates. | Fine for time range; no major limitation. |
| **GA4 Revenue zero** | Rare (e.g. HockeyMonkey 1 row). | GA4 is the main revenue source when Ads Conversion Value is zero; EDAs show it’s mostly present. |

**Bottom line:** From live EDAs, **Actual COS is calculable** where you have non-zero Cost (USD) and revenue (Conversion Value or GA4). The main **limitation** is that most rows have zero Ads cost and zero conversion value, so coverage of Actual COS depends on GA4 Revenue and aggregation level (product vs brand).

---

## 2. Rawdata limitations (impact on **Target COS**)

Target COS uses margin (or COGS) in a formula. Margin can come from rawdata: (price − cost) / price, or from existing `margin` column.

### 2.1 Cost / price / margin

| Issue | From EDA (e.g. BaseballMonkey, GoalieMonkey rawdata) | Impact on Target COS |
|-------|------------------------------------------------------|------------------------|
| **cost missing** | cost ~81–82% non-null (e.g. BaseballMonkey 15,090 of 18,569; GoalieMonkey 12,536 of 15,236). | ~18–19% of rows have no cost → can’t compute margin from (price − cost)/price for those; need existing `margin` or exclude/flag. |
| **price missing** | price ~99% non-null. | Small % of rows can’t be used for margin. |
| **sale_price** | Often 0% non-null (all null). | Target COS uses margin; if margin is derived from price only (no sale_price), that’s fine. |
| **Invalid calculated margin** | EDA: “Calculated margin: min=**-1200.00%** max=100.00%”. | Negative or &gt;100% margins are data errors → must exclude or cap when building margin file / Target COS. |
| **margin column** | 100% non-null in examples; may be decimal (0–1) or %. | Need consistent unit (e.g. 0.4 vs 40%) when feeding Target COS formula. |

**Bottom line:** From rawdata EDAs, you **can** calculate Target COS for rows that have valid margin (or cost+price). **Limitations:** (1) ~18–19% missing cost → no derived margin unless `margin` exists; (2) invalid margins (e.g. −1200%) must be handled; (3) brand required for brand-level target.

### 2.2 Brand / product_name

| Issue | From EDA | Impact on Target COS |
|-------|----------|------------------------|
| **brand** | ~99.97% non-null. | Small % of rows can’t be assigned a brand-level Target COS. |
| **product_name** | e.g. BaseballMonkey 66.22% non-null. | Product-level target needs product identifier; title/sku can be fallback. |

**Bottom line:** Brand coverage is high; product_name gaps can be mitigated with title/sku for product-level Target COS.

---

## 3. Summary table (from EDAs)

| Data | Limitation | Affects |
|------|------------|--------|
| **Live – Ads** | Cost (USD) ~94% zeros, Conversion Value ~99.7% zeros | Actual COS: need GA4 Revenue and/or aggregation. |
| **Live – GMC** | Small % brand null; no costOfGoodsSold in feed | Actual COS: exclude no-brand; Target from margin file, not GMC. |
| **Live – GA4** | Product name match to GMC/Ads incomplete | Actual COS: some rows won’t get GA4 Revenue override. |
| **Rawdata** | cost ~81–82% non-null; calculated margin has invalid values (e.g. −1200%) | Target COS: ~18% no cost-derived margin; invalid margins must be filtered/capped. |
| **Rawdata** | sale_price 0% (all null); brand ~99.97% | Target COS: use price + cost or existing margin; brand-level target fine. |

---

## 4. Direct answers

- **Based on EDAs of live data, can I calculate Actual COS?**  
  **Yes**, where non-zero Cost (USD) and a revenue source (Conversion Value or GA4 Revenue) exist. The EDAs show that this applies to a **minority of rows** at product/date level (because of 94% / 99.7% zeros), so in practice Actual COS is calculated at **aggregated level** (e.g. brand) or using **GA4 Revenue** (and optionally campaign/date fallbacks).

- **Based on EDAs of rawdata, can I calculate Target COS?**  
  **Yes**, for rows with valid margin (or cost+price). The EDAs show **limitations**: ~18–19% missing cost (so no cost-based margin unless `margin` column is used), and invalid margins (e.g. −1200%) must be excluded or capped when building the margin file or Target COS.

So: both Actual and Target COS are **calculable** from the data the EDAs describe, but with the **coverage and quality limits** above. The EDAs are the right place to check these limits before or after running the pipeline.
