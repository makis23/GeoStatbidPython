# GMC (Google Merchant Center) Available Fields

## Overview

Based on Google Merchant Center Content API v2.1 documentation and code analysis, here are the fields that **should be available** in GMC product data:

---

## 📋 **Price & Availability Fields** (High Priority for Model Improvement)

### ✅ **PRICE** - Available
- **Field Name:** `price` (flattened: may be `price.value`, `price.currency`)
- **Description:** Product's base price
- **Type:** Object with `value` (numeric) and `currency` (string, e.g., "USD")
- **Use Case:** Can be used as predictor in COS Drivers model
- **Expected Impact:** +2-5% R²

### ✅ **SALE_PRICE** - Available
- **Field Name:** `salePrice` (flattened: may be `salePrice.value`, `salePrice.currency`)
- **Description:** Discounted/sale price if applicable
- **Type:** Object with `value` and `currency`
- **Use Case:** Can calculate discount percentage, price positioning
- **Expected Impact:** +1-3% R² (if many products on sale)

### ✅ **AVAILABILITY** - Available
- **Field Name:** `availability`
- **Description:** Stock status (e.g., "in stock", "out of stock", "preorder")
- **Type:** String
- **Use Case:** Filter out-of-stock products, understand inventory effects on COS
- **Expected Impact:** +2-4% R² (if availability varies significantly)

### ✅ **AVAILABILITY_DATE** - Available
- **Field Name:** `availabilityDate`
- **Description:** Date when product becomes available (for preorder/backorder)
- **Type:** Date string (ISO format)
- **Use Case:** Time-based availability analysis

---

## 🏷️ **Product Identification & Categorization**

### ✅ **BRAND** - Already Using
- **Field Name:** `brand`
- **Description:** Brand name
- **Type:** String
- **Status:** Already being used in analysis

