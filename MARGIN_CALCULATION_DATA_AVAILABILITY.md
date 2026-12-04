# MARGIN CALCULATION - DATA AVAILABILITY ANALYSIS

## Generated: 2026-01-21

---

## SUMMARY

**Question:** Can we calculate margins using Revenue/Cost or Price/COGS from our available data?

**Answer:** 
- ✅ **We HAVE Revenue and Price data**
- ❌ **We DO NOT HAVE product Cost/COGS data**
- ⚠️ **We HAVE ad spend cost, but this is NOT product cost**

---

## AVAILABLE DATA COLUMNS

### ✅ **REVENUE DATA (Available)**

| **Source** | **Column Name** | **Description** | **Availability** |
|-----------|----------------|-----------------|------------------|
| Google Ads | `Conversion Value (USD)` | Revenue from Google Ads conversions | ✅ Available for all clients |
| GA4 | `GA4 Revenue` | Revenue from GA4 tracking | ✅ Available if GA4 is connected |

**Usage:**
- This is the **actual revenue** from product sales
- Can be used in: `Margin % = (Revenue - Cost) / Revenue × 100`

---

### ✅ **PRICE DATA (Available)**

| **Source** | **Column Name** | **Description** | **Availability** |
|-----------|----------------|-----------------|------------------|
| GMC (Google Merchant Center) | `price.value` | Product selling price | ✅ Available for all clients with GMC |
| GMC | `salePrice.value` | Sale price (if on sale) | ⚠️ Available but often missing (varies by client) |

**Usage:**
- This is the **product selling price** from GMC feed
- Can be used in: `Margin % = (Price - COGS) / Price × 100` **IF we had COGS**

---

### ❌ **PRODUCT COST/COGS DATA (NOT Available)**

| **What We Need** | **What We Have Instead** | **Issue** |
|-----------------|-------------------------|-----------|
| **Product Cost** (cost to merchant) | ❌ Not in data | Cannot calculate product margin |
| **COGS** (Cost of Goods Sold) | ❌ Not in data | Cannot calculate product margin |
| **Manufacturing Cost** | ❌ Not in data | Cannot calculate product margin |

