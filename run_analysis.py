import argparse
import json
import os
import sys
from datetime import datetime

COUNTRY_MAP = {
    'US':    'United States',
    'CA':    'Canada',
    'US_CA': ['United States', 'Canada'],
}


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def main():
    parser = argparse.ArgumentParser(description="Run AB test analysis for a client")
    parser.add_argument("--client", required=True, help="Client name (partial match against clients_config.json)")
    parser.add_argument("--mode", required=True, choices=["split", "monitoring"])
    parser.add_argument("--channel-filter", default=None, dest="channel_filter",
                        choices=["sitewide", "all_search", "google_search", "bing_search"],
                        help="Channel filter override")
    parser.add_argument("--country", default=None,
                        help="Country code override (US|CA|US_CA)")
    parser.add_argument("--granularity", default=None,
                        help="Granularity override (not yet used by split script)")
    parser.add_argument("--num-groups", type=int, default=None, dest="num_groups",
                        help="Number of split groups (2-4)")
    parser.add_argument("--holdout", type=float, default=None,
                        help="Holdout percentage (0-30)")
    parser.add_argument("--target-lift", type=float, default=None, dest="target_lift",
                        help="Target lift percentage override")
    parser.add_argument("--split-metric", default=None, dest="split_metric",
                        choices=["revenue", "transactions", "sessions"],
                        help="Metric to optimize the split on")
    parser.add_argument("--type", default="geo", dest="split_type",
                        choices=["geo", "product"],
                        help="Type of split: geo (regions) or product (catalog items)")
    args = parser.parse_args()

    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clients_config.json")
    with open(config_path) as f:
        config_data = json.load(f)

    client = None
    for c in config_data["clients"]:
        if args.client.lower() in c["client_name"].lower() or c["client_name"].lower() in args.client.lower():
            client = c
            break

    if not client:
        print(f"ERROR: No client found matching '{args.client}'")
        print("Available clients:")
        for c in config_data["clients"]:
            print(f"  {c['client_name']}")
        sys.exit(1)

    print(f"Client: {client['client_name']} | Mode: {args.mode}")

    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Resolve country code to GA4 country name(s); fall back to clients_config.json value
    if args.country:
        country_filter = COUNTRY_MAP.get(args.country, args.country)
    else:
        country_filter = client.get("country_filter", "United States")

    # Shared overrides — apply to both geo and product splits
    shared_cfg = {
        "client_name":      client["client_name"],
        "ga4_property_id":  client["ga4_property_id"],
        "analysis_end_date": parse_date(client["analysis_end_date"]),
        "analysis_months":  client["analysis_months"],
        "n_iterations":     4000,
        "random_seed":      42,
        "output_base_dir":  base_dir,
        "client_folder":    client["client_folder"],
        "db_enabled":       True,
        "argos_user_email": "efthymios@statbid.com",
        "target_lift_pct":  args.target_lift if args.target_lift is not None else client.get("target_lift_pct", 10.0),
        "channel_filter":   args.channel_filter or client.get("channel_filter", "sitewide"),
        "num_groups":       args.num_groups if args.num_groups is not None else client.get("num_groups", 2),
        "holdout_pct":      args.holdout if args.holdout is not None else client.get("holdout_pct", 0.0),
        "split_metric":     args.split_metric or client.get("split_metric", "revenue"),
    }

    if args.mode == "split":
        if args.split_type == "product":
            from ab_split_runner import run_split
            run_split({
                **shared_cfg,
                "test_name":          "Product-Based Catalog Split",
                "excluded_products":  client.get("excluded_products", []),
            })
        else:
            from geo_split_runner import run_geo_split
            run_geo_split({
                **shared_cfg,
                "test_name":       "Geo-Based State Split",
                "country_filter":  country_filter,
                "excluded_geos":   client.get("excluded_geos", []),
            })
    elif args.mode == "monitoring":
        if args.split_type == "product":
            from ab_monitoring_runner import run_monitoring
            run_monitoring({
                "client_name":       client["client_name"],
                "test_name_split":   "Product-Based Catalog Split",
                "ga4_property_id":   client["ga4_property_id"],
                "baseline_start":    parse_date(client["baseline_start"]),
                "baseline_end":      parse_date(client["baseline_end"]),
                "test_start":        parse_date(client["test_start"]),
                "test_end":          parse_date(client["test_end"]),
                "target_lift":       client.get("target_lift_pct", 10.0) / 100.0,
                "target_days":       client.get("target_days", 90),
                "output_base_dir":   base_dir,
                "client_folder":     client["client_folder"],
                "db_enabled":        True,
                "argos_user_email":  "efthymios@statbid.com",
            })
        else:
            from geo_monitoring_runner import run_geo_monitoring
            run_geo_monitoring({
                "client_name":       client["client_name"],
                "test_name_split":   "Geo-Based State Split",
                "ga4_property_id":   client["ga4_property_id"],
                "country_filter":    client.get("country_filter", "United States"),
                "baseline_start":    parse_date(client["baseline_start"]),
                "baseline_end":      parse_date(client["baseline_end"]),
                "test_start":        parse_date(client["test_start"]),
                "test_end":          parse_date(client["test_end"]),
                "target_lift":       client.get("target_lift_pct", 10.0) / 100.0,
                "target_days":       client.get("target_days", 90),
                "output_base_dir":   base_dir,
                "client_folder":     client["client_folder"],
                "db_enabled":        True,
                "argos_user_email":  "efthymios@statbid.com",
            })


if __name__ == "__main__":
    main()
