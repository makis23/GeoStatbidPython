"""Create complete batch script from unified script"""
import re

# Read unified script
with open('ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py', 'r', encoding='utf-8') as f:
    unified = f.read()

# Find the main function
main_match = re.search(r'(def main\(\):.*?)(if __name__ == "__main__":.*)', unified, re.DOTALL)
if not main_match:
    print("ERROR: Could not find main function")
    exit(1)

# Find configuration section  
config_match = re.search(r'(##############################################################################\n# CONFIGURATION\n##############################################################################\n\n)(.*?)(##############################################################################\n# OUTLIER)', unified, re.DOTALL)
if not config_match:
    print("ERROR: Could not find configuration section")
    exit(1)

# Client lists to insert
client_lists = """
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

"""

# Replace configuration section to add client lists
new_config = config_match.group(1) + client_lists + config_match.group(2)
unified = unified.replace(config_match.group(0), new_config)

# Transform main function to process_client
old_main_body = main_match.group(1)
# Extract the body of main (everything except def main():)
main_body = old_main_body.replace('def main():', 'def process_client(client_info):').strip()
main_body = main_body[main_body.find('"""') + 3:].split('"""', 1)[1].strip() if '"""' in main_body else main_body[main_body.find('try'):].strip()

# Add global variable setup at the start of process_client
setup_globals = """    # Set client-specific global variables
    global client_name, client_slug, ga4id, ga_account_id, customer_id
    global output_dir, royalpoools_dir, csvs_dir, reports_dir, plots_dir, product_lists_dir
    global start_date, end_date, baseline_start_date, baseline_end_date, test_start_date, test_end_date
    global script_start_time, test_name
    
    client_name = client_info["name"]
    ga4id = client_info.get("ga4")
    google_account_id = client_info.get("google_account_id", "")
    
    if not ga4id:
        print(f"⚠️  SKIPPING: {client_name} - No GA4 Property ID configured\\n")
        return False
    
    # Create client slug for filenames
    client_slug = client_name.replace(' ', '_').replace('.', '').replace('-', '_').upper()
    test_name = "Product-Based Catalog Split"
    
    # Set Google Ads IDs
    ga_account_id = google_account_id if google_account_id else ""
    customer_id = ga_account_id
    
    # Set up client-specific directories
    output_dir = r"C:\\Users\\User\\Documents\\GeoStatbidPython"
    royalpoools_dir = os.path.join(output_dir, f"{client_slug}_report")
    csvs_dir = os.path.join(royalpoools_dir, "csvs")
    reports_dir = os.path.join(royalpoools_dir, "reports")
    plots_dir = os.path.join(royalpoools_dir, "plots")
    product_lists_dir = os.path.join(royalpoools_dir, "product_lists")
    
    for directory in [csvs_dir, reports_dir, plots_dir, product_lists_dir]:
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
    
    print("\\n" + "="*80)
    print(f"UNIFIED PRODUCT-BASED CATALOG PIPELINE - {client_name}")
    print("="*80)
    print(f"Started: {script_start_time.strftime('%B %d, %Y %H:%M:%S')}\\n")
    print(f"Data Period: {start_date.strftime('%B %d, %Y')} to {end_date.strftime('%B %d, %Y')} (6 months)")
    print(f"Baseline: {baseline_start_date.strftime('%B %d, %Y')} to {baseline_end_date.strftime('%B %d, %Y')} (3 months)")
    print(f"Test: {test_start_date.strftime('%B %d, %Y')} to {test_end_date.strftime('%B %d, %Y')} (3 months)\\n")
    print(f"GA4 Property ID: {ga4id}")
    if google_account_id:
        print(f"Google Ads Account ID: {google_account_id}\\n")
    else:
        print("Google Ads Account ID: Not configured (GA4 only)\\n")
    
    # Authenticate
    print("Authenticating with GA4 API...")
    client = ga4_authenticate()
    print("✓ Authentication successful\\n")
    
"""

# Replace main function
new_main = """def process_client(client_info):
    \"\"\"Process a single client through the unified pipeline\"\"\"
""" + setup_globals + main_body

