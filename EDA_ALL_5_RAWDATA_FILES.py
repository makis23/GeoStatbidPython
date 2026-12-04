"""
EDA for all 5 Monkey raw data files.
Loads baseballmonkey, goaliemonkey, hockeymonkeyus, hockeymonkeyca, lacrossemonkey
and prints exploratory data analysis for each. Saves output to a .txt report.
"""

import pandas as pd
import numpy as np
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

BASE_DIR = Path(__file__).parent
REPORTS_DIR = BASE_DIR / "results" / "COS_Analysis" / "Reports"


class Tee:
    """Write to both stdout and a file."""

    def __init__(self, file_handle):
        self.file = file_handle
        self.stdout = sys.stdout

    def write(self, data):
        self.stdout.write(data)
        self.file.write(data)

    def flush(self):
        self.stdout.flush()
        self.file.flush()

# All 5 raw data files
RAW_FILES = {
    "BaseballMonkey": BASE_DIR / "baseballmonkey_rawdata.txt",
    "GoalieMonkey": BASE_DIR / "goaliemonkey_rawdata.txt",
    "HockeyMonkeyUS": BASE_DIR / "hockeymonkeyus_rawdata.txt",
    "HockeyMonkeyCA": BASE_DIR / "hockeymonkeyca_rawdata.txt",
    "LacrosseMonkey": BASE_DIR / "lacrossemonkey_rawdata.txt",
}

# Key columns to analyze (may not exist in all files)
KEY_COLUMNS = [
    "sku", "cost", "price", "sale_price", "margin", "revenue", "profit",
    "brand", "product_name", "title", "category", "sub_category",
]


def load_raw_file(path: Path) -> Optional[pd.DataFrame]:
    """Load tab-separated raw data file."""
    if not path.exists():
        return None
    try:
        return pd.read_csv(
            path,
            sep="\t",
            quotechar='"',
            low_memory=False,
            encoding="utf-8",
        )
    except Exception as e:
        print(f"  ❌ Error loading: {e}")
        return None


