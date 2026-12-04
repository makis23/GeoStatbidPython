# SIMPLY SEATTLE - MANAGER DIALOGUE SUMMARY

## THE MAIN QUESTION

**Client's Concern:**
- Ad spend significantly up
- Total gross sales are FLAT
- Organic is DOWN
- Paid ad revenue is UP
- Question: "Are channels interacting? Is paid cannibalizing organic?"

**Manager's Question:**
"Is the paid channel actually cannibalistic? Taking away organic revenue? The typical place this happens is on branded search."

**Core Question:**
**Are Google Ads INCREMENTAL or CANNIBALIZING organic revenue for Simply Seattle?**

---

## TEST DESIGN - GEOGRAPHIC SPLIT TEST

### **Methodology:**
- **Test Group:** Half of zip codes → NO ADS (ads shut off)
- **Control Group:** Other half of zip codes → ADS RUNNING (normal)
- **Comparison:** Shopify sales in test vs control groups
- **Key Variable:** Only thing changed = half zip codes won't receive ads

### **Logic:**
- If sales drop significantly in test group (no ads) → Ads are INCREMENTAL
- If sales stay same in test group (no ads) → Ads are CANNIBALIZING

---

## DATA SOURCES

### **1. SHOPIFY DATA** ✅ (Available)
- **File:** `Shopify Simply Seattle Net sales by shipping postal code - 2024-12-01 - 2025-11-30`
- **Columns:**
  - Shipping postal code
  - Day (date)
  - Net sales
  - Orders
- **Period:** 2024-12-01 to 2025-11-30 (1 year)
- **Granularity:** Daily
- **Purpose:** Measure actual sales by zip code

### **2. GOOGLE ADS DATA** (Need to Fetch)
- **Customer ID:** 2230355745 (from ALLCLIENTS.py)
- **Dimension Needed:** Postal code (zip code)
- **Period:** 2024-12-01 to 2025-11-30 (match Shopify)
- **Granularity:** Daily
- **Metrics Needed:**
  - Clicks
  - Impressions
  - Cost
  - Conversions
  - Conversion Value
  - CTR
  - Avg CPC
- **Purpose:** 
  - Identify which zip codes received ads
  - Measure ad performance by zip code
  - Design test/control groups

---

## GEOGRAPHIC SCOPE

**Decision:** ALL zip codes (not just Washington)

**Reasoning:**
- Washington has majority of conversion value (important region)
- But test should include all zip codes for better statistical power
- Can analyze Washington separately if needed

---

## DELIVERABLES FOR MANAGER'S 10 AM MEETING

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

## KEY POINTS FROM DIALOGUE

1. **Urgency:** Manager has 10 AM meeting - need report ASAP
2. **Shopify Data:** Available now (manual export, already provided)
3. **Google Ads Data:** Need to fetch by postal code
4. **Scope:** All zip codes (not just Washington)
5. **Granularity:** Daily (can aggregate to monthly if needed)
6. **Focus:** Impact on sales (that's what matters)
7. **Google Ads Interface:** Shows "postal code match" dimension

---

## NEXT STEPS

1. ✅ Understand the question (DONE)
2. ⏳ Fetch Google Ads data by postal code (NEXT)
3. ⏳ Load and analyze Shopify data
4. ⏳ Design test/control groups
5. ⏳ Create test design report
6. ⏳ Get manager feedback

---

## QUESTIONS TO ANSWER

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





