import re
from pathlib import Path

def extract_all_cv_scores(file_path):
    """Extract all CV R² scores from summary file."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find all CV R² scores with their context
    pattern = r'CLIENT: (.+?)\n.*?Random Forest.*?CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)'
    matches = re.findall(pattern, content, re.DOTALL)
    
    results = {}
    for match in matches:
        client = match[0].strip()
        if client not in results:
            results[client] = {'conversions': [], 'revenue': []}
        results[client]['conversions'].append(float(match[1]))
    
    # Now find revenue CV R² (second occurrence per client)
    for client in results.keys():
        client_section = re.search(rf'CLIENT: {re.escape(client)}\n(.*?)(?=CLIENT:|$)', content, re.DOTALL)
        if client_section:
            section = client_section.group(1)
            rev_matches = list(re.finditer(r'CV R[²2]\s*\(mean\):\s*(-?\d+\.\d+)', section))
            if len(rev_matches) >= 2:
                results[client]['revenue'].append(float(rev_matches[1].group(1)))
    
    # Simplify to single values
    simplified = {}
    for client, scores in results.items():
        simplified[client] = {
            'conversions_cv': scores['conversions'][0] if scores['conversions'] else None,
            'revenue_cv': scores['revenue'][0] if scores['revenue'] else None
        }
    
    return simplified

# Extract from new file
new_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\All_Clients_Folders_3_4_Summary_20251231_203008.txt')
new_results = extract_all_cv_scores(new_file)

# Write to output file
output_file = Path(r'C:\Users\User\Documents\GeoStatbidPython\cv_scores_extracted.txt')
with open(output_file, 'w', encoding='utf-8') as f:
    f.write("CLIENT CV R² SCORES (NEW RESULTS)\n")
    f.write("=" * 80 + "\n\n")
    for client in sorted(new_results.keys()):
        conv = new_results[client]['conversions_cv']
        rev = new_results[client]['revenue_cv']
        f.write(f"{client}:\n")
        f.write(f"  Conversions CV R²: {conv}\n" if conv is not None else "  Conversions CV R²: N/A\n")
        f.write(f"  Revenue CV R²: {rev}\n" if rev is not None else "  Revenue CV R²: N/A\n")
        f.write("\n")

print(f"Extracted CV R² scores for {len(new_results)} clients")
print(f"Results saved to: {output_file}")



