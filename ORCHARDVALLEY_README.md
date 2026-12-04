# Orchard Valley Supply - Category-Based A/B Testing Scripts

## Overview
Three Python scripts for generating and monitoring a category-based A/B test split for Orchard Valley Supply.

## Client Information
- **Client Name**: Orchard Valley Supply
- **Website**: orchardvalleysupply.com
- **GA4 Property ID**: 312463414
- **Google Ads Account ID**: 4656339546

## Scripts

### Script 1: `01_ORCHARDVALLEY_CATEGORY_SPLIT_GA4.py`
**Purpose**: Generate a balanced category-based split for A/B testing  
**Dimension**: `itemCategory` (top-level)  
**Method**: RMSE optimization to balance revenue and purchases  
**Output**: CSV with Control and Test groups

**Key Features:**
- Fetches 6 months of historical GA4 data
- Splits categories into two balanced groups
- Calculates balance score (Formula A: higher is better, 90%+ excellent)
- Creates visualization and detailed report

**Run once** to generate the split before starting the test.

---

### Script 2: `02_ORCHARDVALLEY_CATEGORY_MONITORING_GA4.py`
**Purpose**: Monitor category-based test performance using GA4  
**Dimension**: `itemCategory`  
**Method**: Compares baseline vs test periods for Control vs Test groups

**Key Features:**
- Loads split from Script 1
- Fetches real-time GA4 data
- Analyzes baseline (3 months) vs test (3 months) periods
- Provides statistical significance testing
- Creates monitoring dashboard and report

**Run regularly** during the test period to track performance.

---

### Script 3: `03_ORCHARDVALLEY_CATEGORY_MONITORING_GOOGLEADS.py`
**Purpose**: Cross-validation using Google Ads campaign-level data  
**Dimension**: Campaigns (proxy for categories)  
**Method**: Proportional campaign assignment

**IMPORTANT LIMITATION**: 
Google Ads API does NOT provide `itemCategory` data directly. This script uses campaign-level aggregation as a proxy, which means campaigns are assigned proportionally to Control/Test groups. This may not perfectly match the category-based split from Script 1.

**For accurate category-level tracking**, rely on Script 2 (GA4 monitoring).

**Run occasionally** for cross-validation with ad spend data.

---

## Directory Structure
```
GeoStatbidPython/
└── ORCHARDVALLEY/
    ├── csvs/          # Split assignments from Script 1
    ├── reports/       # All generated reports
    └── plots/         # Visualizations
```

## Usage

### Initial Setup (One-Time)
1. Run Script 1 to generate the split:
   ```bash
   python 01_ORCHARDVALLEY_CATEGORY_SPLIT_GA4.py
   ```

2. Review the split report and balance score (should be 90%+ for Formula A)

### During Test Period
1. Run Script 2 regularly (weekly recommended):
   ```bash
   python 02_ORCHARDVALLEY_CATEGORY_MONITORING_GA4.py
   ```

2. Run Script 3 occasionally for cross-validation:
   ```bash
   python 03_ORCHARDVALLEY_CATEGORY_MONITORING_GOOGLEADS.py
   ```

## Balance Score Reference

**Formula A** (Category scripts): `100 - ((revenue_diff + purchases_diff) / 2)`  
- **Higher is BETTER** (90%+ is excellent)
- Weaver Leather Supply achieved **99.44%** balance
- MojoMotoSport achieved **99.94%** balance

## Dependencies
- Python 3.x
- pandas, numpy
- google-analytics-data
- google-ads (for Script 3)
- matplotlib, scipy
- google-auth, google-auth-oauthlib

## Authentication
Scripts use cached OAuth2 tokens stored in `.secrets` directory. First run will prompt for browser authentication.

## Notes
- Script 3 has limitations due to Google Ads API not supporting itemCategory
- For production A/B testing, rely primarily on Script 2 (GA4) for accuracy
- Script 3 provides useful spend-side validation but has attribution differences

## Related Clients
- MojoMotoSport (Category-based, 99.94% balance)
- Weaver Leather Supply (Category-based, 99.44% balance)
- Skid Steer (Category3-based, 99.94% balance)

---
Generated: October 2024  
Templated from: Weaver Leather Supply category-based scripts
































