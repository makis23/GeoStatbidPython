# Grovemade - Branded Shopping Incrementality Test
## Executive Summary for Management

---

## 1. Work Scope: What We're Trying to Answer

**The Big Question:**
If we run branded Shopping ads on mobile for Grovemade product searches, do we capture NEW clicks (incremental), or are we just paying for clicks we would have gotten organically anyway (cannibalization)?

**The Business Context:**
- Competitors often dominate the Shopping tile on mobile
- This pushes Grovemade's organic listing way down the page
- We want to know: Are ads creating new demand, or just replacing organic traffic?

**Why This Matters:**
- **If ads are incremental:** We're capturing demand that competitors were taking → Continue campaign
- **If ads are cannibalizing:** We're paying for traffic we already had → Pause or adjust strategy
- **If unclear:** Need more data or investigation

---

## 2. Our Process: How We're Testing This

### The Simple Idea
We're comparing what happens BEFORE ads vs AFTER ads:

1. **BEFORE ADS (Baseline Period):**
   - Measure organic search clicks for branded product queries
   - Build a forecast model to predict what organic clicks should be
   - This is our "expected" performance without ads

2. **AFTER ADS (Test Period):**
   - Measure organic search clicks during the test
   - Compare actual organic clicks vs our forecast
   - Also measure paid clicks from Google Ads

3. **The Comparison:**
   - If organic clicks stay the same or increase → Ads are INCREMENTAL ✅
   - If organic clicks drop significantly → Ads are CANNIBALIZING ❌
   - If organic stays within forecast range → UNCLEAR ⚠️

### Why This Works
- We're not turning ads off (which would hurt revenue)
- We're measuring if organic traffic changes when ads are on
- If organic drops when ads start, it means ads are replacing organic traffic
- If organic stays the same, ads are creating new demand

---

## 3. Logic & Thoughts: Why This Methodology

### Why Google Search Console (GSC) Data?
- **Primary metric:** Organic search clicks for branded product queries
- Shows what happens to organic traffic when ads are running
- More reliable than trying to measure total traffic (which combines multiple sources)

### Why Focus on Branded + Product Queries?
- These are queries that include "Grovemade" + product terms
- These queries trigger the Shopping tile (where competitors dominate)
- Excludes review/comparison queries (different intent)

### Why 18 Months of Baseline Data?
- Long enough to see seasonal patterns
- Accounts for holidays, product launches, trends
- More reliable forecast with more historical data

### Why Statistical Testing?
- Not just looking at numbers - using proper statistical methods
- Frequentist testing (p-values, confidence intervals)
- Bayesian analysis (probability of incrementality)
- Both methods must agree for high confidence decisions

---

## 4. Methodology: Step-by-Step

### Phase 1: Pre-Test (Baseline Forecast)

**What We Do:**
1. Fetch 18 months of Google Search Console data via API
   - Mobile searches only
   - Branded + product queries (excluding reviews)
   - Daily organic clicks

2. Build baseline forecast model
   - Accounts for seasonality (holidays, weekends)
   - Accounts for trends (growth patterns)
   - Forecasts next 90 days of expected organic clicks

3. Calculate test requirements
   - Minimum test duration (statistical power)
   - Recommended test duration
   - Minimum spend needed

4. Calculate minimum incrementality threshold
   - Based on StatBid ROI rules
   - Determines what % must be incremental to justify campaign

5. Generate baseline report
   - Forecast expectations
   - Test requirements
   - Query list to track

**Outputs:**
- Baseline forecast report (TXT)
- Excel file with:
  - Baseline 18 months data
  - Forecast 90 days
  - Baseline query list (175 queries to track)
  - Summary statistics

### Phase 2: Post-Test (Incrementality Analysis)

**What We Do:**
1. Fetch test period data via API
   - GSC organic clicks for test period
   - Google Ads paid clicks for test period

2. Compare baseline vs test
   - Baseline organic clicks/day vs Test organic clicks/day
   - Baseline organic vs Test total (organic + paid)

