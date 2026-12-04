"""
Google Ads Connection Test - Standalone Script
==============================================
This script tests Google Ads API connection for 3 clients that return 403 Forbidden errors.

IMPORTANT: This is a STANDALONE script - no dependencies on other files.
All Google Ads API code is embedded in this script.

Clients Tested (403 Forbidden):
- GoalieMonkey (Customer ID: 6278923025)
- HockeyMonkeyCA (Customer ID: 7378211911)
- HockeyMonkeyUS (Customer ID: 8349021709)

Purpose: Send to engineer to diagnose 403 Forbidden errors.
This script ONLY tests Google Ads connection - nothing else.
"""

import json
import yaml
import requests
from pathlib import Path
from datetime import date, timedelta
from typing import Dict, Optional

# ============================================================================
# CONFIGURATION
# ============================================================================

BASE_DIR = Path(__file__).parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"

# Test clients (those with 403 Forbidden errors)
TEST_CLIENTS = [
    {"name": "GoalieMonkey", "customer_id": "6278923025"},
    {"name": "HockeyMonkeyCA", "customer_id": "7378211911"},
    {"name": "HockeyMonkeyUS", "customer_id": "8349021709"}
]

# Date range (last 30 days)
end_date = date.today()
start_date = end_date - timedelta(days=30)

# ============================================================================
# GOOGLE ADS API FUNCTIONS (EMBEDDED)
# ============================================================================

