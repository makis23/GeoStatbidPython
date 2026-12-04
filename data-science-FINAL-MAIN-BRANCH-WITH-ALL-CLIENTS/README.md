# A/B Testing Suite - State-Based Catalog Splits with GA4 + Google Ads
Complete Python-based A/B testing infrastructure for state-based (region) catalog splits using Google Analytics 4 (GA4) and Google Ads data with automated batch processing and advanced analytics.

## 📋 Overview

This suite provides automated A/B testing for **30+ clients** using state-level (`region`) geographic splits. The system supports clients with GA4 data, Google Ads data, or both, generating balanced splits, monitoring performance across platforms, and producing comprehensive reports for each client.

### **What This Does**

✅ **State-Based Splits** - Uses GA4 `region` dimension for geographic catalog splits  
✅ **Dual Platform Support** - Works with GA4-only, Google Ads-only, or both platforms  
✅ **Unified Pipeline** - Single script combines split generation, GA4 monitoring, and Google Ads monitoring  
✅ **Batch Processing** - Process all configured clients automatically with progress tracking  
✅ **RMSE Optimization** - Algorithm balances revenue and purchases for fair test groups  
✅ **Country Filtering** - Automatic country filtering (US/Canada) for accurate geographic splits  
✅ **Dynamic Date Ranges** - Always uses the last 6 months of available data  
✅ **Outlier Filtering** - Automatic detection and exclusion of outlier states  
✅ **Comprehensive Reporting** - Detailed metrics, visualizations, and recommendations  
✅ **Shopping Feed Metrics** - Baseline/Test comparisons for GA4 Shopping KPIs (impressions, clicks, cost, ROAS, etc.)  
✅ **Campaign-Based Fallback** - Google Ads monitoring uses campaign splits when no GA4 split is available  

---

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- Required packages (see Installation)
- Google Cloud credentials with GA4 access

### Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Verify installation
python -c "import pandas; import google.analytics; print('✓ All dependencies installed')"
```

### Run Batch Processing

```bash
# Unified pipeline: State-based splits with GA4 + Google Ads monitoring
# Supports clients with GA4 only, Google Ads only, or both
python UNIFIED_PRODUCT_PIPELINE.py

