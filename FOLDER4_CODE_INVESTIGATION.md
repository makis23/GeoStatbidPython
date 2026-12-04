# Folder 4 ROI Analysis - Code Investigation Report

**Generated:** 2026-01-02  
**Purpose:** Investigate why payback periods and ROI values are identical across all products

---

## 🔍 ROOT CAUSE ANALYSIS

### 1. IDENTICAL PAYBACK PERIODS (164.4 days)

**Location:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`, lines 3841-3845

**Current Code:**
```python
if data_period_days is None:
    data_period_days = 548  # 1.5 years
overspenders["Annual Savings (USD)"] = overspenders["Potential Savings (USD)"] * (365 / data_period_days)
overspenders["Daily Savings (USD)"] = overspenders["Annual Savings (USD)"] / 365
overspenders["Payback Period (days)"] = (overspenders["Investment Required (USD)"] / overspenders["Daily Savings (USD)"].clip(lower=0.01)).clip(lower=1, upper=548)
```

**Problem:**
- Investment = 0.3 × Savings (line 3831)
- Daily Savings = (Savings × 365/548) / 365 = Savings / 548
- Payback = Investment / Daily Savings = (0.3 × Savings) / (Savings / 548) = **0.3 × 548 = 164.4 days**

**Result:** The `Savings` term cancels out, making payback period **FIXED** at 164.4 days for ALL products, regardless of their individual characteristics.

**Why This Is Wrong:**
- Payback period should vary based on:
  - Product-specific savings potential
  - Product-specific optimization complexity
  - Product-specific historical performance patterns
  - Different data periods per product (if available)

---

### 2. IDENTICAL ROI VALUES (233.33%)

**Location:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`, lines 3831, 3835

**Current Code:**
```python
overspenders["Investment Required (USD)"] = (overspenders["Potential Savings (USD)"] * 0.3).clip(lower=0.01)
overspenders["ROI of Fixing (%)"] = ((overspenders["Potential Savings (USD)"] / overspenders["Investment Required (USD)"].clip(lower=1)) - 1) * 100
```

**Problem:**
- Investment = 0.3 × Savings
- ROI = (Savings / Investment) - 1 = (Savings / (0.3 × Savings)) - 1 = (1/0.3) - 1 = **233.33%**

**Result:** The `Savings` term cancels out, making ROI **FIXED** at 233.33% for ALL products.

**Why This Is Wrong:**
- ROI should vary based on:
  - Actual optimization costs (some products are harder to optimize)
  - Product complexity
  - Market conditions
  - Historical optimization success rates

---

### 3. FIXED INVESTMENT FORMULA (30% of Savings)

**Location:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`, line 3831

**Current Code:**
```python
overspenders["Investment Required (USD)"] = (overspenders["Potential Savings (USD)"] * 0.3).clip(lower=0.01)
```

**Problem:**
- All products use the same 30% optimization cost estimate
- This doesn't account for:
  - Product complexity (some products require more optimization effort)
  - Product value (high-value products might need more careful optimization)
  - Historical optimization costs
  - Market competition level

---

## 🛠️ RECOMMENDED FIXES

### Fix 1: Variable Investment Costs

**Option A: Complexity-Based Investment**
```python
def calculate_investment_cost(savings, product_complexity_score):
    """
    Calculate investment based on product complexity.
    Complexity score could be based on:
    - Number of campaigns/product
    - Product category
    - Historical optimization difficulty
    - Revenue level
    """
    base_rate = 0.3  # 30% base
    complexity_multiplier = 1.0 + (product_complexity_score * 0.2)  # 0-20% adjustment
    return savings * base_rate * complexity_multiplier
```

**Option B: Tiered Investment Rates**
```python
def calculate_investment_cost(savings):
    """
    Use tiered rates based on savings amount.
    Larger savings might require more complex optimization.
    """
    if savings < 100:
        return savings * 0.25  # 25% for small savings
    elif savings < 1000:
        return savings * 0.30  # 30% for medium savings
    else:
        return savings * 0.35  # 35% for large savings
```

### Fix 2: Product-Specific Payback Calculation

**Current (WRONG):**
```python
# This cancels out Savings, making payback fixed
Daily Savings = Savings / data_period_days
Payback = (0.3 × Savings) / (Savings / 548) = 164.4 days
```

**Recommended (CORRECT):**
```python
# Use actual historical daily performance patterns
# If product has date data, calculate actual daily savings rate
if "Date" in overspenders.columns:
    # Calculate actual daily savings based on historical pattern
    daily_savings = overspenders.groupby("Product Name")["Potential Savings (USD)"].sum() / actual_days_active
else:
    # Fallback: Use product-specific data period if available
    # Or use a more realistic estimate based on product characteristics
    daily_savings = overspenders["Potential Savings (USD)"] / overspenders["Days_Active"].clip(lower=1)

