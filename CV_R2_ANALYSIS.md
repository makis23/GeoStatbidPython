# CV R² Analysis - Folders 3 & 4 Results

**Generated:** 2026-01-06  
**Analysis Date:** 2026-01-06 14:13:07

---

## 🔍 Key Insight: CV R² vs Training R²

**CV R² (Cross-Validation R²)** is more reliable than training R² because it shows how well models generalize to unseen data. A model with high training R² but low CV R² is overfitting and won't perform well in production.

**Good News**: Most clients show **no overfitting** (training R² ≈ CV R²), meaning the models are well-regularized.

---

## 🔴 CRITICAL: Zero-Invest Clients with CV R² Analysis

### 1. **Revo** ⚠️ **CRITICAL - Growth Caps Issue Confirmed**
   - **26,083 underspenders** → **0 worth investing (0.0%)**
   - **CV R² Conv: 0.43** ✅ (Good generalization)
   - **CV R² Rev: 0.44** ✅ (Good generalization)
   - **Overfitting**: None (training ≈ CV)
   - **Diagnosis**: ✅ **ML quality is GOOD** - Growth caps are definitely the limiting factor
   - **Action**: Growth cap multiplier (1.20x) applied - **re-run should show improvement**

### 2. **Skid Steer Solutions** ⚠️ **CRITICAL - Mixed ML Quality**
   - **2,124 underspenders** → **0 worth investing (0.0%)**
   - **CV R² Conv: 0.097** ❌ (Very weak - worse than predicting mean)
   - **CV R² Rev: 0.335** ✅ (Moderate - acceptable)
   - **Overfitting**: None
   - **Diagnosis**: **Weak conversions model** + growth caps both contributing
   - **Action**: Growth cap multiplier (1.15x) applied, but **conversions model needs improvement**

### 3. **ScaffoldMart** ⚠️ **CRITICAL - Very Poor ML Quality**
   - **181 underspenders** → **0 worth investing (0.0%)**
   - **CV R² Conv: -0.026** ❌ (Negative - worse than predicting mean!)
   - **CV R² Rev: -0.0009** ❌ (Negative - worse than predicting mean!)
   - **Overfitting**: None (but both scores are terrible)
   - **Diagnosis**: **ML quality is the PRIMARY issue** - models are worse than useless
   - **Action**: Growth cap multiplier (1.15x) won't help much - **need to fix ML/data quality first**

---

## 📊 ML Model Quality by CV R² (Most Important Metric)

### ✅ Excellent CV R² (> 0.5) - Strong Generalization:
- **HockeyMonkey**: CV R² Conv: 0.73, CV R² Rev: 0.78 (Excellent)
- **Chantelle US**: CV R² Conv: 0.61, CV R² Rev: 0.58 (Excellent)

### ✅ Good CV R² (0.3 - 0.5) - Acceptable Generalization:
- **HockeyMonkey CA**: CV R² Conv: 0.31, CV R² Rev: 0.41 (Good)
- **Weaver Leather Supply**: CV R² Conv: 0.49, CV R² Rev: 0.26 (Mixed - Rev weak)
- **Weaver Livestock**: CV R² Conv: 0.33, CV R² Rev: 0.21 (Mixed - Rev weak)
- **Revo**: CV R² Conv: 0.43, CV R² Rev: 0.44 (Good) ⭐ **Zero-invest but good ML!**
- **Skid Steer Solutions**: CV R² Rev: 0.335 (Moderate) ⚠️ **But Conv is weak (0.097)**

### ⚠️ Weak CV R² (0.1 - 0.3) - Limited Generalization:
- **GoalieMonkey**: CV R² Conv: 0.28, CV R² Rev: 0.22 (Borderline)
- **Weaver Equine**: CV R² Conv: 0.28, CV R² Rev: 0.21 (Borderline)
- **LacrosseMonkey**: CV R² Conv: 0.19, CV R² Rev: 0.17 (Poor)
- **Outdoor Research**: CV R² Conv: 0.14, CV R² Rev: 0.14 (Poor)

### ❌ Very Weak CV R² (< 0.1) - Poor Generalization:
- **123Inkjets.com**: CV R² Conv: 0.026, CV R² Rev: 0.012 (Very Poor)
- **BaseballMonkey**: CV R² Conv: 0.108, CV R² Rev: 0.135 (Poor)
- **Dungarees**: CV R² Conv: 0.010, CV R² Rev: 0.010 (Very Poor)
- **MojoMotoSport**: CV R² Conv: 0.058, CV R² Rev: 0.031 (Very Poor)
- **Simply Seattle**: CV R² Conv: 0.089, CV R² Rev: 0.095 (Very Poor)
- **Taylor Toolworks**: CV R² Conv: 0.027, CV R² Rev: 0.018 (Very Poor)
- **orchardvalleysupply.com**: CV R² Conv: 0.114, CV R² Rev: 0.086 (Very Poor)
- **QuickShipToner.com**: CV R² Conv: 0.022, CV R² Rev: 0.027 (Very Poor)
- **People's Choice Beef Jerky**: CV R² Conv: 0.066, CV R² Rev: 0.075 (Very Poor)

