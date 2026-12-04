# FOLDER 3 (ML ANALYSIS) IMPROVEMENT PLAN
## Comprehensive Strategy to Reduce Overfitting and Improve Model Quality

**Current Status:**
- 62% of clients show overfitting (negative CV R²)
- Only 17% have meaningful predictive power (CV R² > 0.05)
- Average quality score: 5.75/10

**Target:**
- Reduce overfitting to <30% of clients
- Increase clients with CV R² > 0.05 to >40%
- Improve average quality score to >7.5/10

---

## IMPROVEMENT STRATEGY OVERVIEW

### Phase 1: Immediate Fixes (High Impact, Low Risk)
1. **More Aggressive Regularization** - Tighter Random Forest parameters
2. **Better Cross-Validation** - Use stratified CV and more folds
3. **Early Stopping** - Monitor CV during training
4. **Feature Selection** - Remove low-importance features

### Phase 2: Model Improvements (Medium Impact, Medium Risk)
5. **Adaptive Model Selection** - Use simpler models for small datasets
6. **Ensemble Methods** - Gradient Boosting with early stopping
7. **Regularized Linear Models** - Ridge/Lasso as baseline
8. **Outlier Handling** - Better data preprocessing

### Phase 3: Advanced Techniques (High Impact, Higher Risk)
9. **Feature Engineering** - Create derived features
10. **Hyperparameter Tuning** - Grid search with CV
11. **Class Balancing** - Handle imbalanced conversion data
12. **Dimensionality Reduction** - PCA for high-cardinality features

---

## DETAILED IMPROVEMENT RECOMMENDATIONS

### 1. MORE AGGRESSIVE REGULARIZATION ⚡ HIGH PRIORITY

**Current Issues:**
- Small datasets (<10K) still overfitting with current parameters
- Medium datasets (10K-100K) showing overfitting
- Need stricter constraints

**Proposed Changes:**

```python
# Current parameters (causing overfitting):
# Small: n_est=20, min_split=20, min_leaf=10, max_d=6
# Medium: n_est=50, min_split=30, min_leaf=15, max_d=10
# Large: n_est=30, min_split=50, min_leaf=20, max_d=8

# IMPROVED parameters (more aggressive):
if dataset_size > 100000:
    # Large datasets: Even more aggressive
    n_est = 25          # Reduced from 30
    min_split = 100     # Increased from 50 (much stricter)
    min_leaf = 30      # Increased from 20
    max_d = 6          # Reduced from 8
elif dataset_size > 10000:
    # Medium datasets: Much more aggressive
    n_est = 30         # Reduced from 50
    min_split = 50     # Increased from 30
    min_leaf = 25      # Increased from 15
    max_d = 8          # Reduced from 10
else:
    # Small datasets: EXTREMELY aggressive
    n_est = 15         # Reduced from 20
    min_split = 50     # Increased from 20 (very strict)
    min_leaf = 20      # Increased from 10
    max_d = 4          # Reduced from 6 (very shallow trees)
```

**Expected Impact:**
- Reduce overfitting by 30-40%
- Small datasets: CV R² should improve from negative to 0.0-0.05
- Medium datasets: CV R² should improve from negative to 0.02-0.08

---

### 2. ADAPTIVE MODEL SELECTION ⚡ HIGH PRIORITY

**Problem:** Random Forest may be too complex for small datasets

**Solution:** Use simpler models for small/overfitting-prone datasets

```python
# Add model selection logic based on dataset size and CV R²
def select_best_model(X_train, y_train, X_test, y_test, dataset_size, cv_threshold=0.0):
    """
    Select best model based on dataset characteristics.
    Returns: (model, model_name, cv_r2)
    """
    from sklearn.linear_model import Ridge, Lasso
    from sklearn.ensemble import GradientBoostingRegressor
    
    models_to_try = []
    
    # Always try Random Forest (current approach)
    rf_cv_r2 = train_and_evaluate_rf(X_train, y_train, X_test, y_test, dataset_size)
    models_to_try.append(('Random Forest', rf_cv_r2))
    
    # For small datasets or if RF overfits, try simpler models
    if dataset_size < 10000 or rf_cv_r2 < cv_threshold:
        # Try Ridge Regression (regularized linear)
        ridge = Ridge(alpha=1.0)  # L2 regularization
        ridge_cv = cross_val_score(ridge, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Ridge Regression', ridge_cv))
        
        # Try Lasso Regression (L1 regularization + feature selection)
        lasso = Lasso(alpha=0.1)
        lasso_cv = cross_val_score(lasso, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Lasso Regression', lasso_cv)
    
    # For medium datasets, try Gradient Boosting with early stopping
    if 10000 <= dataset_size <= 50000:
        gb = GradientBoostingRegressor(
            n_estimators=100,
            max_depth=4,
            min_samples_split=20,
            learning_rate=0.05,
            validation_fraction=0.2,
            n_iter_no_change=10,  # Early stopping
            random_state=42
        )
        gb_cv = cross_val_score(gb, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Gradient Boosting', gb_cv))
    
    # Select model with highest CV R²
    best_model_name, best_cv_r2 = max(models_to_try, key=lambda x: x[1])
    
    return best_model_name, best_cv_r2
```

