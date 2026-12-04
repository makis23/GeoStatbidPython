# GroveMade Integration Plan

## Overview
GroveMade uses **product-level margins** (not brand-level), so we need to:
1. Extract all unique product names
2. Map product names to margin categories based on keywords
3. Create a margin CSV file with Product Name → Margin % mapping
4. Integrate into COS analyzer

---

## Margin Categories (From User)

| Category | Margin % | Keywords |
|----------|----------|----------|
| **Desk Pads** | 41% | desk pad, matte desk pad, wool felt desk pad, leather desk pad, mouse pad |
| **Keyboard Trays** | 50% | keyboard tray, keyboard, mx keys |
| **Desks** | 37% | desk, desk standing, desk shelf, desk hardwood |
| **Other Products** | 35% | (default for everything else) |

**Blended Overall Margin:** 35%

---

## Step 1: Extract Product Names

### Script Created
- `EXTRACT_GROVEMADE_PRODUCT_NAMES_SIMPLE.py` - Extracts from existing files or provides template

### Output Files
1. **Product Names List** (TXT) - All unique product names
2. **Product Names Analysis** (Excel) - With suggested category mappings
3. **Margin CSV Template** (CSV) - Ready to use in COS analyzer

### How It Works
- Extracts product names from existing ROI analysis files (if available)
- Suggests margin category based on keyword matching
- Creates a CSV template that can be used directly

---

## Step 2: Product Name → Margin Mapping

### Keyword Matching Logic
The script will match product names to margin categories based on keywords:

```python
# Example mappings:
"Grovemade Matte Desk Pad Black" → Desk Pads (41%)
"Grovemade Wood Keyboard Tray Walnut" → Keyboard Trays (50%)
"Grovemade Desk Standing Hardwood Maple" → Desks (37%)
"Grovemade iPad Stand Oak" → Other Products (35%)
```

### Manual Review Required
After running the script:
1. Review the Excel file to verify mappings
2. Adjust any incorrect mappings
3. Update the CSV template with corrections

---

## Step 3: Margin CSV Format

### Required Format
```csv
Brand,Margin_Pct,Gross_Sales
Grovemade Matte Desk Pad Black,41,
Grovemade Wood Keyboard Tray Walnut,50,
Grovemade Desk Standing Hardwood Maple,37,
Grovemade iPad Stand Oak,35,
...
```

**Note:** 
- `Brand` column contains the full product name
- `Margin_Pct` is the margin percentage for that product
- `Gross_Sales` can be left empty (optional)

### File Location
Save as: `C:\Users\User\Documents\GeoStatbidPython\GroveMade Margin.csv`

---

## Step 4: Tier Group Strategy for GroveMade

### Current Tier System (Brand-Level)
- **Margin Tier**: Low (<20%), Medium (20-30%), High (>30%)
- **Performance Tier**: Low, Medium, High (based on revenue)
- **Tier Group**: Combination (e.g., "High Margin + High Performance")

### GroveMade Adaptation (Product-Level)

Since GroveMade has **product-level margins**, we have two options:

#### Option A: Product-Level Tiers (Recommended)
- Each product gets its own tier classification
- Tier groups based on product margin + product performance
- More granular analysis

**Example:**
- "Desk Pads" (41% margin) → High Margin tier
- "Keyboard Trays" (50% margin) → High Margin tier
- "Desks" (37% margin) → High Margin tier
- "Other Products" (35% margin) → Medium Margin tier

#### Option B: Category-Level Tiers
- Group products by category (Desk Pads, Keyboard Trays, Desks, Other)
- Calculate weighted average margin per category
- Tier groups based on category margin + category performance

**Example:**
- "Desk Pads" category → High Margin + High Performance
- "Keyboard Trays" category → High Margin + Medium Performance

### Recommendation: **Option A (Product-Level)**

**Why:**
- More accurate (each product has its own margin)
- Better for COS calculations (product-specific ideal COS)
- More actionable (can optimize individual products)

**Implementation:**
- The COS analyzer will treat each product name as a "brand"
- Tier classification will work the same way (margin tier + performance tier)
- Tier groups will be product-level combinations

---

## Step 5: Integration into COS Analyzer

### Changes Needed

1. **Add GroveMade to CLIENT_IDS**
```python
CLIENT_IDS = {
    "Daniel House Club": {...},
    "Simply Seattle": {...},
    "GroveMade": {
        "merchant_id": "112090882",
        "customer_id": "7628371067",
        "ga4_id": "316843262"
    }
}
```

2. **Add GroveMade Margin File Path**
```python
GROVEMADE_MARGIN_FILE = BASE_DIR / "GroveMade Margin.csv"
```

3. **Update load_all_margin_data()**
- Add GroveMade margin file loading
- Handle product-level margins (same format as brand-level)

4. **No Changes Needed for:**
- Tier classification (works with product-level margins)
- COS calculations (same formula)
- Statistical analysis (same process)
- Money impact calculations (same logic)

---

## Step 6: Product Name Matching

### Challenge
Google Ads data might have product names in different formats than the margin CSV.

### Solution
The COS analyzer will:
1. Normalize product names (strip, lowercase, remove special chars)
2. Try exact match first
3. Try fuzzy matching if exact match fails
4. Use "GroveMade" as fallback brand if no match found

### Example Matching
```
Margin CSV: "Grovemade Matte Desk Pad Black"
Google Ads: "Grovemade Matte Desk Pad Black" → ✅ Exact match
Google Ads: "Matte Desk Pad Black" → ✅ Fuzzy match (after normalization)
Google Ads: "Grovemade Desk Pad" → ⚠️ Partial match (use fallback margin)
```

---

## Expected Results

### After Integration
1. **Product-Level Analysis**
   - Each product gets its own Ideal COS (based on its margin)
   - Each product gets its own Actual COS (from performance data)
   - Each product gets its own Money Impact calculation

2. **Tier Groups**
   - Products grouped by margin tier + performance tier
   - Example: "High Margin + High Performance" products
   - Aggregated analysis at tier group level

3. **Reports**
   - Excel: Product-level breakdown (each product is a row)
   - HTML: Product-level tables and charts
   - Tier Groups: Aggregated by margin + performance tier

---

## Next Steps

1. ✅ **Run extraction script** to get all product names
2. ✅ **Review and adjust** margin category mappings
3. ✅ **Create margin CSV** file with Product Name → Margin % mapping
4. ✅ **Integrate GroveMade** into COS analyzer
5. ✅ **Test** with GroveMade data
6. ✅ **Generate reports** and verify results

---

## Questions to Consider

1. **Product Name Variations**
   - Will Google Ads product names match margin CSV exactly?
   - Do we need fuzzy matching logic?

2. **Aggregation Level**
   - Should we aggregate products by category for reporting?
   - Or keep everything at product level?

3. **Tier Group Strategy**
   - Product-level tiers (recommended) or category-level tiers?
   - How to handle products with no performance data?

---

## Files Created

1. `EXTRACT_GROVEMADE_PRODUCT_NAMES.py` - Full extraction (requires API access)
2. `EXTRACT_GROVEMADE_PRODUCT_NAMES_SIMPLE.py` - Simple extraction (uses existing files)
3. `GROVEMADE_INTEGRATION_PLAN.md` - This document

---

## Last Updated
2026-01-10
