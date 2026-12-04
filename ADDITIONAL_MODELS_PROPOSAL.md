# Additional Models to Compare - Proposal
**Date: 2026-01-10**

## Current Models (4)
1. Linear: `Revenue = a * Spend + b`
2. Quadratic: `Revenue = a * Spend² + b * Spend + c`
3. Logarithmic: `Revenue = a * ln(Spend) + b`
4. Power Law: `Revenue = a * Spend^b`

## Data Characteristics
- **Small sample sizes**: n = 8-20 for most brands
- **Need interpretability**: Not black box ML (need formulas)
- **Need extrapolation**: Predict revenue at higher spend levels
- **Need derivatives**: Calculate marginal revenue per dollar
- **Advertising-specific**: Diminishing returns, saturation effects, threshold effects

---

## 🎯 Recommended Additional Models

### **Category 1: Saturation Models (High Priority)**
These models capture the **ceiling effect** - maximum revenue possible at very high spend levels.

#### **1. Exponential Decay (Saturation)**
```
Revenue = a * (1 - exp(-b * Spend))
```
- **Shape**: Starts at 0, curves up, flattens to ceiling `a`
- **Why**: More realistic than unbounded models (power law, logarithmic can go to infinity)
- **Parameters**: 2 (a = max revenue, b = decay rate)
- **Use Case**: Brands with clear revenue ceiling
- **Advantage**: Has natural ceiling (a), prevents unrealistic predictions
- **Example**: If a = $100,000 and b = 0.001, then at $1000 spend → ~$63K revenue, at $5000 spend → ~$99K revenue

#### **2. Hill Function (Michaelis-Menten)**
```
Revenue = (Vmax * Spend) / (Km + Spend)
```
- **Shape**: S-curve with threshold and saturation
- **Why**: **Common in marketing/advertising** response curves
- **Parameters**: 2 (Vmax = max revenue, Km = half-max spend)
- **Use Case**: Models both threshold (Km) and saturation (Vmax) effects
- **Advantage**: Well-established in marketing science, interpretable parameters
- **Example**: If Vmax = $100K and Km = $1000, then at $1000 spend → $50K revenue (half-max), at $5000 spend → $83K revenue

#### **3. Sigmoid (S-Curve)**
```
Revenue = a / (1 + exp(-b * (Spend - c)))
```
- **Shape**: S-shaped curve (slow start, fast growth, slow end)
- **Why**: Models threshold effects (minimum spend before effect) + saturation
- **Parameters**: 3 (a = max revenue, b = growth rate, c = threshold spend)
- **Use Case**: Brands that need minimum spend before seeing results
- **Advantage**: Captures threshold effects (c parameter)
- **Example**: If a = $100K, b = 0.001, c = $500, then at $500 spend → $50K (threshold), at $2000 spend → $82K

---

### **Category 2: Flexible Growth Models (Medium Priority)**

#### **4. Gompertz**
```
Revenue = a * exp(-b * exp(-c * Spend))
```
- **Shape**: S-shaped with asymmetric growth (faster early, slower late)
- **Why**: Common in marketing response modeling, flexible growth patterns
- **Parameters**: 3 (a = max revenue, b = growth delay, c = growth rate)
- **Use Case**: Brands with asymmetric growth (faster initial, slower saturation)
- **Advantage**: More flexible than sigmoid, captures asymmetric patterns
- **Note**: More complex, may need more data (n ≥ 10)

#### **5. Exponential Growth with Power Decay**
```
Revenue = a * (1 - exp(-b * Spend^c))
```
- **Shape**: Flexible saturation curve
- **Why**: Combines power law flexibility with saturation
- **Parameters**: 3 (a = max revenue, b = scale, c = power)
- **Use Case**: Brands with flexible saturation patterns
- **Advantage**: More flexible than simple exponential decay (power parameter c)
- **Note**: More complex, may need more data (n ≥ 10)

---

### **Category 3: Threshold/Threshold Models (Low Priority - Complex)**