# GA4-only batch: State-based splits for 28 GA4 clients
python BATCH_ALL_CLIENTS_GEO_GA4.py
```

**What happens:**
- Processes all configured clients sequentially (30+ clients)
- Creates client-specific output folders (e.g. `_report`)
- Generates state splits, GA4 monitoring, Google Ads monitoring (if available)
- Shows progress: `CLIENT 15/30 (50.0% COMPLETE)`
- Each client typically takes 2–5 minutes
- Handles clients with partial data gracefully (runs GA4 or Google Ads only if one is missing)

**UNIFIED_PRODUCT_PIPELINE.py features:**
- Supports clients with GA4 only (e.g., Kangol)
- Supports clients with Google Ads only (e.g., Burts Powersports, LocalMonkey)
- Supports clients with both (most clients)
- Creates state-based splits using GA4 `region` dimension
- Country filtering: defaults to "United States", auto-detects "Canada" for CA clients
- Google Ads uses campaign-based 50/50 split when no GA4 state split is available

**BATCH_ALL_CLIENTS_GEO_GA4.py features:**
- GA4-only batch processor for 28 clients
- State-based (`region`) dimension splits
- Country overrides for non-US clients
- Integrated with seasonality detection

---

## 📋 Required Files & Dependencies

### **Critical Files for Batch Processing**

**1. `UNIFIED_PRODUCT_PIPELINE.py` (Main Unified Script - State-Based)**
- Location: Root directory
- Purpose: Processes 30+ clients automatically using state-based (`region`) splits
- Features: 
  - Supports GA4-only, Google Ads-only, or both platforms
  - State-based geographic splits using GA4 `region` dimension
  - Country filtering (defaults to "United States", auto-detects Canada)
  - Google Ads monitoring with campaign-based fallback splits
  - Progress tracking, error handling, client-specific filtering
  - State list exports (Control/Test states CSV files)
  - Outputs to `[CLIENT]_report/` folders

**2. `BATCH_ALL_CLIENTS_GEO_GA4.py` (GA4-Only Batch Script)**
- Location: Root directory
- Purpose: GA4-only batch processor for 28 clients using state-based splits
- Features: 
  - State-based (`region`) dimension splits
  - Country overrides for non-US clients (Canada, etc.)
  - State terminology and geo-specific messaging
  - State baseline/test CSV exports
  - Integrated seasonality detection
  - Outputs to `[CLIENT]_geo_report/` folders

**3. `seasonality_utils.py` (Optional Module)**
- Location: Same directory as batch scripts
- Purpose: Detects and adjusts for seasonal patterns
- Functions: `detect_seasonality()`, `apply_seasonality_adjustment()`

**4. `lifecycle_utils.py` (Optional Module)**
- Location: Same directory as batch scripts
- Purpose: Product lifecycle analysis (currently disabled)
- Functions: `map_categories_to_lifecycle()`, `account_for_lifecycle()`

**5. Google OAuth Credentials**
- Location: `C:\Users\User\Documents\GeoStatbid\.secrets\`
- Files: 
  - `token_ga4.pickle` (cached GA4 token)
  - `python_ga4_token.pickle` (Python GA4 token)
  - `credentials.json` (OAuth config for GA4)
- Authentication: Automatic on first run

**6. Google Ads API Credentials** (for Google Ads monitoring)
- Location: Client-specific output directories (e.g., `[CLIENT]_report/`)
- Files: 
  - `credentials.json` (Google Ads OAuth client credentials)
  - `google-ads.yaml` (Google Ads API configuration with refresh token)
- Authentication: Custom REST API with OAuth 2.0 refresh tokens

### **Python Packages**

All packages listed in `requirements.txt`:
- **pandas** - Data manipulation
- **numpy** - Numerical operations
- **matplotlib** - Visualization
- **google-analytics-data** - GA4 API client
- **google-auth-oauthlib** - OAuth 2.0 authentication
- **python-dateutil** - Date utilities

Install all: `pip install -r requirements.txt`

---

## 📚 Architecture & Process

### **Batch Processing Workflow**

```
UNIFIED_PRODUCT_PIPELINE.py (State-Based with GA4 + Google Ads)
    ↓
For each client:
    IF GA4 Property ID configured:
        1. Authenticate with GA4 API
        2. Fetch last 6 months of state data (`region` dimension)
        3. Apply country filtering (US/Canada based on client)
        4. Apply automatic outlier state detection
        5. Run RMSE optimization algorithm
        6. Generate balanced Control/Test state split
        7. Load split and fetch GA4 monitoring data
        8. Calculate GA4 performance metrics (revenue, purchases, Shopping KPIs)
        9. Generate GA4 visualizations and reports
    
    IF Google Ads Account ID configured:
        1. Authenticate with Google Ads API (custom REST)
        2. Use GA4 state split if available, OR create campaign-based 50/50 split
        3. Fetch Google Ads shopping performance data
        4. Calculate campaign-level metrics (clicks, impressions, cost, conversions, ROAS)
        5. Generate Google Ads monitoring report
    
    10. Export state lists (Control/Test states CSV)
    11. Save all artifacts to `[CLIENT]_report/`

BATCH_ALL_CLIENTS_GEO_GA4.py (GA4-Only, State-Based)
    ↓
For each of 28 GA4 clients:
    1. Authenticate with GA4 API (once for all clients)
    2. Fetch last 6 months of state data (`region` dimension)
    3. Apply country overrides (if configured)
    4. Apply client-specific state exclusions (if any)
    5. Run RMSE optimization algorithm
    6. Generate balanced Control/Test state split
    7. Load split and fetch monitoring data
    8. Detect seasonality patterns (if seasonality_utils available)
    9. Calculate performance metrics (revenue, purchases, Shopping KPIs)
    10. Generate unified split/monitoring visualization
    11. Generate Shopping metrics bar & time-series visuals (8 metrics)
    12. Create comprehensive report (includes Shopping metrics table)
    13. Export baseline/test state CSVs
    14. Save artifacts to `[CLIENT]_geo_report/`
