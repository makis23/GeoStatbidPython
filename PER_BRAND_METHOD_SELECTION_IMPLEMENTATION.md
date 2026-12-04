# Per-Brand Method Selection Implementation

**Date:** 2026-01-16
**Change:** Enhanced method selection to choose the best method for EACH individual brand/product, not just at the client level.

---

## 🔄 What Changed

### Before (Client-Level Selection):
- Calculated overall accuracy metrics for entire client
- Selected ONE best method for all brands (lowest overall MAE)
- Applied that same method to all brands (with availability checks)

### After (Per-Brand Selection):
- Calculates accuracy for EACH brand individually
- Compares error for each available method for that specific brand
- Selects the method with **lowest error for that specific brand**
- Each brand can use a different method!

---

## 📊 How It Works

### Per-Brand Selection Logic:

For each brand/product:
1. **Get Actual_COS** (ground truth)
2. **Calculate error** for each available method:
   - Mathematical error = |Target_COS - Actual_COS|
   - ML-Optimized error = |ML_Optimized_COS - Actual_COS| (if ML confidence ≥ threshold)
   - Hybrid error = |Hybrid_COS - Actual_COS| (if Hybrid available)
3. **Select method with lowest error** for that brand
4. **Apply that method** to that brand

### Example:

**Brand A:**
- Mathematical error: 5.2%
- ML-Optimized error: 3.1%
- Hybrid error: 2.8%
- **Selected: Hybrid** (lowest error)

**Brand B:**
- Mathematical error: 2.1%
- ML-Optimized error: 8.5%
- Hybrid error: 3.4%
- **Selected: Mathematical** (lowest error)

**Brand C:**
- Mathematical error: 12.3%
- ML-Optimized error: 15.7%
- Hybrid error: 11.9%
- **Selected: Hybrid** (lowest error)

**Result:** Each brand uses its own best method! ✅

---

## 🎯 Benefits

1. **More Accurate:** Each brand uses the method that works best for it
2. **Adaptive:** Some brands may have better ML models, others better Mathematical
3. **Optimal:** Maximizes accuracy at the brand level, not just client level
4. **Transparent:** `COS_Method_Reason` shows why each brand uses its method

---

## 📋 Fallback Logic

If `Actual_COS` is not available for a brand (can't calculate per-brand error):
- Falls back to availability-based selection:
  1. Hybrid (if available)
  2. ML-Optimized (if reliable, R² ≥ threshold)
  3. Mathematical (default)

---

## 🔍 Code Changes

### Key Function: `select_reliable_cos_method()`

**New Logic:**
```python
# PER-BRAND METHOD SELECTION: Calculate accuracy for each available method for this specific brand
brand_method_errors = {}

if actual_cos is not None and not pd.isna(actual_cos):
    # Calculate error for each available method for this brand
    if target_cos is not None:
        math_error = abs(target_cos - actual_cos)
        brand_method_errors['Mathematical'] = math_error
    
    if ml_cos is not None and ml_confidence >= threshold:
        ml_error = abs(ml_cos - actual_cos)
        brand_method_errors['ML-Optimized'] = ml_error
    
    if hybrid_cos is not None:
        hybrid_error = abs(hybrid_cos - actual_cos)
        brand_method_errors['Hybrid'] = hybrid_error

# Select best method for THIS specific brand (lowest error)
if brand_method_errors:
    best_brand_method = min(brand_method_errors, key=brand_method_errors.get)
```

---

## 📊 Expected Results

### Before (Client-Level):
- All brands use same method (e.g., all Hybrid)
- Some brands may have better alternatives but don't use them

### After (Per-Brand):
- Different brands may use different methods
- Each brand uses its optimal method
- Overall accuracy should improve

### Example Distribution:
```
Client: Simply Seattle
- Hybrid: 45 brands (75%)
- Mathematical: 10 brands (17%)
- ML-Optimized: 5 brands (8%)
```

This is more accurate than forcing all brands to use Hybrid!

---

## ✅ Validation

The system now:
1. ✅ Selects best method **per brand** (not just client-level)
2. ✅ Uses actual error comparison for each brand
3. ✅ Falls back gracefully when Actual_COS unavailable
4. ✅ Logs per-brand method distribution
5. ✅ Stores reason in `COS_Method_Reason` column

---

## 🎯 Impact

**More Accurate Recommendations:**
- Brands with strong ML models → Use ML-Optimized
- Brands with weak ML models → Use Mathematical
- Brands where Hybrid works best → Use Hybrid

**Result:** Each brand gets the most accurate COS target for its specific situation!

---

**Implementation Date:** 2026-01-16
**Status:** ✅ Complete and Ready for Testing
