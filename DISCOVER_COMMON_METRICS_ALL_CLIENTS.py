"""
Discover metrics that are available in common across all clients
Find metrics that exist in at least 26/28 clients (excluding 2 inactive)
Focus on ecommerce/product-related metrics like purchases and revenue
"""

import os
import pickle
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
    GetMetadataRequest
)
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

# All clients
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

# Authentication function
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

# Date range - last 90 days
end_date = datetime.now() - timedelta(days=1)
start_date = end_date - timedelta(days=90)
date_range = DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))

def test_metric_has_data(client, property_id, metric_name, date_range):
    """Quick test if metric exists and has data"""
    try:
        # Try with itemName dimension first (for ecommerce metrics)
        try:
            request = RunReportRequest(
                property=f"properties/{property_id}",
                dimensions=[Dimension(name="itemName")],
                metrics=[Metric(name=metric_name)],
                date_ranges=[date_range],
                limit=1
            )
            response = client.run_report(request)
            if response.rows:
                for row in response.rows:
                    metric_val = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                    if metric_val > 0:
                        return True
        except:
            # If itemName doesn't work, try with date dimension
            pass
        
        # Try with date dimension (works for most metrics)
        request = RunReportRequest(
            property=f"properties/{property_id}",
            dimensions=[Dimension(name="date")],
            metrics=[Metric(name=metric_name)],
            date_ranges=[date_range],
            limit=1
        )
        response = client.run_report(request)
        
        if response.rows:
            # Check if we have actual non-zero data
            for row in response.rows:
                metric_val = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                if metric_val > 0:
                    return True
        return False
    except Exception:
        # Metric doesn't exist or is invalid
        return False