```

### **Output Structure**

Each client generates dedicated folders:

```
[CLIENTNAME]_report/ (from UNIFIED_PRODUCT_PIPELINE.py)
├── csvs/
│   ├── 01_[CLIENT]_STATE_SPLIT_YYYYMMDD.csv (GA4 state split)
│   └── 03_[CLIENT]_GOOGLEADS_MONITORING_REPORT_YYYYMMDD.txt (if Google Ads configured)
├── state_lists/
│   ├── [CLIENT]_CONTROL_STATES_YYYYMMDD.csv
│   └── [CLIENT]_TEST_STATES_YYYYMMDD.csv
├── reports/
│   ├── 02_[CLIENT]_GA4_MONITORING_REPORT_YYYYMMDD.txt (if GA4 configured)
│   └── 03_[CLIENT]_GOOGLEADS_MONITORING_REPORT_YYYYMMDD.txt (if Google Ads configured)
└── plots/
    └── (Visualizations if GA4 configured)

[CLIENTNAME]_geo_report/ (from BATCH_ALL_CLIENTS_GEO_GA4.py)
├── csvs/
│   └── [CLIENT]_STATE-BASED_SPLIT_YYYYMMDD.csv
├── state_lists/
│   ├── [CLIENT]_BASELINE_STATES_YYYYMMDD_HHMMSS.csv
│   └── [CLIENT]_TEST_STATES_YYYYMMDD_HHMMSS.csv
├── reports/
│   └── [CLIENT]_UNIFIED_REPORT_YYYYMMDD.txt
└── plots/
    ├── [CLIENT]_UNIFIED_YYYYMMDD.png (split & monitoring summary)
    ├── [CLIENT]_METRIC_SUMMARY_YYYYMMDD.png (baseline vs test – 8 Shopping metrics)
    └── [CLIENT]_METRIC_TIMESERIES_YYYYMMDD.png (daily trend – 8 Shopping metrics)

CLIENT_SUMMARIES/
├── [CLIENT]_SUMMARY.txt
└── CLIENT_SHOPPING_METRICS_SUMMARY.{csv,png}
```

- **Shopping Feed KPIs**
  - GA4 metrics: `advertiserAdImpressions`, `advertiserAdClicks`, `advertiserAdCost`, `sessionKeyEventRate:purchase`, `purchaseRevenue`, `returnOnAdSpend`
  - Aggregated totals: `itemsPurchased`, `itemRevenue`
  - Reports include baseline/test values, deltas, and diagnostic totals
  - Bar and time-series visualizations per metric

### **5. Client Summaries & Portfolio Snapshot**
- `CREATE_CLIENT_SUMMARIES.py` outputs per-client summaries with Shopping metrics sections
- Generates `CLIENT_SHOPPING_METRICS_SUMMARY.csv` + `.png` (Δ% table) for cross-client review
- Saved inside `CLIENT_SUMMARIES/`
```

---

## 🎯 Key Features

### **1. RMSE Split Optimization**

The algorithm balances revenue and purchases using Root Mean Squared Error:

```
RMSE = sqrt((revenue_diff - 0.5)² + (purchase_diff - 0.5)²)
```

- Minimum iterations: 1,000
- Maximum iterations: 5,000 (or 2^min(n_products, 15))
- Seed: 42 (reproducible results)
- Target: Control ≈ 50% of revenue AND purchases

### **2. Dynamic Date Ranges**

```python
end_date = date.today() - timedelta(days=1)  # Yesterday
start_date = end_date - relativedelta(months=6)  # Last 6 months
```

- Always uses current data
- No hardcoded dates
- Baseline: First 3 months
- Test period: Last 3 months

