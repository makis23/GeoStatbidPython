# Data Sparsity Diagnostic Tool

## Purpose

This diagnostic script investigates why **Daniel House Club** has:
- **Lower R²** (43.1% vs 67.9% for GroveMade, 59.9% for Simply Seattle)
- **Fewer observations per brand** (mean 6.43 vs 27.5 for GroveMade, 47.9 for Simply Seattle)
- **Extreme data sparsity** (99.975% of raw data gets filtered out)

## How to Run

```bash
cd C:\Users\User\Documents\GeoStatbidPython
python DIAGNOSE_DANIEL_HOUSE_CLUB_DATA_SPARSITY.py
```

## What It Does

The script will:

1. **Fetch raw data** for all three clients:
   - Daniel House Club
   - Simply Seattle
   - GroveMade

2. **Analyze data sparsity** for each client:
   - Total raw rows
   - Rows with spend > 0
   - Rows with revenue > 0
   - Rows with BOTH spend > 0 AND revenue > 0 (valid observations)
   - Retention rate (valid rows / raw rows)
   - Brand analysis (unique brands, rows per brand)
   - Date analysis (unique dates, date range)
   - Brand + Date combinations

3. **Compare across clients**:
   - Creates a comparison table
   - Identifies key differences
   - Saves results to Excel

4. **Generate summary findings**:
   - Explains why Daniel House Club has lower R²
   - Identifies root causes of data sparsity
   - Provides recommendations

## Output Files

The script generates:

1. **Console output**: Detailed analysis for each client
2. **Excel file**: `results/COS_Analysis/Data_Sparsity_Comparison_YYYYMMDD_HHMMSS.xlsx`
   - Comparison table across all clients
   - Key metrics side-by-side

## Expected Findings

Based on the investigation, we expect to find:

### Daniel House Club
- **Retention rate**: ~0.025% (527 valid rows out of 2.1M raw rows)
- **Rows with spend but no revenue**: High count (attribution issues?)
- **Rows with revenue but no spend**: Lower count
- **Rows with neither**: Very high count (99.975%)
- **Fewer unique dates with valid data**: 345 vs 638/608 for others

### GroveMade & Simply Seattle
- **Retention rate**: Much higher (1.77% and 0.15% respectively)
- **More valid brand+date combinations**: Better data density
- **More observations per brand**: 27.5 and 47.9 vs 6.43

## Key Metrics Analyzed

### 1. Data Sparsity Metrics
- **Retention Rate**: % of raw rows that pass filtering (spend > 0 AND revenue > 0)
- **Rows with spend but no revenue**: Potential attribution/tracking issues
- **Rows with revenue but no spend**: Organic/other channel revenue
- **Rows with neither**: Inactive products/dates

### 2. Brand-Level Metrics
- **Unique brands**: Total number of brands in data
- **Brands with valid data**: Brands with spend > 0 AND revenue > 0
- **Rows per brand**: Distribution (min, max, mean, median)
- **Brands with multiple dates**: Brands with time series data

### 3. Date-Level Metrics
- **Unique dates**: Total number of dates in data
- **Date range**: Min and max dates
- **Dates per brand**: How many dates each brand has data for
- **Valid dates per brand**: How many dates each brand has valid (spend+revenue) data

### 4. Brand+Date Combinations
- **Total combinations**: All brand+date pairs
- **Valid combinations**: Brand+date pairs with spend > 0 AND revenue > 0
- **Retention rate**: Valid / Total combinations

## Interpretation Guide

### High Retention Rate (>1%)
- **Good**: Data is dense, most rows have both spend and revenue
- **Example**: GroveMade (1.77%)

### Low Retention Rate (<0.1%)
- **Concerning**: Most rows get filtered out
- **Possible causes**:
  - Very granular data (product-level instead of brand-level)
  - Sparse advertising (brands only active on some dates)
  - Data quality issues (missing revenue attribution)
- **Example**: Daniel House Club (0.025%)

### Very Low Observations Per Brand (<10)
- **Concerning**: Not enough data for brand-specific models
- **Impact**: Most brands use global fallback model
- **Example**: Daniel House Club (mean 6.43)

### High Observations Per Brand (>20)
- **Good**: Sufficient data for brand-specific models
- **Impact**: Better R², more reliable insights
- **Example**: Simply Seattle (mean 47.9)

## Recommendations Based on Results

### If Retention Rate is Very Low (<0.1%)
1. **Investigate data structure**: Is data too granular?
2. **Check attribution**: Are revenue values missing?
3. **Consider aggregation**: Weekly/monthly instead of daily?
4. **Focus on reliable brands**: Only analyze brands with ≥8 observations

### If Observations Per Brand is Low (<10)
1. **Extend date range**: Collect more historical data
2. **Aggregate by category**: Group similar brands together
3. **Use global model**: Accept that brand-specific models aren't feasible
4. **Acknowledge limitations**: Lower R² is expected with sparse data

## Troubleshooting

### Import Errors
If you get import errors:
```python
# Make sure you're in the right directory
cd C:\Users\User\Documents\GeoStatbidPython

# Check if COS_OVERSEND_UNDERSPEND_ANALYZER.py exists
dir COS_OVERSEND_UNDERSPEND_ANALYZER.py
```

### No Data Returned
If a client returns no data:
- Check if client IDs are correct in the script
- Verify API credentials are set up
- Check cache files in `cache/` directory

### Memory Issues
If script runs out of memory:
- Process one client at a time
- Use `use_cache=True` to avoid re-fetching
- Clear cache if it's too large

## Next Steps After Running

1. **Review the Excel comparison table** to see side-by-side metrics
2. **Check console output** for detailed analysis per client
3. **Identify root causes** of data sparsity for Daniel House Club
4. **Implement recommendations** based on findings:
   - Adjust data extraction/aggregation if needed
   - Focus analysis on reliable brands
   - Consider alternative modeling strategies

## Related Files

- `DANIEL_HOUSE_CLUB_DATA_INVESTIGATION.md`: Initial investigation findings
- `COS_OVERSEND_UNDERSPEND_ANALYZER.py`: Main COS analysis script
- `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`: Data fetching module
