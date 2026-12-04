"""
Diagnostic Script: Investigate Data Sparsity for Daniel House Club

This script analyzes why Daniel House Club has:
- Lower R² (43.1% vs 67.9%/59.9%)
- Fewer observations per brand (6.43 vs 27.5/47.9)
- Extreme data sparsity (99.975% filtered out)

It compares data structures across clients to identify root causes.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import logging
from datetime import datetime, timedelta

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import the COS analyzer functions
try:
    import sys
    sys.path.append(str(Path(__file__).parent))
    from COS_OVERSEND_UNDERSPEND_ANALYZER import fetch_actual_performance_data
    COS_ANALYZER_AVAILABLE = True
except ImportError as e:
    logger.warning(f"Could not import COS analyzer: {e}")
    COS_ANALYZER_AVAILABLE = False

# Client configurations (same as in COS_OVERSEND_UNDERSPEND_ANALYZER.py)
CLIENTS = {
    "Daniel House Club": {
        "merchant_id": "112090882",
        "customer_id": "7628371067",
        "ga4_id": "325627509"
    },
    "Simply Seattle": {
        "merchant_id": "112090882",
        "customer_id": "7628371067",
        "ga4_id": "338496321"
    },
    "GroveMade": {
        "merchant_id": "112090882",
        "customer_id": "7628371067",
        "ga4_id": None  # GroveMade uses Google Ads only
    }
}

def analyze_data_sparsity(client_name: str, joined_df: pd.DataFrame) -> dict:
    """
    Analyze data sparsity for a client.
    
    Returns dictionary with detailed statistics.
    """
    logger.info(f"\n{'='*80}")
    logger.info(f"ANALYZING DATA SPARSITY: {client_name}")
    logger.info(f"{'='*80}")
    
    stats = {
        'client_name': client_name,
        'total_rows': len(joined_df),
        'columns': list(joined_df.columns),
        'date_analysis': {},
        'spend_revenue_analysis': {},
        'brand_analysis': {},
        'filtering_impact': {}
    }
    
    # 1. Date Analysis
    if 'Date' in joined_df.columns:
        stats['date_analysis'] = {
            'unique_dates': joined_df['Date'].nunique(),
            'date_range': {
                'min': str(joined_df['Date'].min()),
                'max': str(joined_df['Date'].max())
            },
            'rows_with_date': joined_df['Date'].notna().sum(),
            'rows_without_date': joined_df['Date'].isna().sum()
        }
        logger.info(f"\n📅 DATE ANALYSIS:")
        logger.info(f"   Unique dates: {stats['date_analysis']['unique_dates']}")
        logger.info(f"   Date range: {stats['date_analysis']['date_range']['min']} to {stats['date_analysis']['date_range']['max']}")
        logger.info(f"   Rows with date: {stats['date_analysis']['rows_with_date']:,}")
        logger.info(f"   Rows without date: {stats['date_analysis']['rows_without_date']:,}")
    else:
        logger.warning("   ⚠️  No Date column found!")
        stats['date_analysis'] = {'error': 'No Date column'}
    
    # 2. Spend and Revenue Analysis
    spend_cols = ['Cost (USD)', 'Actual_Spend']
    revenue_cols = ['Conversion Value (USD)', 'GA4 Revenue', 'Actual_Revenue']
    
    spend_col = None
    revenue_col = None
    
    for col in spend_cols:
        if col in joined_df.columns:
            spend_col = col
            break
    
    for col in revenue_cols:
        if col in joined_df.columns:
            revenue_col = col
            break
    
    if spend_col and revenue_col:
        spend_data = pd.to_numeric(joined_df[spend_col], errors='coerce').fillna(0)
        revenue_data = pd.to_numeric(joined_df[revenue_col], errors='coerce').fillna(0)
        
        stats['spend_revenue_analysis'] = {
            'spend_col': spend_col,
            'revenue_col': revenue_col,
            'rows_with_spend': (spend_data > 0).sum(),
            'rows_with_zero_spend': (spend_data == 0).sum(),
            'rows_with_revenue': (revenue_data > 0).sum(),
            'rows_with_zero_revenue': (revenue_data == 0).sum(),
            'rows_with_both': ((spend_data > 0) & (revenue_data > 0)).sum(),
            'rows_with_spend_no_revenue': ((spend_data > 0) & (revenue_data == 0)).sum(),
            'rows_with_revenue_no_spend': ((spend_data == 0) & (revenue_data > 0)).sum(),
            'rows_with_neither': ((spend_data == 0) & (revenue_data == 0)).sum(),
            'spend_stats': {
                'mean': float(spend_data[spend_data > 0].mean()) if (spend_data > 0).any() else 0,
                'median': float(spend_data[spend_data > 0].median()) if (spend_data > 0).any() else 0,
                'total': float(spend_data.sum())
            },
            'revenue_stats': {
                'mean': float(revenue_data[revenue_data > 0].mean()) if (revenue_data > 0).any() else 0,
                'median': float(revenue_data[revenue_data > 0].median()) if (revenue_data > 0).any() else 0,
                'total': float(revenue_data.sum())
            }
        }
        
        logger.info(f"\n💰 SPEND & REVENUE ANALYSIS:")
        logger.info(f"   Spend column: {spend_col}")
        logger.info(f"   Revenue column: {revenue_col}")
        logger.info(f"   Rows with spend > 0: {stats['spend_revenue_analysis']['rows_with_spend']:,} ({100*stats['spend_revenue_analysis']['rows_with_spend']/len(joined_df):.2f}%)")
        logger.info(f"   Rows with revenue > 0: {stats['spend_revenue_analysis']['rows_with_revenue']:,} ({100*stats['spend_revenue_analysis']['rows_with_revenue']/len(joined_df):.2f}%)")
        logger.info(f"   Rows with BOTH spend > 0 AND revenue > 0: {stats['spend_revenue_analysis']['rows_with_both']:,} ({100*stats['spend_revenue_analysis']['rows_with_both']/len(joined_df):.2f}%)")
        logger.info(f"   Rows with spend > 0 but revenue = 0: {stats['spend_revenue_analysis']['rows_with_spend_no_revenue']:,} ({100*stats['spend_revenue_analysis']['rows_with_spend_no_revenue']/len(joined_df):.2f}%)")
        logger.info(f"   Rows with revenue > 0 but spend = 0: {stats['spend_revenue_analysis']['rows_with_revenue_no_spend']:,} ({100*stats['spend_revenue_analysis']['rows_with_revenue_no_spend']/len(joined_df):.2f}%)")
        logger.info(f"   Rows with neither (both = 0): {stats['spend_revenue_analysis']['rows_with_neither']:,} ({100*stats['spend_revenue_analysis']['rows_with_neither']/len(joined_df):.2f}%)")
        
        # Filtering impact
        valid_rows = stats['spend_revenue_analysis']['rows_with_both']
        retention_rate = (valid_rows / len(joined_df)) * 100 if len(joined_df) > 0 else 0
        
        stats['filtering_impact'] = {
            'raw_rows': len(joined_df),
            'valid_rows_after_filter': valid_rows,
            'retention_rate': retention_rate,
            'filtered_out': len(joined_df) - valid_rows,
            'filtered_out_pct': 100 - retention_rate
        }
        
        logger.info(f"\n🔍 FILTERING IMPACT:")
        logger.info(f"   Raw rows: {stats['filtering_impact']['raw_rows']:,}")
        logger.info(f"   Valid rows (spend > 0 AND revenue > 0): {stats['filtering_impact']['valid_rows_after_filter']:,}")
        logger.info(f"   Retention rate: {stats['filtering_impact']['retention_rate']:.4f}%")
        logger.info(f"   Filtered out: {stats['filtering_impact']['filtered_out']:,} ({stats['filtering_impact']['filtered_out_pct']:.2f}%)")
    else:
        logger.warning("   ⚠️  Missing spend or revenue columns!")
        stats['spend_revenue_analysis'] = {'error': 'Missing columns'}
    
    # 3. Brand Analysis
    brand_cols = ['Brand', 'brand', 'product.brand', 'title', 'Product Title', 'Product Name']
    brand_col = None
    
    for col in brand_cols:
        if col in joined_df.columns:
            brand_col = col
            break
    
    if brand_col:
        unique_brands = joined_df[brand_col].nunique()
        rows_per_brand = joined_df.groupby(brand_col).size()
        
        # Count brands by data availability
        if spend_col and revenue_col:
            spend_data = pd.to_numeric(joined_df[spend_col], errors='coerce').fillna(0)
            revenue_data = pd.to_numeric(joined_df[revenue_col], errors='coerce').fillna(0)
            
            brands_with_both = joined_df[
                (spend_data > 0) & (revenue_data > 0)
            ][brand_col].nunique()
            
            brands_with_spend = joined_df[spend_data > 0][brand_col].nunique()
            brands_with_revenue = joined_df[revenue_data > 0][brand_col].nunique()
        else:
            brands_with_both = unique_brands
            brands_with_spend = unique_brands
            brands_with_revenue = unique_brands
        
        stats['brand_analysis'] = {
            'brand_col': brand_col,
            'unique_brands': unique_brands,
            'brands_with_spend': brands_with_spend,
            'brands_with_revenue': brands_with_revenue,
            'brands_with_both': brands_with_both,
            'rows_per_brand': {
                'min': int(rows_per_brand.min()),
                'max': int(rows_per_brand.max()),
                'mean': float(rows_per_brand.mean()),
                'median': float(rows_per_brand.median())
            }
        }
        
        logger.info(f"\n🏷️  BRAND ANALYSIS:")
        logger.info(f"   Brand column: {brand_col}")
        logger.info(f"   Unique brands: {stats['brand_analysis']['unique_brands']}")
        logger.info(f"   Brands with spend > 0: {stats['brand_analysis']['brands_with_spend']}")
        logger.info(f"   Brands with revenue > 0: {stats['brand_analysis']['brands_with_revenue']}")
        logger.info(f"   Brands with BOTH spend > 0 AND revenue > 0: {stats['brand_analysis']['brands_with_both']}")
        logger.info(f"   Rows per brand: min={stats['brand_analysis']['rows_per_brand']['min']}, max={stats['brand_analysis']['rows_per_brand']['max']}, mean={stats['brand_analysis']['rows_per_brand']['mean']:.1f}, median={stats['brand_analysis']['rows_per_brand']['median']:.1f}")
    else:
        logger.warning("   ⚠️  No brand column found!")
        stats['brand_analysis'] = {'error': 'No brand column'}
    
    # 4. Date + Brand Analysis (if both available)
    if 'Date' in joined_df.columns and brand_col and spend_col and revenue_col:
        spend_data = pd.to_numeric(joined_df[spend_col], errors='coerce').fillna(0)
        revenue_data = pd.to_numeric(joined_df[revenue_col], errors='coerce').fillna(0)
        
        # Count unique brand+date combinations
        brand_date_combos = joined_df.groupby([brand_col, 'Date']).size()
        valid_brand_date_combos = joined_df[
            (spend_data > 0) & (revenue_data > 0)
        ].groupby([brand_col, 'Date']).size()
        
        # Count dates per brand
        dates_per_brand = joined_df.groupby(brand_col)['Date'].nunique()
        valid_dates_per_brand = joined_df[
            (spend_data > 0) & (revenue_data > 0)
        ].groupby(brand_col)['Date'].nunique()
        
        stats['brand_date_analysis'] = {
            'total_brand_date_combos': len(brand_date_combos),
            'valid_brand_date_combos': len(valid_brand_date_combos),
            'dates_per_brand': {
                'min': int(dates_per_brand.min()),
                'max': int(dates_per_brand.max()),
                'mean': float(dates_per_brand.mean()),
                'median': float(dates_per_brand.median())
            },
            'valid_dates_per_brand': {
                'min': int(valid_dates_per_brand.min()) if len(valid_dates_per_brand) > 0 else 0,
                'max': int(valid_dates_per_brand.max()) if len(valid_dates_per_brand) > 0 else 0,
                'mean': float(valid_dates_per_brand.mean()) if len(valid_dates_per_brand) > 0 else 0,
                'median': float(valid_dates_per_brand.median()) if len(valid_dates_per_brand) > 0 else 0
            },
            'brands_with_multiple_dates': (dates_per_brand > 1).sum(),
            'brands_with_multiple_valid_dates': (valid_dates_per_brand > 1).sum() if len(valid_dates_per_brand) > 0 else 0
        }
        
        logger.info(f"\n📅 BRAND + DATE ANALYSIS:")
        logger.info(f"   Total brand+date combinations: {stats['brand_date_analysis']['total_brand_date_combos']:,}")
        logger.info(f"   Valid brand+date combinations (spend > 0 AND revenue > 0): {stats['brand_date_analysis']['valid_brand_date_combos']:,}")
        logger.info(f"   Dates per brand (all data): min={stats['brand_date_analysis']['dates_per_brand']['min']}, max={stats['brand_date_analysis']['dates_per_brand']['max']}, mean={stats['brand_date_analysis']['dates_per_brand']['mean']:.1f}")
        logger.info(f"   Valid dates per brand: min={stats['brand_date_analysis']['valid_dates_per_brand']['min']}, max={stats['brand_date_analysis']['valid_dates_per_brand']['max']}, mean={stats['brand_date_analysis']['valid_dates_per_brand']['mean']:.1f}")
        logger.info(f"   Brands with >1 date: {stats['brand_date_analysis']['brands_with_multiple_dates']}")
        logger.info(f"   Brands with >1 valid date: {stats['brand_date_analysis']['brands_with_multiple_valid_dates']}")
    
    return stats

def fetch_and_analyze_client(client_name: str, config: dict) -> dict:
    """Fetch data for a client and analyze sparsity."""
    logger.info(f"\n{'='*80}")
    logger.info(f"FETCHING DATA FOR: {client_name}")
    logger.info(f"{'='*80}")
    
    try:
        # Use the same data fetching function as COS analyzer
        if not COS_ANALYZER_AVAILABLE:
            logger.error("COS analyzer not available - cannot fetch data")
            return None
        
        logger.info("Fetching actual performance data (using COS analyzer function)...")
        joined_df = fetch_actual_performance_data(client_name)
        logger.info(f"   Fetched {len(joined_df)} rows")
        
        if joined_df.empty:
            logger.warning(f"   ⚠️  No data returned for {client_name}")
            return None
        
        # Analyze sparsity
        stats = analyze_data_sparsity(client_name, joined_df)
        stats['raw_data_shape'] = joined_df.shape
        stats['raw_data_columns'] = list(joined_df.columns)
        
        return stats
        
    except Exception as e:
        logger.error(f"Error analyzing {client_name}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None

def compare_clients(all_stats: dict):
    """Compare statistics across all clients."""
    logger.info(f"\n{'='*80}")
    logger.info("COMPARISON ACROSS CLIENTS")
    logger.info(f"{'='*80}")
    
    # Create comparison DataFrame
    comparison_data = []
    
    for client_name, stats in all_stats.items():
        if stats is None:
            continue
        
        row = {
            'Client': client_name,
            'Raw_Rows': stats.get('total_rows', 0),
            'Valid_Rows': stats.get('filtering_impact', {}).get('valid_rows_after_filter', 0),
            'Retention_Rate_%': stats.get('filtering_impact', {}).get('retention_rate', 0),
            'Unique_Brands': stats.get('brand_analysis', {}).get('unique_brands', 0),
            'Brands_with_Both': stats.get('brand_analysis', {}).get('brands_with_both', 0),
            'Mean_Rows_per_Brand': stats.get('brand_analysis', {}).get('rows_per_brand', {}).get('mean', 0),
            'Unique_Dates': stats.get('date_analysis', {}).get('unique_dates', 0),
            'Rows_with_Spend': stats.get('spend_revenue_analysis', {}).get('rows_with_spend', 0),
            'Rows_with_Revenue': stats.get('spend_revenue_analysis', {}).get('rows_with_revenue', 0),
            'Rows_with_Both': stats.get('spend_revenue_analysis', {}).get('rows_with_both', 0),
            'Rows_Spend_No_Revenue': stats.get('spend_revenue_analysis', {}).get('rows_with_spend_no_revenue', 0),
            'Rows_Revenue_No_Spend': stats.get('spend_revenue_analysis', {}).get('rows_with_revenue_no_spend', 0),
            'Rows_Neither': stats.get('spend_revenue_analysis', {}).get('rows_with_neither', 0)
        }
        comparison_data.append(row)
    
    if comparison_data:
        comparison_df = pd.DataFrame(comparison_data)
        
        logger.info("\n📊 COMPARISON TABLE:")
        logger.info("\n" + comparison_df.to_string(index=False))
        
        # Save to Excel
        output_file = Path(__file__).parent / "results" / "COS_Analysis" / f"Data_Sparsity_Comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        output_file.parent.mkdir(parents=True, exist_ok=True)
        comparison_df.to_excel(output_file, index=False, engine='openpyxl')
        logger.info(f"\n✅ Saved comparison to: {output_file}")
        
        return comparison_df
    else:
        logger.warning("No data to compare")
        return None

def main():
    """Main function to run diagnostic analysis."""
    logger.info("="*80)
    logger.info("DATA SPARSITY DIAGNOSTIC TOOL")
    logger.info("="*80)
    logger.info("This script investigates why Daniel House Club has:")
    logger.info("  - Lower R² (43.1% vs 67.9%/59.9%)")
    logger.info("  - Fewer observations per brand (6.43 vs 27.5/47.9)")
    logger.info("  - Extreme data sparsity (99.975% filtered out)")
    logger.info("="*80)
    
    all_stats = {}
    
    # Analyze each client
    for client_name, config in CLIENTS.items():
        stats = fetch_and_analyze_client(client_name, config)
        if stats:
            all_stats[client_name] = stats
    
    # Compare clients
    if len(all_stats) > 1:
        comparison_df = compare_clients(all_stats)
        
        # Generate summary report
        logger.info(f"\n{'='*80}")
        logger.info("SUMMARY FINDINGS")
        logger.info(f"{'='*80}")
        
        if 'Daniel House Club' in all_stats:
            dhc_stats = all_stats['Daniel House Club']
            logger.info("\n🔍 KEY FINDINGS FOR DANIEL HOUSE CLUB:")
            logger.info(f"   Retention rate: {dhc_stats.get('filtering_impact', {}).get('retention_rate', 0):.4f}%")
            logger.info(f"   Valid rows: {dhc_stats.get('filtering_impact', {}).get('valid_rows_after_filter', 0):,} out of {dhc_stats.get('filtering_impact', {}).get('raw_rows', 0):,}")
            logger.info(f"   Rows with spend but no revenue: {dhc_stats.get('spend_revenue_analysis', {}).get('rows_with_spend_no_revenue', 0):,}")
            logger.info(f"   Rows with revenue but no spend: {dhc_stats.get('spend_revenue_analysis', {}).get('rows_with_revenue_no_spend', 0):,}")
            logger.info(f"   Rows with neither: {dhc_stats.get('spend_revenue_analysis', {}).get('rows_with_neither', 0):,}")
    
    logger.info("\n✅ Diagnostic analysis complete!")
    logger.info("="*80)

if __name__ == "__main__":
    main()