### **3. Seasonality Detection**

Automatically detects and adjusts for seasonal patterns:

- **Monthly seasonality**: January-December factors
- **Weekly seasonality**: Week-of-month factors
- **Adjustment**: Normalizes metrics to index = 1.0
- **Reporting**: Shows baseline index, test index, difference

Example output:
```
Baseline Period Seasonality Index: 0.95x (5% below average)
Test Period Seasonality Index: 1.03x (3% above average)
Index Difference: 0.08x
→ Adjusted metrics to account for seasonal differences.
```

### **4. Client-Specific Outlier Filtering**
- **Shopping Feed KPIs**
  - GA4 metrics: `advertiserAdImpressions`, `advertiserAdClicks`, `advertiserAdCost`, `sessionKeyEventRate:purchase`, `purchaseRevenue`, `returnOnAdSpend`
  - Additional totals: aggregated `itemsPurchased`, `itemRevenue`
  - Report table and insight line highlight changes vs baseline
  - New visualizations (bars & daily trend) saved per client

### **5. Client Summaries**
- `CREATE_CLIENT_SUMMARIES.py` reads unified reports after a batch run
- Produces per-client summaries in `CLIENT_SUMMARIES/`
- Includes Shopping metrics, diagnostic totals, and insight bullet alongside existing sections

Configured in batch script `CLIENT_EXCLUSIONS`:

```python
CLIENT_EXCLUSIONS = {
    "Grovemade": ["Request Payment One Dollar"],
    "Weaver Equine": ["Customizations"]
}
```

- Identified through diagnostic analysis
- Dramatically improves balance scores
- Reported in output files

---

## 📊 Client Configuration

### **UNIFIED_PRODUCT_PIPELINE.py Client List**

The unified pipeline supports 30+ clients with flexible configuration:
- **GA4 + Google Ads**: Most clients (e.g., HockeyMonkey, Dungarees, Revo)
- **GA4 Only**: Kangol (no Google Ads configured)
- **Google Ads Only**: Burts Powersports, LocalMonkey (no GA4 configured)

**Key Features:**
- Automatically skips clients with neither GA4 nor Google Ads IDs
- Processes GA4 pipeline only if GA4 Property ID is configured
- Processes Google Ads pipeline only if Google Ads Account ID is configured
- Uses campaign-based 50/50 split for Google Ads when no GA4 state split is available
- Country filtering: Auto-detects Canada for "HockeyMonkey CA", defaults to "United States" for others

### **BATCH_ALL_CLIENTS_GEO_GA4.py Client List**

Processes 28 GA4 clients (GA4-only):

### **Client List**

