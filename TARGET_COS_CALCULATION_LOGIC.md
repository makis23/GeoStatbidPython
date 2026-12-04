# Target COS Calculation Logic - Detailed Explanation

## Overview
The target COS (Cost of Sale) for each brand is calculated by:
1. **Selecting the most reliable method** (ML-Optimized, Hybrid, or Mathematical)
2. **Combining it with current input parameters** (margin, AOV, shipping, processing fees, etc.)

## Step-by-Step Process

### Step 1: Calculate Three COS Values (Python Backend)

For each brand, we calculate three different COS targets:

#### A. Mathematical COS (`ideal_cos`)
- **Formula-based**: Uses margin, AOV, shipping %, processing fees, other fees
- **Always available**: No data requirements
- **Confidence**: 100% (formula is always reliable)
- **Example**: If margin = 50%, AOV = $100, shipping = 12%, processing = 2.9%
  - COS = (100 - 50) / 100 + 12% + 2.9% = 50% + 12% + 2.9% = **64.9%**
  - But wait, that's not right. Let me check the actual formula...

Actually, the mathematical COS is calculated as:
```
Marginal COS = (1 - Margin%) + Shipping% + Processing% + OtherFees%
```

So if:
- Margin = 50% (COGS = 50%)
- Shipping = 12%
- Processing = 2.9%
- Other Fees = 0%

Then: Marginal COS = 50% + 12% + 2.9% = **64.9%**

But this represents the **marginal cost** - the cost to fulfill one additional order.

The **target COS** (what we should spend on ads) is typically lower because we need profit margin.

#### B. ML-Optimized COS (`ml_optimized_cos`)
- **Data-driven**: Uses machine learning models trained on historical spend-revenue data
- **Model types**: Linear, Quadratic, Logarithmic, Power Law, Exponential Decay, Hill Function, Sigmoid
- **Confidence**: Based on model R² (0-100%)
  - High confidence: R² ≥ 70%
  - Medium confidence: 50% ≤ R² < 70%
  - Low confidence: R² < 50%
- **How it works**:
  1. Train model: Revenue = f(Spend) using historical data
  2. Find optimal spend: Maximize profit = Revenue - Spend
  3. Calculate COS: COS = Optimal_Spend / Revenue_at_Optimal_Spend

#### C. Hybrid COS (`hybrid_cos`)
- **Weighted average**: Combines Mathematical and ML-Optimized
- **Formula**: `Hybrid_COS = (Mathematical_COS × Math_Weight) + (ML_COS × ML_Weight)`
- **Weights**: Based on ML model confidence
  - High ML confidence (R² ≥ 70%): ML_Weight = 50%, Math_Weight = 50%
  - Medium ML confidence (50% ≤ R² < 70%): ML_Weight = 30-40%, Math_Weight = 60-70%
  - Low ML confidence (R² < 50%): ML_Weight = 20%, Math_Weight = 80%
- **Confidence**: Typically 85-95% (higher than ML alone)

### Step 2: Select Most Reliable Method (Python Backend)

For each brand, we select the method with the **lowest error** (most accurate):

```python
# Compare all three methods
math_error = abs(Mathematical_COS - Actual_COS)
ml_error = abs(ML_Optimized_COS - Actual_COS)
hybrid_error = abs(Hybrid_COS - Actual_COS)

# Select method with lowest error
if hybrid_error <= ml_error and hybrid_error <= math_error:
    Recommended_COS = Hybrid_COS
    COS_Method_Used = 'Hybrid'
elif ml_error <= math_error and ML_Confidence >= 50%:
    Recommended_COS = ML_Optimized_COS
    COS_Method_Used = 'ML-Optimized'
else:
    Recommended_COS = Mathematical_COS
    COS_Method_Used = 'Mathematical'
```

**Example (Adidas from your report)**:
- Mathematical COS: 12.60%
- ML-Optimized COS: 11.11%
- Hybrid COS: 12.01%
- Actual COS: 33.62%

Errors:
- Math error: |12.60% - 33.62%| = 21.02%
- ML error: |11.11% - 33.62%| = 22.51%
- Hybrid error: |12.01% - 33.62%| = 21.61%

**Selected**: Mathematical (lowest error = 21.02%)
**Recommended_COS**: 12.60%

### Step 3: Combine with Input Parameters (JavaScript Frontend)

When the user changes input parameters (margin, AOV, shipping, processing fees, etc.), we:

1. **Calculate new Mathematical COS** from current inputs:
   ```javascript
   new_math_cos = calculateIdealCOS(
       current_margin,
       current_aov,
       current_shipping,
       current_processing,
       current_other_fees
   )
   ```

2. **Calculate proportional change**:
   ```javascript
   original_math_cos = brand.ideal_cos  // From Python (e.g., 12.60%)
   new_math_cos = calculateIdealCOS(...)  // From current inputs (e.g., 29.00%)
   
   ratio = new_math_cos / original_math_cos
   // Example: 29.00% / 12.60% = 2.30
   ```

3. **Apply ratio to Recommended COS**:
   ```javascript
   recommended_cos = brand.recommended_cos  // From Python (e.g., 12.60%)
   final_cos_target = recommended_cos * ratio
   // Example: 12.60% * 2.30 = 29.00%
   ```

**Why this works**:
- If inputs change the mathematical COS by X%, we assume the same X% change applies to the recommended COS
- This preserves the relative difference between brands while adjusting for input changes
- Example: If Adidas's mathematical COS increases from 12.60% to 29.00% (2.30x), the recommended COS also increases by 2.30x

## Example: Adidas Calculation

### Initial State (from Python):
- Mathematical COS: 12.60%
- ML-Optimized COS: 11.11%
- Hybrid COS: 12.01%
- **Recommended COS**: 12.60% (Mathematical - lowest error)
- **Actual COS**: 33.62%

### After Input Changes:
- User changes inputs (margin, AOV, shipping, etc.)
- New Mathematical COS (from inputs): 29.00%
- Ratio: 29.00% / 12.60% = 2.30
- **Final COS Target**: 12.60% × 2.30 = **29.00%**

### Why the Discrepancy?

You're seeing different values because:

1. **Top Priority Actions** shows: "Reduce COS from 33.62% to 25.21%"
   - This uses an **intermediate step** (not the final target)
   - The system calculates a "recommended COS" that's 40% toward the target
   - Recommended COS = Actual_COS - 40% × (Actual_COS - Target_COS)
   - = 33.62% - 40% × (33.62% - 12.60%) = 33.62% - 8.41% = **25.21%**

2. **Product Report** shows: "COS Target: 29.00%"
   - This is the **final target** after input changes
   - Uses `final_cos_target` = 29.00%

3. **Second example** shows: "Reduce COS from 33.62% to 32.58%"
   - This is another **intermediate step** (22% toward target of 29.00%)
   - Recommended COS = 33.62% - 22% × (33.62% - 29.00%) = 33.62% - 1.04% = **32.58%**

## Key Points

1. **Three methods are calculated**: Mathematical, ML-Optimized, Hybrid
2. **Best method is selected**: Based on lowest error vs actual COS
3. **Recommended COS is stored**: This is the base value from Python
4. **Input changes adjust it**: Proportional adjustment based on mathematical COS change
5. **Final COS Target**: `recommended_cos × (new_math_cos / original_math_cos)`

## Why This Approach?

- **Preserves ML intelligence**: The selected method (ML/Hybrid/Mathematical) is still used
- **Responds to inputs**: When you change margin/AOV/shipping, the target adjusts
- **Maintains relative differences**: Brands with higher recommended COS stay higher (proportional adjustment)
- **Single unified target**: One number that combines best method + current inputs
