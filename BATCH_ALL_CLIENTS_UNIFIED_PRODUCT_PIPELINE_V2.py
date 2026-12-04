##############################################################################
# UNIFIED PRODUCT-BASED CATALOG PIPELINE - ALL CLIENTS
# Batch version that mirrors ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py
# exactly, but loops through all clients
##############################################################################

import pandas as pd
import numpy as np
from datetime import datetime, timedelta, date
from dateutil.relativedelta import relativedelta
import os
from pathlib import Path
import matplotlib.pyplot as plt
from scipy import stats
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
import pickle
import glob
import json
import urllib.request
import urllib.parse
import yaml
from collections import defaultdict
from google.api_core import exceptions as api_exceptions

# Try to import optional utilities
try:
    import seasonality_utils as seasonality
except ImportError:
    seasonality = None

try:
    from slack_utils import send_slack_update
except ImportError:
    send_slack_update = None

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
AUTO_FILTER_OUTLIERS = True  # Enable outlier filtering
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

##############################################################################
# CLIENT LISTS
##############################################################################

# Google Ads Account IDs
GOOGLE_ADS_CLIENTS = [
    {"name": "123Inkjets.com", "google_account_id": "2601934797"},
    {"name": "Adventure Wagon", "google_account_id": "8049072258"},
    {"name": "BaseballMonkey", "google_account_id": "8050129282"},
    {"name": "Burts Powersports", "google_account_id": "8178348435"},
    {"name": "Chantelle US", "google_account_id": "7815676732"},
    {"name": "Daniel House Club", "google_account_id": "8879181709"},
    {"name": "Dungarees", "google_account_id": "7768735979"},
    {"name": "GoalieMonkey", "google_account_id": "6278923025"},
    {"name": "Grovemade", "google_account_id": "7628371067"},
    {"name": "HockeyMonkey", "google_account_id": "8349021709"},
    {"name": "HockeyMonkey CA", "google_account_id": "7378211911"},
    {"name": "LacrosseMonkey", "google_account_id": "8730313021"},
    {"name": "LocalMonkey", "google_account_id": "1038901390"},
    {"name": "MojoMotoSport", "google_account_id": "4627964051"},
    {"name": "orchardvalleysupply.com", "google_account_id": "4656339546"},
    {"name": "People's Choice Beef Jerky", "google_account_id": "9100328406"},
    {"name": "QuickShipToner.com", "google_account_id": "8793810935"},
    {"name": "Revo", "google_account_id": "4680780528"},
    {"name": "RoyalSwimmingPools.com", "google_account_id": "9744442392"},
    {"name": "ScaffoldMart", "google_account_id": "3672071092"},
    {"name": "Skid Steer Solutions", "google_account_id": "5299282160"},
    {"name": "TackleDirect", "google_account_id": "2535347594"},
    {"name": "Taylor Toolworks", "google_account_id": "1908446271"},
    {"name": "Simply Seattle", "google_account_id": "2230355745"},
    {"name": "Weaver Leather Supply", "google_account_id": "4247630085"},
    {"name": "Weaver Livestock", "google_account_id": "4247630085"},
    {"name": "Weaver Equine", "google_account_id": "4247630085"},
    {"name": "Outdoor Research", "google_account_id": "3071397038"},
    {"name": "Microscope.com", "google_account_id": "1317845210"}
]