| # | Client Name | GA4 ID | Google Ads ID | Split Dimension | Status |
|---|-------------|--------|---------------|-----------------|--------|
| 1 | HockeyMonkey | 338496321 | 8349021709 | region | ✅ Active |
| 2 | GoalieMonkey | 314709220 | 6278923025 | region | ✅ Active |
| 3 | BaseballMonkey | 314681190 | 8050129282 | region | ✅ Active |
| 4 | LacrosseMonkey | 314664061 | 8730313021 | region | ✅ Active |
| 5 | HockeyMonkey CA | 314721579 | 7378211911 | region | ✅ Active |
| 6 | Dungarees | 321286219 | 7768735979 | region | ✅ Active |
| 7 | TackleDirect | 306388981 | 2535347594 | region | ✅ Active |
| 8 | Outdoor Research | 359642707 | 3071397038 | region | ✅ Active |
| 9 | RoyalSwimmingPools.com | 333681847 | 9744442392 | region | ✅ Active |
| 10 | Skid Steer Solutions | 347386050 | 5299282160 | region | ✅ Active |
| 11 | MojoMotoSport | 385380170 | 4627964051 | region | ✅ Active |
| 12 | Grovemade | 316843262 | 7628371067 | region | ✅ Active |
| 13 | People's Choice Beef Jerky | 320579204 | 9100328406 | region | ✅ Active |
| 14 | Weaver Leather Supply | 316832699 | 4247630085 | region | ✅ Active |
| 15 | 123Inkjets.com | 375678135 | 2601934797 | region | ✅ Active |
| 16 | QuickShipToner.com | 376174326 | 8793810935 | region | ✅ Active |
| 17 | orchardvalleysupply.com | 312463414 | 4656339546 | region | ✅ Active |
| 18 | Chantelle US | 330975747 | 7815676732 | region | ✅ Active |
| 19 | Adventure Wagon | 336199735 | 8049072258 | region | ✅ Active |
| 20 | ScaffoldMart | 378355568 | 3672071092 | region | ✅ Active |
| 21 | Daniel House Club | 341449667 | 8879181709 | region | ✅ Active |
| 22 | Revo | 325627509 | 4680780528 | region | ✅ Active |
| 23 | Taylor Toolworks | 343877510 | 1908446271 | region | ✅ Active |
| 24 | Kangol | 330702011 | None | region | ✅ GA4 Only |
| 25 | Simply Seattle | 314888812 | 2230355745 | region | ✅ Active |
| 26 | Weaver Livestock | 316836036 | 4247630085 | region | ✅ Active |
| 27 | Weaver Equine | 316893385 | 4247630085 | region | ✅ Active |
| 28 | Microscope.com | 332946043 | 1317845210 | region | ✅ Active |
| 29 | Burts Powersports | None | 8178348435 | region | ✅ Google Ads Only |
| 30 | LocalMonkey | None | 1038901390 | region | ✅ Google Ads Only |

**Status Legend:**
- ✅ **Active**: Successfully processed with both GA4 and Google Ads
- ✅ **GA4 Only**: Has GA4 but no Google Ads configured
- ✅ **Google Ads Only**: Has Google Ads but no GA4 configured
- ❌ **No Access**: Permission denied or incorrect ID
- ❌ **No Data**: Empty results from API

---

## 📈 Performance Summary (Last Run: November 2025)

### **Overall Statistics**

- **Clients Processed**: 26/28 (92.9% success rate)
- **Average Balance Score**: 99.69%
- **Clients with >99% Balance**: 23/26 (88.5%)
- **Clients with >99.9% Balance**: 14/26 (53.8%)

### **Top Performers by Balance**

| Client | Balance Score | Products | Revenue | Split Quality |
|--------|---------------|----------|---------|---------------|
| Daniel House Club | 99.99% | 7,009 | $13.6M | Near-perfect |
| 123Inkjets.com | 99.98% | 2,473 | $1.4M | Near-perfect |
| HockeyMonkey CA | 99.98% | 1,511 | $892K | Near-perfect |
| Kangol | 99.98% | 450 | $1.6M | Near-perfect |
| LacrosseMonkey | 99.98% | 1,112 | $1.0M | Near-perfect |
| TackleDirect | 99.97% | 2,742 | $659K | Near-perfect |
| Taylor Toolworks | 99.97% | 1,433 | $1.2M | Near-perfect |
| Weaver Leather Supply | 99.97% | 9,582 | $4.9M | Near-perfect |

### **Large Catalogs**

| Client | Products | Revenue | Status |
|--------|----------|---------|--------|
| Weaver Leather Supply | 9,582 | $4.9M | ✅ 99.97% balance |
| Outdoor Research | 8,241 | $7.6M | ✅ 99.73% balance |
| Daniel House Club | 7,009 | $13.6M | ✅ 99.99% balance |
| Dungarees | 3,244 | $13.8M | ✅ 99.90% balance |
| HockeyMonkey | 2,881 | $6.4M | ✅ 99.96% balance |

### **Test Performance Highlights**

**Best Lift Results:**
- **Simply Seattle**: Test +46% revenue, +24% purchases vs Control
- **People's Choice Beef Jerky**: Test +21.6% revenue, +37% purchases vs Control
- **Outdoor Research**: Test +9.7% revenue, +24% purchases vs Control
- **GoalieMonkey**: Test +9.7% revenue, +9.1% purchases vs Control

