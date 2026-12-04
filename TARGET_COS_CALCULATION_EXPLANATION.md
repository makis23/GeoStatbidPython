# How Target COS is Calculated (Together with the Model)

## Overview

The **Target COS** (Cost of Sale) is calculated using a **mathematical formula** based on input parameters. The **statistical model** is used separately to calculate money metrics (like "Required Spend" and "Expected Revenue") when comparing actual vs target COS.

---

## Part 1: Target COS Calculation (Mathematical Formula)

### Formula

```
Target COS = ((1 - Total_Expenses) × Revenue_Basis) / 2
```

Where:
- **Total_Expenses** = COGS% + Shipping% + Processing% + Other_Fees%
- **Revenue_Basis** = LTV Multiplier (if optimizing for lifetime value) or 1.0 (if not)
- **The `/2` factor** = Splits available margin 50/50 between business profit and advertising spend

### Input Parameters (Shown in HTML Report)

These are the **interactive controls** at the top of the HTML report:

1. **Shipping %** (default: 12%, range: 3-25%)
   - Can be set manually OR auto-estimated from AOV
   - If AOV is available and "Use Dynamic Shipping" is checked, it's calculated as: `estimate_shipping_cost_pct(aov)`

2. **LTV Multiplier** (default: 1.25x, range: 1.1-1.5x)
   - Can be set manually OR auto-calculated from margin
   - If "Use Margin-Based LTV" is checked, it's calculated as: `calculate_margin_based_ltv_multiplier(margin_pct)`
   - Higher margin = higher LTV multiplier (more repeat customers)

3. **Processing Fees %** (default: 2.9%, range: 0-5%)
   - Credit card processing fees
   - Typically stable at 2.9% for most clients

4. **Other Fees %** (default: 0%, range: 0-5%)
   - Any other fees (platform fees, etc.)

5. **Margin %** (from client data)
   - Net margin percentage from CSV/Shopify
   - Used to calculate COGS% = (100 - margin%) / 100

6. **AOV** (Average Order Value)
   - Can be calculated from actual transaction data OR provided by client
   - Used for dynamic shipping estimation and LTV calculation

### Step-by-Step Calculation

```python
# Step 1: Calculate COGS from margin
cogs_pct = (100 - margin_pct) / 100

# Step 2: Calculate total expenses
total_expenses = cogs_pct + (shipping_pct / 100) + (processing_pct / 100) + (other_fees_pct / 100)

# Step 3: Determine revenue basis (LTV multiplier)
if optimize_for_lifetime:
    if ltv and aov:
        revenue_basis = ltv / aov
    elif aov and use_margin_based_ltv:
        revenue_basis = calculate_margin_based_ltv_multiplier(margin_pct)
    else:
        revenue_basis = 1.25  # Default
else:
    revenue_basis = 1.0

# Step 4: Calculate target COS
available_margin = 1 - total_expenses
target_cos = (available_margin * revenue_basis) / 2

# Step 5: Convert to percentage
target_cos_pct = target_cos * 100
```

### Example Calculation

**Inputs:**
- Margin: 40%
- Shipping: 12% (or auto-estimated from AOV)
- Processing: 2.9%
- Other Fees: 0%
- LTV Multiplier: 1.25x (or auto-calculated from margin)
- AOV: $100

**Calculation:**
1. COGS% = (100 - 40) / 100 = 0.60 (60%)
2. Total Expenses = 0.60 + 0.12 + 0.029 + 0.00 = 0.749 (74.9%)
3. Available Margin = 1 - 0.749 = 0.251 (25.1%)
4. Revenue Basis = 1.25 (LTV multiplier)
5. Target COS = (0.251 × 1.25) / 2 = 0.1569 = **15.69%**

**Interpretation:** This brand can afford to spend 15.69% of revenue on advertising while maintaining profitability.

---

## Part 2: Model Usage (For Money Calculations)

The **statistical model** is NOT used to calculate Target COS. Instead, it's used to calculate **money metrics** when comparing actual vs target COS.

### What the Model Does

The model predicts the **spend-revenue relationship** for each brand/product. It answers:
- "If I spend $X, how much revenue will I get?"
- "If I want $Y revenue, how much do I need to spend?"

### Model Types Used

1. **Brand-Specific Models** (if brand has ≥8 observations)
   - Linear, Quadratic, Logarithmic, Power Law, Exponential Decay, Hill Function, Sigmoid
   - Best model selected based on AIC (Akaike Information Criterion)

2. **Category-Specific Models** (if brand model unavailable, but category has ≥8 observations)
   - Same model types, aggregated by product category

