"""
Standalone script. Only needs pandas and the two change log CSVs.

Loads the two change log CSVs, unites them (concat, sort, dedup), writes EDA to a txt file.

Run from project dir: python change_log_load_unite_eda.py  (or %runfile ... --wdir)
"""
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
CSV_NAMES = [
    "google_ads_change_history_2026-01-19_to_2026-02-16.csv",
    "google_ads_change_history_2026-01-27_to_2026-02-24.csv",
]
OUT_TXT = DATA_DIR / "results" / "merged_change_log" / "change_log_eda_before_and_after_combine.txt"


def load_one(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "Date/Time" in df.columns:
        dt = pd.to_datetime(df["Date/Time"], errors="coerce")
        df["Date/Time"] = dt
        df["Date"] = dt.dt.normalize()
        df["Time"] = dt.dt.time
    return df


def date_range(df: pd.DataFrame):
    if "Date" in df.columns:
        d = pd.to_datetime(df["Date"], errors="coerce")
        return d.min(), d.max()
    if "Date/Time" in df.columns:
        d = pd.to_datetime(df["Date/Time"], errors="coerce")
        return d.min(), d.max()
    return None, None


def eda_lines(df: pd.DataFrame, title: str) -> list:
    lines = [f"  {title}", f"    Rows: {len(df):,}  ×  Columns: {len(df.columns)}"]
    lo, hi = date_range(df)
    lines.append(f"    Date range: {lo}  to  {hi}")
    lines.append(f"    Columns: {list(df.columns)}")
    nulls = df.isna().sum()
    if nulls.any():
        for c in df.columns:
            if nulls[c] > 0:
                lines.append(f"      {c}: {df[c].notna().sum():,} non-null, {nulls[c]:,} null")
    return lines


def main():
    paths = [DATA_DIR / n for n in CSV_NAMES]
    lines = [
        "=" * 70,
        "CHANGE LOG CSV(s) — EDA: BEFORE and AFTER uniting",
        "=" * 70,
        "",
        "--- BEFORE UNITING (each file separately) ---",
        "",
    ]

    dfs = []
    for i, p in enumerate(paths, 1):
        if not p.exists():
            lines.append(f"  CSV {i}: {p.name} — FILE NOT FOUND")
            lines.append("")
            continue
        df = load_one(p)
        dfs.append(df)
        lines.extend(eda_lines(df, f"CSV {i}: {p.name}"))
        lines.append("")

    lines.append("--- AFTER UNITING (combined, sorted, deduped) ---")
    lines.append("")
    if not dfs:
        lines.append("  No CSVs loaded.")
    else:
        combined = pd.concat(dfs, ignore_index=True)
        if "Date/Time" in combined.columns:
            combined = combined.sort_values("Date/Time").reset_index(drop=True)
        dedup_cols = [c for c in ["Website", "Date", "Change Description"] if c in combined.columns]
        if dedup_cols:
            n_before = len(combined)
            combined = combined.drop_duplicates(subset=dedup_cols, keep="first").reset_index(drop=True)
            lines.append(f"  Rows after concat: {n_before:,}  →  after dedup: {len(combined):,}")
        else:
            lines.append(f"  Rows: {len(combined):,}")
        lines.extend(eda_lines(combined, "Combined"))
    lines.append("")
    lines.append("=" * 70)

    OUT_TXT.parent.mkdir(parents=True, exist_ok=True)
    OUT_TXT.write_text("\n".join(lines), encoding="utf-8")
    print(f"EDA written to: {OUT_TXT}")


if __name__ == "__main__":
    main()