**Revenue Leaders:**
1. Daniel House Club: $13.6M
2. Dungarees: $13.8M
3. RoyalSwimmingPools.com: $8.7M
4. Chantelle US: $8.2M
5. Outdoor Research: $7.6M

### **Seasonal Patterns Detected**

Strong seasonality adjustments applied:
- **Grovemade**: Baseline 0.80x, Test 1.04x (0.84x difference)
- **RoyalSwimmingPools.com**: Baseline 1.05x, Test 0.89x (0.16x difference)
- **Outdoor Research**: Baseline 0.88x, Test 1.37x (0.49x difference)

### **Outlier Filtering Impact**

**Before Filtering:**
- Grovemade: 28.44% balance (91.45% revenue difference)
- Weaver Equine: 50.60% balance (98.57% purchase difference)

**After Filtering:**
- Grovemade: 99.93% balance (+71.49% improvement) - Excluded: "Request Payment One Dollar" ($43.5M)
- Weaver Equine: 99.46% balance (+48.86% improvement) - Excluded: "Customizations" (1.49M purchases)

### **Clients Requiring Attention**

**Failed to Generate (GA4 Access Issues):**
- **Adventure Wagon** (ID: 336199735): Permission denied error - verify GA4 access
- **ScaffoldMart** (ID: 378355568): No data returned - verify property ID or e-commerce tracking

**Recommendations:**
- Verify GA4 property IDs are correct
- Check OAuth permissions for these properties
- Confirm e-commerce tracking is enabled
- Re-run batch script after access is granted

---

## 🔧 Configuration Options

### **Modify Client List**

**For UNIFIED_PRODUCT_PIPELINE.py:**

Edit `CLIENTS_LIST` in `UNIFIED_PRODUCT_PIPELINE.py`:

```python
CLIENTS_LIST = [
    {"name": "Client Name", "ga4": "PROPERTY_ID", "google_account_id": "ACCOUNT_ID"},
    {"name": "GA4 Only Client", "ga4": "PROPERTY_ID", "google_account_id": None},
    {"name": "Google Ads Only Client", "ga4": None, "google_account_id": "ACCOUNT_ID"},
]
```

**For BATCH_ALL_CLIENTS_GEO_GA4.py:**

Edit `CLIENTS` in `BATCH_ALL_CLIENTS_GEO_GA4.py`:

```python
CLIENTS = [
    {"name": "Client Name", "ga4": "PROPERTY_ID"},
    # Add new clients here
]
```

Country overrides and geo-specific labels can be configured inside `BATCH_ALL_CLIENTS_GEO_GA4.py` (`COUNTRY_OVERRIDES`, `DEFAULT_GEO_OVERRIDES`).

### **Outlier Detection**

**UNIFIED_PRODUCT_PIPELINE.py** uses automatic outlier detection:
- Enabled by default (`AUTO_FILTER_OUTLIERS = True`)
- Detects states with high revenue/purchase share (default thresholds: 10% revenue, 12% purchases)
- Filters suspicious keywords (e.g., "request payment", "customization", "test order")
- Maximum 10 outlier states removed per client

**BATCH_ALL_CLIENTS_GEO_GA4.py** uses manual exclusions:

Edit `CLIENT_EXCLUSIONS` in `BATCH_ALL_CLIENTS_GEO_GA4.py`:

```python
CLIENT_EXCLUSIONS = {
    "Client Name": ["State to Exclude 1", "State to Exclude 2"],
}
```

### **Adjust Date Range**

Modify in batch script:

```python
# Current: Last 6 months
end_date = date.today() - timedelta(days=1)
start_date = end_date - relativedelta(months=6)

# Example: Last 3 months
start_date = end_date - relativedelta(months=3)
```

---

## 🔐 Authentication Setup

### **First-Time Setup**

1. **Google Cloud Project**
   - Create project in Google Cloud Console
   - Enable "Google Analytics Data API v1"

