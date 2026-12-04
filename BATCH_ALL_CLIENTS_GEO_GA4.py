##############################################################################
# BATCH PROCESSING - ALL 28 GA4 CLIENTS
# Unified State-Based Catalog Split & Monitoring
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
import sys
from pathlib import Path
import shutil
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
    FilterExpression,
    Filter
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
from copy import deepcopy

# Additional metrics configuration for Google Shopping Feed Title Test
ADDITIONAL_METRICS = [
    "advertiserAdImpressions",
    "advertiserAdClicks",
    "advertiserAdCost",
    "sessionKeyEventRate:purchase",
    "purchaseRevenue",
    "returnOnAdSpend"
]

ADDITIONAL_METRIC_LABELS = {
    "advertiserAdImpressions": "Ad Impressions",
    "advertiserAdClicks": "Ad Clicks",
    "advertiserAdCost": "Ad Cost",
    "sessionKeyEventRate:purchase": "Session Conversion Rate (Purchase)",
    "purchaseRevenue": "Purchase Revenue",
    "returnOnAdSpend": "Return on Ad Spend",
    "itemsPurchased": "Items Purchased",
    "itemRevenue": "Item Revenue"
}

ADDITIONAL_METRIC_FORMATTERS = {
    "advertiserAdImpressions": "int",
    "advertiserAdClicks": "int",
    "advertiserAdCost": "currency",
    "sessionKeyEventRate:purchase": "percent",
    "purchaseRevenue": "currency",
    "returnOnAdSpend": "ratio",
    "itemsPurchased": "int",
    "itemRevenue": "currency"
}

# Automatic outlier filtering configuration
AUTO_FILTER_OUTLIERS = False
AUTO_OUTLIER_SETTINGS = {
    "revenue_share_threshold": 0.10,
    "purchase_share_threshold": 0.12,
    "max_products": 10,
    "enable_keyword_rules": True
}

SUSPICIOUS_KEYWORDS = [
    "request payment",
    "customization",
    "customizations",
    "custom order",
    "custom fee",
    "test order",
    "internal",
    "placeholder",
    "sample",
    "not set"
]

# Import seasonality utilities
try:
    import seasonality_utils as seasonality
except ImportError:
    print("⚠️  seasonality_utils not found. Skipping advanced analysis.")
    seasonality = None

try:
    from slack_utils import send_slack_update
except ImportError:
    send_slack_update = None

RNG = np.random.default_rng(42)

##############################################################################
# CLIENT LIST - 28 GA4 CLIENTS
##############################################################################

CLIENTS = [
    {"name": "HockeyMonkey", "ga4": "338496321"},
    {"name": "GoalieMonkey", "ga4": "314709220"},
    {"name": "BaseballMonkey", "ga4": "314681190"},
    {"name": "LacrosseMonkey", "ga4": "314664061"},
    {"name": "HockeyMonkey CA", "ga4": "314721579"},
    {"name": "Dungarees", "ga4": "321286219"},
    {"name": "TackleDirect", "ga4": "306388981"},
    {"name": "Outdoor Research", "ga4": "359642707"},
    {"name": "RoyalSwimmingPools.com", "ga4": "333681847"},
    {"name": "Skid Steer Solutions", "ga4": "347386050"},
    {"name": "MojoMotoSport", "ga4": "385380170"},
    {"name": "Grovemade", "ga4": "316843262"},
    {"name": "People's Choice Beef Jerky", "ga4": "320579204"},
    {"name": "Weaver Leather Supply", "ga4": "316832699"},
    {"name": "123Inkjets.com", "ga4": "375678135"},
    {"name": "QuickShipToner.com", "ga4": "376174326"},
    {"name": "orchardvalleysupply.com", "ga4": "312463414"},
    {"name": "Chantelle US", "ga4": "330975747"},
    {"name": "Adventure Wagon", "ga4": "336199735"},
    {"name": "ScaffoldMart", "ga4": "378355568"},
    {"name": "Daniel House Club", "ga4": "341449667"},
    {"name": "Revo", "ga4": "325627509"},
    {"name": "Taylor Toolworks", "ga4": "343877510"},
    {"name": "Kangol", "ga4": "330702011"},
    {"name": "Simply Seattle", "ga4": "314888812"},
    {"name": "Weaver Livestock", "ga4": "316836036"},
    {"name": "Weaver Equine", "ga4": "316893385"},
    {"name": "Microscope.com", "ga4": "332946043"}
]

##############################################################################
# CLIENT-SPECIFIC DATA FILTERS
# Products to exclude from split generation for each client
##############################################################################

CLIENT_EXCLUSIONS = {
    "Grovemade": ["Request Payment One Dollar"],
    "Weaver Equine": ["Customizations"],
}

DEFAULT_COUNTRY = "United States"
COUNTRY_OVERRIDES = {
    "HockeyMonkey CA": "Canada",
}

DEFAULT_GEO_OVERRIDES = {
    "split_dimension": "region",
    "revenue_metric": "itemRevenue",
    "purchases_metric": "itemsPurchased",
    "entity_label_singular": "state",
    "entity_label_plural": "states",
    "entity_lists_dir": "state_lists",
    "split_kind_label": "State-Based",
    "split_dimension_label": "State (region)",
}

GEO_REPORT_SUFFIX = "_geo_report"


def _build_geo_client_info(client_info: dict) -> dict:
    client_override = deepcopy(client_info)
    client_override.update(DEFAULT_GEO_OVERRIDES)
    country = client_override.get("country_filter") or COUNTRY_OVERRIDES.get(client_info["name"], DEFAULT_COUNTRY)
    client_override["country_filter"] = country
    client_override.setdefault("split_description", f"State-Based Split ({country})")
    return client_override


def detect_auto_outliers(products_df, client_name):
    """Identify outlier products based on share thresholds and keyword rules."""
    if not AUTO_FILTER_OUTLIERS or products_df.empty:
        return []

    settings = AUTO_OUTLIER_SETTINGS
    total_revenue = products_df["Revenue"].sum()
    total_purchases = products_df["Purchases"].sum()

    candidate_products = set()

    revenue_threshold = settings.get("revenue_share_threshold", 0)
    if total_revenue > 0 and revenue_threshold:
        revenue_share = products_df["Revenue"] / total_revenue
        high_revenue = products_df.loc[revenue_share >= revenue_threshold, "Product"]
        candidate_products.update(high_revenue.tolist())

    purchase_threshold = settings.get("purchase_share_threshold", 0)
    if total_purchases > 0 and purchase_threshold:
        purchase_share = products_df["Purchases"] / total_purchases
        high_purchases = products_df.loc[purchase_share >= purchase_threshold, "Product"]
        candidate_products.update(high_purchases.tolist())

    if settings.get("enable_keyword_rules", True):
        lowered = products_df["Product"].str.lower()
        for keyword in SUSPICIOUS_KEYWORDS:
            mask = lowered.str.contains(keyword, na=False, regex=False)
            if mask.any():
                keyword_hits = products_df.loc[mask, "Product"]
                candidate_products.update(keyword_hits.tolist())

    if not candidate_products:
        return []

    candidate_df = products_df[products_df["Product"].isin(candidate_products)].copy()
    if candidate_df.empty:
        return []

    if total_revenue > 0:
        candidate_df["revenue_share"] = candidate_df["Revenue"] / total_revenue
    else:
        candidate_df["revenue_share"] = 0.0

    if total_purchases > 0:
        candidate_df["purchases_share"] = candidate_df["Purchases"] / total_purchases
    else:
        candidate_df["purchases_share"] = 0.0

    candidate_df = candidate_df.sort_values(
        ["revenue_share", "purchases_share", "Revenue"],
        ascending=False
    )

    max_products = settings.get("max_products", 10)
    selected = candidate_df.head(max_products)["Product"].tolist()

    # Ensure we do not remove too many products relative to catalog size
    if len(products_df) - len(selected) < 2:
        return []

    return selected

##############################################################################
# AUTHENTICATION FUNCTION
##############################################################################

