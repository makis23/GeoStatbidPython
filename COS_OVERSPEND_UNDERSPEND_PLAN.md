# COS-Based Overspend/Underspend Analysis - Implementation Plan

## Executive Summary

**The Problem:** We're not riding the COS target line closely enough, leading to:
- **Overspenders** (Actual COS > Target COS): Have to issue discounts/refunds
- **Underspenders** (Actual COS < Target COS): Left money on the table (should have bid more earlier)

**The Goal:** Maximize gross profit by:
1. Calculating ideal COS target mathematically (using margin data)
2. Identifying what creates the difference between actual COS and target COS
3. Quantifying the spread (money left on table vs discounted)
4. Determining specific actions to close the gap

---

## Step 1: Define Our Target

### Primary Objective
**Maximize gross profit** by ensuring actual COS rides the target COS line as closely as possible for each product/brand.

### Specific Targets
1. **Calculate ideal COS target** per product/brand using mathematical formula (not human intuition)
2. **Identify overspenders** (actual COS > target COS) - quantify excess spend/discounts
3. **Identify underspenders** (actual COS < target COS) - quantify money left on table
4. **Quantify total opportunity**: Sum of all money left on table + discounts given
5. **Recommend specific actions** to close gaps (bid changes, budget changes, pricing, etc.)

---

## Step 2: What We Need to Get There

### Required Outputs
1. **Ideal COS target per product/brand** (calculated mathematically)
2. **Overspender report**:
   - List of products/brands where actual COS > target COS
   - Excess spend amount
   - Discount/refund amount
   - Recommended spend reduction to reach target

3. **Underspender report**:
   - List of products/brands where actual COS < target COS
   - Money left on table (expected revenue - actual revenue)
   - Additional spend needed to reach target
   - Expected additional revenue at target COS

4. **Summary report**:
   - Total money left on table (underspenders)
   - Total discounts/refunds (overspenders)
   - Total opportunity value
   - Priority actions (biggest impact items first)

---

## Step 3: Required Data Variables

### A. Margin Data (From CSV files)
**File: `Daniel House Club Margin.csv`**
- ✅ **Brand** - Brand name
- ✅ **Margin %** - Net margin percentage per brand

**File: `Simply Seattle Margin.csv`**
- ✅ **Row Labels** - Product/Brand name
- ✅ **Sum of Gross Sales** - Total gross sales
- ✅ **Average of Net Marg** - Average net margin percentage

### B. Business Metrics (For COS Target Calculation)
**Required inputs for COS calculator formula:**
1. **Average Order Value (AOV)** - Per product/brand
   - Source: GA4 / GMC data
   - Status: ✅ Available (from existing scripts)

2. **Average Lifetime Revenue (LTV)** - Per product/brand
   - Source: Client data / estimates
   - Status: ⚠️ May need defaults or client input

3. **Cost of Goods Sold (COGS)** - Percentage
   - Source: Margin data (derived from margin %)
   - Calculation: `COGS% = 1 - Margin%`
   - Status: ✅ Available (can calculate from margin)

4. **Shipping Costs** - Percentage
   - Source: Client data / estimates
   - Status: ⚠️ May need defaults (e.g., 12% average)

5. **Credit Card/Processing Fees** - Percentage
   - Source: Client data / estimates
   - Status: ⚠️ May need defaults (e.g., 2.9% average)

6. **Other Transaction Fees** - Percentage
   - Source: Client data / estimates
   - Status: ⚠️ May need defaults (e.g., 0%)

### C. Actual Performance Data (From Invoice/Google Ads)
**Required for comparison:**
1. **Actual Spend** - Per product/brand
   - Source: Google Ads performance data
   - Status: ✅ Available (from existing scripts)

2. **Actual Revenue** - Per product/brand
   - Source: GA4 / Invoice data
   - Status: ✅ Available (from existing scripts)

3. **Actual COS** - Per product/brand
   - Calculation: `Actual COS = (Actual Spend / Actual Revenue) * 100`
   - Status: ✅ Can calculate from spend/revenue

4. **Current COS Target** - Per product/brand/campaign
   - Source: Invoice data / StatBid system
   - Status: ⚠️ Need to check if available in system or CSV

### D. Additional Variables (For Action Recommendations)
1. **Bid Changes** - Target ROAS changes over time
   - Source: Google Ads change history
   - Status: ⚠️ Need API access or manual data

2. **Budget Changes** - Budget adjustments over time
   - Source: Google Ads change history
   - Status: ⚠️ Need API access or manual data

3. **Ad Quality Score** - Per product/campaign
   - Source: Google Ads performance data
   - Status: ✅ Available (from existing scripts)

4. **Product Pricing** - Per product
   - Source: GMC / Client data
   - Status: ✅ Available (from existing scripts)

---

## Step 4: Methodology

### Phase 1: Data Collection & Preparation

#### 1.1 Load Margin Data
```python
# Load brand-level margin data
daniel_house_margins = load_csv("Daniel House Club Margin.csv")
simply_seattle_margins = load_csv("Simply Seattle Margin.csv")

# Standardize format: Brand, Margin%
```

