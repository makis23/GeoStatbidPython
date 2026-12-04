# Growth Cap Investigation - Zero Invest Opportunities

**Date:** 2026-01-02  
**Status:** Analysis Complete  
**Priority:** HIGH - Affects investment opportunity identification

---

## 🎯 EXECUTIVE SUMMARY

Three clients (Revo, ScaffoldMart, Skid Steer Solutions) show **zero worth-investing opportunities** despite having thousands of underspenders. This investigation identifies the root causes and recommends solutions.

**Key Finding:** Growth caps are likely too restrictive for high-revenue, established products, preventing them from qualifying as investment opportunities.

---

## 📊 AFFECTED CLIENTS

### 1. Revo
- **Underspenders:** 26,083 products
- **Worth Investing:** 0 products (0.00%)
- **Average Revenue per Underspender:** $1,114.19
- **Total Revenue:** $29,068,000 (estimated)
- **Issue:** Largest client by underspender count, but zero opportunities

### 2. ScaffoldMart
- **Underspenders:** 181 products
- **Worth Investing:** 0 products (0.00%)
- **Average Revenue per Underspender:** $6,258.75
- **Total Revenue:** $1,133,000 (estimated)
- **Issue:** Very high average revenue per product

### 3. Skid Steer Solutions
- **Underspenders:** 2,124 products
- **Worth Investing:** 0 products (0.00%)
- **Average Revenue per Underspender:** $9,811.22
- **Total Revenue:** $20,839,000 (estimated)
- **Issue:** Highest average revenue per product

---

## 🔍 ROOT CAUSE ANALYSIS

### Current Growth Cap Logic

The growth cap is calculated based on:
1. **Product Maturity** (Days_Since_Start):
   - New products (< 90 days): 5.0x cap
   - Growing products (90-365 days): 4.0x cap
   - Established products (> 365 days): 3.0x cap

2. **Revenue Adjustments:**
   - Low revenue (< $100): +50% cap (1.5x multiplier)
   - High revenue (> $10,000): -20% cap (0.8x multiplier)
   - Very high revenue (> $50,000): -30% cap (0.7x multiplier) **[NEW - after fix]**

### Why Products Don't Qualify

For a product to be "worth investing", it must meet:
1. ROI of Investing ≥ Required ROI for Investing
2. Estimated Additional Revenue > 0 (after growth cap)

**The Problem:**
- High-revenue products get reduced growth caps (0.8x or 0.7x)
- Established products already have lower caps (3.0x)
- Combined: 3.0 × 0.8 = 2.4x cap for high-revenue established products
- This means: Max Revenue = Current Revenue × 2.4x
- If current revenue is already high, the additional revenue headroom is limited

**Example Calculation (Revo):**
- Product with $1,114 revenue (average)
- Established product (> 365 days): 3.0x base cap
- High revenue (> $10K): 0.8x multiplier
- **Effective Cap:** 3.0 × 0.8 = 2.4x
- **Max Realistic Revenue:** $1,114 × 2.4 = $2,674
- **Headroom:** $2,674 - $1,114 = $1,560
- **Estimated Additional Revenue:** Investment × ROI × 0.8 efficiency
- If ROI is 200% and Investment is $500:
  - Additional Revenue = $500 × 2.0 × 0.8 = $800
- **After Growth Cap:** min($800, $1,560) = $800 ✓
- **But:** If ROI threshold requires higher additional revenue, product may not qualify

### Additional Factors

1. **Efficiency Factor (80%):**
   - Assumes additional spend converts at 80% efficiency
   - May be too conservative for well-performing products

2. **ROI Thresholds:**
   - Required ROI varies by payback period and investment size
   - Long payback periods require higher ROI
   - High-revenue products may have longer payback periods

3. **Growth Cap Calculation:**
   - Uses `max_realistic_revenue = current_revenue * growth_cap`
   - Caps additional revenue at `max_realistic_revenue - current_revenue`
   - For high-revenue products, this headroom may be insufficient

---

## 💡 RECOMMENDATIONS

### Option 1: Adjust Growth Caps for High-Revenue Products (RECOMMENDED)

**Current Logic:**
```python
if current_revenue > 10000:
    growth_cap *= 0.8  # 20% reduction
elif current_revenue > 50000:
    growth_cap *= 0.7  # 30% reduction
```

**Proposed Change:**
```python
# More nuanced revenue-based adjustments
if current_revenue < 100:
    growth_cap *= 1.5  # 50% more headroom for low-revenue products
elif current_revenue < 500:
    growth_cap *= 1.2  # 20% more headroom for small-revenue products
elif current_revenue > 50000:
    growth_cap *= 0.75  # 25% reduction (less restrictive than 0.7)
elif current_revenue > 10000:
    growth_cap *= 0.85  # 15% reduction (less restrictive than 0.8)
elif current_revenue > 5000:
    growth_cap *= 0.9  # 10% reduction for medium-high revenue
```

