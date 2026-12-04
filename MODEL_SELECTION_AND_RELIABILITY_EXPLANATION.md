# Model Selection and Reliability Measures - Complete Explanation

## 📊 Overview: How Models Are Selected and Used

### Two Types of Models in Our System:

1. **Spend-Revenue Relationship Models** (7 models tested per brand/product)
   - Purpose: Predict revenue from spend
   - Used for: Money calculations (Required_Spend, Expected_Revenue)
   - Selection: Best model chosen per brand/product (lowest AIC)

2. **COS Drivers Model** (1 model for all data)
   - Purpose: Predict Actual_COS from features
   - Used for: Understanding what drives COS
   - Selection: Best feature selection method (highest R²)

---

## 🔬 SPEND-REVENUE RELATIONSHIP MODELS

### How Many Models Do We Test?

**For EACH brand/product, we test 7 different model types:**

1. **Linear**: `Revenue = a * Spend + b`
2. **Quadratic**: `Revenue = a * Spend² + b * Spend + c`
3. **Logarithmic**: `Revenue = a * ln(Spend) + b`
4. **Power Law**: `Revenue = a * Spend^b`
5. **Exponential Decay**: `Revenue = a * (1 - exp(-b * Spend))` [Saturation]
6. **Hill Function**: `Revenue = (Vmax * Spend) / (Km + Spend)` [Michaelis-Menten]
7. **Sigmoid**: `Revenue = a / (1 + exp(-b * (Spend - c)))` [S-Curve]

### Selection Process (Per Brand/Product):

```
Step 1: Test all 7 models
   ↓
Step 2: Validate each model
   - R² >= 0.15 (explains at least 15% variance)
   - p-value < 0.05 (statistically significant) OR no p-value (non-linear models)
   - n >= 8 observations (for brand-specific models)
   - No negative slopes (revenue must increase with spend)
   - No unrealistic coefficients
   - No overfitting (n < 5 with R² > 0.95 = REJECTED)
   ↓
Step 3: Calculate reliability score for valid models
   - R² score: 0-50 points
   - Statistical significance: 0-30 points
   - Sample size: 0-20 points
   ↓
Step 4: Select BEST model (lowest AIC from valid models only)
   - AIC = Akaike Information Criterion (lower is better)
   - Balances model fit with complexity
   ↓
Step 5: Store ONE model per brand/product
```

### Which Model Is Used for Each Product?

**Answer: ONE model per product/brand - the BEST selected model**

- We test all 7 models
- We validate each one
- We select the BEST (lowest AIC) from valid models
- We store and use ONLY that one model for calculations

**Example from reports:**
- **Brunschwig & Fils**: Selected LINEAR model (AIC=94.17, R²=0.6089, p=0.0223)
- **Caskata**: Selected EXPONENTIAL_DECAY model (AIC=149.19, R²=0.1566)
- **Dovetail Furniture**: Selected POWER_LAW model (AIC=295.09, R²=0.3260)

### Model Hierarchy (Which Model Is Used):

1. **Brand-specific model** (if available and valid)
   - Requires: n >= 8 observations
   - Most specific, best fit for that brand

2. **Category-specific model** (if brand model not available)
   - Requires: n >= 8 observations for that category
   - Good fit for brands in same category

3. **Global fallback model** (if brand/category models not available)
   - Uses all data combined
   - Less specific but still statistically valid

4. **Squared fallback** (if no statistical models available)
   - Simple relationship: `Spend = (Target_COS / Actual_COS)² * Current_Spend`
   - Used only when statistical models fail

---

## 📈 RELIABILITY MEASURES

### 1. Reliability Score (0-100 points)

**Formula:**
```
Reliability Score = R² Score + P-Value Score + Sample Size Score
```

**Scoring Breakdown:**

#### R² Score (0-50 points):
- R² >= 0.80: **50 points**
- R² >= 0.60: **45 points**
- R² >= 0.40: **35 points**
- R² >= 0.30: **30 points**
- R² >= 0.20: **20 points**
- R² >= 0.15: **10 points** (minimum to pass validation)
- R² < 0.15: **0 points** (model rejected)

#### Statistical Significance Score (0-30 points):
- p-value < 0.05: **30 points** (statistically significant)
- p-value < 0.10: **20 points** (marginally significant)
- p-value >= 0.10: **10 points** (not significant, but model passed validation)
- No p-value (non-linear models): **10-28 points** (based on R²)

