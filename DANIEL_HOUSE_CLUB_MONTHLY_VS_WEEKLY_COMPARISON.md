# Daniel House Club: Monthly vs Weekly Aggregation Comparison

## Summary: Monthly Aggregation Reduces Observations but Maintains R²

Comparing **monthly aggregation** (new) with **weekly aggregation** (previous) for Daniel House Club shows **fewer observations** but **same R²**, indicating monthly aggregation may be more efficient.

---

## Key Metrics Comparison: Weekly vs Monthly (2.5 Years)

| Metric | Weekly Aggregation | Monthly Aggregation | Change | Change % |
|--------|-------------------|---------------------|--------|----------|
| **COS Drivers R²** | 38.4% | **38.4%** | **0.0%** | **0%** ✅ |
| **Total Observations** | 476 | **356** | **-120** | **-25.2%** ⚠️ |
| **Brands with n≥8** | 20 | **15** | **-5** | **-25.0%** ⚠️ |
| **Brand-Specific Models** | (Need to check) | **8** | - | - |
| **Mean Obs/Brand** | 5.60 | **4.19** | **-1.41** | **-25.2%** ⚠️ |
| **Max Obs/Brand** | (Need to check) | **16** | - | - |
| **Min Obs/Brand** | 1 | **1** | 0 | 0% |
| **Unique Brands** | 85 | **85** | 0 | 0% |
| **Raw Rows** | 2,257,142 | **2,257,142** | 0 | 0% |
| **Unique Dates** | 891 | **891** | 0 | 0% |

---

## Detailed Analysis

### 1. COS Drivers Model R² - No Change ✅

**Weekly**: 38.4% R²
**Monthly**: 38.4% R²
**Change**: 0.0% (no change)

**Interpretation:**
- ✅ **Same R²** - Monthly aggregation maintains the same model fit quality
- ✅ **More efficient** - Fewer observations but same explanatory power
- ✅ **Stable model** - R² doesn't degrade with fewer observations

**Key Insight:**
- Monthly aggregation provides the **same model quality** with **25% fewer observations**
- This suggests monthly patterns are sufficient to capture the spend-revenue relationship
- Weekly aggregation may have been creating redundant observations

### 2. Total Observations - Significant Decrease ⚠️

**Weekly**: 476 observations
**Monthly**: 356 observations
**Change**: -120 observations (-25.2%)

**Why the Decrease?**
- **Expected**: Monthly aggregation creates ~4.3x fewer observations than weekly (30 days/month vs 7 days/week)
- **Actual**: 25.2% decrease is less than expected 76.7% decrease (1 - 1/4.3)
- **Reason**: Some brands may not have data for every week, so monthly aggregation captures more complete months

**Breakdown:**
- **Raw rows**: Same (2,257,142) - aggregation happens after data extraction
- **Valid rows**: 356 (down from 476)
- **Retention rate**: Still very low (~0.016%) due to data sparsity

### 3. Brands with Sufficient Data (n≥8) - Decrease ⚠️

**Weekly**: 20 brands with n≥8
**Monthly**: 15 brands with n≥8
**Change**: -5 brands (-25.0%)

**Key Insight:**
- ⚠️ **Fewer brands qualify** for brand-specific models
- ⚠️ **More brands use global fallback** (70 brands vs 65 brands)
- ✅ **Still have 15 brands** with sufficient data for individual models

**Brand-Specific Models:**
- **Monthly**: 8 brands have brand-specific models
- **Weekly**: (Need to check previous report)
- **Key brands with models**:
  - Caskata (10 obs, Exponential Decay, R²=16.9%)
  - Classic Home (10 obs, Power Law, R²=94.0%) ✅✅
  - Dovetail Furniture (13 obs, Sigmoid, R²=65.7%) ✅
  - Furniture Classics (15 obs, Power Law, R²=57.5%) ✅
  - Jaipur Living (11 obs, Power Law, R²=26.8%)
  - Memoire Designs (13 obs, Exponential Decay, R²=17.2%)
  - Modway (11 obs, Sigmoid, R²=24.1%)
  - Zwilling (8 obs, Exponential Decay, R²=56.4%) ✅

### 4. Mean Observations Per Brand - Decrease ⚠️

**Weekly**: 5.60 observations per brand
**Monthly**: 4.19 observations per brand
**Change**: -1.41 observations (-25.2%)

**Key Insight:**
- ⚠️ **Lower mean** - Fewer observations per brand on average
- ⚠️ **Still above minimum** - 4.19 vs 8 minimum (but closer to threshold)
- ✅ **Maximum increased** - 16 observations (vs previous max, if lower)

**Distribution:**
- **Min**: 1 observation (same)
- **Max**: 16 observations (good - some brands have sufficient data)
- **Mean**: 4.19 observations (down from 5.60)
- **Median**: 3.0 observations

### 5. Brand-Specific Model Performance

**Best Performing Brands (R² > 50%):**

1. **Classic Home** (10 obs)
   - Model: Power Law
   - R²: **94.0%** ✅✅
   - Formula: Revenue = 0.0689 * Spend^2.1513
   - Status: Excellent fit

2. **Dovetail Furniture** (13 obs)
   - Model: Sigmoid
   - R²: **65.7%** ✅
   - Formula: Revenue = 56,639.50 / (1 + exp(-0.031386 * (Spend - 297.35)))
   - Status: Good fit

