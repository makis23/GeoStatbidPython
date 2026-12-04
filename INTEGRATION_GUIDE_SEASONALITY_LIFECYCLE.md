# Integration Guide: Seasonality & Product Lifecycle

## Overview

This guide shows how to integrate seasonality detection and product lifecycle analysis into all monitoring scripts (GA4 and Google Ads).

---

## Quick Integration Steps

### Step 1: Add Imports

Add to the top of your script (after existing imports):

```python
import seasonality_utils as seasonality
import lifecycle_utils as lifecycle
```

### Step 2: Run Seasonality Analysis (in GA4 Monitoring Scripts)

Add this section after loading your GA4 data:

```python
# SEASONALITY ANALYSIS
print("\n" + "="*80)
print("DETECTING SEASONALITY...")
print("="*80)

# Combine baseline and test data for seasonality detection
all_data = pd.concat([baseline_data, test_data], ignore_index=True)

# Detect seasonality patterns
seasonality_factors = seasonality.detect_seasonality(
    df=all_data,
    date_col='date',
    metric_col='itemsPurchased'  # or 'itemRevenue'
)

# Adjust data for seasonality
baseline_data_adjusted, test_data_adjusted, adjustment_info = seasonality.adjust_for_seasonality(
    baseline_data=baseline_data,
    test_data=test_data,
    seasonality_factors=seasonality_factors
)

# Print seasonality report
seasonality.print_seasonality_report(
    baseline_start=baseline_start,
    baseline_end=baseline_end,
    test_start=test_start,
    test_end=test_end,
    seasonality_factors=seasonality_factors,
    adjustment_info=adjustment_info
)
```

### Step 3: Run Product Lifecycle Analysis (in GA4 Monitoring Scripts)

Add this section after loading the split file:

```python
# PRODUCT LIFECYCLE ANALYSIS
print("\n" + "="*80)
print("ANALYZING PRODUCT LIFECYCLE...")
print("="*80)

# Get categories for each group
control_categories = category_split[category_split['Group'] == 'Control Group']['Category'].tolist()
test_categories = category_split[category_split['Group'] == 'Test Group 1']['Category'].tolist()

# Get actual conversions for baseline period
baseline_period_days = (baseline_end - baseline_start).days
test_period_days = (test_end - test_start).days

control_baseline_conversions = baseline_summary[baseline_summary['group'] == 'Control']['itemsPurchased'].sum()
test_baseline_conversions = baseline_summary[baseline_summary['group'] == 'Test']['itemsPurchased'].sum()

# Run lifecycle analysis
lifecycle_results = lifecycle.adjust_for_product_lifecycle(
    control_categories=control_categories,
    test_categories=test_categories,
    control_actual_conversions=control_baseline_conversions,
    test_actual_conversions=test_baseline_conversions,
    period_days=baseline_period_days
)

# Print lifecycle report
lifecycle.print_lifecycle_report(
    control_categories=control_categories,
    test_categories=test_categories,
    control_conversions=control_baseline_conversions,
    test_conversions=test_baseline_conversions,
    period_days=baseline_period_days,
    lifecycle_results=lifecycle_results
)
```

### Step 4: Calculate Adjusted Metrics

Use the adjusted data for your analysis:

```python
# Calculate lifts using seasonality-adjusted data
control_baseline_revenue = baseline_data_adjusted[baseline_data_adjusted['group'] == 'Control']['itemRevenue'].sum()
control_test_revenue = test_data_adjusted[test_data_adjusted['group'] == 'Control']['itemRevenue'].sum()
control_revenue_lift = ((control_test_revenue - control_baseline_revenue) / control_baseline_revenue) * 100

test_baseline_revenue = baseline_data_adjusted[baseline_data_adjusted['group'] == 'Test']['itemRevenue'].sum()
test_test_revenue = test_data_adjusted[test_data_adjusted['group'] == 'Test']['itemRevenue'].sum()
test_revenue_lift = ((test_test_revenue - test_baseline_revenue) / test_baseline_revenue) * 100

# Calculate lifecycle-adjusted lifts
test_lifecycle_adjusted_lift = lifecycle_results['test_adjusted_lift']
control_lifecycle_adjusted_lift = lifecycle_results['baseline_adjusted_lift']
```

### Step 5: Add to Report Output

Add a section to your final report:

```python
# Add to your report_content string:
report_content += f"""
SEASONALITY & LIFECYCLE ANALYSIS
================================

Seasonality Adjustment:
  • Baseline Period Seasonality: {adjustment_info['baseline_index']:.2f}x
  • Test Period Seasonality: {adjustment_info['test_index']:.2f}x
  • Adjustment Applied: {'Yes' if adjustment_info['adjustment_applied'] else 'No'}

Product Lifecycle Analysis:
  • Control Expected Conversions: {lifecycle_results['control_expected_conversions']:,.0f}
  • Test Expected Conversions: {lifecycle_results['test_expected_conversions']:,.0f}
  • Lifecycle Advantage: {lifecycle_results['lifecycle_advantage']:.2f}x

Adjusted Results:
  • Control Lift (vs Expected): {control_lifecycle_adjusted_lift:+.1f}%
  • Test Lift (vs Expected): {test_lifecycle_adjusted_lift:+.1f}%
  • Relative Test Performance: {test_lifecycle_adjusted_lift - control_lifecycle_adjusted_lift:+.1f}%
"""
```

---

## Files to Update

