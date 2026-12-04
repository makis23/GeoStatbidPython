# Data Sparsity Analysis - 2 Years Baseline (Weekly Aggregation)

## Current Status: 2 Years of Data (Weekly Aggregation)

### Daniel House Club

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 2,103,286 | Total rows before filtering |
| **Valid Rows** | 883 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 0.042% | 883 / 2,103,286 = 0.042% |
| **Unique Brands** | 161 | Total unique brands in data |
| **Brands with Both** | 82 | Brands with valid data (spend > 0 AND revenue > 0) |
| **Mean Rows per Brand** | **10.8** | 883 / 82 = 10.8 valid observations per brand |
| **Unique Dates** | 730 | Total unique dates in data |
| **Rows with Spend** | 44,799 | Rows with spend > 0 |
| **Rows with Revenue** | 908 | Rows with revenue > 0 |
| **Rows with Both** | 883 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 43,916 | Rows with spend > 0 but revenue = 0 (attribution lag?) |
| **Rows Revenue No Spend** | 25 | Rows with revenue > 0 but spend = 0 (organic/other channels) |
| **Rows Neither** | 2,058,462 | Rows with neither spend nor revenue (97.9% of all rows!) |

**Key Issues:**
- ⚠️ **Extremely low retention** (0.042% - 99.958% filtered out)
- ⚠️ **97.9% of rows have neither spend nor revenue** (2,058,462 rows)
- ⚠️ **43,916 rows have spend but no revenue** (attribution lag?)
- ✅ **10.8 observations per brand** (above 8 threshold for brand-specific models)

### Simply Seattle

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 1,949,473 | Total rows before filtering |
| **Valid Rows** | 24,650 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 1.26% | 24,650 / 1,949,473 = 1.26% |
| **Unique Brands** | 66 | Total unique brands in data |
| **Brands with Both** | 61 | Brands with valid data |
| **Mean Rows per Brand** | **404** | 24,650 / 61 = 404 valid observations per brand |
| **Unique Dates** | 726 | Total unique dates in data |
| **Rows with Spend** | 223,665 | Rows with spend > 0 |
| **Rows with Revenue** | 24,664 | Rows with revenue > 0 |
| **Rows with Both** | 24,650 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 199,015 | Rows with spend > 0 but revenue = 0 |
| **Rows Revenue No Spend** | 14 | Rows with revenue > 0 but spend = 0 |
| **Rows Neither** | 1,725,794 | Rows with neither spend nor revenue (88.5% of all rows) |

**Status:**
- ✅ **Good retention** (1.26% - better than Daniel House Club)
- ✅ **404 observations per brand** (excellent - well above 8 threshold)
- ✅ **All brands should qualify** for brand-specific models
- ⚠️ **88.5% of rows have neither** (better than Daniel House Club, but still high)

### GroveMade

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 122,728 | Total rows before filtering |
| **Valid Rows** | 7,823 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 6.37% | 7,823 / 122,728 = 6.37% (BEST of all three!) |
| **Unique Brands** | 1 | Total unique brands (GroveMade uses product-level analysis) |
| **Brands with Both** | 1 | Products with valid data |
| **Mean Rows per Brand** | **7,823** | 7,823 / 1 = 7,823 valid observations |
| **Unique Dates** | 730 | Total unique dates in data |
| **Rows with Spend** | 63,775 | Rows with spend > 0 |
| **Rows with Revenue** | 7,832 | Rows with revenue > 0 |
| **Rows with Both** | 7,823 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 55,952 | Rows with spend > 0 but revenue = 0 |
| **Rows Revenue No Spend** | 9 | Rows with revenue > 0 but spend = 0 |
| **Rows Neither** | 58,944 | Rows with neither spend nor revenue (48.0% of all rows) |

**Status:**
- ✅✅ **Excellent retention** (6.37% - best of all three!)
- ✅✅ **7,823 valid observations** (very high)
- ✅✅ **Product-level analysis** working well
- ✅ **Only 48% of rows have neither** (much better than others)

---

## Expected Improvements with 2.5 Years

### Daniel House Club

**Current (2 years):**
- Valid Rows: 883
- Mean Rows per Brand: 10.8
- Brands with n≥8: ~17 brands (from statistical report)

**Expected (2.5 years):**
- Valid Rows: **~1,104** (+25% increase)
- Mean Rows per Brand: **~13.5** (+25% increase)
- Brands with n≥8: **~25-30 brands** (more brands qualifying for brand-specific models)
- **Expected R² improvement**: 36.5% → **40-45%** (more data = better model fit)

**Calculation:**
- 2 years = 730 days = 104 weeks
- 2.5 years = 913 days = 130 weeks
- Increase: 130/104 = 1.25x (25% more weeks)
- More weeks = more valid observations (assuming similar weekly patterns)

### Simply Seattle

**Current (2 years):**
- Valid Rows: 24,650
- Mean Rows per Brand: 404
- Brands with n≥8: 38 brands (all brands qualify)

**Expected (2.5 years):**
- Valid Rows: **~30,813** (+25% increase)
- Mean Rows per Brand: **~505** (+25% increase)
- Brands with n≥8: **38 brands** (already all qualify)
- **Expected R² improvement**: 59.1% → **60-65%** (marginal improvement, already excellent)

### GroveMade

**Current (2 years):**
- Valid Rows: 7,823
- Mean Rows per Brand: 7,823
- Brands with n≥8: 38 brands (from statistical report - product-level)

**Expected (2.5 years):**
- Valid Rows: **~9,779** (+25% increase)
- Mean Rows per Brand: **~9,779** (+25% increase)
- Brands with n≥8: **~45-50 brands** (more products qualifying)
- **Expected R² improvement**: 67.3% → **68-72%** (marginal improvement, already excellent)

---

## Key Benefits of 2.5 Years

### 1. More Observations Per Brand
- **Daniel House Club**: 10.8 → ~13.5 (+25%)
- **Simply Seattle**: 404 → ~505 (+25%)
- **GroveMade**: 7,823 → ~9,779 (+25%)

### 2. More Brands Qualifying for Brand-Specific Models
- **Daniel House Club**: ~17 → ~25-30 brands (+47-76% more brands)
- **Simply Seattle**: 38 → 38 brands (already all qualify)
- **GroveMade**: 38 → ~45-50 products (+18-32% more products)

### 3. Better Model Fit (Higher R²)
- **Daniel House Club**: 36.5% → **40-45%** (expected improvement)
- **Simply Seattle**: 59.1% → **60-65%** (marginal improvement)
- **GroveMade**: 67.3% → **68-72%** (marginal improvement)

### 4. More Statistical Power
- More observations = more reliable model parameters
- Better detection of trends and patterns
- Reduced reliance on global fallback model

---

## Next Steps

1. **Run COS Analyzer with 2.5 years** for all three clients
2. **Compare results** to this 2-year baseline
3. **Measure improvements** in:
   - Valid observations
   - Observations per brand
   - Brands qualifying for brand-specific models
   - R² improvements

**Expected Outcome**: Daniel House Club should see the most improvement, as it has the most room for growth (currently only 10.8 observations per brand).
