# COS Overspend/Underspend Analysis - Data Sources

## ✅ Available Data (Already in Existing Scripts)

### 1. **Actual Spend** (Cost from Google Ads)
- **Source**: `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`
- **Column**: `Cost (USD)` in `joined_df`
- **Location**: Line 1810 - `"Cost (USD)": float(metrics.get("costMicros", 0) / 1_000_000)`
- **Function**: `fetch_google_ads_shopping_performance()`
- **Status**: ✅ **Available** - Fetched from Google Ads API

### 2. **Actual Revenue** (Conversion Value)
- **Source**: `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`
- **Columns**: 
  - `Conversion Value (USD)` from Google Ads (Line 1812)
  - `GA4 Revenue` from GA4 (Line 2065)
- **Functions**: 
  - `fetch_google_ads_shopping_performance()` - Gets Google Ads revenue
  - `fetch_ga4_product_data()` - Gets GA4 revenue
- **Status**: ✅ **Available** - Can use either or both

### 3. **AOV (Average Order Value)**
- **Source**: Can be **calculated** from revenue and purchases
- **Calculation**: `AOV = Revenue / Purchases`
- **Columns Available**:
  - `Conversion Value (USD)` / `Conversions` (from Google Ads)
  - `GA4 Revenue` / `GA4 Purchases` (from GA4)
- **Status**: ✅ **Can calculate** - Need to aggregate by brand

### 4. **Product/Brand Information**
- **Source**: `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`
- **Columns Available**:
  - `Product Title` - From Google Ads (Line 1807)
  - `title` - From GMC (Line 964)
  - `brand` - From GMC (if available in GMC data)
- **Status**: ✅ **Available** - Need to map products to brands from margin CSV

### 5. **GMC Product Data** (for pricing)
- **Source**: `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`
- **Function**: `fetch_gmc_products()`
- **Columns**: `price`, `salePrice`, `title`, `brand`, etc.
- **Status**: ✅ **Available** - Can get product pricing

---

## ⚠️ Missing Data (Need to Add or Use Defaults)

### 1. **LTV (Lifetime Value)**
- **Source**: Client data / estimates
- **Status**: ⚠️ **Not available** - Need to:
  - Ask clients for LTV per brand
  - Or use default estimate: `LTV = 1.25x AOV`
  - Or assume `LTV = AOV` (no lifetime benefit)

### 2. **Shipping Costs %**
- **Source**: Client data / estimates
- **Status**: ⚠️ **Not available** - Currently using **default: 12%**
- **Options**: 
  - Ask clients for actual shipping costs
  - Or use default for all brands

### 3. **Processing Fees %**
- **Source**: Client data / estimates
- **Status**: ⚠️ **Not available** - Currently using **default: 2.9%**
- **Options**:
  - Ask clients for actual processing fees
  - Or use default for all brands

### 4. **Other Transaction Fees %**
- **Source**: Client data / estimates
- **Status**: ⚠️ **Not available** - Currently using **default: 0%**
- **Options**:
  - Ask clients for other fees
  - Or use default (0%)

### 5. **Ideal COS Target** (Mathematically Calculated) ✅
   - **NOT from invoice/system** - We calculate this mathematically
   - **Source**: Calculated from margin data using COS calculator formula
   - **Status**: ✅ **Available** - Already calculated in Phase 2
   - **This is what we SUGGEST to clients, not what they currently have**
   - **No need for invoice/system data** - We calculate optimal, not compare to existing

---

## 📊 How to Access the Data

### Option 1: Use Existing Data Pipeline (Recommended)

The existing script `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py` already:
1. Fetches Google Ads data
2. Fetches GA4 data
3. Fetches GMC data
4. Joins everything into `joined_df`

**We can:**
1. Import functions from existing script
2. Reuse data fetching logic
3. Aggregate by brand instead of product
4. Calculate actual COS: `(Cost / Revenue) * 100`

