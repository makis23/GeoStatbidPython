# Model Comparison Documentation

## Overview
The COS Overspend/Underspend Analyzer now tests **7 different statistical models** to find the best spend-revenue relationship for each brand/category. This document describes all models, their formulas, use cases, and selection criteria.

## Model Selection Process

### Selection Criteria
1. **AIC (Akaike Information Criterion)**: Lower is better (penalizes model complexity)
2. **R² (Coefficient of Determination)**: Higher is better (explained variance)
3. **p-value**: Statistical significance (p < 0.05 is significant)
4. **Best Model**: Selected based on **LOWEST AIC** (best balance of fit and complexity)

### Validation Requirements
- **R² ≥ 0.15**: Model must explain at least 15% of variance
- **n ≥ 8**: Brand-specific models require minimum 8 observations
- **p < 0.05**: For models with p-values, must be statistically significant (n ≥ 5)
- **Business Logic**: Models must make business sense (e.g., revenue increases with spend)

---

## The 7 Models

### 1. Linear Model (2 parameters)
**Formula:** `Revenue = a * Spend + b`

**Characteristics:**
- Simplest model
- Constant marginal returns (each dollar of spend generates same revenue)
- No saturation or diminishing returns

**Best For:**
- Brands with consistent, linear spend-revenue relationships
- When data is limited (n < 10)
- Simple, interpretable relationships

**Example:** `Revenue = 4.88 * Spend + 44.03`

---

### 2. Quadratic Model (3 parameters)
**Formula:** `Revenue = a * Spend² + b * Spend + c`

**Characteristics:**
- Can model diminishing returns (if a < 0)
- Can model accelerating returns (if a > 0)
- More flexible than linear

**Best For:**
- Brands with curvature in spend-revenue relationship
- When returns change with spend level
- Moderate complexity relationships

**Validation:** Must ensure revenue increases with spend in observed range (monotonicity check)

**Example:** `Revenue = -0.000183 * Spend² + 5.5317 * Spend - 20.53`

---

### 3. Logarithmic Model (2 parameters)
**Formula:** `Revenue = a * ln(Spend) + b`

**Characteristics:**
- Models diminishing returns (each additional dollar has less impact)
- Revenue grows slower as spend increases
- Common in marketing/advertising contexts

**Best For:**
- Brands with strong diminishing returns
- When efficiency decreases with spend
- Saturation effects without hard ceiling

**Example:** `Revenue = 106.47 * ln(Spend) + 50.0`

---

### 4. Power Law Model (2 parameters)
**Formula:** `Revenue = a * Spend^b`

**Characteristics:**
- Very flexible: can model linear (b=1), diminishing (b<1), or accelerating (b>1) returns
- Commonly used in economics and marketing
- Handles wide range of relationships

**Best For:**
- Most brands (often selected due to flexibility)
- When relationship is non-linear but pattern unclear
- General-purpose model

**Example:** `Revenue = 19.89 * Spend^0.76` (diminishing returns)

---

### 5. Exponential Decay Model (2 parameters) ⭐ NEW
**Formula:** `Revenue = a * (1 - exp(-b * Spend))`

**Characteristics:**
- Models **saturation effects** (revenue approaches ceiling)
- Efficiency decreases as spend increases
- Has maximum revenue ceiling (parameter `a`)
- Decay rate controlled by parameter `b`

**Best For:**
- Brands with clear saturation (efficiency decreases with spend)
- When there's a maximum revenue ceiling
- Markets with limited capacity

**Example:** `Revenue = 3508.51 * (1 - exp(-0.002145 * Spend))`

**Selected For:**
- '47 brand (R² = 0.8779)
- Jaipur Living (R² = 0.2931)
- Modway (R² = 0.1870)
- Mitchell & Ness (R² = 0.9568)

---

### 6. Hill Function Model (2 parameters) ⭐ NEW
**Formula:** `Revenue = (Vmax * Spend) / (Km + Spend)`

**Also Known As:** Michaelis-Menten equation (from enzyme kinetics)

**Characteristics:**
- Models **threshold effects** and **saturation**
- `Vmax` = maximum revenue (ceiling)
- `Km` = half-maximum spend (threshold where efficiency is 50% of max)
- Efficiency is high at low spend, decreases as spend approaches threshold

**Best For:**
- Brands with threshold effects (efficiency varies by spend level)
- Saturation with threshold behavior
- When there's an optimal spend range

