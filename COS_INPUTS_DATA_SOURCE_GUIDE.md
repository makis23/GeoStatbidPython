# COS Calculator Inputs - Complete Data Source Guide

## ✅ All 6 Inputs Are Now in HTML Report

The HTML report now shows **all 6 inputs** matching the original calculator:

---

## 📊 Business Metrics Section (3 inputs)

### 1. **Average Order Value (AOV)**
- **Display:** `$200.00` (editable input)
- **Source:** ✅ **WE CALCULATE** from transaction data (GA4, Google Ads)
- **How we get it:** `AOV = Revenue / Conversions` (from actual performance data)
- **Client provides?** ❌ **NO** - We calculate it automatically
- **Can client override?** ✅ **YES** - If they want to use a different AOV
- **Label in HTML:** "Calculated from transaction data (editable)"

### 2. **Cost of Goods Sold (COGS %)**
- **Display:** `50.0%` (editable input)
- **Source:** ✅ **CLIENT PROVIDES** (from margin CSV file)
- **How we get it:** From `Daniel House Club Margin.csv`, `Simply Seattle Margin.csv`, `GroveMade Margin.csv`
- **Client provides?** ✅ **YES** - This is their business data (product costs)
- **Can client override?** ✅ **YES** - If they want to adjust it
- **Label in HTML:** "From client margin data (editable) - COGS % = 100% - Margin %"
- **Note:** We store it as `Margin_Pct` in our data, then calculate `COGS % = 100% - Margin %`

### 3. **Average Lifetime Revenue (LTV)**
- **Display:** `$250.00` (editable input)
- **Source:** ✅ **WE CALCULATE** from AOV × LTV Multiplier
- **How we get it:** `LTV = AOV × LTV_Multiplier`
  - LTV Multiplier is calculated from margin (margin-based formula)
  - Or can be provided by client if they have it
- **Client provides?** ⚠️ **SOMETIMES** - If they have calculated LTV, we can use it
- **Can client override?** ✅ **YES** - If they want to use a different LTV
- **Label in HTML:** "Calculated: AOV × LTV Multiplier (editable)"

---

## 💰 Transaction Costs Section (3 inputs)

### 4. **Average Shipping Costs %**
- **Display:** `12.0%` (editable input)
- **Source:** ✅ **WE ESTIMATE** from AOV (dynamic shipping) OR client provides
- **How we get it:** 
  - **Auto-estimated:** Based on AOV (higher AOV = lower shipping %, lower AOV = higher shipping %)
  - **Formula:** 
    - AOV < $50: 17.5%
    - AOV < $200: 12.5%
    - AOV < $500: 7.5%
    - AOV ≥ $500: 5.0%
  - **OR** client can provide their actual shipping %
- **Client provides?** ⚠️ **SOMETIMES** - If they know their shipping %, we can use it
- **Can client override?** ✅ **YES** - They can override the auto-estimate
- **Label in HTML:** "Range: 3% - 25% (or leave blank for dynamic AOV-based estimation)"

### 5. **Average CC / Processing Fees %**
- **Display:** `2.9%` (editable input)
- **Source:** ✅ **INDUSTRY STANDARD** (we set default)
- **How we get it:** Standard credit card processing fee (industry standard)
- **Client provides?** ❌ **NO** - It's industry standard (2.9%)
- **Can client override?** ✅ **YES** - If they have a different rate (e.g., 3.2%)
- **Label in HTML:** "Range: 0% - 5% (typical credit card processing - industry standard)"

### 6. **Other Per-Transaction Expenses %**
- **Display:** `0.0%` (editable input)
- **Source:** ✅ **CLIENT PROVIDES** (if they have additional fees)
- **How we get it:** Client tells us if they have platform fees, packaging costs, etc.
- **Client provides?** ✅ **YES** - If they have other fees (platform fees, packaging, etc.)
- **Can client override?** ✅ **YES** - They can add their additional fees
- **Label in HTML:** "Range: 0% - 5% (platform fees, packaging, etc. - client-provided if applicable)"

---

## 📋 Summary Table

| Input | Source | Client Provides? | We Calculate? | Default Value | Editable? |
|-------|--------|----------------|---------------|---------------|-----------|
| **AOV** | Transaction data | ❌ No | ✅ Yes (Revenue/Conversions) | Calculated | ✅ Yes |
| **COGS %** | Margin CSV | ✅ Yes | ⚠️ Partial (from Margin %) | From CSV | ✅ Yes |
| **LTV** | Calculated | ⚠️ Sometimes | ✅ Yes (AOV × Multiplier) | Calculated | ✅ Yes |
| **Shipping %** | AOV-based estimate | ⚠️ Sometimes | ✅ Yes (from AOV) | Auto-estimated | ✅ Yes |
| **Processing Fees %** | Industry standard | ❌ No | ❌ No | 2.9% | ✅ Yes |
| **Other Fees %** | Client-provided | ✅ Yes | ❌ No | 0% | ✅ Yes |

