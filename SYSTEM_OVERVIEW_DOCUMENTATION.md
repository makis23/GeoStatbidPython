# COS Overspend/Underspend Analyzer - System Overview

## Version Information
**Last Updated:** 2026-01-10  
**Version:** Phase 1 Complete - 7 Models + EDA Integration

---

## System Architecture

### Core Components

1. **Data Loading & Preparation**
   - Margin data loading
   - Historical performance data fetching
   - Data cleaning and aggregation

2. **Statistical Analysis** (NEW)
   - **EDA Analysis**: Exploratory data analysis
   - **Model Testing**: 7 different spend-revenue models
   - **Model Selection**: Best model per brand/category
   - **COS Drivers Analysis**: Factors affecting actual COS
   - **Parameter Ranges**: Data-driven parameter estimation

3. **Money Impact Calculations**
   - Underspenders: Money Left on Table
   - Overspenders: Excess Spend
   - Reliability checking for all calculations

4. **Reporting**
   - HTML interactive reports
   - Excel exports
   - Statistical methods reports (with EDA)

---

## Model Testing System

### Current Models (7 Total)

1. **Linear** (2 params)
2. **Quadratic** (3 params)
3. **Logarithmic** (2 params)
4. **Power Law** (2 params)
5. **Exponential Decay** (2 params) ⭐ NEW
6. **Hill Function** (2 params) ⭐ NEW
7. **Sigmoid** (3 params) ⭐ NEW

### Selection Process

1. **Test All Models**: Each brand/category gets all 7 models tested
2. **Validate Models**: Check business logic, R², p-values, sample size
3. **Select Best**: Lowest AIC from valid models
4. **Fallback**: Global model for brands with insufficient data (n < 8)

### Model Distribution (Recent Analysis)
- **Sigmoid**: ~55% (11/20 brands)
- **Exponential Decay**: ~20% (4/20 brands)
- **Power Law**: ~15% (3/20 brands)
- **Linear**: ~10% (2/20 brands)

---

## EDA Integration

### Automatic Analysis
EDA runs automatically before model testing and provides:

1. **Data Overview**: Observations, brands, date range
2. **Spend-Revenue Statistics**: Distributions, correlations
3. **Sample Size Analysis**: Which brands can use brand-specific models
4. **Relationship Patterns**: Power law exponent, diminishing returns
5. **Saturation Evidence**: Efficiency trends, saturation detection
6. **Threshold Evidence**: Efficiency differences by spend level
7. **Model Recommendations**: Data-driven suggestions

### Integration Points
- **Main Script**: `perform_eda_analysis()` function
- **Statistical Report**: Section 5 - EDA Analysis
- **Logging**: EDA results logged to console

---

## Reliability System

### Model Reliability Scoring
**Score Components (0-100 points):**
- **R²**: 0-50 points (0.15 = 10 pts, 0.30 = 30 pts, 0.80+ = 50 pts)
- **Statistical Significance**: 0-30 points (p < 0.05 = 30 pts)
- **Sample Size**: 0-20 points (n ≥ 20 = 20 pts, n ≥ 8 = 12 pts)

**Status Thresholds:**
- **Reliable**: Score ≥ 60
- **Moderate**: Score ≥ 40
- **Unreliable**: Score < 40

### Calculation Reliability
Combines:
- Model reliability status
- Data quality checks
- Business logic validation

**Flags:**
- Very low actual COS (tracking issues)
- Extreme COS ratios (model may not hold)
- Unrealistic growth expectations (>10x)
- Required spend exceeds 50% of revenue

---

## Money Impact Calculations

### Underspenders (Actual COS < Ideal COS)
**Metric:** Money Left on Table

**Calculation:**
1. Determine required spend to reach target COS
2. Use selected model to predict expected revenue at required spend
3. Calculate: Expected Revenue - Current Revenue = Money Left on Table

**Reliability:**
- Uses model reliability status
- Checks data quality and business logic
- Flags unrealistic calculations

### Overspenders (Actual COS > Ideal COS)
**Metric:** Excess Spend

**Calculation:**
1. Determine spend at target COS
2. Use selected model to predict expected revenue at target spend
3. Calculate: Current Spend - Spend at Target = Excess Spend

**Reliability:**
- Uses model reliability status
- Checks data quality and business logic
- Flags unrealistic calculations

---

## Reporting System

### HTML Reports
**Location:** `results/COS_Analysis/Reports/{Client}_Report_{Timestamp}.html`

**Features:**
- Interactive charts and visualizations
- Filterable brand tables
- Tier group analysis
- Key recommendations
- Reliability warnings

