# Weak Correlation Investigation Added

## Date: 2026-01-16

## Summary
Added comprehensive weak correlation investigation section to the statistical methods report. This section automatically appears when correlation (r) < 0.3 and provides detailed root cause analysis and recommendations.

## Changes Made

### 1. Fixed HTML Report Generation Error
- **Issue**: `ValueError: Invalid format specifier '.2f if avg_aov else ''' for object of type 'float'`
- **Root Cause**: Cannot use conditional expressions directly in f-string format specifiers
- **Fix**: Calculate formatted values before f-string:
  - `aov_value = f"{avg_aov:.2f}" if avg_aov and pd.notna(avg_aov) else ""`
  - `cogs_value = f"{avg_cogs:.1f}" if avg_cogs and pd.notna(avg_cogs) else ""`
  - `ltv_value = f"{avg_ltv:.2f}" if avg_ltv and pd.notna(avg_ltv) else ""`
  - `shipping_value = f"{avg_shipping:.1f}" if avg_shipping and pd.notna(avg_shipping) else "12.0"`
- **Result**: HTML report generation now works correctly

### 2. Added Weak Correlation Investigation Section
- **Location**: Statistical Methods Report → EDA Section → Relationship Patterns
- **Trigger**: Automatically appears when `abs(correlation) < 0.3`
- **Content**: Comprehensive root cause analysis including:

#### Root Cause Analysis:
1. **Outlier Impact**
   - Counts spend and revenue outliers using IQR method
   - Calculates percentage of data affected
   - Explains how outliers weaken correlation

2. **Data Quality Issues**
   - Zero spend/revenue values
   - Extreme revenue/spend ratios (>1000x)
   - Very low revenue/spend ratios (<0.1x)
   - Impact on correlation strength

3. **Variance Analysis**
   - Coefficient of variation for spend and revenue
   - Interpretation of high variance (CV > 1.0)
   - Impact on correlation

4. **Non-linear Relationship Test**
   - Log-log correlation test
   - Compares to linear correlation
   - Identifies if relationship is non-linear (power law/logarithmic)

5. **Brand-Level Heterogeneity**
   - Calculates average brand-level correlation
   - Compares to aggregate correlation
   - Identifies if aggregation masks relationships
   - Recommends brand-specific or hierarchical models

#### Recommendations:
1. **Data Collection**
   - Collect more historical data (target: 5+ years)
   - Ensure consistent tracking
   - Verify data quality

2. **Data Processing**
   - Remove or cap extreme outliers
   - Investigate zero values
   - Consider log transforms

3. **Modeling Approach**
   - Use brand-specific models
   - Consider hierarchical models
   - Try non-linear models
   - Use tier grouping

4. **Business Investigation**
   - Verify attribution setup
   - Check for external factors
   - Review business model
   - Consider lag effects

#### Expected Impact:
- Current R²: ~56% (limited by weak correlation)
- Target R²: 70-80% (requires stronger correlation)
- Improvement path: Address data quality → Collect more data → Use hierarchical models

### 3. Updated Function Signature
- **Function**: `generate_statistical_methods_report()`
- **Change**: Added optional `comparison: pd.DataFrame = None` parameter
- **Purpose**: Allows weak correlation investigation to access comparison DataFrame for detailed analysis
- **Backward Compatibility**: Parameter is optional, existing calls still work

## Example Output

When correlation < 0.3, the report now includes:

```
WEAK CORRELATION INVESTIGATION
----------------------------------------------------------------------------------------------------
⚠️  WARNING: Weak correlation detected (r = 0.220)
   This indicates a weak linear relationship between spend and revenue.
   This is a PRIMARY ISSUE affecting model reliability.

ROOT CAUSE ANALYSIS:
  1. OUTLIER IMPACT:
     • Spend outliers: 15 (7.0% of data)
     • Revenue outliers: 23 (10.8% of data)
     • Impact: Outliers can weaken correlation by creating noise

  2. DATA QUALITY ISSUES:
     • Zero spend values: 0 (0.0%)
     • Zero revenue values: 0 (0.0%)
     • Extreme revenue/spend ratios (>1000x): 8 (3.8%)
     • Very low revenue/spend ratios (<0.1x): 12 (5.6%)
     • Impact: Data quality issues can mask true spend-revenue relationships

  3. VARIANCE ANALYSIS:
     • Spend coefficient of variation: 1.65
     • Revenue coefficient of variation: 4.23
     • Interpretation: High variance (CV > 1.0) indicates high variability
     • Impact: High variance can reduce correlation strength

  4. NON-LINEAR RELATIONSHIP TEST:
     • Log-log correlation: 0.312
     • Finding: Log-log correlation (0.312) > linear correlation (0.220)
     • Interpretation: Relationship may be non-linear (power law or logarithmic)

  5. BRAND-LEVEL HETEROGENEITY:
     • Average brand-level correlation: 0.385
     • Brands analyzed: 12
     • Finding: Brand-level correlations (0.385) > aggregate correlation (0.220)
     • Interpretation: Aggregating across brands may be masking relationships
     • Recommendation: Use brand-specific models or hierarchical models

RECOMMENDATIONS TO IMPROVE CORRELATION:
  1. DATA COLLECTION:
     • Collect more historical data (target: 5+ years)
     • Ensure consistent tracking across all brands
     • Verify data quality (check for tracking gaps, attribution issues)

  2. DATA PROCESSING:
     • Remove or cap extreme outliers
     • Investigate zero spend/revenue values (may indicate tracking issues)
     • Consider log transforms for highly skewed data

  3. MODELING APPROACH:
     • Use brand-specific models (if sufficient data per brand)
     • Consider hierarchical models (brand-level + global)
     • Try non-linear models (power law, logarithmic)
     • Use tier grouping to aggregate similar brands

  4. BUSINESS INVESTIGATION:
     • Verify attribution setup (are conversions tracked correctly?)
     • Check for external factors (seasonality, promotions, competition)
     • Review business model (may have different spend-revenue dynamics)
     • Consider lag effects (revenue may lag spend by days/weeks)

EXPECTED IMPACT:
  • Current R²: ~56% (limited by weak correlation)
  • Target R²: 70-80% (requires stronger correlation)
  • Improvement path: Address data quality → Collect more data → Use hierarchical models
```

## Benefits

1. **Automatic Detection**: Weak correlation is automatically detected and investigated
2. **Root Cause Analysis**: Provides detailed analysis of why correlation is weak
3. **Actionable Recommendations**: Specific steps to improve correlation
4. **Data-Driven Insights**: Uses actual data to identify issues
5. **Model Guidance**: Recommends appropriate modeling approaches

## Next Steps

1. Re-run analysis for Daniel House Club to see weak correlation investigation
2. Review findings and implement recommendations
3. Monitor R² improvement as data quality and volume improve
4. Consider implementing hierarchical models for clients with weak correlation
