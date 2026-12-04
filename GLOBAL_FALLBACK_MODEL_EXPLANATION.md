# Global Fallback Model - Explanation

## What is the Global Fallback Model?

The **Global Fallback Model** is a **spend-revenue relationship model** that is:
1. **Trained on ALL data** (all brands/categories combined)
2. **Used as a fallback** when a brand/category has insufficient data for a brand-specific model

## When is it Used?

### Brand-Specific Models (Preferred)
- **Requirement**: ≥8 observations per brand
- **Advantage**: Captures brand-specific patterns
- **Example**: A brand with 20 observations gets its own model

### Global Fallback Model (Used When)
- **Condition**: Brand has <8 observations
- **Reason**: Not enough data to reliably fit a brand-specific model
- **Example**: A brand with only 3 observations uses the global model

## How is it Created?

The global fallback model is created by:

1. **Collecting ALL valid data** from all brands/categories
   - Only includes rows where `spend > 0 AND revenue > 0`
   - Aggregates across all brands and dates

2. **Testing all 7 model types** on this combined dataset:
   - Linear: Revenue = a * Spend + b
   - Quadratic: Revenue = a * Spend² + b * Spend + c
   - Logarithmic: Revenue = a * ln(Spend) + b
   - Power Law: Revenue = a * Spend^b
   - Exponential Decay: Revenue = a * (1 - exp(-b * Spend))
   - Hill Function: Revenue = (Vmax * Spend) / (Km + Spend)
   - Sigmoid: Revenue = a / (1 + exp(-b * (Spend - c)))

3. **Selecting the best model** based on:
   - **AIC (Akaike Information Criterion)**: Lower is better (penalizes complexity)
   - **R² (Coefficient of Determination)**: Higher is better (explained variance)
   - **p-value**: Statistical significance (p < 0.05 is significant)

4. **Storing the model** for use when brand-specific models aren't available

## Example: Daniel House Club

Based on the statistical methods report:

### Brand-Specific Models
- **Found 3 brands** with sufficient data (≥8 observations):
  - Caskata: 16 observations → Power Law model
  - Rove Concepts: 17 observations → Power Law model
  - Staub: 8 observations → Hill Function model

### Global Fallback Model
- **Used for 79 brands** with <8 observations
- **Trained on all 527 observations** from all brands
- **Model type**: Selected based on AIC (best fit across all data)
- **Formula**: e.g., `Revenue = (820520.65 * Spend) / (186882.59 + Spend)` (Hill Function)

## Why is it Needed?

### Problem: Data Scarcity
- Not all brands have enough historical data for brand-specific models
- Some brands have only 1-7 observations (not enough for reliable modeling)
- Need a way to make predictions even for brands with sparse data

### Solution: Global Model
- Uses **all available data** to learn general patterns
- Assumes **similar behavior** across brands (approximation)
- Provides **predictions** even when brand-specific data is insufficient

## How is it Applied?

When calculating "Money Left on Table" or "Excess Spend":

1. **Check if brand has specific model**:
   - If brand has ≥8 observations → Use brand-specific model
   - If brand has <8 observations → Use global fallback model

2. **Use the model** to predict revenue at target COS:
   - Input: Target COS, Current Spend
   - Output: Expected Revenue at Target COS
   - Formula: Depends on model type (Linear, Power Law, Hill Function, etc.)

3. **Calculate opportunity**:
   - Money Left on Table = Expected Revenue - Actual Revenue
   - Excess Spend = Actual Spend - Spend at Target COS

## Limitations

### 1. Less Accurate
- **Global model assumes all brands behave similarly**
- **Brand-specific models** are more accurate (capture brand-specific patterns)
- **Trade-off**: Better than no model, but less accurate than brand-specific

### 2. Less Reliable
- **Lower R²**: Global model has lower R² than brand-specific models
- **More noise**: Combining all brands introduces more variability
- **Less precise**: Predictions are less precise for individual brands

### 3. Assumption Violation
- **Assumes similarity**: All brands are assumed to have similar spend-revenue relationships
- **Reality**: Different brands may have very different patterns
- **Impact**: Predictions may be inaccurate for brands that deviate from the average

## Example: Daniel House Club vs GroveMade

### Daniel House Club
- **527 observations** across 82 brands
- **3 brands** have ≥8 observations (use brand-specific models)
- **79 brands** have <8 observations (use global fallback model)
- **Mean observations per brand**: 6.43 (very low)
- **Result**: Most brands use the global fallback model

### GroveMade
- **2,171 observations** across 79 brands
- **More brands** have ≥8 observations (use brand-specific models)
- **Mean observations per brand**: 27.5 (much higher)
- **Result**: More brands can use brand-specific models

## Code Reference

In the code (`COS_OVERSEND_UNDERSPEND_ANALYZER.py`):

```python
# Line 6889-6892: Check if brand has enough data
if len(case_data) < 8:
    logger.debug(f"  ⏭️  Skipping {case_name}: Insufficient data (n={len(case_data)} < 8) - will use global fallback")
    continue

# Line 6928-6969: Create global fallback model
global_result = discover_spend_revenue_relationship(valid_data)
if global_result and isinstance(global_result, dict):
    global_model = global_result['best_model']
    case_models['_global'] = global_model
    logger.info(f"  ✅ Global model available for cases with insufficient data")
```

## Summary

The **Global Fallback Model** is:
- ✅ A model trained on **ALL data** (all brands combined)
- ✅ Used when brands have **<8 observations** (insufficient for brand-specific models)
- ✅ Provides **predictions** even for brands with sparse data
- ⚠️ **Less accurate** than brand-specific models (assumes all brands are similar)
- ⚠️ **Less reliable** (lower R², more noise)
- ⚠️ **Trade-off**: Better than no model, but less precise than brand-specific

**For Daniel House Club**: Most brands (79/82) use the global fallback model because they have <8 observations. This is why the overall R² is lower (43.1%) compared to clients with more brand-specific models (GroveMade: 67.9%, Simply Seattle: 59.9%).
