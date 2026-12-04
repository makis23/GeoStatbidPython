# COS Calculator Analysis

## Overview
This HTML calculator computes the ideal **Cost of Sale (COS)** target based on business metrics and optimization goals.

## Calculator Modes

### 1. COS Mode vs ROAS Mode
- **COS Mode**: Displays target as a percentage (e.g., "17.5%")
- **ROAS Mode**: Displays target as a multiplier (e.g., "5.71")
- Relationship: `ROAS = 1 / COS` (or `COS = 1 / ROAS`)

### 2. Optimization Mode
- **Initial Profit**: Optimizes based on first purchase only
- **Lifetime Profit**: Optimizes based on customer lifetime value

## Inputs Required

1. **Average Order Value (AOV)** - USD (e.g., $200)
2. **Average Lifetime Revenue (LTV)** - USD (e.g., $250)
3. **Average Cost of Goods Sold (COGS)** - Percentage (e.g., 50%)
4. **Average Shipping Costs** - Percentage (e.g., 12%)
5. **Average CC/Processing Fees** - Percentage (e.g., 2.9%)
6. **Other Transaction Fees** - Percentage (e.g., 0%)

## Core Calculation Formula

```python
# Step 1: Calculate total expenses as a percentage of revenue
total_expenses = cost_of_goods + shipping_cost + processing_fees + other_expenses

# Step 2: Determine revenue basis (accounting for LTV if selected)
if optimize_for_lifetime:
    revenue_basis = lifetime_revenue / order_value
else:
    revenue_basis = 1.0

# Step 3: Calculate target COS
target_cos = ((1 - total_expenses) * revenue_basis) / 2

# Step 4: Display result
if cos_mode:
    display_value = target_cos * 100  # As percentage
else:
    display_value = 1 / target_cos  # As ROAS multiplier
```

## Key Insights

1. **The `/2` factor**: This divides the available margin by 2, meaning:
   - 50% of gross profit margin goes to the business
   - 50% can be spent on paid advertising (COS)

2. **Lifetime Value Impact**: When optimizing for lifetime:
   - If LTV > AOV, the revenue basis increases
   - This allows for a HIGHER COS target (can spend more per initial purchase)
   - Example: LTV=$250, AOV=$200 → revenue_basis=1.25 → can afford higher COS

3. **Total Expenses Calculation**:
   - All expenses are percentages of revenue
   - Sum = COGS + Shipping + Processing + Other
   - Remaining = Gross Profit Margin = 1 - total_expenses
   - Target COS = 50% of gross profit margin (adjusted for LTV)

## Example Calculation

**Inputs:**
- AOV: $200
- LTV: $250
- COGS: 50%
- Shipping: 12%
- Processing Fees: 2.9%
- Other: 0%
- Mode: COS, Lifetime

**Calculation:**
```python
total_expenses = 0.50 + 0.12 + 0.029 + 0.00 = 0.649 (64.9%)
gross_profit_margin = 1 - 0.649 = 0.351 (35.1%)
revenue_basis = 250 / 200 = 1.25
target_cos = (0.351 * 1.25) / 2 = 0.219 = 21.9%
```

**Result:** Target COS = 21.9%

## Implementation Notes for Python Script

1. **Product-Level Calculation**: Need to apply this formula per product/brand
2. **Margin Data Integration**: Use margin sheets (Daniel House Club, Simply Seattle) for:
   - Product-specific margins
   - Brand-specific margins
   - AOV data (from GMC/GA4)
   - LTV data (if available)

3. **COS Target Comparison**:
   - Calculate ideal COS target (using formula above)
   - Compare with actual COS (from invoice data)
   - Identify overspenders (actual > target) and underspenders (actual < target)

4. **Money Left on Table**:
   - For underspenders: Calculate additional spend needed to reach target
   - For overspenders: Calculate discount/refund amount

## Hypothetical COS Budget Calculator Analysis

This calculator models **diminishing returns** - as you spend more, revenue increases but at a decreasing rate.

### Two Modes:

#### 1. COS Change Calculator
**Question:** "If I change the COS target, what happens to spend and revenue?"

**Inputs:**
- Current Tier Spend (e.g., $5,000)
- Current Tier Revenue (e.g., $20,000)
- Hypothetical New COS (e.g., 35%)

**Calculations:**
```python
current_cos = current_spend / current_revenue

# Key formula: Square relationship models diminishing returns
new_spend = (hypothetical_cos / current_cos) ** 2 * current_spend
new_revenue = new_spend / hypothetical_cos

incremental_spend = new_spend - current_spend
incremental_revenue = new_revenue - current_revenue
incremental_cos = (incremental_spend / incremental_revenue) * 100
```

**Insight:** Uses **squared relationship** to model diminishing returns. If you want 2x the COS, you need 4x the spend (2²).

#### 2. Budget Change Calculator
**Question:** "If I change the budget, what happens to COS and revenue?"

**Inputs:**
- Current Tier Spend (e.g., $5,000)
- Current Tier Revenue (e.g., $20,000)
- Hypothetical New Spend (e.g., $7,500)

**Calculations:**
```python
current_cos = (current_spend / current_revenue) * 100

# Key formula: Square root relationship (inverse of COS change)
hypothetical_cos = sqrt(hypothetical_spend / current_spend) * current_cos
hypothetical_revenue = (hypothetical_spend / hypothetical_cos) * 100

incremental_spend = hypothetical_spend - current_spend
incremental_revenue = hypothetical_revenue - current_revenue
incremental_cos = (incremental_spend / incremental_revenue) * 100
```

