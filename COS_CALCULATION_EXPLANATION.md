# Complete COS Calculation Process Explanation

## Why Target COS = Ideal COS

**Target_COS** and **Ideal_COS** are the same value - they're just different names for the same thing:
- `Ideal_COS` = Mathematical calculation from margin and expenses
- `Target_COS` = Alternative name for `Ideal_COS` (used in some parts of the code)
- Both represent the **Mathematical COS** calculated from the formula

---

## The Complete Calculation Process

### STEP 1: Mathematical COS Calculation (Ideal_COS / Target_COS)

**Function:** `calculate_ideal_cos_target()`

**Formula:**
```
1. Calculate COGS percentage: COGS% = (100 - Margin%) / 100
2. Calculate total expenses: Total Expenses = COGS% + Shipping% + Processing% + Other Fees%
3. Calculate Marginal COS: Marginal COS = 1 - Total Expenses
4. Convert to percentage: Ideal COS = Marginal COS × 100
```

**Example:**
- Margin = 60%
- Shipping = 12% (auto-estimated from AOV if not provided)
- Processing = 2.9%
- Other Fees = 0%

**Calculation:**
```
COGS% = (100 - 60) / 100 = 0.40 (40%)
Total Expenses = 0.40 + 0.12 + 0.029 + 0.00 = 0.549 (54.9%)
Marginal COS = 1 - 0.549 = 0.451 (45.1%)
Ideal COS = 0.451 × 100 = 45.1%
```

**Result:** `Ideal_COS` = 45.1% (stored as `Target_COS` in some places)

---

### STEP 2: ML-Optimized COS Calculation

**Function:** `calculate_ml_optimized_cos_target()`

**Process:**
1. Uses machine learning models trained on historical performance data
2. Models predict optimal COS based on:
   - Historical spend/revenue relationships
   - Performance metrics (CTR, CPC, Conversion Rate, etc.)
   - Brand-specific patterns
3. Each brand gets an ML-optimized COS with:
   - **Model Type:** power_law, sigmoid, linear, exponential_decay
   - **Confidence (R²):** How well the model fits the data (0-100%)
   - **COS Value:** The predicted optimal COS

**Result:** `ML_Optimized_COS` = X.XX% (with confidence score)

---

### STEP 3: Hybrid COS Calculation

**Function:** `calculate_hybrid_cos()`

**Formula:**
```
Hybrid COS = (Mathematical COS × Math Weight) + (ML COS × ML Weight)

Where:
- Math Weight = Math Confidence / (Math Confidence + ML Confidence)
- ML Weight = ML Confidence / (Math Confidence + ML Confidence)
- Math Confidence = 100% (formula is always reliable)
- ML Confidence = R² from ML model (0-100%)
```

**Example:**
- Mathematical COS = 45.1%
- ML-Optimized COS = 38.5%
- ML Confidence (R²) = 75%

**Calculation:**
```
Math Weight = 1.0 / (1.0 + 0.75) = 0.571 (57.1%)
ML Weight = 0.75 / (1.0 + 0.75) = 0.429 (42.9%)
Hybrid COS = (45.1 × 0.571) + (38.5 × 0.429) = 25.75 + 16.52 = 42.27%
```

**Result:** `Hybrid_COS` = 42.27%

---

### STEP 4: Recommended COS Selection (Per-Brand Method Selection)

**Function:** `select_best_cos_method()`

**Process:**
For each brand, the system compares all available methods and selects the one with the **lowest error** compared to Actual COS:

1. **Calculate Error for Each Method:**
   - Mathematical Error = |Mathematical COS - Actual COS|
   - ML Error = |ML-Optimized COS - Actual COS| (only if ML confidence ≥ 30%)
   - Hybrid Error = |Hybrid COS - Actual COS|

2. **Select Best Method:**
   - Choose the method with the **lowest error**
   - This means each brand can use a different method!

3. **Store Results:**
   - `Recommended_COS` = The COS value from the best method
   - `COS_Method_Used` = "Mathematical", "ML-Optimized", or "Hybrid"
   - `COS_Confidence_Pct` = Confidence score for the selected method

**Example:**
- Brand A: Mathematical Error = 5.2%, ML Error = 2.1%, Hybrid Error = 1.8%
  - **Best Method:** Hybrid (lowest error)
  - `Recommended_COS` = Hybrid COS value
  - `COS_Method_Used` = "Hybrid"

- Brand B: Mathematical Error = 1.5%, ML Error = 8.3%, Hybrid Error = 3.2%
  - **Best Method:** Mathematical (lowest error)
  - `Recommended_COS` = Mathematical COS value
  - `COS_Method_Used` = "Mathematical"

---

## Data Flow Summary

```
1. Input Data (CSV)
   ├─ Margin%, AOV, LTV, Shipping, Processing, Other Fees
   │
   ├─> STEP 1: Calculate Ideal_COS (Mathematical)
   │   └─> Formula: (1 - Total Expenses) × 100
   │   └─> Result: Ideal_COS = X.XX%
   │
   ├─> STEP 2: Calculate ML_Optimized_COS
   │   └─> ML Models predict optimal COS
   │   └─> Result: ML_Optimized_COS = Y.YY% (with R² confidence)
   │
   ├─> STEP 3: Calculate Hybrid_COS
   │   └─> Weighted average: (Mathematical × Weight) + (ML × Weight)
   │   └─> Result: Hybrid_COS = Z.ZZ%
   │
   └─> STEP 4: Select Best Method (Per-Brand)
       ├─> Compare errors: |Method COS - Actual COS|
       ├─> Select method with lowest error
       └─> Result: Recommended_COS = Best Method's COS
           └─> COS_Method_Used = "Mathematical" | "ML-Optimized" | "Hybrid"
```

---

## Why All Products Show Same COS When Inputs Change

**The Problem:**
When you change global inputs (AOV, COGS) in the HTML report, the JavaScript was calculating a new mathematical COS for ALL brands using the same inputs, which made all brands show the same COS.

**The Fix:**
Now the system:
1. **Preserves** the original `Recommended_COS` (which includes ML/Hybrid intelligence)
2. **Calculates** a new mathematical COS from inputs (stored as `new_ideal_cos`)
3. **Shows both** values for comparison:
   - Primary: `Recommended_COS` (ML/Hybrid/Mathematical - the smart one)
   - Comparison: "From inputs: X.XX% (+Y.YY% vs [Method])"

**This means:**
- Each brand keeps its unique COS target (from ML/Hybrid/Mathematical)
- You can see what the mathematical calculation would produce with different inputs
- But the actual target used for calculations is still the smart one (ML/Hybrid)

---

## Key Points

1. **Ideal_COS = Target_COS** - They're the same (Mathematical calculation)

2. **Recommended_COS** - This is the "smart" one that combines:
   - Mathematical (formula-based)
   - ML-Optimized (data-driven predictions)
   - Hybrid (weighted combination)

3. **Per-Brand Selection** - Each brand gets its own best method based on accuracy

4. **Input Changes** - When you change inputs in the HTML:
   - Original `Recommended_COS` is preserved (the smart one)
   - New mathematical COS is calculated for comparison
   - Both are shown so you can see the difference
