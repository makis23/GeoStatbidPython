# Comprehensive Model Improvement Plan - All GMC Variables

## Goal
Include ALL available GMC columns in the COS drivers model and let statistical methods decide which features are important through proper EDA and feature selection.

## Current State
- **COS Drivers Model**: Uses ~11 variables (Ideal_COS, Margin_Pct, AOV, CTR, Avg CPC, ROAS, Conversion_Rate, Log_Spend, Log_Revenue, Seasonality)
- **R² Performance**: GroveMade (70%), Simply Seattle (60%), Daniel House Club (40%)
- **Feature Selection**: Already implements multiple methods (All Features, Forward Selection, Backward Elimination, Ridge, Lasso, SelectKBest, EDA-Based)

## Available GMC Columns (42 total)

### Price-Related (4)
1. `price.value` - Product price (29,582 rows, 261 unique)
2. `price.currency` - Currency (USD)
3. `salePrice.value` - Sale price (7,205 rows, 24.4% coverage)
4. `salePrice.currency` - Sale currency

### Inventory-Related (1)
5. `availability` - Stock status (29,582 rows, 100% coverage)

### Category-Related (1)
6. `googleProductCategory` - Google category (28,030 rows, 61 unique)

### Product Attributes (15+)
7. `brand` - Brand name (29,582 rows, 105 unique) ✅ Already used
8. `title` - Product title (29,582 rows) ✅ Already used
9. `description` - Product description (29,582 rows, 10,431 unique)
10. `productTypes` - Product types (29,558 rows, 253 unique)
11. `color` - Color (17,530 rows, 422 unique)
12. `sizes` - Sizes (18,772 rows, 187 unique)
13. `gender` - Gender (12,738 rows, 3 unique)
14. `ageGroup` - Age group (23,766 rows, 2 unique)
15. `material` - Material (778 rows, 14 unique)
16. `pattern` - Pattern (6,236 rows, 52 unique)
17. `condition` - Condition (29,582 rows, 1 unique)
18. `isBundle` - Bundle flag (4 rows, 0.01% coverage)
19. `shippingWeight.value` - Shipping weight (29,582 rows, 30 unique)
20. `shippingWeight.unit` - Weight unit (29,582 rows)
21. `shippingLabel` - Shipping label (29,582 rows, 3 unique)

### Custom Labels (5)
22. `customLabel0` - Custom label 0 (29,582 rows, 4 unique)
23. `customLabel1` - Custom label 1 (6,588 rows, 2 unique)
24. `customLabel2` - Custom label 2 (29,582 rows, 3,097 unique) ⭐ High cardinality
25. `customLabel3` - Custom label 3 (29,582 rows, 3 unique)
26. `customLabel4` - Custom label 4 (29,582 rows, 3 unique)

### Identifiers & Metadata (10+)
27. `id` - Product ID (29,582 rows, unique)
28. `offerId` - Offer ID (29,582 rows, 14,791 unique)
29. `itemGroupId` - Item group ID (29,582 rows, 3,097 unique)
30. `gtin` - GTIN (28,774 rows, 14,387 unique)
31. `mpn` - MPN (29,582 rows, 14,791 unique)
32. `link` - Product link (29,582 rows, 14,787 unique)
33. `imageLink` - Image link (29,582 rows, 14,791 unique)
34. `additionalImageLinks` - Additional images (1,276 rows, 638 unique)
35. `promotionIds` - Promotion IDs (892 rows, 7 unique)
36. `customAttributes` - Custom attributes (6,366 rows, 101 unique)
37. `feedLabel` - Feed label (29,582 rows, 1 unique)
38. `channel` - Channel (29,582 rows, 2 unique)
39. `source` - Source (29,582 rows, 1 unique)
40. `targetCountry` - Target country (29,582 rows, 1 unique)
41. `contentLanguage` - Content language (29,582 rows, 1 unique)
42. `kind` - Kind (29,582 rows, 1 unique)

## Proposed Implementation Steps

