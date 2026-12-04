# Validation Improvements Summary
**Date: 2026-01-10**
**Status: ✅ COMPLETED**

## Overview

Implemented stricter validation rules for statistical models in the COS Overspend/Underspend Analyzer based on results evaluation. These improvements ensure that only reliable models are used for "Money Left on Table" calculations.

---

## ✅ Changes Implemented

### 1. **Updated `validate_model_quality()` Function** (Lines ~5655-5820)

#### Key Improvements:
- **Raised R² threshold from 0.05 to 0.15**: Models must explain at least 15% of variance (was 5%)
- **Added sample size check for brand-specific models**: Require minimum n = 8 (was 3)
- **Reject overfitting**: Models with n < 5 and R² > 0.95 are now REJECTED (was just warning)
- **Added quadratic monotonicity check**: Ensures quadratic models predict revenue increases with spend in observed range
- **New parameter `is_brand_specific`**: Brand-specific models have stricter requirements (n >= 8), global models are more lenient
- **New parameter `spend_range`**: Required for quadratic monotonicity checking

#### Validation Rules:
1. ✅ Reject models with n < 8 for brand-specific models
2. ✅ Reject overfitting (n < 5 with R² > 0.95)
3. ✅ Reject negative coefficients/slopes/exponents
4. ✅ Reject R² < 0.15 (raised from 0.05)
5. ✅ Reject statistically insignificant models (p > 0.05 for n ≥ 5)
6. ✅ Reject quadratic models with revenue decreases in observed range
7. ✅ Reject unrealistic coefficients (extreme values)

---

### 2. **Added Reliability Scoring Functions** (New functions before `validate_model_quality`)

#### `calculate_model_reliability_score()`:
- Calculates 0-100 reliability score based on:
  - **R² score (0-50 points)**: Linear scaling from 0.15 (0 points) to 1.0 (50 points)
  - **Statistical significance (0-30 points)**: p < 0.05 = 30, p < 0.10 = 20, p >= 0.10 = 0
  - **Sample size (0-20 points)**: n >= 20 = 20, n >= 15 = 18, n >= 10 = 15, n >= 8 = 10, n < 8 = 0

#### `get_reliability_status()`:
- Returns status based on score:
  - **Reliable**: score >= 75
  - **Moderate**: score >= 60
  - **Unreliable**: score < 60

---

### 3. **Updated `test_all_models_for_case()` Function** (Lines ~5477-5653)

#### Key Changes:
- **Reject cases with n < 8 upfront**: Brand-specific models require minimum 8 observations
- **Calculate spend_range**: Pass to `validate_model_quality` for quadratic monotonicity checks
- **Calculate reliability scores**: Added to all valid models
- **Set `is_brand_specific=True`**: Brand-specific models have stricter requirements
- **Enhanced logging**: Shows reliability status for selected models

#### Impact:
- Brands with n < 8 will use global fallback instead of unreliable brand-specific models
- Only models that pass all validation checks proceed to AIC-based selection
- Reliability scores help identify model quality before using for calculations

---

### 4. **Updated `discover_spend_revenue_relationship_per_case()` Function** (Lines ~5374-5474)

#### Key Changes:
- **Raised minimum observations from 3 to 8**: Only brands with n >= 8 get brand-specific models
- **Enhanced global model validation**: Pass `is_brand_specific=False` for global models (less strict)
- **Calculate spend_range for global models**: Required for quadratic monotonicity checking
- **Add reliability scores to global models**: Same scoring as brand-specific models
- **Enhanced logging**: Shows which brands are skipped and why

#### Impact:
- More brands will use global fallback models (but global models are still validated)
- Global models have less strict requirements (n >= 10 vs n >= 8 for brand-specific)
- Better tracking of which models are used and their reliability

---

### 5. **Updated `discover_spend_revenue_relationship()` Function** (Lines ~6035-6194)

#### Key Changes:
- **Validate all models before selection**: Only valid models proceed to AIC selection
- **Pass `is_brand_specific=False`**: Global models have less strict requirements
- **Calculate spend_range**: For quadratic monotonicity checking
- **Add reliability scores**: Calculate and store for selected global model
- **Enhanced logging**: Shows reliability status

#### Impact:
- Global models are now validated with same quality checks (but less strict sample size)
- Reliability scores help assess global model quality
- Invalid global models are rejected (fallback to squared relationship used)

---

### 6. **Updated Money Calculation Section** (Lines ~3200-3400)

#### Key Changes:
- **Added `Model_Reliability_Status` column**: Shows reliability status for each underspender
- **Enhanced `Calculation_Reliability` logic**: Combines model reliability with data quality checks
- **Model reliability checking**: Checks reliability status from model before using for calculations
- **Combined reliability flags**: Unreliable models OR unreliable calculations = Unreliable overall
- **Enhanced `Reliability_Diagnostic`**: Includes model reliability issues in diagnostic messages

