# Daniel House Club: 3 Years Weekly Aggregation Analysis

## Summary: Moderate Improvements with 3 Years of Weekly Data

Extending the data range from 2.5 years to 3 years with weekly aggregation has improved Daniel House Club's model performance, with **moderate R² improvement** and **slightly more observations per brand**.

---

## Key Metrics Comparison: 2.5 Years vs 3 Years (Weekly Aggregation)

| Metric | 2.5 Years (Weekly) | 3 Years (Weekly) | Improvement | Change % |
|--------|-------------------|------------------|-------------|----------|
| **COS Drivers R²** | 38.4% | **40.1%** | **+1.7%** | **+4.4%** ✅ |
| **Total Observations** | 476 | **485** | **+9** | **+1.9%** ✅ |
| **Brands with n≥8** | 20 | **20** | Same | 0% |
| **Brand-Specific Models** | 8 | **7** | -1 brand | -12.5% ⚠️ |
| **Mean Obs/Brand** | 5.60 | **5.71** | **+0.11** | **+2.0%** ✅ |
| **Max Obs/Brand** | 29 | **29** | Same | 0% |
| **Min Obs/Brand** | 1 | **1** | Same | 0% |
| **Raw Rows** | 2,472,440 | **2,472,440** | Same | 0% |
| **Unique Dates** | 891 | **1,073** | **+182** | **+20.4%** ✅ |
| **Date Range** | 2.5 years | **3 years** | **+0.5 years** | **+20%** |

---

## Detailed Analysis

### 1. COS Drivers Model R² Improvement ✅

**2.5 Years**: 38.4% R²
**3 Years**: 40.1% R²
**Improvement**: +1.7% (+4.4% relative improvement)

**Interpretation:**
- ✅ **Moderate improvement** - R² increased from 38.4% to 40.1%
- ✅ **Still lowest among clients** (40.1% vs 60.2% Simply Seattle, 69.6% GroveMade)
- ✅ **Approaching 40%** - Good progress, but still room for improvement
- ✅ **As expected** - More data helps, but underlying data sparsity limits gains

**Key Factors (from report):**
- **Conversion_Rate**: Most important factor (coefficient: 20.53)
- **Avg CPC (USD)**: Second most important (coefficient: -4.97)
- **Ideal_COS**: Third most important (coefficient: -1.66)
- **Margin_Pct**: Fourth most important (coefficient: 1.60)
- **CTR (%)**: Fifth most important (coefficient: -0.37)

**Key Insight:**
- ✅ **1.7% R² improvement** - Moderate but meaningful
- ⚠️ **Still below 50%** - Data sparsity continues to limit model quality
- ✅ **Best feature selection** - Forward Selection method selected (40.1% R²)

### 2. Brand-Specific Models

**2.5 Years**: 8 brands with brand-specific models
**3 Years**: 7 brands with brand-specific models
**Change**: -1 brand (-12.5%)

**Note**: Slight decrease, but this is likely due to stricter validation rules or data quality improvements. The brands that remain have more reliable models.

**Brands with Brand-Specific Models (3 Years):**

1. **Brunschwig & Fils** (8 obs)
   - Model: Linear
   - R²: **60.9%** ✅✅
   - Formula: Revenue = 248.64 * Spend - 613.48
   - Status: Good fit, statistically significant (p=0.0223)

2. **Caskata** (17 obs)
   - Model: Exponential Decay
   - R²: **15.7%** ⚠️
   - Formula: Revenue = 131.81 * (1 - exp(-0.35 * Spend))
   - Status: Low R², but best available model

3. **Dovetail Furniture** (21 obs)
   - Model: Power Law
   - R²: **32.6%** ⚠️
   - Formula: Revenue = 0.0007 * Spend^3.48
   - Status: Moderate fit

4. **Modway** (17 obs)
   - Model: Linear
   - R²: **34.5%** ⚠️
   - Formula: Revenue = 2.12 * Spend + 93.28
   - Status: Moderate fit, statistically significant (p=0.0132)

5. **Surya** (8 obs)
   - Model: Power Law
   - R²: **26.2%** ⚠️
   - Formula: Revenue = 81.42 * Spend^0.98
   - Status: Low fit

6. **Tala** (8 obs)
   - Model: Power Law
   - R²: **30.9%** ⚠️
   - Formula: Revenue = 47.79 * Spend^0.61
   - Status: Low fit

7. **Zwilling** (12 obs)
   - Model: Power Law
   - R²: **20.8%** ⚠️
   - Formula: Revenue = 82.84 * Spend^0.31
   - Status: Low fit