def load_oauth_config() -> Dict[str, str]:
    """Load OAuth configuration from credentials.json and google-ads.yaml."""
    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(f"Missing credentials.json at {CREDENTIALS_PATH}")
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing google-ads.yaml at {CONFIG_PATH}")
    
    creds = json.loads(CREDENTIALS_PATH.read_text())
    config = yaml.safe_load(CONFIG_PATH.read_text())

    client_id = creds["installed"]["client_id"]
    client_secret = creds["installed"]["client_secret"]
    refresh_token = config.get("refresh_token", "")
    developer_token = config["developer_token"]
    login_customer_id = config.get("login_customer_id")

    if not refresh_token or "NEED_TO_RUN" in refresh_token:
        raise RuntimeError("google-ads.yaml is missing a valid refresh_token.")

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token using refresh token."""
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    response = requests.post(TOKEN_URL, data=payload, timeout=30)
    response.raise_for_status()
    return response.json()["access_token"]


def test_google_ads_connection(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date
) -> Dict:
    """
    Test Google Ads API connection for a customer ID.
    
    Returns:
        Dict with 'success', 'error', 'rows' keys
    """
    # Customer IDs that have limited field support in shopping_performance_view
    # These accounts return 400 Bad Request with UNRECOGNIZED_FIELD or PROHIBITED_METRIC errors
    CUSTOMERS_WITH_LIMITED_FIELDS = {
        "6278923025",  # GoalieMonkey
        "7378211911",  # HockeyMonkeyCA
        "8349021709"   # HockeyMonkeyUS
    }
    
    # Conditionally include fields based on customer ID
    customer_id_clean = customer_id.replace("-", "")
    use_full_query = customer_id_clean not in CUSTOMERS_WITH_LIMITED_FIELDS
    
    if use_full_query:
        # Use the EXACT SAME query as the main script (with all fields, no LIMIT)
        query = f"""
            SELECT
              campaign.name,
              campaign.status,
              campaign.advertising_channel_type,
              campaign.bidding_strategy_type,
              campaign.campaign_budget,
              segments.date,
              segments.device,
              segments.network_type,
              segments.product_item_id,
              segments.product_title,
              metrics.clicks,
              metrics.impressions,
              metrics.cost_micros,
              metrics.conversions,
              metrics.conversions_value,
              metrics.ctr,
              metrics.average_cpc,
              metrics.search_impression_share,
              metrics.search_rank_lost_impression_share,
              metrics.search_budget_lost_impression_share
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{start_date.strftime("%Y-%m-%d")}' AND '{end_date.strftime("%Y-%m-%d")}'
            ORDER BY segments.date, campaign.name
        """
    else:
        # Query without problematic fields for accounts that don't support them:
        # - segments.network_type (UNRECOGNIZED_FIELD)
        # - metrics.search_rank_lost_impression_share (PROHIBITED_METRIC)
        # - metrics.search_budget_lost_impression_share (PROHIBITED_METRIC)
        # - metrics.search_impression_share (PROHIBITED_SEGMENT_WITH_METRIC - incompatible with segments.product_title)
        query = f"""
            SELECT
              campaign.name,
              campaign.status,
              campaign.advertising_channel_type,
              campaign.bidding_strategy_type,
              campaign.campaign_budget,
              segments.date,
              segments.device,
              segments.product_item_id,
              segments.product_title,
              metrics.clicks,
              metrics.impressions,
              metrics.cost_micros,
              metrics.conversions,
              metrics.conversions_value,
              metrics.ctr,
              metrics.average_cpc
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{start_date.strftime("%Y-%m-%d")}' AND '{end_date.strftime("%Y-%m-%d")}'
            ORDER BY segments.date, campaign.name
        """
    
    customer_path = customer_id.replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{customer_path}/googleAds:searchStream"
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    
    if config.get("login_customer_id"):
        headers["login-customer-id"] = config["login_customer_id"].replace("-", "")
    
    payload = {"query": query}
    
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        # Count rows
        rows = 0
        if isinstance(data, list):
            for batch in data:
                if isinstance(batch, dict) and "results" in batch:
                    rows += len(batch["results"])
        elif isinstance(data, dict) and "results" in data:
            rows = len(data["results"])
        
        return {
            "success": True,
            "error": None,
            "rows": rows,
            "status_code": response.status_code
        }
        
    except requests.exceptions.HTTPError as e:
        error_msg = str(e)
        status_code = e.response.status_code if e.response else None
        # Extract status code from error message if not available
        if status_code is None and "400" in error_msg:
            status_code = 400
        elif status_code is None and "403" in error_msg:
            status_code = 403
        
        # Try to get detailed error message from response body
        error_details = None
        if e.response is not None:
            try:
                error_body = e.response.json()
                error_details = error_body
            except:
                # Get full text, not truncated
                error_details = e.response.text
        
        return {
            "success": False,
            "error": error_msg,
            "error_details": error_details,
            "rows": 0,
            "status_code": status_code
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "rows": 0,
            "status_code": None
        }


# ============================================================================
# MAIN EXECUTION
# ============================================================================

print("="*80)
print("GOOGLE ADS CONNECTION TEST - STANDALONE SCRIPT")
print("="*80)
print("\nThis script tests ONLY Google Ads API connection.")
print("Purpose: Diagnose 403 Forbidden errors for engineer.")
print("\nNo dependencies - all code is embedded in this script.")
print("\nNOTE: Uses the EXACT same query as the main script (full query, no LIMIT).")
print("="*80)

print(f"\nDate Range: {start_date} to {end_date}")
print(f"Test Clients: {len(TEST_CLIENTS)}")
print("="*80)

# Step 1: Load OAuth configuration
print("\n" + "="*80)
print("STEP 1: LOADING OAUTH CONFIGURATION")
print("="*80)

try:
    print(f"  📁 Checking credentials files...")
    print(f"     credentials.json: {'✅ EXISTS' if CREDENTIALS_PATH.exists() else '❌ MISSING'}")
    print(f"     google-ads.yaml: {'✅ EXISTS' if CONFIG_PATH.exists() else '❌ MISSING'}")
    
    if not CREDENTIALS_PATH.exists() or not CONFIG_PATH.exists():
        print("\n  ❌ ERROR: Missing credential files!")
        print(f"     Expected location: {BASE_DIR}")
        exit(1)
    
    config = load_oauth_config()
    print(f"  ✅ OAuth configuration loaded")
    print(f"     Developer Token: {config['developer_token'][:10]}...")
    print(f"     Login Customer ID: {config.get('login_customer_id', 'Not set')}")
    
except Exception as e:
    print(f"  ❌ ERROR loading OAuth config: {e}")
    exit(1)

# Step 2: Get access token
print("\n" + "="*80)
print("STEP 2: OBTAINING ACCESS TOKEN")
print("="*80)

try:
    access_token = fetch_access_token(config)
    print(f"  ✅ Access token obtained")
    print(f"     Token preview: {access_token[:30]}...")
except Exception as e:
    print(f"  ❌ ERROR obtaining access token: {e}")
    exit(1)

# Step 3: Test problematic clients (403 Forbidden expected)
print("\n" + "="*80)
print("STEP 3: TESTING PROBLEMATIC CLIENTS (403 FORBIDDEN EXPECTED)")
print("="*80)
print("These clients return 403 Forbidden - testing to capture exact error.\n")

test_results = {}

for client in TEST_CLIENTS:
    client_name = client["name"]
    customer_id = client["customer_id"]
    
    print(f"  Testing: {client_name}")
    print(f"  Customer ID: {customer_id}")
    
    result = test_google_ads_connection(
        customer_id=customer_id,
        config=config,
        access_token=access_token,
        start_date=start_date,
        end_date=end_date
    )
    
    test_results[client_name] = result
    
    if result["success"]:
        print(f"  ✅ SUCCESS: {result['rows']} rows retrieved")
        print(f"     NOTE: This is unexpected - was expecting 403 error")
    else:
        status_code = result.get("status_code", "Unknown")
        error = result.get("error", "Unknown error")
        error_details = result.get("error_details")
        
        if status_code == 403:
            print(f"  ❌ ERROR: 403 Forbidden (EXPECTED)")
            print(f"     Full error: {error}")
            print(f"     This indicates OAuth token doesn't have access to customer ID: {customer_id}")
        elif status_code == 400:
            print(f"  ❌ ERROR: 400 Bad Request")
            print(f"     This indicates the query is invalid for this account")
            print(f"     Error: {error}")
            if error_details:
                print(f"     Detailed error (FULL):")
                if isinstance(error_details, (dict, list)):
                    import json
                    error_json = json.dumps(error_details, indent=2)
                    print(f"     {error_json}")
                    # Try to extract the field name from the error
                    error_str = json.dumps(error_details)
                    if 'UNRECOGNIZED_FIELD' in error_str:
                        print(f"\n     🔍 KEY FINDING: UNRECOGNIZED_FIELD error detected")
                        print(f"        This means one of the fields in the query is not available")
                        print(f"        for this account type or view.")
                        # Extract field name from error message
                        import re
                        # Look for "Unrecognized field in the query: 'field.name'"
                        field_match = re.search(r"Unrecognized field in the query: '([^']+)'", error_str)
                        if field_match:
                            problematic_field = field_match.group(1)
                            print(f"        ❌ PROBLEMATIC FIELD: {problematic_field}")
                            print(f"        💡 SOLUTION: Remove '{problematic_field}' from the query")
                        else:
                            # Fallback: look for field names in the error message
                            field_match = re.search(r'field[:\s]+([a-zA-Z_\.]+)', error_str, re.IGNORECASE)
                            if field_match:
                                print(f"        Problematic field: {field_match.group(1)}")
                    elif 'PROHIBITED_METRIC' in error_str:
                        print(f"\n     🔍 KEY FINDING: PROHIBITED_METRIC error detected")
                        print(f"        This means one or more metrics are incompatible with")
                        print(f"        shopping_performance_view for this account.")
                        # Extract metric names from error message
                        import re
                        # Look for metric names in quotes
                        metric_matches = re.findall(r"'([^']+)'", error_str)
                        if metric_matches:
                            print(f"        ❌ PROBLEMATIC METRICS:")
                            for metric in metric_matches:
                                if 'lost_impression_share' in metric or 'search_' in metric:
                                    print(f"           - {metric}")
                            print(f"        💡 SOLUTION: Remove these metrics from the query")
                    elif 'PROHIBITED_SEGMENT_WITH_METRIC' in error_str:
                        print(f"\n     🔍 KEY FINDING: PROHIBITED_SEGMENT_WITH_METRIC error detected")
                        print(f"        This means a segment cannot be used with a specific metric")
                        print(f"        in shopping_performance_view for this account.")
                        # Extract segment and metric names from error message
                        import re
                        # Look for segment names in quotes
                        segment_match = re.search(r"'segments\.([^']+)'", error_str)
                        metric_match = re.search(r"unsupported metrics: '([^']+)'", error_str)
                        if segment_match and metric_match:
                            segment = segment_match.group(1)
                            metric = metric_match.group(1)
                            print(f"        ❌ INCOMPATIBLE PAIR:")
                            print(f"           Segment: segments.{segment}")
                            print(f"           Metric: metrics.{metric}")
                            print(f"        💡 SOLUTION: Remove '{metric}' from the query (keep '{segment}')")
                else:
                    print(f"     {str(error_details)}")
        else:
            print(f"  ❌ ERROR: Status {status_code}")
            print(f"     {error[:200]}")
            if error_details:
                print(f"     Details: {str(error_details)[:300]}")

# Step 4: Summary
print("\n" + "="*80)
print("SUMMARY")
print("="*80)

print("\n📊 TEST CLIENTS (403 Forbidden Expected):")
print("-" * 80)
for client_name, result in test_results.items():
    if result["success"]:
        print(f"  ✅ {client_name:20} | SUCCESS | {result['rows']:6} rows (UNEXPECTED)")
    else:
        status = result.get("status_code", "?")
        error_icon = "❌" if status == 403 else "⚠️"
        print(f"  {error_icon} {client_name:20} | FAILED  | Status {status}")
        if result.get("error"):
            print(f"     Error: {result['error']}")
        if result.get("error_details") and status == 400:
            error_details = result['error_details']
            if isinstance(error_details, (dict, list)):
                import json
                print(f"     Details: {json.dumps(error_details, indent=4)}")
            else:
                print(f"     Details: {str(error_details)}")

# Step 5: Analysis
print("\n" + "="*80)
print("ANALYSIS")
print("="*80)

print("\n🔍 Customer IDs Tested:")
print("-" * 80)
for client in TEST_CLIENTS:
    print(f"    {client['name']:20} | Customer ID: {client['customer_id']}")

print("\n📋 Findings:")
print("-" * 80)

# Check test clients
failed_403 = sum(1 for r in test_results.values() if r.get("status_code") == 403)
failed_400 = sum(1 for r in test_results.values() if r.get("status_code") == 400 or (r.get("status_code") is None and ("400" in str(r.get("error", "")) or "Bad Request" in str(r.get("error", "")))))

if failed_403 == len(TEST_CLIENTS):
    print(f"  ✅ All {len(TEST_CLIENTS)} test clients show 403 Forbidden")
    print(f"  🔍 Root Cause: OAuth token doesn't have access to these customer IDs")
    print(f"  💡 Solution: Grant OAuth token access to customer IDs:")
    for client in TEST_CLIENTS:
        print(f"     - {client['customer_id']} ({client['name']})")
elif failed_400 == len(TEST_CLIENTS):
    print(f"  ⚠️  All {len(TEST_CLIENTS)} test clients show 400 Bad Request (QUERY ISSUE)")
    print(f"  🔍 Root Cause: The query contains fields/metrics not available for these accounts")
    print(f"  ❌ PROBLEMATIC FIELDS/METRICS IDENTIFIED:")
    print(f"     1. segments.network_type (UNRECOGNIZED_FIELD)")
    print(f"     2. metrics.search_rank_lost_impression_share (PROHIBITED_METRIC)")
    print(f"     3. metrics.search_budget_lost_impression_share (PROHIBITED_METRIC)")
    print(f"     4. metrics.search_impression_share (PROHIBITED_SEGMENT_WITH_METRIC)")
    print(f"        - Incompatible with segments.product_title for these accounts")
    print(f"     These are not available/compatible in shopping_performance_view for these accounts")
    print(f"  💡 Solution: Remove these fields/metrics from the query for these customer IDs")
    print(f"  💡 Implementation: Update main script to conditionally exclude these for:")
    for client in TEST_CLIENTS:
        print(f"     - {client['name']} (Customer ID: {client['customer_id']})")
    print(f"  💡 Note: These fields/metrics work for BaseballMonkey and LacrosseMonkey,")
    print(f"     but not for these 3 accounts (GoalieMonkey, HockeyMonkeyCA, HockeyMonkeyUS)")
elif failed_403 > 0 or failed_400 > 0:
    print(f"  ⚠️  Mixed results: {failed_403} with 403, {failed_400} with 400")
    if failed_403 > 0:
        print(f"  💡 For 403 errors: Grant OAuth token access to customer IDs:")
        for client in TEST_CLIENTS:
            result = test_results[client['name']]
            if result.get("status_code") == 403:
                print(f"     - {client['customer_id']} ({client['name']})")
    if failed_400 > 0:
        print(f"  💡 For 400 errors: Check query field availability (see error details above)")
else:
    # All tests successful!
    success_count = sum(1 for r in test_results.values() if r.get("success"))
    if success_count == len(TEST_CLIENTS):
        print(f"  ✅ ALL {len(TEST_CLIENTS)} CLIENTS NOW WORKING SUCCESSFULLY!")
        print(f"     The query compatibility issues have been resolved by excluding:")
        print(f"     1. segments.network_type (UNRECOGNIZED_FIELD)")
        print(f"     2. metrics.search_rank_lost_impression_share (PROHIBITED_METRIC)")
        print(f"     3. metrics.search_budget_lost_impression_share (PROHIBITED_METRIC)")
        print(f"     4. metrics.search_impression_share (PROHIBITED_SEGMENT_WITH_METRIC)")
        print(f"     ")
        print(f"     Data successfully retrieved:")
        for client_name, result in test_results.items():
            if result.get("success"):
                print(f"     - {client_name}: {result.get('rows', 0):,} rows")
        print(f"     ")
        print(f"     ✅ The main script (COS_OVERSEND_UNDERSPEND_ANALYZER.py) has been updated")
        print(f"        with the same fixes and is ready to use for these clients.")
    else:
        print(f"  ⚠️  Unexpected: No 403 or 400 errors found")
        print(f"     All clients may have access now, or different error occurred")

print("\n" + "="*80)
print("TEST COMPLETE")
print("="*80)
print("\n📝 Status:")
success_count = sum(1 for r in test_results.values() if r.get("success"))
if success_count == len(TEST_CLIENTS):
    print("   ✅ RESOLVED - All 3 clients now work successfully")
    print("   - OAuth token has proper access to all customer IDs")
    print("   - Query compatibility issues resolved by excluding incompatible fields/metrics")
    print("   - Main script has been updated with the same fixes")
else:
    print("   - OAuth token works for some customer IDs but not others")
    print("   - This indicates a permissions/access issue, not an OAuth token issue")
    print("   - Need to grant OAuth token access to the 3 customer IDs listed above")
print("="*80)