def run_eda(df: pd.DataFrame, client_name: str) -> None:
    """Run and print EDA for a single client DataFrame."""
    print("\n" + "=" * 80)
    print(f"EDA: {client_name}")
    print("=" * 80)

    # 0. Data period (rawdata files are catalog snapshots, not time-series)
    date_cols = [c for c in df.columns if any(x in str(c).lower() for x in ['date', 'time', 'created', 'updated', 'period'])]
    if date_cols:
        print("\n--- DATA PERIOD ---")
        for dc in date_cols:
            vals = pd.to_datetime(df[dc], errors='coerce')
            valid = vals.dropna()
            if len(valid) > 0:
                print(f"  {dc}: min={valid.min()}  max={valid.max()}")
    else:
        print("\n--- DATA PERIOD ---")
        print("  No date/time columns. These are product catalog snapshots (point-in-time export).")

    # 1. Dataset shape
    print("\n--- DATASET SHAPE ---")
    print(f"  Rows: {len(df):,}")
    print(f"  Columns: {len(df.columns)}")

    # 2. Column inventory (first 30)
    print("\n--- COLUMN INVENTORY (first 30) ---")
    for i, col in enumerate(df.columns[:30], 1):
        non_null = df[col].notna().sum()
        pct = (non_null / len(df) * 100) if len(df) > 0 else 0
        print(f"  {i:2d}. {col}: {non_null:,} non-null ({pct:.2f}%)")
    if len(df.columns) > 30:
        print(f"  ... and {len(df.columns) - 30} more columns")

    # 3. Key columns presence
    print("\n--- KEY COLUMNS CHECK ---")
    for col in KEY_COLUMNS:
        if col in df.columns:
            non_null = df[col].notna().sum()
            pct = (non_null / len(df) * 100) if len(df) > 0 else 0
            print(f"  ✅ {col}: {non_null:,} non-null ({pct:.2f}%)")
        else:
            print(f"  ❌ {col}: NOT FOUND")

    # 4. ALL COLUMNS - NON-NULL PERCENTAGE
    print("\n--- ALL COLUMNS - NON-NULL % ---")
    n_rows = len(df)
    for i, col in enumerate(df.columns, 1):
        non_null = df[col].notna().sum()
        pct = (non_null / n_rows * 100) if n_rows > 0 else 0
        print(f"  {i:3d}. {col:45s} {non_null:8,} / {n_rows:,}  ({pct:6.2f}%)")

    # 5. Missing values summary (columns with any nulls)
    print("\n--- MISSING VALUES (columns with nulls) ---")
    missing = df.isnull().sum()
    missing_pct = (missing / len(df) * 100).round(2)
    cols_with_nulls = missing[missing > 0].sort_values(ascending=False)
    if len(cols_with_nulls) > 0:
        for col in cols_with_nulls.head(25).index:
            print(f"  {col}: {missing[col]:,} null ({missing_pct[col]:.2f}%)")
        if len(cols_with_nulls) > 25:
            print(f"  ... and {len(cols_with_nulls) - 25} more columns with nulls")
    else:
        print("  No null values")

    # 6. Key numeric columns stats
    print("\n--- KEY NUMERIC COLUMNS STATS ---")
    for col in ["cost", "price", "sale_price", "margin", "revenue", "profit"]:
        if col not in df.columns:
            continue
        vals = pd.to_numeric(df[col], errors="coerce")
        non_null = vals.notna().sum()
        non_zero = (vals > 0).sum()
        if non_null > 0:
            valid = vals[vals > 0].dropna()
            print(f"\n  {col.upper()}:")
            print(f"    Non-null: {non_null:,} ({non_null/len(df)*100:.2f}%)")
            print(f"    Non-zero: {non_zero:,} ({non_zero/len(df)*100:.2f}%)")
            if len(valid) > 0:
                print(f"    Min: {valid.min():.4f}  Max: {valid.max():.4f}")
                print(f"    Mean: {valid.mean():.4f}  Median: {valid.median():.4f}")

    # 7. Brand analysis
    print("\n--- BRAND ---")
    if "brand" in df.columns:
        non_null = df["brand"].notna().sum()
        unique = df["brand"].nunique()
        print(f"  Non-null: {non_null:,} ({non_null/len(df)*100:.2f}%)")
        print(f"  Unique brands: {unique}")
        top = df["brand"].value_counts().head(10)
        print("  Top 10 brands:")
        for b, c in top.items():
            print(f"    {str(b)[:45]:45s} {c:6,}")
    else:
        print("  Column not found")

    # 8. Margin calculation (if cost and price exist)
    print("\n--- MARGIN CALCULATION ---")
    if "cost" in df.columns and "price" in df.columns:
        cost_num = pd.to_numeric(df["cost"], errors="coerce")
        price_num = pd.to_numeric(df["price"], errors="coerce")
        if "sale_price" in df.columns:
            sale_num = pd.to_numeric(df["sale_price"], errors="coerce")
            final_price = sale_num.fillna(price_num)
        else:
            final_price = price_num
        valid = (cost_num > 0) & (final_price > 0)
        n_valid = valid.sum()
        if n_valid > 0:
            calc_margin = ((final_price - cost_num) / final_price * 100).where(valid)
            calc_margin = calc_margin.dropna()
            print(f"  Products with valid cost AND price: {n_valid:,}")
            print(f"  Calculated margin: min={calc_margin.min():.2f}%  max={calc_margin.max():.2f}%  mean={calc_margin.mean():.2f}%")
        else:
            print("  No rows with both cost > 0 and price > 0")
    else:
        print("  Requires 'cost' and 'price' columns")

    print("\n" + "-" * 80)


def main():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = REPORTS_DIR / f"EDA_All_5_RawData_{timestamp}.txt"
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    with open(output_file, "w", encoding="utf-8") as f:
        old_stdout = sys.stdout
        sys.stdout = Tee(f)
        try:
            print("=" * 80)
            print("EDA: ALL 5 MONKEY RAWDATA FILES")
            print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 80)

            for client_name, path in RAW_FILES.items():
                print(f"\n\n{'#' * 80}")
                print(f"# Loading: {client_name} ({path.name})")
                print("#" * 80)

                if not path.exists():
                    print(f"  ⚠️  File not found: {path}")
                    continue

                df = load_raw_file(path)
                if df is None:
                    continue

                print(f"  ✅ Loaded {len(df):,} rows, {len(df.columns)} columns")
                run_eda(df, client_name)

            print("\n" + "=" * 80)
            print("END OF EDA")
            print("=" * 80)
        finally:
            sys.stdout = old_stdout

    print(f"\n✅ Report saved: {output_file}")


if __name__ == "__main__":
    main()