3. Statistical analysis
   - Frequentist test (Welch's t-test)
   - Bayesian analysis (Beta-Binomial)
   - Stop-fast decision logic

4. Determine incrementality
   - **INCREMENTAL:** Organic stays same/increases → Ads creating new demand
   - **CANNIBALIZATION:** Organic drops → Ads replacing organic traffic
   - **UNCLEAR:** Need more data

5. Generate incrementality report
   - Statistical test results
   - Incrementality determination
   - Decision recommendation

**Outputs:**
- Incrementality analysis report (TXT)
- Statistical test results
- Decision recommendation

---

## 5. Results: Baseline Forecast Analysis

### Baseline Data Quality

**Query Set:**
- **175 unique queries** (focused set of branded + product queries)
- **37,656 total clicks** over 18 months
- **498 days** with data
- **Average:** 75.61 clicks/day
- **Standard deviation:** 24.08 clicks/day

**What This Means:**
- Good sample size (18 months of data)
- Consistent traffic (average ~76 clicks/day)
- Moderate variability (some days higher, some lower)
- Focused query set (only tracking relevant queries)

### Forecast Model Results

**Forecast (Next 90 Days):**
- **Expected daily average:** 153.00 clicks/day
- **Range:** 47.56 to 265.67 clicks/day
- **95% confidence interval:** 92.36 to 213.64 clicks/day

**What This Means:**
- Forecast is about **2x the historical average** (153 vs 76 clicks/day)
- This indicates **strong growth trend** in organic traffic
- Wide range shows uncertainty (some days will be higher, some lower)
- Most days (95%) will be between 92-214 clicks

**Why Forecast is Higher:**
- **Trend:** Growing by 0.79 clicks/day
- **Seasonality:** Holiday periods boost traffic significantly
- **Model accounts for:** Growth patterns, weekly patterns, holidays

### Seasonality Patterns

**Weekly Patterns:**
- **Saturday:** 1.13x (13% above average)
- **Sunday:** 1.23x (23% above average) - Highest traffic day
- **Weekdays:** 0.88x-0.98x (slightly below average)

**Holiday Adjustments:**
- **Major holidays:** 1.60x to 2.07x multiplier
- **Peak periods:** Dec 20-21, 27-28 (2.07x - more than double!)

**What This Means:**
- Weekend traffic is higher than weekdays
- Holiday periods (especially Dec 20-29) show significant traffic boosts
- Model automatically adjusts for these patterns

### Test Requirements

**Minimum Test Duration:**
- **Minimum:** 40 days (statistical requirement)
- **Recommended:** 80 days (more robust)
- **Minimum spend:** $453.69

**What This Means:**
- Need at least 40 days to detect a reliable signal
- 80 days recommended for more confidence
- Low minimum spend suggests efficient testing

**Stop-Fast Criteria:**
- **Minimum before decision:** 7 days
- **Recommended check:** 14 days
- **Method:** Statistical testing (Frequentist + Bayesian)

**What This Means:**
- Can check early (after 14 days) for early signals
- But need at least 7 days before making any decision
- Uses proper statistical methods (not arbitrary thresholds)
- Both methods must agree for high confidence decision

### Minimum Incrementality Threshold

**StatBid ROI Requirements:**
- **Campaign cost:** $453.69
- **Investment size:** Small
- **Required ROI:** 20%
- **Minimum incremental revenue needed:** $544.42

**Incrementality % by ROAS:**
- **ROAS 2.0x:** 60% must be incremental
- **ROAS 3.0x:** 40% must be incremental
- **ROAS 4.0x:** 30% must be incremental
- **ROAS 5.0x:** 24% must be incremental

**What This Means:**
- If campaign has ROAS 3-4x, need 30-40% incrementality to meet StatBid threshold
- If ROAS is lower, need higher incrementality
- Break-even ROAS: 1.20x (at this ROAS, 100% must be incremental)

---

## 6. Analysis: How to Interpret Results

### How We Judge Results

**POSITIVE SIGNAL (Incremental):**
- Organic clicks in GSC for the query set **RISE above baseline forecast**
- **Interpretation:** Shopping presence is capturing demand competitors were taking
- **Action:** Continue campaign

**NEGATIVE SIGNAL (Cannibalization):**
- Organic clicks **DROP by approximately the same amount** as paid clicks RISE
- **Interpretation:** We are mainly paying for traffic we already had
- **Action:** Pause or adjust campaign strategy

**UNCERTAIN SIGNAL:**
- Organic clicks stay **within baseline forecast range**
- Paid clicks are incremental but organic unchanged
- **Action:** Extend test period or investigate further

### Key Metrics to Watch

1. **Organic Clicks vs Forecast:**
   - If organic stays above forecast → Incremental ✅
   - If organic drops below forecast → Cannibalization ❌
   - If organic stays within range → Unclear ⚠️

2. **Organic Drop Amount:**
   - If organic drops by same amount as paid gains → Full cannibalization
   - If organic drops partially → Partial incrementality
   - If organic doesn't drop → Fully incremental

3. **Statistical Confidence:**
   - High confidence: Both Frequentist and Bayesian agree
   - Moderate confidence: One method shows signal
   - Low confidence: Need more data

---

## 7. How to Run the Scripts

### Prerequisites
All data is fetched automatically via API - no manual exports needed!

**Required Access:**
- Google Search Console API access (already configured)
- Google Ads API access (already configured)
- Scripts handle authentication automatically

### Running the Analysis

**Option 1: Unified Script (Recommended)**

The unified script automatically detects whether to run pre-test or post-test:

```powershell
cd C:\Users\User\Documents\GeoStatbidPython
python grovemade_unified_analysis.py
```

**What It Does:**
- **Before ads launch:** Runs baseline forecast only (pre-test)
- **After ads launch:** Runs both baseline + incrementality analysis (post-test)
- Automatically detects mode based on `TEST_PERIOD_START` setting

**Option 2: Individual Scripts**

**Pre-Test (Baseline Forecast):**
```powershell
python grovemade_branded_shopping_test_design.py
```

**Post-Test (Incrementality Analysis):**
```powershell
python grovemade_incrementality_analysis_complete.py
```

### Configuration

**Before Ads Launch:**
- `TEST_PERIOD_START = None` in `grovemade_unified_analysis.py`
- Script runs baseline forecast only

**After Ads Launch:**
- Update `TEST_PERIOD_START = date(2025, 12, 20)` (when ads launched)
- Script automatically runs both baseline + incrementality analysis

---

## 8. Output Files

### Pre-Test Outputs (Baseline Forecast)

**Location:** `C:\Users\User\Documents\GeoStatbidPython\Grovemade_GSC_Analysis\`

1. **Baseline Forecast Report:** `Grovemade_Baseline_Forecast_Report_YYYYMMDD_HHMMSS.txt`
   - Full methodology
   - Baseline statistics
   - Forecast expectations
   - Test requirements
   - Minimum incrementality thresholds

2. **Excel File:** `Grovemade_Baseline_Forecast_Data_YYYYMMDD_HHMMSS.xlsx`
   - **Sheet 1: Baseline_18Months** - Historical organic clicks data
   - **Sheet 2: Forecast_90Days** - Forecasted organic clicks
   - **Sheet 3: Baseline_Query_List** - 175 queries to track during test
   - **Sheet 4: Summary** - Key statistics and requirements

### Post-Test Outputs (Incrementality Analysis)

**Location:** `C:\Users\User\Documents\GeoStatbidPython\Grovemade_GSC_Analysis\`

1. **Incrementality Report:** `Grovemade_Incrementality_Analysis_YYYYMMDD_HHMMSS.txt`
   - Statistical test results
   - Incrementality determination
   - Decision recommendation

2. **Excel File:** `Grovemade_Incrementality_Data_YYYYMMDD_HHMMSS.xlsx`
   - Baseline vs test comparison
   - Statistical test results
   - Daily breakdown

---

## 9. Clear Next Steps

### Immediate Next Steps (Pre-Test Complete)

1. ✅ **Baseline forecast completed** (this report)
2. ⏳ **Wait for campaign launch**
3. ⏳ **After launch:** Update `TEST_PERIOD_START` in unified script
4. ⏳ **Monitor GSC organic clicks daily** (optional, for awareness)
5. ⏳ **After minimum test period (40 days):** Run incrementality analysis
6. ⏳ **Make decision:** Continue (incremental) or Pause (cannibalization)

### During Test Period

**Daily Monitoring (Optional):**
- Check Google Search Console for organic clicks
- Compare to forecast expectations
- Watch for early signals (but don't make decisions until 14+ days)

**Early Check (After 14 Days):**
- Run unified script
- Check stop-fast criteria
- If both statistical methods agree on cannibalization → Can stop early
- Otherwise → Continue to full test period

**Full Test Period (40-80 Days):**
- Run unified script after minimum 40 days
- Get full incrementality analysis
- Make final decision based on results

### After Test Period

1. **Run Incrementality Analysis:**
   ```powershell
   python grovemade_unified_analysis.py
   ```
   (Make sure `TEST_PERIOD_START` is set)

2. **Review Results:**
   - Check incrementality report
   - Review statistical test results
   - Understand decision recommendation

3. **Make Decision:**
   - **If Incremental:** Continue campaign, scale if needed
   - **If Cannibalization:** Pause or adjust strategy
   - **If Unclear:** Extend test or investigate further

---

## 10. Expected Timeline

### Pre-Test Phase
- **Baseline Forecast:** ✅ Complete (Dec 19, 2025)
- **Duration:** 1 day (script execution)
- **Output:** Baseline forecast report + Excel file

### Test Period
- **Minimum Duration:** 40 days
- **Recommended Duration:** 80 days
- **Early Check:** 14 days (optional)
- **Minimum Spend:** $453.69

### Post-Test Phase
- **Incrementality Analysis:** 1 day (script execution)
- **Decision Making:** 1 day (review results)
- **Total:** ~42-82 days from campaign launch to decision

---

## 11. Key Insights from Baseline Forecast

### Strengths

1. **Strong Baseline Data:**
   - 18 months of historical data
   - 175 focused queries
   - 37,656 total clicks
   - Good statistical foundation

2. **Growth Trend Detected:**
   - Forecast shows 2x growth (153 vs 76 clicks/day)
   - Positive trend (+0.79 clicks/day)
   - Indicates healthy organic growth

3. **Clear Seasonality Patterns:**
   - Weekend traffic higher (Saturday +13%, Sunday +23%)
   - Holiday periods show significant boosts (2x multiplier)
   - Model accounts for these patterns

4. **Low Test Cost:**
   - Minimum spend: $453.69
   - Efficient testing approach
   - Low risk investment

5. **Statistical Rigor:**
   - Proper stop-fast criteria (not arbitrary)
   - Both Frequentist and Bayesian methods
   - High confidence decision-making

### What to Watch During Test

1. **Organic Clicks vs Forecast:**
   - If organic stays above forecast → Good sign (incremental)
   - If organic drops below forecast → Bad sign (cannibalization)
   - If organic stays within range → Unclear

2. **Drop Amount:**
   - If organic drops by same amount as paid gains → Full cannibalization
   - If organic drops partially → Partial incrementality
   - If organic doesn't drop → Fully incremental

3. **Timing:**
   - Check after 14 days for early signals
   - Full analysis after 40-80 days
   - Don't make decisions too early (need minimum 7 days)

### Expected Scenarios

**Best Case (Fully Incremental):**
- Organic clicks stay same or increase
- Paid clicks are all new demand
- Result: Continue campaign, scale if needed

**Worst Case (Full Cannibalization):**
- Organic clicks drop by same amount as paid gains
- Paying for traffic we already had
- Result: Pause or adjust strategy

**Middle Case (Partial Incrementality):**
- Organic drops partially
- Some paid clicks are new, some replace organic
- Result: Evaluate ROI, may need to adjust strategy

---

## 12. Technical Details (For Reference)

### Script Locations

- **Unified Script:** `grovemade_unified_analysis.py`
- **Pre-Test Script:** `grovemade_branded_shopping_test_design.py`
- **Post-Test Script:** `grovemade_incrementality_analysis_complete.py`
- **Helper Script:** `gsc_export_grovemade.py` (GSC API functions)

### Data Sources (All API-Based)

1. **Google Search Console API:**
   - Fetches organic search clicks
   - Mobile searches only
   - Branded + product queries
   - No manual exports needed

2. **Google Ads API:**
   - Fetches paid clicks, cost, conversions
   - Mobile shopping campaigns
   - No manual exports needed

### Key Parameters

- **Baseline Period:** 18 months
- **Forecast Period:** 90 days
- **Minimum Test Duration:** 40 days
- **Recommended Test Duration:** 80 days
- **Stop-Fast Minimum:** 7 days
- **Stop-Fast Check:** 14 days
- **Statistical Power:** 80% (alpha 0.05)

### Query Set

- **Included:** Branded + product queries (e.g., "grovemade desk pad")
- **Excluded:** Review/comparison queries (review, reviews, vs, comparison, compare)
- **Total Queries:** 175 unique queries
- **Tracking Policy:** ONLY baseline queries tracked (no new queries during test)

---

## 13. Understanding the Forecast

### Why Forecast is 2x Historical Average

The forecast shows 153 clicks/day vs historical 76 clicks/day. This is because:

1. **Growth Trend:** +0.79 clicks/day over 18 months
2. **Seasonality:** Holiday periods boost traffic significantly
3. **Model Accounts For:** All patterns in historical data

**This is Normal:**
- Forecast models predict future based on trends
- If historical shows growth, forecast reflects that
- Holiday periods (Dec 20-29) show 1.6x-2.07x multipliers

### How to Use the Forecast

**During Test:**
- Compare actual organic clicks to forecast
- If actual is above forecast → Incremental
- If actual is below forecast → Cannibalization
- If actual is within range → Unclear

**Example:**
- Forecast: 153 clicks/day
- Actual during test: 160 clicks/day → Above forecast → Incremental ✅
- Actual during test: 100 clicks/day → Below forecast → Cannibalization ❌
- Actual during test: 145 clicks/day → Within range → Unclear ⚠️

---

## 14. Stop-Fast Criteria Explained

### What is Stop-Fast?

Stop-fast means we can stop the test early if we detect clear cannibalization, saving money.

### How It Works

**Minimum Requirements:**
- Need at least 7 days of test data
- Recommended check after 14 days

**Statistical Methods:**
1. **Frequentist (Welch's t-test):**
   - Calculates p-value
   - If p < 0.05 AND significant decrease → Stop

2. **Bayesian (Beta-Binomial):**
   - Calculates probability of cannibalization
   - If probability > 80% → Stop

**Decision Rule:**
- **HIGH Confidence:** Both methods agree → Can stop early
- **MODERATE Confidence:** One method shows signal → Continue monitoring
- **LOW Confidence:** Neither shows signal → Continue to full test

### Why This is Better

- Not arbitrary thresholds
- Uses proper statistical methods
- Reduces false positives
- Saves money if clear cannibalization detected

---

## 15. Minimum Incrementality Threshold Explained

### What This Means

To justify continuing the campaign, we need to meet StatBid ROI requirements.

**StatBid Rules:**
- **Investment Size:** Small (<$5k), Medium ($5k-$10k), Large (>=$10k)
- **Required ROI:** Varies by payback period
  - Short (<90 days): 10-20%
  - Medium (90-365 days): 20-30%
  - Long (>365 days): 30-40%

**For This Campaign:**
- Investment Size: Small
- Payback Period: 90 days (medium)
- Required ROI: 20%
- Minimum Incremental Revenue: $544.42

### Incrementality % by ROAS

This shows what % of paid revenue must be incremental:

- **ROAS 2.0x:** 60% must be incremental
- **ROAS 3.0x:** 40% must be incremental
- **ROAS 4.0x:** 30% must be incremental
- **ROAS 5.0x:** 24% must be incremental

**Example:**
- If campaign has ROAS 3.0x and generates $1,000 revenue
- Need $400 (40%) to be incremental to meet threshold
- If only $300 (30%) is incremental → Doesn't meet threshold → Should pause

---

## 16. Summary

### What We've Done

1. ✅ **Baseline Forecast Complete:**
   - 18 months of historical data analyzed
   - Forecast model built (153 clicks/day expected)
   - Test requirements calculated (40-80 days, $453.69 minimum)
   - Minimum incrementality thresholds determined

2. ⏳ **Waiting for Campaign Launch:**
   - Once ads launch, update `TEST_PERIOD_START`
   - Run unified script for incrementality analysis

### What's Next

1. **Campaign Launch:**
   - Launch mobile branded Shopping ads
   - Update `TEST_PERIOD_START` in unified script

2. **During Test:**
   - Monitor organic clicks (optional)
   - Check after 14 days (early signal)
   - Continue to 40-80 days (full test)

3. **After Test:**
   - Run incrementality analysis
   - Review results
   - Make decision: Continue or Pause

### Key Takeaways

- **Strong Baseline:** 18 months data, clear patterns, good forecast
- **Low Risk:** Low minimum spend ($453.69), efficient testing
- **Statistical Rigor:** Proper methods, not arbitrary thresholds
- **Clear Decision Framework:** Incremental vs Cannibalization vs Unclear

---

## 17. Quick Reference

### Commands

**Unified Script (Recommended):**
```powershell
cd C:\Users\User\Documents\GeoStatbidPython
python grovemade_unified_analysis.py
```

**Individual Scripts:**
```powershell
# Pre-test (baseline forecast)
python grovemade_branded_shopping_test_design.py

# Post-test (incrementality analysis)
python grovemade_incrementality_analysis_complete.py
```

### File Locations

**Output Files:**
- `C:\Users\User\Documents\GeoStatbidPython\Grovemade_GSC_Analysis\`

**Configuration:**
- `grovemade_unified_analysis.py` - Set `TEST_PERIOD_START` here

### Key Dates

- **Baseline Period:** 18 months (Aug 2024 - Dec 2025)
- **Forecast Period:** Next 90 days
- **Minimum Test Duration:** 40 days
- **Recommended Test Duration:** 80 days
- **Early Check:** 14 days

### Interpretation Guide

- ✅ **INCREMENTAL:** Organic stays same/increases → Continue campaign
- ❌ **CANNIBALIZATION:** Organic drops significantly → Pause campaign
- ⚠️ **UNCLEAR:** Organic within forecast range → Need more data

---

**Questions?** Contact the analytics team for support with implementation or interpretation.

**Last Updated:** December 19, 2025