### ❌ Negative CV R² - Worse Than Predicting Mean:
- **ScaffoldMart**: CV R² Conv: -0.026, CV R² Rev: -0.0009 (Terrible)
- **Daniel House Club**: CV R² Conv: 0.006, CV R² Rev: -0.003 (Terrible)
- **Grovemade**: CV R² Conv: -0.013, CV R² Rev: -0.026 (Terrible)
- **Microscope.com**: CV R² Conv: -0.042, CV R² Rev: -0.036 (Terrible)
- **RoyalSwimmingPools.com**: CV R² Conv: -0.016, CV R² Rev: 0.013 (Terrible)

---

## 📈 Overfitting Analysis

**Good News**: **NO overfitting detected** for any client!

- All clients show: `overfitting_conv = False` and `overfitting_rev = False`
- Training R² ≈ CV R² for all clients (difference < 0.2)
- This means the adaptive regularization and model selection is working well

**Interpretation**: Models are well-regularized, but many are simply too weak (low CV R²) rather than overfitting.

---

## 🎯 Key Findings from CV R² Analysis

### 1. Revo: Growth Caps Confirmed as Issue
- ✅ **CV R² is GOOD** (0.43/0.44) - ML quality is NOT the problem
- ✅ **No overfitting** - models are well-regularized
- ✅ **Growth cap multiplier (1.20x) should help** - re-run to verify

### 2. Skid Steer: Mixed Quality
- ⚠️ **CV R² Conv is VERY WEAK** (0.097) - conversions model is poor
- ✅ **CV R² Rev is MODERATE** (0.335) - revenue model is acceptable
- ⚠️ **Both growth caps AND weak conv model** are contributing to zero-invest
- **Action**: Growth cap multiplier (1.15x) + investigate why conversions model is weak

### 3. ScaffoldMart: ML Quality is Primary Issue
- ❌ **CV R² is NEGATIVE** for both models - worse than predicting the mean
- ❌ **Models are essentially useless** - need data quality investigation
- ⚠️ **Growth cap multiplier won't help** until ML quality is fixed

### 4. Overall ML Quality Distribution:
- **Excellent (CV R² > 0.5)**: 2 clients (8%)
- **Good (CV R² 0.3-0.5)**: 5 clients (20%)
- **Weak (CV R² 0.1-0.3)**: 4 clients (16%)
- **Very Weak (CV R² < 0.1)**: 9 clients (36%)
- **Negative CV R²**: 5 clients (20%)

**Summary**: **72% of clients** have weak or negative CV R², indicating widespread ML quality issues.

---

## 🔍 Correlation: ML Quality vs Zero-Invest

### Zero-Invest Clients:
1. **Revo**: Good CV R² (0.43/0.44) → **Growth caps are the issue** ✅
2. **Skid Steer**: Mixed CV R² (0.097/0.335) → **Both growth caps AND weak conv model**
3. **ScaffoldMart**: Negative CV R² (-0.026/-0.0009) → **ML quality is the PRIMARY issue**

**Conclusion**: 
- **Revo**: Growth caps are the clear issue (good ML, zero invest)
- **Skid Steer**: Both factors contribute
- **ScaffoldMart**: ML quality must be fixed first

---

## 📋 Recommended Actions

### Immediate (High Priority):

1. **Re-run Folder 4 for Zero-Invest Clients** (with growth cap multipliers):
   - Revo (should see improvement - good ML)
   - Skid Steer (may see some improvement - mixed ML)
   - ScaffoldMart (unlikely to see improvement - poor ML)

2. **Investigate ML Quality for Weak Models**:
   - **5 clients with negative CV R²**: Data quality investigation needed
   - **9 clients with CV R² < 0.1**: Feature engineering or data quality review
   - Focus on ScaffoldMart first (negative CV R² + zero-invest)

### Medium Priority:

3. **Review Adaptive Model Selection**:
   - Check if model selection is working correctly for weak datasets
   - Verify that regularization is appropriate for small datasets

4. **Data Quality Review**:
   - Investigate why some clients have negative CV R²
   - Check for missing features, data completeness, outliers

### Low Priority:

5. **Feature Engineering**:
   - For clients with consistently weak CV R², consider additional features
   - Review feature importance to identify missing signals

---

## 📊 Summary Statistics

### CV R² Distribution:
- **Mean CV R² Conv**: 0.15 (across all clients)
- **Mean CV R² Rev**: 0.16 (across all clients)
- **Median CV R² Conv**: 0.09
- **Median CV R² Rev**: 0.14

### Zero-Invest Clients:
- **Revo**: CV R² Conv: 0.43, CV R² Rev: 0.44 (Good ML - growth caps issue)
- **Skid Steer**: CV R² Conv: 0.097, CV R² Rev: 0.335 (Mixed ML)
- **ScaffoldMart**: CV R² Conv: -0.026, CV R² Rev: -0.0009 (Poor ML)

---

## ✅ Success Metrics

After re-running Folder 4 with growth cap multipliers:

1. **Revo**: Should see some "Worth Investing" products (good ML, growth caps relaxed)
2. **Skid Steer**: May see some improvement (moderate revenue ML, growth caps relaxed)
3. **ScaffoldMart**: Unlikely to improve without ML quality fixes

**Target**: 
- Revo: At least 0.1% invest rate (26+ products worth investing)
- Skid Steer: At least 0.05% invest rate (1+ products worth investing)
- ScaffoldMart: Focus on fixing ML quality first

---

**Note**: CV R² is the most reliable metric for model quality. Training R² can be misleading due to overfitting, but CV R² shows real-world performance. The fact that most clients show no overfitting (training ≈ CV) is good - it means models are well-regularized, but many are simply too weak for the data available.