---

## 🎯 What This Means for Operations

### **Inputs We Need from Client:**
1. ✅ **COGS % / Margin %** - Must get from client (their product costs)
2. ✅ **Other Fees %** - Must get from client (if they have additional fees)
3. ⚠️ **LTV (optional)** - Can get from client if they have it calculated

### **Inputs We Calculate Automatically:**
1. ✅ **AOV** - We calculate from Revenue/Conversions
2. ✅ **LTV Multiplier** - We calculate from margin (margin-based formula)
3. ✅ **Shipping %** - We estimate from AOV (dynamic shipping)

### **Inputs We Set (Industry Standard):**
1. ✅ **Processing Fees %** - We set to 2.9% (industry standard)

---

## 📊 Where This Information Is Documented

### **In the Statistical Methods Report:**
Section **"4. INPUT PARAMETERS STATISTICAL ANALYSIS"** shows:
- Statistical distributions of each parameter
- How we determined the ranges
- Percentiles (5th, 25th, 50th, 75th, 95th)
- Data-driven vs. fixed parameters

### **In the HTML Report:**
- Each input has a label showing the data source
- Small text under each input explains where it comes from
- All inputs are editable so clients can override if needed

---

## 🔄 Current Workflow

### **Step 1: Client Provides (Must Have)**
- ✅ Margin data (CSV file) → We use this to calculate COGS %
- ✅ Other Fees % (if applicable) → Client tells us if they have platform fees, etc.

### **Step 2: We Calculate Automatically**
- ✅ AOV from transaction data
- ✅ LTV Multiplier from margin (margin-based formula)
- ✅ Shipping % from AOV (dynamic shipping)
- ✅ LTV from AOV × LTV Multiplier

### **Step 3: We Set Defaults**
- ✅ Processing Fees % = 2.9% (industry standard)

### **Step 4: Client Can Override (Optional)**
- ✅ Any input can be changed in the HTML report
- ✅ Changes update all results dynamically

---

## ❓ Common Questions

### **Q: Do clients need to provide AOV?**
**A:** No - we calculate it automatically from Revenue/Conversions. But they can override it if they want to use a different value.

### **Q: Do clients need to provide LTV?**
**A:** No - we calculate it automatically from AOV × LTV Multiplier. But if they have a calculated LTV, they can provide it and we'll use it instead.

### **Q: Do clients need to provide Shipping %?**
**A:** No - we estimate it automatically from AOV. But if they know their actual shipping %, they can provide it and we'll use it instead.

### **Q: Do clients need to provide COGS %?**
**A:** Yes - this is required. We get it from their margin CSV file. If they don't have margin data, we can't calculate accurate COS targets.

### **Q: Do clients need to provide Other Fees %?**
**A:** Only if they have additional fees (platform fees, packaging, etc.). Default is 0%.

### **Q: Do clients need to provide Processing Fees %?**
**A:** No - we use industry standard 2.9%. But if they have a different rate, they can override it.

---

## 📝 Recommendations for Manager

### **Priority 1: Get Margin Data (Required)**
- ✅ **COGS % / Margin %** - This is the most important input
- ✅ Without this, we can't calculate accurate COS targets
- ✅ Currently have margin data for: Daniel House Club, Simply Seattle, GroveMade
- ⚠️ Need margin data for: All other SEM clients

### **Priority 2: Get Other Fees (If Applicable)**
- ✅ **Other Fees %** - Only if clients have platform fees, packaging costs, etc.
- ✅ Default is 0% (no additional fees)
- ✅ Can be added later if needed

### **Priority 3: Optional Overrides**
- ⚠️ **AOV** - We calculate it, but clients can override if they want
- ⚠️ **LTV** - We calculate it, but clients can provide if they have it
- ⚠️ **Shipping %** - We estimate it, but clients can provide if they know it
- ⚠️ **Processing Fees %** - We use 2.9%, but clients can override if different

---

## ✅ Current Status

**All 6 inputs are now in the HTML report:**
1. ✅ AOV (Average Order Value)
2. ✅ COGS % (Cost of Goods Sold)
3. ✅ LTV (Average Lifetime Revenue)
4. ✅ Shipping % (Average Shipping Costs)
5. ✅ Processing Fees % (CC / Processing Fees)
6. ✅ Other Fees % (Other Per-Transaction Expenses)

**All inputs are editable and update results dynamically.**

**Data source labels are shown under each input.**
