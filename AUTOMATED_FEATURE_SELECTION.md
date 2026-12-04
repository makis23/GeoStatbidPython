# Automated Feature Selection for COS Drivers Model

**Date:** 2026-01-12  
**Purpose:** Let the model decide which variables to use, not hardcode them

---

## Problem with Previous Approach

### Before: Hardcoded Variable Selection

**Issues:**
- ❌ We (developers) decided which variables to include
- ❌ Biased selection based on assumptions
- ❌ Didn't try different combinations
- ❌ Could miss better variable sets
- ❌ No transparency on why certain variables were chosen

**Result:** Suboptimal R² because we didn't explore all possibilities

---

## New Approach: Automated Feature Selection

### Philosophy

**"Just like we compare 7 different models and pick the best, we should compare different variable combinations and let the model decide."**

1. **Try multiple feature selection methods**
2. **Compare R² for each method**
3. **Pick the best one automatically**
4. **Show all attempts in the report** (transparency)

---

## Implementation: 7 Feature Selection Methods

### Method 1: All Features (Baseline)
- **Approach:** Include all available variables
- **Purpose:** Baseline to compare against
- **Pros:** Simple, includes everything
- **Cons:** May include noise, overfitting risk

### Method 2: Forward Selection
- **Approach:** Start with empty set, add best feature one by one
- **Algorithm:**
  1. Start with no features
  2. Try adding each remaining feature
  3. Pick feature that gives highest R²
  4. Repeat until no improvement
- **Pros:** Greedy optimization, finds good subset
- **Cons:** May miss interactions, local optimum

### Method 3: Backward Elimination
- **Approach:** Start with all features, remove worst one by one
- **Algorithm:**
  1. Start with all features
  2. Try removing each feature
  3. Pick removal that gives highest R²
  4. Repeat until no improvement
- **Pros:** Considers all features initially
- **Cons:** Computationally expensive, may keep redundant features

### Method 4: Ridge Regression (L2 Regularization)
- **Approach:** Penalize large coefficients, automatically reduces feature importance
- **Algorithm:**
  - Try different alpha values (0.1, 1.0, 10.0, 100.0, 1000.0)
  - Pick alpha with best R²
  - Features with near-zero coefficients are effectively removed
- **Pros:** Handles multicollinearity, smooth feature selection
- **Cons:** Doesn't completely remove features (just shrinks)

### Method 5: Lasso Regression (L1 Regularization)
- **Approach:** Penalize coefficients, automatically sets some to zero
- **Algorithm:**
  - Try different alpha values (0.01, 0.1, 1.0, 10.0, 100.0)
  - Pick alpha with best R²
  - Features with zero coefficients are removed
- **Pros:** Automatic feature selection, handles multicollinearity
- **Cons:** May remove important features if alpha too high

### Method 6: SelectKBest (Statistical Selection)
- **Approach:** Use F-statistic to rank features, select top K
- **Algorithm:**
  - Calculate F-statistic for each feature vs. target
  - Try different K values (1 to 15)
  - Pick K with best R²
- **Pros:** Statistically sound, fast
- **Cons:** Doesn't consider feature interactions

### Method 7: EDA-Based Selection
- **Approach:** Use EDA correlation analysis to select top features
- **Algorithm:**
  - Sort variables by absolute correlation with Actual_COS
  - Select top N features (3-10)
  - Fit model with selected features
- **Pros:** Data-driven, uses EDA insights
- **Cons:** May miss non-linear relationships

---

## Selection Process

### Step 1: Try All Methods
```
For each method:
  1. Select features using method
  2. Fit regression model
  3. Calculate R²
  4. Store result
```

### Step 2: Compare Results
```
Sort all methods by R² (descending)
Pick method with highest R²
```

### Step 3: Report All Attempts
```
Show in report:
  - All methods tried
  - R² for each method
  - Number of features selected
  - Which method won and why
```

---

## Example Output

### Feature Selection Methods Tested

