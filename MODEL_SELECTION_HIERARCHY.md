# Model Selection Hierarchy: Brand-Specific vs Global

## How Models Are Selected

The system uses a **hierarchical approach** to select models for each product/brand:

### Priority Order:
1. **Brand-Specific Model** (if available)
   - Requires: **≥8 observations** for that specific brand
   - Uses: Only data from that brand
   - Best for: Brands with sufficient historical data

2. **Category-Specific Model** (if brand model unavailable)
   - Requires: **≥8 observations** for that category
   - Uses: All brands in the same category
   - Best for: Brands with insufficient data but category has enough

3. **Global Model** (fallback)
   - Uses: **All data combined** (all brands, all categories)
   - Created: Always (as fallback for brands/categories with <8 observations)
   - Best for: Brands with very little data (<8 observations)

---

## From Your Reports

### Daniel House Club
- **4 brands** have brand-specific models (from report: "Found 4 brand(s) with sufficient data")
- **209 brands** (213 - 4 = 209) are using the **global model** (insufficient data)
- Example: "Jaipur Living" has 10 observations → uses **brand-specific model** (SIGMOID)

### GroveMade
- **22 brands** have brand-specific models (from report: "Found 22 brand(s) with sufficient data")
- **63 brands** (85 - 22 = 63) are using the **global model** (insufficient data)
- Example: "Grovemade Desk (Standing / Hardwood / Walnut)" has 10 observations → uses **brand-specific model** (POWER_LAW)

### Simply Seattle
- **22 brands** have brand-specific models (from report: "Found 22 brand(s) with sufficient data")
- **69 brands** (91 - 22 = 69) are using the **global model** (insufficient data)
- Example: "'47 brand" has 27 observations → uses **brand-specific model** (EXPONENTIAL_DECAY)

---

## Key Requirements

### For Brand-Specific Models:
- **Minimum 8 observations** per brand
- Each brand gets its own unique model (Linear, Quadratic, Logarithmic, Power Law, Exponential Decay, Hill Function, or Sigmoid)
- Model type is selected based on **lowest AIC** (best fit)

### For Global Model:
- Created from **all data combined**
- Used as fallback when brand has <8 observations
- Less accurate for individual brands, but better than nothing

---

## What This Means

### Products with Brand-Specific Models:
- ✅ Use their **unique model** (fitted to their specific data)
- ✅ More accurate predictions (tailored to that brand's spend-revenue relationship)
- ✅ Can have different model types (e.g., Brand A uses Linear, Brand B uses Sigmoid)

### Products Using Global Model:
- ⚠️ Use the **same global model** (fitted to all data combined)
- ⚠️ Less accurate (not tailored to that specific brand)
- ⚠️ All use the same model type (whatever fits all data best)

---

## How to Check Which Model a Product Uses

### In the Code:
The `model_source` variable indicates:
- `'brand'` = Brand-specific model
- `'category'` = Category-specific model  
- `'global'` = Global fallback model

### In Reports:
- **Brand-specific models** are listed in the "BRAND-SPECIFIC MODELS" section
- **Global model** is created but not always shown in detail (it's the fallback)

---

## Summary

**Answer to your question:**
- **Products with ≥8 observations**: Use their **unique brand-specific model**
- **Products with <8 observations**: Use the **global model** (shared across all products with insufficient data)

**From your reports:**
- **Daniel House Club**: 4 brands use unique models, 209 use global
- **GroveMade**: 22 brands use unique models, 63 use global
- **Simply Seattle**: 22 brands use unique models, 69 use global

**To get more brands using unique models:**
- Collect more data per brand (target: ≥8 observations, ideally ≥20 for better quality)
