##############################################################################
# BATCH PROCESSING - ALL 28 GA4 CLIENTS (OUTLIER-FILTERED)
# Leverages base batch script with automatic outlier exclusion enabled.
##############################################################################

from datetime import datetime

import BATCH_ALL_CLIENTS_PRODUCT_GA4 as base

REPORT_SUFFIX = "_report_filtered"


def main():
    overall_start = datetime.now()

    print("\n" + "=" * 80)
    print("BATCH PROCESSING: ALL 28 GA4 CLIENTS (OUTLIER-FILTERED)")
    print("=" * 80)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(base.CLIENTS)}")
    print("Mode: Automatic outlier filtering enabled\n")

    base.AUTO_FILTER_OUTLIERS = True

    try:
        print("Authenticating with GA4 API...")
        client = base.ga4_authenticate()
        print("✓ Authentication successful\n")

        successful = 0
        failed = 0
        total_clients = len(base.CLIENTS)

        for idx, client_info in enumerate(base.CLIENTS, 1):
            if base.process_client(
                client_info,
                idx,
                total_clients,
                client,
                report_suffix=REPORT_SUFFIX
            ):
                successful += 1
            else:
                failed += 1

        overall_end = datetime.now()
        elapsed_seconds = (overall_end - overall_start).total_seconds()

        print("\n" + "=" * 80)
        print("FILTERED BATCH PROCESSING COMPLETE")
        print("=" * 80)
        print(f"Total time: {elapsed_seconds:.1f} seconds ({elapsed_seconds/60:.1f} minutes)")
        print(f"Successful: {successful}/{total_clients}")
        print(f"Failed: {failed}/{total_clients}")
        success_rate = (successful / total_clients * 100) if total_clients else 0
        print(f"Success rate: {success_rate:.1f}%")
        print(f"\nFiltered reports saved in: C:\\Users\\User\\Documents\\GeoStatbidPython\\")
        print("Each client folder uses the suffix `_report_filtered`.\n")

    finally:
        # Reset flag to avoid affecting other scripts that import the base module
        base.AUTO_FILTER_OUTLIERS = False


if __name__ == "__main__":
    main()















