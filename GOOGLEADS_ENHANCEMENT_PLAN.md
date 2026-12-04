# Google Ads Script Enhancement Plan

## Problem Statement

Current MonkeySports Google Ads monitoring script only tracks basic metrics (cost, conversions, ROAS). We need to:
1. Add more detailed Google Ads metrics to understand auction dynamics
2. Detect and adjust for seasonality in the data
3. Account for product lifecycle differences between Control and Test groups

---

## 1. Additional Google Ads Metrics to Track

### A. Auction Competition Metrics
- **impression_share**: % of potential impressions we actually get (indicates competition level)
- **rank_lost_impression_share**: % of impressions lost due to low rank (indicates bid strategy issues)
- **search_rank_lost_impression_share**: Specifically for search campaigns
- **budget_lost_impression_share**: % of impressions lost due to budget constraints

### B. Click Quality Metrics  
- **average_cpc**: Average cost per click (track inflation)
- **ctr**: Click-through rate (ad quality indicator)
- **search_absolute_top_impression_share**: % of impressions in top position

### C. Quality Score Indicators
- **quality_impression_share**: % of impressions where we're eligible due to quality
- **expected_clickthrough_rate**: Google's predicted CTR

### D. Competitive Metrics
- **top_impression_percentage**: % of impressions in top 4 positions
- **absolute_top_impression_percentage**: % of impressions in #1 position

---

## 2. Seasonality Detection & Adjustment

### A. Implementation Strategy

```python
def detect_seasonality(df):
    """
    Detect seasonal patterns in the data
    
    Args:
        df: DataFrame with date, metric columns
        
    Returns:
        dict with seasonality factors by month/week
    """
    df['month'] = pd.to_datetime(df['date']).dt.month
    df['week_of_year'] = pd.to_datetime(df['date']).dt.isocalendar().week
    
    # Calculate average metrics by period
    monthly_avg = df.groupby('month').agg({
        'conversions': 'mean',
        'cost': 'mean',
        'revenue': 'mean'
    })
    
    overall_avg = df['conversions'].mean()
    
    # Calculate seasonality index (1.0 = average, >1.0 = above average)
    seasonality_index = monthly_avg['conversions'] / overall_avg
    
    return seasonality_index.to_dict()
```

### B. Apply Seasonality Adjustments

```python
def adjust_for_seasonality(baseline_data, test_data, seasonality_index):
    """
    Adjust metrics to remove seasonal effects
    
    Strategy:
    - If baseline period has different seasonality than test period,
      adjust one or both to normalize for seasonality
    
    Example:
        Baseline: April-July (off-season, index=0.8)
        Test: July-October (peak-season, index=1.2)
        
        Adjusted Baseline = Baseline / 0.8 * 1.0
        Adjusted Test = Test / 1.2 * 1.0
        
        This makes both comparable at "average seasonality"
    """
    baseline_monthly_avg = seasonality_index[baseline_data['month'].iloc[0]]
    test_monthly_avg = seasonality_index[test_data['month'].iloc[0]]
    
    # Adjust each group's baseline and test data
    baseline_adjusted = baseline_data.copy()
    test_adjusted = test_data.copy()
    
    adjustment_factor = test_monthly_avg / baseline_monthly_avg
    
    baseline_adjusted['conversions'] = baseline_adjusted['conversions'] / baseline_monthly_avg
    test_adjusted['conversions'] = test_adjusted['conversions'] / test_monthly_avg
    
    return baseline_adjusted, test_adjusted
```

---

## 3. Product Lifecycle Adjustments

### A. Define Lifecycle Phases

```python
PRODUCT_LIFECYCLE_PHASES = {
    'skates': {
        'replacement_cycle': 90,  # days (3 months typical)
        'peak_season': [10, 11, 12],  # Oct, Nov, Dec
        'decline_phase': [1, 2, 3],  # Jan, Feb, Mar
        'lifecycle_adjustment': 1.2  # Conversion rate adjustment
    },
    'sticks': {
        'replacement_cycle': 45,  # days (1.5 months typical)
        'peak_season': [9, 10, 11],  # Sept, Oct, Nov
        'decline_phase': [12, 1, 2],  # Dec, Jan, Feb
        'lifecycle_adjustment': 1.5  # Higher churn = more frequent purchases
    },
    'protective': {
        'replacement_cycle': 180,  # days (6 months typical)
        'peak_season': [8, 9, 10],  # Aug, Sept, Oct
        'decline_phase': [4, 5, 6],  # Apr, May, Jun
        'lifecycle_adjustment': 0.8  # Less frequent purchases
    }
}
```

