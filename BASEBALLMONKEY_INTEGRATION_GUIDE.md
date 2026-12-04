# BaseballMonkey Integration Guide

## Overview
This guide explains how to integrate BaseballMonkey into the COS Overspend/Underspend Analyzer, following the same process used for other clients (Daniel House Club, Simply Seattle, GroveMade, MyBinding).

## Step 1: Process Raw Data to Create Margin CSV

Run the margin processing script:
```python
%runfile C:/Users/User/Documents/GeoStatbidPython/PROCESS_BASEBALLMONKEY_MARGINS.py --wdir
```

This will create:
- `BaseballMonkey Margin.csv` - Brand-level average margins (main file)
- `BaseballMonkey Margin_ProductLevel.csv` - Product-level margins (detailed)

**Output Format:**
- `Brand` - Product brand name
- `Margin_Pct` - Margin percentage (0-100)

## Step 2: Get BaseballMonkey API IDs

You'll need three IDs:

1. **Google Merchant Center (GMC) Merchant ID**
   - Location: GMC Settings > Account Information
   - Format: Numeric (e.g., 386771)

2. **Google Ads Customer ID**
   - Location: Google Ads Account Settings
   - Format: Numeric with dashes (e.g., 215-382-554) or without

3. **Google Analytics 4 (GA4) Property ID**
   - Location: GA4 Admin > Property Settings
   - Format: Numeric (e.g., 320154992)

## Step 3: Add to Main Script Configuration

In `COS_OVERSEND_UNDERSPEND_ANALYZER.py`, add BaseballMonkey configuration:

### 3.1 Add Client Configuration
Find where client configurations are stored (likely in a dictionary or config file) and add:

```python
BASEBALLMONKEY_CONFIG = {
    'client_name': 'BaseballMonkey',
    'merchant_id': 'YOUR_GMC_MERCHANT_ID',
    'customer_id': 'YOUR_GOOGLE_ADS_CUSTOMER_ID',
    'ga4_id': 'YOUR_GA4_PROPERTY_ID',
    'margin_csv': 'BaseballMonkey Margin.csv'
}
```

### 3.2 Update Margin Loading Function
The `load_margin_data()` function should already handle the CSV format automatically. Verify it can read:
- Format: `Brand, Margin_Pct`
- File location: Same directory as script or specified path

### 3.3 Add to Client List
Add 'BaseballMonkey' to the list of clients that the script processes.

## Step 4: Test Data Fetching

Before running the full analysis, test each data source:

### 4.1 Test GMC Connection
```python
# Test GMC product data
gmc_data = fetch_gmc_products_standalone(
    merchant_id=BASEBALLMONKEY_CONFIG['merchant_id'],
    use_cache=True,
    client_label='BaseballMonkey'
)
print(f"GMC products: {len(gmc_data)} rows")
```

### 4.2 Test Google Ads Connection
```python
# Test Google Ads shopping performance
ads_data = fetch_google_ads_shopping_performance_standalone(
    customer_id=BASEBALLMONKEY_CONFIG['customer_id'],
    config=load_oauth_config(),
    access_token=fetch_access_token(load_oauth_config()),
    start_date=date(2023, 1, 1),
    end_date=date.today(),
    use_cache=True,
    client_label='BaseballMonkey'
)
print(f"Google Ads data: {len(ads_data)} rows")
```

### 4.3 Test GA4 Connection
```python
# Test GA4 product data
ga4_client = ga4_authenticate_standalone()
ga4_data = fetch_ga4_product_data_standalone(
    ga4_id=BASEBALLMONKEY_CONFIG['ga4_id'],
    client=ga4_client,
    start_date=date(2023, 1, 1),
    end_date=date.today(),
    use_cache=True,
    client_label='BaseballMonkey'
)
print(f"GA4 data: {len(ga4_data)} rows")
```

## Step 5: Run Full COS Analysis

Once all connections are verified, run the main script with BaseballMonkey as the client:

```python
# In the main script execution
client_name = 'BaseballMonkey'
# ... rest of analysis
```

## Data Quality Notes

From the raw data analysis:
- **Total products**: 18,569
- **Cost data coverage**: 81.3% (15,090 products have cost data)
- **Margin data coverage**: 100% (all products have margin calculated)
- **Unique brands**: 119
- **Average margin**: ~51.7%
- **Categories**: 18 main categories (Equipment, Apparel, etc.)

## Expected Output

After integration, you should get:
1. **Margin CSV** - Brand-level margins loaded
2. **GMC Product Data** - Product catalog with categories
3. **Google Ads Performance** - Cost, clicks, conversions by product
4. **GA4 Revenue Data** - Revenue and purchase data
5. **COS Analysis Report** - Similar to other clients with:
   - Actual vs Target COS
   - Overspend/Underspend analysis
   - Brand-level recommendations
   - ML-optimized COS targets

## Troubleshooting

### Issue: Margin CSV not loading
- Check file path and format
- Verify CSV has `Brand` and `Margin_Pct` columns
- Check for encoding issues (should be UTF-8)

### Issue: API connection failures
- Verify IDs are correct
- Check API credentials and permissions
- Review authentication setup (OAuth tokens, service accounts)

### Issue: Data quality issues
- Some products may have missing cost data (81.3% coverage)
- Invalid margins (negative or >100%) are filtered out
- Brand-level aggregation uses only valid margins

## Next Steps After Integration

1. **Review margin data** - Verify brand-level margins make sense
2. **Check data quality score** - Compare to other clients
3. **Validate COS targets** - Ensure recommendations are reasonable
4. **Test with change history** - Once available, integrate changelog data
5. **Refine ML models** - Adjust based on BaseballMonkey's data patterns

## Files Created

- `PROCESS_BASEBALLMONKEY_MARGINS.py` - Processes raw data to margin CSV
- `FIND_BASEBALLMONKEY_IDS.py` - Helper to find/configure API IDs
- `BaseballMonkey Margin.csv` - Brand-level margins (main file)
- `BaseballMonkey Margin_ProductLevel.csv` - Product-level margins (detailed)
