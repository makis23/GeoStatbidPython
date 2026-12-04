"""
Compare Weekly vs Monthly Aggregation for COS Analysis

This script runs the COS analysis with both weekly and monthly aggregation
and generates a comparison report showing which aggregation period works better.
"""

import sys
import os
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np

# Add parent directory to path to import COS_OVERSEND_UNDERSPEND_ANALYZER
sys.path.insert(0, str(Path(__file__).parent))

try:
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        prepare_historical_data_for_modeling,
        analyze_historical_data_for_cos_improvement,
        RESULTS_DIR,
        logger
    )
except ImportError:
    # Fallback if running as module
    import sys
    import logging
    from pathlib import Path
    
    # Try to import from parent module
    parent_dir = Path(__file__).parent
    if str(parent_dir) not in sys.path:
        sys.path.insert(0, str(parent_dir))
    
    try:
        from COS_OVERSEND_UNDERSPEND_ANALYZER import (
            prepare_historical_data_for_modeling,
            analyze_historical_data_for_cos_improvement,
            RESULTS_DIR,
            logger
        )
    except ImportError:
        # Create dummy logger if import fails
        logger = logging.getLogger(__name__)
        RESULTS_DIR = Path("results")
        logger.warning("Could not import from COS_OVERSEND_UNDERSPEND_ANALYZER - some functions may not work")


def compare_aggregation_periods(
    raw_data: pd.DataFrame,
    comparison_df: pd.DataFrame,
    client_name: str,
    raw_data_with_date: pd.DataFrame = None
) -> dict:
    """
    Compare weekly vs monthly aggregation for COS analysis.
    
    Args:
        raw_data: Raw data with Date column, Brand column, and performance metrics
        comparison_df: Comparison DataFrame with brand performance and COS targets
        client_name: Name of the client
        raw_data_with_date: Optional raw data with Date column preserved
        
    Returns:
        Dictionary with comparison results for both aggregation periods
    """
    logger.info("\n" + "="*80)
    logger.info("COMPARING WEEKLY VS MONTHLY AGGREGATION")
    logger.info("="*80)
    
    results = {
        'weekly': {},
        'monthly': {},
        'comparison': {}
    }
    
    # Run analysis with weekly aggregation
    logger.info("\n📊 Running analysis with WEEKLY aggregation...")
    weekly_data = prepare_historical_data_for_modeling(raw_data, client_name=client_name, aggregation_period='weekly')
    
    if not weekly_data.empty:
        weekly_stats = analyze_historical_data_for_cos_improvement(
            historical_data=weekly_data,
            comparison=comparison_df,
            client_name=client_name,
            raw_data_with_date=raw_data_with_date or raw_data
        )
        results['weekly'] = weekly_stats
        logger.info(f"  ✅ Weekly aggregation completed: {len(weekly_data)} observations")
    else:
        logger.warning("  ⚠️  Weekly aggregation returned empty data")
    
    # Run analysis with monthly aggregation
    logger.info("\n📊 Running analysis with MONTHLY aggregation...")
    monthly_data = prepare_historical_data_for_modeling(raw_data, client_name=client_name, aggregation_period='monthly')
    
    if not monthly_data.empty:
        monthly_stats = analyze_historical_data_for_cos_improvement(
            historical_data=monthly_data,
            comparison=comparison_df,
            client_name=client_name,
            raw_data_with_date=raw_data_with_date or raw_data
        )
        results['monthly'] = monthly_stats
        logger.info(f"  ✅ Monthly aggregation completed: {len(monthly_data)} observations")
    else:
        logger.warning("  ⚠️  Monthly aggregation returned empty data")
    
    # Generate comparison metrics
    if results['weekly'] and results['monthly']:
        comparison_metrics = generate_comparison_metrics(results['weekly'], results['monthly'], weekly_data, monthly_data)
        results['comparison'] = comparison_metrics
    
    return results


