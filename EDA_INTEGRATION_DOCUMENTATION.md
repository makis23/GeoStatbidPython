# Exploratory Data Analysis (EDA) Integration Documentation

## Overview
Exploratory Data Analysis (EDA) has been integrated into the main COS Overspend/Underspend Analyzer script. EDA runs automatically before model testing and provides data-driven insights that inform model selection and identify data quality issues.

## Purpose
EDA analyzes spend-revenue relationships to:
1. Understand data patterns and characteristics
2. Identify potential issues (saturation, thresholds, weak correlations)
3. Inform model selection recommendations
4. Provide transparency about data quality

---

## EDA Analysis Components

### 1. Data Overview
**Metrics:**
- Total observations
- Number of brands
- Date range (if available)

**Purpose:** Provides context about dataset size and scope.

---

### 2. Spend-Revenue Statistics
**Metrics:**
- **Spend**: Mean, median, min, max, skewness
- **Revenue**: Mean, median, min, max, skewness
- **Relationship**: Correlation (r), Correlation² (r²), mean/median revenue per spend

**Purpose:** 
- Understand data distributions
- Identify outliers (high skewness)
- Assess relationship strength (correlation)

**Example Output:**
```
Spend:
  Mean: $35.59
  Median: $15.13
  Skewness: 3.49 (highly right-skewed)

Revenue:
  Mean: $1,041.39
  Median: $180.00
  Skewness: 6.82 (very right-skewed)

Relationship:
  Correlation (r): 0.183 (weak)
  Correlation² (r²): 0.033 (only 3.3% variance explained)
```

---

### 3. Sample Size Analysis
**Metrics:**
- Observations per brand: min, max, median, mean, std
- Brand counts by sample size:
  - n < 8: Will use global fallback model
  - n ≥ 8: Can use brand-specific models
  - n ≥ 10: Better model reliability
  - n ≥ 20: High model reliability

**Purpose:**
- Identify which brands can use brand-specific models
- Understand data scarcity issues
- Inform reliability expectations

**Example Output:**
```
Brand Counts by Sample Size:
  n < 8: 70 brands (will use global fallback model)
  n >= 8: 9 brands (can use brand-specific models)
  n >= 10: 6 brands
  n >= 20: 2 brands
```

---

### 4. Relationship Patterns
**Metrics:**
- Power Law Exponent (b): Estimated from data
- Has Diminishing Returns: b < 1.0
- Correlation and Correlation²

**Purpose:**
- Understand relationship shape
- Confirm diminishing returns if present
- Assess relationship strength

**Example Output:**
```
Power Law Exponent (b): 0.432
  Has Diminishing Returns (b < 1): True
Correlation: 0.183
Correlation²: 0.033
```

---

### 5. Saturation Evidence
**Metrics:**
- Efficiency Trend: Slope of (Revenue/Spend) vs Spend
- Has Saturation: Efficiency decreasing (slope < 0)
- p-value: Statistical significance of trend

**Purpose:**
- Detect saturation effects (efficiency decreases with spend)
- Recommend saturation models (Exponential Decay, Hill Function)

**Example Output:**
```
Efficiency Trend (Revenue/Spend vs Spend): -0.7681
  Has Saturation (efficiency decreasing): True
  p-value: 0.0349 (statistically significant)
```

**Recommendation:** If saturation detected → Use Exponential Decay or Hill Function models

---

### 6. Threshold Evidence
**Metrics:**
- Low Spend Efficiency: Mean efficiency for bottom 10% of spend
- High Spend Efficiency: Mean efficiency for top 90% of spend
- Efficiency Ratio: High / Low efficiency
- Has Threshold: Significant difference (ratio > 1.2 or < 0.8)

**Purpose:**
- Detect threshold effects (efficiency varies by spend level)
- Recommend threshold models (Hill Function, Sigmoid)

**Example Output:**
```
Low Spend Efficiency (bottom 10%): 440.22
High Spend Efficiency (top 90%): 64.30
Efficiency Ratio: 0.15x
  Has Threshold (efficiency varies significantly): True
```

**Recommendation:** If threshold detected → Use Hill Function or Sigmoid models

---

### 7. Model Recommendations
**Based on EDA findings, provides prioritized recommendations:**

**Priority Levels:**
- 🔴 **HIGH**: Critical issues that affect model selection
- 🟡 **MEDIUM**: Important patterns that may improve fit
- 🟢 **LOW**: Informational insights

