"""
Script to read and summarize Folders 5 and 6 for all clients.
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

def read_folder5_summary(client_dir):
    """Read Folder 5 ML Prediction summary."""
    folder5_dir = client_dir / "FOLDER5_ML_PREDICTION"
    if not folder5_dir.exists():
        return None
    
    # Look for product-level summary
    product_summary = find_latest_file(folder5_dir, "*_ML_Prediction_Summary_Product_*.txt")
    campaign_summary = find_latest_file(folder5_dir, "*_ML_Prediction_Summary_Campaign_*.txt")
    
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

def read_folder6_summary(client_dir):
    """Read Folder 6 Unified Product Comparison summary."""
    folder6_dir = client_dir / "FOLDER6_UNIFIED_PRODUCT_COMPARISON"
    if not folder6_dir.exists():
        return None
    
    # Look for unified comparison file
    comparison_file = find_latest_file(folder6_dir, "*_Unified_Product_Comparison_*.txt")
    
    if comparison_file:
        try:
            with open(comparison_file, 'r', encoding='utf-8') as f:
                return {
                    'file': comparison_file.name,
                    'content': f.read()
                }
        except Exception as e:
            return {'error': str(e)}
    
    return None

def main():
    """Main function to read all clients' Folders 5 and 6."""
    print("=" * 80)
    print("READING ALL CLIENTS - FOLDERS 5 & 6")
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
        
        # Folder 5
        print("\n📊 FOLDER 5 (ML Prediction Analysis):")
        folder5_data = read_folder5_summary(client_dir)
        if folder5_data:
            if 'product' in folder5_data:
                if 'error' in folder5_data['product']:
                    print(f"  ⚠️  Product Error: {folder5_data['product']['error']}")
                else:
                    print(f"  ✅ Product Summary: {folder5_data['product'].get('file', 'N/A')}")
                    # Extract key metrics
                    if 'content' in folder5_data['product']:
                        content = folder5_data['product']['content']
                        lines = content.split('\n')
                        for line in lines[:50]:  # First 50 lines usually have summary
                            if any(keyword in line for keyword in ['Total', 'Time Period', '< 90 days', '90 days to 1 year', '> 1 year', 'Predicted Conversions', 'Predicted Revenue', 'MAE', 'RMSE']):
                                if line.strip():
                                    print(f"    {line.strip()}")
            
            if 'campaign' in folder5_data:
                if 'error' in folder5_data['campaign']:
                    print(f"  ⚠️  Campaign Error: {folder5_data['campaign']['error']}")
                else:
                    print(f"  ✅ Campaign Summary: {folder5_data['campaign'].get('file', 'N/A')}")
                    if 'content' in folder5_data['campaign']:
                        content = folder5_data['campaign']['content']
                        lines = content.split('\n')
                        for line in lines[:50]:
                            if any(keyword in line for keyword in ['Total', 'Time Period', '< 90 days', '90 days to 1 year', '> 1 year', 'Predicted Conversions', 'Predicted Revenue', 'Campaign']):
                                if line.strip():
                                    print(f"    {line.strip()}")
        else:
            print("  ❌ No Folder 5 files found")
        
        # Folder 6
        print("\n🔗 FOLDER 6 (Unified Product Comparison):")
        folder6_data = read_folder6_summary(client_dir)
        if folder6_data:
            if 'error' in folder6_data:
                print(f"  ⚠️  Error: {folder6_data['error']}")
            else:
                print(f"  ✅ Found: {folder6_data.get('file', 'N/A')}")
                # Extract key metrics
                if 'content' in folder6_data:
                    content = folder6_data['content']
                    lines = content.split('\n')
                    for line in lines[:50]:  # First 50 lines usually have summary
                        if any(keyword in line for keyword in ['Total Products', 'Overspenders', 'Underspenders', 'ML Predictions', 'Opportunity Score', 'Top']):
                            if line.strip():
                                print(f"    {line.strip()}")
        else:
            print("  ❌ No Folder 6 files found")
        
        all_results[client_name] = {
            'folder5': folder5_data,
            'folder6': folder6_data
        }
    
    # Save summary
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    summary_file = RESULTS_DIR.parent / f"All_Clients_Folders_5_6_Summary_{timestamp}.txt"
    
    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("ALL CLIENTS - FOLDERS 5 & 6 SUMMARY\n")
        f.write("=" * 80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        for client_name, results in sorted(all_results.items()):
            f.write(f"\n{'='*80}\n")
            f.write(f"CLIENT: {client_name}\n")
            f.write(f"{'='*80}\n")
            
            if results['folder5']:
                f.write("\nFOLDER 5 (ML Prediction Analysis):\n")
                if 'product' in results['folder5']:
                    f.write("\n--- Product Level ---\n")
                    if 'content' in results['folder5']['product']:
                        f.write(results['folder5']['product']['content'][:2000])  # First 2000 chars
                        f.write("\n...\n")
                    else:
                        f.write(f"  Error: {results['folder5']['product'].get('error', 'Unknown')}\n")
                if 'campaign' in results['folder5']:
                    f.write("\n--- Campaign Level ---\n")
                    if 'content' in results['folder5']['campaign']:
                        f.write(results['folder5']['campaign']['content'][:2000])
                        f.write("\n...\n")
                    else:
                        f.write(f"  Error: {results['folder5']['campaign'].get('error', 'Unknown')}\n")
            
            if results['folder6']:
                f.write("\nFOLDER 6 (Unified Product Comparison):\n")
                if 'content' in results['folder6']:
                    f.write(results['folder6']['content'][:2000])
                    f.write("\n...\n")
                else:
                    f.write(f"  Error: {results['folder6'].get('error', 'Unknown')}\n")
    
    print(f"\n\n✅ Summary saved to: {summary_file.name}")
    print(f"   Full path: {summary_file}")

if __name__ == '__main__':
    main()





