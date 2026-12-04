# Outlier Capping Analysis - Should We Keep It?

**Date:** 2026-01-02  
**Question:** Why was outlier capping implemented, and is it actually beneficial?

---

## 🔍 CURRENT IMPLEMENTATION

**Location:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`, line ~2600

**Method:** IQR (Interquartile Range) with factor=3
- Lower bound: Q1 - 3×IQR
- Upper bound: Q3 + 3×IQR
- Values outside these bounds are clipped to the bounds

**Applied to:** All numeric features before log transformation

**Example:**
- If Q1 = 100, Q3 = 500, IQR = 400
- Lower bound = 100 - 3×400 = -1100 (clipped to 0 for non-negative values)
- Upper bound = 500 + 3×400 = 1700
- Any value > 1700 gets capped to 1700

---

## 🤔 WHY IT WAS IMPLEMENTED

**Original Reasoning:**
1. **Prevent Overfitting:** Extreme values can cause models to overfit to outliers
2. **Standard ML Practice:** Common preprocessing step in many ML pipelines
3. **Improve Model Stability:** Makes models less sensitive to extreme values
4. **Better Generalization:** Helps models focus on patterns, not anomalies

---

## ⚠️ PROBLEMS WITH OUTLIER CAPPING IN BUSINESS DATA

### 1. **Real Business Signals, Not Errors**
- High-revenue products ($10K+) are REAL and IMPORTANT
- High-conversion products are REAL and IMPORTANT
- These represent actual business opportunities, not data errors

### 2. **Information Loss**
- Capping a $50K revenue product to $1,700 loses critical information
- The model can't learn that some products genuinely perform much better
- Reduces the model's ability to identify high-value opportunities

### 3. **Random Forest is Already Robust**
- Random Forest (our primary model) is naturally robust to outliers
- Tree-based models split on thresholds, not averages
- Outliers don't break Random Forest like they do linear models

### 4. **Log Transformation Already Helps**
- We apply `log1p()` transformation after capping
- Log transformation naturally compresses large values
- This already handles skewness without losing information

### 5. **Factor=3 is Very Lenient**
- Factor=3 means we only cap extreme outliers (beyond 3×IQR)
- But even this can cap legitimate high-performers
- For revenue data, a product with 3×IQR above Q3 might be a star product, not an error

---

## 📊 REAL-WORLD IMPACT

**Example Scenario:**
- Product A: $50,000 revenue (genuine high-performer)
- Product B: $500 revenue (average)
- Product C: $50 revenue (low-performer)

**With Outlier Capping (if cap = $1,700):**
- Product A gets capped to $1,700
- Model sees: A=$1,700, B=$500, C=$50
- Model can't distinguish A as a true high-performer

**Without Outlier Capping:**
- Model sees: A=$50,000, B=$500, C=$50
- Model learns: A is 100× better than B
- Model can identify high-value opportunities

---

## ✅ RECOMMENDATIONS

### Option 1: Remove Outlier Capping Entirely (RECOMMENDED)
**Pros:**
- Preserves all business information
- Random Forest handles outliers naturally
- Log transformation already compresses large values
- Better for identifying high-value opportunities

**Cons:**
- None significant (Random Forest is robust)

**Implementation:**
```python
# Remove this line:
# X_numeric = cap_outliers_iqr(X_numeric, available_numeric, factor=3)

# Keep only log transformation:
for col in X_numeric.columns:
    X_numeric[col] = np.log1p(X_numeric[col].astype(float).fillna(0))
```

---

### Option 2: Selective Capping (Only Non-Business Features)
**Approach:**
- Don't cap revenue, conversions, or conversion value
- Only cap technical features (impressions, clicks, etc.) if needed

**Implementation:**
```python
# Define features to cap vs. preserve
features_to_cap = ['Impressions', 'Clicks', 'CTR (%)', 'Avg CPC (USD)']
features_to_preserve = ['Conversion Value (USD)', 'Conversions', 'GA4 Revenue', 'GA4 Purchases']

# Only cap non-business features
X_numeric_capped = cap_outliers_iqr(
    X_numeric[features_to_cap], 
    features_to_cap, 
    factor=3
)
X_numeric = pd.concat([X_numeric_capped, X_numeric[features_to_preserve]], axis=1)
```

---

### Option 3: More Lenient Capping (Factor=5 or 6)
**Approach:**
- Keep capping but make it much more lenient
- Only cap truly extreme outliers (beyond 5-6×IQR)

**Implementation:**
```python
# Use factor=5 instead of factor=3
X_numeric = cap_outliers_iqr(X_numeric, available_numeric, factor=5)
```

**Pros:**
- Still prevents extreme outliers from dominating
- Preserves more business information

**Cons:**
- Still loses some information
- Adds complexity

---

### Option 4: Remove Capping, Add Robust Scaling
**Approach:**
- Remove outlier capping
- Use RobustScaler instead of StandardScaler
- RobustScaler uses median and IQR, naturally robust to outliers

**Implementation:**
```python
# Remove outlier capping
# Use RobustScaler instead of StandardScaler
from sklearn.preprocessing import RobustScaler
scaler = RobustScaler()  # Instead of StandardScaler()
```

---

## 🎯 RECOMMENDED ACTION

**Remove outlier capping entirely** because:

1. **Random Forest is robust:** Tree-based models handle outliers naturally
2. **Business signals matter:** High-revenue products are real opportunities
3. **Log transformation helps:** Already compresses large values
4. **Information preservation:** Don't lose critical business insights
5. **Simpler is better:** Less preprocessing = less chance of errors

**If we need outlier handling:**
- Use RobustScaler instead of StandardScaler
- Or use selective capping (only technical features, not business metrics)

---

## 📈 EXPECTED IMPACT

**If we remove outlier capping:**
- ✅ Better identification of high-value products
- ✅ More accurate revenue predictions for star products
- ✅ Better feature importance (high-revenue features won't be suppressed)
- ✅ Potentially better CV R² (if outliers are real patterns, not noise)
- ⚠️ Slightly more variance in predictions (but Random Forest handles this)

**If we keep outlier capping:**
- ❌ Loss of information about high-performers
- ❌ Model can't learn true high-value patterns
- ❌ Reduced ability to identify investment opportunities
- ✅ Slightly more stable predictions (but at cost of information)

---

## 🧪 TESTING PLAN

1. **Remove outlier capping** from current code
2. **Re-run analysis** on sample clients (HockeyMonkey, Revo)
3. **Compare results:**
   - CV R² scores (should improve or stay same)
   - Feature importance (should better reflect high-revenue features)
   - Prediction accuracy for high-revenue products
4. **If results are worse:** Consider Option 2 (selective capping) or Option 3 (more lenient)

---

## 💡 CONCLUSION

**Outlier capping was implemented following standard ML practices, but it may not be appropriate for business/e-commerce data where "outliers" are often real, valuable signals.**

**Recommendation: Remove outlier capping and let Random Forest + log transformation handle the data naturally.**

---

**Document Version:** 1.0  
**Last Updated:** 2026-01-02  
**Status:** Recommendation for review



