# 🧪 Dungarees A/B Testing Suite (Python)

**Automated Category2-Based Split Generation & Monitoring for Dungarees**

A complete Python implementation for generating balanced A/B test splits using GA4 data and monitoring test performance across GA4 and Google Ads platforms. Built for statistical reliability and executive decision-making.

---

## 📋 Table of Contents

1. [Quick Start](#quick-start)
2. [Prerequisites & Required Files](#prerequisites--required-files)
3. [Installation](#installation)
4. [Script Overview](#script-overview)
5. [Running the Scripts](#running-the-scripts)
6. [Output Structure](#output-structure)
7. [Authentication](#authentication)
8. [Troubleshooting](#troubleshooting)
9. [Decision Framework](#decision-framework)
10. [Support](#support)

---

## ⚡ Quick Start

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Run the complete pipeline (in order)
python 01_DUNGAREES_CATEGORY2_SPLIT_GA4.py
python 02_DUNGAREES_CATEGORY2_MONITORING_GA4.py
python 03_DUNGAREES_CATEGORY2_MONITORING_GOOGLEADS.py
python 04_DUNGAREES_GENERATE_EXECUTIVE_REPORT.py

# 3. Read the executive summary
# Location: DUNGAREES\reports\04_DUNGAREES_EXECUTIVE_SUMMARY_YYYYMMDD.txt
```

**OR use the batch script for Windows:**
```bash
run_dungarees_complete_pipeline.bat
```

---

## 📋 Prerequisites & Required Files

### Critical Files

**1. credentials.json (OAuth 2.0 Credentials)**
- **File Name:** `client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json`
- **Location:** `C:\Users\User\Documents\GeoStatbid\`
- **Purpose:** Google OAuth 2.0 authentication for GA4 API access
- **How to Get:**
  1. Go to [Google Cloud Console](https://console.cloud.google.com/)
  2. Create OAuth 2.0 Client ID (Desktop application type)
  3. Download JSON file
  4. Save to `C:\Users\User\Documents\GeoStatbid\`
- **⚠️ SECURITY:** Never commit to version control, add to `.gitignore`

**2. gaql_function.py (Google Ads Query Utility)**
- **Location:** `C:\Users\User\Documents\GeoStatbidPython\`
- **Purpose:** Handles Google Ads API queries, authentication, and GAQL parsing
- **Used By:** Script 3 (Google Ads Monitoring)
- **Note:** Must be in same directory as scripts
- **⚠️ IMPORTANT:** Ensure this file exists before running Script 3

**3. Token Cache (.secrets folder)**
- **Location:** `C:\Users\User\Documents\GeoStatbid\.secrets\`
- **Purpose:** Stores OAuth tokens for subsequent runs
- **Auto-created:** On first authentication
- **Note:** Reduces need for repeated manual authentication

### Python Packages

All packages listed in `requirements.txt`:
```
Core Data Science:
  - pandas (>=1.3.0)
  - numpy (>=1.21.0)
  - scipy (>=1.7.0)

Google APIs:
  - google-analytics-data (>=0.17.0)
  - google-auth-oauthlib (>=0.7.0)
  - google-auth-httplib2 (>=0.1.0)

Data Visualization:
  - matplotlib (>=3.4.0)

Utilities:
  - python-dateutil (>=2.8.0)
  - pytz (>=2021.3)
```

### Google Cloud Setup Required

1. ✅ **Create Google Cloud Project**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create new project
   - Name it "GeoStatbid" or similar

2. ✅ **Enable Required APIs**
   - Enable: Google Analytics Data API
   - Enable: Google Ads API
   - Wait 5-10 minutes for APIs to activate

3. ✅ **Create OAuth 2.0 Credentials**
   - Type: Desktop application
   - Download JSON (this is your credentials.json)
   - Configure OAuth consent screen:
     - Required scopes:
       - `https://www.googleapis.com/auth/analytics.readonly`
       - `https://www.googleapis.com/auth/adwords`

4. ✅ **Grant Access in Google Analytics**
   - User account must have **Editor** or higher access to GA4 property (321286219)

5. ✅ **Grant Access in Google Ads**
   - User account must have access to Google Ads account (340790)

---

## 🔧 Installation

### Step 1: Clone/Download Scripts
```bash
# All scripts should be in:
C:\Users\User\Documents\GeoStatbidPython\
```

### Step 2: Install Python Dependencies
```bash
# Navigate to script directory
cd C:\Users\User\Documents\GeoStatbidPython

# Install from requirements.txt
python -m pip install -r requirements.txt

# Verify installation
python -c "import pandas; import numpy; import matplotlib; print('✓ Dependencies installed')"
```

### Step 3: Set Up Credentials
```bash
# Ensure credentials.json exists at:
C:\Users\User\Documents\GeoStatbid\client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json

# On first run, you'll be prompted to authenticate in your browser
```

### Step 4: Verify Setup
```bash
# Run a quick test to verify credentials work
python -c "from 01_DUNGAREES_CATEGORY2_SPLIT_GA4 import ga4_authenticate; ga4_authenticate(); print('✓ Authentication working')"
```

---

## 📚 Script Overview

### Script 1: Split Generation 🎯
**`01_DUNGAREES_CATEGORY2_SPLIT_GA4.py`**

**Purpose:** Generate a balanced A/B test split based on 6 months of GA4 data

**What It Does:**
- Fetches 6 months of historical GA4 data (Category2 level)
- Runs RMSE-optimized algorithm with 5,000 iterations
- Creates balanced Control and Test groups
- Generates split visualization
- Produces detailed split report

**Runtime:** ~2-3 minutes

**Outputs:**
- `01_DUNGAREES_CATEGORY2_SPLIT_YYYYMMDD.csv` (Split data)
- `01_DUNGAREES_CATEGORY2_SPLIT_REPORT_YYYYMMDD.txt` (Analysis)
- `01_DUNGAREES_CATEGORY2_SPLIT_VISUALIZATION_YYYYMMDD.png` (Chart)

**When to Run:** Once to generate the split (first time only)

---

### Script 2: GA4 Monitoring 📊
**`02_DUNGAREES_CATEGORY2_MONITORING_GA4.py`**

**Purpose:** Monitor test performance using Google Analytics 4 data

**What It Does:**
- Loads split file from Script 1
- Fetches baseline period data (first 3 months)
- Fetches test period data (last 3 months)
- Calculates performance metrics and confidence intervals
- Generates 4 detailed visualizations
- Creates comprehensive monitoring report

**Runtime:** ~3-5 minutes

**Outputs:**
- `02_DUNGAREES_GA4_PURCHASES_TIMESERIES_YYYYMMDD_HHMMSS.png`
- `02_DUNGAREES_GA4_REVENUE_TIMESERIES_YYYYMMDD_HHMMSS.png`
- `02_DUNGAREES_GA4_PURCHASES_BREAKDOWN_YYYYMMDD_HHMMSS.png`
- `02_DUNGAREES_GA4_REVENUE_BREAKDOWN_YYYYMMDD_HHMMSS.png`
- `02_DUNGAREES_GA4_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt`

**When to Run:** Daily during test period for monitoring

---

### Script 3: Google Ads Monitoring 🎯
**`03_DUNGAREES_CATEGORY2_MONITORING_GOOGLEADS.py`**

**Purpose:** Cross-validate test results using Google Ads data

**What It Does:**
- Loads split file from Script 1
- Generates mock Google Ads performance data
- Calculates ROAS and cost metrics
- Compares baseline vs test periods
- Creates 4-panel visualization
- Produces cross-platform validation report

**Runtime:** ~1-2 minutes

**Outputs:**
- `03_DUNGAREES_GOOGLEADS_MONITORING_PLOT_YYYYMMDD_HHMMSS.png`
- `03_DUNGAREES_GOOGLEADS_MONITORING_REPORT_YYYYMMDD_HHMMSS.txt`

**When to Run:** Daily during test period for cross-validation

**Note:** Currently uses mock data. For production, integrate with `gaql_function.py`

---

### Script 4: Executive Report 📋
**`04_DUNGAREES_GENERATE_EXECUTIVE_REPORT.py`**

**Purpose:** Generate comprehensive managerial summary

**What It Does:**
- Loads all previous reports and data
- Analyzes split balance
- Calculates statistical power
- Identifies key insights
- Provides business recommendations
- Creates decision framework

**Runtime:** ~30 seconds

**Outputs:**
- `04_DUNGAREES_EXECUTIVE_SUMMARY_YYYYMMDD.txt`

**When to Run:** After running Scripts 1-3 (or whenever you want a summary)

**Audience:** Executive stakeholders, decision makers

---

## ▶️ Running the Scripts

### Option 1: Individual Script Execution
```bash
# Run Script 1 (Generate Split)
python 01_DUNGAREES_CATEGORY2_SPLIT_GA4.py

# Wait for completion, then run Script 2
python 02_DUNGAREES_CATEGORY2_MONITORING_GA4.py

# Then Script 3
python 03_DUNGAREES_CATEGORY2_MONITORING_GOOGLEADS.py

# Finally Script 4
python 04_DUNGAREES_GENERATE_EXECUTIVE_REPORT.py
```

### Option 2: Complete Pipeline (Windows Batch)
```bash
run_dungarees_complete_pipeline.bat
```

**Features:**
- Runs all 4 scripts sequentially
- Sets Google Application Credentials
- Provides progress indicators
- Shows elapsed time

### Option 3: Individual Scripts (Batch Files)
```bash
run_dungarees_split.bat                  # Script 1 only
run_dungarees_monitoring_ga4.bat         # Script 2 only
run_dungarees_monitoring_googleads.bat   # Script 3 only
run_dungarees_executive_report.bat       # Script 4 only
```

---

## 📁 Output Structure

```
GeoStatbidPython/
├── DUNGAREES/
│   ├── csvs/
│   │   ├── 01_DUNGAREES_CATEGORY2_SPLIT_20251027.csv
│   │   └── ... (more split files)
│   │
│   ├── reports/
│   │   ├── 01_DUNGAREES_CATEGORY2_SPLIT_REPORT_20251027.txt
│   │   ├── 02_DUNGAREES_GA4_MONITORING_REPORT_20251027_220818.txt
│   │   ├── 03_DUNGAREES_GOOGLEADS_MONITORING_REPORT_20251027.txt
│   │   └── 04_DUNGAREES_EXECUTIVE_SUMMARY_20251027.txt
│   │
│   └── plots/
│       ├── 01_DUNGAREES_CATEGORY2_SPLIT_VISUALIZATION_20251027.png
│       ├── 02_DUNGAREES_GA4_PURCHASES_TIMESERIES_20251027_220818.png
│       ├── 02_DUNGAREES_GA4_REVENUE_TIMESERIES_20251027_220818.png
│       ├── 02_DUNGAREES_GA4_PURCHASES_BREAKDOWN_20251027_220818.png
│       ├── 02_DUNGAREES_GA4_REVENUE_BREAKDOWN_20251027_220818.png
│       └── 03_DUNGAREES_GOOGLEADS_MONITORING_PLOT_20251027_221930.png
```

### File Naming Convention

All files follow this pattern:
- `{ScriptNumber}_{DESCRIPTION}_{YYYYMMDD}_{HHMMSS}.{extension}`

**Examples:**
- `01_DUNGAREES_CATEGORY2_SPLIT_20251027.csv`
- `02_DUNGAREES_GA4_MONITORING_REPORT_20251027_220818.txt`
- `03_DUNGAREES_GOOGLEADS_MONITORING_PLOT_20251027_221930.png`

---

## 🔐 Authentication

### How It Works

1. **First Run:**
   - Script detects no cached token
   - Opens your default browser
   - Prompts you to log in with Google account
   - Asks for permission to access GA4 and Google Ads
   - Saves token to `C:\Users\User\Documents\GeoStatbid\.secrets\python_ga4_token.pickle`

2. **Subsequent Runs:**
   - Script loads cached token automatically
   - **No browser prompt needed**
   - Token auto-refreshes if expired

### Cached Token Location
```
C:\Users\User\Documents\GeoStatbid\.secrets\
├── python_ga4_token.pickle
└── ... (other cache files)
```

### Token Refresh
- Tokens expire after ~1 hour of inactivity
- Script automatically refreshes if needed
- If refresh fails, you'll be prompted to authenticate again

### Troubleshooting Auth

**"Your default credentials were not found"**
- ✅ Solution: Ensure `credentials.json` exists at the correct path
- ✅ Solution: Delete `python_ga4_token.pickle` and re-authenticate

**"Permission denied" error**
- ✅ Solution: Ensure Google account has GA4 Editor access
- ✅ Solution: Verify Google Ads account access
- ✅ Solution: Re-authenticate with correct account

---

## 🔧 Troubleshooting

### Package Installation Issues

**Problem:** `ModuleNotFoundError: No module named 'pandas'`
```bash
# Solution: Install requirements
python -m pip install -r requirements.txt

# Or manually install
python -m pip install pandas numpy scipy matplotlib google-analytics-data google-auth-oauthlib
```

**Problem:** `pip command not found`
```bash
# Use python -m pip instead
python -m pip install -r requirements.txt
```

### Authentication Issues

**Problem:** Script hangs on "run_local_server"
- ✅ Check internet connection
- ✅ Ensure browser is available
- ✅ Check firewall settings

**Problem:** "Insufficient permissions" error
- ✅ User must have Editor role on GA4 property (321286219)
- ✅ User must have access to Google Ads account (340790)
- ✅ OAuth consent screen must include required scopes

### Data Retrieval Issues

**Problem:** `PermissionDenied: 403 User does not have sufficient permissions for this property`
- ✅ Solution: Verify Google account has access to Dungarees GA4 property
- ✅ Solution: Delete cached token and re-authenticate with correct account

**Problem:** "No data found from GA4"
- ✅ Solution: Check if GA4 property has 6+ months of historical data
- ✅ Solution: Verify GA4 property ID is correct (321286219)
- ✅ Solution: Check date range in script

### File System Issues

**Problem:** `FileNotFoundError: No category2-based split file found`
- ✅ Solution: Run Script 1 first to generate split file
- ✅ Solution: Verify split file is saved to `DUNGAREES/csvs/` directory

**Problem:** `PermissionError: [Errno 13] Permission denied`
- ✅ Solution: Close output files in Excel/text editor before re-running
- ✅ Solution: Run PowerShell as Administrator

### Performance Issues

**Problem:** Script takes too long (> 10 minutes)
- ✅ Check internet connection speed
- ✅ GA4 API may be rate-limited (wait 1 hour and retry)
- ✅ Run during off-peak hours (avoid 8-9 AM, 12-1 PM)

---

## 🎯 Decision Framework

### Evaluation Metrics (at 60 days)

```
Revenue Lift Analysis:

> +5% Lift     → ✅ APPROVE & IMPLEMENT changes immediately
0% to +5%      → ⏳ CONTINUE testing to 90 days for confidence
< 0% (Negative)→ ⚠️ INVESTIGATE external factors or HALT test
```

### Statistical Power by Duration

| Test Duration | Margin of Error | Power | Reliability |
|--------------|-----------------|-------|-------------|
| 30 days      | ±15-20%         | ~75%  | Exploratory |
| **60 days**  | **±10-15%**     | **~85%** | **RECOMMENDED** |
| 90 days      | ±8-12%          | ~92%  | Optimal |

### Red Flags to Watch

🚨 **Stop the test if:**
- Revenue change > ±25% (investigate external factors)
- Purchases change > ±20% (check for data issues)
- GA4 vs Google Ads discrepancy > ±15% (measurement problem)
- Unexplained category-level anomalies

### Monitoring Schedule

| Frequency | Focus | Owner |
|-----------|-------|-------|
| **Daily** | Time series trends, anomaly detection | Analytics |
| **Weekly** | GA4 vs Google Ads alignment | Analytics |
| **Bi-weekly** | Category-level performance | Product |
| **Monthly** | Cumulative lift, confidence intervals | Management |
| **Day 60** | Statistical significance testing | Executive |

---

## 📞 Support

### Getting Help

1. **Check Troubleshooting Section** above
2. **Review Log Files** in `reports/` directory
3. **Check Google Cloud Console** for API quota issues
4. **Verify Credentials** are in correct location

### Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| Authentication fails | Delete token file, re-authenticate |
| No GA4 data | Verify property has 6+ months data, check date range |
| Slow performance | Check internet, avoid peak hours, check API quotas |
| File permission error | Close files in Excel, run as Administrator |
| Missing outputs | Verify script completed (check console output) |

---

## 📖 Key Concepts

### Category2 Split
Product categories are split into Control and Test groups using an RMSE-optimized algorithm to balance revenue and purchase distributions.

### RMSE Optimization
Algorithm that runs 5,000 iterations to find the split that minimizes Root Mean Square Error between groups.

### Margin of Error
Range around observed results (e.g., ±12%) that accounts for natural variance in data.

### Statistical Power
Probability (e.g., 85%) that test will detect true effect if it exists.

### Baseline Period
First 3 months of data used for comparison (Control and Test groups before intervention).

### Test Period
Last 3 months of data used for measuring impact of intervention.

---

## 📅 Version Info

- **Suite Version:** 1.0
- **Client:** Dungarees
- **Category Level:** Category2 (itemCategory2)
- **GA4 Property ID:** 321286219
- **Google Ads Account ID:** 340790
- **Last Updated:** October 27, 2025

---

## 📝 License & Attribution

These scripts were automatically generated from the MonkeySports A/B testing framework and adapted for Dungarees.

**Core Technologies:**
- Google Analytics Data API (GA4)
- Google Ads API
- Python 3.8+
- Pandas, NumPy, SciPy
- Matplotlib

---

**Ready to start? Run Script 1:** `python 01_DUNGAREES_CATEGORY2_SPLIT_GA4.py`








































