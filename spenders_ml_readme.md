# GeoStatbid Python - Analysis System
## Product Performance Analysis - Folders 3 & 4

---

## Overview

This system provides comprehensive product performance analysis for e-commerce clients using data from Google Merchant Center (GMC), Google Ads, and Google Analytics 4 (GA4). **Currently, only Folders 3 and 4 are active** (Folders 1, 2, 5, and 6 are commented out).

**Key Features:**
- **Folder 3: ML Analysis**: Machine learning models for conversion and revenue prediction
- **Folder 4: ROI Analysis**: StatBid rules-based identification of optimization opportunities
- **Multi-Client Support**: Batch processing for all clients
- **Data Caching**: Automatic caching for faster subsequent runs
- **EDA Integration**: Phase 3 improvements with data-driven model selection

**Note:** The system contains code for 6 analysis folders, but currently only Folders 3 and 4 are executed. Folders 1, 2, 5, and 6 are commented out in the main script.

---

## System Architecture

### Core Scripts

1. **`EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`**
   - Main analysis module (contains code for all 6 folders, but only Folders 3 & 4 are active)
   - Handles data fetching (GMC, Google Ads, GA4)
   - Implements ML models and ROI analysis
   - Contains client-specific configuration

2. **`ALLCLIENTS.py`**
   - Batch processing script
   - Iterates through all clients
   - Sets client-specific variables (IDs, labels, etc.)
   - Calls analysis functions for each client sequentially

3. **`prediction_demo.py`**
   - Interactive prediction interface
   - Allows testing predictions for individual products
   - Self-contained (no external dependencies)

---

## Analysis Folders

**Current Status:** Only Folders 3 and 4 are active. Folders 1, 2, 5, and 6 are commented out in the script.

### Folder 1: Cost-of-Sale (COS) Analysis ⚠️ COMMENTED OUT

**Status:** Currently disabled (commented out in script)

**Purpose:** Identify overspenders and underspenders based on StatBid ROI rules.

**What It Does:**
- Calculates Cost-of-Sale (COS) and ROAS for each product
- Applies StatBid ROI thresholds based on investment size
- Identifies products that don't meet ROI requirements (overspenders)
- Identifies products with ROI headroom (underspenders)
- Runs at both **PRODUCT LEVEL** and **CAMPAIGN LEVEL**

**Key Metrics:**
- COS (Cost / Revenue)
- ROAS (Revenue / Cost)
- ROI (%)
- Investment Size (Small/Medium/Large)
- Required ROI Threshold

**Output:**
- Summary reports (product and campaign level)
- Visualization plots (ROI distribution, overspender/underspender breakdowns)

---

### Folder 2: Metadata Impact Analysis ⚠️ COMMENTED OUT

**Status:** Currently disabled (commented out in script)

**Purpose:** Analyze how product attributes (metadata) impact performance.

**What It Does:**
- Groups products by metadata dimensions (brand, productType, color, size, condition, etc.)
- Calculates ROI for each metadata value
- Identifies which attributes are overspenders/underspenders
- Helps understand which product categories perform best/worst

**Metadata Dimensions Analyzed:**
- brand
- productTypes
- color
- size
- condition
- availability
- channel
- ageGroup
- gender
- pattern
- shippingLabel

**Output:**
- Summary reports showing ROI by metadata dimension
- Visualization plots showing performance by attribute

---

### Folder 3: Machine Learning Analysis ✅ ACTIVE

**Status:** Currently active and running

**Purpose:** Predict conversions and revenue using **only product attributes** (no data leakage).

**What It Does:**
- Trains ML models to predict conversions and revenue
- Uses ONLY product metadata (excludes funnel metrics like clicks, cost, impressions)
- Applies adaptive model selection (Random Forest, Gradient Boosting, Ridge/Lasso/ElasticNet)
- Implements Phase 3 EDA-enhanced fine-tuning
- Provides feature importance rankings

