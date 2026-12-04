# Simply Seattle vs Grovemade - Incrementality Test Comparison
## Key Differences Explained

---

## 1. TEST METHODOLOGY

### Simply Seattle: Geographic Split (A/B Test)
- **Method:** Geographic split using ZIP codes
- **Test Group:** Ads turned OFF in 1,510 ZIP codes
- **Control Group:** Ads stay ON in 1,509 ZIP codes
- **Comparison:** Test group sales vs Control group sales
- **Type:** True A/B test (simultaneous comparison)

### Grovemade: Before/After Comparison
- **Method:** Time-based comparison (before vs after ads launch)
- **Baseline Period:** 18 months BEFORE ads launched
- **Test Period:** Time AFTER ads launched
- **Comparison:** Baseline organic clicks vs Test period organic clicks
- **Type:** Pre-post comparison (not a true A/B test)

**Key Difference:**
- **Seattle:** Compares two groups at the same time (geographic split)
- **Grovemade:** Compares same group at different times (before vs after)

---

## 2. DATA SOURCES

### Simply Seattle
1. **Shopify Sales Data** (Primary)
   - Daily sales by ZIP code
   - Total sales dollars and order counts
   - **Currently:** Manual CSV export (needs automation)
   - **Future:** Should be automated via Shopify API

2. **Google Ads Data** (Secondary)
   - Cost and conversion value by ZIP code
   - **Status:** Automated via API

### Grovemade
1. **Google Search Console (GSC) Data** (Primary)
   - Organic search clicks for branded queries
   - Mobile searches only
   - **Status:** Fully automated via API

2. **Google Ads Data** (Secondary)
   - Paid clicks, cost, conversions
   - **Status:** Fully automated via API

**Key Difference:**
- **Seattle:** Uses sales data (Shopify) - measures business outcome
- **Grovemade:** Uses click data (GSC) - measures traffic behavior
- **Seattle:** Partially manual (Shopify needs automation)
- **Grovemade:** Fully automated (all data via API)

---

## 3. PRIMARY METRICS

### Simply Seattle
- **Primary Metric:** Shopify sales (dollars and orders)
- **What It Measures:** Actual business revenue
- **Unit:** Dollars and order counts
- **Granularity:** Daily by ZIP code

### Grovemade
- **Primary Metric:** Google Search Console organic clicks
- **What It Measures:** Organic search traffic behavior
- **Unit:** Click counts
- **Granularity:** Daily by query

**Key Difference:**
- **Seattle:** Measures revenue (business outcome)
- **Grovemade:** Measures clicks (traffic behavior)
- **Seattle:** More direct business impact measurement
- **Grovemade:** More focused on traffic source behavior

---

## 4. TEST DESIGN APPROACH

### Simply Seattle
- **Split Method:** Geographic (ZIP codes)
- **Balancing:** Algorithm balances historical sales between groups
- **Groups:** Test (ads OFF) vs Control (ads ON)
- **Excluded:** Low-volume ZIPs (2,702 ZIPs excluded)
- **Balance Quality:** $0.01 difference in sales (0.00%)

### Grovemade
- **Split Method:** Time-based (before vs after)
- **Baseline:** 18 months of historical data
- **Forecast:** Statistical model predicts expected organic clicks
- **Query Set:** 175 branded + product queries (fixed list)
- **No Geographic Split:** All traffic measured together

**Key Difference:**
- **Seattle:** Geographic split with balanced groups
- **Grovemade:** Time-based comparison with forecast model
- **Seattle:** True experimental design (A/B test)
- **Grovemade:** Observational study (before/after)

---

## 5. AUTOMATION LEVEL

### Simply Seattle
- **Google Ads:** ✅ Fully automated (API)
- **Shopify:** ❌ Manual CSV export (needs automation)
- **Daily Monitoring:** Requires manual Shopify export each day
- **Status:** Partially automated

### Grovemade
- **Google Search Console:** ✅ Fully automated (API)
- **Google Ads:** ✅ Fully automated (API)
- **Daily Monitoring:** Fully automated (just run script)
- **Status:** Fully automated

