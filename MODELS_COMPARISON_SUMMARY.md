# ML Models Comparison - Summary
**Date: 2026-01-10**

## 📊 Models Being Compared

For each brand/category, we test **4 different regression models** to discover the actual spend-revenue relationship:

### 1. **Linear Model**
```
Revenue = a * Spend + b
```
- **Shape**: Straight line
- **Assumption**: Constant returns (every $1 of spend generates the same revenue)
- **Use Case**: Simple, constant relationship
- **Example**: If a = 5, then $100 spend → $500 revenue, $200 spend → $1000 revenue

### 2. **Quadratic Model**
```
Revenue = a * Spend² + b * Spend + c
```
- **Shape**: Parabola (can curve up or down)
- **Assumption**: Can model diminishing returns OR increasing returns
- **Use Case**: When returns change with scale
- **Example**: Early spend has high returns, but returns decrease (or increase) as spend grows
- **Validation**: Must be monotonic (revenue always increases with spend) - rejected if it predicts revenue decreases

### 3. **Logarithmic Model**
```
Revenue = a * ln(Spend) + b
```
- **Shape**: Curved, flattens as spend increases
- **Assumption**: **Diminishing returns** (common in advertising)
- **Use Case**: Early spend is very effective, but effectiveness decreases as spend increases
- **Example**: First $1000 very effective, next $1000 less effective, etc.
- **Why**: Matches real-world advertising behavior (saturation effect)

### 4. **Power Law Model**
```
Revenue = a * Spend^b
```
- **Shape**: Flexible curve (can be linear, exponential, or diminishing)
- **Assumption**: Flexible relationship based on exponent `b`
  - If b = 1: Linear relationship
  - If b < 1: Diminishing returns (most common)
  - If b > 1: Increasing returns (rare)
- **Use Case**: Most flexible - can model various real-world relationships
- **Example**: b = 0.7 means diminishing returns (common in advertising)

---

## 🎯 Why These 4 Models?

### **Business Logic:**
1. **Advertising has diminishing returns** - logarithmic and power law (b < 1) capture this
2. **Different brands behave differently** - some may have linear relationships, others curved
3. **We don't assume** - we test all 4 and pick the one that fits the data best

### **Statistical Reasons:**
1. **Cover different relationship types**:
   - Linear: Constant returns
   - Quadratic: Changing returns (can increase or decrease)
   - Logarithmic: Strong diminishing returns
   - Power Law: Flexible (can be any of the above)

2. **Real-world advertising patterns**:
   - Most brands show diminishing returns (logarithmic or power law with b < 1)
   - Some brands have linear relationships (constant efficiency)
   - Rarely quadratic (usually rejected for business logic violations)

---

## 📈 Selection Criteria

Models are compared using **statistical metrics**, not assumptions:

### **Primary: AIC (Akaike Information Criterion)**
- **Lower is better**
- Balances model fit with complexity
- Penalizes overfitting (more complex models need better fit to win)
- **Winner**: Model with **LOWEST AIC**

### **Secondary: R² (Coefficient of Determination)**
- **Higher is better** (0.0 to 1.0)
- Measures how much variance in revenue is explained by spend
- R² = 0.80 means model explains 80% of revenue variance
- **Minimum**: R² ≥ 0.15 to pass validation

### **Tertiary: p-value (Statistical Significance)**
- **Lower is better** (p < 0.05 is significant)
- Tests if the relationship is statistically meaningful (not random)
- **Required**: p < 0.05 for linear/logarithmic models (where calculable)
- **Note**: Power law and quadratic models don't have simple p-values

---

## ✅ Validation Rules

Models must pass **business logic checks**:

1. **Revenue must increase with spend** (monotonicity)
   - Rejected if model predicts revenue decreases with more spend
   - Common rejection for quadratic models

2. **Minimum R² ≥ 0.15**
   - Model must explain at least 15% of variance
   - Prevents using models that barely fit the data