#### Sample Size Score (0-20 points):
- n >= 50: **20 points**
- n >= 20: **18 points**
- n >= 15: **16 points**
- n >= 10: **14 points**
- n >= 8: **12 points** (minimum for brand-specific models)
- n < 8: **0 points** (model rejected for brand-specific)

### 2. Reliability Status

**Based on total score:**
- **Reliable**: Score >= 60
  - High R² (>= 0.30) + significant (p < 0.05) + good sample size (n >= 8)
- **Moderate**: Score >= 40
  - Moderate R² (0.15-0.30) + borderline significance + minimum sample size
- **Unreliable**: Score < 40
  - Low R² (< 0.15) OR not significant OR insufficient data

### 3. P-Values

**What are p-values?**
- Probability that the relationship is due to chance
- p < 0.05 = statistically significant (95% confidence)
- p < 0.10 = marginally significant (90% confidence)
- p >= 0.10 = not statistically significant

**How we use p-values:**
- **Linear/Logarithmic models**: Require p < 0.05 for validation
- **Non-linear models** (quadratic, power_law, exponential_decay, hill_function, sigmoid): No p-value available (non-parametric), so we use R² and AIC instead

**From reports:**
- Models with p-value shown: Linear, Logarithmic (parametric models)
- Models without p-value: Quadratic, Power Law, Exponential Decay, Hill Function, Sigmoid (non-parametric models)

---

## ✅ VALIDATION CRITERIA (Why Models Are Rejected)

### Brand-Specific Models (Stricter Requirements):

1. **Insufficient data**: n < 8 observations → **REJECTED**
2. **Very low R²**: R² < 0.15 → **REJECTED** (explains <15% variance)
3. **Not statistically significant**: p > 0.05 (for linear/log models) → **REJECTED**
4. **Negative slope**: Revenue decreases with spend → **REJECTED**
5. **Unrealistic coefficients**: |a| > 1e10 or |b| > 10 → **REJECTED**
6. **Overfitting**: n < 5 with R² > 0.95 → **REJECTED**
7. **Quadratic monotonicity**: Revenue decreases at low spend → **REJECTED**

### Global Models (Less Strict Requirements):

- Same validation rules, but:
- Can use models with lower R² if they're the best available
- Used as fallback when brand-specific models aren't available

---

## 🎯 HOW MODELS ARE APPLIED IN CALCULATIONS

### For Each Product/Brand:

1. **Check if brand-specific model exists**
   - If yes → Use that model
   - If no → Check category-specific model
   - If no → Use global model
   - If no → Use squared fallback

2. **Apply the selected model** to calculate:
   - **Underspenders**: `Expected_Revenue = model(Required_Spend)`
   - **Overspenders**: `Required_Spend = inverse_model(Target_Revenue)`

3. **Store which model was used** in `Spend_Revenue_Model_Used` column:
   - Example: `"linear (brand)"`, `"power_law (category)"`, `"exponential_decay (global)"`, `"squared (fallback)"`

### Example from Code:

```python
# For each underspender brand:
if brand_str in models_by_brand:
    best_model = models_by_brand[brand_str]  # Use brand-specific model
    model_source = 'brand'
elif category_str in models_by_category:
    best_model = models_by_category[category_str]  # Use category-specific model
    model_source = 'category'
elif global_model:
    best_model = global_model  # Use global model
    model_source = 'global'
else:
    # Use squared fallback
    model_source = 'fallback'

# Apply the model based on type:
if model_type == 'linear':
    expected_revenue = a * required_spend + b
elif model_type == 'power_law':
    expected_revenue = a * (required_spend ^ b)
# ... etc for all 7 model types
```

---

## 📊 RELIABILITY MEASURES IN REPORTS

### What You See in Reports:

1. **Model Reliability Status**:
   - `Model_Reliability_Status`: "Reliable", "Moderate", or "Unreliable"
   - Based on reliability score (0-100)

2. **Calculation Reliability**:
   - `Calculation_Reliability`: "Reliable", "Moderate", or "Unreliable"
   - Combines model reliability + data quality checks

3. **Reliability Diagnostic**:
   - `Reliability_Diagnostic`: Detailed reasons why calculation is unreliable/moderate
   - Example: "Model reliability: Unreliable (R² may be < 0.30, or n < 8, or p > 0.05)"

