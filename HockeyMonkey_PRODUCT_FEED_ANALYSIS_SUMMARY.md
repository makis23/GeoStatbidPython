# HockeyMonkey Product Feed Analysis Summary
## Based on Manager Comments & Available GA4 Dimensions

**Client:** HockeyMonkey  
**GA4 Property ID:** 338496321  
**Date Range Analyzed:** 2025-05-05 to 2025-11-05  
**Report Generated:** 2025-11-06

---

## Manager Comments & Findings

### 1. ✅ Product Detail Fields (Richer Attributes)

**Comment:** "Product detail field in the feed to see if richer attributes improve Shopping/PMax performance"

**Available Dimensions with Data:**

| Dimension | Unique Values | Status | Key Findings |
|-----------|---------------|--------|--------------|
| **itemBrand** | 105 brands | ✅ AVAILABLE | Top brands: Bauer (40.67%), CCM (24.78%), Warrior (15.40%) |
| **itemCategory** | 12 categories | ✅ AVAILABLE | Top: Equipment (83.96%), Roller (6.19%), Accessories (4.42%) |
| **itemCategory2** | 67 subcategories | ✅ AVAILABLE | Top: Sticks/Shafts/Blades (32%), Hockey Skates (20%) |
| **itemCategory3** | 135 sub-subcategories | ✅ AVAILABLE | Top: Composite Hockey Sticks (31.93%), Senior Ice Hockey Skates (13.27%) |
| **itemId** | 1,000 product IDs | ✅ AVAILABLE | Unique product identifiers tracked |
| **itemName** | 1,000 product names | ✅ AVAILABLE | Product titles (see Title Analysis below) |
| **customItem:ClearanceItem** | 2 (Yes/No) | ✅ AVAILABLE | 21.43% revenue from clearance items |
| **customItem:FreeShippingItem** | 2 (Yes/No) | ✅ AVAILABLE | 16.03% revenue from free shipping items |
| **customItem:MAPItem** | 2 (Yes/No) | ✅ AVAILABLE | 81.77% revenue from MAP items |
| **customItem:item_stock_status** | 2 (In stock/Out of stock) | ✅ AVAILABLE | 99.95% revenue from in-stock items |
| **itemVariant** | - | ❌ NOT FOUND | No variant data available |
| **itemSku** | - | ❌ NOT FOUND | No SKU data in GA4 (may be in feed only) |
| **itemCategory4** | - | ❌ NOT FOUND | Category tree only goes 3 levels deep |
| **itemCategory5** | - | ❌ NOT FOUND | Category tree only goes 3 levels deep |

**Recommendation:** 
- ✅ Rich attributes are available (brand, 3-level category tree, custom attributes)
- ⚠️ Consider expanding category tree to levels 4-5 if needed
- ⚠️ SKU data may exist in feed but not tracked in GA4 - check feed directly

---

### 2. ⚠️ Product Type Tree Expansion

**Comment:** "Product type tree expansion to deeper levels to improve matching"

**Current Category Hierarchy:**

```
Level 1 (itemCategory): 12 categories
  └─ Level 2 (itemCategory2): 67 subcategories
      └─ Level 3 (itemCategory3): 135 sub-subcategories
          └─ Level 4 (itemCategory4): NOT AVAILABLE ❌
              └─ Level 5 (itemCategory5): NOT AVAILABLE ❌
```

**Examples of Current Hierarchy:**
- Equipment → Sticks, Shafts & Blades → Composite Hockey Sticks → [NO LEVEL 4]
- Equipment → Hockey Skates → Senior Ice Hockey Skates → [NO LEVEL 4]
- Equipment → Hockey Protective → Hockey Shin Guards → Senior Shin Guards → [NO LEVEL 5]

**Top Categories by Revenue:**

**Level 1 (itemCategory):**
1. Equipment: $5,411,346 (83.96%)
2. Roller: $398,993 (6.19%)
3. Accessories: $285,008 (4.42%)

**Level 2 (itemCategory2):**
1. Sticks, Shafts & Blades: $2,049,728 (32.00%)
2. Hockey Skates: $1,281,227 (20.00%)
3. Hockey Protective: $664,272 (10.37%)

**Level 3 (itemCategory3):**
1. Composite Hockey Sticks: $2,036,918 (31.93%)
2. Senior Ice Hockey Skates: $846,695 (13.27%)
3. Hockey Helmets: $421,741 (6.61%)

**Recommendation:**
- ⚠️ Category tree currently stops at Level 3
- 📝 Consider adding Level 4 (e.g., specific product lines, collections)
- 📝 Consider adding Level 5 (e.g., size categories, specific models)
- 💡 Use itemListName as reference - shows deeper paths like "Equipment/Sticks, Shafts & Blades/Composite Hockey Sticks/Senior Composite Hockey Sticks"

---

### 3. ❌ Google Product Category (GPC)

**Comment:** "Google Product Category (GPC) corrections and enrichment"

**Available Dimensions:**
- ❌ **googleProductCategory** - NOT FOUND
- ❌ **customEvent:google_product_category** - NOT FOUND
- ❌ **customEvent:gpc** - NOT FOUND
- ❌ **customDimension:google_product_category** - NOT FOUND

