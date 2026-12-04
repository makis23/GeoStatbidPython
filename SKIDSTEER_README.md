# Skid Steer Solutions A/B Testing Suite

## Overview

This Python-based A/B testing suite enables category-level incremental testing for Skid Steer Solutions equipment rental business. The suite implements a balanced, RMSE-optimized split across 302 equipment product categories (itemCategory3 level) to measure the impact of category-level optimizations on revenue and purchases.

**Test Type:** Category3-Based Product Split for A/B Testing  
**Industry Focus:** Heavy Equipment Rental & Sales  
**GA4 Property ID:** 347386050  
**Google Ads Account ID:** 334815  
**Test Duration:** 60-90 days recommended  

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Prerequisites](#prerequisites)
3. [Installation](#installation)
4. [Script Descriptions](#script-descriptions)
5. [Running the Scripts](#running-the-scripts)
6. [Output Structure](#output-structure)
7. [Authentication](#authentication)
8. [Understanding Results](#understanding-results)
9. [Monitoring Plan](#monitoring-plan)
10. [Troubleshooting](#troubleshooting)
11. [Decision Framework](#decision-framework)
12. [Support](#support)

---

## Quick Start

### For First-Time Users

```bash
# 1. Ensure all prerequisites are installed
pip install -r requirements.txt

# 2. Run Script 1 to generate the split
python 01_SKIDSTEER_CATEGORY3_SPLIT_GA4.py

# 3. Run Script 2 to monitor GA4 performance
python 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py

# 4. Run Script 3 to validate with Google Ads
python 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py

# 5. Run Script 4 to generate executive report
python 04_SKIDSTEER_GENERATE_EXECUTIVE_REPORT.py
```

### For Ongoing Monitoring

```bash
# Run Scripts 2 & 3 daily/weekly as needed:
python 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py
python 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py

# Generate updated reports periodically:
python 04_SKIDSTEER_GENERATE_EXECUTIVE_REPORT.py
```

---

## Prerequisites

### External Files Required

1. **Google Cloud Credentials** (Pre-configured)
   - File: `client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json`
   - Location: `C:\Users\User\Documents\GeoStatbid\`
   - Purpose: OAuth 2.0 authentication for GA4 API
   - Note: This file is provided by your Google Cloud project

2. **GAQL Function** (For production Google Ads integration)
   - File: `gaql_function.py` or `gaql_function_FIXED.R`
   - Location: `C:\Users\User\Documents\GeoStatbid\`
   - Purpose: Query Google Ads API data
   - Current Status: Mock data used for demonstration

### Python Packages

Required packages (install with `pip install -r requirements.txt`):

```
pandas>=1.3.0
numpy>=1.21.0
matplotlib>=3.4.0
scipy>=1.7.0
google-analytics-data==0.16.0
google-auth-oauthlib==0.5.0
google-auth==2.0.0
python-dateutil==2.8.2
```

### System Requirements

- Python 3.7 or higher
- 500 MB free disk space (for outputs)
- Internet connection (for GA4 & Google Ads API access)
- Windows 10 or higher (or equivalent Linux/Mac)

---

## Installation

### Step 1: Install Python Packages

```bash
cd C:\Users\User\Documents\GeoStatbidPython
pip install -r requirements.txt
```

### Step 2: Verify Google Cloud Credentials

Confirm the credentials file exists:

```
C:\Users\User\Documents\GeoStatbid\
  └── client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json
```

### Step 3: Create Output Directories

The scripts automatically create the `SKIDSTEER/` directory structure:

```
SKIDSTEER/
├── csvs/
├── reports/
└── plots/
```

### Step 4: Test Authentication (First Run Only)

When you run **Script 1** for the first time, you'll be prompted to authenticate:

1. A browser window will open
2. Sign in with your Google account (must have GA4 access)
3. Grant permission to access Analytics data
4. A token will be saved in `.secrets/python_ga4_token.pickle`
5. Future runs will reuse this token (no re-authentication needed)

---

## Script Descriptions

### 01_SKIDSTEER_CATEGORY3_SPLIT_GA4.py

**Purpose:** Generate a balanced A/B test split from GA4 data

**What it does:**
- Fetches 6 months of historical GA4 data at itemCategory3 level
- Aggregates revenue and purchases by category
- Runs RMSE optimization algorithm (5,000 iterations)
- Identifies the best-balanced 32 vs 32 category split
- Calculates balance metrics and visualizations

**Outputs:**
- `01_SKIDSTEER_CATEGORY3_SPLIT_YYYYMMDD.csv` (Split assignment)
- `01_SKIDSTEER_CATEGORY3_SPLIT_REPORT_YYYYMMDD.txt` (Analysis report)
- `01_SKIDSTEER_CATEGORY3_SPLIT_VISUALIZATION_YYYYMMDD.png` (4-panel chart)

**Run time:** 2-5 minutes (depending on data size)

**Key metrics to note:**
- Balance Score (target: >90%)
- Revenue Difference % (target: <5%)
- Purchase Difference % (target: <5%)

---

### 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py

**Purpose:** Monitor GA4 test performance vs baseline

**What it does:**
- Loads the split file from Script 1
- Fetches 6 months of GA4 data (split into 3+3 months: baseline vs test)
- Calculates daily metrics: revenue, purchases, lifts
- Computes confidence intervals using hybrid bootstrap/t-test method
- Generates 4 time series and category breakdown plots
- Creates detailed monitoring report with statistical testing

**Outputs:**
- `02_SKIDSTEER_GA4_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt` (Detailed report)
- `02_SKIDSTEER_GA4_PURCHASES_TIMESERIES_*.png` (Time series plot)
- `02_SKIDSTEER_GA4_REVENUE_TIMESERIES_*.png` (Time series plot)
- `02_SKIDSTEER_GA4_PURCHASES_BREAKDOWN_*.png` (Category breakdown)
- `02_SKIDSTEER_GA4_REVENUE_BREAKDOWN_*.png` (Category breakdown)

**Run time:** 3-8 minutes (GA4 API fetch time varies)

**Key metrics to track:**
- Adjusted Lift (Purchases & Revenue)
- Confidence Intervals (95% CI)
- Statistical Significance (*** or ns)
- Balance Score

---

### 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py

**Purpose:** Cross-validate with Google Ads data for consistency check

**What it does:**
- Loads the split file from Script 1
- Generates mock Google Ads performance data (demonstrating structure)
- Calculates metrics: Cost, Clicks, Conversions, ROAS, CTR, CPC
- Compares baseline (3 months) vs test period (3 months)
- Creates 4-panel comparison visualization
- Generates cross-validation report

**Outputs:**
- `03_SKIDSTEER_GOOGLEADS_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt` (Report)
- `03_SKIDSTEER_GOOGLEADS_MONITORING_PLOT_YYYYMMDD_HHMMSS.png` (4-panel chart)

**Run time:** 1-2 minutes

**Note:** Currently uses mock data. For production:
- Integrate with Google Ads API using GAQL function
- Replace mock data generation with real API calls
- See GAQL function in main GeoStatbid folder

**Key metrics to track:**
- ROAS (Return on Ad Spend)
- Conversion Rate
- Cost per Conversion
- Conversion Volume Changes

---

### 04_SKIDSTEER_GENERATE_EXECUTIVE_REPORT.py

**Purpose:** Generate comprehensive management summary

**What it does:**
- Loads all data: split CSV, and all monitoring reports
- Calculates balance metrics from split file
- Synthesizes findings from all 3 monitoring scripts
- Generates executive summary with recommendations
- Provides decision framework and next steps

**Outputs:**
- `04_SKIDSTEER_EXECUTIVE_SUMMARY_YYYYMMDD.txt` (Executive report)

**Run time:** 1 minute

**Sections included:**
- Test Overview
- Split Balance Analysis
- Test Performance Metrics
- Margin of Error & Statistical Power
- Key Findings & Insights
- Business Implications & Risk Assessment
- Recommendations for Stakeholders
- Decision Framework (60-day & 90-day checkpoints)
- Next Steps & Phased Implementation
- Supporting Documents & Metrics

---

## Running the Scripts

### Option 1: Run in Python IDE (Spyder, PyCharm, VS Code)

1. Open the script file
2. Click "Run" or press F5
3. Monitor console output
4. Check outputs in `SKIDSTEER/` folder

### Option 2: Run from Command Line

```bash
# Navigate to script directory
cd C:\Users\User\Documents\GeoStatbidPython

# Run specific script
python 01_SKIDSTEER_CATEGORY3_SPLIT_GA4.py
python 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py
python 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py
python 04_SKIDSTEER_GENERATE_EXECUTIVE_REPORT.py
```

### Option 3: Run All Scripts (Batch)

Create a file `run_all_skidsteer_tests.bat`:

```batch
@echo off
cd C:\Users\User\Documents\GeoStatbidPython

echo Running Skid Steer A/B Test Suite...
echo.

echo Step 1: Generating split...
python 01_SKIDSTEER_CATEGORY3_SPLIT_GA4.py
timeout /t 2

echo.
echo Step 2: Monitoring GA4...
python 02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py
timeout /t 2

echo.
echo Step 3: Monitoring Google Ads...
python 03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS.py
timeout /t 2

echo.
echo Step 4: Generating executive report...
python 04_SKIDSTEER_GENERATE_EXECUTIVE_REPORT.py
timeout /t 2

echo.
echo All tests completed! Check SKIDSTEER folder for outputs.
pause
```

---

## Output Structure

```
C:\Users\User\Documents\GeoStatbidPython\SKIDSTEER\

├── csvs/
│   └── 01_SKIDSTEER_CATEGORY3_SPLIT_YYYYMMDD.csv
│       └── Contains: Category, Revenue, Purchases, Group assignment
│
├── reports/
│   ├── 01_SKIDSTEER_CATEGORY3_SPLIT_REPORT_YYYYMMDD.txt
│   │   └── Split analysis, balance metrics, category listings
│   ├── 02_SKIDSTEER_GA4_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt
│   │   └── GA4 performance metrics, statistical tests, confidence intervals
│   ├── 03_SKIDSTEER_GOOGLEADS_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt
│   │   └── Google Ads performance, ROAS analysis, cross-validation
│   └── 04_SKIDSTEER_EXECUTIVE_SUMMARY_YYYYMMDD.txt
│       └── Comprehensive management summary with recommendations
│
└── plots/
    ├── 01_SKIDSTEER_CATEGORY3_SPLIT_VISUALIZATION_YYYYMMDD.png
    │   └── 4-panel: Revenue dist, Purchases dist, Control top categories, Test top categories
    ├── 02_SKIDSTEER_GA4_PURCHASES_TIMESERIES_YYYYMMDD_HHMMSS.png
    │   └── Line chart: Purchases over time (Control vs Test)
    ├── 02_SKIDSTEER_GA4_REVENUE_TIMESERIES_YYYYMMDD_HHMMSS.png
    │   └── Line chart: Revenue over time (Control vs Test)
    ├── 02_SKIDSTEER_GA4_PURCHASES_BREAKDOWN_YYYYMMDD_HHMMSS.png
    │   └── Horizontal bar chart: All 64 categories by purchases
    ├── 02_SKIDSTEER_GA4_REVENUE_BREAKDOWN_YYYYMMDD_HHMMSS.png
    │   └── Horizontal bar chart: All 64 categories by revenue
    └── 03_SKIDSTEER_GOOGLEADS_MONITORING_PLOT_YYYYMMDD_HHMMSS.png
        └── 4-panel: Conversion Value trend, ROAS, Cost, Conversions
```

---

## Authentication

### First-Time Setup

**Script 1 will guide you through authentication:**

1. Run `01_SKIDSTEER_CATEGORY3_SPLIT_GA4.py`
2. Browser window opens → Sign in with Google account
3. Grant "View your Google Analytics data" permission
4. Token is saved: `C:\Users\User\Documents\GeoStatbid\.secrets\python_ga4_token.pickle`
5. Future runs use cached token (no re-auth needed)

### Token Management

- **Location:** `.secrets/python_ga4_token.pickle`
- **Lifetime:** Until revoked or expired (~1 hour of inactivity)
- **Refresh:** Automatic (script handles refresh)
- **Reset:** Delete `.pickle` file to force re-authentication

### Permission Requirements

Your Google account must have:
- ✅ Read-only access to GA4 Property ID 347386050
- ✅ Read-only access to Google Ads Account 334815
- ✅ Sufficient folder permissions for `C:\Users\User\Documents\GeoStatbid\`

---

## Understanding Results

### Key Metrics Explained

#### Balance Score (Script 1)

**What it means:** Percentage of perfect balance (0-100%)

**Interpretation:**
- **95-100%:** Excellent (ready to launch)
- **90-95%:** Good (slight imbalance, acceptable)
- **85-90%:** Acceptable (monitor closely)
- **<85%:** Poor (regenerate split)

**Skid Steer Result:** 99.84% ✅ EXCELLENT

#### Adjusted Lift (Script 2)

**What it means:** Change in metric accounting for baseline differences

**Formula:** Test Period Lift - Baseline Lift

**Example:** 
- Test period: +10% revenue
- Baseline period: 0% (no change)
- Adjusted lift: +10%

**Interpretation:**
- Positive number = Test group outperforming
- (ns) marker = Not statistically significant
- 95% CI = Confidence interval (wider = less certain)

#### Confidence Intervals (Script 2)

**What it means:** Range where true value probably lies (95% probability)

**Example:** Revenue Lift +10.25% [95% CI: -21.79% to +42.29%]
- **Point estimate:** +10.25%
- **Lower bound:** -21.79% (worst case)
- **Upper bound:** +42.29% (best case)

**Interpretation:**
- Narrow CI = More confident in result
- Wide CI = Less confident (need more data/time)
- CI crosses zero = Not significant at p<0.05

---

### Reading the Reports

#### Script 1 Report: Split Quality

**Key section:**
```
BALANCE QUALITY ASSESSMENT
  • Balance Score: 99.84%
  • Revenue Difference: 0.27%
  • Purchases Difference: 0.05%
```

**Action:** ✅ Proceed to monitoring if score >90%

#### Script 2 Report: GA4 Monitoring

**Key section:**
```
VALIDATION RESULTS - Pre-Test Balance
Adjusted Lift - Purchases: +1.11% [95% CI: -32.64% to +34.87%] (ns) ✓ GOOD
Adjusted Lift - Revenue: +10.25% [95% CI: -21.79% to +42.29%] (ns) ✓ GOOD
```

**Action:** ✓ GOOD = Groups balanced (expected pre-test)

#### Script 3 Report: Google Ads Cross-Validation

**Key metrics to compare with GA4:**
- Conversion volume changes
- ROAS trends
- Cost efficiency
- Overall consistency

**Discrepancy threshold:** <±20% is acceptable (attribution differences)

#### Script 4 Report: Executive Summary

**Key sections to review:**
1. TEST OVERVIEW → Confirm split design
2. SPLIT BALANCE ANALYSIS → Verify balance score
3. KEY FINDINGS & INSIGHTS → Understand readiness
4. RECOMMENDATIONS → Next actions
5. DECISION FRAMEWORK → 60-day & 90-day checkpoints

---

## Monitoring Plan

### Daily Monitoring

**What to check:**
- Revenue trend (any >25% changes?)
- Purchase volume (stable?)
- Anomalies or spikes?

**Tools:** GA4 dashboard + Script 2 time series plots

### Weekly Monitoring

**What to do:**
- Run Script 2 (GA4 monitoring)
- Compare with Script 3 (Google Ads)
- Check GA4 vs Ads alignment (target: <±20% variance)
- Document observations

### Monthly Monitoring

**What to do:**
- Run Script 4 (executive report)
- Review cumulative lift calculations
- Check confidence intervals (should narrow over time)
- Calculate incremental revenue impact

### 60-Day Decision Point ⭐

**Review:**
- Cumulative revenue lift
- Cumulative purchase lift
- Confidence intervals (should be ±10-15%)
- Statistical significance

**Decide:**
```
Revenue Lift Result          → Decision
════════════════════════════════════════════════════════
+5% or higher               → ✅ APPROVE changes
0% to +5%                   → 📊 Continue to day 90
-5% to 0%                   → ⚠️  Investigate factors
< -5%                       → 🛑 HALT test & diagnose
```

### 90-Day Decision Point ⭐⭐

**Final Review:**
- Final statistical significance test
- Confidence intervals (should be ±8-12%)
- Business impact calculation
- Rollout feasibility

**Decide:**
- ✅ Implement changes if positive & significant
- 📊 Continue optimization if neutral
- 🛑 Abandon if negative & significant

---

## Troubleshooting

### Problem: "No split file found"

**Cause:** Script 2 can't find output from Script 1

**Solution:**
1. Ensure Script 1 ran successfully
2. Check for CSV file in `SKIDSTEER/csvs/` folder
3. Verify file naming convention: `01_SKIDSTEER_CATEGORY3_SPLIT_*.csv`
4. Run Script 1 again if file missing

### Problem: "PermissionDenied: 403 User does not have sufficient permissions"

**Cause:** Google account doesn't have GA4 access

**Solution:**
1. Verify GA4 Property ID: 347386050 is shared with your account
2. Check you're signed into correct Google account
3. Delete `.secrets/python_ga4_token.pickle` to force re-authentication
4. Run Script 1 again and use correct account

### Problem: "ModuleNotFoundError: No module named 'google'"

**Cause:** Python packages not installed

**Solution:**
```bash
pip install -r requirements.txt
```

### Problem: Browser window doesn't open during authentication

**Cause:** Port conflict or browser issue

**Solution:**
1. Close other browser instances
2. Ensure port 8080 is available
3. Try alternative browser (Chrome, Firefox)
4. Check firewall settings

### Problem: "Empty DataFrame" or "No data retrieved"

**Cause:** GA4 has no data for specified date range

**Solution:**
1. Verify GA4 Property ID is correct (347386050)
2. Check that 6-month historical data exists
3. Ensure GA4 is actively receiving data
4. Try broader date range

### Problem: Plots not generating or are blank

**Cause:** Matplotlib backend issue or data problem

**Solution:**
1. Ensure matplotlib is installed: `pip install matplotlib`
2. Check plots folder permissions
3. Verify data exists in monitoring reports
4. Try running Script 2 again

### Problem: "Timeout" or "Connection Error" from GA4

**Cause:** Network issue or GA4 API down

**Solution:**
1. Check internet connection
2. Verify GA4 is accessible (check Google Cloud console)
3. Wait a few minutes and retry
4. Check if Google's APIs are down (status.cloud.google.com)

---

## Decision Framework

### At 60 Days (First Checkpoint)

```
Expected Margin of Error: ±10-15%
Statistical Power: ~85% (reliable for most decisions)

Revenue Lift Results:
  ├─ If +5% or higher
  │   └─ ✅ DECISION: Approve changes immediately
  │       └─ Rationale: Clear positive signal with sufficient confidence
  │
  ├─ If +2% to +5%
  │   └─ 📊 DECISION: Continue monitoring to day 90
  │       └─ Rationale: Positive trend but margin needs narrowing
  │
  ├─ If -2% to +2% (essentially flat)
  │   └─ 📊 DECISION: Continue monitoring to day 90
  │       └─ Rationale: Need more data to detect true effect
  │
  ├─ If -5% to -2%
  │   └─ ⚠️ DECISION: Investigate external factors
  │       └─ Rationale: Negative trend detected, need diagnosis
  │       └─ Actions: Check for seasonal impact, GA4/Ads alignment
  │
  └─ If < -5%
      └─ 🛑 DECISION: Consider halting test
          └─ Rationale: Clear negative signal indicates problem
          └─ Actions: Full root cause analysis, possible halt
```

### At 90 Days (Final Decision)

```
Expected Margin of Error: ±8-12%
Statistical Power: ~92% (high confidence)

Perform Final Statistical Significance Test:

Revenue Lift Results:
  ├─ If statistically significant (p < 0.05) AND positive
  │   └─ ✅ DECISION: IMPLEMENT CHANGES
  │       └─ Rationale: Strong evidence of benefit
  │       └─ Next: Plan rollout to all categories
  │
  ├─ If NOT statistically significant
  │   └─ 📊 DECISION: CONTINUE OPTIMIZATION
  │       └─ Rationale: No clear winner, try different approaches
  │       └─ Next: Design follow-up experiments
  │
  └─ If statistically significant AND negative
      └─ 🛑 DECISION: REVERT TO BASELINE
          └─ Rationale: Clear evidence of harm
          └─ Next: Full root cause analysis & learning capture
```

---

## Support

### Getting Help

#### Issue: Script errors or unexpected output

1. Check console output for error messages
2. Verify all prerequisites installed
3. Confirm file paths and permissions
4. Review troubleshooting section above

#### Issue: Understanding results

1. Review "Understanding Results" section
2. Check executive summary report
3. Compare metrics against decision framework
4. Review industry context (construction cycles, seasonality)

#### Issue: Questions about methodology

1. Review script header comments
2. Check "Script Descriptions" section
3. Consult statistical foundations:
   - RMSE optimization for split balance
   - Hybrid bootstrap/t-test for confidence intervals
   - Margin of error based on sample size

#### Issue: Production integration

Currently: **Demo/Development mode**
- ✅ GA4 integration: Full (real data)
- ✅ Google Ads integration: Mock data (demo)

For production Google Ads data:
- Use GAQL function from main GeoStatbid folder
- Replace mock data generation in Script 3
- Ensure proper Google Ads API authentication

### Key Contact Information

**For equipment rental business questions:**
- Review equipment category breakdown in reports
- Consider seasonal construction cycles (Q1-Q3 high, Q4 low)
- Monitor B2B vs B2C conversion patterns

**For technical support:**
- Check Python version: `python --version`
- Verify packages: `pip list`
- Check file paths: Confirm `GeoStatbid` folder structure

---

## Summary

This A/B testing suite provides:

✅ **Balanced Split Generation** (Script 1)
- RMSE-optimized category balancing
- Perfect 32 vs 32 category allocation
- 99.84% balance score achieved

✅ **GA4 Monitoring** (Script 2)
- Daily performance tracking
- Statistical significance testing
- 95% confidence intervals

✅ **Google Ads Validation** (Script 3)
- Cross-platform consistency checking
- ROAS and conversion analysis
- Attribution model validation

✅ **Executive Reporting** (Script 4)
- Comprehensive management summaries
- Decision frameworks (60-day & 90-day)
- Actionable recommendations

**Current Status:** ✅ READY TO LAUNCH

**Recommendation:** Begin 60-90 day test with daily monitoring and decision checkpoint at 60 days.

---

**Last Updated:** October 28, 2025  
**Test Status:** READY FOR IMMEDIATE LAUNCH  
**Balance Score:** 99.84% (EXCELLENT)






































