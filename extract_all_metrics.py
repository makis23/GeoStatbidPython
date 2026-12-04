import re
from pathlib import Path
import json

def extract_all_metrics(file_path):
    """Extract all R² and CV R² scores for each client from summary file."""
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
        
        # Initialize metrics
        metrics = {
            'conversions': {
                'linear_r2': None,
                'linear_cv_r2': None,
                'rf_r2': None,
                'rf_cv_r2': None
            },
            'revenue': {
                'linear_r2': None,
                'linear_cv_r2': None,
                'rf_r2': None,
                'rf_cv_r2': None
            }
        }
        
        # Extract CONVERSIONS PREDICTION section
        conv_section = re.search(r'MODEL RESULTS: CONVERSIONS PREDICTION(.*?)(?=MODEL RESULTS: REVENUE PREDICTION|3\. TOP|FOLDER 4)', client_content, re.DOTALL)
        if conv_section:
            conv_text = conv_section.group(1)
            
            # Linear Regression metrics
            linear_r2 = re.search(r'Linear Regression:.*?R² Score:\s*([\d\.-]+)', conv_text, re.DOTALL)
            linear_cv = re.search(r'Linear Regression:.*?CV R[²2]\s*\(mean\):\s*([\d\.-]+)', conv_text, re.DOTALL)
            
            if linear_r2:
                metrics['conversions']['linear_r2'] = float(linear_r2.group(1))
            if linear_cv:
                metrics['conversions']['linear_cv_r2'] = float(linear_cv.group(1))
            
            # Random Forest metrics
            rf_r2 = re.search(r'Random Forest.*?R² Score:\s*([\d\.-]+)', conv_text, re.DOTALL)
            rf_cv = re.search(r'Random Forest.*?CV R[²2]\s*\(mean\):\s*([\d\.-]+)', conv_text, re.DOTALL)
            
            if rf_r2:
                metrics['conversions']['rf_r2'] = float(rf_r2.group(1))
            if rf_cv:
                metrics['conversions']['rf_cv_r2'] = float(rf_cv.group(1))
        
        # Extract REVENUE PREDICTION section
        rev_section = re.search(r'MODEL RESULTS: REVENUE PREDICTION(.*?)(?=3\. TOP|FOLDER 4|$)', client_content, re.DOTALL)
        if rev_section:
            rev_text = rev_section.group(1)
            
            # Linear Regression metrics
            linear_r2 = re.search(r'Linear Regression:.*?R² Score:\s*([\d\.-]+)', rev_text, re.DOTALL)
            linear_cv = re.search(r'Linear Regression:.*?CV R[²2]\s*\(mean\):\s*([\d\.-]+)', rev_text, re.DOTALL)
            
            if linear_r2:
                metrics['revenue']['linear_r2'] = float(linear_r2.group(1))
            if linear_cv:
                metrics['revenue']['linear_cv_r2'] = float(linear_cv.group(1))
            
            # Random Forest metrics
            rf_r2 = re.search(r'Random Forest.*?R² Score:\s*([\d\.-]+)', rev_text, re.DOTALL)
            rf_cv = re.search(r'Random Forest.*?CV R[²2]\s*\(mean\):\s*([\d\.-]+)', rev_text, re.DOTALL)
            
            if rf_r2:
                metrics['revenue']['rf_r2'] = float(rf_r2.group(1))
            if rf_cv:
                metrics['revenue']['rf_cv_r2'] = float(rf_cv.group(1))
        
        results[client_name] = metrics
    
    return results

# Extract from both files
old_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_150432.txt')
new_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_203008.txt')

print("Extracting metrics from OLD file...")
old_results = extract_all_metrics(old_file) if old_file.exists() else {}

print("Extracting metrics from NEW file...")
new_results = extract_all_metrics(new_file)

# Get all clients
all_clients = sorted(set(list(old_results.keys()) + list(new_results.keys())))