**Key Difference:**
- **Seattle:** Needs daily manual Shopify export
- **Grovemade:** Everything automated, just run script
- **Seattle:** More manual work required
- **Grovemade:** Zero manual work

---

## 6. SCRIPT STRUCTURE

### Simply Seattle
- **Single Script:** `simply_seattle_incrementality_test_design.py`
- **Modes:**
  - First run: Test design (creates Test/Control groups)
  - Daily run: `--daily` flag for monitoring
- **Output:** Excel with ZIP assignments, daily tracking files

### Grovemade
- **Unified Script:** `grovemade_unified_analysis.py`
- **Modes:**
  - Pre-test: Baseline forecast (before ads launch)
  - Post-test: Incrementality analysis (after ads launch)
- **Auto-Detection:** Automatically detects which mode to run
- **Output:** Baseline forecast report, incrementality analysis report

**Key Difference:**
- **Seattle:** Two modes (design vs monitoring)
- **Grovemade:** Two phases (pre-test vs post-test)
- **Seattle:** Manual mode selection (`--daily` flag)
- **Grovemade:** Automatic mode detection

---

## 7. TEST DURATION

### Simply Seattle
- **Minimum:** 7 days (statistical requirement)
- **Recommended:** 30 days (more robust)
- **Conservative:** 60 days (if assuming 50% incrementality)
- **Calculation:** Based on effect size and noise

### Grovemade
- **Minimum:** 40 days (statistical requirement)
- **Recommended:** 80 days (more robust)
- **Early Check:** 14 days (stop-fast criteria)
- **Calculation:** Based on baseline variance and expected effect

**Key Difference:**
- **Seattle:** Shorter minimum (7 days)
- **Grovemade:** Longer minimum (40 days)
- **Seattle:** Faster to get early signals
- **Grovemade:** Needs more time for reliable results

---

## 8. STOP-FAST CRITERIA

### Simply Seattle
- **Not Implemented:** No early stopping mechanism
- **Approach:** Run full test period, then analyze
- **Decision:** Made after test period ends

### Grovemade
- **Implemented:** Statistical stop-fast criteria
- **Minimum:** 7 days before any decision
- **Early Check:** 14 days (recommended)
- **Methods:** Frequentist (p-value) + Bayesian (probability)
- **Decision:** Can stop early if clear cannibalization detected

**Key Difference:**
- **Seattle:** No early stopping (run full period)
- **Grovemade:** Can stop early if clear signal (saves money)
- **Seattle:** Simpler (just wait for full period)
- **Grovemade:** More sophisticated (statistical early stopping)

---

## 9. STATISTICAL METHODS

### Simply Seattle
- **Primary:** Simple comparison (Test vs Control sales)
- **Metrics:** Sales difference, percentage difference
- **Confidence:** Based on number of days (LOW/MODERATE/HIGH)
- **Statistical Tests:** Not explicitly implemented

### Grovemade
- **Primary:** Statistical testing (Frequentist + Bayesian)
- **Frequentist:** Welch's t-test (p-values, confidence intervals)
- **Bayesian:** Beta-Binomial analysis (posterior probabilities)
- **Combined:** Both methods must agree for high confidence
- **Stop-Fast:** Uses statistical methods for early decisions

**Key Difference:**
- **Seattle:** Simpler comparison (difference in means)
- **Grovemade:** Advanced statistical testing (multiple methods)
- **Seattle:** Easier to understand
- **Grovemade:** More rigorous statistically

---

## 10. INTERPRETATION OF RESULTS

### Simply Seattle
- **Incremental:** Test group sales LOWER than Control → Ads working ✅
- **Cannibalization:** Test group sales SAME as Control → Ads not working ❌
- **Unclear:** Small difference → Need more data ⚠️
- **Logic:** If sales drop when ads off, ads were creating sales

### Grovemade
- **Incremental:** Organic clicks stay same/increase → Ads creating new demand ✅
- **Cannibalization:** Organic clicks drop significantly → Ads replacing organic ❌
- **Unclear:** Organic within forecast range → Need more data ⚠️
- **Logic:** If organic doesn't drop when ads on, ads are incremental