2. **OAuth Credentials**
   - Create OAuth 2.0 Client ID (Desktop application)
   - Download `credentials.json`
   - Save to `C:\Users\User\Documents\GeoStatbid\.secrets\`

3. **First Run**
   - Run batch script: `python BATCH_ALL_CLIENTS_PRODUCT_GA4.py`
   - Browser popup opens for authentication
   - Approve access for all GA4 properties
   - Token cached in `token_ga4.pickle`

4. **Subsequent Runs**
   - Token automatically reused
   - No re-authentication needed

### **Scopes Required**

- `https://www.googleapis.com/auth/analytics.readonly` (GA4 Data API)

---

## 📊 Report Sections

Each client report includes:

### **Part 1: Split Generation**

- **Test Configuration**: Date range, duration, splitting method
- **Data Overview**: Total products, revenue, purchases analyzed
- **Split Results**: Control vs Test group distribution
- **Balance Quality Assessment**: Balance score, revenue/purchase differences

### **Part 2: Monitoring Analysis**

- **Test Configuration**: Baseline and test period dates
- **Performance Metrics**: Revenue, purchases, daily averages
- **Statistical Analysis**: Lifts, margins of error, confidence intervals
- **Seasonality Detection**: Monthly/weekly factors and adjustments

### **Part 3: Visualizations**

1. **Split & Monitoring Summary** (`_UNIFIED_`)
   - Revenue distribution (Control vs Test)
   - Purchases distribution (Control vs Test)
   - Daily revenue trend (baseline/test overlays) + top products snapshot

2. **Shopping & Item Metrics – Bars** (`_METRICS_BARS_`)
   - Baseline vs Test comparison for the 8 Shopping metrics above

3. **Shopping & Item Metrics – Time Series** (`_METRICS_TIMESERIES_`)
   - Daily trend for the same 8 metrics with baseline/test segments

### **Part 4: Summary & Recommendations**

- **Split Quality**: Ready/Not Ready assessment
- **Key Findings**: Balance, seasonality, Shopping KPI insight
- **Next Steps**: Implementation guidance

---

## 🔍 Diagnostic Tools

### **Diagnose Low Balance Clients**

Run `DIAGNOSE_LOW_BALANCE_CLIENTS.py` to analyze imbalanced splits:

```bash
python DIAGNOSE_LOW_BALANCE_CLIENTS.py
```

**What it does:**
- Reads split CSV files
- Calculates top products by revenue/purchases
- Flags suspicious product names
- Suggests exclusions for manual review

### **Check GA4 Dimensions**

For a specific client, check available dimensions:

```bash
python CHECK_[CLIENT]_DIMENSIONS.py
```

**What it does:**
- Fetches available GA4 dimensions
- Validates itemName is available
- Checks e-commerce tracking

---

## ❓ Troubleshooting

### **Issue: "No data returned from GA4 API"**

**Cause:** No e-commerce data or property ID incorrect  
**Solution:**
1. Verify GA4 property ID
2. Check e-commerce tracking is enabled
3. Confirm date range has data
4. Review GA4 dashboard for activity

### **Issue: "PermissionDenied: User does not have sufficient permissions"**

**Cause:** OAuth token lacks access to property  
**Solution:**
1. Delete `token_ga4.pickle` to force re-authentication
2. Run batch script again
3. Approve access for all properties
4. Verify user has GA4 viewer access

### **Issue: "NameError: name 'exit' is not defined" (Spyder)**

**Cause:** Running in Spyder IDE instead of command line  
**Solution:** Already fixed - batch script uses `sys.exit(1)` instead

### **Issue: "Low balance score (<90%)"**

**Cause:** Outlier products skewing distribution  
**Solution:**
1. Run diagnostic script
2. Identify top outliers
3. Add to `CLIENT_EXCLUSIONS` in batch script
4. Re-run batch processing

### **Issue: "ImportError: No module named 'seasonality_utils'"**

