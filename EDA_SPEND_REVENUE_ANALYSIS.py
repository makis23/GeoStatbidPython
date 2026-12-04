"""
Exploratory Data Analysis (EDA) for Spend-Revenue Relationships
Purpose: Analyze actual data patterns to inform model selection recommendations
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from scipy.optimize import curve_fit
import warnings
warnings.filterwarnings('ignore')

# Configuration - import from main script or use defaults
BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = BASE_DIR / "results" / "COS_Analysis"
CACHE_DIR = BASE_DIR / "cache"

CLIENT_IDS = {
    "Daniel House Club": {"merchant_id": "528306214", "customer_id": "8879181709", "ga4_id": "341449667"},
    "Simply Seattle": {"merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"}
}

# Try to import from main script (optional)
try:
    import sys
    sys.path.insert(0, str(BASE_DIR))
    from COS_OVERSEND_UNDERSPEND_ANALYZER import (
        BASE_DIR, RESULTS_DIR, CLIENT_IDS,
        fetch_actual_performance_data, prepare_historical_data_for_modeling
    )
    print("✅ Successfully imported from main script")
except ImportError as e:
    print(f"⚠️  Could not import from main script: {e}")
    print("  Will analyze existing data files if available")
    # Define placeholder functions
    def fetch_actual_performance_data(client_name):
        """Placeholder - load from cache if available"""
        cache_file = CACHE_DIR / f"{client_name.replace(' ', '_')}_performance.pkl"
        if cache_file.exists():
            try:
                return pd.read_pickle(cache_file)
            except:
                return pd.DataFrame()
        return pd.DataFrame()
    
    def prepare_historical_data_for_modeling(data):
        """Prepare historical data - aggregate by Brand + Date"""
        if data.empty:
            return pd.DataFrame()
        
        # Check for required columns
        if 'Brand' not in data.columns:
            return pd.DataFrame()
        
        # Find spend and revenue columns
        spend_col = None
        revenue_col = None
        for col in data.columns:
            if 'cost' in col.lower() or 'spend' in col.lower():
                spend_col = col
            if 'conversion.value' in col.lower() or 'revenue' in col.lower():
                revenue_col = col
        
        if not spend_col or not revenue_col:
            return pd.DataFrame()
        
        # Aggregate by Brand + Date if Date exists
        if 'Date' in data.columns:
            grouped = data.groupby(['Brand', 'Date'], as_index=False).agg({
                spend_col: 'sum',
                revenue_col: 'sum'
            })
            grouped.columns = ['Brand', 'Date', 'Actual_Spend', 'Actual_Revenue']
        else:
            # Fallback: aggregate by Brand only (creates single observation per brand)
            grouped = data.groupby('Brand', as_index=False).agg({
                spend_col: 'sum',
                revenue_col: 'sum'
            })
            grouped['Date'] = pd.Timestamp.now()  # Dummy date
            grouped.columns = ['Brand', 'Actual_Spend', 'Actual_Revenue', 'Date']
            grouped = grouped[['Brand', 'Date', 'Actual_Spend', 'Actual_Revenue']]
        
        return grouped

# Setup
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
EDA_OUTPUT_DIR = RESULTS_DIR / "EDA_Analysis"
EDA_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (14, 8)
plt.rcParams['font.size'] = 10

def analyze_spend_revenue_patterns(data: pd.DataFrame, client_name: str) -> Dict[str, Any]:
    """
    Perform comprehensive EDA on spend-revenue relationships.
    
    Returns:
        Dictionary with analysis results and recommendations
    """
    results = {
        'client_name': client_name,
        'total_observations': len(data),
        'brands': data['Brand'].nunique() if 'Brand' in data.columns else 0,
        'date_range': None,
        'sample_sizes': {},
        'spend_revenue_stats': {},
        'relationship_patterns': {},
        'saturation_evidence': {},
        'threshold_evidence': {},
        'model_recommendations': []
    }
    
    if data.empty:
        return results
    
    # Basic stats
    if 'Date' in data.columns:
        results['date_range'] = {
            'start': str(data['Date'].min()),
            'end': str(data['Date'].max()),
            'days': (data['Date'].max() - data['Date'].min()).days
        }
    
    # Rename columns to standard names
    spend_col = None
    revenue_col = None
    
    for col in data.columns:
        if 'spend' in col.lower() or 'cost' in col.lower():
            spend_col = col
        if 'revenue' in col.lower() or 'conversion.value' in col.lower() or 'value' in col.lower():
            revenue_col = col
    
    if not spend_col or not revenue_col:
        print(f"  ⚠️  Could not find spend/revenue columns for {client_name}")
        return results
    
    data_clean = data[[spend_col, revenue_col, 'Brand']].copy() if 'Brand' in data.columns else data[[spend_col, revenue_col]].copy()
    data_clean.columns = ['Spend', 'Revenue', 'Brand'] if 'Brand' in data.columns else ['Spend', 'Revenue']
    
    # Filter to valid data
    data_clean = data_clean[
        (data_clean['Spend'] > 0) & 
        (data_clean['Revenue'] > 0)
    ].copy()
    
    if data_clean.empty:
        print(f"  ⚠️  No valid spend-revenue pairs for {client_name}")
        return results
    
    results['total_observations'] = len(data_clean)
    
    # Overall statistics
    results['spend_revenue_stats'] = {
        'spend_mean': float(data_clean['Spend'].mean()),
        'spend_median': float(data_clean['Spend'].median()),
        'spend_std': float(data_clean['Spend'].std()),
        'spend_min': float(data_clean['Spend'].min()),
        'spend_max': float(data_clean['Spend'].max()),
        'spend_skew': float(data_clean['Spend'].skew()),
        'revenue_mean': float(data_clean['Revenue'].mean()),
        'revenue_median': float(data_clean['Revenue'].median()),
        'revenue_std': float(data_clean['Revenue'].std()),
        'revenue_min': float(data_clean['Revenue'].min()),
        'revenue_max': float(data_clean['Revenue'].max()),
        'revenue_skew': float(data_clean['Revenue'].skew()),
        'correlation': float(data_clean['Spend'].corr(data_clean['Revenue'])),
        'revenue_per_spend_mean': float((data_clean['Revenue'] / data_clean['Spend']).mean()),
        'revenue_per_spend_median': float((data_clean['Revenue'] / data_clean['Spend']).median()),
    }
    
    # Sample sizes per brand
    if 'Brand' in data_clean.columns:
        brand_counts = data_clean['Brand'].value_counts()
        results['sample_sizes'] = {
            'min': int(brand_counts.min()),
            'max': int(brand_counts.max()),
            'median': float(brand_counts.median()),
            'mean': float(brand_counts.mean()),
            'std': float(brand_counts.std()),
            'brands_with_n_lt_8': int((brand_counts < 8).sum()),
            'brands_with_n_ge_8': int((brand_counts >= 8).sum()),
            'brands_with_n_ge_10': int((brand_counts >= 10).sum()),
            'brands_with_n_ge_20': int((brand_counts >= 20).sum()),
        }
        
        # Analyze top brands (by observation count)
        top_brands = brand_counts.head(10).index.tolist()
    else:
        top_brands = []
    
    # Relationship patterns analysis
    spend = data_clean['Spend'].values
    revenue = data_clean['Revenue'].values
    
    # Test different relationship patterns
    # 1. Check for saturation effects (revenue per spend decreases as spend increases)
    spend_quartiles = np.percentile(spend, [25, 50, 75, 90, 95, 99])
    efficiency_by_quartile = {}
    
    for i, q in enumerate(spend_quartiles):
        mask = spend <= q
        if mask.sum() > 10:
            efficiency_by_quartile[f'Q{i+1}'] = {
                'max_spend': float(q),
                'efficiency': float(revenue[mask].sum() / spend[mask].sum()),
                'n': int(mask.sum())
            }
    
    # Check if efficiency decreases (evidence of saturation)
    if len(efficiency_by_quartile) >= 2:
        efficiencies = [v['efficiency'] for v in efficiency_by_quartile.values()]
        efficiency_trend = np.polyfit(range(len(efficiencies)), efficiencies, 1)[0]
        results['saturation_evidence'] = {
            'efficiency_trend': float(efficiency_trend),
            'has_saturation': efficiency_trend < -0.01,  # Efficiency decreasing
            'efficiency_by_quartile': efficiency_by_quartile
        }
    else:
        results['saturation_evidence'] = {'has_saturation': None}
    
    # 2. Check for threshold effects (revenue near zero spend)
    low_spend_mask = spend < np.percentile(spend, 10)
    if low_spend_mask.sum() > 5:
        low_spend_efficiency = revenue[low_spend_mask].sum() / spend[low_spend_mask].sum()
        high_spend_efficiency = revenue[~low_spend_mask].sum() / spend[~low_spend_mask].sum()
        
        results['threshold_evidence'] = {
            'low_spend_efficiency': float(low_spend_efficiency),
            'high_spend_efficiency': float(high_spend_efficiency),
            'efficiency_ratio': float(high_spend_efficiency / low_spend_efficiency) if low_spend_efficiency > 0 else None,
            'has_threshold': (high_spend_efficiency / low_spend_efficiency > 1.2) if low_spend_efficiency > 0 else False
        }
    else:
        results['threshold_evidence'] = {'has_threshold': None}
    
    # 3. Check for diminishing returns (test if power law b < 1)
    try:
        def power_law(x, a, b):
            return a * np.power(x + 1, b)
        
        power_params, _ = curve_fit(power_law, spend, revenue, maxfev=10000, p0=[1, 0.7])
        power_b = power_params[1]
        results['relationship_patterns']['power_law_exponent'] = float(power_b)
        results['relationship_patterns']['has_diminishing_returns'] = power_b < 1.0
    except:
        results['relationship_patterns']['power_law_exponent'] = None
    
    # 4. Check correlation strength
    results['relationship_patterns']['correlation'] = float(np.corrcoef(spend, revenue)[0, 1])
    results['relationship_patterns']['correlation_squared'] = float(np.corrcoef(spend, revenue)[0, 1] ** 2)
    
    # Analyze individual brands for patterns
    brand_analyses = {}
    if 'Brand' in data_clean.columns and len(top_brands) > 0:
        for brand in top_brands[:10]:  # Top 10 brands
            brand_data = data_clean[data_clean['Brand'] == brand].copy()
            if len(brand_data) >= 5:
                brand_spend = brand_data['Spend'].values
                brand_revenue = brand_data['Revenue'].values
                
                # Try power law fit
                try:
                    brand_power_params, _ = curve_fit(power_law, brand_spend, brand_revenue, maxfev=10000, p0=[1, 0.7])
                    brand_analyses[brand] = {
                        'n': len(brand_data),
                        'power_b': float(brand_power_params[1]),
                        'has_diminishing_returns': brand_power_params[1] < 1.0,
                        'correlation': float(np.corrcoef(brand_spend, brand_revenue)[0, 1]),
                        'max_spend': float(brand_spend.max()),
                        'max_revenue': float(brand_revenue.max()),
                        'revenue_at_max_spend': float(brand_revenue[brand_spend.argmax()]),
                    }
                except:
                    brand_analyses[brand] = {
                        'n': len(brand_data),
                        'correlation': float(np.corrcoef(brand_spend, brand_revenue)[0, 1]) if len(brand_spend) > 1 else None
                    }
    
    results['brand_analyses'] = brand_analyses
    
    # Generate recommendations based on data
    recommendations = []
    
    # Check sample sizes
    if results['sample_sizes'].get('brands_with_n_lt_8', 0) > 0:
        recommendations.append({
            'type': 'sample_size',
            'priority': 'high',
            'message': f"{results['sample_sizes']['brands_with_n_lt_8']} brands have n < 8 observations - will use global fallback"
        })
    
    # Check saturation evidence
    if results['saturation_evidence'].get('has_saturation'):
        recommendations.append({
            'type': 'saturation',
            'priority': 'high',
            'message': 'Strong evidence of saturation effects (efficiency decreases with spend) - recommend saturation models (Exponential Decay, Hill Function)'
        })
    
    # Check threshold evidence
    if results['threshold_evidence'].get('has_threshold'):
        recommendations.append({
            'type': 'threshold',
            'priority': 'medium',
            'message': 'Evidence of threshold effects (efficiency varies by spend level) - recommend threshold models (Hill Function, Sigmoid)'
        })
    
    # Check diminishing returns
    if results['relationship_patterns'].get('has_diminishing_returns'):
        recommendations.append({
            'type': 'diminishing_returns',
            'priority': 'medium',
            'message': f"Power law exponent b = {results['relationship_patterns'].get('power_law_exponent', 'N/A'):.2f} < 1.0 - confirms diminishing returns (Power Law, Logarithmic models appropriate)"
        })
    
    # Check correlation strength
    correlation = results['relationship_patterns'].get('correlation', 0)
    if correlation < 0.3:
        recommendations.append({
            'type': 'weak_correlation',
            'priority': 'high',
            'message': f'Weak correlation (r = {correlation:.2f}) - spend-revenue relationship may be noisy or need more data'
        })
    
    results['model_recommendations'] = recommendations
    
    return results


def create_visualizations(data: pd.DataFrame, results: Dict[str, Any], client_name: str):
    """Create visualization plots for EDA."""
    
    # Prepare data
    spend_col = None
    revenue_col = None
    
    for col in data.columns:
        if 'spend' in col.lower() or 'cost' in col.lower():
            spend_col = col
        if 'revenue' in col.lower() or 'conversion.value' in col.lower() or 'value' in col.lower():
            revenue_col = col
    
    if not spend_col or not revenue_col:
        return
    
    data_clean = data[[spend_col, revenue_col, 'Brand']].copy() if 'Brand' in data.columns else data[[spend_col, revenue_col]].copy()
    data_clean.columns = ['Spend', 'Revenue', 'Brand'] if 'Brand' in data.columns else ['Spend', 'Revenue']
    
    data_clean = data_clean[
        (data_clean['Spend'] > 0) & 
        (data_clean['Revenue'] > 0)
    ].copy()
    
    if data_clean.empty:
        return
    
    spend = data_clean['Spend'].values
    revenue = data_clean['Revenue'].values
    
    # Create figure with multiple subplots
    fig = plt.figure(figsize=(16, 12))
    
    # 1. Scatter plot: Spend vs Revenue
    ax1 = plt.subplot(2, 3, 1)
    ax1.scatter(spend, revenue, alpha=0.5, s=20)
    ax1.set_xlabel('Spend')
    ax1.set_ylabel('Revenue')
    ax1.set_title(f'{client_name} - Spend vs Revenue\n(All Observations)')
    ax1.grid(True, alpha=0.3)
    
    # Add log scale version
    ax2 = plt.subplot(2, 3, 2)
    ax2.scatter(spend, revenue, alpha=0.5, s=20)
    ax2.set_xscale('log')
    ax2.set_yscale('log')
    ax2.set_xlabel('Spend (log scale)')
    ax2.set_ylabel('Revenue (log scale)')
    ax2.set_title('Log-Log Plot\n(Check for Power Law)')
    ax2.grid(True, alpha=0.3)
    
    # 2. Efficiency (Revenue/Spend) vs Spend
    ax3 = plt.subplot(2, 3, 3)
    efficiency = revenue / spend
    ax3.scatter(spend, efficiency, alpha=0.5, s=20)
    ax3.set_xlabel('Spend')
    ax3.set_ylabel('Revenue per Spend (Efficiency)')
    ax3.set_title('Efficiency vs Spend\n(Decreasing = Saturation)')
    ax3.grid(True, alpha=0.3)
    
    # Add trend line
    if len(spend) > 10:
        z = np.polyfit(spend, efficiency, 1)
        p = np.poly1d(z)
        sorted_indices = np.argsort(spend)
        ax3.plot(spend[sorted_indices], p(spend[sorted_indices]), "r--", alpha=0.8, label=f'Trend: {z[0]:.4f}')
        ax3.legend()
    
    # 3. Sample size distribution
    if 'Brand' in data_clean.columns:
        ax4 = plt.subplot(2, 3, 4)
        brand_counts = data_clean['Brand'].value_counts()
        ax4.hist(brand_counts.values, bins=20, edgecolor='black')
        ax4.axvline(8, color='r', linestyle='--', label='n = 8 (minimum)')
        ax4.axvline(10, color='orange', linestyle='--', label='n = 10')
        ax4.set_xlabel('Observations per Brand')
        ax4.set_ylabel('Number of Brands')
        ax4.set_title('Sample Size Distribution\n(Observations per Brand)')
        ax4.legend()
        ax4.grid(True, alpha=0.3)
    
    # 4. Spend distribution
    ax5 = plt.subplot(2, 3, 5)
    ax5.hist(spend, bins=50, edgecolor='black')
    ax5.set_xlabel('Spend')
    ax5.set_ylabel('Frequency')
    ax5.set_title('Spend Distribution')
    ax5.set_yscale('log')
    ax5.grid(True, alpha=0.3)
    
    # 5. Revenue distribution
    ax6 = plt.subplot(2, 3, 6)
    ax6.hist(revenue, bins=50, edgecolor='black')
    ax6.set_xlabel('Revenue')
    ax6.set_ylabel('Frequency')
    ax6.set_title('Revenue Distribution')
    ax6.set_yscale('log')
    ax6.grid(True, alpha=0.3)
    
    plt.tight_layout()
    output_path = EDA_OUTPUT_DIR / f"{client_name.replace(' ', '_')}_EDA_Overview.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    print(f"  ✅ Created overview visualization: {output_path.name}")
    
    # Create brand-specific plots (top 5 brands by observation count)
    if 'Brand' in data_clean.columns:
        brand_counts = data_clean['Brand'].value_counts()
        top_brands = brand_counts.head(5).index.tolist()
        
        if top_brands:
            fig, axes = plt.subplots(len(top_brands), 2, figsize=(14, 4*len(top_brands)))
            if len(top_brands) == 1:
                axes = axes.reshape(1, -1)
            
            for idx, brand in enumerate(top_brands):
                brand_data = data_clean[data_clean['Brand'] == brand].copy()
                brand_spend = brand_data['Spend'].values
                brand_revenue = brand_data['Revenue'].values
                
                # Scatter plot
                axes[idx, 0].scatter(brand_spend, brand_revenue, alpha=0.7, s=30)
                axes[idx, 0].set_xlabel('Spend')
                axes[idx, 0].set_ylabel('Revenue')
                axes[idx, 0].set_title(f'{brand} (n={len(brand_data)})')
                axes[idx, 0].grid(True, alpha=0.3)
                
                # Efficiency plot
                brand_efficiency = brand_revenue / brand_spend
                axes[idx, 1].scatter(brand_spend, brand_efficiency, alpha=0.7, s=30)
                axes[idx, 1].set_xlabel('Spend')
                axes[idx, 1].set_ylabel('Revenue per Spend')
                axes[idx, 1].set_title(f'{brand} - Efficiency')
                axes[idx, 1].grid(True, alpha=0.3)
            
            plt.tight_layout()
            output_path = EDA_OUTPUT_DIR / f"{client_name.replace(' ', '_')}_EDA_TopBrands.png"
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            print(f"  ✅ Created brand-specific visualization: {output_path.name}")


def generate_eda_report(results: Dict[str, Any], output_file: Path):
    """Generate comprehensive EDA report."""
    
    with open(output_file, 'w') as f:
        f.write("="*100 + "\n")
        f.write(f"EDA REPORT - {results['client_name'].upper()}\n")
        f.write("="*100 + "\n\n")
        
        f.write("1. DATA OVERVIEW\n")
        f.write("-"*100 + "\n")
        f.write(f"Total Observations: {results['total_observations']}\n")
        f.write(f"Number of Brands: {results['brands']}\n")
        if results['date_range']:
            f.write(f"Date Range: {results['date_range']['start']} to {results['date_range']['end']} ({results['date_range']['days']} days)\n")
        f.write("\n")
        
        f.write("2. SPEND-REVENUE STATISTICS\n")
        f.write("-"*100 + "\n")
        stats = results['spend_revenue_stats']
        f.write(f"Spend:\n")
        f.write(f"  Mean: ${stats['spend_mean']:,.2f}\n")
        f.write(f"  Median: ${stats['spend_median']:,.2f}\n")
        f.write(f"  Min: ${stats['spend_min']:,.2f}\n")
        f.write(f"  Max: ${stats['spend_max']:,.2f}\n")
        f.write(f"  Skewness: {stats['spend_skew']:.2f}\n")
        f.write(f"\nRevenue:\n")
        f.write(f"  Mean: ${stats['revenue_mean']:,.2f}\n")
        f.write(f"  Median: ${stats['revenue_median']:,.2f}\n")
        f.write(f"  Min: ${stats['revenue_min']:,.2f}\n")
        f.write(f"  Max: ${stats['revenue_max']:,.2f}\n")
        f.write(f"  Skewness: {stats['revenue_skew']:.2f}\n")
        f.write(f"\nRelationship:\n")
        f.write(f"  Correlation (r): {stats['correlation']:.3f}\n")
        f.write(f"  Correlation² (r²): {stats['correlation']**2:.3f}\n")
        f.write(f"  Mean Revenue per Spend: {stats['revenue_per_spend_mean']:.2f}\n")
        f.write(f"  Median Revenue per Spend: {stats['revenue_per_spend_median']:.2f}\n")
        f.write("\n")
        
        if results['sample_sizes']:
            f.write("3. SAMPLE SIZE ANALYSIS\n")
            f.write("-"*100 + "\n")
            ss = results['sample_sizes']
            f.write(f"Observations per Brand:\n")
            f.write(f"  Min: {ss['min']}\n")
            f.write(f"  Max: {ss['max']}\n")
            f.write(f"  Median: {ss['median']:.1f}\n")
            f.write(f"  Mean: {ss['mean']:.2f}\n")
            f.write(f"\nBrand Counts by Sample Size:\n")
            f.write(f"  n < 8: {ss['brands_with_n_lt_8']} brands (will use global fallback)\n")
            f.write(f"  n >= 8: {ss['brands_with_n_ge_8']} brands (can use brand-specific models)\n")
            f.write(f"  n >= 10: {ss['brands_with_n_ge_10']} brands\n")
            f.write(f"  n >= 20: {ss['brands_with_n_ge_20']} brands\n")
            f.write("\n")
        
        f.write("4. RELATIONSHIP PATTERNS\n")
        f.write("-"*100 + "\n")
        rp = results['relationship_patterns']
        if rp.get('power_law_exponent') is not None:
            f.write(f"Power Law Exponent (b): {rp['power_law_exponent']:.3f}\n")
            f.write(f"  Has Diminishing Returns (b < 1): {rp.get('has_diminishing_returns', False)}\n")
        f.write(f"Correlation: {rp.get('correlation', 'N/A'):.3f}\n")
        f.write(f"Correlation²: {rp.get('correlation_squared', 'N/A'):.3f}\n")
        f.write("\n")
        
        f.write("5. SATURATION EVIDENCE\n")
        f.write("-"*100 + "\n")
        sat = results['saturation_evidence']
        if sat.get('efficiency_trend') is not None:
            f.write(f"Efficiency Trend (Revenue/Spend vs Spend): {sat['efficiency_trend']:.4f}\n")
            f.write(f"  Has Saturation (efficiency decreasing): {sat.get('has_saturation', False)}\n")
            if 'efficiency_by_quartile' in sat:
                f.write(f"\nEfficiency by Spend Quartile:\n")
                for q_name, q_data in sat['efficiency_by_quartile'].items():
                    f.write(f"  {q_name}: Max Spend ${q_data['max_spend']:,.0f}, Efficiency {q_data['efficiency']:.2f}, n={q_data['n']}\n")
        else:
            f.write("  Insufficient data to test saturation\n")
        f.write("\n")
        
        f.write("6. THRESHOLD EVIDENCE\n")
        f.write("-"*100 + "\n")
        thresh = results['threshold_evidence']
        if thresh.get('low_spend_efficiency') is not None:
            f.write(f"Low Spend Efficiency (bottom 10%): {thresh['low_spend_efficiency']:.2f}\n")
            f.write(f"High Spend Efficiency (top 90%): {thresh['high_spend_efficiency']:.2f}\n")
            if thresh.get('efficiency_ratio'):
                f.write(f"Efficiency Ratio: {thresh['efficiency_ratio']:.2f}x\n")
            f.write(f"  Has Threshold (efficiency varies significantly): {thresh.get('has_threshold', False)}\n")
        else:
            f.write("  Insufficient data to test threshold effects\n")
        f.write("\n")
        
        if results.get('brand_analyses'):
            f.write("7. TOP BRAND ANALYSES\n")
            f.write("-"*100 + "\n")
            for brand, analysis in list(results['brand_analyses'].items())[:10]:
                f.write(f"\n{brand} (n={analysis['n']}):\n")
                if 'power_b' in analysis:
                    f.write(f"  Power Law b: {analysis['power_b']:.3f}\n")
                    f.write(f"  Diminishing Returns: {analysis.get('has_diminishing_returns', False)}\n")
                if 'correlation' in analysis and analysis['correlation']:
                    f.write(f"  Correlation: {analysis['correlation']:.3f}\n")
                f.write(f"  Max Spend: ${analysis.get('max_spend', 0):,.2f}\n")
                f.write(f"  Max Revenue: ${analysis.get('max_revenue', 0):,.2f}\n")
            f.write("\n")
        
        f.write("8. MODEL RECOMMENDATIONS\n")
        f.write("-"*100 + "\n")
        for rec in results['model_recommendations']:
            priority_marker = "🔴" if rec['priority'] == 'high' else "🟡" if rec['priority'] == 'medium' else "🟢"
            f.write(f"{priority_marker} [{rec['priority'].upper()}] {rec['type']}: {rec['message']}\n")
        
        if not results['model_recommendations']:
            f.write("  No specific recommendations - current models may be sufficient\n")
        
        f.write("\n" + "="*100 + "\n")


def main():
    """Run EDA analysis for all clients."""
    
    print("="*80)
    print("EXPLORATORY DATA ANALYSIS (EDA) - Spend-Revenue Relationships")
    print("="*80)
    
    for client_name in CLIENT_IDS.keys():
        print(f"\n{'='*80}")
        print(f"Analyzing: {client_name}")
        print(f"{'='*80}")
        
        try:
            # Fetch actual performance data
            print(f"  📊 Fetching data for {client_name}...")
            actual_data = fetch_actual_performance_data(client_name)
            
            if actual_data.empty:
                print(f"  ⚠️  No data available for {client_name}")
                continue
            
            # Prepare historical data for modeling
            print(f"  📊 Preparing historical data...")
            historical_data = prepare_historical_data_for_modeling(actual_data)
            
            if historical_data.empty:
                print(f"  ⚠️  Could not prepare historical data for {client_name}")
                continue
            
            print(f"  ✅ Prepared {len(historical_data)} observations")
            
            # Analyze patterns
            print(f"  🔍 Analyzing spend-revenue patterns...")
            results = analyze_spend_revenue_patterns(historical_data, client_name)
            
            # Create visualizations
            print(f"  📈 Creating visualizations...")
            create_visualizations(historical_data, results, client_name)
            
            # Generate report
            print(f"  📝 Generating report...")
            report_file = EDA_OUTPUT_DIR / f"{client_name.replace(' ', '_')}_EDA_Report.txt"
            generate_eda_report(results, report_file)
            print(f"  ✅ Report saved: {report_file.name}")
            
        except Exception as e:
            print(f"  ❌ Error analyzing {client_name}: {e}")
            import traceback
            traceback.print_exc()
    
    print(f"\n{'='*80}")
    print("✅ EDA Analysis Complete")
    print(f"Results saved to: {EDA_OUTPUT_DIR}")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()