4. **Spend_Revenue_Model_Used**:
   - Shows which model was used: `"linear (brand)"`, `"power_law (category)"`, etc.

### Example from Statistical Reports:

```
BRAND: Brunschwig & Fils
Observations: 8
Selected Model: LINEAR (AIC = 94.17)
R²: 0.6089
p-value: 0.0223 (statistically significant)
Reliability: Reliable (score >= 60)
```

---

## 🔍 ARE THE MODELS THE BEST SELECTED?

### Yes! Here's Why:

1. **We test ALL 7 model types** for each brand/product
2. **We validate each model** (R², p-value, sample size, business logic)
3. **We select the BEST** (lowest AIC from valid models)
4. **AIC balances fit and complexity**:
   - Lower AIC = better model
   - Penalizes overfitting (too many parameters)
   - Rewards good fit with reasonable complexity

### Selection Criteria Priority:

1. **First**: Model must pass validation (R² >= 0.15, p < 0.05, n >= 8, etc.)
2. **Second**: Among valid models, select lowest AIC
3. **Third**: Calculate reliability score to assess quality

### Why Not Use All Models?

**We use ONE model per brand/product because:**
- Each model makes different predictions
- We need ONE consistent prediction for calculations
- AIC tells us which model is statistically best
- Using multiple models would create confusion (which prediction to use?)

### Why Not Use the Model with Highest R²?

**AIC is better than R² alone because:**
- R² always increases with more parameters (overfitting risk)
- AIC penalizes complexity (prevents overfitting)
- Example: Quadratic might have R²=0.95 but AIC=200, Linear might have R²=0.60 but AIC=150
- Lower AIC = better balance of fit and simplicity

---

## 📋 SUMMARY: Model Selection Flow

### For Each Brand/Product:

```
1. Test 7 models (linear, quadratic, logarithmic, power_law, exponential_decay, hill_function, sigmoid)
   ↓
2. Validate each model:
   - R² >= 0.15? ✅
   - p < 0.05 (if applicable)? ✅
   - n >= 8? ✅
   - No negative slopes? ✅
   - No unrealistic coefficients? ✅
   - No overfitting? ✅
   ↓
3. Calculate reliability score for valid models (0-100)
   ↓
4. Select BEST model (lowest AIC from valid models)
   ↓
5. Store ONE model per brand/product
   ↓
6. Use that model for money calculations
```

### For Money Calculations:

```
For each product/brand:
1. Check brand-specific model → Use if available
2. Check category-specific model → Use if brand not available
3. Check global model → Use if category not available
4. Use squared fallback → Only if no statistical models available
```

---

## 🎯 KEY TAKEAWAYS

1. **We test 7 models per brand/product** - comprehensive testing
2. **We select the BEST model** - lowest AIC from valid models
3. **We use ONE model per product** - consistent predictions
4. **Reliability measures** - R², p-value, sample size, reliability score
5. **Validation ensures quality** - only valid models are used
6. **Transparency** - reports show which model was used and why

---

## 📊 Current Reliability Status (From Reports)

### Daniel House Club:
- **7 brands** with sufficient data (n >= 8)
- **65 brands** use global fallback (n < 8)
- Selected models: Linear (2), Power Law (4), Exponential Decay (1)

### GroveMade:
- **23 brands** with sufficient data (n >= 8)
- **26 brands** use global fallback (n < 8)
- Selected models: Linear (8), Power Law (5), Exponential Decay (6), Sigmoid (2), Logarithmic (1), Hill Function (1)

### Simply Seattle:
- **26 brands** with sufficient data (n >= 8)
- **24 brands** use global fallback (n < 8)
- Selected models: Linear (9), Power Law (4), Exponential Decay (3), Sigmoid (3), Hill Function (1), Quadratic (1), Logarithmic (1)

---

## ✅ CONCLUSION

**Yes, the models are the best selected:**
- ✅ We test all 7 model types
- ✅ We validate each model rigorously
- ✅ We select the best (lowest AIC) from valid models
- ✅ We use ONE model per product (the best one)
- ✅ We have comprehensive reliability measures (R², p-value, reliability score)
- ✅ We're transparent about which model was used and why

**The selection process is statistically sound and follows best practices!**
