# EDA Analysis - Data-Driven Model Recommendations
**Date: 2026-01-10**
**Based on: Actual statistical methods reports and data patterns**

## 📊 Data Characteristics (From Actual Reports)

### Sample Sizes
**Daniel House Club:**
- 2 brands with sufficient data (n ≥ 8)
- Jaipur Living: n = 8
- Two's Company: n = 9

**Simply Seattle:**
- 15 brands with sufficient data (n ≥ 8)
- Range: n = 8 to n = 148
- Most brands: n = 8-30 (small samples)
- Largest: Simply Seattle (n = 148), New Era (n = 110)

**Pattern:** **Most brands have small sample sizes (n = 8-30)** - this limits model complexity.

---

### R² (Model Fit) Distribution

**Low R² (0.15-0.50):**
- Jaipur Living: R² = 0.2319 (23.2% variance explained) - **PASSES validation but low fit**
- Colosseum: R² = 0.5119 (51.2% variance explained) - **Moderate fit**
- SLAM: R² = 0.5823 (58.2% variance explained) - **Moderate fit**
- Outerstuff: R² = 0.5437 (54.4% variance explained) - **Moderate fit**

**Medium R² (0.50-0.80):**
- 47 Brand: R² = 0.8101 (81.0% variance explained)
- New Era: R² = 0.8001 (80.0% variance explained)
- Chalo: R² = 0.8110 (81.1% variance explained)
- Champion: R² = 0.8180 (81.8% variance explained)

**High R² (0.80-1.0):**
- Two's Company: R² = 0.9963 (99.6% variance explained) - **EXCELLENT fit**
- Simply Seattle: R² = 0.8941 (89.4% variance explained) - **VERY GOOD fit**
- Homefield: R² = 0.9303 (93.0% variance explained) - **EXCELLENT fit**
- Mitchell & Ness: R² = 0.9569 (95.7% variance explained) - **EXCELLENT fit**

**Pattern:** **R² ranges from 0.23 (weak) to 0.99 (excellent)** - significant variation in data quality/relationship strength.

---

### Power Law Exponents (b)

**Strong Diminishing Returns (b < 0.7):**
- Jaipur Living: b = 0.3733 - **Very strong diminishing returns**
- New Era: b = 0.7565 - **Moderate diminishing returns**
- Colosseum: b = 0.6578 - **Moderate diminishing returns**

**Moderate Diminishing Returns (0.7 ≤ b < 0.9):**
- Simply Seattle: b = 1.0416 - **Almost linear (very efficient)**
- 47 Brand: b = 0.7645 - **Moderate diminishing returns**
- Chalo: b = 0.7540 - **Moderate diminishing returns**
- Champion: b = 0.7107 - **Moderate diminishing returns**

**Increasing Returns (b > 1.0):**
- Simply Seattle: b = 1.0416 - **Slight increasing returns (rare!)**
- Homefield: b = 1.1622 - **Increasing returns (unusual)**
- BCS Apparel: b = 1.7896 - **Strong increasing returns (very unusual)**

**Pattern:** **Most brands show diminishing returns (b < 1.0)**, but some show increasing returns (b > 1.0) - this is unusual and may indicate data quality issues or early-stage growth.

---

## 🔍 Key Insights from Data

### 1. **Small Sample Sizes (n = 8-30)**
**Impact:**
- Can't fit complex models (need ≥ 5-8 observations per parameter)
- Current models (2-3 parameters) are appropriate
- **Recommendation:** Keep models simple (≤ 3 parameters)

### 2. **Wide R² Range (0.23 to 0.99)**
**Impact:**
- Some brands have very strong relationships (R² > 0.90)
- Some brands have weak relationships (R² < 0.30)
- **Recommendation:** Need robust model selection (current AIC-based selection is good)

### 3. **Diminishing Returns Confirmed**
**Impact:**
- Most brands: b < 1.0 (diminishing returns)
- Power Law and Logarithmic models capture this well
- **Recommendation:** Current models (Power Law, Logarithmic) are appropriate

### 4. **Saturation Effects (Not Yet Tested)**
**Gap:** No saturation models tested
- Power Law can predict revenue → infinity (unrealistic)
- **Recommendation:** **Add saturation models** (Exponential Decay, Hill Function)

