# HockeyMonkeyCA Integration Guide

**Date:** 2026-01-22  
**Status:** ✅ **INTEGRATED**

---

## ✅ **INTEGRATION COMPLETE**

HockeyMonkeyCA has been integrated into the main COS analyzer script following the same process as BaseballMonkey.

---

## 📋 **WHAT WAS DONE**

### **1. Created Processing Script**
- ✅ **`PROCESS_HOCKEYMONKEYCA_MARGINS.py`**
  - Reads `hockeymonkeyca_rawdata.txt` (tab-separated with quotes)
  - Extracts cost, price, and margin data
  - Calculates margins: `Margin = (Price - Cost) / Price * 100`
  - Handles existing margin column (converts from decimal to percentage if needed)
  - Creates brand-level and product-level margin CSVs
  - Filters invalid margins (negative or >100%)

### **2. Integrated into Main Script**
- ✅ **Added to `COS_OVERSEND_UNDERSPEND_ANALYZER.py`:**
  - `HOCKEYMONKEYCA_MARGIN_FILE` path definition
  - `HockeyMonkeyCA` added to `CLIENT_IDS` dictionary:
    - `merchant_id`: "123140838"
    - `customer_id`: "7378211911"
    - `ga4_id`: "314721579"
  - `create_hockeymonkeyca_margin_csv_auto()` function
  - Auto-creation logic in `load_all_margin_data()`

### **3. Standalone Operation**
- ✅ **The main script can now:**
  - Automatically detect if `HockeyMonkeyCA Margin.csv` exists
  - If not found, automatically create it from `hockeymonkeyca_rawdata.txt`
  - Process HockeyMonkeyCA through the full COS analysis pipeline
  - No need to run `PROCESS_HOCKEYMONKEYCA_MARGINS.py` separately

---

## 📊 **DATA STRUCTURE**

### **Raw Data File:**
- **File:** `hockeymonkeyca_rawdata.txt`
- **Format:** Tab-separated with quotes
- **Key Columns:**
  - `cost`: Product cost
  - `price`: Regular price
  - `sale_price`: Sale price (if available)
  - `margin`: Existing margin (if available)
  - `brand`: Brand name
  - `title`: Product title
  - `product_name`: Product name
  - `sku`: SKU identifier

### **Margin CSV Output:**
- **Brand-Level:** `HockeyMonkeyCA Margin.csv`
  - Columns: `Brand`, `Margin_Pct`
  - Average margin per brand
- **Product-Level:** `HockeyMonkeyCA Margin_ProductLevel.csv`
  - Columns: `Brand`, `Margin_Pct`
  - Individual product margins

---

## 🔧 **USAGE**

### **Option 1: Run Main Script (Recommended)**
The main script will automatically create the margin CSV if it doesn't exist:

```python
# Just run the main analyzer - it will auto-create the margin CSV
python COS_OVERSEND_UNDERSPEND_ANALYZER.py
```

### **Option 2: Run Processing Script Separately**
If you want to create/update the margin CSV manually:

```python
python PROCESS_HOCKEYMONKEYCA_MARGINS.py
```

---

## 📝 **CLIENT CONFIGURATION**

### **Client IDs (from ALLCLIENTS.py):**
```python
"HockeyMonkeyCA": {
    "merchant_id": "123140838",
    "customer_id": "7378211911",
    "ga4_id": "314721579"
}
```

### **File Paths:**
- **Raw Data:** `C:\Users\User\Documents\GeoStatbidPython\hockeymonkeyca_rawdata.txt`
- **Margin CSV:** `C:\Users\User\Documents\GeoStatbidPython\HockeyMonkeyCA Margin.csv`
- **Product-Level CSV:** `C:\Users\User\Documents\GeoStatbidPython\HockeyMonkeyCA Margin_ProductLevel.csv`

---

## ✅ **VERIFICATION**

### **To Verify Integration:**
1. Run the main COS analyzer script
2. Check logs for: `"HockeyMonkeyCA margin CSV not found - creating from raw data..."`
3. Check logs for: `"✅ Created HockeyMonkeyCA margin CSV"`
4. Verify file exists: `HockeyMonkeyCA Margin.csv`
5. Run full analysis for HockeyMonkeyCA

### **Expected Behavior:**
- Main script automatically creates margin CSV if missing
- Margin CSV contains brand-level average margins
- All brands have valid margins (0-100%)
- Full COS analysis runs successfully for HockeyMonkeyCA

---

## 📊 **MARGIN CALCULATION**

### **Formula:**
```
Margin % = (Price - Cost) / Price × 100
```

### **Priority:**
1. Use `sale_price` if available
2. Otherwise use `price`
3. Calculate from cost and price if margin column not available
4. Use existing margin column if available (convert from decimal to percentage if needed)

### **Validation:**
- Filters out negative margins
- Filters out margins >100%
- Removes duplicates (by SKU)
- Groups by brand for brand-level averages

---

## 🎯 **NEXT STEPS**

1. **Test Integration:**
   - Run the main COS analyzer for HockeyMonkeyCA
   - Verify margin CSV is created automatically
   - Check that all brands have valid margins

2. **Run Full Analysis:**
   - The main script will now process HockeyMonkeyCA through:
     - Margin data loading
     - COS target calculation
     - Actual performance data fetching (GMC, Google Ads, GA4)
     - Statistical analysis
     - Report generation

3. **Monitor Results:**
   - Check reliability metrics tracking
   - Review generated reports
   - Verify data quality

---

## 📁 **FILES CREATED/MODIFIED**

1. ✅ **`PROCESS_HOCKEYMONKEYCA_MARGINS.py`** (NEW)
   - Standalone script to process raw data

2. ✅ **`COS_OVERSEND_UNDERSPEND_ANALYZER.py`** (MODIFIED)
   - Added HockeyMonkeyCA configuration
   - Added auto-creation function
   - Integrated into margin loading

3. ✅ **`HOCKEYMONKEYCA_INTEGRATION_GUIDE.md`** (NEW)
   - This documentation file

---

**Status:** ✅ **READY FOR USE**  
**HockeyMonkeyCA is now fully integrated and will be processed automatically by the main script**
