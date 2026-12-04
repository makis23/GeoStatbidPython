# Invalid Model Rejection Fix

## Issue Identified

**Problem:** The report shows that "Classic Home" brand was selected with:
- **AIC = -inf** (invalid)
- **R² = nan** (invalid)

This model should have been **REJECTED** but was selected as "best" because:
1. The validation function (`validate_model_quality`) doesn't check for `nan` or `inf` R² values
2. The model selection logic picks the lowest AIC, and `-inf < any_number` is True, so invalid models with AIC=-inf are selected

**Impact:**
- Invalid models are being used for ML-Optimized COS calculations
- This leads to incorrect recommendations
- The report incorrectly shows "✅ EXCELLENT R² (nan)" which is misleading

## Fixes Applied

### ✅ Fix 1: Added R² Validation Check
**Location:** `validate_model_quality()` function (line ~13058)

**Added:**
```python
# Check for invalid R² values (nan, inf, -inf)
if not np.isfinite(r2_float):
    if np.isnan(r2_float):
        return False, f"Invalid R² (NaN) - model calculation failed, insufficient for reliable predictions"
    elif np.isinf(r2_float):
        return False, f"Invalid R² (inf) - model calculation failed, insufficient for reliable predictions"
```

**Effect:**
- Models with `nan` or `inf` R² are now **REJECTED** during validation
- Prevents invalid models from being selected

### ✅ Fix 2: Added AIC Validation Check
**Location:** `test_all_models_for_case()` function (line ~12868)

**Added:**
```python
# First check for invalid AIC (nan, inf, -inf) - mark as invalid BEFORE validation
aic = model.get('aic', float('inf'))
if not np.isfinite(aic):
    is_valid = False
    if np.isnan(aic):
        rejection_reason = f"Invalid AIC (NaN) - model calculation failed"
    elif np.isinf(aic):
        rejection_reason = f"Invalid AIC (inf) - model calculation failed"
    else:
        rejection_reason = f"Invalid AIC ({aic}) - model calculation failed"
else:
    # Validate model (returns is_valid, rejection_reason)
    is_valid, rejection_reason = validate_model_quality(...)
```

**Effect:**
- Models with `nan`, `inf`, or `-inf` AIC are now **REJECTED** before selection
- Only models with **finite** AIC values are considered for selection

## Expected Behavior After Fix

### Before Fix:
- Classic Home: Selected with AIC=-inf, R²=nan ✅ (WRONG - should be rejected)
- Report shows: "✅ EXCELLENT R² (nan)" (MISLEADING)

### After Fix:
- Classic Home: **REJECTED** - "Invalid AIC (inf) - model calculation failed" ❌
- Report will show: "⚠️ All models for Classic Home failed validation - no valid model available"
- **Global fallback model** will be used instead (more reliable)

## Verification

To verify the fix is working:
1. Re-run the analysis for Daniel House Club
2. Check logs for: `"⚠️ All models for Classic Home failed validation"`
3. Check report for: Classic Home should NOT appear in brand-specific models
4. Check that Classic Home uses global fallback model instead

## Root Cause

**Why AIC=-inf and R²=nan occur:**
- **AIC = -inf**: Happens when `np.log(np.var(...))` produces `-inf` (variance = 0 or very small)
- **R² = nan**: Happens when denominator is 0 in R² calculation: `1 - SS_res / SS_tot` where SS_tot = 0

**When this happens:**
- Very small datasets (n=9 for Classic Home)
- No variance in revenue (all values the same)
- Numerical errors in model fitting

**Solution:**
- Reject models with invalid statistics immediately
- Use global fallback model instead (more reliable for small datasets)

## Impact on Other Brands

This fix will affect **all brands** where models have invalid statistics:
- Any brand with AIC=-inf, AIC=inf, AIC=nan → **REJECTED**
- Any brand with R²=nan, R²=inf → **REJECTED**
- These brands will now use **global fallback model** instead (more reliable)

**Expected Result:**
- Fewer brand-specific models (only truly valid ones)
- More reliable predictions (invalid models no longer selected)
- Clearer reporting (no more misleading "EXCELLENT R² (nan)")
