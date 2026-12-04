# Original COS Calculator vs Python Implementation

## Overview

The Python implementation uses the **exact same formula** as the original HTML COS Calculator. This document shows how they align and what enhancements the Python version adds.

---

## Formula Comparison

### Original HTML Calculator (JavaScript)

```javascript
const totalExpenses = costOfGoods + shippingCost + processingFees + otherExpenses;
const revenueBasis = isLifetime ? lifetimeRevenue / orderValue : 1;
const targetCOS = ((1 - totalExpenses) * revenueBasis) / 2;
```

### Python Implementation

```python
# Step 1: Calculate COGS from margin
cogs_pct = (100 - margin_pct) / 100

# Step 2: Calculate total expenses
total_expenses = cogs_pct + (shipping_pct / 100) + (processing_pct / 100) + (other_fees_pct / 100)

# Step 3: Determine revenue basis (LTV multiplier)
if optimize_for_lifetime:
    if ltv and aov and aov > 0:
        revenue_basis = ltv / aov
    elif aov and aov > 0:
        revenue_basis = calculate_margin_based_ltv_multiplier(margin_pct)  # ENHANCEMENT
    else:
        revenue_basis = DEFAULT_LTV_MULTIPLIER
else:
    revenue_basis = 1.0

# Step 4: Calculate target COS
available_margin = 1 - total_expenses
target_cos = (available_margin * revenue_basis) / 2
```

**✅ They are identical!** The Python version uses the same formula.

---

## Input Parameters Comparison

### Original HTML Calculator

| Input | Default | Description |
|-------|---------|-------------|
| Average Order Value | $200 | AOV |
| Average Lifetime Revenue | $250 | LTV |
| Average Cost of Goods Sold | 50% | COGS % |
| Average Shipping Costs | 12% | Shipping % |
| Average CC / Processing Fees | 2.9% | Processing % |
| Other Transaction Fees | 0% | Other Fees % |

### Python Implementation

| Input | Default | Description | Enhancement |
|-------|---------|-------------|-------------|
| Margin % | From CSV | Net margin (100 - COGS%) | ✅ Auto-calculated from client data |
| AOV | Calculated | Average Order Value | ✅ Auto-calculated from transaction data |
| LTV | Auto-calculated | Lifetime Value | ✅ **Margin-based LTV multiplier** (NEW) |
| Shipping % | 12% or Auto | Shipping costs | ✅ **Dynamic AOV-based estimation** (NEW) |
| Processing Fees % | 2.9% | Credit card fees | Same |
| Other Fees % | 0% | Other expenses | Same |

---

## Key Enhancements in Python Version

### 1. **Margin-Based LTV Multiplier** (NEW)

**Original:** Fixed LTV/AOV ratio (e.g., $250/$200 = 1.25x)

**Python:** Dynamic LTV multiplier based on margin:
```python
def calculate_margin_based_ltv_multiplier(margin_pct: float) -> float:
    """
    Higher margin = higher LTV multiplier (more repeat customers).
    Lower margin = lower LTV multiplier (fewer repeat customers).
    """
    if margin_pct >= 50:
        return 1.5  # Very high margin = strong repeat business
    elif margin_pct >= 40:
        return 1.35
    elif margin_pct >= 30:
        return 1.25
    elif margin_pct >= 20:
        return 1.15
    else:
        return 1.1  # Low margin = minimal repeat business
```

**Rationale:** Higher-margin products typically have better customer retention (customers come back).

### 2. **Dynamic Shipping Estimation** (NEW)

**Original:** Fixed 12% shipping

**Python:** Auto-estimated from AOV:
```python
def estimate_shipping_cost_pct(aov: float) -> float:
    """
    Estimate shipping cost as % of AOV.
    Higher AOV = lower shipping % (economies of scale).
    """
    if aov >= 200:
        return 3.0   # Large orders: 3%
    elif aov >= 100:
        return 6.0   # Medium orders: 6%
    elif aov >= 50:
        return 9.0   # Small orders: 9%
    else:
        return 12.0  # Very small orders: 12%
```

**Rationale:** Shipping costs are relatively fixed, so higher AOV = lower shipping %.

### 3. **Auto-Data Integration** (NEW)

**Original:** Manual input for each calculation

**Python:** 
- ✅ Margin from CSV/Shopify data
- ✅ AOV calculated from actual transaction data
- ✅ LTV auto-calculated from margin
- ✅ Shipping auto-estimated from AOV
- ✅ Batch processing for all brands/products

### 4. **Statistical Model Integration** (NEW)

**Original:** Only calculates Target COS (what you should aim for)