def ga4_authenticate():
    """Authenticate with GA4 API"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    secrets_dir = os.path.join(r"C:\Users\User\Documents\GeoStatbid", ".secrets")
    os.makedirs(secrets_dir, exist_ok=True)
    python_token_path = os.path.join(secrets_dir, 'python_ga4_token.pickle')
    
    if os.path.exists(python_token_path):
        with open(python_token_path, 'rb') as token:
            creds = pickle.load(token)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            client_secrets = os.path.join(
                r"C:\Users\User\Documents\GeoStatbid",
                "client_secret_213810104612-fk39eg4p0ho91882d3nrp4grt7v12bqr.apps.googleusercontent.com.json"
            )
            flow = InstalledAppFlow.from_client_secrets_file(client_secrets, SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open(python_token_path, 'wb') as token:
            pickle.dump(creds, token)
    
    return BetaAnalyticsDataClient(credentials=creds)


def fetch_additional_metrics(client, ga4id, start_date, end_date, by_date=False):
    """Fetch additional acquisition and conversion metrics for a date range.

    When by_date=True, returns daily series per metric as:
    {metric_name: {"dates": [...], "values": [...]}}
    Otherwise returns total values per metric.
    """
    metrics = [Metric(name=m) for m in ADDITIONAL_METRICS]
    date_range = DateRange(
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d")
    )

    def _run_request(dimensions):
        request = RunReportRequest(
            property=f"properties/{ga4id}",
            metrics=metrics,
            dimensions=dimensions,
            date_ranges=[date_range],
            limit=1000
        )
        return client.run_report(request)

    response = None
    error_msg = None

    dimension_options = []
    if by_date:
        dimension_options = [
            [Dimension(name="date"), Dimension(name="sessionCampaignName")],
            [Dimension(name="date")]
        ]
    else:
        dimension_options = [
            [Dimension(name="sessionCampaignName")],
            []
        ]

    for dimensions in dimension_options:
        try:
            response = _run_request(dimensions)
            break
        except Exception as e:
            error_msg = str(e)
            response = None
            continue

    if response is None:
        return None, error_msg or "Failed to fetch additional metrics"

    if response is None:
        return None, error_msg or "No data returned"

    if by_date:
        from collections import defaultdict
        daily_totals = {metric: defaultdict(float) for metric in ADDITIONAL_METRICS}
        daily_counts = {metric: defaultdict(int) for metric in ADDITIONAL_METRICS}

        if response.rows:
            for row in response.rows:
                if not row.dimension_values:
                    continue
                date_value = row.dimension_values[0].value
                if not date_value:
                    continue
                for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                    value_str = row.metric_values[idx].value if idx < len(row.metric_values) else "0"
                    try:
                        value = float(value_str) if value_str not in ("", None) else 0.0
                        daily_totals[metric_name][date_value] += value
                        daily_counts[metric_name][date_value] += 1
                    except ValueError:
                        continue
        elif response.totals:
            totals = response.totals[0].metric_values
            for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                value_str = totals[idx].value if idx < len(totals) else "0"
                try:
                    value = float(value_str) if value_str not in ("", None) else 0.0
                    key_date = start_date.strftime("%Y-%m-%d")
                    daily_totals[metric_name][key_date] += value
                    daily_counts[metric_name][key_date] += 1
                except ValueError:
                    continue
        else:
            return None, "No data returned"

        result = {}
        for metric_name, series in daily_totals.items():
            sorted_dates = sorted(series.keys())
            values = []
            for d in sorted_dates:
                val = series[d]
                if ADDITIONAL_METRIC_FORMATTERS.get(metric_name) == "percent":
                    count = daily_counts[metric_name][d] or 1
                    val = val / count
                values.append(val)
            result[metric_name] = {
                "dates": sorted_dates,
                "values": values
            }

        if "returnOnAdSpend" in result:
            roas_dates = result["returnOnAdSpend"]["dates"]
            roas_values = []
            for d in roas_dates:
                cost = daily_totals.get("advertiserAdCost", {}).get(d, 0.0)
                revenue = daily_totals.get("purchaseRevenue", {}).get(d, 0.0)
                roas_values.append((revenue / cost) if cost > 0 else 0.0)
            result["returnOnAdSpend"]["values"] = roas_values

        return result, None

    metric_totals = {metric: 0.0 for metric in ADDITIONAL_METRICS}

    if response.totals:
        totals = response.totals[0].metric_values
        for idx, metric_name in enumerate(ADDITIONAL_METRICS):
            value_str = totals[idx].value if idx < len(totals) else "0"
            try:
                metric_totals[metric_name] = float(value_str) if value_str not in ("", None) else 0.0
            except ValueError:
                metric_totals[metric_name] = 0.0
    elif response.rows:
        row_counts = {metric: 0 for metric in ADDITIONAL_METRICS}
        for row in response.rows:
            for idx, metric_name in enumerate(ADDITIONAL_METRICS):
                value_str = row.metric_values[idx].value if idx < len(row.metric_values) else "0"
                try:
                    value = float(value_str) if value_str not in ("", None) else 0.0
                    metric_totals[metric_name] += value
                    row_counts[metric_name] += 1
                except ValueError:
                    continue

        for metric_name in ADDITIONAL_METRICS:
            if ADDITIONAL_METRIC_FORMATTERS.get(metric_name) == "percent":
                count = row_counts.get(metric_name, 1) or 1
                metric_totals[metric_name] = metric_totals[metric_name] / count
    else:
        return None, "No data returned"

    if metric_totals.get("returnOnAdSpend", 0) == 0 and metric_totals.get("advertiserAdCost", 0) > 0:
        metric_totals["returnOnAdSpend"] = (
            metric_totals.get("purchaseRevenue", 0) / metric_totals.get("advertiserAdCost", 1)
        )

    return metric_totals, None


def format_additional_metric(metric_name, value):
    formatter = ADDITIONAL_METRIC_FORMATTERS.get(metric_name, "float")
    if formatter == "currency":
        return f"${value:,.2f}"
    if formatter == "percent":
        return f"{value * 100:.2f}%"
    if formatter == "ratio":
        return f"{value:.2f}x"
    if formatter == "int":
        return f"{value:,.0f}"
    return f"{value:,.2f}"


def percent_change(new_value, old_value):
    if old_value == 0:
        return None
    try:
        return ((new_value - old_value) / old_value) * 100
    except ZeroDivisionError:
        return None

##############################################################################
# MAIN PROCESSING FUNCTION
##############################################################################

def process_client(client_info, client_num, total_clients, client, report_suffix="_report"):
    """Process a single client for split generation and monitoring."""
    client_name = client_info['name']
    ga4id = client_info['ga4']
    client_start_time = datetime.now()
    split_dimension = client_info.get("split_dimension", "region")
    revenue_metric_name = client_info.get("revenue_metric", "itemRevenue")
    purchases_metric_name = client_info.get("purchases_metric", "itemsPurchased")
    country_filter_value = client_info.get("country_filter")
    split_description = client_info.get("split_description")

    split_metadata_defaults = {
        "itemName": {
            "kind": "Product-Based",
            "entity_singular": "product",
            "entity_plural": "products",
            "dimension_label": "Product Name (itemName)",
        },
        "region": {
            "kind": "State-Based",
            "entity_singular": "state",
            "entity_plural": "states",
            "dimension_label": "State (region)",
        },
    }

    split_meta = split_metadata_defaults.get(split_dimension, {
        "kind": f"{split_dimension.title()}-Based",
        "entity_singular": split_dimension.lower(),
        "entity_plural": f"{split_dimension.lower()}s",
        "dimension_label": split_dimension,
    })

    split_kind = client_info.get("split_kind_label", split_meta["kind"])
    entity_singular = client_info.get("entity_label_singular", split_meta["entity_singular"])
    entity_plural = client_info.get("entity_label_plural", split_meta["entity_plural"])
    split_dimension_label = client_info.get("split_dimension_label", split_meta["dimension_label"])

    if not split_description:
        split_description = f"{split_kind} Split"

    entity_title = entity_singular.capitalize()
    entities_title = entity_plural.capitalize()
    entity_plural_slug = entity_plural.replace(" ", "_").upper()
    entity_lists_dirname = client_info.get(
        "entity_lists_dir",
        "state_lists"
    )

    # Create slug from client name for folder names
    client_slug = client_name.replace(' ', '').replace('.', '').replace('-', '').upper()
    
    # Create directories
    output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
    client_dir = os.path.join(output_dir, f"{client_slug}{report_suffix}")
    csvs_dir = os.path.join(client_dir, "csvs")
    reports_dir = os.path.join(client_dir, "reports")
    plots_dir = os.path.join(client_dir, "plots")
    product_lists_dir = os.path.join(client_dir, entity_lists_dirname)
    
    os.makedirs(csvs_dir, exist_ok=True)
    os.makedirs(reports_dir, exist_ok=True)
    os.makedirs(plots_dir, exist_ok=True)
    os.makedirs(product_lists_dir, exist_ok=True)

    legacy_product_lists = Path(client_dir) / "product_lists"
    if legacy_product_lists != Path(product_lists_dir) and legacy_product_lists.exists():
        shutil.rmtree(legacy_product_lists, ignore_errors=True)
    
    print(f"  Output directory: {client_dir}")
    print(f"  CSV directory: {csvs_dir}")
    print(f"  Entity lists directory: {product_lists_dir}")
    
    progress_pct = (client_num / total_clients) * 100
    print("\n" + "="*80)
    print(f"CLIENT {client_num}/{total_clients} ({progress_pct:.1f}% COMPLETE)")
    print(f"PROCESSING: {client_name}")
    print("="*80)
    print(f"Started: {client_start_time.strftime('%H:%M:%S')}\n")
    
    # Track excluded products for report
    excluded_products_list = []
    excluded_revenue_total = 0
    excluded_purchases_total = 0
    
    try:
        # PART 1: SPLIT GENERATION
        print(f"  [PART 1] Generating {split_kind.lower()} split...")
        
        # Get 6 months of historical data (up to today)
        end_date = date.today() - timedelta(days=1)  # Yesterday to avoid incomplete data
        start_date = end_date - relativedelta(months=6)
        
        # Fetch split-dimension daily data
        dimension_filter = None
        if country_filter_value:
            dimension_filter = FilterExpression(
                filter=Filter(
                    field_name="country",
                    string_filter=Filter.StringFilter(value=country_filter_value)
                )
            )

        request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        try:
            response = client.run_report(request)
        except Exception as e:
            print(f"\n    ❌ ERROR: Failed to fetch data from GA4 API for {client_name}")
            print(f"       Error: {type(e).__name__}")
            print(f"       Details: {str(e)[:150]}")  # Truncate long error messages
            print(f"       Property ID: {ga4id}")
            print(f"       Skipping this client and continuing...\n")
            return
        
        data_rows = []
        for row in response.rows:
            data_rows.append({
                'date': row.dimension_values[0].value,
                'product': row.dimension_values[1].value,
                'itemRevenue': float(row.metric_values[0].value),
                'itemsPurchased': float(row.metric_values[1].value)
            })
        
        if len(data_rows) == 0:
            print(f"\n    ❌ ERROR: No data returned from GA4 API for {client_name}")
            print(f"       Property ID: {ga4id}, Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
            print(f"       Skipping this client and continuing...\n")
            return
        
        dat = pd.DataFrame(data_rows)
        dat['date'] = pd.to_datetime(dat['date'])
        dat['product'] = dat['product'].replace(['(not set)', '', None], 'Unspecified').fillna('Unspecified')
        
        print(f"    ✓ Retrieved {len(dat):,} rows, {dat['product'].nunique():,} unique {entity_plural}")
        
        # Aggregate by entity (state)
        products = dat.groupby('product').agg({
            'itemRevenue': 'sum',
            'itemsPurchased': 'sum'
        }).reset_index()
        
        products.columns = ['Product', 'Revenue', 'Purchases']
        products = products[products['Product'] != 'Unspecified'].copy()
        
        # Apply client-specific exclusions
        if client_name in CLIENT_EXCLUSIONS:
            excluded_products = CLIENT_EXCLUSIONS[client_name]
            matched_manual = products[products['Product'].isin(excluded_products)].copy()
            if not matched_manual.empty:
                products = products[~products['Product'].isin(excluded_products)].copy()
                excluded_revenue = matched_manual['Revenue'].sum()
                excluded_purchases = matched_manual['Purchases'].sum()
                excluded_products_list.extend(
                    matched_manual.sort_values('Revenue', ascending=False)['Product'].tolist()
                )
                excluded_revenue_total += excluded_revenue
                excluded_purchases_total += excluded_purchases
                manual_names = matched_manual['Product'].tolist()
                print(f"    ⚠️  Excluded {len(matched_manual)} manual outlier {entity_plural}: {', '.join(manual_names)}")
                print(f"       Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases")

        if AUTO_FILTER_OUTLIERS:
            total_revenue_before = products['Revenue'].sum()
            total_purchases_before = products['Purchases'].sum()
            auto_outliers = detect_auto_outliers(products, client_name)
            if auto_outliers:
                matched_auto = products[products['Product'].isin(auto_outliers)].copy()
                products = products[~products['Product'].isin(auto_outliers)].copy()
                excluded_revenue = matched_auto['Revenue'].sum()
                excluded_purchases = matched_auto['Purchases'].sum()
                excluded_products_list.extend(
                    matched_auto.sort_values('Revenue', ascending=False)['Product'].tolist()
                )
                excluded_revenue_total += excluded_revenue
                excluded_purchases_total += excluded_purchases

                print(f"    ⚠️  Auto-detected {len(matched_auto)} outlier {entity_plural}:")
                for _, row in matched_auto.sort_values('Revenue', ascending=False).iterrows():
                    revenue_share = (row['Revenue'] / total_revenue_before * 100) if total_revenue_before > 0 else 0
                    purchases_share = (row['Purchases'] / total_purchases_before * 100) if total_purchases_before > 0 else 0
                    print(f"       • {row['Product']} (Revenue Share: {revenue_share:.2f}%, Purchases Share: {purchases_share:.2f}%)")
                print(f"       Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases")

        if excluded_products_list:
            excluded_products_list = list(dict.fromkeys(excluded_products_list))

        products = products.sort_values('Revenue', ascending=False).reset_index(drop=True)
        
        print(f"    ✓ {entities_title} to split: {len(products)}")
        
        # RMSE Optimization
        print(f"    ✓ Running RMSE optimization...")
        best_rmse = float('inf')
        n_products = len(products)
        n_iterations = min(5000, 2 ** min(n_products, 15))
        
        np.random.seed(42)
        
        for iteration in range(n_iterations):
            random_indices = np.random.choice(n_products, size=n_products, replace=False)
            split_point = n_products // 2
            
            control_indices = random_indices[:split_point]
            test_indices = random_indices[split_point:]
            
            control_revenue = products.loc[control_indices, 'Revenue'].sum()
            control_purchases = products.loc[control_indices, 'Purchases'].sum()
            test_revenue = products.loc[test_indices, 'Revenue'].sum()
            test_purchases = products.loc[test_indices, 'Purchases'].sum()
            
            total_revenue = control_revenue + test_revenue
            total_purchases = control_purchases + test_purchases
            
            control_revenue_pct = control_revenue / total_revenue if total_revenue > 0 else 0
            control_purchases_pct = control_purchases / total_purchases if total_purchases > 0 else 0
            
            revenue_rmse = (control_revenue_pct - 0.5) ** 2
            purchases_rmse = (control_purchases_pct - 0.5) ** 2
            combined_rmse = np.sqrt(revenue_rmse + purchases_rmse)
            
            if combined_rmse < best_rmse:
                best_rmse = combined_rmse
                best_control_indices = control_indices
                best_test_indices = test_indices
        
        # Create split assignment
        split_assignment = pd.DataFrame({
            'Product': products['Product'],
            'Revenue': products['Revenue'],
            'Purchases': products['Purchases'],
            'Group': 'Test Group 1'
        })
        
        split_assignment.loc[best_control_indices, 'Group'] = 'Control Group'
        split_assignment.loc[best_test_indices, 'Group'] = 'Test Group 1'
        
        # Save product lists for Control and Test groups
        timestamp = datetime.now().strftime("%Y%m%d")
        control_products_df = split_assignment[split_assignment['Group'] == 'Control Group'][['Product', 'Revenue', 'Purchases']].sort_values('Revenue', ascending=False)
        test_products_df = split_assignment[split_assignment['Group'] == 'Test Group 1'][['Product', 'Revenue', 'Purchases']].sort_values('Revenue', ascending=False)
        
        control_list_path = os.path.join(product_lists_dir, f"{client_slug}_CONTROL_{entity_plural_slug}_{timestamp}.csv")
        test_list_path = os.path.join(product_lists_dir, f"{client_slug}_TEST_{entity_plural_slug}_{timestamp}.csv")
        
        control_export = control_products_df.rename(columns={"Product": entity_title})
        test_export = test_products_df.rename(columns={"Product": entity_title})

        control_export.to_csv(control_list_path, index=False)
        test_export.to_csv(test_list_path, index=False)

        split_type_slug = split_kind.replace(" ", "_").upper()
        full_split_path = os.path.join(csvs_dir, f"{client_slug}_{split_type_slug}_SPLIT_{timestamp}.csv")
        split_export = split_assignment.rename(columns={"Product": entity_title})
        split_export.to_csv(full_split_path, index=False)
        print(f"    ✓ Split CSV saved: {full_split_path}")

        for legacy_file in Path(product_lists_dir).glob(f"{client_slug}_*_PRODUCTS_*.csv"):
            try:
                legacy_file.unlink()
            except OSError:
                pass

        print(f"    → Control list CSV: {control_list_path}")
        print(f"    → Test list CSV: {test_list_path}")
        
        print(f"    ✓ {entities_title} lists saved: Control ({len(control_products_df)} {entity_plural}), Test ({len(test_products_df)} {entity_plural})")
        
        # Calculate balance metrics
        control = split_assignment[split_assignment['Group'] == 'Control Group']
        test = split_assignment[split_assignment['Group'] == 'Test Group 1']
        
        control_revenue_total = control['Revenue'].sum()
        test_revenue_total = test['Revenue'].sum()
        total_revenue_all = control_revenue_total + test_revenue_total
        
        control_purch_total = control['Purchases'].sum()
        test_purch_total = test['Purchases'].sum()
        total_purch_all = control_purch_total + test_purch_total
        
        revenue_diff = abs(control_revenue_total - test_revenue_total) / total_revenue_all * 100
        purch_diff = abs(control_purch_total - test_purch_total) / total_purch_all * 100
        balance_score = 100 - ((revenue_diff + purch_diff) / 2)
        
        print(f"    ✓ Balance Score: {balance_score:.2f}%")
        
        # Get control and test product lists
        control_products = set(split_assignment[split_assignment['Group'] == 'Control Group']['Product'].values)
        test_products = set(split_assignment[split_assignment['Group'] == 'Test Group 1']['Product'].values)
        
        # PART 2: MONITORING ANALYSIS
        print("  [PART 2] Running monitoring analysis...")
        
        # Split the 6 months into two periods
        split_point_date = end_date - relativedelta(months=3)
        baseline_start = start_date
        baseline_end = split_point_date - timedelta(days=1)
        test_start = split_point_date
        test_end = end_date
        
        # Fetch BASELINE data
        request_baseline = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=baseline_start.strftime("%Y-%m-%d"),
                end_date=baseline_end.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        response_baseline = client.run_report(request_baseline)
        baseline_rows = []
        for row in response_baseline.rows:
            baseline_rows.append({
                'date': row.dimension_values[0].value,
                'product': row.dimension_values[1].value,
                'revenue': float(row.metric_values[0].value),
                'purchases': float(row.metric_values[1].value)
            })
        
        baseline_df = pd.DataFrame(baseline_rows)
        baseline_df['date'] = pd.to_datetime(baseline_df['date'])
        
        # Fetch TEST period data
        request_test = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name="date"), Dimension(name=split_dimension)],
            metrics=[Metric(name=revenue_metric_name), Metric(name=purchases_metric_name)],
            date_ranges=[DateRange(
                start_date=test_start.strftime("%Y-%m-%d"),
                end_date=test_end.strftime("%Y-%m-%d")
            )],
            limit=100000,
            dimension_filter=dimension_filter
        )
        
        response_test = client.run_report(request_test)
        test_rows = []
        for row in response_test.rows:
            test_rows.append({
                'date': row.dimension_values[0].value,
                'product': row.dimension_values[1].value,
                'revenue': float(row.metric_values[0].value),
                'purchases': float(row.metric_values[1].value)
            })
        
        test_df = pd.DataFrame(test_rows)
        test_df['date'] = pd.to_datetime(test_df['date'])
        
        print(f"    ✓ Baseline: {len(baseline_df):,} rows, Test: {len(test_df):,} rows")
        
        # Segment by group
        baseline_df['product'] = baseline_df['product'].fillna('(not set)').replace('', '(not set)')
        test_df['product'] = test_df['product'].fillna('(not set)').replace('', '(not set)')
        
        baseline_df['group'] = baseline_df['product'].apply(
            lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
        )
        test_df['group'] = test_df['product'].apply(
            lambda x: 'Control' if x in control_products else ('Test' if x in test_products else 'Other')
        )
        
        baseline_df = baseline_df[baseline_df['group'] != 'Other']
        test_df = test_df[test_df['group'] != 'Other']

        # Aggregate by group
        baseline_summary = baseline_df.groupby('group').agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        
        test_summary = test_df.groupby('group').agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        
        # Daily aggregates for statistical testing and visualization
        baseline_daily = baseline_df.groupby(['date', 'group']).agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()
        test_daily = test_df.groupby(['date', 'group']).agg({
            'revenue': 'sum',
            'purchases': 'sum'
        }).reset_index()

        export_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Remove previous period exports so only latest files remain
        for existing_csv in Path(product_lists_dir).glob("*.csv"):
            try:
                existing_csv.unlink()
            except OSError:
                pass

        def _export_period(df: pd.DataFrame, period_label: str):
            if df.empty:
                return None
            summary = (
                df.groupby(['product', 'group'], as_index=False)
                .agg({'revenue': 'sum', 'purchases': 'sum'})
                .sort_values('revenue', ascending=False)
            )
            summary = summary.rename(
                columns={
                    'product': entity_title,
                    'group': 'Group',
                    'revenue': 'Revenue',
                    'purchases': 'Purchases',
                }
            )
            filename = f"{client_slug}_{period_label}_{entity_plural_slug}_{export_timestamp}.csv"
            path = os.path.join(product_lists_dir, filename)
            summary.to_csv(path, index=False)
            return path

        baseline_list_path = _export_period(baseline_df, "BASELINE")
        test_list_path = _export_period(test_df, "TEST")

        if baseline_list_path:
            print(f"    ✓ Baseline list saved: {baseline_list_path}")
        if test_list_path:
            print(f"    ✓ Test list saved: {test_list_path}")

        # Fetch additional metrics for baseline and test periods
        baseline_additional_metrics = {}
        test_additional_metrics = {}
        baseline_additional_daily = {}
        test_additional_daily = {}
        additional_metrics_notes = []

        baseline_metrics, baseline_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=baseline_start,
            end_date=baseline_end
        )

        if baseline_error:
            note = f"Baseline additional metrics unavailable: {baseline_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            baseline_additional_metrics = baseline_metrics

        daily_baseline_metrics, daily_baseline_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=baseline_start,
            end_date=baseline_end,
            by_date=True
        )

        if daily_baseline_error:
            note = f"Baseline daily metrics unavailable: {daily_baseline_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            baseline_additional_daily = daily_baseline_metrics

        test_metrics, test_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=test_start,
            end_date=test_end
        )

        if test_error:
            note = f"Test-period additional metrics unavailable: {test_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            test_additional_metrics = test_metrics
            print("    ✓ Additional acquisition & conversion metrics retrieved")

        daily_test_metrics, daily_test_error = fetch_additional_metrics(
            client=client,
            ga4id=ga4id,
            start_date=test_start,
            end_date=test_end,
            by_date=True
        )

        if daily_test_error:
            note = f"Test daily metrics unavailable: {daily_test_error}"
            additional_metrics_notes.append(note)
            print(f"    ⚠️ {note[:110]}")
        else:
            test_additional_daily = daily_test_metrics

        def _summary_value(summary_df, group_name, column_name):
            series = summary_df.loc[summary_df['group'] == group_name, column_name]
            if series.empty:
                return 0.0
            return float(series.iloc[0])

        control_baseline_revenue = _summary_value(baseline_summary, 'Control', 'revenue')
        control_baseline_purchases = _summary_value(baseline_summary, 'Control', 'purchases')
        control_test_revenue = _summary_value(test_summary, 'Control', 'revenue')
        control_test_purchases = _summary_value(test_summary, 'Control', 'purchases')

        test_baseline_revenue = _summary_value(baseline_summary, 'Test', 'revenue')
        test_baseline_purchases = _summary_value(baseline_summary, 'Test', 'purchases')
        test_test_revenue = _summary_value(test_summary, 'Test', 'revenue')
        test_test_purchases = _summary_value(test_summary, 'Test', 'purchases')

        additional_metrics_summary = {}
        for metric_name in ADDITIONAL_METRICS:
            baseline_val = baseline_additional_metrics.get(metric_name, 0.0) if baseline_additional_metrics else 0.0
            test_val = test_additional_metrics.get(metric_name, 0.0) if test_additional_metrics else 0.0
            diff_val = test_val - baseline_val
            diff_pct_val = percent_change(test_val, baseline_val)
            additional_metrics_summary[metric_name] = {
                "baseline": baseline_val,
                "test": test_val,
                "diff": diff_val,
                "diff_pct": diff_pct_val
            }

        total_baseline_items = control_baseline_purchases + test_baseline_purchases
        total_test_items = control_test_purchases + test_test_purchases
        total_baseline_revenue = control_baseline_revenue + test_baseline_revenue
        total_test_revenue = control_test_revenue + test_test_revenue

        additional_metrics_summary["itemsPurchased"] = {
            "baseline": total_baseline_items,
            "test": total_test_items,
            "diff": total_test_items - total_baseline_items,
            "diff_pct": percent_change(total_test_items, total_baseline_items),
        }
        additional_metrics_summary["itemRevenue"] = {
            "baseline": total_baseline_revenue,
            "test": total_test_revenue,
            "diff": total_test_revenue - total_baseline_revenue,
            "diff_pct": percent_change(total_test_revenue, total_baseline_revenue),
        }
        baseline_additional_metrics["itemsPurchased"] = total_baseline_items
        baseline_additional_metrics["itemRevenue"] = total_baseline_revenue
        test_additional_metrics["itemsPurchased"] = total_test_items
        test_additional_metrics["itemRevenue"] = total_test_revenue

        def _merge_daily_metric(container, metric_name, dates, values):
            if metric_name not in container:
                container[metric_name] = {"dates": [], "values": []}
            container[metric_name]["dates"] = dates
            container[metric_name]["values"] = values

        baseline_items_daily = (
            baseline_daily.groupby('date')['purchases'].sum().sort_index()
        )
        test_items_daily = (
            test_daily.groupby('date')['purchases'].sum().sort_index()
        )
        _merge_daily_metric(
            baseline_additional_daily,
            "itemsPurchased",
            [d.strftime("%Y-%m-%d") for d in baseline_items_daily.index],
            baseline_items_daily.values.tolist(),
        )
        _merge_daily_metric(
            test_additional_daily,
            "itemsPurchased",
            [d.strftime("%Y-%m-%d") for d in test_items_daily.index],
            test_items_daily.values.tolist(),
        )

        baseline_revenue_daily_series = (
            baseline_daily.groupby('date')['revenue'].sum().sort_index()
        )
        test_revenue_daily_series = (
            test_daily.groupby('date')['revenue'].sum().sort_index()
        )
        _merge_daily_metric(
            baseline_additional_daily,
            "itemRevenue",
            [d.strftime("%Y-%m-%d") for d in baseline_revenue_daily_series.index],
            baseline_revenue_daily_series.values.tolist(),
        )
        _merge_daily_metric(
            test_additional_daily,
            "itemRevenue",
            [d.strftime("%Y-%m-%d") for d in test_revenue_daily_series.index],
            test_revenue_daily_series.values.tolist(),
        )

        def format_metric_value(metric_name, value, include_sign=False):
            fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name, "float")
            if fmt_type == "currency":
                return f"${value:+,.2f}" if include_sign else f"${value:,.2f}"
            if fmt_type == "percent":
                scaled = value * 100
                return f"{scaled:+.2f}%" if include_sign else f"{scaled:.2f}%"
            if fmt_type == "ratio":
                return f"{value:+.2f}x" if include_sign else f"{value:.2f}x"
            if fmt_type == "int":
                return f"{value:+,}" if include_sign else f"{int(round(value)):,}"
            return f"{value:+.2f}" if include_sign else f"{value:,.2f}"

        metric_order = [
            "advertiserAdImpressions",
            "advertiserAdClicks",
            "advertiserAdCost",
            "sessionKeyEventRate:purchase",
            "purchaseRevenue",
            "returnOnAdSpend",
            "itemsPurchased",
            "itemRevenue",
        ]

        table_lines = [
            "GOOGLE SHOPPING FEED TITLE TEST METRICS",
            "======================================",
            "",
            "Metric                                            Baseline              Test                 Δ          Δ%",
            "----------------------------------------------------------------------------------------------------------",
        ]

        for metric_name in metric_order:
            summary = additional_metrics_summary.get(metric_name)
            if not summary:
                continue
            label = ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name)
            baseline_fmt = format_metric_value(metric_name, summary["baseline"])
            test_fmt = format_metric_value(metric_name, summary["test"])
            diff_fmt = format_metric_value(metric_name, summary["diff"], include_sign=True)
            diff_pct_val = summary.get("diff_pct")
            diff_pct_fmt = f"{diff_pct_val:+.2f}%" if diff_pct_val is not None else ""
            table_lines.append(
                f"{label:<45}{baseline_fmt:>18}{test_fmt:>18}{diff_fmt:>18}{diff_pct_fmt:>12}"
            )

        table_lines.append("")
        diag_lines = []
        diag_lines.append("Diagnostic Totals (from aggregated revenue/purchases):")
        diag_lines.append(
            f"  • Test Period Items Purchased: {format_metric_value('itemsPurchased', total_test_items)}"
        )
        diag_lines.append(
            f"  • Test Period Item Revenue: {format_metric_value('itemRevenue', total_test_revenue)}"
        )
        diag_lines.append(
            f"  • Baseline Items Purchased: {format_metric_value('itemsPurchased', total_baseline_items)}"
        )
        diag_lines.append(
            f"  • Baseline Item Revenue: {format_metric_value('itemRevenue', total_baseline_revenue)}"
        )
        table_lines.extend(diag_lines)
        table_lines.append("")

        if additional_metrics_notes:
            table_lines.append("")
            table_lines.append("Notes:")
            for note in additional_metrics_notes:
                table_lines.append(f"  • {note}")
            table_lines.append("")

        additional_metrics_section = "\n".join(table_lines)

        def format_insight_component(metric_key, label):
            data = additional_metrics_summary.get(metric_key)
            if not data:
                return None
            diff_pct_val = data.get("diff_pct")
            if diff_pct_val is not None:
                return f"{label} {diff_pct_val:+.2f}%"
            diff_val = data.get("diff")
            if diff_val is None:
                return None
            return f"{label} {format_metric_value(metric_key, diff_val, include_sign=True)}"

        insight_parts = []
        for metric_key, label in [
            ("advertiserAdClicks", "clicks"),
            ("sessionKeyEventRate:purchase", "conversion rate"),
            ("returnOnAdSpend", "ROAS"),
        ]:
            component = format_insight_component(metric_key, label)
            if component:
                insight_parts.append(component)

        if insight_parts:
            shopping_insight_line = (
                "5. Shopping acquisition metrics: "
                + ", ".join(insight_parts)
                + " compared to baseline."
            )
        else:
            shopping_insight_line = (
                "5. Shopping acquisition metrics: Not enough data to evaluate."
            )


        # Calculate metrics
        control_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Control']['revenue'].values[0]
        control_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Control']['purchases'].values[0]
        
        control_test_revenue = test_summary[test_summary['group'] == 'Control']['revenue'].values[0]
        control_test_purchases = test_summary[test_summary['group'] == 'Control']['purchases'].values[0]
        
        test_baseline_revenue = baseline_summary[baseline_summary['group'] == 'Test']['revenue'].values[0]
        test_baseline_purchases = baseline_summary[baseline_summary['group'] == 'Test']['purchases'].values[0]
        
        test_test_revenue = test_summary[test_summary['group'] == 'Test']['revenue'].values[0]
        test_test_purchases = test_summary[test_summary['group'] == 'Test']['purchases'].values[0]
        
        control_revenue_lift = ((control_test_revenue - control_baseline_revenue) / control_baseline_revenue * 100) if control_baseline_revenue > 0 else 0
        control_purchase_lift = ((control_test_purchases - control_baseline_purchases) / control_baseline_purchases * 100) if control_baseline_purchases > 0 else 0
        
        test_revenue_lift = ((test_test_revenue - test_baseline_revenue) / test_baseline_revenue * 100) if test_baseline_revenue > 0 else 0
        test_purchase_lift = ((test_test_purchases - test_baseline_purchases) / test_baseline_purchases * 100) if test_baseline_purchases > 0 else 0
        
        # Calculate margin of error (approximation using daily totals)
        test_days = max((test_end - test_start).days, 1)
        control_revenue_ci = control_test_revenue / np.sqrt(test_days) * 1.96
        control_purchase_ci = control_test_purchases / np.sqrt(test_days) * 1.96
        test_revenue_ci = test_test_revenue / np.sqrt(test_days) * 1.96
        test_purchase_ci = test_test_purchases / np.sqrt(test_days) * 1.96

        seasonality_applied = False
        seasonality_text = ""
        adjustment_info = None

        if seasonality:
            try:
                combined_daily = pd.concat([baseline_daily, test_daily], ignore_index=True)
                aggregated_daily = combined_daily.groupby('date', as_index=False)[['purchases']].sum()

                metric_col = 'purchases' if 'purchases' in aggregated_daily.columns else None
                if metric_col:
                    seasonality_factors = seasonality.detect_seasonality(
                        df=aggregated_daily,
                        date_col='date',
                        metric_col=metric_col
                    )

                    baseline_adjusted, test_adjusted, adjustment_info = seasonality.adjust_for_seasonality(
                        baseline_data=baseline_df,
                        test_data=test_df,
                        seasonality_factors=seasonality_factors
                    )

                    seasonality_applied = True
            except Exception as exc:  # noqa: BLE001
                print(f"    ⚠️  Seasonality analysis failed: {exc}")
                seasonality_applied = False
                adjustment_info = None

        if seasonality_applied and adjustment_info:
            seasonality_text = (
                f"  • Baseline Period Seasonality Index: {adjustment_info['baseline_index']:.2f}x (vs average)\n"
                f"  • Test Period Seasonality Index: {adjustment_info['test_index']:.2f}x (vs average)\n"
                f"  • Index Difference: {adjustment_info['difference']:.2f}x"
            )
            if adjustment_info.get('adjustment_applied'):
                seasonality_text += (
                    "\n  → Adjusted metrics to account for seasonal differences between periods."
                )
        else:
            seasonality_text = ""

        # Frequentist significance (Welch t-test on daily totals)
        revenue_t_stat = revenue_p_value = None
        purchase_t_stat = purchase_p_value = None

        test_revenue_pivot = test_daily.pivot(index='date', columns='group', values='revenue').fillna(0)
        control_revenue_series = None
        test_revenue_series = None
        if 'Control' in test_revenue_pivot.columns and 'Test' in test_revenue_pivot.columns:
            control_revenue_series = test_revenue_pivot['Control'].astype(float)
            test_revenue_series = test_revenue_pivot['Test'].astype(float)
            if len(control_revenue_series.dropna()) >= 2 and len(test_revenue_series.dropna()) >= 2:
                revenue_t_stat, revenue_p_value = stats.ttest_ind(
                    test_revenue_series.dropna(),
                    control_revenue_series.dropna(),
                    equal_var=False,
                    nan_policy='omit'
                )

        test_purchase_pivot = test_daily.pivot(index='date', columns='group', values='purchases').fillna(0)
        control_purchase_series = None
        test_purchase_series = None
        if 'Control' in test_purchase_pivot.columns and 'Test' in test_purchase_pivot.columns:
            control_purchase_series = test_purchase_pivot['Control'].astype(float)
            test_purchase_series = test_purchase_pivot['Test'].astype(float)
            if len(control_purchase_series.dropna()) >= 2 and len(test_purchase_series.dropna()) >= 2:
                purchase_t_stat, purchase_p_value = stats.ttest_ind(
                    test_purchase_series.dropna(),
                    control_purchase_series.dropna(),
                    equal_var=False,
                    nan_policy='omit'
                )

        if revenue_p_value is not None and not np.isnan(revenue_p_value):
            print(f"    • Revenue Welch t-test: t={revenue_t_stat:.2f}, p={revenue_p_value:.4f}")
        if purchase_p_value is not None and not np.isnan(purchase_p_value):
            print(f"    • Purchases Welch t-test: t={purchase_t_stat:.2f}, p={purchase_p_value:.4f}")

        # Campaign-level aggregation from GA4
        print("  [PART 2A] Summarizing campaign activity...")
        campaign_fields = ['sessionCampaignName', 'sessionCampaignId', 'sessionSource', 'sessionMedium']
        campaign_request = RunReportRequest(
            property=f"properties/{ga4id}",
            dimensions=[Dimension(name=field) for field in campaign_fields],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased"),
                Metric(name="sessions"),
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
            )],
            limit=5000,
        )

        try:
            campaign_response = client.run_report(campaign_request)
            campaign_rows = []
            for row in campaign_response.rows:
                campaign_rows.append({
                    "campaign": row.dimension_values[0].value or "(not set)",
                    "campaign_id": row.dimension_values[1].value or "",
                    "source": row.dimension_values[2].value or "",
                    "medium": row.dimension_values[3].value or "",
                    "revenue": float(row.metric_values[0].value or 0.0),
                    "purchases": float(row.metric_values[1].value or 0.0),
                    "sessions": float(row.metric_values[2].value or 0.0),
                })
            campaign_df = pd.DataFrame(campaign_rows)
        except Exception as exc:  # noqa: BLE001
            print(f"    ⚠️ Unable to fetch campaigns: {exc}")
            campaign_df = pd.DataFrame(columns=['campaign', 'campaign_id', 'source', 'medium', 'revenue', 'purchases', 'sessions'])

        top_campaigns = campaign_df.sort_values('revenue', ascending=False).head(10)

        # Frequentist + Bayesian summary remains unchanged

        def format_significance_line(statistic, p_value, label):
            if statistic is None or p_value is None or np.isnan(statistic) or np.isnan(p_value):
                return f"  • {label}: Not enough data for statistical test."
            direction = "Test > Control" if statistic > 0 else "Test < Control"
            significance_flag = "SIGNIFICANT" if p_value < 0.05 else "not significant"
            return (
                f"  • {label}: t = {statistic:.2f}, p = {p_value:.4f} "
                f"({significance_flag} at α=0.05, {direction})"
            )

        significance_lines = [
            format_significance_line(revenue_t_stat, revenue_p_value, "Revenue Welch t-test"),
            format_significance_line(purchase_t_stat, purchase_p_value, "Purchases Welch t-test")
        ]
        significance_section = "\n".join(significance_lines)

        revenue_significant = revenue_p_value is not None and not np.isnan(revenue_p_value) and revenue_p_value < 0.05
        purchases_significant = purchase_p_value is not None and not np.isnan(purchase_p_value) and purchase_p_value < 0.05

        revenue_bayes_prob = revenue_bayes_ci_lower = revenue_bayes_ci_upper = None
        revenue_bayes_significant = False
        revenue_bayes_direction = None
        purchases_bayes_prob = purchases_bayes_ci_lower = purchases_bayes_ci_upper = None
        purchases_bayes_significant = False
        purchases_bayes_direction = None

        def compute_bayesian_summary(control_series, test_series):
            control_vals = control_series.dropna().astype(float)
            test_vals = test_series.dropna().astype(float)
            if len(control_vals) < 2 or len(test_vals) < 2:
                return None

            diff_mean = test_vals.mean() - control_vals.mean()
            pooled_var = (
                test_vals.var(ddof=1) / len(test_vals)
                + control_vals.var(ddof=1) / len(control_vals)
            )
            if pooled_var <= 0 or np.isnan(pooled_var):
                return None

            diff_std = np.sqrt(pooled_var)
            if diff_std == 0 or np.isnan(diff_std):
                return None

            prob = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
            ci_low, ci_high = stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
            significant = ci_low > 0 or ci_high < 0
            direction = "Test > Control" if diff_mean >= 0 else "Test < Control"
            total_days = min(len(control_vals), len(test_vals))
            total_low = ci_low * total_days
            total_high = ci_high * total_days

            return {
                "prob": prob,
                "ci_low": total_low,
                "ci_high": total_high,
                "significant": significant,
                "direction": direction,
            }

        revenue_bayes_result = None
        if control_revenue_series is not None and test_revenue_series is not None:
            revenue_bayes_result = compute_bayesian_summary(
                control_revenue_series, test_revenue_series
            )

        if revenue_bayes_result:
            revenue_bayes_prob = revenue_bayes_result["prob"]
            revenue_bayes_ci_lower = revenue_bayes_result["ci_low"]
            revenue_bayes_ci_upper = revenue_bayes_result["ci_high"]
            revenue_bayes_significant = revenue_bayes_result["significant"]
            revenue_bayes_direction = revenue_bayes_result["direction"]

        purchases_bayes_result = None
        if control_purchase_series is not None and test_purchase_series is not None:
            purchases_bayes_result = compute_bayesian_summary(
                control_purchase_series, test_purchase_series
            )

        if purchases_bayes_result:
            purchases_bayes_prob = purchases_bayes_result["prob"]
            purchases_bayes_ci_lower = purchases_bayes_result["ci_low"]
            purchases_bayes_ci_upper = purchases_bayes_result["ci_high"]
            purchases_bayes_significant = purchases_bayes_result["significant"]
            purchases_bayes_direction = purchases_bayes_result["direction"]

        def format_bayesian_line(prob, lower, upper, significant, direction, label, formatter):
            if prob is None or lower is None or upper is None:
                return f"  • {label}: Not enough data for Bayesian estimate."
            significant_text = "SIGNIFICANT" if significant else "not significant"
            direction_text = direction or "N/A"
            return (
                f"  • {label}: P(Test > Control) = {prob:.3f}, "
                f"95% credible interval (Test - Control) = [{formatter(lower)}, {formatter(upper)}] "
                f"({significant_text}, {direction_text})"
            )

        bayesian_lines = [
            format_bayesian_line(
                revenue_bayes_prob,
                revenue_bayes_ci_lower,
                revenue_bayes_ci_upper,
                revenue_bayes_significant,
                revenue_bayes_direction,
                "Revenue",
                lambda v: f"${v:,.2f}"
            ),
            format_bayesian_line(
                purchases_bayes_prob,
                purchases_bayes_ci_lower,
                purchases_bayes_ci_upper,
                purchases_bayes_significant,
                purchases_bayes_direction,
                "Purchases",
                lambda v: f"{v:,.2f}"
            )
        ]
        bayesian_section = "\n".join(bayesian_lines)

        campaign_section = "\n".join([
            "Top GA4 Campaigns (by Revenue)",
            "================================",
        ] + [
            f"  • {row['campaign'][:60]:60} | Revenue ${row['revenue']:,.0f} | Purchases {row['purchases']:,.0f} | Sessions {row['sessions']:,.0f}"
            for _, row in top_campaigns.iterrows()
        ])

        if excluded_products_list:
            exclusion_lines = [
                "DATA FILTERING APPLIED:",
                f"  The following {entity_plural} were excluded from the split due to manual rules or automatic outlier detection:",
            ]
            exclusion_lines.extend(f"  • {product}" for product in excluded_products_list)
            exclusion_lines.append(
                f"  Removed impact: ${excluded_revenue_total:,.0f} revenue | {excluded_purchases_total:,.0f} purchases"
            )
            exclusion_lines.append("")
            exclusion_text = "\n".join(exclusion_lines)
        else:
            exclusion_text = ""

        report_content = f"""================================================================================
{client_name.upper()} UNIFIED {split_kind.upper()} SPLIT & MONITORING REPORT
================================================================================

