"""
List all GA4 metrics from metadata API
Get the complete list of all 89 standard GA4 metrics
"""

import os
import pickle
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import GetMetadataRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

# Use first client to get metadata (structure should be similar for all)
CLIENT_GA4_ID = "338496321"  # HockeyMonkey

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

def main():
    """Main execution"""
    print("="*80)
    print("ALL GA4 METRICS - COMPLETE LIST")
    print("="*80)
    print()
    
    # Authenticate
    print("Authenticating with GA4...")
    client = ga4_authenticate()
    print("✓ Authenticated\n")
    
    # Get metadata
    print("Fetching metadata...")
    try:
        metadata = client.get_metadata(name=f"properties/{CLIENT_GA4_ID}/metadata")
        
        # Group metrics by category
        metrics_by_category = {}
        for metric in metadata.metrics:
            category = metric.category
            if category not in metrics_by_category:
                metrics_by_category[category] = []
            metrics_by_category[category].append({
                "api_name": metric.api_name,
                "ui_name": metric.ui_name,
                "description": metric.description,
                "type": str(metric.type_)
            })
        
        # Print all metrics by category
        total_metrics = len(metadata.metrics)
        print(f"✓ Found {total_metrics} total metrics\n")
        print("="*80)
        print("COMPLETE LIST OF ALL GA4 METRICS")
        print("="*80)
        print()
        
        for category in sorted(metrics_by_category.keys()):
            metrics = sorted(metrics_by_category[category], key=lambda x: x["api_name"])
            print(f"{category.upper()} ({len(metrics)} metrics):")
            print("-"*80)
            for metric in metrics:
                print(f"  • {metric['api_name']}")
                if metric['ui_name'] != metric['api_name']:
                    print(f"    UI Name: {metric['ui_name']}")
                print(f"    Type: {metric['type']}")
                print(f"    Description: {metric['description'][:100]}...")
                print()
            print()
        
        # Save to file
        output_file = r"C:\Users\User\Documents\GeoStatbidPython\ALL_GA4_METRICS_LIST.txt"
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("="*80 + "\n")
            f.write("COMPLETE LIST OF ALL GA4 METRICS\n")
            f.write("="*80 + "\n")
            f.write(f"Total Metrics: {total_metrics}\n")
            f.write(f"Generated from GA4 Property: {CLIENT_GA4_ID}\n")
            f.write("="*80 + "\n\n")
            
            # Simple list (API names only)
            f.write("SIMPLE LIST (API Names Only):\n")
            f.write("-"*80 + "\n\n")
            all_metrics_sorted = sorted([m["api_name"] for category_metrics in metrics_by_category.values() for m in category_metrics])
            for i, metric_name in enumerate(all_metrics_sorted, 1):
                f.write(f"{i:3}. {metric_name}\n")
            
            f.write("\n" + "="*80 + "\n")
            f.write("DETAILED LIST BY CATEGORY:\n")
            f.write("="*80 + "\n\n")
            
            for category in sorted(metrics_by_category.keys()):
                metrics = sorted(metrics_by_category[category], key=lambda x: x["api_name"])
                f.write(f"{category.upper()} ({len(metrics)} metrics):\n")
                f.write("-"*80 + "\n")
                for metric in metrics:
                    f.write(f"\n{metric['api_name']}\n")
                    f.write(f"  UI Name: {metric['ui_name']}\n")
                    f.write(f"  Type: {metric['type']}\n")
                    f.write(f"  Description: {metric['description']}\n")
                f.write("\n")
        
        print(f"\n{'='*80}")
        print(f"Complete list saved to: {output_file}")
        print(f"Total Metrics: {total_metrics}")
        print("="*80)
        
        # Print summary
        print(f"\nSUMMARY BY CATEGORY:")
        print("-"*80)
        for category in sorted(metrics_by_category.keys()):
            print(f"  {category}: {len(metrics_by_category[category])} metrics")
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()




















