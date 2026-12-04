##############################################################################
# UNIFIED STATE-BASED CATALOG PIPELINE
# Combines: Split Generation (GA4) + GA4 Monitoring + Google Ads Monitoring
# Uses region (state) dimension instead of itemName (product)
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
# CLIENT LIST
##############################################################################

CLIENTS_LIST = [
    {"name": "RoyalSwimmingPools.com", "ga4": "333681847", "google_account_id": "9744442392"},
    {"name": "Kangol", "ga4": "330702011", "google_account_id": None},  # GA4 only
    {"name": "Chantelle US", "ga4": "330975747", "google_account_id": "7815676732"},
    {"name": "123Inkjets.com", "ga4": "375678135", "google_account_id": "2601934797"},
    {"name": "Adventure Wagon", "ga4": "336199735", "google_account_id": "8049072258"},
    {"name": "BaseballMonkey", "ga4": "314681190", "google_account_id": "8050129282"},
    {"name": "Burts Powersports", "ga4": None, "google_account_id": "8178348435"},  # GA4 not configured
    {"name": "Daniel House Club", "ga4": "341449667", "google_account_id": "8879181709"},
    {"name": "Dungarees", "ga4": "321286219", "google_account_id": "7768735979"},
    {"name": "GoalieMonkey", "ga4": "314709220", "google_account_id": "6278923025"},
    {"name": "Grovemade", "ga4": "316843262", "google_account_id": "7628371067"},
    {"name": "HockeyMonkey", "ga4": "338496321", "google_account_id": "8349021709"},
    {"name": "HockeyMonkey CA", "ga4": "314721579", "google_account_id": "7378211911"},
    {"name": "LacrosseMonkey", "ga4": "314664061", "google_account_id": "8730313021"},
    {"name": "LocalMonkey", "ga4": None, "google_account_id": "1038901390"},  # GA4 not configured
    {"name": "MojoMotoSport", "ga4": "385380170", "google_account_id": "4627964051"},
    {"name": "orchardvalleysupply.com", "ga4": "312463414", "google_account_id": "4656339546"},
    {"name": "People's Choice Beef Jerky", "ga4": "320579204", "google_account_id": "9100328406"},
    {"name": "QuickShipToner.com", "ga4": "376174326", "google_account_id": "8793810935"},
    {"name": "Revo", "ga4": "325627509", "google_account_id": "4680780528"},
    {"name": "ScaffoldMart", "ga4": "378355568", "google_account_id": "3672071092"},
    {"name": "Skid Steer Solutions", "ga4": "347386050", "google_account_id": "5299282160"},
    {"name": "TackleDirect", "ga4": "306388981", "google_account_id": "2535347594"},
    {"name": "Taylor Toolworks", "ga4": "343877510", "google_account_id": "1908446271"},
    {"name": "Simply Seattle", "ga4": "314888812", "google_account_id": "2230355745"},
    {"name": "Weaver Leather Supply", "ga4": "316832699", "google_account_id": "4247630085"},
    {"name": "Weaver Livestock", "ga4": "316836036", "google_account_id": "4247630085"},
    {"name": "Weaver Equine", "ga4": "316893385", "google_account_id": "4247630085"},
    {"name": "Outdoor Research", "ga4": "359642707", "google_account_id": "3071397038"},
    {"name": "Microscope.com", "ga4": "332946043", "google_account_id": "1317845210"}
]

##############################################################################
# CONFIGURATION (will be set per-client in process_client)
##############################################################################

# Global variables (will be set per-client in process_client)
output_dir = None
royalpoools_dir = None
csvs_dir = None
reports_dir = None
plots_dir = None
state_lists_dir = None
country_filter = None
client_name = None
client_slug = None
test_name = None
ga4id = None
ga_account_id = None
customer_id = None
start_date = None
end_date = None
baseline_start_date = None
baseline_end_date = None
test_start_date = None
test_end_date = None
script_start_time = None

##############################################################################
# OUTLIER DETECTION FUNCTION
##############################################################################

def detect_auto_outliers(states_df, client_name):
    """Identify outlier states based on share thresholds and keyword rules."""
    if not AUTO_FILTER_OUTLIERS or states_df.empty:
        return []
    
    settings = AUTO_OUTLIER_SETTINGS
    total_revenue = states_df["Revenue"].sum()
    total_purchases = states_df["Purchases"].sum()
    
    candidate_states = set()
    
    revenue_threshold = settings.get("revenue_share_threshold", 0)
    if total_revenue > 0 and revenue_threshold:
        revenue_share = states_df["Revenue"] / total_revenue
        high_revenue = states_df.loc[revenue_share >= revenue_threshold, "State"]
        candidate_states.update(high_revenue.tolist())
    
    purchase_threshold = settings.get("purchase_share_threshold", 0)
    if total_purchases > 0 and purchase_threshold:
        purchase_share = states_df["Purchases"] / total_purchases
        high_purchases = states_df.loc[purchase_share >= purchase_threshold, "State"]
        candidate_states.update(high_purchases.tolist())
    
    if settings.get("enable_keyword_rules", True):
        lowered = states_df["State"].str.lower()
        for keyword in SUSPICIOUS_KEYWORDS:
            mask = lowered.str.contains(keyword, na=False, regex=False)
            if mask.any():
                keyword_hits = states_df.loc[mask, "State"]
                candidate_states.update(keyword_hits.tolist())
    
    if not candidate_states:
        return []
    
    candidate_df = states_df[states_df["State"].isin(candidate_states)].copy()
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
    
    max_states = settings.get("max_products", 10)
    selected = candidate_df.head(max_states)["State"].tolist()
    
    # Ensure we do not remove too many states relative to catalog size
    if len(states_df) - len(selected) < 2:
        return []
    
    return selected

##############################################################################
# ADDITIONAL METRICS FUNCTION
##############################################################################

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

##############################################################################
# AUTHENTICATION FUNCTIONS
##############################################################################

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

##############################################################################
# PART 1: PRODUCT SPLIT GENERATION (from script 01)
##############################################################################

