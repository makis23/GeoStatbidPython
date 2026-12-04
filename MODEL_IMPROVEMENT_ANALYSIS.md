# Model Improvement Analysis

## Overview of Current Models

We have **TWO main types of models** in the COS analysis system:

### 1. **Spend-Revenue Relationship Models** (7 models compared)
**Purpose:** Predict how Revenue changes based on Spend for each product/brand

**Current Variables:**
- **Independent Variable:** Spend (or log-transformed Spend)
- **Dependent Variable:** Revenue (or log-transformed Revenue)
- **Models Tested:**
  1. Linear: Revenue = a * Spend + b
  2. Quadratic: Revenue = a * Spend² + b * Spend + c
  3. Logarithmic: Revenue = a * ln(Spend) + b
  4. Power Law: Revenue = a * Spend^b
  5. Exponential Decay: Revenue = a * (1 - exp(-b * Spend)) [Saturation]
  6. Hill Function: Revenue = (Vmax * Spend) / (Km + Spend) [Michaelis-Menten]
  7. Sigmoid: Revenue = a / (1 + exp(-b * (Spend - c))) [S-Curve]

**What It Finds:**
- The mathematical relationship between spend and revenue
- Whether there are diminishing returns (revenue increases slower than spend)
- Whether there are saturation effects (revenue plateaus at high spend)
- Used to calculate "Money Left on Table" and "Excess Spend"

---

### 2. **COS Drivers Model** (Multiple regression)
**Purpose:** Predict what factors affect Actual_COS (why actual COS differs from ideal COS)

**Current Variables:**
- **Target (Dependent Variable):** Actual_COS
- **Features (Independent Variables):**
  
  **Core Variables (Always Included):**
  - `Ideal_COS` - Target COS from margin calculation
  - `Margin_Pct` - Product margin percentage
  - `AOV` - Average Order Value
  
  **Performance Metrics (Included if available & correlated):**
  - `CTR (%)` - Click-through rate
  - `Avg CPC (USD)` - Average cost per click
  - `ROAS` - Return on ad spend (Revenue/Spend)
  - `Conversion_Rate` - Conversions/Clicks
  - `Impressions` (log-transformed)
  - `Clicks` (log-transformed)
  - `Actual_Spend` (log-transformed)
  - `Actual_Revenue` (log-transformed)
  
  **Seasonality Features (If Date available):**
  - `Month_Sin`, `Month_Cos` - Cyclical month encoding
  - `Quarter_Sin`, `Quarter_Cos` - Cyclical quarter encoding
  - `Is_Holiday_Season` - Q4 holiday flag
  - `Is_Back_to_School` - Back-to-school season flag
  - `Is_Summer` - Summer season flag

**What It Finds:**
- Which variables significantly affect Actual_COS
- How much each variable contributes (coefficients)
- Used to understand why products overspend or underspend
- Current R²: 28-70% depending on client (GroveMade: 70%, Simply Seattle: 60%, Daniel House Club: 40%)

**Feature Selection:**
- Uses automated feature selection (Forward Selection, Backward Elimination, Ridge, Lasso, SelectKBest, EDA-Based)
- Selects method with highest R²
- Currently: Uses EDA recommendations (correlation analysis) to guide variable selection

---

## Current Limitations & Issues

### 1. **Data Sparsity**
- Many products have < 8 observations (not enough for brand-specific models)
- Some clients (e.g., Daniel House Club) have very sparse data
- **Impact:** Forces use of global fallback models, reducing accuracy

### 2. **Limited Variables in COS Drivers Model**
- Only using basic performance metrics
- Missing competitive/market factors
- Missing ad quality factors
- Missing customer/audience factors

### 3. **No Interaction Terms**
- Not considering interactions between variables (e.g., CTR × CPC)
- Not considering non-linear relationships (beyond log transforms)

---

## Recommended Variables to Add

### **Category 1: Ad Quality & Relevance Metrics**

**Currently Missing:**
1. **Quality Score (Approximated)** ✅ *Available but not currently used*
   - We have `calculate_quality_score_approximation()` function
   - Combines CTR, CPC efficiency, volume
   - **Why:** Higher quality = lower COS (more efficient)
   - **Impact:** Likely strong predictor (quality directly affects efficiency)

2. **Ad Relevance Score** (If available)
   - Google Ads ad relevance metric
   - **Why:** Better relevance = better CTR = lower COS
   - **Impact:** Moderate predictor

3. **Landing Page Experience Score** (If available)
   - Google Ads landing page experience
   - **Why:** Better landing page = higher conversion rate = lower COS
   - **Impact:** Moderate predictor

**How to Get:**
- Quality Score: We can calculate from CTR, CPC, Conversion_Rate (already have function)
- Ad Relevance: Google Ads API (if available in account)
- Landing Page Experience: Google Ads API (if available)

