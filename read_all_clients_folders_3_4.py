"""
Script to read and summarize Folders 3 and 4 for all clients.
"""

from pathlib import Path
import pandas as pd
from datetime import datetime

RESULTS_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")

def find_latest_file(directory, pattern):
    """Find the latest file matching pattern in directory."""
    if not directory.exists():
        return None
    files = list(directory.glob(pattern))
    if not files:
        return None
    return max(files, key=lambda p: p.stat().st_mtime)

def read_folder3_summary(client_dir):
    """Read Folder 3 ML summary."""
    folder3_dir = client_dir / "FOLDER3_ML"
    if not folder3_dir.exists():
        return None
    
    # Look for summary file
    summary_file = find_latest_file(folder3_dir, "*_ML_Summary_*.txt")
    if summary_file:
        try:
            with open(summary_file, 'r', encoding='utf-8') as f:
                content = f.read()
            return {
                'file': summary_file.name,
                'content': content
            }
        except Exception as e:
            return {'error': str(e)}
    return None

def read_folder4_summary(client_dir):
    """Read Folder 4 ROI summary."""
    folder4_dir = client_dir / "FOLDER4_ROI"
    if not folder4_dir.exists():
        return None
    
    # Look for product-level summary
    product_summary = find_latest_file(folder4_dir, "*_ROI_Summary_Product_*.txt")
    campaign_summary = find_latest_file(folder4_dir, "*_ROI_Summary_Campaign_*.txt")
    
    result = {}
    if product_summary:
        try:
            with open(product_summary, 'r', encoding='utf-8') as f:
                result['product'] = {
                    'file': product_summary.name,
                    'content': f.read()
                }
        except Exception as e:
            result['product'] = {'error': str(e)}
    
    if campaign_summary:
        try:
            with open(campaign_summary, 'r', encoding='utf-8') as f:
                result['campaign'] = {
                    'file': campaign_summary.name,
                    'content': f.read()
                }
        except Exception as e:
            result['campaign'] = {'error': str(e)}
    
    return result if result else None

def main():
    """Main function to read all clients' Folders 3 and 4."""
    print("=" * 80)
    print("READING ALL CLIENTS - FOLDERS 3 & 4")
    print("=" * 80)
    print(f"Results directory: {RESULTS_DIR}\n")
    
    if not RESULTS_DIR.exists():
        print(f"❌ Results directory does not exist: {RESULTS_DIR}")
        return
    
    # Get all client directories
    client_dirs = [d for d in RESULTS_DIR.iterdir() if d.is_dir()]
    client_dirs.sort(key=lambda x: x.name)
    
    print(f"Found {len(client_dirs)} client directories\n")
    
    all_results = {}
    
    for client_dir in client_dirs:
        client_name = client_dir.name
        print(f"\n{'='*80}")
        print(f"CLIENT: {client_name}")
        print(f"{'='*80}")
        
        # Folder 3
        print("\n📊 FOLDER 3 (ML Analysis):")
        folder3_data = read_folder3_summary(client_dir)
        if folder3_data:
            if 'error' in folder3_data:
                print(f"  ⚠️  Error: {folder3_data['error']}")
            else:
                print(f"  ✅ Found: {folder3_data['file']}")
                # Extract key metrics
                content = folder3_data['content']
                if 'R² Score' in content or 'R-squared' in content:
                    # Try to extract R² scores
                    lines = content.split('\n')
                    for line in lines:
                        if 'R²' in line or 'R-squared' in line or 'R2' in line:
                            print(f"    {line.strip()}")
        else:
            print("  ❌ No Folder 3 files found")
        
        # Folder 4
        print("\n💰 FOLDER 4 (ROI Analysis):")
        folder4_data = read_folder4_summary(client_dir)
        if folder4_data:
            if 'product' in folder4_data:
                print(f"  ✅ Product Summary: {folder4_data['product'].get('file', 'N/A')}")
                # Extract key metrics
                if 'content' in folder4_data['product']:
                    content = folder4_data['product']['content']
                    # Look for key stats
                    lines = content.split('\n')
                    for line in lines[:50]:  # First 50 lines usually have summary
                        if any(keyword in line for keyword in ['Total', 'Overspenders', 'Underspenders', 'Potential Savings', 'Additional Revenue']):
                            if line.strip():
                                print(f"    {line.strip()}")
            
            if 'campaign' in folder4_data:
                print(f"  ✅ Campaign Summary: {folder4_data['campaign'].get('file', 'N/A')}")
                if 'content' in folder4_data['campaign']:
                    content = folder4_data['campaign']['content']
                    lines = content.split('\n')
                    for line in lines[:50]:
                        if any(keyword in line for keyword in ['Total', 'Overspenders', 'Underspenders', 'Potential Savings', 'Additional Revenue']):
                            if line.strip():
                                print(f"    {line.strip()}")
        else:
            print("  ❌ No Folder 4 files found")
        
        all_results[client_name] = {
            'folder3': folder3_data,
            'folder4': folder4_data
        }
    
    # Save summary
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    summary_file = RESULTS_DIR.parent / f"All_Clients_Folders_3_4_Summary_{timestamp}.txt"
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("ALL CLIENTS - FOLDERS 3 & 4 SUMMARY\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        for client_name, results in sorted(all_results.items()):
            f.write(f"\n{'='*80}\n")
            f.write(f"CLIENT: {client_name}\n")
            f.write(f"{'='*80}\n")
            
            if results['folder3']:
                f.write("\nFOLDER 3 (ML Analysis):\n")
                if 'content' in results['folder3']:
                    f.write(results['folder3']['content'][:2000])  # First 2000 chars
                    f.write("\n...\n")
                else:
                    f.write(f"  Error: {results['folder3'].get('error', 'Unknown')}\n")
            
            if results['folder4']:
                f.write("\nFOLDER 4 (ROI Analysis):\n")
                if 'product' in results['folder4'] and 'content' in results['folder4']['product']:
                    f.write("\n--- Product Level ---\n")
                    f.write(results['folder4']['product']['content'][:2000])
                    f.write("\n...\n")
                if 'campaign' in results['folder4'] and 'content' in results['folder4']['campaign']:
                    f.write("\n--- Campaign Level ---\n")
                    f.write(results['folder4']['campaign']['content'][:2000])
                    f.write("\n...\n")
    
    print(f"\n\n✅ Summary saved to: {summary_file.name}")
    print(f"   Full path: {summary_file}")

if __name__ == '__main__':
    main()





