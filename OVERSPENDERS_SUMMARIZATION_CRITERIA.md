# Overspenders Summarization Criteria
**Date:** December 15, 2025  
**Location:** Folder 4 (ROI Analysis) - Product Level & Campaign Level

---

## 🎯 **OVERSENDER IDENTIFICATION**

### **Definition:**
Overspenders are products/campaigns that **don't meet StatBid ROI threshold** for their investment size.

### **Formula:**
```python
Overspender = ROI (%) < Required ROI (%)
```

### **Required ROI Calculation:**
Based on **Investment Size** (not payback period for initial classification):
- **Small Investment** (< $5,000): Requires **10% ROI**
- **Medium Investment** ($5,000 - $10,000): Requires **15% ROI**
- **Large Investment** (≥ $10,000): Requires **20% ROI**

---

## 📊 **OVERSENDER METRICS CALCULATED**

### **1. Potential Savings (USD)**
**What it is:** How much money can be saved by optimizing to meet required ROI

**Formula:**
```python
Optimal Cost = Revenue / (1 + Required ROI)
Potential Savings = Current Cost - Optimal Cost
```

**Example:**
- Current Cost: $1,000
- Revenue: $1,200
- Current ROI: 20%
- Required ROI: 15% (Medium investment)
- Optimal Cost = $1,200 / 1.15 = $1,043.48
- **Potential Savings = $1,000 - $1,043.48 = -$43.48** (negative = not an overspender)

**Wait, that doesn't make sense...** Let me check the actual logic:

Actually, if ROI < Required ROI, then:
- Current ROI = 20%, Required = 15% → This is NOT an overspender (20% > 15%)

For a TRUE overspender:
- Current Cost: $1,000
- Revenue: $1,100
- Current ROI: 10%
- Required ROI: 15% (Medium investment)
- Optimal Cost = $1,100 / 1.15 = $956.52
- **Potential Savings = $1,000 - $956.52 = $43.48**

---

### **2. Investment Required (USD)**
**What it is:** Cost to fix/optimize the overspender

**Formula:**
```python
Investment Required = Potential Savings × 0.3 (30%)
Minimum: $0.01
```

**Rationale:**
- Optimization costs (testing, management time, bid adjustments)
- Realistic estimate: 20-50% of potential savings
- **We use 30%** as a balanced estimate

**Example:**
- Potential Savings: $100
- **Investment Required = $100 × 0.3 = $30**

---

### **3. ROI of Fixing (%)**
**What it is:** Return on investment for fixing the overspender

**Formula:**
```python
ROI of Fixing = ((Potential Savings / Investment Required) - 1) × 100
```

**Example:**
- Potential Savings: $100
- Investment Required: $30
- **ROI of Fixing = ((100 / 30) - 1) × 100 = 233.33%**

**Note:** This is typically very high (200%+) because savings are immediate and optimization costs are relatively small.

---

### **4. Payback Period (days)**
**What it is:** How long until cumulative savings = investment

**Formula:**
```python
Annual Savings = Potential Savings × (365 / data_period_days)
Daily Savings = Annual Savings / 365
Payback Period = Investment Required / Daily Savings
Maximum: 548 days (1.5 years)
Minimum: 1 day
```

**Example:**
- Potential Savings: $100
- Data Period: 548 days (1.5 years)
- Annual Savings = $100 × (365 / 548) = $66.61
- Daily Savings = $66.61 / 365 = $0.18
- Investment Required: $30
- **Payback Period = $30 / $0.18 = 166.7 days**

---

### **5. Investment Size for Fixing**
**What it is:** Categorization of the investment required to fix

**Categories:**
- **Small:** < $5,000
- **Medium:** $5,000 - $10,000
- **Large:** ≥ $10,000

**Used for:** Determining required ROI threshold for "Worth Fixing" decision

---

### **6. Required ROI for Fixing (%)**
**What it is:** Minimum ROI threshold that must be met for fixing to be "worth it"

**Formula:**
Based on **Payback Period** and **Investment Size for Fixing**:

| Payback Period | Investment Size | Required ROI |
|----------------|-----------------|--------------|
| < 90 days | Small | 10% |
| < 90 days | Medium | 15% |
| < 90 days | Large | 20% |
| 90-365 days | Small | 20% |
| 90-365 days | Medium | 25% |
| 90-365 days | Large | 30% |
| > 365 days | Small | 30% |
| > 365 days | Medium | 35% |
| > 365 days | Large | 40% |

**For Campaign-Level:** Multiply by **0.8** (20% reduction)

---

### **7. Worth Fixing (Boolean)**
**What it is:** Whether fixing this overspender meets StatBid rules

**Formula:**
```python
Worth Fixing = ROI of Fixing (%) >= Required ROI for Fixing (%)
```

**Example:**
- ROI of Fixing: 233.33%
- Required ROI for Fixing: 20% (Medium investment, < 90 days payback)
- **Worth Fixing = True** (233.33% > 20%)

---

### **8. Confidence Level**
**What it is:** How confident we are that fixing will be successful