---

### **Category 2: Competitive & Market Factors**

**Currently Missing:**
1. **Market Share / Category Performance**
   - Product's performance relative to category average
   - **Why:** Market leaders often have better COS
   - **Impact:** Moderate predictor
   - **How:** Calculate category average COS, use as benchmark

2. **Competitive Intensity**
   - Number of competitors in category
   - Average CPC in category
   - **Why:** More competition = higher COS
   - **Impact:** Moderate predictor
   - **How:** Aggregate by category, calculate competitor count, average CPC

3. **Price Positioning**
   - Product price vs. category average
   - Product price vs. competitor prices
   - **Why:** Premium pricing = different COS patterns
   - **Impact:** Low-moderate predictor
   - **How:** Extract from GMC product data (price field)

---

### **Category 3: Customer & Audience Factors**

**Currently Missing:**
1. **Customer Lifetime Value (LTV)** ✅ *Available but only as multiplier*
   - Currently used in Ideal_COS calculation (LTV Multiplier)
   - Could also be used as predictor in COS Drivers model
   - **Why:** Higher LTV customers = worth higher COS
   - **Impact:** Moderate predictor

2. **Customer Acquisition Cost (CAC)**
   - Actual CAC (calculated from spend/conversions)
   - **Why:** Products with higher CAC need higher COS
   - **Impact:** Strong predictor (directly related to COS)
   - **How:** Calculate from Actual_Spend / Conversions

3. **Return Customer Rate** (If available)
   - Percentage of customers who return
   - **Why:** Higher return rate = lower effective COS
   - **Impact:** Moderate predictor
   - **How:** GA4 data (if available) or transaction history

4. **Audience Overlap** (If available)
   - How many audiences target this product
   - **Why:** More targeting = potentially higher COS
   - **Impact:** Low predictor

---

### **Category 4: Product Characteristics**

**Currently Missing:**
1. **Product Price** ✅ *Potentially available from GMC*
   - Absolute price (not just AOV)
   - **Why:** Higher price = different COS patterns
   - **Impact:** Low-moderate predictor
   - **How:** Extract from GMC product feed (price field)

2. **Product Category Depth**
   - Category1, Category2, Category3 (hierarchical)
   - **Why:** Different categories have different COS patterns
   - **Impact:** Moderate predictor (if category calibration not working)
   - **How:** Already have category columns, but not all used

3. **Product Age / Launch Date**
   - How long product has been in market
   - **Why:** New products often have higher COS
   - **Impact:** Low-moderate predictor
   - **How:** Calculate from first appearance in data

4. **Inventory Status** (If available)
   - In stock, low stock, out of stock
   - **Why:** Out of stock = higher COS (wasted spend)
   - **Impact:** Moderate predictor (if available)
   - **How:** GMC inventory status (if available)

---

### **Category 5: Campaign & Bid Strategy Factors**

**Currently Missing:**
1. **Bid Strategy Type** (If available)
   - Target ROAS, Maximize Conversions, Manual CPC, etc.
   - **Why:** Different strategies = different COS
   - **Impact:** Moderate predictor
   - **How:** Google Ads API (if available)

2. **Campaign Budget** (If available)
   - Daily budget per campaign/product
   - **Why:** Budget constraints affect COS
   - **Impact:** Low predictor

3. **Ad Schedule** (If available)
   - Day of week, time of day performance
   - **Why:** Timing affects efficiency
   - **Impact:** Low predictor (if available)
   - **How:** Google Ads API (if available)

---

### **Category 6: Interaction Terms (Advanced)**

**Currently Missing:**
1. **CTR × CPC Interaction**
   - High CTR + Low CPC = Very efficient
   - **Why:** Combined effect is different from individual effects
   - **Impact:** Moderate predictor
   - **How:** Multiply CTR(%) × Avg CPC(USD)

2. **Conversion_Rate × AOV Interaction**
   - High conversion rate + High AOV = Very valuable
   - **Why:** Combined value affects optimal COS
   - **Impact:** Moderate predictor
   - **How:** Multiply Conversion_Rate × AOV

3. **Margin_Pct × ROAS Interaction**
   - High margin + High ROAS = Very profitable
   - **Why:** Profitability affects optimal COS
   - **Impact:** Low-moderate predictor
   - **How:** Multiply Margin_Pct × ROAS

---

## Priority Recommendations

### **HIGH PRIORITY (Easy to Add, High Impact)**

1. **✅ Quality Score (Approximated)**
   - **Status:** Function already exists (`calculate_quality_score_approximation`)
   - **Impact:** Likely HIGH (direct efficiency measure)
   - **Effort:** LOW (just add to feature list)
   - **Action:** Calculate quality score in historical data aggregation, add to COS drivers model