**Insight:** Uses **square root relationship** - if you double the spend, COS increases by √2 (about 1.41x).

### Key Formula for Diminishing Returns

The relationship between COS and Spend follows a **power law**:

```
COS_new / COS_current = (Spend_new / Spend_current) ^ (1/2)

or equivalently:

Spend_new / Spend_current = (COS_new / COS_current) ^ 2
```

This models that:
- **As spend increases, COS increases** (spending more = less efficient)
- **As spend increases, revenue increases** but at a diminishing rate
- **Incremental COS is higher** than average COS (last dollar spent is less efficient)

### Application to Overspenders/Underspenders

**For Underspenders (Actual COS < Target COS):**
- **Calculate required spend** to reach target COS: `required_spend = (target_cos / actual_cos) ** 2 * current_spend`
- **Calculate expected revenue** at target COS: `expected_revenue = required_spend / target_cos`
- **Calculate money left on table**: `expected_revenue - current_revenue`
- **Calculate additional spend needed**: `required_spend - current_spend`

**For Overspenders (Actual COS > Target COS):**
- **Calculate spend at target COS**: `spend_at_target = (target_cos / actual_cos) ** 2 * current_spend`
- **Calculate excess spend**: `excess_spend = current_spend - spend_at_target`
- **Calculate discount/refund needed**: Based on excess spend and actual revenue

### Questions to Clarify

1. Should we use brand-level margins or product-level margins?
2. How do we handle products without margin data?
3. Should we use actual AOV per product/brand or overall average?
4. How do we get LTV data? Is it available per product/brand?
5. Should the `/2` factor be configurable, or is 50/50 split fixed?
6. **Should we use the squared relationship for all products, or per product/brand?** (Each may have different curves)
7. **Do we have historical data to validate the diminishing returns model?** (e.g., different spend levels over time)

---

## Incrementality Test Budget & Length Calculator Analysis

This calculator estimates how long an incrementality test needs to run to detect a meaningful signal.

### Inputs Required

1. **Average Monthly Revenue (AMR)** - USD (e.g., $50,000)
2. **Average Monthly Orders (AMO)** - Number (e.g., 411)
3. **Expected ROAS** - Multiplier (e.g., 4.0)
4. **Monthly Test Budget (MTB)** - USD (e.g., $500)

### Core Calculation Formula

```python
# Helper function for statistical power calculation
def t(multiplier):
    # 1.96 = z-score for 95% confidence interval (two-tailed)
    # sqrt(amo / 60) = standard error component (daily orders from monthly)
    # (amr / amo) = average revenue per order (AOV)
    # (roas * mtb / 30) = expected incremental revenue per day
    return 1.96 * multiplier * sqrt(amo / 60) * (amr / amo) / (roas * mtb / 30)

# Test length calculations (squared for days)
days_yes_no_min = t(1) ** 2  # Minimum days to detect yes/no (binary)
days_yes_no_max = t(2) ** 2  # Maximum days to detect yes/no
days_precise_lift = t(4) ** 2  # Days for precise lift estimate
```

### Key Insights

1. **Statistical Power Formula**: Based on sample size and effect size calculations
   - **1.96** = Z-score for 95% confidence (two-tailed)
   - **sqrt(amo / 60)** = Standard error based on daily order volume
   - **(amr / amo)** = Average Order Value (AOV)
   - **(roas * mtb / 30)** = Expected incremental daily revenue

2. **Three Detection Levels**:
   - **Min (t(1))**: Minimum time to detect if test has ANY effect (yes/no)
   - **Max (t(2))**: Maximum time to detect if test has ANY effect
   - **Precise (t(4))**: Time needed for precise lift estimate

3. **Test Length Scales with**:
   - **Inverse of budget**: Lower budget = longer test needed
   - **Inverse of ROAS**: Lower expected ROAS = longer test needed
   - **Square root of orders**: More orders = faster detection (but logarithmic growth)

### Example Calculation

**Inputs:**
- AMR: $50,000
- AMO: 411 orders
- Expected ROAS: 4.0
- Monthly Test Budget: $500

**Calculation:**
```python
AOV = 50000 / 411 = $121.65
Daily orders = 411 / 30 = 13.7 orders/day
Expected daily revenue = 4.0 * 500 / 30 = $66.67/day

t(1) = 1.96 * 1 * sqrt(411/60) * 121.65 / 66.67 = 1.96 * 2.61 * 1.82 = 9.32
t(2) = 9.32 * 2 = 18.64
t(4) = 9.32 * 4 = 37.28

days_yes_no_min = 9.32² = 87 days
days_yes_no_max = 18.64² = 348 days
days_precise = 37.28² = 1,390 days
```

### Application to COS Analysis

This calculator is less directly relevant to the COS overspend/underspend analysis, but:
- **Could be used to estimate test length** for validating COS target changes
- **Helps understand statistical requirements** for measuring incrementality
- **Confirms importance of budget size** - larger budget = faster detection

### Questions to Clarify

1. Should we use brand-level margins or product-level margins?
2. How do we handle products without margin data?
3. Should we use actual AOV per product/brand or overall average?
4. How do we get LTV data? Is it available per product/brand?
5. Should the `/2` factor be configurable, or is 50/50 split fixed?
6. **Should we use the squared relationship for all products, or per product/brand?** (Each may have different curves)
7. **Do we have historical data to validate the diminishing returns model?** (e.g., different spend levels over time)
