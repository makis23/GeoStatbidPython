# Simply Seattle - Incrementality Test Analysis Plan

## Managerial Question

**Design a geographic split test to measure the incremental impact of advertising for Simply Seattle.**

The manager wants to understand if paid advertising (Google Ads) is driving additional sales or if it's just cannibalizing organic sales. This is done through a geographic A/B test where different regions are assigned to test and control groups.

## Analysis Plan

### 1. Data Sources
- **Shopify Data**: Sales/orders by postal code (already have file)
- **Google Ads Data**: Performance by **STATE** (postal codes not available via API)
  - We have location lookup table with state mappings
  - Campaign performance data available

### 2. Geographic Split Design
- **Split at STATE level** (since postal codes not available in Google Ads API)
- Split states into Test and Control groups
- Balance groups by:
  - Revenue (from Shopify)
  - Population (if available)
  - Geographic separation (avoid spillover)

### 3. Test Design
- **Test Group**: States where advertising continues/runs
- **Control Group**: States where advertising is paused/reduced
- Compare performance between groups to measure incrementality

### 4. Metrics to Compare
- Revenue (Shopify sales)
- Orders/Purchases
- Conversion rates
- ROI (if Google Ads cost data available)

### 5. Methodology
1. Load Shopify data by postal code
2. Aggregate Shopify data to state level (postal code → state mapping)
3. Load Google Ads performance data by state (using location lookup table)
4. Join Shopify state data with Google Ads state data
5. Design test/control split:
   - Calculate total revenue per state
   - Balance states into two groups (minimize revenue difference)
   - Ensure geographic separation
6. Generate test design report with:
   - Test/Control group assignments
   - Expected sample sizes
   - Statistical power analysis
   - Implementation recommendations

## Key Constraint

**Postal codes are NOT available in Google Ads API**, so we're using **states** instead. This means:
- Shopify postal code data needs to be aggregated to state level
- Test/control split will be at state level (larger geographic units)
- Less granular than postal code level, but still valid for incrementality testing

## Expected Output

1. **EDA Reports**: 
   - Shopify data by state
   - Google Ads data by state
   - Data quality assessment

2. **Test Design Report**:
   - Test/Control group assignments (by state)
   - Group balance metrics
   - Sample size calculations
   - Implementation timeline

3. **Data Files**:
   - Shopify data aggregated by state
   - Google Ads data by state
   - Joined dataset ready for analysis