**Model Selection Logic:**
- Very small datasets (<500): Ridge/Lasso/ElasticNet
- Small datasets (500-5000) with overfitting: Ridge Regression
- Medium datasets (5K-50K) with overfitting OR very sparse data: Gradient Boosting
- Default: Random Forest with Phase 1 improvements
- Fine-tuning for near-zero CV R² cases (-0.5 to 0)

**Key Metrics:**
- **CV R² (Cross-Validation R²)**: Primary metric for model quality
  - Positive values: Model has predictive power
  - Negative values: Model is overfitting
- **R² Score**: Training performance
- **RMSE/MAE**: Prediction error metrics
- **Feature Importance**: Which attributes matter most

**Current Performance (Phase 3):**
- **Adaptive cross-validation** (3-5 folds based on dataset size)
- **Adaptive model selection** (Random Forest, Gradient Boosting, Ridge, Lasso, ElasticNet)
- **Adaptive feature selection** (based on dataset size)
- **Adaptive regularization** (prevents overfitting on small datasets)
- **CV R² tracking** (more reliable than training R² for generalization assessment)
- **Overfitting detection** (warns when training R² >> CV R²)

**Output:**
- Summary reports with model performance metrics
- Feature importance rankings
- Model comparison (Linear, Random Forest, Best Model)

**Note:** Folder 3 models are stored globally (for potential use in Folder 5, which is currently disabled).

---

### Folder 4: ROI Analysis ✅ ACTIVE

**Status:** Currently active and running

**Purpose:** Identify products/campaigns worth fixing (overspenders) or investing in (underspenders) based on StatBid ROI rules.

**What It Does:**
- **Uses ML predictions when reliable** (CV R² > 0.3) to estimate additional revenue at higher spend
- **Falls back to simple formula** (Investment × Current ROI) when ML is unavailable or unreliable
- **NO growth caps applied** (removed - they were not from StatBid rules)
- **NO efficiency factors** (removed 80% efficiency factor - not from StatBid rules)
- Applies StatBid ROI rules with payback-period-based thresholds (ONLY criteria)
- Calculates potential savings (overspenders) and additional revenue (underspenders)
- Estimates investment required and payback periods
- Assigns confidence levels (HIGH/MEDIUM/LOW)

**StatBid ROI Rules (ONLY Criteria - No Other Filters):**

**Investment Size Thresholds:**
- Small: < $5,000
- Medium: $5,000 - $9,999
- Large: ≥ $10,000

**ROI Thresholds by Payback Period:**
- **< 90 days**: Small (10%), Medium (15%), Large (20%)
- **90-365 days**: Small (20%), Medium (25%), Large (30%)
- **> 365 days**: Small (30%), Medium (35%), Large (40%)

**Revenue Estimation Method:**
- **If ML model is reliable (CV R² > 0.3)**: Uses ML to predict revenue at higher spend (current cost + investment headroom)
- **If ML model is unreliable or unavailable**: Uses simple formula (Investment × Current ROI / 100)
- **NO growth caps** (removed - not from StatBid rules)
- **NO efficiency factors** (removed 80% factor - not from StatBid rules)

**Confidence Levels:**
- **HIGH**: ROI ≥ Required ROI × 1.5
- **MEDIUM**: ROI ≥ Required ROI (but < 1.5x)
- **LOW**: ROI < Required ROI

**Output:**
- Summary reports (product and campaign level)
- Breakdown reports with detailed product lists
- Potential savings and revenue opportunities
- Investment requirements and payback periods

**Note:** Folder 4 results are stored globally (for potential use in Folder 6, which is currently disabled).

---

### Folder 5: ML-Based ROI Prediction ⚠️ COMMENTED OUT

**Status:** Currently disabled (commented out in script)

**Purpose:** Use ML models to predict future conversions and revenue for products.

