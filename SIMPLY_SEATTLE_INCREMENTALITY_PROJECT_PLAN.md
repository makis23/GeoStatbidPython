# SIMPLY SEATTLE - INCREMENTALITY TEST PROJECT PLAN

## THE MAIN QUESTION

**Client's Concern:**
"Ad spend is significantly up while total gross sales are flat and organic is down while paid ad revenue is up. These trends have raised questions for us around incrementality and how channels are interacting."

**Manager's Question:**
"Is the paid channel actually cannibalistic? Taking away organic revenue? The typical place this happens is on branded search."

**Core Question:**
**Are Google Ads INCREMENTAL or CANNIBALIZING organic revenue for Simply Seattle?**

---

## TEST DESIGN

### **Geographic Split Test (Postal Code Based)**

**Test Group:**
- Half of zip codes → **NO ADS** (ads shut off)
- Measure: Shopify sales in these zip codes

**Control Group:**
- Other half of zip codes → **ADS RUNNING** (normal)
- Measure: Shopify sales in these zip codes

**Comparison:**
- Compare Shopify sales between test (no ads) vs control (with ads)
- If sales drop significantly in test group → Ads are INCREMENTAL
- If sales stay same in test group → Ads are CANNIBALIZING

**Key Insight:**
- Only variable changed: Half zip codes won't receive ads
- All other factors constant (seasonality, trends, etc.)
- Clean A/B test design

---

## DATA REQUIREMENTS

### **1. SHOPIFY DATA** ✅ (Available)
- **File Location:** `C:\Users\User\Documents\GeoStatbidPython\Shopify Simply Seattle Net sales by shipping postal code - 2024-12-01 - 2025-11-30`
- **Columns:**
  - Shipping postal code
  - Day (date)
  - Net sales
  - Orders
- **Time Period:** 2024-12-01 to 2025-11-30 (1 year)
- **Granularity:** Daily
- **Purpose:** Measure actual sales by zip code

### **2. GOOGLE ADS DATA** (Need to Fetch)
- **Dimensions Needed:**
  - Postal code (zip code)
  - Date (daily)
  - Campaign (optional - for analysis)
- **Metrics Needed:**
  - Clicks
  - Impressions
  - Cost
  - Conversions
  - Conversion Value
  - CTR
  - Avg CPC
- **Time Period:** 2024-12-01 to 2025-11-30 (match Shopify)
- **Granularity:** Daily
- **Purpose:** 
  - Identify which zip codes received ads
  - Measure ad performance by zip code
  - Split zip codes into test/control groups

---

## GEOGRAPHIC SCOPE

**Decision:** Use ALL zip codes (not just Washington)

**Reasoning:**
- Washington has majority of conversion value (important region)
- But test should include all zip codes for better statistical power
- Can analyze Washington separately if needed

---

## METHODOLOGY

### **Step 1: Analyze Google Ads Data**
1. Fetch Google Ads data by postal code for the period
2. Identify all zip codes that received ads
3. Calculate ad performance metrics by zip code:
   - Total clicks
   - Total cost
   - Total conversions
   - Total conversion value
   - Average daily performance

### **Step 2: Analyze Shopify Data**
1. Load Shopify data
2. Calculate sales metrics by zip code:
   - Total net sales
   - Total orders
   - Average daily sales
   - Sales trends over time

### **Step 3: Design Test/Control Groups**
1. **Option A: Random Split**
   - Randomly assign zip codes to test/control (50/50)
   - Ensure balanced distribution of:
     - Sales volume
     - Geographic distribution
     - Ad performance

2. **Option B: Matched Pairs**
   - Match zip codes with similar characteristics:
     - Similar sales volume
     - Similar ad performance
     - Similar geographic region
   - Assign one to test, one to control

3. **Option C: Geographic Split**
   - Split by geographic regions (e.g., Washington vs other states)
   - Or split Washington into two groups

