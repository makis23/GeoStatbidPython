# COS Calculator Inputs - Clarification

## Original Calculator Has 6 Inputs

Looking at the original COS Calculator image, it shows:

### Business Metrics Section:
1. **Average Order Value** (AOV): $200
2. **Average Cost Of Goods Sold** (COGS): 50.0%
3. **Average CC / Processing Fees**: 2.9%
4. **Average Lifetime Revenue** (LTV): $250
5. **Average Shipping Costs**: 12.0%
6. **Other Per-Transaction Expenses**: 0.0%

---

## Our Current HTML Report Has Only 4 Interactive Controls

1. **Shipping %** (Global): 12% (range: 3-25%)
2. **LTV Multiplier** (Global): 1.25x (range: 1.1-1.5x)
3. **Processing Fees %**: 2.9% (range: 0-5%)
4. **Other Fees %**: 0% (range: 0-5%)

### What We're Missing:
- ❌ **AOV (Average Order Value)** - Not shown as input
- ❌ **COGS % / Margin %** - Not shown as input
- ❌ **LTV (Lifetime Revenue)** - We show "LTV Multiplier" instead

---

## Where Each Input Should Come From

### 1. **Average Order Value (AOV)**
- **Source:** Calculated from actual transaction data (GA4, Shopify, etc.)
- **Client Provides?** No - we calculate it
- **Should We Show It?** Yes - display it (read-only) so client knows what value we're using
- **Can Client Override?** Maybe - if they want to use a different AOV than calculated

### 2. **Cost of Goods Sold (COGS %)**
- **Source:** Client-provided (from CSV, Shopify, or manual input)
- **Client Provides?** Yes - this is their business data
- **Should We Show It?** Yes - display it (read-only or editable)
- **Alternative:** We can calculate Margin % from COGS: `Margin % = 100% - COGS %`

### 3. **Average Lifetime Revenue (LTV)**
- **Source:** Can be:
  - Client-provided (if they know their LTV)
  - Calculated from AOV × LTV Multiplier
  - Auto-calculated from margin (margin-based LTV multiplier)
- **Client Provides?** Sometimes - but we can calculate it
- **Should We Show It?** Yes - show both LTV ($) and LTV Multiplier (x)
- **Current:** We show "LTV Multiplier" but not the actual LTV dollar amount

### 4. **Shipping Costs %**
- **Source:** Can be:
  - Client-provided (if they know their shipping %)
  - Auto-estimated from AOV (dynamic shipping)
- **Client Provides?** Sometimes - but we can estimate it
- **Should We Show It?** Yes - already shown ✅
- **Current:** We show it and allow override

### 5. **Processing Fees %**
- **Source:** Industry standard (typically 2.9%)
- **Client Provides?** Usually not - it's standard
- **Should We Show It?** Yes - already shown ✅
- **Current:** We show it with default 2.9%

### 6. **Other Per-Transaction Expenses %**
- **Source:** Client-provided (platform fees, packaging, etc.)
- **Client Provides?** Yes - if they have other fees
- **Should We Show It?** Yes - already shown ✅
- **Current:** We show it with default 0%

---

## What We Should Add to HTML Report

### Missing Inputs to Display:

1. **Average Order Value (AOV)**
   - Display: Read-only (calculated) OR editable (if client wants to override)
   - Source: Calculated from transaction data
   - Format: $200.00

2. **Cost of Goods Sold (COGS %) OR Margin %**
   - Display: Read-only (from client data) OR editable (if client wants to override)
   - Source: Client-provided (CSV, Shopify)
   - Format: 50.0% (COGS) or 50.0% (Margin)
   - Note: COGS % + Margin % = 100%

3. **Average Lifetime Revenue (LTV)**
   - Display: Calculated from AOV × LTV Multiplier
   - Source: Calculated (not client-provided directly)
   - Format: $250.00
   - Show alongside LTV Multiplier (1.25x)

---

## Recommended HTML Report Layout

### Section 1: Business Metrics (Read-Only or Editable)
These are the core business metrics that define the company's economics:

1. **Average Order Value (AOV)**
   - Value: $200.00 (calculated from data)
   - Source: "Calculated from transaction data" or "Client-provided"
   - Editable: Yes (if client wants to override)

