"""
Script to help find or configure BaseballMonkey API IDs.
This will search for existing client configurations and help set up BaseballMonkey.
"""

import os
import re
from pathlib import Path

# Search in common locations
SEARCH_DIRS = [
    r"C:\Users\User\Documents\GeoStatbidPython",
    r"C:\Users\User\Documents",
]

print("=" * 80)
print("BASEBALLMONKEY ID FINDER")
print("=" * 80)

# Search for Python files that might contain client configurations
print("\nSearching for client ID configurations...")

found_configs = []

for search_dir in SEARCH_DIRS:
    if os.path.exists(search_dir):
        for root, dirs, files in os.walk(search_dir):
            for file in files:
                if file.endswith('.py'):
                    filepath = os.path.join(root, file)
                    try:
                        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            # Look for patterns like merchant_id, customer_id, ga4_id
                            if any(term in content.lower() for term in ['merchant_id', 'customer_id', 'ga4_id', 'property_id', 'gmc', 'google ads']):
                                # Check if it mentions baseballmonkey or has client configs
                                if 'baseball' in content.lower() or 'client' in content.lower() or 'config' in content.lower():
                                    found_configs.append(filepath)
                    except:
                        pass

if found_configs:
    print(f"\nFound {len(found_configs)} potential config files:")
    for f in found_configs[:10]:  # Show first 10
        print(f"  - {f}")
else:
    print("\nNo config files found with client IDs.")

print("\n" + "=" * 80)
print("BASEBALLMONKEY CONFIGURATION NEEDED")
print("=" * 80)
print("""
To integrate BaseballMonkey into the COS analyzer, you'll need:

1. Google Merchant Center (GMC) Merchant ID
2. Google Ads Customer ID  
3. Google Analytics 4 (GA4) Property ID

These IDs are typically found in:
- Google Merchant Center: Settings > Account Information
- Google Ads: Account Settings > Account ID
- GA4: Admin > Property Settings > Property ID

Once you have these IDs, they can be added to the main script configuration.
""")

print("\n" + "=" * 80)
print("NEXT STEPS")
print("=" * 80)
print("""
1. Run PROCESS_BASEBALLMONKEY_MARGINS.py to create the margin CSV
2. Get the BaseballMonkey API IDs (GMC, Google Ads, GA4)
3. Add BaseballMonkey configuration to the main COS analyzer script
4. Test data fetching for BaseballMonkey
5. Run the full COS analysis

The margin CSV will be created at:
  C:\\Users\\User\\Documents\\GeoStatbidPython\\BaseballMonkey Margin.csv
""")