def generate_comparison_metrics(weekly_stats: dict, monthly_stats: dict, weekly_data: pd.DataFrame, monthly_data: pd.DataFrame) -> dict:
    """Generate comparison metrics between weekly and monthly aggregation."""
    
    metrics = {
        'data_level': {},
        'model_level': {},
        'brand_coverage': {},
        'recommendation': None
    }
    
    # Data-level comparisons
    metrics['data_level'] = {
        'weekly_observations': len(weekly_data),
        'monthly_observations': len(monthly_data),
        'observation_reduction': len(weekly_data) - len(monthly_data),
        'observation_reduction_pct': ((len(weekly_data) - len(monthly_data)) / len(weekly_data) * 100) if len(weekly_data) > 0 else 0,
        'weekly_obs_per_brand_mean': weekly_data.groupby('Brand').size().mean() if 'Brand' in weekly_data.columns else 0,
        'monthly_obs_per_brand_mean': monthly_data.groupby('Brand').size().mean() if 'Brand' in monthly_data.columns else 0,
        'weekly_unique_brands': weekly_data['Brand'].nunique() if 'Brand' in weekly_data.columns else 0,
        'monthly_unique_brands': monthly_data['Brand'].nunique() if 'Brand' in monthly_data.columns else 0,
    }
    
    # Model-level comparisons
    weekly_models = weekly_stats.get('brand_models', {})
    monthly_models = monthly_stats.get('brand_models', {})
    
    # Count brands with ML-Optimized COS
    weekly_ml_count = sum(1 for models in weekly_models.values() if models.get('best_model', {}).get('r2', 0) > 0)
    monthly_ml_count = sum(1 for models in monthly_models.values() if models.get('best_model', {}).get('r2', 0) > 0)
    
    # Calculate average R²
    weekly_r2s = [models.get('best_model', {}).get('r2', 0) for models in weekly_models.values() 
                  if isinstance(models.get('best_model', {}).get('r2', 0), (int, float)) and models.get('best_model', {}).get('r2', 0) > 0]
    monthly_r2s = [models.get('best_model', {}).get('r2', 0) for models in monthly_models.values() 
                   if isinstance(models.get('best_model', {}).get('r2', 0), (int, float)) and models.get('best_model', {}).get('r2', 0) > 0]
    
    metrics['model_level'] = {
        'weekly_ml_brands': weekly_ml_count,
        'monthly_ml_brands': monthly_ml_count,
        'weekly_avg_r2': np.mean(weekly_r2s) if weekly_r2s else 0,
        'monthly_avg_r2': np.mean(monthly_r2s) if monthly_r2s else 0,
        'weekly_median_r2': np.median(weekly_r2s) if weekly_r2s else 0,
        'monthly_median_r2': np.median(monthly_r2s) if monthly_r2s else 0,
        'weekly_brands_with_models': len(weekly_r2s),
        'monthly_brands_with_models': len(monthly_r2s),
    }
    
    # Brand coverage comparisons
    weekly_brands = set(weekly_models.keys())
    monthly_brands = set(monthly_models.keys())
    common_brands = weekly_brands & monthly_brands
    weekly_only = weekly_brands - monthly_brands
    monthly_only = monthly_brands - weekly_brands
    
    metrics['brand_coverage'] = {
        'weekly_total_brands': len(weekly_brands),
        'monthly_total_brands': len(monthly_brands),
        'common_brands': len(common_brands),
        'weekly_only_brands': len(weekly_only),
        'monthly_only_brands': len(monthly_only),
    }
    
    # Generate recommendation
    obs_reduction_pct = metrics['data_level']['observation_reduction_pct']
    r2_improvement = metrics['model_level']['monthly_avg_r2'] - metrics['model_level']['weekly_avg_r2']
    ml_brand_improvement = metrics['model_level']['monthly_ml_brands'] - metrics['model_level']['weekly_ml_brands']
    
    if ml_brand_improvement > 5 or (r2_improvement > 0.05 and obs_reduction_pct < 80):
        metrics['recommendation'] = 'monthly'
        metrics['recommendation_reason'] = f"Monthly aggregation provides better model coverage (+{ml_brand_improvement} brands with ML models) and {'better' if r2_improvement > 0 else 'similar'} R² with {obs_reduction_pct:.1f}% fewer observations"
    elif ml_brand_improvement < -5 or r2_improvement < -0.1:
        metrics['recommendation'] = 'weekly'
        metrics['recommendation_reason'] = f"Weekly aggregation provides better model coverage ({abs(ml_brand_improvement)} more brands) and better R² (diff: {r2_improvement:.3f})"
    else:
        metrics['recommendation'] = 'either'
        metrics['recommendation_reason'] = f"Both aggregation periods perform similarly. Monthly has {obs_reduction_pct:.1f}% fewer observations. Choose based on whether you prioritize model coverage (weekly) or data efficiency (monthly)."
    
    return metrics