payback = investment / daily_savings
```

**Alternative Approach:**
```python
# Use ROI-based payback calculation (like underspenders do)
# Payback = Investment / (Annual Savings / 365)
# But calculate Annual Savings based on actual product performance
annual_savings = calculate_annualized_savings(overspenders, product_specific_data)
payback = investment / (annual_savings / 365)
```

### Fix 3: Product-Specific Data Periods

**Current:**
```python
if data_period_days is None:
    data_period_days = 548  # Fixed 1.5 years for ALL products
```

**Recommended:**
```python
# Calculate actual data period per product
if "Date" in revenue_df.columns:
    product_periods = revenue_df.groupby("Product Name")["Date"].agg(['min', 'max'])
    product_periods["Days_Active"] = (product_periods["max"] - product_periods["min"]).dt.days + 1
    # Merge back to overspenders
    overspenders = overspenders.merge(product_periods[["Days_Active"]], left_on="Product Name", right_index=True)
else:
    overspenders["Days_Active"] = data_period_days if data_period_days else 548

# Use product-specific periods
overspenders["Annual Savings (USD)"] = overspenders["Potential Savings (USD)"] * (365 / overspenders["Days_Active"])
```

---

## 🔬 ZERO INVEST OPPORTUNITIES INVESTIGATION

### Why Some Clients Have 0% Invest Rate

**Location:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`, lines 3869, 3955-3965

**Current Logic:**
1. Underspenders are products where `ROI >= Required ROI`
2. Headroom is calculated: `Cost × (ROI / Required_ROI - 1)`
3. Additional revenue estimated with 80% efficiency
4. Growth caps applied (3x-5x current revenue)
5. ROI of investing calculated
6. **Worth investing if:** `ROI of Investing >= Required ROI for Investing`

**Potential Issues:**

1. **Growth Caps Too Restrictive:**
   - If current revenue is high, growth cap might limit additional revenue to near-zero
   - Example: Product with $10K revenue, cap at 3x = $30K max
   - If already at $29K, only $1K headroom → might not meet ROI threshold

2. **Efficiency Factor Too Low:**
   - 80% efficiency might be too conservative
   - If ROI is borderline, 80% efficiency could push it below threshold

3. **ROI Thresholds Too High:**
   - For payback > 365 days, required ROI can be 30-40%
   - If estimated ROI of investing is 25%, it won't qualify

4. **Headroom Calculation Issues:**
   - If ROI is only slightly above Required ROI, headroom is very small
   - Small headroom → small additional revenue → might not meet ROI threshold

**Recommended Investigation:**
```python
# Add diagnostic logging
if len(worth_investing_underspenders) == 0 and len(underspenders) > 100:
    # Log why products don't qualify
    diagnostic = underspenders.copy()
    diagnostic["Reason_Not_Worth"] = diagnostic.apply(
        lambda row: "Growth cap" if row["Estimated Additional Revenue (USD)"] < row["Headroom (USD)"] * 0.5
        else "ROI too low" if row["ROI of Investing (%)"] < row["Required ROI for Investing (%)"]
        else "Headroom too small" if row["Headroom (USD)"] < 10
        else "Other",
        axis=1
    )
    print(f"Diagnostic: {diagnostic['Reason_Not_Worth'].value_counts()}")
```

---

## 📊 IMPACT ASSESSMENT

### Current State:
- ✅ **Mathematically Correct:** The formulas are correct, but they produce identical results
- ❌ **Not Product-Specific:** All products get the same values
- ❌ **Misleading:** Reports suggest per-product analysis, but calculations are fixed
- ❌ **Decision Quality:** Can't prioritize products based on payback/ROI since they're all the same

### After Fixes:
- ✅ **Product-Specific:** Each product gets unique payback/ROI based on its characteristics
- ✅ **Actionable:** Can prioritize products with better payback/ROI
- ✅ **Realistic:** Investment costs reflect actual optimization complexity
- ✅ **Accurate:** Payback periods reflect actual product performance patterns

---

## 🎯 PRIORITY RECOMMENDATIONS

1. **HIGH PRIORITY:** Fix payback period calculation (affects all products)
2. **HIGH PRIORITY:** Make investment costs variable (affects ROI calculations)
3. **MEDIUM PRIORITY:** Investigate zero invest opportunities (affects specific clients)
4. **LOW PRIORITY:** Add product-specific data periods (nice-to-have enhancement)

---

## 📝 TESTING RECOMMENDATIONS

After implementing fixes, verify:
1. Payback periods vary across products (not all 164.4 days)
2. ROI values vary across products (not all 233.33%)
3. Investment costs vary based on product characteristics
4. Products with better metrics have better payback/ROI
5. Zero invest opportunities are explained (growth caps, ROI thresholds, etc.)