### ✅ **GOOGLE_PRODUCT_CATEGORY** - Available
- **Field Name:** `googleProductCategory`
- **Description:** Google-defined category (hierarchical, e.g., "Apparel & Accessories > Clothing > Shirts & Tops")
- **Type:** String (hierarchical path)
- **Use Case:** Category-level analysis, category benchmarks
- **Expected Impact:** +3-5% R² (if category calibration isn't working well)

### ✅ **PRODUCT_TYPE** - Available
- **Field Name:** `productType`
- **Description:** Your own custom product categorization
- **Type:** String
- **Use Case:** Custom category grouping (may be more relevant than Google categories)

### ✅ **CUSTOM_LABELS** - Available (0-4)
- **Field Names:** `customLabel0`, `customLabel1`, `customLabel2`, `customLabel3`, `customLabel4`
- **Description:** Custom labels for grouping/categorization
- **Type:** String
- **Use Case:** Custom grouping strategies (similar to tier grouping)

---

## 📝 **Product Details**

### ✅ **TITLE** - Already Using
- **Field Name:** `title`
- **Description:** Product name/title
- **Type:** String
- **Status:** Already being used (e.g., for GroveMade product-level analysis)

### ✅ **DESCRIPTION** - Available
- **Field Name:** `description`
- **Description:** Product description
- **Type:** String (text)
- **Use Case:** Could extract keywords, analyze description length, etc.
- **Expected Impact:** Low (text analysis needed)

### ✅ **CONDITION** - Available
- **Field Name:** `condition`
- **Description:** Product condition (e.g., "new", "used", "refurbished")
- **Type:** String
- **Use Case:** Condition affects pricing and COS patterns
- **Expected Impact:** Low-moderate (+1-2% R² if mix of conditions)

---

## 🎨 **Product Attributes**

### ✅ **COLOR** - Available
- **Field Name:** `color`
- **Description:** Product color
- **Type:** String
- **Use Case:** Could analyze if certain colors perform better
- **Expected Impact:** Low (unless color is a key differentiator)

### ✅ **SIZE** - Available
- **Field Name:** `size`
- **Description:** Product size
- **Type:** String
- **Use Case:** Size-based analysis
- **Expected Impact:** Low (unless size is a key differentiator)

### ✅ **MATERIAL** - Available
- **Field Name:** `material`
- **Description:** Material composition
- **Type:** String
- **Use Case:** Material-based analysis
- **Expected Impact:** Low

### ✅ **PATTERN** - Available
- **Field Name:** `pattern`
- **Description:** Pattern or graphic print
- **Type:** String
- **Use Case:** Pattern-based analysis
- **Expected Impact:** Low

---

## 🚚 **Shipping Information**

### ✅ **SHIPPING** - Available
- **Field Name:** `shipping`
- **Description:** Shipping cost and details (array of shipping options)
- **Type:** Array of objects (country, service, price)
- **Use Case:** Could analyze shipping cost effects
- **Expected Impact:** Low-moderate (if shipping varies significantly)

### ✅ **SHIPPING_WEIGHT** - Available
- **Field Name:** `shippingWeight`
- **Description:** Product weight (for shipping calculations)
- **Type:** Object (value, unit)
- **Use Case:** Weight-based analysis
- **Expected Impact:** Low

---

## 🔢 **Product Identifiers**

### ✅ **GTIN** - Available
- **Field Name:** `gtin`
- **Description:** Global Trade Item Number (barcode)
- **Type:** String
- **Use Case:** Product matching/identification
- **Expected Impact:** None (identifier only)

### ✅ **MPN** - Available
- **Field Name:** `mpn`
- **Description:** Manufacturer Part Number
- **Type:** String
- **Use Case:** Product matching/identification
- **Expected Impact:** None (identifier only)

### ✅ **OFFER_ID** - Available
- **Field Name:** `offerId`
- **Description:** Your unique product identifier
- **Type:** String
- **Status:** Already being used for matching

---

## ⚠️ **Important Notes**

1. **Flattened Structure:**
   - When data is flattened (using `flatten_dict()`), nested objects become dot-separated fields
   - Example: `price.value` and `price.currency` instead of `price` object
   - Example: `shippingWeight.value` and `shippingWeight.unit` instead of `shippingWeight` object

2. **Not All Fields May Be Present:**
   - Some products may not have all fields
   - Check non-null counts before using fields
   - Some fields may be client-specific (e.g., custom labels)

3. **Field Names in DataFrame:**
   - After flattening, field names may include dots (e.g., `price.value`)
   - Search for patterns like `price`, `availability`, `category`, etc.

---

## 🎯 **Recommended Fields for Model Improvement (Priority)**

### **HIGH PRIORITY:**
1. ✅ **price.value** (or `price`) - Product price
2. ✅ **availability** - Stock status
3. ✅ **googleProductCategory** or **productType** - Category for benchmarks

### **MEDIUM PRIORITY:**
4. ✅ **salePrice.value** - Sale price (if applicable)
5. ✅ **condition** - Product condition (if mix of new/used)
6. ✅ **customLabel0-4** - Custom grouping (if used)

### **LOW PRIORITY:**
7. ✅ **shipping** - Shipping cost (if varies significantly)
8. ✅ **color**, **size**, **material** - Product attributes (if relevant)

---

## 🔍 **Next Steps**

1. **Run CHECK_GMC_COLUMNS.py script** to see actual columns in your data
2. **Check data quality:**
   - Non-null counts for each field
   - Unique value counts
   - Sample values
3. **Identify which fields are actually available** in your specific GMC account
4. **Extract high-priority fields** (price, availability, category)
5. **Add to COS Drivers model** if correlation with Actual_COS is significant

---

## 📊 **Expected Columns After Flattening**

When GMC API data is flattened using `flatten_dict()`, nested structures become dot-separated columns. Expected column names:

- `offerId`
- `title`
- `description`
- `link`
- `imageLink`
- `contentLanguage`
- `targetCountry`
- `channel`
- `price.value` (or `price_value`)
- `price.currency` (or `price_currency`)
- `salePrice.value`
- `salePrice.currency`
- `availability`
- `availabilityDate`
- `condition`
- `brand`
- `googleProductCategory`
- `productType`
- `gtin`
- `mpn`
- `customLabel0`
- `customLabel1`
- `customLabel2`
- `customLabel3`
- `customLabel4`
- `shipping` (may be array, flattened differently)
- `shippingWeight.value`
- `shippingWeight.unit`
- `color`
- `size`
- `material`
- `pattern`
- ... (and more)

**Note:** Actual column names depend on how `flatten_dict()` handles the structure and what the API actually returns.