#### **6. Piecewise Linear (2-Segment)**
```
Revenue = {
    a1 * Spend + b1  if Spend < threshold
    a2 * Spend + b2  if Spend >= threshold
}
```
- **Shape**: Two different slopes (e.g., efficient spend vs inefficient spend)
- **Why**: Models threshold effects (e.g., spend < $1000 efficient, > $1000 less efficient)
- **Parameters**: 4 (a1, b1, a2, b2) + 1 threshold (fitted)
- **Use Case**: Brands with clear efficiency breakpoints
- **Advantage**: Very interpretable (clear threshold)
- **Disadvantage**: Complex to fit (5 parameters), may need n ≥ 15
- **Note**: Would require optimization to find threshold

#### **7. Double Exponential (Bi-exponential)**
```
Revenue = a * (1 - exp(-b * Spend)) + c * (1 - exp(-d * Spend))
```
- **Shape**: Two saturation curves combined
- **Why**: Models two different response mechanisms (e.g., immediate + long-term)
- **Parameters**: 4 (a, b, c, d)
- **Use Case**: Brands with dual response mechanisms
- **Disadvantage**: Very complex (4 parameters), likely overfitting with n = 8-20
- **Recommendation**: **Skip** (too complex for small samples)

---

### **Category 4: Enhanced Current Models (Low Priority)**

