# Daniel House Club Data Investigation

## Problem Summary

**Daniel House Club has:**
- Lower COS Drivers R²: **43.1%** (vs 67.9% for GroveMade, 59.9% for Simply Seattle)
- Fewer observations per brand: **Mean 6.43** (vs 27.5 for GroveMade, 47.9 for Simply Seattle)

## Data Comparison

### Raw Data (Before Aggregation)

| Client | Raw Rows | Unique Dates |
|--------|----------|--------------|
| Daniel House Club | 2,103,286 | 730 |
| GroveMade | 122,728 | 730 |
| Simply Seattle | 1,949,473 | 726 |

**Observation:** Daniel House Club has the MOST raw rows (2.1M), even more than Simply Seattle (1.9M).

### Aggregated Data (After Filtering: spend > 0 AND revenue > 0)

| Client | Observations | Brands | Mean Obs/Brand | Unique Dates | Retention Rate |
|--------|--------------|--------|----------------|--------------|----------------|
| Daniel House Club | **527** | 82 | **6.43** | 345 | **0.025%** |
| GroveMade | 2,171 | 79 | 27.5 | 638 | 1.77% |
| Simply Seattle | 2,922 | 61 | 47.9 | 608 | 0.15% |

### COS Drivers Model Performance

| Client | R² | Interpretation |
|--------|----|----------------|
| Daniel House Club | **43.1%** | Moderate (43% of variance explained) |
| GroveMade | 67.9% | Strong (68% of variance explained) |
| Simply Seattle | 59.9% | Good (60% of variance explained) |

## Root Cause Analysis

### 1. **EXTREME DATA SPARSITY**

**Key Finding:** Daniel House Club has a **retention rate of only 0.025%** after filtering.

- **Raw rows:** 2,103,286
- **Valid observations (spend > 0 AND revenue > 0):** 527
- **Retention:** 527 / 2,103,286 = **0.025%**

**Comparison:**
- GroveMade: 1.77% retention (70x better!)
- Simply Seattle: 0.15% retention (6x better!)

**What this means:**
- 99.975% of Daniel House Club's raw data gets filtered out
- Most rows have zero spend OR zero revenue (or both)
- The data is extremely sparse - very few brand+date combinations have both spend and revenue

### 2. **Fewer Unique Dates After Aggregation**

**Daniel House Club:** 345 unique dates (after filtering)
**GroveMade:** 638 unique dates (after filtering)
**Simply Seattle:** 608 unique dates (after filtering)

**What this means:**
- Daniel House Club has valid data for only **47% of dates** (345/730)
- GroveMade has valid data for **87% of dates** (638/730)
- Simply Seattle has valid data for **84% of dates** (608/726)

### 3. **Fewer Observations Per Brand**

**Daniel House Club:** Mean 6.43 observations per brand (Min: 1, Max: 38)
**GroveMade:** Mean 27.5 observations per brand (Min: 1, Max: 225)
**Simply Seattle:** Mean 47.9 observations per brand (Min: 1, Max: 437)

**What this means:**
- With only 527 observations across 82 brands, each brand has very few data points
- 64 brands (78%) have <8 observations, so they use the global fallback model
- Only 18 brands (22%) have ≥8 observations for brand-specific models

### 4. **Lower R² Due to Data Scarcity**

**Why lower R²?**
- **Fewer observations** = less statistical power
- **Less data per brand** = weaker relationships can be detected
- **Sparser data** = more noise, less signal
- **More brands using global fallback** = less brand-specific insights

**R² Comparison:**
- GroveMade: 67.9% with 2,171 observations (79 brands) = 27.5 obs/brand
- Simply Seattle: 59.9% with 2,922 observations (61 brands) = 47.9 obs/brand
- Daniel House Club: 43.1% with 527 observations (82 brands) = 6.43 obs/brand

## Possible Explanations

### 1. **Data Structure Issues**

**Hypothesis:** Daniel House Club's data might be structured differently:
- More product-level rows (each product is a separate row)
- Less aggregation before joining
- More granular data (leading to more zero rows)

### 2. **Business Model Differences**

**Hypothesis:** Daniel House Club might have:
- More brands with sporadic advertising (only active on some dates)
- Lower overall advertising activity per brand
- More seasonal/infrequent advertising patterns

### 3. **Data Quality Issues**

**Hypothesis:** There might be:
- Tracking/attribution issues (revenue not properly attributed)
- Data collection issues (missing revenue data)
- Different data sources or formats

## Recommendations

### 1. **Investigate Data Sparsity**

**Action:** Check why 99.975% of rows get filtered out:
- How many rows have zero spend?
- How many rows have zero revenue?
- How many rows have both zero spend AND zero revenue?
- Is this expected based on the business model?

### 2. **Compare Data Extraction Methods**

**Action:** Compare how data is extracted for Daniel House Club vs others:
- Are we using the same aggregation method?
- Are Brand columns being identified correctly?
- Are Date columns being preserved correctly?

### 3. **Check Date Range and Coverage**

**Action:** Verify date ranges and coverage:
- Do all brands have data across the full date range?
- Are there periods with no data for specific brands?
- Is the date range consistent across clients?

### 4. **Consider Alternative Aggregation Strategies**

**Action:** If data sparsity is inherent to the business model:
- Consider aggregating to weekly/monthly instead of daily
- Consider aggregating by category instead of brand
- Consider excluding brands with <5 observations from modeling

### 5. **Focus on Reliable Brands**

**Action:** For actionable insights:
- Focus on the 18 brands with ≥8 observations (can use brand-specific models)
- Use global fallback model for the 64 brands with <8 observations
- Acknowledge that R² will be lower due to data scarcity

## Conclusion

The lower R² and fewer observations per brand for Daniel House Club are **primarily due to extreme data sparsity**:

1. **99.975% of raw data gets filtered out** (only 0.025% retention)
2. **Fewer unique dates with valid data** (345 vs 638/608)
3. **More brands with insufficient data** (64/82 brands use global fallback)
4. **Less statistical power** = lower R²

This is likely a **data structure/business model issue** rather than a code bug. Daniel House Club may have:
- More granular data (product-level rather than brand-level)
- More sporadic advertising patterns
- Different data collection/attribution methods

**Next Steps:**
1. Investigate the raw data structure to understand why so many rows get filtered
2. Compare data extraction methods across clients
3. Consider alternative aggregation strategies if sparsity is inherent
4. Focus analysis on the 18 brands with sufficient data (≥8 observations)
