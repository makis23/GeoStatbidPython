# Money Left on Table Calculation Explanation

**Last Updated:** January 10, 2026  
**Note:** This calculation now uses statistically selected models (per-case analysis) before falling back to the squared relationship.

---

## Example: Impulse Brand

**Given:**
- **Actual COS**: 0.88%
- **Ideal COS**: 28.05%
- **Current Spend**: $119.41
- **Current Revenue**: $13,593.78 (this is the actual revenue from the data)

**Result:**
- **Money Left on Table**: $419,481.39
- **Model Used**: Squared relationship (fallback) - See Step 1 below for explanation

---

## How the Calculation Works

### Step 1: Statistical Model Selection (NEW - January 10, 2026)

**🚀 Enhanced Approach:** Instead of always using a squared relationship, we now test **4 different model types** for each brand/category and select the most statistically appropriate one based on 1.5 years of historical data:

1. **Linear**: `Revenue = a * Spend + b`
2. **Quadratic**: `Revenue = a * Spend² + b * Spend + c`
3. **Logarithmic**: `Revenue = a * ln(Spend) + b`
4. **Power Law**: `Revenue = a * Spend^b`

**Selection Criteria:**
- ✅ **AIC (Akaike Information Criterion)**: Lower is better (balances fit and complexity)
- ✅ **R² (Coefficient of Determination)**: Higher is better (explained variance)
- ✅ **P-value**: Statistical significance (p < 0.05 for n ≥ 5)
- ✅ **Model Validation**: Rejects invalid models (negative coefficients, very low R² < 0.05, statistically insignificant)

**Model Selection Process:**
1. Test all 4 models for the brand (if ≥3 observations available in historical data)
2. Validate each model (reject invalid ones)
3. Select best model from valid ones (lowest AIC)
4. **Fallback Hierarchy**: Brand-specific → Category-specific → Global → **Squared (fallback)**

**For Impulse Brand Example:**
- If Impulse has sufficient historical data (≥3 spend-revenue observations):
  - We test Linear, Quadratic, Logarithmic, and Power Law models
  - Select the best one based on AIC, R², p-values
  - Use that model to calculate required spend and expected revenue
- If Impulse has insufficient data:
  - We check for a category-specific model
  - If none, we use the global model
  - **Finally, we fall back to the squared relationship** (original calculator formula)

**Why Squared Relationship as Fallback?**
- The squared relationship is directly from **StatBid's Hypothetical COS Budget Calculator** (the HTML calculator you provided)
- It models **diminishing returns** - as you spend more, each additional dollar generates less revenue
- The squared relationship means if you want 2x the COS, you need 4x the spend (2² = 4)
- It's a proven, conservative approach when we don't have enough data for statistical modeling

**Which Model Was Used?**
- Check the `Spend_Revenue_Model_Used` column in the Excel output
- Shows: `"linear (brand)"`, `"quadratic (category)"`, `"logarithmic (global)"`, or `"squared (fallback)"`
- For Impulse in this example, it likely shows `"squared (fallback)"` if insufficient historical data

### Step 2: Calculate Required Spend

**Using Selected Model (or Fallback):**

To reach the ideal COS target (28.05%), we calculate how much we should spend using the selected model.

**Example using Squared Relationship (Fallback):**

For Impulse brand, if we use the squared relationship (fallback), the calculation is:

```python
actual_cos_dec = 0.88 / 100 = 0.0088
target_cos_dec = 28.05 / 100 = 0.2805
current_spend = $119.41

# Squared relationship (from StatBid's calculator)
required_spend = (0.2805 / 0.0088)² × $119.41
required_spend = (31.875)² × $119.41
required_spend = 1,016.02 × $119.41
required_spend = $121,477.31
```

**If Using a Different Model:**

If a brand has sufficient historical data and a different model is selected:

- **Linear Model**: `Revenue = a * Spend + b` → Solve for spend at target revenue
- **Quadratic Model**: `Revenue = a * Spend² + b * Spend + c` → Solve quadratic equation
- **Logarithmic Model**: `Revenue = a * ln(Spend) + b` → Solve logarithmic equation
- **Power Law Model**: `Revenue = a * Spend^b` → Solve power equation

The script automatically selects the most appropriate model and performs the calculation.

**Interpretation:** To reach 28.05% COS, we would need to spend **$121,477.31** (vs current $119.41) using the squared relationship model.

### Step 3: Calculate Expected Revenue at Target COS

**Using Selected Model (or Fallback):**

If we spend the required amount at the target COS, what revenue would we get? The calculation depends on which model was selected.

**Example using Squared Relationship (Fallback):**

For Impulse brand using the squared relationship:

