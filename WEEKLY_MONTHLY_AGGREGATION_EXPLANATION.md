# Weekly/Monthly Aggregation - Why It Might Help (And Trade-offs)

## Current Approach: Daily Aggregation

The current code aggregates data by **Brand + Date** (daily level):

```python
# Line 6446: Aggregate by Brand + Date (daily)
grouped = raw_data.groupby([brand_col, 'Date'], as_index=False).agg(agg_dict)

# Line 6472-6475: Filter to valid data (BOTH spend > 0 AND revenue > 0 on the SAME day)
grouped = grouped[
    (grouped['Actual_Spend'] > 0) & 
    (grouped['Actual_Revenue'] > 0)
].copy()
```

## The Problem with Daily Aggregation

### Why Data Gets Filtered Out

**Daniel House Club**: 99.975% of rows get filtered out (527 valid observations out of 2.1M raw rows)

**Why?**
- **Requirement**: Both spend > 0 AND revenue > 0 on the SAME day
- **Reality**: Many brand+date combinations don't meet this requirement

### Examples of Why Daily Aggregation is Strict

**Scenario 1: Attribution Lag**
- **Monday**: Brand spends $100 (spend > 0, revenue = 0)
- **Tuesday**: Conversion happens, $200 revenue (spend = 0, revenue > 0)
- **Result**: Neither Monday nor Tuesday is a valid observation (both get filtered out)
- **Lost data**: The $100 spend → $200 revenue relationship is lost

**Scenario 2: Sporadic Advertising**
- **Week 1**: Brand spends $50 on Monday, $30 on Wednesday (no revenue those days)
- **Week 1**: Brand gets $200 revenue on Friday (no spend that day)
- **Result**: All 3 days get filtered out (no day has both spend AND revenue)
- **Lost data**: The $80 spend → $200 revenue relationship is lost

**Scenario 3: Low-Frequency Brands**
- **Brand X**: Only advertises 2 days per week
- **Brand X**: Only gets conversions 1 day per week
- **Result**: Most days have either spend OR revenue, but not both
- **Lost data**: Most brand+date combinations get filtered out

## How Weekly/Monthly Aggregation Would Help

### The Idea

Instead of aggregating by **Brand + Date** (daily), aggregate by **Brand + Week** or **Brand + Month**:

```python
# Hypothetical: Weekly aggregation
# Create week column
raw_data['Week'] = raw_data['Date'].dt.to_period('W')

# Aggregate by Brand + Week (instead of Brand + Date)
grouped = raw_data.groupby([brand_col, 'Week'], as_index=False).agg(agg_dict)

# Filter to valid data (BOTH spend > 0 AND revenue > 0 in the SAME week)
grouped = grouped[
    (grouped['Actual_Spend'] > 0) & 
    (grouped['Actual_Revenue'] > 0)
].copy()
```

### Why This Would Help

**Scenario 1: Attribution Lag (Fixed)**
- **Monday**: Brand spends $100 (spend > 0, revenue = 0)
- **Tuesday**: Conversion happens, $200 revenue (spend = 0, revenue > 0)
- **Weekly aggregation**: Both Monday and Tuesday are in the same week
- **Result**: Week becomes valid observation (spend = $100, revenue = $200)
- **Data preserved**: The spend → revenue relationship is captured

**Scenario 2: Sporadic Advertising (Fixed)**
- **Week 1**: Brand spends $50 on Monday, $30 on Wednesday (no revenue those days)
- **Week 1**: Brand gets $200 revenue on Friday (no spend that day)
- **Weekly aggregation**: All days are in the same week
- **Result**: Week becomes valid observation (spend = $80, revenue = $200)
- **Data preserved**: The spend → revenue relationship is captured

**Scenario 3: Low-Frequency Brands (Helped)**
- **Brand X**: Advertises 2 days per week, gets conversions 1 day per week
- **Weekly aggregation**: As long as there's ANY spend and ANY revenue in the same week
- **Result**: More weeks become valid observations
- **Data preserved**: More brand+week combinations pass the filter

### Expected Impact

**Daniel House Club (Daily Aggregation)**:
- 527 valid observations from 2.1M raw rows (0.025% retention)
- Mean: 6.43 observations per brand
- 79 brands (96%) have <8 observations → use global fallback model