**What It Does:**
- Uses trained models from Folder 3 to make predictions
- Groups predictions by time periods:
  - **< 90 days**: New products
  - **90 days to 1 year**: Medium-term products
  - **> 1 year**: Established products
- Provides predictions per campaign and product
- Estimates ROI based on predicted performance

**Requirements:**
- **Folder 3 must run first** (provides trained models)
- Models must have positive CV R² for reliable predictions

**Output:**
- Prediction reports by time period
- Campaign-level and product-level predictions
- ROI estimates based on predictions

**Note:** Folder 5 results are stored globally (for potential use in Folder 6, which is currently disabled).

---

### Folder 6: Unified Product Comparison ⚠️ COMMENTED OUT

**Status:** Currently disabled (commented out in script)

**Purpose:** Combine all analysis results into a single unified view per product.

**What It Does:**
- Aggregates Folder 4 results (overspenders/underspenders worth fixing/investing)
- Aggregates Folder 5 results (ML predictions)
- Creates side-by-side comparison for each product
- Provides comprehensive view of:
  - Current performance (Folder 4)
  - Predicted performance (Folder 5)
  - Optimization opportunities (Folder 4)

**Requirements:**
- **Folder 4 must run first** (ROI analysis)
- **Folder 5 must run first** (ML predictions)
- At least one must complete successfully

**Output:**
- Unified comparison report
- Product-level summary with all metrics
- Easy-to-read format for decision-making

---

## Data Flow and Dependencies

**Current Active Flow:**
```
Data Sources
    ↓
[GMC Products] + [Google Ads] + [GA4]
    ↓
Join & Clean Data
    ↓
┌─────────────────────────────────────┐
│  Folder 3: ML Analysis               │ ✅ ACTIVE (Independent)
│  Folder 4: ROI Analysis              │ ✅ ACTIVE (Uses Folder 3 models)
└─────────────────────────────────────┘
```

**Full System (All Folders - Currently Disabled):**
```
Data Sources
    ↓
[GMC Products] + [Google Ads] + [GA4]
    ↓
Join & Clean Data
    ↓
┌─────────────────────────────────────┐
│  Folder 1: COS Analysis             │ ⚠️ COMMENTED OUT (Independent)
│  Folder 2: Metadata Analysis        │ ⚠️ COMMENTED OUT (Independent)
│  Folder 3: ML Analysis               │ ✅ ACTIVE (Independent)
│  Folder 4: ROI Analysis              │ ✅ ACTIVE (Requires Folder 3)
│  Folder 5: ML Predictions            │ ⚠️ COMMENTED OUT (Requires Folder 3)
│  Folder 6: Unified Comparison        │ ⚠️ COMMENTED OUT (Requires Folder 4 + Folder 5)
└─────────────────────────────────────┘
```

**Active Dependencies:**
- **Folder 3** → **Folder 4**: Provides ML models for revenue prediction (when CV R² > 0.3)
  - If ML is reliable: Uses ML to predict revenue at higher spend
  - If ML is unreliable: Falls back to simple formula (Investment × ROI)

**Disabled Dependencies (if folders were enabled):**
- **Folder 3** → **Folder 5**: Would provide trained models for predictions
- **Folder 4 + Folder 5** → **Folder 6**: Would provide data for unified comparison

---

## How to Run

### Batch Processing (All Clients)

```powershell
cd C:\Users\User\Documents\GeoStatbidPython
python ALLCLIENTS.py
```

This will:
1. Process all clients in sequence
2. Run Folders 3 and 4 for each client
3. Save results in `results/{CLIENT_NAME}/FOLDER{3-4}_*/`

**Current Processing Order (Active Folders Only):**
1. Data fetching (GMC, Google Ads, GA4)
2. Data joining and cleaning
3. **Folder 3: ML Analysis** ✅
4. **Folder 4: ROI Analysis** ✅ (uses Folder 3 models)