### B. Map Categories to Lifecycle Phases

```python
def map_categories_to_lifecycle(categories):
    """
    Map category names to lifecycle phases
    
    Control Group (33 categories): Core equipment
        - Hockey Skates → skates lifecycle
        - Hockey Protective → protective lifecycle
        - Hockey Gloves → protective lifecycle
        
    Test Group (34 categories): Performance equipment
        - Sticks, Shafts & Blades → sticks lifecycle
        - Hockey Helmets → protective lifecycle
        - Jerseys & Uniforms → uniforms lifecycle
    """
    category_lifecycle_map = {
        # Control categories
        'Hockey Skates': 'skates',
        'Roller Hockey Skates': 'skates',
        'Hockey Protective': 'protective',
        'Hockey Gloves': 'protective',
        'Hockey Pants': 'protective',
        
        # Test categories  
        'Sticks, Shafts & Blades': 'sticks',
        'Hockey Helmets': 'protective',
        'Jerseys & Uniforms': 'uniforms',
        'Hockey Socks': 'uniforms',
    }
    
    return category_lifecycle_map
```

### C. Apply Lifecycle Adjustments

```python
def adjust_for_product_lifecycle(data, category_lifecycle_map):
    """
    Adjust metrics based on expected product lifecycle behavior
    
    Strategy:
    - Test group has categories with shorter replacement cycles (sticks)
    - Control group has categories with longer replacement cycles (skates, protective)
    - Shorter cycles = higher conversion rates naturally
    - Adjust Test group metrics DOWN to account for lifecycle advantage
    """
    # Calculate expected baseline conversion rate by lifecycle phase
    lifecycle_baseline_conv_rate = {}
    for phase, params in PRODUCT_LIFECYCLE_PHASES.items():
        # Conversion rate is inverse of replacement cycle
        lifecycle_baseline_conv_rate[phase] = 365 / params['replacement_cycle']
    
    # For each category, get its lifecycle phase
    data_adjusted = data.copy()
    
    # Average adjustment factors weighted by revenue
    control_adjustment = 1.0  # Keep control as baseline
    test_adjustment = calculate_test_adjustment(category_lifecycle_map)
    
    # Apply adjustments
    data_adjusted.loc[data_adjusted['group'] == 'Test', 'conversions'] *= test_adjustment
    
    return data_adjusted
```

---

## 4. Enhanced Google Ads API Query

### Current Query (Basic)
```sql
SELECT 
    campaign.name,
    segments.date,
    metrics.clicks,
    metrics.impressions,
    metrics.cost_micros,
    metrics.conversions,
    metrics.conversions_value
FROM shopping_performance_view
```

### Enhanced Query (With Competition Metrics)
```sql
SELECT 
    campaign.name,
    segments.date,
    metrics.clicks,
    metrics.impressions,
    metrics.cost_micros,
    metrics.conversions,
    metrics.conversions_value,
    
    -- Competition & Auction Metrics
    metrics.average_cpc,
    metrics.ctr,
    metrics.search_impression_share,
    metrics.search_rank_lost_impression_share,
    metrics.search_budget_lost_impression_share,
    metrics.search_absolute_top_impression_share,
    
    -- Quality Indicators
    metrics.search_absolute_top_impression_percentage,
    metrics.search_top_impression_percentage,
    
    -- Engagement
    metrics.interactions,
    metrics.interaction_rate,
    metrics.video_views,
    
    -- Shopping Specific
    campaign.shopping_setting.merchant_id,
    campaign.shopping_setting.sales_country
FROM shopping_performance_view
WHERE segments.date BETWEEN '2024-04-27' AND '2024-10-27'
ORDER BY segments.date
```

---

## 5. Report Enhancements

### A. Add Competition Analysis Section

