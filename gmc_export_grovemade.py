"""
Google Merchant Center (GMC) Data Export for Grovemade
Fetches GMC data and exports to Excel file with data quality analysis.

Run this script to download Grovemade's GMC (Google Merchant Center) data and export to Excel.
Note: This is GMC (Google Merchant Center), NOT GSC (Google Search Console).
"""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import numpy as np
from google.oauth2 import service_account
from googleapiclient.discovery import build

# -------------------------------------------------------------------------
# CONFIGURATION
# -------------------------------------------------------------------------
# Grovemade Merchant ID
GROVEMADE_MERCHANT_ID = "112090882"

# GMC Credentials
GMC_CREDENTIALS_PATH = Path(r"C:\Users\User\Documents\GeoStatbidPython\gmc_credentials.json")
GMC_API_SCOPE = "https://www.googleapis.com/auth/content"

# Output directory
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results\Grovemade\GMC_DATA_QUALITY")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# -------------------------------------------------------------------------
# AUTHENTICATION
# -------------------------------------------------------------------------
def get_gmc_service():
    """Authenticates to Google Merchant Center API."""
    try:
        credentials = service_account.Credentials.from_service_account_file(
            str(GMC_CREDENTIALS_PATH),
            scopes=[GMC_API_SCOPE]
        )
        return build('content', 'v2.1', credentials=credentials)
    except Exception as e:
        print(f"❌ Authentication Failed: {e}")
        return None

# -------------------------------------------------------------------------
# HELPER FUNCTIONS
# -------------------------------------------------------------------------
def flatten_dict(d, parent_key='', sep='.'):
    """Flatten nested dictionary structure."""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            if v and isinstance(v[0], dict):
                # List of dicts - convert to JSON string
                items.append((new_key, json.dumps(v)))
            else:
                items.append((new_key, ", ".join(str(x) for x in v) if v else None))
        else:
            items.append((new_key, v))
    return dict(items)

