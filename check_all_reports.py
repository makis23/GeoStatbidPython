"""
Check all reports in the results directory.
Analyzes all TXT, XLSX, and PNG files across all client folders.
"""

from pathlib import Path
from collections import defaultdict
import pandas as pd

RESULTS_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")

def analyze_reports():
    """Analyze all reports in the results directory."""
    
    print("=" * 80)
    print("ANALYZING ALL REPORTS IN RESULTS DIRECTORY")
    print("=" * 80)
    print(f"Directory: {RESULTS_DIR}\n")
    
    # Find all client directories
    client_dirs = [d for d in RESULTS_DIR.iterdir() if d.is_dir()]
    client_dirs.sort()
    
    print(f"Found {len(client_dirs)} client directories\n")
    
    # Statistics
    stats = {
        'clients': {},
        'total_txt': 0,
        'total_xlsx': 0,
        'total_png': 0,
        'folder_structure': defaultdict(set)
    }
    
    # Analyze each client
    for client_dir in client_dirs:
        client_name = client_dir.name
        print(f"\n{'='*80}")
        print(f"CLIENT: {client_name}")
        print(f"{'='*80}")
        
        client_stats = {
            'txt_files': [],
            'xlsx_files': [],
            'png_files': [],
            'folders': []
        }
        
        # Find all files
        txt_files = list(client_dir.rglob("*.txt"))
        xlsx_files = [f for f in client_dir.rglob("*.xlsx") if not f.name.startswith("~$")]
        png_files = list(client_dir.rglob("*.png"))
        
        client_stats['txt_files'] = txt_files
        client_stats['xlsx_files'] = xlsx_files
        client_stats['png_files'] = png_files
        
        # Find folders
        folders = [d for d in client_dir.rglob("*") if d.is_dir()]
        client_stats['folders'] = [f.relative_to(client_dir) for f in folders]
        
        # Track folder structure
        for folder in folders:
            rel_path = folder.relative_to(client_dir)
            stats['folder_structure'][rel_path].add(client_name)
        
        stats['clients'][client_name] = client_stats
        stats['total_txt'] += len(txt_files)
        stats['total_xlsx'] += len(xlsx_files)
        stats['total_png'] += len(png_files)
        
        # Print summary
        print(f"  TXT files: {len(txt_files)}")
        print(f"  XLSX files: {len(xlsx_files)}")
        print(f"  PNG files: {len(png_files)}")
        print(f"  Folders: {len(folders)}")
        
        # Show folder structure
        folder_names = sorted(set([f.parts[0] if len(f.parts) > 0 else str(f) for f in client_stats['folders']]))
        if folder_names:
            print(f"  Folder types: {', '.join(folder_names[:10])}")
            if len(folder_names) > 10:
                print(f"    ... and {len(folder_names) - 10} more")
        
        # Show some example files
        if txt_files:
            print(f"\n  Sample TXT files:")
            for f in txt_files[:5]:
                rel_path = f.relative_to(client_dir)
                print(f"    - {rel_path}")
            if len(txt_files) > 5:
                print(f"    ... and {len(txt_files) - 5} more")
        
        if xlsx_files:
            print(f"\n  Sample XLSX files:")
            for f in xlsx_files[:3]:
                rel_path = f.relative_to(client_dir)
                print(f"    - {rel_path}")
            if len(xlsx_files) > 3:
                print(f"    ... and {len(xlsx_files) - 3} more")
    
    # Overall summary
    print(f"\n\n{'='*80}")
    print("OVERALL SUMMARY")
    print(f"{'='*80}")
    print(f"Total Clients: {len(client_dirs)}")
    print(f"Total TXT files: {stats['total_txt']:,}")
    print(f"Total XLSX files: {stats['total_xlsx']:,}")
    print(f"Total PNG files: {stats['total_png']:,}")
    
    # Common folder structure
    print(f"\nCommon Folder Structure:")
    common_folders = sorted(stats['folder_structure'].keys(), key=lambda x: len(stats['folder_structure'][x]), reverse=True)
    for folder in common_folders[:15]:
        clients_with_folder = len(stats['folder_structure'][folder])
        print(f"  {folder}: {clients_with_folder} clients")
    
    # Clients with most files
    print(f"\nClients with Most Files:")
    client_file_counts = []
    for client_name, client_stats in stats['clients'].items():
        total = len(client_stats['txt_files']) + len(client_stats['xlsx_files']) + len(client_stats['png_files'])
        client_file_counts.append((client_name, total))
    
    client_file_counts.sort(key=lambda x: x[1], reverse=True)
    for client_name, count in client_file_counts[:10]:
        print(f"  {client_name}: {count:,} files")
    
    print("\n" + "=" * 80)

if __name__ == '__main__':
    analyze_reports()