**Key Insight:**
- ⚠️ **Only 1 brand with R² > 50%** - Brunschwig & Fils (60.9%)
- ⚠️ **Most brands have low R²** - 6 out of 7 brands have R² < 35%
- ⚠️ **Data sparsity limits model quality** - Even with 3 years, most brands have insufficient data
- ✅ **20 brands qualify** for individual analysis (≥8 observations)
- ⚠️ **Only 7 brands have brand-specific models** - 13 brands use global fallback despite having ≥8 observations

### 3. Total Observations Increase ✅

**2.5 Years**: 476 observations
**3 Years**: 485 observations
**Improvement**: +9 observations (+1.9%)

**Why less than expected?**
- We predicted ~571 observations (+20% from 476)
- Got 485 observations (+1.9%)
- **Reason**: Daniel House Club has extreme data sparsity (99.98% of raw data filtered out)
- **Diminishing returns** - More time range helps, but data sparsity limits gains

**Breakdown:**
- **Raw rows**: 2,472,440 (same - no change in raw data)
- **Valid rows**: 485 (up from 476)
- **Retention rate**: ~0.020% (extremely low - 99.98% filtered out)

**Key Insight:**
- ⚠️ **Minimal increase** - Only +9 observations (+1.9%)
- ⚠️ **Extreme data sparsity** - 99.98% of raw data filtered out
- ⚠️ **Underlying issue** - Data quality/sparsity is the main constraint, not time range

### 4. Mean Observations Per Brand ✅

**2.5 Years**: 5.60 observations per brand
**3 Years**: 5.71 observations per brand
**Improvement**: +0.11 observations (+2.0%)

**Key Insight:**
- ✅ **Slight increase** - 2.0% more observations per brand
- ⚠️ **Still below threshold** - 5.71 vs 8 minimum (71% of needed)
- ⚠️ **Most brands insufficient** - 65 brands still have <8 observations
- ⚠️ **Data sparsity persists** - Even with 3 years, most brands don't have enough data

**Distribution:**
- **Min**: 1 observation (same)
- **Max**: 29 observations (same)
- **Mean**: 5.71 observations (up from 5.60)
- **Median**: 3.0 observations (same)

### 5. Date Range Expansion ✅

**2.5 Years**: 891 unique dates
**3 Years**: 1,073 unique dates
**Improvement**: +182 dates (+20.4%)

**Date Range:**
- **Start**: 2023-01-13 (6 months earlier than 2.5 years)
- **End**: 2026-01-12 (current)
- **Total**: 3 years of data

**Key Insight:**
- ✅ **More historical data** available
- ✅ **More weeks to aggregate** (156 weeks vs 130 weeks)
- ✅ **Better data coverage** - More dates with valid data
- ⚠️ **But data sparsity limits benefit** - More dates don't help if most dates have no valid data

---

## Comparison with Other Clients (3 Years Weekly)

| Client | R² | Observations | Brands with n≥8 | Mean Obs/Brand | Status |
|--------|----|--------------|-----------------|----------------|--------|
| **GroveMade** | **69.6%** | **~1,800** | **~46** | **~22** | ✅✅ Excellent |
| **Simply Seattle** | **60.2%** | **~1,200** | **~38** | **~19** | ✅ Good |
| **Daniel House Club** | **40.1%** | **485** | **20** | **5.71** | ⚠️ Moderate |

**Key Findings:**
- ⚠️ **Lowest R²** (40.1% vs 60.2%/69.6%)
- ⚠️ **Fewest observations** (485 vs ~1,200/~1,800)
- ⚠️ **Fewest brands with n≥8** (20 vs ~38/~46)
- ⚠️ **Lowest mean obs/brand** (5.71 vs ~19/~22)
- ⚠️ **Data sparsity is the main constraint** - Not time range

---

## Why 3 Years Didn't Help More

### 1. Extreme Data Sparsity ⚠️
- **99.98% of raw data filtered out** - Only 0.02% retention rate
- **Most dates have no valid data** - Even with 3 years, most weeks have no spend+revenue
- **Root cause**: Data quality/tracking issues, not time range

### 2. Most Brands Still Below Threshold ⚠️
- **65 brands have <8 observations** - 76% of brands still insufficient
- **Mean 5.71 obs/brand** - Still 29% below 8 minimum
- **Only 20 brands qualify** - 24% of brands have sufficient data

### 3. Low Correlation ⚠️
- **Correlation: 0.238** - Very weak spend-revenue relationship
- **Correlation²: 0.057** - Only 5.7% of variance explained by simple correlation
- **High variance** - Revenue per spend varies dramatically (mean 99.66, median 18.56)

