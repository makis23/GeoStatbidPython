# GSC Data Requirements for Grovemade Mobile Incrementality Analysis

## THE QUESTION
**Are mobile branded shopping ads incremental or cannibalizing organic traffic?**

---

## SPECIFIC GSC DATA NEEDED

### **1. PRIMARY DATA: Mobile Branded + Product Queries**

#### **Filters Required:**
- **Device:** `mobile` (only)
- **Query:** Branded + product queries (e.g., "grovemade desk shelf", "grovemade desk pad")
- **NOT:** Just "grovemade" alone (that's navigational, not product search)

#### **Metrics Needed:**
- **Clicks** (daily/weekly)
- **Impressions** (daily/weekly)
- **CTR** (click-through rate)
- **Position** (average position in organic results)
- **Date** (time series)

#### **Time Period:**
- **Baseline:** Last 16 months (before mobile shopping ads)
- **Test Period:** During mobile shopping ads (to be collected)
- **Comparison:** Before vs. After

#### **Why This Data:**
- Shows organic performance for queries that trigger shopping carousel
- If organic clicks **drop** after ads → cannibalization
- If organic clicks **stay same** after ads → incremental

---

### **2. SECONDARY DATA: Mobile Branded Queries (All)**

#### **Filters Required:**
- **Device:** `mobile` (only)
- **Query:** All queries containing "grovemade" (broader view)

#### **Metrics Needed:**
- **Clicks** (daily/weekly)
- **Impressions** (daily/weekly)
- **CTR**
- **Position**

#### **Why This Data:**
- Provides context on overall mobile branded search performance
- Helps identify if drop is specific to product queries or broader trend

---

### **3. TERTIARY DATA: Query + Device + Date Combination**

#### **Filters Required:**
- **Dimensions:** `['query', 'device', 'date']`
- **Device Filter:** `mobile` only
- **Query Filter:** Branded + product queries

#### **Metrics Needed:**
- **Clicks** per query per day
- **Impressions** per query per day
- **CTR** per query per day
- **Position** per query per day

#### **Why This Data:**
- Allows query-level analysis
- Can identify which specific queries are most affected
- Enables granular before/after comparison per query

---

## DATA STRUCTURE NEEDED

### **Time Series Format:**
```
Date | Device | Query | Clicks | Impressions | CTR | Position
-----|--------|-------|--------|-------------|-----|----------
2024-01-01 | mobile | grovemade desk shelf | 150 | 5000 | 0.03 | 1.5
2024-01-02 | mobile | grovemade desk shelf | 145 | 5100 | 0.028 | 1.6
...
```

### **Aggregated Format (for summary):**
```
Period | Device | Query_Type | Total_Clicks | Total_Impressions | Avg_CTR | Avg_Position
-------|--------|------------|--------------|-------------------|--------|-------------
Before | mobile | branded+product | 5000 | 200000 | 0.025 | 2.1
During | mobile | branded+product | 4500 | 200000 | 0.0225 | 2.0
```

---

## SPECIFIC QUERIES TO FILTER

### **Branded + Product Queries (Shopping Carousel Triggers):**
- "grovemade desk shelf"
- "grovemade desk pad"
- "grovemade monitor stand"
- "grovemade desk mat"
- "grovemade keyboard tray"
- "grovemade" + [product name]

### **NOT Included:**
- Just "grovemade" (navigational)
- Non-branded queries
- Desktop queries

---

## ANALYSIS APPROACH

### **Step 1: Baseline Analysis (Before Ads)**
1. Filter GSC data: Mobile + Branded + Product queries
2. Calculate average daily/weekly:
   - Clicks
   - Impressions
   - CTR
   - Position
3. Identify trends and seasonality
4. Establish baseline metrics

### **Step 2: Test Period Analysis (During Ads)**
1. Same filters: Mobile + Branded + Product queries
2. Calculate same metrics during test period
3. Compare to baseline

### **Step 3: Incrementality Detection**
1. **If organic clicks DROP significantly:**
   - Calculate drop percentage
   - Statistical significance test
   - **Conclusion:** Likely cannibalization

2. **If organic clicks STAY SAME:**
   - Compare to Google Ads clicks
   - Calculate incremental conversions
   - **Conclusion:** Likely incremental

### **Step 4: Cross-Reference with Google Ads Data**
1. Match time periods
2. Compare:
   - GSC organic clicks (mobile, branded+product)
   - Google Ads clicks (mobile shopping campaign)
   - Total conversions (organic + paid)
3. Calculate incremental lift

---

## CURRENT GSC DATA AVAILABLE

From the EDA report, we have:
- ✅ **Top Queries** (100 rows) - but not filtered by device
- ✅ **Query + Page** (100 rows) - but not filtered by device
- ✅ **Daily Performance** (100 rows) - but not filtered by device
- ✅ **By Device** (3 rows) - shows device breakdown but not query-specific
- ✅ **Queries Over Time** (100 rows) - but only 1 query ("grovemade")

### **What's Missing:**
- ❌ **Query + Device + Date** combination (needed for incrementality analysis)
- ❌ **Mobile-only filtered queries** (branded + product)
- ❌ **Time series for specific queries** (not just top 100)

---

## RECOMMENDED GSC DATA FETCH

### **New Query Needed:**
```python
dimensions = ['query', 'device', 'date']
filters = {
    'device': 'mobile',
    'query': ['grovemade desk shelf', 'grovemade desk pad', ...]  # Branded + product queries
}
date_range = 'last_16_months'  # Baseline period
```

### **Metrics:**
- clicks
- impressions
- ctr
- position

### **Output Format:**
- Daily granularity (for time series analysis)
- Query-level detail (to identify which queries are affected)
- Mobile-only (as per manager's requirement)

---

## SUMMARY

### **To Answer the Incrementality Question, You Need:**

1. **Primary:** Mobile + Branded + Product queries time series (clicks, impressions, CTR, position)
2. **Baseline Period:** Last 16 months (before ads)
3. **Test Period:** During mobile shopping ads (to be collected)
4. **Comparison:** Before vs. After organic performance

### **Key Metrics:**
- **Clicks:** If drops → cannibalization, if stays same → incremental
- **Impressions:** Context for click changes
- **CTR:** Efficiency indicator
- **Position:** Organic ranking stability

### **Next Steps:**
1. Modify GSC export script to fetch: Query + Device + Date (mobile, branded+product queries)
2. Create time series analysis script
3. Wait for mobile shopping campaign to launch
4. Compare baseline vs. test period





