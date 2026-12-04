# ALL CLIENTS - FOLDERS 3 & 4 ANALYSIS

Generated: 2025-12-18

## EXECUTIVE SUMMARY

### Folder 3 (ML Analysis) - Key Findings:
- **Model Performance**: Mixed results across clients
  - Best: HockeyMonkey (R²=0.7106, CV R²=0.0929) - Good generalization
  - Worst: Chantelle US (R²=0.9019, CV R²=-1.4380) - Severe overfitting
  - Most clients: Low R² (0.01-0.30) with negative CV R² (overfitting)
- **Top Features**: Price, productTypes, brand, color consistently important
- **Data Quality**: Wide variation in conversion rates (0.5% to 84.4%)

### Folder 4 (ROI Analysis) - Key Findings:
- **Overall ROI**: Extremely high across all clients (300% to 20,000%+)
- **Product-Level Opportunities**:
  - Overspenders: Significant opportunities (hundreds to thousands of products)
  - Underspenders: Very limited (0-373 products worth investing)
- **Campaign-Level**: **CRITICAL ISSUE** - Almost ALL clients have 0 campaigns worth fixing/investing (even with 20% threshold relaxation)

---

## DETAILED ANALYSIS BY CLIENT

### 1. 123Inkjets.com
**Folder 3:**
- R² Conversions: 0.0114 (very low)
- R² Revenue: (not shown, likely similar)
- Top Feature: productTypes (40.7% importance)