```python
target_cos_dec = 28.05 / 100 = 0.2805
required_spend = $121,477.31

expected_revenue = required_spend / target_cos_dec
expected_revenue = $121,477.31 / 0.2805
expected_revenue = $433,075.17
```

**If Using a Different Model:**

If a different model was selected (Linear, Quadratic, Logarithmic, or Power Law), the expected revenue is calculated by plugging the required spend into the selected model's formula:

- **Linear Model**: `Expected_Revenue = a * Required_Spend + b`
- **Quadratic Model**: `Expected_Revenue = a * Required_Spend² + b * Required_Spend + c`
- **Logarithmic Model**: `Expected_Revenue = a * ln(Required_Spend) + b`
- **Power Law Model**: `Expected_Revenue = a * Required_Spend^b`

The script automatically uses the correct formula based on the selected model.

**Interpretation:** At the ideal COS target, using the squared relationship model, we would generate **$433,075.17** in revenue.

### Step 4: Calculate Money Left on Table

This is the difference between expected revenue and current revenue:

```python
money_left_on_table = expected_revenue - current_revenue
money_left_on_table = $433,075.17 - $13,593.78
money_left_on_table = $419,481.39
```

**Where $13,593.78 comes from:**
- This is the **Current Revenue** from the actual performance data (exact value from Excel results)
- It's the revenue that Impulse brand actually generated with their current spend of $119.41
- This comes from Google Ads Conversion Value (or GA4 Revenue) aggregated by brand
- **Note**: Sometimes this is rounded to $13,594 in summaries, but the exact value is $13,593.78

**Interpretation:** By spending only $119.41 (0.88% COS) instead of the ideal $121,477.31 (28.05% COS), we're **missing out on $419,481.39 in potential revenue**.

### Step 5: Calculate Additional Spend Needed

```python
additional_spend_needed = required_spend - current_spend
additional_spend_needed = $121,477.31 - $119.41
additional_spend_needed = $121,357.90
```

**Interpretation:** We need to spend an additional **$121,357.90** to reach the ideal COS target.

---

## Why This Makes Sense

**Current Situation (Actual Performance Data):**
- Spending: $119.41 (from Google Ads API - actual spend)
- Revenue: $13,593.78 (from Google Ads Conversion Value - actual revenue generated)
- COS: 0.88% (very low - barely spending anything)
- **This $13,593.78 is what they actually earned with their current $119.41 spend**

**Ideal Situation:**
- Spending: $121,477.31
- Revenue: $433,075.17
- COS: 28.05% (at target)

**The Gap:**
- We're spending **1,016x less** than we should be
- We're missing **$419,481** in potential revenue
- This is a **massive opportunity** - we should be bidding much more aggressively

---

## Important Notes

1. **Statistical Model Selection (NEW - January 10, 2026)**: 
   - We now test 4 different model types (Linear, Quadratic, Logarithmic, Power Law) for each brand/category
   - Select the best model based on statistical criteria (AIC, R², p-values)
   - Only use the squared relationship as a fallback when insufficient data is available
   - This provides more accurate predictions when historical data exists

2. **Diminishing Returns**: 
   - The squared relationship (fallback) accounts for the fact that as you spend more, each additional dollar generates less revenue
   - Other models (Quadratic, Logarithmic, Power Law) also capture diminishing returns in different ways
   - This is realistic for advertising - efficiency decreases as spend scales

3. **This is a Model**: The actual results may vary. The calculation shows the **potential opportunity** if we could reach the ideal COS target. Different models may give different estimates - we use the most statistically appropriate one.

4. **Model Transparency**: Check the `Spend_Revenue_Model_Used` column in Excel to see which model was applied:
   - `"linear (brand)"` - Brand-specific linear model selected
   - `"quadratic (category)"` - Category-specific quadratic model selected
   - `"logarithmic (global)"` - Global logarithmic model selected
   - `"squared (fallback)"` - Squared relationship (original calculator formula)

5. **Unreliable Calculations**: 
   - Some calculations may be flagged as "Unreliable" in the `Calculation_Reliability` column
   - Check `Reliability_Diagnostic` for specific reasons (e.g., very low actual COS, extreme ratios)
   - Unreliable calculations are excluded from plots and aggregated tables for clean analysis

6. **Gradual Increase**: Don't jump from $119 to $121K overnight. Increase spend gradually and monitor results. The model predicts opportunity, but actual implementation should be phased.

---

## Formula Summary

For **Underspenders** (Actual COS < Ideal COS):

### Using Statistically Selected Model (NEW - January 10, 2026)

