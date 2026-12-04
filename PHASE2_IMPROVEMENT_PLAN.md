# PHASE 2 IMPROVEMENT PLAN - FOLDER 3 ML ANALYSIS
## Based on Actual Results After Phase 1

**Current Status (After Phase 1):**
- ✅ **78.9% of clients improved** (15 out of 19)
- ✅ **4 clients with good models** (CV R² > 0.05) - 21.1%
- ⚠️ **15 clients still overfitting** (CV R² < 0) - 78.9%
- ⚠️ **4 clients worsened** (GoalieMonkey, BaseballMonkey, Skid Steer, Daniel House Club revenue)
- ❌ **1 client with extreme overfitting** (Grovemade: CV R² = -2.47)

**Target (After Phase 2):**
- Reduce overfitting to <40% of clients (from 78.9%)
- Increase good models to >35% (from 21.1%)
- Fix clients that worsened
- Address extreme overfitting cases

---

## KEY FINDINGS FROM PHASE 1 RESULTS

### ✅ **What Worked Well:**
1. **Small datasets improved significantly:**
   - Revo: -1.64 → -0.32 (**80% improvement**)
   - Microscope.com: -3.52 → -0.62 (**82% improvement**)
   - Grovemade: -6.21 → -2.47 (**60% improvement**)

2. **Large datasets performing well:**
   - HockeyMonkey: -0.55 → **0.14** (EXCELLENT)
   - HockeyMonkey CA: 0.03 → **0.10** (GOOD)

3. **Feature selection and outlier handling** are working

### ⚠️ **What Needs Improvement:**
1. **Very small datasets still struggling:**
   - Grovemade (192 products): CV R² = -2.47 (extreme overfitting)
   - Need simpler models (Ridge/Lasso)

2. **Some clients worsened:**
   - GoalieMonkey: -0.14 → -0.35 (worsened by 150%)
   - BaseballMonkey: -0.01 → -0.01 (slight worsening)
   - Need investigation and different approach

3. **Medium datasets with high R² but negative CV R²:**
   - Chantelle US: R² = 0.63 but CV R² = -0.99 (severe overfitting)
   - GoalieMonkey: R² = 0.30 but CV R² = -0.35 (overfitting)
   - Need better regularization or different models

4. **Near-zero overfitting cases:**
   - Revo: -0.32 (close to zero, but still negative)
   - Dungarees: -0.05 (very close to zero)
   - Need fine-tuning to push to positive

---

## PHASE 2 IMPROVEMENTS - PRIORITIZED

### 🔴 **PRIORITY 1: Adaptive Model Selection (High Impact, Medium Risk)**

**Problem:** Random Forest is too complex for very small datasets and some medium datasets.

**Solution:** Use simpler models for small/overfitting-prone datasets.

**Implementation:**