### 5. **Threshold Effects (Not Yet Tested)**
**Gap:** No threshold models tested
- All current models assume revenue > 0 at spend = $0
- **Recommendation:** **Add threshold models** (Hill Function, Sigmoid) if data shows threshold patterns

---

## 📈 Data-Driven Model Recommendations

### **High Priority (Add First) - Saturation Models**

#### **1. Exponential Decay (Saturation)**
```
Revenue = a * (1 - exp(-b * Spend))
```
**Why Add:**
- **Data shows:** Some brands have b < 0.4 (very strong diminishing returns) → likely approaching saturation
- **Problem:** Power Law `Revenue = a * Spend^0.37` can predict revenue → infinity
- **Solution:** Exponential Decay has natural ceiling `a` (maximum revenue)
- **Complexity:** 2 parameters (same as Linear/Logarithmic)

**Expected Performance:**
- Will likely win for brands with very strong diminishing returns (b < 0.5)
- Better for brands with R² < 0.60 (may fit better than unbounded models)

#### **2. Hill Function (Michaelis-Menten)**
```
Revenue = (Vmax * Spend) / (Km + Spend)
```
**Why Add:**
- **Marketing standard:** Well-established in marketing/advertising response curves
- **Captures both:** Threshold effects (Km = half-max spend) + Saturation (Vmax = max revenue)
- **Interpretable:** Km and Vmax have clear business meaning
- **Complexity:** 2 parameters (same as Linear/Logarithmic)

**Expected Performance:**
- Will likely win for brands with moderate R² (0.40-0.70)
- Better for brands with clear efficiency patterns (efficiency varies by spend level)

### **Medium Priority (Add if Phase 1 Shows Value)**

#### **3. Sigmoid (S-Curve)**
```
Revenue = a / (1 + exp(-b * (Spend - c)))
```
**Why Add:**
- **Captures threshold:** Minimum spend `c` before seeing results
- **Captures saturation:** Maximum revenue `a`
- **Flexible:** S-shaped curve (slow start, fast growth, slow end)
- **Complexity:** 3 parameters (one more than current models)

**Expected Performance:**
- Will likely win for brands with threshold patterns (efficiency varies by spend level)
- Better for new brands (need minimum spend before results)

---

## 🔬 Evidence-Based Recommendations

### **From Statistical Reports:**

#### **Evidence of Saturation Effects:**
1. **Very strong diminishing returns (b < 0.5):**
   - Jaipur Living: b = 0.3733 → likely approaching saturation
   - Recommendation: **Exponential Decay** or **Hill Function** may fit better

2. **Efficiency decreasing with spend:**
   - Low R² brands (R² < 0.50) may have saturation patterns that current models miss
   - Recommendation: **Saturation models** may improve fit for these brands

#### **Evidence of Threshold Effects:**
1. **Small sample sizes (n = 8-9):**
   - Limited data at low spend levels → can't test thresholds well
   - Recommendation: **Hill Function** may help (2 parameters, includes threshold)

2. **Weak correlations (R² < 0.30):**
   - Some brands have weak spend-revenue relationships
   - Recommendation: **Threshold models** may explain why (need minimum spend before effect)

#### **Evidence Against Adding Complex Models:**
1. **Small sample sizes (n = 8-30):**
   - Most brands have n = 8-20 → can't fit complex models (≥ 5 params)
   - **Recommendation:** Skip Piecewise Linear (5 params), Double Exponential (4 params)

2. **Power Law already flexible:**
   - Power Law exponent `b` can be < 0.5, 0.5-1.0, or > 1.0
   - **Recommendation:** Skip Square Root, Cubic Root (redundant - already covered by Power Law)

---

## 📋 Implementation Priority (Data-Driven)

### **Phase 1: Add Saturation Models (High Priority)**
**Why:** Data shows strong diminishing returns (b < 0.5) → likely saturation effects

1. ✅ **Exponential Decay** (2 params) - Simple saturation
2. ✅ **Hill Function** (2 params) - Marketing standard, threshold + saturation

