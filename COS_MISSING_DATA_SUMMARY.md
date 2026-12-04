# COS Analysis - Missing Data Summary

## ✅ Data We Have

### Core Data (Available)
1. **Margin Data** ✅
   - Brand-level margins from CSV files
   - Source: `Daniel House Club Margin.csv`, `Simply Seattle Margin.csv`

2. **Actual Performance Data** ✅
   - Actual Spend: From Google Ads API
   - Actual Revenue: From GA4 / Google Ads (Conversion Value)
   - Actual COS: Calculated from spend/revenue
   - Source: Google Ads, GA4 APIs (via existing scripts)

3. **Product/Brand Data** ✅
   - Product titles from Google Ads
   - Brand field from GMC (when available)
   - Product pricing from GMC
   - Source: GMC API (via existing scripts)

4. **AOV (Average Order Value)** ✅
   - Calculated from Revenue / Purchases (per brand)
   - Source: GA4 or Google Ads data

5. **Ideal COS Targets** ✅
   - Mathematically calculated from margin data
   - Uses COS Calculator formula
   - Source: Calculated in Phase 2

---

## ⚠️ Data We're Missing (Using Defaults)

### 1. **LTV (Lifetime Value)** - Currently Using Defaults
- **Current Status**: Using default `LTV = 1.25x AOV` if not provided
- **Impact**: Affects ideal COS target calculation (lifetime optimization)
- **What We Need**:
  - Client-provided LTV per brand (if available)
  - Or brand-specific LTV estimates
  - Or actual LTV data from client systems
- **Current Workaround**: Default multiplier (1.25x AOV)
- **Priority**: Medium (affects accuracy of ideal targets)

### 2. **Shipping Costs %** - Currently Using Defaults
- **Current Status**: Using default `12%` for all brands
- **Impact**: Affects ideal COS target calculation
- **What We Need**:
  - Client-specific shipping costs per brand
  - Or actual shipping cost data
- **Current Workaround**: Default 12% (industry average)
- **Priority**: Medium (affects accuracy of ideal targets)

### 3. **Processing Fees %** - Currently Using Defaults
- **Current Status**: Using default `2.9%` for all brands
- **Impact**: Affects ideal COS target calculation
- **What We Need**:
  - Client-specific processing fees
  - Or actual credit card processing rates
- **Current Workaround**: Default 2.9% (industry average)
- **Priority**: Low-Medium (typically similar across brands)

### 4. **Other Transaction Fees %** - Currently Using Defaults
- **Current Status**: Using default `0%` for all brands
- **Impact**: Affects ideal COS target calculation
- **What We Need**:
  - Client-specific other fees (platform fees, etc.)
- **Current Workaround**: Default 0% (assume no other fees)
- **Priority**: Low (may not apply to all clients)

---

## ❌ Data We Don't Have (For Action Recommendations)

### 1. **Bid Changes / Target ROAS Changes** - Not Available
- **What We Need**: Historical bid/target ROAS changes over time
- **Purpose**: Understand what actions were taken and their impact
- **Source**: Google Ads Change History API (not currently fetched)
- **Impact**: Cannot analyze historical intervention patterns
- **Priority**: Low (nice to have for deeper analysis)

### 2. **Budget Changes** - Not Available
- **What We Need**: Historical budget adjustments over time
- **Purpose**: Understand budget changes and their impact
- **Source**: Google Ads Change History API (not currently fetched)
- **Impact**: Cannot analyze budget intervention patterns
- **Priority**: Low (nice to have for deeper analysis)

### 3. **Ad Quality Score** - Not Currently Fetched
- **What We Need**: Quality score per product/campaign
- **Purpose**: Understand why some products perform better/worse
- **Source**: Google Ads API (available but not currently fetched)
- **Impact**: Missing context for why COS is high/low
- **Priority**: Medium (helps understand performance drivers)

---

## ⚠️ Data Gaps (Brand/Product Mismatches)

### 1. **Brands Without Margin Data**
- **Issue**: Some brands in performance data don't have margin data
- **Impact**: Cannot calculate ideal COS target for these brands
- **Status**: Marked as "No Ideal Target" in results
- **Solution**: Add missing brands to margin CSV files

### 2. **Brands Without Performance Data**
- **Issue**: Some brands in margin CSV don't have actual performance data
- **Impact**: Cannot compare actual vs ideal COS
- **Status**: Marked as "No Revenue" in results
- **Solution**: Wait for performance data or these brands haven't started yet

### 3. **Brands Without AOV**
- **Issue**: Some brands don't have purchases/conversions, so AOV cannot be calculated
- **Impact**: Ideal COS target uses default LTV multiplier instead of actual AOV
- **Status**: Falls back to default LTV calculation
- **Solution**: Wait for conversion data or use brand-level average AOV

### 4. **Product-to-Brand Mapping**
- **Issue**: Some products may not have brand field in GMC
- **Impact**: Products cannot be aggregated by brand
- **Status**: Currently using `brand` field from GMC (if available)
- **Solution**: May need manual mapping file if brand field is missing

---

## 📊 Data Completeness Status (From Last Run)

### Simply Seattle Example:
- **Brands with margin data**: 77 brands
- **Brands with performance data**: 66 brands
- **Brands with both**: ~66 brands (matched)
- **Brands missing margin data**: ~13 brands in performance but not in margin CSV
- **Brands missing performance data**: ~26 brands in margin but no performance
- **Brands with no revenue**: 2 brands (Hype & Vice, Pro Standard)
- **Brands with no ideal target**: 15 brands (not in margin CSV)

---

## 🎯 Recommended Next Steps

### High Priority (Affects Accuracy)
1. **Get client-specific LTV data** (if available)
   - Per brand or per client
   - Or confirm default 1.25x AOV is acceptable

2. **Get client-specific shipping costs** (if available)
   - Per brand or per client
   - Or confirm default 12% is acceptable

3. **Fill in missing brands in margin CSV**
   - Add brands found in performance data but missing from margin CSV
   - This will enable ideal COS calculations for all brands

### Medium Priority (Improves Analysis)
4. **Fetch Ad Quality Score**
   - Add to Google Ads data fetching
   - Helps understand performance drivers

5. **Add product-to-brand mapping** (if needed)
   - If GMC brand field is missing for some products
   - Create mapping file or improve brand extraction

### Low Priority (Nice to Have)
6. **Fetch bid/budget change history**
   - For deeper analysis of intervention patterns
   - Requires Google Ads Change History API access

---

## 📝 Configuration Options

The script currently has these **configurable defaults**:

```python
DEFAULT_SHIPPING_PCT = 12.0  # Can be changed per client
DEFAULT_PROCESSING_FEES_PCT = 2.9  # Can be changed per client
DEFAULT_OTHER_FEES_PCT = 0.0  # Can be changed per client
DEFAULT_LTV_MULTIPLIER = 1.25  # Can be changed per client
```

**Options**:
1. **Add client-specific config file** with these values
2. **Add command-line arguments** to override defaults
3. **Ask clients for actual values** and update configs
4. **Use defaults** and note in output that defaults were used

---

## ✅ What We Can Do Right Now

Even with missing data, the script can:
1. ✅ Calculate ideal COS targets (using defaults where needed)
2. ✅ Compare actual vs ideal COS per brand
3. ✅ Identify overspenders and underspenders
4. ✅ Calculate money left on table / discounts
5. ✅ Provide prioritized recommendations
6. ✅ Flag brands that need margin data or performance data

The output will note where defaults were used and what data is missing.