3. **Global Model** (if neither brand nor category model available)
   - Same model types, using all data

4. **Squared Fallback** (if all models fail)
   - Simple quadratic: `Revenue = a × Spend²`

### Money Metrics Calculated Using the Model

When comparing actual vs target COS, the model is used to calculate:

#### 1. **Required_Spend** (for Underspenders)
- **Question:** "How much should I spend to reach the target COS?"
- **Calculation:**
  ```
  Target_Revenue = Current_Revenue × (Target_COS / Actual_COS)
  Required_Spend = Model.predict(Target_Revenue)  # Use model to predict spend needed
  ```

#### 2. **Expected_Revenue_at_Target** (for Overspenders)
- **Question:** "If I reduce spend to target COS, how much revenue will I get?"
- **Calculation:**
  ```
  Target_Spend = Current_Revenue × (Target_COS / 100)
  Expected_Revenue = Model.predict(Target_Spend)  # Use model to predict revenue
  ```

#### 3. **Money_Left_on_Table** (for Underspenders)
- **Question:** "How much revenue am I missing by not spending enough?"
- **Calculation:**
  ```
  Money_Left_on_Table = Expected_Revenue_at_Target - Current_Revenue
  ```

#### 4. **Excess_Spend** (for Overspenders)
- **Question:** "How much am I overspending beyond what's needed?"
- **Calculation:**
  ```
  Excess_Spend = Current_Spend - Required_Spend
  ```

### Example: Using Model for Money Calculations

**Scenario:** Brand has Actual COS = 25%, Target COS = 15%, Current Revenue = $100,000, Current Spend = $25,000

**Step 1:** Calculate Target Spend
```
Target_Spend = $100,000 × (15 / 100) = $15,000
```

**Step 2:** Use Model to Predict Revenue at Target Spend
```
Expected_Revenue = Model.predict($15,000) = $95,000
```
*(Model predicts that reducing spend from $25,000 to $15,000 will reduce revenue from $100,000 to $95,000)*

**Step 3:** Calculate Excess Spend
```
Excess_Spend = $25,000 - $15,000 = $10,000
```

**Step 4:** Calculate Lost Revenue
```
Lost_Revenue = $100,000 - $95,000 = $5,000
```

---

## Summary: Two Separate Systems

### 1. **Target COS Calculation** (Mathematical Formula)
- **Inputs:** Margin, Shipping, LTV, Processing Fees, Other Fees, AOV
- **Formula:** `Target_COS = ((1 - Total_Expenses) × Revenue_Basis) / 2`
- **Purpose:** Determine what COS the brand *should* have based on economics
- **No model needed** - pure mathematical calculation

### 2. **Money Metrics Calculation** (Statistical Model)
- **Inputs:** Historical spend-revenue data
- **Model:** Predicts spend-revenue relationships (linear, quadratic, logarithmic, etc.)
- **Purpose:** Calculate "Required Spend", "Expected Revenue", "Money Left on Table", "Excess Spend"
- **Uses model** to predict what happens when spend changes

---

## Key Insight

**Target COS** tells you *what you should aim for* (based on economics).

**The Model** tells you *how to get there* (based on historical data).

They work together:
1. **Target COS** = "Your COS should be 15%"
2. **Model** = "To get 15% COS, you need to spend $15,000 (which will generate $95,000 revenue based on historical patterns)"

---

## Interactive Controls in HTML Report

The input parameters at the top of the HTML report allow you to:
- **Adjust Shipping %** → Recalculates Target COS for all brands
- **Adjust LTV Multiplier** → Recalculates Target COS for all brands
- **Adjust Processing Fees** → Recalculates Target COS for all brands
- **Toggle "Use Dynamic Shipping"** → Auto-estimates shipping from AOV
- **Toggle "Use Margin-Based LTV"** → Auto-calculates LTV from margin

**Note:** These changes affect **Target COS** (the mathematical calculation), but the **Model** (used for money calculations) remains the same (it's based on historical data).

---

## Questions?

- **Q: Can I change the model?**  
  A: The model is automatically selected based on historical data. You can't manually change it, but you can improve it by adding more historical data or better features.

- **Q: Why does Target COS change when I adjust shipping?**  
  A: Because shipping is part of the `total_expenses` in the formula. Higher shipping = higher expenses = lower available margin = lower target COS.

- **Q: Why does the model predict different revenue for the same spend?**  
  A: The model learns from historical data. If historical patterns show diminishing returns (more spend = less efficient), the model will predict that.

- **Q: What if I don't have margin data?**  
  A: Target COS cannot be calculated without margin. The system will skip those brands or use a blended margin assumption.
