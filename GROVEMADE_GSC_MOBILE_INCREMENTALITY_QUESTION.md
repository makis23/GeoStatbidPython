# Grovemade GSC Mobile Incrementality Question

**Manager:** Shilo Jones  
**Analyst:** Efthymios Kasvikis  
**Date:** 2025-12-16

---

## THE PROBLEM

### Current Situation:
1. **Mobile SERP Issue:**
   - When users search for **"grovemade desk shelf"** (or similar branded + product queries) on **mobile**
   - Google shows **shopping carousel/tile results** at the top
   - **Grovemade is NOT currently advertising** in mobile shopping for these queries
   - **Competitors are showing up** in the shopping carousel (Fenge, Okiwood, Hexcall, etc.)
   - On mobile, **sponsored ads take up most SERP real estate**
   - Users might **accidentally click competitors** thinking they're clicking Grovemade

2. **Navigational Query Behavior:**
   - "grovemade" alone = navigational query → users still find Grovemade organically
   - "grovemade desk shelf" = Google interprets as product search → shows shopping tiles
   - **Grovemade appears in organic results** but competitors dominate shopping carousel

---

## THE KEY QUESTION

### **Is mobile branded shopping advertising INCREMENTAL or CANNIBALIZING?**

**Two Scenarios:**

#### Scenario A: NOT Incremental (Cannibalization)
- Users would have found Grovemade anyway (navigational intent)
- They scroll down past shopping ads and click organic
- If Grovemade starts advertising → they click the ad instead of organic
- **Result:** Paying for clicks they would have gotten free
- **Evidence:** Organic mobile clicks would **drop significantly** after starting ads

#### Scenario B: Incremental (New Customers)
- Users are clicking competitors in shopping carousel
- Grovemade is losing customers to competitors
- If Grovemade starts advertising → captures customers who would have gone to competitors
- **Result:** Truly incremental sales
- **Evidence:** Organic mobile clicks would **stay relatively the same** after starting ads

---

## THE TEST DESIGN

### **Time Series Test:**

1. **Baseline Period (Before Ads):**
   - Monitor GSC data for mobile branded queries
   - Track: clicks, impressions, CTR, position
   - Establish baseline organic performance

2. **Test Period (During Ads):**
   - Run mobile branded shopping campaign
   - Continue monitoring GSC data
   - Track Google Ads data: spend, clicks, conversions, conversion value

3. **Analysis:**
   - **If organic clicks DROP significantly** → Likely cannibalization (not incremental)
   - **If organic clicks STAY SAME** → Likely incremental (capturing new customers)

---

## DATA REQUIREMENTS

### **1. GSC Data (Search Console):**
- **Filter by Device:** Mobile only
- **Filter by Query:** Branded queries like:
  - "grovemade desk shelf"
  - "grovemade desk pad"
  - "grovemade" + product name
  - NOT just "grovemade" alone (that's navigational)
- **Metrics Needed:**
  - Clicks
  - Impressions
  - CTR
  - Average Position
  - Time series (daily/weekly)

### **2. Google Ads Data:**
- **Campaign:** Mobile branded shopping campaign
- **Metrics Needed:**
  - Cost
  - Clicks
  - Conversions
  - Conversion Value
  - Time series (daily/weekly)

### **3. GMC Data (Google Merchant Center):**
- **Filter by Device:** Mobile
- **Metrics:** Product performance on mobile

### **4. GA4 Data (Google Analytics 4):**
- **Filter by Device:** Mobile
- **Source:** Organic vs. Paid
- **Metrics:** Conversions, Revenue

---

## WHAT THE MANAGER WANTS

### **Primary Question:**
> "If we advertise on mobile, if we do a mobile shopping only, are we actually getting incremental sales? Are we getting incremental sales? Or are we just cannibalizing organic traffic?"

### **Specific Requirements:**

1. **Filter GSC Data:**
   - Device: Mobile
   - Query: Branded + product queries (not just "grovemade")
   - Time series analysis

2. **Model/Test Design:**
   - Determine if mobile branded shopping ads are incremental
   - Compare organic performance before/after ads
   - Calculate incremental conversions and revenue

3. **Sample Size Calculation:**
   - How many conversions needed for statistical significance?
   - What test duration is needed?

4. **Data Access:**
   - Need access to GSC API (Search Console)
   - Need access to Google Ads API
   - Need access to GMC API
   - Need access to GA4 API
   - Manager will connect with Ruben to grant access

---

## KEY INSIGHTS FROM DIALOGUE

### **Manager's Theory:**
- Users searching "grovemade desk shelf" are **NOT looking for competitors**
- They're still **scrolling down and clicking Grovemade organic**
- BUT on mobile, **competitors dominate the shopping carousel**
- Question: Are we losing customers to competitors, or would they find us anyway?

### **Test Hypothesis:**
- **If organic mobile clicks drop** after starting ads → **Cannibalization** (not incremental)
- **If organic mobile clicks stay same** after starting ads → **Incremental** (capturing new customers)

### **Current GSC Observation:**
- Manager checked GSC for mobile "grovemade" queries
- Average position: ~20 (seems wrong, might be calculation issue)
- First organic position: Grovemade (as expected)
- Need to filter for **branded + product queries** specifically

---

## NEXT STEPS

### **For Analyst (Efthymios):**

1. **Wait for API Access:**
   - Manager will connect with Ruben
   - Get access to GSC, Google Ads, GMC, GA4 APIs

2. **Prepare Analysis Framework:**
   - Design time series test
   - Create model to detect incrementality vs. cannibalization
   - Calculate required sample size

3. **Filter GSC Data:**
   - Device: Mobile
   - Query: Branded + product queries (e.g., "grovemade desk shelf")
   - Time period: Last 16 months (baseline)

4. **Monitor After Campaign Launch:**
   - Track GSC organic performance
   - Track Google Ads performance
   - Compare before/after

### **For Manager (Shilo):**
- Connect with Ruben to grant API access
- Provide campaign ID when mobile shopping campaign launches
- Add comments to thread to keep everything in one place

---

## SUMMARY

**The Core Question:**
> Are mobile branded shopping ads for Grovemade **incremental** (capturing new customers from competitors) or **cannibalizing** (paying for clicks that would have been organic)?

**The Test:**
> Monitor GSC organic mobile clicks for branded + product queries before and after launching mobile shopping ads. If clicks drop → cannibalization. If clicks stay same → incremental.

**The Data Needed:**
> GSC (mobile, branded queries), Google Ads (campaign performance), GMC (mobile product data), GA4 (organic vs. paid conversions)