EXECUTIVE SUMMARY
================================================================================

This unified report documents the {split_kind.lower()} A/B test split generation and 
performance monitoring for {client_name} using GA4 data{(' with enriched details' if report_suffix == '_product_detail_pilot' else '')}.{(' Outlier filtering applied.' if excluded_products_list else '')}

{exclusion_text}PART 1: SPLIT GENERATION
========================

TEST CONFIGURATION
  • Test Start Date: {start_date.strftime('%B %d, %Y')}
  • Analysis End Date: {end_date.strftime('%B %d, %Y')}
  • Duration: 6 months
  • Splitting Dimension: {split_dimension_label}
  • Splitting Method: RMSE Optimization Algorithm

DATA OVERVIEW
  • Total {entities_title}: {len(products)}
  • Total Revenue Analyzed: ${total_revenue_all:,.0f}
  • Total Purchases Analyzed: {total_purch_all:,.0f}

SPLIT RESULTS
  • Control Group: {len(control)} {entity_plural}
    - Revenue: ${control_revenue_total:,.0f} ({control_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {control_purch_total:,.0f} ({control_purch_total/total_purch_all*100:.1f}% of total)

  • Test Group 1: {len(test)} {entity_plural}
    - Revenue: ${test_revenue_total:,.0f} ({test_revenue_total/total_revenue_all*100:.1f}% of total)
    - Purchases: {test_purch_total:,.0f} ({test_purch_total/total_purch_all*100:.1f}% of total)

BALANCE QUALITY ASSESSMENT
  • Balance Score: {balance_score:.2f}%
  • Revenue Difference: {revenue_diff:.2f}%
  • Purchases Difference: {purch_diff:.2f}%

PART 2: MONITORING ANALYSIS
===========================

TEST CONFIGURATION
  • Baseline Period: {baseline_start.strftime('%B %d, %Y')} to {baseline_end.strftime('%B %d, %Y')} ({(baseline_end - baseline_start).days} days)
  • Test Period: {test_start.strftime('%B %d, %Y')} to {test_end.strftime('%B %d, %Y')} ({(test_end - test_start).days} days)

BASELINE PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_baseline_revenue:,.0f}
  • Total Purchases: {control_baseline_purchases:,.0f}

Test Group:
  • Total Revenue: ${test_baseline_revenue:,.0f}
  • Total Purchases: {test_baseline_purchases:,.0f}

TEST PERIOD RESULTS
Control Group:
  • Total Revenue: ${control_test_revenue:,.0f}
  • Change from Baseline: {control_revenue_lift:+.2f}%
  • Total Purchases: {control_test_purchases:,.0f}
  • Change from Baseline: {control_purchase_lift:+.2f}%

Test Group:
  • Total Revenue: ${test_test_revenue:,.0f}
  • Change from Baseline: {test_revenue_lift:+.2f}%
  • Total Purchases: {test_test_purchases:,.0f}
  • Change from Baseline: {test_purchase_lift:+.2f}%

STATISTICAL SIGNIFICANCE (TEST PERIOD)
======================================
{significance_section}

BAYESIAN SUMMARY (TEST PERIOD)
==============================
{bayesian_section}

{campaign_section}

{additional_metrics_section}

MARGIN OF ERROR (95% Confidence Interval)
Control Group:
  • Revenue MOE: ±${control_revenue_ci:,.0f}
  • Purchases MOE: ±{control_purchase_ci:,.0f}

Test Group:
  • Revenue MOE: ±${test_revenue_ci:,.0f}
  • Purchases MOE: ±{test_purchase_ci:,.0f}

SEASONALITY ANALYSIS
{('Seasonality adjustment applied to normalize baseline and test periods for fair comparison.' if seasonality_applied else 'Seasonality analysis: Not available or not needed.')}
{seasonality_text}

KEY INSIGHTS
============

1. Split Quality: Achieved {balance_score:.2f}% balance score with {revenue_diff:.2f}% revenue difference and {purch_diff:.2f}% purchase difference.

2. Control Group Trend: The control group showed {control_revenue_lift:+.2f}% revenue change and {control_purchase_lift:+.2f}% purchase change during the test period compared to baseline.

3. Test Group Performance: The test group showed {test_revenue_lift:+.2f}% revenue change and {test_purchase_lift:+.2f}% purchase change during the test period compared to baseline.

4. Relative Performance: The test group performed {test_revenue_lift - control_revenue_lift:+.2f}% relatively for revenue and {test_purchase_lift - control_purchase_lift:+.2f}% relatively for purchases compared to control.

{shopping_insight_line}

RECOMMENDATIONS
===============

1. The {split_kind.lower()} split is {'EXCELLENT' if balance_score >= 95 else 'GOOD' if balance_score >= 90 else 'ACCEPTABLE'} quality and ready for testing.
2. Monitor the test for at least 4-8 weeks to ensure statistical significance.
3. Review visualizations to assess performance trajectories.
4. Cross-validate with Google Ads data for consistency.
5. Consider external factors that may influence results (seasonality, promotions, etc.).

================================================================================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Split Dimension: {split_dimension_label} ({split_description})
================================================================================
"""
        
        report_path = os.path.join(reports_dir, f"{client_slug}_UNIFIED_REPORT_{timestamp}.txt")
        with open(report_path, 'w') as f:
            f.write(report_content)
        
        print(f"    ✓ Report saved")
        print(f"\n✓ {client_name} COMPLETED successfully!")
        print(f"  Balance Score: {balance_score:.2f}%")
        elapsed_seconds = (datetime.now() - client_start_time).total_seconds()
        print(f"  Time taken: {elapsed_seconds:.1f}s\n")

        # Optional Slack notification
        try:
            slack_destination = None
            if isinstance(client_info, dict):
                slack_destination = client_info.get("slack_channel") or None
            if send_slack_update:
                headline = f"*{client_name} | Product Feed Title Test*"
                summary_lines = [
                    f"Balance Score {balance_score:.2f}% (ΔRev {revenue_diff:.2f}%, ΔPurch {purch_diff:.2f}%)",
                    f"Revenue Lift: Control {control_revenue_lift:+.2f}% · Test {test_revenue_lift:+.2f}% "
                    f"(Δ {test_revenue_lift - control_revenue_lift:+.2f}%)",
                    f"Purchases Lift: Control {control_purchase_lift:+.2f}% · Test {test_purchase_lift:+.2f}% "
                    f"(Δ {test_purchase_lift - control_purchase_lift:+.2f}%)",
                ]

                if excluded_products_list:
                    summary_lines.append(
                        f"Outliers removed: {len(excluded_products_list)} "
                        f"(−${excluded_revenue_total:,.0f} revenue, −{excluded_purchases_total:,.0f} {entity_plural})"
                    )

                if revenue_p_value is not None and not np.isnan(revenue_p_value):
                    rev_direction = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
                    rev_status = "SIGNIFICANT" if revenue_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Revenue t-test: p={revenue_p_value:.4f} ({rev_status}, {rev_direction})"
                    )
                if purchase_p_value is not None and not np.isnan(purchase_p_value):
                    pur_direction = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
                    pur_status = "SIGNIFICANT" if purchase_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Purchases t-test: p={purchase_p_value:.4f} ({pur_status}, {pur_direction})"
                    )

                revenue_bayes_prob_val = locals().get("revenue_bayes_prob")
                revenue_bayes_sig_val = locals().get("revenue_bayes_significant")
                revenue_bayes_dir_val = locals().get("revenue_bayes_direction")
                revenue_bayes_ci_lower_val = locals().get("revenue_bayes_ci_lower")
                revenue_bayes_ci_upper_val = locals().get("revenue_bayes_ci_upper")

                if revenue_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if revenue_bayes_sig_val else "ns"
                    bayes_direction = revenue_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (revenue_bayes_ci_lower_val, revenue_bayes_ci_upper_val):
                        ci_text = (
                            f" [${revenue_bayes_ci_lower_val:,.2f}, ${revenue_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Revenue Bayesian: P(Test>Control)={revenue_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                purchases_bayes_prob_val = locals().get("purchases_bayes_prob")
                purchases_bayes_sig_val = locals().get("purchases_bayes_significant")
                purchases_bayes_dir_val = locals().get("purchases_bayes_direction")
                purchases_bayes_ci_lower_val = locals().get("purchases_bayes_ci_lower")
                purchases_bayes_ci_upper_val = locals().get("purchases_bayes_ci_upper")

                if purchases_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if purchases_bayes_sig_val else "ns"
                    bayes_direction = purchases_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (purchases_bayes_ci_lower_val, purchases_bayes_ci_upper_val):
                        ci_text = (
                            f" [{purchases_bayes_ci_lower_val:,.2f}, {purchases_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Purchases Bayesian: P(Test>Control)={purchases_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                highlight_metrics = ("purchaseRevenue", "itemsPurchased", "itemRevenue")
                for metric_name in highlight_metrics:
                    metric_data = additional_metrics_summary.get(metric_name)
                    if not metric_data:
                        continue
                    label = ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name)
                    baseline_fmt = format_additional_metric(metric_name, metric_data["baseline"])
                    test_fmt = format_additional_metric(metric_name, metric_data["test"])
                    if metric_data["diff_pct"] is not None:
                        delta_fmt = f"{metric_data['diff_pct']:+.1f}%"
                    else:
                        delta_fmt = format_additional_metric(metric_name, metric_data["diff"])
                    summary_lines.append(f"{label}: {baseline_fmt} → {test_fmt} ({delta_fmt})")

                plot_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                generated_plots = []

                metrics_to_plot = [
                    "advertiserAdImpressions",
                    "advertiserAdClicks",
                    "advertiserAdCost",
                    "sessionKeyEventRate:purchase",
                    "purchaseRevenue",
                    "returnOnAdSpend",
                    "itemsPurchased",
                    "itemRevenue",
                ]

                def _plot_value(metric_name, value):
                    if value is None:
                        return 0.0
                    fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name)
                    if fmt_type == "percent":
                        return value * 100
                    return value

                def _y_label(metric_name):
                    fmt_type = ADDITIONAL_METRIC_FORMATTERS.get(metric_name)
                    if fmt_type == "currency":
                        return "Value ($)"
                    if fmt_type == "percent":
                        return "Percent (%)"
                    if fmt_type == "ratio":
                        return "Ratio (x)"
                    return "Value"

                summary_fig, summary_axes = plt.subplots(4, 2, figsize=(18, 16))
                for idx, metric_name in enumerate(metrics_to_plot):
                    ax = summary_axes[idx // 2][idx % 2]
                    baseline_val = (baseline_additional_metrics or {}).get(metric_name, 0.0)
                    test_val = (test_additional_metrics or {}).get(metric_name, 0.0)
                    plot_baseline = _plot_value(metric_name, baseline_val)
                    plot_test = _plot_value(metric_name, test_val)

                    if plot_baseline == 0 and plot_test == 0:
                        ax.text(0.5, 0.5, 'No data available', ha='center', va='center')
                        ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name))
                        ax.axis('off')
                        continue

                    bars = ax.bar(
                        ['Baseline', 'Test'],
                        [plot_baseline, plot_test],
                        color=['#1f77b4', '#ff7f0e'],
                        alpha=0.8
                    )
                    ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name), fontsize=12, fontweight='bold')
                    ax.set_ylabel(_y_label(metric_name))
                    ax.grid(True, axis='y', alpha=0.2)
                    for bar, val, raw_val in zip(bars, [plot_baseline, plot_test], [baseline_val, test_val]):
                        height = bar.get_height()
                        label = format_additional_metric(metric_name, raw_val)
                        ax.text(bar.get_x() + bar.get_width() / 2, height, label, ha='center', va='bottom', fontsize=9)

                summary_fig.tight_layout()
                summary_plot_path = Path(plots_dir) / f"{client_slug}_METRIC_SUMMARY_{plot_timestamp}.png"
                summary_fig.savefig(summary_plot_path, dpi=200, bbox_inches='tight')
                plt.close(summary_fig)
                generated_plots.append(summary_plot_path)

                timeseries_fig, timeseries_axes = plt.subplots(4, 2, figsize=(18, 16))
                for idx, metric_name in enumerate(metrics_to_plot):
                    ax = timeseries_axes[idx // 2][idx % 2]
                    baseline_series = (baseline_additional_daily or {}).get(metric_name)
                    test_series = (test_additional_daily or {}).get(metric_name)

                    plotted_any = False
                    if baseline_series and baseline_series.get("dates"):
                        baseline_dates = pd.to_datetime(baseline_series["dates"])
                        baseline_values = [_plot_value(metric_name, v) for v in baseline_series["values"]]
                        ax.plot(baseline_dates, baseline_values, label='Baseline', color='#1f77b4')
                        plotted_any = True
                    if test_series and test_series.get("dates"):
                        test_dates = pd.to_datetime(test_series["dates"])
                        test_values = [_plot_value(metric_name, v) for v in test_series["values"]]
                        ax.plot(test_dates, test_values, label='Test', color='#ff7f0e')
                        plotted_any = True

                    ax.set_title(ADDITIONAL_METRIC_LABELS.get(metric_name, metric_name), fontsize=12, fontweight='bold')
                    ax.set_ylabel(_y_label(metric_name))
                    ax.set_xlabel('Date')
                    ax.grid(True, alpha=0.3)
                    ax.tick_params(axis='x', rotation=45)
                    if plotted_any:
                        ax.legend()
                    else:
                        ax.text(0.5, 0.5, 'No data available', ha='center', va='center')

                timeseries_fig.tight_layout()
                timeseries_plot_path = Path(plots_dir) / f"{client_slug}_METRIC_TIMESERIES_{plot_timestamp}.png"
                timeseries_fig.savefig(timeseries_plot_path, dpi=200, bbox_inches='tight')
                plt.close(timeseries_fig)
                generated_plots.append(timeseries_plot_path)

                if generated_plots:
                    print(f"    ✓ Saved {len(generated_plots)} plot(s) to {plots_dir}")
                else:
                    print("    ⚠️ No plots generated (insufficient data)")

                plot_candidates = sorted(
                    Path(plots_dir).glob("*.png"), key=os.path.getmtime, reverse=True
                )

                attachments = []
                attachments.extend(plot_candidates[:2])
                attachments.append(Path(report_path))
                attachments = [path for path in attachments if path and path.exists()]

                send_slack_update(
                    header=headline,
                    details=summary_lines,
                    channel=slack_destination,
                    file_paths=attachments,
                )
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Slack notification failed: {exc}")
        
        return True
        
    except Exception as e:
        print(f"\n✗ ERROR processing {client_name}: {str(e)}\n")
        return False

##############################################################################
# MAIN EXECUTION
##############################################################################

if __name__ == "__main__":
    overall_start = datetime.now()
    geo_clients = [_build_geo_client_info(info) for info in CLIENTS]

    print("\n" + "=" * 80)
    print("STATE-BASED BATCH PROCESSING: ALL GA4 CLIENTS")
    print("=" * 80)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(geo_clients)}\n")

    print("Authenticating with GA4 API...")
    client = ga4_authenticate()
    print("✓ Authentication successful\n")

    successful = 0
    failed = 0

    for idx, client_info in enumerate(geo_clients, 1):
        if process_client(client_info, idx, len(geo_clients), client, report_suffix=GEO_REPORT_SUFFIX):
            successful += 1
        else:
            failed += 1

    overall_end = datetime.now()
    elapsed_time = (overall_end - overall_start).total_seconds()

    print("\n" + "=" * 80)
    print("STATE-BASED BATCH PROCESSING COMPLETE")
    print("=" * 80)
    print(f"Total time: {elapsed_time:.1f} seconds ({elapsed_time/60:.1f} minutes)")
    print(f"Successful: {successful}/{len(geo_clients)}")
    print(f"Failed: {failed}/{len(geo_clients)}")
    success_rate = (successful / len(geo_clients) * 100) if geo_clients else 0
    print(f"Success rate: {success_rate:.1f}%")

    try:
        from CREATE_CLIENT_SUMMARIES import generate_client_summaries

        print("\nRegenerating client summaries...")
        summary_result = generate_client_summaries(verbose=False)
        print(f"✓ Client summaries refreshed in: {summary_result.get('summaries_dir')}")
        if summary_result.get("csv_path"):
            print(f"  Summary CSV: {summary_result['csv_path']}")
        if summary_result.get("table_image_path"):
            print(f"  Table image: {summary_result['table_image_path']}")
    except Exception as exc:  # noqa: BLE001
        print(f"⚠️  Unable to refresh client summaries automatically: {exc}")

    print("\nAll geo reports saved in: C:\\Users\\User\\Documents\\GeoStatbidPython\\")
    print("Each client has its own folder: [CLIENTNAME]_geo_report/\n")

