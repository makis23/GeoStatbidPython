# R² Improvement Plan - GroveMade Analysis

## Why R² Dropped from 70% to 53.4%?

### Root Cause: Data Leakage Removal (CORRECT ACTION)

The **70% R² yesterday was artificially inflated** due to **data leakage** - we were using variables that directly or indirectly calculate `Actual_COS`:

**Variables Removed (Data Leakage):**
- `ROAS` → COS = 1/ROAS (perfect prediction!)
- `Actual_Spend` → Part of COS calculation (COS = Spend/Revenue)
- `Actual_Revenue` → Part of COS calculation (COS = Spend/Revenue)
- `Log_Spend`, `Log_Revenue` → Log transforms of leakage variables
- `CAC` + `AOV` → Can reconstruct COS = CAC/AOV
- `Target_COS`, `Ideal_COS` → These are the "answers" we're trying to predict!

**Result:** The 53.4% R² is **honest and realistic** - it represents the true predictive power of legitimate features.

### Why This is Better

- **Honest Model:** 53.4% R² reflects real predictive power, not cheating
- **Generalizable:** Model will work on new data (70% model would fail)
- **Actionable:** Features that actually drive COS, not just calculate it

---

## New Feature Engineering (Applied Today)

### 1. Polynomial Features (Squared Terms)
- `Impressions_Squared` - Captures non-linear impression effects
- `Clicks_Squared` - Captures non-linear click effects
- `Conversion_Rate_Squared` - Captures non-linear conversion effects
- `Quality_Score_Squared` - Captures non-linear quality effects

### 2. Additional Log Transforms
- `Log_Impressions` - Handles skewed impression distributions
- `Log_Clicks` - Handles skewed click distributions

### 3. Square Root Transforms
- `Impressions_Sqrt` - Alternative transformation for skewed data
- `Clicks_Sqrt` - Alternative transformation for skewed data

### 4. Additional Interaction Terms
- `CTR_ConvRate_Interaction` - CTR × Conversion Rate
- `Impressions_Clicks_Interaction` - Impressions × Clicks
- `Margin_PriceTier_Interaction` - Margin × Price Tier

### 5. Manual Ratio Calculations
- `CTR_Manual` - Calculated from Clicks/Impressions (verification)
- `ConvRate_Manual` - Calculated from Conversions/Clicks (verification)

### 6. Efficiency Ratios
- `Efficiency_Ratio` - Clicks/Impressions (efficiency metric)

### 7. Volume Tier Indicators
- `Impression_Volume_Tier` - Low/Medium/High impression volume
- `Click_Volume_Tier` - Low/Medium/High click volume

**Total New Features Added:** ~15-20 additional features

---

## Expected R² Improvements

### Baseline (Current): 53.4%
- Using: Core features + basic interactions
- No polynomial features
- Limited transformations

### With New Features (Expected): 60-70%
- **Polynomial features:** +3-5% R² (captures non-linear relationships)
- **Additional interactions:** +2-4% R² (captures feature interactions)
- **Volume tiers:** +1-2% R² (captures volume effects)
- **Log/sqrt transforms:** +1-3% R² (handles skewed distributions)

### Target: 70-80% R²
- **Current:** 53.4%
- **With new features:** Expected 60-70%
- **Gap to target:** 10-20% additional improvement needed

---

## Next Steps to Reach 70-80% Target

### Phase 1: Test New Features (Today)
1. ✅ Added advanced feature transformations
2. ⏳ Run analysis to see R² improvement
3. ⏳ Compare before/after R²

### Phase 2: Additional Improvements (If Needed)
1. **Hierarchical Models:** Brand-specific COS drivers (if sufficient data)
2. **Ensemble Methods:** Combine multiple models (Random Forest + Gradient Boosting + Linear)
3. **Time-Series Features:** Add more lagged features (t-3, t-4, etc.)
4. **Category Interactions:** Category × Feature interactions
5. **External Data:** Weather, holidays, economic indicators (if available)

### Phase 3: Model Refinement
1. **Hyperparameter Tuning:** Optimize regularization parameters
2. **Feature Selection:** Use more sophisticated selection (e.g., SHAP values)
3. **Cross-Validation:** Use nested CV for feature selection

---

## Key Takeaway

**The 70% R² yesterday was WRONG (data leakage).**
**The 53.4% R² today is CORRECT (honest model).**
**With new features, we expect 60-70% R² (legitimate improvement).**

This is the right approach - build honest, generalizable models that will work on new data!
