"""
Generate Margin CSV from Available Data

This script automatically generates a margin CSV file for clients who don't have margin data.
It uses category-based defaults from GMC data, with intelligent fallbacks.

Usage:
    python GENERATE_MARGIN_CSV_FROM_DATA.py --client "Client Name"
    
Or for all clients:
    python GENERATE_MARGIN_CSV_FROM_DATA.py --all
"""

import pandas as pd
import numpy as np
from pathlib import Path
import argparse
import logging
from typing import Dict, List, Optional
import sys

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Base directory
BASE_DIR = Path(__file__).parent

# Category-based margin defaults (industry averages)
CATEGORY_MARGIN_DEFAULTS = {
    # Furniture & Home Goods
    'Furniture': 40.0,
    'Home & Garden': 35.0,
    'Home Furnishings': 38.0,
    'Furniture & Decor': 40.0,
    
    # Apparel & Clothing
    'Apparel & Accessories': 50.0,
    'Clothing': 50.0,
    'Shoes': 45.0,
    'Accessories': 45.0,
    'Jewelry': 60.0,
    
    # Electronics
    'Electronics': 25.0,
    'Computers': 20.0,
    'Mobile & Accessories': 30.0,
    'Audio': 35.0,
    
    # Sports & Outdoors
    'Sports & Outdoors': 40.0,
    'Outdoor Recreation': 42.0,
    'Fitness': 45.0,
    
    # Health & Beauty
    'Health & Personal Care': 50.0,
    'Beauty': 55.0,
    'Personal Care': 45.0,
    
    # Office & Business
    'Office Products': 35.0,
    'Business & Industrial': 30.0,
    
    # Food & Beverage
    'Food & Beverage': 30.0,
    'Grocery': 25.0,
    
    # Automotive
    'Vehicles & Parts': 35.0,
    'Auto Parts': 30.0,
    
    # Default fallback
    'DEFAULT': 35.0  # 35% default margin for unknown categories
}

# Price-based margin estimation (if we can estimate cost from price)
# Higher price = typically higher margin (premium products)
PRICE_TIER_MARGINS = {
    'LOW': 25.0,      # < $50
    'MEDIUM': 35.0,   # $50 - $200
    'HIGH': 45.0,     # $200 - $500
    'PREMIUM': 55.0   # > $500
}


def get_margin_from_category(category: str, price: float = None) -> float:
    """
    Get margin percentage based on product category and optionally price.
    
    Args:
        category: Product category (from GMC googleProductCategory)
        price: Product price (optional, for price-tier estimation)
    
    Returns:
        Margin percentage (0-100)
    """
    if pd.isna(category) or category == '':
        category = None
    
    # Try exact category match
    if category and category in CATEGORY_MARGIN_DEFAULTS:
        margin = CATEGORY_MARGIN_DEFAULTS[category]
        logger.debug(f"  Found exact category match: {category} → {margin}%")
        return margin
    
    # Try partial category match (e.g., "Home & Garden > Furniture" contains "Furniture")
    if category:
        category_lower = category.lower()
        for cat_key, margin in CATEGORY_MARGIN_DEFAULTS.items():
            if cat_key != 'DEFAULT' and cat_key.lower() in category_lower:
                logger.debug(f"  Found partial category match: {category} (contains {cat_key}) → {margin}%")
                return margin
    
    # Use price tier if available
    if price and not pd.isna(price) and price > 0:
        if price < 50:
            margin = PRICE_TIER_MARGINS['LOW']
        elif price < 200:
            margin = PRICE_TIER_MARGINS['MEDIUM']
        elif price < 500:
            margin = PRICE_TIER_MARGINS['HIGH']
        else:
            margin = PRICE_TIER_MARGINS['PREMIUM']
        logger.debug(f"  Using price tier: ${price:.2f} → {margin}%")
        return margin
    
    # Default fallback
    margin = CATEGORY_MARGIN_DEFAULTS['DEFAULT']
    logger.debug(f"  Using default margin: {margin}%")
    return margin


