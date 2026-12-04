# Where to Get Google Ads Data for Grovemade Incrementality Analysis

## THE QUESTION
You need Google Ads data to:
1. See how many clicks the mobile shopping campaign got
2. See conversions and revenue from the campaign
3. Compare with GSC organic data to determine incrementality

---

## WHERE TO GET GOOGLE ADS DATA

### **Option 1: Use Existing Script (Recommended)**

You already have Google Ads API access in your main script:
- **File:** `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`
- **Function:** `fetch_google_ads_shopping_performance()`
- **Access:** Already configured with credentials

### **Option 2: Google Ads API Directly**

You can use the same Google Ads API that your main script uses.

---

## WHAT DATA YOU NEED FROM GOOGLE ADS

### **For Incrementality Analysis, You Need:**

1. **Campaign Performance Data:**
   - Campaign Name (mobile branded shopping campaign)
   - Device: Mobile only
   - Date: Test period (when ads were running)
   - Metrics:
     - Clicks
     - Impressions
     - Cost
     - Conversions
     - Conversion Value (Revenue)

2. **Query-Level Data (if available):**
   - Product Title (to match with GSC queries)
   - Query (if available in shopping performance)
   - Same date range as test period

---

## HOW TO GET IT

### **Step 1: Get Campaign ID from Manager**

Ask your manager (Shilo) for:
- **Campaign ID** or **Campaign Name** for the mobile branded shopping campaign
- **Launch Date** (when ads started)

### **Step 2: Use Google Ads API**

You can modify your existing script or create a new one to fetch:

```python
# Query Google Ads API for mobile shopping campaign
query = f"""
SELECT
  campaign.name,
  segments.date,
  segments.device,
  segments.product_title,
  metrics.clicks,
  metrics.impressions,
  metrics.cost_micros,
  metrics.conversions,
  metrics.conversions_value
FROM shopping_performance_view
WHERE segments.date >= '{TEST_PERIOD_START}'
  AND segments.date <= '{TEST_PERIOD_END}'
  AND segments.device = 'MOBILE'
  AND campaign.name LIKE '%mobile%branded%shopping%'  -- Update with actual campaign name
ORDER BY segments.date
"""
```

### **Step 3: Match with GSC Data**

- **GSC Data:** Organic clicks for mobile branded + product queries
- **Google Ads Data:** Paid clicks for same queries/products
- **Compare:** Total (organic + paid) vs. baseline organic

---

## INTEGRATION APPROACH

### **Current Analysis (GSC Only):**
- Baseline: 30,600 organic clicks (mobile, branded + product queries)
- Test Period: New organic clicks after ads launch
- **If organic drops → Cannibalization**
- **If organic stays same → Incremental**

### **Enhanced Analysis (GSC + Google Ads):**
- Baseline: 30,600 organic clicks
- Test Period: 
  - Organic clicks (from GSC)
  - Paid clicks (from Google Ads)
  - Total = Organic + Paid
- **Compare Total vs Baseline:**
  - If Total > Baseline → Incremental (capturing new customers)
  - If Total ≈ Baseline → Cannibalization (paying for organic traffic)

---

## WHAT TO ASK YOUR MANAGER

1. **Campaign Information:**
   - "What's the exact campaign name for the mobile branded shopping campaign?"
   - "When did the campaign launch? (exact date)"
   - "What's the campaign ID?"

2. **Access:**
   - "Do I have access to Google Ads API for Grovemade?"
   - "What's the customer ID for Grovemade Google Ads account?"

---

## NEXT STEPS

1. **Ask manager for campaign details** (name, ID, launch date)
2. **Create Google Ads data fetch script** (similar to your existing GSC script)
3. **Integrate with incrementality analysis** (combine GSC + Google Ads data)
4. **Run analysis** to determine incrementality

---

## EXAMPLE: What the Combined Analysis Would Look Like

### **Baseline Period (Before Ads):**
- GSC Organic Clicks: 30,600
- Google Ads Clicks: 0 (no ads)
- **Total: 30,600**

### **Test Period (During Ads):**
- GSC Organic Clicks: 28,000 (dropped from 30,600)
- Google Ads Clicks: 5,000 (new paid clicks)
- **Total: 33,000**

### **Analysis:**
- Organic dropped by 2,600 clicks (8.7% drop)
- But total increased by 2,400 clicks (8% increase)
- **Conclusion:** Incremental! Ads captured 5,000 new customers, only 2,600 cannibalized organic
- **Net incremental:** 2,400 clicks (new customers from competitors)

---

## SUMMARY

**Where to get Google Ads data:**
1. ✅ Use your existing Google Ads API access (same as main script)
2. ✅ Get campaign name/ID from manager
3. ✅ Fetch mobile shopping campaign data for test period
4. ✅ Combine with GSC data for complete incrementality analysis

**The data you need:**
- Campaign: Mobile branded shopping
- Device: Mobile only
- Date: Test period (when ads were running)
- Metrics: Clicks, conversions, revenue





