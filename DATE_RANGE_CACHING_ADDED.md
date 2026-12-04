# Date Range Caching Implementation

## Date: 2026-01-16

## Summary
Added comprehensive date range caching to ensure that examined dates are saved and not re-examined on subsequent script runs. This prevents redundant API calls and data processing.

## Changes Made

### 1. New Functions Added

#### `save_examined_date_range(client_label, start_date, end_date)`
- **Purpose**: Save the examined date range to client-specific cache metadata
- **Location**: Client-specific metadata file (e.g., `Daniel_House_Club_metadata.json`)
- **Storage Format**:
  ```json
  {
    "examined_date_range": {
      "start_date": "2022-05-23",
      "end_date": "2026-01-15",
      "last_updated": "2026-01-16"
    },
    "data_start_date": "2022-05-23",  // Backward compatibility
    "data_end_date": "2026-01-15"      // Backward compatibility
  }
  ```
- **Backward Compatibility**: Also saves to `data_start_date` and `data_end_date` for compatibility with existing code

#### `load_examined_date_range(client_label)`
- **Purpose**: Load the examined date range from client-specific cache metadata
- **Returns**: `Tuple[Optional[date], Optional[date]]` - (start_date, end_date) or (None, None)
- **Priority**:
  1. Checks `examined_date_range` (new format)
  2. Falls back to `data_start_date`/`data_end_date` (backward compatibility)
- **Logging**: Logs when date range is loaded

### 2. Updated `determine_oldest_available_date()`
- **Enhancement**: Now checks examined date range first (most reliable)
- **Priority Order**:
  1. Examined date range from client-specific metadata (NEW - most reliable)
  2. Client-specific cache metadata (backward compatibility)
  3. Global cache metadata (fallback)
  4. Maximum lookback days (default: ~5.5 years)

### 3. Updated `fetch_actual_performance_data()`
- **Enhancement**: Checks for cached examined date range before fetching
- **Logic**:
  - If cached examined date range exists: Use it and skip data fetch (use cached data)
  - If no cached examined date range: Determine oldest available date and fetch data
- **After Fetch**: Saves examined date range to cache (so next run uses cached data)

## How It Works

### First Run:
1. No cached examined date range found
2. Determines oldest available date from cache metadata or uses max lookback
3. Fetches data from APIs for date range
4. Saves examined date range to cache: `{start_date} to {end_date}`
5. Logs: `💾 Saved examined date range for {client_name}: {start_date} to {end_date}`

### Subsequent Runs:
1. Loads cached examined date range
2. Logs: `📅 Using cached examined date range for {client_name}: {start_date} to {end_date}`
3. Logs: `✅ Skipping data fetch - using cached data (dates already examined)`
4. Uses cached data (no API calls)
5. Skips saving date range (already cached)

## Benefits

1. **No Redundant API Calls**: Once dates are examined, they're cached and not re-fetched
2. **Faster Runs**: Subsequent runs use cached data instead of making API calls
3. **Consistent Date Ranges**: Same date range is used across runs (unless explicitly changed)
4. **Backward Compatible**: Works with existing cache metadata structure
5. **Client-Specific**: Each client has its own examined date range

## Cache File Location

- **Path**: `cache/{Client_Name}_metadata.json`
- **Example**: `cache/Daniel_House_Club_metadata.json`
- **Format**: JSON with `examined_date_range` object

## Example Cache Metadata

```json
{
  "examined_date_range": {
    "start_date": "2022-05-23",
    "end_date": "2026-01-15",
    "last_updated": "2026-01-16"
  },
  "data_start_date": "2022-05-23",
  "data_end_date": "2026-01-15",
  "ga4_data_start_date": "2022-05-23",
  "ga4_data_end_date": "2026-01-15"
}
```

## Log Messages

### First Run (No Cache):
```
📅 No cached examined date range found - will examine: 2020-07-26 to 2026-01-15
Date range: 2020-07-26 to 2026-01-15
(Using oldest available data: 2000 days ≈ 5.5 years)
💾 Saved examined date range for Daniel House Club: 2020-07-26 to 2026-01-15
   Next run will use cached data for this date range (no API calls needed)
```

### Subsequent Runs (With Cache):
```
📅 Using cached examined date range for Daniel House Club: 2020-07-26 to 2026-01-15
✅ Skipping data fetch - using cached data (dates already examined)
✅ Examined date range already cached - using cached data
```

## Manual Override

If you need to re-examine dates (e.g., to fetch more recent data):
1. Delete or modify the `examined_date_range` in the client's metadata file
2. Or delete the entire metadata file: `cache/{Client_Name}_metadata.json`
3. Next run will determine a new date range and fetch fresh data

## Next Steps

1. Run the script - it will save examined date ranges on first run
2. Re-run the script - it will use cached date ranges and skip API calls
3. Check cache metadata files to see saved date ranges
4. Monitor logs to confirm cached date ranges are being used