def load_gmc_data(client_name: str) -> Optional[pd.DataFrame]:
    """
    Load GMC data for the client.
    
    Args:
        client_name: Name of the client
    
    Returns:
        DataFrame with GMC data or None if not found
    """
    # Try to find GMC data file
    # Common locations:
    # - results/{client}/FOLDER2_GMC/
    # - data/{client}/gmc/
    # - {client}_gmc.csv
    # - results/COS_Analysis/Joined_Data/{client}/
    
    client_dir_name = client_name.replace(" ", "_")
    
    possible_paths = [
        BASE_DIR / "results" / "COS_Analysis" / "Joined_Data" / client_dir_name,
        BASE_DIR / "results" / client_dir_name / "FOLDER2_GMC",
        BASE_DIR / "data" / client_dir_name / "gmc",
        BASE_DIR / f"{client_dir_name}_gmc.csv",
        BASE_DIR / f"{client_name}_GMC.csv",
    ]
    
    for path in possible_paths:
        if path.is_file():
            logger.info(f"  Found GMC file: {path}")
            try:
                df = pd.read_csv(path)
                return df
            except Exception as e:
                logger.warning(f"  Could not read {path}: {e}")
        elif path.is_dir():
            # Look for CSV files in directory
            csv_files = list(path.glob("*.csv"))
            if csv_files:
                logger.info(f"  Found GMC directory: {path}")
                # Use most recent file
                latest_file = max(csv_files, key=lambda p: p.stat().st_mtime)
                try:
                    df = pd.read_csv(latest_file)
                    logger.info(f"  Loaded: {latest_file.name} ({len(df)} rows)")
                    return df
                except Exception as e:
                    logger.warning(f"  Could not read {latest_file}: {e}")
    
    logger.warning(f"  No GMC data found for {client_name}")
    return None


def load_google_ads_data(client_name: str) -> Optional[pd.DataFrame]:
    """
    Load Google Ads data for the client (as fallback if no GMC data).
    
    Args:
        client_name: Name of the client
    
    Returns:
        DataFrame with Google Ads data or None if not found
    """
    # Try to find Google Ads data
    client_dir_name = client_name.replace(" ", "_")
    
    possible_paths = [
        BASE_DIR / "results" / "COS_Analysis" / "Joined_Data" / client_dir_name,
        BASE_DIR / "results" / client_dir_name / "FOLDER1_GOOGLEADS",
        BASE_DIR / "data" / client_dir_name / "google_ads",
    ]
    
    for path in possible_paths:
        if path.is_dir():
            csv_files = list(path.glob("*.csv"))
            if csv_files:
                logger.info(f"  Found Google Ads directory: {path}")
                latest_file = max(csv_files, key=lambda p: p.stat().st_mtime)
                try:
                    df = pd.read_csv(latest_file)
                    logger.info(f"  Loaded: {latest_file.name} ({len(df)} rows)")
                    return df
                except Exception as e:
                    logger.warning(f"  Could not read {latest_file}: {e}")
    
    return None


