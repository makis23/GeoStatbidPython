# COS Analysis Results Evaluation
**Generated: 2026-01-10**

## Executive Summary

This evaluation analyzes the statistical model selection results from the COS Overspend/Underspend Analyzer for **Daniel House Club** (38 brands) and **Simply Seattle** (37 brands). The analysis reveals several **critical quality issues** that affect the reliability of "Money Left on Table" calculations.

---

## 🚨 CRITICAL ISSUES IDENTIFIED

### 1. **Very Low R² Models Being Selected**
**Problem**: Models with extremely low explanatory power are being selected when all other models are rejected.

**Examples**:
- **Classic Home** (Daniel House Club): R² = 0.0600 (6.0% variance explained) - POWER_LAW model selected
  - This means the model explains only 6% of revenue variance - essentially useless for predictions
- **Amber Lewis x Four Hands**: R² = 0.1483 (14.8% variance explained) - QUADRATIC selected
- **Caracole**: R² = 0.1449 (14.5% variance explained) - QUADRATIC selected
- **Modway**: R² = 0.1236 (12.4% variance explained) - QUADRATIC selected
- **Rove Concepts**: R² = 0.1396 (14.0% variance explained) - QUADRATIC selected

**Impact**: These models are technically "valid" (R² > 0.05 threshold) but have **very poor predictive power**. Predictions based on these models are unreliable.

**Recommendation**: 
- **Raise minimum R² threshold to 0.15 (15%)** for practical use, or
- **Mark models with R² < 0.20 as "Unreliable"** and flag them in reports
- Consider rejecting models with R² < 0.10 even if they pass other checks

---

### 2. **Overfitting with Small Sample Sizes**
**Problem**: Many brands have only **3-5 observations**, yet models show perfect fits (R² = 1.0000).

**Examples**:
- **Ann Gish**: 3 observations, R² = 1.0000 (perfect fit) - QUADRATIC model
  - A quadratic model with 3 observations can ALWAYS achieve perfect fit - this is overfitting, not real predictive power
- **Cooper Classics**: 3 observations, R² = 1.0000
- **Costa Nova**: 3 observations, R² = 1.0000
- **Cyan Design**: 3 observations, R² = 1.0000
- **D.V. Kap**: 3 observations, R² = 1.0000
- **Euro Style**: 3 observations, R² = 1.0000
- **Hati Home**: 4 observations, R² = 1.0000
- And many more...

**Statistical Reality**: 
- With **3 data points**, a quadratic model (3 parameters) can perfectly fit any data - this is mathematical fact, not real pattern
- These models will **not generalize** to new data
- Perfect R² with small n is a **red flag**, not a success

**Impact**: Models appear "excellent" but are completely unreliable for predictions.

**Recommendation**:
- **Reject or flag models with n < 5**, especially if R² > 0.95
- **Require minimum n = 6-8** for quadratic models (need at least 2-3x more observations than parameters)
- **Add warning**: "⚠️ Small sample size (n < 8): Model may overfit and not generalize"

---

### 3. **Models Selected Despite Borderline Quality**
**Problem**: Models pass validation thresholds but are still of questionable quality.

**Examples**:
- **Feizy** (20 observations): Linear model rejected for p = 0.0766 (just above 0.05 threshold)
  - This is borderline - in many fields, p < 0.10 would be considered "marginally significant"
  - The selected quadratic model has R² = 0.2780 (27.8%), which is still relatively low

**Impact**: Potentially useful models are rejected due to strict thresholds, while marginally useful models are selected.

**Recommendation**:
- Consider **graded reliability** system:
  - **Reliable**: R² > 0.30, p < 0.05, n ≥ 8
  - **Moderate**: R² > 0.15, p < 0.10, n ≥ 5
  - **Unreliable**: R² < 0.15 OR p > 0.10 OR n < 5

---

### 4. **All Models Rejected Scenario**
**Problem**: Some brands have ALL models rejected for valid reasons, but the system still selects one as "best" from valid ones.

**Example - Amber Lewis x Four Hands**:
- Power law: REJECTED (negative exponent)
- Logarithmic: REJECTED (negative coefficient) 
- Linear: REJECTED (negative slope)
- **Quadratic: SELECTED** (R² = 0.1483, barely passes threshold)

**Issue**: The selected model is the "least bad" option, but still has poor predictive power (R² = 14.8%).

**Recommendation**:
- **Flag brands where all models have R² < 0.20** as "Insufficient Data Quality"
- **Recommend data collection** before making spend recommendations
- **Consider using global fallback model** instead of unreliable brand-specific models