### Option 2: Load from Cache/Results

The existing scripts cache data in:
- `cache/{CLIENT_LABEL}/googleads_data.pkl`
- `cache/{CLIENT_LABEL}/ga4_data.pkl`
- `cache/{CLIENT_LABEL}/gmc_products.pkl`

**We can:**
1. Load cached data directly
2. Aggregate by brand
3. Calculate metrics

### Option 3: Load from Existing Results

Results are saved in:
- `results/{CLIENT_NAME}/FOLDER4_ROI/{CLIENT}_ROI_Summary_Product_*.txt`
- Contains spend, revenue, ROI data per product

**We can:**
1. Parse existing results files
2. Aggregate by brand
3. Match with margin data

---

## 🎯 Recommended Approach

### Phase 1: Load Margin Data ✅ (Done)
- Load `Daniel House Club Margin.csv`
- Load `Simply Seattle Margin.csv`
- Calculate ideal COS targets

### Phase 2: Load Actual Performance Data (Next Step)
1. **For each client** (Daniel House Club, Simply Seattle):
   - Get client IDs (Google Ads Customer ID, GA4 Property ID)
   - Use existing functions to fetch:
     - Google Ads: Spend, Conversion Value
     - GA4: Revenue, Purchases
     - GMC: Brand, Product data

2. **Aggregate by brand**:
   - Match products to brands (using GMC `brand` field or mapping)
   - Sum spend and revenue per brand
   - Calculate actual COS per brand

3. **Calculate AOV per brand**:
   - `AOV = Revenue / Purchases` (per brand)
   - Use for COS target refinement

### Phase 3: Compare & Analyze
1. Compare actual COS vs target COS per brand
2. Identify overspenders (actual > target)
3. Identify underspenders (actual < target)
4. Calculate money left on table / discounts

---

## ✅ Client IDs Found

**Daniel House Club:**
- Google Ads Customer ID: `8879181709`
- GA4 Property ID: `341449667`
- GMC Merchant ID: `528306214`
- **Source**: `ALLCLIENTS.py` line 80

**Simply Seattle:**
- Google Ads Customer ID: `2230355745`
- GA4 Property ID: `314888812`
- GMC Merchant ID: `145364643`
- **Source**: `ALLCLIENTS.py` line 83

---

## ❓ Remaining Questions

1. ~~**Do we have client IDs for Daniel House Club and Simply Seattle?**~~ ✅ **Found!**

2. **Can we map products to brands?**
   - Does GMC data have `brand` field?
   - Or do we need a mapping file?

3. **Where is the current COS target stored?**
   - In invoice CSV files?
   - In StatBid system?
   - Or do we only calculate ideal targets?

4. **Do we have LTV data?**
   - Per brand?
   - Per client?
   - Or use defaults?

---

## 🔍 Where to Check in Code

1. **Client Configuration** (Line 83-86 in EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py):
   ```python
   HOCKEYMONKEY_MERCHANT_ID = "5630726"
   HOCKEYMONKEY_CUSTOMER_ID = "8349021709"
   HOCKEYMONKEY_GA4_ID = "338496321"
   ```
   - Need similar IDs for Daniel House Club and Simply Seattle

2. **Data Fetching Functions**:
   - `fetch_google_ads_shopping_performance()` - Line ~1750
   - `fetch_ga4_product_data()` - Line ~857
   - `fetch_gmc_products()` - Line ~620

3. **Join Function**:
   - `join_gmc_googleads_with_ga4()` - Line ~1873
   - Creates `joined_df` with all data

---

## ✅ Next Steps

1. ~~**Check client IDs** for Daniel House Club and Simply Seattle~~ ✅ **Found!**
2. **Test data fetching** for these clients using existing functions
3. **Create brand mapping** (product → brand) if needed
4. **Add aggregation by brand** to the COS analyzer script
5. **Compare actual vs target COS** per brand