### Phase 1: Data Integration & Preparation
1. **Merge GMC data with comparison DataFrame**
   - Join on product identifier (title, brand, offerId, etc.)
   - Handle missing values appropriately
   - Preserve all 42 columns

2. **Data Type Conversion**
   - Numeric: `price.value`, `salePrice.value`, `shippingWeight.value`
   - Categorical: `availability`, `color`, `sizes`, `gender`, `ageGroup`, `material`, `pattern`, `condition`, `googleProductCategory`, `productTypes`, `customLabel0-4`, `shippingLabel`, `channel`, etc.
   - Boolean: `isBundle` (convert to 0/1)
   - Text: `description`, `title` (for NLP features if needed)

3. **Feature Engineering**
   - **Price Features**:
     - `price.value` (raw)
     - `salePrice.value` (raw)
     - `price_discount_pct` = (price.value - salePrice.value) / price.value * 100
     - `has_sale_price` = 1 if salePrice.value exists, else 0
     - `price_tier` = Categorical bins (Low/Medium/High based on percentiles)
   
   - **Inventory Features**:
     - `availability_in_stock` = 1 if "in stock", else 0
     - `availability_out_of_stock` = 1 if "out of stock", else 0
     - `availability_preorder` = 1 if "preorder", else 0
   
   - **Shipping Features**:
     - `shippingWeight.value` (raw)
     - `shippingWeight_tier` = Categorical bins
     - `has_shipping_weight` = 1 if weight exists, else 0
   
   - **Product Richness Features**:
     - `has_additional_images` = 1 if additionalImageLinks exists, else 0
     - `num_additional_images` = Count of additional images
     - `has_promotion` = 1 if promotionIds exists, else 0
     - `description_length` = Character count of description
     - `title_length` = Character count of title
   
   - **Categorical Encoding**:
     - One-hot encode: `color`, `sizes`, `gender`, `ageGroup`, `material`, `pattern`, `condition`, `googleProductCategory`, `productTypes`, `customLabel0-4`, `shippingLabel`, `channel`
     - Target encode high-cardinality: `customLabel2` (3,097 unique), `itemGroupId` (3,097 unique)
     - Frequency encode: `brand` (105 unique), `productTypes` (253 unique)
   
   - **Interaction Terms** (if EDA suggests):
     - `price.value × CTR`
     - `price.value × Conversion_Rate`
     - `availability_in_stock × CTR`
     - `has_sale_price × ROAS`
     - `shippingWeight.value × AOV`

### Phase 2: Comprehensive EDA (Exploratory Data Analysis)

For EACH variable (all 42 + engineered features):

1. **Univariate Analysis**
   - Distribution (histogram, boxplot)
   - Central tendency (mean, median, mode)
   - Dispersion (std, IQR, range)
   - Skewness, kurtosis
   - Missing value percentage
   - Unique value count
   - Outlier detection (IQR method, Z-score)

2. **Bivariate Analysis with Actual_COS**
   - Correlation (Pearson for numeric, Spearman for ordinal)
   - Scatter plots (for numeric)
   - Box plots (for categorical vs Actual_COS)
   - ANOVA F-test (for categorical)
   - Chi-square test (for categorical-categorical)

3. **Multivariate Analysis**
   - Correlation matrix (all variables)
   - Multicollinearity detection (VIF - Variance Inflation Factor)
   - Partial correlation
   - Principal Component Analysis (PCA) if needed

4. **Data Quality Assessment**
   - Missingness patterns (MCAR, MAR, MNAR)
   - Coverage percentage
   - Data quality score per variable

5. **Business Logic Validation**
   - Do values make sense?
   - Are there data quality issues?
   - Are there domain-specific patterns?

### Phase 3: Feature Selection Methods (Expand Current Implementation)

Current methods (keep):
1. ✅ All Features
2. ✅ Forward Selection
3. ✅ Backward Elimination
4. ✅ Ridge Regression (L2)
5. ✅ Lasso Regression (L1)
6. ✅ SelectKBest (f_regression, mutual_info_regression)
7. ✅ EDA-Based