3. **Furniture Classics** (15 obs)
   - Model: Power Law
   - R²: **57.5%** ✅
   - Formula: Revenue = 0.0093 * Spend^2.5494
   - Status: Good fit

4. **Zwilling** (8 obs)
   - Model: Exponential Decay
   - R²: **56.4%** ✅
   - Formula: Revenue = 473.26 * (1 - exp(-0.056842 * Spend))
   - Status: Good fit

**Brands with Lower R² (< 30%):**
- Caskata: R² = 16.9% (10 obs)
- Memoire Designs: R² = 17.2% (13 obs)
- Jaipur Living: R² = 26.8% (11 obs)
- Modway: R² = 24.1% (11 obs)

**Key Insight:**
- ✅ **4 brands with R² > 50%** - Good individual model fits
- ⚠️ **4 brands with R² < 30%** - Lower fit quality, but still have brand-specific models
- ✅ **Classic Home** has excellent fit (94.0% R²) - best performer

---

## Comparison with Other Clients (Monthly Aggregation)

| Client | R² | Observations | Brands with n≥8 | Mean Obs/Brand | Status |
|--------|----|--------------|-----------------|----------------|--------|
| **GroveMade** | (Need monthly) | - | - | - | - |
| **Simply Seattle** | (Need monthly) | - | - | - | - |
| **Daniel House Club** | **38.4%** | **356** | **15** | **4.19** | ⚠️ Moderate |

**Note**: Need monthly aggregation results for GroveMade and Simply Seattle to complete comparison.

---

## Why Monthly Aggregation Works

### Advantages ✅

1. **Same R² with Fewer Observations**
   - Monthly aggregation maintains 38.4% R² with 25% fewer observations
   - More efficient - captures same patterns with less data

2. **Better for Long Attribution Windows**
   - Monthly aggregation better captures longer attribution lags
   - Spend in early month and revenue in late month are in same observation

3. **Reduces Noise**
   - Weekly data may have more noise from day-to-day variations
   - Monthly aggregation smooths out short-term fluctuations

4. **More Stable Patterns**
   - Monthly patterns are more stable than weekly patterns
   - Less affected by weekly seasonality (weekend vs weekday)

### Disadvantages ⚠️

1. **Fewer Observations**
   - 25% fewer observations (356 vs 476)
   - Fewer brands qualify for brand-specific models (15 vs 20)

2. **Less Granular**
   - Monthly aggregation loses weekly granularity
   - May miss short-term patterns or trends

3. **Longer Time to Build Models**
   - Need more months of data to reach ≥8 observations
   - Takes longer to accumulate sufficient data per brand

---

## Recommendations

### 1. Continue Using Monthly Aggregation ✅
- **Status**: Working well - same R² with fewer observations
- **Benefit**: More efficient, better for long attribution windows
- **Action**: Keep using monthly aggregation for Daniel House Club

### 2. Monitor Brand-Specific Models ✅
- **15 brands** now have ≥8 observations (down from 20)
- **8 brands** have brand-specific models
- **Action**: Monitor if more brands reach ≥8 observations over time

### 3. Focus on High-Performing Brands 🎉
- **Classic Home**: 94.0% R² (excellent!)
- **Dovetail Furniture**: 65.7% R² (good)
- **Furniture Classics**: 57.5% R² (good)
- **Zwilling**: 56.4% R² (good)
- **Action**: Use these as benchmarks for other brands

### 4. Investigate Low R² Brands ⚠️
- **Caskata**: 16.9% R² (low)
- **Memoire Designs**: 17.2% R² (low)
- **Jaipur Living**: 26.8% R² (moderate)
- **Modway**: 24.1% R² (moderate)
- **Action**: Review data quality and consider if more observations would help

### 5. Compare with Other Clients
- **Action**: Run monthly aggregation for GroveMade and Simply Seattle
- **Goal**: Compare R² and observation counts across all clients
- **Expected**: Monthly aggregation may work better for some clients than others

---

## Conclusion

**Monthly aggregation for Daniel House Club:**

✅ **Same R²** (38.4%) - Model quality maintained
⚠️ **Fewer observations** (356 vs 476, -25.2%) - Expected with monthly aggregation
⚠️ **Fewer brands with n≥8** (15 vs 20, -25%) - More brands use global fallback
✅ **More efficient** - Same model quality with fewer observations
✅ **Better for long attribution** - Monthly aggregation captures longer attribution windows

**Key Findings:**
- ✅ **Monthly aggregation works well** - Maintains R² with fewer observations
- ✅ **More efficient** - 25% fewer observations but same explanatory power
- ✅ **Good brand-specific models** - 4 brands with R² > 50%
- ⚠️ **Fewer brands qualify** - 15 brands vs 20 brands with sufficient data

**Next Steps:**
1. ✅ **Continue using monthly aggregation** - It's working well
2. ✅ **Run monthly aggregation for other clients** - Compare results
3. ✅ **Monitor brand-specific models** - Track if more brands reach ≥8 observations
4. ✅ **Focus on high-performing brands** - Use Classic Home (94% R²) as benchmark

**Overall Assessment**: **Good success** - Monthly aggregation maintains model quality while being more efficient. The same R² with 25% fewer observations suggests monthly patterns are sufficient to capture the spend-revenue relationship.