### Excel Exports
**Location:** `results/COS_Analysis/Excel/{Client}_Analysis_{Timestamp}.xlsx`

**Sheets:**
- All Brands
- Underspenders
- Overspenders
- Tier Groups
- Statistics

### Statistical Methods Reports
**Location:** `results/COS_Analysis/Reports/{Client}_Statistical_Methods_Report_{Timestamp}.txt`

**Sections:**
1. Spend-Revenue Relationship Models
2. COS Drivers Analysis
3. Category-Specific Calibration
4. Input Parameters Statistical Analysis
5. **Exploratory Data Analysis (EDA)** ⭐ NEW

---

## Key Features

### 1. Automatic Model Selection
- Tests 7 models per brand
- Selects best based on AIC
- Validates business logic
- Provides reliability scores

### 2. Data-Driven Insights
- EDA identifies patterns
- Recommendations guide model selection
- Transparency about data quality

### 3. Reliability Checking
- Model reliability scoring
- Calculation reliability flags
- Detailed diagnostic messages
- Separate totals for reliable vs all calculations

### 4. Comprehensive Reporting
- Interactive HTML reports
- Detailed Excel exports
- Statistical methods documentation
- EDA findings included

---

## Recent Improvements (2026-01-10)

### Phase 1: New Models Added
✅ **Exponential Decay Model** (2 params)
- Models saturation effects
- Selected for 4 brands in recent analysis

✅ **Hill Function Model** (2 params)
- Models threshold effects and saturation
- Tested but not yet selected (close AIC in some cases)

✅ **Sigmoid Model** (3 params)
- Models S-curve growth with threshold effects
- Selected for 11 brands in recent analysis (55% of brands)

### Phase 1: EDA Integration
✅ **EDA Function** (`perform_eda_analysis`)
- Analyzes data patterns
- Detects saturation and threshold effects
- Provides model recommendations

✅ **EDA in Statistical Report**
- Section 5 added to statistical methods report
- Comprehensive data analysis included
- Model recommendations provided

### Previous Improvements
✅ **Reliability Scoring System**
- Model reliability scores (0-100)
- Calculation reliability flags
- Moderate calculations included in reliable totals

✅ **Stricter Validation**
- R² threshold raised to 0.15
- Minimum n = 8 for brand-specific models
- Quadratic monotonicity checks
- Overfitting detection

---

## Usage

### Running the Analysis
```python
python COS_OVERSEND_UNDERSPEND_ANALYZER.py
```

### Output Locations
- **HTML Reports**: `results/COS_Analysis/Reports/`
- **Excel Files**: `results/COS_Analysis/Excel/`
- **Statistical Reports**: `results/COS_Analysis/Reports/`

### Key Functions
- `analyze_historical_data_for_cos_improvement()`: Main statistical analysis
- `perform_eda_analysis()`: EDA analysis
- `test_all_models_for_case()`: Model testing
- `validate_model_quality()`: Model validation
- `calculate_model_reliability_score()`: Reliability scoring
- `generate_html_report()`: HTML report generation
- `generate_statistical_methods_report()`: Statistical report generation

---

## Dependencies

### Required
- pandas
- numpy
- pathlib
- logging
- datetime

### Optional (for statistical analysis)
- scipy (for curve fitting, statistical tests)
- sklearn (for regression analysis)

### Visualization
- matplotlib (for charts)
- seaborn (optional, for enhanced visualizations)

---

## Configuration

### Client IDs
Defined in `CLIENT_IDS` dictionary at top of script

### Parameters
- Minimum observations for brand-specific models: **8**
- R² threshold for model validation: **0.15**
- Reliability thresholds: **Reliable ≥ 60, Moderate ≥ 40**

---

## Future Enhancements

### Potential Additions
1. **Piecewise Linear Model** (5 params) - Too complex for n = 8-20
2. **Double Exponential Model** (4 params) - Too complex for n = 8-20
3. **Visual EDA**: Charts and plots in reports
4. **Automated Model Recommendations**: Use EDA to pre-filter models
5. **Cross-Validation**: Out-of-sample validation for models

---

## Support

For questions or issues, refer to:
- `MODELS_COMPARISON_DOCUMENTATION.md`: Detailed model information
- `EDA_INTEGRATION_DOCUMENTATION.md`: EDA analysis details
- Statistical Methods Reports: Comprehensive methodology documentation

---

## Last Updated
2026-01-10

## Version
Phase 1 Complete: 7 Models + EDA Integration