**Recommendation Types:**
1. **Sample Size**: Brands with insufficient data (n < 8)
2. **Saturation**: Evidence of saturation effects
3. **Threshold**: Evidence of threshold effects
4. **Diminishing Returns**: Confirmation of diminishing returns
5. **Weak Correlation**: Weak spend-revenue relationship
6. **Strong Correlation**: Strong, well-defined relationship

**Example Output:**
```
🔴 [HIGH] sample_size: 70 brands have n < 8 observations - will use global fallback model
🔴 [HIGH] saturation: Evidence of saturation effects (efficiency decreases with spend) - saturation models (Exponential Decay, Hill Function) may improve fit
🟡 [MEDIUM] threshold: Evidence of threshold effects (efficiency varies by spend level) - threshold models (Hill Function, Sigmoid) may improve fit
🟡 [MEDIUM] diminishing_returns: Power law exponent b = 0.43 < 1.0 - confirms diminishing returns (Power Law, Logarithmic models appropriate)
🔴 [HIGH] weak_correlation: Weak correlation (r = 0.18) - spend-revenue relationship may be noisy or need more data
```

---

## Integration into Main Script

### Location
EDA runs as **Step 0** in `analyze_historical_data_for_cos_improvement()` function, before model testing.

### Function
`perform_eda_analysis(historical_data: pd.DataFrame) -> Dict[str, Any]`

### Output
EDA results are stored in `statistical_findings['eda_analysis']` and included in the statistical methods report.

---

## Statistical Methods Report Integration

### Section 5: Exploratory Data Analysis (EDA)
The EDA section is automatically added to the statistical methods report and includes:

1. **Data Overview**: Total observations, brands, date range
2. **Spend-Revenue Statistics**: Distributions, correlations, efficiency metrics
3. **Sample Size Analysis**: Distribution of observations per brand
4. **Relationship Patterns**: Power law exponent, diminishing returns confirmation
5. **Saturation Evidence**: Efficiency trends, saturation detection
6. **Threshold Evidence**: Efficiency differences by spend level
7. **Model Recommendations**: Data-driven suggestions for model improvements

### Report Location
`results/COS_Analysis/Reports/{Client_Name}_Statistical_Methods_Report_{Timestamp}.txt`

---

## Example EDA Findings

### Daniel House Club
```
Total Observations: 309
Number of Brands: 79

Correlation (r): 0.183 (weak)
Saturation: Detected (efficiency decreases with spend)
Threshold: Detected (efficiency varies significantly)
Sample Size: 70 brands have n < 8 (will use global fallback)

Recommendations:
- Use saturation models (Exponential Decay, Hill Function)
- Use threshold models (Hill Function, Sigmoid)
- Weak correlation suggests noisy relationship
```

### Simply Seattle
```
Total Observations: 774
Number of Brands: 60

Correlation (r): 0.977 (strong)
Saturation: Detected (efficiency decreases with spend)
Threshold: Detected (efficiency varies significantly)
Sample Size: 44 brands have n < 8 (will use global fallback)

Recommendations:
- Use saturation models (Exponential Decay, Hill Function)
- Use threshold models (Hill Function, Sigmoid)
- Strong correlation indicates well-defined relationship
```

---

## Benefits of EDA Integration

### 1. Data-Driven Model Selection
- EDA identifies patterns (saturation, thresholds) that inform model choice
- Recommendations guide model testing priorities

### 2. Transparency
- Users understand data characteristics before seeing results
- Clear explanation of why certain models are recommended

### 3. Data Quality Assessment
- Identifies weak correlations (noisy relationships)
- Highlights sample size issues (insufficient data)
- Flags potential data quality problems

### 4. Improved Model Selection
- Brands with saturation evidence → Exponential Decay/Hill Function
- Brands with threshold evidence → Hill Function/Sigmoid
- Better fit = more accurate money impact calculations

---

## Technical Implementation

### Dependencies
- **NumPy**: Statistical calculations
- **SciPy**: Statistical tests (linregress, curve_fit)
- **Pandas**: Data manipulation

### Performance
- EDA runs quickly (< 1 second for typical datasets)
- Minimal computational overhead
- Runs once per client analysis

### Error Handling
- Gracefully handles missing data
- Returns empty results if insufficient data
- Logs warnings for data quality issues

---

## Future Enhancements

### Potential Additions
1. **Visualizations**: Scatter plots, efficiency curves
2. **Outlier Detection**: Statistical outlier identification
3. **Time Series Analysis**: Trend detection over time
4. **Brand Clustering**: Similar brands for grouping
5. **Predictive EDA**: Forecast data needs for better models

---

## Last Updated
2026-01-10

## Version
Phase 1 Complete: EDA integrated into main script and statistical methods report
