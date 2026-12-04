"""Quick script to read and display COS Analysis Excel results."""

import pandas as pd
from pathlib import Path

results_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython\results\COS_Analysis")

# Read the main comparison file
comparison_file = results_dir / "Simply_Seattle_COS_Comparison_20260108_132803.xlsx"
if comparison_file.exists():
    print("=" * 80)
    print("SIMPLY SEATTLE COS COMPARISON - COLUMNS")
    print("=" * 80)
    df = pd.read_excel(comparison_file)
    print(f"\nTotal columns: {len(df.columns)}")
    print(f"Total rows: {len(df)}")
    print(f"\nColumns:")
    for i, col in enumerate(df.columns, 1):
        print(f"  {i}. {col}")
    
    print("\n" + "=" * 80)
    print("SAMPLE DATA (First 3 rows, key columns)")
    print("=" * 80)
    key_cols = ['Brand', 'Status', 'Actual_COS', 'Ideal_COS', 'COS_Difference', 
                'Actual_Spend', 'Actual_Revenue', 'Money_Left_on_Table', 'Discount_Amount']
    display_cols = [col for col in key_cols if col in df.columns]
    if display_cols:
        print(df[display_cols].head(3).to_string())
    else:
        print(df.head(3).to_string())

# Read COS Targets file
targets_file = results_dir / "Simply_Seattle_COS_Targets_20260108_132737.xlsx"
if targets_file.exists():
    print("\n" + "=" * 80)
    print("SIMPLY SEATTLE COS TARGETS - COLUMNS")
    print("=" * 80)
    df_targets = pd.read_excel(targets_file)
    print(f"\nTotal columns: {len(df_targets.columns)}")
    print(f"Total rows: {len(df_targets)}")
    print(f"\nColumns:")
    for i, col in enumerate(df_targets.columns, 1):
        print(f"  {i}. {col}")
    print(f"\nSample data:")
    print(df_targets.head(5).to_string())

# Read Margin Data file
margin_file = results_dir / "Simply_Seattle_Margin_Data_20260108_132737.xlsx"
if margin_file.exists():
    print("\n" + "=" * 80)
    print("SIMPLY SEATTLE MARGIN DATA - COLUMNS")
    print("=" * 80)
    df_margin = pd.read_excel(margin_file)
    print(f"\nTotal columns: {len(df_margin.columns)}")
    print(f"Total rows: {len(df_margin)}")
    print(f"\nColumns:")
    for i, col in enumerate(df_margin.columns, 1):
        print(f"  {i}. {col}")
    print(f"\nSample data:")
    print(df_margin.head(5).to_string())