**Python:** 
- ✅ Calculates Target COS (same as original)
- ✅ **PLUS:** Uses statistical models to predict:
  - Required Spend (how much to spend to reach target)
  - Expected Revenue (revenue if you adjust spend)
  - Money Left on Table (revenue you're missing)
  - Excess Spend (how much you're overspending)

---

## Example: Side-by-Side Comparison

### Scenario: Brand with 40% margin, $100 AOV

#### Original HTML Calculator

**Manual Inputs:**
- Average Order Value: $100
- Average Lifetime Revenue: $125 (1.25x AOV)
- Average Cost of Goods Sold: 60% (100% - 40% margin)
- Average Shipping Costs: 12%
- Average CC / Processing Fees: 2.9%
- Other Transaction Fees: 0%
- Optimize for: Lifetime

**Calculation:**
```
totalExpenses = 0.60 + 0.12 + 0.029 + 0.00 = 0.749
revenueBasis = $125 / $100 = 1.25
targetCOS = ((1 - 0.749) × 1.25) / 2 = 0.1569 = 15.69%
```

**Result:** Target Paid COS = **15.69%**

#### Python Implementation

**Auto-Calculated:**
- Margin: 40% (from CSV)
- AOV: $100 (from transaction data)
- LTV Multiplier: 1.35x (auto-calculated from 40% margin)
- Shipping: 6% (auto-estimated from $100 AOV)
- Processing: 2.9% (default)
- Other Fees: 0% (default)
- Optimize for: Lifetime

**Calculation:**
```
cogs_pct = (100 - 40) / 100 = 0.60
total_expenses = 0.60 + 0.06 + 0.029 + 0.00 = 0.689
revenue_basis = 1.35 (margin-based LTV multiplier)
target_cos = ((1 - 0.689) × 1.35) / 2 = 0.2098 = 20.98%
```

**Result:** Target COS = **20.98%**

**Difference:** Python version uses:
- ✅ Dynamic shipping (6% vs 12%) → Lower expenses
- ✅ Margin-based LTV (1.35x vs 1.25x) → Higher revenue basis
- ✅ Result: Higher target COS (20.98% vs 15.69%)

---

## ROAS Calculation

### Original HTML Calculator

```javascript
const radioCOS = document.getElementById("cos").checked;
const displayValue = radioCOS ? (targetCOS * 100).toFixed(1) + "%" : (1 / targetCOS).toFixed(2);
```

**ROAS = 1 / Target COS**

Example: If Target COS = 15.69%, then ROAS = 1 / 0.1569 = **6.37**

### Python Implementation

```python
target_roas = 100 / target_cos  # Convert COS % to ROAS
```

**Same formula!** ROAS = 100 / Target COS %

Example: If Target COS = 15.69%, then ROAS = 100 / 15.69 = **6.37**

---

## What the Python Version Adds

### 1. **Batch Processing**
- Original: Calculate one brand at a time
- Python: Calculate for all brands/products automatically

### 2. **Data-Driven Defaults**
- Original: Fixed defaults (12% shipping, 1.25x LTV)
- Python: Dynamic defaults based on actual data (AOV-based shipping, margin-based LTV)

### 3. **Statistical Modeling**
- Original: Only calculates "what should be" (Target COS)
- Python: Also calculates "how to get there" (Required Spend, Expected Revenue)

### 4. **Interactive HTML Report**
- Original: Standalone calculator
- Python: Integrated into comprehensive analysis report with:
  - Interactive parameter controls (same as original calculator)
  - Visualizations
  - Tier grouping
  - Product-specific recommendations
  - Money metrics (Left on Table, Excess Spend)

---

## Consistency Check

✅ **Formula:** Identical (`((1 - total_expenses) × revenue_basis) / 2`)

✅ **Inputs:** Same inputs, but Python auto-calculates them

✅ **ROAS:** Same conversion (`1 / targetCOS` or `100 / target_cos`)

✅ **Lifetime Optimization:** Same logic (LTV/AOV ratio)

---

## Recommendations

### For Consistency

1. **Keep the same formula** ✅ (Already done)
2. **Allow manual override** ✅ (HTML report has interactive controls)
3. **Show both calculations** (Original defaults vs. Dynamic defaults)

### For Enhancement

1. **Add "Use Original Calculator Defaults" option** in HTML report
   - Toggle between:
     - Original: Fixed 12% shipping, 1.25x LTV
     - Enhanced: Dynamic shipping, margin-based LTV

2. **Show calculation breakdown** in HTML report
   - Display: `COGS% + Shipping% + Processing% + Other% = Total Expenses`
   - Display: `Available Margin = 1 - Total Expenses`
   - Display: `Revenue Basis = LTV Multiplier`
   - Display: `Target COS = (Available Margin × Revenue Basis) / 2`

3. **Add ROAS toggle** in HTML report (like original calculator)
   - Toggle between COS % and ROAS display

---

## Summary

The Python implementation:
- ✅ Uses the **exact same formula** as the original calculator
- ✅ Adds **enhancements** (dynamic shipping, margin-based LTV)
- ✅ Adds **statistical modeling** (for money calculations)
- ✅ Adds **batch processing** (for all brands/products)
- ✅ Maintains **backward compatibility** (can use original defaults)

**The core calculation is identical - we've just made it smarter and more automated!**