---

### 5. **Inconsistent Statistical Significance Checking**
**Problem**: Statistical significance (p-value) checking is only applied to linear and logarithmic models, not to quadratic or power law models.

**Examples**:
- **Classic Home**: Power law selected with R² = 0.0600, but no p-value check
  - If this had a p-value, it would likely be > 0.05 (not significant)
- Many quadratic models selected without p-value validation

**Impact**: Models may pass R² threshold but fail statistical significance, leading to unreliable predictions.

**Recommendation**:
- **Calculate p-values for ALL model types** (requires more complex statistical tests for non-linear models)
- **Or**: Require higher R² thresholds for models without p-value validation (e.g., R² > 0.25)

---

### 6. **Negative Coefficients in Quadratic Models**
**Problem**: Some selected quadratic models have negative coefficients that suggest revenue decreases with spend in certain ranges.

**Examples**:
- **Amber Lewis x Four Hands**: `Revenue = 0.521703 * Spend² + -91.2664 * Spend + 2898.85`
  - The linear coefficient is **negative (-91.27)**, meaning at low spend levels, revenue actually DECREASES as spend increases
  - This violates business logic: revenue should never decrease with increased advertising spend
- **Brunschwig & Fils**: `Revenue = -33.032168 * Spend² + 583.4772 * Spend + -1165.26`
  - Quadratic coefficient is **negative (-33.03)**, suggesting diminishing returns at high spend (OK)
  - But this also creates a maximum point where further spend would decrease revenue
- **Caracole**: `Revenue = -3.690666 * Spend² + 92.2661 * Spend + 292.28`

**Impact**: Models may predict that increasing spend DECREASES revenue, which is nonsensical.

**Recommendation**:
- **Validate quadratic models** to ensure they're monotonically increasing in the relevant spend range
- **Reject quadratic models** where revenue would decrease for any reasonable spend level
- **Check**: Ensure `d(Revenue)/d(Spend) > 0` for all spend values in observed range

---

## 📊 QUALITY DISTRIBUTION ANALYSIS

### Daniel House Club (38 brands):

**R² Distribution**:
- **Excellent** (R² > 0.70): ~8 brands (21%)
- **Good** (R² 0.40-0.70): ~10 brands (26%)
- **Poor** (R² 0.15-0.40): ~12 brands (32%)
- **Very Poor** (R² < 0.15): ~8 brands (21%)

**Sample Size Distribution**:
- **Insufficient** (n < 5): ~18 brands (47%) ⚠️
- **Small** (n 5-10): ~12 brands (32%)
- **Adequate** (n > 10): ~8 brands (21%)

**Overall Assessment**: **Only ~40% of brands have reliable models** (R² > 0.40 AND n ≥ 8).

### Simply Seattle (37 brands):

**R² Distribution**:
- **Excellent** (R² > 0.70): ~12 brands (32%)
- **Good** (R² 0.40-0.70): ~10 brands (27%)
- **Poor** (R² 0.15-0.40): ~10 brands (27%)
- **Very Poor** (R² < 0.15): ~5 brands (14%)

**Sample Size Distribution**:
- **Insufficient** (n < 5): ~15 brands (41%) ⚠️
- **Small** (n 5-10): ~12 brands (32%)
- **Adequate** (n > 10): ~10 brands (27%)

**Overall Assessment**: **Only ~50% of brands have reliable models** (R² > 0.40 AND n ≥ 8).

---

## 🎯 RECOMMENDED IMPROVEMENTS

### Immediate Actions:

1. **Add Model Reliability Scoring**
   - Create a "Reliability Score" (0-100) based on R², p-value, and sample size
   - Flag models with score < 60 as "Unreliable"
   - Don't use unreliable models for "Money Left on Table" calculations

2. **Stricter Validation Rules**
   - Raise minimum R² from 0.05 to **0.15** (15%)
   - Require minimum **n = 8** for brand-specific models (reject if n < 8)
   - For n < 8, use **global fallback model** instead

3. **Quadratic Model Validation**
   - Check that quadratic models are monotonically increasing in observed spend range
   - Reject models where `d(Revenue)/d(Spend) < 0` for any reasonable spend value

4. **Enhanced Reporting**
   - Add "Reliability Status" column: Reliable / Moderate / Unreliable
   - Show warning flags: ⚠️ Small Sample, ⚠️ Low R², ⚠️ Borderline Significance
   - In "Money Left on Table" calculations, show confidence intervals or reliability warnings