**Recommendation:** Start with Option A (Random Split) for simplicity, but ensure balance

### **Step 4: Baseline Analysis (Before Test)**
- Analyze historical performance:
  - Shopify sales by zip code (test vs control)
  - Google Ads performance by zip code
  - Ensure test and control groups are similar before test starts

### **Step 5: Test Design Report**
Create report showing:
1. Test/control group assignment
2. Balance check (sales, geography, ad performance)
3. Expected test duration
4. Sample size calculations
5. Statistical power analysis

---

## DELIVERABLES NEEDED

### **For Manager's 10 AM Meeting:**
1. **Test Design Document:**
   - How test/control groups are designed
   - How zip codes are split
   - Balance check results

2. **Test Duration Estimate:**
   - How long test should run
   - Sample size needed for statistical significance

3. **Methodology Explanation:**
   - How the test works
   - What we're measuring
   - How we'll determine incrementality

---

## GOOGLE ADS DATA FETCHING REQUIREMENTS

### **What We Need:**
1. **Postal Code Dimension:**
   - Google Ads has "postal code match" dimension
   - Need to fetch by postal code + date

2. **Time Period:**
   - 2024-12-01 to 2025-11-30 (1 year)
   - Daily granularity

3. **Metrics:**
   - Clicks
   - Impressions
   - Cost
   - Conversions
   - Conversion Value
   - CTR
   - Avg CPC

4. **Campaign Filter:**
   - All campaigns (or specific campaigns if needed)
   - May want to exclude certain campaign types

### **API Query Structure:**
```
SELECT
  segments.postal_code,
  segments.date,
  campaign.name,
  metrics.clicks,
  metrics.impressions,
  metrics.cost_micros,
  metrics.conversions,
  metrics.conversions_value,
  metrics.ctr,
  metrics.average_cpc
FROM [appropriate_view]
WHERE segments.date >= '2024-12-01'
  AND segments.date <= '2025-11-30'
```

---

## NEXT STEPS

1. ✅ **Understand the question** (DONE)
2. ⏳ **Fetch Google Ads data by postal code** (NEXT)
3. ⏳ **Load and analyze Shopify data**
4. ⏳ **Design test/control groups**
5. ⏳ **Create test design report**
6. ⏳ **Get manager feedback**

---

## KEY INSIGHTS FROM DIALOGUE

1. **Urgency:** Manager has 10 AM meeting - need report ASAP
2. **Shopify Data:** Available now (manual export)
3. **Google Ads Data:** Need to fetch (Efthymios has access)
4. **Scope:** All zip codes (not just Washington)
5. **Granularity:** Daily (can aggregate to monthly if needed)
6. **Focus:** Impact on sales (that's what matters)

---

## QUESTIONS TO CLARIFY

1. **Which Google Ads view to use?**
   - Geographic performance view?
   - Campaign performance view with postal code dimension?
   - Need to check available dimensions

2. **Test duration:**
   - How long should test run?
   - Depends on sample size and statistical power

3. **Campaign inclusion:**
   - All campaigns?
   - Specific campaign types only?
   - Exclude branded campaigns?

4. **Balance criteria:**
   - What makes test/control groups "balanced"?
   - Sales volume? Geography? Ad performance?

---

## SCRIPT STRUCTURE

**New Script:** `simply_seattle_incrementality_test_design.py`

**Functions Needed:**
1. `fetch_google_ads_postal_code_data()` - Fetch Google Ads by postal code
2. `load_shopify_data()` - Load Shopify sales data
3. `analyze_zip_code_performance()` - Analyze both datasets
4. `design_test_control_groups()` - Split zip codes into test/control
5. `check_balance()` - Verify test/control groups are balanced
6. `calculate_test_duration()` - Estimate required test duration
7. `generate_test_design_report()` - Create report for manager

**Results Folder:** `results/Simply_Seattle/INCREMENTALITY_TEST/`