```python
def select_optimal_model(X_train, y_train, dataset_size, initial_cv_r2, n_features):
    """
    Select best model based on dataset characteristics and initial CV R².
    
    Returns: (model, model_name, expected_cv_r2_improvement)
    """
    from sklearn.linear_model import Ridge, Lasso, ElasticNet
    from sklearn.ensemble import GradientBoostingRegressor
    from sklearn.model_selection import cross_val_score
    
    models_to_try = []
    
    # 1. For VERY small datasets (<500 products) or extreme overfitting (CV R² < -2.0)
    if dataset_size < 500 or initial_cv_r2 < -2.0:
        # Use Ridge Regression (L2 regularization)
        ridge = Ridge(alpha=10.0)  # Strong regularization
        ridge_cv = cross_val_score(ridge, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Ridge Regression', ridge_cv, 'Simple linear model'))
        
        # Try Lasso (L1 regularization + automatic feature selection)
        lasso = Lasso(alpha=1.0, max_iter=2000)
        lasso_cv = cross_val_score(lasso, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Lasso Regression', lasso_cv, 'Feature selection'))
        
        # Try ElasticNet (combination of L1 and L2)
        elastic = ElasticNet(alpha=1.0, l1_ratio=0.5, max_iter=2000)
        elastic_cv = cross_val_score(elastic, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('ElasticNet', elastic_cv, 'Balanced regularization'))
    
    # 2. For small datasets (500-5000) with overfitting (CV R² < -0.5)
    elif dataset_size < 5000 and initial_cv_r2 < -0.5:
        # Try Ridge with moderate regularization
        ridge = Ridge(alpha=1.0)
        ridge_cv = cross_val_score(ridge, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Ridge Regression', ridge_cv, 'Moderate regularization'))
        
        # Keep Random Forest but with VERY aggressive parameters
        # (already implemented in Phase 1, but keep as option)
        models_to_try.append(('Random Forest (Aggressive)', initial_cv_r2, 'Current approach'))
    
    # 3. For medium datasets (5K-50K) with overfitting
    elif 5000 <= dataset_size <= 50000 and initial_cv_r2 < 0:
        # Try Gradient Boosting with early stopping
        gb = GradientBoostingRegressor(
            n_estimators=200,
            max_depth=4,              # Shallow trees
            min_samples_split=30,
            min_samples_leaf=15,
            learning_rate=0.05,        # Low learning rate
            subsample=0.8,            # Stochastic
            validation_fraction=0.2,
            n_iter_no_change=10,      # Early stopping
            random_state=42
        )
        gb_cv = cross_val_score(gb, X_train, y_train, cv=5, scoring='r2').mean()
        models_to_try.append(('Gradient Boosting', gb_cv, 'Early stopping'))
        
        # Keep Random Forest as option
        models_to_try.append(('Random Forest', initial_cv_r2, 'Current approach'))
    
    # 4. For large datasets (>50K) - Random Forest is usually best
    else:
        models_to_try.append(('Random Forest', initial_cv_r2, 'Current approach'))
    
    # Select model with highest CV R²
    best_model_name, best_cv_r2, best_reason = max(models_to_try, key=lambda x: x[1])
    
    return best_model_name, best_cv_r2, best_reason
```

**Expected Impact:**
- **Grovemade (192 products):** CV R² from -2.47 → -0.5 to 0.0 (use Ridge/Lasso)
- **Small datasets:** 30-50% improvement in CV R²
- **Medium datasets with overfitting:** 20-30% improvement with Gradient Boosting

**Clients to Target:**
1. Grovemade (extreme overfitting, very small dataset)
2. Microscope.com (small dataset, still overfitting)
3. Chantelle US (medium dataset, severe overfitting)
4. GoalieMonkey (medium dataset, worsened)

---

### 🟡 **PRIORITY 2: Investigate and Fix Worsened Clients (High Priority)**

**Problem:** 4 clients actually worsened after Phase 1:
- GoalieMonkey: -0.14 → -0.35
- BaseballMonkey: -0.01 → -0.01 (slight)
- Skid Steer: -0.16 → -0.17 (slight)
- Daniel House Club (revenue): -0.0001 → -0.006

**Root Cause Analysis Needed:**

```python
def diagnose_worsening_client(client_name, old_cv_r2, new_cv_r2, dataset_size, n_features):
    """
    Diagnose why a client's CV R² worsened.
    """
    issues = []
    
    # Check if regularization is too aggressive
    if dataset_size > 10000 and new_cv_r2 < old_cv_r2:
        issues.append("Regularization may be too aggressive for this dataset size")
    
    # Check feature selection impact
    if n_features < 5:
        issues.append("Too few features selected - may have removed important features")
    
    # Check outlier handling
    issues.append("Check if outlier capping removed important data points")
    
    # Check dataset characteristics
    if dataset_size < 10000:
        issues.append("Small dataset - consider simpler model")
    
    return issues
```

**Solution for GoalieMonkey:**
- **Dataset size:** 43,304 (medium)
- **R² Score:** 0.2981 (good fit)
- **CV R²:** -0.3516 (overfitting)
- **Action:** Try Gradient Boosting with early stopping instead of Random Forest

**Expected Impact:**
- GoalieMonkey: CV R² from -0.35 → 0.0 to 0.05
- Other worsened clients: Return to baseline or improve

---

### 🟢 **PRIORITY 3: Gradient Boosting for Medium Datasets (Medium Impact, Low Risk)**