**Key Difference:**
- **Seattle:** Measures sales impact (direct business outcome)
- **Grovemade:** Measures traffic behavior (indirect indicator)
- **Seattle:** More direct (revenue impact)
- **Grovemade:** More nuanced (traffic source behavior)

---

## 11. RISK LEVEL

### Simply Seattle
- **Risk:** Medium
- **Why:** Turning ads OFF in test ZIPs could lose revenue
- **Mitigation:** Balanced groups ensure equal revenue risk
- **Reversible:** Can turn ads back on anytime

### Grovemade
- **Risk:** Low
- **Why:** Not turning ads off, just measuring organic behavior
- **Mitigation:** No revenue impact during test
- **Reversible:** N/A (no intervention needed)

**Key Difference:**
- **Seattle:** Higher risk (ads turned off in test areas)
- **Grovemade:** Lower risk (no ads turned off)
- **Seattle:** More experimental (true A/B test)
- **Grovemade:** More observational (before/after study)

---

## 12. WHEN TO USE EACH METHOD

### Use Simply Seattle Method When:
- ✅ You have sales data by geography (ZIP codes, states, etc.)
- ✅ You can control ad targeting by geography
- ✅ You want to measure direct revenue impact
- ✅ You're comfortable with turning ads off in some areas
- ✅ You have balanced geographic groups

### Use Grovemade Method When:
- ✅ You have Google Search Console data
- ✅ You want to measure organic traffic behavior
- ✅ You can't or don't want to turn ads off
- ✅ You want fully automated analysis
- ✅ You want statistical early stopping

---

## 13. SUMMARY TABLE

| Aspect | Simply Seattle | Grovemade |
|--------|----------------|-----------|
| **Method** | Geographic A/B test | Before/After comparison |
| **Test Group** | Ads OFF in ZIPs | N/A (time-based) |
| **Control Group** | Ads ON in ZIPs | Baseline period |
| **Primary Data** | Shopify sales | GSC organic clicks |
| **Primary Metric** | Revenue (dollars) | Clicks (count) |
| **Automation** | Partial (Shopify manual) | Full (all API) |
| **Test Duration** | 7-30 days | 40-80 days |
| **Stop-Fast** | No | Yes (statistical) |
| **Statistical Methods** | Simple comparison | Advanced (Frequentist + Bayesian) |
| **Risk Level** | Medium (ads off) | Low (no ads off) |
| **Interpretation** | Direct revenue impact | Traffic behavior |
| **Best For** | Revenue-focused, geographic control | Traffic-focused, no intervention |

---

## 14. KEY TAKEAWAYS

### Simply Seattle Strengths:
- ✅ Direct revenue measurement
- ✅ True A/B test design
- ✅ Faster minimum test (7 days)
- ✅ Clear interpretation (sales impact)

### Simply Seattle Weaknesses:
- ❌ Requires turning ads off (risk)
- ❌ Manual Shopify export needed
- ❌ No early stopping mechanism
- ❌ Simpler statistical approach

### Grovemade Strengths:
- ✅ Fully automated (all API)
- ✅ No risk (ads stay on)
- ✅ Advanced statistical methods
- ✅ Early stopping saves money
- ✅ Forecast model accounts for seasonality

### Grovemade Weaknesses:
- ❌ Longer minimum test (40 days)
- ❌ Measures clicks, not revenue directly
- ❌ More complex to understand
- ❌ Requires GSC data access

---

## 15. RECOMMENDATION

**Choose Simply Seattle if:**
- You need to measure direct revenue impact
- You can turn ads off in some areas
- You want faster results (7-30 days)
- You have Shopify sales data by geography

**Choose Grovemade if:**
- You can't turn ads off
- You want fully automated analysis
- You have GSC data access
- You want advanced statistical methods
- You want early stopping capability

**Ideal Future State:**
- **Seattle:** Automate Shopify data extraction (like Grovemade's GSC automation)
- **Grovemade:** Already fully automated (ideal state)

---

**Last Updated:** December 22, 2025



