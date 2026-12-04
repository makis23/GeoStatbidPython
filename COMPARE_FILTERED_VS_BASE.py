"""
Compare standard vs filtered batch outputs and highlight outlier products.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

from CREATE_CLIENT_SUMMARIES import extract_report_summary

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
REPORT_SUFFIX = "_report"
FILTERED_SUFFIX = "_report_filtered"


@dataclass
class ClientArtifacts:
    client_key: str
    pretty_name: str
    base_report: Optional[Path]
    filtered_report: Optional[Path]
    base_csv: Optional[Path]
    filtered_csv: Optional[Path]


def _latest_file(folder: Path, pattern: str) -> Optional[Path]:
    if not folder.exists():
        return None
    files = sorted(folder.glob(pattern))
    return files[-1] if files else None


def _collect_client_artifacts() -> Iterable[ClientArtifacts]:
    for folder in sorted(BASE_DIR.iterdir()):
        if not folder.is_dir() or not folder.name.endswith(REPORT_SUFFIX):
            continue
        client_key = folder.name[:-len(REPORT_SUFFIX)]
        pretty_name = client_key.replace("_", " ").title()

        filtered_dir = BASE_DIR / f"{client_key}{FILTERED_SUFFIX}"

        base_report = _latest_file(folder / "reports", "*_UNIFIED_REPORT_*.txt")
        filtered_report = _latest_file(filtered_dir / "reports", "*_UNIFIED_REPORT_*.txt")

        base_csv = _latest_file(folder / "csvs", "*_PRODUCT_SPLIT_*.csv")
        filtered_csv = _latest_file(filtered_dir / "csvs", "*_PRODUCT_SPLIT_*.csv")

        yield ClientArtifacts(
            client_key=client_key,
            pretty_name=pretty_name,
            base_report=base_report,
            filtered_report=filtered_report,
            base_csv=base_csv,
            filtered_csv=filtered_csv
        )


def _parse_summary(report_path: Path, client_name: str) -> Optional[Dict]:
    if not report_path:
        return None
    try:
        return extract_report_summary(str(report_path), client_name)
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️  Failed to parse {report_path.name}: {exc}")
        return None


def _parse_exclusions(report_path: Path) -> List[str]:
    if not report_path:
        return []
    try:
        text = report_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    marker = "DATA FILTERING APPLIED:"
    if marker not in text:
        return []
    section = text.split(marker, 1)[1]
    products: List[str] = []
    for raw_line in section.strip().splitlines()[1:]:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("GOOGLE SHOPPING FEED"):
            break
        if stripped.startswith("•"):
            stripped = stripped[1:].strip()
        if stripped:
            products.append(stripped)
    return products


def _to_float(value: Optional[str]) -> Optional[float]:
    if value is None:
        return None
    cleaned = str(value).replace("%", "").replace("x", "").replace(",", "")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _load_product_split(csv_path: Optional[Path]) -> Optional[pd.DataFrame]:
    if not csv_path or not csv_path.exists():
        return None
    try:
        df = pd.read_csv(csv_path)
        expected_cols = {"Product", "Revenue", "Purchases"}
        if not expected_cols.issubset(df.columns):
            return None
        df["Revenue"] = pd.to_numeric(df["Revenue"], errors="coerce").fillna(0.0)
        df["Purchases"] = pd.to_numeric(df["Purchases"], errors="coerce").fillna(0.0)
        return df
    except Exception:  # noqa: BLE001
        return None


def _summarize_excluded_products(
    base_df: Optional[pd.DataFrame],
    excluded: List[str]
) -> Tuple[List[Dict], float, float]:
    if base_df is None or not excluded:
        return [], 0.0, 0.0

    total_revenue = base_df["Revenue"].sum()
    total_purchases = base_df["Purchases"].sum()

    summaries: List[Dict] = []
    excl_revenue_sum = 0.0
    excl_purchase_sum = 0.0

    for name in excluded:
        product_rows = base_df[base_df["Product"] == name]
        if product_rows.empty:
            continue
        revenue = float(product_rows["Revenue"].sum())
        purchases = float(product_rows["Purchases"].sum())
        excl_revenue_sum += revenue
        excl_purchase_sum += purchases

        revenue_share = (revenue / total_revenue * 100) if total_revenue else 0.0
        purchase_share = (purchases / total_purchases * 100) if total_purchases else 0.0

        summaries.append(
            {
                "Product": name,
                "Revenue": revenue,
                "Purchases": purchases,
                "Revenue Share %": revenue_share,
                "Purchase Share %": purchase_share
            }
        )

    summaries.sort(key=lambda x: x["Revenue"], reverse=True)
    return summaries, excl_revenue_sum, excl_purchase_sum


def main() -> None:
    detailed_rows = []
    comparison_rows = []

    for artifacts in _collect_client_artifacts():
        if not artifacts.filtered_report:
            continue

        base_summary = _parse_summary(artifacts.base_report, artifacts.pretty_name)
        filtered_summary = _parse_summary(artifacts.filtered_report, artifacts.pretty_name)

        if not base_summary or not filtered_summary:
            continue

        excluded_products = _parse_exclusions(artifacts.filtered_report)

        base_df = _load_product_split(artifacts.base_csv)
        excluded_details, excl_rev_sum, excl_purch_sum = _summarize_excluded_products(base_df, excluded_products)

        base_rel_rev = _to_float(base_summary.get("relative_revenue_lift"))
        filt_rel_rev = _to_float(filtered_summary.get("relative_revenue_lift"))
        base_rel_purch = _to_float(base_summary.get("relative_purchase_lift"))
        filt_rel_purch = _to_float(filtered_summary.get("relative_purchase_lift"))

        base_balance = base_summary.get("balance_score")
        filt_balance = filtered_summary.get("balance_score")

        comparison_rows.append(
            {
                "client": artifacts.pretty_name,
                "base_report": artifacts.base_report.name if artifacts.base_report else "",
                "filtered_report": artifacts.filtered_report.name if artifacts.filtered_report else "",
                "excluded_products": len(excluded_products),
                "excluded_revenue_total": excl_rev_sum,
                "excluded_purchases_total": excl_purch_sum,
                "base_balance": base_balance,
                "filtered_balance": filt_balance,
                "balance_delta": (filt_balance - base_balance) if (base_balance is not None and filt_balance is not None) else None,
                "base_relative_revenue": base_rel_rev,
                "filtered_relative_revenue": filt_rel_rev,
                "relative_revenue_delta": (filt_rel_rev - base_rel_rev) if (base_rel_rev is not None and filt_rel_rev is not None) else None,
                "base_relative_purchases": base_rel_purch,
                "filtered_relative_purchases": filt_rel_purch,
                "relative_purchases_delta": (filt_rel_purch - base_rel_purch) if (base_rel_purch is not None and filt_rel_purch is not None) else None,
            }
        )

        for detail in excluded_details:
            detailed_rows.append(
                {
                    "client": artifacts.pretty_name,
                    **detail
                }
            )

    if not comparison_rows:
        print("No filtered reports found.")
        return

    comparison_df = pd.DataFrame(comparison_rows).sort_values(
        by="relative_revenue_delta",
        ascending=False
    )

    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", None)

    print("\n=== FILTERED VS BASE SUMMARY ===\n")
    summary_cols = [
        "client",
        "excluded_products",
        "excluded_revenue_total",
        "excluded_purchases_total",
        "balance_delta",
        "relative_revenue_delta",
        "relative_purchases_delta",
        "base_relative_revenue",
        "filtered_relative_revenue",
        "base_relative_purchases",
        "filtered_relative_purchases",
    ]
    print(comparison_df[summary_cols])

    output_dir = BASE_DIR / "CLIENT_SUMMARIES"
    output_dir.mkdir(exist_ok=True)

    comparison_path = output_dir / "FILTERED_VS_BASE_SUMMARY.csv"
    comparison_df.to_csv(comparison_path, index=False)
    print(f"\nSaved summary comparison CSV to {comparison_path}")

    if detailed_rows:
        details_df = pd.DataFrame(detailed_rows).sort_values(
            by=["client", "Revenue"],
            ascending=[True, False]
        )
        details_path = output_dir / "FILTERED_OUTLIER_DETAILS.csv"
        details_df.to_csv(details_path, index=False)

        print("\n=== EXCLUDED PRODUCT IMPACT ===\n")
        print(details_df)
        print(f"\nSaved outlier detail CSV to {details_path}")
    else:
        print("\nNo excluded product details were found in base splits.")


if __name__ == "__main__":
    main()

