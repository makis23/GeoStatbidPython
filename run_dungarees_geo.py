from datetime import date
from geo_split_runner import run_geo_split

run_geo_split({
    "client_name":       "Dungarees",
    "test_name":         "Geo-Based State Split",
    "ga4_property_id":   "321286219",
    "analysis_end_date": date(2026, 5, 21),
    "analysis_months":   6,
    "n_iterations":      4000,
    "random_seed":       42,
    "output_base_dir":   r"C:\Users\User\Documents\GeoStatbidPython",
    "client_folder":     "DUNGAREES",
    "db_enabled":        True,
    "argos_user_email":  "efthymios@statbid.com",
    "target_lift_pct":   10.0,
    "country_filter":    "United States",
    "excluded_geos":     [],
})