**Cause:** Missing utility module  
**Solution:**
1. Verify `seasonality_utils.py` in same directory
2. Check file permissions
3. Re-run batch script

---

## 📈 Performance Benchmarks

| Metric | Typical Range |
|--------|---------------|
| Batch processing time | 2-5 minutes per client |
| Split generation time | 1-2 minutes |
| GA4 API fetch time | 30-60 seconds |
| Visualization generation | 10-20 seconds |
| **Total batch time (28 clients)** | **~120 minutes (2 hours)** |

---

## 📋 Validation Checklist

Before launching tests:

- [ ] All configured clients processed successfully
- [ ] Balance scores >90% for all active clients
- [ ] No permission errors in output
- [ ] GA4 clients: State splits generated correctly
- [ ] Google Ads clients: Monitoring reports generated (campaign or state-based)
- [ ] Country filtering applied correctly (US/Canada)
- [ ] Seasonality detected where applicable (BATCH_ALL_CLIENTS_GEO_GA4.py)
- [ ] Visualizations generated for all GA4 clients
- [ ] Reports include Shopping metrics table & insight
- [ ] `CLIENT_SUMMARIES/CLIENT_SHOPPING_METRICS_SUMMARY.{csv,png}` present
- [ ] Outlier filtering applied correctly (automatic in UNIFIED_PRODUCT_PIPELINE.py)
- [ ] State lists exported correctly (Control/Test CSV files)

---

## 📝 Key Terminology

| Term | Definition |
|------|-----------|
| **region** | GA4 geographic dimension (state/province) |
| **itemName** | GA4 product dimension (product name) - NOT USED in state-based scripts |
| **RMSE** | Root Mean Squared Error - metric for split optimization |
| **Balance Score** | How evenly split is balanced (0-100%) |
| **Baseline Period** | First 3 months (control) |
| **Test Period** | Last 3 months (treatment) |
| **Lift** | Percentage change (test vs baseline) |
| **Margin of Error** | Statistical uncertainty range (±%) |
| **Seasonality Index** | Factor vs average (1.0 = average, >1.0 = above) |
| **Campaign-Based Split** | Google Ads fallback: 50/50 split of campaigns when no GA4 state split available |

---

## 📞 Support & Next Steps

**For Issues:**
1. Check troubleshooting section
2. Review generated report files for diagnostics
3. Check console output for specific errors
4. Verify all prerequisites installed

**To Add New Clients:**
1. Add to `CLIENTS` list in batch script
2. Obtain GA4 property ID
3. Ensure OAuth access includes new property
4. Run batch script

**To Modify Analysis:**
1. Review `seasonality_utils.py` for detection logic
2. Review batch script for RMSE algorithm
3. Adjust `CLIENT_EXCLUSIONS` for outlier filtering
4. Modify date ranges as needed

---

## 📄 Version History

**v3.0** (January 2025)
- **State-Based Splits**: Converted from product-based (`itemName`) to state-based (`region`) dimension
- **Unified Pipeline**: `UNIFIED_PRODUCT_PIPELINE.py` combines GA4 + Google Ads monitoring
- **Flexible Client Support**: Handles GA4-only, Google Ads-only, or both platforms
- **Country Filtering**: Automatic filtering by country (US/Canada) for accurate geographic splits
- **Campaign Fallback**: Google Ads uses campaign-based splits when no GA4 state split available
- **Automatic Outlier Detection**: Detects and filters outlier states automatically
- **Enhanced Error Handling**: Graceful handling of partial client configurations

**v2.0** (November 2025)
- Unified batch processing for 28 clients
- Dynamic date ranges with `date.today()`
- Seasonality detection and adjustment
- Client-specific outlier filtering
- Enhanced error handling
- Comprehensive reporting with indices

**v1.0** (October 2025)
- Initial single-client implementation
- GA4 + Google Ads integration
- Split generation with RMSE
- Basic monitoring and reporting

---

**Ready to run state-based A/B tests for 30+ clients! 🚀**
