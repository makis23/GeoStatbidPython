# Date Periods Explanation for Grovemade Incrementality Analysis

## THE TWO PERIODS

### **1. BASELINE PERIOD (Before Ads)**
- **Purpose:** Establish baseline organic performance
- **Duration:** 16 months (480 days)
- **Date Range:** 2024-08-23 to 2025-12-14
- **Data Source:** GSC only (no ads running)
- **Used By:** GSC incrementality analysis script

### **2. TEST PERIOD (During Ads)**
- **Purpose:** Compare performance during ads vs baseline
- **Duration:** 30 days (or from ads launch to now)
- **Date Range:** 2025-11-16 to 2025-12-16 (example - update when ads launch)
- **Data Sources:** 
  - GSC (organic clicks)
  - Google Ads (paid clicks)
- **Used By:** Both GSC and Google Ads scripts

---

## HOW THE SCRIPTS USE THESE PERIODS

### **GSC Script (`gsc_eda_grovemade.py`):**
- Fetches **baseline period** data (16 months)
- Creates baseline dataset for comparison

### **GSC Incrementality Analysis (`gsc_incrementality_analysis_grovemade.py`):**
- Loads **baseline period** data (from GSC script)
- Fetches **test period** data (30 days)
- Compares baseline vs test period

### **Google Ads Script (`fetch_grovemade_googleads_mobile_campaign.py`):**
- Should fetch **test period** data only (30 days)
- This matches the GSC test period for comparison
- **NOT** the baseline period (ads weren't running then)

---

## CURRENT SETUP

### **GSC Incrementality Analysis:**
- Baseline: 2024-08-23 to 2025-12-14 (479 days)
- Test Period: 2025-11-16 to 2025-12-16 (29 days)

### **Google Ads Script:**
- Currently: 2024-08-23 to 2025-12-16 (16 months) ❌ **WRONG**
- Should be: 2025-11-16 to 2025-12-16 (30 days) ✅ **CORRECT**

---

## WHY THIS MATTERS

For incrementality analysis, you need to compare:
- **GSC Test Period** (organic clicks during ads): 2025-11-16 to 2025-12-16
- **Google Ads Test Period** (paid clicks during ads): 2025-11-16 to 2025-12-16

**Same period = Fair comparison**

If Google Ads fetches 16 months, it includes:
- Baseline period (when ads weren't running) - not needed
- Test period (when ads were running) - needed

This makes the comparison inaccurate.

---

## SOLUTION

Update `fetch_grovemade_googleads_mobile_campaign.py` to use:
- **START_DATE = TEST_PERIOD_START** (2025-11-16)
- **END_DATE = TEST_PERIOD_END** (2025-12-16)

This matches the GSC test period exactly.

---

## SUMMARY

**For Incrementality Analysis:**
1. **Baseline Period (GSC only):** 16 months before ads
2. **Test Period (GSC + Google Ads):** 30 days during ads (same dates for both)

**Both GSC and Google Ads scripts should use the TEST PERIOD dates for comparison.**





