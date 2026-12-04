# C:\Users\User\Documents\GeoStatbidPython\rerun_flagged.py
# Re-runs product splits for Grovemade and Weaver Equine with artifact products excluded.

from datetime import date
import traceback
from ab_split_runner import run_split

ANALYSIS_END    = date(2026, 5, 19)
ANALYSIS_MONTHS = 6
N_ITERATIONS    = 4000
RANDOM_SEED     = 42
TARGET_LIFT_PCT = 10.0
OUTPUT_BASE_DIR = r"C:\Users\User\Documents\GeoStatbidPython"

RERUNS = [
    {
        "client_name":       "Grovemade",
        "test_name":         "Product-Based Catalog Split",
        "ga4_property_id":   "316843262",
        "analysis_end_date": ANALYSIS_END,
        "analysis_months":   ANALYSIS_MONTHS,
        "n_iterations":      N_ITERATIONS,
        "random_seed":       RANDOM_SEED,
        "output_base_dir":   OUTPUT_BASE_DIR,
        "client_folder":     "GROVEMADE",
        "db_enabled":        True,
        "argos_user_email":  "efthymios@statbid.com",
        "target_lift_pct":   TARGET_LIFT_PCT,
        # "Request Payment One Dollar" is a custom payment processing artifact
        # (avg ticket ~$944), not a real product — excludes 74% revenue skew
        "excluded_products": ["Request Payment One Dollar"],
    },
    {
        "client_name":       "Weaver Equine",
        "test_name":         "Product-Based Catalog Split",
        "ga4_property_id":   "316893385",
        "analysis_end_date": ANALYSIS_END,
        "analysis_months":   ANALYSIS_MONTHS,
        "n_iterations":      N_ITERATIONS,
        "random_seed":       RANDOM_SEED,
        "output_base_dir":   OUTPUT_BASE_DIR,
        "client_folder":     "WEAVEREQUINE",
        "db_enabled":        True,
        "argos_user_email":  "efthymios@statbid.com",
        "target_lift_pct":   TARGET_LIFT_PCT,
        # "Customizations" is a line-item customization option recorded as a
        # separate GA4 item with $0.01 AOV and 1.53M purchases — not a real product
        "excluded_products": ["Customizations"],
    },
]

for cfg in RERUNS:
    print()
    print(f"{'='*80}")
    print(f"RE-RUN: {cfg['client_name']}")
    print(f"Excluding: {cfg['excluded_products']}")
    print(f"{'='*80}")
    try:
        products_df, best_rmse = run_split(cfg)
        print(f"\nResult: {len(products_df)} products  RMSE={best_rmse:.6f}")
    except Exception as e:
        print(f"\nFAILED: {e}")
        traceback.print_exc()