def extract_product_info(data: pd.DataFrame) -> pd.DataFrame:
    """
    Extract product information from GMC or Google Ads data.
    
    Args:
        data: DataFrame with GMC or Google Ads data
    
    Returns:
        DataFrame with columns: Brand (product name), Category, Price
    """
    products = []
    
    logger.info(f"  Available columns: {list(data.columns)[:10]}...")  # Show first 10 columns
    
    # Try to find product name column (multiple possible names)
    product_col = None
    possible_product_cols = [
        'Product Name', 'Product Title', 'title', 'name', 'Brand',
        'Product', 'Item Title', 'product_name', 'product_title'
    ]
    
    for col in data.columns:
        if col in possible_product_cols:
            product_col = col
            break
    
    # If not found, try case-insensitive search
    if not product_col:
        for col in data.columns:
            col_lower = col.lower()
            if any(possible in col_lower for possible in ['product', 'title', 'name', 'brand']):
                product_col = col
                break
    
    if not product_col:
        logger.warning(f"  Could not find product name column. Available columns: {list(data.columns)}")
        # Try to use first column as fallback
        if len(data.columns) > 0:
            product_col = data.columns[0]
            logger.info(f"  Using first column as product name: {product_col}")
        else:
            return pd.DataFrame()
    
    logger.info(f"  Using product column: {product_col}")
    
    # Try to find category column
    category_col = None
    possible_category_cols = [
        'googleProductCategory', 'Product Category', 'category',
        'google_product_category', 'Category'
    ]
    
    for col in data.columns:
        if col in possible_category_cols:
            category_col = col
            break
    
    if not category_col:
        for col in data.columns:
            col_lower = col.lower()
            if 'category' in col_lower:
                category_col = col
                break
    
    if category_col:
        logger.info(f"  Using category column: {category_col}")
    else:
        logger.info(f"  No category column found - will use price tier or default")
    
    # Try to find price column
    price_col = None
    possible_price_cols = [
        'price.value', 'price', 'Price', 'salePrice.value', 'salePrice',
        'price_value', 'product_price'
    ]
    
    for col in data.columns:
        if col in possible_price_cols:
            price_col = col
            break
    
    if not price_col:
        for col in data.columns:
            col_lower = col.lower()
            if 'price' in col_lower:
                price_col = col
                break
    
    if price_col:
        logger.info(f"  Using price column: {price_col}")
    else:
        logger.info(f"  No price column found - will use category or default")
    
    # Extract unique products
    for _, row in data.iterrows():
        product_name = str(row[product_col]) if product_col and product_col in row.index else None
        
        if not product_name or product_name == "nan" or product_name == "None":
            continue
        
        # Clean product name
        product_name = product_name.strip()
        if not product_name:
            continue
        
        category = None
        if category_col and category_col in row.index:
            cat_val = row[category_col]
            if pd.notna(cat_val):
                category = str(cat_val).strip()
                if category == "nan" or category == "None":
                    category = None
        
        price = None
        if price_col and price_col in row.index:
            try:
                price_val = row[price_col]
                if pd.notna(price_val):
                    # Handle string prices (remove $, commas, etc.)
                    if isinstance(price_val, str):
                        price_val = price_val.replace('$', '').replace(',', '').strip()
                    price = float(price_val)
            except:
                price = None
        
        products.append({
            'Brand': product_name,
            'Category': category,
            'Price': price
        })
    
    if not products:
        logger.warning("  No products extracted from data")
        return pd.DataFrame()
    
    products_df = pd.DataFrame(products)
    
    # Remove duplicates (keep first occurrence)
    products_df = products_df.drop_duplicates(subset=['Brand'], keep='first')
    
    logger.info(f"  Extracted {len(products_df)} unique products")
    logger.info(f"  Products with category: {products_df['Category'].notna().sum()}")
    logger.info(f"  Products with price: {products_df['Price'].notna().sum()}")
    
    return products_df


