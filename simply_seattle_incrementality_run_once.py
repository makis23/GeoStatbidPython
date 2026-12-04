"""
Simply Seattle - One-click runner

Runs, in order:
1) `simply_seattle_location_new_script.py` (Google Ads dual export: campaign + location-level CSVs)
2) `simply_seattle_incrementality_test_design.py` (ZIP split + test length estimate + report)

This lets you run ONE script instead of two.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import sys
import traceback


BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = BASE_DIR / "Simply_Seattle_Incrementality"

# If a recent location-level export exists, we can skip re-fetching from the API.
# Set to True if you always want to refresh Google Ads exports.
FORCE_REFRESH_GOOGLEADS_EXPORTS = False

# "Recent" means modified within this window.
RECENT_WINDOW_HOURS = 6


def _latest_location_csv() -> Path | None:
    if not RESULTS_DIR.exists():
        return None
    candidates = sorted(
        RESULTS_DIR.glob("Simply_Seattle_PostalCode_Location_Data_*.csv"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def _is_recent(p: Path, hours: int) -> bool:
    try:
        mtime = datetime.fromtimestamp(p.stat().st_mtime)
        return (datetime.now() - mtime) <= timedelta(hours=hours)
    except Exception:
        return False


def main() -> int:
    print("=" * 80)
    print("SIMPLY SEATTLE - RUN ONCE (ADS EXPORT + INCREMENTALITY DESIGN)")
    print("=" * 80)
    print(f"Base directory:   {BASE_DIR}")
    print(f"Results directory:{RESULTS_DIR}\n")

    # Ensure local imports work even if launched from elsewhere
    sys.path.insert(0, str(BASE_DIR))

    # Step 1: Google Ads export (location + campaign)
    try:
        do_refresh = FORCE_REFRESH_GOOGLEADS_EXPORTS
        latest = _latest_location_csv()
        if latest is None:
            do_refresh = True
        elif not _is_recent(latest, RECENT_WINDOW_HOURS):
            do_refresh = True

        if do_refresh:
            print("=" * 80)
            print("STEP 1: RUNNING GOOGLE ADS EXPORT (LOCATION + CAMPAIGN)")
            print("=" * 80)
            import simply_seattle_location_new_script as ads_export
            ads_export.main()
        else:
            print("=" * 80)
            print("STEP 1: SKIPPING GOOGLE ADS EXPORT (RECENT LOCATION CSV FOUND)")
            print("=" * 80)
            print(f"Using existing file: {latest.name}\n")

    except Exception:
        print("❌ Failed during Google Ads export step.")
        traceback.print_exc()
        return 1

    # Step 2: Incrementality test design
    try:
        print("=" * 80)
        print("STEP 2: RUNNING INCREMENTALITY TEST DESIGN (ZIP SPLIT + REPORT)")
        print("=" * 80)
        import simply_seattle_incrementality_test_design as design
        design.main()
    except Exception:
        print("❌ Failed during incrementality test design step.")
        traceback.print_exc()
        return 1

    print("\n" + "=" * 80)
    print("DONE")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())






