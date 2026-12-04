# C:\Users\User\Documents\GeoStatbidPython\geo_batch_split_runner.py
# Runs geo_split_runner.py for every active website with a GA4 property ID.
# Results are saved under OUTPUT_BASE_DIR/<SLUG>/ and written to the Argos DB.
#
# Usage:
#   python geo_batch_split_runner.py
#
# Prerequisites:
#   - Cloud SQL proxy running on port 3307
#   - GA4 token cached at the standard path (run geo_split_runner.py manually once if not)

from datetime import date
from dateutil.relativedelta import relativedelta
import traceback

from ab_testing_db import get_db_connection
from geo_split_runner import run_geo_split

##############################################################################
# BATCH CONFIG
##############################################################################

OUTPUT_BASE_DIR  = r"C:\Users\User\Documents\GeoStatbidPython"
ANALYSIS_END     = date(2026, 5, 19)
ANALYSIS_MONTHS  = 6
N_ITERATIONS     = 4000
RANDOM_SEED      = 42
TARGET_LIFT_PCT  = 10.0
ARGOS_USER_EMAIL = "efthymios@statbid.com"
TEST_NAME        = "Geo-Based State Split"

# Per-website overrides: map website_name -> dict of overrides applied to cfg.
# Use this to set country_filter="Canada" for Canadian clients, or
# excluded_geos=[...] for specific websites.
WEBSITE_OVERRIDES = {
    "HockeyMonkey CA": {"country_filter": "Canada"},
}

# Set to a list of website_ids to restrict the run, e.g. [4605, 4583]
# Leave as None to run all active websites with GA4.
WEBSITE_FILTER: list = None

##############################################################################


def slug(name: str) -> str:
    import re
    s = name.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def fetch_websites(conn):
    cur = conn.cursor()
    cur.execute("""
        SELECT w.id, w.name, w.ga4, c.name AS client_name
        FROM websites w
        JOIN clients c ON c.id = w.client_id
        WHERE c.status = 'Active'
          AND w.ga4 IS NOT NULL AND w.ga4 != ''
        ORDER BY c.name, w.name
    """)
    rows = cur.fetchall()
    cur.close()
    return rows


def main():
    conn = get_db_connection()
    websites = fetch_websites(conn)
    conn.close()

    if WEBSITE_FILTER:
        websites = [r for r in websites if r[0] in WEBSITE_FILTER]

    print(f"\n{'='*80}")
    print(f"BATCH GEO SPLIT -- {len(websites)} websites")
    print(f"Analysis window: {ANALYSIS_END - relativedelta(months=ANALYSIS_MONTHS)} -> {ANALYSIS_END}")
    print(f"{'='*80}\n")

    results = []

    for website_id, website_name, ga4_property_id, client_name in websites:
        folder   = slug(website_name)
        overrides = WEBSITE_OVERRIDES.get(website_name, {})

        cfg = {
            "client_name":       website_name,
            "test_name":         TEST_NAME,
            "ga4_property_id":   str(ga4_property_id),
            "analysis_end_date": ANALYSIS_END,
            "analysis_months":   ANALYSIS_MONTHS,
            "n_iterations":      N_ITERATIONS,
            "random_seed":       RANDOM_SEED,
            "output_base_dir":   OUTPUT_BASE_DIR,
            "client_folder":     folder.upper(),
            "db_enabled":        True,
            "argos_user_email":  ARGOS_USER_EMAIL,
            "target_lift_pct":   TARGET_LIFT_PCT,
            "country_filter":    "United States",
            "excluded_geos":     [],
            **overrides,
        }

        print(f"\n{'--'*40}")
        print(f"  {client_name} / {website_name}  (website_id={website_id}, ga4={ga4_property_id})")
        print(f"{'--'*40}")

        try:
            units_df, best_rmse = run_geo_split(cfg)
            results.append({
                "website_id":   website_id,
                "website_name": website_name,
                "client_name":  client_name,
                "status":       "OK",
                "geo_units":    len(units_df),
                "rmse":         round(best_rmse, 6),
            })
        except Exception as e:
            print(f"\n  FAILED: {e}")
            traceback.print_exc()
            results.append({
                "website_id":   website_id,
                "website_name": website_name,
                "client_name":  client_name,
                "status":       f"ERROR: {e}",
                "geo_units":    0,
                "rmse":         None,
            })

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"\n\n{'='*80}")
    print("BATCH GEO SPLIT COMPLETE -- SUMMARY")
    print(f"{'='*80}")
    ok  = [r for r in results if r["status"] == "OK"]
    err = [r for r in results if r["status"] != "OK"]
    print(f"  Success: {len(ok)} / {len(results)}")
    if err:
        print(f"  Failed:  {len(err)}")
        for r in err:
            print(f"    FAILED  {r['client_name']} / {r['website_name']}: {r['status']}")
    print()
    print(f"  {'Website':<35}  {'GeoUnits':>8}  {'RMSE':>10}  {'Status'}")
    print(f"  {'-'*35}  {'-'*8}  {'-'*10}  {'-'*20}")
    for r in results:
        rmse_str = f"{r['rmse']:.6f}" if r["rmse"] is not None else "--"
        print(f"  {r['website_name']:<35}  {r['geo_units']:>8}  {rmse_str:>10}  {r['status']}")


if __name__ == "__main__":
    main()