unified = unified.replace(old_main_body, new_main)

# Add new batch main function before if __name__ == "__main__":
batch_main = """
def main():
    \"\"\"Run the unified pipeline for all clients\"\"\"
    from google.api_core import exceptions as api_exceptions
    
    overall_start = datetime.now()
    
    print("\\n" + "="*100)
    print("UNIFIED PRODUCT PIPELINE BATCH - ALL CLIENTS")
    print("="*100)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(CLIENTS_LIST)}\\n")
    
    successful = []
    failed = []
    
    for idx, client_info in enumerate(CLIENTS_LIST, 1):
        client_name = client_info["name"]
        print("\\n" + "="*100)
        print(f"CLIENT {idx}/{len(CLIENTS_LIST)} ({idx/len(CLIENTS_LIST)*100:.1f}% COMPLETE)")
        print(f"PROCESSING: {client_name}")
        print("="*100)
        
        client_start = datetime.now()
        
        try:
            success = process_client(client_info)
            if success:
                successful.append(client_name)
                elapsed = (datetime.now() - client_start).total_seconds()
                print(f"✓ {client_name} COMPLETED successfully!")
                print(f"  Time taken: {elapsed:.1f}s\\n")
            else:
                failed.append(client_name)
                elapsed = (datetime.now() - client_start).total_seconds()
                print(f"✗ {client_name} SKIPPED")
                print(f"  Time taken: {elapsed:.1f}s\\n")
        except api_exceptions.PermissionDenied as e:
            failed.append(client_name)
            elapsed = (datetime.now() - client_start).total_seconds()
            print(f"✗ PERMISSION DENIED: {client_name}")
            print(f"  Error: {str(e)}")
            print(f"  Time taken: {elapsed:.1f}s\\n")
        except Exception as e:
            failed.append(client_name)
            elapsed = (datetime.now() - client_start).total_seconds()
            print(f"✗ ERROR processing {client_name}: {str(e)}")
            print(f"  Time taken: {elapsed:.1f}s\\n")
            import traceback
            traceback.print_exc()
    
    overall_elapsed = (datetime.now() - overall_start).total_seconds() / 60
    
    print("\\n" + "="*100)
    print("BATCH COMPLETE")
    print("="*100)
    print(f"Total time: {overall_elapsed:.1f} minutes")
    print(f"Successful: {len(successful)}/{len(CLIENTS_LIST)}")
    print(f"Failed: {len(failed)}/{len(CLIENTS_LIST)}")
    print(f"Skipped: {len(CLIENTS_LIST) - len(successful) - len(failed)}/{len(CLIENTS_LIST)}\\n")
    
    if successful:
        print("Successful clients:")
        for name in successful:
            print(f"  ✓ {name}")
    
    if failed:
        print("\\nFailed clients:")
        for name in failed:
            print(f"  ✗ {name}")
    print()

"""

# Insert batch_main before if __name__ == "__main__":
if_match = re.search(r'(if __name__ == "__main__":)', unified)
if if_match:
    unified = unified[:if_match.start()] + batch_main + unified[if_match.start():]
    unified = unified.replace('if __name__ == "__main__":', 'if __name__ == "__main__":')
    unified = unified.replace('    # Original main replaced by batch loop', '    main()')

# Update header
unified = unified.replace('# UNIFIED PRODUCT-BASED CATALOG PIPELINE - ALL CLIENTS (BATCH)', '# UNIFIED PRODUCT-BASED CATALOG PIPELINE - ALL CLIENTS (BATCH)\n# Batch version that mirrors ROYALSWIMMINGPOOLS_UNIFIED_PRODUCT_PIPELINE.py exactly')

# Write batch script
with open('BATCH_ALL_CLIENTS_UNIFIED_PRODUCT_PIPELINE_V2.py', 'w', encoding='utf-8') as f:
    f.write(unified)

print(f"✓ Created complete batch script: {len(unified)} characters, {unified.count(chr(10))} lines")








