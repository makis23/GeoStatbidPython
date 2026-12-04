# Changelog

## [Phase 1] - 2026-01-10

### Added

#### New Models (3)
- **Exponential Decay Model** (2 parameters)
  - Formula: `Revenue = a * (1 - exp(-b * Spend))`
  - Models saturation effects (revenue approaches ceiling)
  - Selected for 4 brands in recent analysis
  
- **Hill Function Model** (2 parameters)
  - Formula: `Revenue = (Vmax * Spend) / (Km + Spend)`
  - Models threshold effects and saturation (Michaelis-Menten)
  - Tested but not yet selected (close AIC in some cases)
  
- **Sigmoid Model** (3 parameters)
  - Formula: `Revenue = a / (1 + exp(-b * (Spend - c)))`
  - Models S-curve growth with threshold effects
  - Selected for 11 brands in recent analysis (55% of brands)

#### EDA Integration
- **EDA Analysis Function** (`perform_eda_analysis`)
  - Automatic exploratory data analysis
  - Detects saturation and threshold effects
  - Provides model recommendations
  - Analyzes sample sizes and data quality

- **EDA in Statistical Methods Report**
  - New Section 5: Exploratory Data Analysis (EDA)
  - Comprehensive data analysis included
  - Model recommendations provided
  - Data quality insights

### Changed

#### Model Testing
- **Increased from 4 to 7 models** tested per brand
- Updated model selection logic to handle new models
- Added validation rules for new models
- Updated revenue prediction logic for all 7 models

#### Statistical Methods Report
- Updated methodology section to mention 7 models
- Added EDA section (Section 5)
- Updated model formulas list

#### Logging
- Updated log messages to mention all 7 models
- Added EDA logging output

### Technical Details

#### Files Modified
- `COS_OVERSEND_UNDERSPEND_ANALYZER.py`
  - Added `perform_eda_analysis()` function
  - Added 3 new models to `test_all_models_for_case()`
  - Added 3 new models to `discover_spend_revenue_relationship()`
  - Added validation rules for new models
  - Added revenue prediction logic for new models
  - Integrated EDA into `analyze_historical_data_for_cos_improvement()`
  - Updated `generate_statistical_methods_report()` to include EDA

#### Validation Rules Added
- Exponential Decay: Validates a > 0, b > 0, realistic coefficients
- Hill Function: Validates Vmax > 0, Km >= 0, realistic coefficients
- Sigmoid: Validates a > 0, b > 0, realistic coefficients, threshold reasonableness

#### Revenue Prediction
- Added prediction logic for Exponential Decay in underspenders and overspenders
- Added prediction logic for Hill Function in underspenders and overspenders
- Added prediction logic for Sigmoid in underspenders and overspenders

### Results

#### Model Distribution (Before vs After)
**Before (4 models):**
- Power Law: ~70-80%
- Linear: ~15-20%
- Quadratic/Logarithmic: ~5-10%

**After (7 models):**
- Sigmoid: ~55% (11/20 brands)
- Exponential Decay: ~20% (4/20 brands)
- Power Law: ~15% (3/20 brands)
- Linear: ~10% (2/20 brands)

#### Key Improvements
1. **Better Model Fit**: New models capture saturation and threshold effects
2. **Higher R²**: Some brands now have better fit (e.g., Two's Company: R² = 0.9978 with Sigmoid)
3. **Data-Driven Selection**: EDA provides insights to guide model selection
4. **Transparency**: EDA findings included in reports

### Documentation

#### New Documentation Files
- `README.md`: Main overview and quick start guide
- `SYSTEM_OVERVIEW_DOCUMENTATION.md`: Complete system architecture
- `MODELS_COMPARISON_DOCUMENTATION.md`: Detailed model information
- `EDA_INTEGRATION_DOCUMENTATION.md`: EDA analysis details
- `CHANGELOG.md`: This file

---

## Previous Versions

### Reliability Scoring System (2026-01-10)
- Added model reliability scoring (0-100)
- Added calculation reliability flags
- Updated thresholds: Reliable ≥ 60, Moderate ≥ 40
- Included Moderate calculations in reliable totals

### Stricter Validation (2026-01-10)
- Raised R² threshold from 0.05 to 0.15
- Increased minimum n from 3 to 8 for brand-specific models
- Added quadratic monotonicity checks
- Changed overfitting from warning to rejection

### Overspender Reliability Checking (2026-01-10)
- Extended reliability checking to overspenders
- Added model reliability status to excess spend calculations
- Added detailed diagnostic messages for overspenders

### Initial Implementation
- Basic 4-model system (Linear, Quadratic, Logarithmic, Power Law)
- Money impact calculations
- HTML and Excel reporting
- Statistical methods reports

---

## Future Enhancements (Planned)

### Phase 2: Additional Models (Skipped - Too Complex)
- Piecewise Linear Model (5 params) - Requires n > 20
- Double Exponential Model (4 params) - Requires n > 20

**Decision:** Skipped for now as they require more data than typically available (n = 8-20)

### Potential Future Additions
1. **Visual EDA**: Charts and plots in reports
2. **Automated Model Recommendations**: Use EDA to pre-filter models
3. **Cross-Validation**: Out-of-sample validation for models
4. **Time Series Analysis**: Trend detection over time
5. **Brand Clustering**: Similar brands for grouping

---

## Version Information

**Current Version:** Phase 1 Complete  
**Last Updated:** 2026-01-10  
**Status:** Production Ready

---

## Notes

- All new models are fully integrated and tested
- EDA analysis runs automatically and is included in reports
- Backward compatibility maintained (old reports still work)
- No breaking changes to existing functionality
