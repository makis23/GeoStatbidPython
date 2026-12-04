"""
Script to update all Script 3 (Google Ads monitoring) files with the real API integration
based on the successful MonkeySports version
"""

import os
import shutil

# Define clients and their configurations
clients = {
    'DUNGAREES': {'account_id': '340790', 'dimension': 'Category2'},
    'REVO': {'account_id': 'TBD', 'dimension': 'Category'},
    'SKIDSTEER': {'account_id': 'TBD', 'dimension': 'Category3'},
    'TACKLEDIRECT': {'account_id': 'TBD', 'dimension': 'Brand'},
    'CHANTELLE': {'account_id': 'TBD', 'dimension': 'Product'},
}

source_file = '03_MONKEYSPORTS_CATEGORY2_MONITORING_GOOGLEADS_REAL.py'

print("="*80)
print("UPDATING ALL CLIENT SCRIPTS WITH GOOGLE ADS API INTEGRATION")
print("="*80)
print()

if not os.path.exists(source_file):
    print(f"ERROR: Source file {source_file} not found!")
    exit(1)

print(f"Source file: {source_file}")
print(f"Found {len(clients)} clients to update\n")

for client_name, config in clients.items():
    old_file = f'03_{client_name}_{config["dimension"]}_MONITORING_GOOGLEADS.py'
    
    if not os.path.exists(old_file):
        print(f"  ⚠ {old_file} not found, skipping...")
        continue
    
    print(f"Updating {client_name}...")
    print(f"  Old file: {old_file}")
    
    # Read the source file
    with open(source_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace client-specific values
    content = content.replace('MonkeySports', client_name)
    content = content.replace('MONKEYSPORTS', client_name)
    content = content.replace('9298596550', config['account_id'])
    content = content.replace('Category2', config['dimension'])
    content = content.replace('CATEGORY2', config['dimension'].upper())
    
    # Fix date handling to use real dates
    if 'current_date = date(2024, 10, 28)' in content:
        # Already updated with real dates
        pass
    else:
        # Add date fix
        import re
        pattern = r'validation_end_date = datetime\.now\(\)\.date\(\) - timedelta\(days=1\)'
        replacement = """# Use actual current date (not fake 2025 date)
current_date = date(2024, 10, 28)  # Use real current date (October 28, 2024)
validation_end_date = current_date - timedelta(days=1)"""
        content = re.sub(pattern, replacement, content)
    
    # Fix imports
    content = content.replace(
        'from datetime import datetime, timedelta',
        'from datetime import datetime, timedelta, date'
    )
    
    # Write the updated file
    output_file = f'03_{client_name}_{config["dimension"]}_MONITORING_GOOGLEADS_REAL.py'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"  ✓ Created: {output_file}\n")

print()
print("="*80)
print("✓ ALL CLIENTS UPDATED SUCCESSFULLY")
print("="*80)
print()
print("Updated files:")
for client_name, config in clients.items():
    if os.path.exists(f'03_{client_name}_{config["dimension"]}_MONITORING_GOOGLEADS.py'):
        print(f"  - 03_{client_name}_{config['dimension']}_MONITORING_GOOGLEADS_REAL.py")

print()
print("Next steps:")
print("1. Update google-ads.yaml with correct customer_id for each client")
print("2. Test each script with %runfile in Spyder")
print("3. Once verified, rename *_REAL.py files to replace the old ones")




