2. **✅ Customer Acquisition Cost (CAC)**
   - **Status:** Can calculate from existing data
   - **Impact:** HIGH (directly related to COS)
   - **Effort:** LOW (calculate: Actual_Spend / Conversions)
   - **Action:** Add CAC calculation, add to COS drivers model

3. **✅ Product Price** (if available in GMC)
   - **Status:** Check if price is in GMC data
   - **Impact:** MODERATE (helps understand pricing effects)
   - **Effort:** LOW (extract from GMC, add to model)
   - **Action:** Check GMC data structure, extract price, add to model

### **MEDIUM PRIORITY (Moderate Effort, Moderate Impact)**

4. **Category Performance Benchmarks**
   - **Impact:** MODERATE (relative performance matters)
   - **Effort:** MEDIUM (aggregate by category, calculate benchmarks)
   - **Action:** Calculate category average COS, product deviation from category average

5. **Interaction Terms** (CTR × CPC, Conversion_Rate × AOV)
   - **Impact:** MODERATE (captures combined effects)
   - **Effort:** LOW (just multiply variables)
   - **Action:** Add interaction terms to feature selection

6. **Product Age / Launch Date**
   - **Impact:** LOW-MODERATE (new products behave differently)
   - **Effort:** LOW (calculate from first appearance date)
   - **Action:** Track first appearance, calculate days since launch

### **LOW PRIORITY (Requires External Data or API Access)**

7. **Ad Relevance / Landing Page Experience** (Google Ads API)
8. **Bid Strategy Type** (Google Ads API)
9. **Inventory Status** (GMC API)
10. **Return Customer Rate** (GA4 or transaction data)

---

## Expected Impact on Model Reliability

### **Current R²:**
- GroveMade: 70%
- Simply Seattle: 60%
- Daniel House Club: 40%

### **Expected Improvements (Estimates):**
- **Quality Score + CAC:** +5-10% R² (GroveMade: 75-80%, Simply Seattle: 65-70%, Daniel House Club: 45-50%)
- **+ Product Price:** +2-5% R²
- **+ Category Benchmarks:** +3-7% R²
- **+ Interaction Terms:** +2-4% R²

### **Combined Expected:**
- **GroveMade:** 80-85% R² (from 70%)
- **Simply Seattle:** 70-75% R² (from 60%)
- **Daniel House Club:** 50-60% R² (from 40%)

**Note:** Daniel House Club will likely remain lower due to data sparsity (99.98% filtered out), but improvements should still help.

---

## Implementation Plan

### **Phase 1: Quick Wins (High Priority)**
1. Add Quality Score calculation to historical data
2. Add CAC calculation
3. Check for Product Price in GMC data
4. Add these to COS drivers model feature selection
5. Test and validate improvements

### **Phase 2: Medium Priority**
1. Add interaction terms (CTR × CPC, Conversion_Rate × AOV)
2. Add category performance benchmarks
3. Add product age calculation
4. Test and validate improvements

### **Phase 3: Advanced (If Needed)**
1. Investigate Google Ads API for additional metrics
2. Add competitive intensity metrics
3. Add customer lifetime metrics (if available)
4. Test and validate improvements

---

## Questions to Consider

1. **Data Availability:**
   - Do we have access to Google Ads API for bid strategy, ad relevance, etc.?
   - Is product price available in GMC data?
   - Is inventory status available?
   - Can we access GA4 customer lifetime data?

2. **Model Complexity:**
   - Should we add interaction terms now or wait?
   - How many variables is too many? (Risk of overfitting)
   - Should we use regularization (Ridge/Lasso) more aggressively?

3. **Data Sparsity:**
   - Should we focus on improving data collection first?
   - Should we use different aggregation strategies?
   - Should we use category-level models more aggressively?

---

## Summary

**What We're Trying to Predict:**
1. **Spend-Revenue Models:** How revenue changes with spend (for opportunity calculations)
2. **COS Drivers Model:** What factors affect Actual_COS (for understanding and improvement)

**Current Variables:**
- Spend-Revenue: Just Spend → Revenue (7 model types)
- COS Drivers: ~11 variables (core + performance + seasonality)

**Missing High-Impact Variables:**
1. **Quality Score** (already have function, just need to add)
2. **CAC** (can calculate from existing data)
3. **Product Price** (check if available)
4. **Category Benchmarks** (can calculate from existing data)
5. **Interaction Terms** (easy to add)

**Expected Impact:**
- **GroveMade:** 70% → 80-85% R²
- **Simply Seattle:** 60% → 70-75% R²
- **Daniel House Club:** 40% → 50-60% R² (limited by data sparsity)

**Next Steps:**
1. Implement Phase 1 (Quality Score, CAC, Product Price)
2. Test and validate improvements
3. If needed, implement Phase 2 (interactions, benchmarks)
4. Continue monitoring and iterating