**Current Category System:**
- Using **itemCategory** hierarchy (custom categories, not GPC)
- itemListName shows full category paths but these are custom, not GPC

**Recommendation:**
- 🔴 **CRITICAL:** GPC dimension not found in GA4 data
- 📝 GPC may exist in Google Shopping feed but not being sent to GA4
- ✅ Consider adding GPC as custom dimension or event parameter
- ✅ Map current itemCategory hierarchy to GPC taxonomy
- 📝 Use Google's Product Category taxonomy for better Shopping/PMax matching

---

### 4. ⚠️ Title Changes (Brand, Gender, Sport, Use Case)

**Comment:** "Title changes for key SKUs (add brand, add gender, add sport, add use case)"

**Current itemName Examples:**
1. "Bauer Vapor Hyperlite 2 Senior Hockey Stick"
2. "Bauer Vapor Hyperlite 2 Senior Ice Hockey Skates With Runner"
3. "Warrior Covert QR5 Pro Senior Hockey Stick"
4. "CCM Jetspeed FT6 Pro Senior Ice Hockey Pants"
5. "True HZRDUS 9X Senior Ice Hockey Skates"

**Analysis:**

| Element | Status | Findings |
|---------|--------|----------|
| **Brand** | ✅ PRESENT | Brand names appear at start of most titles (Bauer, Warrior, CCM, True) |
| **Gender** | ⚠️ PARTIAL | "Senior" = adult, but no explicit "Men's" or "Women's" |
| **Sport** | ✅ IMPLIED | "Hockey" mentioned in many titles, but not all |
| **Use Case** | ⚠️ LIMITED | Some have "Ice" vs "Roller", but no explicit use case details |

**Title Structure Analysis:**
- ✅ Brand: Usually first (e.g., "Bauer", "CCM", "Warrior")
- ⚠️ Gender: "Senior" (adult), "Intermediate", "Junior" (age-based, not gender)
- ✅ Sport: "Hockey" mentioned in many titles
- ⚠️ Use Case: Limited - "Ice Hockey" vs "Roller Hockey" mentioned, but no specific use cases

**Available Brand Data (itemBrand):**
- 105 unique brands tracked
- Top brands: Bauer (40.67%), CCM (24.78%), Warrior (15.40%)

**Recommendation:**
- ✅ Brand: Already in titles - maintain
- 📝 Gender: Add explicit "Men's" or "Women's" where applicable (currently only age-based sizing)
- 📝 Sport: Ensure "Hockey" is in all titles (currently most but not all)
- 📝 Use Case: Add use case keywords (e.g., "Practice", "Game", "Training", "Recreational", "Professional")
- 📝 Size/Age: Current "Senior", "Intermediate", "Junior" is good - maintain
- 💡 Consider title structure: `[Brand] [Product Line] [Size/Age] [Gender] [Sport] [Use Case] [Product Type]`

---

## Summary of Available Product Feed Dimensions

### ✅ Available & Working:
1. **itemBrand** - 105 brands tracked
2. **itemCategory** (Level 1) - 12 categories
3. **itemCategory2** (Level 2) - 67 subcategories
4. **itemCategory3** (Level 3) - 135 sub-subcategories
5. **itemName** - 1,000 product names
6. **itemId** - 1,000 product IDs
7. **itemListName** - 223 category paths (shows deeper hierarchy)
8. **customItem:ClearanceItem** - Yes/No flag
9. **customItem:FreeShippingItem** - Yes/No flag
10. **customItem:MAPItem** - Yes/No flag
11. **customItem:item_stock_status** - In stock/Out of stock

### ❌ Not Available in GA4:
1. **itemCategory4** - Category tree stops at level 3
2. **itemCategory5** - Category tree stops at level 3
3. **itemVariant** - No variant data
4. **itemSku** - No SKU in GA4 (may exist in feed)
5. **googleProductCategory** - GPC not tracked in GA4

### 📝 Recommendations for Enhancement:

1. **Add GPC Dimension:**
   - Map products to Google Product Category taxonomy
   - Send GPC as custom dimension to GA4
   - Use for better Shopping/PMax matching

2. **Expand Category Tree:**
   - Add itemCategory4 for specific product lines/collections
   - Add itemCategory5 for size categories or specific models
   - Reference itemListName for deeper hierarchy examples

3. **Enhance Product Titles:**
   - Ensure brand is always first
   - Add explicit gender where applicable
   - Ensure "Hockey" is in all sport-related products
   - Add use case keywords (Practice, Game, Training, etc.)

4. **Track Additional Attributes:**
   - Consider tracking itemSku in GA4 if not already
   - Track itemVariant if product variants exist
   - Add custom dimensions for gender, sport type, use case

---

## Next Steps

1. ✅ **Completed:** Identified all available product dimensions in GA4
2. 📝 **To Do:** Check Google Shopping feed for GPC and SKU data
3. 📝 **To Do:** Map current categories to GPC taxonomy
4. 📝 **To Do:** Create enhancement plan for product titles
5. 📝 **To Do:** Expand category tree to levels 4-5 if needed
6. 📝 **To Do:** Repeat analysis for remaining 25 clients

---

**Report Generated:** 2025-11-06  
**Data Source:** GA4 Property 338496321  
**Analysis Period:** Last 6 months (2025-05-05 to 2025-11-05)




