def generate_margin_csv(client_name: str, output_path: Path = None) -> pd.DataFrame:
    """
    Generate margin CSV for a client from available data.
    
    Args:
        client_name: Name of the client
        output_path: Optional path to save CSV (default: {Client Name} Margin.csv)
    
    Returns:
        DataFrame with margin data
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"Generating Margin CSV for: {client_name}")
    logger.info(f"{'='*60}")
    
    # Step 1: Try to load GMC data
    logger.info("\nStep 1: Loading GMC data...")
    gmc_data = load_gmc_data(client_name)
    
    # Step 2: If no GMC, try Google Ads data
    if gmc_data is None or gmc_data.empty:
        logger.info("\nStep 2: No GMC data found, trying Google Ads data...")
        ads_data = load_google_ads_data(client_name)
        if ads_data is not None and not ads_data.empty:
            gmc_data = ads_data
        else:
            logger.warning("  No GMC or Google Ads data found")
            logger.info("  Will create margin CSV with default margin for all products")
            gmc_data = None
    
    # Step 3: Extract product information
    if gmc_data is not None and not gmc_data.empty:
        logger.info("\nStep 3: Extracting product information...")
        products_df = extract_product_info(gmc_data)
    else:
        # If no data, we'll need to get product names from somewhere else
        # For now, create empty DataFrame
        logger.warning("  No product data available - cannot generate margin CSV")
        logger.info("  You may need to manually create the CSV with product names")
        return pd.DataFrame()
    
    if products_df.empty:
        logger.warning("  No products extracted")
        return pd.DataFrame()
    
    # Step 4: Calculate margins for each product
    logger.info("\nStep 4: Calculating margins...")
    margins = []
    
    category_counts = {}
    price_tier_counts = {'LOW': 0, 'MEDIUM': 0, 'HIGH': 0, 'PREMIUM': 0, 'UNKNOWN': 0}
    
    for _, row in products_df.iterrows():
        product_name = row['Brand']
        category = row['Category']
        price = row['Price']
        
        # Calculate margin
        margin = get_margin_from_category(category, price)
        
        margins.append({
            'Brand': product_name,
            'Margin_Pct': margin,
            'Gross_Sales': None  # Not available from GMC/Ads data
        })
        
        # Track statistics
        if category:
            category_counts[category] = category_counts.get(category, 0) + 1
        
        if price and not pd.isna(price):
            if price < 50:
                price_tier_counts['LOW'] += 1
            elif price < 200:
                price_tier_counts['MEDIUM'] += 1
            elif price < 500:
                price_tier_counts['HIGH'] += 1
            else:
                price_tier_counts['PREMIUM'] += 1
        else:
            price_tier_counts['UNKNOWN'] += 1
    
    margins_df = pd.DataFrame(margins)
    
    # Step 5: Save to CSV
    if output_path is None:
        output_path = BASE_DIR / f"{client_name} Margin.csv"
    
    margins_df.to_csv(output_path, index=False)
    logger.info(f"\n✅ Margin CSV generated: {output_path}")
    logger.info(f"   Total products: {len(margins_df)}")
    logger.info(f"   Margin range: {margins_df['Margin_Pct'].min():.1f}% - {margins_df['Margin_Pct'].max():.1f}%")
    logger.info(f"   Average margin: {margins_df['Margin_Pct'].mean():.1f}%")
    
    # Print statistics
    if category_counts:
        logger.info(f"\n   Products by category:")
        for cat, count in sorted(category_counts.items(), key=lambda x: x[1], reverse=True)[:10]:
            margin = get_margin_from_category(cat)
            logger.info(f"     {cat}: {count} products (margin: {margin}%)")
    
    logger.info(f"\n   Products by price tier:")
    for tier, count in price_tier_counts.items():
        if count > 0:
            margin = PRICE_TIER_MARGINS.get(tier, CATEGORY_MARGIN_DEFAULTS['DEFAULT'])
            logger.info(f"     {tier}: {count} products (margin: {margin}%)")
    
    return margins_df


def main():
    """Main function to run the script."""
    parser = argparse.ArgumentParser(description='Generate Margin CSV from available data')
    parser.add_argument('--client', type=str, help='Client name (e.g., "GroveMade")')
    parser.add_argument('--all', action='store_true', help='Generate for all clients')
    parser.add_argument('--output', type=str, help='Output file path (optional)')
    
    args = parser.parse_args()
    
    if args.all:
        # Generate for all known clients
        clients = [
            "Daniel House Club",
            "Simply Seattle",
            "GroveMade",
            "MyBinding",
            "Outdoor Research"
        ]
        
        for client in clients:
            try:
                generate_margin_csv(client)
            except Exception as e:
                logger.error(f"Error generating margin CSV for {client}: {e}")
    elif args.client:
        output_path = Path(args.output) if args.output else None
        generate_margin_csv(args.client, output_path)
    else:
        parser.print_help()
        logger.error("\nPlease specify --client or --all")


if __name__ == "__main__":
    main()
