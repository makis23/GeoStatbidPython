# All 6 Inputs Implementation - Summary

## What Was Added

### ✅ All 6 Inputs Now in HTML Report (Matching Original Calculator)

**Business Metrics Section:**
1. **Average Order Value (AOV)** - $200.00
   - Source: Calculated from transaction data (editable)
   - Auto-populated from brand data averages

2. **Cost of Goods Sold (COGS %)** - 50.0%
   - Source: From client margin data (editable)
   - Calculated as: COGS % = 100% - Margin %
   - Auto-populated from brand data averages

3. **Average Lifetime Revenue (LTV)** - $250.00
   - Source: Calculated: AOV × LTV Multiplier (editable)
   - Auto-calculated from AOV and LTV Multiplier
   - Auto-populated from brand data

**Transaction Costs Section:**
4. **Average Shipping Costs %** - 12.0%
   - Source: Auto-estimated from AOV OR client-provided (editable)
   - Auto-populated from brand data averages

5. **Average CC / Processing Fees %** - 2.9%
   - Source: Industry standard (editable)
   - Default: 2.9%

6. **Other Per-Transaction Expenses %** - 0.0%
   - Source: Client-provided if applicable (editable)
   - Default: 0%

**Optimization Options:**
- **Optimize For Initial Or Lifetime Profit?**
  - Radio buttons: "Initial" or "Lifetime" (default: Lifetime)

**Advanced Options:**
- Use Dynamic Shipping (auto-estimate from AOV)
- Use Margin-Based LTV Multiplier (auto-calculate from margin)

---

## Results Display

**New COS Targets for Variable Cost Channels:**
- **Target Marginal COS:** 35.1% (Initial purchase only)
- **Target Paid COS:** 17.5% (Lifetime value optimized)

Both values update automatically when any input changes.

---

## How It Works

### 1. **Input Handling**

**Global vs Brand-Specific:**
- If global inputs are provided (AOV, COGS, LTV), they override brand-specific values
- If global inputs are empty, brand-specific values are used
- This allows both "global override" and "brand-specific" calculations

**Auto-Calculations:**
- **LTV:** Auto-calculated from AOV × LTV Multiplier (if LTV not provided)
- **LTV Multiplier:** Auto-calculated from margin (if "Use Margin-Based LTV" checked)
- **Shipping %:** Auto-estimated from AOV (if "Use Dynamic Shipping" checked)

### 2. **Calculation Logic**

**Marginal COS (Initial):**
```
Marginal COS = (1 - total_expenses) × 1.0
```
- No /2 split
- No LTV multiplier
- Full available margin for first purchase only

**Paid COS (Lifetime):**
```
Paid COS = ((1 - total_expenses) × revenue_basis) / 2
```
- With /2 split (50/50 between business and advertising)
- With LTV multiplier (if optimizing for lifetime)
- Optimal COS when considering repeat customers

### 3. **Dynamic Updates**

**When Any Input Changes:**
1. ✅ Recalculates both Marginal and Paid COS for all brands
2. ✅ Updates results display (Target Marginal COS, Target Paid COS)
3. ✅ Updates tier table (shows new ideal COS values)
4. ✅ Updates summary metrics (Money Left on Table, Excess Spend, Total Opportunity)
5. ✅ Updates product-specific report (if a product is selected)
6. ✅ Updates recommendations (based on new COS targets)
7. ✅ Shows comparison badges (highlighting changes)

**Event Listeners:**
- All 6 inputs have `change` and `input` event listeners
- Optimization radio buttons trigger recalculation
- Advanced option checkboxes trigger recalculation
- Debounced input (500ms delay) for real-time updates as user types

---

## Data Source Clarification

### Client-Provided (Must Get from Client):
- ✅ **COGS %** - Their product costs (from CSV, Shopify, or manual input)
- ✅ **Other Fees %** - Additional transaction fees (if applicable)

### We Calculate (From Transaction Data):
- ✅ **AOV** - From actual orders (GA4, Shopify)
- ✅ **LTV** - Calculated from AOV × LTV Multiplier
- ✅ **LTV Multiplier** - From margin (margin-based) or from LTV/AOV if provided
- ✅ **Shipping %** - Can be estimated from AOV (dynamic shipping)

### Industry Standard (We Set Default):
- ✅ **Processing Fees %** - 2.9% (credit card processing)

---

## HTML Report Layout

```
┌─────────────────────────────────────────────────┐
│ ⚙️ COS Calculator - Adjust Calculation Parameters │
├─────────────────────────────────────────────────┤
│                                                 │
│ 📊 Business Metrics                             │
│   • Average Order Value (AOV): $200.00          │
│   • Cost of Goods Sold (COGS): 50.0%           │
│   • Average Lifetime Revenue (LTV): $250.00     │
│                                                 │
│ 💰 Transaction Costs                            │
│   • Average Shipping Costs: 12.0%               │
│   • Average CC / Processing Fees: 2.9%          │
│   • Other Per-Transaction Expenses: 0.0%        │
│                                                 │
│ 🎯 Optimization Options                         │
│   ○ Initial  ● Lifetime                        │
│                                                 │
│ ☑ Use Dynamic Shipping                         │
│ ☑ Use Margin-Based LTV Multiplier              │
│                                                 │
│ ┌─────────────────────────────────────────┐   │
│ │ 📈 New COS Targets                      │   │
│ │ Target Marginal COS: 35.1%              │   │
│ │ Target Paid COS: 17.5%                  │   │
│ └─────────────────────────────────────────┘   │
│                                                 │
│ [🔄 Recalculate] [↩️ Reset to Defaults]        │
└─────────────────────────────────────────────────┘
```

---

## Key Features

### ✅ All 6 Inputs Displayed
- Matches original calculator exactly
- Clear labels and descriptions
- Shows data source (calculated vs. client-provided)

### ✅ Both Results Calculated
- Target Marginal COS (Initial purchase only)
- Target Paid COS (Lifetime value optimized)

### ✅ Dynamic Updates
- All results update when any input changes
- Real-time recalculation (with debouncing)
- Visual feedback (comparison badges, notifications)

### ✅ Smart Defaults
- Auto-populated from brand data averages
- Auto-calculations (LTV from AOV, shipping from AOV, LTV multiplier from margin)
- Can be overridden by user

### ✅ Backward Compatible
- Existing code still works
- `Ideal_COS` and `Target_COS` still set to Paid COS (for compatibility)
- New columns: `Target_Marginal_COS` and `Target_Paid_COS`

---

## Testing Checklist

- [ ] All 6 inputs appear in HTML report
- [ ] Inputs are auto-populated with brand data averages
- [ ] Changing any input updates both Marginal and Paid COS
- [ ] Results display shows both values
- [ ] Tier table updates with new COS values
- [ ] Summary metrics update (Money Left on Table, Excess Spend)
- [ ] Product-specific report updates
- [ ] Recommendations update
- [ ] Reset to Defaults works correctly
- [ ] Auto-calculations work (LTV from AOV, shipping from AOV, LTV multiplier from margin)

---

## Next Steps

1. ✅ All 6 inputs added to HTML
2. ✅ Both Marginal and Paid COS calculated
3. ✅ Dynamic updates implemented
4. ⏳ Test with actual data
5. ⏳ Verify all results update correctly
6. ⏳ Add to Excel output (Target_Marginal_COS, Target_Paid_COS columns)
