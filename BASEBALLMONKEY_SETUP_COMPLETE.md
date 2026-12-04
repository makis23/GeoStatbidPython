# BaseballMonkey Integration - Setup Complete ✅

## What Has Been Done

### 1. ✅ Margin CSV Created
- **File**: `BaseballMonkey Margin.csv`
- **Format**: Brand-level average margins (120 unique brands)
- **Location**: `C:\Users\User\Documents\GeoStatbidPython\`
- **Status**: Ready to use

### 2. ✅ Main Script Updated
The following changes were made to `COS_OVERSEND_UNDERSPEND_ANALYZER.py`:

#### Added Margin File Path
```python
BASEBALLMONKEY_MARGIN_FILE = BASE_DIR / "BaseballMonkey Margin.csv"
```

#### Added Client Configuration (with placeholder IDs)
```python
"BaseballMonkey": {
    "merchant_id": "TBD",  # TODO: Get from GMC Settings > Account Information
    "customer_id": "TBD",  # TODO: Get from Google Ads Account Settings
    "ga4_id": "TBD"  # TODO: Get from GA4 Admin > Property Settings
}
```

#### Added to Margin Loading Function
```python
# Load BaseballMonkey
if BASEBALLMONKEY_MARGIN_FILE.exists():
    df_bm = load_margin_data(BASEBALLMONKEY_MARGIN_FILE, "BaseballMonkey")
    if not df_bm.empty:
        margin_data["BaseballMonkey"] = df_bm
```

## What's Needed Next

### 1. ⚠️ Get API IDs
You need to provide the three API IDs for BaseballMonkey:

1. **GMC Merchant ID**
   - Location: Google Merchant Center → Settings → Account Information
   - Format: Numeric (e.g., `386771`)

2. **Google Ads Customer ID**
   - Location: Google Ads → Account Settings → Account ID
   - Format: Numeric with or without dashes (e.g., `215-382-554` or `215382554`)

3. **GA4 Property ID**
   - Location: GA4 → Admin → Property Settings → Property ID
   - Format: Numeric (e.g., `320154992`)

### 2. Update CLIENT_IDS Dictionary
Once you have the IDs, update the `CLIENT_IDS` dictionary in `COS_OVERSEND_UNDERSPEND_ANALYZER.py`:

```python
"BaseballMonkey": {
    "merchant_id": "YOUR_GMC_MERCHANT_ID",
    "customer_id": "YOUR_GOOGLE_ADS_CUSTOMER_ID",
    "ga4_id": "YOUR_GA4_PROPERTY_ID"
}
```

## Data Summary

From the processed raw data:
- **Total products**: 18,569
- **Unique brands**: 120
- **Cost data coverage**: 81.3% (15,090 products)
- **Margin data coverage**: 100% (all products have calculated margins)
- **Average margin**: 51.72%
- **Median margin**: 49.95%
- **Invalid margins filtered**: 603 products (negative or >100%)

## Files Created

1. **`BaseballMonkey Margin.csv`** - Brand-level margins (main file)
2. **`BaseballMonkey Margin_ProductLevel.csv`** - Product-level margins (detailed)
3. **`PROCESS_BASEBALLMONKEY_MARGINS.py`** - Processing script
4. **`FIND_BASEBALLMONKEY_IDS.py`** - ID finder helper
5. **`BASEBALLMONKEY_INTEGRATION_GUIDE.md`** - Full integration guide

## Testing Steps

Once IDs are added:

1. **Test Margin Loading**
   ```python
   # The margin CSV should load automatically when running the main script
   # Check logs for: "✅ Loaded margin data for X client(s)"
   ```

2. **Test GMC Connection**
   - Run the main script with BaseballMonkey as client
   - Verify GMC product data is fetched

3. **Test Google Ads Connection**
   - Verify shopping performance data is retrieved
   - Check for cost and conversion data

4. **Test GA4 Connection**
   - Verify revenue and purchase data is fetched
   - Check date range compatibility

5. **Run Full Analysis**
   - Execute complete COS analysis
   - Review data quality scores
   - Check COS targets and recommendations

## Notes

- The margin CSV uses **brand-level averages** (matching MyBinding format)
- Invalid margins (negative or >100%) are filtered out in brand-level aggregation
- Some products (18.7%) don't have cost data - this is expected
- The script will automatically handle the margin CSV format

## Next Actions

1. ✅ Margin CSV created - **DONE**
2. ⏳ Get API IDs from BaseballMonkey accounts
3. ⏳ Update CLIENT_IDS with real IDs
4. ⏳ Test data fetching
5. ⏳ Run full COS analysis

Once you have the IDs, just update the `CLIENT_IDS` dictionary and you're ready to run the analysis!