**What We DO Have (But It's Different):**
- `Cost (USD)` from Google Ads - This is **AD SPEND**, not product cost
- This represents marketing/advertising costs, not the cost to produce/buy the product

---

## CALCULATION POSSIBILITIES

### ❌ **CANNOT Calculate: Margin % = (Revenue - Cost) / Revenue × 100**

**Why:**
- We have Revenue ✅
- We have "Cost (USD)" but it's **ad spend**, not product cost
- Formula would give: `(Revenue - Ad Spend) / Revenue × 100` = **Gross Profit Margin AFTER ad spend**, not product margin

**Example:**
```
Revenue = $100
Ad Spend = $20
"Margin" = (100 - 20) / 100 × 100 = 80%
```
This is **NOT** the product margin - it's revenue minus ad spend.

---

### ❌ **CANNOT Calculate: Margin % = (Price - COGS) / Price × 100**

**Why:**
- We have Price ✅ (`price.value` from GMC)
- We do NOT have COGS ❌
- Cannot calculate without product cost data

---

## WHAT WE CAN CALCULATE (Alternative Metrics)

### ✅ **1. Revenue per Ad Spend (ROAS-like metric)**

```
Revenue Efficiency = Revenue / Ad Spend
```

**Available Data:**
- Revenue: `Conversion Value (USD)` or `GA4 Revenue`
- Ad Spend: `Cost (USD)`

**What It Tells Us:**
- How much revenue we generate per dollar of ad spend
- This is similar to ROAS (Return on Ad Spend)

---

### ✅ **2. Gross Profit Margin (After Ad Spend)**

```
Gross Profit Margin = (Revenue - Ad Spend) / Revenue × 100
```

**Available Data:**
- Revenue: `Conversion Value (USD)` or `GA4 Revenue`
- Ad Spend: `Cost (USD)`

**What It Tells Us:**
- Profit margin after accounting for advertising costs
- **NOT** the product margin (which requires product cost/COGS)

---

### ✅ **3. Price-Based Features (Already Implemented)**

We already extract and use:
- `Product_Price` from `price.value`
- `Discount_Pct` from `(price.value - salePrice.value) / price.value × 100`
- `Price_Tier` (Low/Medium/High)
- `Price_Positioning` (vs category average)

**What It Tells Us:**
- Product pricing characteristics
- Price competitiveness
- Discount patterns

---

## HOW TO GET PRODUCT MARGINS

### **Option 1: Client Provides Margin CSV** ⭐ CURRENT APPROACH

**What We Do:**
- Load margin CSV with columns: `Brand`, `Margin %`, `Gross_Sales`
- Use provided margins directly

**Example:**
```csv
Brand,Margin %,Gross_Sales
Adidas,35.0,1000000
Nike,40.0,2000000
```

**Status:** ✅ **This is what we're currently doing**

---

### **Option 2: Calculate from GMC Data (IF Cost Available)**

**Requirements:**
- GMC feed must include cost/COGS field
- OR client provides cost data separately

**Formula:**
```python
# If we had cost in GMC
margin_pct = (price.value - cost.value) / price.value * 100
```

**Status:** ❌ **GMC does not typically include cost/COGS fields**

---

### **Option 3: Use Category-Based Defaults** ⭐ ALTERNATIVE APPROACH

**What We Do:**
- Assign default margins based on product category
- Use industry-standard margins per category

**Example:**
```python
CATEGORY_MARGIN_DEFAULTS = {
    "Furniture": 40.0,
    "Apparel": 50.0,
    "Electronics": 25.0,
    "Sports & Outdoors": 40.0,
}
```

**Status:** ✅ **Script exists: `GENERATE_MARGIN_CSV_FROM_DATA.py`**

---

### **Option 4: Calculate Blended Margin** ⭐ FALLBACK APPROACH

**What We Do:**
- Calculate average margin from brands that DO have margin data
- Apply this blended margin to brands without margin data

**Formula:**
```python
# Weighted by revenue
blended_margin = sum(margin_pct × revenue) / sum(revenue)

# Or simple average
blended_margin = mean(margin_pct)
```

**Status:** ✅ **Already implemented in `calculate_blended_margin()` function**

---

## CURRENT IMPLEMENTATION STATUS

### ✅ **What We're Currently Doing:**

1. **Load Margin CSV** (if provided by client)
   - Function: `load_margin_data()`
   - Location: `COS_OVERSEND_UNDERSPEND_ANALYZER.py` line ~2031

2. **Calculate Blended Margin** (for brands without margin CSV)
   - Function: `calculate_blended_margin()`
   - Location: `COS_OVERSEND_UNDERSPEND_ANALYZER.py` line ~2170
   - Used when: Brand missing from margin CSV

3. **Generate Margin CSV from Categories** (alternative)
   - Script: `GENERATE_MARGIN_CSV_FROM_DATA.py`
   - Uses: Category-based defaults + price tiers

---

## RECOMMENDATION

### **For Calculating Margins from Available Data:**

**❌ CANNOT do it directly** because:
- We don't have product cost/COGS in our data
- We only have ad spend, which is different from product cost

**✅ CAN do it indirectly** by:
1. **Client provides margin CSV** (current approach) ⭐ BEST
2. **Use category-based defaults** (if no CSV) ⭐ GOOD FALLBACK
3. **Calculate blended margin** (for missing brands) ⭐ AUTOMATIC FALLBACK

---

## DATA STRUCTURE SUMMARY

### **Google Ads Data:**
```
- Conversion Value (USD) ✅ = Revenue
- Cost (USD) ⚠️ = Ad Spend (NOT product cost)
- Conversions ✅
- Clicks ✅
- Impressions ✅
```

### **GMC Data:**
```
- price.value ✅ = Product Price
- salePrice.value ⚠️ = Sale Price (often missing)
- availability ✅
- googleProductCategory ✅
- ❌ NO cost/COGS field
```

### **GA4 Data:**
```
- GA4 Revenue ✅ = Revenue
- GA4 Purchases ✅ = Conversions
- ❌ NO cost/COGS field
```

---

## CONCLUSION

**We CANNOT calculate product margins directly from our available data** because:
- ✅ We have Revenue
- ✅ We have Price
- ❌ We do NOT have product Cost/COGS
- ⚠️ We have Ad Spend, but that's not product cost

**We MUST rely on:**
1. Client-provided margin CSV (preferred)
2. Category-based defaults (fallback)
3. Blended margin calculation (automatic fallback)

---

**End of Analysis**