**Add new methods:**
8. **Elastic Net** (L1 + L2 regularization)
9. **Recursive Feature Elimination with Cross-Validation (RFECV)**
10. **Boruta** (all-relevant feature selection)
11. **Permutation Importance** (from Random Forest)
12. **SHAP Values** (SHapley Additive exPlanations)
13. **Mutual Information** (already partially used, expand)
14. **Chi-square** (for categorical features)
15. **ANOVA F-test** (for categorical vs numeric target)

### Phase 4: Model Comparison & Selection

1. **Test Multiple Models**
   - Linear Regression (baseline)
   - Ridge Regression
   - Lasso Regression
   - Elastic Net
   - Random Forest Regressor
   - Gradient Boosting Regressor
   - XGBoost Regressor
   - Support Vector Regression (SVR)

2. **Cross-Validation**
   - K-fold cross-validation (k=5 or k=10)
   - Time-series cross-validation (if temporal patterns exist)
   - Stratified cross-validation (if needed)

3. **Evaluation Metrics**
   - R² (primary)
   - Adjusted R²
   - RMSE (Root Mean Squared Error)
   - MAE (Mean Absolute Error)
   - AIC (Akaike Information Criterion)
   - BIC (Bayesian Information Criterion)

4. **Feature Importance Analysis**
   - Coefficient magnitude (for linear models)
   - Feature importance (for tree-based models)
   - SHAP values (model-agnostic)
   - Permutation importance

### Phase 5: Model Validation & Diagnostics

1. **Residual Analysis**
   - Residual plots (residuals vs predicted)
   - Q-Q plots (normality check)
   - Residual distribution
   - Heteroscedasticity test

2. **Model Assumptions**
   - Linearity (for linear models)
   - Independence
   - Homoscedasticity
   - Normality of residuals

3. **Overfitting Detection**
   - Train vs validation R² gap
   - Learning curves
   - Regularization strength

4. **Sensitivity Analysis**
   - How robust is the model to data changes?
   - Feature stability across folds

### Phase 6: Final Model Selection & Reporting

1. **Select Best Model**
   - Highest R² on validation set
   - Best balance of complexity vs performance
   - Most interpretable (if similar performance)

2. **Feature Importance Report**
   - Top 20 most important features
   - Feature contribution to R²
   - Business interpretation

3. **Model Diagnostics Report**
   - All EDA findings
   - Feature selection results
   - Model comparison results
   - Validation metrics
   - Residual analysis

## Implementation Priority

### High Priority (Implement First)
1. ✅ Merge GMC data with comparison DataFrame
2. ✅ Add all GMC columns as potential features
3. ✅ Comprehensive EDA on all variables
4. ✅ Expand feature selection methods
5. ✅ Test multiple models with all features

### Medium Priority
6. Feature engineering (price tiers, interaction terms)
7. Advanced feature selection (Boruta, SHAP)
8. Ensemble methods (Random Forest, XGBoost)

### Low Priority (If Needed)
9. NLP features from description/title
10. Image analysis features
11. Time-series features (if temporal patterns)

## Expected Outcomes

1. **R² Improvement**: 
   - GroveMade: 70% → 80-85%
   - Simply Seattle: 60% → 70-75%
   - Daniel House Club: 40% → 50-60%

2. **Feature Discovery**:
   - Identify which GMC variables actually matter
   - Discover unexpected relationships
   - Validate business assumptions

3. **Model Robustness**:
   - Better generalization
   - More reliable predictions
   - Better feature interpretability

## Questions to Answer

1. Which GMC variables are most predictive of Actual_COS?
2. Are there interaction effects we're missing?
3. Do product attributes (color, size, material) affect COS?
4. Does price level affect COS differently?
5. Do promotions affect COS?
6. Does product richness (images, descriptions) affect performance?

## Next Steps

1. Create comprehensive EDA function for all variables
2. Expand feature selection methods
3. Integrate GMC data into COS drivers model
4. Test all models with all features
5. Select best model based on statistical criteria
