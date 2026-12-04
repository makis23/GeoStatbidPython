# Daily Aggregation Baseline Results

## Current Status (Daily Aggregation)

These are the baseline results from **daily aggregation** (before implementing weekly aggregation). These numbers will be compared against the weekly aggregation results once we run the analysis.

### Daniel House Club (Daily Aggregation)

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 2,103,286 | Total rows before filtering |
| **Valid Rows** | 883 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 0.042% | 883 / 2,103,286 = 0.042% |
| **Unique Brands** | 161 | Total unique brands in data |
| **Brands with Both** | 82 | Brands with valid data (spend > 0 AND revenue > 0) |
| **Mean Rows per Brand** | ~10.8 | 883 / 82 = 10.8 valid observations per brand |
| **Unique Dates** | 730 | Total unique dates in data |
| **Rows with Spend** | 44,799 | Rows with spend > 0 |
| **Rows with Revenue** | 908 | Rows with revenue > 0 |
| **Rows with Both** | 883 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 43,916 | Rows with spend > 0 but revenue = 0 (attribution lag?) |
| **Rows Revenue No Spend** | 25 | Rows with revenue > 0 but spend = 0 (organic/other channels) |
| **Rows Neither** | 2,058,462 | Rows with neither spend nor revenue (97.9% of all rows!) |

**Key Issues:**
- ⚠️ **Extremely low retention** (0.042% - 99.958% filtered out)
- ⚠️ **97.9% of rows have neither spend nor revenue** (2,058,462 rows)
- ⚠️ **43,916 rows have spend but no revenue** (attribution lag?)
- ✅ **10.8 observations per brand** (above 8 threshold for brand-specific models)

### Simply Seattle (Daily Aggregation)

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 1,949,473 | Total rows before filtering |
| **Valid Rows** | 24,650 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 1.26% | 24,650 / 1,949,473 = 1.26% |
| **Unique Brands** | 66 | Total unique brands in data |
| **Brands with Both** | 61 | Brands with valid data |
| **Mean Rows per Brand** | ~404 | 24,650 / 61 = 404 valid observations per brand |
| **Unique Dates** | 726 | Total unique dates in data |
| **Rows with Spend** | 223,665 | Rows with spend > 0 |
| **Rows with Revenue** | 24,664 | Rows with revenue > 0 |
| **Rows with Both** | 24,650 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 199,015 | Rows with spend > 0 but revenue = 0 |
| **Rows Revenue No Spend** | 14 | Rows with revenue > 0 but spend = 0 |
| **Rows Neither** | 1,725,794 | Rows with neither spend nor revenue (88.5% of all rows) |

**Status:**
- ✅ **Good retention** (1.26% - better than Daniel House Club)
- ✅ **404 observations per brand** (excellent - well above 8 threshold)
- ✅ **All brands should qualify** for brand-specific models
- ⚠️ **88.5% of rows have neither** (better than Daniel House Club, but still high)

### GroveMade (Daily Aggregation)

| Metric | Value | Notes |
|--------|-------|-------|
| **Raw Rows** | 122,728 | Total rows before filtering |
| **Valid Rows** | 7,823 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Retention Rate** | 6.37% | 7,823 / 122,728 = 6.37% (BEST of all three!) |
| **Unique Brands** | 1 | Total unique brands (GroveMade uses product-level analysis) |
| **Brands with Both** | 1 | Products with valid data |
| **Mean Rows per Brand** | ~7,823 | 7,823 / 1 = 7,823 valid observations |
| **Unique Dates** | 730 | Total unique dates in data |
| **Rows with Spend** | 63,775 | Rows with spend > 0 |
| **Rows with Revenue** | 7,832 | Rows with revenue > 0 |
| **Rows with Both** | 7,823 | Rows with BOTH spend > 0 AND revenue > 0 |
| **Rows Spend No Revenue** | 55,952 | Rows with spend > 0 but revenue = 0 |
| **Rows Revenue No Spend** | 9 | Rows with revenue > 0 but spend = 0 |
| **Rows Neither** | 58,944 | Rows with neither spend nor revenue (48.0% of all rows) |

**Status:**
- ✅✅ **Excellent retention** (6.37% - best of all three!)
- ✅✅ **7,823 valid observations** (very high)
- ✅✅ **Product-level analysis** working well
- ✅ **Only 48% of rows have neither** (much better than others)

## Comparison Across Clients (Daily Aggregation)

| Client | Retention Rate | Valid Rows | Obs per Brand | Rows Neither % |
|--------|----------------|------------|---------------|----------------|
| **GroveMade** | **6.37%** ✅✅ | 7,823 | 7,823 | 48.0% |
| **Simply Seattle** | **1.26%** ✅ | 24,650 | 404 | 88.5% |
| **Daniel House Club** | **0.042%** ⚠️ | 883 | 10.8 | **97.9%** ⚠️ |

## Key Findings (Daily Aggregation)

### 1. GroveMade Has Best Retention
- **6.37% retention** (best of all three)
- Only 48% of rows have neither spend nor revenue
- Product-level analysis working well

### 2. Simply Seattle Has Good Results
- **1.26% retention** (good, but lower than GroveMade)
- **404 observations per brand** (excellent)
- All brands should qualify for brand-specific models

### 3. Daniel House Club Has Issues
- **0.042% retention** (very low - worst of all three)
- **97.9% of rows have neither spend nor revenue** (extremely high!)
- Only 10.8 observations per brand (still above 8 threshold, but low)
- **43,916 rows have spend but no revenue** (suggests attribution lag)

## Expected Impact of Weekly Aggregation

When we run weekly aggregation, we expect:

### Daniel House Club
- **Current**: 883 valid rows (0.042% retention), 10.8 obs/brand
- **Expected**: 1,500-3,000 valid rows (0.07-0.14% retention), 18-36 obs/brand
- **Reason**: Weekly aggregation should capture attribution lag (spend and revenue on different days in same week)

### Simply Seattle
- **Current**: 24,650 valid rows (1.26% retention), 404 obs/brand
- **Expected**: 50,000-100,000 valid rows (2.5-5.1% retention), 800-1,600 obs/brand
- **Reason**: Weekly aggregation should significantly improve retention

### GroveMade
- **Current**: 7,823 valid rows (6.37% retention)
- **Expected**: 15,000-30,000 valid rows (12-24% retention)
- **Reason**: Weekly aggregation should further improve already good retention

## Next Steps

1. **Run weekly aggregation** on all three clients
2. **Compare results** to this baseline (daily aggregation)
3. **Measure improvements** in:
   - Retention rate
   - Valid observations
   - Observations per brand
   - R² improvements