**Example:** `Revenue = (2650.10 * Spend) / (262.16 + Spend)`

**Status:** Tested but not yet selected (close AIC in some cases)

---

### 7. Sigmoid Model (3 parameters) ⭐ NEW
**Formula:** `Revenue = a / (1 + exp(-b * (Spend - c)))`

**Also Known As:** S-Curve, Logistic function

**Characteristics:**
- Models **S-shaped growth** (slow → fast → slow)
- `a` = maximum revenue (ceiling)
- `b` = growth rate (steepness of curve)
- `c` = threshold spend (inflection point)
- Captures threshold effects and saturation

**Best For:**
- Brands with S-curve growth patterns
- Threshold effects (slow growth until threshold, then rapid growth, then saturation)
- Complex relationships with multiple phases

**Example:** `Revenue = 74687.78 / (1 + exp(-0.013079 * (Spend - 538.85)))`

**Selected For:**
- Classic Home (R² = 0.1653)
- Feizy (R² = 0.1821)
- Two's Company (R² = 0.9978)
- BCS Apparel (R² = 0.9899)
- Chalo (R² = 0.8495)
- Champion (R² = 0.8435)
- Colosseum (R² = 0.7705)
- Lakeshirts (R² = 0.8613)
- New Era (R² = 0.8209)
- Techstyles (R² = 0.7417)
- 47 Brand (R² = 0.8251)

---

## Model Distribution (After Adding 3 New Models)

### Before (4 Models):
- **Power Law**: ~70-80% of selections
- **Linear**: ~15-20% of selections
- **Quadratic/Logarithmic**: ~5-10% of selections

### After (7 Models):
- **Sigmoid**: ~55% of selections (11/20 brands in recent analysis)
- **Exponential Decay**: ~20% of selections (4/20 brands)
- **Power Law**: ~15% of selections (3/20 brands)
- **Linear**: ~10% of selections (2/20 brands)

### Key Insight:
The new models (especially **Sigmoid** and **Exponential Decay**) are being selected for brands with saturation and threshold effects, which were previously not well-captured by the original 4 models.

---

## When Each Model is Selected

### Linear
- Simple, consistent relationships
- Limited data (n < 10)
- No saturation or threshold effects

### Quadratic
- Curved relationships
- Diminishing or accelerating returns
- Moderate complexity

### Logarithmic
- Strong diminishing returns
- Efficiency decreases with spend
- No hard ceiling

### Power Law
- General-purpose non-linear relationships
- Flexible exponent (b) captures various patterns
- Most common before new models

### Exponential Decay ⭐
- **Clear saturation effects** (efficiency decreases)
- Maximum revenue ceiling
- Limited market capacity

### Hill Function ⭐
- **Threshold effects** (efficiency varies by spend level)
- Saturation with threshold behavior
- Optimal spend range exists

### Sigmoid ⭐
- **S-curve growth patterns**
- Threshold effects (slow → fast → slow growth)
- Complex multi-phase relationships

---

## Implementation Details

### Model Testing
- All 7 models are tested for each brand/category
- Models are validated for business logic (e.g., revenue increases with spend)
- Invalid models are rejected (e.g., negative slopes, unrealistic coefficients)
- Best model selected based on lowest AIC from valid models

### Global Fallback Model
- Used when brand-specific data is insufficient (n < 8)
- Tests all 7 models on aggregated data
- Less strict validation requirements (is_brand_specific=False)
- Provides fallback for brands with limited data

### Revenue Prediction
- Selected model is used to predict expected revenue at target COS
- For underspenders: predicts revenue if spend increased to target
- For overspenders: predicts revenue if spend decreased to target
- Complex models (sigmoid, exponential decay) use iterative approaches for inverse calculations

---

## References

### Statistical Methods
- **AIC**: Akaike Information Criterion - balances model fit with complexity
- **R²**: Coefficient of Determination - proportion of variance explained
- **p-value**: Statistical significance test

### Model Formulas
- **Exponential Decay**: Common in saturation modeling (e.g., advertising response)
- **Hill Function**: Michaelis-Menten equation from enzyme kinetics, adapted for marketing
- **Sigmoid**: Logistic function, common in growth modeling and machine learning

---

## Last Updated
2026-01-10

## Version
Phase 1 Complete: Added Exponential Decay, Hill Function, and Sigmoid models