def main():
    """Main execution"""
    print("="*80)
    print("DISCOVERING COMMON METRICS ACROSS ALL CLIENTS")
    print("="*80)
    print(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}")
    print(f"Total Clients: {len(CLIENTS)}")
    print(f"Target: Metrics available in at least 26/28 clients")
    print("="*80)
    print()
    
    # Authenticate
    print("Authenticating with GA4...")
    client = ga4_authenticate()
    print("✓ Authenticated\n")
    
    # Get metadata from first client (assume similar structure)
    print("Fetching metric metadata from first client...")
    try:
        metadata = client.get_metadata(name=f"properties/{CLIENTS[0]['ga4']}/metadata")
        all_metrics = [metric.api_name for metric in metadata.metrics]
        print(f"✓ Found {len(all_metrics)} total metrics in metadata\n")
    except Exception as e:
        print(f"✗ Error fetching metadata: {e}")
        return
    
    # Test each metric across all clients
    print("Testing metrics across all clients...")
    print(f"Total tests: {len(all_metrics)} metrics × {len(CLIENTS)} clients = {len(all_metrics) * len(CLIENTS)} API calls")
    print("This will take several minutes...\n")
    
    metric_results = {}
    total_tests = len(all_metrics) * len(CLIENTS)
    test_count = 0
    
    for i, metric_name in enumerate(sorted(all_metrics), 1):
        if i % 5 == 0 or i == 1:
            print(f"  Testing metric {i}/{len(all_metrics)}: {metric_name}...")
        
        clients_with_data = []
        
        for client_obj in CLIENTS:
            test_count += 1
            client_name = client_obj["name"]
            property_id = client_obj["ga4"]
            
            if test_metric_has_data(client, property_id, metric_name, date_range):
                clients_with_data.append(client_name)
            
            # Progress update every 50 tests
            if test_count % 50 == 0:
                pct = (test_count / total_tests) * 100
                print(f"    Progress: {test_count}/{total_tests} tests ({pct:.1f}%)")
        
        metric_results[metric_name] = {
            "clients_with_data": clients_with_data,
            "count": len(clients_with_data)
        }
        
        # Early feedback if metric is common
        if len(clients_with_data) >= 26:
            print(f"    ✓ {metric_name} is available in {len(clients_with_data)}/28 clients!")
    
    print(f"\n✓ Completed all tests!")
    
    # Filter metrics available in at least 26 clients
    common_metrics = {
        name: info 
        for name, info in metric_results.items() 
        if info["count"] >= 26
    }
    
    # Sort by count (most common first)
    sorted_common = sorted(common_metrics.items(), key=lambda x: x[1]["count"], reverse=True)
    
    # Print results
    print(f"\n{'='*80}")
    print(f"RESULTS: {len(common_metrics)} metrics available in 26+ clients")
    print(f"{'='*80}\n")
    
    # Categorize metrics
    ecommerce_keywords = ['item', 'product', 'purchase', 'revenue', 'transaction', 'cart', 'checkout', 'ecommerce']
    engagement_keywords = ['session', 'user', 'event', 'engagement', 'active']
    traffic_keywords = ['click', 'impression', 'ad', 'campaign']
    
    ecommerce_metrics = []
    engagement_metrics = []
    traffic_metrics = []
    other_metrics = []
    
    for metric_name, info in sorted_common:
        metric_lower = metric_name.lower()
        if any(kw in metric_lower for kw in ecommerce_keywords):
            ecommerce_metrics.append((metric_name, info))
        elif any(kw in metric_lower for kw in engagement_keywords):
            engagement_metrics.append((metric_name, info))
        elif any(kw in metric_lower for kw in traffic_keywords):
            traffic_metrics.append((metric_name, info))
        else:
            other_metrics.append((metric_name, info))
    
    # Print Ecommerce metrics (most important)
    print("ECOMMERCE/PRODUCT METRICS (26+ clients):")
    print("-"*80)
    if ecommerce_metrics:
        for metric_name, info in ecommerce_metrics:
            print(f"  ✓ {metric_name}")
            print(f"    Available in: {info['count']}/28 clients")
            print(f"    Clients: {', '.join(info['clients_with_data'][:5])}{'...' if len(info['clients_with_data']) > 5 else ''}")
            print()
    else:
        print("  No ecommerce metrics found in 26+ clients")
    print()
    
    # Print Engagement metrics
    print("ENGAGEMENT/USER METRICS (26+ clients):")
    print("-"*80)
    if engagement_metrics:
        for metric_name, info in engagement_metrics[:10]:  # Show top 10
            print(f"  ✓ {metric_name} ({info['count']}/28 clients)")
    else:
        print("  No engagement metrics found in 26+ clients")
    print()
    
    # Print Traffic/Ad metrics
    print("TRAFFIC/AD METRICS (26+ clients):")
    print("-"*80)
    if traffic_metrics:
        for metric_name, info in traffic_metrics[:10]:  # Show top 10
            print(f"  ✓ {metric_name} ({info['count']}/28 clients)")
    else:
        print("  No traffic/ad metrics found in 26+ clients")
    print()
    
    # Print all common metrics summary
    print(f"\n{'='*80}")
    print("ALL COMMON METRICS (26+ clients) - SUMMARY:")
    print(f"{'='*80}\n")
    print(f"{'Metric Name':<50} {'Clients':<10} {'%':<10}")
    print("-"*80)
    for metric_name, info in sorted_common:
        pct = (info['count'] / len(CLIENTS)) * 100
        print(f"{metric_name:<50} {info['count']:<10}/28 {pct:>6.1f}%")
    
    # Save detailed report
    output_file = r"C:\Users\User\Documents\GeoStatbidPython\COMMON_METRICS_ALL_CLIENTS_REPORT.txt"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write("COMMON METRICS ACROSS ALL CLIENTS\n")
        f.write("="*80 + "\n")
        f.write(f"Date Range: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}\n")
        f.write(f"Total Clients: {len(CLIENTS)}\n")
        f.write(f"Target: Metrics available in at least 26/28 clients\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*80 + "\n\n")
        
        f.write(f"RESULTS: {len(common_metrics)} metrics available in 26+ clients\n\n")
        
        f.write("ECOMMERCE/PRODUCT METRICS:\n")
        f.write("-"*80 + "\n\n")
        for metric_name, info in ecommerce_metrics:
            f.write(f"Metric: {metric_name}\n")
            f.write(f"Available in: {info['count']}/28 clients ({info['count']/len(CLIENTS)*100:.1f}%)\n")
            f.write(f"Clients with data: {', '.join(info['clients_with_data'])}\n")
            f.write("\n")
        
        f.write("\n" + "="*80 + "\n")
        f.write("ENGAGEMENT/USER METRICS:\n")
        f.write("-"*80 + "\n\n")
        for metric_name, info in engagement_metrics:
            f.write(f"{metric_name} ({info['count']}/28 clients)\n")
        
        f.write("\n" + "="*80 + "\n")
        f.write("TRAFFIC/AD METRICS:\n")
        f.write("-"*80 + "\n\n")
        for metric_name, info in traffic_metrics:
            f.write(f"{metric_name} ({info['count']}/28 clients)\n")
        
        f.write("\n" + "="*80 + "\n")
        f.write("ALL COMMON METRICS (26+ clients):\n")
        f.write("-"*80 + "\n\n")
        f.write(f"{'Metric Name':<50} {'Clients':<10} {'%':<10}\n")
        f.write("-"*80 + "\n")
        for metric_name, info in sorted_common:
            pct = (info['count'] / len(CLIENTS)) * 100
            f.write(f"{metric_name:<50} {info['count']:<10}/28 {pct:>6.1f}%\n")
    
    print(f"\n{'='*80}")
    print(f"Detailed report saved to: {output_file}")
    print("="*80)
    
    # Print key findings
    print(f"\n{'='*80}")
    print("KEY FINDINGS:")
    print(f"{'='*80}\n")
    print(f"• Total metrics tested: {len(all_metrics)}")
    print(f"• Metrics available in 26+ clients: {len(common_metrics)}")
    print(f"• Ecommerce/Product metrics: {len(ecommerce_metrics)}")
    print(f"• Engagement/User metrics: {len(engagement_metrics)}")
    print(f"• Traffic/Ad metrics: {len(traffic_metrics)}")
    print(f"• Other metrics: {len(other_metrics)}")
    
    if ecommerce_metrics:
        print(f"\n📊 Top Ecommerce Metrics Available:")
        for metric_name, info in ecommerce_metrics[:5]:
            print(f"   • {metric_name} ({info['count']}/28 clients)")

if __name__ == "__main__":
    main()

