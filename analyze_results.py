import re
from pathlib import Path

def extract_cv_scores(file_path):
    """Extract CV R² scores for all clients from summary file."""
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
        
        # Extract conversions CV R² - use pattern that handles superscript
        conv_match = re.search(r'CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content)
        conv_cv = float(conv_match.group(1)) if conv_match else None
        
        # Extract revenue CV R² (need to find the second occurrence)
        revenue_section = re.search(r'MODEL RESULTS: REVENUE PREDICTION.*?CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content, re.DOTALL)
        rev_cv = float(revenue_section.group(1)) if revenue_section else None
        
        # Also try simpler pattern for revenue - find all CV R² matches
        if rev_cv is None:
            rev_matches = list(re.finditer(r'CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', client_content))
            if len(rev_matches) >= 2:
                rev_cv = float(rev_matches[1].group(1))
        
        results[client_name] = {
            'conversions_cv': conv_cv,
            'revenue_cv': rev_cv
        }
    
    return results

# Extract from both files
new_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_203008.txt')
old_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_150432.txt')

new_results = extract_cv_scores(new_file)
old_results = extract_cv_scores(old_file) if old_file.exists() else {}

# Print comparison
print("=" * 100)
print("FOLDER 3 IMPROVEMENTS - COMPREHENSIVE COMPARISON")
print("=" * 100)
print(f"\n{'Client':<30} {'Metric':<15} {'Old CV R²':<15} {'New CV R²':<15} {'Change':<15} {'Status':<20}")
print("-" * 100)

all_clients = set(new_results.keys()) | set(old_results.keys())

for client in sorted(all_clients):
    new_conv = new_results.get(client, {}).get('conversions_cv')
    new_rev = new_results.get(client, {}).get('revenue_cv')
    old_conv = old_results.get(client, {}).get('conversions_cv')
    old_rev = old_results.get(client, {}).get('revenue_cv')
    
    # Conversions
    if new_conv is not None:
        if old_conv is not None:
            change = new_conv - old_conv
            change_pct = (change / abs(old_conv) * 100) if old_conv != 0 else 0
            if new_conv > 0.05:
                status = "✅ GOOD"
            elif new_conv > 0:
                status = "⚠️  LOW"
            else:
                status = "❌ OVERFIT"
            print(f"{client:<30} {'Conversions':<15} {old_conv:<15.4f} {new_conv:<15.4f} {change:+.4f} ({change_pct:+.1f}%) {status:<20}")
        else:
            status = "✅ GOOD" if new_conv > 0.05 else ("⚠️  LOW" if new_conv > 0 else "❌ OVERFIT")
            print(f"{client:<30} {'Conversions':<15} {'N/A':<15} {new_conv:<15.4f} {'NEW':<15} {status:<20}")
    
    # Revenue
    if new_rev is not None:
        if old_rev is not None:
            change = new_rev - old_rev
            change_pct = (change / abs(old_rev) * 100) if old_rev != 0 else 0
            if new_rev > 0.05:
                status = "✅ GOOD"
            elif new_rev > 0:
                status = "⚠️  LOW"
            else:
                status = "❌ OVERFIT"
            print(f"{client:<30} {'Revenue':<15} {old_rev:<15.4f} {new_rev:<15.4f} {change:+.4f} ({change_pct:+.1f}%) {status:<20}")
        else:
            status = "✅ GOOD" if new_rev > 0.05 else ("⚠️  LOW" if new_rev > 0 else "❌ OVERFIT")
            print(f"{client:<30} {'Revenue':<15} {'N/A':<15} {new_rev:<15.4f} {'NEW':<15} {status:<20}")

# Summary statistics
print("\n" + "=" * 100)
print("SUMMARY STATISTICS")
print("=" * 100)

new_conv_scores = [v['conversions_cv'] for v in new_results.values() if v['conversions_cv'] is not None]
new_rev_scores = [v['revenue_cv'] for v in new_results.values() if v['revenue_cv'] is not None]

if old_results:
    old_conv_scores = [v['conversions_cv'] for v in old_results.values() if v['conversions_cv'] is not None]
    old_rev_scores = [v['revenue_cv'] for v in old_results.values() if v['revenue_cv'] is not None]
    
    # Overfitting rate
    old_overfit_conv = sum(1 for s in old_conv_scores if s < 0) / len(old_conv_scores) * 100 if old_conv_scores else 0
    new_overfit_conv = sum(1 for s in new_conv_scores if s < 0) / len(new_conv_scores) * 100 if new_conv_scores else 0
    
    old_overfit_rev = sum(1 for s in old_rev_scores if s < 0) / len(old_rev_scores) * 100 if old_rev_scores else 0
    new_overfit_rev = sum(1 for s in new_rev_scores if s < 0) / len(new_rev_scores) * 100 if new_rev_scores else 0
    
    # Good models (CV R² > 0.05)
    old_good_conv = sum(1 for s in old_conv_scores if s > 0.05) / len(old_conv_scores) * 100 if old_conv_scores else 0
    new_good_conv = sum(1 for s in new_conv_scores if s > 0.05) / len(new_conv_scores) * 100 if new_conv_scores else 0
    
    old_good_rev = sum(1 for s in old_rev_scores if s > 0.05) / len(old_rev_scores) * 100 if old_rev_scores else 0
    new_good_rev = sum(1 for s in new_rev_scores if s > 0.05) / len(new_rev_scores) * 100 if new_rev_scores else 0
    
    print(f"\nConversions Model:")
    print(f"  Overfitting Rate: {old_overfit_conv:.1f}% → {new_overfit_conv:.1f}% (Change: {new_overfit_conv - old_overfit_conv:+.1f}%)")
    print(f"  Good Models (CV R² > 0.05): {old_good_conv:.1f}% → {new_good_conv:.1f}% (Change: {new_good_conv - old_good_conv:+.1f}%)")
    print(f"  Average CV R²: {sum(old_conv_scores)/len(old_conv_scores):.4f} → {sum(new_conv_scores)/len(new_conv_scores):.4f}")
    
    print(f"\nRevenue Model:")
    print(f"  Overfitting Rate: {old_overfit_rev:.1f}% → {new_overfit_rev:.1f}% (Change: {new_overfit_rev - old_overfit_rev:+.1f}%)")
    print(f"  Good Models (CV R² > 0.05): {old_good_rev:.1f}% → {new_good_rev:.1f}% (Change: {new_good_rev - old_good_rev:+.1f}%)")
    print(f"  Average CV R²: {sum(old_rev_scores)/len(old_rev_scores):.4f} → {sum(new_rev_scores)/len(new_rev_scores):.4f}")

print(f"\nTotal Clients Analyzed: {len(new_results)}")

