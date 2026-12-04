# Date and Joined Data Caching Improvements

## Summary

Enhanced the caching system to ensure:
1. ✅ **Dates are saved and cached** after each fetch (Google Ads, GA4, joined data)
2. ✅ **Joined data is saved and cached** with date ranges
3. ✅ **Only new dates are processed** - existing cached dates are reused
4. ✅ **New dates are merged with existing cached data** - no duplicates, no data loss

## Changes Made

### 1. Google Ads Fetch Function (`fetch_google_ads_shopping_performance_standalone`)

**Before:**
- Saved dates to global cache metadata only
- Did not merge newly fetched data with existing cached data when fetching incremental dates

**After:**
- ✅ Merges newly fetched data with existing cached data when fetching only new dates
- ✅ Removes overlapping dates from cached data (uses new data instead)
- ✅ Saves full date range (start_date to end_date) in client-specific metadata
- ✅ Saves examined date range using `save_examined_date_range()`

**Key Logic:**
```python
# If we only fetched new dates (fetch_start > start_date), merge with cached data
if use_cache and fetch_start > start_date and "Date" in df.columns:
    existing_cached = load_cached_data("googleads_data", client_label)
    if existing_cached is not None and not existing_cached.empty:
        # Remove overlapping dates from cached data
        new_dates = set(df['Date'].dt.date.dropna().unique())
        existing_cached = existing_cached[~existing_cached['Date'].dt.date.isin(new_dates)].copy()
        # Combine cached and new data
        df = pd.concat([existing_cached, df], ignore_index=True)
        df = df.sort_values('Date').reset_index(drop=True)
```

### 2. GA4 Fetch Function (`fetch_ga4_product_data_standalone`)

**Before:**
- Saved dates to global cache metadata only
- Did not merge newly fetched data with existing cached data when fetching incremental dates

**After:**
- ✅ Merges newly fetched data with existing cached data when fetching only new dates
- ✅ Removes overlapping dates from cached data (uses new data instead)
- ✅ Saves full date range (start_date to end_date) in client-specific metadata
- ✅ Saves examined date range using `save_examined_date_range()`

**Key Logic:**
```python
# If we only fetched new dates (fetch_start > start_date), merge with cached data
if use_cache and fetch_start > start_date and "Date" in df.columns:
    existing_cached = load_cached_data("ga4_data", client_label)
    if existing_cached is not None and not existing_cached.empty:
        # Remove overlapping dates from cached data
        new_dates = set(df['Date'].dt.date.dropna().unique())
        existing_cached = existing_cached[~existing_cached['Date'].dt.date.isin(new_dates)].copy()
        # Combine cached and new data
        df = pd.concat([existing_cached, df], ignore_index=True)
        df = df.sort_values('Date').reset_index(drop=True)
```

### 3. Join Function (`join_gmc_googleads_with_ga4_standalone`)

**Already Implemented (Verified):**
- ✅ Checks for cached joined data first
- ✅ Identifies overlapping dates vs truly new dates
- ✅ Only processes new dates (filters Google Ads and GA4 to new dates only)
- ✅ Merges cached joined data with newly joined data
- ✅ Removes overlapping dates from cached data before merging
- ✅ Saves joined data with date ranges to client-specific metadata

**Key Logic:**
```python
# Check for cached joined data
cached_joined_df = load_cached_data("joined_data", client_label)
if cached_joined_df is not None and 'Date' in cached_joined_df.columns:
    cached_dates = set(cached_joined_df['Date'].dropna().unique())
    new_dates = set(googleads_df['Date'].dropna().unique())
    
    # Find overlapping and truly new dates
    overlapping_dates = new_dates & cached_dates
    truly_new_dates = new_dates - cached_dates
    
    if truly_new_dates:
        # Filter to only new dates
        googleads_df = googleads_df[googleads_df['Date'].isin(truly_new_dates)].copy()
        ga4_df = ga4_df[ga4_df['Date'].isin(truly_new_dates)].copy()
    
    # After joining new dates, merge with cached data
    if cached_joined_df is not None:
        # Remove overlapping dates from cached data
        joined_df_dates = set(joined_df['Date'].dt.date.dropna().unique())
        cached_joined_df = cached_joined_df[~cached_joined_df['Date'].dt.date.isin(joined_df_dates)].copy()
        # Combine cached and newly joined data
        combined_df = pd.concat([cached_joined_df, joined_df], ignore_index=True)
        joined_df = combined_df.sort_values('Date').reset_index(drop=True)
```

### 4. Date Range Saving (`save_examined_date_range`)

**Already Implemented (Verified):**
- ✅ Saves client-specific examined date ranges
- ✅ Called after fetching Google Ads data
- ✅ Called after fetching GA4 data
- ✅ Called after joining data (in `fetch_actual_performance_data`)

**Location:**
- `fetch_google_ads_shopping_performance_standalone`: Line 862
- `fetch_ga4_product_data_standalone`: Line 1006
- `fetch_actual_performance_data`: Line 4181

## Caching Flow

### First Run (No Cache)
1. Fetch Google Ads data for date range (start_date to end_date)
2. Save to cache with date range
3. Save examined date range (client-specific)
4. Fetch GA4 data for date range
5. Save to cache with date range
6. Save examined date range (client-specific)
7. Join GMC + Google Ads + GA4
8. Save joined data to cache with date range
9. Save examined date range (client-specific)

### Subsequent Run (Cache Exists)
1. Check cached joined data first
   - If coverage ≥95%, use cached data (skip all API calls)
   - If coverage <95%, continue to fetch missing dates
2. Check examined date range
   - If dates already examined, skip fetch
   - If new dates needed, fetch only new dates
3. Fetch Google Ads data (only new dates if cache exists)
   - Merge with existing cached data
   - Save full date range (start_date to end_date)
4. Fetch GA4 data (only new dates if cache exists)
   - Merge with existing cached data
   - Save full date range (start_date to end_date)
5. Join GMC + Google Ads + GA4
   - Only join new dates (filtered from Google Ads/GA4)
   - Merge with cached joined data
   - Save full joined data to cache

## Benefits

1. **Efficiency**: Only fetches and processes new dates, not entire date ranges
2. **Speed**: Reuses cached data for dates already processed
3. **Data Integrity**: Properly merges cached + new data without duplicates
4. **Date Tracking**: Client-specific date ranges ensure we know what dates have been examined
5. **Incremental Updates**: Can add new dates to existing cache without re-processing everything

## Verification

After running the analysis, check:
1. ✅ Logs show "Using cached data" for dates already examined
2. ✅ Logs show "Found X new dates to join" when new dates are available
3. ✅ Logs show "Merged with cached data" when merging incremental fetches
4. ✅ Cache files exist in `cache/` directory with client-specific names
5. ✅ Client-specific metadata files exist with date ranges
6. ✅ Joined data cache includes all dates (cached + newly joined)

## Files Modified

- `COS_OVERSEND_UNDERSPEND_ANALYZER.py`:
  - `fetch_google_ads_shopping_performance_standalone()`: Added merge logic for incremental dates
  - `fetch_ga4_product_data_standalone()`: Added merge logic for incremental dates
  - `join_gmc_googleads_with_ga4_standalone()`: Already had proper merge logic (verified)
  - `save_examined_date_range()`: Already implemented (verified)
  - `load_examined_date_range()`: Already implemented (verified)
