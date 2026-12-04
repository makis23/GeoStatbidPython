# Data Quality Focused Analysis - CV R² & Invest Rates

**Generated:** 2026-01-06  
**Principle**: **StatBid ROI rules are unchanged. If data quality is poor, improve the data - don't adjust rules.**

---

## 🎯 Core Principle

**StatBid ROI rules are the guidance. If we don't see "worth investing" opportunities, we must NOT touch the criteria unless there's a clear, data-driven reason (not instinct).**

**If data quality is poor → Improve the data, not the StatBid rules.**

---

## 📊 Analysis Framework

### Decision Tree:
1. **Is CV R² good (> 0.3)?** 
   - ✅ YES → ML quality is acceptable, investigate other factors
   - ❌ NO → **Data quality improvement is required FIRST**

2. **Is invest rate low despite good CV R²?**
   - Investigate: Is it truly a growth cap issue, or is it data quality (missing features, incomplete data)?
   - **Only adjust growth caps if there's clear, data-driven evidence** (not instinct)

3. **Is invest rate high despite poor CV R²?**
   - **Data quality is likely the issue** - poor predictions may be allowing bad opportunities through or missing good ones

---

## 🔍 Clients Requiring DATA QUALITY Improvements (Priority 1)

### ❌ CRITICAL: Negative CV R² (Worse Than Predicting Mean)

These clients have **fundamental data quality issues** - models are worse than useless:

#### 1. **ScaffoldMart** ⚠️ **ZERO INVEST**
   - **CV R² Conv: -0.026** | **CV R² Rev: -0.0009** (Terrible)
   - **181 underspenders** → **0 worth investing (0.0%)**
   - **Diagnosis**: **DATA QUALITY IS THE PRIMARY ISSUE**
   - **Action Required**:
     - ✅ Investigate data completeness (missing features, null values)
     - ✅ Check for data collection issues (API errors, incomplete fetches)
     - ✅ Review feature quality (are product attributes complete?)
     - ✅ Verify data joins (GMC ↔ Google Ads ↔ GA4)
     - ❌ **DO NOT adjust growth caps** - fix data quality first
   - **Note**: Growth cap multiplier (1.15x) was applied based on instinct - **should be removed until data quality is fixed**