#### 1.2 Load Performance Data
```python
# Load actual spend and revenue (from existing data pipeline)
actual_spend = load_from_google_ads()  # Per product/brand
actual_revenue = load_from_ga4()  # Per product/brand

# Calculate actual COS
actual_cos = (actual_spend / actual_revenue) * 100
```

#### 1.3 Load Business Metrics
```python
# Load AOV from GA4/GMC
aov_data = load_aov_per_brand()

# Load or estimate LTV
ltv_data = load_ltv_per_brand()  # Or use defaults

# Get or estimate fees
shipping_cost_pct = get_shipping_cost_pct()  # Default: 12%
processing_fees_pct = get_processing_fees_pct()  # Default: 2.9%
other_fees_pct = get_other_fees_pct()  # Default: 0%
```

### Phase 2: Calculate Ideal COS Target

#### 2.1 COS Target Formula (From COS Calculator)
```python
def calculate_ideal_cos_target(
    margin_pct,          # From margin CSV
    aov,                 # From GA4/GMC
    ltv,                 # From client or default
    shipping_pct,        # From client or default
    processing_pct,      # From client or default
    other_fees_pct,      # From client or default
    optimize_for_lifetime=True  # True for lifetime, False for initial
):
    # Step 1: Calculate COGS from margin
    # Margin% = (Revenue - COGS - Other Costs) / Revenue
    # For COS calculation: COGS% = 1 - Margin% (approximation)
    cogs_pct = (1 - margin_pct / 100)  # Margin is typically net margin after COGS
    
    # Step 2: Calculate total expenses as percentage
    total_expenses = cogs_pct + (shipping_pct / 100) + (processing_pct / 100) + (other_fees_pct / 100)
    
    # Step 3: Determine revenue basis (accounting for LTV if selected)
    if optimize_for_lifetime:
        revenue_basis = ltv / aov
    else:
        revenue_basis = 1.0
    
    # Step 4: Calculate target COS
    # Formula: ((1 - total_expenses) * revenue_basis) / 2
    # The /2 factor splits margin 50/50 between business and advertising
    target_cos = ((1 - total_expenses) * revenue_basis) / 2
    
    return target_cos * 100  # Return as percentage
```

#### 2.2 Apply Formula Per Brand/Product
```python
# For each brand in margin data
for brand, margin_pct in margin_data.items():
    aov = aov_data.get(brand, default_aov)
    ltv = ltv_data.get(brand, default_ltv)
    
    ideal_cos_target = calculate_ideal_cos_target(
        margin_pct=margin_pct,
        aov=aov,
        ltv=ltv,
        shipping_pct=12,  # Default or from config
        processing_pct=2.9,  # Default or from config
        other_fees_pct=0  # Default or from config
    )
```

### Phase 3: Compare Actual vs Target

#### 3.1 Identify Overspenders
```python
# Products/brands where actual COS > target COS
overspenders = products_df[products_df['actual_cos'] > products_df['target_cos']].copy()

# Calculate metrics
overspenders['excess_cos'] = overspenders['actual_cos'] - overspenders['target_cos']
overspenders['excess_cos_pct'] = (overspenders['excess_cos'] / overspenders['target_cos']) * 100
```

#### 3.2 Identify Underspenders
```python
# Products/brands where actual COS < target COS
underspenders = products_df[products_df['actual_cos'] < products_df['target_cos']].copy()

# Calculate metrics
underspenders['deficit_cos'] = underspenders['target_cos'] - underspenders['actual_cos']
underspenders['deficit_cos_pct'] = (underspenders['deficit_cos'] / underspenders['target_cos']) * 100
```

### Phase 4: Suggest Ideal COS Targets to Clients

**Important:** Ideal COS targets are MATHEMATICALLY CALCULATED, not set by humans. We suggest these optimal targets to clients based on their margin data.

**Output:**
- Per-brand ideal COS target (calculated from margin, fees, LTV)
- Comparison with actual COS
- Recommendations: "Use X% COS target for this brand" (not "Current target is X%")

### Phase 5: Quantify Money Left on Table / Discounts

#### 4.1 For Underspenders (Using Diminishing Returns Model)
```python
# Formula from Hypothetical COS Budget Calculator
# To reach target COS, spend needs to change by: (target_cos / actual_cos) ** 2
for idx, row in underspenders.iterrows():
    actual_cos = row['actual_cos'] / 100  # Convert to decimal
    target_cos = row['target_cos'] / 100
    current_spend = row['actual_spend']
    current_revenue = row['actual_revenue']
    
    # Calculate required spend to reach target COS
    required_spend = ((target_cos / actual_cos) ** 2) * current_spend
    
    # Calculate expected revenue at target COS
    expected_revenue = required_spend / target_cos
    
    # Calculate money left on table
    money_left_on_table = expected_revenue - current_revenue
    additional_spend_needed = required_spend - current_spend
    
    underspenders.loc[idx, 'required_spend'] = required_spend
    underspenders.loc[idx, 'expected_revenue'] = expected_revenue
    underspenders.loc[idx, 'money_left_on_table'] = money_left_on_table
    underspenders.loc[idx, 'additional_spend_needed'] = additional_spend_needed
```