# GA4 Property IDs
GA4_CLIENTS = [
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

# Merge client lists
CLIENTS = {}
for client in GOOGLE_ADS_CLIENTS:
    name = client["name"]
    if name not in CLIENTS:
        CLIENTS[name] = {"name": name}
    CLIENTS[name]["google_account_id"] = client["google_account_id"]

for client in GA4_CLIENTS:
    name = client["name"]
    if name not in CLIENTS:
        CLIENTS[name] = {"name": name}
    CLIENTS[name]["ga4"] = client["ga4"]

# Convert to list (only clients with at least GA4 ID)
CLIENTS_LIST = [v for v in CLIENTS.values() if "ga4" in v]

##############################################################################
# FUNCTIONS (exact copy from unified script)
##############################################################################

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

def fetch_additional_metrics(client, ga4id, start_date, end_date, by_date=False):
    """Fetch additional acquisition and conversion metrics for a date range."""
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

    if by_date:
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
        return result, None
    else:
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

def ga4_authenticate():
    """Authenticate with GA4 API - uses same cached token as R scripts"""
    SCOPES = ['https://www.googleapis.com/auth/analytics.readonly']
    creds = None
    
    # Use .secrets folder (same as R script)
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

def fetch_google_ads_data_custom_api(start_date, end_date, customer_id, output_dir):
    """Fetch campaign performance data using custom REST API"""
    # Load credentials from credentials.json
    creds_path = os.path.join(output_dir, "credentials.json")
    if not os.path.exists(creds_path):
        return None
    
    with open(creds_path, 'r') as f:
        creds = json.load(f)
    
    # Extract client_id and client_secret from credentials.json
    client_id = creds['installed']['client_id']
    client_secret = creds['installed']['client_secret']
    
    # Load refresh token from yaml
    yaml_path = os.path.join(output_dir, "google-ads.yaml")
    if not os.path.exists(yaml_path):
        return None
    
    with open(yaml_path, 'r') as f:
        config = yaml.safe_load(f)
    
    refresh_token = config.get('refresh_token', '')
    developer_token = config.get('developer_token', '')
    mcc_id = config.get('login_customer_id', '')
    
    if not refresh_token or 'NEED_TO_RUN' in refresh_token:
        return None
    
    # Step 1: Get access token using refresh token
    token_url = "https://accounts.google.com/o/oauth2/token"
    token_data = urllib.parse.urlencode({
        'refresh_token': refresh_token,
        'client_id': client_id,
        'client_secret': client_secret,
        'grant_type': 'refresh_token'
    })
    
    try:
        req = urllib.request.Request(token_url, data=token_data.encode(), method='POST')
        response = urllib.request.urlopen(req)
        token_info = json.loads(response.read())
        access_token = token_info['access_token']
    except Exception as e:
        print(f"  ✗ Token error: {e}")
        return None
    
    # Step 2: Make GAQL query
    api_version = "v19"
    aid = customer_id.replace("-", "")
    mcc_id_clean = mcc_id.replace("-", "") if "-" in mcc_id else mcc_id
    
    query = f"""
        SELECT 
            campaign.name,
            segments.date,
            metrics.clicks,
            metrics.impressions,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value
        FROM shopping_performance_view
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY segments.date
    """
    
    url = f"https://googleads.googleapis.com/{api_version}/customers/{aid}/googleAds:search"
    data = json.dumps({"query": query})
    
    request = urllib.request.Request(url, data=data.encode(), method='POST')
    request.add_header('Content-Type', 'application/json')
    request.add_header('Authorization', f"Bearer {access_token}")
    request.add_header('developer-token', developer_token)
    request.add_header('login-customer-id', mcc_id_clean)
    
    try:
        response = urllib.request.urlopen(request)
        result_json = response.read()
        result = json.loads(result_json)
    except Exception as e:
        print(f"  ✗ Request error: {e}")
        return None
    
    # Parse results
    data_list = []
    
    if isinstance(result, list):
        for batch in result:
            if 'results' in batch:
                for row in batch['results']:
                    cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
                    data_list.append({
                        'date': row.get('segments', {}).get('date', ''),
                        'campaign': row.get('campaign', {}).get('name', ''),
                        'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                        'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                        'cost': cost_micros / 1_000_000,
                        'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                        'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
                    })
    elif isinstance(result, dict) and 'results' in result:
        for row in result['results']:
            cost_micros = float(row.get('metrics', {}).get('costMicros', 0) or 0)
            data_list.append({
                'date': row.get('segments', {}).get('date', ''),
                'campaign': row.get('campaign', {}).get('name', ''),
                'clicks': int(row.get('metrics', {}).get('clicks', 0) or 0),
                'impressions': int(row.get('metrics', {}).get('impressions', 0) or 0),
                'cost': cost_micros / 1_000_000,
                'conversions': float(row.get('metrics', {}).get('conversions', 0) or 0),
                'conversion_value': float(row.get('metrics', {}).get('conversionsValue', 0) or 0)
            })
    
    if len(data_list) == 0:
        return None
    
    return pd.DataFrame(data_list)

def generate_product_split(client, client_name, client_slug, ga4id, start_date, end_date, csvs_dir, product_lists_dir):
    """Generate product-based split using GA4 data"""
    print("\n" + "="*80)
    print("PART 1: GENERATING PRODUCT-BASED SPLIT")
    print("="*80 + "\n")
    
    print("STEP 1: Fetching GA4 product data...\n")
    fetch_start = datetime.now()
    
    request = RunReportRequest(
        property=f"properties/{ga4id}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="itemName")
        ],
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased")
        ],
        date_ranges=[DateRange(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )],
        limit=100000
    )
    
    response = client.run_report(request)
    
    data_rows = []
    for row in response.rows:
        data_rows.append({
            'date': row.dimension_values[0].value,
            'itemName': row.dimension_values[1].value,
            'itemRevenue': float(row.metric_values[0].value),
            'itemsPurchased': float(row.metric_values[1].value)
        })
    
    dat = pd.DataFrame(data_rows)
    dat['date'] = pd.to_datetime(dat['date'])
    dat['itemName'] = dat['itemName'].replace(['(not set)', '', None], 'Uncategorized')
    dat['itemName'] = dat['itemName'].fillna('Uncategorized')
    
    fetch_time = (datetime.now() - fetch_start).total_seconds()
    print(f"  ✓ Retrieved {len(dat):,} rows, {dat['itemName'].nunique():,} unique products in {fetch_time:.1f} seconds\n")
    
    # Aggregate by product
    print("STEP 2: Aggregating data by product...\n")
    dat0 = dat.copy()
    product_summary = dat0.groupby('itemName').agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    product_summary.columns = ['Product', 'Revenue', 'Purchases']
    product_summary = product_summary.sort_values('Revenue', ascending=False)
    
    # Filter products with revenue > 0
    products_to_test = product_summary[product_summary['Revenue'] > 0].copy()
    print(f"  ✓ Products to split: {len(products_to_test)}\n")
    
    # Apply outlier filtering
    excluded_products_list = []
    excluded_revenue_total = 0
    excluded_purchases_total = 0
    
    if AUTO_FILTER_OUTLIERS:
        total_revenue_before = products_to_test['Revenue'].sum()
        total_purchases_before = products_to_test['Purchases'].sum()
        auto_outliers = detect_auto_outliers(products_to_test, client_name)
        if auto_outliers:
            matched_auto = products_to_test[products_to_test['Product'].isin(auto_outliers)].copy()
            products_to_test = products_to_test[~products_to_test['Product'].isin(auto_outliers)].copy()
            excluded_revenue = matched_auto['Revenue'].sum()
            excluded_purchases = matched_auto['Purchases'].sum()
            excluded_products_list.extend(
                matched_auto.sort_values('Revenue', ascending=False)['Product'].tolist()
            )
            excluded_revenue_total += excluded_revenue
            excluded_purchases_total += excluded_purchases
            
            print(f"  ⚠️  Auto-detected {len(matched_auto)} outlier products:")
            for _, row in matched_auto.sort_values('Revenue', ascending=False).iterrows():
                revenue_share = (row['Revenue'] / total_revenue_before * 100) if total_revenue_before > 0 else 0
                purchases_share = (row['Purchases'] / total_purchases_before * 100) if total_purchases_before > 0 else 0
                print(f"     • {row['Product']} (Revenue Share: {revenue_share:.2f}%, Purchases Share: {purchases_share:.2f}%)")
            print(f"     Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases\n")
    
    print(f"  ✓ Products after outlier filtering: {len(products_to_test)}\n")
    
    # RMSE Optimization
    print("STEP 3: Running RMSE optimization (5,000 iterations)...\n")
    np.random.seed(123)
    
    ranked_products = products_to_test.sort_values('Revenue', ascending=False).reset_index(drop=True)
    
    # Pre-aggregate data by product and week
    dat0_with_week = dat0.copy()
    dat0_with_week['week'] = dat0_with_week['date'].dt.isocalendar().week
    dat0_weekly = dat0_with_week.groupby(['itemName', 'week']).agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    dat0_weekly.columns = ['itemName', 'week', 'Revenue', 'Purchases']
    
    product_to_idx = {prod: idx for idx, prod in enumerate(ranked_products['Product'])}
    
    def calc_product_rmse(assignment):
        datx = dat0_weekly.copy()
        datx['Test'] = datx['itemName'].map(lambda p: assignment[product_to_idx[p]] if p in product_to_idx else None)
        datx = datx[datx['Test'].notna()]
        
        weekly = datx.groupby(['week', 'Test']).agg({
            'Revenue': 'sum',
            'Purchases': 'sum'
        }).reset_index()
        
        control_weeks = weekly[weekly['Test'] == 'Control Group']
        test_weeks = weekly[weekly['Test'] == 'Test Group 1']
        
        if len(control_weeks) == 0 or len(test_weeks) == 0:
            return float('inf')
        
        merged = pd.merge(control_weeks, test_weeks, on='week', suffixes=('_Control', '_Test'))
        
        if len(merged) == 0:
            return float('inf')
        
        rev_diff = (merged['Revenue_Test'] - merged['Revenue_Control']) / merged['Revenue_Control']
        purch_diff = (merged['Purchases_Test'] - merged['Purchases_Control']) / merged['Purchases_Control']
        
        rmse = np.sqrt(np.mean(np.concatenate([rev_diff**2, purch_diff**2])))
        return rmse if np.isfinite(rmse) else float('inf')
    
    best_rmse = float('inf')
    best_assignment = None
    group_names = ['Control Group', 'Test Group 1']
    
    print("  Progress: ", end='', flush=True)
    for iter in range(5000):
        if (iter + 1) % 500 == 0:
            print(f"{(iter + 1)//50}%...", end='', flush=True)
        
        coinflip = np.random.permutation([0, 1])
        forward = [group_names[coinflip[0]], group_names[coinflip[1]]]
        backward = [group_names[coinflip[1]], group_names[coinflip[0]]]
        nt = (forward + backward) * (len(ranked_products) // 2 + 1)
        nt = nt[:len(ranked_products)]
        
        if iter == 0:
            assignment = nt
        else:
            assignment = np.random.permutation(nt).tolist()
        
        rmse = calc_product_rmse(assignment)
        
        if rmse < best_rmse:
            best_rmse = rmse
            best_assignment = assignment
    
    print(" Done!\n")
    
    # Assign best split
    ranked_products['Test'] = best_assignment
    
    # Calculate final balance
    datx = dat0.copy()
    datx['Test'] = datx['itemName'].map(lambda p: ranked_products[ranked_products['Product']==p]['Test'].values[0] 
                                          if p in ranked_products['Product'].values else None)
    datx = datx[datx['Test'].notna()]
    
    test_summary = datx.groupby('Test').agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    test_summary.columns = ['Test', 'Revenue', 'Purchases']
    
    control_rev = test_summary[test_summary['Test'] == 'Control Group']['Revenue'].values[0]
    test_rev = test_summary[test_summary['Test'] == 'Test Group 1']['Revenue'].values[0]
    control_purch = test_summary[test_summary['Test'] == 'Control Group']['Purchases'].values[0]
    test_purch = test_summary[test_summary['Test'] == 'Test Group 1']['Purchases'].values[0]
    
    rev_diff_pct = 100 * abs(test_rev - control_rev) / control_rev
    purch_diff_pct = 100 * abs(test_purch - control_purch) / control_purch
    balance_score = (rev_diff_pct + purch_diff_pct) / 2
    
    print("FINAL BALANCE (Optimized):\n")
    print(f"  Control Group    : {len(ranked_products[ranked_products['Test'] == 'Control Group'])} products | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases")
    print(f"  Test Group 1     : {len(ranked_products[ranked_products['Test'] == 'Test Group 1'])} products | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases\n")
    print(f"  Balance Score    : {balance_score:.2f}%")
    print(f"  Revenue Diff     : {rev_diff_pct:.2f}%")
    print(f"  Purchase Diff    : {purch_diff_pct:.2f}%")
    print(f"  Final RMSE       : {best_rmse:.4f}\n")
    
    # Save split file
    timestamp = datetime.now().strftime("%Y%m%d")
    output_filename = f"01_{client_slug}_PRODUCT_SPLIT_{timestamp}.csv"
    output_path = os.path.join(csvs_dir, output_filename)
    ranked_products.to_csv(output_path, index=False)
    print(f"✓ Product split saved to: {output_filename}\n")
    
    # Save product lists
    control_products = ranked_products[ranked_products['Test'] == 'Control Group']['Product'].tolist()
    test_products = ranked_products[ranked_products['Test'] == 'Test Group 1']['Product'].tolist()
    
    control_list_path = os.path.join(product_lists_dir, f"{client_slug}_CONTROL_PRODUCTS_{timestamp}.csv")
    test_list_path = os.path.join(product_lists_dir, f"{client_slug}_TEST_PRODUCTS_{timestamp}.csv")
    
    pd.DataFrame({'Product': control_products}).to_csv(control_list_path, index=False)
    pd.DataFrame({'Product': test_products}).to_csv(test_list_path, index=False)
    
    print(f"  → Control list CSV: {control_list_path}")
    print(f"  → Test list CSV: {test_list_path}")
    print(f"  ✓ Products lists saved: Control ({len(control_products)} products), Test ({len(test_products)} products)\n")
    
    # Save outlier notes
    outlier_notes = {
        'excluded_products': excluded_products_list,
        'excluded_revenue': excluded_revenue_total,
        'excluded_purchases': excluded_purchases_total
    }
    
    return ranked_products, output_path, outlier_notes

# Continue with remaining functions...
# Due to length, I'll need to continue in next part








