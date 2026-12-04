##############################################################################
# GET REVO UNIQUE ITEM SKU VALUES
# Fetches all unique itemSku values from Revo's GA4 property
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
print("FETCHING REVO UNIQUE ITEM SKU VALUES")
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
print("Fetching unique itemSku values with item names...\n")

# Fetch all item SKUs with their item names
sku_data = {}  # {sku: {'itemName': name, 'revenue': total, 'purchases': total, 'count': count}}
offset = 0
limit = 10000
total_rows = 0

while True:
    try:
        request = RunReportRequest(
            property=f"properties/{REVO_GA4_ID}",
            dimensions=[
                Dimension(name="itemName"),
                Dimension(name="itemSku")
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
        
        # Extract SKU data
        for row in response.rows:
            item_name = row.dimension_values[0].value
            item_sku = row.dimension_values[1].value
            
            if item_sku and item_sku.strip() and item_sku != "(not set)" and item_sku != "(not provided)":
                revenue = float(row.metric_values[0].value) if row.metric_values[0].value else 0
                purchases = float(row.metric_values[1].value) if row.metric_values[1].value else 0
                
                if item_sku not in sku_data:
                    sku_data[item_sku] = {
                        'itemName': item_name,
                        'revenue': 0,
                        'purchases': 0,
                        'count': 0
                    }
                
                sku_data[item_sku]['revenue'] += revenue
                sku_data[item_sku]['purchases'] += purchases
                sku_data[item_sku]['count'] += 1
                # Update item name if we see a different one (keep the first non-empty one)
                if not sku_data[item_sku]['itemName'] or sku_data[item_sku]['itemName'] == "(not set)":
                    if item_name and item_name != "(not set)":
                        sku_data[item_sku]['itemName'] = item_name
        
        total_rows += len(response.rows)
        print(f"  Processed {total_rows} rows, found {len(sku_data)} unique SKUs so far...", end="\r")
        
        # Check if we got fewer rows than the limit (last page)
        if len(response.rows) < limit:
            break
        
        offset += limit
        
    except Exception as e:
        print(f"\n  ❌ Error fetching data: {e}\n")
        break

print(f"\n  ✓ Completed: {total_rows} total rows processed")
print(f"  ✓ Found {len(sku_data)} unique itemSku values\n")

# Convert to list and sort by revenue (descending)
sku_list = []
for sku, data in sku_data.items():
    sku_list.append({
        'itemSku': sku,
        'itemName': data['itemName'],
        'revenue': data['revenue'],
        'purchases': data['purchases'],
        'count': data['count']
    })

# Sort by revenue descending
sku_list.sort(key=lambda x: x['revenue'], reverse=True)

# Save to file
output_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_ITEM_SKU_LIST.txt"
)

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("REVO UNIQUE ITEM SKU VALUES\n")
    f.write("="*80 + "\n")
    f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %H:%M:%S')}\n")
    f.write(f"Date Range: {start_date} to {end_date}\n")
    f.write(f"Total Unique SKUs: {len(sku_list)}\n")
    f.write("\n" + "="*80 + "\n\n")
    
    f.write(f"{'SKU':<40} {'Item Name':<60} {'Revenue':<15} {'Purchases':<12} {'Rows':<8}\n")
    f.write("-"*80 + "\n")
    
    for sku_info in sku_list:
        sku = sku_info['itemSku'][:38] + "..." if len(sku_info['itemSku']) > 40 else sku_info['itemSku']
        item_name = sku_info['itemName'][:58] + "..." if len(sku_info['itemName']) > 60 else sku_info['itemName']
        f.write(f"{sku:<40} {item_name:<60} ${sku_info['revenue']:<14.2f} {sku_info['purchases']:<12.0f} {sku_info['count']:<8}\n")

# Also save as CSV
csv_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_ITEM_SKU_LIST.csv"
)

df = pd.DataFrame(sku_list)
df = df[['itemSku', 'itemName', 'revenue', 'purchases', 'count']]
df.to_csv(csv_file, index=False, encoding='utf-8')

# Save simple list (just SKUs)
simple_list_file = os.path.join(
    r"C:\Users\User\Documents\GeoStatbidPython",
    "REVO_ITEM_SKU_SIMPLE_LIST.txt"
)

with open(simple_list_file, 'w', encoding='utf-8') as f:
    f.write("REVO UNIQUE ITEM SKU VALUES (Simple List)\n")
    f.write("="*80 + "\n")
    f.write(f"Total: {len(sku_list)}\n\n")
    for i, sku_info in enumerate(sku_list, 1):
        f.write(f"{i}. {sku_info['itemSku']}\n")

print("="*80)
print("RESULTS")
print("="*80)
print(f"\nTotal Unique SKUs: {len(sku_list)}")
print(f"\nDetailed file: {output_file}")
print(f"CSV file: {csv_file}")
print(f"Simple list: {simple_list_file}")
print("\n" + "="*80)
print("\nTop 50 SKUs by Revenue:")
print("-"*80)
print(f"{'SKU':<40} {'Item Name':<50} {'Revenue':<15} {'Purchases':<12}")
print("-"*80)

for sku_info in sku_list[:50]:
    sku = sku_info['itemSku'][:38] + "..." if len(sku_info['itemSku']) > 40 else sku_info['itemSku']
    item_name = sku_info['itemName'][:48] + "..." if len(sku_info['itemName']) > 50 else sku_info['itemName']
    print(f"{sku:<40} {item_name:<50} ${sku_info['revenue']:<14.2f} {sku_info['purchases']:<12.0f}")

if len(sku_list) > 50:
    print(f"\n... and {len(sku_list) - 50} more SKUs")
    print(f"\nSee {output_file} for the complete list")

print("\n" + "="*80 + "\n")























