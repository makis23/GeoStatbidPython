"""
Extract all unique product names for GroveMade.

This script can:
1. Extract from existing data files (if available)
2. Provide a template for manual entry
3. Suggest margin category mappings based on keywords
"""

import pandas as pd
from pathlib import Path
import logging
from datetime import datetime
import re

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = BASE_DIR / "results" / "GroveMade_Product_Names"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Margin categories based on user's information
MARGIN_CATEGORIES = {
    'Desk Pads': {
        'margin': 41,
        'keywords': ['desk pad', 'matte desk pad', 'wool felt desk pad', 'leather desk pad', 
                    'mouse pad', 'matte mouse pad', 'leather mouse pad', 'leather and wood mouse pad']
    },
    'Keyboard Trays': {
        'margin': 50,  # Estimated - "substantially higher" than average
        'keywords': ['keyboard tray', 'keyboard', 'mx keys keyboard tray', 'mx keys']
    },
    'Desks': {
        'margin': 37,
        'keywords': ['desk', 'desk standing', 'desk shelf', 'desk hardwood', 
                    'desk shelf', 'desk shelf solid', 'desk shelf matte']
    },
    'Other Products': {
        'margin': 35,  # Default for most products
        'keywords': []  # Catch-all
    }
}

def extract_from_roi_files():
    """Try to extract product names from existing ROI analysis files."""
    product_names = set()
    
    # Look for ROI files
    roi_dir = BASE_DIR / "results" / "Grovemade" / "FOLDER4_ROI"
    if roi_dir.exists():
        for file in roi_dir.glob("*Product*.txt"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Look for product names (lines starting with "Grovemade")
                    for line in content.split('\n'):
                        if line.strip().startswith('Grovemade'):
                            # Extract product name (everything after "Grovemade")
                            parts = line.split('$')
                            if parts:
                                product_name = parts[0].strip()
                                if product_name and product_name != 'Grovemade':
                                    product_names.add(product_name)
            except Exception as e:
                logger.warning(f"Could not read {file.name}: {e}")
    
    return sorted(list(product_names))

def suggest_category(product_name: str):
    """Suggest margin category for a product name based on keywords."""
    name_lower = product_name.lower()
    
    # Check each category (excluding "Other Products")
    for category, info in MARGIN_CATEGORIES.items():
        if category == 'Other Products':
            continue
        for keyword in info['keywords']:
            if keyword in name_lower:
                return category, info['margin'], keyword
    
    # Default to "Other Products"
    return 'Other Products', MARGIN_CATEGORIES['Other Products']['margin'], None

def analyze_product_names(product_names: list):
    """Analyze product names and suggest margin category mappings."""
    analysis = []
    
    for name in product_names:
        category, margin, matched_keyword = suggest_category(name)
        analysis.append({
            'Product Name': name,
            'Suggested Category': category,
            'Suggested Margin %': margin,
            'Matched Keyword': matched_keyword if matched_keyword else 'None (default)'
        })
    
    return pd.DataFrame(analysis)

def create_margin_csv_template(analysis_df: pd.DataFrame):
    """Create a CSV template for margin data that can be used in COS analyzer."""
    # Create margin CSV format similar to other clients
    margin_df = pd.DataFrame({
        'Brand': analysis_df['Product Name'],
        'Margin_Pct': analysis_df['Suggested Margin %'],
        'Category': analysis_df['Suggested Category'],
        'Gross_Sales': None  # Can be filled in later if available
    })
    
    return margin_df

def main():
    """Main function to extract and analyze GroveMade product names."""
    
    logger.info("="*80)
    logger.info("GROVEMADE PRODUCT NAME EXTRACTION")
    logger.info("="*80)
    
    # Try to extract from existing files
    logger.info("\n1. Attempting to extract from existing ROI files...")
    product_names = extract_from_roi_files()
    
    if product_names:
        logger.info(f"✅ Found {len(product_names)} product names from existing files")
    else:
        logger.warning("⚠️  No product names found in existing files")
        logger.info("\n   You can manually add product names to the script or")
        logger.info("   fetch them from Google Ads/GMC using the full extraction script.")
        
        # Provide some example product names based on what we saw in grep results
        example_names = [
            "Grovemade Desk Shelf Oak",
            "Grovemade Desk Standing Hardwood Maple",
            "Grovemade Desk Hardwood Walnut",
            "Grovemade Matte Desk Pad Black",
            "Grovemade Wool Felt Desk Pad Dark Grey",
            "Grovemade Wood Keyboard Tray Walnut",
            "Grovemade Wood MX Keys Keyboard Tray Walnut",
            "Grovemade iPad Stand Oak",
            "Grovemade Wood Laptop Riser Maple",
            "Grovemade Magsafe Stand Oak"
        ]
        logger.info(f"\n   Example product names found in previous analysis:")
        for name in example_names[:10]:
            logger.info(f"     - {name}")
        
        # Use examples for demonstration
        product_names = example_names
    
    if not product_names:
        logger.error("❌ No product names available. Please:")
        logger.error("   1. Run the full extraction script (EXTRACT_GROVEMADE_PRODUCT_NAMES.py)")
        logger.error("   2. Or manually add product names to this script")
        return
    
    # Analyze product names
    logger.info(f"\n2. Analyzing {len(product_names)} product names...")
    analysis_df = analyze_product_names(product_names)
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save simple list
    list_file = RESULTS_DIR / f"GroveMade_Product_Names_List_{timestamp}.txt"
    with open(list_file, 'w', encoding='utf-8') as f:
        f.write("GROVEMADE - ALL UNIQUE PRODUCT NAMES\n")
        f.write("="*80 + "\n\n")
        f.write(f"Total: {len(product_names)} products\n\n")
        for i, name in enumerate(product_names, 1):
            f.write(f"{i}. {name}\n")
    logger.info(f"✅ Saved product names list: {list_file.name}")
    
    # Save analysis with suggested categories
    analysis_file = RESULTS_DIR / f"GroveMade_Product_Names_Analysis_{timestamp}.xlsx"
    with pd.ExcelWriter(analysis_file, engine='openpyxl') as writer:
        # Product names analysis
        analysis_df.to_excel(writer, sheet_name='Product Names Analysis', index=False)
        
        # Category summary
        summary = analysis_df.groupby('Suggested Category').agg({
            'Product Name': 'count',
            'Suggested Margin %': 'first'
        }).rename(columns={'Product Name': 'Count'}).reset_index()
        summary = summary.sort_values('Count', ascending=False)
        summary.to_excel(writer, sheet_name='Category Summary', index=False)
        
        # Margin CSV template
        margin_template = create_margin_csv_template(analysis_df)
        margin_template.to_excel(writer, sheet_name='Margin CSV Template', index=False)
    
    logger.info(f"✅ Saved analysis: {analysis_file.name}")
    
    # Also save as CSV template
    csv_template_file = RESULTS_DIR / f"GroveMade_Margin_Template_{timestamp}.csv"
    margin_template = create_margin_csv_template(analysis_df)
    margin_template.to_csv(csv_template_file, index=False)
    logger.info(f"✅ Saved margin CSV template: {csv_template_file.name}")
    
    # Display summary
    logger.info("\n" + "="*80)
    logger.info("SUMMARY")
    logger.info("="*80)
    logger.info(f"Total Unique Product Names: {len(product_names)}")
    logger.info("\nSuggested Category Distribution:")
    category_counts = analysis_df['Suggested Category'].value_counts()
    for category, count in category_counts.items():
        margin = analysis_df[analysis_df['Suggested Category'] == category]['Suggested Margin %'].iloc[0]
        logger.info(f"  {category}: {count} products (Margin: {margin}%)")
    
    logger.info("\n" + "="*80)
    logger.info("NEXT STEPS:")
    logger.info("="*80)
    logger.info("1. ✅ Review the Excel file to verify suggested category mappings")
    logger.info("2. ✅ Adjust margin categories in the CSV template if needed")
    logger.info("3. ✅ Fill in Gross_Sales column if you have that data")
    logger.info("4. ✅ Save the CSV template as 'GroveMade Margin.csv' in the main directory")
    logger.info("5. ✅ The COS analyzer will then be able to use this margin data")
    logger.info("\nNote: Product names will be matched to margin categories based on keywords.")
    logger.info("      You can manually adjust the CSV if any mappings are incorrect.")
    logger.info("="*80)

if __name__ == "__main__":
    main()
