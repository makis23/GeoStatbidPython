# LIMITED_FIELDS Accounts Investigation Summary

## Problem Statement

**GoalieMonkey, HockeyMonkey CA, and HockeyMonkey US** don't generate HTML reports because:
- All brands are filtered out (0 brands remain)
- Root cause: `Actual_COS` is `N/A` for all brands
- Reports are generated (HTML, Excel, Statistical Methods) but HTML is empty

---

## Root Cause Analysis

### 1. **Google Ads Data Issue**

From console logs:
- **GoalieMonkey**: `Cost (USD): $0.00`, `Conversion Value (USD): $0.00`
- **HockeyMonkey CA**: `Cost (USD): $0.00`, `Conversion Value (USD): $0.00`
- **HockeyMonkey US**: Same issue (LIMITED_FIELDS account)

**Why?**
- These accounts use **SIMPLIFIED query** (LIMITED_FIELDS accounts)
- `shopping_performance_view` returns zero Cost/Conversion Value
- Fallback mechanisms (campaign-level, customer-level) also return zero

### 2. **Actual_COS Calculation Issue**

**Location**: `COS_OVERSEND_UNDERSPEND_ANALYZER.py` lines 5664-5670

```python
spend_col = next((c for c in comparison_df.columns if c == 'Cost (USD)' or 'Cost (USD)' in str(c)), None) or next((c for c in comparison_df.columns if 'cost' in c.lower() or 'spend' in c.lower()), None)
revenue_col = next((c for c in comparison_df.columns if c == 'Conversion Value (USD)' or 'Conversion Value (USD)' in str(c) or c == 'GA4 Revenue'), None) or next((c for c in comparison_df.columns if 'revenue' in c.lower() or 'conversion value' in c.lower()), None)

if spend_col and revenue_col:
    comparison_df['Actual_COS'] = (pd.to_numeric(comparison_df[spend_col], errors='coerce') / pd.to_numeric(comparison_df[revenue_col], errors='coerce').replace(0, np.nan)) * 100
else:
    comparison_df['Actual_COS'] = 0
```

**Problems:**
1. ✅ Revenue column selection **does** check for 'GA4 Revenue' as fallback
2. ❌ But if `Cost (USD)` is zero, `Actual_COS = 0 / revenue = 0` → Results in `NaN` or `0`
3. ❌ No fallback to use GA4 Revenue when Conversion Value is zero (but Cost might exist from campaign-level fallback)

### 3. **HTML Report Filtering**

**Location**: `generate_html_report()` function

The HTML report filters out:
- Brands with `Status == 'Not Profitable'`
- Brands with `Actual_COS == N/A` or `Actual_COS == 0` (when revenue is zero)

**Result**: All brands filtered out → Empty HTML report

---

## Data Available (From Console Logs)

### GoalieMonkey:
- ✅ **GA4 Revenue**: $23,052,462.95
- ✅ **GA4 Purchases**: 149,924
- ✅ **95 brands** in aggregated data
- ❌ **Cost (USD)**: $0.00
- ❌ **Conversion Value (USD)**: $0.00

### HockeyMonkey CA:
- ✅ **GA4 Revenue**: $6,741,060.89
- ✅ **GA4 Purchases**: 51,251
- ✅ **52 brands** in aggregated data
- ❌ **Cost (USD)**: $0.00
- ❌ **Conversion Value (USD)**: $0.00
- ❌ **Margin file missing**: `HockeyMonkey CA Margin.csv` not found

### HockeyMonkey US:
- Similar pattern expected

---

## Investigation Steps

### Step 1: Verify Cache Data
**Action**: Check what's actually in the cache files
- `GoalieMonkey_googleads_6278923025_*.pkl`
- `GoalieMonkey_ga4_product_*.pkl`
- `GoalieMonkey_joined_data.pkl`

**Script**: `INVESTIGATE_LIMITED_FIELDS_ACCOUNTS.py` (created)

### Step 2: Check Fallback Mechanisms
**Action**: Verify if campaign-level/customer-level fallbacks are working
- Check console logs for fallback messages
- Verify if fallback data is being used in join

**From logs**: Fallbacks tried but returned zero Cost

### Step 3: Verify GA4 Revenue in Joined Data
**Action**: Check if GA4 Revenue is present in `aggregated_df` when calculating Actual_COS
- Should be available (GA4 data is fetched and joined)
- Need to verify it's not being filtered out

### Step 4: Test Actual_COS Calculation Fix
**Action**: Modify `compute_comparison_df_with_ideal_cos()` to:
1. Use GA4 Revenue when Conversion Value is zero
2. Use campaign-level Cost when Shopping Cost is zero
3. Calculate Actual_COS even when one source is missing