def generate_state_split(client):
    """Generate state-based split using GA4 data"""
    print("\n" + "="*80)
    print("PART 1: GENERATING STATE-BASED SPLIT")
    print("="*80 + "\n")
    
    print("STEP 1: Fetching GA4 state data...\n")
    fetch_start = datetime.now()
    
    # Add country filter if specified
    dimension_filter = None
    if country_filter:
        from google.analytics.data_v1beta.types import FilterExpression, Filter
        dimension_filter = FilterExpression(
            filter=Filter(
                field_name="country",
                string_filter=Filter.StringFilter(value=country_filter)
            )
        )
    
    request = RunReportRequest(
        property=f"properties/{ga4id}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="region")
        ],
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased")
        ],
        date_ranges=[DateRange(
            start_date=start_date.strftime("%Y-%m-%d"),
            end_date=end_date.strftime("%Y-%m-%d")
        )],
        limit=100000,
        dimension_filter=dimension_filter
    )
    
    response = client.run_report(request)
    
    data_rows = []
    for row in response.rows:
        data_rows.append({
            'date': row.dimension_values[0].value,
            'region': row.dimension_values[1].value,
            'itemRevenue': float(row.metric_values[0].value),
            'itemsPurchased': float(row.metric_values[1].value)
        })
    
    dat = pd.DataFrame(data_rows)
    dat['date'] = pd.to_datetime(dat['date'])
    dat['region'] = dat['region'].replace(['(not set)', '', None], 'Unspecified')
    dat['region'] = dat['region'].fillna('Unspecified')
    
    fetch_time = (datetime.now() - fetch_start).total_seconds()
    print(f"  ✓ Retrieved {len(dat):,} rows, {dat['region'].nunique():,} unique states in {fetch_time:.1f} seconds\n")
    
    # Aggregate by state
    print("STEP 2: Aggregating data by state...\n")
    dat0 = dat.copy()
    state_summary = dat0.groupby('region').agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    state_summary.columns = ['State', 'Revenue', 'Purchases']
    state_summary = state_summary.sort_values('Revenue', ascending=False)
    
    # Filter states with revenue > 0 and exclude 'Unspecified'
    states_to_test = state_summary[(state_summary['Revenue'] > 0) & (state_summary['State'] != 'Unspecified')].copy()
    print(f"  ✓ States to split: {len(states_to_test)}\n")
    
    # Apply outlier filtering
    excluded_states_list = []
    excluded_revenue_total = 0
    excluded_purchases_total = 0
    
    if AUTO_FILTER_OUTLIERS:
        total_revenue_before = states_to_test['Revenue'].sum()
        total_purchases_before = states_to_test['Purchases'].sum()
        auto_outliers = detect_auto_outliers(states_to_test, client_name)
        if auto_outliers:
            matched_auto = states_to_test[states_to_test['State'].isin(auto_outliers)].copy()
            states_to_test = states_to_test[~states_to_test['State'].isin(auto_outliers)].copy()
            excluded_revenue = matched_auto['Revenue'].sum()
            excluded_purchases = matched_auto['Purchases'].sum()
            excluded_states_list.extend(
                matched_auto.sort_values('Revenue', ascending=False)['State'].tolist()
            )
            excluded_revenue_total += excluded_revenue
            excluded_purchases_total += excluded_purchases
            
            print(f"  ⚠️  Auto-detected {len(matched_auto)} outlier states:")
            for _, row in matched_auto.sort_values('Revenue', ascending=False).iterrows():
                revenue_share = (row['Revenue'] / total_revenue_before * 100) if total_revenue_before > 0 else 0
                purchases_share = (row['Purchases'] / total_purchases_before * 100) if total_purchases_before > 0 else 0
                print(f"     • {row['State']} (Revenue Share: {revenue_share:.2f}%, Purchases Share: {purchases_share:.2f}%)")
            print(f"     Excluded ${excluded_revenue:,.0f} revenue and {excluded_purchases:,.0f} purchases\n")
    
    print(f"  ✓ States after outlier filtering: {len(states_to_test)}\n")
    
    # RMSE Optimization
    print("STEP 3: Running RMSE optimization (5,000 iterations)...\n")
    np.random.seed(123)
    
    ranked_states = states_to_test.sort_values('Revenue', ascending=False).reset_index(drop=True)
    
    # Pre-aggregate data by state and week
    dat0_with_week = dat0.copy()
    dat0_with_week['week'] = dat0_with_week['date'].dt.isocalendar().week
    dat0_weekly = dat0_with_week.groupby(['region', 'week']).agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    dat0_weekly.columns = ['region', 'week', 'Revenue', 'Purchases']
    
    state_to_idx = {state: idx for idx, state in enumerate(ranked_states['State'])}
    
    def calc_state_rmse(assignment):
        datx = dat0_weekly.copy()
        datx['Test'] = datx['region'].map(lambda s: assignment[state_to_idx[s]] if s in state_to_idx else None)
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
        nt = (forward + backward) * (len(ranked_states) // 2 + 1)
        nt = nt[:len(ranked_states)]
        
        if iter == 0:
            assignment = nt
        else:
            assignment = np.random.permutation(nt).tolist()
        
        rmse = calc_state_rmse(assignment)
        
        if rmse < best_rmse:
            best_rmse = rmse
            best_assignment = assignment
    
    print(" Done!\n")
    
    # Assign best split
    ranked_states['Test'] = best_assignment
    
    # Calculate final balance
    datx = dat0.copy()
    datx['Test'] = datx['region'].map(lambda s: ranked_states[ranked_states['State']==s]['Test'].values[0] 
                                          if s in ranked_states['State'].values else None)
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
    print(f"  Control Group    : {len(ranked_states[ranked_states['Test'] == 'Control Group'])} states | ${control_rev:,.0f} revenue | {control_purch:,.0f} purchases")
    print(f"  Test Group 1     : {len(ranked_states[ranked_states['Test'] == 'Test Group 1'])} states | ${test_rev:,.0f} revenue | {test_purch:,.0f} purchases\n")
    print(f"  Balance Score    : {balance_score:.2f}%")
    print(f"  Revenue Diff     : {rev_diff_pct:.2f}%")
    print(f"  Purchase Diff    : {purch_diff_pct:.2f}%")
    print(f"  Final RMSE       : {best_rmse:.4f}\n")
    
    # Save split file
    timestamp = datetime.now().strftime("%Y%m%d")
    output_filename = f"01_{client_slug}_STATE_SPLIT_{timestamp}.csv"
    output_path = os.path.join(csvs_dir, output_filename)
    ranked_states.to_csv(output_path, index=False)
    print(f"✓ State split saved to: {output_filename}\n")
    
    # Save state lists
    control_states = ranked_states[ranked_states['Test'] == 'Control Group']['State'].tolist()
    test_states = ranked_states[ranked_states['Test'] == 'Test Group 1']['State'].tolist()
    
    control_list_path = os.path.join(state_lists_dir, f"{client_slug}_CONTROL_STATES_{timestamp}.csv")
    test_list_path = os.path.join(state_lists_dir, f"{client_slug}_TEST_STATES_{timestamp}.csv")
    
    pd.DataFrame({'State': control_states}).to_csv(control_list_path, index=False)
    pd.DataFrame({'State': test_states}).to_csv(test_list_path, index=False)
    
    print(f"  → Control list CSV: {control_list_path}")
    print(f"  → Test list CSV: {test_list_path}")
    print(f"  ✓ State lists saved: Control ({len(control_states)} states), Test ({len(test_states)} states)\n")
    
    # Save outlier notes
    outlier_notes = {
        'excluded_states': excluded_states_list,
        'excluded_revenue': excluded_revenue_total,
        'excluded_purchases': excluded_purchases_total
    }
    
    return ranked_states, output_path, outlier_notes

##############################################################################
# PART 2: GA4 MONITORING (from script 02)
##############################################################################

def run_ga4_monitoring(client, state_split, outlier_notes=None):
    """Run GA4 monitoring analysis"""
    print("\n" + "="*80)
    print("PART 2: GA4 MONITORING ANALYSIS")
    print("="*80 + "\n")
    
    print("STEP 1: Fetching GA4 monitoring data...\n")
    
    # Add country filter if specified
    dimension_filter = None
    if country_filter:
        from google.analytics.data_v1beta.types import FilterExpression, Filter
        dimension_filter = FilterExpression(
            filter=Filter(
                field_name="country",
                string_filter=Filter.StringFilter(value=country_filter)
            )
        )
    
    # Fetch test period
    print("  Fetching test period state data...")
    request_test = RunReportRequest(
        property=f"properties/{ga4id}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="region")
        ],
        dimension_filter=dimension_filter,
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased")
        ],
        date_ranges=[DateRange(
            start_date=test_start_date.strftime("%Y-%m-%d"),
            end_date=test_end_date.strftime("%Y-%m-%d")
        )],
        limit=100000
    )
    
    response_test = client.run_report(request_test)
    test_rows = []
    for row in response_test.rows:
        test_rows.append({
            'date': row.dimension_values[0].value,
            'region': row.dimension_values[1].value,
            'itemRevenue': float(row.metric_values[0].value),
            'itemsPurchased': float(row.metric_values[1].value)
        })
    
    dt_test = pd.DataFrame(test_rows)
    dt_test['date'] = pd.to_datetime(dt_test['date'])
    dt_test['region'] = dt_test['region'].replace(['(not set)', '', None], 'Unspecified')
    dt_test['region'] = dt_test['region'].fillna('Unspecified')
    
    # Fetch baseline period
    print("  Fetching baseline period state data...")
    request_base = RunReportRequest(
        property=f"properties/{ga4id}",
        dimensions=[
            Dimension(name="date"),
            Dimension(name="region")
        ],
        dimension_filter=dimension_filter,
        metrics=[
            Metric(name="itemRevenue"),
            Metric(name="itemsPurchased")
        ],
        date_ranges=[DateRange(
            start_date=baseline_start_date.strftime("%Y-%m-%d"),
            end_date=baseline_end_date.strftime("%Y-%m-%d")
        )],
        limit=100000
    )
    
    response_base = client.run_report(request_base)
    base_rows = []
    for row in response_base.rows:
        base_rows.append({
            'date': row.dimension_values[0].value,
            'region': row.dimension_values[1].value,
            'itemRevenue': float(row.metric_values[0].value),
            'itemsPurchased': float(row.metric_values[1].value)
        })
    
    dt_base = pd.DataFrame(base_rows)
    dt_base['date'] = pd.to_datetime(dt_base['date'])
    dt_base['region'] = dt_base['region'].replace(['(not set)', '', None], 'Unspecified')
    dt_base['region'] = dt_base['region'].fillna('Unspecified')
    
    print(f"  ✓ Baseline: {len(dt_base):,} rows, Test: {len(dt_test):,} rows\n")
    
    # Join test assignments
    print("STEP 2: Joining test group assignments...\n")
    state_to_test = dict(zip(state_split['State'], state_split['Test']))
    
    dt_test['Test'] = dt_test['region'].map(state_to_test)
    dt_base['Test'] = dt_base['region'].map(state_to_test)
    
    dt_test = dt_test[dt_test['Test'].notna() & (dt_test['Test'] != '')].copy()
    dt_base = dt_base[dt_base['Test'].notna() & (dt_base['Test'] != '')].copy()
    
    # Aggregate
    print("STEP 3: Aggregating data by test group...\n")
    agg_test = dt_test.groupby(['date', 'Test']).agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    agg_test.columns = ['date', 'Test', 'Revenue', 'Purchases']
    
    agg_base = dt_base.groupby(['date', 'Test']).agg({
        'itemRevenue': 'sum',
        'itemsPurchased': 'sum'
    }).reset_index()
    agg_base.columns = ['date', 'Test', 'Revenue', 'Purchases']
    
    test_tot = agg_test.groupby('Test').agg({
        'date': 'nunique',
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    test_tot.columns = ['Test', 'Days', 'Purchases', 'Revenue']
    
    base_tot = agg_base.groupby('Test').agg({
        'date': 'nunique',
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    base_tot.columns = ['Test', 'Days', 'Purchases', 'Revenue']
    
    control_test = test_tot[test_tot['Test'] == 'Control Group'].iloc[0]
    testgroup_test = test_tot[test_tot['Test'] == 'Test Group 1'].iloc[0]
    control_base = base_tot[base_tot['Test'] == 'Control Group'].iloc[0]
    testgroup_base = base_tot[base_tot['Test'] == 'Test Group 1'].iloc[0]
    
    # Calculate lifts
    obs_lift_purchases = (testgroup_test['Purchases'] / control_test['Purchases']) - 1
    obs_lift_revenue = (testgroup_test['Revenue'] / control_test['Revenue']) - 1
    base_lift_purchases = (testgroup_base['Purchases'] / control_base['Purchases']) - 1
    base_lift_revenue = (testgroup_base['Revenue'] / control_base['Revenue']) - 1
    adj_lift_purchases = obs_lift_purchases - base_lift_purchases
    adj_lift_revenue = obs_lift_revenue - base_lift_revenue
    
    # Calculate confidence intervals
    print("STEP 4: Calculating confidence intervals...\n")
    test_wide_purch = agg_test.pivot(index='date', columns='Test', values='Purchases')
    test_wide_rev = agg_test.pivot(index='date', columns='Test', values='Revenue')
    baseline_wide_purch = agg_base.pivot(index='date', columns='Test', values='Purchases')
    baseline_wide_rev = agg_base.pivot(index='date', columns='Test', values='Revenue')
    
    test_wide_purch['Diff'] = test_wide_purch['Test Group 1'] - test_wide_purch['Control Group']
    test_wide_rev['Diff'] = test_wide_rev['Test Group 1'] - test_wide_rev['Control Group']
    baseline_wide_purch['Diff'] = baseline_wide_purch['Test Group 1'] - baseline_wide_purch['Control Group']
    baseline_wide_rev['Diff'] = baseline_wide_rev['Test Group 1'] - baseline_wide_rev['Control Group']
    
    def calc_hybrid_ci(test_diff, baseline_diff, control_mean):
        n_boot = 1000
        boot_diffs = [np.mean(np.random.choice(baseline_diff, len(baseline_diff), replace=True)) for _ in range(n_boot)]
        boot_se = np.std(boot_diffs) / control_mean
        
        if len(test_diff) > 1:
            t_se = stats.sem(test_diff) / control_mean
        else:
            t_se = boot_se
        
        boot_days = len(baseline_diff)
        boot_weight = min((boot_days / 120) ** 2, 0.75)
        if boot_weight < 0.25:
            boot_weight = 0
        
        combined_se = (boot_weight * boot_se) + ((1 - boot_weight) * t_se)
        margin = 1.96 * combined_se
        return margin
    
    purch_ci_margin = calc_hybrid_ci(
        test_wide_purch['Diff'].dropna().values,
        baseline_wide_purch['Diff'].dropna().values,
        control_test['Purchases'] / control_test['Days']
    )
    
    rev_ci_margin = calc_hybrid_ci(
        test_wide_rev['Diff'].dropna().values,
        baseline_wide_rev['Diff'].dropna().values,
        control_test['Revenue'] / control_test['Days']
    )
    
    purch_ci_lower = adj_lift_purchases - purch_ci_margin
    purch_ci_upper = adj_lift_purchases + purch_ci_margin
    rev_ci_lower = adj_lift_revenue - rev_ci_margin
    rev_ci_upper = adj_lift_revenue + rev_ci_margin
    
    purch_sig = "***" if (purch_ci_lower > 0 or purch_ci_upper < 0) else "(ns)"
    rev_sig = "***" if (rev_ci_lower > 0 or rev_ci_upper < 0) else "(ns)"
    
    balance_purchases = abs(testgroup_test['Purchases'] - control_test['Purchases']) / control_test['Purchases']
    balance_revenue = abs(testgroup_test['Revenue'] - control_test['Revenue']) / control_test['Revenue']
    balance_score = 100 * np.mean([balance_purchases, balance_revenue])
    
    # Welch t-tests
    control_series_purch = test_wide_purch['Control Group'].astype(float)
    test_series_purch = test_wide_purch['Test Group 1'].astype(float)
    control_series_rev = test_wide_rev['Control Group'].astype(float)
    test_series_rev = test_wide_rev['Test Group 1'].astype(float)
    
    if control_series_purch.count() >= 2 and test_series_purch.count() >= 2:
        purch_t, purch_p = stats.ttest_ind(test_series_purch, control_series_purch, equal_var=False, nan_policy="omit")
        print(f"  • Purchases Welch t-test: t={purch_t:.2f}, p={purch_p:.4f}")
    else:
        purch_t, purch_p = None, None
        print("  • Purchases Welch t-test: Not enough data")
    
    if control_series_rev.count() >= 2 and test_series_rev.count() >= 2:
        rev_t, rev_p = stats.ttest_ind(test_series_rev, control_series_rev, equal_var=False, nan_policy="omit")
        print(f"  • Revenue Welch t-test: t={rev_t:.2f}, p={rev_p:.4f}\n")
    else:
        rev_t, rev_p = None, None
        print("  • Revenue Welch t-test: Not enough data\n")
    
    # Bayesian summary
    def bayesian_summary(control_vals, test_vals):
        if len(control_vals) < 2 or len(test_vals) < 2:
            return {"prob": None, "ci_low": None, "ci_high": None, "significant": False, "direction": None}
        
        diff_mean = test_vals.mean() - control_vals.mean()
        pooled_var = test_vals.var(ddof=1) / len(test_vals) + control_vals.var(ddof=1) / len(control_vals)
        
        if pooled_var <= 0 or np.isnan(pooled_var):
            return {"prob": None, "ci_low": None, "ci_high": None, "significant": False, "direction": None}
        
        diff_std = np.sqrt(pooled_var)
        if diff_std == 0 or np.isnan(diff_std):
            return {"prob": None, "ci_low": None, "ci_high": None, "significant": False, "direction": None}
        
        prob = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
        ci_low, ci_high = stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
        days = min(len(control_vals), len(test_vals))
        
        return {
            "prob": prob,
            "ci_low": ci_low * days,
            "ci_high": ci_high * days,
            "significant": ci_low > 0 or ci_high < 0,
            "direction": "Test > Control" if diff_mean >= 0 else "Test < Control"
        }
    
    bayes_purch = bayesian_summary(control_series_purch.dropna(), test_series_purch.dropna())
    bayes_rev = bayesian_summary(control_series_rev.dropna(), test_series_rev.dropna())
    
    if bayes_purch["prob"] is not None:
        print(f"  • Purchases Bayesian: P(Test > Control)={bayes_purch['prob']:.3f}, 95% CI=[{bayes_purch['ci_low']:,.2f}, {bayes_purch['ci_high']:,.2f}]")
    if bayes_rev["prob"] is not None:
        print(f"  • Revenue Bayesian: P(Test > Control)={bayes_rev['prob']:.3f}, 95% CI=[{bayes_rev['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}]\n")
    
    # Note: Additional metrics (Ad Impressions, Ad Clicks, etc.) are handled in Google Ads section
    # GA4 focuses only on itemsPurchased and itemRevenue
    
    # Generate plots
    print("STEP 5: Generating plots...\n")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Prepare data for bar chart
    base_daily = agg_base.groupby(['date', 'Test']).agg({
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    
    test_daily = agg_test.groupby(['date', 'Test']).agg({
        'Purchases': 'sum',
        'Revenue': 'sum'
    }).reset_index()
    
    # Plot 1: GA4 Bar Chart (only itemsPurchased and itemRevenue - Baseline vs Test for Control vs Test groups)
    fig1, axes = plt.subplots(1, 2, figsize=(16, 6))
    
    # Prepare bar chart data - only Purchases and Revenue for GA4
    bar_data_purchases = pd.DataFrame({
        'Control Group': [
            base_tot[base_tot['Test'] == 'Control Group']['Purchases'].values[0] if len(base_tot[base_tot['Test'] == 'Control Group']) > 0 else 0,
            test_tot[test_tot['Test'] == 'Control Group']['Purchases'].values[0] if len(test_tot[test_tot['Test'] == 'Control Group']) > 0 else 0
        ],
        'Test Group 1': [
            base_tot[base_tot['Test'] == 'Test Group 1']['Purchases'].values[0] if len(base_tot[base_tot['Test'] == 'Test Group 1']) > 0 else 0,
            test_tot[test_tot['Test'] == 'Test Group 1']['Purchases'].values[0] if len(test_tot[test_tot['Test'] == 'Test Group 1']) > 0 else 0
        ]
    }, index=['Baseline', 'Test'])
    
    bar_data_revenue = pd.DataFrame({
        'Control Group': [
            base_tot[base_tot['Test'] == 'Control Group']['Revenue'].values[0] if len(base_tot[base_tot['Test'] == 'Control Group']) > 0 else 0,
            test_tot[test_tot['Test'] == 'Control Group']['Revenue'].values[0] if len(test_tot[test_tot['Test'] == 'Control Group']) > 0 else 0
        ],
        'Test Group 1': [
            base_tot[base_tot['Test'] == 'Test Group 1']['Revenue'].values[0] if len(base_tot[base_tot['Test'] == 'Test Group 1']) > 0 else 0,
            test_tot[test_tot['Test'] == 'Test Group 1']['Revenue'].values[0] if len(test_tot[test_tot['Test'] == 'Test Group 1']) > 0 else 0
        ]
    }, index=['Baseline', 'Test'])
    
    # Purchases bar chart
    bar_data_purchases.plot(kind='bar', ax=axes[0], color=['#3498db', '#e74c3c'], width=0.7)
    axes[0].set_title(f'{client_name} - Purchases by Period (GA4)', fontsize=12, fontweight='bold')
    axes[0].set_ylabel('Purchases', fontsize=10)
    axes[0].set_xlabel('Period', fontsize=10)
    axes[0].legend(title='Group')
    axes[0].grid(axis='y', alpha=0.3)
    axes[0].tick_params(axis='x', rotation=0)
    
    # Revenue bar chart
    bar_data_revenue.plot(kind='bar', ax=axes[1], color=['#3498db', '#e74c3c'], width=0.7)
    axes[1].set_title(f'{client_name} - Revenue by Period (GA4)', fontsize=12, fontweight='bold')
    axes[1].set_ylabel('Revenue ($)', fontsize=10)
    axes[1].set_xlabel('Period', fontsize=10)
    axes[1].legend(title='Group')
    axes[1].grid(axis='y', alpha=0.3)
    axes[1].tick_params(axis='x', rotation=0)
    
    plt.tight_layout()
    plot_file_1 = os.path.join(plots_dir, f"02_{client_slug}_GA4_BAR_CHART_{timestamp}.png")
    plt.savefig(plot_file_1, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  ✓ GA4 Bar Chart (2 metrics) saved: {os.path.basename(plot_file_1)}")
    
    # Plot 2: GA4 Timeseries (only itemsPurchased and itemRevenue - Baseline then Test - no overlap)
    # Create sequential date order (baseline first, then test)
    base_daily = base_daily.sort_values('date')
    test_daily = test_daily.sort_values('date')
    
    # Get unique dates for baseline and test
    baseline_unique_dates = sorted(base_daily['date'].dropna().unique())
    test_unique_dates = sorted(test_daily['date'].dropna().unique())
    
    # Create mapping for sequential x-axis
    baseline_mapping = {dt: idx for idx, dt in enumerate(baseline_unique_dates)}
    test_mapping = {dt: idx + len(baseline_unique_dates) for idx, dt in enumerate(test_unique_dates)}
    
    base_daily['PlotOrder'] = base_daily['date'].map(baseline_mapping)
    test_daily['PlotOrder'] = test_daily['date'].map(test_mapping)
    
    # Create 1x2 grid for 2 metrics timeseries
    fig2, axes = plt.subplots(1, 2, figsize=(16, 6))
    
    # Purchases timeseries
    for test_group in ['Control Group', 'Test Group 1']:
        base_group = base_daily[base_daily['Test'] == test_group].sort_values('PlotOrder')
        test_group_data = test_daily[test_daily['Test'] == test_group].sort_values('PlotOrder')
        
        axes[0].plot(base_group['PlotOrder'], base_group['Purchases'], 
                    label=f'{test_group} (Baseline)', linestyle='--', linewidth=2, alpha=0.7)
        axes[0].plot(test_group_data['PlotOrder'], test_group_data['Purchases'], 
                    label=f'{test_group} (Test)', linestyle='-', linewidth=2)
    
    # Add vertical line to separate baseline and test
    axes[0].axvline(x=len(baseline_unique_dates)-0.5, color='gray', linestyle=':', linewidth=1, alpha=0.5)
    axes[0].set_xlabel('Day Index (Baseline → Test)', fontsize=10)
    axes[0].set_ylabel('Purchases', fontsize=10)
    axes[0].set_title(f'{client_name} - Purchases Over Time (GA4)\nBaseline: {baseline_start_date.strftime("%b %d")} to {baseline_end_date.strftime("%b %d")} | Test: {test_start_date.strftime("%b %d")} to {test_end_date.strftime("%b %d")}', 
                     fontweight='bold')
    axes[0].legend(loc='best', fontsize=8)
    axes[0].grid(True, alpha=0.3)
    
    # Revenue timeseries
    for test_group in ['Control Group', 'Test Group 1']:
        base_group = base_daily[base_daily['Test'] == test_group].sort_values('PlotOrder')
        test_group_data = test_daily[test_daily['Test'] == test_group].sort_values('PlotOrder')
        
        axes[1].plot(base_group['PlotOrder'], base_group['Revenue'], 
                    label=f'{test_group} (Baseline)', linestyle='--', linewidth=2, alpha=0.7)
        axes[1].plot(test_group_data['PlotOrder'], test_group_data['Revenue'], 
                    label=f'{test_group} (Test)', linestyle='-', linewidth=2)
    
    # Add vertical line to separate baseline and test
    axes[1].axvline(x=len(baseline_unique_dates)-0.5, color='gray', linestyle=':', linewidth=1, alpha=0.5)
    axes[1].set_xlabel('Day Index (Baseline → Test)', fontsize=10)
    axes[1].set_ylabel('Revenue ($)', fontsize=10)
    axes[1].set_title(f'{client_name} - Revenue Over Time (GA4)\nBaseline: {baseline_start_date.strftime("%b %d")} to {baseline_end_date.strftime("%b %d")} | Test: {test_start_date.strftime("%b %d")} to {test_end_date.strftime("%b %d")}', 
                     fontweight='bold')
    axes[1].legend(loc='best', fontsize=8)
    axes[1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plot_file_2 = os.path.join(plots_dir, f"02_{client_slug}_GA4_TIMESERIES_{timestamp}.png")
    plt.savefig(plot_file_2, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  ✓ GA4 Timeseries (2 metrics) saved: {os.path.basename(plot_file_2)}\n")
    
    # Generate report
    print("STEP 6: Generating GA4 monitoring report...\n")
    report_lines = [
        f"*{client_name} | {test_name} - GA4 Monitoring*",
        "**VALIDATION REPORT - Pre-Test Balance Check**",
        "",
        f"(validation period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')} - 6 months)",
        f"(report date: {datetime.now().strftime('%B %d, %Y')})",
        "",
        "**Overall Results**",
        f"Purchases: {test_tot['Purchases'].sum():,.0f} // Revenue: ${test_tot['Revenue'].sum():,.0f}",
        f"*Test Period Balance Score:* {balance_score:.2f}%",
        "",
        "*Control Group*",
        f"Days: {control_test['Days']} | Purchases: {control_test['Purchases']:,.0f} | Revenue: ${control_test['Revenue']:,.0f}",
        "",
        "*Test Group 1*",
        f"Days: {testgroup_test['Days']} | Purchases: {testgroup_test['Purchases']:,.0f} | Revenue: ${testgroup_test['Revenue']:,.0f}",
        "",
        "**VALIDATION RESULTS - Pre-Test Balance**",
        f"Adjusted Lift - Purchases: {100*adj_lift_purchases:+.2f}% [95% CI: {100*purch_ci_lower:+.2f}% to {100*purch_ci_upper:+.2f}%] {purch_sig}",
        f"Adjusted Lift - Revenue: {100*adj_lift_revenue:+.2f}% [95% CI: {100*rev_ci_lower:+.2f}% to {100*rev_ci_upper:+.2f}%] {rev_sig}",
        ""
    ]
    
    if purch_t is not None and purch_p is not None:
        report_lines.append(f"Purchases Welch t-test: t={purch_t:.2f}, p={purch_p:.4f}")
    if rev_t is not None and rev_p is not None:
        report_lines.append(f"Revenue Welch t-test: t={rev_t:.2f}, p={rev_p:.4f}")
    
    if bayes_purch["prob"] is not None:
        report_lines.append(f"Purchases Bayesian: P(Test > Control)={bayes_purch['prob']:.3f}, 95% CI=[{bayes_purch['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}]")
    if bayes_rev["prob"] is not None:
        report_lines.append(f"Revenue Bayesian: P(Test > Control)={bayes_rev['prob']:.3f}, 95% CI=[{bayes_rev['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}]")
    
    report_lines.append("")
    report_lines.append("Note: Additional metrics (Ad Impressions, Ad Clicks, Ad Cost, Session Conv Rate, Purchase Revenue, ROAS) are reported in the Google Ads section.")
    
    # Add outlier notes if available
    if outlier_notes and outlier_notes.get('excluded_products'):
        excluded_products_list = outlier_notes['excluded_products']
        excluded_revenue_total = outlier_notes.get('excluded_revenue', 0)
        excluded_purchases_total = outlier_notes.get('excluded_purchases', 0)
        
        report_lines.extend([
            "",
            "**OUTLIER PRODUCTS EXCLUDED FROM SPLIT**",
            "=======================================",
            "",
            "The following products were excluded from the split due to automatic outlier detection:",
        ])
        
        for product in excluded_products_list:
            report_lines.append(f"  • {product}")
        
        report_lines.append("")
        report_lines.append(
            f"Removed impact: ${excluded_revenue_total:,.0f} revenue | {excluded_purchases_total:,.0f} purchases"
        )
        report_lines.append("")
        
        # Save outlier notes to separate file
        outlier_notes_file = os.path.join(reports_dir, f"{client_slug}_OUTLIER_NOTES_{timestamp}.txt")
        with open(outlier_notes_file, 'w') as f:
            f.write("OUTLIER PRODUCTS EXCLUDED FROM SPLIT\n")
            f.write("===================================\n\n")
            f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n\n")
            f.write("The following products were automatically detected and excluded as outliers:\n\n")
            for product in excluded_products_list:
                f.write(f"  • {product}\n")
            f.write(f"\nRemoved impact: ${excluded_revenue_total:,.0f} revenue | {excluded_purchases_total:,.0f} purchases\n")
        print(f"  ✓ Outlier notes saved: {os.path.basename(outlier_notes_file)}\n")
    
    report_file = os.path.join(reports_dir, f"02_{client_slug}_GA4_MONITORING_REPORT_{timestamp}.txt")
    with open(report_file, 'w') as f:
        f.write('\n'.join(report_lines))
    
    print(f"  ✓ Report saved: {os.path.basename(report_file)}\n")
    
    # Calculate values needed for Slack posting
    # Revenue and purchase differences between groups (as percentages)
    total_revenue_test_period = control_test['Revenue'] + testgroup_test['Revenue']
    total_purchases_test_period = control_test['Purchases'] + testgroup_test['Purchases']
    revenue_diff = abs(control_test['Revenue'] - testgroup_test['Revenue']) / total_revenue_test_period * 100 if total_revenue_test_period > 0 else 0
    purch_diff = abs(control_test['Purchases'] - testgroup_test['Purchases']) / total_purchases_test_period * 100 if total_purchases_test_period > 0 else 0
    
    # Calculate lifts for each group (baseline to test period)
    control_revenue_lift = ((control_test['Revenue'] - control_base['Revenue']) / control_base['Revenue'] * 100) if control_base['Revenue'] > 0 else 0
    test_revenue_lift = ((testgroup_test['Revenue'] - testgroup_base['Revenue']) / testgroup_base['Revenue'] * 100) if testgroup_base['Revenue'] > 0 else 0
    control_purchase_lift = ((control_test['Purchases'] - control_base['Purchases']) / control_base['Purchases'] * 100) if control_base['Purchases'] > 0 else 0
    test_purchase_lift = ((testgroup_test['Purchases'] - testgroup_base['Purchases']) / testgroup_base['Purchases'] * 100) if testgroup_base['Purchases'] > 0 else 0
    
    # Prepare return values for Slack posting
    return {
        'balance_score': balance_score,
        'revenue_diff': revenue_diff,
        'purch_diff': purch_diff,
        'control_revenue_lift': control_revenue_lift,
        'test_revenue_lift': test_revenue_lift,
        'control_purchase_lift': control_purchase_lift,
        'test_purchase_lift': test_purchase_lift,
        'revenue_p_value': rev_p,
        'purchase_p_value': purch_p,
        'revenue_t_stat': rev_t,
        'purchase_t_stat': purch_t,
        'revenue_bayes_prob': bayes_rev.get('prob'),
        'revenue_bayes_significant': bayes_rev.get('prob') is not None and (bayes_rev.get('prob') < 0.05 or bayes_rev.get('prob') > 0.95),
        'revenue_bayes_direction': "Test > Control" if (bayes_rev.get('prob') or 0) > 0.5 else "Test < Control" if bayes_rev.get('prob') is not None else None,
        'revenue_bayes_ci_lower': bayes_rev.get('ci_low'),
        'revenue_bayes_ci_upper': bayes_rev.get('ci_high'),
        'purchase_bayes_prob': bayes_purch.get('prob'),
        'purchase_bayes_significant': bayes_purch.get('prob') is not None and (bayes_purch.get('prob') < 0.05 or bayes_purch.get('prob') > 0.95),
        'purchase_bayes_direction': "Test > Control" if (bayes_purch.get('prob') or 0) > 0.5 else "Test < Control" if bayes_purch.get('prob') is not None else None,
        'purchase_bayes_ci_lower': bayes_purch.get('ci_low'),
        'purchase_bayes_ci_upper': bayes_purch.get('ci_high'),
        'outlier_notes': outlier_notes,
        'report_file': report_file,
        'plot_file_1': plot_file_1,
        'plot_file_2': plot_file_2,
        'timestamp': timestamp
    }

##############################################################################
# PART 3: GOOGLE ADS MONITORING (from script 03)
##############################################################################

def run_google_ads_monitoring(state_split):
    """Run Google Ads monitoring analysis"""
    print("\n" + "="*80)
    print("PART 3: GOOGLE ADS MONITORING ANALYSIS")
    print("="*80 + "\n")
    
    # Extract state lists (if state_split is available from GA4)
    if state_split is not None and len(state_split) > 0 and 'State' in state_split.columns:
        control_states = set(state_split[state_split['Test'] == 'Control Group']['State'].values) if 'Control Group' in state_split['Test'].values else set()
        test_states = set(state_split[state_split['Test'] == 'Test Group 1']['State'].values) if 'Test Group 1' in state_split['Test'].values else set()
        print(f"  Control states: {len(control_states)}")
        print(f"  Test states: {len(test_states)}\n")
    else:
        # No state split available - use campaign-based split instead
        control_states = set()
        test_states = set()
        print("  Note: No GA4 state split available - using campaign-based split for Google Ads\n")
    
    # Fetch Google Ads data
    print("STEP 1: Fetching Google Ads data...\n")
    try:
        baseline_df_raw = fetch_google_ads_data_custom_api(baseline_start_date, baseline_end_date, customer_id, output_dir)
        test_df_raw = fetch_google_ads_data_custom_api(test_start_date, test_end_date, customer_id, output_dir)
        
        if baseline_df_raw is None or test_df_raw is None or len(baseline_df_raw) == 0:
            print("  ✗ Could not fetch real data, falling back to mock data\n")
            use_real_data = False
        else:
            print(f"  ✓ Fetched baseline data: {len(baseline_df_raw):,} rows")
            print(f"  ✓ Fetched test data: {len(test_df_raw):,} rows\n")
            use_real_data = True
            
    except Exception as e:
        print(f"  ✗ Error fetching data: {e}\n")
        use_real_data = False
        baseline_df_raw = None
        test_df_raw = None
    
    # If real data failed, generate mock data
    if not use_real_data:
        print("  Generating mock Google Ads data...\n")
        np.random.seed(42)
        
        baseline_dates = pd.date_range(start=baseline_start_date, end=baseline_end_date, freq='D')
        baseline_df_raw = pd.DataFrame([{
            'date': date.strftime("%Y-%m-%d"),
            'campaign': f'Campaign_{i}',
            'clicks': np.random.randint(500, 2000),
            'impressions': np.random.randint(10000, 50000),
            'cost': np.random.randint(5, 20),
            'conversions': np.random.randint(50, 300),
            'conversion_value': np.random.randint(10000, 100000)
        } for date in baseline_dates for i in range(1, 16)])
        
        test_dates = pd.date_range(start=test_start_date, end=test_end_date, freq='D')
        test_df_raw = pd.DataFrame([{
            'date': date.strftime("%Y-%m-%d"),
            'campaign': f'Campaign_{i}',
            'clicks': np.random.randint(500, 2000),
            'impressions': np.random.randint(10000, 50000),
            'cost': np.random.randint(5, 20),
            'conversions': np.random.randint(50, 300),
            'conversion_value': np.random.randint(10000, 100000)
        } for date in test_dates for i in range(1, 16)])
        
        print(f"  ✓ Generated mock baseline data: {len(baseline_df_raw):,} rows")
        print(f"  ✓ Generated mock test data: {len(test_df_raw):,} rows\n")
    
    # Map campaigns to test groups
    baseline_df_raw = baseline_df_raw.copy()
    test_df_raw = test_df_raw.copy()
    
    unique_campaigns = sorted(baseline_df_raw['campaign'].unique())
    
    # Calculate control proportion based on state split (if available) or use 50/50 split
    if len(control_states) == 0 and len(test_states) == 0:
        control_prop = 0.5  # 50/50 split when no state data available
    else:
        total_states = len(control_states) + len(test_states)
        control_prop = len(control_states) / total_states if total_states > 0 else 0.5
    
    n_control_campaigns = int(len(unique_campaigns) * control_prop)
    if n_control_campaigns == 0 and len(unique_campaigns) > 0:
        n_control_campaigns = max(1, len(unique_campaigns) // 2)  # At least 1 campaign in control
    
    control_campaigns = set(unique_campaigns[:n_control_campaigns])
    test_campaigns = set(unique_campaigns[n_control_campaigns:])
    
    baseline_df_raw['group'] = baseline_df_raw['campaign'].apply(
        lambda x: 'Control' if x in control_campaigns else 'Test'
    )
    test_df_raw['group'] = test_df_raw['campaign'].apply(
        lambda x: 'Control' if x in control_campaigns else 'Test'
    )
    
    # Rename columns
    baseline_df = baseline_df_raw.copy()
    baseline_df['Date'] = pd.to_datetime(baseline_df['date'])
    baseline_df['Test'] = baseline_df['group'].apply(lambda x: 'Control Group' if x == 'Control' else 'Test Group 1')
    baseline_df['Cost'] = baseline_df['cost']
    baseline_df['Clicks'] = baseline_df['clicks']
    baseline_df['Conversions'] = baseline_df['conversions']
    baseline_df['ConversionValue'] = baseline_df['conversion_value']
    baseline_df['Impressions'] = baseline_df['impressions']
    
    test_df = test_df_raw.copy()
    test_df['Date'] = pd.to_datetime(test_df['date'])
    test_df['Test'] = test_df['group'].apply(lambda x: 'Control Group' if x == 'Control' else 'Test Group 1')
    test_df['Cost'] = test_df['cost']
    test_df['Clicks'] = test_df['clicks']
    test_df['Conversions'] = test_df['conversions']
    test_df['ConversionValue'] = test_df['conversion_value']
    test_df['Impressions'] = test_df['impressions']
    
    print(f"  ✓ Mapped {len(control_campaigns)} campaigns to Control group")
    print(f"  ✓ Mapped {len(test_campaigns)} campaigns to Test group\n")
    
    # Calculate metrics
    print("STEP 2: Calculating performance metrics...\n")
    baseline_df['ROAS'] = baseline_df['ConversionValue'] / baseline_df['Cost'].clip(lower=1)
    test_df['ROAS'] = test_df['ConversionValue'] / test_df['Cost'].clip(lower=1)
    
    baseline_df = baseline_df.replace([np.inf, -np.inf], 0)
    test_df = test_df.replace([np.inf, -np.inf], 0)
    
    baseline_summary = baseline_df.groupby('Test').agg({
        'Date': 'nunique',
        'Cost': 'sum',
        'Clicks': 'sum',
        'Conversions': 'sum',
        'ConversionValue': 'sum',
        'Impressions': 'sum',
        'ROAS': 'mean'
    }).reset_index()
    
    test_summary = test_df.groupby('Test').agg({
        'Date': 'nunique',
        'Cost': 'sum',
        'Clicks': 'sum',
        'Conversions': 'sum',
        'ConversionValue': 'sum',
        'Impressions': 'sum',
        'ROAS': 'mean'
    }).reset_index()
    
    # Statistical tests
    daily_test = test_df.groupby(["Date", "Test"], as_index=False)[["ConversionValue", "Conversions"]].sum()
    test_pivot_value = daily_test.pivot(index="Date", columns="Test", values="ConversionValue").fillna(0)
    test_pivot_conv = daily_test.pivot(index="Date", columns="Test", values="Conversions").fillna(0)
    
    def welch_t(pivot_df):
        if "Control Group" not in pivot_df or "Test Group 1" not in pivot_df:
            return None, None
        control_series = pivot_df["Control Group"].astype(float)
        test_series = pivot_df["Test Group 1"].astype(float)
        if control_series.count() < 2 or test_series.count() < 2:
            return None, None
        return stats.ttest_ind(test_series, control_series, equal_var=False, nan_policy="omit")
    
    rev_t, rev_p = welch_t(test_pivot_value)
    conv_t, conv_p = welch_t(test_pivot_conv)
    
    def bayesian_summary(pivot_df):
        result = {"prob": None, "ci_low": None, "ci_high": None, "significant": False, "direction": None}
        if "Control Group" not in pivot_df or "Test Group 1" not in pivot_df:
            return result
        control_vals = pivot_df["Control Group"].dropna().astype(float)
        test_vals = pivot_df["Test Group 1"].dropna().astype(float)
        if len(control_vals) < 2 or len(test_vals) < 2:
            return result
        diff_mean = test_vals.mean() - control_vals.mean()
        pooled_var = test_vals.var(ddof=1) / len(test_vals) + control_vals.var(ddof=1) / len(control_vals)
        if pooled_var <= 0 or np.isnan(pooled_var):
            return result
        diff_std = np.sqrt(pooled_var)
        if diff_std == 0 or np.isnan(diff_std):
            return result
        prob = 1 - stats.norm.cdf(0, loc=diff_mean, scale=diff_std)
        ci_low, ci_high = stats.norm.interval(0.95, loc=diff_mean, scale=diff_std)
        days = min(len(control_vals), len(test_vals))
        result.update({
            "prob": prob,
            "ci_low": ci_low * days,
            "ci_high": ci_high * days,
            "significant": ci_low > 0 or ci_high < 0,
            "direction": "Test > Control" if diff_mean >= 0 else "Test < Control"
        })
        return result
    
    bayes_rev = bayesian_summary(test_pivot_value)
    bayes_conv = bayesian_summary(test_pivot_conv)
    
    if rev_t is not None and rev_p is not None:
        print(f"  • Revenue Welch t-test: t={rev_t:.2f}, p={rev_p:.4f}")
    if conv_t is not None and conv_p is not None:
        print(f"  • Conversions Welch t-test: t={conv_t:.2f}, p={conv_p:.4f}")
    
    if bayes_rev["prob"] is not None:
        print(f"  • Revenue Bayesian: P(Test > Control)={bayes_rev['prob']:.3f}, 95% CI=[{bayes_rev['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}]")
    if bayes_conv["prob"] is not None:
        print(f"  • Conversions Bayesian: P(Test > Control)={bayes_conv['prob']:.3f}, 95% CI=[{bayes_conv['ci_low']:,.2f}, {bayes_conv['ci_high']:,.2f}]\n")
    
    # Generate plots
    print("STEP 3: Generating visualizations...\n")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Aggregate daily data for timeseries (all metrics)
    baseline_daily = baseline_df.groupby(['Date', 'Test']).agg({
        'ConversionValue': 'sum',
        'Conversions': 'sum',
        'Cost': 'sum',
        'Clicks': 'sum',
        'Impressions': 'sum'
    }).reset_index()
    baseline_daily['ROAS'] = baseline_daily['ConversionValue'] / baseline_daily['Cost'].clip(lower=1)
    
    test_daily = test_df.groupby(['Date', 'Test']).agg({
        'ConversionValue': 'sum',
        'Conversions': 'sum',
        'Cost': 'sum',
        'Clicks': 'sum',
        'Impressions': 'sum'
    }).reset_index()
    test_daily['ROAS'] = test_daily['ConversionValue'] / test_daily['Cost'].clip(lower=1)
    
    # Plot 1: Google Ads Bar Chart (all 6 metrics - Baseline vs Test for Control vs Test groups)
    fig1, axes = plt.subplots(2, 3, figsize=(18, 10))
    axes = axes.flatten()
    
    # Prepare bar chart data
    base_control = baseline_summary[baseline_summary['Test'] == 'Control Group'].iloc[0]
    base_test_group = baseline_summary[baseline_summary['Test'] == 'Test Group 1'].iloc[0]
    test_control = test_summary[test_summary['Test'] == 'Control Group'].iloc[0]
    test_test_group = test_summary[test_summary['Test'] == 'Test Group 1'].iloc[0]
    
    # All 6 metrics for bar chart
    metrics_for_bars = [
        ("Conversions", "Conversions", base_control['Conversions'], test_control['Conversions'], 
         base_test_group['Conversions'], test_test_group['Conversions']),
        ("ConversionValue", "Conversion Value ($)", base_control['ConversionValue'], test_control['ConversionValue'],
         base_test_group['ConversionValue'], test_test_group['ConversionValue']),
        ("Cost", "Cost ($)", base_control['Cost'], test_control['Cost'],
         base_test_group['Cost'], test_test_group['Cost']),
        ("Clicks", "Clicks", base_control['Clicks'], test_control['Clicks'],
         base_test_group['Clicks'], test_test_group['Clicks']),
        ("Impressions", "Impressions", base_control['Impressions'], test_control['Impressions'],
         base_test_group['Impressions'], test_test_group['Impressions']),
        ("ROAS", "ROAS", base_control['ROAS'], test_control['ROAS'],
         base_test_group['ROAS'], test_test_group['ROAS']),
    ]
    
    for idx, (metric_key, metric_label, base_ctrl_val, test_ctrl_val, base_test_val, test_test_val) in enumerate(metrics_for_bars):
        ax = axes[idx]
        
        bar_data = pd.DataFrame({
            'Control Group': [base_ctrl_val, test_ctrl_val],
            'Test Group 1': [base_test_val, test_test_val]
        }, index=['Baseline', 'Test'])
        
        bar_data.plot(kind='bar', ax=ax, color=['#3498db', '#e74c3c'], width=0.7)
        ax.set_title(f'{metric_label}', fontsize=10, fontweight='bold')
        ax.set_ylabel('Value', fontsize=9)
        ax.set_xlabel('Period', fontsize=9)
        ax.legend(title='Group', fontsize=8)
        ax.grid(axis='y', alpha=0.3)
        ax.tick_params(axis='x', rotation=0, labelsize=8)
        ax.tick_params(axis='y', labelsize=8)
    
    plt.tight_layout()
    plot_file_1 = os.path.join(plots_dir, f"03_{client_slug}_GOOGLEADS_BAR_CHART_{timestamp}.png")
    plt.savefig(plot_file_1, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  ✓ Google Ads Bar Chart (6 metrics) saved: {os.path.basename(plot_file_1)}")
    
    # Plot 2: Google Ads Timeseries (all 6 metrics - Baseline then Test - no overlap)
    # Create sequential date order (baseline first, then test)
    baseline_daily = baseline_daily.sort_values('Date')
    test_daily = test_daily.sort_values('Date')
    
    # Get unique dates for baseline and test
    baseline_unique_dates = sorted(baseline_daily['Date'].dropna().unique())
    test_unique_dates = sorted(test_daily['Date'].dropna().unique())
    
    # Create mapping for sequential x-axis
    baseline_mapping = {dt: idx for idx, dt in enumerate(baseline_unique_dates)}
    test_mapping = {dt: idx + len(baseline_unique_dates) for idx, dt in enumerate(test_unique_dates)}
    
    baseline_daily['PlotOrder'] = baseline_daily['Date'].map(baseline_mapping)
    test_daily['PlotOrder'] = test_daily['Date'].map(test_mapping)
    
    # Create 2x3 grid for 6 metrics timeseries
    fig2, axes = plt.subplots(2, 3, figsize=(18, 10))
    axes = axes.flatten()
    
    # All 6 metrics for timeseries
    timeseries_metrics = [
        ("Conversions", "Conversions"),
        ("ConversionValue", "Conversion Value ($)"),
        ("Cost", "Cost ($)"),
        ("Clicks", "Clicks"),
        ("Impressions", "Impressions"),
        ("ROAS", "ROAS"),
    ]
    
    for idx, (metric_key, metric_label) in enumerate(timeseries_metrics):
        ax = axes[idx]
        
        for test_group in ['Control Group', 'Test Group 1']:
            base_group = baseline_daily[baseline_daily['Test'] == test_group].sort_values('PlotOrder')
            test_group_data = test_daily[test_daily['Test'] == test_group].sort_values('PlotOrder')
            
            ax.plot(base_group['PlotOrder'], base_group[metric_key], 
                   label=f'{test_group} (Baseline)', linestyle='--', linewidth=2, alpha=0.7)
            ax.plot(test_group_data['PlotOrder'], test_group_data[metric_key], 
                   label=f'{test_group} (Test)', linestyle='-', linewidth=2)
        
        # Add vertical line to separate baseline and test
        ax.axvline(x=len(baseline_unique_dates)-0.5, color='gray', linestyle=':', linewidth=1, alpha=0.5)
        ax.set_xlabel('Day Index (Baseline → Test)', fontsize=9)
        ax.set_ylabel(metric_label, fontsize=9)
        ax.set_title(f'{metric_label}\nBaseline: {baseline_start_date.strftime("%b %d")} to {baseline_end_date.strftime("%b %d")} | Test: {test_start_date.strftime("%b %d")} to {test_end_date.strftime("%b %d")}', 
                     fontweight='bold', fontsize=9)
        ax.legend(loc='best', fontsize=7)
        ax.grid(True, alpha=0.3)
        ax.tick_params(axis='x', labelsize=8)
        ax.tick_params(axis='y', labelsize=8)
    
    plt.tight_layout()
    plot_file_2 = os.path.join(plots_dir, f"03_{client_slug}_GOOGLEADS_TIMESERIES_{timestamp}.png")
    plt.savefig(plot_file_2, dpi=150, bbox_inches='tight')
    plt.close()
    
    print(f"  ✓ Google Ads Timeseries (6 metrics) saved: {os.path.basename(plot_file_2)}\n")
    
    # Generate report
    print("STEP 4: Generating Google Ads monitoring report...\n")
    
    base_control = baseline_summary[baseline_summary['Test'] == 'Control Group']
    base_test_group = baseline_summary[baseline_summary['Test'] == 'Test Group 1']
    test_control = test_summary[test_summary['Test'] == 'Control Group']
    test_test_group = test_summary[test_summary['Test'] == 'Test Group 1']
    
    report_text = f"""================================================================================
PRODUCT-BASED CATALOG TEST MONITORING REPORT - {client_name} (GOOGLE ADS)
================================================================================

TEST CONFIGURATION
  • Baseline Period: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')} (3 months)
  • Test Period: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')} (3 months)
  • Data Source: Google Ads API
  • Account ID: {ga_account_id}

PERFORMANCE SUMMARY

Baseline Period:
  Control Group:
    • Total Cost: ${base_control['Cost'].values[0]:,.0f}
    • Total Conversions: {base_control['Conversions'].values[0]:,.0f}
    • Conversion Value: ${base_control['ConversionValue'].values[0]:,.0f}
    • ROAS: {base_control['ROAS'].values[0]:.2f}x

  Test Group 1:
    • Total Cost: ${base_test_group['Cost'].values[0]:,.0f}
    • Total Conversions: {base_test_group['Conversions'].values[0]:,.0f}
    • Conversion Value: ${base_test_group['ConversionValue'].values[0]:,.0f}
    • ROAS: {base_test_group['ROAS'].values[0]:.2f}x

Test Period:
  Control Group:
    • Total Cost: ${test_control['Cost'].values[0]:,.0f}
    • Total Conversions: {test_control['Conversions'].values[0]:,.0f}
    • Conversion Value: ${test_control['ConversionValue'].values[0]:,.0f}
    • ROAS: {test_control['ROAS'].values[0]:.2f}x

  Test Group 1:
    • Total Cost: ${test_test_group['Cost'].values[0]:,.0f}
    • Total Conversions: {test_test_group['Conversions'].values[0]:,.0f}
    • Conversion Value: ${test_test_group['ConversionValue'].values[0]:,.0f}
    • ROAS: {test_test_group['ROAS'].values[0]:.2f}x

FREQUENTIST SIGNIFICANCE (TEST PERIOD)
"""
    
    if rev_t is not None and rev_p is not None:
        report_text += f"  • Revenue Welch t-test: t={rev_t:.2f}, p={rev_p:.4f}\n"
    if conv_t is not None and conv_p is not None:
        report_text += f"  • Conversions Welch t-test: t={conv_t:.2f}, p={conv_p:.4f}\n"
    
    report_text += "\nBAYESIAN SUMMARY (TEST PERIOD)\n"
    if bayes_rev["prob"] is not None:
        report_text += f"  • Revenue: P(Test > Control)={bayes_rev['prob']:.3f}, 95% CI=[{bayes_rev['ci_low']:,.2f}, {bayes_rev['ci_high']:,.2f}] ({'SIGNIFICANT' if bayes_rev['significant'] else 'not significant'}, {bayes_rev['direction']})\n"
    if bayes_conv["prob"] is not None:
        report_text += f"  • Conversions: P(Test > Control)={bayes_conv['prob']:.3f}, 95% CI=[{bayes_conv['ci_low']:,.2f}, {bayes_conv['ci_high']:,.2f}] ({'SIGNIFICANT' if bayes_conv['significant'] else 'not significant'}, {bayes_conv['direction']})\n"
    
    report_text += f"""
================================================================================
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Data Source: {'Real Google Ads API Data' if use_real_data else 'Mock Data (API unavailable)'}
================================================================================
"""
    
    report_filename = f"03_{client_slug}_GOOGLEADS_MONITORING_REPORT_{timestamp}.txt"
    report_path = os.path.join(reports_dir, report_filename)
    
    with open(report_path, 'w') as f:
        f.write(report_text)
    
    print(f"  ✓ Report saved: {report_filename}\n")

##############################################################################
# MAIN FUNCTION
##############################################################################

def process_client(client_info):
    """Process a single client through the unified pipeline"""
    global client_name, client_slug, ga4id, ga_account_id, customer_id
    global output_dir, royalpoools_dir, csvs_dir, reports_dir, plots_dir, state_lists_dir, country_filter
    global start_date, end_date, baseline_start_date, baseline_end_date, test_start_date, test_end_date
    global script_start_time, test_name
    
    from google.api_core import exceptions as api_exceptions
    
    try:
        # Set client-specific global variables
        client_name = client_info["name"]
        ga4id = client_info.get("ga4")
        google_account_id = client_info.get("google_account_id")
        
        # Require at least one ID (GA4 or Google Ads)
        if not ga4id and not google_account_id:
            print(f"⚠️  SKIPPING: {client_name} - No GA4 Property ID or Google Ads Account ID configured\n")
            return False
        
        # Create client slug for filenames
        client_slug = client_name.replace(' ', '_').replace('.', '').replace('-', '_').upper()
        test_name = "State-Based Catalog Split"
        
        # Set country filter (default to "United States", override for Canada-based clients)
        if "HockeyMonkey CA" in client_name or "CA" in client_name:
            country_filter = "Canada"
        else:
            country_filter = "United States"
        
        # Set Google Ads IDs
        ga_account_id = google_account_id if google_account_id else ""
        customer_id = ga_account_id
        
        # Set up client-specific directories
        output_dir = r"C:\Users\User\Documents\GeoStatbidPython"
        royalpoools_dir = os.path.join(output_dir, f"{client_slug}_report")
        csvs_dir = os.path.join(royalpoools_dir, "csvs")
        reports_dir = os.path.join(royalpoools_dir, "reports")
        plots_dir = os.path.join(royalpoools_dir, "plots")
        state_lists_dir = os.path.join(royalpoools_dir, "state_lists")
        
        for directory in [csvs_dir, reports_dir, plots_dir, state_lists_dir]:
            os.makedirs(directory, exist_ok=True)
        
        # Set dates
        end_date = date(2024, 10, 28) - timedelta(days=1)
        start_date = end_date - relativedelta(months=6)
        split_point = end_date - relativedelta(months=3)
        baseline_start_date = start_date
        baseline_end_date = split_point - timedelta(days=1)
        test_start_date = split_point
        test_end_date = end_date
        
        script_start_time = datetime.now()
        
        print("\n" + "="*80)
        print(f"UNIFIED STATE-BASED CATALOG PIPELINE - {client_name}")
        print("="*80)
        print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\n")
        print(f"Data Period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')} (6 months)")
        print(f"Baseline: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')} (3 months)")
        print(f"Test: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')} (3 months)\n")
        if ga4id:
            print(f"GA4 Property ID: {ga4id}")
        else:
            print("GA4 Property ID: Not configured (Google Ads only)")
        
        if google_account_id:
            print(f"Google Ads Account ID: {google_account_id}\n")
        else:
            print("Google Ads Account ID: Not configured (GA4 only)\n")
        
        state_split = None
        split_path = None
        outlier_notes = None
        ga4_results = None
        balance_score = None
        
        # Part 1: Generate state split (only if GA4 available)
        if ga4id:
            # Authenticate
            print("Authenticating with GA4 API...")
            client = ga4_authenticate()
            print("✓ Authentication successful\n")
            
            # Generate state split
            state_split, split_path, outlier_notes = generate_state_split(client)
            
            # Part 2: GA4 monitoring
            ga4_results = run_ga4_monitoring(client, state_split, outlier_notes)
            balance_score = ga4_results['balance_score']
        else:
            print("⚠️  Skipping GA4 pipeline (no GA4 Property ID configured)\n")
        
        # Part 3: Google Ads monitoring (only if Google Ads ID available)
        if google_account_id:
            if state_split is None:
                # If no GA4 split available, create a minimal split structure for Google Ads
                # This is a fallback when only Google Ads is available
                print("⚠️  Note: Running Google Ads monitoring without GA4 state split\n")
                # Create a dummy split structure (Google Ads monitoring will handle campaign-based split)
                # Set state_split to empty DataFrame so Google Ads can do its own campaign-based split
                state_split = pd.DataFrame(columns=['State', 'Test', 'Revenue', 'Purchases'])
            
            run_google_ads_monitoring(state_split)
        else:
            print("⚠️  Skipping Google Ads pipeline (no Google Ads Account ID configured)\n")
        
        # Optional Slack notification (only if GA4 results available)
        try:
            slack_destination = None  # Can be configured per client if needed
            if send_slack_update and ga4_results:
                headline = f"*{client_name} | Product Feed Title Test*"
                summary_lines = [
                    f"Balance Score {balance_score:.2f}% (ΔRev {ga4_results['revenue_diff']:.2f}%, ΔPurch {ga4_results['purch_diff']:.2f}%)",
                    f"Revenue Lift: Control {ga4_results['control_revenue_lift']:+.2f}% · Test {ga4_results['test_revenue_lift']:+.2f}% "
                    f"(Δ {ga4_results['test_revenue_lift'] - ga4_results['control_revenue_lift']:+.2f}%)",
                    f"Purchases Lift: Control {ga4_results['control_purchase_lift']:+.2f}% · Test {ga4_results['test_purchase_lift']:+.2f}% "
                    f"(Δ {ga4_results['test_purchase_lift'] - ga4_results['control_purchase_lift']:+.2f}%)",
                ]

                excluded_products_list = []
                excluded_revenue_total = 0
                excluded_purchases_total = 0
                entity_plural = "purchases"
                if ga4_results.get('outlier_notes') and ga4_results['outlier_notes'].get('excluded_products'):
                    excluded_products_list = ga4_results['outlier_notes']['excluded_products']
                    excluded_revenue_total = ga4_results['outlier_notes'].get('excluded_revenue', 0)
                    excluded_purchases_total = ga4_results['outlier_notes'].get('excluded_purchases', 0)

                if excluded_products_list:
                    summary_lines.append(
                        f"Outliers removed: {len(excluded_products_list)} "
                        f"(−${excluded_revenue_total:,.0f} revenue, −{excluded_purchases_total:,.0f} {entity_plural})"
                    )

                revenue_p_value = ga4_results.get('revenue_p_value')
                revenue_t_stat = ga4_results.get('revenue_t_stat')
                if revenue_p_value is not None and not np.isnan(revenue_p_value):
                    rev_direction = "Test > Control" if (revenue_t_stat or 0) > 0 else "Test < Control"
                    rev_status = "SIGNIFICANT" if revenue_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Revenue t-test: p={revenue_p_value:.4f} ({rev_status}, {rev_direction})"
                    )
                
                purchase_p_value = ga4_results.get('purchase_p_value')
                purchase_t_stat = ga4_results.get('purchase_t_stat')
                if purchase_p_value is not None and not np.isnan(purchase_p_value):
                    pur_direction = "Test > Control" if (purchase_t_stat or 0) > 0 else "Test < Control"
                    pur_status = "SIGNIFICANT" if purchase_p_value < 0.05 else "ns"
                    summary_lines.append(
                        f"Purchases t-test: p={purchase_p_value:.4f} ({pur_status}, {pur_direction})"
                    )

                revenue_bayes_prob_val = ga4_results.get('revenue_bayes_prob')
                revenue_bayes_sig_val = ga4_results.get('revenue_bayes_significant')
                revenue_bayes_dir_val = ga4_results.get('revenue_bayes_direction')
                revenue_bayes_ci_lower_val = ga4_results.get('revenue_bayes_ci_lower')
                revenue_bayes_ci_upper_val = ga4_results.get('revenue_bayes_ci_upper')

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

                purchase_bayes_prob_val = ga4_results.get('purchase_bayes_prob')
                purchase_bayes_sig_val = ga4_results.get('purchase_bayes_significant')
                purchase_bayes_dir_val = ga4_results.get('purchase_bayes_direction')
                purchase_bayes_ci_lower_val = ga4_results.get('purchase_bayes_ci_lower')
                purchase_bayes_ci_upper_val = ga4_results.get('purchase_bayes_ci_upper')

                if purchase_bayes_prob_val is not None:
                    bayes_status = "SIGNIFICANT" if purchase_bayes_sig_val else "ns"
                    bayes_direction = purchase_bayes_dir_val or "N/A"
                    ci_text = ""
                    if None not in (purchase_bayes_ci_lower_val, purchase_bayes_ci_upper_val):
                        ci_text = (
                            f" [{purchase_bayes_ci_lower_val:,.2f}, {purchase_bayes_ci_upper_val:,.2f}]"
                        )
                    summary_lines.append(
                        f"Purchases Bayesian: P(Test>Control)={purchase_bayes_prob_val:.3f} "
                        f"({bayes_status}, {bayes_direction}){ci_text}"
                    )

                attachments = []
                if ga4_results.get('plot_file_1') and os.path.exists(ga4_results['plot_file_1']):
                    attachments.append(Path(ga4_results['plot_file_1']))
                if ga4_results.get('plot_file_2') and os.path.exists(ga4_results['plot_file_2']):
                    attachments.append(Path(ga4_results['plot_file_2']))
                if ga4_results.get('report_file') and os.path.exists(ga4_results['report_file']):
                    attachments.append(Path(ga4_results['report_file']))

                send_slack_update(
                    header=headline,
                    details=summary_lines,
                    channel=slack_destination,
                    file_paths=attachments,
                )
        except Exception as exc:  # noqa: BLE001
            print(f"⚠️  Slack notification failed: {exc}")
        
        # Final summary
        script_end_time = datetime.now()
        elapsed_time = (script_end_time - script_start_time).total_seconds() / 60
        
        print("\n" + "="*80)
        print("UNIFIED PIPELINE COMPLETE")
        print("="*80)
        print(f"Completed: {script_end_time.strftime('%B %d, %Y %H:%M:%S')}")
        print(f"Total Time: {elapsed_time:.1f} minutes")
        if balance_score is not None:
            print(f"Balance Score: {balance_score:.2f}%")
        print(f"\nOutputs saved to:")
        print(f"  • CSVs: {csvs_dir}")
        print(f"  • Reports: {reports_dir}")
        print(f"  • Plots: {plots_dir}")
        print(f"  • State Lists: {state_lists_dir}\n")
        
        return True
        
    except api_exceptions.PermissionDenied as e:
        print(f"\n✗ PERMISSION DENIED: {client_name}")
        print(f"  Error: User does not have sufficient permissions for GA4 Property ID {ga4id}")
        print(f"  Details: {str(e)}\n")
        return False
    except Exception as e:
        print(f"\n✗ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run the unified pipeline for all clients"""
    from google.api_core import exceptions as api_exceptions
    
    overall_start = datetime.now()
    
    print("\n" + "="*100)
    print("UNIFIED PRODUCT PIPELINE BATCH - MULTI-CLIENT")
    print("="*100)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(CLIENTS_LIST)}\n")
    
    successful = []
    failed = []
    
    for idx, client_info in enumerate(CLIENTS_LIST, 1):
        client_name_current = client_info["name"]
        print("\n" + "="*100)
        print(f"CLIENT {idx}/{len(CLIENTS_LIST)} ({idx/len(CLIENTS_LIST)*100:.1f}% COMPLETE)")
        print(f"PROCESSING: {client_name_current}")
        print("="*100)
        
        client_start = datetime.now()
        
        try:
            success = process_client(client_info)
            if success:
                successful.append(client_name_current)
                elapsed = (datetime.now() - client_start).total_seconds()
                print(f"✓ {client_name_current} COMPLETED successfully!")
                print(f"  Time taken: {elapsed:.1f}s\n")
            else:
                failed.append(client_name_current)
                elapsed = (datetime.now() - client_start).total_seconds()
                print(f"✗ {client_name_current} FAILED or SKIPPED")
                print(f"  Time taken: {elapsed:.1f}s\n")
        except Exception as e:
            failed.append(client_name_current)
            elapsed = (datetime.now() - client_start).total_seconds()
            print(f"✗ ERROR processing {client_name_current}: {str(e)}")
            print(f"  Time taken: {elapsed:.1f}s\n")
            import traceback
            traceback.print_exc()
    
    overall_elapsed = (datetime.now() - overall_start).total_seconds() / 60
    
    print("\n" + "="*100)
    print("BATCH COMPLETE")
    print("="*100)
    print(f"Total time: {overall_elapsed:.1f} minutes")
    print(f"Successful: {len(successful)}/{len(CLIENTS_LIST)}")
    print(f"Failed: {len(failed)}/{len(CLIENTS_LIST)}\n")
    
    if successful:
        print("Successful clients:")
        for name in successful:
            print(f"  ✓ {name}")
    
    if failed:
        print("\nFailed clients:")
        for name in failed:
            print(f"  ✗ {name}")
    print()

if __name__ == "__main__":
    main()

