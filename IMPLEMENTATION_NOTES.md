# Implementation Notes: All GMC Columns Integration

## User Request
Include ALL 42 GMC columns in the COS drivers model and let statistical methods decide which features are important through proper EDA and feature selection.

## Approach
Instead of hardcoding all 42 GMC columns, modify the system to:
1. **Automatically detect ALL columns** in the data (including all GMC columns)
2. **Perform comprehensive EDA** on all detected columns
3. **Let feature selection methods decide** which are important
4. **Follow all statistical steps** (EDA, feature selection, model comparison, validation)

## Critical Changes Needed

### 1. Variable Analysis Function (`analyze_variables_for_cos_drivers`)
**Current:** Uses hardcoded list of variables to check
**Change:** Automatically detect ALL columns in the data and analyze them all
- Keep core variables (Ideal_COS, Margin_Pct, AOV) as always-recommended
- Automatically detect and analyze ALL other columns (including all GMC columns)
- Perform comprehensive EDA on each variable
- Let correlation and data quality decide recommendations

### 2. Feature Engineering
- Price features (price.value, salePrice.value, price tiers, discounts)
- Categorical encoding (one-hot, target encoding, frequency encoding)
- Derived features (price_discount_pct, has_sale_price, etc.)
- Interaction terms (if EDA suggests)

### 3. Feature Selection Methods (Expand)
**Current:** All Features, Forward Selection, Backward Elimination, Ridge, Lasso, SelectKBest, EDA-Based
**Add:** Elastic Net, RFECV, Boruta, Permutation Importance, SHAP Values, Mutual Information, Chi-square, ANOVA F-test

### 4. Model Comparison (Expand)
**Current:** Linear Regression only
**Add:** Ridge, Lasso, Elastic Net, Random Forest, Gradient Boosting, XGBoost, SVR
- Cross-validation
- Multiple metrics (R², Adjusted R², RMSE, MAE, AIC, BIC)

### 5. Model Validation
- Residual analysis
- Assumption checks
- Overfitting detection
- Sensitivity analysis

## Implementation Status
Starting with Step 1: Modify variable analysis to automatically detect ALL columns...
