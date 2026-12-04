# LIMITED_FIELDS Accounts Investigation Plan

## Problem Summary

**GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US** are not generating meaningful reports because:
1. Google Ads `Cost (USD)` = $0.00 (from shopping_performance_view)
2. Google Ads `Conversion Value (USD)` = $0.00
3. Fallback mechanisms (campaign-level, customer-level) also returned zero
4. `Actual_COS` cannot be calculated (needs spend AND revenue)
5. HTML report filters out all brands with N/A Actual COS → **Empty report**

## Root Cause Analysis

### Why Google Ads Returns Zero

**LIMITED_FIELDS accounts** (lines 152-157 in `COS_OVERSEND_UNDERSPEND_ANALYZER.py`):
- Must use SIMPLIFIED query (excludes certain fields/metrics)
- `shopping_performance_view` returns zero Cost and Conversion Value
- This is a Google Ads API limitation for these specific accounts

### Why Fallbacks Don't Work

Looking at the code (lines 1519-1647):
1. **Campaign-level fallback** (SHOPPING/PMax): Returns zero cost
2. **Campaign-level fallback** (all types): Returns zero cost  
3. **Customer-level fallback**: Returns zero cost

**From Console Logs:**
- GoalieMonkey: "Campaign-level (SHOPPING/PMax) report also had zero Cost — no backfill"
- HockeyMonkey CA: "Campaign-level (SHOPPING/PMax) report also had zero Cost — no backfill"

### Why GA4 Revenue Doesn't Help

**Current Logic** (line 5668):
```python
Actual_COS = (Cost (USD) / Conversion Value (USD)) * 100
```

- If `Cost (USD)` = 0, then `Actual_COS` = 0 (not N/A)
- If `Conversion Value (USD)` = 0, then `Actual_COS` = NaN
- Even if GA4 Revenue exists, we can't calculate Actual_COS without spend

**The revenue_col detection** (line 5665) does look for 'GA4 Revenue' as fallback, but:
- It's only used if `Conversion Value (USD)` is missing
- If `Conversion Value (USD)` exists but is zero, GA4 Revenue isn't used
- We still need `Cost (USD)` to calculate Actual_COS

## Investigation Steps

### Step 1: Verify Cache Data ✅
**Action:** Check what's actually in the cached files
**Script:** `INVESTIGATE_LIMITED_FIELDS_DATA.py`
**Questions:**
- Is Google Ads Cost really zero in cache?
- Is GA4 Revenue available in joined data?
- What's the actual data structure?

### Step 2: Test Fallback Queries Directly
**Action:** Manually test campaign/customer-level queries for these accounts
**Questions:**
- Do these accounts have ANY spend in Google Ads?
- Is the spend in non-Shopping campaigns?
- Can we query at a different level (ad group, keyword)?

### Step 3: Check GA4 Revenue Availability
**Action:** Verify GA4 Revenue is available and can be used
**Questions:**
- Is GA4 Revenue populated in joined data?
- Can we use GA4 Revenue as proxy for Conversion Value?
- Should we modify Actual_COS calculation to use GA4 Revenue when Conversion Value is zero?

### Step 4: Investigate Why Fallbacks Return Zero
**Action:** Check if fallback queries are actually being executed correctly
**Questions:**
- Are the fallback queries using the correct date ranges?
- Are there errors in the fallback execution?
- Should we try different query structures?

## Proposed Solutions

### Solution 1: Use GA4 Revenue When Conversion Value is Zero ⭐ RECOMMENDED
**Modify:** `compute_comparison_df_with_ideal_cos()` function (line ~5668)

**Change:**
```python
# Current (line 5668):
comparison_df['Actual_COS'] = (pd.to_numeric(comparison_df[spend_col], errors='coerce') / 
                                pd.to_numeric(comparison_df[revenue_col], errors='coerce').replace(0, np.nan)) * 100

# Proposed:
# Use GA4 Revenue as fallback when Conversion Value is zero
revenue_col_primary = 'Conversion Value (USD)' if 'Conversion Value (USD)' in comparison_df.columns else None
revenue_col_fallback = 'GA4 Revenue' if 'GA4 Revenue' in comparison_df.columns else None

if spend_col:
    spend = pd.to_numeric(comparison_df[spend_col], errors='coerce').fillna(0)
    
    # Try primary revenue column first
    if revenue_col_primary:
        revenue = pd.to_numeric(comparison_df[revenue_col_primary], errors='coerce').replace(0, np.nan)
    else:
        revenue = pd.Series([np.nan] * len(comparison_df))
    
    # Fallback to GA4 Revenue if primary is zero/missing
    if revenue_col_fallback:
        ga4_revenue = pd.to_numeric(comparison_df[revenue_col_fallback], errors='coerce').replace(0, np.nan)
        revenue = revenue.fillna(ga4_revenue)
    
    comparison_df['Actual_COS'] = (spend / revenue) * 100
else:
    comparison_df['Actual_COS'] = np.nan
```

**Impact:**
- Allows Actual_COS calculation when GA4 Revenue exists but Conversion Value is zero
- Still requires spend data (Cost (USD)) to work

### Solution 2: Show Brands with GA4 Revenue Even When Actual_COS is N/A
**Modify:** `generate_html_report()` function (line ~4385)

**Change:**
- Don't filter out brands with N/A Actual COS if they have GA4 Revenue
- Add a note: "Actual COS not available (zero Google Ads spend), but GA4 Revenue shows activity"
- Show GA4 Revenue and GA4 Purchases in the report

**Impact:**
- Reports won't be empty
- Users can see which brands have revenue activity
- Highlights the data limitation

### Solution 3: Investigate Alternative Spend Sources
**Action:** Check if spend data can be obtained from:
- Google Ads account-level reports (different API endpoint)
- GA4 cost data (if available)
- Manual import of spend data
- Historical cached data that had spend

### Solution 4: Modify Fallback Query Logic
**Action:** Improve fallback mechanisms
- Try ad_group_level queries
- Try keyword_level queries  
- Try different date ranges
- Add more detailed error logging

## Immediate Next Steps

1. **Run Investigation Script** ✅
   - Execute `INVESTIGATE_LIMITED_FIELDS_DATA.py` to see actual cache data

2. **Check Console Logs** ✅
   - Already reviewed - confirms zero cost from all sources

3. **Implement Solution 1** (Use GA4 Revenue as fallback)
   - Modify `compute_comparison_df_with_ideal_cos()` function
   - Test with GoalieMonkey

4. **Implement Solution 2** (Show brands with GA4 Revenue)
   - Modify HTML report filtering logic
   - Add explanatory notes

5. **Test and Validate**
   - Run COS analysis for GoalieMonkey
   - Verify reports are no longer empty
   - Check that Actual_COS calculations are reasonable

## Questions to Answer

1. **Do these accounts actually have spend?**
   - Check Google Ads UI directly
   - Verify account-level spend exists

2. **Why can't we get spend from campaign/customer level?**
   - Are the queries correct?
   - Are there permission issues?
   - Is the data actually zero in Google Ads?

3. **Should we use GA4 Revenue as proxy?**
   - Is GA4 Revenue accurate enough?
   - Should we add a disclaimer?

4. **Can we import spend data manually?**
   - CSV import option?
   - Manual entry for these accounts?