**Full Processing Order (If All Folders Were Active):**
1. Data fetching (GMC, Google Ads, GA4)
2. Data joining and cleaning
3. Folder 1: COS Analysis ⚠️ (commented out)
4. Folder 2: Metadata Analysis ⚠️ (commented out)
5. Folder 3: ML Analysis ✅
6. Folder 4: ROI Analysis ✅ (uses Folder 3 models)
7. Folder 5: ML Predictions ⚠️ (commented out, would use Folder 3 models)
8. Folder 6: Unified Comparison ⚠️ (commented out, would use Folder 4 + Folder 5)

### Single Client Analysis

Edit `ALLCLIENTS.py` to process only specific clients, or modify `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py` directly.

### Interactive Prediction Demo

```powershell
python prediction_demo.py
```

Follow the prompts to:
1. Select a client
2. Load or train models
3. Enter product attributes
4. Get predictions for conversions and revenue

---

## Data Caching

The system automatically caches:
- **GMC products**: Snapshot data (always uses cache if available)
- **Google Ads performance data**: Incremental updates (only fetches new dates)
- **GA4 product data**: Incremental updates (only fetches new dates)

**Cache Location**: `cache/{CLIENT_LABEL}/`

**Benefits:**
- Faster subsequent runs
- Reduces API calls
- Enables incremental data updates

**Cache Management:**
- Cache is automatically created on first run
- Subsequent runs check cache and only fetch new data
- Old data is merged with new data automatically
- No manual cleanup needed

---

## Output Files

### Folder 1 (COS Analysis) ⚠️ NOT GENERATED (Commented Out)
- `{CLIENT}_COS_Summary_Product_YYYYMMDD_HHMMSS.txt`
- `{CLIENT}_COS_Summary_Campaign_YYYYMMDD_HHMMSS.txt`
- Visualization plots (PNG files)

### Folder 2 (Metadata Analysis) ⚠️ NOT GENERATED (Commented Out)
- `{CLIENT}_Metadata_Summary_YYYYMMDD_HHMMSS.txt`
- Visualization plots (PNG files)

### Folder 3 (ML Analysis) ✅ ACTIVE
- `{CLIENT}_ML_Summary_Product_YYYYMMDD_HHMMSS.txt`
- `{CLIENT}_ML_Report_Product_YYYYMMDD_HHMMSS.txt`
- Feature importance data

### Folder 4 (ROI Analysis) ✅ ACTIVE
- `{CLIENT}_ROI_Summary_Product_YYYYMMDD_HHMMSS.txt`
- `{CLIENT}_ROI_Breakdown_Product_YYYYMMDD_HHMMSS.txt`
- `{CLIENT}_ROI_Summary_Campaign_YYYYMMDD_HHMMSS.txt`
- `{CLIENT}_ROI_Breakdown_Campaign_YYYYMMDD_HHMMSS.txt`

### Folder 5 (ML Predictions) ⚠️ NOT GENERATED (Commented Out)
- `{CLIENT}_ML_Prediction_Summary_YYYYMMDD_HHMMSS.txt`
- Prediction data by time period

### Folder 6 (Unified Comparison) ⚠️ NOT GENERATED (Commented Out)
- `{CLIENT}_Unified_Product_Comparison_YYYYMMDD_HHMMSS.txt`

### Summary Files
- `All_Clients_Folders_3_4_Summary_YYYYMMDD_HHMMSS.txt` - Combined results for all clients (Folders 3 & 4)

**All files are saved in:** `results/{CLIENT_NAME}/FOLDER{1-6}_*/`

---

## Phase 3 Improvements Summary

### What Changed

1. **EDA Integration**
   - System loads EDA reports for each client
   - Considers dataset size, sparsity, and skewness
   - Informs model selection and fine-tuning

2. **Enhanced Fine-Tuning**
   - Targets near-zero CV R² cases (-0.5 to 0)
   - Hyperparameter tuning for all model types
   - Improved performance for challenging datasets

