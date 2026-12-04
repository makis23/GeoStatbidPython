"""Simple merge: copy GA4 and Google Ads code into one file."""

# Read both files
print("Reading files...")
with open('BATCH_ALL_CLIENTS_PRODUCT_GA4.py', 'r', encoding='utf-8') as f:
    ga4_content = f.read()

with open('BATCH_ALL_CLIENTS_GOOGLEADS.py', 'r', encoding='utf-8') as f:
    ads_content = f.read()

print(f"GA4: {len(ga4_content)} chars")
print(f"ADS: {len(ads_content)} chars")

# Remove run_google_ads_analysis call from GA4
if 'run_google_ads_analysis(' in ga4_content:
    # Find and replace the entire block
    start = ga4_content.find('google_ads_result = run_google_ads_analysis(')
    if start != -1:
        # Find the end of the else block
        lines = ga4_content.split('\n')
        new_lines = []
        skip_mode = False
        for i, line in enumerate(lines):
            if 'google_ads_result = run_google_ads_analysis(' in line:
                skip_mode = True
                new_lines.append('        # Google Ads processing handled separately in batch')
                new_lines.append('        google_ads_section = (')
                new_lines.append('            "GOOGLE ADS CROSS-VALIDATION\\n"')
                new_lines.append('            "===========================\\n"')
                new_lines.append('            "  Google Ads data will be processed separately in the batch run.\\n"')
                new_lines.append('        )')
                new_lines.append('        google_ads_summary_lines = []')
                new_lines.append('        google_ads_attachments = []')
                continue
            if skip_mode:
                if line.strip().startswith('if google_ads_result:'):
                    continue
                if 'google_ads_section = ' in line and 'google_ads_result' not in line and 'else:' not in lines[max(0,i-1)]:
                    skip_mode = False
                    new_lines.append(line)
                    continue
                if 'google_ads_attachments = []' in line and i > start // 80 + 15:
                    skip_mode = False
                if skip_mode:
                    continue
            new_lines.append(line)
        ga4_content = '\n'.join(new_lines)
        print("✓ Removed run_google_ads_analysis call")

# Remove main execution blocks
ga4_clean = ga4_content[:ga4_content.rfind('if __name__ == "__main__"')].rstrip()
ads_clean = ads_content[:ads_content.rfind('if __name__ == "__main__"')].rstrip()

# Extract Google Ads main function logic
ads_lines = ads_content.split('\n')
ads_main_start = None
ads_main_end = None
for i, line in enumerate(ads_lines):
    if 'def main() -> None:' in line:
        ads_main_start = i
    if ads_main_start and line.strip().startswith('if __name__'):
        ads_main_end = i
        break

if ads_main_start and ads_main_end:
    ads_main_code = '\n'.join(ads_lines[ads_main_start:ads_main_end])
    ads_main_code = ads_main_code.replace('def main() -> None:', 'def run_ads_batch():')
else:
    ads_main_code = 'def run_ads_batch():\n    pass  # TODO: extract main logic'

# Create merged file
merged = '''##############################################################################
# RUN PRODUCT DETAIL ENRICHMENT BATCH
# Unified GA4 + Google Ads Batch Processing
# Standalone script combining BATCH_ALL_CLIENTS_PRODUCT_GA4.py and
# BATCH_ALL_CLIENTS_GOOGLEADS.py
##############################################################################

''' + ga4_clean + '''

##############################################################################
# GOOGLE ADS BATCH PROCESSING SECTION
##############################################################################

''' + ads_clean + '''

##############################################################################
# UNIFIED MAIN EXECUTION
##############################################################################

def run_ga4_batch():
    """Run GA4 batch processing for all clients."""
    overall_start = datetime.now()
    
    print("\\n" + "="*80)
    print("BATCH PROCESSING: ALL 28 GA4 CLIENTS")
    print("="*80)
    print(f"Started: {overall_start.strftime('%B %d, %Y %H:%M:%S')}")
    print(f"Total clients: {len(CLIENTS)}\\n")
    
    print("Authenticating with GA4 API...")
    client = ga4_authenticate()
    print("✓ Authentication successful\\n")
    
    successful = 0
    failed = 0
    
    for idx, client_info in enumerate(CLIENTS, 1):
        if process_client(client_info, idx, len(CLIENTS), client):
            successful += 1
        else:
            failed += 1
    
    overall_end = datetime.now()
    elapsed_time = (overall_end - overall_start).total_seconds()
    
    print("\\n" + "="*80)
    print("BATCH PROCESSING COMPLETE")
    print("="*80)
    print(f"Total time: {elapsed_time:.1f} seconds ({elapsed_time/60:.1f} minutes)")
    print(f"Successful: {successful}/{len(CLIENTS)}")
    print(f"Failed: {failed}/{len(CLIENTS)}")
    print(f"Success rate: {(successful/len(CLIENTS)*100):.1f}%")

    try:
        from CREATE_CLIENT_SUMMARIES import generate_client_summaries
        print("\\nRegenerating client summaries...")
        summary_result = generate_client_summaries(verbose=False)
        print(f"✓ Client summaries refreshed in: {summary_result.get('summaries_dir')}")
        if summary_result.get("csv_path"):
            print(f"  Summary CSV: {summary_result['csv_path']}")
        if summary_result.get("table_image_path"):
            print(f"  Table image: {summary_result['table_image_path']}")
    except Exception as exc:
        print(f"⚠️  Unable to refresh client summaries automatically: {exc}")

''' + ads_main_code + '''

def main():
    """Unified main function that runs GA4 batch, then Google Ads batch."""
    print("\\n" + "=" * 100)
    print("PRODUCT DETAIL ENRICHMENT BATCH - STARTING")
    print("=" * 100)
    print("This script will:")
    print("  1. Run GA4 batch processing for all clients")
    print("  2. Run Google Ads batch processing for all clients")
    print("=" * 100 + "\\n")
    
    # Step 1: GA4 Batch
    print("\\n[STEP 1/2] Running GA4 batch processing...\\n")
    run_ga4_batch()
    
    # Step 2: Google Ads Batch
    print("\\n[STEP 2/2] Running Google Ads batch processing...\\n")
    run_ads_batch()
    
    print("\\n" + "=" * 100)
    print("PRODUCT DETAIL ENRICHMENT BATCH - COMPLETE")
    print("=" * 100 + "\\n")


if __name__ == "__main__":
    main()
'''

# Write merged file
print("Writing merged file...")
with open('RUN_PRODUCT_DETAIL_ENRICHMENT_BATCH.py', 'w', encoding='utf-8') as f:
    f.write(merged)

print(f"✓ Merged file created: RUN_PRODUCT_DETAIL_ENRICHMENT_BATCH.py")
print(f"  Total size: {len(merged)} chars")
print("  Done!")