**Problem:** Medium datasets (10K-50K) with overfitting despite good R² scores.

**Solution:** Use Gradient Boosting with early stopping for medium datasets.

**Implementation:**

```python
# For medium datasets with overfitting
if 10000 <= dataset_size <= 50000 and rf_cv_r2 < 0:
    from sklearn.ensemble import GradientBoostingRegressor
    
    # Gradient Boosting with early stopping
    gb = GradientBoostingRegressor(
        n_estimators=200,
        max_depth=4,                  # Shallow to prevent overfitting
        min_samples_split=30,
        min_samples_leaf=15,
        learning_rate=0.05,           # Low learning rate = more stable
        subsample=0.8,                 # Stochastic (80% of data per tree)
        validation_fraction=0.2,       # 20% holdout for early stopping
        n_iter_no_change=10,           # Stop if no improvement for 10 iterations
        random_state=42
    )
    
    gb.fit(X_train, y_train)
    gb_cv = cross_val_score(gb, X_train, y_train, cv=5, scoring='r2').mean()
    
    # Use Gradient Boosting if it performs better
    if gb_cv > rf_cv_r2:
        best_model = gb
        best_cv_r2 = gb_cv
        model_name = "Gradient Boosting"
    else:
        best_model = rf_conv
        best_cv_r2 = rf_cv_r2
        model_name = "Random Forest"
```

**Expected Impact:**
- **Chantelle US:** CV R² from -0.99 → -0.3 to 0.0
- **GoalieMonkey:** CV R² from -0.35 → 0.0 to 0.05
- **Medium datasets:** 20-30% improvement

**Clients to Target:**
1. Chantelle US (23K products, CV R² = -0.99)
2. GoalieMonkey (43K products, CV R² = -0.35)
3. BaseballMonkey (56K products, CV R² = -0.01)

---

### 🔵 **PRIORITY 4: Fine-Tune Near-Zero Cases (Low Priority, High Reward)**

**Problem:** Clients very close to positive CV R² but still negative.

**Solution:** Slightly relax regularization or add more features.

**Clients:**
- Revo: -0.32 (close to zero)
- Dungarees: -0.05 (very close)
- ScaffoldMart: -0.29 (close)

**Implementation:**

```python
# For clients with CV R² between -0.5 and 0
if -0.5 <= cv_r2 < 0:
    # Slightly relax regularization
    if dataset_size < 10000:
        # Small: Reduce min_samples_split from 50 to 40
        min_split = 40  # Was 50
        max_d = 5       # Was 4
    elif dataset_size < 50000:
        # Medium: Reduce min_samples_split from 50 to 40
        min_split = 40  # Was 50
        max_d = 9       # Was 8
    
    # Retrain with slightly relaxed parameters
    rf_tuned = RandomForestRegressor(
        n_estimators=n_est,
        max_depth=max_d,
        min_samples_split=min_split,
        min_samples_leaf=min_leaf,
        random_state=42
    )
    rf_tuned.fit(X_train, y_train)
    cv_r2_tuned = cross_val_score(rf_tuned, X_train, y_train, cv=5, scoring='r2').mean()
    
    # Use tuned model if better
    if cv_r2_tuned > cv_r2:
        return rf_tuned, cv_r2_tuned
```

**Expected Impact:**
- Push 2-3 clients from negative to positive CV R²
- Low risk (only for near-zero cases)

---

### 🟣 **PRIORITY 5: Improved Cross-Validation Strategy (Medium Priority)**

**Problem:** 5-fold CV may not be optimal for all dataset sizes.

**Solution:** Adaptive CV folds based on dataset size.

**Implementation:**

```python
from sklearn.model_selection import KFold

# Adaptive CV folds
if dataset_size < 2000:
    cv_folds = 10  # More folds for small datasets (better estimate)
elif dataset_size < 10000:
    cv_folds = 7   # More folds for medium-small datasets
else:
    cv_folds = 5   # Standard for larger datasets

cv = KFold(n_splits=cv_folds, shuffle=True, random_state=42)
cv_scores = cross_val_score(model, X_train, y_train, cv=cv, scoring='r2')
```

