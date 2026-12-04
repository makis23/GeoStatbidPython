# REVO CATEGORIZATION DIMENSIONS - RECOMMENDATIONS FOR A/B TEST SPLITS

## EXECUTIVE SUMMARY

Based on the analysis of 12 successful categorization dimensions, here are the recommendations for A/B test splits:

---

## ✅ **RECOMMENDED DIMENSIONS**

### 1. **itemCategory** ⭐ **BEST CHOICE** (Currently in use)
- **Categories:** 17
- **Revenue Distribution:** 
  - Sport: 41.88% ($2.4M)
  - Mens: 31.74% ($1.8M)
  - Womens: 11.08% ($640K)
  - Optical: 5.78% ($334K)
  - Others: 9.52%
- **Why Recommended:**
  - ✅ Already proven to work (currently in use)
  - ✅ Good category count (17) - manageable for splitting
  - ✅ Business-relevant (product categories)
  - ✅ Relatively balanced (top category is 41.88%, acceptable)
  - ✅ Stable categories (won't change frequently)
- **Split Strategy:** Can create Control/Test groups with 8-9 categories each

### 2. **firstUserDefaultChannelGroup** ⭐ **GOOD FOR CHANNEL TESTING**
- **Categories:** 14
- **Revenue Distribution:**
  - Direct: 26.49% ($1.5M)
  - Email: 17.64% ($1.0M)
  - Paid Social: 13.95% ($806K)
  - Organic Search: 11.16% ($645K)
  - Paid Search: 10.44% ($603K)
  - Others: 20.32%
- **Why Recommended:**
  - ✅ Good category count (14)
  - ✅ Well-balanced revenue (top category only 26.49%)
  - ✅ Useful for testing channel-specific strategies
  - ✅ Can test if different channels respond differently to bidding changes
- **Use Case:** Test if bidding changes affect different acquisition channels differently

### 3. **firstUserPrimaryChannelGroup** ⭐ **ALTERNATIVE TO DEFAULT**
- **Categories:** 14 (same as DefaultChannelGroup)
- **Revenue Distribution:** Identical to DefaultChannelGroup
- **Why Recommended:**
  - ✅ Same benefits as DefaultChannelGroup
  - ⚠️ **Note:** Very similar to DefaultChannelGroup - choose one, not both
- **Recommendation:** Use DefaultChannelGroup instead (more standard)

---

## ⚠️ **CONDITIONALLY USEFUL DIMENSIONS**

### 4. **itemBrand** - **NOT RECOMMENDED FOR SPLITTING**
- **Categories:** 7
- **Revenue Distribution:**
  - Revo Sunglasses: 99.41% ($5.7M)
  - Others: 0.59% ($34K)
- **Why NOT Recommended:**
  - ❌ Extremely imbalanced (99.41% in one category)
  - ❌ Cannot create meaningful Control/Test split
  - ❌ Other brands have minimal revenue
- **Use Case:** Only useful for brand-level reporting, not A/B testing

### 5. **deviceCategory** - **NOT RECOMMENDED FOR SPLITTING**
- **Categories:** 3
- **Revenue Distribution:**
  - Mobile: 53.07% ($3.1M)
  - Desktop: 43.96% ($2.5M)
  - Tablet: 2.97% ($171K)
- **Why NOT Recommended:**
  - ❌ Too few categories (only 3)
  - ❌ Tablet is too small (2.97%) to be meaningful
  - ❌ Would create 2-category split (Mobile vs Desktop), which is less robust
- **Use Case:** Useful for device-specific reporting, but not ideal for A/B test splits

### 6. **firstUserGoogleAdsCampaignType** - **NOT RECOMMENDED FOR SPLITTING**
- **Categories:** 3
- **Revenue Distribution:**
  - Search: 59.53% ($570K)
  - Performance Max: 40.33% ($386K)
  - Shopping: 0.14% ($1.4K)
- **Why NOT Recommended:**
  - ❌ Too few categories (only 3)
  - ❌ Shopping is negligible (0.14%)
  - ❌ Would create 2-category split (Search vs Performance Max)
- **Use Case:** Useful for campaign type analysis, but limited for A/B testing

### 7. **firstUserGoogleAdsAdNetworkType** - **NOT RECOMMENDED FOR SPLITTING**
- **Categories:** 2
- **Revenue Distribution:**
  - Google search: 59.67% ($572K)
  - Cross-network: 40.33% ($386K)
- **Why NOT Recommended:**
  - ❌ Only 2 categories (too few for robust splitting)
  - ❌ Imbalanced (60/40 split)
- **Use Case:** Too limited for meaningful A/B test splits

---

## ❌ **NOT RECOMMENDED DIMENSIONS**

### 8. **itemVariant** - **TOO GRANULAR**
- **Categories:** 639
- **Why NOT Recommended:**
  - ❌ Way too many categories (639)
  - ❌ Too granular (product variants like "Crystal/Blue Water / None / Serilium Plus")
  - ❌ Would require complex clustering/grouping
  - ❌ Top category only 5.86% - too fragmented
- **Use Case:** Useful for product-level analysis, but not for A/B test splits

### 9. **itemId** - **TOO GRANULAR**
- **Categories:** 247
- **Why NOT Recommended:**
  - ❌ Too many categories (247)
  - ❌ Product-level granularity (individual SKUs)
  - ❌ Top category only 9.58% - too fragmented
  - ❌ Would require complex grouping
- **Use Case:** Useful for product-level analysis, but not for A/B test splits

### 10. **brandingInterest** - **USER-BASED, NOT PRODUCT-BASED**
- **Categories:** 132
- **Why NOT Recommended:**
  - ❌ Too many categories (132)
  - ❌ User interest-based, not product-based
  - ❌ Less stable (user interests change)
  - ❌ Top category only 4.07% - too fragmented
- **Use Case:** Useful for audience analysis, but not for product-based A/B testing

### 11. **firstUserGoogleAdsAdGroupId** - **CAMPAIGN-SPECIFIC**
- **Categories:** 72
- **Why NOT Recommended:**
  - ❌ Too many categories (72)
  - ❌ Campaign-specific (changes with campaign structure)
  - ❌ Not stable (campaigns change frequently)
  - ❌ Top category (Performance Max) is 40.33%, but others are fragmented
- **Use Case:** Useful for campaign analysis, but not stable for A/B testing

### 12. **firstUserGoogleAdsAdGroupName** - **CAMPAIGN-SPECIFIC**
- **Categories:** 61
- **Why NOT Recommended:**
  - ❌ Too many categories (61)
  - ❌ Campaign-specific (changes with campaign structure)
  - ❌ Not stable (campaign names change)
  - ❌ Top category (Revo Sunglasses) is 61.35%, but others are fragmented
- **Use Case:** Useful for campaign analysis, but not stable for A/B testing

---

## 📊 **FINAL RECOMMENDATIONS**

### **PRIMARY RECOMMENDATION: itemCategory** ✅
- **Status:** Currently in use - **KEEP USING THIS**
- **Reason:** Best balance of category count, revenue distribution, and business relevance
- **Split:** 8 Control categories vs 9 Test categories (or similar balanced split)

### **SECONDARY RECOMMENDATION: firstUserDefaultChannelGroup** ✅
- **Status:** Good alternative for channel-based testing
- **Reason:** Well-balanced, useful for testing channel-specific strategies
- **Use Case:** Test if bidding changes affect different acquisition channels differently

### **ELIMINATE FROM CONSIDERATION:**
1. ❌ **itemVariant** - Too granular (639 categories)
2. ❌ **itemId** - Too granular (247 categories)
3. ❌ **brandingInterest** - Too many, user-based (132 categories)
4. ❌ **firstUserGoogleAdsAdGroupId/Name** - Campaign-specific, unstable (72/61 categories)
5. ❌ **itemBrand** - Too imbalanced (99.41% in one category)
6. ❌ **deviceCategory** - Too few categories (3)
7. ❌ **firstUserGoogleAdsCampaignType** - Too few categories (3)
8. ❌ **firstUserGoogleAdsAdNetworkType** - Too few categories (2)

---

## 🎯 **SUMMARY TABLE**

| Dimension | Categories | Top Category % | Recommendation | Reason |
|-----------|-----------|----------------|----------------|---------|
| **itemCategory** | 17 | 41.88% | ✅ **USE** | Best balance, business-relevant |
| **firstUserDefaultChannelGroup** | 14 | 26.49% | ✅ **USE** | Good for channel testing |
| **firstUserPrimaryChannelGroup** | 14 | 26.49% | ⚠️ **ALTERNATIVE** | Same as Default, choose one |
| itemBrand | 7 | 99.41% | ❌ **DON'T USE** | Too imbalanced |
| deviceCategory | 3 | 53.07% | ❌ **DON'T USE** | Too few categories |
| firstUserGoogleAdsCampaignType | 3 | 59.53% | ❌ **DON'T USE** | Too few categories |
| firstUserGoogleAdsAdNetworkType | 2 | 59.67% | ❌ **DON'T USE** | Too few categories |
| itemVariant | 639 | 5.86% | ❌ **DON'T USE** | Too granular |
| itemId | 247 | 9.58% | ❌ **DON'T USE** | Too granular |
| brandingInterest | 132 | 4.07% | ❌ **DON'T USE** | Too many, user-based |
| firstUserGoogleAdsAdGroupId | 72 | 40.33% | ❌ **DON'T USE** | Campaign-specific, unstable |
| firstUserGoogleAdsAdGroupName | 61 | 61.35% | ❌ **DON'T USE** | Campaign-specific, unstable |

---

## 💡 **KEY INSIGHTS**

1. **itemCategory is the clear winner** - Already in use and working well
2. **Channel-based testing is viable** - DefaultChannelGroup offers good balance
3. **Avoid granular dimensions** - itemVariant and itemId are too detailed
4. **Avoid campaign-specific dimensions** - They change too frequently
5. **Avoid user-based dimensions** - Less stable than product-based
6. **Avoid dimensions with too few categories** - Need at least 5-10 for robust splitting

---

## 🚀 **NEXT STEPS**

1. **Continue using itemCategory** - It's working well
2. **Consider testing firstUserDefaultChannelGroup** - For channel-specific strategies
3. **Monitor balance scores** - Ensure splits remain balanced over time
4. **Avoid switching to other dimensions** - Current approach is optimal























