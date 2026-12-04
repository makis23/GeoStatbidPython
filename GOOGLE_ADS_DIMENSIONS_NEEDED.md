# GOOGLE ADS DIMENSIONS NEEDED - BASED ON MANAGER DIALOGUE

## THE TEST DESIGN

**Manager's Approach:**
- Shut off ads for half the zip codes (Test Group)
- Keep ads running for other half (Control Group)
- Compare Shopify sales between Test and Control groups

## KEY REQUIREMENT FROM DIALOGUE

**Manager said:**
> "So this is the Google Ads data, and then we would compare it against Shopify data. So then Shopify, so the only variable that will have changed is that half the zip codes won't receive any ads. And then we can then look and see, did that advertising have an incremental effect on the zip codes coming from Shopify?"

**Manager also mentioned:**
> "Like, yeah, we should have it because it's like it's right here. So it looks like in this interface is called postal code match."

## DIMENSIONS NEEDED FROM GOOGLE ADS

### **1. POSTAL CODE (ZIP CODE) - CRITICAL**
- **Why:** Need to match Google Ads performance with Shopify postal codes
- **Manager's term:** "postal code match" (as seen in Google Ads interface)
- **Usage:** 
  - Identify which postal codes received ads
  - Match with Shopify postal codes
  - Split into Test/Control groups

### **2. DATE - CRITICAL**
- **Why:** Match time periods between Google Ads and Shopify
- **Period:** 2024-12-01 to 2025-11-30 (1 year)
- **Usage:** Daily comparison of performance

### **3. CAMPAIGN (Optional but useful)**
- **Why:** Understand which campaigns are running
- **Usage:** May need to exclude certain campaign types

### **4. METRICS NEEDED:**
- **Clicks:** Measure ad engagement
- **Cost:** Measure investment
- **Conversions:** Measure effectiveness
- **Conversion Value:** Measure revenue impact

## THE COMPARISON LOGIC

**What we need to do:**
1. **Google Ads Data:** Which postal codes received ads and how much did they spend/convert?
2. **Shopify Data:** Which postal codes had sales and how much?
3. **Match:** Compare postal codes that received ads vs those that didn't
4. **Test Design:** Split postal codes into Test (no ads) and Control (with ads)
5. **Analysis:** Compare Shopify sales between Test and Control

## CURRENT SITUATION

**Problem:** Google Ads API doesn't seem to have postal code dimension directly accessible

**Manager's observation:** In Google Ads UI, there's "postal code match" dimension

**Solution Options:**
1. **Manual Export:** Export from Google Ads UI with postal code dimension
2. **Location Targeting Data:** Use location targeting settings to identify which postal codes are targeted
3. **Alternative Dimension:** Find equivalent dimension in API (e.g., user_location, geographic_view)

## WHAT THE MANAGER WANTS TO SEE

**For the 10 AM meeting, manager wants:**
1. **Test Design:** How test/control groups are designed
2. **Postal Code Split:** Which postal codes go to which group
3. **Test Duration:** How long the test should run
4. **Methodology:** How we'll determine incrementality

**Key Insight:** The test design can be done with **Shopify postal codes only** - we don't necessarily need Google Ads postal code data to DESIGN the test. We need it to:
- Verify which postal codes actually received ads
- Measure ad performance by postal code during test
- But the test design itself can be based on Shopify data

## SUMMARY

**Minimum Required:**
- ✅ **Postal Code** (to match with Shopify)
- ✅ **Date** (to match time periods)
- ✅ **Cost, Clicks, Conversions, Conversion Value** (to measure performance)

**Current Status:**
- ❌ Postal code dimension not accessible via API (need manual export or alternative)
- ✅ Date, Campaign, Metrics are available
- ✅ Shopify has postal codes

**Workaround:**
- Design test using Shopify postal codes
- Use Google Ads location targeting to exclude Test Group postal codes
- Compare Shopify sales between groups (no need for Google Ads postal code data for the comparison itself)





