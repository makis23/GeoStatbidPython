# Weekly Aggregation Implementation

## Summary

Changed the COS analyzer to use **weekly aggregation** instead of daily aggregation for modeling data preparation.

## Changes Made

### 1. Modified `prepare_historical_data_for_modeling()` Function

**Location**: `COS_OVERSEND_UNDERSPEND_ANALYZER.py` (lines ~6339-6505)

**Changes**:
- **Before**: Aggregated by `Brand + Date` (daily level)
- **After**: Aggregates by `Brand + Week` (weekly level)

**Key modifications**:
1. **Create Week column** from Date:
   ```python
   raw_data['Week'] = raw_data['Date'].dt.to_period('W-SUN').astype(str)
   ```
   - Uses ISO week format (Sunday as start of week)
   - Converts to string for grouping

2. **Aggregate by Brand + Week**:
   ```python
   grouped = raw_data.groupby([brand_col, 'Week'], as_index=False).agg(agg_dict)
   ```

3. **Add Week_Start and Week_End** dates for reference:
   ```python
   week_dates = raw_data.groupby([brand_col, 'Week'])['Date'].agg(['min', 'max']).reset_index()
   week_dates = week_dates.rename(columns={'min': 'Week_Start', 'max': 'Week_End'})
   grouped = grouped.merge(week_dates, on=[brand_col, 'Week'], how='left')
   ```

4. **Updated logging** to reflect weekly aggregation:
   - Changed "date-level" to "weekly"
   - Changed "Brand+Date" to "Brand+Week"
   - Added week count alongside date count

### 2. Updated Comments and Documentation

**Location**: Various locations in `COS_OVERSEND_UNDERSPEND_UNDERSPEND_ANALYZER.py`

**Changes**:
- Updated function docstring to reflect weekly aggregation
- Updated inline comments to mention "weekly" instead of "daily"
- Updated logging messages to reflect weekly aggregation

### 3. Updated Diagnostic Information Handling

**Location**: `COS_OVERSEND_UNDERSPEND_ANALYZER.py` (lines ~2044-2062)

**Changes**:
- Updated diagnostic info to handle `Week` column instead of `Date`
- Added support for `Week_Start` and `Week_End` columns
- Updated logging to use week range instead of date range

## Benefits

### 1. Addresses Data Sparsity
- **Daily aggregation**: Requires both spend AND revenue on the SAME day (very strict)
- **Weekly aggregation**: Requires both spend AND revenue in the SAME week (less strict)
- **Result**: More valid observations pass the filter

### 2. Captures Attribution Lag
- **Problem**: Spend on Monday, conversion on Tuesday → both days filtered out (daily)
- **Solution**: Both Monday and Tuesday are in the same week → week becomes valid observation (weekly)

### 3. Better for Low-Frequency Brands
- **Problem**: Brands that advertise sporadically lose most daily observations
- **Solution**: Weekly aggregation preserves more observations for sporadic advertisers

### 4. Expected Impact for Daniel House Club

**Before (Daily)**:
- 527 valid observations (0.025% retention)
- Mean: 6.43 observations per brand
- 79 brands (96%) use global fallback model

**After (Weekly - Expected)**:
- Estimated: 2,000-5,000 valid observations (much higher retention)
- Estimated: Mean: 25-60 observations per brand
- Estimated: 40-60 brands (50-75%) can use brand-specific models

## Trade-offs

### Advantages
- ✅ More valid observations (less filtering)
- ✅ More observations per brand
- ✅ More brands can use brand-specific models
- ✅ Better captures attribution lag
- ✅ Better for low-frequency brands

### Disadvantages
- ⚠️ Less granular (loses daily patterns)
- ⚠️ Fewer data points per brand (52 weekly vs 365 daily per year)
- ⚠️ May not match actual attribution windows
- ⚠️ Less useful for short-term optimization

## Technical Details

### Week Column Format
- **Format**: ISO week format (e.g., "2024-W01")
- **Start of week**: Sunday (`W-SUN`)
- **Type**: String (for grouping)

### Week_Start and Week_End Columns
- **Week_Start**: First date (minimum) in each week
- **Week_End**: Last date (maximum) in each week
- **Purpose**: Reference dates for the week (for reporting/display)

### Aggregation Logic
- **Spend**: Sum of all spend in the week
- **Revenue**: Sum of all revenue in the week
- **Margin_Pct**: First value (brand-level, same for all rows)
- **AOV**: Mean of AOV in the week

### Filtering
- **Still filters** to `spend > 0 AND revenue > 0`
- **But now** at weekly level instead of daily level
- **Result**: More observations pass the filter

## Testing

### What to Test
1. **Run on Daniel House Club** to verify:
   - More valid observations are created
   - More observations per brand
   - More brands can use brand-specific models
   - R² improves

2. **Run on other clients** (Simply Seattle, GroveMade) to verify:
   - Still works correctly
   - Results are reasonable
   - No regression in functionality

3. **Check logs** for:
   - Weekly aggregation messages
   - Week counts vs date counts
   - Observations per brand

## Next Steps

1. **Test the changes** on all clients
2. **Compare results** before/after weekly aggregation
3. **Monitor performance** to ensure improvements
4. **Document findings** in results analysis

## Notes

- **Seasonality features**: Should still work (extracted from raw data before aggregation)
- **Time series charts**: May need adjustment if they depend on daily granularity
- **Date columns**: Week_Start and Week_End are available for reference, but aggregation is by Week
- **Backward compatibility**: The function signature hasn't changed, so existing code should still work
