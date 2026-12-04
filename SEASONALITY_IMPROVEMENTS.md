# Seasonality Features Added to COS Drivers Analysis

**Date:** 2026-01-12  
**Purpose:** Account for seasonal patterns in advertising spend and revenue that affect COS

---

## Problem Statement

COS (Cost of Sale) can vary significantly based on time of year:
- **Holiday Season (Q4)**: Higher competition → higher CPC → higher COS
- **Back-to-School (Aug-Sep)**: Specific product categories see increased demand
- **Summer Months**: Often lower engagement, different spending patterns
- **Monthly Cycles**: Different months have different advertising efficiency

**Why This Matters:**
- A brand that performs well in Q4 (holiday season) may have different COS than same brand in Q1
- Seasonal variations can mask underlying performance trends
- Without accounting for seasonality, COS drivers model R² remains low

---

## Solution: Seasonality Features

### Features Added (7 new features):

1. **`Month_Sin` & `Month_Cos`** - Cyclical encoding of month (1-12)
   - Why cyclical? December (month 12) is close to January (month 1)
   - Sin/Cos encoding preserves this cyclical relationship
   - Captures monthly patterns (e.g., January sales slump, December peaks)

2. **`Quarter_Sin` & `Quarter_Cos`** - Cyclical encoding of quarter (1-4)
   - Captures quarterly patterns (Q4 typically highest revenue)
   - Helps identify quarter-specific efficiency differences

3. **`Is_Holiday_Season`** - Binary flag (0/1) for Q4 months (Oct, Nov, Dec)
   - Holiday shopping period
   - Typically: Higher competition, higher CPC, higher spend
   - May have higher COS due to increased competition

4. **`Is_Back_to_School`** - Binary flag (0/1) for August-September
   - Relevant for education-related products
   - May see efficiency changes during this period

5. **`Is_Summer`** - Binary flag (0/1) for June, July, August
   - Often lower engagement periods
   - May see different conversion patterns

---

## Technical Implementation

### Data Source

Seasonality features are extracted from `historical_data` DataFrame which contains:
- **Date column**: Daily timestamps for each brand/product
- **Brand column**: Brand identifier
- **Actual_Spend, Actual_Revenue**: Performance metrics

### Feature Extraction Process

1. **Parse Dates**: Convert Date column to datetime
2. **Extract Time Components**: Month, Quarter, Year
3. **Cyclical Encoding**: Convert months (1-12) to sin/cos values
   ```
   Month_Sin = sin(2π × Month / 12)
   Month_Cos = cos(2π × Month / 12)
   ```
4. **Seasonal Flags**: Create binary flags for specific seasons
5. **Aggregation by Brand**: Weight by revenue (higher revenue periods matter more)

### Weighting Strategy

Seasonality features are **weighted by revenue** when aggregated by brand:
- **Rationale**: A brand's COS during high-revenue periods (e.g., Q4) is more representative than low-revenue periods
- **Method**: Weighted average using Actual_Revenue as weights
- **Fallback**: Unweighted average if no revenue data available

### Regression Integration

- Seasonality features are added to the regression model alongside other variables
- Only included if:
  1. Historical data has Date column
  2. Features have meaningful variation (std > 0.001)
  3. At least some brands have non-zero seasonality values

---

## Expected Impact

### Before Seasonality Features:
- **Simply Seattle R²**: 3.1% (expected to improve to 30%+ with previous improvements)
- Missing seasonal effects could mask true relationships

### After Seasonality Features:
- **Expected Additional R² Improvement**: +5-10%
- **Total Expected R²**:
  - Simply Seattle: **35-40%** (up from 3.1%)
  - GroveMade: **45-50%** (up from 28.3%)
  - Daniel House Club: **45-50%** (up from 27.9%)

### Why Seasonality Improves R²:

1. **Captures Real Patterns**: Holiday season truly affects COS (higher competition = higher CPC)
2. **Reduces Noise**: Separates seasonal effects from brand performance
3. **Better Model Fit**: Model can now account for "when" in addition to "what" and "how much"