# -------------------------------------------------------------------------
# DATA FETCHING FUNCTIONS
# -------------------------------------------------------------------------
def fetch_gmc_products(service):
    """
    Fetches all GMC products.
    
    Args:
        service: GMC API service object
    
    Returns:
        DataFrame with GMC products
    """
    print("  Fetching GMC products...")
    
    all_products = []
    request = service.products().list(merchantId=GROVEMADE_MERCHANT_ID, maxResults=250)
    
    import time
    max_retries = 5
    retry_delay = 2
    
    while request is not None:
        retry_count = 0
        success = False
        
        while retry_count < max_retries and not success:
            try:
                response = request.execute()
                products = response.get('resources', [])
                all_products.extend(products)
                print(f"    ✓ Fetched {len(products)} products (total: {len(all_products)})")
                request = service.products().list_next(request, response)
                success = True
            except Exception as e:
                is_retryable = False
                status_code = None
                
                if hasattr(e, 'resp') and hasattr(e.resp, 'status'):
                    status_code = e.resp.status
                    if status_code in [500, 503, 429]:
                        is_retryable = True
                elif "503" in str(e) or "Backend Error" in str(e) or "500" in str(e):
                    is_retryable = True
                
                if is_retryable and retry_count < max_retries - 1:
                    retry_count += 1
                    wait_time = retry_delay * (2 ** (retry_count - 1))
                    error_msg = f"HTTP {status_code}" if status_code else "Backend Error"
                    print(f"    ⚠️  {error_msg} (likely transient), retrying in {wait_time}s (attempt {retry_count}/{max_retries})...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"    ⚠️  Error: {e}")
                    if retry_count >= max_retries - 1:
                        print(f"    ⚠️  Max retries reached - stopping pagination")
                        print(f"    ℹ️  Retrieved {len(all_products)} products before error")
                    request = None
                    break
    
    if not all_products:
        print("  ⚠️  No GMC products found")
        return pd.DataFrame()
    
    # Flatten products
    flattened = [flatten_dict(product) for product in all_products]
    df = pd.DataFrame(flattened)
    
    print(f"  ✓ Retrieved {len(df)} GMC products with {len(df.columns)} columns")
    return df

def fetch_gmc_productstatuses(service):
    """
    Fetches all GMC product statuses.
    
    Args:
        service: GMC API service object
    
    Returns:
        DataFrame with GMC product statuses
    """
    print("  Fetching GMC product statuses...")
    
    all_statuses = []
    request = service.productstatuses().list(merchantId=GROVEMADE_MERCHANT_ID, maxResults=250)
    
    while request is not None:
        try:
            response = request.execute()
            statuses = response.get('resources', [])
            all_statuses.extend(statuses)
            print(f"    ✓ Fetched {len(statuses)} statuses (total: {len(all_statuses)})")
            request = service.productstatuses().list_next(request, response)
        except Exception as e:
            print(f"    ⚠️  Error: {e}")
            break
    
    if not all_statuses:
        print("  ⚠️  No GMC product statuses found")
        return pd.DataFrame()
    
    # Flatten statuses
    flattened = [flatten_dict(status) for status in all_statuses]
    df = pd.DataFrame(flattened)
    
    print(f"  ✓ Retrieved {len(df)} GMC product statuses with {len(df.columns)} columns")
    return df

# -------------------------------------------------------------------------
# DATA QUALITY ANALYSIS
# -------------------------------------------------------------------------
def analyze_data_quality(gmc_df, gmc_status_df):
    """
    Analyzes GMC data quality and returns summary statistics.
    
    Args:
        gmc_df: DataFrame with GMC products
        gmc_status_df: DataFrame with GMC product statuses
    
    Returns:
        Dictionary with analysis results
    """
    analysis = {
        'total_products': len(gmc_df),
        'total_columns': len(gmc_df.columns),
        'missing_data_summary': {},
        'critical_fields': {},
        'product_status_summary': {}
    }
    
    if gmc_df.empty:
        return analysis
    
    # Missing data analysis
    missing_data = gmc_df.isnull().sum()
    missing_pct = (missing_data / len(gmc_df)) * 100
    analysis['missing_data_summary'] = {
        'columns_with_missing': int((missing_pct > 0).sum()),
        'columns_with_50pct_missing': int((missing_pct > 50).sum()),
        'columns_with_80pct_missing': int((missing_pct > 80).sum()),
        'total_missing_cells': int(missing_data.sum())
    }
    
    # Critical fields analysis
    critical_fields = [
        'id', 'offerId', 'title', 'description', 'link', 'imageLink',
        'price.value', 'price.currency', 'availability', 'brand',
        'googleProductCategory', 'productTypes', 'gtin', 'mpn'
    ]
    
    for field in critical_fields:
        found = False
        for col in gmc_df.columns:
            if field in col or col == field:
                missing_count = gmc_df[col].isnull().sum()
                missing_pct = (missing_count / len(gmc_df)) * 100
                completeness = 100 - missing_pct
                
                analysis['critical_fields'][field] = {
                    'column': col,
                    'completeness': float(completeness),
                    'missing_count': int(missing_count)
                }
                found = True
                break
        
        if not found:
            analysis['critical_fields'][field] = {
                'column': None,
                'completeness': 0.0,
                'missing_count': len(gmc_df)
            }
    
    # Product status analysis
    if not gmc_status_df.empty:
        if 'destinationStatuses.approvalStatus' in gmc_status_df.columns:
            status_counts = gmc_status_df['destinationStatuses.approvalStatus'].value_counts().to_dict()
            analysis['product_status_summary']['approval_status'] = {str(k): int(v) for k, v in status_counts.items()}
        
        if 'itemLevelIssues' in gmc_status_df.columns:
            products_with_issues = gmc_status_df['itemLevelIssues'].notna().sum()
            analysis['product_status_summary']['products_with_issues'] = int(products_with_issues)
            analysis['product_status_summary']['products_with_issues_pct'] = float((products_with_issues / len(gmc_status_df)) * 100)
    
    return analysis

# -------------------------------------------------------------------------
# MAIN EXECUTION
# -------------------------------------------------------------------------
def main():
    print("=" * 80)
    print("Google Merchant Center (GMC) Data Export - Grovemade")
    print("=" * 80)
    print(f"Merchant ID: {GROVEMADE_MERCHANT_ID}")
    print(f"Note: GMC products are catalog entries (current snapshot)\n")
    
    # Authenticate
    service = get_gmc_service()
    if not service:
        return
    
    print("✅ Authenticated to Google Merchant Center (GMC) API\n")
    
    # Create Excel writer
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    excel_file = OUTPUT_DIR / f"Grovemade_GMC_Data_{timestamp}.xlsx"
    
    print("Fetching GMC data...\n")
    
    # Fetch data
    gmc_df = fetch_gmc_products(service)
    gmc_status_df = fetch_gmc_productstatuses(service)
    
    if gmc_df.empty:
        print("\n❌ ERROR: No GMC products fetched. Cannot proceed.")
        return
    
    # Analyze data quality
    print("\nAnalyzing data quality...")
    quality_analysis = analyze_data_quality(gmc_df, gmc_status_df)
    print("  ✓ Analysis complete")
    
    # Export to Excel
    print(f"\nExporting to Excel: {excel_file.name}...")
    
    with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
        # 1. PRODUCTS SHEET
        if not gmc_df.empty:
            gmc_df.to_excel(writer, sheet_name='Products', index=False)
            print("  ✓ Products sheet created")
        
        # 2. PRODUCT STATUSES SHEET
        if not gmc_status_df.empty:
            gmc_status_df.to_excel(writer, sheet_name='Product Statuses', index=False)
            print("  ✓ Product Statuses sheet created")
        
        # 3. MISSING DATA ANALYSIS SHEET
        if not gmc_df.empty:
            missing_data = gmc_df.isnull().sum()
            missing_pct = (missing_data / len(gmc_df)) * 100
            missing_df = pd.DataFrame({
                'Column': missing_data.index,
                'Missing Count': missing_data.values,
                'Missing %': missing_pct.values,
                'Completeness %': (100 - missing_pct).values
            })
            missing_df = missing_df[missing_df['Missing Count'] > 0].sort_values('Missing %', ascending=False)
            missing_df.to_excel(writer, sheet_name='Missing Data Analysis', index=False)
            print("  ✓ Missing Data Analysis sheet created")
        
        # 4. CRITICAL FIELDS SHEET
        critical_fields_data = []
        for field, data in quality_analysis['critical_fields'].items():
            critical_fields_data.append({
                'Field': field,
                'Column Name': data['column'] if data['column'] else 'NOT FOUND',
                'Completeness %': data['completeness'],
                'Missing Count': data['missing_count'],
                'Status': '✅ GOOD' if data['completeness'] >= 80 else ('🟡 WARNING' if data['completeness'] >= 50 else '🔴 CRITICAL')
            })
        critical_df = pd.DataFrame(critical_fields_data)
        critical_df.to_excel(writer, sheet_name='Critical Fields', index=False)
        print("  ✓ Critical Fields sheet created")
        
        # 5. PRODUCT STATUS SUMMARY SHEET
        if quality_analysis['product_status_summary']:
            status_summary_data = []
            if 'approval_status' in quality_analysis['product_status_summary']:
                for status, count in quality_analysis['product_status_summary']['approval_status'].items():
                    status_summary_data.append({
                        'Metric': f'Approval Status: {status}',
                        'Count': count
                    })
            if 'products_with_issues' in quality_analysis['product_status_summary']:
                status_summary_data.append({
                    'Metric': 'Products with Item-Level Issues',
                    'Count': quality_analysis['product_status_summary']['products_with_issues']
                })
                status_summary_data.append({
                    'Metric': 'Products with Issues %',
                    'Count': f"{quality_analysis['product_status_summary']['products_with_issues_pct']:.1f}%"
                })
            if status_summary_data:
                status_summary_df = pd.DataFrame(status_summary_data)
                status_summary_df.to_excel(writer, sheet_name='Product Status Summary', index=False)
                print("  ✓ Product Status Summary sheet created")
        
        # 6. SUMMARY STATISTICS SHEET
        summary_data = {
            'Metric': [
                'Total Products',
                'Total Columns',
                'Total Product Statuses',
                'Columns with Missing Data',
                'Columns with >50% Missing',
                'Columns with >80% Missing',
                'Total Missing Cells'
            ],
            'Value': [
                quality_analysis['total_products'],
                quality_analysis['total_columns'],
                len(gmc_status_df),
                quality_analysis['missing_data_summary'].get('columns_with_missing', 0),
                quality_analysis['missing_data_summary'].get('columns_with_50pct_missing', 0),
                quality_analysis['missing_data_summary'].get('columns_with_80pct_missing', 0),
                quality_analysis['missing_data_summary'].get('total_missing_cells', 0)
            ]
        }
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name='Summary', index=False)
        print("  ✓ Summary sheet created")
    
    print("\n" + "=" * 80)
    print(f"✅ Export Complete!")
    print(f"📁 File saved: {excel_file}")
    print("=" * 80)
    print("\nExcel file contains the following sheets:")
    print("  1. Products - All GMC products with all attributes")
    print("  2. Product Statuses - Product approval statuses and issues")
    print("  3. Missing Data Analysis - Columns with missing data")
    print("  4. Critical Fields - Completeness of critical product fields")
    print("  5. Product Status Summary - Approval status distribution")
    print("  6. Summary - Overall statistics")
    print("\n")

if __name__ == '__main__':
    main()

