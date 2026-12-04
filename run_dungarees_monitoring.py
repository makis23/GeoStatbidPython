from datetime import date
from geo_monitoring_runner import run_geo_monitoring

run_geo_monitoring({
    "client_name":        "Dungarees",
    "test_name_split":    "Geo-Based State Split",
    "ga4_property_id":    "321286219",
    "country_filter":     "United States",
    "baseline_start":     date(2025, 11, 21),
    "baseline_end":       date(2026, 2, 19),
    "test_start":         date(2026, 2, 20),
    "test_end":           date(2026, 5, 21),
    "target_lift":        0.10,
    "target_days":        90,
    "output_base_dir":    r"C:\Users\User\Documents\GeoStatbidPython",
    "client_folder":      "DUNGAREES",
    "db_enabled":         True,
    "argos_user_email":   "efthymios@statbid.com",
})