2. **Cost of Goods Sold (COGS %)**
   - Value: 50.0% (from client data)
   - Source: "From client margin data"
   - Editable: Yes (if client wants to override)
   - Alternative display: "Margin %: 50.0%" (if we store margin instead of COGS)

3. **Average Lifetime Revenue (LTV)**
   - Value: $250.00 (calculated: AOV × LTV Multiplier)
   - Source: "Calculated from AOV and LTV Multiplier"
   - Editable: Yes (if client wants to override)
   - Show: Both LTV ($) and LTV Multiplier (x)

### Section 2: Transaction Costs (Editable)
These are the costs per transaction:

4. **Shipping Costs %**
   - Value: 12.0% (or auto-estimated from AOV)
   - Source: "Auto-estimated from AOV" or "Client-provided"
   - Editable: Yes ✅ (already shown)

5. **Processing Fees %**
   - Value: 2.9% (industry standard)
   - Source: "Industry standard"
   - Editable: Yes ✅ (already shown)

6. **Other Per-Transaction Expenses %**
   - Value: 0.0% (default)
   - Source: "Client-provided" or "Default"
   - Editable: Yes ✅ (already shown)

---

## Data Source Clarification

### Client-Provided Data (Must Get from Client):
1. **COGS % or Margin %** - Their product costs
2. **Other Fees %** - Any additional transaction fees (platform fees, packaging, etc.)
3. **LTV (optional)** - If they have calculated LTV, we can use it instead of calculating

### We Calculate (From Transaction Data):
1. **AOV** - From actual order data (GA4, Shopify)
2. **LTV Multiplier** - From margin (margin-based) or from LTV/AOV if provided
3. **Shipping %** - Can be estimated from AOV (dynamic shipping)

### Industry Standard (We Set Default):
1. **Processing Fees %** - 2.9% (credit card processing)

---

## Current Confusion Points

### 1. AOV Not Shown
- **Problem:** Client doesn't know what AOV we're using
- **Solution:** Display AOV (calculated or client-provided)

### 2. COGS/Margin Not Shown
- **Problem:** Client doesn't see their margin/COGS in the controls
- **Solution:** Display COGS % or Margin % (from client data)

### 3. LTV vs LTV Multiplier
- **Problem:** We show "LTV Multiplier" but not the actual LTV dollar amount
- **Solution:** Show both:
  - LTV: $250.00
  - LTV Multiplier: 1.25x
  - Relationship: LTV = AOV × LTV Multiplier

### 4. Missing "Business Metrics" Section
- **Problem:** Original calculator has a clear "Business Metrics" section
- **Solution:** Add a section showing:
  - AOV
  - COGS % (or Margin %)
  - LTV
  - These are the core business economics

---

## Recommended Changes

### 1. Add "Business Metrics" Section to HTML Report
```
Business Metrics (Core Economics):
- Average Order Value (AOV): $200.00 [calculated from data] [editable]
- Cost of Goods Sold (COGS): 50.0% [from client data] [editable]
- Average Lifetime Revenue (LTV): $250.00 [calculated: AOV × 1.25x] [editable]
  └─ LTV Multiplier: 1.25x [calculated from margin] [editable]
```

### 2. Keep "Transaction Costs" Section
```
Transaction Costs:
- Shipping Costs: 12.0% [auto-estimated from AOV] [editable]
- Processing Fees: 2.9% [industry standard] [editable]
- Other Fees: 0.0% [default] [editable]
```

### 3. Show Both Results
```
Results:
- Target Marginal COS: 35.1% (Initial purchase only)
- Target Paid COS: 17.5% (Lifetime value optimized)
```

---

## Summary

**What We're Missing:**
1. ❌ AOV display (Average Order Value)
2. ❌ COGS % / Margin % display
3. ❌ LTV dollar amount display (we only show LTV Multiplier)

**What Should Be Client-Provided:**
- COGS % / Margin % (their product costs)
- Other Fees % (if they have additional fees)
- LTV (optional - if they have it calculated)

**What We Calculate:**
- AOV (from transaction data)
- LTV Multiplier (from margin or LTV/AOV)
- Shipping % (can be estimated from AOV)

**What We Should Show:**
- All 6 inputs from the original calculator
- Clear indication of what's calculated vs. client-provided
- Both Marginal COS and Paid COS results