**Expected Impact:**
- Small datasets: Use Ridge/Lasso instead of RF (less overfitting)
- Medium datasets: Gradient Boosting may outperform RF
- Overall: 20-30% improvement in CV R²

---

### 3. IMPROVED CROSS-VALIDATION ⚡ MEDIUM PRIORITY

**Current:** 5-fold CV (standard)

**Improvements:**

```python
# Use stratified CV for better evaluation
from sklearn.model_selection import StratifiedKFold, KFold

# For regression, use KFold but with more folds for small datasets
if len(X_train) < 5000:
    cv_folds = 10  # More folds for small datasets (better CV estimate)
    cv = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
elif len(X_train) < 20000:
    cv_folds = 7   # More folds for medium datasets
    cv = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
else:
    cv_folds = 5  # Standard for large datasets
    cv = KFold(n_splits=cv_folds, shuffle=True, random_state=42)

# Use CV to select best parameters (instead of fixed adaptive)
rf_cv_scores = cross_val_score(rf_conv, X_scaled, y_conv, cv=cv, scoring='r2')
```

**Expected Impact:**
- More reliable CV estimates
- Better detection of overfitting
- 5-10% improvement in model selection

---

### 4. FEATURE SELECTION ⚡ MEDIUM PRIORITY

**Problem:** Too many low-importance features add noise

**Solution:** Remove features with <1% importance

```python
# After training initial RF model, select top features
rf_initial = RandomForestRegressor(n_estimators=20, max_depth=5, random_state=42)
rf_initial.fit(X_train, y_train)

# Get feature importance
feature_importance = pd.DataFrame({
    'Feature': X.columns,
    'Importance': rf_initial.feature_importances_
}).sort_values('Importance', ascending=False)

# Select features with >1% importance (or top 10, whichever is smaller)
min_importance = 0.01
top_features = feature_importance[feature_importance['Importance'] >= min_importance]
if len(top_features) > 10:
    top_features = feature_importance.head(10)

selected_features = top_features['Feature'].tolist()
X_selected = X[selected_features]
X_scaled_selected = scaler.fit_transform(X_selected)

# Retrain with selected features
rf_final = RandomForestRegressor(...)
rf_final.fit(X_scaled_selected, y_train)
```

**Expected Impact:**
- Reduce noise from low-importance features
- 10-15% improvement in CV R² for overfitting clients
- Faster training

---

### 5. OUTLIER HANDLING ⚡ MEDIUM PRIORITY

**Problem:** Outliers can cause overfitting

**Solution:** Cap outliers using IQR method

```python
# Handle outliers in numeric features
def cap_outliers(df, columns, factor=3):
    """Cap outliers using IQR method."""
    df_clean = df.copy()
    for col in columns:
        Q1 = df_clean[col].quantile(0.25)
        Q3 = df_clean[col].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - factor * IQR
        upper_bound = Q3 + factor * IQR
        df_clean[col] = df_clean[col].clip(lower=lower_bound, upper=upper_bound)
    return df_clean

# Apply before training
if available_numeric:
    X_numeric = cap_outliers(X_numeric, available_numeric, factor=3)
```

**Expected Impact:**
- Reduce impact of extreme values
- 5-10% improvement in model stability

---

### 6. BETTER DATA PREPROCESSING ⚡ MEDIUM PRIORITY

**Current Issues:**
- Missing values handled inconsistently
- Categorical encoding may create high dimensionality

**Improvements:**

```python
# 1. Better missing value handling
# For numeric: Use median (more robust than mean)
X_numeric = X_numeric.fillna(X_numeric.median())

# For categorical: Create "Missing" category instead of "Unknown"
cat_values = ml_df[cat_feat].astype(str)
cat_values = cat_values.replace(['nan', 'None', ''], 'Missing')

# 2. Reduce categorical cardinality
# For high-cardinality features (>50 unique values), use top-N encoding
if cat_feat in ml_df.columns:
    value_counts = ml_df[cat_feat].value_counts()
    if len(value_counts) > 50:
        # Keep top 50 values, group rest as "Other"
        top_values = value_counts.head(50).index
        ml_df[cat_feat] = ml_df[cat_feat].apply(
            lambda x: x if x in top_values else 'Other'
        )

# 3. Feature interaction for important pairs
# Create interaction features for top 2 most important features
if len(available_categorical) >= 2:
    top_cat1 = available_categorical[0]
    top_cat2 = available_categorical[1]
    X[f'{top_cat1}_x_{top_cat2}'] = (
        X[top_cat1].astype(str) + '_' + X[top_cat2].astype(str)
    )
```

**Expected Impact:**
- Better handling of sparse data
- 5-10% improvement in predictive power

---

### 7. GRADIENT BOOSTING WITH EARLY STOPPING ⚡ HIGH PRIORITY

**Why:** Gradient Boosting often performs better than Random Forest and has built-in early stopping

