"""Read and display GSC Excel file contents."""

import pandas as pd
from pathlib import Path

# Find latest file (exclude temporary Excel lock files)
gsc_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython\results\Grovemade\GSC_DATA")
files = [f for f in gsc_dir.glob("*.xlsx") if not f.name.startswith("~$")]
if not files:
    print("No Excel files found!")
    exit()

latest_file = max(files, key=lambda x: x.stat().st_mtime)
print(f"Reading: {latest_file.name}\n")

# Read Excel file
xl = pd.ExcelFile(latest_file)
print(f"Total Sheets: {len(xl.sheet_names)}\n")
print("=" * 80)

# Read each sheet
for sheet_name in xl.sheet_names:
    df = pd.read_excel(latest_file, sheet_name=sheet_name)
    print(f"\n📊 SHEET: {sheet_name}")
    print(f"   Rows: {len(df):,}")
    print(f"   Columns: {len(df.columns)}")
    print(f"   Column Names: {', '.join(df.columns.tolist())}")
    
    # Show first few rows
    if len(df) > 0:
        print(f"\n   First 5 rows:")
        print(df.head().to_string())
    else:
        print("   (Empty sheet)")
    print("\n" + "-" * 80)

