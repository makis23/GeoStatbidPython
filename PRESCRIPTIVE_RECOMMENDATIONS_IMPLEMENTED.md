# Prescriptive Recommendations Implementation

**Date:** January 8, 2026  
**Status:** ✅ Implemented

## Summary

Based on the Google Ads bidding methods documentation, we've implemented **prescriptive recommendations** that tell analysts exactly what changes to make in Google Ads.

---

## What Changed

### Before (General Recommendations):
- "Reduce Spend"
- "Increase Spend"
- "Set Target"
- "Add Data"

### After (Prescriptive Recommendations):
- **Overspenders**: "Increase Target ROAS from 2.50 to 2.75 (Target: 5.00)"
- **Underspenders**: "Decrease Target ROAS from 10.00 to 9.00 (Target: 3.57)"
- **No Ideal Target**: "Add brand to margin CSV to calculate ideal COS target"
- **No Revenue**: "No performance data - start advertising or check tracking"

---

## How It Works

### Formula: ROAS = 1 / COS

**Example:**
- 20% COS = 5.0 ROAS (1 / 0.20 = 5.0)
- 10% COS = 10.0 ROAS (1 / 0.10 = 10.0)
- 5% COS = 20.0 ROAS (1 / 0.05 = 20.0)

### For Overspenders (Actual COS > Ideal COS):
1. Calculate Current ROAS: `1 / (Actual COS / 100)`
2. Calculate Target ROAS: `1 / (Ideal COS / 100)`
3. **Recommendation**: Increase Target ROAS by 10% (gradual change)
   - Formula: `Recommended ROAS = min(Current ROAS × 1.10, Target ROAS)`
   - This gives the algorithm room to learn without going past the target

### For Underspenders (Actual COS < Ideal COS):
1. Calculate Current ROAS: `1 / (Actual COS / 100)`
2. Calculate Target ROAS: `1 / (Ideal COS / 100)`
3. **Recommendation**: Decrease Target ROAS by 10% (gradual change)
   - Formula: `Recommended ROAS = max(Current ROAS × 0.90, Target ROAS)`
   - This allows more spend while moving toward the target

---

## New Columns Added

### `Current_ROAS`
- Calculated as: `1 / (Actual COS / 100)`
- Shows the current ROAS based on actual performance
- Only calculated for brands with Actual COS > 0

### `Target_ROAS`
- Calculated as: `1 / (Ideal COS / 100)`
- Shows the target ROAS based on ideal COS
- Only calculated for brands with Ideal COS > 0

### `Recommended_Action` (Updated)
- Now contains prescriptive text like:
  - "Increase Target ROAS from 2.50 to 2.75 (Target: 5.00)"
  - "Decrease Target ROAS from 10.00 to 9.00 (Target: 3.57)"

---

## Best Practices (From Documentation)

### Gradual Changes
- **Make changes 10-20% at a time**
- **Wait 1-2 weeks between changes**
- This prevents resetting the learning period

### Initial Target Setting
- Set initial target **10-15% worse** than recent performance
- This gives the algorithm room to learn
- Then gradually optimize toward the true goal

### Portfolio Strategies
- Group multiple campaigns under a single Portfolio bid strategy
- This allows campaigns to share data
- Speeds up learning and improves stability

### When to Use tROAS vs tCPA
- **Always prefer tROAS** if conversion value (revenue) tracking exists
- **Use tCPA** only for:
  - Lead-gen clients (all leads valued equally)
  - Extremely stable AOV (rare)
  - Low-volume campaigns without enough conversion data

---

## Example Output

### Overspender Example:
```
Brand: Mitchell & Ness
Actual COS: 41.79%, Ideal COS: 10.05%
Current ROAS: 2.39, Target ROAS: 9.95
→ Increase Target ROAS from 2.39 to 2.63 (Target: 9.95)
```

### Underspender Example:
```
Brand: Impulse
Actual COS: 0.88%, Ideal COS: 28.05%
Current ROAS: 113.64, Target ROAS: 3.57
→ Decrease Target ROAS from 113.64 to 102.28 (Target: 3.57)
```

---

## Implementation Details

### Code Location
- **Function**: `calculate_prescriptive_recommendation()` in `COS_OVERSEND_UNDERSPEND_ANALYZER.py`
- **Called from**: `compare_actual_vs_target_cos()` function
- **Applied to**: All brands in the comparison DataFrame

### Logic Flow
1. Check brand status (Overspender, Underspender, No Ideal Target, No Revenue)
2. Calculate Current ROAS and Target ROAS
3. For overspenders: Recommend 10% increase (capped at target)
4. For underspenders: Recommend 10% decrease (floored at target)
5. Format recommendation as prescriptive text

### Display Updates
- Console output now shows Current ROAS and Target ROAS
- Excel export includes `Current_ROAS` and `Target_ROAS` columns
- Recommendations are shown in prescriptive format

---

## Next Steps

1. ✅ **Test the recommendations** with actual client data
2. ✅ **Verify ROAS calculations** are correct
3. ⚠️ **Consider adding campaign-level recommendations** (if we have campaign data)
4. ⚠️ **Add manual bidding recommendations** (for accounts not using Smart Bidding)
5. ⚠️ **Add Performance Max specific guidance** (no bid adjustments available)

---

## Notes

- **Smart Bidding Only**: These recommendations assume the account is using Target ROAS (tROAS) or Target CPA (tCPA)
- **Manual Bidding**: For accounts using manual bidding, recommendations would need to be different (Max CPC adjustments)
- **Performance Max**: Bid adjustments don't work in PMax, so recommendations focus on target ROAS only
- **Learning Period**: Analysts should wait 5-14 days after making changes before making further adjustments

---

**Last Updated:** January 8, 2026  
**Status:** ✅ Implemented and Ready for Testing