3. **Minimum sample size**
   - Brand-specific: n ≥ 8 observations
   - Global fallback: n ≥ 10 observations

4. **Statistical significance** (where applicable)
   - Linear/logarithmic: p < 0.05 required
   - Power law/quadratic: High R² assumed significant

---

## 🔍 Example Selection Process

### **Brand: Simply Seattle**
- **Observations**: 148
- **All Models Tested**:
  - Power Law: AIC = 1904.07, R² = 0.8941 ✅ **SELECTED**
  - Quadratic: AIC = 1904.60, R² = 0.8956 (better R², but higher AIC)
  - Linear: AIC = 1905.64, R² = 0.8934
  - Logarithmic: AIC = 2159.32, R² = 0.4084

**Why Power Law Won:**
- Lowest AIC (best balance of fit and complexity)
- High R² (89.4% variance explained)
- Passed all validation checks

### **Brand: Jaipur Living**
- **Observations**: 8
- **All Models Tested**:
  - Power Law: AIC = 93.74, R² = 0.2319 ✅ **SELECTED**
  - Logarithmic: AIC = 93.42, R² = 0.2618 ❌ **REJECTED** (p = 0.1949 > 0.05)
  - Linear: AIC = 94.22, R² = 0.1850 ❌ **REJECTED** (p = 0.2874 > 0.05)
  - Quadratic: AIC = 96.12, R² = 0.1949

**Why Power Law Won:**
- Lowest AIC among valid models
- Logarithmic had better R² but failed statistical significance test
- Power law doesn't require p-value (uses R² as proxy)

---

## 📊 Typical Results

Based on statistical methods reports:

### **Most Common Model: Power Law** (≈70-80% of brands)
- **Why**: Flexible, captures diminishing returns, doesn't require p-value
- **Example**: Simply Seattle, New Era, Homefield, Chalo

### **Second Most Common: Linear** (≈15-20% of brands)
- **Why**: Some brands have constant efficiency
- **Example**: Outerstuff, SLAM

### **Rare: Quadratic** (≈5-10% of brands)
- **Why**: Often rejected for business logic violations (predicts revenue decreases)
- **Example**: Mitchell & Ness (one of the few that passed)

### **Rare: Logarithmic** (≈5% of brands)
- **Why**: Often rejected for statistical insignificance (p > 0.05)
- **Example**: Very few brands pass this test

---

## 🎯 Why Not Just Use One Model?

### **Problem with assuming one model:**
1. **Different brands have different relationships**
   - Brand A: Linear (constant efficiency)
   - Brand B: Power law with b = 0.7 (diminishing returns)
   - Brand C: Quadratic (increasing then decreasing returns)

2. **Wrong model = wrong predictions**
   - Using linear when data is curved → overestimate revenue
   - Using logarithmic when data is linear → underestimate revenue

3. **We let the data decide**
   - Test all 4 models
   - Pick the one that fits best (lowest AIC)
   - Validate it makes business sense

---

## 📋 Summary

**Models Compared:**
1. ✅ Linear: `Revenue = a * Spend + b`
2. ✅ Quadratic: `Revenue = a * Spend² + b * Spend + c`
3. ✅ Logarithmic: `Revenue = a * ln(Spend) + b`
4. ✅ Power Law: `Revenue = a * Spend^b`

**Selection Method:**
- Test all 4 models for each brand
- Compare using AIC (primary), R² (secondary), p-value (tertiary)
- Select model with **LOWEST AIC** that passes validation
- Validate business logic (revenue increases with spend)

**Why These Models:**
- Cover different relationship types (constant, diminishing, increasing returns)
- Match real-world advertising patterns (diminishing returns common)
- Let data decide, don't assume
- Power law most common (flexible, captures diminishing returns)

**Result:**
- Each brand gets the model that best fits its historical data
- More accurate revenue predictions
- Better "Money Left on Table" and "Excess Spend" calculations
