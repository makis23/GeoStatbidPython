"""
Folder 4 ROI Analysis - Visualization Generator
Creates charts and graphs for team presentation based on cross-client analysis
"""

from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import seaborn as sns

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.figsize'] = (14, 8)
plt.rcParams['font.size'] = 10

###############################################################################
# CONFIGURATION
###############################################################################

RESULTS_BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
FOLDER4_PATTERN = "**/FOLDER4_ROI/*_ROI_Summary_Product_*.txt"

# Import parsing functions from analysis script
import sys
import importlib.util
spec = importlib.util.spec_from_file_location("analyze_folder4", OUTPUT_DIR / "ANALYZE_FOLDER4_RESULTS.py")
analyze_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze_module)
find_all_folder4_reports = analyze_module.find_all_folder4_reports
parse_roi_summary = analyze_module.parse_roi_summary

###############################################################################
# DATA LOADING
###############################################################################

def load_analysis_data() -> pd.DataFrame:
    """Load and prepare data for visualization."""
    reports = find_all_folder4_reports()
    all_metrics = []
    
    for report_path in reports:
        metrics = parse_roi_summary(report_path)
        if metrics:
            all_metrics.append(metrics)
    
    df = pd.DataFrame(all_metrics)
    
    # Get most recent per client
    df['file_date'] = pd.to_datetime(df['file_date'], errors='coerce')
    df_sorted = df.sort_values('file_date', ascending=False)
    df_latest = df_sorted.groupby('client').first().reset_index()
    
    # Convert numeric columns
    numeric_cols = ['total_products', 'total_cost', 'total_revenue', 'overall_roi',
                   'total_overspenders', 'worth_fixing_count', 'potential_savings',
                   'total_underspenders', 'worth_investing_count', 'additional_revenue',
                   'combined_gain', 'total_investment', 'overspender_fix_rate',
                   'underspender_invest_rate', 'cost_efficiency']
    
    for col in numeric_cols:
        if col in df_latest.columns:
            df_latest[col] = pd.to_numeric(df_latest[col], errors='coerce')
    
    return df_latest

###############################################################################
# VISUALIZATION FUNCTIONS
###############################################################################

