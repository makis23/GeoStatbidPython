##############################################################################
# GET REVO UNIQUE ITEM NAMES
# Fetches all unique item names from Revo's GA4 property
##############################################################################

import pandas as pd
from datetime import datetime, timedelta
import os
import pickle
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

##############################################################################
# MAIN PROCESSING
##############################################################################

REVO_GA4_ID = "325627509"

print("\n" + "="*80)
print("FETCHING REVO UNIQUE ITEM NAMES")
print("="*80)
print(f"Started: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")

# Authenticate
print("Authenticating with GA4...")
try:
    client = ga4_authenticate()
    print("  ✓ Authentication successful\n")
except Exception as e:
    print(f"  ❌ Authentication failed: {e}\n")
    exit(1)

# Date range (last 12 months to get comprehensive list)
end_date = datetime.now().date() - timedelta(days=1)
start_date = end_date - timedelta(days=365)
date_range = DateRange(
    start_date=start_date.strftime("%Y-%m-%d"),
    end_date=end_date.strftime("%Y-%m-%d")
)

print(f"Date range: {start_date} to {end_date}\n")
print("Fetching unique item names...\n")

# Fetch all item names
all_item_names = set()
offset = 0
limit = 10000
total_rows = 0

while True:
    try:
        request = RunReportRequest(
            property=f"properties/{REVO_GA4_ID}",
            dimensions=[
                Dimension(name="itemName")
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased")
            ],
            date_ranges=[date_range],
            limit=limit,
            offset=offset
        )
        
        response = client.run_report(request)
        
        if len(response.rows) == 0:
            break
        
        # Extract item names
        for row in response.rows:
            item_name = row.dimension_values[0].value
            if item_name and item_name.strip() and item_name != "(not set)" and item_name != "(not provided)":
                all_item_names.add(item_name)
        
        total_rows += len(response.rows)
        print(f"  Processed {total_rows} rows, found {len(all_item_names)} unique item names so far...", end="\r")
        
        # Check if we got fewer rows than the limit (last page)
        if len(response.rows) < limit:
            break
        
        offset += limit
        
    except Exception as e:
        print(f"\n  ❌ Error fetching data: {e}\n")
        break

print(f"\n  ✓ Completed: {total_rows} total rows processed")
print(f"  ✓ Found {len(all_item_names)} unique item names\n")

# Sort item names
sorted_item_names = sorted(all_item_names)

# Save to file
output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_UNIQUE_ITEM_NAMES.txt"
)

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("REVO UNIQUE ITEM NAMES\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"Date Range: {start_date} to {end_date}\n")
    f.write(f"Total Unique Item Names: {len(sorted_item_names)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    for i, item_name in enumerate(sorted_item_names, 1):
        f.write(f"{i}. {item_name}\n")

# Also save as CSV
csv_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_UNIQUE_ITEM_NAMES.csv"
)

df = pd.DataFrame({
    'ItemName': sorted_item_names,
    'Index': range(1, len(sorted_item_names) + 1)
})
df.to_csv(csv_file, index=False, encoding='utf-8')

print("="*80)
print("RESULTS")
print("="*80)
print(f"\nTotal Unique Item Names: {len(sorted_item_names)}")
print(f"\nText file: {output_file}")
print(f"CSV file: {csv_file}")
print("\n" + "="*80)
print("\nFirst 50 Item Names:")
print("-"*80)
for i, item_name in enumerate(sorted_item_names[:50], 1):
    print(f"{i:3d}. {item_name}")

if len(sorted_item_names) > 50:
    print(f"\n... and {len(sorted_item_names) - 50} more items")
    print(f"\nSee {output_file} for the complete list")

print("\n" + "="*80 + "\n")























