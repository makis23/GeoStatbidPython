"""Run both RoyalSwimmingPools GA4 product split and Google Ads monitoring.

This wrapper sequentially executes:
  1. 01_ROYALSWIMMINGPOOLS_PRODUCT_SPLIT_GA4.py
  2. 03_ROYALSWIMMINGPOOLS_PRODUCT_MONITORING_GOOGLEADS.py

All console output from the underlying scripts is displayed so you can review
both GA4 split results and Google Ads performance in a single run.
"""

from __future__ import annotations

import runpy
from pathlib import Path

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
GA4_SPLIT_SCRIPT = BASE_DIR / "01_ROYALSWIMMINGPOOLS_PRODUCT_SPLIT_GA4.py"
GOOGLEADS_SCRIPT = BASE_DIR / "03_ROYALSWIMMINGPOOLS_PRODUCT_MONITORING_GOOGLEADS.py"


def run_script(path: Path) -> None:
    print("\n" + "=" * 100)
    print(f"RUNNING: {path.name}")
    print("=" * 100 + "\n")
    runpy.run_path(str(path), run_name="__main__")


def main() -> None:
    if not GA4_SPLIT_SCRIPT.exists():
        raise FileNotFoundError(f"Missing GA4 split script: {GA4_SPLIT_SCRIPT}")
    if not GOOGLEADS_SCRIPT.exists():
        raise FileNotFoundError(f"Missing Google Ads script: {GOOGLEADS_SCRIPT}")

    run_script(GA4_SPLIT_SCRIPT)
    run_script(GOOGLEADS_SCRIPT)

    print("\n" + "=" * 100)
    print("ROYALSWIMMINGPOOLS GA4 + GOOGLE ADS RUN COMPLETE")
    print("=" * 100 + "\n")


if __name__ == "__main__":
    main()