**Folder 4:**
- Overall ROI: 1,211.14%
- Product Overspenders: 241 worth fixing ($5,919 savings, $1,776 investment)
- Product Underspenders: 6 worth investing ($3,187 revenue, $746 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 2. BaseballMonkey
**Folder 3:**
- R² Conversions: 0.1936 (moderate)
- CV R²: -0.0142 (slight overfitting)
- Top Features: productTypes (21.8%), price (17.7%), brand (17.0%)

**Folder 4:**
- Overall ROI: 1,688.15%
- Product Overspenders: 681 worth fixing ($14,781 savings, $4,434 investment)
- Product Underspenders: 79 worth investing ($18,968 revenue, $10,690 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 3. Chantelle US
**Folder 3:**
- R² Conversions: 0.9019 (very high - suspicious)
- CV R²: -1.4380 (SEVERE OVERFITTING)
- Top Feature: color (44.4% importance)
- **⚠️ WARNING: Model is overfitting badly**

**Folder 4:**
- Overall ROI: 1,448.29%
- Product Overspenders: 563 worth fixing ($21,081 savings, $6,324 investment)
- Product Underspenders: 8 worth investing ($1,514 revenue, $772 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 4. Daniel House Club
**Folder 3:**
- R² Conversions: 0.0139 (very low)
- CV R²: 0.0082 (positive - good!)
- Conversion Rate: 0.5% (very low)
- Top Feature: price (34.9% importance)

**Folder 4:**
- Overall ROI: 20,009.28% (extremely high)
- Product Overspenders: 14 worth fixing ($238 savings, $71 investment)
- Product Underspenders: 16 worth investing ($10,060 revenue, $6,866 investment)
- **Campaign Level: 1 campaign worth fixing ($217 savings)**

---

### 5. GoalieMonkey
**Folder 3:**
- R² Conversions: 0.3748 (good)
- CV R²: -0.1645 (overfitting)
- Top Features: productTypes (32.7%), price (16.7%), brand (16.7%)

**Folder 4:**
- Overall ROI: 1,188.81%
- Product Overspenders: 1,455 worth fixing ($42,342 savings, $12,703 investment)
- Product Underspenders: 37 worth investing ($7,160 revenue, $5,072 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 6. Grovemade
**Folder 3:**
- R² Conversions: 0.0340 (very low)
- CV R²: -6.4359 (SEVERE OVERFITTING)
- Conversion Rate: 84.4% (very high)
- Top Features: color (38.7%), productTypes (26.9%), price (20.3%)
- **⚠️ WARNING: Model is overfitting badly**

**Folder 4:**
- Overall ROI: 370.73% (lower than others)
- Product Overspenders: 14 worth fixing ($1,891 savings, $567 investment)
- Product Underspenders: 1 worth investing ($1.42 revenue - negligible)
- **Campaign Level: 2 campaigns worth fixing ($2,405 savings)**

---

### 7. HockeyMonkey
**Folder 3:**
- R² Conversions: 0.7106 (excellent)
- CV R²: 0.0929 (POSITIVE - good generalization!)
- Top Features: salePrice (30.7%), price (14.9%), ageGroup (14.4%)
- **✅ BEST MODEL PERFORMANCE**

**Folder 4:**
- Overall ROI: 985.55%
- Product Overspenders: 2,626 worth fixing ($88,244 savings, $26,473 investment)
- Product Underspenders: 41 worth investing ($6,318 revenue, $4,040 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 8. HockeyMonkey_CA
**Folder 3:**
- R² Conversions: 0.4769 (good)
- CV R²: 0.0614 (POSITIVE - good generalization!)
- Top Features: price (22.1%), salePrice (17.9%), productTypes (15.6%)

**Folder 4:**
- Overall ROI: 1,079.83%
- Product Overspenders: 1,958 worth fixing ($43,524 savings, $13,057 investment)
- Product Underspenders: 35 worth investing ($5,556 revenue, $2,905 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 9. LacrosseMonkey
**Folder 3:**
- R² Conversions: 0.3033 (moderate)
- CV R²: 0.0095 (POSITIVE - good!)
- Top Features: productTypes (24.1%), salePrice (19.9%), price (19.5%)

**Folder 4:**
- Overall ROI: 1,415.16%
- Product Overspenders: 407 worth fixing ($6,798 savings, $2,039 investment)
- Product Underspenders: 16 worth investing ($3,332 revenue, $2,071 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 10. LocalMonkey
**Folder 3:**
- No Folder 3 data shown

**Folder 4:**
- Overall ROI: 5,236.38% (extremely high)
- Product Overspenders: 62 worth fixing ($503 savings, $151 investment)
- Product Underspenders: 25 worth investing ($6,569 revenue, $4,300 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 11. Microscope.com
**Folder 3:**
- No Folder 3 data shown

**Folder 4:**
- Overall ROI: 12,865.19% (extremely high)
- Product Overspenders: 13 worth fixing ($7,592 savings, $2,278 investment)
- Product Underspenders: 0 worth investing
- **Campaign Level: 10 campaigns worth fixing ($4,074 savings)**

---

### 12. MojoMotoSport
**Folder 3:**
- R² Conversions: 0.1359 (low)
- CV R²: -0.3337 (overfitting)
- Conversion Rate: 5.9%
- Top Features: color (28.0%), price (21.4%), shippingLabel (13.4%)

**Folder 4:**
- Overall ROI: 3,575.42%
- Product Overspenders: 742 worth fixing ($11,378 savings, $3,413 investment)
- Product Underspenders: 99 worth investing ($19,191 revenue, $8,656 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 13. People's Choice Beef Jerky
**Folder 3:**
- R² Conversions: -0.4663 (NEGATIVE - model worse than baseline!)
- CV R²: -6.5667 (SEVERE OVERFITTING)
- **⚠️ CRITICAL: Model is performing WORSE than average**

**Folder 4:**
- Overall ROI: 1,703.00%
- Product Overspenders: 10 worth fixing ($174 savings, $52 investment)
- Product Underspenders: 1 worth investing ($25 revenue - negligible)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 14. QuickShipToner.com
**Folder 3:**
- R² Conversions: 0.0334 (very low)
- CV R²: -0.0209 (slight overfitting)
- Conversion Rate: 3.7%
- Top Features: shippingWeight (49.5%), price (35.0%), brand (10.0%)

**Folder 4:**
- Overall ROI: 2,062.06%
- Product Overspenders: 54 worth fixing ($861 savings, $258 investment)
- Product Underspenders: 42 worth investing ($4,871 revenue, $2,397 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 15. Revo
**Folder 3:**
- R² Conversions: 0.6699 (excellent)
- CV R²: -3.4968 (SEVERE OVERFITTING)
- Top Features: color (28.2%), productTypes (18.9%), gender (17.5%)
- **⚠️ WARNING: High R² but severe overfitting**

**Folder 4:**
- Overall ROI: 798.33%
- Product Overspenders: 8,653 worth fixing ($4,079,037 savings, $1,223,711 investment)
- Product Underspenders: 0 worth investing
- **Campaign Level: 0 campaigns worth fixing/investing**
- **💰 LARGEST OPPORTUNITY: $4M+ potential savings**

---

### 16. RoyalSwimmingPools.com
**Folder 3:**
- R² Conversions: 0.0764 (low)
- CV R²: -0.6367 (overfitting)
- Conversion Rate: 14.5%
- Top Features: price (30.0%), brand (27.8%), shippingWeight (17.4%)

**Folder 4:**
- Overall ROI: 7,479.30% (extremely high)
- Product Overspenders: 229 worth fixing ($21,699 savings, $6,510 investment)
- Product Underspenders: 7 worth investing ($1,164 revenue, $570 investment)
- **Campaign Level: 1 campaign worth fixing ($3,054 savings)**

---

### 17. ScaffoldMart
**Folder 3:**
- R² Conversions: 0.0714 (low)
- CV R²: -0.6049 (overfitting)
- Conversion Rate: 53.1%
- Top Features: shippingWeight (33.9%), productTypes (27.8%), price (25.2%)

**Folder 4:**
- Overall ROI: 679.54%
- Product Overspenders: 31 worth fixing ($2,512 savings, $754 investment)
- Product Underspenders: 0 worth investing
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 18. Simply Seattle
**Folder 3:**
- R² Conversions: 0.1180 (low)
- CV R²: -0.0294 (slight overfitting)
- Conversion Rate: 30.3%
- Top Features: productTypes (31.4%), price (24.7%), brand (12.9%)

**Folder 4:**
- Overall ROI: 1,206.76%
- Product Overspenders: 476 worth fixing ($5,174 savings, $1,552 investment)
- Product Underspenders: 122 worth investing ($16,207 revenue, $7,501 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 19. Skid Steer Solutions
**Folder 3:**
- R² Conversions: 0.2907 (moderate)
- CV R²: -0.3295 (overfitting)
- Conversion Rate: 51.1%
- Top Features: price (26.2%), shippingWeight (18.2%), brand (17.3%)

**Folder 4:**
- Overall ROI: 2,787.90%
- Product Overspenders: 376 worth fixing ($83,624 savings, $25,087 investment)
- Product Underspenders: 0 worth investing
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 20. TackleDirect
**Folder 3:**
- No Folder 3 data shown

**Folder 4:**
- Overall ROI: 2,910.77%
- Product Overspenders: 528 worth fixing ($7,654 savings, $2,296 investment)
- Product Underspenders: 373 worth investing ($46,084 revenue, $24,917 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**
- **💰 LARGEST UNDERSPENDER OPPORTUNITY: $46K+ additional revenue**

---

### 21. Taylor Toolworks
**Folder 3:**
- R² Conversions: 0.0358 (very low)
- CV R²: 0.0080 (POSITIVE - good!)
- Top Features: brand (20.5%), productTypes (20.0%), price (15.9%)

**Folder 4:**
- Overall ROI: 1,178.17%
- Product Overspenders: 578 worth fixing ($7,159 savings, $2,148 investment)
- Product Underspenders: 52 worth investing ($6,577 revenue, $3,541 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

### 22. orchardvalleysupply.com
**Folder 3:**
- R² Conversions: 0.1492 (moderate)
- CV R²: 0.0208 (POSITIVE - good!)
- Top Features: productTypes (26.4%), shippingWeight (22.2%), price (12.5%)

**Folder 4:**
- Overall ROI: 1,996.50%
- Product Overspenders: 119 worth fixing ($3,115 savings, $935 investment)
- Product Underspenders: 6 worth investing ($2,160 revenue, $773 investment)
- **Campaign Level: 0 campaigns worth fixing/investing**

---

## CRITICAL FINDINGS

### 1. CAMPAIGN-LEVEL ANALYSIS IS BROKEN
**Issue**: Almost ALL clients show 0 campaigns worth fixing/investing, even with 20% threshold relaxation.

**Clients with Campaign Opportunities:**
- Daniel House Club: 1 campaign worth fixing
- Grovemade: 2 campaigns worth fixing
- Microscope.com: 10 campaigns worth fixing
- RoyalSwimmingPools.com: 1 campaign worth fixing

**All Other Clients: 0 campaigns**

**Possible Causes:**
1. Campaign aggregation hides individual product opportunities
2. Thresholds still too strict even with 20% relaxation
3. Campaign-level data quality issues
4. Need for further threshold relaxation (30-40%?)

**Recommendation**: Investigate why campaign-level analysis is consistently empty. Consider:
- Further threshold relaxation (30-40% instead of 20%)
- Different aggregation methodology
- Campaign-level data validation

---

### 2. ML MODEL OVERFITTING
**Issue**: Many clients show negative CV R² (cross-validation), indicating overfitting.

**Clients with Overfitting:**
- Chantelle US: R²=0.9019, CV R²=-1.4380 (SEVERE)
- Grovemade: R²=0.0340, CV R²=-6.4359 (SEVERE)
- Revo: R²=0.6699, CV R²=-3.4968 (SEVERE)
- People's Choice Beef Jerky: R²=-0.4663, CV R²=-6.5667 (MODEL WORSE THAN BASELINE)

**Clients with Good Generalization:**
- HockeyMonkey: R²=0.7106, CV R²=0.0929 ✅
- HockeyMonkey_CA: R²=0.4769, CV R²=0.0614 ✅
- LacrosseMonkey: R²=0.3033, CV R²=0.0095 ✅
- Daniel House Club: R²=0.0139, CV R²=0.0082 ✅
- Taylor Toolworks: R²=0.0358, CV R²=0.0080 ✅
- orchardvalleysupply.com: R²=0.1492, CV R²=0.0208 ✅

**Recommendation**: 
- Review adaptive model parameters for clients with severe overfitting
- Consider more aggressive regularization for small datasets
- Investigate why some clients generalize well while others don't

---

### 3. PRODUCT-LEVEL OPPORTUNITIES
**Overspenders (Worth Fixing):**
- **Largest**: Revo ($4.08M potential savings, $1.22M investment)
- **Most Products**: Revo (8,653 products), HockeyMonkey (2,626 products)
- **Highest ROI of Fixing**: Consistently 233.33% across all clients

**Underspenders (Worth Investing):**
- **Largest**: TackleDirect ($46,084 additional revenue, $24,917 investment)
- **Most Products**: TackleDirect (373 products), Simply Seattle (122 products)
- **Very Limited**: Most clients have 0-100 products worth investing

**Pattern**: Overspenders are common and actionable. Underspenders are rare.

---

### 4. OVERALL ROI PATTERNS
**Extremely High ROI Clients (>5,000%):**
- Daniel House Club: 20,009%
- Microscope.com: 12,865%
- RoyalSwimmingPools.com: 7,479%
- LocalMonkey: 5,236%

**High ROI Clients (1,000-5,000%):**
- MojoMotoSport: 3,575%
- Skid Steer Solutions: 2,787%
- TackleDirect: 2,910%
- QuickShipToner.com: 2,062%
- orchardvalleysupply.com: 1,996%

**Moderate ROI Clients (300-1,000%):**
- Most other clients fall in this range
- Grovemade: 370.73% (lowest shown)

**Question**: Are these ROIs realistic, or indicative of data quality issues?

---

## RECOMMENDATIONS

### Immediate Actions:
1. **Fix Campaign-Level Analysis**: Investigate why 0 campaigns appear for most clients
2. **Address Overfitting**: Review model parameters for clients with negative CV R²
3. **Validate High ROIs**: Investigate if extremely high ROIs (>5,000%) are realistic

### Model Improvements:
1. **More Aggressive Regularization**: For clients with severe overfitting
2. **Feature Engineering**: Consider interaction terms for better predictions
3. **Ensemble Methods**: Combine multiple models for better generalization

### Analysis Improvements:
1. **Campaign Threshold Relaxation**: Consider 30-40% instead of 20%
2. **Campaign Data Quality Check**: Validate campaign-level aggregations
3. **ROI Validation**: Add sanity checks for unrealistic ROI values

---

## SUMMARY STATISTICS

### Folder 3 (ML):
- **Clients Analyzed**: 18 (with Folder 3 data)
- **Best Model**: HockeyMonkey (R²=0.7106, CV R²=0.0929)
- **Worst Model**: People's Choice Beef Jerky (R²=-0.4663, CV R²=-6.5667)
- **Average R²**: ~0.20 (estimated)
- **Overfitting Rate**: ~60% of clients show negative CV R²

### Folder 4 (ROI):
- **Clients Analyzed**: 22 (with Folder 4 data)
- **Total Product Overspenders Worth Fixing**: ~20,000+ products
- **Total Potential Savings**: $4.3M+ (dominated by Revo)
- **Total Investment Required**: $1.3M+
- **Campaign Opportunities**: Only 4 clients have any (14 campaigns total)
- **Average Overall ROI**: ~2,000% (very high)

---

END OF ANALYSIS





