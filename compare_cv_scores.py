import re
from pathlib import Path
from collections import defaultdict

def extract_client_cv_scores(file_path):
    """Extract CV R² scores for each client from summary file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Split by client sections
    client_sections = re.split(r'CLIENT: (.+?)\n', content)[1:]
    
    results = {}
    for i in range(0, len(client_sections), 2):
        if i + 1 >= len(client_sections):
            break
        
        client_name = client_sections[i].strip()
        client_content = client_sections[i + 1]
        
        # Find all CV R² scores in this section
        cv_matches = list(re.finditer(r'CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content))
        
        # Random Forest is usually the second one (after Linear Regression)
        # Look for "Random Forest" before the CV R² score
        conv_cv = None
        rev_cv = None
        
        # Find conversions CV R² (first Random Forest)
        rf_section = re.search(r'Random Forest.*?CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content, re.DOTALL)
        if rf_section:
            conv_cv = float(rf_section.group(1))
        
        # Find revenue CV R² (second Random Forest, in REVENUE PREDICTION section)
        revenue_section = re.search(r'MODEL RESULTS: REVENUE PREDICTION.*?Random Forest.*?CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content, re.DOTALL)
        if revenue_section:
            rev_cv = float(revenue_section.group(1))
        
        # Fallback: if we have multiple CV R² scores, take the second one for conversions
        if conv_cv is None and len(cv_matches) >= 2:
            conv_cv = float(cv_matches[1].group(1))
        
        # And the fourth one for revenue (if exists)
        if rev_cv is None and len(cv_matches) >= 4:
            rev_cv = float(cv_matches[3].group(1))
        
        results[client_name] = {
            'conversions_cv': conv_cv,
            'revenue_cv': rev_cv
        }
    
    return results

# Extract from both files
old_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_150432.txt')
new_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_203008.txt')

print("Extracting CV R² scores from old file...")
old_results = extract_client_cv_scores(old_file) if old_file.exists() else {}

print("Extracting CV R² scores from new file...")
new_results = extract_client_cv_scores(new_file)

# Create comparison
all_clients = sorted(set(list(old_results.keys()) + list(new_results.keys())))

# Write comparison to file
output_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\CV_R2_BEFORE_AFTER_COMPARISON.md')
with open(output_file, 'w', encoding='utf-8') as f:
    f.write("# CV R² SCORES - BEFORE vs AFTER PHASE 1 IMPROVEMENTS\n")
    f.write("=" * 120 + "\n\n")
    f.write("**Generated:** 2025-12-31\n\n")
    f.write("This report compares Cross-Validation R² (CV R²) scores for all clients before and after implementing Phase 1 improvements:\n")
    f.write("- More aggressive regularization\n")
    f.write("- Feature selection\n")
    f.write("- Outlier handling\n\n")
    
    f.write("## CONVERSIONS MODEL - CV R² COMPARISON\n")
    f.write("-" * 120 + "\n")
    f.write(f"{'Client':<35} {'Before (Old)':<18} {'After (New)':<18} {'Change':<18} {'% Change':<15} {'Status':<20}\n")
    f.write("-" * 120 + "\n")
    
    conv_improvements = []
    for client in all_clients:
        old_conv = old_results.get(client, {}).get('conversions_cv')
        new_conv = new_results.get(client, {}).get('conversions_cv')
        
        if new_conv is not None:
            if old_conv is not None:
                change = new_conv - old_conv
                if old_conv != 0:
                    pct_change = (change / abs(old_conv)) * 100
                else:
                    pct_change = 0 if change == 0 else float('inf')
                
                # Determine status
                if new_conv > 0.05:
                    status = "✅ GOOD"
                elif new_conv > 0:
                    status = "⚠️  LOW"
                elif new_conv > -0.1:
                    status = "⚠️  NEAR-ZERO"
                else:
                    status = "❌ OVERFIT"
                
                f.write(f"{client:<35} {old_conv:<18.4f} {new_conv:<18.4f} {change:+.4f} ({pct_change:+.1f}%) {status:<20}\n")
                conv_improvements.append((client, old_conv, new_conv, change, pct_change))
            else:
                status = "✅ GOOD" if new_conv > 0.05 else ("⚠️  LOW" if new_conv > 0 else "❌ OVERFIT")
                f.write(f"{client:<35} {'N/A (New Client)':<18} {new_conv:<18.4f} {'NEW':<18} {'NEW':<15} {status:<20}\n")
    
    f.write("\n\n## REVENUE MODEL - CV R² COMPARISON\n")
    f.write("-" * 120 + "\n")
    f.write(f"{'Client':<35} {'Before (Old)':<18} {'After (New)':<18} {'Change':<18} {'% Change':<15} {'Status':<20}\n")
    f.write("-" * 120 + "\n")
    
    rev_improvements = []
    for client in all_clients:
        old_rev = old_results.get(client, {}).get('revenue_cv')
        new_rev = new_results.get(client, {}).get('revenue_cv')
        
        if new_rev is not None:
            if old_rev is not None:
                change = new_rev - old_rev
                if old_rev != 0:
                    pct_change = (change / abs(old_rev)) * 100
                else:
                    pct_change = 0 if change == 0 else float('inf')
                
                # Determine status
                if new_rev > 0.05:
                    status = "✅ GOOD"
                elif new_rev > 0:
                    status = "⚠️  LOW"
                elif new_rev > -0.1:
                    status = "⚠️  NEAR-ZERO"
                else:
                    status = "❌ OVERFIT"
                
                f.write(f"{client:<35} {old_rev:<18.4f} {new_rev:<18.4f} {change:+.4f} ({pct_change:+.1f}%) {status:<20}\n")
                rev_improvements.append((client, old_rev, new_rev, change, pct_change))
            else:
                status = "✅ GOOD" if new_rev > 0.05 else ("⚠️  LOW" if new_rev > 0 else "❌ OVERFIT")
                f.write(f"{client:<35} {'N/A (New Client)':<18} {new_rev:<18.4f} {'NEW':<18} {'NEW':<15} {status:<20}\n")
    
    # Summary statistics
    f.write("\n\n## SUMMARY STATISTICS\n")
    f.write("=" * 120 + "\n\n")
    
    if conv_improvements:
        f.write("### Conversions Model Improvements\n\n")
        improvements = [imp[3] for imp in conv_improvements]
        pct_improvements = [imp[4] for imp in conv_improvements if abs(imp[1]) > 0.001]
        
        f.write(f"- **Total Clients Compared:** {len(conv_improvements)}\n")
        f.write(f"- **Average Improvement:** {sum(improvements)/len(improvements):+.4f}\n")
        if pct_improvements:
            f.write(f"- **Average % Improvement:** {sum(pct_improvements)/len(pct_improvements):+.1f}%\n")
        f.write(f"- **Clients Improved:** {sum(1 for imp in improvements if imp > 0)}\n")
        f.write(f"- **Clients Worsened:** {sum(1 for imp in improvements if imp < 0)}\n")
        f.write(f"- **Clients with Good Models (CV R² > 0.05) After:** {sum(1 for imp in conv_improvements if imp[2] > 0.05)}\n")
        f.write(f"- **Clients with Overfitting (CV R² < 0) After:** {sum(1 for imp in conv_improvements if imp[2] < 0)}\n")
    
    if rev_improvements:
        f.write("\n### Revenue Model Improvements\n\n")
        improvements = [imp[3] for imp in rev_improvements]
        pct_improvements = [imp[4] for imp in rev_improvements if abs(imp[1]) > 0.001]
        
        f.write(f"- **Total Clients Compared:** {len(rev_improvements)}\n")
        f.write(f"- **Average Improvement:** {sum(improvements)/len(improvements):+.4f}\n")
        if pct_improvements:
            f.write(f"- **Average % Improvement:** {sum(pct_improvements)/len(pct_improvements):+.1f}%\n")
        f.write(f"- **Clients Improved:** {sum(1 for imp in improvements if imp > 0)}\n")
        f.write(f"- **Clients Worsened:** {sum(1 for imp in improvements if imp < 0)}\n")
        f.write(f"- **Clients with Good Models (CV R² > 0.05) After:** {sum(1 for imp in rev_improvements if imp[2] > 0.05)}\n")
        f.write(f"- **Clients with Overfitting (CV R² < 0) After:** {sum(1 for imp in rev_improvements if imp[2] < 0)}\n")
    
    # Top improvements
    f.write("\n\n## TOP 10 IMPROVEMENTS (Conversions Model)\n")
    f.write("-" * 120 + "\n")
    conv_improvements_sorted = sorted(conv_improvements, key=lambda x: x[3], reverse=True)
    for i, (client, old, new, change, pct) in enumerate(conv_improvements_sorted[:10], 1):
        f.write(f"{i}. **{client}**: {old:.4f} → {new:.4f} (Change: {change:+.4f}, {pct:+.1f}%)\n")
    
    f.write("\n\n## TOP 10 IMPROVEMENTS (Revenue Model)\n")
    f.write("-" * 120 + "\n")
    rev_improvements_sorted = sorted(rev_improvements, key=lambda x: x[3], reverse=True)
    for i, (client, old, new, change, pct) in enumerate(rev_improvements_sorted[:10], 1):
        f.write(f"{i}. **{client}**: {old:.4f} → {new:.4f} (Change: {change:+.4f}, {pct:+.1f}%)\n")

print(f"\n✅ Comparison complete!")
print(f"📄 Results saved to: {output_file}")
print(f"\nFound {len(old_results)} clients in old file")
print(f"Found {len(new_results)} clients in new file")
print(f"Total clients to compare: {len(all_clients)}")