**Expected Impact:**
- More reliable CV estimates for small datasets
- Better model selection
- 5-10% improvement in CV R² accuracy

---

## IMPLEMENTATION ROADMAP

### **Week 1: Priority 1 (Adaptive Model Selection)**
- Implement Ridge/Lasso for very small datasets
- Test on Grovemade (192 products)
- Test on Microscope.com (1,434 products)
- **Expected:** Fix extreme overfitting cases

### **Week 2: Priority 2 (Fix Worsened Clients)**
- Investigate GoalieMonkey worsening
- Implement Gradient Boosting for medium datasets
- Test on GoalieMonkey, Chantelle US, BaseballMonkey
- **Expected:** Restore or improve worsened clients

### **Week 3: Priority 3 (Gradient Boosting Rollout)**
- Roll out Gradient Boosting to all medium datasets with overfitting
- Fine-tune near-zero cases
- **Expected:** 20-30% improvement for medium datasets

### **Week 4: Priority 4 & 5 (Optimization)**
- Improve CV strategy
- Fine-tune near-zero cases
- Final testing and validation
- **Expected:** Push 2-3 more clients to positive CV R²

---

## EXPECTED RESULTS AFTER PHASE 2

### **Current State (After Phase 1):**
- Overfitting: 78.9% (15 clients)
- Good Models: 21.1% (4 clients)
- Average CV R²: ~-0.15

### **Target State (After Phase 2):**
- Overfitting: <40% (8-9 clients) - **50% reduction**
- Good Models: >35% (7-8 clients) - **75% increase**
- Average CV R²: ~0.0 to 0.05 - **Significant improvement**

### **Specific Client Targets:**

| Client | Current CV R² | Target CV R² | Method |
|--------|---------------|--------------|--------|
| **Grovemade** | -2.47 | -0.5 to 0.0 | Ridge/Lasso |
| **Chantelle US** | -0.99 | -0.3 to 0.0 | Gradient Boosting |
| **GoalieMonkey** | -0.35 | 0.0 to 0.05 | Gradient Boosting |
| **Microscope.com** | -0.62 | -0.2 to 0.0 | Ridge/Lasso |
| **Revo** | -0.32 | 0.0 to 0.05 | Fine-tuning |
| **Dungarees** | -0.05 | 0.0 to 0.05 | Fine-tuning |

---

## RISK ASSESSMENT

### **Low Risk:**
- ✅ Adaptive model selection (additive, doesn't break existing)
- ✅ Improved CV strategy (just parameter change)
- ✅ Fine-tuning near-zero cases (minimal changes)

### **Medium Risk:**
- ⚠️ Gradient Boosting (new model, needs validation)
- ⚠️ Fixing worsened clients (need to understand root cause)

### **Mitigation:**
- Test on 2-3 clients first before full rollout
- Keep Random Forest as fallback option
- Monitor R² scores (should not decrease significantly)

---

## RECOMMENDATION

**Start with Priority 1 (Adaptive Model Selection):**
1. This addresses the most severe cases (Grovemade, Microscope.com)
2. Low risk (additive changes)
3. High impact (should fix extreme overfitting)

**Then Priority 2 (Fix Worsened Clients):**
1. Critical to restore GoalieMonkey performance
2. Will validate that Phase 2 improvements work

**Finally Priority 3 (Gradient Boosting):**
1. Roll out to all medium datasets
2. Should improve 5-7 additional clients

---

## NEXT STEPS

1. **Review and approve this plan**
2. **Implement Priority 1** (Adaptive Model Selection)
3. **Test on 3 clients:**
   - Grovemade (extreme case)
   - Microscope.com (small dataset)
   - Chantelle US (medium dataset, severe overfitting)
4. **Compare results** with Phase 1
5. **Roll out to all clients** if successful

---

**Estimated Implementation Time:**
- Priority 1: 3-4 hours
- Priority 2: 2-3 hours
- Priority 3: 3-4 hours
- Priority 4 & 5: 2-3 hours
- **Total: 10-14 hours**

---

**Report Generated:** 2025-12-31  
**Based on:** Complete analysis of Phase 1 results