3. **Sparse Data Handling**
   - Prioritizes Gradient Boosting for very sparse data (>95% zeros)
   - Adjusts regularization based on data characteristics

4. **Model Selection Improvements**
   - More sophisticated decision tree
   - Better handling of edge cases
   - Improved hyperparameter search

### Results

- **Adaptive improvements** prevent overfitting on small datasets
- **Better model selection** based on dataset characteristics
- **Improved generalization** (CV R² more reliable than training R²)
- **No overfitting detected** in recent runs (training R² ≈ CV R² for most clients)

### January 2026 Improvements (Revenue Estimation)

**Removed Non-StatBid Rules:**
- ✅ **Removed 80% efficiency factor** (not a StatBid rule - was artificially limiting opportunities)
- ✅ **Removed hardcoded growth caps** (3x-5x limits - not from StatBid rules)

**New Revenue Estimation Approach:**
- ✅ **Uses ML predictions when reliable** (CV R² > 0.3) to predict revenue at higher spend
- ✅ **Falls back to simple formula** (Investment × Current ROI) when ML unavailable/unreliable
- ✅ **NO artificial limits** - only StatBid ROI rules apply

**Impact:**
- **Zero invest issue resolved**: All clients now have opportunities identified
- **Invest rates dramatically increased**: Most clients now show 70-95% invest rates (was 0-2%)
- **Revo**: 0% → 86.45% invest rate (22,550 worth investing out of 26,083 underspenders)
- **Simply Seattle**: 1.40% → 90.32% invest rate
- **Grovemade**: 0.67% → 79.33% invest rate

---

## Technical Details

### Model Selection Logic (Folder 3)

```python
if dataset_size < 500 or initial_rf_cv_r2 < -2.0:
    # Try Ridge, Lasso, ElasticNet
elif dataset_size < 5000 and initial_rf_cv_r2 < -0.5:
    # Try Ridge Regression
elif (5000 <= dataset_size <= 50000 and initial_rf_cv_r2 < 0) or (sparsity > 95):
    # Try Gradient Boosting
else:
    # Use Random Forest (Phase 1 parameters)

# Fine-tuning for near-zero cases (-0.5 to 0)
if -0.5 <= best_cv_r2 < 0:
    # Apply fine-tuning
```

### Feature Selection (Folder 3)
- **Adaptive based on dataset size:**
  - Very small (< 1K): Max 5 features, min importance 0.03
  - Small (1K-2K): Max 8 features, min importance 0.02
  - Medium (2K-10K): Max 15 features, min importance 0.01
  - Large (> 10K): Max 20 features, min importance 0.01
- Uses Random Forest importance scores
- Minimum features: 5

### Outlier Handling (Folder 3)
- **Outliers preserved** (removed explicit capping)
- Relies on Random Forest robustness and log transformation
- Extreme values may represent valuable business signals

### StatBid ROI Rules (Folders 1, 2, 4)
- Investment size-based thresholds
- Payback period-based thresholds (Folder 4)
- Confidence levels based on ROI vs Required ROI
- **ONLY criteria** - no growth caps, no efficiency factors, no other filters

---

## Troubleshooting

### Low CV R² Scores (Folder 3)

**Possible Causes:**
1. Very small dataset (< 500 products)
2. Extreme sparsity (> 95% zeros)
3. Limited predictive power of product attributes alone

**Solutions:**
- Accept limited predictive power for very small datasets
- Consider zero-inflated models for sparse data
- Evaluate if additional features are needed

### Overfitting (Negative CV R²)

**Indicators:**
- CV R² < 0
- Large gap between R² and CV R²

**Solutions:**
- System automatically tries different models
- Fine-tuning adjusts hyperparameters
- More aggressive regularization applied

### Missing Dependencies (Folder 4)

