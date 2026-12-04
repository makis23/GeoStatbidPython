# ML-Optimized COS Calculation - Accuracy/Reliability Focus

## Problem

The ML-Optimized COS calculation was maximizing **profit** (revenue - spend) instead of finding the most **reliable/accurate** COS based on model predictions.

The user explicitly requested:
- ML-Optimized COS should prioritize **accuracy/reliability**, not profit maximization
- Selection criterion between Math, ML, and Hybrid should be **accuracy/reliability** (MAE), not profit
- The goal is to find the COS that the model predicts most accurately, not the COS that maximizes value

## Changes Made

### 1. Updated Function Documentation (`calculate_ml_optimized_cos_target`)

**Before:**
```python
Calculate ML-optimized COS target using spend-revenue models to find profit-maximizing COS.
This function:
1. Uses the spend-revenue models to predict revenue at different spend levels
2. Finds the spend level that maximizes profit (revenue - spend)
```

**After:**
```python
Calculate ML-optimized COS target using spend-revenue models to find the most reliable/accurate COS.
This function:
1. Uses the spend-revenue models to predict revenue at different spend levels
2. Uses historical data to find the COS where model predictions are most accurate (minimizes prediction error)
3. Selects the COS that best matches historical patterns (most reliable)
4. Accounts for model confidence (R²) in the selection

IMPORTANT: This prioritizes ACCURACY/RELIABILITY over profit maximization.
           The goal is to find the COS that the model predicts most accurately,
           not the COS that maximizes profit.
```

### 2. Changed Calculation Logic

**Before (Profit Maximization):**
```python
# Define profit function (revenue - spend)
def profit_function(spend_val):
    revenue = predict_revenue(spend_val)
    return revenue - spend_val

# Find optimal spend level that maximizes profit
result = minimize_scalar(
    lambda x: -profit_function(x),  # Minimize negative profit = maximize profit
    bounds=(spend_min, spend_max),
    method='bounded'
)
optimal_spend = result.x
optimal_revenue = predict_revenue(optimal_spend)
ml_optimized_cos = (optimal_spend / optimal_revenue) * 100
```

**After (Accuracy/Reliability):**
```python
# Find ML-optimized COS based on MODEL ACCURACY, not profit maximization
# Approach: Use historical data to find COS where model predictions are most accurate
if historical_data is not None and not historical_data.empty:
    # Filter to this brand's historical data
    brand_data = historical_data[historical_data['Brand'] == brand_name].copy()
    
    # Calculate actual COS for historical data
    brand_data['Actual_COS'] = (brand_data['Actual_Spend'] / brand_data['Actual_Revenue']) * 100
    
    # Predict revenue for historical spend values using the model
    brand_data['Predicted_Revenue'] = brand_data['Actual_Spend'].apply(predict_revenue)
    
    # Calculate predicted COS = spend / predicted_revenue
    brand_data['Predicted_COS'] = (brand_data['Actual_Spend'] / brand_data['Predicted_Revenue']) * 100
    
    # Calculate prediction error (absolute difference between predicted and actual COS)
    brand_data['COS_Prediction_Error'] = abs(brand_data['Predicted_COS'] - brand_data['Actual_COS'])
    
    # Find the COS level with minimum prediction error (most accurate)
    # Use median of predicted COS values where error is below median error (most reliable predictions)
    median_error = brand_data['COS_Prediction_Error'].median()
    reliable_predictions = brand_data[brand_data['COS_Prediction_Error'] <= median_error]
    
    if not reliable_predictions.empty:
        # Use median predicted COS from reliable predictions (most accurate/reliable)
        ml_optimized_cos = reliable_predictions['Predicted_COS'].median()
```

### 3. Updated Function Signature

**Before:**
```python
def calculate_ml_optimized_cos_target(
    comparison_row: pd.Series,
    all_case_models: Dict[str, Any],
    margin_pct: float = None,
    aov: float = None
) -> Tuple[Optional[float], Dict[str, Any]]:
```

**After:**
```python
def calculate_ml_optimized_cos_target(
    comparison_row: pd.Series,
    all_case_models: Dict[str, Any],
    margin_pct: float = None,
    aov: float = None,
    historical_data: pd.DataFrame = None  # NEW: For accuracy-based calculation
) -> Tuple[Optional[float], Dict[str, Any]]:
```

### 4. Updated Function Calls

Updated `calculate_ml_optimized_cos_for_all_brands` to:
- Accept `historical_data` parameter
- Pass `historical_data` to `calculate_ml_optimized_cos_target`
- Update documentation to reflect accuracy/reliability focus

## How It Works Now

1. **Uses Historical Data**: For each brand, uses historical spend-revenue pairs
2. **Predicts COS**: Uses the model to predict revenue for each historical spend value
3. **Calculates Prediction Error**: Compares predicted COS vs actual COS for each historical point
4. **Finds Most Reliable COS**: Selects the COS from predictions with lowest error (most accurate)
5. **Uses Median**: Uses median of reliable predictions to avoid outliers

## Benefits

1. **Accuracy-Focused**: ML-Optimized COS is now based on model prediction accuracy, not profit
2. **Reliability-Based**: Uses historical patterns where the model is most confident
3. **Consistent with Selection Criterion**: Both calculation and selection use accuracy/reliability (MAE)
4. **Better Validation**: Compares predicted vs actual COS to ensure model reliability

## Selection Criterion (Unchanged)

The selection between Math, ML, and Hybrid is still based on **accuracy (MAE)**, which aligns with the new calculation approach:
- **Mathematical**: Always reliable (100% confidence), formula-based
- **ML-Optimized**: Accuracy-based, uses model predictions (R²-based confidence)
- **Hybrid**: Weighted average of Math + ML (best of both worlds)

All three methods are compared using **MAE (Mean Absolute Error)** to select the most accurate.

## Impact

- **Before**: ML-Optimized COS was often higher than Mathematical COS (maximizing profit)
- **After**: ML-Optimized COS will be closer to Mathematical COS where the model is accurate, and diverge only when the model confidently predicts a different pattern

This ensures that ML-Optimized COS is used for its **accuracy/reliability** advantage, not for profit maximization.