5. **Statistical Significance for All Models**
   - Calculate p-values for quadratic and power law models (using likelihood ratio tests or bootstrap)
   - Or require higher R² thresholds (e.g., R² > 0.25) for models without p-value validation

### Long-term Improvements:

1. **Data Quality Requirements**
   - Recommend minimum **18 months of data** (not just 6-12) for reliable modeling
   - Recommend **at least 10-12 observations** per brand for individual modeling
   - Suggest aggregation strategies for brands with insufficient data

2. **Model Selection Refinement**
   - Consider **cross-validation** instead of just AIC (for models with n ≥ 10)
   - Add **out-of-sample testing** for models with sufficient data
   - Consider **ensemble methods** when multiple models have similar quality

3. **Business Logic Validation**
   - Add constraints to model fitting: ensure revenue always increases with spend (up to reasonable limits)
   - Validate models against domain knowledge (e.g., "revenue shouldn't decrease with spend")
   - Add sanity checks: ensure predicted revenue at target spend is reasonable

---

## 📋 SPECIFIC BRANDS TO REVIEW

### Daniel House Club - Unreliable Models:

1. **Classic Home**: R² = 0.0600 (6%), n = 9 → **REJECT or use global fallback**
2. **Amber Lewis x Four Hands**: R² = 0.1483 (14.8%), n = 6, negative linear coefficient → **REVIEW**
3. **Caracole**: R² = 0.1449 (14.5%), n = 4 → **REJECT (n too small)**
4. **Modway**: R² = 0.1236 (12.4%), n = 10 → **FLAG as unreliable**
5. **Rove Concepts**: R² = 0.1396 (14.0%), n = 10 → **FLAG as unreliable**
6. **Powered by People**: R² = 0.0840 (8.4%), n = 7 → **REJECT (R² too low)**
7. **International Shades**: R² = 0.2572 (25.7%), n = 4, p = 0.4929 (not significant) → **REJECT (n too small)**

### Simply Seattle - Unreliable Models:

1. **Jack & Sage**: n = 3, R² = 1.0000 → **OVERFITTED - REJECT**
2. **College Traditions**: n = 3, R² = 1.0000 → **OVERFITTED - REJECT**
3. **Legacy**: n = 3, R² = 1.0000 → **OVERFITTED - REJECT**
4. **Old Wood Signs**: n = 3, R² = 1.0000 → **OVERFITTED - REJECT**
5. **Pro Standard**: n = 3, R² = 1.0000 → **OVERFITTED - REJECT**
6. **Outerstuff**: R² = 0.5437 (54.4%), but borderline significance → **REVIEW**

---

## 🎓 STATISTICAL NOTES

### Why Perfect R² with Small n is a Problem:

- **3 observations** = 3 data points
- **Quadratic model** = 3 parameters (a, b, c)
- With **n = p** (number of parameters), the model can ALWAYS achieve perfect fit
- This is **interpolation**, not **extrapolation** - it tells us nothing about predictions
- In statistics, you need **n >> p** (many more observations than parameters) for reliable models

### Minimum Sample Sizes Recommended:

- **Linear model** (2 parameters): Minimum n = 6, Recommended n = 10+
- **Quadratic model** (3 parameters): Minimum n = 9, Recommended n = 15+
- **Power law** (2 parameters): Minimum n = 6, Recommended n = 10+
- **Logarithmic** (2 parameters): Minimum n = 6, Recommended n = 10+

---

## ✅ CONCLUSION

**Current State**: The validation logic is **technically correct** (rejects negative coefficients, very low R², etc.) but **not strict enough** for practical use. Approximately **40-50% of brands have unreliable models** that should not be used for "Money Left on Table" calculations.

**Key Issues**:
1. Models with R² < 0.15 are being used despite poor predictive power
2. Small sample sizes (n < 5) leading to overfitting
3. Perfect R² values with 3 observations are red flags, not successes
4. Quadratic models with negative coefficients may predict revenue decreases

**Priority Actions**:
1. **Immediately**: Flag or reject models with R² < 0.15
2. **Immediately**: Reject brand-specific models with n < 8, use global fallback instead
3. **Short-term**: Add reliability scoring and enhanced reporting
4. **Long-term**: Improve data collection requirements and model validation

**Impact on Business**: Currently, ~40-50% of "Money Left on Table" calculations are based on unreliable models. This could lead to:
- **Overly optimistic projections** (especially with overfitted models)
- **Poor recommendations** that waste client budgets
- **Loss of credibility** when predictions don't materialize

---

**Recommendation**: **Implement stricter validation rules before using these results for client recommendations.**