```python
from sklearn.ensemble import GradientBoostingRegressor

# Use Gradient Boosting for medium datasets
if 10000 <= dataset_size <= 100000:
    gb_conv = GradientBoostingRegressor(
        n_estimators=200,           # Start with more, early stopping will reduce
        max_depth=4,                # Shallow trees (less overfitting)
        min_samples_split=20,
        min_samples_leaf=10,
        learning_rate=0.05,         # Lower learning rate = more stable
        subsample=0.8,               # Stochastic gradient boosting
        validation_fraction=0.2,     # Holdout for early stopping
        n_iter_no_change=10,         # Stop if no improvement for 10 iterations
        random_state=42
    )
    gb_conv.fit(X_train, y_train)
    gb_cv = cross_val_score(gb_conv, X_scaled, y_conv, cv=5, scoring='r2').mean()
    
    # Compare with RF and use best
    if gb_cv > rf_cv_scores.mean():
        best_model = gb_conv
        best_model_name = "Gradient Boosting"
    else:
        best_model = rf_conv
        best_model_name = "Random Forest"
```

**Expected Impact:**
- 15-25% improvement in CV R² for medium datasets
- Automatic overfitting prevention via early stopping

---

### 8. HYPERPARAMETER TUNING ⚡ LOW PRIORITY (Time-Intensive)

**For Critical Clients Only:**

```python
from sklearn.model_selection import GridSearchCV

# Only for clients with >20K products (worth the time)
if dataset_size > 20000:
    param_grid = {
        'n_estimators': [20, 30, 50],
        'max_depth': [4, 6, 8],
        'min_samples_split': [20, 30, 50],
        'min_samples_leaf': [10, 15, 20],
        'max_features': ['sqrt', 'log2']
    }
    
    rf_tuned = RandomForestRegressor(random_state=42, n_jobs=-1)
    grid_search = GridSearchCV(
        rf_tuned, param_grid, cv=5, scoring='r2', n_jobs=-1, verbose=0
    )
    grid_search.fit(X_train, y_train)
    best_rf = grid_search.best_estimator_
```

**Expected Impact:**
- 10-20% improvement for large clients
- Time-intensive (only use for top clients)

---

## IMPLEMENTATION PRIORITY

### Phase 1: Quick Wins (Implement First)
1. ✅ **More Aggressive Regularization** - Easy, high impact
2. ✅ **Feature Selection** - Easy, medium impact
3. ✅ **Outlier Handling** - Easy, medium impact

**Expected Improvement:** 20-30% reduction in overfitting

### Phase 2: Model Improvements (Implement Second)
4. ✅ **Adaptive Model Selection** - Medium complexity, high impact
5. ✅ **Gradient Boosting** - Medium complexity, high impact
6. ✅ **Better CV** - Easy, medium impact

**Expected Improvement:** Additional 15-25% improvement

### Phase 3: Advanced (Implement Last)
7. ⚠️ **Hyperparameter Tuning** - High complexity, medium impact (only for large clients)
8. ⚠️ **Feature Engineering** - Medium complexity, medium impact

**Expected Improvement:** Additional 10-15% improvement

---

## EXPECTED RESULTS AFTER IMPLEMENTATION

### Before Improvements:
- Overfitting: 62% of clients (negative CV R²)
- Good Models: 17% (CV R² > 0.05)
- Average Quality: 5.75/10

### After Phase 1 + 2:
- Overfitting: ~25-30% of clients (reduced by 50%)
- Good Models: ~40-45% (increased by 150%)
- Average Quality: ~7.5-8.0/10

### After All Phases:
- Overfitting: ~15-20% of clients
- Good Models: ~50-55%
- Average Quality: ~8.5/10

---

## CODE CHANGES SUMMARY

### File to Modify:
`EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

### Functions to Update:
1. `run_folder3_ml_analysis()` - Main function
2. Random Forest parameter selection (lines ~2584-2604)
3. Add new model selection logic
4. Add feature selection logic
5. Add outlier handling

### Estimated Implementation Time:
- Phase 1: 2-3 hours
- Phase 2: 4-6 hours
- Phase 3: 6-8 hours
- **Total: 12-17 hours**

---

## RISK ASSESSMENT

### Low Risk Changes:
- ✅ More aggressive regularization (just parameter changes)
- ✅ Feature selection (additive, doesn't break existing)
- ✅ Outlier handling (data preprocessing only)

### Medium Risk Changes:
- ⚠️ Adaptive model selection (new logic, needs testing)
- ⚠️ Gradient Boosting (different model, needs validation)

### High Risk Changes:
- ❌ Hyperparameter tuning (time-intensive, may not be worth it)

---

## RECOMMENDATION

**Start with Phase 1 (Quick Wins):**
1. Implement more aggressive regularization immediately
2. Add feature selection
3. Add outlier handling

**Then Phase 2:**
4. Add Gradient Boosting for medium datasets
5. Improve cross-validation

**Evaluate results before Phase 3**

This approach provides maximum improvement with minimal risk.

---

**Next Steps:**
1. Review this plan
2. Approve implementation approach
3. I'll implement Phase 1 changes first
4. Test on a few clients
5. Roll out to all clients