---

## Recommended Solutions

### Solution 1: Fix Actual_COS Calculation (PRIORITY 1)

**Modify**: `compute_comparison_df_with_ideal_cos()` function

**Change**: Use GA4 Revenue as fallback when Conversion Value is zero

```python
# Current (line 5665):
revenue_col = next((c for c in comparison_df.columns if c == 'Conversion Value (USD)' or 'Conversion Value (USD)' in str(c) or c == 'GA4 Revenue'), None)

# Better: Explicitly check and fallback
if 'Conversion Value (USD)' in comparison_df.columns:
    cv_sum = pd.to_numeric(comparison_df['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
    if cv_sum > 0:
        revenue_col = 'Conversion Value (USD)'
    elif 'GA4 Revenue' in comparison_df.columns:
        revenue_col = 'GA4 Revenue'
    else:
        revenue_col = None
elif 'GA4 Revenue' in comparison_df.columns:
    revenue_col = 'GA4 Revenue'
else:
    revenue_col = None
```

**Also**: Use campaign-level Cost when Shopping Cost is zero (already attempted in fallback, but need to verify it's in aggregated_df)

### Solution 2: Modify HTML Report Filtering (PRIORITY 2)

**Modify**: `generate_html_report()` function

**Change**: Don't filter out brands with N/A Actual_COS if they have GA4 Revenue
- Show brands even if Actual_COS is N/A
- Add a note explaining why Actual_COS is N/A
- Still calculate Ideal_COS (from margin) even if Actual_COS is missing

### Solution 3: Improve Fallback Mechanisms (PRIORITY 3)

**Modify**: Google Ads fetch fallback logic

**Change**: Ensure campaign-level/customer-level Cost is properly merged into aggregated data
- Currently fallback tries to backfill, but may not be working for LIMITED_FIELDS accounts
- Verify the backfill logic is applied before aggregation

### Solution 4: Add Diagnostic Reporting (PRIORITY 4)

**Add**: Better diagnostics in console logs and reports
- Show why Actual_COS is N/A (zero Cost, zero Revenue, both?)
- Show what data sources are available (GA4 Revenue exists, Cost missing, etc.)
- Add recommendations in Statistical Methods Report

---

## Implementation Plan

### Phase 1: Quick Fix (Immediate)
1. ✅ Modify `Actual_COS` calculation to use GA4 Revenue when Conversion Value is zero
2. ✅ Modify HTML report to show brands with N/A Actual_COS (with explanation)
3. ✅ Test with GoalieMonkey

### Phase 2: Enhanced Fallback (Short-term)
1. ✅ Improve campaign-level Cost fallback integration
2. ✅ Verify fallback data is in aggregated_df
3. ✅ Test with all 3 LIMITED_FIELDS accounts

### Phase 3: Diagnostics (Medium-term)
1. ✅ Add detailed diagnostics to console logs
2. ✅ Add data availability summary to reports
3. ✅ Create investigation script output summary

---

## Testing Checklist

- [ ] Test GoalieMonkey with GA4 Revenue fallback
- [ ] Test HockeyMonkey CA with GA4 Revenue fallback
- [ ] Test HockeyMonkey US with GA4 Revenue fallback
- [ ] Verify HTML report shows brands (even with N/A Actual_COS)
- [ ] Verify Excel report has correct data
- [ ] Verify Statistical Methods Report explains the issue
- [ ] Check console logs for diagnostic messages

---

## Expected Outcomes

After fixes:
1. ✅ HTML reports will show brands (even if Actual_COS is N/A)
2. ✅ Actual_COS will be calculated using GA4 Revenue when Conversion Value is zero
3. ✅ Brands with margin data will show Ideal_COS (Mathematical)
4. ✅ Reports will explain why Actual_COS is N/A (zero Google Ads data)
5. ✅ Better diagnostics in console logs

---

## Files to Modify

1. **`COS_OVERSEND_UNDERSPEND_ANALYZER.py`**
   - Function: `compute_comparison_df_with_ideal_cos()` (lines 5664-5670)
   - Function: `generate_html_report()` (filtering logic)

2. **Test Script**: `INVESTIGATE_LIMITED_FIELDS_ACCOUNTS.py` (already created)

---

## Next Steps

1. **Run investigation script** to verify cache data
2. **Implement Solution 1** (Actual_COS calculation fix)
3. **Implement Solution 2** (HTML report filtering fix)
4. **Test with GoalieMonkey**
5. **Iterate based on results**