#### **8. Square Root (Subset of Power Law)**
```
Revenue = a * sqrt(Spend) + b
```
- **Shape**: Diminishing returns (power law with b = 0.5)
- **Why**: Special case of power law (b = 0.5), may fit better than full power law
- **Parameters**: 2 (a, b)
- **Use Case**: Brands with square-root-like diminishing returns
- **Advantage**: Simpler than power law (fixed exponent)
- **Disadvantage**: Less flexible than power law (can't adjust exponent)
- **Note**: Probably redundant if power law is already tested

#### **9. Cubic Root (Subset of Power Law)**
```
Revenue = a * (Spend)^(1/3) + b
```
- **Shape**: Stronger diminishing returns than square root
- **Why**: Another fixed-exponent option
- **Parameters**: 2 (a, b)
- **Note**: Probably redundant - power law already covers this

---

## 🎯 Recommended Implementation Priority

### **Phase 1: High Priority (Add First)**
**Add these 3 models** - they address key gaps in current models:

1. ✅ **Exponential Decay (Saturation)**
   - Addresses: Unbounded predictions (power law, log can go to infinity)
   - Realistic: Has natural ceiling
   - Simple: 2 parameters (same as linear, logarithmic)

2. ✅ **Hill Function (Michaelis-Menten)**
   - Addresses: Threshold effects + saturation (current models don't have thresholds)
   - Established: Well-known in marketing science
   - Simple: 2 parameters (same as linear, logarithmic)
   - **Best fit for advertising data**

3. ✅ **Sigmoid (S-Curve)**
   - Addresses: Threshold effects (minimum spend before effect)
   - Flexible: Models slow start, fast growth, saturation
   - Moderate: 3 parameters (one more than current models)

### **Phase 2: Medium Priority (Add if Phase 1 shows value)**
**Add these 2 models** - if saturation models perform well:

4. **Gompertz**
   - More flexible than sigmoid (asymmetric growth)
   - 3 parameters (same complexity as sigmoid)

5. **Exponential Growth with Power Decay**
   - Combines power law flexibility with saturation
   - 3 parameters (same complexity as sigmoid)

### **Phase 3: Skip (Too Complex for Small Samples)**
- **Piecewise Linear**: Too complex (5 parameters) for n = 8-20
- **Double Exponential**: Too complex (4 parameters), likely overfitting
- **Square Root / Cubic Root**: Redundant (power law already covers these)

---

## 📊 Comparison: Current vs Proposed Models

### **Current Models Coverage:**
- ✅ Constant returns: Linear
- ✅ Diminishing returns: Logarithmic, Power Law (b < 1)
- ✅ Variable returns: Quadratic
- ❌ **Saturation effects**: NOT COVERED (power law, log go to infinity)
- ❌ **Threshold effects**: NOT COVERED (no minimum spend before effect)

### **Proposed Models Coverage:**
- ✅ Saturation effects: Exponential Decay, Hill Function, Sigmoid, Gompertz
- ✅ Threshold effects: Sigmoid, Hill Function (Km parameter)
- ✅ Diminishing returns: All saturation models (natural diminishing returns)
- ✅ Flexible growth: Gompertz, Exponential Growth with Power Decay

---

## 🔍 Why These Models Fit Your Data

### **1. Advertising Has Saturation Effects**
- **Current problem**: Power law `Revenue = a * Spend^0.7` predicts revenue → infinity as spend → infinity
- **Reality**: Revenue has a ceiling (market size, brand awareness limits)
- **Solution**: Exponential Decay, Hill Function, Sigmoid all have natural ceilings

### **2. Advertising Has Threshold Effects**
- **Current problem**: All current models assume revenue > 0 even at spend = $0
- **Reality**: Some brands need minimum spend before seeing results (awareness threshold)
- **Solution**: Sigmoid (c parameter = threshold), Hill Function (Km parameter = threshold)

### **3. Small Sample Sizes (n = 8-20)**
- **Constraint**: Need models with ≤ 3 parameters (avoid overfitting)
- **Good**: Exponential Decay (2), Hill Function (2), Sigmoid (3)
- **Avoid**: Piecewise Linear (5), Double Exponential (4)

### **4. Need Interpretability**
- **Current models**: All have interpretable formulas ✅
- **Proposed models**: All have interpretable formulas ✅
- **Avoid**: Machine Learning (Random Forest, XGBoost) - black box ❌

---

## 📋 Implementation Recommendations

### **Immediate (High Value, Low Risk)**
Add these 3 models first:
1. **Exponential Decay**: `Revenue = a * (1 - exp(-b * Spend))`
2. **Hill Function**: `Revenue = (Vmax * Spend) / (Km + Spend)`
3. **Sigmoid**: `Revenue = a / (1 + exp(-b * (Spend - c)))`

**Reasoning:**
- Address key gaps (saturation, threshold effects)
- Simple (2-3 parameters) - won't overfit
- Well-established in marketing science
- Easy to validate (check a > 0, b > 0, etc.)

### **Validation Rules for New Models:**
1. **Exponential Decay**: a > 0 (max revenue), b > 0 (decay rate)
2. **Hill Function**: Vmax > 0 (max revenue), Km > 0 (threshold)
3. **Sigmoid**: a > 0 (max revenue), b > 0 (growth rate), c can be positive/negative

### **Monotonicity Checks:**
- All saturation models naturally increase with spend (derivative > 0)
- No need for special monotonicity checks (unlike quadratic)

---

## 🎯 Expected Results

### **If Saturation Models Fit Better:**
- Better predictions at high spend levels (won't overestimate)
- More realistic "Money Left on Table" calculations
- Better fit for brands with clear revenue ceilings

### **If Threshold Models Fit Better:**
- Better predictions at low spend levels (won't underestimate threshold effects)
- More realistic for new brands (need minimum spend before results)

### **Overall:**
- More models tested = higher chance of finding best fit
- Better revenue predictions = better "Money Left on Table" calculations
- More realistic business insights (thresholds, saturation)

---

## 💡 Summary

**Recommendation**: Add **3 saturation/threshold models** first:
1. ✅ Exponential Decay (2 params) - simple saturation
2. ✅ Hill Function (2 params) - marketing standard, threshold + saturation
3. ✅ Sigmoid (3 params) - flexible, threshold + saturation

**Why**: These address key gaps (saturation, thresholds) without adding too much complexity (2-3 parameters each, same as current models).

**Skip**: Complex models (Piecewise Linear, Double Exponential) - too many parameters for n = 8-20.

**Result**: Test 7 models total (4 current + 3 new) instead of 4, giving better chance of finding optimal fit for each brand.