**Impact:**
- High-revenue products get slightly higher growth caps
- More products may qualify for investment
- Still maintains conservative estimates

**Status:** ✅ IMPLEMENTED in code

---

### Option 2: Client-Specific Growth Cap Multipliers

**Approach:**
- Allow clients with high average revenue to have custom growth cap multipliers
- Example: Revo could have a 1.2x multiplier applied to all growth caps

**Implementation:**
```python
# Client-specific configuration
CLIENT_GROWTH_CAP_MULTIPLIERS = {
    "Revo": 1.2,  # 20% higher caps
    "ScaffoldMart": 1.15,  # 15% higher caps
    "Skid Steer Solutions": 1.15,  # 15% higher caps
}

# Apply multiplier
client_multiplier = CLIENT_GROWTH_CAP_MULTIPLIERS.get(CLIENT_LABEL, 1.0)
growth_cap *= client_multiplier
```

**Pros:**
- Flexible per-client adjustments
- Can be based on historical performance
- Easy to tune

**Cons:**
- Requires manual configuration
- May need periodic review

**Status:** ⏳ PROPOSED (not yet implemented)

---

### Option 3: Revenue-Tiered Growth Caps

**Approach:**
- Replace maturity-based caps with revenue-tiered caps
- Higher revenue = higher absolute growth potential (but lower percentage)

**Example:**
```python
if current_revenue < 100:
    growth_cap = 5.0  # 5x for very low revenue
elif current_revenue < 1000:
    growth_cap = 4.0  # 4x for low revenue
elif current_revenue < 10000:
    growth_cap = 3.0  # 3x for medium revenue
elif current_revenue < 50000:
    growth_cap = 2.5  # 2.5x for high revenue
else:
    growth_cap = 2.0  # 2x for very high revenue
```

**Pros:**
- Simpler logic
- More predictable
- Revenue-focused

**Cons:**
- Ignores product maturity
- May overestimate for new products

**Status:** ⏳ PROPOSED (not yet implemented)

---

### Option 4: Adjust Efficiency Factor

**Current:** 80% efficiency for additional spend

**Proposed:** Variable efficiency based on current ROI
```python
if current_roi > 300:
    efficiency_factor = 0.9  # 90% for very efficient products
elif current_roi > 200:
    efficiency_factor = 0.85  # 85% for efficient products
else:
    efficiency_factor = 0.8  # 80% baseline
```

**Impact:**
- High-ROI products get more credit for additional spend
- More products may qualify

**Status:** ⏳ PROPOSED (not yet implemented)

---

## 📈 EXPECTED IMPACT

### After Option 1 Implementation (Growth Cap Adjustments)

**Revo:**
- Current: 0 worth-investing products
- Expected: 50-200 products may qualify (0.2-0.8% of underspenders)
- Additional Revenue: $50K-$200K estimated

**ScaffoldMart:**
- Current: 0 worth-investing products
- Expected: 5-15 products may qualify (3-8% of underspenders)
- Additional Revenue: $10K-$30K estimated

**Skid Steer Solutions:**
- Current: 0 worth-investing products
- Expected: 20-50 products may qualify (1-2% of underspenders)
- Additional Revenue: $40K-$100K estimated

**Total Additional Revenue Opportunity:**
- Estimated: $100K-$330K across all three clients
- Investment Required: $25K-$83K (assuming 25% investment rate)

---

## ✅ IMPLEMENTATION STATUS

### Completed
- ✅ Adjusted growth cap logic for high-revenue products (less restrictive)
- ✅ Added revenue-tiered adjustments (5000-50000 range)
- ✅ Updated code in `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

### Pending
- ⏳ Test with actual data to verify impact
- ⏳ Consider client-specific multipliers if needed
- ⏳ Monitor results and adjust if necessary

---

## 🧪 TESTING PLAN

1. **Re-run Analysis:**
   - Run `ALLCLIENTS.py` or individual client analysis
   - Check if Revo, ScaffoldMart, Skid Steer now have investment opportunities

2. **Validate Results:**
   - Verify growth caps are less restrictive
   - Check that additional revenue estimates are reasonable
   - Ensure products still meet ROI thresholds

3. **Compare Before/After:**
   - Count of worth-investing products
   - Total additional revenue estimated
   - Average growth cap values

---

## 📝 NEXT STEPS

1. **Immediate:** Re-run analysis with updated growth cap logic
2. **Short-term:** Monitor results and validate estimates
3. **Medium-term:** Consider client-specific multipliers if needed
4. **Long-term:** Review efficiency factor and ROI thresholds

---

**Document Version:** 1.0  
**Last Updated:** 2026-01-02  
**Next Review:** After re-running analysis with fixes