**Formula:**
```python
if Worth Fixing:
    if ROI of Fixing >= Required ROI × 1.5:
        Confidence = "HIGH"
    else:
        Confidence = "MEDIUM"
else:
    Confidence = "LOW"
```

**Categories:**
- **HIGH:** ROI of Fixing ≥ 1.5× Required ROI (very confident)
- **MEDIUM:** ROI of Fixing ≥ Required ROI (moderately confident)
- **LOW:** ROI of Fixing < Required ROI (not worth fixing)

**Example:**
- Required ROI: 20%
- ROI of Fixing: 35%
- **Confidence = MEDIUM** (35% ≥ 20% but < 30%)

- Required ROI: 20%
- ROI of Fixing: 40%
- **Confidence = HIGH** (40% ≥ 30% = 1.5 × 20%)

---

## 📋 **SUMMARY METRICS (AGGREGATED)**

### **1. Total Overspenders**
Count of all products/campaigns where ROI < Required ROI

### **2. Worth Fixing Count**
Count of overspenders where `Worth Fixing = True`

### **3. Total Potential Savings**
Sum of `Potential Savings (USD)` for all worth-fixing overspenders

### **4. Total Investment Required**
Sum of `Investment Required (USD)` for all worth-fixing overspenders

### **5. Net Gain**
```python
Net Gain = Total Potential Savings - Total Investment Required
```

### **6. ROI of Fixing (Overall)**
```python
Overall ROI = ((Total Potential Savings / Total Investment Required) - 1) × 100
```

### **7. Weighted Average Payback Period**
```python
Weighted Payback = Σ(Payback Period × Investment Required) / Total Investment Required
```

### **8. Confidence Distribution**
- Count of HIGH confidence overspenders
- Count of MEDIUM confidence overspenders
- Count of LOW confidence overspenders
- Percentage of HIGH confidence

---

## 🎯 **KEY DIFFERENCES: PRODUCT vs. CAMPAIGN LEVEL**

### **Product Level:**
- **Required ROI for Fixing:** Based on StatBid rules (no reduction)
- **Thresholds:** Full thresholds (10%, 15%, 20%, etc.)

### **Campaign Level:**
- **Required ROI for Fixing:** StatBid rules × **0.8** (20% reduction)
- **Thresholds:** Reduced thresholds (8%, 12%, 16%, etc.)

**Example:**
- Product: Medium investment, 100-day payback → Required ROI = 25%
- Campaign: Medium investment, 100-day payback → Required ROI = 20% (25% × 0.8)

---

## 📊 **SUMMARY REPORT STRUCTURE**

### **Section 2: OVERSENDER ANALYSIS**

```
2. OVERSENDER ANALYSIS: WORTH FIXING?
--------------------------------------------------------------------------------
Total Overspenders: X products
Worth Fixing (Based on StatBid Rules): Y products
  - HIGH Confidence: Z products
  - MEDIUM Confidence: A products
  - LOW Confidence: B products

POSSIBLE GAIN FROM FIXING OVERSENDER:
  - Total Potential Savings: $X,XXX.XX
  - Total Investment Required: $X,XXX.XX
  - Net Gain: $X,XXX.XX
  - ROI of Fixing: XXX.XX%
  - Note: Investment = 30% of potential savings (optimization costs)

POSSIBLE PAYBACK TIME:
  - Weighted Average Payback Period: XXX.X days
  - Note: ROI thresholds vary by payback period (see StatBid Rules below)

HOW POSSIBLE IS THIS GAIN? (Confidence):
  - HIGH Confidence: XX.X% of worth-fixing products
  - Overall Confidence: HIGH/MEDIUM/LOW
```

---

## 🔍 **BREAKDOWN FILE STRUCTURE**

### **Per-Product/Campaign Columns:**
1. **Product/Campaign Name**
2. **Potential Savings (USD)** - How much can be saved
3. **Investment Required (USD)** - Cost to fix
4. **Net Gain (USD)** - Savings minus investment
5. **Payback Period (days)** - Time to recover investment
6. **Confidence Level** - HIGH/MEDIUM/LOW

---

## ✅ **SUMMARY**

### **Overspender Criteria:**
1. ✅ **Identification:** ROI < Required ROI (by investment size)
2. ✅ **Potential Savings:** Current Cost - Optimal Cost
3. ✅ **Investment Required:** 30% of potential savings
4. ✅ **ROI of Fixing:** (Savings / Investment) - 1
5. ✅ **Payback Period:** Investment / Daily Savings
6. ✅ **Worth Fixing:** ROI of Fixing ≥ Required ROI (by payback period)
7. ✅ **Confidence:** Based on ROI of Fixing vs. Required ROI × 1.5

### **Key Formulas:**
- **Potential Savings = Cost - (Revenue / (1 + Required ROI))**
- **Investment Required = Potential Savings × 0.3**
- **ROI of Fixing = (Potential Savings / Investment Required) - 1**
- **Payback Period = Investment Required / Daily Savings**

### **Campaign-Level Difference:**
- **Required ROI for Fixing = Base Threshold × 0.8** (20% reduction)

---

*Complete overspender summarization criteria - December 15, 2025*