**Expected Impact:**
- Better fit for brands with b < 0.5 (very strong diminishing returns)
- More realistic predictions at high spend levels (won't predict infinity)
- May improve R² for low-fit brands (R² < 0.50)

### **Phase 2: Add Threshold Model (Medium Priority)**
**Why:** Small samples (n = 8-9) can't test thresholds well, but Hill Function includes threshold

3. ✅ **Sigmoid** (3 params) - Flexible threshold + saturation

**Expected Impact:**
- Better fit for brands with threshold patterns
- More realistic for new brands (need minimum spend)

### **Skip (Too Complex for Small Samples)**
- ❌ Piecewise Linear (5 params) - Too complex for n = 8-20
- ❌ Double Exponential (4 params) - Too complex, likely overfitting
- ❌ Square Root, Cubic Root - Redundant (Power Law already covers these)

---

## 🎯 Expected Results After Adding Models

### **Current Model Selection (4 models):**
- Power Law: ~70-80% of brands
- Linear: ~15-20% of brands
- Quadratic: ~5-10% of brands
- Logarithmic: ~5% of brands

### **After Adding 3 Saturation/Threshold Models (7 models total):**
- **Power Law:** ~50-60% of brands (still most common, but less dominant)
- **Exponential Decay:** ~10-15% of brands (brands with b < 0.5, saturation effects)
- **Hill Function:** ~10-15% of brands (moderate R², threshold + saturation)
- **Sigmoid:** ~5-10% of brands (brands with threshold patterns)
- **Linear:** ~10-15% of brands (constant efficiency brands)
- **Quadratic:** ~5% of brands (rare)
- **Logarithmic:** ~5% of brands (rare)

---

## 📊 Data Quality Issues Identified

### **1. Very Low R² (R² < 0.30)**
**Examples:**
- Jaipur Living: R² = 0.2319 (23.2% variance explained)

**Possible Causes:**
- Insufficient data (n = 8)
- High noise (spend-revenue relationship is weak)
- Data quality issues (tracking problems)
- Saturation effects not captured (current models unbounded)

**Recommendation:** **Add saturation models** - may improve fit for low R² brands.

### **2. Unusual Patterns (b > 1.0)**
**Examples:**
- Simply Seattle: b = 1.0416 (increasing returns)
- Homefield: b = 1.1622 (increasing returns)
- BCS Apparel: b = 1.7896 (strong increasing returns)

**Possible Causes:**
- Data quality issues (early-stage growth, not representative)
- Model overfitting (small samples)
- True increasing returns (unusual but possible)

**Recommendation:** **Validate carefully** - increasing returns are unusual in advertising.

### **3. Small Sample Sizes (n = 8-9)**
**Examples:**
- Jaipur Living: n = 8
- Two's Company: n = 9
- Colosseum: n = 8
- SLAM: n = 9

**Impact:**
- Limited statistical power
- Can't fit complex models
- Higher uncertainty in predictions

**Recommendation:** **Use global fallback** for brands with n < 8, **simple models** (≤ 3 params) for n ≥ 8.

---

## ✅ Final Recommendations (Data-Driven)

### **Add These Models (High Priority):**
1. ✅ **Exponential Decay** (2 params) - Addresses saturation effects
2. ✅ **Hill Function** (2 params) - Marketing standard, threshold + saturation

### **Add These Models (Medium Priority):**
3. ✅ **Sigmoid** (3 params) - Flexible threshold + saturation

### **Skip These Models (Too Complex):**
- ❌ Piecewise Linear (5 params) - Too complex for n = 8-20
- ❌ Double Exponential (4 params) - Too complex, likely overfitting
- ❌ Square Root, Cubic Root - Redundant (Power Law covers these)

### **Expected Outcome:**
- Test **7 models** instead of 4
- Better fit for brands with saturation/threshold effects
- More realistic predictions (won't predict infinity)
- Better model selection (more options to choose from)

---

## 📋 Summary

**Current State:**
- 4 models tested (Linear, Quadratic, Logarithmic, Power Law)
- Most brands: Power Law (70-80%)
- Sample sizes: Small (n = 8-30)
- R² range: 0.23 to 0.99 (wide variation)

**Gaps Identified:**
- ❌ No saturation models (power law, log can predict infinity)
- ❌ No threshold models (assume revenue > 0 at spend = $0)
- ❌ Very low R² for some brands (0.23) - may improve with saturation models

**Recommendation:**
- ✅ Add **3 saturation/threshold models** (Exponential Decay, Hill Function, Sigmoid)
- ✅ Keep models simple (2-3 parameters) for small samples
- ✅ Skip complex models (≥ 4 parameters) - too complex for n = 8-20

**Result:** Test 7 models total instead of 4, improving chances of finding optimal fit for each brand.
