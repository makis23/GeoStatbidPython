"""
Extract all unique product names for GroveMade.

This script fetches GroveMade data and lists all unique product names
to help map them to margin categories based on keywords.
"""

import pandas as pd
from pathlib import Path
import logging
from datetime import datetime, timedelta, date
import sys

# Add parent directory to path to import COS analyzer functions
sys.path.insert(0, str(Path(__file__).parent))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# GroveMade Client IDs
GROVEMADE_IDS = {
    "merchant_id": "112090882",
    "customer_id": "7628371067",
    "ga4_id": "316843262"
}

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = BASE_DIR / "results" / "GroveMade_Product_Names"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

def fetch_grovemade_data():
    """Fetch GroveMade data using the same method as Daniel House Club and Simply Seattle."""
    try:
        # Import the analysis module (same as COS analyzer uses)
        import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as analysis_module
        
        logger.info("Fetching GroveMade data using analysis module...")
        
        # Set GroveMade IDs in the analysis module (same way COS analyzer does)
        original_merchant_id = getattr(analysis_module, 'HOCKEYMONKEY_MERCHANT_ID', None)
        original_customer_id = getattr(analysis_module, 'HOCKEYMONKEY_CUSTOMER_ID', None)
        original_ga4_id = getattr(analysis_module, 'HOCKEYMONKEY_GA4_ID', None)
        original_client_label = getattr(analysis_module, 'CLIENT_LABEL', None)
        
        # Temporarily set GroveMade IDs
        analysis_module.HOCKEYMONKEY_MERCHANT_ID = GROVEMADE_IDS["merchant_id"]
        analysis_module.HOCKEYMONKEY_CUSTOMER_ID = GROVEMADE_IDS["customer_id"]
        analysis_module.HOCKEYMONKEY_GA4_ID = GROVEMADE_IDS["ga4_id"]
        analysis_module.CLIENT_LABEL = "GroveMade"
        
        try:
            # Determine date range (last 1.5 years)
            today = date.today()
            end_date = today - timedelta(days=1)  # Yesterday
            start_date = end_date - timedelta(days=547)  # ~1.5 years
            
            logger.info(f"  Date range: {start_date} to {end_date}")
            
            # Fetch GMC products
            logger.info("  Fetching GMC products...")
            gmc_products = analysis_module.fetch_gmc_products(use_cache=True)
            logger.info(f"    Retrieved {len(gmc_products)} GMC products")
            
            # Fetch Google Ads data
            logger.info("  Fetching Google Ads data...")
            oauth_config = analysis_module.load_oauth_config()
            access_token = analysis_module.fetch_access_token(oauth_config)
            
            googleads_df = analysis_module.fetch_google_ads_shopping_performance(
                customer_id=GROVEMADE_IDS["customer_id"],
                config=oauth_config,
                access_token=access_token,
                start_date=start_date,
                end_date=end_date,
                use_cache=True
            )
            logger.info(f"    Retrieved {len(googleads_df)} Google Ads rows")
            
            # For product name extraction, we can use either GMC or Google Ads data
            # GMC has product titles, Google Ads has Brand_actual
            # Combine both to get all unique product names
            if not gmc_products.empty:
                logger.info("  Using GMC products for product names")
                return gmc_products
            elif not googleads_df.empty:
                logger.info("  Using Google Ads data for product names")
                return googleads_df
            else:
                logger.warning("  ⚠️  No data found")
                return pd.DataFrame()
                
        finally:
            # Restore original IDs
            if original_merchant_id:
                analysis_module.HOCKEYMONKEY_MERCHANT_ID = original_merchant_id
            if original_customer_id:
                analysis_module.HOCKEYMONKEY_CUSTOMER_ID = original_customer_id
            if original_ga4_id:
                analysis_module.HOCKEYMONKEY_GA4_ID = original_ga4_id
            if original_client_label:
                analysis_module.CLIENT_LABEL = original_client_label
                
    except Exception as e:
        logger.error(f"Error fetching GroveMade data: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return pd.DataFrame()

def extract_product_names_from_data(data: pd.DataFrame, source: str):
    """Extract unique product names from data."""
    product_names = set()
    
    # Try different column names that might contain product names
    # GMC typically has 'product.title' or 'Title'
    # Google Ads typically has 'Brand_actual' (which is the product name in shopping campaigns)
    possible_cols = [
        'product.title',  # GMC - most common
        'Product Title',  # GMC alternative
        'Title',  # GMC alternative
        'title',  # GMC alternative
        'Brand_actual',  # Google Ads shopping campaigns
        'Product Name',  # Alternative
        'product.name',  # Alternative
        'Name',  # Alternative
        'name',  # Alternative
        'Item Title',  # Alternative
        'item.title',  # Alternative
        'Brand'  # From aggregated data
    ]
    
    for col in possible_cols:
        if col in data.columns:
            unique_names = data[col].dropna().unique()
            product_names.update([str(name).strip() for name in unique_names if str(name).strip()])
            logger.info(f"  Found {len(unique_names)} unique values in '{col}' column")
    
    return sorted(list(product_names))

def analyze_product_names(product_names: list):
    """Analyze product names and suggest margin category mappings."""
    
    # Define margin categories based on user's information
    margin_categories = {
        'Desk Pads': {
            'margin': 41,
            'keywords': ['desk pad', 'matte desk pad', 'wool felt desk pad', 'leather desk pad', 'mouse pad']
        },
        'Keyboard Trays': {
            'margin': 50,  # Estimated
            'keywords': ['keyboard tray', 'keyboard', 'mx keys']
        },
        'Desks': {
            'margin': 37,
            'keywords': ['desk', 'desk standing', 'desk shelf', 'desk hardwood']
        },
        'Other Products': {
            'margin': 35,  # Default for most products
            'keywords': []  # Catch-all
        }
    }
    
    # Analyze each product name
    analysis = []
    for name in product_names:
        name_lower = name.lower()
        
        # Check which category it matches
        matched_category = 'Other Products'
        matched_keywords = []
        
        for category, info in margin_categories.items():
            if category == 'Other Products':
                continue
            for keyword in info['keywords']:
                if keyword in name_lower:
                    matched_category = category
                    matched_keywords.append(keyword)
                    break
            if matched_category != 'Other Products':
                break
        
        analysis.append({
            'Product Name': name,
            'Suggested Category': matched_category,
            'Suggested Margin %': margin_categories[matched_category]['margin'],
            'Matched Keywords': ', '.join(matched_keywords) if matched_keywords else 'None (default)'
        })
    
    return pd.DataFrame(analysis)

def main():
    """Main function to extract and analyze GroveMade product names."""
    
    logger.info("="*80)
    logger.info("GROVEMADE PRODUCT NAME EXTRACTION")
    logger.info("="*80)
    
    all_product_names = set()
    
    # Fetch data using the same method as Daniel House Club and Simply Seattle
    grovemade_data = fetch_grovemade_data()
    if not grovemade_data.empty:
        names = extract_product_names_from_data(grovemade_data, "GroveMade")
        all_product_names.update(names)
        logger.info(f"  Extracted {len(names)} unique product names from GroveMade data")
    
    # Convert to sorted list
    all_product_names = sorted(list(all_product_names))
    
    if not all_product_names:
        logger.error("❌ No product names found. Please check:")
        logger.error("  1. Google Ads API credentials are set up")
        logger.error("  2. GMC API credentials are set up")
        logger.error("  3. GroveMade client IDs are correct")
        return
    
    logger.info(f"\n✅ Found {len(all_product_names)} unique product names")
    
    # Create analysis with suggested margin categories
    analysis_df = analyze_product_names(all_product_names)
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save simple list
    list_file = RESULTS_DIR / f"GroveMade_Product_Names_List_{timestamp}.txt"
    with open(list_file, 'w', encoding='utf-8') as f:
        f.write("GROVEMADE - ALL UNIQUE PRODUCT NAMES\n")
        f.write("="*80 + "\n\n")
        for i, name in enumerate(all_product_names, 1):
            f.write(f"{i}. {name}\n")
    logger.info(f"✅ Saved product names list: {list_file.name}")
    
    # Save analysis with suggested categories
    analysis_file = RESULTS_DIR / f"GroveMade_Product_Names_Analysis_{timestamp}.xlsx"
    with pd.ExcelWriter(analysis_file, engine='openpyxl') as writer:
        analysis_df.to_excel(writer, sheet_name='Product Names Analysis', index=False)
        
        # Create summary sheet
        summary = analysis_df.groupby('Suggested Category').agg({
            'Product Name': 'count',
            'Suggested Margin %': 'first'
        }).rename(columns={'Product Name': 'Count'}).reset_index()
        summary = summary.sort_values('Count', ascending=False)
        summary.to_excel(writer, sheet_name='Category Summary', index=False)
    
    logger.info(f"✅ Saved analysis with suggested categories: {analysis_file.name}")
    
    # Display summary
    logger.info("\n" + "="*80)
    logger.info("SUMMARY")
    logger.info("="*80)
    logger.info(f"Total Unique Product Names: {len(all_product_names)}")
    logger.info("\nSuggested Category Distribution:")
    category_counts = analysis_df['Suggested Category'].value_counts()
    for category, count in category_counts.items():
        margin = analysis_df[analysis_df['Suggested Category'] == category]['Suggested Margin %'].iloc[0]
        logger.info(f"  {category}: {count} products (Margin: {margin}%)")
    
    logger.info("\n" + "="*80)
    logger.info("NEXT STEPS:")
    logger.info("="*80)
    logger.info("1. Review the Excel file to verify suggested category mappings")
    logger.info("2. Adjust margin categories if needed based on product name patterns")
    logger.info("3. Create a margin CSV file with Product Name → Margin % mapping")
    logger.info("4. Integrate GroveMade into the main COS analyzer")
    logger.info("="*80)

if __name__ == "__main__":
    main()