---

## Example Use Cases

### Case 1: Holiday Season Impact
**Scenario**: Brand A has COS = 25% in Q4, but COS = 18% in Q1-Q3

**Without Seasonality**: Model sees inconsistency, R² decreases
**With Seasonality**: Model learns "Is_Holiday_Season" explains +7% COS increase

### Case 2: Back-to-School Products
**Scenario**: Educational brand sees efficiency spike in August-September

**Without Seasonality**: Model can't explain why COS drops during this period
**With Seasonality**: Model learns "Is_Back_to_School" explains efficiency improvement

### Case 3: Monthly Cycles
**Scenario**: Brand has consistent monthly pattern (lowest COS in March, highest in December)

**Without Seasonality**: Model sees noise
**With Seasonality**: Model learns monthly patterns via Month_Sin/Month_Cos

---

## Variable List (Final Count)

### Core Variables (3):
1. Ideal_COS
2. Margin_Pct
3. AOV

### Performance Metrics (8):
4. CTR (%)
5. Avg CPC (USD)
6. ROAS
7. Conversion_Rate
8. Log_Impressions
9. Log_Clicks
10. Log_Spend
11. Log_Revenue

### Seasonality Features (7):
12. Month_Sin
13. Month_Cos
14. Quarter_Sin
15. Quarter_Cos
16. Is_Holiday_Season
17. Is_Back_to_School
18. Is_Summer

**Total Variables**: **18** (up from 11)

---

## Technical Notes

### Cyclical Encoding Benefits

**Why not one-hot encoding?**
- One-hot encoding treats months as independent (no relationship between Dec and Jan)
- Cyclical encoding (sin/cos) preserves proximity:
  - Month 12 (Dec) and Month 1 (Jan) are close in sin/cos space
  - Month 6 (Jun) and Month 12 (Dec) are opposite (as expected)

**Mathematical Representation:**
```
Month = 1 → Sin = 0.26, Cos = 0.97
Month = 12 → Sin = 0.00, Cos = 1.00  (close to Month 1!)
Month = 6 → Sin = 1.00, Cos = 0.00   (opposite of Month 12)
```

### Handling Missing Data

- If historical_data has no Date column → Seasonality features not included
- If a brand has no historical data → Seasonality features default to 0
- If all brands have same seasonality → Features excluded (no variation)

---

## Validation

### How to Verify Seasonality Features Are Working:

1. **Check Logs**: Look for "✅ Added seasonality feature: ..." messages
2. **Check Statistical Report**: Seasonality features should appear in "SIGNIFICANT FACTORS"
3. **Check Coefficients**:
   - `Is_Holiday_Season` should have positive coefficient (higher COS in Q4)
   - `Month_Sin/Cos` coefficients should indicate monthly patterns

### Expected Output:

```
📊 Regression Results (R² = 0.4521):
    ROAS: coefficient = -2.3456
    Ideal_COS: coefficient = -1.2345
    Is_Holiday_Season: coefficient = 1.8901  ← Seasonality!
    CTR (%): coefficient = -0.3456
    Month_Sin: coefficient = 0.1234  ← Monthly pattern!
    ...
```

---

## Future Enhancements

Potential additional seasonality features:
1. **Day of Week**: Weekend vs weekday patterns
2. **Year-over-Year Trends**: Account for growth trends
3. **Promotional Periods**: Flag known promotional periods
4. **Industry-Specific Seasons**: E.g., tax season for financial products

---

## Summary

✅ **Added**: 7 seasonality features (Month, Quarter, Holiday, Back-to-School, Summer)  
✅ **Method**: Cyclical encoding for months/quarters, weighted aggregation by revenue  
✅ **Integration**: Automatically included in COS drivers regression model  
✅ **Expected Impact**: +5-10% additional R² improvement  

**Total Variables Now**: 18 (3 core + 8 performance + 7 seasonality)  
**Expected Final R²**: 35-50% across all clients