def create_combined_gain_chart(df: pd.DataFrame, output_path: Path):
    """Create bar chart of top clients by combined potential gain."""
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # Get top 15 clients
    top_clients = df.nlargest(15, 'combined_gain')
    
    # Create horizontal bar chart
    colors = ['#4dabf7' if x < 100000 else '#51cf66' if x < 500000 else '#ffd43b' 
              for x in top_clients['combined_gain']]
    
    bars = ax.barh(range(len(top_clients)), top_clients['combined_gain'], color=colors)
    
    # Add value labels
    for i, (idx, row) in enumerate(top_clients.iterrows()):
        gain = row['combined_gain']
        ax.text(gain + gain*0.01, i, f'${gain:,.0f}', 
               va='center', fontweight='bold', fontsize=9)
    
    ax.set_yticks(range(len(top_clients)))
    ax.set_yticklabels(top_clients['client'], fontsize=10)
    ax.set_xlabel('Combined Potential Gain (USD)', fontsize=12, fontweight='bold')
    ax.set_title('Top 15 Clients by Combined Potential Gain\n(Savings + Additional Revenue)', 
                fontsize=14, fontweight='bold', pad=20)
    ax.grid(True, alpha=0.3, axis='x')
    
    # Add legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='#4dabf7', label='<$100K'),
        Patch(facecolor='#51cf66', label='$100K-$500K'),
        Patch(facecolor='#ffd43b', label='>$500K')
    ]
    ax.legend(handles=legend_elements, loc='lower right', title='Gain Tier')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_anomalies_summary_chart(df: pd.DataFrame, output_path: Path):
    """Create summary chart showing anomalies across clients."""
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle('Folder 4 ROI Analysis - Anomalies Summary', fontsize=16, fontweight='bold')
    
    # 1. Identical ROI Detection
    identical_roi_count = len(df[df['roi_fixing'] == 233.33]) if 'roi_fixing' in df.columns else 0
    varied_roi_count = len(df) - identical_roi_count
    
    axes[0, 0].pie([identical_roi_count, varied_roi_count], 
                  labels=[f'Identical ROI\n({identical_roi_count})', f'Varied ROI\n({varied_roi_count})'],
                  colors=['#ff6b6b', '#51cf66'], autopct='%1.1f%%', startangle=90,
                  textprops={'fontsize': 11, 'fontweight': 'bold'})
    axes[0, 0].set_title('ROI Calculation Status', fontsize=12, fontweight='bold')
    
    # 2. Payback Period Distribution
    if 'payback_overspenders' in df.columns:
        payback_data = df['payback_overspenders'].dropna()
        if len(payback_data) > 0:
            unique_paybacks = payback_data.nunique()
            axes[0, 1].bar(['Unique Payback\nPeriods'], [unique_paybacks], 
                          color='#ffd43b' if unique_paybacks < 5 else '#51cf66')
            axes[0, 1].set_ylabel('Count', fontsize=11)
            axes[0, 1].set_title(f'Payback Period Variation\n({unique_paybacks} unique values)', 
                               fontsize=12, fontweight='bold')
            axes[0, 1].grid(True, alpha=0.3, axis='y')
    
    # 3. Zero Invest Opportunities
    zero_invest = df[(df['total_underspenders'] > 100) & (df['worth_investing_count'] == 0)]
    has_invest = df[df['worth_investing_count'] > 0]
    
    axes[1, 0].bar(['Zero Invest\nOpportunities', 'Has Invest\nOpportunities'],
                   [len(zero_invest), len(has_invest)],
                   color=['#ff6b6b', '#51cf66'])
    axes[1, 0].set_ylabel('Number of Clients', fontsize=11)
    axes[1, 0].set_title('Investment Opportunities Status', fontsize=12, fontweight='bold')
    axes[1, 0].grid(True, alpha=0.3, axis='y')
    
    # Add value labels
    for i, v in enumerate([len(zero_invest), len(has_invest)]):
        axes[1, 0].text(i, v + 0.5, str(v), ha='center', fontweight='bold', fontsize=11)
    
    # 4. Fix Rate Distribution
    if 'overspender_fix_rate' in df.columns:
        fix_rates = df['overspender_fix_rate'].dropna()
        axes[1, 1].hist(fix_rates, bins=20, color='#4dabf7', edgecolor='black', alpha=0.7)
        axes[1, 1].axvline(fix_rates.mean(), color='red', linestyle='--', linewidth=2, 
                          label=f'Mean: {fix_rates.mean():.1f}%')
        axes[1, 1].set_xlabel('Overspender Fix Rate (%)', fontsize=11)
        axes[1, 1].set_ylabel('Number of Clients', fontsize=11)
        axes[1, 1].set_title('Distribution of Fix Rates', fontsize=12, fontweight='bold')
        axes[1, 1].legend()
        axes[1, 1].grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_efficiency_comparison_chart(df: pd.DataFrame, output_path: Path):
    """Create scatter plot comparing cost efficiency vs combined gain."""
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # Filter out NaN values
    plot_df = df[df['cost_efficiency'].notna() & df['combined_gain'].notna()].copy()
    
    # Create scatter plot
    scatter = ax.scatter(plot_df['cost_efficiency'], plot_df['combined_gain'], 
                        s=100, alpha=0.6, c=plot_df['combined_gain'], 
                        cmap='viridis', edgecolors='black', linewidth=1)
    
    # Add client labels for top performers
    top_gain = plot_df.nlargest(5, 'combined_gain')
    for idx, row in top_gain.iterrows():
        ax.annotate(row['client'], 
                   (row['cost_efficiency'], row['combined_gain']),
                   xytext=(5, 5), textcoords='offset points',
                   fontsize=9, fontweight='bold',
                   bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.7))
    
    ax.set_xlabel('Cost Efficiency (Revenue/Cost Ratio)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Combined Potential Gain (USD)', fontsize=12, fontweight='bold')
    ax.set_title('Cost Efficiency vs Combined Potential Gain\n(Size = Gain Amount)', 
                fontsize=14, fontweight='bold', pad=20)
    ax.set_xscale('log')  # Log scale for efficiency (wide range)
    ax.set_yscale('log')  # Log scale for gain (wide range)
    ax.grid(True, alpha=0.3)
    
    # Add colorbar
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label('Combined Gain (USD)', fontsize=11)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_opportunity_breakdown_chart(df: pd.DataFrame, output_path: Path):
    """Create stacked bar chart showing savings vs revenue opportunities."""
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # Get top 15 by combined gain
    top_clients = df.nlargest(15, 'combined_gain')
    
    # Prepare data
    savings = top_clients['potential_savings'].fillna(0)
    revenue = top_clients['additional_revenue'].fillna(0)
    
    x = np.arange(len(top_clients))
    width = 0.6
    
    bars1 = ax.bar(x, savings, width, label='Potential Savings', color='#4dabf7', alpha=0.8)
    bars2 = ax.bar(x, revenue, width, bottom=savings, label='Additional Revenue', color='#51cf66', alpha=0.8)
    
    ax.set_xlabel('Client', fontsize=12, fontweight='bold')
    ax.set_ylabel('Potential Gain (USD)', fontsize=12, fontweight='bold')
    ax.set_title('Top 15 Clients: Savings vs Revenue Opportunities', 
                fontsize=14, fontweight='bold', pad=20)
    ax.set_xticks(x)
    ax.set_xticklabels(top_clients['client'], rotation=45, ha='right', fontsize=9)
    ax.legend(loc='upper left', fontsize=11)
    ax.grid(True, alpha=0.3, axis='y')
    
    # Format y-axis
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x/1000:.0f}K'))
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_critical_issues_chart(df: pd.DataFrame, output_path: Path):
    """Create visual summary of critical issues."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    fig.suptitle('Critical Issues Detected Across All Clients', fontsize=16, fontweight='bold')
    
    # 1. Identical ROI
    identical_roi = len(df[df['roi_fixing'] == 233.33]) if 'roi_fixing' in df.columns else 0
    total = len(df)
    
    axes[0].bar(['Clients with\nIdentical ROI', 'Clients with\nVaried ROI'],
                [identical_roi, total - identical_roi],
                color=['#ff6b6b', '#51cf66'])
    axes[0].set_ylabel('Number of Clients', fontsize=11)
    axes[0].set_title(f'Identical ROI Issue\n({identical_roi}/{total} clients)', 
                     fontsize=12, fontweight='bold')
    axes[0].grid(True, alpha=0.3, axis='y')
    for i, v in enumerate([identical_roi, total - identical_roi]):
        axes[0].text(i, v + 0.5, str(v), ha='center', fontweight='bold', fontsize=11)
    
    # 2. Zero Invest Opportunities
    zero_invest = len(df[(df['total_underspenders'] > 100) & (df['worth_investing_count'] == 0)])
    
    axes[1].bar(['Zero Invest\nOpportunities', 'Has Invest\nOpportunities'],
                [zero_invest, total - zero_invest],
                color=['#ff6b6b', '#51cf66'])
    axes[1].set_ylabel('Number of Clients', fontsize=11)
    axes[1].set_title(f'Zero Invest Opportunities\n({zero_invest} clients affected)', 
                     fontsize=12, fontweight='bold')
    axes[1].grid(True, alpha=0.3, axis='y')
    for i, v in enumerate([zero_invest, total - zero_invest]):
        axes[1].text(i, v + 0.5, str(v), ha='center', fontweight='bold', fontsize=11)
    
    # 3. 100% Fix Rates
    high_fix_rate = len(df[df['overspender_fix_rate'] >= 99.9]) if 'overspender_fix_rate' in df.columns else 0
    
    axes[2].bar(['100% Fix Rate', 'Lower Fix Rate'],
                [high_fix_rate, total - high_fix_rate],
                color=['#ffd43b', '#4dabf7'])
    axes[2].set_ylabel('Number of Clients', fontsize=11)
    axes[2].set_title(f'Very High Fix Rates\n({high_fix_rate} clients at 100%)', 
                     fontsize=12, fontweight='bold')
    axes[2].grid(True, alpha=0.3, axis='y')
    for i, v in enumerate([high_fix_rate, total - high_fix_rate]):
        axes[2].text(i, v + 0.5, str(v), ha='center', fontweight='bold', fontsize=11)
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_invest_rate_analysis_chart(df: pd.DataFrame, output_path: Path):
    """Create analysis of invest rates across clients."""
    fig, axes = plt.subplots(2, 1, figsize=(14, 10))
    fig.suptitle('Underspender Invest Rate Analysis', fontsize=16, fontweight='bold')
    
    # Top: Invest rate distribution
    invest_rates = df['underspender_invest_rate'].dropna()
    
    axes[0].hist(invest_rates, bins=30, color='#4dabf7', edgecolor='black', alpha=0.7)
    axes[0].axvline(invest_rates.mean(), color='red', linestyle='--', linewidth=2,
                   label=f'Mean: {invest_rates.mean():.2f}%')
    axes[0].axvline(invest_rates.median(), color='green', linestyle='--', linewidth=2,
                   label=f'Median: {invest_rates.median():.2f}%')
    axes[0].set_xlabel('Underspender Invest Rate (%)', fontsize=11, fontweight='bold')
    axes[0].set_ylabel('Number of Clients', fontsize=11, fontweight='bold')
    axes[0].set_title('Distribution of Invest Rates', fontsize=12, fontweight='bold')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3, axis='y')
    
    # Bottom: Top clients by invest rate
    top_invest_rate = df.nlargest(10, 'underspender_invest_rate')
    
    bars = axes[1].barh(range(len(top_invest_rate)), top_invest_rate['underspender_invest_rate'],
                       color='#51cf66', alpha=0.8)
    
    for i, (idx, row) in enumerate(top_invest_rate.iterrows()):
        rate = row['underspender_invest_rate']
        count = row['worth_investing_count']
        axes[1].text(rate + rate*0.05, i, f'{rate:.2f}% ({count:.0f} products)', 
                    va='center', fontweight='bold', fontsize=9)
    
    axes[1].set_yticks(range(len(top_invest_rate)))
    axes[1].set_yticklabels(top_invest_rate['client'], fontsize=10)
    axes[1].set_xlabel('Invest Rate (%)', fontsize=11, fontweight='bold')
    axes[1].set_title('Top 10 Clients by Invest Rate', fontsize=12, fontweight='bold')
    axes[1].grid(True, alpha=0.3, axis='x')
    
    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

def create_summary_dashboard(df: pd.DataFrame, output_path: Path):
    """Create comprehensive summary dashboard."""
    fig = plt.figure(figsize=(20, 12))
    gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)
    
    fig.suptitle('Folder 4 ROI Analysis - Executive Dashboard', fontsize=18, fontweight='bold', y=0.98)
    
    # 1. Top clients by gain (top-left, spans 2 columns)
    ax1 = fig.add_subplot(gs[0, :2])
    top_gain = df.nlargest(10, 'combined_gain')
    colors = ['#ffd43b' if x > 1000000 else '#51cf66' if x > 100000 else '#4dabf7' 
              for x in top_gain['combined_gain']]
    bars = ax1.barh(range(len(top_gain)), top_gain['combined_gain'], color=colors)
    ax1.set_yticks(range(len(top_gain)))
    ax1.set_yticklabels(top_gain['client'], fontsize=10)
    ax1.set_xlabel('Combined Potential Gain (USD)', fontsize=11, fontweight='bold')
    ax1.set_title('Top 10 Clients by Combined Potential Gain', fontsize=12, fontweight='bold')
    ax1.grid(True, alpha=0.3, axis='x')
    for i, (idx, row) in enumerate(top_gain.iterrows()):
        gain = row['combined_gain']
        ax1.text(gain + gain*0.01, i, f'${gain:,.0f}', va='center', fontweight='bold', fontsize=9)
    
    # 2. Critical issues summary (top-right)
    ax2 = fig.add_subplot(gs[0, 2])
    identical_roi = len(df[df['roi_fixing'] == 233.33]) if 'roi_fixing' in df.columns else 0
    zero_invest = len(df[(df['total_underspenders'] > 100) & (df['worth_investing_count'] == 0)])
    total = len(df)
    
    issues = [identical_roi, zero_invest]
    labels = ['Identical\nROI', 'Zero Invest\nOps']
    colors_issues = ['#ff6b6b', '#ffd43b']
    
    bars = ax2.bar(labels, issues, color=colors_issues, alpha=0.8)
    ax2.set_ylabel('Number of Clients', fontsize=11, fontweight='bold')
    ax2.set_title('Critical Issues', fontsize=12, fontweight='bold')
    ax2.grid(True, alpha=0.3, axis='y')
    for i, v in enumerate(issues):
        ax2.text(i, v + 0.5, str(v), ha='center', fontweight='bold', fontsize=11)
    
    # 3. Efficiency vs Gain scatter (middle-left, spans 2 columns)
    ax3 = fig.add_subplot(gs[1, :2])
    plot_df = df[df['cost_efficiency'].notna() & df['combined_gain'].notna()].copy()
    scatter = ax3.scatter(plot_df['cost_efficiency'], plot_df['combined_gain'], 
                         s=150, alpha=0.6, c=plot_df['combined_gain'], 
                         cmap='viridis', edgecolors='black', linewidth=1)
    ax3.set_xlabel('Cost Efficiency (Revenue/Cost)', fontsize=11, fontweight='bold')
    ax3.set_ylabel('Combined Gain (USD)', fontsize=11, fontweight='bold')
    ax3.set_title('Efficiency vs Opportunity', fontsize=12, fontweight='bold')
    ax3.set_xscale('log')
    ax3.set_yscale('log')
    ax3.grid(True, alpha=0.3)
    
    # 4. Fix rate distribution (middle-right)
    ax4 = fig.add_subplot(gs[1, 2])
    if 'overspender_fix_rate' in df.columns:
        fix_rates = df['overspender_fix_rate'].dropna()
        ax4.hist(fix_rates, bins=15, color='#4dabf7', edgecolor='black', alpha=0.7)
        ax4.axvline(fix_rates.mean(), color='red', linestyle='--', linewidth=2,
                   label=f'Mean: {fix_rates.mean():.1f}%')
        ax4.set_xlabel('Fix Rate (%)', fontsize=10, fontweight='bold')
        ax4.set_ylabel('Clients', fontsize=10, fontweight='bold')
        ax4.set_title('Fix Rate Distribution', fontsize=11, fontweight='bold')
        ax4.legend(fontsize=9)
        ax4.grid(True, alpha=0.3, axis='y')
    
    # 5. Opportunity breakdown (bottom, spans 3 columns)
    ax5 = fig.add_subplot(gs[2, :])
    top_15 = df.nlargest(15, 'combined_gain')
    x = np.arange(len(top_15))
    width = 0.6
    savings = top_15['potential_savings'].fillna(0)
    revenue = top_15['additional_revenue'].fillna(0)
    
    bars1 = ax5.bar(x, savings, width, label='Potential Savings', color='#4dabf7', alpha=0.8)
    bars2 = ax5.bar(x, revenue, width, bottom=savings, label='Additional Revenue', color='#51cf66', alpha=0.8)
    
    ax5.set_xlabel('Client', fontsize=11, fontweight='bold')
    ax5.set_ylabel('Potential Gain (USD)', fontsize=11, fontweight='bold')
    ax5.set_title('Top 15 Clients: Savings vs Revenue Opportunities', fontsize=12, fontweight='bold')
    ax5.set_xticks(x)
    ax5.set_xticklabels(top_15['client'], rotation=45, ha='right', fontsize=9)
    ax5.legend(loc='upper left', fontsize=10)
    ax5.grid(True, alpha=0.3, axis='y')
    ax5.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x/1000:.0f}K'))
    
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Saved: {output_path.name}")

###############################################################################
# MAIN EXECUTION
###############################################################################

def main():
    print("=" * 100)
    print("FOLDER 4 ROI ANALYSIS - VISUALIZATION GENERATOR")
    print("=" * 100)
    print()
    
    # Load data
    print("Step 1: Loading analysis data...")
    df = load_analysis_data()
    print(f"  Loaded data for {len(df)} clients")
    
    # Create output directory
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    viz_dir = OUTPUT_DIR / f"Folder4_Visualizations_{timestamp}"
    viz_dir.mkdir(exist_ok=True)
    
    print(f"\nStep 2: Generating visualizations...")
    print(f"  Output directory: {viz_dir}")
    print()
    
    # Generate all visualizations
    try:
        create_combined_gain_chart(df, viz_dir / "1_Combined_Gain_Top_Clients.png")
        create_anomalies_summary_chart(df, viz_dir / "2_Anomalies_Summary.png")
        create_efficiency_comparison_chart(df, viz_dir / "3_Efficiency_vs_Gain.png")
        create_opportunity_breakdown_chart(df, viz_dir / "4_Opportunity_Breakdown.png")
        create_critical_issues_chart(df, viz_dir / "5_Critical_Issues.png")
        create_invest_rate_analysis_chart(df, viz_dir / "6_Invest_Rate_Analysis.png")
        create_summary_dashboard(df, viz_dir / "7_Executive_Dashboard.png")
        
        print(f"\n✓ All visualizations generated successfully!")
        print(f"  Location: {viz_dir}")
        print(f"  Total files: 7 charts")
        
    except Exception as e:
        print(f"\n⚠️  Error generating visualizations: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