# Create comprehensive comparison
output_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\ALL_METRICS_BEFORE_AFTER_COMPARISON.md')
with open(output_file, 'w', encoding='utf-8') as f:
    f.write("# COMPLETE METRICS COMPARISON - BEFORE vs AFTER PHASE 1 IMPROVEMENTS\n")
    f.write("=" * 150 + "\n\n")
    f.write("**Generated:** 2025-12-31\n\n")
    f.write("This report compares ALL R² and CV R² scores for all clients before and after Phase 1 improvements.\n\n")
    
    # CONVERSIONS MODEL
    f.write("## CONVERSIONS MODEL - COMPLETE METRICS\n")
    f.write("=" * 150 + "\n\n")
    f.write("### Random Forest (Best Model)\n")
    f.write("-" * 150 + "\n")
    f.write(f"{'Client':<35} {'R² (Before)':<15} {'R² (After)':<15} {'CV R² (Before)':<18} {'CV R² (After)':<18} {'R² Change':<15} {'CV R² Change':<18} {'Status':<20}\n")
    f.write("-" * 150 + "\n")
    
    for client in all_clients:
        old_conv = old_results.get(client, {}).get('conversions', {})
        new_conv = new_results.get(client, {}).get('conversions', {})
        
        old_r2 = old_conv.get('rf_r2')
        new_r2 = new_conv.get('rf_r2')
        old_cv = old_conv.get('rf_cv_r2')
        new_cv = new_conv.get('rf_cv_r2')
        
        if new_r2 is not None or new_cv is not None:
            r2_change = (new_r2 - old_r2) if (old_r2 is not None and new_r2 is not None) else None
            cv_change = (new_cv - old_cv) if (old_cv is not None and new_cv is not None) else None
            
            # Status based on CV R²
            if new_cv is not None:
                if new_cv > 0.05:
                    status = "✅ GOOD"
                elif new_cv > 0:
                    status = "⚠️  LOW"
                elif new_cv > -0.1:
                    status = "⚠️  NEAR-ZERO"
                else:
                    status = "❌ OVERFIT"
            else:
                status = "N/A"
            
            old_r2_str = f"{old_r2:.4f}" if old_r2 is not None else "N/A"
            new_r2_str = f"{new_r2:.4f}" if new_r2 is not None else "N/A"
            old_cv_str = f"{old_cv:.4f}" if old_cv is not None else "N/A"
            new_cv_str = f"{new_cv:.4f}" if new_cv is not None else "N/A"
            r2_change_str = f"{r2_change:+.4f}" if r2_change is not None else "N/A"
            cv_change_str = f"{cv_change:+.4f}" if cv_change is not None else "N/A"
            
            f.write(f"{client:<35} {old_r2_str:<15} {new_r2_str:<15} {old_cv_str:<18} {new_cv_str:<18} {r2_change_str:<15} {cv_change_str:<18} {status:<20}\n")
    
    # REVENUE MODEL
    f.write("\n\n## REVENUE MODEL - COMPLETE METRICS\n")
    f.write("=" * 150 + "\n\n")
    f.write("### Random Forest (Best Model)\n")
    f.write("-" * 150 + "\n")
    f.write(f"{'Client':<35} {'R² (Before)':<15} {'R² (After)':<15} {'CV R² (Before)':<18} {'CV R² (After)':<18} {'R² Change':<15} {'CV R² Change':<18} {'Status':<20}\n")
    f.write("-" * 150 + "\n")
    
    for client in all_clients:
        old_rev = old_results.get(client, {}).get('revenue', {})
        new_rev = new_results.get(client, {}).get('revenue', {})
        
        old_r2 = old_rev.get('rf_r2')
        new_r2 = new_rev.get('rf_r2')
        old_cv = old_rev.get('rf_cv_r2')
        new_cv = new_rev.get('rf_cv_r2')
        
        if new_r2 is not None or new_cv is not None:
            r2_change = (new_r2 - old_r2) if (old_r2 is not None and new_r2 is not None) else None
            cv_change = (new_cv - old_cv) if (old_cv is not None and new_cv is not None) else None
            
            # Status based on CV R²
            if new_cv is not None:
                if new_cv > 0.05:
                    status = "✅ GOOD"
                elif new_cv > 0:
                    status = "⚠️  LOW"
                elif new_cv > -0.1:
                    status = "⚠️  NEAR-ZERO"
                else:
                    status = "❌ OVERFIT"
            else:
                status = "N/A"
            
            old_r2_str = f"{old_r2:.4f}" if old_r2 is not None else "N/A"
            new_r2_str = f"{new_r2:.4f}" if new_r2 is not None else "N/A"
            old_cv_str = f"{old_cv:.4f}" if old_cv is not None else "N/A"
            new_cv_str = f"{new_cv:.4f}" if new_cv is not None else "N/A"
            r2_change_str = f"{r2_change:+.4f}" if r2_change is not None else "N/A"
            cv_change_str = f"{cv_change:+.4f}" if cv_change is not None else "N/A"
            
            f.write(f"{client:<35} {old_r2_str:<15} {new_r2_str:<15} {old_cv_str:<18} {new_cv_str:<18} {r2_change_str:<15} {cv_change_str:<18} {status:<20}\n")
    
    # Summary statistics
    f.write("\n\n## SUMMARY STATISTICS\n")
    f.write("=" * 150 + "\n\n")
    
    # Calculate statistics for conversions
    conv_improvements = []
    for client in all_clients:
        old_cv = old_results.get(client, {}).get('conversions', {}).get('rf_cv_r2')
        new_cv = new_results.get(client, {}).get('conversions', {}).get('rf_cv_r2')
        if old_cv is not None and new_cv is not None:
            conv_improvements.append((client, old_cv, new_cv, new_cv - old_cv))
    
    if conv_improvements:
        f.write("### Conversions Model (CV R²)\n\n")
        improvements = [imp[3] for imp in conv_improvements]
        f.write(f"- **Total Clients Compared:** {len(conv_improvements)}\n")
        f.write(f"- **Average CV R² Improvement:** {sum(improvements)/len(improvements):+.4f}\n")
        f.write(f"- **Clients Improved:** {sum(1 for imp in improvements if imp > 0)}\n")
        f.write(f"- **Clients Worsened:** {sum(1 for imp in improvements if imp < 0)}\n")
        f.write(f"- **Clients with Good Models (CV R² > 0.05) After:** {sum(1 for imp in conv_improvements if imp[2] > 0.05)}\n")
        f.write(f"- **Clients with Overfitting (CV R² < 0) After:** {sum(1 for imp in conv_improvements if imp[2] < 0)}\n\n")
    
    # Calculate statistics for revenue
    rev_improvements = []
    for client in all_clients:
        old_cv = old_results.get(client, {}).get('revenue', {}).get('rf_cv_r2')
        new_cv = new_results.get(client, {}).get('revenue', {}).get('rf_cv_r2')
        if old_cv is not None and new_cv is not None:
            rev_improvements.append((client, old_cv, new_cv, new_cv - old_cv))
    
    if rev_improvements:
        f.write("### Revenue Model (CV R²)\n\n")
        improvements = [imp[3] for imp in rev_improvements]
        f.write(f"- **Total Clients Compared:** {len(rev_improvements)}\n")
        f.write(f"- **Average CV R² Improvement:** {sum(improvements)/len(improvements):+.4f}\n")
        f.write(f"- **Clients Improved:** {sum(1 for imp in improvements if imp > 0)}\n")
        f.write(f"- **Clients Worsened:** {sum(1 for imp in improvements if imp < 0)}\n")
        f.write(f"- **Clients with Good Models (CV R² > 0.05) After:** {sum(1 for imp in rev_improvements if imp[2] > 0.05)}\n")
        f.write(f"- **Clients with Overfitting (CV R² < 0) After:** {sum(1 for imp in rev_improvements if imp[2] < 0)}\n")

# Also save as JSON for easy access
json_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\all_metrics_data.json')
with open(json_file, 'w', encoding='utf-8') as f:
    json.dump({
        'before': old_results,
        'after': new_results
    }, f, indent=2, default=str)

print(f"\n✅ Extraction complete!")
print(f"📄 Results saved to: {output_file}")
print(f"📄 JSON data saved to: {json_file}")
print(f"\nFound {len(old_results)} clients in old file")
print(f"Found {len(new_results)} clients in new file")
print(f"Total clients: {len(all_clients)}")



