# COS-Based Overspend/Underspend Analyzer

## Project Overview

A data-driven **COS (Cost of Sale) Analyzer** that identifies overspending and underspending in advertising spend by comparing **Actual COS** to **Ideal COS** targets. The tool uses statistically validated methods to discover optimal spend-revenue relationships and quantify financial opportunities.

---

## Primary Goal

**Build a data-driven COS analyzer that identifies overspending and underspending in advertising spend by comparing actual COS to ideal COS targets.**

---

## Core Objectives

### 1. Identify Optimization Opportunities
- **Overspenders**: Brands/products spending **above** ideal COS (waste)
- **Underspenders**: Brands/products spending **below** ideal COS (missed revenue)

### 2. Quantify Financial Impact
- **Money Left on Table**: Potential revenue from increasing spend to ideal COS
- **Excess Spend**: Waste from spending above ideal COS
- **Total Opportunity**: Combined impact across all brands/products

### 3. Use Data-Driven, Statistically Validated Methods
- Replace assumptions with models fit to historical data
- Test multiple model types (7 models) and select the best per brand/product
- Validate with R², AIC, p-values, and reliability scores
- Use automated feature selection for COS drivers

### 4. Provide Actionable Insights
- Brand/product-level recommendations
- Data-driven parameter ranges (shipping %, LTV multiplier, etc.)
- Reliability scoring to prioritize high-confidence opportunities
- Tier grouping for brands with similar characteristics

---

## How It Works

### 1. Calculate Actual COS
```
Actual_COS = (Actual_Spend / Actual_Revenue) * 100
```
- **Actual_Spend**: From Google Ads `Cost (USD)`
- **Actual_Revenue**: Prioritizes Google Ads `Conversion Value (USD)`, falls back to `GA4 Revenue`

### 2. Calculate Ideal COS
Mathematically derived from:
- **Margin %**: Product/brand profit margin
- **AOV (Average Order Value)**: Calculated from revenue/conversions
- **LTV Multiplier**: Calculated from margin % (higher margin = higher LTV)
- **Shipping %**: Dynamically estimated from AOV
- **Processing Fees %**: Industry standard (2.9% default)
- **Other Fees %**: Client-specific (0% default)

### 3. Model Spend-Revenue Relationships
- Test **7 different model types** per brand/product:
  1. Linear: `Revenue = a * Spend + b`
  2. Quadratic: `Revenue = a * Spend² + b * Spend + c`
  3. Logarithmic: `Revenue = a * ln(Spend) + b`
  4. Power Law: `Revenue = a * Spend^b`
  5. Exponential Decay: `Revenue = a * (1 - exp(-b * Spend))` [Saturation]
  6. Hill Function: `Revenue = (Vmax * Spend) / (Km + Spend)` [Michaelis-Menten]
  7. Sigmoid: `Revenue = a / (1 + exp(-b * (Spend - c)))` [S-Curve]
- Select best model based on **AIC** (Akaike Information Criterion)
- Use **global fallback model** when brand/product data is insufficient (<8 observations)

### 4. Calculate Opportunities
Both underspenders and overspenders use the **same approach**: Use the best-fit model to project revenue at the ideal COS spend level.

- **Underspenders**:
  1. Calculate `required_spend` = current_revenue × ideal_COS
  2. Use model to project `expected_revenue` at that spend level
  3. Calculate `Money_Left_on_Table` = expected_revenue - current_revenue

- **Overspenders**:
  1. Calculate `spend_at_target` = spend that achieves ideal COS (using model)
  2. Use model to project `expected_revenue_at_target` at that spend level
  3. Calculate `Excess_Spend` = current_spend - spend_at_target

### 5. Validate Reliability
- Score models (0-100) based on R², p-value, sample size
- Flag unreliable calculations (extreme ratios, unrealistic values)
- Prioritize "Reliable" and "Moderate" results

---

## Success Metrics

- **Model Quality**: R² > 50% for COS drivers model
  - GroveMade: **70.2%** ✅✅
  - Simply Seattle: **60.0%** ✅
  - Daniel House Club: **40.1%** ⚠️
- **Coverage**: Brands/products with sufficient data (≥8 observations) for individual models
- **Reliability**: Calculations marked "Reliable" or "Moderate" (not "Unreliable")
- **Actionability**: Clear recommendations with quantified financial impact

---

## Current Status

### ✅ Implemented Features

- **3 clients integrated**: GroveMade, Simply Seattle, Daniel House Club
- **3 years of weekly aggregated data** for robust modeling
- **7 model types tested** per brand/product with automated selection
- **Automated feature selection** for COS drivers model (tests 7 methods, selects best)
- **Reliability scoring and validation** (0-100 score, categorizes as Reliable/Moderate/Unreliable)
- **Product-level analysis** (GroveMade) and **brand-level analysis** (Simply Seattle, Daniel House Club)
- **Exploratory Data Analysis (EDA)** integrated into statistical methods report
- **Data quality checks** (flags extreme values, unrealistic calculations)
- **Tier grouping** (groups brands by margin and performance tiers)

### 📊 Current Performance (3 Years Weekly Aggregation)

| Client | R² | Observations | Brands with n≥8 | Mean Obs/Brand | Status |
|--------|----|--------------|-----------------|----------------|--------|
| **GroveMade** | **70.2%** | **2,150** | **49** | **27.22** | ✅✅ Excellent |
| **Simply Seattle** | **60.0%** | **1,223** | **38** | **20.05** | ✅ Good |
| **Daniel House Club** | **40.1%** | **485** | **20** | **5.71** | ⚠️ Moderate |

---

## Business Value