#### 4.2 For Overspenders (Using Diminishing Returns Model)
```python
# Calculate spend at target COS (inverse calculation)
for idx, row in overspenders.iterrows():
    actual_cos = row['actual_cos'] / 100
    target_cos = row['target_cos'] / 100
    current_spend = row['actual_spend']
    current_revenue = row['actual_revenue']
    
    # Calculate spend at target COS
    spend_at_target = ((target_cos / actual_cos) ** 2) * current_spend
    
    # Calculate excess spend (over what should have been spent)
    excess_spend = current_spend - spend_at_target
    
    # Calculate expected revenue at target COS
    expected_revenue_at_target = spend_at_target / target_cos
    
    # Discount/refund amount (approximation based on excess spend)
    discount_amount = excess_spend  # Simplified - actual may vary
    
    overspenders.loc[idx, 'spend_at_target'] = spend_at_target
    overspenders.loc[idx, 'excess_spend'] = excess_spend
    overspenders.loc[idx, 'expected_revenue_at_target'] = expected_revenue_at_target
    overspenders.loc[idx, 'discount_amount'] = discount_amount
```

### Phase 5: Generate Actionable Reports

#### 5.1 Prioritize by Impact
```python
# Sort underspenders by money left on table (descending)
underspenders_prioritized = underspenders.sort_values('money_left_on_table', ascending=False)

# Sort overspenders by discount amount (descending)
overspenders_prioritized = overspenders.sort_values('discount_amount', ascending=False)
```

#### 5.2 Generate Recommendations
```python
# For each underspender, recommend:
# - Increase bid (target ROAS adjustment)
# - Increase budget
# - Expected outcome: Additional revenue at target COS

# For each overspender, recommend:
# - Decrease bid (target ROAS adjustment)
# - Decrease budget
# - Expected outcome: Reduce discount/refund amount
```

---

## Step 5: Implementation Steps

### Phase 1: Build Foundation (Week 1)
1. ✅ Create new script structure: `COS_OVERSEND_UNDERSPEND_ANALYZER.py`
2. ✅ Implement margin data loader (CSV)
3. ✅ Implement COS target calculator (using formula)
4. ✅ Test with sample data (Daniel House Club, Simply Seattle)

### Phase 2: Data Integration (Week 1-2)
1. ✅ Integrate with existing data pipeline (Google Ads, GA4)
2. ✅ Load actual spend/revenue data
3. ✅ Calculate actual COS per product/brand
4. ✅ Handle missing data gracefully (defaults, warnings)

### Phase 3: Analysis Logic (Week 2)
1. ✅ Implement overspender identification
2. ✅ Implement underspender identification
3. ✅ Implement diminishing returns calculations
4. ✅ Calculate money left on table / discounts

### Phase 4: Reporting (Week 2-3)
1. ✅ Generate overspender report
2. ✅ Generate underspender report
3. ✅ Generate summary report
4. ✅ Add actionable recommendations

### Phase 5: Validation & Refinement (Week 3)
1. ✅ Validate formulas with known data
2. ✅ Compare results with invoice data
3. ✅ Refine calculations based on feedback
4. ✅ Add configuration options (defaults, thresholds)

---

## Step 6: Key Decisions to Make

### 6.1 Data Granularity
- **Question**: Brand-level or product-level analysis?
- **Recommendation**: Start with brand-level (easier, margin data is brand-level), expand to product-level later

### 6.2 Missing Data Handling
- **AOV**: Use brand average or product-specific?
- **LTV**: Use client-provided or estimate/assume equals AOV?
- **Fees**: Use client-provided or defaults (12% shipping, 2.9% processing)?

### 6.3 COS Target Calculation
- **Question**: Use lifetime optimization or initial optimization?
- **Recommendation**: Make it configurable, default to lifetime if LTV > AOV

### 6.4 Diminishing Returns Model
- **Question**: Use squared relationship for all products or per product/brand?
- **Recommendation**: Start with squared relationship (as in calculator), validate with historical data

### 6.5 Reporting Format
- **Question**: Product-level breakdown or brand-level summary?
- **Recommendation**: Both - brand-level summary for overview, product-level for details

---

## Step 7: Success Metrics

### Quantitative Metrics
1. **Total money left on table** (underspenders) - in USD
2. **Total discounts/refunds** (overspenders) - in USD
3. **Total opportunity value** - sum of above
4. **Number of overspenders** identified
5. **Number of underspenders** identified

### Qualitative Metrics
1. **Actionability**: Are recommendations clear and implementable?
2. **Accuracy**: Do calculations match invoice data?
3. **Completeness**: Are all products/brands covered?

---

## Next Steps

1. **Review and approve this plan**
2. **Clarify data availability** (especially LTV, fees, COS targets)
3. **Set default values** for missing data
4. **Start Phase 1** implementation
5. **Check in early** to ensure we're on the right track