def generate_comparison_report(results: dict, client_name: str) -> str:
    """Generate a text report comparing weekly vs monthly aggregation."""
    
    report_lines = []
    report_lines.append("="*100)
    report_lines.append(f"WEEKLY VS MONTHLY AGGREGATION COMPARISON - {client_name.upper()}")
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("="*100)
    report_lines.append("")
    
    if not results.get('comparison'):
        report_lines.append("⚠️  ERROR: Could not generate comparison - missing data")
        return "\n".join(report_lines)
    
    comp = results['comparison']
    data_level = comp['data_level']
    model_level = comp['model_level']
    brand_coverage = comp['brand_coverage']
    
    # Data-level comparison
    report_lines.append("="*100)
    report_lines.append("1. DATA-LEVEL COMPARISON")
    report_lines.append("="*100)
    report_lines.append("")
    report_lines.append(f"Weekly Aggregation:")
    report_lines.append(f"  • Total Observations: {data_level['weekly_observations']:,}")
    report_lines.append(f"  • Unique Brands: {data_level['weekly_unique_brands']}")
    report_lines.append(f"  • Mean Observations per Brand: {data_level['weekly_obs_per_brand_mean']:.1f}")
    report_lines.append("")
    report_lines.append(f"Monthly Aggregation:")
    report_lines.append(f"  • Total Observations: {data_level['monthly_observations']:,}")
    report_lines.append(f"  • Unique Brands: {data_level['monthly_unique_brands']}")
    report_lines.append(f"  • Mean Observations per Brand: {data_level['monthly_obs_per_brand_mean']:.1f}")
    report_lines.append("")
    report_lines.append(f"Difference:")
    report_lines.append(f"  • Observation Reduction: {data_level['observation_reduction']:,} ({data_level['observation_reduction_pct']:.1f}% fewer)")
    report_lines.append(f"  • Observation per Brand Change: {data_level['monthly_obs_per_brand_mean'] - data_level['weekly_obs_per_brand_mean']:.1f} ({(data_level['monthly_obs_per_brand_mean'] / data_level['weekly_obs_per_brand_mean'] - 1) * 100:+.1f}%)")
    report_lines.append("")
    
    # Model-level comparison
    report_lines.append("="*100)
    report_lines.append("2. MODEL-LEVEL COMPARISON")
    report_lines.append("="*100)
    report_lines.append("")
    report_lines.append(f"Weekly Aggregation:")
    report_lines.append(f"  • Brands with ML-Optimized COS: {model_level['weekly_ml_brands']}")
    report_lines.append(f"  • Average R²: {model_level['weekly_avg_r2']:.4f}")
    report_lines.append(f"  • Median R²: {model_level['weekly_median_r2']:.4f}")
    report_lines.append("")
    report_lines.append(f"Monthly Aggregation:")
    report_lines.append(f"  • Brands with ML-Optimized COS: {model_level['monthly_ml_brands']}")
    report_lines.append(f"  • Average R²: {model_level['monthly_avg_r2']:.4f}")
    report_lines.append(f"  • Median R²: {model_level['monthly_median_r2']:.4f}")
    report_lines.append("")
    r2_diff = model_level['monthly_avg_r2'] - model_level['weekly_avg_r2']
    ml_diff = model_level['monthly_ml_brands'] - model_level['weekly_ml_brands']
    report_lines.append(f"Difference:")
    report_lines.append(f"  • ML Brand Coverage Change: {ml_diff:+d} brands")
    report_lines.append(f"  • Average R² Change: {r2_diff:+.4f}")
    report_lines.append("")
    
    # Brand coverage
    report_lines.append("="*100)
    report_lines.append("3. BRAND COVERAGE COMPARISON")
    report_lines.append("="*100)
    report_lines.append("")
    report_lines.append(f"Weekly: {brand_coverage['weekly_total_brands']} brands")
    report_lines.append(f"Monthly: {brand_coverage['monthly_total_brands']} brands")
    report_lines.append(f"Common (both methods): {brand_coverage['common_brands']} brands")
    report_lines.append(f"Weekly only: {brand_coverage['weekly_only_brands']} brands")
    report_lines.append(f"Monthly only: {brand_coverage['monthly_only_brands']} brands")
    report_lines.append("")
    
    # Recommendation
    report_lines.append("="*100)
    report_lines.append("4. RECOMMENDATION")
    report_lines.append("="*100)
    report_lines.append("")
    recommendation = comp.get('recommendation', 'either')
    reason = comp.get('recommendation_reason', 'No recommendation available')
    
    if recommendation == 'monthly':
        report_lines.append("🏆 RECOMMENDED: Monthly Aggregation")
    elif recommendation == 'weekly':
        report_lines.append("🏆 RECOMMENDED: Weekly Aggregation")
    else:
        report_lines.append("⚖️  RECOMMENDED: Either aggregation period (similar performance)")
    
    report_lines.append("")
    report_lines.append(f"Reason: {reason}")
    report_lines.append("")
    
    # Detailed comparison table
    report_lines.append("="*100)
    report_lines.append("5. DETAILED COMPARISON TABLE")
    report_lines.append("="*100)
    report_lines.append("")
    report_lines.append(f"{'Metric':<50} {'Weekly':<20} {'Monthly':<20} {'Difference':<20}")
    report_lines.append("-"*110)
    report_lines.append(f"{'Total Observations':<50} {data_level['weekly_observations']:<20,} {data_level['monthly_observations']:<20,} {data_level['observation_reduction']:<20,} ({data_level['observation_reduction_pct']:+.1f}%)")
    report_lines.append(f"{'Obs per Brand (Mean)':<50} {data_level['weekly_obs_per_brand_mean']:<20.1f} {data_level['monthly_obs_per_brand_mean']:<20.1f} {(data_level['monthly_obs_per_brand_mean'] - data_level['weekly_obs_per_brand_mean']):<20.1f}")
    report_lines.append(f"{'Brands with ML Models':<50} {model_level['weekly_ml_brands']:<20} {model_level['monthly_ml_brands']:<20} {ml_diff:<20+}")
    report_lines.append(f"{'Average R²':<50} {model_level['weekly_avg_r2']:<20.4f} {model_level['monthly_avg_r2']:<20.4f} {r2_diff:<20+.4f}")
    report_lines.append(f"{'Median R²':<50} {model_level['weekly_median_r2']:<20.4f} {model_level['monthly_median_r2']:<20.4f} {(model_level['monthly_median_r2'] - model_level['weekly_median_r2']):<20+.4f}")
    report_lines.append("")
    
    return "\n".join(report_lines)


def save_comparison_report(report_text: str, client_name: str):
    """Save the comparison report to a file."""
    report_dir = RESULTS_DIR / "Reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = report_dir / f"{client_name.replace(' ', '_')}_Weekly_vs_Monthly_Comparison_{timestamp}.txt"
    
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(report_text)
    
    logger.info(f"\n📄 Comparison report saved to: {report_file}")
    return report_file


if __name__ == "__main__":
    # Example usage - this would need to be integrated into the main analysis flow
    logger.info("This module provides functions to compare weekly vs monthly aggregation.")
    logger.info("To use it, import compare_aggregation_periods() from this module.")
    logger.info("Example:")
    logger.info("  from compare_weekly_vs_monthly_aggregation import compare_aggregation_periods")
    logger.info("  results = compare_aggregation_periods(raw_data, comparison_df, client_name)")