**Daniel House Club (Weekly Aggregation - Hypothetical)**:
- **Estimated**: 2,000-5,000 valid observations (much higher retention)
- **Estimated**: Mean: 25-60 observations per brand (much higher)
- **Estimated**: 40-60 brands (50-75%) have ≥8 observations → can use brand-specific models

**Why?**
- More brand+week combinations have both spend AND revenue (attribution lag is less of an issue)
- Less strict requirement (spend and revenue don't need to be on the same day)
- More observations per brand → more brands can use brand-specific models

## Trade-offs

### Advantages

1. **More Valid Observations**
   - Higher retention rate (more data passes the filter)
   - More observations per brand
   - More brands can use brand-specific models

2. **Captures Attribution Lag**
   - Spend and revenue don't need to be on the same day
   - Better matches how advertising actually works (attribution windows)

3. **Better for Low-Frequency Brands**
   - Brands that advertise sporadically benefit
   - Less data loss from strict daily matching

### Disadvantages

1. **Less Granular Data**
   - Weekly/monthly aggregation loses daily patterns
   - Can't see day-to-day fluctuations
   - Less precision for time-series analysis

2. **Fewer Data Points**
   - Weekly: ~52 observations per brand per year (vs ~365 daily)
   - Monthly: ~12 observations per brand per year (vs ~365 daily)
   - Less data for modeling (but still more valid observations overall)

3. **Attribution Window Mismatch**
   - **Weekly**: Assumes 7-day attribution window (may not match actual attribution)
   - **Monthly**: Assumes 30-day attribution window (may not match actual attribution)
   - **Daily**: No attribution window assumption (but strict matching requirement)

4. **Less Realistic for Fast-Changing Campaigns**
   - Weekly/monthly aggregation may mask rapid changes
   - Less useful for short-term optimization
   - Daily is better for responsive campaigns

## When Would Weekly/Monthly Help?

### Good Fit For:
- **Low-frequency brands** (sparse advertising)
- **Long attribution windows** (conversions happen days/weeks after click)
- **Sparse data** (most brand+date combinations get filtered out)
- **Stable campaigns** (not rapidly changing)

### Not Good Fit For:
- **High-frequency brands** (daily advertising)
- **Short attribution windows** (conversions happen same day)
- **Dense data** (most brand+date combinations are valid)
- **Rapidly changing campaigns** (need daily precision)

## Recommendation for Daniel House Club

### Current Situation
- **Extreme sparsity**: 99.975% of data gets filtered out
- **Low observations per brand**: Mean 6.43 (very low)
- **Most brands use global fallback**: 79/82 brands (96%)

### Should We Use Weekly/Monthly?

**Maybe - but need to test first:**

1. **Investigate first**: Why is the data so sparse?
   - Is it attribution lag? (spend and revenue on different days)
   - Is it sporadic advertising? (brands only active on some days)
   - Is it data quality issues? (missing revenue attribution)
   - Is it business model differences? (different data structure)

2. **Test weekly aggregation** on Daniel House Club:
   - Aggregate by Brand + Week instead of Brand + Date
   - Compare retention rate (valid observations / raw rows)
   - Compare observations per brand
   - Compare R² (will it improve?)

3. **Compare to other clients**:
   - Why does GroveMade have 1.77% retention vs Daniel House Club's 0.025%?
   - Is GroveMade's data structured differently?
   - Does GroveMade have less attribution lag?

### If Weekly/Monthly Helps:

**Benefits:**
- ✅ More valid observations
- ✅ More observations per brand
- ✅ More brands can use brand-specific models
- ✅ Better R² (more reliable models)
- ✅ Better captures attribution lag

**Costs:**
- ⚠️ Less granular (lose daily patterns)
- ⚠️ Fewer data points per brand (52 weekly vs 365 daily)
- ⚠️ May not match actual attribution windows
- ⚠️ Less useful for short-term optimization

## Conclusion

**Weekly/Monthly aggregation would help IF:**
- The sparsity is due to **attribution lag** (spend and revenue on different days)
- The sparsity is due to **sporadic advertising** (brands only active on some days)
- The goal is to **increase observations per brand** (get more brands to ≥8 observations)

**Weekly/Monthly aggregation would NOT help IF:**
- The sparsity is due to **data quality issues** (missing revenue attribution)
- The sparsity is due to **business model differences** (different data structure)
- The goal is to **maintain daily granularity** (need day-to-day patterns)

**Recommendation**: Investigate first, then test weekly aggregation on Daniel House Club to see if it improves retention rate and observations per brand.