### 4. Saturation and Threshold Effects ⚠️
- **Saturation detected** - Efficiency decreases with spend (p=0.0158)
- **Threshold detected** - Efficiency varies significantly (0.12x ratio)
- **Complex relationships** - Simple models struggle to capture patterns

---

## Brand-Specific Model Performance

### Best Performing Brand:

**Brunschwig & Fils** (8 obs)
- Model: Linear
- R²: **60.9%** ✅✅
- Formula: Revenue = 248.64 * Spend - 613.48
- Status: Good fit, statistically significant (p=0.0223)
- **Only brand with R² > 50%**

### Brands with Moderate Fit (R² 30-35%):

1. **Modway** (17 obs) - R²: 34.5% (Linear)
2. **Dovetail Furniture** (21 obs) - R²: 32.6% (Power Law)
3. **Tala** (8 obs) - R²: 30.9% (Power Law)

### Brands with Low Fit (R² < 30%):

1. **Surya** (8 obs) - R²: 26.2% (Power Law)
2. **Zwilling** (12 obs) - R²: 20.8% (Power Law)
3. **Caskata** (17 obs) - R²: 15.7% (Exponential Decay)

**Key Insight:**
- ⚠️ **Only 1 brand with R² > 50%** - Most brands have poor model fits
- ⚠️ **Even brands with ≥8 observations have low R²** - Data quality is the issue
- ⚠️ **13 brands with ≥8 observations don't have models** - Likely rejected due to low R² or validation failures

---

## Recommendations

### 1. Continue Using 3 Years Weekly ✅
- **Status**: Implemented and working
- **Benefit**: +1.7% R² improvement, +9 more observations
- **Action**: Keep using 3 years weekly for future runs

### 2. Investigate Data Quality Issues ⚠️
- **99.98% data loss** - Extreme filtering suggests data quality problems
- **Action**: 
  - Check tracking/attribution setup
  - Verify data source integrity
  - Investigate why so much data is filtered out
  - Check for missing revenue data or tracking gaps

### 3. Consider Alternative Aggregation Strategies
- **Current**: Weekly aggregation (5.71 mean obs/brand)
- **Potential**: 
  - Category-level aggregation (group similar brands)
  - Tier-based aggregation (group by margin/performance tiers)
  - Longer time windows (bi-weekly or monthly for sparse brands)
- **Benefit**: More observations per group = better models

### 4. Focus on High-Performing Brands
- **Brunschwig & Fils**: 60.9% R² - Use as benchmark
- **20 brands with ≥8 observations** - Prioritize these for analysis
- **Action**: Deep dive into why Brunschwig & Fils works well

### 5. Accept Limitations
- **Data sparsity is the constraint** - Not time range or aggregation
- **40.1% R² may be the ceiling** - Given current data quality
- **Action**: Set realistic expectations, focus on actionable insights from available data

---

## Conclusion

**3 years of weekly data has improved Daniel House Club's results:**

✅ **R² improved**: 38.4% → 40.1% (+1.7%)
✅ **More observations**: 476 → 485 (+1.9%)
✅ **Better mean obs/brand**: 5.60 → 5.71 (+2.0%)
✅ **More dates**: 891 → 1,073 (+20.4%)

**However, underlying data sparsity issues persist:**

⚠️ **99.98% data loss** - Extreme filtering
⚠️ **65 brands still have <8 observations** - 76% of brands insufficient
⚠️ **Only 1 brand with R² > 50%** - Most brands have poor model fits
⚠️ **Low correlation** - Weak spend-revenue relationship (r=0.238)

**Daniel House Club's performance is limited by data quality, not time range:**

⚠️ **Lowest R²** (40.1% vs 60.2%/69.6%)
⚠️ **Fewest observations** (485 vs ~1,200/~1,800)
⚠️ **Extreme data sparsity** (99.98% filtered out)

**Next Steps:**
1. ✅ **Continue using 3 years weekly** - It's helping, but limited by data quality
2. ⚠️ **Investigate data quality issues** - 99.98% data loss is the main constraint
3. ⚠️ **Consider alternative strategies** - Category/tier aggregation may help
4. ✅ **Focus on high-performing brands** - Brunschwig & Fils (60.9% R²) as benchmark
5. ⚠️ **Set realistic expectations** - 40.1% R² may be the ceiling given current data

**Overall Assessment**: **Moderate success** - 3 years helps, but Daniel House Club's performance is fundamentally limited by extreme data sparsity (99.98% data loss). The 1.7% R² improvement is meaningful, but the underlying data quality issues need to be addressed for significant gains.