- ✅ **Identify where to increase spend** (underspenders - missed revenue)
- ✅ **Identify where to reduce spend** (overspenders - waste)
- ✅ **Quantify total opportunity** (dollar amount)
- ✅ **Prioritize by reliability and impact** (focus on high-confidence opportunities)
- ✅ **Use data-driven insights** instead of assumptions

---

## Key Files

### Main Script
- **`COS_OVERSEND_UNDERSPEND_ANALYZER.py`**: Main analyzer script with all core logic

### Data Extraction
- **`EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`**: Functions for fetching and joining GMC and Google Ads data

### Output
- **HTML Reports**: Interactive reports with visualizations and detailed analysis
- **Statistical Methods Reports**: `.txt` files documenting all statistical methods applied
- **CSV Exports**: Detailed data exports for further analysis

---

## Usage

### Running the Analyzer

```python
# Run for a specific client
python COS_OVERSEND_UNDERSPEND_ANALYZER.py
```

### Configuration

The script automatically:
- Fetches 3 years of historical data
- Aggregates by week (weekly aggregation)
- Tests 7 model types per brand/product
- Selects best model based on AIC
- Generates reports and exports

### Output Location

Results are saved to:
```
results/COS_Analysis/
├── Reports/
│   ├── {Client}_Report_{timestamp}.html
│   └── {Client}_Statistical_Methods_Report_{timestamp}.txt
└── Exports/
    └── {Client}_COS_Analysis_{timestamp}.csv
```

---

## Technical Details

### Data Requirements

- **Google Ads Data**: Cost, Conversions, Conversion Value, Impressions, Clicks, etc.
- **GA4 Data**: Revenue, Purchases (fallback if Google Ads revenue unavailable)
- **GMC Data**: Product information, margins (for GroveMade)
- **Margin Data**: Product/brand-level margins (CSV files)

### Aggregation Strategy

- **Weekly Aggregation**: Groups data by `Brand + Week` (or `Product + Week` for GroveMade)
- **Rationale**: 
  - Captures attribution lag (spend and revenue on different days in same week)
  - Increases observations per brand/product
  - Reduces noise from daily variations

### Model Selection Criteria

1. **AIC (Akaike Information Criterion)**: Lower is better (penalizes complexity)
2. **R² (Coefficient of Determination)**: Higher is better (explained variance)
3. **p-value**: Statistical significance (p < 0.05 is significant)
4. **Validation Rules**:
   - Minimum R²: 0.15 (15% variance explained)
   - Minimum observations: 8 for brand-specific models
   - Reject overfitting (R² > 0.99 with few parameters)
   - Reject non-monotonic quadratic models

### Reliability Scoring

Models are scored 0-100 based on:
- **R²**: Higher R² = higher score
- **p-value**: Lower p-value = higher score
- **Sample size**: More observations = higher score

**Categories**:
- **Reliable** (≥60): High confidence, include in total opportunity
- **Moderate** (≥40): Medium confidence, include in total opportunity
- **Unreliable** (<40): Low confidence, flag for review

---

## Best Practices

### For Best Results

1. **Ensure sufficient data**: Aim for ≥8 observations per brand/product
2. **Use reliable calculations**: Focus on "Reliable" or "Moderate" results
3. **Review extreme values**: Check calculations flagged as "Unreliable"
4. **Consider data quality**: Low retention rates may indicate tracking issues

### Interpreting Results

- **R² > 50%**: Good model fit
- **R² 30-50%**: Moderate model fit
- **R² < 30%**: Poor model fit (may need more data)
- **Reliability ≥60**: High confidence, actionable
- **Reliability 40-59**: Medium confidence, review carefully
- **Reliability <40**: Low confidence, investigate data quality

---

## Project Structure

```
GeoStatbidPython/
├── COS_OVERSEND_UNDERSPEND_ANALYZER.py          # Main analyzer script
├── EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py  # Data extraction module
├── results/
│   └── COS_Analysis/
│       ├── Reports/                              # HTML and TXT reports
│       └── Exports/                              # CSV exports
├── data/
│   └── margins/                                  # Margin CSV files
└── README.md                                     # This file
```

---

## Future Enhancements

### Potential Improvements

1. **Seasonality Features**: Add date-based seasonality features to COS drivers model
2. **Category Aggregation**: Group sparse brands into categories for better models
3. **Longer Time Ranges**: Extend beyond 3 years if needed
4. **Additional Model Types**: Test more sophisticated models if data allows
5. **Real-time Monitoring**: Track COS trends over time

---

## Support

For questions or issues, refer to:
- **Statistical Methods Reports**: Detailed documentation of all methods applied
- **HTML Reports**: Interactive visualizations and analysis
- **Analysis Documentation**: Markdown files comparing different configurations

---

## License

[Add your license information here]

---

## Version History

- **v3.0** (2026-01-13): 3 years weekly aggregation, 7 model types, automated feature selection
- **v2.5** (2026-01-12): 2.5 years data, monthly aggregation, enhanced validation
- **v2.0** (2026-01-11): 2 years data, weekly aggregation, reliability scoring
- **v1.0** (2026-01-10): Initial release, daily aggregation, basic models

---

## Summary

**The goal is to maximize advertising ROI by identifying and quantifying overspend and underspend opportunities using statistically validated, data-driven methods.**

This tool helps answer:
- **Where should we increase spend?** (underspenders - missed revenue)
- **Where should we reduce spend?** (overspenders - waste)
- **How much money is at stake?** (quantified opportunities)
- **How reliable are these insights?** (reliability scoring)

By using data-driven methods instead of assumptions, we ensure that recommendations are statistically sound and actionable.