```
COMPETITIVE ENVIRONMENT ANALYSIS
================================

Control Group Auction Performance:
  • Impression Share: XX% (industry avg: 60-80%)
  • Rank Lost: XX% (bid too low)
  • Budget Lost: XX% (not enough budget)
  • Average Position: X.X (1.0=top, 5.0+ = below fold)
  • Top 4 Position %: XX%

Test Group Auction Performance:
  • Impression Share: XX%
  • Rank Lost: XX%
  • Budget Lost: XX%
  • Average Position: X.X
  • Top 4 Position %: XX%

Interpretation:
  - If Impression Share < 60%: We're missing opportunities (increase bids)
  - If Rank Lost > 30%: Bids are too low (consider higher bids)
  - If Budget Lost > 20%: Increase daily budget
```

### B. Add Seasonality Adjustments Section

```
SEASONALITY ADJUSTMENTS
=======================

Period Seasonality Index:
  • Baseline Period (Apr-Jul): 0.85x (below average season)
  • Test Period (Jul-Oct): 1.15x (above average season)
  
Unadjusted Results:
  Control: +5.19% revenue
  Test: +39.49% revenue
  
Seasonality-Adjusted Results (normalized to average season):
  Control: +5.19% / 0.85 * 1.0 = +6.11% revenue
  Test: +39.49% / 1.15 * 1.0 = +34.34% revenue

Conclusion:
  Test group improvement is still +28% after seasonality adjustment
```

### C. Add Product Lifecycle Analysis Section

```
PRODUCT LIFECYCLE ANALYSIS
==========================

Control Group Characteristics:
  • Average Replacement Cycle: 90-180 days (3-6 months)
  • Main Categories: Skates, Protective Equipment
  • Purchase Frequency: Every 3-6 months
  • Natural Conversion Rate (expected): 2-3x per year
  
Test Group Characteristics:
  • Average Replacement Cycle: 45-90 days (1.5-3 months)
  • Main Categories: Sticks, Helmets, Jerseys
  • Purchase Frequency: Every 1.5-3 months
  • Natural Conversion Rate (expected): 4-6x per year

Lifecycle-Adjusted Results:
  Control: 21,114 baseline → 26,069 test (+23.47%)
  Test: 19,744 baseline → 26,933 test (+36.41%)
  
  Expected Difference (lifecycle advantage): +50% higher baseline for Test
  Actual Difference: +36% (Test underperforming lifecycle-adjusted expectations)
  
Conclusion:
  Test group improvement is real, not just lifecycle-driven
```

---

## 6. Implementation Steps

### Phase 1: Add Competition Metrics (Immediate)
1. Update Google Ads API query to include:
   - `metrics.average_cpc`
   - `metrics.ctr`
   - `metrics.search_impression_share`
   - `metrics.search_rank_lost_impression_share`
   
2. Update data parsing to handle new metrics
3. Add competition analysis section to report

### Phase 2: Add Seasonality Detection (Short-term)
1. Create `detect_seasonality()` function
2. Calculate seasonality indices for baseline and test periods
3. Add seasonality-adjusted results to report
4. Show both adjusted and unadjusted results

### Phase 3: Add Product Lifecycle Analysis (Medium-term)
1. Define product lifecycle phases for hockey equipment
2. Map categories to lifecycle phases
3. Calculate expected conversion rates by lifecycle
4. Add lifecycle-adjusted results to report

### Phase 4: Combine All Adjustments (Long-term)
1. Create unified adjustment function
2. Report multiple scenarios:
   - Unadjusted results
   - Seasonality-adjusted results
   - Lifecycle-adjusted results
   - Fully-adjusted results (seasonality + lifecycle)
3. Provide confidence intervals for each

---

## 7. Example Enhanced Report Output