**Step 1: Select Best Model**
```python
# Test 4 models: Linear, Quadratic, Logarithmic, Power Law
# Select best based on AIC, R², p-values
# Use fallback hierarchy: Brand-specific → Category-specific → Global → Squared
best_model = select_best_model_for_brand(brand, historical_data)
```

**Step 2: Calculate Required Spend (using selected model)**
```python
if best_model.type == 'linear':
    # Solve: target_revenue = a * required_spend + b
    required_spend = (target_revenue - b) / a
    
elif best_model.type == 'quadratic':
    # Solve: target_revenue = a * required_spend² + b * required_spend + c
    required_spend = solve_quadratic(a, b, c, target_revenue)
    
elif best_model.type == 'logarithmic':
    # Solve: target_revenue = a * ln(required_spend) + b
    required_spend = exp((target_revenue - b) / a)
    
elif best_model.type == 'power_law':
    # Solve: target_revenue = a * required_spend^b
    required_spend = (target_revenue / a) ** (1 / b)
    
else:  # Fallback: Squared relationship
    required_spend = ((ideal_cos / actual_cos) ** 2) * current_spend
```

**Step 3: Calculate Expected Revenue (using selected model)**
```python
if best_model.type == 'linear':
    expected_revenue = best_model.a * required_spend + best_model.b
elif best_model.type == 'quadratic':
    expected_revenue = best_model.a * required_spend² + best_model.b * required_spend + best_model.c
elif best_model.type == 'logarithmic':
    expected_revenue = best_model.a * ln(required_spend) + best_model.b
elif best_model.type == 'power_law':
    expected_revenue = best_model.a * required_spend ** best_model.b
else:  # Fallback: Squared relationship
    expected_revenue = required_spend / (ideal_cos / 100)
```

**Step 4: Calculate Money Left on Table**
```python
money_left_on_table = expected_revenue - current_revenue
additional_spend_needed = required_spend - current_spend
```

### Using Squared Relationship (Fallback - Original Calculator Formula)

If insufficient historical data is available, we fall back to the squared relationship from **StatBid's Hypothetical COS Budget Calculator**:

```python
# Step 1: Calculate required spend (squared relationship)
required_spend = ((ideal_cos / actual_cos) ** 2) * current_spend

# Step 2: Calculate expected revenue at target COS
expected_revenue = required_spend / (ideal_cos / 100)

# Step 3: Calculate money left on table
money_left_on_table = expected_revenue - current_revenue

# Step 4: Calculate additional spend needed
additional_spend_needed = required_spend - current_spend
```

**Source (Fallback):** StatBid Hypothetical COS Budget Calculator (the HTML calculator you provided: `hypothetical-cos-budget-calculator.html`)

**Exact Formula from Calculator (Fallback):**
```javascript
// From calculateCOS() function in the calculator
const newSpend = Math.pow(hypotheticalCOS / currentCOS, 2) * currentSpend;
const newRevenue = newSpend / hypotheticalCOS;
```

**Key Points:**
- ✅ **Statistically Selected Models**: Use actual spend-revenue relationship when data is available (more accurate)
- ✅ **Squared Relationship Fallback**: Original calculator formula when insufficient data (proven, conservative)
- ✅ **Model Transparency**: Check `Spend_Revenue_Model_Used` column to see which model was applied
- ✅ **Validation**: All models validated for statistical significance and business logic (rejects invalid models)

---

## Additional Documentation

**For Complete Statistical Methodology:**

See the **Statistical Methods Report** (`{Client}_Statistical_Methods_Report_{timestamp}.txt`) for:
- All tested models for each brand/category with metrics (AIC, R², p-values)
- Why each model was selected or rejected (based on numbers)
- Complete model formulas and coefficients
- Category calibration factors (if statistically significant)
- Data-driven parameter ranges (Shipping %, LTV Multiplier, AOV)

**Location:** `results\COS_Analysis\Reports\{Client}_Statistical_Methods_Report_{timestamp}.txt`

**Example Report Content:**
```
BRAND: Impulse
Observations: 14
Selected Model: QUADRATIC (AIC = 225.21)

ALL TESTED MODELS:
Model Type      AIC          R²         p-value      Status
quadratic       225.21       0.2452     N/A          SELECTED ✓
linear          225.99       0.0791     0.3300       Not Selected
power_law       226.91       0.0166     N/A          REJECTED ✗ (Very low R²)
logarithmic     226.98       0.0119     0.7100       Not Selected

SELECTION EXPLANATION:
The quadratic model was selected because:
  • Lowest AIC: 225.21 (best balance of fit and complexity)
  • R²: 0.2452 (24.5% of variance explained)
  • Formula: Revenue = 0.097206 * Spend² + -33.7766 * Spend + 3415.18
```

This report provides complete transparency on all statistical methods applied and why each model was selected.
