"""
CHECK_UPDATED_FOLDERS3_4_RESULTS.py

Purpose:
    Cross-check the findings of the UPDATED Folder 3 (ML) and Folder 4 (ROI) scripts.

    - Keeps StatBid ROI rules as the ONLY decision criteria.
    - Focuses on upstream issues that can explain:
        * Zero "Worth Investing" cases despite many underspenders
        * Potential ML quality issues (low R²)
        * Interaction between growth caps and StatBid rules

Outputs:
    - Console summary table of key metrics per client
    - Optional CSV summary in the project root
"""

from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_BASE_DIR = OUTPUT_DIR / "results"


def safe_read_text(path: Path) -> str:
    """Read a text file safely, return empty string on error."""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


# ----------------------------------------------------------------------------------------------------------------------
# FOLDER 4 PARSING (RE-USES THE SAME PATTERNS AS ANALYZE_FOLDER4_RESULTS.PY)
# ----------------------------------------------------------------------------------------------------------------------

def extract_number(text: str, pattern: str) -> Optional[float]:
    """Extract a number from text using regex pattern."""
    match = re.search(pattern, text)
    if match:
        try:
            return float(match.group(1).replace(",", ""))
        except (ValueError, AttributeError):
            return None
    return None


def extract_percentage(text: str) -> Optional[float]:
    """Extract percentage value from text."""
    match = re.search(r"(\d+\.?\d*)\s*%", text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def parse_folder4_roi_summary(file_path: Path) -> Optional[Dict]:
    """Parse a Folder 4 ROI summary report and extract key metrics."""
    content = safe_read_text(file_path)
    if not content:
        return None

    client_name = file_path.parent.parent.name.replace("_", " ")
    timestamp_match = re.search(r"(\d{8}_\d{6})", file_path.name)
    timestamp = timestamp_match.group(1) if timestamp_match else None

    metrics: Dict[str, Optional[float]] = {
        "client": client_name,
        "file_path": str(file_path),
        "timestamp": timestamp,
        "total_products": extract_number(content, r"Total Products Analyzed:\s*(\d[\d,]*)"),
        "total_underspenders": extract_number(content, r"Total Underspenders:\s*(\d[\d,]*)"),
        "worth_investing_count": extract_number(content, r"Worth Investing.*?:\s*(\d[\d,]*)"),
        "underspender_invest_rate": extract_number(
            content, r"Underspender Invest Rate:\s*(\d+\.?\d*)\s*%"
        ),
    }

    # Backfill invest rate if not explicitly printed
    if (
        metrics["underspender_invest_rate"] is None
        and metrics["total_underspenders"]
        and metrics["worth_investing_count"] is not None
        and metrics["total_underspenders"] > 0
    ):
        metrics["underspender_invest_rate"] = (
            metrics["worth_investing_count"] / metrics["total_underspenders"] * 100.0
        )

    return metrics


def collect_folder4_metrics() -> pd.DataFrame:
    """Scan all clients' Folder 4 ROI product summaries and build a metrics DataFrame."""
    rows: List[Dict] = []

    if not RESULTS_BASE_DIR.exists():
        return pd.DataFrame()

    for client_dir in RESULTS_BASE_DIR.iterdir():
        if not client_dir.is_dir():
            continue
        folder4_dir = client_dir / "FOLDER4_ROI"
        if not folder4_dir.exists():
            continue

        # Find the most recent product-level summary
        summaries = sorted(
            folder4_dir.glob("*_ROI_Summary_Product_*.txt"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not summaries:
            continue

        summary_path = summaries[0]
        metrics = parse_folder4_roi_summary(summary_path)
        if not metrics:
            continue

        # Zero-invest diagnostics file (if created by updated script)
        zero_invest_files = sorted(
            folder4_dir.glob(f"{client_dir.name}_Zero_Invest_Debug_*.txt"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        metrics["has_zero_invest_debug"] = bool(zero_invest_files)
        metrics["zero_invest_debug_path"] = str(zero_invest_files[0]) if zero_invest_files else None

        rows.append(metrics)

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["total_underspenders"] = pd.to_numeric(df["total_underspenders"], errors="coerce").fillna(0)
    df["worth_investing_count"] = pd.to_numeric(df["worth_investing_count"], errors="coerce").fillna(0)
    df["underspender_invest_rate"] = pd.to_numeric(
        df["underspender_invest_rate"], errors="coerce"
    ).fillna(0)

    # Flag zero-invest clients with many underspenders
    df["zero_invest_flag"] = (df["total_underspenders"] > 100) & (df["worth_investing_count"] == 0)
    return df


# ----------------------------------------------------------------------------------------------------------------------
# FOLDER 3 PARSING (ML SUMMARY)
# ----------------------------------------------------------------------------------------------------------------------

def parse_folder3_ml_summary(file_path: Path) -> Optional[Dict]:
    """Parse a Folder 3 ML summary report and extract key metrics (R², model types)."""
    content = safe_read_text(file_path)
    if not content:
        return None

    client_name = file_path.parent.parent.name.replace("_", " ")
    timestamp_match = re.search(r"(\d{8}_\d{6})", file_path.name)
    timestamp = timestamp_match.group(1) if timestamp_match else None

    metrics: Dict[str, Optional[float]] = {
        "client": client_name,
        "ml_file_path": str(file_path),
        "timestamp": timestamp,
        "r2_conv": None,
        "r2_rev": None,
        "cv_r2_conv": None,  # Cross-validation R² for conversions
        "cv_r2_rev": None,   # Cross-validation R² for revenue
        "model_conv": None,
        "model_rev": None,
    }

    # Try to extract R² (training) - multiple patterns
    r2_conv_match = re.search(r"Conversions.*R²\s*[=:]\s*([-\d\.]+)", content)
    if not r2_conv_match:
        r2_conv_match = re.search(r"Conversions Model R²:\s*([-\d\.]+)", content)
    if not r2_conv_match:
        # Try pattern from summary: "R²=0.2269"
        r2_conv_match = re.search(r"conversions.*?\(R²=([-\d\.]+)", content, re.IGNORECASE)
    if r2_conv_match:
        try:
            metrics["r2_conv"] = float(r2_conv_match.group(1))
        except ValueError:
            pass

    r2_rev_match = re.search(r"Revenue.*R²\s*[=:]\s*([-\d\.]+)", content)
    if not r2_rev_match:
        r2_rev_match = re.search(r"Revenue Model R²:\s*([-\d\.]+)", content)
    if not r2_rev_match:
        # Try pattern from summary: "R²=0.2317"
        r2_rev_match = re.search(r"revenue.*?\(R²=([-\d\.]+)", content, re.IGNORECASE)
    if r2_rev_match:
        try:
            metrics["r2_rev"] = float(r2_rev_match.group(1))
        except ValueError:
            pass

    # Extract CV R² (cross-validation) - this is more important for generalization
    # Pattern: "CV R² (mean): 0.3339"
    cv_r2_conv_match = re.search(r"CV R²\s*\(mean\):\s*([-\d\.]+)", content)
    if not cv_r2_conv_match:
        # Try alternative patterns
        cv_r2_conv_match = re.search(r"Conversions.*CV R².*?([-\d\.]+)", content, re.IGNORECASE)
    if not cv_r2_conv_match:
        # Try pattern from summary line: "CV R²=0.3339"
        cv_r2_conv_match = re.search(r"conversions.*?CV R²[=:]([-\d\.]+)", content, re.IGNORECASE)
    if cv_r2_conv_match:
        try:
            metrics["cv_r2_conv"] = float(cv_r2_conv_match.group(1))
        except ValueError:
            pass

    cv_r2_rev_match = re.search(r"Revenue.*CV R²\s*\(mean\):\s*([-\d\.]+)", content)
    if not cv_r2_rev_match:
        # Try alternative patterns
        cv_r2_rev_match = re.search(r"Revenue.*CV R².*?([-\d\.]+)", content, re.IGNORECASE)
    if not cv_r2_rev_match:
        # Try pattern from summary line: "CV R²=0.2117"
        cv_r2_rev_match = re.search(r"revenue.*?CV R²[=:]([-\d\.]+)", content, re.IGNORECASE)
    if cv_r2_rev_match:
        try:
            metrics["cv_r2_rev"] = float(cv_r2_rev_match.group(1))
        except ValueError:
            pass
    
    # If CV R² not found in dedicated line, try to extract from summary line
    # Pattern: "Best models for conversions (R²=0.2269, CV R²=0.3339)"
    if metrics["cv_r2_conv"] is None:
        summary_match = re.search(r"conversions.*?\(R²=([-\d\.]+),\s*CV R²=([-\d\.]+)\)", content, re.IGNORECASE)
        if summary_match:
            try:
                metrics["r2_conv"] = float(summary_match.group(1)) if metrics["r2_conv"] is None else metrics["r2_conv"]
                metrics["cv_r2_conv"] = float(summary_match.group(2))
            except ValueError:
                pass
    
    if metrics["cv_r2_rev"] is None:
        summary_match = re.search(r"revenue.*?\(R²=([-\d\.]+),\s*CV R²=([-\d\.]+)\)", content, re.IGNORECASE)
        if summary_match:
            try:
                metrics["r2_rev"] = float(summary_match.group(1)) if metrics["r2_rev"] is None else metrics["r2_rev"]
                metrics["cv_r2_rev"] = float(summary_match.group(2))
            except ValueError:
                pass

    # Model types (use the wording from prediction_demo/main analysis)
    conv_model_match = re.search(r"Conversions model:\s*([A-Za-z0-9 _-]+)", content)
    if conv_model_match:
        metrics["model_conv"] = conv_model_match.group(1).strip()

    rev_model_match = re.search(r"Revenue model:\s*([A-Za-z0-9 _-]+)", content)
    if rev_model_match:
        metrics["model_rev"] = rev_model_match.group(1).strip()

    return metrics


def collect_folder3_metrics() -> pd.DataFrame:
    """Scan all clients' Folder 3 ML summaries and build a metrics DataFrame."""
    rows: List[Dict] = []

    if not RESULTS_BASE_DIR.exists():
        return pd.DataFrame()

    for client_dir in RESULTS_BASE_DIR.iterdir():
        if not client_dir.is_dir():
            continue
        folder3_dir = client_dir / "FOLDER3_ML"
        if not folder3_dir.exists():
            continue

        summaries = sorted(
            folder3_dir.glob("*_ML_Summary_Product_*.txt"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not summaries:
            continue

        summary_path = summaries[0]
        metrics = parse_folder3_ml_summary(summary_path)
        if not metrics:
            continue

        rows.append(metrics)

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["r2_conv"] = pd.to_numeric(df["r2_conv"], errors="coerce")
    df["r2_rev"] = pd.to_numeric(df["r2_rev"], errors="coerce")
    df["cv_r2_conv"] = pd.to_numeric(df["cv_r2_conv"], errors="coerce")
    df["cv_r2_rev"] = pd.to_numeric(df["cv_r2_rev"], errors="coerce")

    # Flag ML quality issues (both training R² and CV R²)
    # CV R² is more important as it shows generalization
    df["low_r2_conv"] = df["r2_conv"].fillna(-1) < 0.3
    df["low_r2_rev"] = df["r2_rev"].fillna(-1) < 0.3
    df["low_cv_r2_conv"] = df["cv_r2_conv"].fillna(-1) < 0.3
    df["low_cv_r2_rev"] = df["cv_r2_rev"].fillna(-1) < 0.3
    
    # Flag overfitting: R² much higher than CV R² (difference > 0.2)
    df["overfitting_conv"] = (df["r2_conv"].fillna(-1) - df["cv_r2_conv"].fillna(-1)) > 0.2
    df["overfitting_rev"] = (df["r2_rev"].fillna(-1) - df["cv_r2_rev"].fillna(-1)) > 0.2
    
    return df


# ----------------------------------------------------------------------------------------------------------------------
# MAIN CHECK FUNCTION
# ----------------------------------------------------------------------------------------------------------------------

def run_checks(write_csv: bool = True) -> pd.DataFrame:
    """Run cross-client checks for updated Folder 3 and 4 logic."""
    print("=" * 100)
    print("CHECK UPDATED FOLDERS 3 & 4 RESULTS")
    print("=" * 100)

    folder4_df = collect_folder4_metrics()
    folder3_df = collect_folder3_metrics()

    if folder4_df.empty and folder3_df.empty:
        print("⚠️  No Folder 3 or Folder 4 summaries found. Run ALLCLIENTS / per-client scripts first.")
        return pd.DataFrame()

    # Outer join to see clients that appear only in one folder
    merged = pd.merge(folder4_df, folder3_df, on="client", how="outer", suffixes=("_f4", "_f3"))

    # Focus on key flags
    merged["zero_invest_many_underspenders"] = (
        merged["total_underspenders"].fillna(0) > 100
    ) & (merged["worth_investing_count"].fillna(0) == 0)

    # Order columns for readability
    cols_order = [
        "client",
        # Folder 4
        "total_products",
        "total_underspenders",
        "worth_investing_count",
        "underspender_invest_rate",
        "zero_invest_flag",
        "zero_invest_many_underspenders",
        "has_zero_invest_debug",
        # Folder 3 - Training R²
        "r2_conv",
        "r2_rev",
        "low_r2_conv",
        "low_r2_rev",
        # Folder 3 - CV R² (more important for generalization)
        "cv_r2_conv",
        "cv_r2_rev",
        "low_cv_r2_conv",
        "low_cv_r2_rev",
        # Folder 3 - Overfitting detection
        "overfitting_conv",
        "overfitting_rev",
        # Folder 3 - Model types
        "model_conv",
        "model_rev",
    ]
    cols_present = [c for c in cols_order if c in merged.columns]
    merged = merged[cols_present].copy()

    # Sort: show most problematic first (zero-invest + low CV R² - CV R² is more important)
    merged = merged.sort_values(
        by=[
            "zero_invest_many_underspenders",
            "zero_invest_flag",
            "low_cv_r2_rev",  # CV R² is more important than training R²
            "low_cv_r2_conv",
            "low_r2_rev",
            "low_r2_conv",
        ],
        ascending=False,
    )

    # Console summary
    print("\nTop clients with potential issues (zero invest or low CV R²):\n")
    print("Note: CV R² (cross-validation) is more important than training R² - shows real-world generalization\n")
    display_cols = [
        "client",
        "total_underspenders",
        "worth_investing_count",
        "underspender_invest_rate",
        "zero_invest_many_underspenders",
        "has_zero_invest_debug",
        "r2_conv",
        "cv_r2_conv",  # Show CV R² (more important)
        "r2_rev",
        "cv_r2_rev",   # Show CV R² (more important)
        "low_cv_r2_conv",  # Flag based on CV R²
        "low_cv_r2_rev",
        "overfitting_conv",  # Show overfitting flags
        "overfitting_rev",
    ]
    display_cols = [c for c in display_cols if c in merged.columns]
    print(merged[display_cols].head(20).to_string(index=False))

    if write_csv:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = OUTPUT_DIR / f"CHECK_FOLDERS3_4_RESULTS_{timestamp}.csv"
        merged.to_csv(out_path, index=False)
        print(f"\n✅ Full results written to: {out_path}")

    print("\nLegend:")
    print("  - zero_invest_many_underspenders = True → many underspenders (>100) but 0 'Worth Investing'")
    print("  - r2_* = Training R² (can overfit)")
    print("  - cv_r2_* = Cross-Validation R² (more important - shows real-world generalization)")
    print("  - low_r2_* = True → Training R² < 0.3 (weak predictive power)")
    print("  - low_cv_r2_* = True → CV R² < 0.3 (weak generalization - MORE IMPORTANT)")
    print("  - overfitting_* = True → Training R² >> CV R² (difference > 0.2) - model overfits")
    print("  - has_zero_invest_debug = True → Zero-invest diagnostics file was generated by Folder 4")
    print("\nNote: StatBid ROI rules are unchanged. This script only helps identify where growth caps, data, or ML\n"
          "      quality might be preventing opportunities from passing those rules.")
    print("\n⚠️  IMPORTANT: CV R² is more reliable than training R². A model with high training R² but low CV R²")
    print("      is overfitting and won't generalize well to new data.")

    return merged


if __name__ == "__main__":
    run_checks(write_csv=True)