### GA4 Monitoring Scripts (Script 2 for each client)
- `02_MONKEYSPORTS_CATEGORY2_MONITORING_GA4.py`
- `02_DUNGAREES_CATEGORY2_MONITORING_GA4.py`
- `02_CHANTELLE_PRODUCT_MONITORING_GA4.py`
- `02_TACKLEDIRECT_BRAND_MONITORING_GA4.py`
- `02_REVO_CATEGORY_MONITORING_GA4.py`
- `02_SKIDSTEER_CATEGORY3_MONITORING_GA4.py`
- `02_OUTDOORRESEARCH_CATEGORY_MONITORING_GA4.py`

### Google Ads Monitoring Scripts (Script 3 for each client)
- Seasonality analysis can be applied (same pattern)
- Lifecycle analysis uses same category mapping
- `03_MONKEYSPORTS_CATEGORY2_MONITORING_GOOGLEADS_REAL.py`
- `03_DUNGAREES_CATEGORY2_MONITORING_GOOGLEADS.py`
- `03_CHANTELLE_PRODUCT_MONITORING_GOOGLEADS.py`
- `03_TACKLEDIRECT_BRAND_MONITORING_GOOGLEADS_REAL.py`
- `03_REVO_CATEGORY_MONITORING_GOOGLEADS_REAL.py`
- `03_SKIDSTEER_CATEGORY3_MONITORING_GOOGLEADS_REAL.py`
- `03_OUTDOORRESEARCH_CATEGORY_MONITORING_GOOGLEADS.py`

---

## Integration Pattern by Script Type

### Type A: GA4 Monitoring Scripts (have date + category data)

**Best Place**: Right after data loading, before calculating lifts

```python
# After loading baseline_data and test_data
# Add:
import seasonality_utils as seasonality
import lifecycle_utils as lifecycle

# Seasonality analysis
all_data = pd.concat([baseline_data, test_data], ignore_index=True)
seasonality_factors = seasonality.detect_seasonality(all_data, date_col='date', metric_col='itemsPurchased')
baseline_adjusted, test_adjusted, adj_info = seasonality.adjust_for_seasonality(
    baseline_data, test_data, seasonality_factors
)

# Lifecycle analysis (after loading split file)
control_cats = split_df[split_df['Group'] == 'Control Group']['Category'].tolist()
test_cats = split_df[split_df['Group'] == 'Test Group 1']['Category'].tolist()
lifecycle_results = lifecycle.adjust_for_product_lifecycle(
    control_cats, test_cats, 
    control_actual_conv, test_actual_conv, 
    period_days
)
```

### Type B: Google Ads Monitoring Scripts (have date + campaign data)

**Best Place**: After aggregating by group

```python
# After groupby aggregation
# Add:
import seasonality_utils as seasonality

# Seasonality analysis (use campaign data)
all_ads_data = pd.concat([baseline_data, test_data], ignore_index=True)
seasonality_factors = seasonality.detect_seasonality(
    all_ads_data, date_col='date', metric_col='conversions'
)
baseline_adjusted, test_adjusted, adj_info = seasonality.adjust_for_seasonality(
    baseline_data, test_data, seasonality_factors
)

# For lifecycle, use category mapping from split file
# (same as GA4 scripts)
```

---

## Example: MonkeySports Script Update

### Before:
```python
# Calculate basic lifts
control_revenue_lift = ((test_control_revenue - baseline_control_revenue) / baseline_control_revenue) * 100
test_revenue_lift = ((test_test_revenue - baseline_test_revenue) / baseline_test_revenue) * 100
```

### After:
```python
# SEASONALITY ADJUSTMENT
import seasonality_utils as seasonality
import lifecycle_utils as lifecycle

all_data = pd.concat([baseline_data, test_data], ignore_index=True)
seasonality_factors = seasonality.detect_seasonality(all_data, 'date', 'itemsPurchased')
baseline_adjusted, test_adjusted, adj_info = seasonality.adjust_for_seasonality(
    baseline_data, test_data, seasonality_factors
)

# LIFECYCLE ADJUSTMENT
control_cats = category_split[category_split['Group'] == 'Control Group']['Category'].tolist()
test_cats = category_split[category_split['Group'] == 'Test Group 1']['Category'].tolist()
period_days = (baseline_end - baseline_start).days
lifecycle_results = lifecycle.adjust_for_product_lifecycle(
    control_cats, test_cats,
    control_baseline_conversions, test_baseline_conversions,
    period_days
)

# ADJUSTED LIFTS
control_revenue_lift = ((test_control_revenue - baseline_control_revenue) / baseline_control_revenue) * 100
test_revenue_lift = ((test_test_revenue - baseline_test_revenue) / baseline_test_revenue) * 100
test_lifecycle_adjusted_lift = lifecycle_results['test_adjusted_lift']
```

---

## Testing

After integration, test with:
1. **MonkeySports first** (best test case - has data and clear seasonality)
2. Verify seasonality detection works (should detect hockey season patterns)
3. Verify lifecycle adjustment works (should detect that Test group has faster replacement cycles)
4. Check that adjusted metrics are reasonable

---

## Rollout Order

1. ✅ Create utility files (`seasonality_utils.py`, `lifecycle_utils.py`)
2. ⏳ Update MonkeySports GA4 script (test case)
3. ⏳ Update MonkeySports Google Ads script
4. ⏳ Update remaining GA4 scripts (Dungarees, Chantelle, TackleDirect, Revo, SkidSteer, Outdoor Research)
5. ⏳ Update remaining Google Ads scripts
6. ⏳ Test all scripts
7. ⏳ Generate updated reports

---

## Notes

- Seasonality utils work best with date-range data (GA4 and Google Ads both have this)
- Lifecycle utils require category information from split files
- Both adjustments can be applied independently or together
- Always show both adjusted and unadjusted results for transparency
- Seasonal patterns may vary by client (hockey vs outdoor gear vs fashion)




