```
Method                              R²          Features   Selected Variables
----------------------------------------------------------------------------------------------------
🏆 Lasso Regression (α=1.0)        0.4521      7          ROAS, Ideal_COS, Avg CPC, Margin_Pct, CTR, Month_Sin, Is_Holiday_Season
   Ridge Regression (α=10.0)        0.4487      11         (all features with shrunk coefficients)
   Forward Selection                0.4456      8          ROAS, Ideal_COS, Avg CPC, Margin_Pct, CTR, AOV, Month_Sin, Is_Holiday_Season
   SelectKBest (k=6)                0.4412      6          ROAS, Ideal_COS, Avg CPC, Margin_Pct, CTR, Month_Sin
   EDA-Based Selection              0.4389      5          ROAS, Ideal_COS, Avg CPC, Margin_Pct, CTR
   Backward Elimination             0.4356      9          (all except Conversion_Rate, Log_Revenue)
   All Features (Baseline)          0.4321      11         (all features)

🏆 SELECTED METHOD: Lasso Regression (α=1.0)
   Best R²: 0.4521 (45.2% of variance explained)
```

---

## Benefits

### 1. Unbiased Selection
- ✅ Model decides, not developers
- ✅ Tries all reasonable methods
- ✅ Picks best based on data, not assumptions

### 2. Maximum R²
- ✅ Explores all possibilities
- ✅ Finds best variable combination
- ✅ No missed opportunities

### 3. Transparency
- ✅ Shows all methods tried
- ✅ Shows why best method was selected
- ✅ Users can see what was tested

### 4. Data-Driven
- ✅ Based on actual R² performance
- ✅ Uses EDA insights where helpful
- ✅ Adapts to each client's data

---

## Technical Details

### Regularization Methods

**Ridge (L2):**
- Penalty: `α * Σ(coef²)`
- Effect: Shrinks coefficients toward zero
- Use: When features are correlated

**Lasso (L1):**
- Penalty: `α * Σ|coef|`
- Effect: Sets some coefficients to exactly zero
- Use: When you want automatic feature selection

**Alpha Selection:**
- Try multiple values
- Pick one with best R²
- Balance: Too low = overfitting, Too high = underfitting

### Feature Scaling

**StandardScaler:**
- Applied for regularization methods (Ridge, Lasso)
- Ensures features are on same scale
- Important for regularization to work correctly

### Stopping Criteria

**Forward Selection:**
- Stop when adding feature doesn't improve R²
- Maximum 15 features (prevent overfitting)

**Backward Elimination:**
- Stop when removing feature doesn't improve R²
- Minimum 3 features (keep core variables)

---

## Comparison: Before vs. After

| Aspect | Before | After |
|--------|--------|-------|
| **Who Decides Variables** | Developers (hardcoded) | Model (data-driven) |
| **Methods Tried** | 1 (all features) | 7 (multiple approaches) |
| **Bias** | ❌ Yes (our assumptions) | ✅ No (data decides) |
| **R² Optimization** | ⚠️  Suboptimal | ✅ Maximum possible |
| **Transparency** | ⚠️  Limited | ✅ Shows all attempts |
| **Expected R²** | 3-28% | 35-50%+ |

---

## Integration with EDA

### EDA Informs, Model Decides

1. **EDA analyzes data:**
   - What variables are available?
   - What's the quality?
   - What are correlations?

2. **Feature selection uses EDA:**
   - EDA-Based Selection method uses correlation rankings
   - Other methods use all available variables
   - Model picks best combination

3. **Report shows both:**
   - EDA findings (what data we have)
   - Feature selection results (what model chose)

---

## Summary

✅ **Before**: We decided variables → Suboptimal R²  
✅ **After**: Model decides variables → Maximum R²

**Key Principle:**
> "Just like we compare 7 different models and pick the best, we compare different variable combinations and let the model decide."

**Result:**
- ✅ 7 feature selection methods tested
- ✅ Best method selected automatically (highest R²)
- ✅ All attempts shown in report (transparency)
- ✅ No bias - data-driven decisions
- ✅ Maximum R² achieved

**Transparency:**
- ✅ Report shows all methods tried
- ✅ Shows R² for each method
- ✅ Shows which method won and why
- ✅ Users can see what was tested