**If Folder 4 fails:**
- Ensure Folder 3 completed successfully
- Check that models were trained (not None)
- Verify CV R² scores are available

**Note:** Folders 5 and 6 are currently disabled, so dependency issues with those folders won't occur.

### Cache Issues

**If cache seems stale:**
- Delete cache folder: `cache/{CLIENT_LABEL}/`
- Run script again to rebuild cache

**If cache is too large:**
- Cache files are automatically managed
- Old data is merged with new data
- No manual cleanup needed

---

## Core Principles

### StatBid ROI Rules Are the Only Criteria

**Critical Principle:** The StatBid ROI rules are the **ONLY** criteria for determining "Worth Investing" or "Worth Fixing" opportunities. No other filters, caps, or efficiency factors should be applied unless they are explicitly part of the StatBid rules.

**What Was Removed (January 2026):**
- ❌ **80% efficiency factor** - Not a StatBid rule, was artificially limiting opportunities
- ❌ **Hardcoded growth caps (3x-5x)** - Not from StatBid rules, were preventing valid opportunities
- ❌ **Client-specific multipliers** - Not from StatBid rules, were based on instinct

**What Remains:**
- ✅ **StatBid ROI thresholds** (investment size × payback period)
- ✅ **ML predictions when reliable** (CV R² > 0.3) - improves accuracy but doesn't change criteria
- ✅ **Simple formula fallback** (Investment × ROI) when ML unavailable

**Impact:**
- All clients now have opportunities identified (zero invest issue resolved)
- Invest rates increased from 0-2% to 70-95% for most clients
- System now correctly identifies all opportunities that meet StatBid criteria

## Best Practices

1. **Run ALLCLIENTS.py regularly** to keep results up-to-date
2. **Review CV R² scores** (Folder 3) to assess model quality
3. **Focus on HIGH confidence ROI recommendations** (Folder 4)
4. **Monitor fine-tuning results** for near-zero cases
5. **Check dependencies** - Folder 4 requires Folder 3 to complete successfully
6. **Verify StatBid rules** - Ensure no non-StatBid filters are applied

**Note:** To enable other folders (1, 2, 5, 6), uncomment the relevant sections in `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

---

## Future Improvements

### Potential Enhancements
- Zero-inflated models for very sparse data
- Ensemble methods combining multiple models
- Additional feature engineering
- Time-series features for seasonal products
- Deep learning models for large datasets
- Real-time predictions API

### Areas for Research
- Improving performance for very small datasets
- Better handling of extreme sparsity
- Feature importance interpretation
- Model explainability
- Automated optimization recommendations

---

## Support

**Questions?** Contact the analytics team for support.

**Documentation:**
- Phase 3 Results: `PHASE3_EDA_FINAL_RESULTS_ANALYSIS.md`
- Phase 3 Implementation: `PHASE3_EDA_ENHANCED_IMPLEMENTATION.md`
- Phase 2 Results: `PHASE2_RESULTS_ANALYSIS.md`
- Phase 1 Implementation: `FOLDER3_PHASE1_IMPLEMENTED.md`

**Last Updated:** January 7, 2026

**Recent Updates:**
- ✅ **January 2026**: Removed 80% efficiency factor (not a StatBid rule)
- ✅ **January 2026**: Removed hardcoded growth caps (not from StatBid rules)
- ✅ **January 2026**: Added ML prediction when reliable (CV R² > 0.3) for revenue estimation
- ✅ **January 2026**: Zero invest issue resolved - all clients now have opportunities
- ✅ **January 2026**: Invest rates dramatically increased (70-95% for most clients)
- ✅ Phase 3 EDA-enhanced improvements implemented
- ✅ Fine-tuning for near-zero cases
- ✅ Enhanced model selection based on data characteristics
- ✅ Adaptive cross-validation and regularization
- ⚠️ Only Folders 3 & 4 are currently active (Folders 1, 2, 5, 6 commented out)