#### Impact:
- Users can now see which "Money Left on Table" calculations are based on unreliable models
- Unreliable model predictions are clearly flagged
- Diagnostic messages explain why calculations are unreliable (model issues OR data quality issues)

---

## 📊 Expected Impact

### Before (Issues Identified):
- ~40-50% of brands had unreliable models (R² < 0.15, n < 8)
- Models with R² = 1.0 with n = 3 (overfitting) were accepted
- Models with R² < 0.15 were used for predictions
- No reliability scoring or flags

### After (With Improvements):
- **Brand-specific models require n >= 8**: Only reliable brand-specific models are used
- **R² >= 0.15 required**: Only models with meaningful predictive power are accepted
- **Overfitting rejected**: Models with perfect fit and small n are rejected
- **Quadratic monotonicity**: Ensures models predict revenue increases with spend
- **Reliability scoring**: Models are scored and flagged as Reliable/Moderate/Unreliable
- **Clear flags in results**: Users can see which calculations are unreliable

### Expected Results:
- **Fewer brand-specific models**: More brands will use global fallback (but global models are validated)
- **Higher quality predictions**: Only reliable models are used for "Money Left on Table" calculations
- **Better transparency**: Reliability status is clearly shown in results
- **Reduced false positives**: Unreliable predictions are flagged, preventing bad recommendations

---

## 🔧 Technical Details

### Function Signatures Changed:

```python
# OLD:
def validate_model_quality(model: Dict[str, Any], case_name: str = "case", n_obs: int = None) -> Tuple[bool, str]

# NEW:
def validate_model_quality(
    model: Dict[str, Any], 
    case_name: str = "case", 
    n_obs: int = None,
    is_brand_specific: bool = True,
    spend_range: Tuple[float, float] = None
) -> Tuple[bool, str]
```

### New Functions Added:

```python
def calculate_model_reliability_score(model: Dict[str, Any], n_obs: int) -> float
def get_reliability_status(score: float) -> str
```

### New Columns in Results:

- `Model_Reliability_Status`: Reliable / Moderate / Unreliable / Moderate (Fallback)
- `Calculation_Reliability`: Reliable / Moderate / Unreliable (now includes model reliability)
- `Reliability_Diagnostic`: Enhanced with model reliability issues

---

## 📋 Validation Rules Summary

### Brand-Specific Models (Stricter):
- ✅ Minimum n = 8 observations
- ✅ Minimum R² = 0.15 (15% variance explained)
- ✅ Reject overfitting (n < 5 with R² > 0.95)
- ✅ Reject negative coefficients/slopes/exponents
- ✅ Reject statistically insignificant (p > 0.05 for n ≥ 5)
- ✅ Reject quadratic models with revenue decreases in observed range

### Global Models (Less Strict):
- ✅ Minimum n = 10 observations (existing requirement)
- ✅ Minimum R² = 0.15 (same as brand-specific)
- ✅ Reject overfitting (n < 5 with R² > 0.95)
- ✅ Reject negative coefficients/slopes/exponents
- ✅ Reject statistically insignificant (p > 0.05 for n ≥ 5)
- ✅ Reject quadratic models with revenue decreases in observed range

### All Models:
- ✅ Reject unrealistic coefficients (extreme values)
- ✅ Calculate reliability score (0-100)
- ✅ Assign reliability status (Reliable / Moderate / Unreliable)

---

## 🎯 Next Steps (Optional Future Improvements)

1. **Add cross-validation for models with n >= 10**: Test models on held-out data
2. **Add confidence intervals**: Show prediction uncertainty for "Money Left on Table"
3. **Add ensemble methods**: When multiple models have similar quality, combine them
4. **Add data quality recommendations**: Suggest minimum data collection periods
5. **Add model diagnostics plot**: Visualize model fit quality

---

## ✅ Testing Recommendations

Before using in production, test with:
1. **Daniel House Club** data: Should see fewer brand-specific models (many n < 8)
2. **Simply Seattle** data: Should see fewer brand-specific models (many n < 8)
3. **Brands with n = 3-7**: Should use global fallback, not brand-specific models
4. **Brands with n >= 8 but R² < 0.15**: Should be rejected
5. **Brands with overfitting (n = 3, R² = 1.0)**: Should be rejected
6. **Quadratic models with negative coefficients**: Should be rejected

---

## 📝 Notes

- **Backward compatibility**: All existing code that calls `validate_model_quality` without new parameters will still work (defaults are set)
- **Global models**: Have less strict requirements (n >= 10 vs n >= 8) but still validated
- **Fallback behavior**: If all models fail validation, system falls back to squared relationship (existing behavior)
- **Reliability scores**: Calculated for all valid models, stored in model dictionaries for reporting

---

**Status**: ✅ All improvements implemented and ready for testing.
