# INCREMENTALITY ANALYSIS METHODOLOGY - EXPLAINED

## THE CORE QUESTION

**"Are mobile branded shopping ads INCREMENTAL or do they CANNIBALIZE organic traffic?"**

---

## THE TWO PERIODS - WHY THEY'RE DIFFERENT

### **1. BASELINE PERIOD (Before Ads)**
- **Purpose**: Establish what organic performance looked like BEFORE ads launched
- **Duration**: Long period (16 months = 480 days)
- **Why Long?**: Need enough data to establish a reliable baseline
- **Data Source**: GSC only (organic search data)
- **Date Range Example**: 2024-08-23 to 2025-11-15 (ends 1 day before ads launch)

**What we measure:**
- Organic clicks per day
- Organic CTR
- Organic average position
- Organic impressions

**Key Point**: This is PURE ORGANIC performance - no paid ads running yet.

---

### **2. TEST PERIOD (During Ads)**
- **Purpose**: Measure performance DURING ads to compare with baseline
- **Duration**: Short period (30 days, or from ads launch to now)
- **Why Short?**: We want recent data when ads are actually running
- **Data Sources**: 
  - GSC (organic search data during ads)
  - Google Ads (paid ad data)
- **Date Range Example**: 2025-11-16 to 2025-12-16 (starts when ads launched)

**What we measure:**
- Organic clicks per day (during ads)
- Paid clicks per day (from Google Ads)
- Total clicks per day (organic + paid)
- Cost, conversions, revenue from ads

**Key Point**: This is ORGANIC + PAID performance - ads are running.

---

## THE COMPARISON - HOW WE DETERMINE INCREMENTALITY

### **Scenario 1: INCREMENTAL (Good)**
```
Baseline: 64 organic clicks/day
Test Period: 
  - Organic: 124 clicks/day (+93% vs baseline)
  - Paid: 125 clicks/day
  - Total: 249 clicks/day (+289% vs baseline)

Conclusion: INCREMENTAL
Reason: Total clicks increased significantly. Ads are bringing NEW customers.
```

### **Scenario 2: CANNIBALIZATION (Bad)**
```
Baseline: 64 organic clicks/day
Test Period:
  - Organic: 20 clicks/day (-69% vs baseline)
  - Paid: 100 clicks/day
  - Total: 120 clicks/day (+88% vs baseline)

Conclusion: CANNIBALIZATION
Reason: Organic dropped dramatically. Ads are REPLACING organic traffic, not adding to it.
```

### **Scenario 3: NEUTRAL**
```
Baseline: 64 organic clicks/day
Test Period:
  - Organic: 64 clicks/day (same as baseline)
  - Paid: 50 clicks/day
  - Total: 114 clicks/day (+78% vs baseline)

Conclusion: LIKELY INCREMENTAL
Reason: Organic stayed the same, paid added new clicks. Probably incremental.
```

---

## WHY DIFFERENT DATE RANGES?

### **Baseline: 16 Months (Long Period)**
- **Reason 1**: Need statistical significance
  - More data = more reliable average
  - Accounts for seasonality, trends, fluctuations
  
- **Reason 2**: Establish true baseline
  - One month might be an outlier
  - 16 months shows the "normal" organic performance

- **Reason 3**: Before ads launched
  - Must end BEFORE test period starts
  - No overlap = clean comparison

### **Test Period: 30 Days (Short Period)**
- **Reason 1**: Recent data
  - We want current performance
  - Ads may have just launched
  
- **Reason 2**: Manageable analysis
  - Too long = harder to see immediate impact
  - 30 days = good balance

- **Reason 3**: During ads
  - Must start AFTER ads launched
  - Must start AFTER baseline ends (no overlap)

---

## THE METHODOLOGY STEP-BY-STEP

### **Step 1: Establish Baseline (Before Ads)**
```
Time: 2024-08-23 to 2025-11-15 (16 months)
Data: GSC organic search data only
Calculate: Average organic clicks per day
Result: "Before ads, we got 64 organic clicks/day"
```

### **Step 2: Measure Test Period (During Ads)**
```
Time: 2025-11-16 to 2025-12-16 (30 days)
Data: 
  - GSC organic search data (during ads)
  - Google Ads paid data (during ads)
Calculate: 
  - Average organic clicks per day (during ads)
  - Average paid clicks per day
  - Average total clicks per day
Result: 
  - "During ads, we got 124 organic clicks/day"
  - "During ads, we got 125 paid clicks/day"
  - "During ads, we got 249 total clicks/day"
```

### **Step 3: Compare**
```
Organic Change: 124 - 64 = +60 clicks/day (+93.7%)
Total Change: 249 - 64 = +185 clicks/day (+289.5%)
```

### **Step 4: Determine Incrementality**
```
If organic drops >20%: CANNIBALIZATION
If organic stays same or increases: INCREMENTAL
If total increases significantly: INCREMENTAL
```

---

## CRITICAL RULES

### **Rule 1: NO OVERLAP**
- Baseline must end BEFORE test period starts
- Example: Baseline ends 2025-11-15, Test starts 2025-11-16
- **Why?** Can't compare if periods overlap - data would be mixed

### **Rule 2: SAME DATE LOGIC FOR BOTH DATA SOURCES**
- GSC test period: 2025-11-16 to 2025-12-16
- Google Ads test period: 2025-11-16 to 2025-12-16
- **Why?** Need to compare same time period

### **Rule 3: BASELINE = ORGANIC ONLY**
- Baseline uses GSC data only (no Google Ads)
- **Why?** Ads weren't running then - can't have paid data

### **Rule 4: TEST PERIOD = ORGANIC + PAID**
- Test period uses both GSC (organic) and Google Ads (paid)
- **Why?** Need to see both to determine if ads are incremental

---

## EXAMPLE WITH REAL NUMBERS

### **Your Current Results:**
```
BASELINE PERIOD (479 days):
  Organic Clicks: 30,600
  Daily Average: 63.9 clicks/day

TEST PERIOD (29 days):
  Organic Clicks: 3,588
  Daily Average: 123.7 clicks/day (+93.7% vs baseline)
  
  Paid Clicks: 3,627
  Daily Average: 125.1 clicks/day
  
  TOTAL: 7,215 clicks
  Daily Average: 248.8 clicks/day (+289.5% vs baseline)
```

### **Interpretation:**
1. **Organic increased** (+93.7%) = Good sign (not cannibalized)
2. **Total increased** (+289.5%) = Very good sign (ads are incremental)
3. **Conclusion**: INCREMENTAL - ads are bringing new customers

---

## SUMMARY

**Why different dates?**
- **Baseline**: Long period (16 months) BEFORE ads = reliable baseline
- **Test Period**: Short period (30 days) DURING ads = current performance

**Why no overlap?**
- Baseline ends 1 day before test starts
- Ensures clean comparison (before vs during)

**Why same dates for GSC and Google Ads?**
- Both use test period dates (2025-11-16 to 2025-12-16)
- Need to compare same time period

**The Methodology:**
1. Measure organic BEFORE ads (baseline)
2. Measure organic + paid DURING ads (test period)
3. Compare: Did total increase? Did organic drop?
4. Determine: Incremental or cannibalization?

---

## VISUAL TIMELINE

```
2024-08-23                                   2025-11-15    2025-11-16          2025-12-16
|──────────────────────────────────────────────|            |──────────────────|
         BASELINE PERIOD (16 months)                        TEST PERIOD (30 days)
         (Organic only - no ads)                            (Organic + Paid - ads running)
         GSC data only                                       GSC + Google Ads data
```

**Key**: Baseline ends 1 day before test starts (no overlap!)