```
================================================================================
ENHANCED MONKEYSPORTS CATEGORY2 GOOGLE ADS MONITORING REPORT
================================================================================

TEST CONFIGURATION
  • Baseline Period: April 27, 2024 to July 26, 2024 (90 days)
  • Test Period: July 27, 2024 to October 27, 2024 (92 days)
  • Seasonality Adjustment: Enabled
  • Lifecycle Adjustment: Enabled

BASIC PERFORMANCE METRICS
=========================

Control Group:
  • Cost: $6,199 → $16,624 (+168%)
  • Conversions: 201 → 462 (+130%)
  • ROAS: 2.32x → 1.91x (-17.87%)

Test Group:
  • Cost: $20,990 → $44,281 (+111%)
  • Conversions: 727 → 1,267 (+74%)
  • ROAS: 2.42x → 1.95x (-19.49%)

COMPETITION ANALYSIS
====================

Control Group:
  • Impression Share: 35% (Low - missing opportunities)
  • Rank Lost Impression Share: 15% (Bids may be too low)
  • Budget Lost Impression Share: 8% (Slight budget constraint)
  • Average CPC: $3.08 → $2.79 (-9.4%)
  • CTR: 0.36% → 0.39% (+8.3%)

Test Group:
  • Impression Share: 65% (Good coverage)
  • Rank Lost Impression Share: 20% (Consider higher bids)
  • Budget Lost Impression Share: 5% (Well funded)
  • Average CPC: $2.52 → $2.95 (+17.1%)
  • CTR: 0.30% → 0.29% (-3.3%)

SEASONALITY ADJUSTMENTS
=======================

Period Characteristics:
  • Baseline (Apr-Jul): Hockey off-season → Seasonality Index: 0.75x
  • Test (Jul-Oct): Hockey start of season → Seasonality Index: 1.25x

Unadjusted Test Impact: +74% conversions
Seasonality-Adjusted Impact: +74% / 1.25 * 0.75 = +44% conversions

PRODUCT LIFECYCLE ADJUSTMENTS
==============================

Control Group Expected Conversion Rate: 2.5x/year (based on 6-month lifecycle)
Test Group Expected Conversion Rate: 5.0x/year (based on 3-month lifecycle)

Lifecycle-Adjusted Baseline Conversion Rates:
  Control: 201 conversions (expected: 185) → +9% above expected
  Test: 727 conversions (expected: 800) → -9% below expected

Lifecycle-Adjusted Test Period Conversion Rates:
  Control: 462 conversions (expected: 425) → +9% above expected
  Test: 1,267 conversions (expected: 1,400) → -9% below expected

FULLY ADJUSTED RESULTS (Seasonality + Lifecycle)
=================================================

Control Group:
  • Unadjusted: +130% conversions
  • Seasonality-Adjusted: +103% conversions
  • Lifecycle-Adjusted: +103% conversions
  • Fully-Adjusted: +98% conversions

Test Group:
  • Unadjusted: +74% conversions
  • Seasonality-Adjusted: +44% conversions
  • Lifecycle-Adjusted: +72% conversions
  • Fully-Adjusted: +38% conversions

Interpretation:
  After accounting for seasonality and product lifecycle differences,
  Test group still shows +38% improvement in conversions while
  Control shows +98%. This suggests Test group underperformed
  relative to its lifecycle advantages.

RECOMMENDATIONS
===============

1. **Competition**: Increase Control group bids to capture more impressions (currently 35% share)
2. **Seasonality**: Results are real, not just seasonal effects
3. **Lifecycle**: Test group should have natural advantage but underperforming expectations
4. **ROAS**: Both groups declining - investigate campaign efficiency
5. **Next Steps**: Analyze individual campaigns within Test group to find winners

================================================================================
```

---

## 8. Next Steps

1. ✅ Update Google Ads API query with new metrics
2. ✅ Update data parsing to handle new fields
3. ✅ Add competition analysis section to report
4. ⏳ Implement seasonality detection
5. ⏳ Implement product lifecycle analysis
6. ⏳ Test with MonkeySports data
7. ⏳ Roll out to other clients

---

## 9. Files to Update

### Primary Script
- `03_MONKEYSPORTS_CATEGORY2_MONITORING_GOOGLEADS_REAL.py`

### Supporting Functions (New Files)
- `seasonality_utils.py` - Seasonality detection functions
- `lifecycle_utils.py` - Product lifecycle analysis functions
- `competition_analysis.py` - Auction competition analysis

### Test Files
- `test_seasonality.py` - Test seasonality detection
- `test_lifecycle.py` - Test product lifecycle analysis




