#### 2. **Grovemade**
   - **CV R² Conv: -0.013** | **CV R² Rev: -0.026** (Terrible)
   - **150 underspenders** → **1 worth investing (0.67%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins
   - **Note**: Invest rate (0.67%) may be misleading - poor predictions may be allowing bad opportunities

#### 3. **Microscope.com**
   - **CV R² Conv: -0.042** | **CV R² Rev: -0.036** (Terrible)
   - **61 underspenders** → **0 worth investing (0.0%)**
   - **Diagnosis**: **DATA QUALITY ISSUE** (also small dataset)
   - **Action Required**:
     - Investigate data completeness
     - Check if dataset is too small for reliable ML
     - Review feature quality

#### 4. **RoyalSwimmingPools.com**
   - **CV R² Conv: -0.016** | **CV R² Rev: 0.013** (Terrible)
   - **1,732 underspenders** → **7 worth investing (0.40%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 5. **Daniel House Club**
   - **CV R² Conv: 0.006** | **CV R² Rev: -0.003** (Terrible)
   - **544 underspenders** → **15 worth investing (2.76%)**
   - **Diagnosis**: **DATA QUALITY ISSUE** - very high invest rate despite terrible ML suggests poor predictions
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - **High invest rate may be due to poor predictions allowing bad opportunities**

---

### ❌ HIGH PRIORITY: Very Weak CV R² (< 0.1)

These clients have **poor data quality** - models have minimal predictive power:

#### 6. **Dungarees**
   - **CV R² Conv: 0.010** | **CV R² Rev: 0.010** (Very Poor)
   - **24,283 underspenders** → **179 worth investing (0.74%)**
   - **Diagnosis**: **DATA QUALITY ISSUE** - with 24K underspenders, this is a major opportunity
   - **Action Required**:
     - ✅ Investigate data completeness (24K products - are all features populated?)
     - ✅ Check feature quality (are product attributes meaningful?)
     - ✅ Review data joins (GMC ↔ Google Ads ↔ GA4)
     - ✅ Verify data collection (API completeness, date ranges)
   - **Potential Impact**: With better data quality, could unlock significant opportunities

#### 7. **123Inkjets.com**
   - **CV R² Conv: 0.026** | **CV R² Rev: 0.012** (Very Poor)
   - **1,991 underspenders** → **5 worth investing (0.25%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 8. **BaseballMonkey**
   - **CV R² Conv: 0.108** | **CV R² Rev: 0.135** (Very Poor)
   - **12,626 underspenders** → **87 worth investing (0.69%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins
   - **Potential Impact**: With better data quality, could unlock more opportunities

#### 9. **Simply Seattle**
   - **CV R² Conv: 0.089** | **CV R² Rev: 0.095** (Very Poor)
   - **7,635 underspenders** → **107 worth investing (1.40%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins
   - **Potential Impact**: With better data quality, could unlock more opportunities

#### 10. **MojoMotoSport**
   - **CV R² Conv: 0.058** | **CV R² Rev: 0.031** (Very Poor)
   - **9,765 underspenders** → **96 worth investing (0.98%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 11. **Taylor Toolworks**
   - **CV R² Conv: 0.027** | **CV R² Rev: 0.018** (Very Poor)
   - **5,388 underspenders** → **56 worth investing (1.04%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 12. **QuickShipToner.com**
   - **CV R² Conv: 0.022** | **CV R² Rev: 0.027** (Very Poor)
   - **2,782 underspenders** → **41 worth investing (1.47%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 13. **People's Choice Beef Jerky**
   - **CV R² Conv: 0.066** | **CV R² Rev: 0.075** (Very Poor)
   - **273 underspenders** → **1 worth investing (0.37%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

#### 14. **orchardvalleysupply.com**
   - **CV R² Conv: 0.114** | **CV R² Rev: 0.086** (Very Poor)
   - **958 underspenders** → **6 worth investing (0.63%)**
   - **Diagnosis**: **DATA QUALITY ISSUE**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Review data joins

---

### ⚠️ MEDIUM PRIORITY: Weak CV R² (0.1-0.3)

These clients have **borderline data quality** - models have limited predictive power:

#### 15. **LacrosseMonkey**
   - **CV R² Conv: 0.19** | **CV R² Rev: 0.17** (Poor)
   - **6,660 underspenders** → **12 worth investing (0.18%)**
   - **Diagnosis**: **DATA QUALITY NEEDS IMPROVEMENT**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Consider additional features

#### 16. **Outdoor Research**
   - **CV R² Conv: 0.14** | **CV R² Rev: 0.14** (Poor)
   - **20,376 underspenders** → **27 worth investing (0.13%)**
   - **Diagnosis**: **DATA QUALITY NEEDS IMPROVEMENT**
   - **Action Required**:
     - Investigate data completeness (20K products - are all features populated?)
     - Check feature quality
     - Review data joins

#### 17. **GoalieMonkey**
   - **CV R² Conv: 0.28** | **CV R² Rev: 0.22** (Borderline)
   - **11,458 underspenders** → **39 worth investing (0.34%)**
   - **Diagnosis**: **DATA QUALITY NEEDS IMPROVEMENT**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Consider additional features

#### 18. **Weaver Equine**
   - **CV R² Conv: 0.28** | **CV R² Rev: 0.21** (Borderline)
   - **9,255 underspenders** → **22 worth investing (0.24%)**
   - **Diagnosis**: **DATA QUALITY NEEDS IMPROVEMENT**
   - **Action Required**:
     - Investigate data completeness
     - Check feature quality
     - Consider additional features

---

## ✅ Clients with Good ML Quality - Investigate Root Cause

### Good CV R² (> 0.3) but Zero/Low Invest Rate

These clients have **acceptable ML quality** - need to investigate why invest rate is low:

#### 19. **Revo** ⚠️ **ZERO INVEST**
   - **CV R² Conv: 0.43** | **CV R² Rev: 0.44** (Good)
   - **26,083 underspenders** → **0 worth investing (0.0%)**
   - **Diagnosis**: ML quality is good - need to investigate root cause
   - **Investigation Required**:
     - ✅ Check zero-invest debug file (if generated)
     - ✅ Review growth cap calculations (are they too restrictive for this client's data?)
     - ✅ Verify data completeness (are all required fields populated?)
     - ✅ Check if predictions are realistic (are they too conservative?)
   - **Action**:
     - **If growth caps are too restrictive**: Only adjust if there's **clear, data-driven evidence** (not instinct)
     - **If data quality issue**: Improve data quality first
   - **Note**: Growth cap multiplier (1.20x) was applied based on instinct - **should be reviewed with data-driven evidence**

#### 20. **Skid Steer Solutions** ⚠️ **ZERO INVEST**
   - **CV R² Conv: 0.097** | **CV R² Rev: 0.335** (Mixed - Conv weak, Rev good)
   - **2,124 underspenders** → **0 worth investing (0.0%)**
   - **Diagnosis**: **MIXED** - conversions model is weak (data quality issue), revenue model is good
   - **Action Required**:
     - ✅ **FIRST**: Fix conversions model data quality (CV R² 0.097 is weak)
     - ✅ Then investigate why zero invest (may be due to weak conversions predictions)
   - **Note**: Growth cap multiplier (1.15x) was applied based on instinct - **should be reviewed after fixing conversions model**

#### 21. **HockeyMonkey**
   - **CV R² Conv: 0.73** | **CV R² Rev: 0.78** (Excellent)
   - **30,566 underspenders** → **39 worth investing (0.13%)**
   - **Diagnosis**: Excellent ML but very low invest rate
   - **Investigation Required**:
     - ✅ Check if predictions are realistic
     - ✅ Review growth cap calculations
     - ✅ Verify data completeness
   - **Action**: Only adjust growth caps if there's **clear, data-driven evidence** (not instinct)

#### 22. **Chantelle US**
   - **CV R² Conv: 0.61** | **CV R² Rev: 0.58** (Excellent)
   - **12,438 underspenders** → **9 worth investing (0.07%)**
   - **Diagnosis**: Excellent ML but extremely low invest rate
   - **Investigation Required**:
     - ✅ Check if predictions are realistic
     - ✅ Review growth cap calculations
     - ✅ Verify data completeness
   - **Action**: Only adjust growth caps if there's **clear, data-driven evidence** (not instinct)

#### 23. **HockeyMonkey CA**
   - **CV R² Conv: 0.31** | **CV R² Rev: 0.41** (Good)
   - **13,883 underspenders** → **39 worth investing (0.28%)**
   - **Diagnosis**: Good ML but low invest rate
   - **Investigation Required**:
     - ✅ Check if predictions are realistic
     - ✅ Review growth cap calculations
     - ✅ Verify data completeness
   - **Action**: Only adjust growth caps if there's **clear, data-driven evidence** (not instinct)

#### 24. **Weaver Leather Supply**
   - **CV R² Conv: 0.49** | **CV R² Rev: 0.26** (Mixed - Conv excellent, Rev weak)
   - **17,595 underspenders** → **50 worth investing (0.28%)**
   - **Diagnosis**: Good conversions model, weak revenue model
   - **Action Required**:
     - ✅ Investigate revenue model data quality (CV R² 0.26 is weak)
     - ✅ Check if revenue predictions are affecting invest rate

#### 25. **Weaver Livestock**
   - **CV R² Conv: 0.33** | **CV R² Rev: 0.21** (Mixed - Conv good, Rev weak)
   - **7,306 underspenders** → **17 worth investing (0.23%)**
   - **Diagnosis**: Good conversions model, weak revenue model
   - **Action Required**:
     - ✅ Investigate revenue model data quality (CV R² 0.21 is weak)
     - ✅ Check if revenue predictions are affecting invest rate

---

## 📋 Data Quality Investigation Checklist

For each client with poor CV R², investigate:

### 1. Data Completeness
- [ ] Are all required features populated? (price, brand, productTypes, etc.)
- [ ] Are there excessive null values?
- [ ] Are date ranges complete?
- [ ] Are product counts consistent across data sources?

### 2. Feature Quality
- [ ] Are product attributes meaningful? (not just "unknown", "N/A", etc.)
- [ ] Are categorical features properly encoded?
- [ ] Are numeric features in reasonable ranges?
- [ ] Are there data type mismatches?

### 3. Data Joins
- [ ] Are GMC ↔ Google Ads joins successful? (check join rates)
- [ ] Are Google Ads ↔ GA4 joins successful?
- [ ] Are product identifiers consistent?
- [ ] Are there duplicate products?

### 4. Data Collection
- [ ] Are API calls complete? (check for errors in logs)
- [ ] Are date ranges correct?
- [ ] Are all data sources accessible?
- [ ] Are there rate limiting issues?

### 5. Model-Specific Issues
- [ ] For conversions model: Are conversion data complete?
- [ ] For revenue model: Are revenue data complete?
- [ ] Are target variables properly calculated?
- [ ] Are there data leakage issues?

---

## 🎯 Revised Priority Actions

### 🔴 CRITICAL (Data Quality Must Be Fixed First):

1. **ScaffoldMart** - Remove growth cap multiplier, fix data quality (negative CV R²)
2. **Revo** - Review growth cap multiplier with data-driven evidence (good ML, zero invest)
3. **Skid Steer Solutions** - Fix conversions model data quality first, then review growth cap multiplier
4. **Dungarees** - Data quality investigation (24K underspenders, very poor CV R²)
5. **Outdoor Research** - Data quality investigation (20K underspenders, poor CV R²)

### 🟠 HIGH PRIORITY (Data Quality Improvements):

6. **All clients with negative CV R²** (5 clients) - Data quality investigation
7. **All clients with CV R² < 0.1** (9 clients) - Data quality investigation
8. **Clients with mixed ML quality** (Weaver Leather Supply, Weaver Livestock) - Fix weak model data quality

### 🟡 MEDIUM PRIORITY (Investigation):

9. **Clients with good ML but low invest rate** (HockeyMonkey, Chantelle US, HockeyMonkey CA) - Investigate root cause with data-driven evidence
10. **Clients with weak CV R² (0.1-0.3)** (4 clients) - Data quality improvements

---

## ⚠️ Important Notes on Growth Cap Multipliers

### Current Status:
- **Revo**: 1.20x multiplier applied (based on instinct)
- **ScaffoldMart**: 1.15x multiplier applied (based on instinct)
- **Skid Steer Solutions**: 1.15x multiplier applied (based on instinct)

### Recommendation:
1. **For ScaffoldMart**: **Remove multiplier** - data quality must be fixed first (negative CV R²)
2. **For Revo**: **Review with data-driven evidence** - investigate zero-invest debug file first
3. **For Skid Steer**: **Fix conversions model data quality first**, then review multiplier

### Principle:
**Only apply growth cap multipliers if there's clear, data-driven evidence that growth caps are too restrictive for this specific client's data characteristics. Do not use instinct.**

---

## 📊 Summary

### Data Quality Issues:
- **5 clients** with negative CV R² (critical data quality issues)
- **9 clients** with CV R² < 0.1 (very poor data quality)
- **4 clients** with CV R² 0.1-0.3 (weak data quality)
- **Total: 18 clients (72%)** need data quality improvements

### Clients Needing Investigation (Good ML, Low Invest):
- **3 clients** with excellent/good ML but zero/low invest rate
- Need data-driven investigation before adjusting growth caps

### Key Principle:
**StatBid ROI rules are unchanged. If data quality is poor, improve the data - don't adjust rules based on instinct.**

---

**Next Steps:**
1. Remove growth cap multipliers for clients with poor data quality
2. Investigate data quality for all clients with CV R² < 0.3
3. Only apply growth cap adjustments after data-driven investigation
4. Focus on data completeness, feature quality, and data joins
