# Client IDs Configuration

## Found Client IDs (from ALLCLIENTS.py)

### Daniel House Club
```python
{
    "name": "Daniel House Club",
    "merchant_id": "528306214",      # GMC Merchant ID
    "customer_id": "8879181709",     # Google Ads Customer ID
    "ga4_id": "341449667"            # GA4 Property ID
}
```

### Simply Seattle
```python
{
    "name": "Simply Seattle",
    "merchant_id": "145364643",      # GMC Merchant ID
    "customer_id": "2230355745",     # Google Ads Customer ID
    "ga4_id": "314888812"            # GA4 Property ID
}
```

## Usage in COS Analyzer

These IDs can be used with the existing functions in `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`:

1. **Fetch Google Ads Data**: `fetch_google_ads_shopping_performance()`
   - Requires: `customer_id` (Google Ads Customer ID)

2. **Fetch GA4 Data**: `fetch_ga4_product_data()`
   - Requires: `ga4_id` (GA4 Property ID)

3. **Fetch GMC Data**: `fetch_gmc_products()`
   - Requires: `merchant_id` (GMC Merchant ID)

## Next: Add These to COS Analyzer Script

The script needs to:
1. Use these IDs to fetch actual performance data
2. Aggregate by brand (using GMC `brand` field)
3. Calculate actual COS per brand
4. Compare with target COS
