"""Extract key insights from all EDA reports for all clients."""

import re
from pathlib import Path
from collections import defaultdict

RESULTS_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")
OUTPUT_FILE = Path(r"C:\Users\User\Documents\GeoStatbidPython\ALL_CLIENTS_EDA_INSIGHTS.md")

def extract_eda_insights(eda_file: Path) -> dict:
    """Extract key insights from an EDA report file."""
    insights = {}
    
    try:
        with open(eda_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract total rows/products
        total_match = re.search(r'Total (?:Rows|Products):\s*([\d,]+)', content)
        if total_match:
            insights['total_rows'] = int(total_match.group(1).replace(',', ''))
        
        # Extract conversions skewness
        conv_skew_match = re.search(r'Conversions:.*?Skewness:\s*([\d.]+)', content, re.DOTALL)
        if conv_skew_match:
            insights['conversions_skewness'] = float(conv_skew_match.group(1))
        
        # Extract revenue/conversion value skewness
        rev_skew_match = re.search(r'Conversion Value.*?Skewness:\s*([\d.]+)', content, re.DOTALL)
        if rev_skew_match:
            insights['revenue_skewness'] = float(rev_skew_match.group(1))
        
        # Extract zeros percentage for conversions
        zeros_match = re.search(r'Conversions.*?Zeros:\s*([\d,]+)\s*\([\s]*([\d.]+)%\)', content)
        if zeros_match:
            zeros_count = int(zeros_match.group(1).replace(',', ''))
            zeros_pct = float(zeros_match.group(2))
            insights['conversions_zeros_count'] = zeros_count
            insights['conversions_zeros_pct'] = zeros_pct
        
        # Extract non-zero values for conversions
        non_zero_match = re.search(r'Conversions:.*?Non-zero values:\s*([\d,]+)\s*\(([\d.]+)%\)', content, re.DOTALL)
        if non_zero_match:
            insights['conversions_non_zero'] = int(non_zero_match.group(1).replace(',', ''))
            insights['conversions_non_zero_pct'] = float(non_zero_match.group(2))
        
        # Extract mean for conversions
        conv_mean_match = re.search(r'Conversions:.*?Mean:\s*([\d.]+)', content, re.DOTALL)
        if conv_mean_match:
            insights['conversions_mean'] = float(conv_mean_match.group(1))
        
        # Extract std dev for conversions
        conv_std_match = re.search(r'Conversions:.*?Std Dev:\s*([\d.]+)', content, re.DOTALL)
        if conv_std_match:
            insights['conversions_std'] = float(conv_std_match.group(1))
        
        # Extract max for conversions
        conv_max_match = re.search(r'Conversions:.*?Max:\s*([\d.]+)', content, re.DOTALL)
        if conv_max_match:
            insights['conversions_max'] = float(conv_max_match.group(1))
        
    except Exception as e:
        print(f"  ⚠️  Error reading {eda_file.name}: {e}")
    
    return insights

def find_latest_eda_file(client_dir: Path) -> Path:
    """Find the most recent EDA report file for a client."""
    eda_files = list(client_dir.glob("*_EDA_Report_*.txt"))
    if eda_files:
        return sorted(eda_files, key=lambda x: x.stat().st_mtime)[-1]
    return None

def main():
    """Extract EDA insights from all clients."""
    all_insights = {}
    
    # Find all client directories
    client_dirs = [d for d in RESULTS_DIR.iterdir() if d.is_dir()]
    
    print(f"Found {len(client_dirs)} client directories")
    print("Extracting EDA insights...\n")
    
    for client_dir in sorted(client_dirs):
        client_name = client_dir.name
        folder1_dir = client_dir / "FOLDER1_COS"
        
        if folder1_dir.exists():
            latest_eda = find_latest_eda_file(folder1_dir)
            if latest_eda:
                insights = extract_eda_insights(latest_eda)
                if insights:
                    all_insights[client_name] = insights
                    print(f"  ✅ {client_name}: {len(insights)} insights extracted")
                else:
                    print(f"  ⚠️  {client_name}: No insights extracted")
            else:
                print(f"  ⚠️  {client_name}: No EDA file found")
        else:
            print(f"  ⚠️  {client_name}: FOLDER1_COS not found")
    
    # Generate markdown report
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write("# ALL CLIENTS - EDA INSIGHTS SUMMARY\n\n")
        f.write(f"**Generated:** {Path(__file__).stat().st_mtime}\n")
        f.write(f"**Total Clients:** {len(all_insights)}\n\n")
        f.write("---\n\n")
        
        # Summary statistics
        f.write("## SUMMARY STATISTICS\n\n")
        
        if all_insights:
            total_rows_list = [v.get('total_rows', 0) for v in all_insights.values() if 'total_rows' in v]
            skewness_list = [v.get('conversions_skewness', 0) for v in all_insights.values() if 'conversions_skewness' in v]
            zeros_pct_list = [v.get('conversions_zeros_pct', 0) for v in all_insights.values() if 'conversions_zeros_pct' in v]
            
            f.write(f"- **Total Clients Analyzed:** {len(all_insights)}\n")
            if total_rows_list:
                f.write(f"- **Average Dataset Size:** {sum(total_rows_list) / len(total_rows_list):,.0f} rows\n")
                f.write(f"- **Min Dataset Size:** {min(total_rows_list):,} rows\n")
                f.write(f"- **Max Dataset Size:** {max(total_rows_list):,} rows\n")
            if skewness_list:
                f.write(f"- **Average Conversions Skewness:** {sum(skewness_list) / len(skewness_list):.2f}\n")
                f.write(f"- **Max Skewness:** {max(skewness_list):.2f}\n")
            if zeros_pct_list:
                f.write(f"- **Average Zeros Percentage:** {sum(zeros_pct_list) / len(zeros_pct_list):.1f}%\n")
                f.write(f"- **Max Zeros Percentage:** {max(zeros_pct_list):.1f}%\n")
        
        f.write("\n---\n\n")
        
        # Detailed client-by-client breakdown
        f.write("## CLIENT-BY-CLIENT BREAKDOWN\n\n")
        
        for client_name in sorted(all_insights.keys()):
            insights = all_insights[client_name]
            f.write(f"### {client_name}\n\n")
            
            if 'total_rows' in insights:
                f.write(f"- **Dataset Size:** {insights['total_rows']:,} rows\n")
            
            if 'conversions_skewness' in insights:
                skew = insights['conversions_skewness']
                f.write(f"- **Conversions Skewness:** {skew:.2f}")
                if skew > 10:
                    f.write(" ⚠️ **Very High** (highly skewed data)")
                elif skew > 5:
                    f.write(" ⚠️ **High** (skewed data)")
                elif skew > 2:
                    f.write(" ℹ️ **Moderate** (somewhat skewed)")
                else:
                    f.write(" ✅ **Low** (relatively normal)")
                f.write("\n")
            
            if 'conversions_zeros_pct' in insights:
                zeros_pct = insights['conversions_zeros_pct']
                f.write(f"- **Zeros Percentage:** {zeros_pct:.1f}%")
                if zeros_pct > 95:
                    f.write(" ⚠️ **Very Sparse** (most values are zero)")
                elif zeros_pct > 90:
                    f.write(" ⚠️ **Sparse** (many zeros)")
                elif zeros_pct > 80:
                    f.write(" ℹ️ **Moderately Sparse**")
                else:
                    f.write(" ✅ **Dense** (few zeros)")
                f.write("\n")
            
            if 'conversions_non_zero_pct' in insights:
                f.write(f"- **Non-Zero Conversions:** {insights['conversions_non_zero']:,} ({insights['conversions_non_zero_pct']:.2f}%)\n")
            
            if 'conversions_mean' in insights:
                f.write(f"- **Mean Conversions:** {insights['conversions_mean']:.4f}\n")
            
            if 'conversions_std' in insights:
                f.write(f"- **Std Dev Conversions:** {insights['conversions_std']:.4f}\n")
            
            if 'conversions_max' in insights:
                f.write(f"- **Max Conversions:** {insights['conversions_max']:.2f}\n")
            
            f.write("\n")
        
        # Recommendations based on insights
        f.write("---\n\n")
        f.write("## RECOMMENDATIONS FOR MODEL SELECTION\n\n")
        
        f.write("### High Skewness (>10):\n")
        high_skew_clients = [k for k, v in all_insights.items() if v.get('conversions_skewness', 0) > 10]
        if high_skew_clients:
            for client in high_skew_clients:
                f.write(f"- **{client}**: Consider log transformation or robust models\n")
        else:
            f.write("- None\n")
        
        f.write("\n### Very Sparse Data (>95% zeros):\n")
        sparse_clients = [k for k, v in all_insights.items() if v.get('conversions_zeros_pct', 0) > 95]
        if sparse_clients:
            for client in sparse_clients:
                f.write(f"- **{client}**: Consider zero-inflated models or feature engineering\n")
        else:
            f.write("- None\n")
        
        f.write("\n### Small Datasets (<500 rows):\n")
        small_clients = [k for k, v in all_insights.items() if v.get('total_rows', 0) < 500 and v.get('total_rows', 0) > 0]
        if small_clients:
            for client in small_clients:
                f.write(f"- **{client}**: Use simpler models (Ridge/Lasso) with strong regularization\n")
        else:
            f.write("- None\n")
        
        f.write("\n### Large Datasets (>100K rows):\n")
        large_clients = [k for k, v in all_insights.items() if v.get('total_rows', 0) > 100000]
        if large_clients:
            for client in large_clients:
                f.write(f"- **{client}**: Random Forest or Gradient Boosting should work well\n")
        else:
            f.write("- None\n")
    
    print(f"\n✅ EDA insights extracted and saved to: {OUTPUT_FILE}")
    print(f"   Total clients: {len(all_insights)}")

if __name__ == "__main__":
    main()



