"""
COS Overspend/Underspend Analyzer
==================================
Main script for analyzing Cost of Sale (COS) and identifying overspenders and underspenders.
Uses data from Google Merchant Center (GMC), Google Ads, and GA4.

Features:
- Brand priority (Option 3: Date+Brand only) for now; product-level skipped
- Dynamic column detection
- Comprehensive logging
- Statistical analysis with multiple models
- HTML report generation
"""

import sys
import os
import json
import yaml
import pickle
import re
import html
import logging
import warnings
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union
from collections import defaultdict

import pandas as pd
import numpy as np

# Optional imports for multivariate modeling.  If scikit‑learn is not available,
# SKLEARN_AVAILABLE will be set to False and multivariate analysis will be skipped.
try:
    from sklearn.model_selection import train_test_split
    from sklearn.linear_model import LinearRegression, Ridge, Lasso
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.metrics import r2_score, mean_squared_error
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

# Optional imports for statistical analysis
try:
    from scipy import stats
    from scipy.optimize import curve_fit
    from scipy.stats import f as f_dist
    SCIPY_AVAILABLE = True
except ImportError:
    stats = None
    f_dist = None
    SCIPY_AVAILABLE = False
    warnings.warn("scipy not available - statistical analysis will be limited")

try:
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import r2_score, mean_squared_error
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    warnings.warn("sklearn not available - ML analysis will be limited")

# Optional imports for GMC
try:
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    GMC_AVAILABLE = True
except ImportError:
    GMC_AVAILABLE = False
    warnings.warn("Google API libraries not available - GMC fetching will not work")

# Optional imports for GA4
try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import (
        RunReportRequest, Dimension, Metric, DateRange
    )
    from google.oauth2.credentials import Credentials
    GA4_AVAILABLE = True
except ImportError:
    GA4_AVAILABLE = False
    warnings.warn("GA4 libraries not available - GA4 fetching will not work")

from typing import List  # ensure List is available for simplified Ads fetch

# Optional imports for visualization
try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    import seaborn as sns
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    warnings.warn("matplotlib not available - visualizations will not be generated")

import requests

warnings.filterwarnings('ignore')

# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

BASE_DIR = Path(__file__).parent if Path(__file__).parent.exists() else Path(r"C:\Users\User\Documents\GeoStatbidPython")
RESULTS_DIR = BASE_DIR / "results" / "COS_Analysis"
CACHE_DIR = BASE_DIR / "cache"
REPORTS_DIR = RESULTS_DIR / "Reports"
EXCEL_DIR = RESULTS_DIR / "Excel"

# Rows with missing/empty brand are tagged with this and excluded from main COS logic;
# they are written to an "Unmatched" Excel sheet and a small HTML section.
UNMATCHED_BRAND_LABEL = "#N/A (Missing Brand)"

# Create directories
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
EXCEL_DIR.mkdir(parents=True, exist_ok=True)

# Configuration paths
CREDENTIALS_PATH = BASE_DIR / "credentials.json"
CONFIG_PATH = BASE_DIR / "google-ads.yaml"
GMC_CREDENTIALS = BASE_DIR / "gmc_credentials.json"

# API endpoints
TOKEN_URL = "https://accounts.google.com/o/oauth2/token"
GOOGLE_ADS_BASE = "https://googleads.googleapis.com/v19"
GMC_SCOPE = "https://www.googleapis.com/auth/content"

# Client IDs - Dictionary mapping client names to their IDs
# Limit the set of clients processed by this script.  Only the following clients
# will be available for selection in this version: HockeyMonkey, GoalieMonkey,
# BaseballMonkey, LacrosseMonkey and HockeyMonkey CA.  All other entries
# previously defined in the CLIENT_IDS dictionary have been removed so that
# accidentally selecting unsupported clients will result in a key error.  If
# additional clients need to be re-enabled, simply add them back to this
# dictionary with their respective merchant, customer and GA4 identifiers.
CLIENT_IDS = {
    "HockeyMonkey": {"merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    "GoalieMonkey": {"merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    "BaseballMonkey": {"merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
    "LacrosseMonkey": {"merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
    "HockeyMonkey CA": {"merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
}

# Customer IDs with limited field support (use SIMPLIFIED query)
LIMITED_FIELDS_CUSTOMERS = {
    "6278923025",  # GoalieMonkey
    "7378211911",  # HockeyMonkeyCA
    "8349021709"   # HockeyMonkeyUS
}

# Google Ads fetch: cap range and chunk to avoid MemoryError on large accounts (e.g. HockeyMonkey CA/US)
GOOGLE_ADS_MAX_DAYS = 3 * 365
GOOGLE_ADS_CHUNK_DAYS = 180

# ============================================================================
# LOGGING SETUP
# ============================================================================

def setup_logger(name: str = "COS_OVERSEND", log_file: Optional[Path] = None) -> logging.Logger:
    """Set up logger with file and console handlers."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    # Remove existing handlers
    logger.handlers = []
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    console_handler.setFormatter(console_format)
    logger.addHandler(console_handler)
    
    # File handler (if log_file provided); accept str or Path
    if log_file:
        log_path = Path(log_file) if isinstance(log_file, str) else log_file
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(str(log_path), encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_format = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
        file_handler.setFormatter(file_format)
        logger.addHandler(file_handler)
    
    return logger

# Create main logger
logger = setup_logger("COS_OVERSEND")

# ============================================================================
# DYNAMIC COLUMN DETECTION HELPER FUNCTIONS
# ============================================================================

def detect_product_columns(df: pd.DataFrame, source: str = "unknown") -> dict:
    """
    Dynamically detect product-related columns in a DataFrame.
    
    Returns dict with:
    - 'product_name_col': Column containing product names/titles
    - 'product_id_col': Column containing product IDs
    - 'all_candidates': List of all candidate columns found
    """
    if df.empty:
        return {'product_name_col': None, 'product_id_col': None, 'all_candidates': []}
    
    # Patterns to search for (case-insensitive)
    product_name_patterns = [
        r'product.*title', r'product.*name', r'^title$', r'^name$',
        r'item.*title', r'item.*name', r'product.*title', r'product.*name',
        r'^title$', r'^name$', r'product_title', r'product_name',
        r'item_title', r'item_name', r'brand_actual'  # Google Ads sometimes uses this
    ]
    
    product_id_patterns = [
        r'product.*id', r'item.*id', r'offer.*id', r'product_id',
        r'item_id', r'offer_id', r'sku', r'product.*item.*id'
    ]
    
    product_name_col = None
    product_id_col = None
    all_candidates = []
    
    # Search for product name column
    for col in df.columns:
        col_lower = str(col).lower()
        for pattern in product_name_patterns:
            if re.search(pattern, col_lower):
                # Check if column has non-empty values
                non_empty = df[col].notna().sum()
                if non_empty > 0:
                    all_candidates.append({
                        'column': col,
                        'type': 'product_name',
                        'non_empty': non_empty,
                        'unique': df[col].nunique(),
                        'sample': list(df[col].dropna().head(3).astype(str))
                    })
                    if product_name_col is None:  # Take first match
                        product_name_col = col
                break
    
    # Search for product ID column
    for col in df.columns:
        col_lower = str(col).lower()
        for pattern in product_id_patterns:
            if re.search(pattern, col_lower):
                non_empty = df[col].notna().sum()
                if non_empty > 0:
                    all_candidates.append({
                        'column': col,
                        'type': 'product_id',
                        'non_empty': non_empty,
                        'unique': df[col].nunique()
                    })
                    if product_id_col is None:
                        product_id_col = col
                break
    
    return {
        'product_name_col': product_name_col,
        'product_id_col': product_id_col,
        'all_candidates': all_candidates
    }


def detect_brand_columns(df: pd.DataFrame, source: str = "unknown") -> dict:
    """
    Dynamically detect brand-related columns in a DataFrame.
    
    Returns dict with:
    - 'brand_col': Column containing brand information
    - 'all_candidates': List of all candidate columns found
    """
    if df.empty:
        return {'brand_col': None, 'all_candidates': []}
    
    brand_patterns = [
        r'^brand$', r'product.*brand', r'item.*brand', r'brand.*name',
        r'manufacturer', r'maker', r'vendor'
    ]
    
    brand_col = None
    all_candidates = []
    
    for col in df.columns:
        col_lower = str(col).lower()
        for pattern in brand_patterns:
            if re.search(pattern, col_lower):
                non_empty = df[col].notna().sum()
                if non_empty > 0:
                    all_candidates.append({
                        'column': col,
                        'type': 'brand',
                        'non_empty': non_empty,
                        'unique': df[col].nunique(),
                        'sample': list(df[col].dropna().head(5).astype(str))
                    })
                    if brand_col is None:
                        brand_col = col
                break
    
    return {
        'brand_col': brand_col,
        'all_candidates': all_candidates
    }


def detect_date_columns(df: pd.DataFrame, source: str = "unknown") -> dict:
    """
    Dynamically detect date-related columns in a DataFrame.
    
    Returns dict with:
    - 'date_col': Primary date column
    - 'all_candidates': List of all candidate columns found
    """
    if df.empty:
        return {'date_col': None, 'all_candidates': []}
    
    date_patterns = [
        r'^date$', r'segments\.date', r'date.*time', r'timestamp',
        r'day', r'period', r'start.*date', r'end.*date'
    ]
    
    date_col = None
    all_candidates = []
    
    for col in df.columns:
        col_lower = str(col).lower()
        for pattern in date_patterns:
            if re.search(pattern, col_lower):
                # Check if it's actually a date-like column
                try:
                    sample = df[col].dropna().head(10)
                    if len(sample) > 0:
                        # Try to parse as date
                        pd.to_datetime(sample.iloc[0], errors='raise')
                        all_candidates.append({
                            'column': col,
                            'type': 'date',
                            'non_empty': df[col].notna().sum(),
                            'unique': df[col].nunique(),
                            'sample_dates': list(sample.head(3).astype(str))
                        })
                        if date_col is None:
                            date_col = col
                except:
                    pass
                break
    
    # Fallback: check if column name is exactly "Date"
    if date_col is None and "Date" in df.columns:
        date_col = "Date"
        all_candidates.append({
            'column': 'Date',
            'type': 'date',
            'non_empty': df['Date'].notna().sum(),
            'unique': df['Date'].nunique()
        })
    
    return {
        'date_col': date_col,
        'all_candidates': all_candidates
    }


def detect_metric_columns(df: pd.DataFrame, source: str = "unknown") -> dict:
    """
    Dynamically detect metric columns (cost, revenue, clicks, etc.) in a DataFrame.
    
    Returns dict with metric column names by category.
    """
    if df.empty:
        return {
            'cost_cols': [],
            'revenue_cols': [],
            'click_cols': [],
            'conversion_cols': [],
            'impression_cols': [],
            'all_metrics': []
        }
    
    cost_patterns = [r'cost', r'spend', r'expense', r'price.*cost']
    revenue_patterns = [r'revenue', r'sales', r'conversion.*value', r'value.*usd']
    click_patterns = [r'click', r'ctr']
    conversion_patterns = [r'conversion', r'purchase', r'purchases']
    impression_patterns = [r'impression', r'view', r'views']
    
    metrics = {
        'cost_cols': [],
        'revenue_cols': [],
        'click_cols': [],
        'conversion_cols': [],
        'impression_cols': [],
        'all_metrics': []
    }
    
    for col in df.columns:
        col_lower = str(col).lower()
        
        # Check each category
        for pattern in cost_patterns:
            if re.search(pattern, col_lower):
                metrics['cost_cols'].append(col)
                metrics['all_metrics'].append({'column': col, 'type': 'cost'})
                break
        
        for pattern in revenue_patterns:
            if re.search(pattern, col_lower):
                metrics['revenue_cols'].append(col)
                metrics['all_metrics'].append({'column': col, 'type': 'revenue'})
                break
        
        for pattern in click_patterns:
            if re.search(pattern, col_lower):
                metrics['click_cols'].append(col)
                metrics['all_metrics'].append({'column': col, 'type': 'click'})
                break
        
        for pattern in conversion_patterns:
            if re.search(pattern, col_lower):
                metrics['conversion_cols'].append(col)
                metrics['all_metrics'].append({'column': col, 'type': 'conversion'})
                break
        
        for pattern in impression_patterns:
            if re.search(pattern, col_lower):
                metrics['impression_cols'].append(col)
                metrics['all_metrics'].append({'column': col, 'type': 'impression'})
                break
    
    return metrics


def log_data_source_columns(df: pd.DataFrame, source_name: str, logger):
    """
    Comprehensive logging of all columns in a data source.
    This is like an EDA - shows what we have before making assumptions.
    """
    logger.info("  " + "="*80)
    logger.info(f"  📊 DATA SOURCE COLUMN ANALYSIS: {source_name}")
    logger.info("  " + "="*80)
    
    if df.empty:
        logger.warning(f"  ⚠️  {source_name} DataFrame is EMPTY")
        return
    
    logger.info(f"  📋 BASIC INFO:")
    logger.info(f"     • Total rows: {len(df):,}")
    logger.info(f"     • Total columns: {len(df.columns)}")
    logger.info(f"  ")
    
    logger.info(f"  📋 ALL COLUMNS ({len(df.columns)} total):")
    for i, col in enumerate(df.columns, 1):
        dtype = df[col].dtype
        non_null = df[col].notna().sum()
        null_count = df[col].isna().sum()
        unique_count = df[col].nunique()
        
        logger.info(f"     {i:3d}. '{col}'")
        logger.info(f"         • Data type: {dtype}")
        logger.info(f"         • Non-null: {non_null:,} ({non_null/len(df)*100:.1f}%)")
        logger.info(f"         • Null: {null_count:,} ({null_count/len(df)*100:.1f}%)")
        logger.info(f"         • Unique values: {unique_count:,}")
        
        # Show sample values for non-numeric columns
        if dtype == 'object' and non_null > 0:
            sample = df[col].dropna().head(3).astype(str).tolist()
            logger.info(f"         • Sample values: {sample}")
        elif pd.api.types.is_numeric_dtype(dtype) and non_null > 0:
            min_val = df[col].min()
            max_val = df[col].max()
            mean_val = df[col].mean()
            logger.info(f"         • Range: {min_val:.2f} to {max_val:.2f} (mean: {mean_val:.2f})")
        logger.info(f"  ")
    
    # Now detect key columns
    logger.info(f"  " + "="*80)
    logger.info(f"  🔍 DETECTED KEY COLUMNS:")
    logger.info(f"  " + "="*80)
    
    # Detect product columns
    product_info = detect_product_columns(df, source_name)
    logger.info(f"  📦 PRODUCT COLUMNS:")
    if product_info['product_name_col']:
        logger.info(f"     ✅ Product Name/Title: '{product_info['product_name_col']}'")
        logger.info(f"        • Non-empty: {df[product_info['product_name_col']].notna().sum():,}")
        logger.info(f"        • Unique: {df[product_info['product_name_col']].nunique():,}")
    else:
        logger.warning(f"     ❌ No product name/title column detected")
    
    if product_info['product_id_col']:
        logger.info(f"     ✅ Product ID: '{product_info['product_id_col']}'")
    else:
        logger.info(f"     ℹ️  No product ID column detected")
    
    if product_info['all_candidates']:
        logger.info(f"     📋 All product-related candidates found:")
        for cand in product_info['all_candidates']:
            logger.info(f"        • '{cand['column']}' ({cand['type']}): {cand['non_empty']:,} non-empty, {cand['unique']:,} unique")
    
    # Detect brand columns
    brand_info = detect_brand_columns(df, source_name)
    logger.info(f"  ")
    logger.info(f"  🏷️  BRAND COLUMNS:")
    if brand_info['brand_col']:
        logger.info(f"     ✅ Brand: '{brand_info['brand_col']}'")
        logger.info(f"        • Non-empty: {df[brand_info['brand_col']].notna().sum():,}")
        logger.info(f"        • Unique: {df[brand_info['brand_col']].nunique():,}")
        sample_brands = list(df[brand_info['brand_col']].dropna().head(5).astype(str))
        logger.info(f"        • Sample: {sample_brands}")
    else:
        logger.warning(f"     ❌ No brand column detected")
    
    if brand_info['all_candidates']:
        logger.info(f"     📋 All brand-related candidates found:")
        for cand in brand_info['all_candidates']:
            logger.info(f"        • '{cand['column']}': {cand['non_empty']:,} non-empty, {cand['unique']:,} unique")
    
    # Detect date columns
    date_info = detect_date_columns(df, source_name)
    logger.info(f"  ")
    logger.info(f"  📅 DATE COLUMNS:")
    if date_info['date_col']:
        logger.info(f"     ✅ Date: '{date_info['date_col']}'")
        logger.info(f"        • Non-empty: {df[date_info['date_col']].notna().sum():,}")
        logger.info(f"        • Unique: {df[date_info['date_col']].nunique():,}")
        if df[date_info['date_col']].notna().sum() > 0:
            date_range = f"{df[date_info['date_col']].min()} to {df[date_info['date_col']].max()}"
            logger.info(f"        • Range: {date_range}")
    else:
        logger.warning(f"     ❌ No date column detected")
    
    # Detect metric columns
    metrics_info = detect_metric_columns(df, source_name)
    logger.info(f"  ")
    logger.info(f"  📊 METRIC COLUMNS:")
    if metrics_info['cost_cols']:
        logger.info(f"     ✅ Cost columns: {metrics_info['cost_cols']}")
    if metrics_info['revenue_cols']:
        logger.info(f"     ✅ Revenue columns: {metrics_info['revenue_cols']}")
    if metrics_info['click_cols']:
        logger.info(f"     ✅ Click columns: {metrics_info['click_cols']}")
    if metrics_info['conversion_cols']:
        logger.info(f"     ✅ Conversion columns: {metrics_info['conversion_cols']}")
    if metrics_info['impression_cols']:
        logger.info(f"     ✅ Impression columns: {metrics_info['impression_cols']}")
    
    if not any([metrics_info['cost_cols'], metrics_info['revenue_cols'], 
                metrics_info['click_cols'], metrics_info['conversion_cols'], 
                metrics_info['impression_cols']]):
        logger.warning(f"     ❌ No metric columns detected")
    
    logger.info("  " + "="*80)
    
    return {
        'product': product_info,
        'brand': brand_info,
        'date': date_info,
        'metrics': metrics_info
    }


def generate_pre_join_eda_report(
    gmc_df: pd.DataFrame,
    googleads_df: pd.DataFrame,
    ga4_df: pd.DataFrame,
    client_label: str = "Unknown",
    output_dir: Optional[Path] = None,
    googleads_diagnostics: Optional[Dict[str, Any]] = None
) -> Path:
    """
    Generate comprehensive EDA report for all 3 data sources before joining.
    
    This helps verify what data was actually downloaded from each source.
    
    Args:
        gmc_df: GMC products DataFrame
        googleads_df: Google Ads performance DataFrame
        ga4_df: GA4 revenue DataFrame
        client_label: Client name
        output_dir: Output directory (defaults to REPORTS_DIR)
    
    Returns:
        Path to generated EDA report file
    """
    if output_dir is None:
        output_dir = REPORTS_DIR
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{client_label.replace(' ', '_')}_Pre_Join_EDA_{timestamp}.txt"
    
    logger.info("  " + "="*80)
    logger.info(f"  📊 GENERATING PRE-JOIN EDA REPORT: {client_label}")
    logger.info("  " + "="*80)
    
    report_lines = []
    report_lines.append("="*80)
    report_lines.append(f"PRE-JOIN EXPLORATORY DATA ANALYSIS (EDA) REPORT")
    report_lines.append(f"Client: {client_label}")
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("="*80)
    report_lines.append("")
    report_lines.append("This report analyzes the 3 data sources BEFORE joining:")
    report_lines.append("  1. GMC (Google Merchant Center) Products")
    report_lines.append("  2. Google Ads Shopping Performance")
    report_lines.append("  3. GA4 (Google Analytics 4) Product Revenue")
    report_lines.append("")
    report_lines.append("="*80)
    report_lines.append("")
    
    # ========================================================================
    # 1. GMC PRODUCTS ANALYSIS
    # ========================================================================
    report_lines.append("="*80)
    report_lines.append("1. GMC (Google Merchant Center) PRODUCTS")
    report_lines.append("="*80)
    report_lines.append("")
    
    if gmc_df.empty:
        report_lines.append("  ❌ GMC DataFrame is EMPTY")

        # Explain how GA4 revenue is used in the COS pipeline
        report_lines.append("")
        report_lines.append("  ℹ️  GA4 revenue is downloaded but is not joined directly into the main dataset.")
        report_lines.append("  Instead, GA4 revenue values are used to override the Ads conversion value on a per-product basis without reducing the data.")
        report_lines.append("  Revenue for each row is calculated as follows (in priority order):")
        report_lines.append("    1. Ads Conversion Value (USD), if present.")
        report_lines.append("    2. Price × Conversions (approximate), when Ads conversion value is missing and price and conversions are available.")
        report_lines.append("    3. GA4 Revenue override, applied only when GA4 has matching product/date information; no rows are dropped.")
        report_lines.append("    4. Estimated revenue using dataset-wide averages (revenue per conversion, click, or impression) when revenue is still missing.")
        report_lines.append("  The column 'Revenue Source' in the joined data indicates which method was used for each row.")
    else:
        report_lines.append(f"  ✅ GMC DataFrame: {len(gmc_df):,} rows, {len(gmc_df.columns)} columns")
        report_lines.append("")
        
        # Basic info
        report_lines.append("  📋 BASIC INFORMATION:")
        report_lines.append(f"     • Total products: {len(gmc_df):,}")
        report_lines.append(f"     • Total columns: {len(gmc_df.columns)}")
        report_lines.append("")
        
        # All columns
        report_lines.append("  📋 ALL COLUMNS:")
        for i, col in enumerate(gmc_df.columns, 1):
            dtype = gmc_df[col].dtype
            non_null = gmc_df[col].notna().sum()
            null_count = gmc_df[col].isna().sum()
            unique_count = gmc_df[col].nunique()
            
            report_lines.append(f"     {i:3d}. '{col}'")
            report_lines.append(f"         • Data type: {dtype}")
            report_lines.append(f"         • Non-null: {non_null:,} ({non_null/len(gmc_df)*100:.1f}%)")
            report_lines.append(f"         • Null: {null_count:,} ({null_count/len(gmc_df)*100:.1f}%)")
            report_lines.append(f"         • Unique values: {unique_count:,}")
            
            # Show sample values
            if dtype == 'object' and non_null > 0:
                sample = gmc_df[col].dropna().head(3).astype(str).tolist()
                report_lines.append(f"         • Sample: {sample}")
            elif pd.api.types.is_numeric_dtype(dtype) and non_null > 0:
                min_val = gmc_df[col].min()
                max_val = gmc_df[col].max()
                mean_val = gmc_df[col].mean()
                report_lines.append(f"         • Range: {min_val:.2f} to {max_val:.2f} (mean: {mean_val:.2f})")
            report_lines.append("")
        
        # Detected key columns
        gmc_product_info = detect_product_columns(gmc_df, "GMC")
        gmc_brand_info = detect_brand_columns(gmc_df, "GMC")
        gmc_date_info = detect_date_columns(gmc_df, "GMC")
        
        report_lines.append("  🔍 DETECTED KEY COLUMNS:")
        report_lines.append("")
        
        report_lines.append("  📦 PRODUCT COLUMNS:")
        if gmc_product_info['product_name_col']:
            report_lines.append(f"     ✅ Product Name/Title: '{gmc_product_info['product_name_col']}'")
            report_lines.append(f"        • Non-empty: {gmc_df[gmc_product_info['product_name_col']].notna().sum():,}")
            report_lines.append(f"        • Unique: {gmc_df[gmc_product_info['product_name_col']].nunique():,}")
        else:
            report_lines.append("     ❌ No product name/title column detected")
        
        if gmc_product_info['product_id_col']:
            report_lines.append(f"     ✅ Product ID: '{gmc_product_info['product_id_col']}'")
        else:
            report_lines.append("     ℹ️  No product ID column detected")
        report_lines.append("")
        
        report_lines.append("  🏷️  BRAND COLUMNS:")
        if gmc_brand_info['brand_col']:
            report_lines.append(f"     ✅ Brand: '{gmc_brand_info['brand_col']}'")
            report_lines.append(f"        • Non-empty: {gmc_df[gmc_brand_info['brand_col']].notna().sum():,}")
            report_lines.append(f"        • Unique brands: {gmc_df[gmc_brand_info['brand_col']].nunique():,}")
            if gmc_df[gmc_brand_info['brand_col']].notna().sum() > 0:
                sample_brands = list(gmc_df[gmc_brand_info['brand_col']].dropna().head(10).astype(str))
                report_lines.append(f"        • Sample brands: {sample_brands}")
        else:
            report_lines.append("     ❌ No brand column detected")
        report_lines.append("")
        
        report_lines.append("  📅 DATE COLUMNS:")
        if gmc_date_info['date_col']:
            report_lines.append(f"     ✅ Date: '{gmc_date_info['date_col']}'")
            report_lines.append(f"        • Non-empty: {gmc_df[gmc_date_info['date_col']].notna().sum():,}")
        else:
            report_lines.append("     ℹ️  No date column (expected - GMC products don't have dates)")
        report_lines.append("")
        # GMC costOfGoodsSold (P1 #10); flattened GMC uses costOfGoodsSold.value
        cog_col = next((c for c in gmc_df.columns if str(c) in ("costOfGoodsSold", "costOfGoodsSold.value") or "cost_of_goods_sold" in str(c).lower()), None)
        has_cogs = False
        if cog_col is not None:
            has_cogs = (gmc_df[cog_col].notna() & (pd.to_numeric(gmc_df[cog_col], errors="coerce").fillna(0) > 0)).any()
        report_lines.append("  💰 GMC costOfGoodsSold:")
        report_lines.append(f"     • GMC has costOfGoodsSold: {'Yes' if has_cogs else 'No'}")
        report_lines.append("")
    
    # ========================================================================
    # 2. GOOGLE ADS ANALYSIS
    # ========================================================================
    report_lines.append("="*80)
    report_lines.append("2. GOOGLE ADS SHOPPING PERFORMANCE")
    report_lines.append("="*80)
    report_lines.append("")
    
    if googleads_df.empty:
        report_lines.append("  ❌ Google Ads DataFrame is EMPTY")
        diag_empty = (googleads_diagnostics or {}) if isinstance(googleads_diagnostics, dict) else {}
        if diag_empty:
            report_lines.append(f"     • Query type: {diag_empty.get('query_type') or 'N/A'}")
            if diag_empty.get("is_limited_fields_account"):
                report_lines.append("     • is_limited_fields_account: True")
            report_lines.append("     (Shopping returned 0 rows and campaign/customer fallbacks did not yield data.)")
        report_lines.append("")
    else:
        report_lines.append(f"  ✅ Google Ads DataFrame: {len(googleads_df):,} rows, {len(googleads_df.columns)} columns")
        report_lines.append("")
        
        # Basic info
        report_lines.append("  📋 BASIC INFORMATION:")
        report_lines.append(f"     • Total rows: {len(googleads_df):,}")
        report_lines.append(f"     • Total columns: {len(googleads_df.columns)}")
        report_lines.append("")
        
        # All columns
        report_lines.append("  📋 ALL COLUMNS:")
        for i, col in enumerate(googleads_df.columns, 1):
            dtype = googleads_df[col].dtype
            non_null = googleads_df[col].notna().sum()
            null_count = googleads_df[col].isna().sum()
            unique_count = googleads_df[col].nunique()
            
            report_lines.append(f"     {i:3d}. '{col}'")
            report_lines.append(f"         • Data type: {dtype}")
            report_lines.append(f"         • Non-null: {non_null:,} ({non_null/len(googleads_df)*100:.1f}%)")
            report_lines.append(f"         • Null: {null_count:,} ({null_count/len(googleads_df)*100:.1f}%)")
            report_lines.append(f"         • Unique values: {unique_count:,}")
            
            # Show sample values
            if dtype == 'object' and non_null > 0:
                sample = googleads_df[col].dropna().head(3).astype(str).tolist()
                report_lines.append(f"         • Sample: {sample}")
            elif pd.api.types.is_numeric_dtype(dtype) and non_null > 0:
                min_val = googleads_df[col].min()
                max_val = googleads_df[col].max()
                mean_val = googleads_df[col].mean()
                report_lines.append(f"         • Range: {min_val:.2f} to {max_val:.2f} (mean: {mean_val:.2f})")
            report_lines.append("")
        
        # Detected key columns
        googleads_product_info = detect_product_columns(googleads_df, "Google Ads")
        googleads_date_info = detect_date_columns(googleads_df, "Google Ads")
        googleads_metrics_info = detect_metric_columns(googleads_df, "Google Ads")
        
        report_lines.append("  🔍 DETECTED KEY COLUMNS:")
        report_lines.append("")
        
        report_lines.append("  📦 PRODUCT COLUMNS:")
        if googleads_product_info['product_name_col']:
            pn_col = googleads_product_info['product_name_col']
            non_empty = googleads_df[pn_col].notna().sum()
            pn_check = googleads_df[pn_col].astype(str).str.strip()
            non_empty_str = (pn_check != "").sum()
            unique_products = googleads_df[pn_col].nunique()
            
            report_lines.append(f"     ✅ Product Name/Title: '{pn_col}'")
            report_lines.append(f"        • Non-null: {non_empty:,}")
            report_lines.append(f"        • Non-empty strings: {non_empty_str:,}")
            report_lines.append(f"        • Unique products: {unique_products:,}")
            
            if non_empty_str > 0:
                sample_products = list(googleads_df[pn_col].dropna().head(5).astype(str))
                report_lines.append(f"        • Sample products: {sample_products}")
            else:
                report_lines.append("        ⚠️  WARNING: Product names are all empty!")
        else:
            report_lines.append("     ❌ No product name/title column detected")
        report_lines.append("")
        
        report_lines.append("  📅 DATE COLUMNS:")
        if googleads_date_info['date_col']:
            date_col = googleads_date_info['date_col']
            report_lines.append(f"     ✅ Date: '{date_col}'")
            report_lines.append(f"        • Non-empty: {googleads_df[date_col].notna().sum():,}")
            report_lines.append(f"        • Unique dates: {googleads_df[date_col].nunique():,}")
            if googleads_df[date_col].notna().sum() > 0:
                date_range = f"{googleads_df[date_col].min()} to {googleads_df[date_col].max()}"
                report_lines.append(f"        • Date range: {date_range}")
        else:
            report_lines.append("     ❌ No date column detected")
        report_lines.append("")
        
        # Query type, fetch diagnostics, and key column presence (P1 #12)
        diag = (googleads_diagnostics or {}) if isinstance(googleads_diagnostics, dict) else {}
        qtype = str(diag.get("query_type") or "not available")
        report_lines.append("  📡 QUERY TYPE AND KEY COLUMNS:")
        report_lines.append(f"     • Query type: {qtype}")
        # Surface fetch path: LIMITED_FIELDS, fallbacks, built_from
        if diag.get("is_limited_fields_account"):
            report_lines.append(f"     • is_limited_fields_account: True")
        if diag.get("query_switched"):
            report_lines.append(f"     • query_switched: True ({diag.get('switch_reason') or 'N/A'})")
        if diag.get("campaign_fallback_applied"):
            report_lines.append(f"     • campaign_fallback_applied: True (cost_total=${float(diag.get('campaign_fallback_cost_total') or 0):,.2f})")
            if diag.get("campaign_fallback_unfiltered"):
                report_lines.append(f"     • campaign_fallback_unfiltered: True (all campaign types)")
        if diag.get("customer_fallback_applied"):
            report_lines.append(f"     • customer_fallback_applied: True (cost_total=${float(diag.get('customer_fallback_cost_total') or 0):,.2f})")
        if diag.get("built_from_campaign_fallback"):
            report_lines.append(f"     • built_from_campaign_fallback: True (Shopping returned 0 rows)")
            if diag.get("built_from_campaign_unfiltered"):
                report_lines.append(f"     • built_from_campaign_unfiltered: True")
        if diag.get("built_from_customer_fallback"):
            report_lines.append(f"     • built_from_customer_fallback: True (Shopping returned 0 rows)")
        pid_ok = "Product Item ID" in googleads_df.columns and (googleads_df["Product Item ID"].astype(str).str.strip() != "").any()
        pt_ok = "Product Title" in googleads_df.columns and (googleads_df["Product Title"].astype(str).str.strip() != "").any()
        cost_ok = "Cost (USD)" in googleads_df.columns and (pd.to_numeric(googleads_df["Cost (USD)"], errors="coerce") > 0).any()
        conv_ok = "Conversion Value (USD)" in googleads_df.columns and (pd.to_numeric(googleads_df["Conversion Value (USD)"], errors="coerce") > 0).any()
        report_lines.append(f"     • Product Item ID: {'present' if pid_ok else 'empty'}")
        report_lines.append(f"     • Product Title: {'present' if pt_ok else 'empty'}")
        report_lines.append(f"     • Cost (USD): {'present' if cost_ok else 'empty'}")
        report_lines.append(f"     • Conversion Value (USD): {'present' if conv_ok else 'empty'}")
        report_lines.append("")
        
        # COS impact: when both Cost and Conversion Value are all zero, models and Actual COS will be empty
        if not cost_ok and not conv_ok:
            report_lines.append("  ⚠️  COS IMPACT (Google Ads):")
            report_lines.append("     Cost (USD) and Conversion Value (USD) are ALL ZERO (or missing).")
            report_lines.append("     The COS pipeline cannot fit spend–revenue models; Statistical Methods will show")
            report_lines.append("     'Brands with Selected Models: 0' and 'N/A Actual COS'. Check: Google Ads query,")
            report_lines.append("     date range, Shopping campaign structure, and cache (use fresh fetch or a cache")
            report_lines.append("     from a run that had non-zero Ads). Product Title with 1 unique is OK: we use")
            report_lines.append("     Option 3 (Date+Brand); the blocker is zero spend/revenue from Ads.")
            report_lines.append("")
        
        report_lines.append("  📊 METRIC COLUMNS:")
        if googleads_metrics_info['cost_cols']:
            cost_col = googleads_metrics_info['cost_cols'][0]
            total_cost = pd.to_numeric(googleads_df[cost_col], errors='coerce').sum()
            report_lines.append(f"     ✅ Cost: '{cost_col}'")
            report_lines.append(f"        • Total cost: ${total_cost:,.2f}")
            report_lines.append(f"        • Non-zero rows: {(pd.to_numeric(googleads_df[cost_col], errors='coerce') > 0).sum():,}")
        
        if googleads_metrics_info['revenue_cols']:
            rev_col = googleads_metrics_info['revenue_cols'][0]
            total_rev = pd.to_numeric(googleads_df[rev_col], errors='coerce').sum()
            report_lines.append(f"     ✅ Revenue: '{rev_col}'")
            report_lines.append(f"        • Total revenue: ${total_rev:,.2f}")
            report_lines.append(f"        • Non-zero rows: {(pd.to_numeric(googleads_df[rev_col], errors='coerce') > 0).sum():,}")
        
        if googleads_metrics_info['click_cols']:
            click_col = googleads_metrics_info['click_cols'][0]
            total_clicks = pd.to_numeric(googleads_df[click_col], errors='coerce').sum()
            report_lines.append(f"     ✅ Clicks: '{click_col}'")
            report_lines.append(f"        • Total clicks: {total_clicks:,.0f}")
        report_lines.append("")
    
    # ========================================================================
    # 3. GA4 ANALYSIS
    # ========================================================================
    report_lines.append("="*80)
    report_lines.append("3. GA4 (Google Analytics 4) PRODUCT REVENUE")
    report_lines.append("="*80)
    report_lines.append("")
    
    if ga4_df.empty:
        report_lines.append("  ❌ GA4 DataFrame is EMPTY")
        report_lines.append("")
    else:
        report_lines.append(f"  ✅ GA4 DataFrame: {len(ga4_df):,} rows, {len(ga4_df.columns)} columns")
        report_lines.append("")
        
        # Basic info
        report_lines.append("  📋 BASIC INFORMATION:")
        report_lines.append(f"     • Total rows: {len(ga4_df):,}")
        report_lines.append(f"     • Total columns: {len(ga4_df.columns)}")
        report_lines.append("")
        
        # All columns
        report_lines.append("  📋 ALL COLUMNS:")
        for i, col in enumerate(ga4_df.columns, 1):
            dtype = ga4_df[col].dtype
            non_null = ga4_df[col].notna().sum()
            null_count = ga4_df[col].isna().sum()
            unique_count = ga4_df[col].nunique()
            
            report_lines.append(f"     {i:3d}. '{col}'")
            report_lines.append(f"         • Data type: {dtype}")
            report_lines.append(f"         • Non-null: {non_null:,} ({non_null/len(ga4_df)*100:.1f}%)")
            report_lines.append(f"         • Null: {null_count:,} ({null_count/len(ga4_df)*100:.1f}%)")
            report_lines.append(f"         • Unique values: {unique_count:,}")
            
            # Show sample values
            if dtype == 'object' and non_null > 0:
                sample = ga4_df[col].dropna().head(3).astype(str).tolist()
                report_lines.append(f"         • Sample: {sample}")
            elif pd.api.types.is_numeric_dtype(dtype) and non_null > 0:
                min_val = ga4_df[col].min()
                max_val = ga4_df[col].max()
                mean_val = ga4_df[col].mean()
                report_lines.append(f"         • Range: {min_val:.2f} to {max_val:.2f} (mean: {mean_val:.2f})")
            report_lines.append("")
        
        # Detected key columns
        ga4_product_info = detect_product_columns(ga4_df, "GA4")
        ga4_date_info = detect_date_columns(ga4_df, "GA4")
        ga4_metrics_info = detect_metric_columns(ga4_df, "GA4")
        
        report_lines.append("  🔍 DETECTED KEY COLUMNS:")
        report_lines.append("")
        
        report_lines.append("  📦 PRODUCT COLUMNS:")
        if ga4_product_info['product_name_col']:
            pn_col = ga4_product_info['product_name_col']
            non_empty = ga4_df[pn_col].notna().sum()
            unique_products = ga4_df[pn_col].nunique()
            
            report_lines.append(f"     ✅ Product Name: '{pn_col}'")
            report_lines.append(f"        • Non-empty: {non_empty:,}")
            report_lines.append(f"        • Unique products: {unique_products:,}")
            
            if non_empty > 0:
                sample_products = list(ga4_df[pn_col].dropna().head(5).astype(str))
                report_lines.append(f"        • Sample products: {sample_products}")
        else:
            report_lines.append("     ⚠️  No product name column (date-only data)")
        report_lines.append("")
        
        report_lines.append("  📅 DATE COLUMNS:")
        if ga4_date_info['date_col']:
            date_col = ga4_date_info['date_col']
            report_lines.append(f"     ✅ Date: '{date_col}'")
            report_lines.append(f"        • Non-empty: {ga4_df[date_col].notna().sum():,}")
            report_lines.append(f"        • Unique dates: {ga4_df[date_col].nunique():,}")
            if ga4_df[date_col].notna().sum() > 0:
                date_range = f"{ga4_df[date_col].min()} to {ga4_df[date_col].max()}"
                report_lines.append(f"        • Date range: {date_range}")
        else:
            report_lines.append("     ❌ No date column detected")
        report_lines.append("")
        
        report_lines.append("  📊 METRIC COLUMNS:")
        if ga4_metrics_info['revenue_cols']:
            rev_col = ga4_metrics_info['revenue_cols'][0]
            total_rev = pd.to_numeric(ga4_df[rev_col], errors='coerce').sum()
            report_lines.append(f"     ✅ Revenue: '{rev_col}'")
            report_lines.append(f"        • Total revenue: ${total_rev:,.2f}")
            report_lines.append(f"        • Non-zero rows: {(pd.to_numeric(ga4_df[rev_col], errors='coerce') > 0).sum():,}")
        report_lines.append("")
    
    # ========================================================================
    # SUMMARY
    # ========================================================================
    report_lines.append("="*80)
    report_lines.append("SUMMARY")
    report_lines.append("="*80)
    report_lines.append("")
    
    report_lines.append("  📊 DATA SOURCE STATUS:")
    report_lines.append(f"     • GMC: {'✅ Available' if not gmc_df.empty else '❌ Empty'} ({len(gmc_df):,} rows)")
    report_lines.append(f"     • Google Ads: {'✅ Available' if not googleads_df.empty else '❌ Empty'} ({len(googleads_df):,} rows)")
    report_lines.append(f"     • GA4: {'✅ Available' if not ga4_df.empty else '❌ Empty'} ({len(ga4_df):,} rows)")
    report_lines.append("")
    
    report_lines.append("  🔍 KEY FINDINGS:")
    
    # GMC findings
    if not gmc_df.empty:
        gmc_brand_info = detect_brand_columns(gmc_df, "GMC")
        if gmc_brand_info['brand_col']:
            unique_brands = gmc_df[gmc_brand_info['brand_col']].nunique()
            report_lines.append(f"     • GMC has brand data: ✅ ({unique_brands} unique brands)")
        else:
            report_lines.append("     • GMC has brand data: ❌ (no brand column found)")
    
    # Google Ads findings
    if not googleads_df.empty:
        googleads_product_info = detect_product_columns(googleads_df, "Google Ads")
        if googleads_product_info['product_name_col']:
            pn_col = googleads_product_info['product_name_col']
            pn_check = googleads_df[pn_col].astype(str).str.strip()
            non_empty_str = (pn_check != "").sum()
            if non_empty_str > 0:
                unique_products = googleads_df[pn_col].nunique()
                report_lines.append(f"     • Google Ads has product-level data: ✅ ({unique_products:,} unique products)")
            else:
                report_lines.append("     • Google Ads has product-level data: ❌ (Product Title column is empty)")
        else:
            report_lines.append("     • Google Ads has product-level data: ❌ (no Product Title column)")
    
    # GA4 findings
    if not ga4_df.empty:
        ga4_product_info = detect_product_columns(ga4_df, "GA4")
        if ga4_product_info['product_name_col']:
            report_lines.append("     • GA4 has product-level data: ✅ (itemName dimension available)")
        else:
            report_lines.append("     • GA4 has product-level data: ⚠️  (date-only data, no itemName)")
    
    report_lines.append("")
    
    # DATA SOURCES: Cost and Conversion Value (P1 #8, #10)
    report_lines.append("="*80)
    report_lines.append("DATA SOURCES: COST AND CONVERSION VALUE")
    report_lines.append("="*80)
    report_lines.append("")
    report_lines.append("  • In the raw Google Ads Shopping export, Cost (USD) and Conversion Value (USD) may be $0.")
    report_lines.append("    The joined/cached pipeline uses: Cost (USD) and Conversion Value (USD) from Google Ads;")
    report_lines.append("    GA4 Revenue and GA4 Purchases from GA4. When Ads has $0, joined data may have $0 unless from cache.")
    report_lines.append("  • A unified revenue column is created after joining: it starts with the Google Ads Conversion Value (USD).")
    report_lines.append("    If that value is missing or zero, revenue is estimated by multiplying the product price from GMC (price.value) by")
    report_lines.append("    the number of conversions from Google Ads. For any product/date combination present in the GA4 dataset, this")
    report_lines.append("    unified revenue is overridden by the GA4 revenue. GA4 is not joined directly, so the dataset size remains unchanged.")
    report_lines.append("  • See join logic and Console Log for which columns feed Cost, Conversion Value and Revenue in the joined output.")
    report_lines.append("")
    
    # DATA LIMITATIONS (bullets)
    report_lines.append("="*80)
    report_lines.append("DATA LIMITATIONS")
    report_lines.append("="*80)
    report_lines.append("")
    report_lines.append("  • Google Ads: Product Item ID, Product Title, Cost (USD), and Conversion Value (USD) are often empty or $0")
    report_lines.append("    when the API returns 400 and the SIMPLIFIED query is used, or for limited-fields accounts (GoalieMonkey,")
    report_lines.append("    HockeyMonkey CA/US). Product-level join is then not possible.")
    report_lines.append("  • When Google Ads product-level is empty: the pipeline uses Date+Brand (Option 3) with GMC brand. Cost and")
    report_lines.append("    Conversion Value in joined data come from non–product-level Ads rows when available; otherwise $0 unless")
    report_lines.append("    from cache.")
    report_lines.append("  • Excluded (no brand): row-level rows with missing/empty brand are dropped before aggregation. They can")
    report_lines.append("    represent a large share of cost and conversion value (see Console for counts and %).")
    report_lines.append("  • Unmatched: post-aggregation rows with #N/A (Missing Brand); excluded from the main COS table and written")
    report_lines.append("    to the Unmatched sheet/section.")
    report_lines.append("  • Cached vs fresh: a fresh Google Ads fetch may return $0 and empty product columns. Cached joined/Ads")
    report_lines.append("    data can contain legacy product-level and non-zero Cost/Conversion Value.")
    report_lines.append("  • GMC costOfGoodsSold: often not present. Mathematical COS uses the margin file, a COGS override, or a")
    report_lines.append("    fallback (e.g. 50% COGS).")
    report_lines.append("  • Join cache: the joined_data cache key does not include date range. A new Ads/GA4 fetch with a different")
    report_lines.append("    range can be ignored if an existing joined cache exists.")
    report_lines.append("  • GA4: product-level when itemName (or equivalent) exists in purchase events; otherwise revenue is date-only")
    report_lines.append("    and we rely on Date+Brand aggregation.")
    report_lines.append("")
    
    # NOTE FOR MODELING: date range and seasonality
    date_ranges = []
    if not googleads_df.empty and 'Date' in googleads_df.columns:
        d = pd.to_datetime(googleads_df['Date'], errors='coerce').dropna()
        if len(d) > 0:
            date_ranges.append(("Google Ads", d.min(), d.max()))
    if not ga4_df.empty and 'Date' in ga4_df.columns:
        d = pd.to_datetime(ga4_df['Date'], errors='coerce').dropna()
        if len(d) > 0:
            date_ranges.append(("GA4", d.min(), d.max()))
    report_lines.append("="*80)
    report_lines.append("NOTE FOR MODELING")
    report_lines.append("="*80)
    report_lines.append("")
    if date_ranges:
        report_lines.append("  📅 Date range (for spend–revenue and time-based holdout):")
        for name, t0, t1 in date_ranges:
            report_lines.append(f"     • {name}: {t0} to {t1}")
        report_lines.append("")
    report_lines.append("  📌 When fitting spend–revenue models, consider seasonality: add month, Fourier terms")
    report_lines.append("     (month_sin, month_cos), or use deseasonalized series if prepared. Use time-based")
    report_lines.append("     train/test (e.g. last 20% as holdout) when n≥10 and dates are available.")
    report_lines.append("  📌 Modeling uses the full date range available in the joined data (oldest to newest)")
    report_lines.append("     to maximize data. This can be wider than the config fetch window when using cached data.")
    report_lines.append("")
    report_lines.append("="*80)
    report_lines.append("NO VALID MODEL AND N/A ACTUAL COS")
    report_lines.append("="*80)
    report_lines.append("")
    report_lines.append("  • No valid model: Brands with no selected spend–revenue model use Mathematical COS only.")
    report_lines.append("    They appear in the Excel COS Analysis sheet and in the Statistical Methods report.")
    report_lines.append("  • N/A Actual COS: Zero revenue or missing spend/revenue; Actual_COS cannot be computed.")
    report_lines.append("    They appear in the Excel COS Analysis sheet and in the Console Log; they are excluded")
    report_lines.append("    from the HTML report main table.")
    report_lines.append("")
    report_lines.append("="*80)
    report_lines.append("END OF PRE-JOIN EDA REPORT")
    report_lines.append("="*80)
    
    # Write file
    output_file.write_text("\n".join(report_lines), encoding='utf-8')
    logger.info(f"  ✅ Pre-join EDA report saved: {output_file.name}")
    logger.info(f"      • Includes NOTE FOR MODELING: date ranges, seasonality, time-based holdout")
    
    return output_file

# ============================================================================
# API FUNCTIONS
# ============================================================================

def flatten_dict(d: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
    """Flatten nested dictionary for DataFrame conversion."""
    out: Dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten_dict(v, key))
        elif isinstance(v, list):
            if v and isinstance(v[0], dict):
                out[key] = json.dumps(v)
            else:
                out[key] = ", ".join(str(x) for x in v) if v else ""
        else:
            out[key] = v
    return out


def load_oauth_config() -> Dict[str, str]:
    """
    Load OAuth configuration from credentials.json and google-ads.yaml.
    
    Supports two YAML layouts:
    - Legacy: refresh_token, developer_token, login_customer_id at top level; client_id/secret from credentials.json.
    - Unified: ads.client_id, ads.client_secret, ads.refresh_token, ads.developer_token, ads.login_customer_id.
    """
    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(f"Missing credentials.json at {CREDENTIALS_PATH}")
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Missing google-ads.yaml at {CONFIG_PATH}")
    
    try:
        creds = json.loads(CREDENTIALS_PATH.read_text())
    except Exception as e:
        raise RuntimeError(f"Failed to parse credentials.json: {e}")
    
    try:
        config = yaml.safe_load(CONFIG_PATH.read_text())
    except Exception as e:
        raise RuntimeError(f"Failed to parse google-ads.yaml: {e}")
    
    if not config:
        raise RuntimeError("google-ads.yaml is empty or invalid")
    
    # Check for unified format (ads section) or legacy format
    ads = config.get("ads") or {}
    
    # refresh_token, developer_token, login_customer_id: top-level or ads section
    refresh_token = (config.get("refresh_token") or ads.get("refresh_token") or "").strip()
    developer_token = config.get("developer_token") or ads.get("developer_token")
    login_customer_id = config.get("login_customer_id") or ads.get("login_customer_id")
    
    if not developer_token:
        raise RuntimeError("google-ads.yaml is missing developer_token (top-level or under ads).")
    if not refresh_token or "NEED_TO_RUN" in str(refresh_token).upper():
        raise RuntimeError(
            f"google-ads.yaml is missing a valid refresh_token (top-level or under ads).\n"
            f"Current value: '{refresh_token[:50] if refresh_token else 'MISSING'}...' (truncated)"
        )
    
    # client_id, client_secret: from ads section if present, else credentials.json
    if ads.get("client_id") and ads.get("client_secret"):
        # Unified format: credentials in google-ads.yaml
        client_id = ads["client_id"]
        client_secret = ads["client_secret"]
    else:
        # Legacy format: credentials from credentials.json
        if "installed" not in creds:
            raise RuntimeError("credentials.json missing 'installed' section")
        
        client_id = creds["installed"].get("client_id")
        client_secret = creds["installed"].get("client_secret")
        if not client_id or not client_secret:
            raise RuntimeError("credentials.json missing client_id or client_secret in 'installed' section")

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "developer_token": developer_token,
        "login_customer_id": login_customer_id,
    }


def fetch_access_token(config: Dict[str, str]) -> str:
    """Fetch Google Ads API access token using refresh token."""
    payload = {
        "refresh_token": config["refresh_token"],
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "grant_type": "refresh_token",
    }
    response = requests.post(TOKEN_URL, data=payload, timeout=30)
    response.raise_for_status()
    return response.json()["access_token"]


def get_cache_path(data_type: str, client_label: str, identifier: str = "") -> Path:
    """Get cache file path for a data type."""
    safe_label = client_label.replace(" ", "_").replace("/", "_")
    if identifier:
        filename = f"{safe_label}_{data_type}_{identifier}.pkl"
    else:
        filename = f"{safe_label}_{data_type}.pkl"
    return CACHE_DIR / filename


def get_cache_metadata_path(data_type: str, client_label: str) -> Path:
    """Get cache metadata file path."""
    safe_label = client_label.replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{safe_label}_{data_type}_metadata.json"


def load_cached_data(cache_path: Path) -> Optional[pd.DataFrame]:
    """Load data from cache file."""
    if not cache_path.exists():
        return None
    try:
        with open(cache_path, 'rb') as f:
            return pickle.load(f)
    except Exception as e:
        logger.warning(f"  ⚠️  Error loading cache {cache_path.name}: {e}")
        return None


def save_cached_data(data: pd.DataFrame, cache_path: Path) -> None:
    """Save data to cache file."""
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(cache_path, 'wb') as f:
            pickle.dump(data, f)
    except Exception as e:
        logger.warning(f"  ⚠️  Error saving cache {cache_path.name}: {e}")


def fetch_gmc_products_standalone(
    merchant_id: str,
    use_cache: bool = True,
    client_label: str = "Unknown"
) -> Optional[pd.DataFrame]:
    """
    Fetch GMC products with caching support.
    
    Args:
        merchant_id: GMC merchant ID
        use_cache: Whether to use cached data if available
        client_label: Client name for logging and cache file naming
    
    Returns:
        DataFrame with GMC products or None if error
    """
    if not GMC_AVAILABLE:
        logger.warning("  ⚠️  GMC libraries not available - cannot fetch GMC products")
        return None
    
    if not GMC_CREDENTIALS.exists():
        logger.warning(f"  ⚠️  GMC credentials not found at {GMC_CREDENTIALS}")
        return None
    
    # Check cache
    cache_path = get_cache_path("gmc_products", client_label, str(merchant_id))
    if use_cache:
        cached_data = load_cached_data(cache_path)
        if cached_data is not None:
            logger.info(f"  [GMC] Cache hit — using {len(cached_data):,} products from cache.")
            return cached_data
    
    creds = service_account.Credentials.from_service_account_file(str(GMC_CREDENTIALS), scopes=[GMC_SCOPE])
    logger.info(f"  [GMC] Fetching from Content API (merchant_id={merchant_id})...")
    
    try:
        api = build("content", "v2.1", credentials=creds)
        
        all_products = []
        request = api.products().list(merchantId=merchant_id, maxResults=250)
        page = 0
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
                    page += 1
                    if page == 1 or page % 10 == 0:
                        logger.info(f"  [GMC] Page {page}: {len(products)} products (total so far: {len(all_products):,})")
                    request = api.products().list_next(request, response)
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
                        logger.warning(f"  [GMC] HTTP {status_code} — retry {retry_count}/{max_retries}...")
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"  [GMC] Error: {e}")
                        if retry_count >= max_retries - 1:
                            logger.warning(f"  [GMC] Max retries reached — {len(all_products):,} products so far.")
                        request = None
                        break
        
        if not all_products:
            logger.warning("  [GMC] No products returned from API.")
            return pd.DataFrame()
        
        logger.info("  [GMC] Flattening product records and building DataFrame...")
        flattened = [flatten_dict(product) for product in all_products]
        df = pd.DataFrame(flattened)
        
        logger.info(f"  [GMC] Retrieved {len(df):,} products, {len(df.columns)} columns.")
        
        if use_cache:
            save_cached_data(df, cache_path)
            logger.info("  [GMC] Saved to cache.")
        
        return df

    except Exception as e:
        # Catch any errors that occur during GMC fetching to prevent uncaught
        # exceptions bubbling up.  Log the error and stack trace, then return
        # an empty DataFrame so the pipeline can continue gracefully.
        logger.error(f"  [GMC] Error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return pd.DataFrame()


# ============================================================================
# MULTIVARIATE MODELING FUNCTIONS
# ============================================================================
# These helper functions prepare a product‑level dataset and test several
# multivariate regression models.  They enable the pipeline to fit global
# models using multiple predictors (e.g. cost, clicks, conversions, price,
# categorical brand/category features) rather than simple two‑variable models.

def prepare_product_level_data_for_modeling(joined_df: pd.DataFrame, *, target_preference: Optional[List[str]] = None) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """
    Prepare a product‑level dataset for multivariate modeling.

    This function constructs a design matrix ``X`` and target vector ``y`` from
    the joined, unaggregated DataFrame.  It selects a revenue target
    (preferably ``'Revenue (USD)'`` if present), coerces numeric features,
    one‑hot encodes categorical features (brand and category), and extracts
    simple seasonal features from the ``Date`` column.  Rows with missing or
    non‑positive revenue are excluded, as are any columns with zero variance.

    Args:
        joined_df: The joined DataFrame before aggregation (product‑level).
        target_preference: Optional list of column names to try as the revenue
            target, in order of preference.  If not supplied, the default
            preference is ['Revenue (USD)', 'Conversion Value (USD)'].

    Returns:
        A tuple ``(X, y, feature_names)`` where ``X`` is a 2D numpy array of
        features, ``y`` is a 1D numpy array of the revenue target, and
        ``feature_names`` lists the column names corresponding to each feature.
        If a suitable target or features cannot be constructed, returns
        ``(None, None, [])``.
    """
    if joined_df is None or joined_df.empty:
        return None, None, []

    df = joined_df.copy()

    # Determine target column: prefer unified revenue, then conversion value
    if target_preference is None:
        target_preference = ['Revenue (USD)', 'Conversion Value (USD)']
    target_col = None
    for col in target_preference:
        if col in df.columns:
            target_col = col
            break
    if target_col is None:
        return None, None, []

    # Ensure target is numeric and filter out rows with non‑positive revenue
    df[target_col] = pd.to_numeric(df[target_col], errors='coerce')
    df = df[df[target_col].notna() & (df[target_col] > 0)]
    if df.empty:
        return None, None, []

    # Collect numeric feature columns
    numeric_cols = []
    for col in df.columns:
        if col == target_col:
            continue
        col_l = str(col).lower()
        # Identify likely numeric predictors
        if any(keyword in col_l for keyword in ['cost', 'click', 'impression', 'conversion', 'revenue', 'purchase', 'price']):
            numeric_cols.append(col)
    # Convert numeric columns to numeric dtypes
    X_num = pd.DataFrame()
    for col in numeric_cols:
        try:
            X_num[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
        except Exception:
            continue

    # Identify categorical features (brand and category)
    cat_cols = []
    for col in df.columns:
        col_l = str(col).lower()
        if col_l in ['brand', 'googleproductcategory', 'google product category']:
            cat_cols.append(col)
        elif 'brand' in col_l and col not in cat_cols:
            cat_cols.append(col)
        elif 'category' in col_l and col not in cat_cols:
            cat_cols.append(col)

    # One‑hot encode categorical features
    X_cat = pd.DataFrame(index=df.index)
    for col in cat_cols:
        try:
            dummies = pd.get_dummies(df[col].astype(str).fillna('unknown'), prefix=col, drop_first=True)
            X_cat = pd.concat([X_cat, dummies], axis=1)
        except Exception:
            continue

    # Extract simple seasonal features from Date
    X_date = pd.DataFrame(index=df.index)
    if 'Date' in df.columns:
        dt = pd.to_datetime(df['Date'], errors='coerce')
        X_date['month'] = dt.dt.month.fillna(0).astype(int)
        X_date['dayofweek'] = dt.dt.dayofweek.fillna(0).astype(int)
        # Optionally include year if multiple years are present
        if dt.dt.year.nunique() > 1:
            X_date['year'] = dt.dt.year.fillna(0).astype(int)

    # Combine all features
    X_all = pd.concat([X_num, X_cat, X_date], axis=1)

    # Drop any column with zero variance
    zero_var_cols = [c for c in X_all.columns if X_all[c].nunique() <= 1]
    if zero_var_cols:
        X_all = X_all.drop(columns=zero_var_cols)

    # Final check: at least one feature
    if X_all.empty:
        return None, None, []

    X = X_all.values
    y = df[target_col].values
    feature_names = list(X_all.columns)
    return X, y, feature_names


def test_multivariate_models(X: np.ndarray, y: np.ndarray, *, random_state: int = 42) -> Optional[Dict[str, Any]]:
    """
    Test a suite of multivariate regression models and select the best by R².

    Models evaluated:
      • Linear Regression
      • Ridge Regression (alpha=1.0)
      • Lasso Regression (alpha=0.01)
      • Random Forest Regressor (n_estimators=100)
      • Gradient Boosting Regressor (n_estimators=100)

    The data is split into an 80/20 train/test split.  Each model is trained on
    the training set and evaluated on the test set.  The function returns
    metrics for all tested models and identifies the model with the highest R².

    Args:
        X: 2D numpy array of features
        y: 1D numpy array of target values
        random_state: Random seed for reproducibility

    Returns:
        A dictionary with keys:
            'tested_models': list of dicts containing model_name, r2, mse
            'best_model_name': name of the model with the highest R²
            'best_model_r2': R² of the best model
            'best_model_mse': MSE of the best model
        If scikit‑learn is not available or an error occurs, returns None.
    """
    if not SKLEARN_AVAILABLE:
        logger.warning("  ⚠️  scikit‑learn not available – multivariate modeling skipped")
        return None

    # Ensure arrays are valid
    if X is None or y is None or len(y) == 0 or X.ndim != 2 or len(X) != len(y):
        return None
    # If sample size is too small, skip multivariate modeling
    if len(y) < 30:
        logger.warning("  ⚠️  Too few observations for multivariate models (need ≥30) – skipped")
        return None

    try:
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=random_state)
    except Exception as e:
        logger.warning(f"  ⚠️  Error splitting data for multivariate models: {e}")
        return None

    model_specs = [
        ('LinearRegression', LinearRegression()),
        ('Ridge', Ridge(alpha=1.0)),
        ('Lasso', Lasso(alpha=0.01, max_iter=10000)),
        ('RandomForest', RandomForestRegressor(n_estimators=100, random_state=random_state)),
        ('GradientBoosting', GradientBoostingRegressor(n_estimators=100, random_state=random_state)),
    ]

    tested_models = []
    best_name = None
    best_r2 = -np.inf
    best_mse = np.inf
    for name, model in model_specs:
        try:
            model.fit(X_train, y_train)
            y_pred = model.predict(X_test)
            r2 = r2_score(y_test, y_pred)
            mse = mean_squared_error(y_test, y_pred)
            tested_models.append({'model_name': name, 'r2': r2, 'mse': mse})
            if r2 > best_r2:
                best_r2 = r2
                best_name = name
                best_mse = mse
        except Exception as e:
            logger.debug(f"     • Error training {name}: {e}")
            continue

    if not tested_models:
        return None
    return {
        'tested_models': tested_models,
        'best_model_name': best_name,
        'best_model_r2': best_r2,
        'best_model_mse': best_mse
    }


def fetch_google_ads_shopping_performance_standalone(
    customer_id: str,
    config: Dict[str, str],
    access_token: str,
    start_date: date,
    end_date: date,
    use_cache: bool = True,
    client_label: str = "Unknown"
) -> Tuple[pd.DataFrame, Optional[Dict[str, Any]]]:
    """
    Fetch Google Ads shopping performance data with FULL vs SIMPLIFIED query handling.
    Returns:
        Tuple of (DataFrame, error_diagnostics dict)
    """
    # Check cache
    cache_path = get_cache_path("googleads", client_label, f"{customer_id}_{start_date}_{end_date}")
    if use_cache:
        cached_data = load_cached_data(cache_path)
        if cached_data is not None:
            logger.info(f"  ✅ Loaded {len(cached_data):,} Google Ads rows from cache")
            date_cols = [col for col in cached_data.columns if col.lower() == 'date']
            if date_cols:
                logger.info(f"  ✅ Date column confirmed in cached data: {cached_data[date_cols[0]].notna().sum():,} non-null values")
            
            # Log data quality from cache
            if 'Cost (USD)' in cached_data.columns:
                cost_total = pd.to_numeric(cached_data['Cost (USD)'], errors='coerce').fillna(0).sum()
                logger.info(f"  📊 Cached Google Ads Data Quality:")
                logger.info(f"     • Cost (USD) total: ${cost_total:,.2f}")
                if cost_total == 0:
                    logger.warning(f"     ⚠️  Cached Cost (USD) is ZERO")
            
            if 'Conversion Value (USD)' in cached_data.columns:
                conv_value_total = pd.to_numeric(cached_data['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
                logger.info(f"     • Conversion Value (USD) total: ${conv_value_total:,.2f}")
                if conv_value_total == 0:
                    logger.warning(f"     ⚠️  Cached Conversion Value (USD) is ZERO - GA4 Revenue fallback will be used")
            
            return cached_data, None

    if not use_cache:
        logger.info(f"  🔄 FRESH FETCH MODE: Fetching Google Ads data fresh from API (cache bypassed)")
    logger.info(f"  📡 Fetching Google Ads data (Customer ID: {customer_id})...")
    logger.info(f"     Date range: {start_date} to {end_date}")

    customer_id_clean = customer_id.replace("-", "")
    # Determine whether to start with a FULL or SIMPLIFIED query.  In the original pipeline,
    # accounts in the LIMITED_FIELDS_CUSTOMERS list require the simplified query, whereas
    # all others attempt a full query first.  The query may later be switched to simplified
    # if a full query results in a 400 error.
    is_limited_account = customer_id_clean in LIMITED_FIELDS_CUSTOMERS
    # -------------------------------------------------------------------------
    # NOTE: Always start with the simplified GAQL query.  This mirrors the
    # behaviour of the standalone EDA script by avoiding the full query and any
    # initial probes.  Using the simplified query consistently ensures we
    # request the same set of fields (product_item_id, product_title, clicks,
    # impressions, cost_micros, conversions, conversion_value, ctr, average_cpc)
    # regardless of whether the account is flagged as limited fields.  The
    # diagnostic fields below still record the limited account status, but
    # query_type is forced to SIMPLIFIED for clarity.
    use_full_query = False
    logger.info(
        "  [Ads] use_cache=%s | is_limited_fields=%s | initial query_type=%s",
        use_cache,
        is_limited_account,
        "FULL" if use_full_query else "SIMPLIFIED",
    )

    error_diagnostics = {
        "customer_id_original": customer_id,
        "customer_id_cleaned": customer_id_clean,
        "use_full_query": use_full_query,
        "is_limited_fields_account": is_limited_account,
        # Always record SIMPLIFIED as the initial query type since we never
        # attempt a full query in this mode.
        "query_type": "SIMPLIFIED",
        "fetch_start": str(start_date),
        "fetch_end": str(end_date),
        "limited_fields_list": list(LIMITED_FIELDS_CUSTOMERS),
        "query_switched": False,
        "switch_reason": None,
    }

    # Cap date range and paginate into chunks to avoid MemoryError on large accounts (e.g. HockeyMonkey CA/US)
    fetch_start = start_date
    fetch_end = end_date
    if (fetch_end - fetch_start).days > GOOGLE_ADS_MAX_DAYS:
        fetch_start = fetch_end - timedelta(days=GOOGLE_ADS_MAX_DAYS)
        logger.warning(f"  ⚠️  Capping Google Ads date range to 3 years to reduce memory (requested start {start_date})")

    def _build_query(c_start: date, c_end: date, simplified: bool) -> str:
        if simplified:
            return f"""
                SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.campaign_budget,
                segments.date, segments.device, segments.product_item_id, segments.product_title,
                metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.ctr, metrics.average_cpc
                FROM shopping_performance_view
                WHERE segments.date BETWEEN '{c_start.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                ORDER BY segments.date, campaign.name
            """
        return f"""
            SELECT campaign.name, campaign.status, campaign.advertising_channel_type, campaign.bidding_strategy_type, campaign.campaign_budget,
            segments.date, segments.device, segments.network_type, segments.product_item_id, segments.product_title,
            metrics.clicks, metrics.impressions, metrics.cost_micros, metrics.conversions, metrics.conversions_value, metrics.ctr, metrics.average_cpc,
            metrics.search_impression_share, metrics.search_rank_lost_impression_share, metrics.search_budget_lost_impression_share
            FROM shopping_performance_view
            WHERE segments.date BETWEEN '{c_start.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
            ORDER BY segments.date, campaign.name
        """

    customer_path = customer_id.replace("-", "")
    url = f"{GOOGLE_ADS_BASE}/customers/{customer_path}/googleAds:searchStream"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "developer-token": config["developer_token"],
        "Content-Type": "application/json",
    }
    if config.get("login_customer_id"):
        headers["login-customer-id"] = str(config.get("login_customer_id", "") or "").replace("-", "")

    rows = []
    query_switched = False
    # Always use the simplified query.  We override the dynamic determination so
    # that the pipeline consistently requests the same fields regardless of
    # account status.  See the comment above where use_full_query is forced to
    # False for rationale.
    use_simplified = True

    # In this simplified mode we do not attempt any probe with a full query.  The
    # 400-error fallback below remains in place, but since use_full_query is
    # always False the fallback to simplified will never be triggered.  The
    # fallback logic for campaign/customer level remains unchanged.

    try:
        d = fetch_start
        while d < fetch_end:
            c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
            q = _build_query(d, c_end, use_simplified)
            payload = {"query": q}
            response = requests.post(url, json=payload, headers=headers, timeout=180)

            if response.status_code == 400 and use_full_query and not use_simplified:
                # If a full query results in a 400 Bad Request, automatically
                # switch to the simplified query for the remaining chunks.
                logger.warning(
                    "  ⚠️  400 Bad Request - switching to SIMPLIFIED query for remaining chunks"
                )
                use_simplified = True
                query_switched = True
                error_diagnostics["query_switched"] = True
                error_diagnostics[
                    "switch_reason"
                ] = "400 Bad Request - automatic fallback to simplified query"
                error_diagnostics["query_type"] = "SIMPLIFIED (fallback after 400 error)"
                q = _build_query(d, c_end, True)
                payload = {"query": q}
                response = requests.post(
                    url, json=payload, headers=headers, timeout=180
                )

            response.raise_for_status()
            data = response.json()

            for batch in (data if isinstance(data, list) else [data]):
                results = batch.get("results", []) if isinstance(batch, dict) else []
                for x in results:
                    row = {}
                    camp = x.get("campaign", {})
                    row["Campaign Name"] = camp.get("name", "")
                    row["Campaign Status"] = camp.get("status", "")
                    row["Campaign Type"] = camp.get("advertising_channel_type", "")
                    row["Bidding Strategy"] = camp.get("bidding_strategy_type", "")

                    seg = x.get("segments", {})
                    row["Date"] = seg.get("date", "")
                    row["Device"] = seg.get("device", "")
                    if use_full_query and not query_switched:
                        row["Network Type"] = seg.get("network_type", "")

                    row["Product Item ID"] = seg.get("product_item_id", "")
                    row["Product Title"] = seg.get("product_title", "")

                    m = x.get("metrics", {})
                    row["Clicks"] = m.get("clicks", 0) or 0
                    row["Impressions"] = m.get("impressions", 0) or 0
                    cost_micros = m.get("cost_micros", 0) or 0
                    row["Cost (USD)"] = cost_micros / 1_000_000 if cost_micros else 0
                    row["Conversions"] = m.get("conversions", 0) or 0
                    cv = m.get("conversions_value", 0) or 0
                    row["Conversion Value (USD)"] = float(cv) if cv else 0
                    row["CTR (%)"] = (m.get("ctr", 0) or 0) * 100
                    acpc = m.get("average_cpc", {})
                    micros = acpc.get("micros", 0) if isinstance(acpc, dict) else 0
                    row["Avg CPC (USD)"] = micros / 1_000_000 if micros else 0

                    if use_full_query and not query_switched:
                        row["Search Impression Share"] = m.get("search_impression_share")
                        row["Search Rank Lost Impression Share"] = m.get("search_rank_lost_impression_share")
                        row["Search Budget Lost Impression Share"] = m.get("search_budget_lost_impression_share")

                    rows.append(row)

            d = c_end

        df = pd.DataFrame(rows)
        logger.info("  [Ads] shopping_performance_view: retrieved %d rows.", len(rows))
        if not df.empty and "Cost (USD)" in df.columns:
            _ct = float(pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0).sum())
            _cv = float(pd.to_numeric(df.get("Conversion Value (USD)", pd.Series(dtype=float)), errors="coerce").fillna(0).sum())
            _pt = (df.get("Product Title", pd.Series(dtype=object)).astype(str).str.strip() != "").any()
            logger.info("  [Ads] shopping_performance_view: Cost total=$%.2f, Conv total=$%.2f, Product Title present=%s", _ct, _cv, _pt)

        # If rows were returned, return the shopping data without attempting campaign/customer fallbacks.
        if not df.empty:
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
            if "Product Title" in df.columns:
                df["Product Name"] = df["Product Title"]
            error_diagnostics["success"] = True
            error_diagnostics["rows_retrieved"] = len(df)
            if use_cache:
                save_cached_data(df, cache_path)
                logger.info(f"  💾 Cached Google Ads data to {cache_path.name}")
            return df, error_diagnostics
        # If df is empty at this point, allow the fallback logic below to build a dataset
        # from campaign or customer-level reports.  Do not return early here.

        # When Shopping returns 0 rows for LIMITED_FIELDS/SIMPLIFIED, build from campaign or customer
        if df.empty and (customer_id_clean in LIMITED_FIELDS_CUSTOMERS or use_simplified or query_switched):
            logger.info("  [Ads] Shopping returned 0 rows; building from campaign/customer fallbacks.")
            try:
                camp_rows = []
                logger.info("  [Ads] Empty-df build: trying campaign (SHOPPING/PMax)...")
                d = fetch_start
                while d < fetch_end:
                    c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                    q_camp = f"""
                        SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                        FROM campaign
                        WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                          AND campaign.advertising_channel_type IN ('SHOPPING', 'PERFORMANCE_MAX')
                        ORDER BY segments.date
                    """
                    resp = requests.post(url, json={"query": q_camp}, headers=headers, timeout=180)
                    resp.raise_for_status()
                    data = resp.json()
                    for batch in (data if isinstance(data, list) else [data]):
                        for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                            seg = x.get("segments", {})
                            m = x.get("metrics", {})
                            cost_m = m.get("cost_micros") or 0
                            cv = m.get("conversions_value") or 0
                            camp_rows.append({
                                "Date": seg.get("date"),
                                "Cost (USD)": cost_m / 1_000_000 if cost_m else 0,
                                "Conversion Value (USD)": float(cv) if cv else 0,
                            })
                    d = c_end
                if camp_rows:
                    camp_df = pd.DataFrame(camp_rows)
                    camp_df["Date"] = pd.to_datetime(camp_df["Date"], errors="coerce")
                    by_date = camp_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                    tot_c = by_date["Cost (USD)"].sum()
                    logger.info("  [Ads] Empty-df build: campaign (SHOPPING/PMax) → rows=%d, tot_c=$%.2f", len(camp_rows), tot_c)
                    if tot_c > 0:
                        built_rows = [
                            {"Campaign Name": "", "Campaign Status": "", "Campaign Type": "SHOPPING", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (campaign-level)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0}
                            for _, r in by_date.iterrows()
                        ]
                        df = pd.DataFrame(built_rows)
                        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                        df["Product Name"] = df["Product Title"]
                        logger.info("  ✅ Shopping returned 0 rows — built Ads df from campaign-level (SHOPPING/PMax) fallback.")
                        error_diagnostics["built_from_campaign_fallback"] = True
                # If filtered campaign gave no/zero cost, retry campaign WITHOUT advertising_channel_type filter
                if df.empty:
                    logger.info("  [Ads] Empty-df build: trying campaign (all types)...")
                    try:
                        camp_rows_u = []
                        d = fetch_start
                        while d < fetch_end:
                            c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                            q_camp_u = f"""
                                SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                                FROM campaign
                                WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                                ORDER BY segments.date
                            """
                            resp = requests.post(url, json={"query": q_camp_u}, headers=headers, timeout=180)
                            resp.raise_for_status()
                            data = resp.json()
                            for batch in (data if isinstance(data, list) else [data]):
                                for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                    seg = x.get("segments", {})
                                    m = x.get("metrics", {})
                                    cost_m = m.get("cost_micros") or 0
                                    cv = m.get("conversions_value") or 0
                                    camp_rows_u.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
                            d = c_end
                        if camp_rows_u:
                            camp_df_u = pd.DataFrame(camp_rows_u)
                            camp_df_u["Date"] = pd.to_datetime(camp_df_u["Date"], errors="coerce")
                            by_date_u = camp_df_u.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                            tot_c_u = by_date_u["Cost (USD)"].sum()
                            logger.info("  [Ads] Empty-df build: campaign (all types) → rows=%d, tot_c=$%.2f", len(camp_rows_u), tot_c_u)
                            if tot_c_u > 0:
                                built_rows = [{"Campaign Name": "", "Campaign Status": "", "Campaign Type": "", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (campaign-level, all types)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0} for _, r in by_date_u.iterrows()]
                                df = pd.DataFrame(built_rows)
                                df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                                df["Product Name"] = df["Product Title"]
                                logger.info("  ✅ Shopping returned 0 rows — built Ads df from campaign-level (all types) fallback.")
                                error_diagnostics["built_from_campaign_fallback"] = True
                                error_diagnostics["built_from_campaign_unfiltered"] = True
                    except Exception:
                        pass  # continue to customer
                if df.empty:
                    logger.info("  [Ads] Empty-df build: trying customer...")
                    cust_rows = []
                    d = fetch_start
                    while d < fetch_end:
                        c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                        q_cust = f"""
                            SELECT segments.date, metrics.cost_micros, metrics.conversions_value
                            FROM customer
                            WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                        """
                        resp = requests.post(url, json={"query": q_cust}, headers=headers, timeout=180)
                        resp.raise_for_status()
                        data = resp.json()
                        for batch in (data if isinstance(data, list) else [data]):
                            for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                seg = x.get("segments", {})
                                m = x.get("metrics", {})
                                cost_m = m.get("cost_micros") or 0
                                cv = m.get("conversions_value") or 0
                                cust_rows.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
                        d = c_end
                    if cust_rows:
                        cust_df = pd.DataFrame(cust_rows)
                        cust_df["Date"] = pd.to_datetime(cust_df["Date"], errors="coerce")
                        by_date_c = cust_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                        tot_c = by_date_c["Cost (USD)"].sum()
                        logger.info("  [Ads] Empty-df build: customer → rows=%d, tot_c=$%.2f", len(cust_rows), tot_c)
                        if tot_c > 0:
                            built_rows = [
                                {"Campaign Name": "", "Campaign Status": "", "Campaign Type": "", "Bidding Strategy": "", "Date": r["Date"], "Device": "", "Product Item ID": "", "Product Title": "All (customer-level)", "Clicks": 0, "Impressions": 0, "Cost (USD)": r["Cost (USD)"], "Conversions": 0, "Conversion Value (USD)": r["Conversion Value (USD)"], "CTR (%)": 0, "Avg CPC (USD)": 0}
                                for _, r in by_date_c.iterrows()
                            ]
                            df = pd.DataFrame(built_rows)
                            df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
                            df["Product Name"] = df["Product Title"]
                            logger.info("  ✅ Shopping returned 0 rows — built Ads df from customer-level fallback.")
                            error_diagnostics["built_from_customer_fallback"] = True
            except Exception as e:
                logger.warning("  ⚠️  Building from campaign/customer when Shopping was empty failed: %s", e)

        if not df.empty:
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], errors='coerce')
            if "Product Title" in df.columns:
                df["Product Name"] = df["Product Title"]

            # Fallback: when Shopping report has all-zero Cost (and Conv), try campaign-level report
            # (LIMITED_FIELDS / SIMPLIFIED often get 0 from shopping_performance_view; campaign can have cost)
            cost_any = (pd.to_numeric(df.get("Cost (USD)", 0), errors="coerce").fillna(0) > 0).any()
            if not cost_any and (customer_id_clean in LIMITED_FIELDS_CUSTOMERS or use_simplified or query_switched):
                logger.info("  🔄 Shopping Cost/Conversion Value all zero — trying campaign-level (SHOPPING/PMax) fallback...")
                camp_rows = []
                try:
                    d = fetch_start
                    while d < fetch_end:
                        c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                        q_camp = f"""
                            SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                            FROM campaign
                            WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                              AND campaign.advertising_channel_type IN ('SHOPPING', 'PERFORMANCE_MAX')
                            ORDER BY segments.date
                        """
                        resp = requests.post(url, json={"query": q_camp}, headers=headers, timeout=180)
                        resp.raise_for_status()
                        data = resp.json()
                        for batch in (data if isinstance(data, list) else [data]):
                            for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                seg = x.get("segments", {})
                                m = x.get("metrics", {})
                                cost_m = m.get("cost_micros") or 0
                                cv = m.get("conversions_value") or 0
                                camp_rows.append({
                                    "Date": seg.get("date"),
                                    "Cost (USD)": cost_m / 1_000_000 if cost_m else 0,
                                    "Conversion Value (USD)": float(cv) if cv else 0,
                                })
                        d = c_end
                    if camp_rows:
                        camp_df = pd.DataFrame(camp_rows)
                        camp_df["Date"] = pd.to_datetime(camp_df["Date"], errors="coerce")
                        by_date = camp_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                        tot_c = by_date["Cost (USD)"].sum()
                        logger.info("  [Ads] Fallback: campaign (SHOPPING/PMax) → rows=%d, tot_c=$%.2f", len(camp_rows), tot_c)
                        if tot_c > 0:
                            by_date = by_date.rename(columns={"Cost (USD)": "_Cost_c", "Conversion Value (USD)": "_Conv_c"})
                            df["_n"] = df.groupby("Date")["Date"].transform("count").clip(lower=1)
                            df = df.merge(by_date, on="Date", how="left")
                            df["Cost (USD)"] = np.where(
                                pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0) <= 0,
                                df["_Cost_c"].fillna(0) / df["_n"],
                                df["Cost (USD)"],
                            )
                            df["Conversion Value (USD)"] = np.where(
                                pd.to_numeric(df["Conversion Value (USD)"], errors="coerce").fillna(0) <= 0,
                                df["_Conv_c"].fillna(0) / df["_n"],
                                df["Conversion Value (USD)"],
                            )
                            df = df.drop(columns=["_n", "_Cost_c", "_Conv_c"], errors="ignore")
                            logger.info(f"  ✅ Campaign-level (SHOPPING/PMax) fallback: backfilled Cost (total ${tot_c:,.2f}) and Conversion Value.")
                            error_diagnostics["campaign_fallback_applied"] = True
                            error_diagnostics["campaign_fallback_cost_total"] = float(tot_c)
                        else:
                            logger.warning("  ⚠️  Campaign-level (SHOPPING/PMax) report also had zero Cost — no backfill.")
                    else:
                        logger.warning("  ⚠️  Campaign-level (SHOPPING/PMax) query returned no rows — no backfill.")
                except Exception as e:
                    logger.warning(f"  ⚠️  Campaign-level (SHOPPING/PMax) fallback failed: {e} — leaving Cost/Conversion Value as-is.")

                # If filtered campaign gave no/zero cost, retry campaign WITHOUT advertising_channel_type filter
                cost_any_now = (pd.to_numeric(df.get("Cost (USD)", 0), errors="coerce").fillna(0) > 0).any()
                if not cost_any_now:
                    logger.info("  🔄 Trying campaign-level fallback (all campaign types)...")
                    camp_rows_u = []
                    try:
                        d = fetch_start
                        while d < fetch_end:
                            c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                            q_camp_u = f"""
                                SELECT campaign.name, segments.date, metrics.cost_micros, metrics.conversions_value
                                FROM campaign
                                WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                                ORDER BY segments.date
                            """
                            resp = requests.post(url, json={"query": q_camp_u}, headers=headers, timeout=180)
                            resp.raise_for_status()
                            data = resp.json()
                            for batch in (data if isinstance(data, list) else [data]):
                                for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                    seg = x.get("segments", {})
                                    m = x.get("metrics", {})
                                    cost_m = m.get("cost_micros") or 0
                                    cv = m.get("conversions_value") or 0
                                    camp_rows_u.append({"Date": seg.get("date"), "Cost (USD)": cost_m / 1_000_000 if cost_m else 0, "Conversion Value (USD)": float(cv) if cv else 0})
                            d = c_end
                        if camp_rows_u:
                            camp_df_u = pd.DataFrame(camp_rows_u)
                            camp_df_u["Date"] = pd.to_datetime(camp_df_u["Date"], errors="coerce")
                            by_date_u = camp_df_u.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                            tot_c_u = by_date_u["Cost (USD)"].sum()
                            logger.info("  [Ads] Fallback: campaign (all types) → rows=%d, tot_c=$%.2f", len(camp_rows_u), tot_c_u)
                            if tot_c_u > 0:
                                by_date_u = by_date_u.rename(columns={"Cost (USD)": "_Cost_c", "Conversion Value (USD)": "_Conv_c"})
                                df["_n"] = df.groupby("Date")["Date"].transform("count").clip(lower=1)
                                df = df.merge(by_date_u, on="Date", how="left")
                                df["Cost (USD)"] = np.where(pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0) <= 0, df["_Cost_c"].fillna(0) / df["_n"], df["Cost (USD)"])
                                df["Conversion Value (USD)"] = np.where(pd.to_numeric(df["Conversion Value (USD)"], errors="coerce").fillna(0) <= 0, df["_Conv_c"].fillna(0) / df["_n"], df["Conversion Value (USD)"])
                                df = df.drop(columns=["_n", "_Cost_c", "_Conv_c"], errors="ignore")
                                logger.info(f"  ✅ Campaign-level (all types) fallback: backfilled Cost (total ${tot_c_u:,.2f}) and Conversion Value.")
                                error_diagnostics["campaign_fallback_applied"] = True
                                error_diagnostics["campaign_fallback_cost_total"] = float(tot_c_u)
                                error_diagnostics["campaign_fallback_unfiltered"] = True
                    except Exception as e:
                        logger.warning(f"  ⚠️  Campaign-level (all types) fallback failed: {e}")

                # If still no cost, try customer-level (all channels) as last resort
                cost_any_now = (pd.to_numeric(df.get("Cost (USD)", 0), errors="coerce").fillna(0) > 0).any()
                if not cost_any_now:
                    logger.info("  🔄 Trying customer-level fallback...")
                    cust_rows = []
                    try:
                        d = fetch_start
                        while d < fetch_end:
                            c_end = min(d + timedelta(days=GOOGLE_ADS_CHUNK_DAYS), fetch_end)
                            q_cust = f"""
                                SELECT segments.date, metrics.cost_micros, metrics.conversions_value
                                FROM customer
                                WHERE segments.date BETWEEN '{d.strftime("%Y-%m-%d")}' AND '{c_end.strftime("%Y-%m-%d")}'
                            """
                            resp = requests.post(url, json={"query": q_cust}, headers=headers, timeout=180)
                            resp.raise_for_status()
                            data = resp.json()
                            for batch in (data if isinstance(data, list) else [data]):
                                for x in (batch.get("results", []) if isinstance(batch, dict) else []):
                                    seg = x.get("segments", {})
                                    m = x.get("metrics", {})
                                    cost_m = m.get("cost_micros") or 0
                                    cv = m.get("conversions_value") or 0
                                    cust_rows.append({
                                        "Date": seg.get("date"),
                                        "Cost (USD)": cost_m / 1_000_000 if cost_m else 0,
                                        "Conversion Value (USD)": float(cv) if cv else 0,
                                    })
                            d = c_end
                        if cust_rows:
                            cust_df = pd.DataFrame(cust_rows)
                            cust_df["Date"] = pd.to_datetime(cust_df["Date"], errors="coerce")
                            by_date_c = cust_df.groupby("Date", as_index=False).agg({"Cost (USD)": "sum", "Conversion Value (USD)": "sum"})
                            tot_c = by_date_c["Cost (USD)"].sum()
                            logger.info("  [Ads] Fallback: customer → rows=%d, tot_c=$%.2f", len(cust_rows), tot_c)
                            if tot_c > 0:
                                by_date_c = by_date_c.rename(columns={"Cost (USD)": "_Cost_c", "Conversion Value (USD)": "_Conv_c"})
                                df["_n"] = df.groupby("Date")["Date"].transform("count").clip(lower=1)
                                df = df.merge(by_date_c, on="Date", how="left")
                                df["Cost (USD)"] = np.where(
                                    pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0) <= 0,
                                    df["_Cost_c"].fillna(0) / df["_n"],
                                    df["Cost (USD)"],
                                )
                                df["Conversion Value (USD)"] = np.where(
                                    pd.to_numeric(df["Conversion Value (USD)"], errors="coerce").fillna(0) <= 0,
                                    df["_Conv_c"].fillna(0) / df["_n"],
                                    df["Conversion Value (USD)"],
                                )
                                df = df.drop(columns=["_n", "_Cost_c", "_Conv_c"], errors="ignore")
                                logger.info(f"  ✅ Customer-level fallback: backfilled Cost (total ${tot_c:,.2f}) and Conversion Value.")
                                error_diagnostics["customer_fallback_applied"] = True
                                error_diagnostics["customer_fallback_cost_total"] = float(tot_c)
                            else:
                                logger.warning("  ⚠️  Customer-level report also had zero Cost — no backfill.")
                        else:
                            logger.warning("  ⚠️  Customer-level query returned no rows — no backfill.")
                    except Exception as e:
                        logger.warning(f"  ⚠️  Customer-level fallback failed: {e} — leaving Cost/Conversion Value as-is.")

        if not df.empty and "Cost (USD)" in df.columns:
            _dc = float(pd.to_numeric(df["Cost (USD)"], errors="coerce").fillna(0).sum())
            _dv = float(pd.to_numeric(df.get("Conversion Value (USD)", pd.Series(dtype=float)), errors="coerce").fillna(0).sum())
            logger.info("  [Ads] Done: rows=%d, Cost total=$%.2f, Conv total=$%.2f", len(df), _dc, _dv)
        else:
            logger.info("  [Ads] Done: rows=%d (no Cost/Conv or empty).", len(df) if not df.empty else 0)

        error_diagnostics['success'] = True
        error_diagnostics['rows_retrieved'] = len(df)

        if use_cache and not df.empty:
            save_cached_data(df, cache_path)
            logger.info(f"  💾 Cached Google Ads data to {cache_path.name}")

        return df, error_diagnostics

    except requests.exceptions.HTTPError as e:
        error_msg = str(e)
        status_code = e.response.status_code if e.response else None
        logger.error(f"  ❌ HTTP Error {status_code}: {error_msg}")
        error_diagnostics['success'] = False
        error_diagnostics['error'] = error_msg
        error_diagnostics['status_code'] = status_code
        if e.response:
            try:
                error_diagnostics['error_details'] = e.response.json()
            except Exception:
                error_diagnostics['error_details'] = e.response.text
        return pd.DataFrame(), error_diagnostics

    except Exception as e:
        logger.error(f"  ❌ Error fetching Google Ads data: {e}")
        import traceback
        logger.error(traceback.format_exc())
        error_diagnostics['success'] = False
        error_diagnostics['error'] = str(e)
        return pd.DataFrame(), error_diagnostics


def ga4_authenticate_standalone() -> Optional[BetaAnalyticsDataClient]:
    """Authenticate GA4 and return client."""
    if not GA4_AVAILABLE:
        logger.warning("  ⚠️  GA4 libraries not available")
        return None
    
    if not CONFIG_PATH.exists():
        logger.warning(f"  ⚠️  Config file not found: {CONFIG_PATH}")
        return None
    
    try:
        config = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8'))
        ga4_config = config.get("ga4", {})
        
        if not ga4_config.get("refresh_token"):
            logger.warning("  ⚠️  GA4 config missing refresh_token")
            return None
        
        logger.info("  [GA4] Authenticating (ga4 section in config)...")
        creds = Credentials(
            token=None,
            refresh_token=ga4_config.get("refresh_token"),
            token_uri=TOKEN_URL,
            client_id=ga4_config.get("client_id"),
            client_secret=ga4_config.get("client_secret"),
            scopes=["https://www.googleapis.com/auth/analytics.readonly"]
        )
        logger.info("  [GA4] Auth OK.")
        return BetaAnalyticsDataClient(credentials=creds)
    except Exception as e:
        logger.error(f"  ❌ Error creating GA4 client: {e}")
        return None


def fetch_ga4_product_data_standalone(
    ga4_id: str,
    client: BetaAnalyticsDataClient,
    start_date: date,
    end_date: date,
    use_cache: bool = True,
    client_label: str = "Unknown"
) -> Optional[pd.DataFrame]:
    """
    Fetch GA4 product data (itemName) with fallback to date-only if product-level unavailable.
    
    Returns:
        DataFrame with GA4 data or None if error
    """
    if not GA4_AVAILABLE:
        logger.warning("  ⚠️  GA4 libraries not available - cannot fetch GA4 data")
        return None
    
    # Check cache
    cache_path = get_cache_path("ga4_product", client_label, f"{ga4_id}_{start_date}_{end_date}")
    logger.info("  [GA4] Checking cache...")
    if use_cache:
        cached_data = load_cached_data(cache_path)
        if cached_data is not None:
            logger.info(f"  [GA4] Cache hit — using {len(cached_data):,} rows from cache.")
            
            # Log data quality from cache
            if 'GA4 Revenue' in cached_data.columns:
                ga4_revenue_total = pd.to_numeric(cached_data['GA4 Revenue'], errors='coerce').fillna(0).sum()
                logger.info(f"  📊 Cached GA4 Data Quality:")
                logger.info(f"     • GA4 Revenue total: ${ga4_revenue_total:,.2f}")
                if ga4_revenue_total > 0:
                    logger.info(f"     ✅ GA4 Revenue available for fallback if needed")
            
            return cached_data
    
    if not use_cache:
        logger.info(f"  🔄 FRESH FETCH MODE: Fetching GA4 data fresh from API (cache bypassed)")
    logger.info(f"  [GA4] Cache miss — running report (property={ga4_id}, {start_date} to {end_date})...")
    
    try:
        from google.api_core import exceptions as api_exceptions
        
        logger.info("  [GA4] Requesting product-level report (dimensions: date, itemName)...")
        # Try product-level first (itemName)
        request = RunReportRequest(
            property=f"properties/{ga4_id}",
            dimensions=[
                Dimension(name="date"),
                Dimension(name="itemName"),
            ],
            metrics=[
                Metric(name="itemRevenue"),
                Metric(name="itemsPurchased"),
            ],
            date_ranges=[DateRange(
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d")
            )],
            limit=100000
        )
        
        response = client.run_report(request)
        
        rows = []
        for row in response.rows:
            rows.append({
                "Date": row.dimension_values[0].value,
                "Product Name": row.dimension_values[1].value,
                "GA4 Revenue": float(row.metric_values[0].value),
                "GA4 Purchases": float(row.metric_values[1].value),
            })
        
        df = pd.DataFrame(rows)
        
        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"], errors='coerce')
            df["Product Name"] = df["Product Name"].replace(["(not set)", "", None], "Uncategorized")
            df["Product Name"] = df["Product Name"].fillna("Uncategorized")
            # Check if product-level data exists
            has_product_data = (df["Product Name"] != "Uncategorized").any()
            if not has_product_data:
                # When itemName is missing for all rows, fall back to date-only GA4 data
                logger.info("  [GA4] Product-level report returned only 'Uncategorized' items; falling back to date-only report.")
                try:
                    logger.info("  [GA4] Requesting date-only report (dimensions: date)...")
                    fallback_request = RunReportRequest(
                        property=f"properties/{ga4_id}",
                        dimensions=[Dimension(name="date")],
                        metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
                        date_ranges=[DateRange(start_date=start_date.strftime("%Y-%m-%d"), end_date=end_date.strftime("%Y-%m-%d"))],
                        limit=100000
                    )
                    fallback_response = client.run_report(fallback_request)
                    rows_fallback = []
                    for row_fb in fallback_response.rows:
                        rows_fallback.append({
                            "Date": row_fb.dimension_values[0].value,
                            "GA4 Revenue": float(row_fb.metric_values[0].value),
                            "GA4 Purchases": float(row_fb.metric_values[1].value),
                        })
                    df_fb = pd.DataFrame(rows_fallback)
                    if not df_fb.empty:
                        df_fb["Date"] = pd.to_datetime(df_fb["Date"], errors='coerce')
                        if use_cache:
                            save_cached_data(df_fb, cache_path)
                            logger.info("  [GA4] Date-only fallback saved to cache.")
                        logger.info(f"  [GA4] Date-only fallback retrieved {len(df_fb):,} rows.")
                    return df_fb
                except Exception as e_fb:
                    logger.warning(f"  [GA4] Date-only fallback failed: {e_fb}")
                    # Fall through and return the empty/Uncategorized product-level df
            else:
                logger.info("  [GA4] Product-level report: itemName populated.")
        
        logger.info(f"  [GA4] Retrieved {len(df):,} rows.")
        if use_cache and not df.empty:
            save_cached_data(df, cache_path)
            logger.info("  [GA4] Saved to cache.")
        
        return df
        
    except api_exceptions.PermissionDenied as e:
        logger.warning(f"  ⚠️  Permission denied for GA4 property {ga4_id}: {e}")
        return pd.DataFrame()
    except Exception as e:
        # Attempt a date-only fallback when the product-level report fails.  This matches the
        # original behaviour of the pipeline, which will try to retrieve total GA4 revenue and purchases
        # by date when itemName data is unavailable.
        logger.warning(f"  [GA4] Product-level report failed: {e}")
        try:
            logger.info("  [GA4] Falling back to date-only report (dimensions: date)...")
            fallback_request = RunReportRequest(
                property=f"properties/{ga4_id}",
                dimensions=[Dimension(name="date")],
                metrics=[Metric(name="itemRevenue"), Metric(name="itemsPurchased")],
                date_ranges=[DateRange(
                    start_date=start_date.strftime("%Y-%m-%d"),
                    end_date=end_date.strftime("%Y-%m-%d")
                )],
                limit=100000
            )
            fallback_response = client.run_report(fallback_request)
            rows_fb = []
            for row_fb in fallback_response.rows:
                rows_fb.append({
                    "Date": row_fb.dimension_values[0].value,
                    "GA4 Revenue": float(row_fb.metric_values[0].value),
                    "GA4 Purchases": float(row_fb.metric_values[1].value),
                })
            df_fb = pd.DataFrame(rows_fb)
            if not df_fb.empty:
                df_fb["Date"] = pd.to_datetime(df_fb["Date"], errors='coerce')
                if use_cache:
                    save_cached_data(df_fb, cache_path)
                    logger.info("  [GA4] Date-only fallback saved to cache.")
                logger.info(f"  [GA4] Date-only fallback retrieved {len(df_fb):,} rows.")
            return df_fb
        except Exception as e2:
            logger.warning(f"  [GA4] Date-only fallback failed: {e2}")
            return pd.DataFrame()

# ============================================================================
# CACHE FUNCTIONS
# ============================================================================

def determine_oldest_available_date(client_label: str) -> date:
    """Determine oldest available date from cached Google Ads data, or GA4 minimum if no cache."""
    safe_label = client_label.replace(" ", "_").replace("/", "_")
    cache_files = sorted(CACHE_DIR.glob(f"{safe_label}_googleads_*.pkl"))
    oldest = None
    for cf in cache_files:
        try:
            cached_df = load_cached_data(cf)
            if cached_df is not None and not cached_df.empty:
                date_cols = [c for c in cached_df.columns if c.lower() == "date"]
                if date_cols:
                    dates = pd.to_datetime(cached_df[date_cols[0]], errors="coerce")
                    mn = dates.min()
                    if pd.notna(mn):
                        d = mn.date() if hasattr(mn, "date") else mn
                        if oldest is None or d < oldest:
                            oldest = d
        except Exception:
            pass
    return oldest if oldest is not None else date(2015, 8, 14)

# ============================================================================
# GA4-BY-DATE-BRAND AUGMENTATION (fixes GA4 Revenue only in Unmatched rows)
# ============================================================================

def _augment_joined_with_ga4_by_date_brand(
    joined_df: pd.DataFrame,
    gmc_products: pd.DataFrame,
    ga4_data: pd.DataFrame,
) -> pd.DataFrame:
    """
    When GA4 has product-level data and GMC has product+brand, build GA4-by-(Date, Brand)
    from GA4 matched to GMC on product name, and merge into joined_df. Use to FILL
    GA4 Revenue/Purchases only where they are 0/NaN, so GA4 reaches rows with Brand
    instead of staying only in Unmatched (missing brand) rows.

    To avoid over-counting when many joined_df rows share (Date, Brand), assign
    1/n of the (Date, Brand) GA4 total to each of those rows before aggregation.
    """
    if joined_df.empty or gmc_products.empty or ga4_data.empty:
        return joined_df
    if "Product Name" not in ga4_data.columns or "Date" not in ga4_data.columns:
        return joined_df
    if "GA4 Revenue" not in ga4_data.columns and "GA4 Purchases" not in ga4_data.columns:
        return joined_df

    # GMC: product (title) and brand
    gmc_product_col = None
    for c in ["title", "Title", "product_title", "product.title"]:
        if c in gmc_products.columns and gmc_products[c].notna().any():
            gmc_product_col = c
            break
    if not gmc_product_col:
        gi = detect_product_columns(gmc_products, "GMC")
        gmc_product_col = gi.get("product_name_col")
    gmc_brand_col = None
    for c in ["brand", "Brand", "product.brand", "product_brand"]:
        if c in gmc_products.columns and gmc_products[c].notna().any():
            gmc_brand_col = c
            break
    if not gmc_brand_col:
        bi = detect_brand_columns(gmc_products, "GMC")
        gmc_brand_col = bi.get("brand_col")
    if not gmc_product_col or not gmc_brand_col:
        return joined_df

    # joined_df: Date and brand
    date_col = "Date" if "Date" in joined_df.columns else None
    brand_col = "Brand" if "Brand" in joined_df.columns else ("brand" if "brand" in joined_df.columns else None)
    if not date_col or not brand_col:
        return joined_df

    # GA4 product names must be non-empty
    ga4_pn = ga4_data["Product Name"].astype(str).str.strip().str.lower()
    if (ga4_pn == "").all() or ga4_pn.isna().all():
        return joined_df

    # Ensure GA4 Revenue/Purchases exist in joined_df
    if "GA4 Revenue" not in joined_df.columns:
        joined_df = joined_df.copy()
        joined_df["GA4 Revenue"] = np.nan
    if "GA4 Purchases" not in joined_df.columns:
        joined_df["GA4 Purchases"] = np.nan

    # 1) GA4 + GMC -> brand for each GA4 product
    base = ["Date", "Product Name"]
    opt = [c for c in ["GA4 Revenue", "GA4 Purchases"] if c in ga4_data.columns]
    ga4 = ga4_data[base + opt].copy()
    if "GA4 Revenue" not in ga4.columns:
        ga4["GA4 Revenue"] = 0.0
    if "GA4 Purchases" not in ga4.columns:
        ga4["GA4 Purchases"] = 0.0
    ga4["Normalized_Product_Name"] = ga4["Product Name"].astype(str).str.strip().str.lower()

    gmc = gmc_products[[gmc_product_col, gmc_brand_col]].drop_duplicates()
    gmc["Normalized_Product_Name"] = gmc[gmc_product_col].astype(str).str.strip().str.lower()

    ga4_gmc = ga4.merge(gmc[["Normalized_Product_Name", gmc_brand_col]], on="Normalized_Product_Name", how="left")
    ga4_gmc = ga4_gmc.dropna(subset=[gmc_brand_col])

    # 2) GA4 by (Date, Brand)
    ga4_by = (
        ga4_gmc.groupby(["Date", gmc_brand_col], dropna=False)
        .agg({"GA4 Revenue": "sum", "GA4 Purchases": "sum"})
        .reset_index()
    )
    ga4_by = ga4_by.rename(columns={gmc_brand_col: brand_col, "GA4 Revenue": "GA4_Revenue_gab", "GA4 Purchases": "GA4_Purchases_gab"})
    if ga4_by.empty:
        return joined_df

    # 3) Merge into joined_df and row-count per (Date, Brand)
    n_df = joined_df.groupby([date_col, brand_col], dropna=False).size().reset_index(name="_n")
    j = joined_df.merge(ga4_by, on=[date_col, brand_col], how="left")
    j = j.merge(n_df, on=[date_col, brand_col], how="left")
    j["_n"] = j["_n"].fillna(1).astype(int)

    # 4) Fill GA4 only where currently 0/NaN and we have a value; divide by _n to avoid over-sum in groupby(Brand).sum()
    rev_na = j["GA4 Revenue"].isna()
    rev_zero = (j["GA4 Revenue"].fillna(0) == 0) if "GA4 Revenue" in j.columns else pd.Series(True, index=j.index)
    use_rev = (rev_na | rev_zero) & (j["GA4_Revenue_gab"].fillna(0) > 0)
    if use_rev.any():
        j.loc[use_rev, "GA4 Revenue"] = (j.loc[use_rev, "GA4_Revenue_gab"] / j.loc[use_rev, "_n"]).values

    use_pur = (j["GA4 Purchases"].isna() | (j["GA4 Purchases"].fillna(0) == 0)) & (j["GA4_Purchases_gab"].fillna(0) > 0)
    if use_pur.any():
        j.loc[use_pur, "GA4 Purchases"] = (j.loc[use_pur, "GA4_Purchases_gab"] / j.loc[use_pur, "_n"]).values

    j = j.drop(columns=[c for c in ["GA4_Revenue_gab", "GA4_Purchases_gab", "_n"] if c in j.columns])
    return j


# ============================================================================
# JOIN FUNCTION WITH OPTION 3 (DATE + BRAND AGGREGATION)
# ============================================================================

def join_gmc_googleads_with_ga4_standalone(
    gmc_products: pd.DataFrame,
    googleads_data: pd.DataFrame,
    ga4_data: pd.DataFrame,
    client_label: str = "Unknown",
    use_cache: bool = True
) -> pd.DataFrame:
    """
    Join GMC, Google Ads, and GA4 data with Option 3 (Date + Brand aggregation) support.
    
    Priority Logic:
    1. Product-level data (PRIORITY) - if Google Ads has Product Names
    2. Brand-level aggregation (Option 3) - if Product Names empty but GMC has brand field
    
    Args:
        gmc_products: GMC products DataFrame
        googleads_data: Google Ads performance DataFrame
        ga4_data: GA4 revenue DataFrame
        client_label: Client name for logging
        use_cache: Whether to use cached joined data
    
    Returns:
        Joined DataFrame with all data sources combined
    """
    logger.info("  " + "="*80)
    logger.info(f"  🔗 JOINING DATA SOURCES: {client_label}")
    logger.info("  " + "="*80)

    cache_path = get_cache_path("joined_data", client_label)
    if use_cache:
        cached_joined = load_cached_data(cache_path)
        if cached_joined is not None and not cached_joined.empty:
            logger.info(f"  ✅ Loaded {len(cached_joined):,} joined rows from cache")
            
            # Log data quality from cached joined data
            if 'Cost (USD)' in cached_joined.columns:
                cost_total = pd.to_numeric(cached_joined['Cost (USD)'], errors='coerce').fillna(0).sum()
                logger.info(f"  📊 Cached Data Quality Check:")
                logger.info(f"     • Cost (USD) total: ${cost_total:,.2f}")
                if cost_total == 0:
                    logger.warning(f"     ⚠️  Cached Cost (USD) is ZERO - will need GA4 Revenue fallback for Actual_COS")
            
            if 'Conversion Value (USD)' in cached_joined.columns:
                conv_value_total = pd.to_numeric(cached_joined['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
                logger.info(f"     • Conversion Value (USD) total: ${conv_value_total:,.2f}")
                if conv_value_total == 0:
                    logger.warning(f"     ⚠️  Cached Conversion Value (USD) is ZERO - will use GA4 Revenue fallback for Actual_COS")
            
            if 'GA4 Revenue' in cached_joined.columns:
                ga4_revenue_total = pd.to_numeric(cached_joined['GA4 Revenue'], errors='coerce').fillna(0).sum()
                logger.info(f"     • GA4 Revenue total: ${ga4_revenue_total:,.2f}")
                if ga4_revenue_total > 0:
                    logger.info(f"     ✅ GA4 Revenue available for fallback if needed")
            
            return cached_joined

    if not use_cache:
        logger.info("  🔄 FRESH FETCH MODE: Building join from fresh API data (cache bypassed)")
    else:
        logger.info("  [Join] Cache miss — building join from GMC + Google Ads + GA4...")
        logger.info("  🔄 FRESH JOIN: Creating new joined data from fresh API fetches")

    logger.info("  [Join] Analyzing sources (columns, product/brand/date)...")
    logger.info("  " + "="*80)
    logger.info("  📊 PRE-JOIN DATA SOURCE ANALYSIS")
    logger.info("  " + "="*80)
    
    log_data_source_columns(gmc_products, "GMC Products", logger)
    log_data_source_columns(googleads_data, "Google Ads", logger)
    log_data_source_columns(ga4_data, "GA4", logger)

    logger.info("  [Join] Preparing copies and detecting product/brand/date columns...")
    gmc_products_clean = gmc_products.copy() if not gmc_products.empty else pd.DataFrame()
    googleads_prepared = googleads_data.copy() if not googleads_data.empty else pd.DataFrame()
    ga4_prepared = ga4_data.copy() if not ga4_data.empty else pd.DataFrame()

    gmc_product_info = detect_product_columns(gmc_products_clean, "GMC")
    gmc_brand_info = detect_brand_columns(gmc_products_clean, "GMC")
    gmc_date_info = detect_date_columns(gmc_products_clean, "GMC")
    
    googleads_product_info = detect_product_columns(googleads_prepared, "Google Ads")
    googleads_date_info = detect_date_columns(googleads_prepared, "Google Ads")
    
    ga4_product_info = detect_product_columns(ga4_prepared, "GA4")
    ga4_date_info = detect_date_columns(ga4_prepared, "GA4")
    
    # Find GMC product name column
    gmc_product_col = None
    for col in ['title', 'Title', 'product.title', 'product_title']:
        if col in gmc_products_clean.columns:
            gmc_product_col = col
            break
    if not gmc_product_col and gmc_product_info['product_name_col']:
        gmc_product_col = gmc_product_info['product_name_col']
    
    # Find GMC brand column
    gmc_brand_col = None
    if gmc_brand_info['brand_col']:
        gmc_brand_col = gmc_brand_info['brand_col']
    else:
        for col in ['brand', 'Brand', 'product.brand', 'product_brand']:
            if col in gmc_products_clean.columns:
                gmc_brand_col = col
                break
    
    # Check if GMC has brand field
    gmc_has_brand = False
    if gmc_brand_col and not gmc_products_clean.empty:
        brand_non_empty = gmc_products_clean[gmc_brand_col].notna().sum()
        if brand_non_empty > 0:
            gmc_has_brand = True
            unique_brands = gmc_products_clean[gmc_brand_col].nunique()
            logger.info(f"  ✅ GMC has brand field: '{gmc_brand_col}' ({unique_brands} unique brands)")
    
    # Find Google Ads product columns
    googleads_product_col = None
    for col in ['Product Title', 'Product Name', 'product_title', 'product_name']:
        if col in googleads_prepared.columns:
            googleads_product_col = col
            break
    if not googleads_product_col and googleads_product_info['product_name_col']:
        googleads_product_col = googleads_product_info['product_name_col']
    
    # Check if Google Ads has product names (non-empty)
    googleads_has_product_names = False
    if googleads_product_col and not googleads_prepared.empty:
        pn_check = googleads_prepared[googleads_product_col].astype(str).str.strip()
        pn_all_empty = (pn_check == "").all() or pn_check.isna().all() or (pn_check == "nan").all()
        googleads_has_product_names = not pn_all_empty
        if googleads_has_product_names:
            unique_products = googleads_prepared[googleads_product_col].nunique()
            logger.info(f"  ✅ Google Ads has Product Names: '{googleads_product_col}' ({unique_products} unique products)")
        else:
            logger.warning(f"  ❌ Google Ads Product Names are empty: '{googleads_product_col}'")
    else:
        logger.warning("  ❌ Google Ads Product Name column not found")

    # Find date columns
    gmc_date_col = gmc_date_info['date_col'] or 'Date'
    googleads_date_col = googleads_date_info['date_col'] or 'Date'
    ga4_date_col = ga4_date_info['date_col'] or 'Date'
    
    logger.info("  [Join] Deciding path: product-level (Option 1) vs date+brand (Option 3)...")
    logger.info("  " + "="*80)
    logger.info("  📋 PRIORITY CHECK: Product-Level vs Brand-Level")
    logger.info("  " + "="*80)
    logger.info("  ✅ PRIORITY: Product-level data takes precedence over brand-level")

    if googleads_has_product_names:
        logger.info("  [Join] Path: OPTION 1 (product-level) — Product Names available.")
        logger.info("  📋 DECISION:")
        logger.info("     • Product Name/Title: ✅ AVAILABLE")
        logger.info("     • Will use product-level join (standard path)")
        logger.info("     • Brand-level aggregation will be used AFTER product-level join")

        if googleads_prepared.empty:
            logger.warning("  ⚠️  Google Ads data is empty - cannot join")
            return pd.DataFrame()
        
        # Ensure Date column exists
        if googleads_date_col not in googleads_prepared.columns:
            logger.error(f"  ❌ Date column '{googleads_date_col}' not found in Google Ads data")
            return pd.DataFrame()
        
        googleads_prepared["Normalized_Product_Name"] = (
            googleads_prepared[googleads_product_col].astype(str).str.strip().str.lower()
        )

        logger.info("  [Join] Option 1: Coercing metrics to numeric, aggregating Google Ads by Date+Product...")
        metric_cols = ['Clicks', 'Impressions', 'Cost (USD)', 'Conversions', 'Conversion Value (USD)']
        for c in metric_cols:
            if c in googleads_prepared.columns:
                googleads_prepared[c] = pd.to_numeric(googleads_prepared[c], errors='coerce').fillna(0)
        agg_dict = {col: 'sum' for col in metric_cols if col in googleads_prepared.columns}
        googleads_by_product = googleads_prepared.groupby(['Date', 'Normalized_Product_Name']).agg(agg_dict).reset_index()

        logger.info("  [Join] Option 1: Merging with GMC (on product name)...")
        if not gmc_products_clean.empty and gmc_product_col:
            gmc_products_clean["Normalized_Product_Name"] = (
                gmc_products_clean[gmc_product_col].astype(str).str.strip().str.lower()
            )
            joined_df = googleads_by_product.merge(
                gmc_products_clean,
                on='Normalized_Product_Name',
                how='left'
            )
        else:
            joined_df = googleads_by_product.copy()

        logger.info("  [Join] Option 1: Merging with GA4 (product-level or date-only)...")
        if not ga4_prepared.empty:
            ga4_prepared["Normalized_Product_Name"] = (
                ga4_prepared.get('Product Name', pd.Series()).astype(str).str.strip().str.lower()
            )
            if 'Normalized_Product_Name' in ga4_prepared.columns:
                joined_df = joined_df.merge(
                    ga4_prepared[['Date', 'Normalized_Product_Name', 'GA4 Revenue', 'GA4 Purchases']],
                    on=['Date', 'Normalized_Product_Name'],
                    how='left'
                )
            else:
                # Date-only GA4
                joined_df = joined_df.merge(
                    ga4_prepared[['Date', 'GA4 Revenue', 'GA4 Purchases']],
                    on='Date',
                    how='left'
                )
        
        logger.info(f"  [Join] Option 1: done. Joined {len(joined_df):,} rows.")

    else:
        logger.info("  [Join] Path: OPTION 3 (date+brand) — Product Names empty, using GMC brand.")
        logger.info("  ❌ Product-level data NOT available (Product Names are empty)")
        logger.info("  ⬇️  FALLBACK: Will check if brand-level aggregation (Option 3) is possible")
        
        if not gmc_has_brand:
            logger.error("  ❌ DECISION: STOPPING JOIN - Cannot proceed")
            logger.error("     • Product Name/Title: ❌ NOT AVAILABLE")
            logger.error("     • GMC Brand field: ❌ NOT AVAILABLE")
            logger.error("     • Cannot perform product-level or brand-level analysis")
            return pd.DataFrame()
        
        logger.info("  ✅ USING OPTION 3: Date + Brand Aggregation")
        logger.info("  📋 DECISION:")
        logger.info("     • Product Name/Title: ❌ NOT AVAILABLE")
        logger.info("     • GMC Brand field: ✅ AVAILABLE")
        logger.info("     • Will use Date + Brand aggregation (Option 3)")

        if googleads_prepared.empty:
            logger.warning("  ⚠️  Google Ads data is empty - cannot join")
            return pd.DataFrame()
        
        if googleads_date_col not in googleads_prepared.columns:
            logger.error(f"  ❌ Date column '{googleads_date_col}' not found in Google Ads data")
            return pd.DataFrame()

        logger.info("  [Join] Option 3: Coercing metrics to numeric, aggregating Google Ads by Date...")
        metric_cols = ['Clicks', 'Impressions', 'Cost (USD)', 'Conversions', 'Conversion Value (USD)']
        for c in metric_cols:
            if c in googleads_prepared.columns:
                googleads_prepared[c] = pd.to_numeric(googleads_prepared[c], errors='coerce').fillna(0)
        agg_dict = {col: 'sum' for col in metric_cols if col in googleads_prepared.columns}
        googleads_by_date = googleads_prepared.groupby('Date').agg(agg_dict).reset_index()
        logger.info(f"  [Join] Option 3: Aggregated by Date — {len(googleads_by_date):,} unique dates.")

        unique_brands = gmc_products_clean[gmc_brand_col].dropna().unique()
        num_brands = len(unique_brands)
        logger.info(f"  [Join] Option 3: Building Date×Brand grid ({num_brands} brands from GMC)...")
        brands_df = pd.DataFrame({gmc_brand_col: unique_brands})
        brands_df['key'] = 1
        googleads_by_date['key'] = 1
        
        date_brand_combinations = googleads_by_date.merge(brands_df, on='key').drop('key', axis=1)
        logger.info(f"  [Join] Option 3: Date×Brand grid — {len(date_brand_combinations):,} rows.")

        logger.info("  [Join] Option 3: Distributing metrics equally across brands per date...")
        for col in metric_cols:
            if col in date_brand_combinations.columns:
                date_brand_combinations[col] = date_brand_combinations[col] / num_brands

        # Use one row per brand from GMC to avoid row explosion (Date×Brand × products-per-brand)
        gmc_one_per_brand = gmc_products_clean.drop_duplicates(subset=[gmc_brand_col], keep='first')
        joined_df = date_brand_combinations.merge(gmc_one_per_brand, on=gmc_brand_col, how='left')

        if not ga4_prepared.empty:
            # Aggregate GA4 by Date first to avoid row explosion (one GA4 row per Date, not per product)
            ga4_cols = [c for c in ['GA4 Revenue', 'GA4 Purchases'] if c in ga4_prepared.columns]
            if ga4_cols:
                ga4_by_date = ga4_prepared.groupby('Date', as_index=False)[ga4_cols].sum()
                joined_df = joined_df.merge(ga4_by_date, on='Date', how='left')
                # Distribute GA4 across brands (same as Ads metrics): each (Date,Brand) gets 1/num_brands of daily total
                for c in ga4_cols:
                    if c in joined_df.columns:
                        joined_df[c] = joined_df[c] / num_brands
            for c in ['GA4 Revenue', 'GA4 Purchases']:
                if c not in joined_df.columns:
                    joined_df[c] = np.nan

        logger.info(f"  ✅ Option 3 join complete: {len(joined_df):,} rows")

    if use_cache and not joined_df.empty:
        logger.info("  [Join] Saving to cache...")
        save_cached_data(joined_df, cache_path)
        logger.info("  [Join] Saved to cache.")
        
        # Log data quality of saved joined data
        if 'Cost (USD)' in joined_df.columns:
            cost_total = pd.to_numeric(joined_df['Cost (USD)'], errors='coerce').fillna(0).sum()
            logger.info(f"  📊 Fresh Joined Data Quality (saved to cache):")
            logger.info(f"     • Cost (USD) total: ${cost_total:,.2f}")
            if cost_total == 0:
                logger.warning(f"     ⚠️  Fresh Cost (USD) is ZERO - GA4 Revenue fallback will be used for Actual_COS")
        
        if 'Conversion Value (USD)' in joined_df.columns:
            conv_value_total = pd.to_numeric(joined_df['Conversion Value (USD)'], errors='coerce').fillna(0).sum()
            logger.info(f"     • Conversion Value (USD) total: ${conv_value_total:,.2f}")
            if conv_value_total == 0:
                logger.warning(f"     ⚠️  Fresh Conversion Value (USD) is ZERO - GA4 Revenue fallback will be used for Actual_COS")
        
        if 'GA4 Revenue' in joined_df.columns:
            ga4_revenue_total = pd.to_numeric(joined_df['GA4 Revenue'], errors='coerce').fillna(0).sum()
            logger.info(f"     • GA4 Revenue total: ${ga4_revenue_total:,.2f}")
            if ga4_revenue_total > 0:
                logger.info(f"     ✅ GA4 Revenue available for fallback if needed")
    logger.info("  [Join] Done.")
    return joined_df

# ============================================================================
# REVENUE ENRICHMENT WITH GA4
# ============================================================================

def enrich_revenue_with_ga4(joined_df: pd.DataFrame, ga4_df: pd.DataFrame) -> pd.DataFrame:
    """
    Enrich joined data with a unified revenue column.  By default revenue is taken from the
    Google Ads Conversion Value column.  For any product/date combination that exists in
    the GA4 dataset, the GA4 Revenue is used instead.  This function does not drop any
    rows; it simply overwrites the revenue values where GA4 data is available.

    Args:
        joined_df: DataFrame resulting from joining GMC and Google Ads data.
        ga4_df: GA4 DataFrame with at least Date, Product Name, GA4 Revenue columns.

    Returns:
        DataFrame with a new column 'Revenue (USD)' and, if GA4 values are applied,
        an additional column 'Revenue Source' indicating 'GA4' or 'Ads'.
    """
    if joined_df is None or joined_df.empty:
        return joined_df
    # Create a working copy to avoid modifying the original
    joined_df = joined_df.copy()

    # ---------------------------------------------------------------------
    # 1) PRIMARY REVENUE: use Google Ads Conversion Value (USD) when present
    # ---------------------------------------------------------------------
    # Start by creating a Revenue column from the Ads conversion value.  This
    # reflects the attribution reported by Google Ads.  Some rows may have
    # missing or zero conversion value (particularly for limited‑fields
    # accounts); those rows will be filled in using fallback methods below.
    if 'Conversion Value (USD)' in joined_df.columns:
        joined_df['Revenue (USD)'] = pd.to_numeric(joined_df['Conversion Value (USD)'], errors='coerce')
        joined_df['Revenue Source'] = 'Ads Conversion Value'
    else:
        # Create empty revenue column if Conversion Value is absent
        joined_df['Revenue (USD)'] = np.nan
        joined_df['Revenue Source'] = 'Unknown'

    # ---------------------------------------------------------------------
    # 2) FALLBACK REVENUE: derive revenue from product price × conversions
    # ---------------------------------------------------------------------
    # When conversion value is missing or zero, we attempt to approximate
    # revenue by multiplying the GMC price (if available) by the number of
    # conversions from Google Ads.  This gives us a reasonable proxy for
    # revenue in the absence of direct conversion value.  We search for
    # columns that look like a price value (e.g. 'price.value') and choose
    # the first match.  Both price and conversions must be numeric.
    price_col = None
    # Candidate columns containing price information; we prioritize
    # exact match on 'price.value' but also catch variations such as
    # 'price' or 'currentPrice.value' if present.
    for col in joined_df.columns:
        col_l = str(col).lower()
        if re.match(r'^price[\s\.]*value$', col_l) or re.match(r'^price$', col_l) or 'price.value' in col_l:
            price_col = col
            break
    # Only compute fallback revenue when price and conversions columns are present
    if price_col and 'Conversions' in joined_df.columns:
        # Convert price and conversions to numeric
        price_vals = pd.to_numeric(joined_df[price_col], errors='coerce')
        conv_vals = pd.to_numeric(joined_df['Conversions'], errors='coerce')
        # Compute price * conversions
        calc_rev = price_vals * conv_vals
        # Identify rows where the primary revenue is missing or zero but calc_rev is positive
        missing_or_zero = (joined_df['Revenue (USD)'].isna()) | (joined_df['Revenue (USD)'] == 0)
        # Only override when calc_rev is not null and >0
        override_mask = missing_or_zero & calc_rev.notna() & (calc_rev > 0)
        # Apply fallback revenue
        joined_df.loc[override_mask, 'Revenue (USD)'] = calc_rev[override_mask]
        joined_df.loc[override_mask, 'Revenue Source'] = 'Price × Conversions'

    # If GA4 data is available, apply GA4 revenue as an override.  We do this without
    # dropping rows so that the joined dataset is not reduced.  GA4 revenue is used
    # only when there is a matching product/date combination.  Otherwise the
    # revenue remains from Ads conversion value or the price×conversions proxy.
    if ga4_df is not None and not ga4_df.empty and 'GA4 Revenue' in ga4_df.columns and 'Product Name' in ga4_df.columns:
        try:
            ga4_tmp = ga4_df[['Date', 'Product Name', 'GA4 Revenue']].copy()
            ga4_tmp['Normalized_Product_Name'] = ga4_tmp['Product Name'].astype(str).str.strip().str.lower()
            ga4_tmp['Date'] = pd.to_datetime(ga4_tmp['Date'], errors='coerce')
            ga4_grouped = ga4_tmp.groupby(['Date', 'Normalized_Product_Name'], as_index=False)['GA4 Revenue'].sum()
            ga4_map = {
                (row['Date'], row['Normalized_Product_Name']): row['GA4 Revenue']
                for _, row in ga4_grouped.iterrows()
            }
            # Prepare joined_df for lookup
            if 'Date' in joined_df.columns:
                joined_df['Date'] = pd.to_datetime(joined_df['Date'], errors='coerce')
            # Determine normalized name column in joined_df
            norm_col = None
            for c in ['Normalized_Product_Name', 'Product Name', 'Product Title']:
                if c in joined_df.columns:
                    norm_col = c
                    break
            if norm_col is not None:
                joined_df['_norm_lookup'] = joined_df[norm_col].astype(str).str.strip().str.lower()
                # Apply GA4 revenue override
                def _lookup(row):
                    key = (row['Date'], row['_norm_lookup'])
                    return ga4_map.get(key, row['Revenue (USD)'])
                joined_df['Revenue (USD)'] = joined_df.apply(_lookup, axis=1)
                # Set revenue source: GA4 when GA4 value exists
                joined_df['Revenue Source'] = joined_df.apply(
                    lambda r: 'GA4' if (ga4_map.get((r['Date'], r['_norm_lookup'])) is not None) else r['Revenue Source'],
                    axis=1
                )
                joined_df = joined_df.drop(columns=['_norm_lookup'])
        except Exception as e:
            logger.warning(f"  ⚠️  Error enriching revenue with GA4: {e}")

    # ---------------------------------------------------------------------
    # 3) ESTIMATED REVENUE: use averages when revenue is still missing
    # ---------------------------------------------------------------------
    # After Ads conversion value, price × conversions fallback, and GA4 override,
    # some rows may still have missing or zero revenue.  To avoid leaving
    # revenue undefined, we estimate revenue using dataset-wide averages.
    try:
        # Identify rows with valid revenue and positive conversions, clicks, impressions
        df_valid = joined_df.copy()
        # Use only rows where revenue and conversions/clicks/impressions are positive
        rev_numeric = pd.to_numeric(df_valid['Revenue (USD)'], errors='coerce')
        conv_numeric = pd.to_numeric(df_valid.get('Conversions', 0), errors='coerce')
        click_numeric = pd.to_numeric(df_valid.get('Clicks', 0), errors='coerce')
        impr_numeric = pd.to_numeric(df_valid.get('Impressions', 0), errors='coerce')
        # Compute averages
        # Average revenue per conversion
        mask_conv = (rev_numeric > 0) & (conv_numeric > 0)
        avg_rev_per_conv = None
        if mask_conv.any():
            avg_rev_per_conv = (rev_numeric[mask_conv] / conv_numeric[mask_conv]).mean()
        # Average revenue per click
        mask_click = (rev_numeric > 0) & (click_numeric > 0)
        avg_rev_per_click = None
        if mask_click.any():
            avg_rev_per_click = (rev_numeric[mask_click] / click_numeric[mask_click]).mean()
        # Average revenue per impression
        mask_impr = (rev_numeric > 0) & (impr_numeric > 0)
        avg_rev_per_impr = None
        if mask_impr.any():
            avg_rev_per_impr = (rev_numeric[mask_impr] / impr_numeric[mask_impr]).mean()
        # Apply estimated revenue where revenue is missing or zero
        missing_rev_mask = joined_df['Revenue (USD)'].isna() | (pd.to_numeric(joined_df['Revenue (USD)'], errors='coerce') == 0)
        if missing_rev_mask.any():
            est_revs = []
            est_sources = []
            for idx, row in joined_df[missing_rev_mask].iterrows():
                conv_val = pd.to_numeric(row.get('Conversions', 0), errors='coerce')
                click_val = pd.to_numeric(row.get('Clicks', 0), errors='coerce')
                impr_val = pd.to_numeric(row.get('Impressions', 0), errors='coerce')
                est_rev = None
                est_src = 'Unknown'
                # Prefer conversions-based estimate
                if avg_rev_per_conv is not None and conv_val > 0:
                    est_rev = conv_val * avg_rev_per_conv
                    est_src = 'Estimated (Conversions)'
                # Next fallback to clicks-based estimate
                elif avg_rev_per_click is not None and click_val > 0:
                    est_rev = click_val * avg_rev_per_click
                    est_src = 'Estimated (Clicks)'
                # Last fallback to impressions-based estimate
                elif avg_rev_per_impr is not None and impr_val > 0:
                    est_rev = impr_val * avg_rev_per_impr
                    est_src = 'Estimated (Impressions)'
                # If we have an estimate, assign it
                if est_rev is not None and est_rev > 0:
                    est_revs.append((idx, est_rev, est_src))
            # Apply estimated revenues
            for idx, est_rev, est_src in est_revs:
                joined_df.at[idx, 'Revenue (USD)'] = est_rev
                joined_df.at[idx, 'Revenue Source'] = est_src
    except Exception as e:
        logger.warning(f"  ⚠️  Error estimating missing revenue: {e}")
    return joined_df

# ============================================================================
# BRAND NAME NORMALIZATION
# ============================================================================

def normalize_brand_names(df: pd.DataFrame, brand_col: str = 'brand') -> pd.DataFrame:
    """
    Normalize brand names to handle variations, typos, and formatting issues.
    
    Handles:
    - Leading/trailing quotes and special characters
    - Case variations (47 Bra → 47 Brand)
    - #N/A and missing values
    - Abbreviations (Bra → Brand)
    - Whitespace issues
    
    Args:
        df: DataFrame with brand column
        brand_col: Name of brand column to normalize
    
    Returns:
        DataFrame with normalized brand names and mapping log
    """
    if brand_col not in df.columns:
        logger.warning(f"  ⚠️  Brand column '{brand_col}' not found - skipping normalization")
        return df
    
    df = df.copy()
    original_brands = df[brand_col].copy()
    
    # Step 1: Basic cleaning
    df[brand_col] = df[brand_col].astype(str)
    
    # Remove #N/A, NaN, None
    df[brand_col] = df[brand_col].replace(['#N/A', 'nan', 'None', 'NaN', 'null', 'NULL'], '')
    
    # Remove leading/trailing quotes and apostrophes
    df[brand_col] = df[brand_col].str.strip().str.strip("'").str.strip('"').str.strip()
    
    # Remove leading/trailing special characters
    df[brand_col] = df[brand_col].str.replace(r'^[#\'\"]+', '', regex=True)
    df[brand_col] = df[brand_col].str.replace(r'[#\'\"]+$', '', regex=True)
    
    # Step 2: Normalize common abbreviations and variations
    normalization_rules = {
        r'^47\s+bra$': '47 Brand',
        r'^47\s+brand$': '47 Brand',
        r"^'47\s+brand$": '47 Brand',
        r"^'47\s+bra$": '47 Brand',
        r'^#n/a$': '',
        r'^nan$': '',
        r'^none$': '',
    }
    
    for pattern, replacement in normalization_rules.items():
        mask = df[brand_col].str.lower().str.strip().str.match(pattern, case=False, na=False)
        if mask.any():
            df.loc[mask, brand_col] = replacement
            logger.debug(f"     Normalized {mask.sum()} brands: pattern '{pattern}' → '{replacement}'")
    
    # Step 3: Title case normalization (but preserve numbers and special cases)
    def smart_title_case(s):
        if pd.isna(s) or s == '':
            return ''
        # Split by spaces, title case each word, but preserve numbers
        words = s.split()
        result = []
        for word in words:
            if word.isdigit() or word.startswith('#') or word.startswith("'"):
                result.append(word)
            else:
                result.append(word.title())
        return ' '.join(result)
    
    df[brand_col] = df[brand_col].apply(smart_title_case)
    
    # Step 4: Detect and merge similar brand names using fuzzy matching
    from difflib import SequenceMatcher
    
    unique_brands = df[brand_col].dropna().unique()
    unique_brands = [b for b in unique_brands if b.strip() != '']
    
    if len(unique_brands) > 1:
        brand_mapping = {}
        processed = set()
        
        for i, brand1 in enumerate(unique_brands):
            if brand1 in processed or brand1 == '':
                continue
            
            # Find similar brands
            similar = [brand1]
            for brand2 in unique_brands[i+1:]:
                if brand2 in processed or brand2 == '':
                    continue
                
                # Calculate similarity
                similarity = SequenceMatcher(None, brand1.lower(), brand2.lower()).ratio()
                
                # If very similar (>85% match), merge them
                if similarity > 0.85:
                    similar.append(brand2)
                    processed.add(brand2)
                    brand_mapping[brand2] = brand1
            
            processed.add(brand1)
        
        # Apply mappings
        if brand_mapping:
            logger.info(f"  🔄 Merging {len(brand_mapping)} similar brand name variations:")
            for old_name, new_name in brand_mapping.items():
                count = (df[brand_col] == old_name).sum()
                df.loc[df[brand_col] == old_name, brand_col] = new_name
                logger.info(f"     • '{old_name}' → '{new_name}' ({count} rows)")
    
    # Step 5: Handle empty/missing brands
    empty_mask = (df[brand_col].isna()) | (df[brand_col].str.strip() == '')
    if empty_mask.any():
        empty_count = empty_mask.sum()
        df.loc[empty_mask, brand_col] = UNMATCHED_BRAND_LABEL
        logger.warning(f"  ⚠️  Found {empty_count} rows with missing/empty brand names - marked as '{UNMATCHED_BRAND_LABEL}' (excluded from main COS logic)")
    
    # Log normalization summary
    original_unique = original_brands.nunique()
    normalized_unique = df[brand_col].nunique()
    reduction = original_unique - normalized_unique
    
    if reduction > 0:
        logger.info(f"  ✅ Brand normalization complete:")
        logger.info(f"     • Original unique brands: {original_unique}")
        logger.info(f"     • Normalized unique brands: {normalized_unique}")
        logger.info(f"     • Merged {reduction} duplicate/variation brands")
    else:
        logger.info(f"  ✅ Brand normalization complete: {normalized_unique} unique brands (no duplicates found)")
    
    return df


# ============================================================================
# AGGREGATION FUNCTIONS
# ============================================================================

def aggregate_by_brand(
    joined_df: pd.DataFrame,
    client_label: str = "Unknown"
) -> pd.DataFrame:
    """
    Aggregate joined data by Brand with Option 3 detection and TypeError fix.
    
    Detects Option 3 mode (Product Name/Title empty but Brand exists) and
    converts all numeric metrics to numeric types before aggregation to prevent TypeError.
    Rows with missing brand (Unmatched) are excluded from the main result and returned
    separately; they are never treated as a normal brand in COS/overspend/underspend.
    
    Args:
        joined_df: Joined DataFrame from join function
        client_label: Client name for logging
    
    Returns:
        Tuple of (DataFrame aggregated by Brand, DataFrame of Unmatched rows with missing brand)
    """
    logger.info("  " + "="*80)
    logger.info(f"  📊 AGGREGATING BY BRAND: {client_label}")
    logger.info("  " + "="*80)

    if joined_df.empty:
        logger.warning("  [Aggregate] Joined DataFrame is empty — cannot aggregate.")
        return joined_df, pd.DataFrame()

    logger.info("  [Aggregate] Input summary:")
    logger.info(f"     • Total rows: {len(joined_df):,}")
    logger.info(f"     • Total columns: {len(joined_df.columns)}")
    logger.info(f"     • Client: {client_label}")
    
    logger.info("  [Aggregate] Detecting product vs brand, choosing groupby key...")
    product_cols = []
    for col in ['Product Name', 'Product Title', 'product_name', 'product_title', 'Normalized_Product_Name']:
        if col in joined_df.columns:
            product_cols.append(col)
    
    has_product_data = False
    if product_cols:
        for col in product_cols:
            non_empty = joined_df[col].notna().sum()
            if non_empty > 0:
                # Check if values are not just empty strings
                non_empty_str = (joined_df[col].astype(str).str.strip() != "").sum()
                if non_empty_str > 0:
                    has_product_data = True
                    break
    
    # Find brand column
    brand_col = None
    brand_info = detect_brand_columns(joined_df, "Joined Data")
    if brand_info['brand_col']:
        brand_col = brand_info['brand_col']
    else:
        # Try common brand column names
        for col in ['Brand', 'brand', 'product.brand', 'product_brand']:
            if col in joined_df.columns:
                brand_col = col
                break
    
    # Determine the key used for aggregation.  When product data exists, we
    # aggregate by product (and include the brand column for margin lookup).
    # Otherwise, we aggregate by brand (Option 3 fallback).  We do not force
    # product_key to None when a brand column is present because the user
    # expects product‑level outputs except for the weekly brand time series.
    product_key = None
    if has_product_data:
        for pk in ['Product Name', 'Product Title', 'Normalized_Product_Name']:
            if pk in joined_df.columns and (
                joined_df[pk].notna() & (joined_df[pk].astype(str).str.strip() != '')
            ).any():
                product_key = pk
                break

    # Option 3 mode is triggered only when no product data is available.
    is_option_3_mode = not (has_product_data and product_key) and brand_col is not None

    if is_option_3_mode:
        logger.info("  [Aggregate] Mode: Option 3 (by Brand) — Product names empty.")
        logger.info(f"     • Brand: '{brand_col}'")
    else:
        if has_product_data and product_key:
            logger.info("  [Aggregate] Mode: product-level (by Product).")
            logger.info(f"     • Product key: '{product_key}', Brand: '{brand_col}' (for margin)")
        elif has_product_data:
            logger.info("  ✅ STANDARD MODE: Product-level data available")
            logger.info("     • Product Name/Title: ✅ PRESENT")
            if brand_col:
                logger.info(f"     • Brand field: ✅ PRESENT ('{brand_col}')")
                logger.info("     • Will aggregate by Brand (after product-level join)")
            else:
                logger.warning("     • Brand field: ❌ NOT FOUND")
                logger.warning("     • Cannot aggregate by brand - returning original data")
                return joined_df, pd.DataFrame()
        else:
            logger.error("  ❌ ERROR: Neither Product Name nor Brand found")
            logger.error("     • Product Name/Title: ❌ NOT FOUND")
            logger.error("     • Brand field: ❌ NOT FOUND")
            logger.error("     • Cannot aggregate - returning original data")
            return joined_df, pd.DataFrame()
    
    # Validate brand column has data
    if brand_col not in joined_df.columns:
        logger.error(f"  ❌ Brand column '{brand_col}' not found in DataFrame")
        logger.error(f"     Available columns: {list(joined_df.columns)[:20]}...")
        return joined_df, pd.DataFrame()
    
    brand_non_empty = joined_df[brand_col].notna().sum()
    if brand_non_empty == 0:
        logger.error(f"  ❌ Brand column '{brand_col}' has no non-null values")
        return joined_df, pd.DataFrame()
    
    unique_brands_before = joined_df[brand_col].nunique()
    logger.info(f"  [Aggregate] Unique brands (pre-norm): {unique_brands_before}.")
    logger.info("  [Aggregate] Normalizing brand names...")
    joined_df = normalize_brand_names(joined_df, brand_col=brand_col)
    
    unique_brands_after = joined_df[brand_col].nunique()
    if unique_brands_before != unique_brands_after:
        logger.info(f"  [Aggregate] After normalization: {unique_brands_after} brands (merged {unique_brands_before - unique_brands_after}).")
    numeric_metrics = [
        'Cost (USD)', 'Conversion Value (USD)', 'Conversions', 'Clicks',
        'Impressions', 'GA4 Revenue', 'GA4 Purchases', 'Revenue (USD)'
    ]
    logger.info("  [Aggregate] Coercing metrics to numeric...")
    for metric in numeric_metrics:
        if metric in joined_df.columns:
            original_dtype = joined_df[metric].dtype
            joined_df[metric] = pd.to_numeric(joined_df[metric], errors='coerce')
            numeric_count = joined_df[metric].notna().sum()
            if numeric_count > 0 and original_dtype != joined_df[metric].dtype:
                logger.debug(f"     • Converted '{metric}' from {original_dtype} to numeric ({numeric_count:,} values)")
    
    # Build aggregation dictionary
    agg_dict = {}
    
    # Date column - keep first
    if 'Date' in joined_df.columns:
        agg_dict['Date'] = 'first'
    
    # Numeric metrics - sum
    for metric in numeric_metrics:
        if metric in joined_df.columns:
            agg_dict[metric] = 'sum'
    
    # Other columns - keep first or most common (exclude groupby key: brand_col or product_key)
    for col in joined_df.columns:
        if col not in agg_dict and col != brand_col and (product_key is None or col != product_key):
            if joined_df[col].dtype == 'object':
                agg_dict[col] = 'first'
            elif pd.api.types.is_numeric_dtype(joined_df[col]):
                agg_dict[col] = 'sum'

    if product_key:
        agg_dict[brand_col] = 'first'

    logger.info(f"  [Aggregate] Groupby {'Product' if product_key else 'Brand'} — {len(agg_dict)} agg rules.")
    logger.info("  [Aggregate] Totals before aggregation:")
    for metric in numeric_metrics:
        if metric in joined_df.columns:
            try:
                # Convert to numeric first to handle mixed types (int/str) - fixes TypeError
                total_before = pd.to_numeric(joined_df[metric], errors='coerce').sum()
                if metric in ['Cost (USD)', 'Conversion Value (USD)', 'GA4 Revenue']:
                    logger.info(f"     • {metric}: ${total_before:,.2f}")
                elif metric in ['Clicks', 'Conversions', 'Impressions']:
                    logger.info(f"     • {metric}: {total_before:,.0f}")
                else:
                    logger.info(f"     • {metric}: {total_before:,.2f}")
            except Exception as e:
                logger.warning(f"     • {metric}: Error calculating total ({e})")
    
    # Excluded (no brand): row-level with missing/empty brand that aggregate into Unmatched (P1 #9)
    excl_mask = joined_df[brand_col].astype(str) == UNMATCHED_BRAND_LABEL
    excl_n = int(excl_mask.sum())
    if excl_n > 0:
        cost_tot = float(pd.to_numeric(joined_df["Cost (USD)"], errors="coerce").sum()) if "Cost (USD)" in joined_df.columns else 0.0
        conv_tot = float(pd.to_numeric(joined_df["Conversion Value (USD)"], errors="coerce").sum()) if "Conversion Value (USD)" in joined_df.columns else 0.0
        cost_ex = float(pd.to_numeric(joined_df.loc[excl_mask, "Cost (USD)"], errors="coerce").sum()) if "Cost (USD)" in joined_df.columns else 0.0
        conv_ex = float(pd.to_numeric(joined_df.loc[excl_mask, "Conversion Value (USD)"], errors="coerce").sum()) if "Conversion Value (USD)" in joined_df.columns else 0.0
        pct_c = 100.0 * cost_ex / cost_tot if cost_tot else 0.0
        pct_v = 100.0 * conv_ex / conv_tot if conv_tot else 0.0
        logger.info(f"  [Aggregate] Excluded (no brand): {excl_n:,} rows (~{pct_c:.1f}% cost, ~{pct_v:.1f}% conv) → Unmatched.")
    try:
        if product_key:
            aggregated = joined_df.groupby(product_key, as_index=False).agg(agg_dict)
            aggregated = aggregated.rename(columns={product_key: 'Product'})
            aggregated['Entity'] = aggregated['Product']
            if brand_col in aggregated.columns:
                aggregated[brand_col] = aggregated[brand_col].fillna(UNMATCHED_BRAND_LABEL)
            else:
                aggregated[brand_col] = UNMATCHED_BRAND_LABEL
            logger.info(f"  [Aggregate] Groupby done: {len(aggregated)} products.")
        else:
            aggregated = joined_df.groupby(brand_col, as_index=False).agg(agg_dict)
            aggregated['Entity'] = aggregated[brand_col]
            logger.info(f"  [Aggregate] Groupby done: {len(aggregated)} brands.")
        unmatched_mask = aggregated[brand_col].astype(str) == UNMATCHED_BRAND_LABEL
        unmatched_agg = aggregated[unmatched_mask].copy()
        aggregated = aggregated[~unmatched_mask]
        if len(unmatched_agg) > 0:
            logger.info(f"  [Aggregate] Unmatched: {len(unmatched_agg)} row(s) → Unmatched sheet.")

        product_cols_to_remove = ['Product Name', 'Product Title', 'product_name', 'product_title', 'Normalized_Product_Name']
        for col in product_cols_to_remove:
            if col in aggregated.columns and col != 'Product':
                aggregated = aggregated.drop(col, axis=1)
            if col in unmatched_agg.columns and col != 'Product':
                unmatched_agg = unmatched_agg.drop(col, axis=1)
    except Exception as e:
        logger.error(f"  ❌ Error during aggregation: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return joined_df, pd.DataFrame()
    
    logger.info("  [Aggregate] Totals after aggregation:")
    for metric in numeric_metrics:
        if metric in aggregated.columns:
            try:
                total_after = pd.to_numeric(aggregated[metric], errors='coerce').sum()
                if metric in ['Cost (USD)', 'Conversion Value (USD)', 'GA4 Revenue']:
                    logger.info(f"     • {metric}: ${total_after:,.2f}")
                elif metric in ['Clicks', 'Conversions', 'Impressions']:
                    logger.info(f"     • {metric}: {total_after:,.0f}")
                else:
                    logger.info(f"     • {metric}: {total_after:,.2f}")
            except Exception as e:
                logger.warning(f"     • {metric}: Error calculating total ({e})")
    
    _n = len(aggregated)
    if 'Cost (USD)' in aggregated.columns:
        _c = pd.to_numeric(aggregated['Cost (USD)'], errors='coerce').sum()
        logger.info(f"  [Aggregate] Totals: {_n} entities, Cost=${_c:,.2f}")
    else:
        logger.info(f"  [Aggregate] Totals: {_n} entities.")
    if brand_col != 'Brand' and brand_col in aggregated.columns:
        aggregated = aggregated.rename(columns={brand_col: 'Brand'})
        logger.info(f"  [Aggregate] Renamed '{brand_col}' → 'Brand'.")
    if brand_col != 'Brand' and brand_col in unmatched_agg.columns:
        unmatched_agg = unmatched_agg.rename(columns={brand_col: 'Brand'})
    
    _lab = 'Entity' if 'Entity' in aggregated.columns else 'Brand'
    if _lab in aggregated.columns:
        logger.info(f"  [Aggregate] Done. {len(aggregated)} {_lab.lower()}s. Sample: {aggregated[_lab].head(3).tolist()}")
    else:
        logger.warning("  [Aggregate] No Entity/Brand in output.")
    return aggregated, unmatched_agg


def prepare_historical_data_for_modeling(
    raw_data: pd.DataFrame,
    client_label: str = "Unknown"
) -> pd.DataFrame:
    """
    Prepare historical data for statistical modeling - aggregates by Brand + Date for time-series analysis.
    
    IMPORTANT: This function needs RAW joined data (with Date column) to create Brand + Date combinations.
    It should NOT receive aggregated data (1 row per brand).
    
    Args:
        raw_data: Joined DataFrame (before brand aggregation) - needs Date column for time-series
        client_label: Client name for logging
    
    Returns:
        Prepared DataFrame with Brand + Date combinations (time-series per brand)
    """
    logger.info("  " + "="*80)
    logger.info(f"  📊 PREPARING HISTORICAL DATA FOR MODELING: {client_label}")
    logger.info("  " + "="*80)
    
    if raw_data.empty:
        logger.warning("  ⚠️  Raw DataFrame is empty")
        return pd.DataFrame()
    
    # Find brand column
    brand_col = None
    brand_info = detect_brand_columns(raw_data, "Raw Data")
    if brand_info['brand_col']:
        brand_col = brand_info['brand_col']
    else:
        for col in ['Brand', 'brand']:
            if col in raw_data.columns:
                brand_col = col
                break
    
    if not brand_col:
        logger.error("  ❌ Brand column not found - cannot prepare historical data")
        return pd.DataFrame()
    
    # Normalize brand names before processing
    logger.info("  🔧 Normalizing brand names for modeling data...")
    raw_data = normalize_brand_names(raw_data, brand_col=brand_col)
    
    # Ensure Date column exists
    if 'Date' not in raw_data.columns:
        logger.error("  ❌ Date column not found - cannot prepare historical data")
        logger.error(f"     Available columns: {list(raw_data.columns)[:30]}")
        return pd.DataFrame()
    
    # Convert Date to datetime
    raw_data = raw_data.copy()
    raw_data['Date'] = pd.to_datetime(raw_data['Date'], errors='coerce')
    
    # Find spend and revenue columns
    spend_col = None
    revenue_col = None
    
    for col in raw_data.columns:
        if col == 'Cost (USD)' or 'Cost (USD)' in col:
            spend_col = col
            break
        if ('cost' in col.lower() or 'spend' in col.lower()) and spend_col is None:
            spend_col = col
    
    for col in raw_data.columns:
        if col == 'Conversion Value (USD)' or 'Conversion Value (USD)' in col or 'GA4 Revenue' in col:
            revenue_col = col
            break
        if ('revenue' in col.lower() or 'conversion.value' in col.lower() or 'conversion value' in col.lower()) and revenue_col is None:
            revenue_col = col
    
    if not spend_col or not revenue_col:
        logger.error(f"  ❌ Could not find spend/revenue columns")
        logger.error(f"     Available columns: {list(raw_data.columns)[:30]}")
        return pd.DataFrame()
    
    logger.info(f"  ✅ Found spend column: '{spend_col}'")
    logger.info(f"  ✅ Found revenue column: '{revenue_col}'")
    logger.info(f"  ✅ Found brand column: '{brand_col}'")
    
    # Aggregate by Brand + Date (creates time-series per brand)
    # This is critical - we need multiple observations per brand for statistical modeling
    agg_dict = {
        spend_col: 'sum',
        revenue_col: 'sum'
    }
    
    # Add other metrics if available
    for col in ['Clicks', 'Conversions', 'Impressions', 'GA4 Revenue', 'GA4 Purchases']:
        if col in raw_data.columns:
            agg_dict[col] = 'sum'
    
    grouped = raw_data.groupby([brand_col, 'Date'], as_index=False).agg(agg_dict)
    # Exclude Unmatched (missing brand) from modeling — they are never treated as a normal brand
    grouped = grouped[grouped[brand_col].astype(str) != UNMATCHED_BRAND_LABEL].copy()
    
    # Ensure numeric columns are numeric
    numeric_cols = [spend_col, revenue_col, 'Clicks', 'Conversions', 'Impressions', 'GA4 Revenue', 'GA4 Purchases']
    for col in numeric_cols:
        if col in grouped.columns:
            grouped[col] = pd.to_numeric(grouped[col], errors='coerce')
    
    # Seasonality: month, Fourier terms (month_sin, month_cos), and simple deseasonalization
    grouped['month'] = grouped['Date'].dt.month
    grouped['month_sin'] = np.sin(2 * np.pi * grouped['month'] / 12)
    grouped['month_cos'] = np.cos(2 * np.pi * grouped['month'] / 12)
    monthly_rev = grouped.groupby('month')[revenue_col].transform('mean')
    global_rev = grouped[revenue_col].mean()
    grouped['revenue_deseason'] = grouped[revenue_col] - (monthly_rev - global_rev)
    monthly_spend = grouped.groupby('month')[spend_col].transform('mean')
    global_spend = grouped[spend_col].mean()
    grouped['spend_deseason'] = grouped[spend_col] - (monthly_spend - global_spend)
    
    logger.info(f"  ✅ Prepared {len(grouped):,} rows for modeling (Brand + Date combinations)")
    logger.info(f"     • Unique brands: {grouped[brand_col].nunique()}")
    logger.info(f"     • Unique dates: {grouped['Date'].nunique()}")
    if len(grouped) > 0:
        logger.info(f"     • Date range: {grouped['Date'].min()} to {grouped['Date'].max()}")
        # Show sample sizes per brand
        brand_counts = grouped[brand_col].value_counts()
        logger.info(f"     • Brands with ≥8 observations: {(brand_counts >= 8).sum()}")
        logger.info(f"     • Brands with <8 observations: {(brand_counts < 8).sum()}")
        logger.info(f"     • Min observations per brand: {brand_counts.min()}")
        logger.info(f"     • Max observations per brand: {brand_counts.max()}")
        logger.info(f"     • Median observations per brand: {brand_counts.median():.0f}")
    
    return grouped

# ============================================================================
# STATISTICAL ANALYSIS FUNCTIONS
# ============================================================================

def fit_linear_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit linear model: Revenue = a * Spend + b. Uses scipy.stats.linregress for p_value."""
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        from scipy.stats import linregress
        slope, intercept, r_value, p_value, std_err = linregress(spend, revenue)
        a, b = slope, intercept
        r2 = r_value ** 2
        n = len(spend)
        mse = np.mean((revenue - (a * spend + b)) ** 2)
        aic = n * np.log(mse) + 2 * 2  # 2 parameters
        
        n, p = len(spend), 2
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        return {
            'success': True,
            'model_type': 'linear',
            'params': {'a': a, 'b': b},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: a * s + b
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def _pvalue_from_r2_np(r2: float, n: int, p: int) -> Optional[float]:
    """Compute approximate p-value for nonlinear model via F-test: model vs constant."""
    if not SCIPY_AVAILABLE or f_dist is None or n <= p or (1 - r2) <= 0:
        return None
    try:
        F = (r2 / p) / ((1 - r2) / (n - p))
        return float(1 - f_dist.cdf(F, p, n - p))
    except Exception:
        return None


def fit_quadratic_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit quadratic model: Revenue = a * Spend² + b * Spend + c"""
    if not SCIPY_AVAILABLE or len(spend) < 3:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        def quadratic_func(x, a, b, c):
            return a * x**2 + b * x + c
        
        popt, pcov = curve_fit(quadratic_func, spend, revenue, maxfev=10000)
        a, b, c = popt
        
        # Calculate R²
        y_pred = quadratic_func(spend, a, b, c)
        ss_res = np.sum((revenue - y_pred) ** 2)
        ss_tot = np.sum((revenue - np.mean(revenue)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        # Calculate AIC, adj_r2, p_value
        n = len(spend)
        p = 3
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'quadratic',
            'params': {'a': a, 'b': b, 'c': c},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: quadratic_func(s, a, b, c)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def fit_logarithmic_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit logarithmic model: Revenue = a * ln(Spend) + b"""
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        # Filter out zero/negative spend
        valid_mask = spend > 0
        if valid_mask.sum() < 2:
            return {'success': False, 'error': 'Insufficient valid data (spend > 0)'}
        
        spend_valid = spend[valid_mask]
        revenue_valid = revenue[valid_mask]
        
        def log_func(x, a, b):
            return a * np.log(x) + b
        
        popt, pcov = curve_fit(log_func, spend_valid, revenue_valid, maxfev=10000)
        a, b = popt
        
        # Calculate R²
        y_pred = log_func(spend_valid, a, b)
        ss_res = np.sum((revenue_valid - y_pred) ** 2)
        ss_tot = np.sum((revenue_valid - np.mean(revenue_valid)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        n = len(spend_valid)
        p = 2
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'logarithmic',
            'params': {'a': a, 'b': b},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: log_func(np.maximum(s, 0.01), a, b)  # Avoid log(0)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def fit_power_law_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit power law model: Revenue = a * Spend^b"""
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        # Filter out zero/negative spend
        valid_mask = (spend > 0) & (revenue > 0)
        if valid_mask.sum() < 2:
            return {'success': False, 'error': 'Insufficient valid data'}
        
        spend_valid = spend[valid_mask]
        revenue_valid = revenue[valid_mask]
        
        def power_func(x, a, b):
            return a * (x ** b)
        
        popt, pcov = curve_fit(power_func, spend_valid, revenue_valid, maxfev=10000)
        a, b = popt
        
        # Calculate R²
        y_pred = power_func(spend_valid, a, b)
        ss_res = np.sum((revenue_valid - y_pred) ** 2)
        ss_tot = np.sum((revenue_valid - np.mean(revenue_valid)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        n = len(spend_valid)
        p = 2
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'power_law',
            'params': {'a': a, 'b': b},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: power_func(np.maximum(s, 0.01), a, b)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def fit_exponential_decay_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit exponential decay model: Revenue = a * (1 - exp(-b * Spend))"""
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        valid_mask = spend >= 0
        if valid_mask.sum() < 2:
            return {'success': False, 'error': 'Insufficient valid data'}
        
        spend_valid = spend[valid_mask]
        revenue_valid = revenue[valid_mask]
        
        def exp_decay_func(x, a, b):
            return a * (1 - np.exp(-b * np.maximum(x, 0)))
        
        popt, pcov = curve_fit(exp_decay_func, spend_valid, revenue_valid, maxfev=10000)
        a, b = popt
        
        # Calculate R²
        y_pred = exp_decay_func(spend_valid, a, b)
        ss_res = np.sum((revenue_valid - y_pred) ** 2)
        ss_tot = np.sum((revenue_valid - np.mean(revenue_valid)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        n = len(spend_valid)
        p = 2
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'exponential_decay',
            'params': {'a': a, 'b': b},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: exp_decay_func(s, a, b)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def fit_hill_function_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit Hill function model: Revenue = (Vmax * Spend) / (Km + Spend)"""
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        valid_mask = spend > 0
        if valid_mask.sum() < 2:
            return {'success': False, 'error': 'Insufficient valid data'}
        
        spend_valid = spend[valid_mask]
        revenue_valid = revenue[valid_mask]
        
        def hill_func(x, vmax, km):
            return (vmax * x) / (km + x)
        
        popt, pcov = curve_fit(hill_func, spend_valid, revenue_valid, maxfev=10000)
        vmax, km = popt
        
        # Calculate R²
        y_pred = hill_func(spend_valid, vmax, km)
        ss_res = np.sum((revenue_valid - y_pred) ** 2)
        ss_tot = np.sum((revenue_valid - np.mean(revenue_valid)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        n = len(spend_valid)
        p = 2
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'hill_function',
            'params': {'vmax': vmax, 'km': km},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: hill_func(np.maximum(s, 0.01), vmax, km)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def fit_sigmoid_model(spend: np.ndarray, revenue: np.ndarray) -> Dict[str, Any]:
    """Fit sigmoid model: Revenue = a / (1 + exp(-b * (Spend - c)))"""
    if not SCIPY_AVAILABLE or len(spend) < 3:
        return {'success': False, 'error': 'Insufficient data or scipy not available'}
    
    try:
        valid_mask = spend >= 0
        if valid_mask.sum() < 3:
            return {'success': False, 'error': 'Insufficient valid data'}
        
        spend_valid = spend[valid_mask]
        revenue_valid = revenue[valid_mask]
        
        def sigmoid_func(x, a, b, c):
            return a / (1 + np.exp(-b * (x - c)))
        
        # Initial parameter estimates
        a_init = revenue_valid.max() * 1.1
        b_init = 0.01
        c_init = spend_valid.mean()
        
        popt, pcov = curve_fit(
            sigmoid_func, spend_valid, revenue_valid,
            p0=[a_init, b_init, c_init],
            maxfev=10000
        )
        a, b, c = popt
        
        # Calculate R²
        y_pred = sigmoid_func(spend_valid, a, b, c)
        ss_res = np.sum((revenue_valid - y_pred) ** 2)
        ss_tot = np.sum((revenue_valid - np.mean(revenue_valid)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        n = len(spend_valid)
        p = 3
        mse = ss_res / n
        aic = n * np.log(mse) + 2 * p
        adj_r2 = 1 - (1 - r2) * (n - 1) / (n - p - 1) if (n - p - 1) > 0 else r2
        p_value = _pvalue_from_r2_np(r2, n, p)
        return {
            'success': True,
            'model_type': 'sigmoid',
            'params': {'a': a, 'b': b, 'c': c},
            'r2': r2,
            'adj_r2': adj_r2,
            'n_params': p,
            'aic': aic,
            'p_value': p_value,
            'predict_func': lambda s: sigmoid_func(s, a, b, c)
        }
    except Exception as e:
        return {'success': False, 'error': str(e)}


def validate_model_quality(
    model_result: Dict[str, Any],
    spend: np.ndarray,
    revenue: np.ndarray,
    min_r2: float = 0.15,
    min_n: int = 8
) -> Tuple[bool, str]:
    """
    Validate model quality based on business logic and statistical criteria.
    
    Returns:
        Tuple of (is_valid, reason)
    """
    if not model_result.get('success'):
        return False, model_result.get('error', 'Model fitting failed')
    
    r2 = model_result.get('r2', 0)
    n = len(spend)
    
    # Check R² threshold
    if r2 < min_r2:
        return False, f"R² ({r2:.4f}) below threshold ({min_r2})"
    
    # Check sample size
    if n < min_n:
        return False, f"Sample size ({n}) below minimum ({min_n})"
    
    # Check for negative slopes (revenue should increase with spend)
    params = model_result.get('params', {})
    model_type = model_result.get('model_type', '')
    predict_func = model_result.get('predict_func')
    
    if predict_func:
        # Test at two spend levels
        test_spend = np.array([spend.min(), spend.max()])
        test_revenue = predict_func(test_spend)
        
        if test_revenue[1] <= test_revenue[0]:
            return False, "Revenue does not increase with spend (negative or zero slope)"
    
    # Model-specific validations
    if model_type == 'quadratic':
        a = params.get('a', 0)
        # Check for unrealistic coefficients
        if abs(a) > 1e6:
            return False, "Unrealistic quadratic coefficient"
    
    if model_type == 'power_law':
        b = params.get('b', 0)
        if b < 0:
            return False, "Negative power law exponent (revenue decreases with spend)"
    
    # Check for overfitting (very high R² with very small sample only; stricter cases are penalized in reliability score)
    if n < 5 and r2 > 0.95:
        return False, f"Potential overfitting (R²={r2:.4f} with n={n})"
    
    return True, "Model passed validation"


def test_all_models_for_case(
    spend: np.ndarray,
    revenue: np.ndarray,
    case_name: str = "Unknown",
    min_r2: float = 0.15,
    min_n: int = 8,
    dates: Optional[np.ndarray] = None
) -> Dict[str, Any]:
    """
    Test all 7 models for a case (brand/category) and select the best.
    If dates is provided and n>=10, uses time-based 80/20 train/test: fit on train, report holdout R²/MAE.
    Also adds residual stats (mean, std, skew, normality) to the best model.
    
    Returns:
        Dictionary with best model and all test results
    """
    logger.info(f"  🔬 Testing 7 models for: {case_name}")
    logger.info(f"     • Observations: {len(spend)}")
    
    if len(spend) < min_n:
        logger.warning(f"     ⚠️  Insufficient data (n={len(spend)} < {min_n})")
        return {'best_model': None, 'all_models': [], 'reason': 'Insufficient data'}
    
    # Time-based train/test split when dates available and n>=10
    spend_fit, revenue_fit = spend, revenue
    spend_test, revenue_test = None, None
    if dates is not None and len(dates) == len(spend) and len(spend) >= 10:
        idx = np.argsort(dates)
        spend, revenue = spend[idx], revenue[idx]
        dates = dates[idx]
        n_test = max(2, int(len(spend) * 0.2))
        n_train = len(spend) - n_test
        spend_fit, revenue_fit = spend[:n_train], revenue[:n_train]
        spend_test, revenue_test = spend[n_train:], revenue[n_train:]
        logger.info(f"     • Time-based holdout: train n={n_train}, test n={n_test}")
    
    # Test all 7 models (fit on spend_fit, revenue_fit)
    models_to_test = [
        ('linear', fit_linear_model),
        ('quadratic', fit_quadratic_model),
        ('logarithmic', fit_logarithmic_model),
        ('power_law', fit_power_law_model),
        ('exponential_decay', fit_exponential_decay_model),
        ('hill_function', fit_hill_function_model),
        ('sigmoid', fit_sigmoid_model),
    ]
    
    all_results = []
    valid_models = []
    
    for model_name, fit_func in models_to_test:
        try:
            result = fit_func(spend_fit, revenue_fit)
            if result.get('success'):
                is_valid, reason = validate_model_quality(result, spend_fit, revenue_fit, min_r2, min_n)
                result['is_valid'] = is_valid
                result['validation_reason'] = reason
                
                all_results.append(result)
                
                if is_valid:
                    valid_models.append(result)
                    logger.info(f"     ✅ {model_name}: R²={result['r2']:.4f}, AIC={result['aic']:.2f} - VALID")
                else:
                    logger.info(f"     ❌ {model_name}: R²={result['r2']:.4f} - REJECTED: {reason}")
            else:
                logger.info(f"     ❌ {model_name}: FAILED - {result.get('error', 'Unknown error')}")
        except Exception as e:
            logger.warning(f"     ⚠️  {model_name}: Exception - {e}")
    
    # Select best model (lowest AIC from valid models)
    if not valid_models:
        logger.warning(f"     ⚠️  No valid models found for {case_name}")
        return {'best_model': None, 'all_models': all_results, 'reason': 'No valid models'}
    
    best_model = min(valid_models, key=lambda m: m.get('aic', float('inf')))
    logger.info(f"     ✅ SELECTED: {best_model['model_type']} (AIC={best_model['aic']:.2f}, R²={best_model['r2']:.4f})")
    
    # Holdout R² and MAE (when test set exists)
    if spend_test is not None and revenue_test is not None:
        pred = best_model['predict_func'](spend_test)
        pred = np.asarray(pred, dtype=float)
        ss_res = np.sum((revenue_test - pred) ** 2)
        ss_tot = np.sum((revenue_test - np.mean(revenue_test)) ** 2)
        best_model['holdout_r2'] = float(1 - ss_res / ss_tot) if ss_tot > 0 else None
        best_model['holdout_mae'] = float(np.mean(np.abs(revenue_test - pred)))
        if best_model.get('holdout_r2') is not None:
            logger.info(f"     • Holdout R²={best_model['holdout_r2']:.4f}, Holdout MAE={best_model['holdout_mae']:.2f}")
    
    # Residual checks on fit data (train if holdout, else full)
    pred_fit = best_model['predict_func'](spend_fit)
    pred_fit = np.asarray(pred_fit, dtype=float)
    resid = revenue_fit - pred_fit
    best_model['residual_mean'] = float(np.mean(resid))
    best_model['residual_std'] = float(np.std(resid)) if len(resid) > 1 else 0.0
    if SCIPY_AVAILABLE and hasattr(stats, 'skew') and len(resid) >= 3:
        best_model['residual_skew'] = float(stats.skew(resid))
    else:
        best_model['residual_skew'] = np.nan
    if SCIPY_AVAILABLE and hasattr(stats, 'shapiro') and 3 <= len(resid) <= 5000:
        try:
            _, p = stats.shapiro(resid)
            best_model['normality_p'] = float(p)
            best_model['normality_reject'] = bool(p < 0.05)
        except Exception:
            best_model['normality_p'] = None
            best_model['normality_reject'] = None
    else:
        best_model['normality_p'] = None
        best_model['normality_reject'] = None
    
    return {
        'best_model': best_model,
        'all_models': all_results,
        'valid_models': valid_models,
        'reason': 'Success'
    }


def perform_eda_analysis(
    data: pd.DataFrame,
    client_label: str = "Unknown"
) -> Dict[str, Any]:
    """
    Perform Exploratory Data Analysis (EDA) on spend-revenue relationships.
    
    Returns:
        Dictionary with EDA results and recommendations
    """
    logger.info("  " + "="*80)
    logger.info(f"  📊 EXPLORATORY DATA ANALYSIS (EDA): {client_label}")
    logger.info("  " + "="*80)
    
    if data.empty:
        return {}
    
    # Find brand column (case-insensitive)
    brand_col = None
    for col in data.columns:
        if col.lower() == 'brand':
            brand_col = col
            break
    
    results = {
        'total_observations': len(data),
        'brands': data[brand_col].nunique() if brand_col else 0,
        'date_range': None,
        'n_periods': None,
        'seasonality_note': None,
        'spend_revenue_stats': {},
        'sample_sizes': {},
        'relationship_patterns': {},
        'model_recommendations': []
    }
    
    # Date and seasonality (for reliability-improvement notes)
    if 'Date' in data.columns:
        d = pd.to_datetime(data['Date'], errors='coerce').dropna()
        if len(d) > 0:
            results['date_range'] = (d.min(), d.max())
            results['n_periods'] = int(d.nunique())
            results['seasonality_note'] = 'Date available; consider adding seasonal terms (month, Fourier) or deseasonalization to spend-revenue models.'
            logger.info(f"  📅 Date range: {d.min().date()} to {d.max().date()} ({results['n_periods']} unique periods)")
    
    # Find spend and revenue columns (check exact names first, then patterns)
    spend_col = None
    revenue_col = None
    
    # Check for exact column names first
    exact_spend_cols = ['Cost (USD)', 'cost (usd)', 'Spend', 'spend']
    exact_revenue_cols = ['Conversion Value (USD)', 'conversion value (usd)', 'GA4 Revenue', 'ga4 revenue', 'Revenue', 'revenue']
    
    for col in data.columns:
        if col in exact_spend_cols or 'Cost (USD)' in col:
            spend_col = col
            break
        if 'cost' in col.lower() or ('spend' in col.lower() and 'cost' not in col.lower()):
            if spend_col is None:
                spend_col = col
    
    for col in data.columns:
        if col in exact_revenue_cols or 'Conversion Value (USD)' in col or 'GA4 Revenue' in col:
            revenue_col = col
            break
        if 'revenue' in col.lower() or 'conversion.value' in col.lower() or 'conversion value' in col.lower():
            if revenue_col is None:
                revenue_col = col
    
    if not spend_col or not revenue_col:
        logger.warning(f"  ⚠️  Could not find spend/revenue columns")
        logger.warning(f"     Available columns: {list(data.columns)[:20]}...")
        logger.warning(f"     Looking for spend column matching: {exact_spend_cols}")
        logger.warning(f"     Looking for revenue column matching: {exact_revenue_cols}")
        return results
    
    logger.info(f"  ✅ Found spend column: '{spend_col}'")
    logger.info(f"  ✅ Found revenue column: '{revenue_col}'")
    
    # Filter to valid data
    data_clean = data[[spend_col, revenue_col]].copy()
    data_clean.columns = ['Spend', 'Revenue']
    data_clean = data_clean[(data_clean['Spend'] > 0) & (data_clean['Revenue'] > 0)].copy()
    
    if data_clean.empty:
        logger.warning("  ⚠️  No valid spend/revenue data")
        return results
    
    # Basic statistics
    results['spend_revenue_stats'] = {
        'spend_mean': data_clean['Spend'].mean(),
        'spend_median': data_clean['Spend'].median(),
        'revenue_mean': data_clean['Revenue'].mean(),
        'revenue_median': data_clean['Revenue'].median(),
    }
    
    # Correlation
    if len(data_clean) > 1:
        correlation = data_clean['Spend'].corr(data_clean['Revenue'])
        results['relationship_patterns'] = {
            'correlation': correlation,
            'correlation_squared': correlation ** 2
        }
        logger.info(f"  📊 Spend-Revenue Correlation: r={correlation:.4f}, r²={correlation**2:.4f}")
    
    # Sample size analysis (and observations_per_brand: valid spend/revenue counts, same definition as modeling)
    if brand_col:
        brand_counts = data.groupby(brand_col).size()
        n_lt_8 = (brand_counts < 8).sum()
        lt8 = brand_counts[brand_counts < 8]
        results['sample_sizes'] = {
            'min': brand_counts.min(),
            'max': brand_counts.max(),
            'median': brand_counts.median(),
            'mean': brand_counts.mean(),
            'brands_with_n_ge_8': (brand_counts >= 8).sum(),
            'brands_with_n_lt_8': int(n_lt_8),
            'brands_with_n_lt_8_list': lt8.index.tolist()[:100],
            'brands_with_n_lt_8_detail': [(str(b), int(n)) for b, n in lt8.items()][:50],
        }
        logger.info(f"  📊 Brands with n≥8: {results['sample_sizes']['brands_with_n_ge_8']}")
        if n_lt_8 > 0:
            logger.info(f"  📊 Brands with n<8 (excluded from model testing): {n_lt_8}")
            for b, n in list(lt8.items())[:10]:
                logger.info(f"     • {b} (n={n})")
        # observations_per_brand: valid (spend>0, revenue>0) counts per brand — same rule as modeling (n≥8 to attempt model). Used for HTML min-observations filter. Keys stripped to match comparison_df lookup.
        try:
            data_valid = data.loc[data_clean.index]  # rows with valid spend & revenue
            results['observations_per_brand'] = {str(k).strip(): int(v) for k, v in data_valid.groupby(brand_col).size().items()}
        except Exception:
            results['observations_per_brand'] = {}
    
    return results


def calculate_model_reliability_score(
    r2: float,
    p_value: Optional[float],
    n: int,
    adj_r2: Optional[float] = None
) -> Tuple[int, str]:
    """
    Calculate reliability score (0-100) and category.
    Uses adj_r2 when provided and lower than r2 to avoid rewarding overfitting.
    
    Returns:
        Tuple of (score, category)
    """
    score = 0
    r2_use = r2
    if adj_r2 is not None and not (isinstance(adj_r2, float) and np.isnan(adj_r2)):
        r2_use = min(r2, adj_r2)
    
    # R² score (0-50 points)
    if r2_use >= 0.80:
        score += 50
    elif r2_use >= 0.50:
        score += 40
    elif r2_use >= 0.30:
        score += 30
    elif r2_use >= 0.15:
        score += 10
    
    # Statistical significance (0-30 points)
    if p_value is not None:
        if p_value < 0.001:
            score += 30
        elif p_value < 0.01:
            score += 25
        elif p_value < 0.05:
            score += 20
        elif p_value < 0.10:
            score += 10
    
    # Sample size (0-20 points)
    if n >= 20:
        score += 20
    elif n >= 15:
        score += 15
    elif n >= 10:
        score += 12
    elif n >= 8:
        score += 8
    
    # Overfitting risk: soft penalty when high R² with small n (n<12 and R²>0.90); use raw r2
    if n < 12 and r2 > 0.90:
        score = max(0, score - 5)
    
    # Categorize (use "Low" to match RELIABILITY DISTRIBUTION / 0–39 points)
    if score >= 60:
        category = "Reliable"
    elif score >= 40:
        category = "Moderate"
    else:
        category = "Low"
    
    return score, category


def analyze_historical_data_for_cos_improvement(
    historical_data: pd.DataFrame,
    client_label: str = "Unknown"
) -> Dict[str, Any]:
    """
    Main statistical analysis function that tests models, performs EDA, and calculates opportunities.
    
    This is a comprehensive function that orchestrates all statistical analysis.
    """
    logger.info("  " + "="*80)
    logger.info(f"  📊 STATISTICAL ANALYSIS FOR COS IMPROVEMENT: {client_label}")
    logger.info("  " + "="*80)
    
    if historical_data.empty:
        logger.warning("  ⚠️  Historical data is empty")
        return {}
    
    # Perform EDA
    eda_results = perform_eda_analysis(historical_data, client_label)
    
    # Find spend and revenue columns (check exact names first, then patterns)
    spend_col = None
    revenue_col = None
    
    # Check for exact column names first
    for col in historical_data.columns:
        if col == 'Cost (USD)' or 'Cost (USD)' in col:
            spend_col = col
            break
        if ('cost' in col.lower() or 'spend' in col.lower()) and spend_col is None:
            spend_col = col
    
    for col in historical_data.columns:
        if col == 'Conversion Value (USD)' or 'Conversion Value (USD)' in col or 'GA4 Revenue' in col:
            revenue_col = col
            break
        if ('revenue' in col.lower() or 'conversion.value' in col.lower() or 'conversion value' in col.lower()) and revenue_col is None:
            revenue_col = col
    
    if not spend_col or not revenue_col:
        logger.error(f"  ❌ Could not find spend/revenue columns")
        logger.error(f"     Available columns: {list(historical_data.columns)}")
        logger.error(f"     Looking for: 'Cost (USD)' or similar for spend")
        logger.error(f"     Looking for: 'Conversion Value (USD)' or 'GA4 Revenue' for revenue")
        return {}
    
    logger.info(f"  ✅ Using spend column: '{spend_col}'")
    logger.info(f"  ✅ Using revenue column: '{revenue_col}'")
    
    # Test models per brand
    brand_models = {}
    
    # Find brand column
    brand_col = None
    for col in ['Brand', 'brand']:
        if col in historical_data.columns:
            brand_col = col
            break
    
    if brand_col:
        logger.info(f"  📊 Testing models per brand (need ≥8 observations per brand)...")
        use_deseason = 'revenue_deseason' in historical_data.columns and 'spend_deseason' in historical_data.columns
        for brand in historical_data[brand_col].unique():
            brand_data = historical_data[historical_data[brand_col] == brand]
            # Use deseasonalized series when all values are positive; otherwise raw
            if use_deseason:
                ds_rev = pd.to_numeric(brand_data['revenue_deseason'], errors='coerce').values
                ds_sp = pd.to_numeric(brand_data['spend_deseason'], errors='coerce').values
                if np.nanmin(ds_rev) > 0 and np.nanmin(ds_sp) > 0:
                    brand_spend = ds_sp
                    brand_revenue = ds_rev
                else:
                    brand_spend = pd.to_numeric(brand_data[spend_col], errors='coerce').values
                    brand_revenue = pd.to_numeric(brand_data[revenue_col], errors='coerce').values
            else:
                brand_spend = pd.to_numeric(brand_data[spend_col], errors='coerce').values
                brand_revenue = pd.to_numeric(brand_data[revenue_col], errors='coerce').values
            brand_dates = brand_data['Date'].values if 'Date' in brand_data.columns else None
            
            # Filter valid data
            valid_mask = (brand_spend > 0) & (brand_revenue > 0) & np.isfinite(brand_spend) & np.isfinite(brand_revenue)
            n_valid = valid_mask.sum()
            
            if n_valid >= 8:
                spend_v = brand_spend[valid_mask]
                revenue_v = brand_revenue[valid_mask]
                dates_v = brand_dates[valid_mask] if brand_dates is not None else None
                model_results = test_all_models_for_case(
                    spend_v,
                    revenue_v,
                    case_name=str(brand),
                    min_n=8,
                    dates=dates_v
                )
                if model_results.get('best_model'):
                    # Store sample size for reliability metrics
                    model_results['sample_size'] = n_valid
                    brand_models[str(brand)] = model_results
            else:
                logger.debug(f"     • {brand}: {n_valid} valid observations (need ≥8) - skipping")
    else:
        logger.warning("  ⚠️  Brand column not found - cannot test models per brand")
    
    logger.info(f"  ✅ Tested models for {len(brand_models)} brands")
    
    return {
        'eda_results': eda_results,
        'brand_models': brand_models,
        'client_label': client_label
    }

# ============================================================================
# COS CALCULATION FUNCTIONS
# ============================================================================

def estimate_shipping_cost_pct(aov: float) -> float:
    """Estimate shipping cost percentage based on AOV."""
    if aov < 50:
        return 17.5
    elif aov < 200:
        return 12.5
    elif aov < 500:
        return 7.5
    else:
        return 5.0


def calculate_margin_based_ltv_multiplier(margin_pct: float) -> float:
    """Calculate LTV multiplier based on margin percentage."""
    if margin_pct >= 40:
        return 1.5
    elif margin_pct >= 30:
        return 1.4
    elif margin_pct >= 25:
        return 1.3
    elif margin_pct >= 20:
        return 1.25
    else:
        return 1.2


def calculate_ml_optimized_cos_target(
    brand_model: Dict[str, Any],
    current_spend: float,
    current_revenue: float,
    margin_pct: float
) -> Tuple[float, float, str]:
    """
    Calculate ML-optimized COS target using brand-specific statistical model.
    
    Uses the best-fit model to find optimal spend that maximizes profit.
    
    Args:
        brand_model: Model results from test_all_models_for_case (contains best_model)
        current_spend: Current average daily spend for this brand
        current_revenue: Current average daily revenue for this brand
        margin_pct: Net margin percentage (for profit calculation)
    
    Returns:
        Tuple of (ml_cos, confidence_r2, method_name)
        - ml_cos: ML-optimized COS percentage (0-100)
        - confidence_r2: Model R² (0-1) as confidence score
        - method_name: Model type used (e.g., "power_law", "quadratic")
    """
    if not brand_model.get('best_model'):
        return 0.0, 0.0, "No Model"
    
    best = brand_model['best_model']
    model_type = best.get('model_type', 'unknown')
    r2 = best.get('r2', 0.0)
    predict_func = best.get('predict_func')
    
    if not predict_func or r2 < 0.15:
        return 0.0, r2, model_type
    
    try:
        # Find optimal spend that maximizes profit = Revenue - Spend
        # We'll search in a range around current spend
        if current_spend > 0:
            search_range = np.linspace(current_spend * 0.1, current_spend * 3.0, 100)
        else:
            # If no current spend, use a reasonable range based on revenue
            if current_revenue > 0:
                search_range = np.linspace(current_revenue * 0.01, current_revenue * 0.5, 100)
            else:
                return 0.0, r2, model_type
        
        # Calculate profit for each spend level
        profits = []
        for spend_val in search_range:
            try:
                # Handle both scalar and array inputs
                if hasattr(predict_func, '__call__'):
                    predicted_revenue = predict_func(spend_val)
                    # Handle numpy arrays
                    if isinstance(predicted_revenue, np.ndarray):
                        predicted_revenue = float(predicted_revenue[0]) if len(predicted_revenue) > 0 else 0
                    else:
                        predicted_revenue = float(predicted_revenue)
                else:
                    continue
                
                if predicted_revenue > 0 and not np.isnan(predicted_revenue) and np.isfinite(predicted_revenue):
                    # Profit = Revenue - Spend (simplified, could include margin)
                    profit = predicted_revenue - spend_val
                    if not np.isnan(profit) and np.isfinite(profit):
                        profits.append((spend_val, predicted_revenue, profit))
            except Exception as e:
                logger.debug(f"     • Error predicting revenue for spend={spend_val}: {e}")
                continue
        
        if not profits:
            return 0.0, r2, model_type
        
        # Find optimal spend (maximizes profit)
        optimal_spend, optimal_revenue, _ = max(profits, key=lambda x: x[2])
        
        if optimal_revenue > 0:
            ml_cos = (optimal_spend / optimal_revenue) * 100
            # Cap at reasonable limits
            ml_cos = max(0.0, min(100.0, ml_cos))
            return ml_cos, r2, model_type
        else:
            return 0.0, r2, model_type
            
    except Exception as e:
        logger.warning(f"  ⚠️  Error calculating ML-optimized COS: {e}")
        return 0.0, r2, model_type


def compute_mathematical_reliability(has_margin: bool, using_cogs_override: bool) -> float:
    """
    Compute Mathematical method reliability (0–100) from input quality.
    Mathematical COS is not from a fitted model; reliability reflects how
    well the formula’s inputs (margin or COGS) are known for this brand.
    
    - Margin from data: 85 (Reliable; margin can reflect mix/vintage)
    - COGS override when margin missing: 70 (Structured input, not brand-specific)
    - Fallback 50% COGS: 55 (Moderate; no brand-level cost info)
    
    Returns:
        Reliability score 0–100, aligned with Reliability (60–100)=Reliable, 40–59=Moderate.
    """
    if has_margin:
        return 85.0
    if using_cogs_override:
        return 70.0
    return 55.0


def calculate_hybrid_cos_target(
    mathematical_cos: float,
    ml_cos: float,
    ml_confidence: float,
    holdout_r2: Optional[float] = None,
    math_reliability: Optional[float] = None,
    residual_caution: bool = False
) -> float:
    """
    Calculate hybrid COS by combining Mathematical and ML-Optimized methods.
    
    Formula: Hybrid = (Mathematical × Math_Weight) + (ML × ML_Weight)
    Where weights are based on confidence scores.
    - Hld.R² < 0: blend more toward Mathematical (factor 0.5; 0.25 if Hld.R² < -1).
    - residual_caution (|Resid_skew|>2 or Norm_reject): extra factor 0.6 on ML confidence.
    When math_reliability is provided, Mathematical weight uses it (0–100 scale); else 100%.
    
    Args:
        mathematical_cos: Mathematical COS percentage
        ml_cos: ML-optimized COS percentage
        ml_confidence: ML model R² (0-1) as confidence
        holdout_r2: Optional holdout R²; if < 0, ml_confidence is reduced before weighting.
        math_reliability: Optional Mathematical reliability 0–100; if None, 100 is used.
        residual_caution: If True (|Resid_skew|>2 or Norm_reject), reduce ML weight further.
    
    Returns:
        Hybrid COS percentage
    """
    math_confidence = (math_reliability / 100.0) if math_reliability is not None else 1.0
    # Low holdout (negative holdout R²): blend more toward Mathematical
    if holdout_r2 is not None and holdout_r2 < 0:
        ml_confidence = ml_confidence * (0.25 if holdout_r2 < -1 else 0.5)
    # Residual caution (high |Resid_skew| or Norm_reject): prefer Math / conservative Hybrid
    if residual_caution:
        ml_confidence = ml_confidence * 0.6
    
    # Calculate weights based on confidence
    total_confidence = math_confidence + ml_confidence
    if total_confidence == 0:
        return mathematical_cos
    
    math_weight = math_confidence / total_confidence
    ml_weight = ml_confidence / total_confidence
    
    # Weighted average
    hybrid_cos = (mathematical_cos * math_weight) + (ml_cos * ml_weight)
    
    return max(0.0, min(100.0, hybrid_cos))


def select_best_cos_method_per_brand(
    brand_name: str,
    mathematical_cos: float,
    ml_cos: float,
    ml_confidence: float,
    ml_method: str,
    actual_cos: float,
    has_valid_model: bool = True,
    sample_size: Optional[int] = None,
    holdout_r2: Optional[float] = None,
    has_margin: bool = True,
    using_cogs_override: bool = False,
    residual_caution: bool = False
) -> Tuple[float, str, float]:
    """
    Select the best COS method per brand based on reliability and accuracy.
    
    Practical rules (applied for all clients/brands):
    - Rely on model-based COS when Hld.R² > 0: ML-Optimized or Hybrid as below.
    - Mathematical only: no valid model, n<12, Adj.R²≤0 (handled by has_valid_model), or ml_confidence<0.30.
    - Use cautiously (prefer Mathematical or conservative Hybrid): Hld.R² < 0 or residual_caution
      → never choose ML-Optimized; choose Hybrid (blend already shifted toward Math) or Mathematical.
    
    Priority:
    1. Mathematical when n < 12 (small-n rule), or no valid model, or ml_confidence < 0.30.
    2. ML-Optimized (if confidence ≥ 50% and Hld.R² ≥ 0 and not residual_caution)
    3. Hybrid (if ML confidence ≥ 30%; or when Hld.R²<0/residual_caution we demote ML→Hybrid)
    4. Mathematical (fallback)
    
    Args:
        brand_name: Brand name
        mathematical_cos: Mathematical COS percentage
        ml_cos: ML-optimized COS percentage
        ml_confidence: ML model R² (0-1)
        ml_method: Model type name
        actual_cos: Actual COS (for error calculation)
        has_valid_model: Whether brand has a valid statistical model (False when Adj.R²≤0).
        sample_size: Number of observations; if n < 12, Mathematical-only is used.
        holdout_r2: Holdout R²; when < 0, prefer Hybrid over ML-Optimized and blend more toward Math.
        has_margin: True if Margin_Pct is present for this brand.
        using_cogs_override: True if margin is missing and business_metrics COGS is used.
        residual_caution: True when |Resid_skew|>2 or Norm_reject; prefer conservative Hybrid.
    
    Returns:
        Tuple of (best_cos, method_name, confidence_pct)
    """
    math_rel = compute_mathematical_reliability(has_margin, using_cogs_override)
    # Small-n rule: use Mathematical-only when n < 12 even if a model is selected.
    # Overfitting: n<12 and R²>0.90 is treated as no valid model for ML/Hybrid (Mathematical-only).
    if sample_size is not None and sample_size < 12 and has_valid_model:
        return mathematical_cos, "Mathematical", math_rel
    if not has_valid_model or ml_confidence < 0.30:
        # Use mathematical if no valid model or low confidence
        return mathematical_cos, "Mathematical", math_rel
    
    # Calculate hybrid COS (holdout_r2 < 0 and residual_caution reduce ml weight; math_reliability sets math weight)
    hybrid_cos = calculate_hybrid_cos_target(
        mathematical_cos, ml_cos, ml_confidence, holdout_r2=holdout_r2, math_reliability=math_rel, residual_caution=residual_caution
    )
    
    # Use cautiously: Hld.R² < 0 or residual_caution → never choose ML-Optimized; prefer Hybrid or Mathematical
    use_cautiously = (holdout_r2 is not None and holdout_r2 < 0) or residual_caution
    
    # Calculate errors for each method
    math_error = abs(mathematical_cos - actual_cos) if actual_cos > 0 else 0
    ml_error = abs(ml_cos - actual_cos) if actual_cos > 0 else 0
    hybrid_error = abs(hybrid_cos - actual_cos) if actual_cos > 0 else 0
    
    # Select best method based on confidence and error
    if ml_confidence >= 0.50:
        # High confidence ML: use ML-Optimized only when Hld.R² ≥ 0 and not residual_caution; else Hybrid
        if use_cautiously:
            return hybrid_cos, f"Hybrid (Math + {ml_method})", (1.0 + ml_confidence) / 2 * 100
        if ml_error <= hybrid_error:
            return ml_cos, f"ML-Optimized ({ml_method})", ml_confidence * 100
        else:
            return hybrid_cos, f"Hybrid (Math + {ml_method})", (1.0 + ml_confidence) / 2 * 100
    elif ml_confidence >= 0.30:
        # Medium confidence - prefer Hybrid
        return hybrid_cos, f"Hybrid (Math + {ml_method})", (1.0 + ml_confidence) / 2 * 100
    else:
        # Low confidence - use Mathematical
        return mathematical_cos, "Mathematical", math_rel


def calculate_ideal_cos_target(
    margin_pct: float,
    aov: Optional[float] = None,
    shipping_pct: Optional[float] = None,
    processing_pct: float = 2.9,
    other_fees_pct: float = 0.0,
    use_dynamic_shipping: bool = True,
    use_margin_based_ltv: bool = True,
    cogs_pct_override: Optional[float] = None,
    optimize_for_lifetime: bool = False,
    ltv: Optional[float] = None,
) -> float:
    """
    Calculate ideal COS target using StatBid COS Calculator formula.
    Uses the 6 business metrics (COGS, shipping, processing, other; AOV for dynamic shipping; LTV for Lifetime).
    - Initial (optimize_for_lifetime=False): Target Marginal COS = (1 - total_expenses) * 100
    - Lifetime (optimize_for_lifetime=True): Target Paid COS = ((1 - total_expenses) * revenue_basis) / 2 * 100
    
    Args:
        margin_pct: Net margin percentage (ignored for COGS when cogs_pct_override is set)
        aov: Average Order Value (for dynamic shipping or LTV/AOV when Lifetime)
        shipping_pct: Shipping cost percentage (if not using dynamic)
        processing_pct: Processing fees percentage
        other_fees_pct: Other fees percentage
        use_dynamic_shipping: Whether to estimate shipping from AOV
        use_margin_based_ltv: Whether to calculate LTV from margin when Lifetime and LTV/AOV not provided
        cogs_pct_override: If set, use instead of (100-margin_pct)/100 (e.g. when margin is missing)
        optimize_for_lifetime: If False use Marginal COS (Initial); if True use Paid COS (Lifetime)
        ltv: Average Lifetime Revenue (for revenue_basis = LTV/AOV when optimize_for_lifetime)
    
    Returns:
        Ideal COS target as percentage
    """
    # COGS: override from business metrics or derive from margin
    if cogs_pct_override is not None:
        cogs_pct = float(cogs_pct_override)
    elif margin_pct is not None and not pd.isna(margin_pct):
        cogs_pct = (100 - float(margin_pct)) / 100
    else:
        cogs_pct = 0.5  # fallback
    
    # Determine shipping
    if use_dynamic_shipping and aov is not None:
        shipping_pct_used = estimate_shipping_cost_pct(float(aov))
    elif shipping_pct is not None:
        shipping_pct_used = float(shipping_pct)
    else:
        shipping_pct_used = 12.0  # Default
    
    # Total expenses (COGS + shipping + processing + other)
    total_expenses = cogs_pct + (shipping_pct_used / 100) + (processing_pct / 100) + (other_fees_pct / 100)
    
    # Revenue basis: LTV/AOV when Lifetime and both provided; else margin-based or 1.25
    if optimize_for_lifetime and ltv is not None and aov is not None and float(aov) != 0:
        revenue_basis = float(ltv) / float(aov)
    elif use_margin_based_ltv and margin_pct is not None and not pd.isna(margin_pct):
        revenue_basis = calculate_margin_based_ltv_multiplier(float(margin_pct))
    else:
        revenue_basis = 1.25  # Default
    
    # Initial (Marginal COS): full available margin; Lifetime (Paid COS): half * revenue_basis
    if optimize_for_lifetime:
        ideal_cos = ((1 - total_expenses) * revenue_basis) / 2 * 100
    else:
        ideal_cos = (1 - total_expenses) * 100
    
    # Cap at 0% minimum (cannot be negative)
    ideal_cos = max(0.0, ideal_cos)
    
    return ideal_cos


def _ideal_cos_for_row(row: pd.Series, bm: Dict[str, Any]) -> float:
    """Helper to call calculate_ideal_cos_target with business_metrics and row."""
    margin_pct = (100 - bm['cogs_pct']) if (pd.isna(row.get('Margin_Pct')) and bm.get('cogs_pct') is not None) else row.get('Margin_Pct', 0)
    return calculate_ideal_cos_target(
        margin_pct=margin_pct,
        aov=bm.get('aov'),
        shipping_pct=bm.get('shipping_pct'),
        processing_pct=bm.get('processing_pct', 2.9),
        other_fees_pct=bm.get('other_pct', 0),
        use_dynamic_shipping=bool(bm.get('aov') is not None and bm.get('shipping_pct') is None),
        use_margin_based_ltv=not (bm.get('optimize_for_lifetime') and bm.get('ltv') and bm.get('aov')),
        cogs_pct_override=(bm['cogs_pct'] / 100) if (pd.isna(row.get('Margin_Pct')) and bm.get('cogs_pct') is not None) else None,
        optimize_for_lifetime=bool(bm.get('optimize_for_lifetime', False)),
        ltv=bm.get('ltv'),
    )


def calculate_actual_cos(spend: float, revenue: float) -> float:
    """Calculate actual COS from spend and revenue."""
    if revenue == 0 or pd.isna(revenue) or pd.isna(spend):
        return 0.0
    return (spend / revenue) * 100


def load_margin_data(client_name: str) -> pd.DataFrame:
    """
    Load margin data from CSV file.
    
    Expected files:
    - {Client Name} Margin.csv
    """
    margin_file = BASE_DIR / f"{client_name} Margin.csv"
    logger.info("  [Load] Looking for margin file...")
    if not margin_file.exists():
        # Fallback: HockeyMonkey CA can use "HockeyMonkeyCA Margin.csv" (no space)
        fallback = None
        if client_name == "HockeyMonkey CA":
            fallback = BASE_DIR / "HockeyMonkeyCA Margin.csv"
        if fallback and fallback.exists():
            margin_file = fallback
            logger.info(f"  [Load] Using fallback margin file: {margin_file.name}")
        else:
            logger.warning(f"  [Load] Margin file not found: {margin_file}")
            return pd.DataFrame()
    
    try:
        logger.info(f"  [Load] Reading {margin_file.name}...")
        df = pd.read_csv(margin_file)
        logger.info(f"  [Load] Raw margin columns: {list(df.columns)}")
        
        # Standardize column names
        if 'Brand' not in df.columns:
            # Try common alternatives (check exact match first, then case-insensitive)
            brand_found = False
            for col in df.columns:
                if col == 'Brand' or col == 'brand':
                    df['Brand'] = df[col]
                    logger.info(f"  ✅ Found 'Brand' column")
                    brand_found = True
                    break
            
            if not brand_found:
                # Try common alternatives (case-insensitive, whitespace-tolerant)
                for col in df.columns:
                    col_clean = col.strip().lower()
                    if col_clean in ['row labels', 'brand name', 'brand', 'product', 'product name']:
                        df['Brand'] = df[col]
                        logger.info(f"  ✅ Mapped '{col}' to 'Brand'")
                        brand_found = True
                        break
            
            if not brand_found:
                logger.error(f"  ❌ Could not find Brand column in margin file")
                logger.error(f"     Available columns: {list(df.columns)}")
                logger.error(f"     Expected one of: ['Row Labels', 'Brand Name', 'Brand', 'Product', 'Product Name']")
                return pd.DataFrame()
        
        if 'Margin_Pct' not in df.columns:
            margin_found = False
            # Try exact matches first
            exact_matches = ['Average of Net Marg', 'Average of Net Margin', 'Margin %', 'Margin', 'Net Margin', 'margin_pct', 'margin', 'Margin_Pct']
            for col in exact_matches:
                if col in df.columns:
                    # Handle percentage strings (e.g., "33%", "36%")
                    margin_series = df[col].astype(str).str.replace('%', '').str.replace('$', '').str.replace(',', '').str.strip()
                    df['Margin_Pct'] = pd.to_numeric(margin_series, errors='coerce')
                    logger.info(f"  ✅ Mapped '{col}' to 'Margin_Pct'")
                    logger.info(f"     • Sample values: {df['Margin_Pct'].head(3).tolist()}")
                    margin_found = True
                    break
            
            # If not found, try case-insensitive and whitespace-tolerant matching
            if not margin_found:
                for col in df.columns:
                    col_clean = col.strip().lower()
                    if any(pattern.lower() in col_clean for pattern in ['net margin', 'margin %', 'margin', 'margin_pct']):
                        # Handle percentage strings (e.g., "33%", "36%")
                        margin_series = df[col].astype(str).str.replace('%', '').str.replace('$', '').str.replace(',', '').str.strip()
                        df['Margin_Pct'] = pd.to_numeric(margin_series, errors='coerce')
                        logger.info(f"  ✅ Mapped '{col}' (case-insensitive match) to 'Margin_Pct'")
                        logger.info(f"     • Sample values: {df['Margin_Pct'].head(3).tolist()}")
                        margin_found = True
                        break
            
            if not margin_found:
                logger.error(f"  ❌ Could not find margin column in margin file")
                logger.error(f"     Available columns: {list(df.columns)}")
                logger.error(f"     Expected one of: ['Average of Net Marg', 'Average of Net Margin', 'Margin %', 'Margin', 'Net Margin', 'margin_pct', 'margin']")
                return pd.DataFrame()
        
        # Verify required columns exist
        if 'Brand' not in df.columns:
            logger.error(f"  ❌ Could not find Brand column in margin file")
            logger.error(f"     Available columns: {list(df.columns)}")
            return pd.DataFrame()
        
        if 'Margin_Pct' not in df.columns:
            logger.error(f"  ❌ Could not create Margin_Pct column")
            logger.error(f"     Available columns: {list(df.columns)}")
            return pd.DataFrame()
        
        # Remove "Grand Total" rows
        df = df[~df['Brand'].astype(str).str.contains('Grand Total', case=False, na=False)]
        
        logger.info(f"  [Load] Margin data loaded: {len(df)} brands.")
        logger.info(f"     • Columns: {list(df.columns)}")
        logger.info(f"     • Brands with valid margin: {df['Margin_Pct'].notna().sum()}")
        if df['Margin_Pct'].notna().sum() > 0:
            logger.info(f"     • Margin range: {df['Margin_Pct'].min():.2f}% - {df['Margin_Pct'].max():.2f}%")
        
        return df
        
    except Exception as e:
        logger.error(f"  [Load] Error loading margin: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return pd.DataFrame()


def load_business_metrics(client_name: str) -> Dict[str, Any]:
    """
    Load COS Calculator business metrics (AOV, LTV, COGS, shipping, processing, other).
    Used in ideal COS calculations and displayed in the HTML report.
    Looks for cos_business_metrics.json or {Client}_business_metrics.json in BASE_DIR.
    """
    logger.info("  [Load] Loading business metrics...")
    defaults = {
        'aov': 200.0,
        'ltv': 250.0,
        'cogs_pct': 50.0,
        'shipping_pct': 12.0,
        'processing_pct': 2.9,
        'other_pct': 0.0,
        'optimize_for_lifetime': False,
    }
    for path in [
        BASE_DIR / f"{client_name.replace(' ', '_')}_business_metrics.json",
        BASE_DIR / "cos_business_metrics.json",
    ]:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                out = dict(defaults)
                kmap = {
                    'average_order_value': 'aov', 'Average Order Value': 'aov', 'aov': 'aov',
                    'average_lifetime_revenue': 'ltv', 'Average Lifetime Revenue': 'ltv', 'ltv': 'ltv',
                    'average_cogs_pct': 'cogs_pct', 'Average COGS %': 'cogs_pct', 'cogs_pct': 'cogs_pct',
                    'average_shipping_pct': 'shipping_pct', 'Average Shipping %': 'shipping_pct', 'shipping_pct': 'shipping_pct',
                    'average_processing_pct': 'processing_pct', 'Average Processing %': 'processing_pct', 'processing_pct': 'processing_pct',
                    'other_per_transaction_pct': 'other_pct', 'Other %': 'other_pct', 'other_pct': 'other_pct',
                    'optimize_for_lifetime': 'optimize_for_lifetime', 'Optimize For Lifetime': 'optimize_for_lifetime',
                }
                for k, v in data.items():
                    key = kmap.get(k, k)
                    if key in out and v is not None:
                        try:
                            out[key] = float(v) if key != 'optimize_for_lifetime' else bool(v)
                        except (TypeError, ValueError):
                            pass
                logger.info(f"  [Load] Business metrics from {path.name}: AOV=${out['aov']:.0f}, LTV=${out['ltv']:.0f}, COGS={out['cogs_pct']}%, Shipping={out['shipping_pct']}%, Processing={out['processing_pct']}%, Other={out['other_pct']}%, OptimizeForLifetime={out['optimize_for_lifetime']}")
                return out
            except Exception as e:
                logger.warning(f"  ⚠️  Could not parse {path.name}: {e}, using defaults")
                break
    logger.info(f"  [Load] Using default business metrics: AOV=${defaults['aov']:.0f}, LTV=${defaults['ltv']:.0f}, COGS={defaults['cogs_pct']}%, Shipping={defaults['shipping_pct']}%, Processing={defaults['processing_pct']}%, Other={defaults['other_pct']}%, OptimizeForLifetime={defaults['optimize_for_lifetime']}")
    return dict(defaults)


def identify_overspenders_underspenders(
    comparison_df: pd.DataFrame,
    brand_models: Dict[str, Dict[str, Any]],
    client_label: str = "Unknown"
) -> pd.DataFrame:
    """
    Identify overspenders and underspenders, calculate money impact using statistical models.
    
    Args:
        comparison_df: DataFrame with Actual_COS, Ideal_COS, Brand, etc.
        brand_models: Dictionary of brand-specific models from statistical analysis
        client_label: Client name for logging
    
    Returns:
        DataFrame with overspender/underspender classifications and money metrics
    """
    logger.info("  " + "="*80)
    logger.info(f"  💰 IDENTIFYING OVERSENDERS & UNDERSPENDERS: {client_label}")
    logger.info("  " + "="*80)
    
    if comparison_df.empty:
        return pd.DataFrame()
    
    result_df = comparison_df.copy()
    
    # Calculate actual COS if not present
    if 'Actual_COS' not in result_df.columns:
        spend_col = None
        revenue_col = None
        
        # Check for exact column names first
        for col in result_df.columns:
            if col == 'Cost (USD)' or 'Cost (USD)' in col:
                spend_col = col
                break
            if ('cost' in col.lower() or 'spend' in col.lower()) and spend_col is None:
                spend_col = col
        
        for col in result_df.columns:
            if col == 'Conversion Value (USD)' or 'Conversion Value (USD)' in col or 'GA4 Revenue' in col:
                revenue_col = col
                break
            if ('revenue' in col.lower() or 'conversion.value' in col.lower() or 'conversion value' in col.lower()) and revenue_col is None:
                revenue_col = col
        
        if spend_col and revenue_col:
            logger.info(f"  ✅ Calculating Actual_COS using '{spend_col}' / '{revenue_col}'")
            result_df['Actual_COS'] = (
                pd.to_numeric(result_df[spend_col], errors='coerce') /
                pd.to_numeric(result_df[revenue_col], errors='coerce').replace(0, np.nan)
            ) * 100
        else:
            logger.warning(f"  ⚠️  Could not find spend/revenue columns in result_df")
            logger.warning(f"     Available columns: {list(result_df.columns)[:30]}")
            result_df['Actual_COS'] = 0
    
    # Classify
    result_df['Status'] = 'Unknown'
    result_df.loc[result_df['Actual_COS'] > result_df['Ideal_COS'], 'Status'] = 'Overspender'
    result_df.loc[result_df['Actual_COS'] < result_df['Ideal_COS'], 'Status'] = 'Underspender'
    result_df.loc[result_df['Ideal_COS'] == 0, 'Status'] = 'Not Profitable'
    
    # Money impact: Excess_Spend (overspenders), Money_Left_on_Table (underspenders)
    # Use same revenue source as Actual_COS: prefer Conversion Value (USD) if > 0, else GA4 Revenue (for LIMITED_FIELDS / GA4 fallback)
    result_df['Money_Left_on_Table'] = 0.0
    result_df['Excess_Spend'] = 0.0
    _spend = None
    _rev = None
    for c in result_df.columns:
        if c == 'Cost (USD)' or (isinstance(c, str) and 'Cost (USD)' in c):
            _spend = c
            break
        if _spend is None and isinstance(c, str) and ('cost' in c.lower() or 'spend' in c.lower()):
            _spend = c
    # Revenue: same logic as compute_comparison_df — use column with positive total so Money Left on Table uses GA4 when Ads revenue is 0 (LIMITED_FIELDS)
    conv_col = next((c for c in result_df.columns if c == 'Conversion Value (USD)' or (isinstance(c, str) and 'Conversion Value (USD)' in c)), None)
    ga4_col = next((c for c in result_df.columns if c == 'GA4 Revenue'), None)
    conv_sum = pd.to_numeric(result_df[conv_col], errors='coerce').fillna(0).sum() if conv_col else 0
    ga4_sum = pd.to_numeric(result_df[ga4_col], errors='coerce').fillna(0).sum() if ga4_col else 0
    if conv_sum > 0:
        _rev = conv_col
    elif ga4_sum > 0:
        _rev = ga4_col
        logger.info(f"  ✅ Money impact using GA4 Revenue (Conversion Value was zero)")
    elif ga4_col:
        _rev = ga4_col
        logger.info(f"  ✅ Money impact using GA4 Revenue (fallback for LIMITED_FIELDS)")
    else:
        for c in result_df.columns:
            if c == 'Conversion Value (USD)' or (isinstance(c, str) and ('Conversion Value (USD)' in c or c == 'GA4 Revenue')):
                _rev = c
                break
            if _rev is None and isinstance(c, str) and ('revenue' in c.lower() or 'conversion value' in c.lower() or 'conversion.value' in c.lower()):
                _rev = c
    # Fallback for LIMITED_FIELDS: ensure we use GA4 Revenue when Ads columns exist but are zero
    if _spend is None and ('Cost (USD)' in result_df.columns or any('Cost (USD)' in str(c) for c in result_df.columns)):
        _spend = next((c for c in result_df.columns if c == 'Cost (USD)' or 'Cost (USD)' in str(c)), None)
    if _rev is None and 'GA4 Revenue' in result_df.columns:
        _rev = 'GA4 Revenue'
        logger.info(f"  ✅ Money impact using GA4 Revenue (fallback for LIMITED_FIELDS)")
    if _spend and _rev:
        cost = pd.to_numeric(result_df[_spend], errors='coerce').fillna(0)
        rev = pd.to_numeric(result_df[_rev], errors='coerce').fillna(0)
        ideal_spend = rev * (result_df['Ideal_COS'].fillna(0) / 100)
        oversp = result_df['Status'] == 'Overspender'
        undersp = result_df['Status'] == 'Underspender'
        result_df.loc[oversp, 'Excess_Spend'] = (cost - ideal_spend).loc[oversp].clip(lower=0).fillna(0).values
        result_df.loc[undersp, 'Money_Left_on_Table'] = (ideal_spend - cost).loc[undersp].clip(lower=0).fillna(0).values
        logger.info(f"  ✅ Money impact: Excess_Spend=${result_df['Excess_Spend'].sum():,.2f}, Money_Left_on_Table=${result_df['Money_Left_on_Table'].sum():,.2f}")
    else:
        logger.warning(f"  ⚠️  Could not find spend/revenue columns for money impact (need '{_spend or 'spend'}', '{_rev or 'revenue'}')")
    
    logger.info(f"  ✅ Classified {len(result_df)} brands")

    # Summarize counts for overspenders and underspenders
    logger.info(f"     • Overspenders: {(result_df['Status'] == 'Overspender').sum()}")
    logger.info(f"     • Underspenders: {(result_df['Status'] == 'Underspender').sum()}")

    # Compute and log the average target COS across all entities.  This value
    # reflects the mean of the calculated Ideal_COS percentages (excluding
    # missing values).  It provides a single figure representing the overall
    # target COS level for the client.
    if 'Ideal_COS' in result_df.columns:
        # Use numeric conversion to coerce strings to floats and ignore NaN
        avg_target_cos = pd.to_numeric(result_df['Ideal_COS'], errors='coerce').dropna()
        if not avg_target_cos.empty:
            mean_cos = avg_target_cos.mean()
            logger.info(f"     • Average Target COS: {mean_cos:.2f}%")
        else:
            logger.info("     • Average Target COS: N/A (no valid Ideal_COS values)")
    
    return result_df

# ============================================================================
# HTML REPORT GENERATION
# ============================================================================

def generate_html_report(
    comparison_df: pd.DataFrame,
    client_label: str = "Unknown",
    output_dir: Optional[Path] = None,
    unmatched_df: Optional[pd.DataFrame] = None,
    business_metrics: Optional[Dict[str, Any]] = None,
    brand_weekly_df: Optional[pd.DataFrame] = None
) -> Path:
    """
    Generate interactive HTML report with Option 3 detection and dynamic labels.
    
    Filters out "Not Profitable" cases from HTML report (but keeps them in text reports).
    Rows with missing brand (#N/A Missing Brand) are excluded from the HTML report
    everywhere; they appear only in txt and Excel reports.
    When business_metrics is provided, a COS Calculator / Business Metrics section is shown.
    
    Args:
        comparison_df: DataFrame with COS analysis results
        client_label: Client name
        output_dir: Output directory (defaults to REPORTS_DIR)
        unmatched_df: Optional DataFrame of rows with missing brand (excluded from main COS logic)
        business_metrics: Optional dict with aov, ltv, cogs_pct, shipping_pct, processing_pct, other_pct, optimize_for_lifetime
    
    Returns:
        Path to generated HTML file
    """
    if output_dir is None:
        output_dir = REPORTS_DIR
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{client_label.replace(' ', '_')}_Report_{timestamp}.html"
    
    logger.info("  " + "="*80)
    logger.info(f"  📄 GENERATING HTML REPORT: {client_label}")
    logger.info("  " + "="*80)
    
    # Log columns received
    logger.info(f"  📊 DataFrame columns received: {list(comparison_df.columns)}")
    if 'COS_Method_Used' in comparison_df.columns:
        logger.info(f"  ✅ COS_Method_Used found - sample: {comparison_df['COS_Method_Used'].head(3).tolist()}")
    else:
        logger.warning(f"  ⚠️  COS_Method_Used NOT in DataFrame columns")
    if 'COS_Confidence_Pct' in comparison_df.columns:
        logger.info(f"  ✅ COS_Confidence_Pct found - sample: {comparison_df['COS_Confidence_Pct'].head(3).tolist()}")
    else:
        logger.warning(f"  ⚠️  COS_Confidence_Pct NOT in DataFrame columns")

    # Exclude #N/A (Missing Brand) from HTML — only in txt/Excel reports
    # For HTML grouping we prefer the Entity column (product‑level) when present,
    # otherwise fall back to Brand.  This allows the report to show per‑product
    # results when the pipeline is configured for product‑level aggregation.
    brand_like = next((c for c in ['Entity', 'Brand', 'brand'] if c in comparison_df.columns), None)
    if brand_like is not None:
        before = len(comparison_df)
        comparison_df = comparison_df[comparison_df[brand_like].astype(str) != UNMATCHED_BRAND_LABEL].copy()
        if len(comparison_df) < before:
            logger.info(f"  🔍 Excluded {before - len(comparison_df)} '#N/A (Missing Brand)' rows from HTML report (only in txt/Excel).")

    # Filter out "Not Profitable" cases for HTML report (keep all in text/stat reports)
    original_count = len(comparison_df)
    if 'Status' in comparison_df.columns:
        not_profitable_mask = comparison_df['Status'] == 'Not Profitable'
        not_profitable_count = not_profitable_mask.sum()
        
        if not_profitable_count > 0:
            comparison_df = comparison_df[~not_profitable_mask].copy()
            logger.info(f"  🔍 Filtered out {not_profitable_count} 'Not Profitable' brands from HTML report")
            logger.info(f"     • Original brands: {original_count}")
            logger.info(f"     • Filtered brands: {len(comparison_df)} (showing only actionable brands)")
        else:
            logger.info(f"  ✅ No 'Not Profitable' brands to filter (all {original_count} brands are actionable)")
    elif 'Ideal_COS' in comparison_df.columns:
        # Fallback: filter by Ideal_COS = 0 if Status column doesn't exist
        zero_ideal_mask = (comparison_df['Ideal_COS'] == 0) | (comparison_df['Ideal_COS'].isna())
        zero_ideal_count = zero_ideal_mask.sum()
        
        if zero_ideal_count > 0:
            comparison_df = comparison_df[~zero_ideal_mask].copy()
            logger.info(f"  🔍 Filtered out {zero_ideal_count} brands with Ideal_COS = 0 from HTML report")
            logger.info(f"     • Original brands: {original_count}")
            logger.info(f"     • Filtered brands: {len(comparison_df)} (showing only actionable brands)")
        else:
            logger.info(f"  ✅ No brands with Ideal_COS = 0 to filter (all {original_count} brands are actionable)")
    
    # Filter out N/A Actual COS (zero revenue, missing spend/revenue, no conversions) for HTML only; keep in text/stat reports
    if 'Actual_COS' in comparison_df.columns:
        na_actual_mask = comparison_df['Actual_COS'].isna()
        na_actual_count = na_actual_mask.sum()
        if na_actual_count > 0:
            comparison_df = comparison_df[~na_actual_mask].copy()
            logger.info(f"  🔍 Filtered out {na_actual_count} brands with N/A Actual COS from HTML report (zero revenue, missing data, or no conversions)")
            logger.info(f"     • Remaining brands in HTML: {len(comparison_df)}")

    # Filter out brands with n_observations < threshold. Threshold = same as modeling: n≥8 to be "reliable to create a model" (not set by us; defined by modeling rule). Kept in Excel/txt for diagnosis.
    HTML_MIN_OBSERVATIONS = 8  # same as min to attempt brand-specific model (compare with other brands: all use this rule)
    if 'n_observations' in comparison_df.columns:
        n_obs = pd.to_numeric(comparison_df['n_observations'], errors='coerce')
        low_n = n_obs.notna() & (n_obs < HTML_MIN_OBSERVATIONS)
        if low_n.any():
            n_excl = int(low_n.sum())
            comparison_df = comparison_df[~low_n].copy()
            logger.info(f"  🔍 Filtered out {n_excl} brands with < {HTML_MIN_OBSERVATIONS} observations from HTML report (kept in Excel/txt for diagnosis). Threshold = modeling rule: n≥{HTML_MIN_OBSERVATIONS} to attempt a brand-specific model.")

    # Detect whether product-level information is available.  We treat product-level
    # data as present only when a dedicated 'Product' column exists (created
    # during aggregation) or when a product name/title column contains non-empty
    # values.  The 'Entity' column alone is not used for detection because it
    # may contain brand names when product-level data is missing.
    has_product_name = False
    has_brand = 'Brand' in comparison_df.columns
    if 'Product' in comparison_df.columns:
        # The aggregation step inserts a 'Product' column when product-level
        # grouping has been performed.  Use it to detect product-level data.
        has_product_name = comparison_df['Product'].notna().any() and (
            comparison_df['Product'].astype(str).str.strip() != ''
        ).any()
    else:
        # Fall back to checking original product name/title columns.  Do not
        # consider the 'Entity' column here, as it may contain brand names.
        for col in ['Product Name', 'Product Title', 'product_name', 'product_title']:
            if col in comparison_df.columns:
                has_product_name = comparison_df[col].notna().any() and (
                    comparison_df[col].astype(str).str.strip() != ''
                ).any()
                if has_product_name:
                    break

    # Option 3 mode: Brand exists but product-level data is not available
    is_option_3_mode = has_brand and not has_product_name
    if is_option_3_mode:
        logger.info(
            "  ✅ Detected Option 3 mode: Using Brand-level analysis (product-level columns not available)"
        )

    # Dynamic labels for the main table.  When product-level data exists
    # (is_option_3_mode is False), label the first column "Product"; otherwise
    # label it "Brand".
    selection_label = "Brand" if is_option_3_mode else "Product"
    selection_label_lower = selection_label.lower()
    
    # Calculate summary statistics
    total_overspenders = (comparison_df.get('Status', pd.Series()) == 'Overspender').sum()
    total_underspenders = (comparison_df.get('Status', pd.Series()) == 'Underspender').sum()
    
    total_money_left = pd.to_numeric(
        comparison_df.get('Money_Left_on_Table', pd.Series()), errors='coerce'
    ).sum() if 'Money_Left_on_Table' in comparison_df.columns else 0
    
    total_excess_spend = pd.to_numeric(
        comparison_df.get('Excess_Spend', pd.Series()), errors='coerce'
    ).sum() if 'Excess_Spend' in comparison_df.columns else 0

    # Compute average target COS across all rows in the filtered DataFrame.
    # Only include rows where Ideal_COS is numeric and not NaN.  If no
    # valid values are present, avg_target_cos remains None and the HTML
    # will display "N/A".
    avg_target_cos: Optional[float] = None  # type: ignore[no-redef]
    if 'Ideal_COS' in comparison_df.columns:
        _ideal_vals = pd.to_numeric(comparison_df['Ideal_COS'], errors='coerce')
        _ideal_vals = _ideal_vals.dropna()
        if not _ideal_vals.empty:
            avg_target_cos = float(_ideal_vals.mean())

    # Format average target COS for display in HTML.  Use N/A when no valid values.
    if avg_target_cos is None:
        avg_target_cos_display = "N/A"
    else:
        try:
            avg_target_cos_display = f"{avg_target_cos:.2f}%"
        except Exception:
            avg_target_cos_display = "N/A"
    
    # Top 10 overspenders and underspenders for bar charts
    overspenders_labels, overspenders_values = [], []
    underspenders_labels, underspenders_values = [], []
    if 'Status' in comparison_df.columns and 'Excess_Spend' in comparison_df.columns:
        ov = comparison_df.loc[comparison_df['Status'] == 'Overspender'].copy()
        ov['_v'] = pd.to_numeric(ov['Excess_Spend'], errors='coerce')
        ov = ov.dropna(subset=['_v'])
        top10_ov = ov.nlargest(10, '_v')
        for _, row in top10_ov.iterrows():
            n = str(row.get('Entity') or row.get('Brand') or row.get('Product Name') or row.get('brand') or 'Unknown')
            overspenders_labels.append(n)
            overspenders_values.append(float(row['_v']))
    if 'Status' in comparison_df.columns and 'Money_Left_on_Table' in comparison_df.columns:
        un = comparison_df.loc[comparison_df['Status'] == 'Underspender'].copy()
        un['_v'] = pd.to_numeric(un['Money_Left_on_Table'], errors='coerce')
        un = un.dropna(subset=['_v'])
        top10_un = un.nlargest(10, '_v')
        for _, row in top10_un.iterrows():
            n = str(row.get('Entity') or row.get('Brand') or row.get('Product Name') or row.get('brand') or 'Unknown')
            underspenders_labels.append(n)
            underspenders_values.append(float(row['_v']))
    chart_top10_json = json.dumps({
        'overspenders': {'labels': overspenders_labels, 'values': overspenders_values},
        'underspenders': {'labels': underspenders_labels, 'values': underspenders_values},
    })
    chart_top10_json = re.sub(r'(?i)</script>', r'\\u003c\\/script\\u003e', chart_top10_json)
    
    # Calculate COS method distribution
    if 'COS_Method_Used' in comparison_df.columns:
        method_counts = comparison_df['COS_Method_Used'].value_counts()
        method_summary = ", ".join([f"{method}: {count}" for method, count in method_counts.items()])
        logger.info(f"  📊 COS Method Summary: {method_summary}")
    else:
        method_summary = "Mathematical: All"
    
    # Detect "revenue only / zero Ads spend" (LIMITED_FIELDS): all Actual COS are 0%, GA4 revenue used
    all_actual_cos_zero = False
    revenue_only_note_html = ""
    revenue_only_note_extra = ""
    if "Actual_COS" in comparison_df.columns and len(comparison_df) > 0:
        ac = pd.to_numeric(comparison_df["Actual_COS"], errors="coerce")
        all_actual_cos_zero = (ac == 0).all() and ac.notna().any()
    if all_actual_cos_zero:
        revenue_only_note_html = """
        <div style="background: #fef3c7; padding: 12px; border-radius: 8px; margin: 15px 0; border-left: 4px solid #d97706;">
            <p style="margin: 0;"><strong>📌 Revenue data (no Google Ads spend):</strong> For this account, Google Ads spend is unavailable (LIMITED_FIELDS). 
            Actual COS is computed from <strong>GA4 Revenue</strong>; with zero Ads cost, Actual COS is <strong>0%</strong> for all brands. 
            All brands are therefore classified as <strong>Underspenders</strong>. 
            <strong>Money Left on Table</strong> and underspender counts reflect target spend vs. 0% actual—interpret with caution when no Ads spend data is present.</p>
        </div>"""
        revenue_only_note_extra = " When Actual COS is 0% for all brands (GA4 revenue, no Google Ads spend), all brands appear as Underspenders; see note above."
    
    # Ensure COS columns exist (for table and JSON)
    if 'COS_Method_Used' not in comparison_df.columns:
        comparison_df['COS_Method_Used'] = 'Mathematical'
    if 'COS_Confidence_Pct' not in comparison_df.columns:
        comparison_df['COS_Confidence_Pct'] = 100.0
    
    # Build per-brand table server-side so it is always visible (does not depend on JS)
    def _fmt_cos(v):
        if v is None: return 'N/A'
        try:
            x = float(v)
            if np.isnan(x): return 'N/A'
            return f"{x:.2f}%" if x != 0 else "0.00%"
        except (TypeError, ValueError):
            return 'N/A'
    def _roas(v):
        if v is None: return 'N/A'
        try:
            x = float(v)
            if np.isnan(x) or x <= 0: return 'N/A'
            return f"{100/x:.2f}x"
        except (TypeError, ValueError):
            return 'N/A'
    _rows = []
    for _, row in comparison_df.iterrows():
        name = str(row.get('Entity') or row.get('Brand') or row.get('Product Name') or row.get('brand') or 'Unknown')
        status = str(row.get('Status') or 'Unknown')
        sc = 'overspender' if status == 'Overspender' else ('underspender' if status == 'Underspender' else '')
        actual_s = _fmt_cos(row.get('Actual_COS'))
        ideal_s = _fmt_cos(row.get('Ideal_COS'))
        cur_roas = _roas(row.get('Actual_COS'))
        tgt_roas = _roas(row.get('Ideal_COS'))
        method_s = str(row.get('COS_Method_Used') or 'Mathematical')
        conf = row.get('COS_Confidence_Pct')
        try:
            x = float(conf) if conf is not None else float('nan')
            conf_s = "100.0%" if (conf is None or np.isnan(x)) else f"{x:.1f}%"
        except (TypeError, ValueError):
            conf_s = "100.0%"
        _rows.append(f'<tr class="{sc}"><td>{html.escape(name)}</td><td>{html.escape(status)}</td><td>{actual_s}</td><td>{ideal_s}</td><td>{cur_roas}</td><td>{tgt_roas}</td><td>{html.escape(method_s)}</td><td>{conf_s}</td></tr>')
    _body = "\n".join(_rows) if _rows else '<tr><td colspan="8" style="text-align: center; padding: 20px; color: #999;">No brands/products to display</td></tr>'
    brands_table_html = f'<table class="brands-main-table"><thead><tr><th>{selection_label} ↕</th><th>Status ↕</th><th>Actual COS ↕</th><th>COS Target ↕</th><th>Current ROAS ↕</th><th>Target ROAS ↕</th><th>Model Type ↕</th><th>Reliability Score ↕</th></tr></thead><tbody>{_body}</tbody></table>'
    
    # Business Metrics / COS Calculator section (6 metrics as editable inputs; changing them recalculates the table)
    # P2 #16: Optimize for Lifetime is currently off (optimize_for_lifetime=False); AOV/LTV only used when on. To re-enable: wire HTML checkbox and getMetricsFromInputs.
    _bm = business_metrics if business_metrics is not None else {'aov': 200.0, 'ltv': 250.0, 'cogs_pct': 50.0, 'shipping_pct': 12.0, 'processing_pct': 2.9, 'other_pct': 0.0, 'optimize_for_lifetime': False}
    _cogs = float(_bm.get('cogs_pct') or 50) / 100
    _sh = float(_bm.get('shipping_pct') or 12) / 100
    _proc = float(_bm.get('processing_pct') or 2.9) / 100
    _oth = float(_bm.get('other_pct') or 0) / 100
    _te = _cogs + _sh + _proc + _oth
    _target_marginal = max(0.0, (1 - _te) * 100)
    _aov = _bm.get('aov') or 200
    _ltv = _bm.get('ltv') or 250
    _rb = (_ltv / _aov) if (_aov and float(_aov) != 0) else 1.25
    _target_paid = max(0.0, ((1 - _te) * _rb) / 2 * 100)
    _v = lambda k, d: str(int(float(_bm.get(k) or d))) if k in ('aov','ltv') else f"{float(_bm.get(k) or d):.1f}"
    business_metrics_section = f'''
        <div id="bm-section" style="background: #1e293b; color: #e2e8f0; padding: 16px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #3b82f6;">
            <h4 style="margin: 0 0 12px 0;">🧮 COS Calculator – Business Metrics</h4>
            <p style="margin: 0 0 10px 0; font-size: 0.95em;">Edit these metrics and press <strong>Update table</strong> to refresh COS Target, Target ROAS, and the table. <strong>HTML uses your inputs</strong>; Excel Mathematical uses margin file when available. COS Target and Target ROAS depend on: COGS, Shipping, Processing, Other. AOV/LTV only when Optimize for Lifetime is on (currently off).</p>
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px 20px; margin: 10px 0;">
                <div><label for="bm-aov"><strong>Average Order Value ($)</strong></label><br/><input type="number" id="bm-aov" value="{_v('aov',200)}" min="1" step="1" style="width:100px;padding:6px;color:#1e293b;" /></div>
                <div><label for="bm-ltv"><strong>Average Lifetime Revenue ($)</strong></label><br/><input type="number" id="bm-ltv" value="{_v('ltv',250)}" min="1" step="1" style="width:100px;padding:6px;color:#1e293b;" /></div>
                <div><label for="bm-cogs"><strong>Average COGS (%)</strong></label><br/><input type="number" id="bm-cogs" value="{_v('cogs_pct',50)}" min="0" max="100" step="0.1" style="width:100px;padding:6px;color:#1e293b;" /></div>
                <div><label for="bm-shipping"><strong>Average Shipping (%)</strong></label><br/><input type="number" id="bm-shipping" value="{_v('shipping_pct',12)}" min="0" max="100" step="0.1" style="width:100px;padding:6px;color:#1e293b;" /></div>
                <div><label for="bm-processing"><strong>CC / Processing (%)</strong></label><br/><input type="number" id="bm-processing" value="{_v('processing_pct',2.9)}" min="0" max="100" step="0.1" style="width:100px;padding:6px;color:#1e293b;" /></div>
                <div><label for="bm-other"><strong>Other Per-Transaction (%)</strong></label><br/><input type="number" id="bm-other" value="{_v('other_pct',0)}" min="0" max="100" step="0.1" style="width:100px;padding:6px;color:#1e293b;" /></div>
            </div>
            <div style="margin: 12px 0 8px 0; display: flex; align-items: center; gap: 12px; flex-wrap: wrap;">
                <button type="button" id="bm-submit" onclick="recalcTable()" style="background:#3b82f6;color:#fff;border:none;padding:10px 20px;border-radius:6px;cursor:pointer;font-weight:600;">Update table</button>
                <span style="font-size: 0.9em; color: #94a3b8;">Applies metrics above to Target Marginal/Paid COS and the table.</span>
            </div>
            <p id="bm-targets" style="margin: 0; font-size: 0.9em;"><strong>Target Marginal COS:</strong> ''' + f'{_target_marginal:.1f}%' + ''' &nbsp;|&nbsp; <strong>Target Paid COS:</strong> ''' + f'{_target_paid:.1f}%' + '''</p>
        </div>'''
    
    # Error log capture: auto-save .txt to Downloads when errors occur; fallback Download/Copy if blocked
    _report_err_script = (
        '    <script>\n'
        'window.__reportLogBasename=' + json.dumps(output_file.stem) + ';\n'
        'window.__reportErrors=[];\n'
        'window.onerror=function(msg,url,line,col,err){window.__reportErrors.push({t:"error",ts:new Date().toISOString(),msg:String(msg),url:url||"",line:line,col:col,stack:(err&&err.stack)||""});if(typeof window.__reportShowLogUI==="function")window.__reportShowLogUI();return false;}\n'
        'window.onunhandledrejection=function(e){window.__reportErrors.push({t:"rejection",ts:new Date().toISOString(),msg:(e.reason&&(e.reason.message||String(e.reason)))||"Promise rejection"});if(typeof window.__reportShowLogUI==="function")window.__reportShowLogUI();}\n'
        'window.__reportGetLogText=function(){var L=["COS Analysis HTML Report - Error Log","Report: "+(window.__reportLogBasename||"unknown")+".html","Logged: "+new Date().toISOString(),"","--- Errors ---"];window.__reportErrors.forEach(function(e){L.push("["+e.ts+"] "+e.t.toUpperCase()+": "+e.msg);if(e.url||e.line!=null||e.col!=null)L.push("  at "+(e.url||"")+(e.line!=null?":"+e.line:"")+(e.col!=null?":"+e.col:""));if(e.stack)L.push(String(e.stack));L.push("");});return L.join("\\n");}\n'
        'window.__reportDoDownload=function(){var b=new Blob([window.__reportGetLogText()],{type:"text/plain;charset=utf-8"});var a=document.createElement("a");a.href=URL.createObjectURL(b);a.download=(window.__reportLogBasename||"report")+"_errors.txt";a.click();URL.revokeObjectURL(a.href);};\n'
        'window.__reportShowLogUI=function(){}\n'
        '    </script>\n'
    )
    
    # COS evolution over time (weekly): dropdown + line chart (Actual vs Target) per brand.
    # Restrict to brands in the filtered comparison_df (exclude Not Profitable, N/A Actual COS).
    cos_evolution_section = ""
    if brand_weekly_df is not None and not brand_weekly_df.empty and 'Brand' in brand_weekly_df.columns and 'WeekStr' in brand_weekly_df.columns:
        def _ts_val(v):
            if v is None: return None
            try:
                x = float(v)
                return None if (np.isnan(x) or np.isinf(x)) else x
            except (TypeError, ValueError):
                return None
        _ec = 'Entity' if 'Entity' in comparison_df.columns else 'Brand'
        if _ec not in comparison_df.columns:
            ts_dropdown_brands = []
        else:
            allowed_brands = set(comparison_df[_ec].dropna().astype(str).str.strip().unique().tolist())
            ts_dropdown_brands = sorted(brand_weekly_df['Brand'].dropna().astype(str).str.strip().unique().tolist())
            ts_dropdown_brands = [b for b in ts_dropdown_brands if b in allowed_brands]
        brand_time_series = {}
        for b in ts_dropdown_brands:
            d = brand_weekly_df[brand_weekly_df['Brand'].astype(str).str.strip() == b].sort_values('WeekStr')
            brand_time_series[b] = {
                'weeks': d['WeekStr'].astype(str).tolist(),
                'actual': [_ts_val(v) for v in d['Actual_COS']],
                'target': [_ts_val(v) for v in d['Target_COS']] if 'Target_COS' in d.columns else [None] * len(d),
            }
        if not ts_dropdown_brands:
            cos_evolution_section = ""
        else:
            ts_data_json = json.dumps(brand_time_series, default=str)
            ts_data_json = re.sub(r'(?i)</script>', r'\\u003c\\/script\\u003e', ts_data_json)
            ts_dropdown_options = '\n                '.join(
                f'<option value="{html.escape(b)}"{" selected" if i == 0 else ""}>{html.escape(b)}</option>'
                for i, b in enumerate(ts_dropdown_brands)
            )
            cos_evolution_section = f'''
        <div id="cos-evolution-section" style="background: #f8f9fa; padding: 16px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #8b5cf6;">
            <h4 style="margin: 0 0 8px 0;">📈 COS Evolution Over Time (by week)</h4>
            <p style="margin: 0 0 12px 0; font-size: 0.95em;">Select a brand to see <strong>Actual COS</strong> vs <strong>Target COS</strong> per week. Data is aggregated weekly (Monday–Sunday).</p>
            <div style="margin-bottom: 12px;">
                <label for="ts-brand-select"><strong>Brand:</strong></label>
                <select id="ts-brand-select" style="margin-left: 8px; padding: 6px 10px; min-width: 200px; font-size: 1em;">{ts_dropdown_options}
                </select>
            </div>
            <div style="max-width: 800px;"><canvas id="chart-cos-evolution" width="600" height="300"></canvas></div>
            <script type="application/json" id="ts-data">{ts_data_json}</script>
            <script>
            (function(){{
                var sel = document.getElementById("ts-brand-select");
                var el = document.getElementById("ts-data");
                if (!sel || !el) return;
                var data;
                try {{ data = JSON.parse(el.textContent); }} catch (e) {{ return; }}
                if (typeof Chart === "undefined") return;
                function draw(key) {{
                    var d = key ? data[key] : null;
                    if (window.__cosEvolutionChart) {{ window.__cosEvolutionChart.destroy(); window.__cosEvolutionChart = null; }}
                    if (!d || !d.weeks || d.weeks.length === 0) return;
                    window.__cosEvolutionChart = new Chart(document.getElementById("chart-cos-evolution"), {{
                        type: "line",
                        data: {{
                            labels: d.weeks,
                            datasets: [
                                {{ label: "Actual COS (%)", data: d.actual, borderColor: "rgb(59, 130, 246)", backgroundColor: "rgba(59, 130, 246, 0.1)", fill: false, tension: 0.2, spanGaps: true }},
                                {{ label: "Target COS (%)", data: d.target, borderColor: "rgb(234, 179, 8)", backgroundColor: "rgba(234, 179, 8, 0.1)", fill: false, tension: 0.2, spanGaps: true }}
                            ]
                        }},
                        options: {{
                            responsive: true,
                            maintainAspectRatio: true,
                            plugins: {{ legend: {{ display: true }} }},
                            scales: {{ x: {{ title: {{ display: true, text: "Week (start date)" }} }}, y: {{ beginAtZero: true, title: {{ display: true, text: "COS (%)" }} }} }}
                        }}
                    }});
                }}
                sel.addEventListener("change", function() {{ var b = sel.value; if (b) draw(b); else if (window.__cosEvolutionChart) {{ window.__cosEvolutionChart.destroy(); window.__cosEvolutionChart = null; }} }});
                if (sel.value) draw(sel.value);
            }})();
            </script>
        </div>'''
    
    # Generate HTML
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>COS Analysis Report - {client_label}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0;
            padding: 20px;
            background: #f5f5f5;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #1a73e8;
            border-bottom: 3px solid #1a73e8;
            padding-bottom: 10px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }}
        .summary-card {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            border-left: 4px solid #1a73e8;
        }}
        .summary-card h3 {{
            margin: 0 0 10px 0;
            color: #333;
        }}
        .summary-card .value {{
            font-size: 2em;
            font-weight: bold;
            color: #1a73e8;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #1a73e8;
            color: white;
            position: sticky;
            top: 0;
        }}
        tr:hover {{
            background: #f5f5f5;
        }}
        .overspender {{
            color: #d32f2f;
            font-weight: bold;
        }}
        .underspender {{
            color: #388e3c;
            font-weight: bold;
        }}
        select {{
            padding: 10px;
            font-size: 16px;
            border: 2px solid #1a73e8;
            border-radius: 4px;
            margin: 10px 0;
        }}
        .controls {{
            background: #e8f0fe;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        .controls input {{
            padding: 8px;
            margin: 5px;
            border: 1px solid #ddd;
            border-radius: 4px;
        }}
        .controls input.valid {{
            border-color: #4caf50;
        }}
        .controls input.invalid {{
            border-color: #f44336;
        }}
        th {{
            cursor: pointer;
            user-select: none;
            position: relative;
        }}
        th:hover {{
            background-color: #e9ecef;
        }}
        th::after {{
            content: ' ↕';
            opacity: 0.5;
            font-size: 0.8em;
        }}
        button {{
            transition: background-color 0.3s;
        }}
        button:hover {{
            background-color: #5a6268 !important;
        }}
    </style>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
{_report_err_script}
</head>
<body>
    <div class="container">
        <h1>📊 COS Overspend/Underspend Analysis - {client_label}</h1>
        <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        
        <div class="summary">
            <div class="summary-card">
                <h3>Overspenders</h3>
                <div class="value">{total_overspenders}</div>
            </div>
            <div class="summary-card">
                <h3>Underspenders</h3>
                <div class="value">{total_underspenders}</div>
            </div>
            <div class="summary-card">
                <h3>Money Left on Table</h3>
                <div class="value">${total_money_left:,.2f}</div>
            </div>
            <div class="summary-card">
                <h3>Excess Spend</h3>
                <div class="value">${total_excess_spend:,.2f}</div>
            </div>
            <div class="summary-card">
                <h3>Avg Target COS</h3>
                <div class="value">{avg_target_cos_display}</div>
            </div>
        </div>
        
        <div id="top10-charts" style="display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin: 24px 0;">
            <div>
                <h4 style="margin: 0 0 12px 0;">Top 10 Overspenders (Excess Spend)</h4>
                <canvas id="chart-overspenders" width="400" height="300"></canvas>
            </div>
            <div>
                <h4 style="margin: 0 0 12px 0;">Top 10 Underspenders (Money Left on Table)</h4>
                <canvas id="chart-underspenders" width="400" height="300"></canvas>
            </div>
        </div>
        <script type="application/json" id="chart-top10-data">{chart_top10_json}</script>
        <script>
        (function(){{
            var el = document.getElementById('chart-top10-data');
            if (!el) return;
            var data;
            try {{ data = JSON.parse(el.textContent); }} catch (e) {{ return; }}
            if (typeof Chart === 'undefined') return;
            if (data.overspenders && data.overspenders.labels && data.overspenders.labels.length > 0) {{
                new Chart(document.getElementById('chart-overspenders'), {{
                    type: 'bar',
                    data: {{
                        labels: data.overspenders.labels,
                        datasets: [{{ label: 'Excess Spend ($)', data: data.overspenders.values, backgroundColor: 'rgba(185, 28, 28, 0.8)', borderColor: 'rgb(185, 28, 28)', borderWidth: 1 }}]
                    }},
                    options: {{
                        indexAxis: 'y',
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {{ legend: {{ display: false }} }},
                        scales: {{ x: {{ beginAtZero: true, ticks: {{ callback: function(v) {{ return '$' + Number(v).toLocaleString(); }} }} }} }}
                    }}
                }});
            }}
            if (data.underspenders && data.underspenders.labels && data.underspenders.labels.length > 0) {{
                new Chart(document.getElementById('chart-underspenders'), {{
                    type: 'bar',
                    data: {{
                        labels: data.underspenders.labels,
                        datasets: [{{ label: 'Money Left on Table ($)', data: data.underspenders.values, backgroundColor: 'rgba(21, 128, 61, 0.8)', borderColor: 'rgb(21, 128, 61)', borderWidth: 1 }}]
                    }},
                    options: {{
                        indexAxis: 'y',
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {{ legend: {{ display: false }} }},
                        scales: {{ x: {{ beginAtZero: true, ticks: {{ callback: function(v) {{ return '$' + Number(v).toLocaleString(); }} }} }} }}
                    }}
                }});
            }}
        }})();
        </script>
        
        {revenue_only_note_html}
        <!-- Note about actionable brands and exclusions intentionally omitted in HTML output -->
        
        {cos_evolution_section}

        {business_metrics_section}

        <!-- COS Calculation Method explanation intentionally omitted in HTML output -->
        
        <h3>📊 All Brands/Products</h3>
        <div id="all-products-table">{brands_table_html}</div>
        
"""
    
    # Unmatched (missing brand): only in txt/Excel reports, not in HTML
    unmatched_section = ""

    # Build JSON for comparison data: avoid NaN/Inf and </script> which can cause
    # "Unexpected identifier" or invalid JS when embedded. Use application/json + JSON.parse.
    def _nan_inf_to_none(obj):
        if isinstance(obj, dict):
            return {k: _nan_inf_to_none(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_nan_inf_to_none(x) for x in obj]
        if isinstance(obj, float) and (pd.isna(obj) or np.isinf(obj)):
            return None
        if isinstance(obj, (np.integer, np.int64, np.int32)):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        return obj
    try:
        _recs = comparison_df.to_dict(orient='records')
        _recs = _nan_inf_to_none(_recs)
        _json_raw = json.dumps(_recs, default=str)
        # Prevent </script> (any case) from closing the script tag: use JSON-escape form
        # so the HTML parser never sees the raw sequence. \u003c = <, \/ = /, \u003e = >
        comparison_json_str = re.sub(r'(?i)</script>', r'\\u003c\\/script\\u003e', _json_raw)
        comparison_json_str = re.sub(r'\\u003c/(?i:script)>', r'\\u003c\\/script\\u003e', comparison_json_str)
    except Exception as _e:
        logger.warning(f"  ⚠️  Building JSON for HTML report: {_e}; using empty array.")
        comparison_json_str = '[]'
    
    html_content += """
""" + unmatched_section + """
    </div>
    
    <script type="application/json" id="comparison-data">""" + comparison_json_str + """</script>
    <script>
        var comparisonData;
        try {
            comparisonData = JSON.parse(document.getElementById('comparison-data').textContent);
        } catch (e) {
            console.error('Failed to parse comparison data:', e);
            if (window.__reportErrors) { window.__reportErrors.push({t:'error',ts:new Date().toISOString(),msg:'Failed to parse comparison data: '+e.message,url:'',line:null,col:null,stack:(e&&e.stack)||''}); if (typeof window.__reportShowLogUI==='function') window.__reportShowLogUI(); }
            comparisonData = [];
        }
        var isOption3Mode = """ + ('true' if is_option_3_mode else 'false') + """;
        var selectionLabel = isOption3Mode ? 'Brand' : 'Product';
        var selectionLabelLower = isOption3Mode ? 'brand' : 'product';
        function esc(s) { if (s == null) return ''; var t = String(s); return t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
        window.recalcTable = function() { try { if (typeof window.updateTable === 'function') window.updateTable(); } catch (e) { console.error('recalcTable error:', e); if (window.__reportErrors) { window.__reportErrors.push({t:'error',ts:new Date().toISOString(),msg:'recalcTable/updateTable: '+e.message,url:'',line:null,col:null,stack:(e&&e.stack)||''}); if (typeof window.__reportShowLogUI==='function') window.__reportShowLogUI(); } } };
        
        // Business metrics from inputs (for dynamic COS/ROAS)
        function getMetricsFromInputs() {
            var g = function(id, def) { var e = document.getElementById(id); return e ? (e.value != null && e.value !== '' ? e.value : def) : def; };
            return {
                aov: g('bm-aov','200'), ltv: g('bm-ltv','250'), cogs_pct: g('bm-cogs','50'),
                shipping_pct: g('bm-shipping','12'), processing_pct: g('bm-processing','2.9'), other_pct: g('bm-other','0'),
                optimize_for_lifetime: false
            };
        }
        function parsePct(v, def) { var n = parseFloat(v); return (isNaN(n) ? def : n) / 100; }
        function parseNum(v, def) { var n = parseFloat(v); return (isNaN(n) ? def : n); }
        function updateBmTargets(bm) {
            var c = parsePct(bm.cogs_pct, 50), sh = parsePct(bm.shipping_pct, 12), pr = parsePct(bm.processing_pct, 2.9), o = parsePct(bm.other_pct, 0);
            var te = c+sh+pr+o, marginal = Math.max(0,(1-te)*100);
            var a = parseNum(bm.aov, 200), l = parseNum(bm.ltv, 250), rb = (a && a !== 0) ? (l / a) : 1.25;
            var paid = Math.max(0, ((1-te)*rb)/2*100);
            var el = document.getElementById('bm-targets'); if (el) el.innerHTML = '<strong>Target Marginal COS:</strong> '+marginal.toFixed(1)+'% &nbsp;|&nbsp; <strong>Target Paid COS:</strong> '+paid.toFixed(1)+'%';
        }
        function getDataWithComputed(data, bm) {
            var cogsP = parsePct(bm.cogs_pct, 50), shP = parsePct(bm.shipping_pct, 12), prP = parsePct(bm.processing_pct, 2.9), oP = parsePct(bm.other_pct, 0);
            var aov = parseNum(bm.aov, 200), ltv = parseNum(bm.ltv, 250), useLifetime = bm.optimize_for_lifetime && ltv && aov && aov !== 0;
            var rb = useLifetime ? (ltv/aov) : 1.25;
            return data.map(function(row) {
                var mp = row.Margin_Pct != null ? parseFloat(row.Margin_Pct) : NaN;
                var cogs = (mp != null && !isNaN(mp)) ? (100 - mp) / 100 : cogsP;
                var te = cogs + shP + prP + oP;
                var math = useLifetime ? Math.max(0, ((1-te)*rb)/2*100) : Math.max(0, (1-te)*100);
                var ml = (row.ML_Optimized_COS!=null && !isNaN(row.ML_Optimized_COS)) ? parseFloat(row.ML_Optimized_COS) : 0;
                var mlC = (row.ML_Confidence!=null && !isNaN(row.ML_Confidence)) ? parseFloat(row.ML_Confidence) : 0;
                var has = mlC >= 0.30, ideal = math;
                if (has) {
                    var hy = (1/(1+mlC))*math + (mlC/(1+mlC))*ml;
                    var ac = parseFloat(row.Actual_COS)||0, mE=ac>0?Math.abs(math-ac):0, lE=ac>0?Math.abs(ml-ac):0, hE=ac>0?Math.abs(hy-ac):0;
                    if (mlC>=0.50) ideal = (lE<=hE) ? ml : hy; else if (mlC>=0.30) ideal = hy;
                }
                var out = Object.assign({}, row);
                out._ideal = ideal; out._targetRoas = (ideal>0) ? (100/ideal) : null;
                return out;
            });
        }
        // Filter and sort state
        var currentSortColumn = null;
        var currentSortDirection = 'asc';
        
        function filterData() { return comparisonData; }
        
        function sortData(data, column, direction) {
            return data.sort(function(a, b) {
                var aVal, bVal;
                switch(column) {
                    case 'brand': aVal = (a.Entity || a.Brand || a['Product Name'] || a.brand || 'Unknown').toLowerCase(); bVal = (b.Entity || b.Brand || b['Product Name'] || b.brand || 'Unknown').toLowerCase(); break;
                    case 'status': aVal = a.Status || 'Unknown'; bVal = b.Status || 'Unknown'; break;
                    case 'actual_cos': aVal = parseFloat(a.Actual_COS) || 0; bVal = parseFloat(b.Actual_COS) || 0; break;
                    case 'ideal_cos': aVal = (a._ideal!=null) ? a._ideal : (parseFloat(a.Ideal_COS) || 0); bVal = (b._ideal!=null) ? b._ideal : (parseFloat(b.Ideal_COS) || 0); break;
                    case 'current_roas': aVal = (a.Actual_COS!=null && a.Actual_COS>0) ? (100/a.Actual_COS) : 0; bVal = (b.Actual_COS!=null && b.Actual_COS>0) ? (100/b.Actual_COS) : 0; break;
                    case 'target_roas': aVal = a._targetRoas != null ? a._targetRoas : ((a.Ideal_COS!=null && a.Ideal_COS>0) ? (100/a.Ideal_COS) : 0); bVal = b._targetRoas != null ? b._targetRoas : ((b.Ideal_COS!=null && b.Ideal_COS>0) ? (100/b.Ideal_COS) : 0); break;
                    case 'method': aVal = (a.COS_Method_Used || a['COS_Method_Used'] || 'Mathematical').toLowerCase(); bVal = (b.COS_Method_Used || b['COS_Method_Used'] || 'Mathematical').toLowerCase(); break;
                    case 'confidence': aVal = parseFloat(a.COS_Confidence_Pct) || 100.0; bVal = parseFloat(b.COS_Confidence_Pct) || 100.0; break;
                    default: return 0;
                }
                if (aVal < bVal) return direction === 'asc' ? -1 : 1;
                if (aVal > bVal) return direction === 'asc' ? 1 : -1;
                return 0;
            });
        }
        
        function renderTable(data) {
            var tableDiv = document.getElementById('all-products-table');
            if (!tableDiv) { console.error('Update table: all-products-table not found'); return; }
            var tableHtml = '<table class="brands-main-table"><thead><tr>' +
                '<th onclick="sortTable(\'brand\')" style="cursor: pointer;">' + selectionLabel + ' ↕</th>' +
                '<th onclick="sortTable(\'status\')" style="cursor: pointer;">Status ↕</th>' +
                '<th onclick="sortTable(\'actual_cos\')" style="cursor: pointer;">Actual COS ↕</th>' +
                '<th onclick="sortTable(\'ideal_cos\')" style="cursor: pointer;">COS Target ↕</th>' +
                '<th onclick="sortTable(\'current_roas\')" style="cursor: pointer;">Current ROAS ↕</th>' +
                '<th onclick="sortTable(\'target_roas\')" style="cursor: pointer;">Target ROAS ↕</th>' +
                '<th onclick="sortTable(\'method\')" style="cursor: pointer;">Model Type ↕</th>' +
                '<th onclick="sortTable(\'confidence\')" style="cursor: pointer;">Reliability Score ↕</th>' +
                '</tr></thead><tbody>';
            if (data.length === 0) {
                tableHtml += '<tr><td colspan="8" style="text-align: center; padding: 20px; color: #999;">No brands/products to display</td></tr>';
            } else {
                data.forEach(function(row) {
                    var brand = row.Entity || row.Brand || row['Product Name'] || row.brand || 'Unknown';
                    var ac = parseFloat(row.Actual_COS);
                    var ideal = row._ideal != null ? row._ideal : (parseFloat(row.Ideal_COS)||0);
                    var status = row.Status || 'Unknown';
                    if (!isNaN(ac) && row._ideal != null) {
                        if (ideal <= 0) status = 'Not Profitable';
                        else if (ac > ideal) status = 'Overspender';
                        else if (ac < ideal) status = 'Underspender';
                        else status = 'On Target';
                    }
                    var statusClass = status === 'Overspender' ? 'overspender' : status === 'Underspender' ? 'underspender' : '';
                    var actualCos = (row.Actual_COS != null && !isNaN(row.Actual_COS) && row.Actual_COS !== 0) ? row.Actual_COS.toFixed(2) : (row.Actual_COS === 0 ? '0.00' : 'N/A');
                    var idealVal = (row._ideal != null) ? row._ideal : row.Ideal_COS;
                    var idealCos = (idealVal != null && !isNaN(idealVal) && idealVal !== 0) ? idealVal.toFixed(2) : (idealVal === 0 ? '0.00' : 'N/A');
                    var curRoas = (row.Actual_COS != null && !isNaN(row.Actual_COS) && row.Actual_COS > 0) ? (100/row.Actual_COS).toFixed(2) + 'x' : 'N/A';
                    var tgtRoas = (row._targetRoas != null) ? (row._targetRoas.toFixed(2) + 'x') : ((row.Ideal_COS != null && !isNaN(row.Ideal_COS) && row.Ideal_COS > 0) ? (100/row.Ideal_COS).toFixed(2) + 'x' : 'N/A');
                    var methodUsed = row.COS_Method_Used || row['COS_Method_Used'] || 'Mathematical';
                    var confidence = (row.COS_Confidence_Pct != null && !isNaN(row.COS_Confidence_Pct)) ? row.COS_Confidence_Pct.toFixed(1) : '100.0';
                    tableHtml += '<tr class="'+statusClass+'"><td>'+esc(brand)+'</td><td>'+esc(status)+'</td><td>'+esc(actualCos)+(actualCos!=='N/A'?'%':'')+'</td><td>'+esc(idealCos)+(idealCos!=='N/A'?'%':'')+'</td><td>'+esc(curRoas)+'</td><td>'+esc(tgtRoas)+'</td><td>'+esc(methodUsed)+'</td><td>'+esc(confidence)+'%</td></tr>';
                });
            }
            tableHtml += '</tbody></table>';
            tableDiv.innerHTML = tableHtml;
        }
        
        window.sortTable = function(column) {
            if (currentSortColumn === column) { currentSortDirection = currentSortDirection === 'asc' ? 'desc' : 'asc'; } else { currentSortColumn = column; currentSortDirection = 'asc'; }
            var filtered = filterData(), bm = getMetricsFromInputs(), withC = getDataWithComputed(filtered, bm);
            var sorted = sortData(withC, currentSortColumn, currentSortDirection);
            renderTable(sorted);
        };
        
        window.updateTable = function() {
            var bm = getMetricsFromInputs();
            updateBmTargets(bm);
            var filtered = filterData(), withC = getDataWithComputed(filtered, bm);
            if (currentSortColumn) { withC = sortData(withC, currentSortColumn, currentSortDirection); }
            renderTable(withC);
        };
        
        // Wire Update table button (in case inline onclick is blocked or wrong scope)
        (function(){ var b = document.getElementById('bm-submit'); if (b) b.onclick = function() { if (window.recalcTable) window.recalcTable(); }; })();
        // Wire business-metric inputs so Target Marginal/Paid COS update as the user types (and on change) — no need to rely only on Update table
        (function(){ ['bm-aov','bm-ltv','bm-cogs','bm-shipping','bm-processing','bm-other'].forEach(function(id){ var e=document.getElementById(id); if(e){ var fn=function(){ updateBmTargets(getMetricsFromInputs()); }; e.addEventListener('input',fn); e.addEventListener('change',fn); } }); })();
        
        window.updateTable();
    </script>
</body>
</html>
"""
    
    # Write file
    output_file.write_text(html_content, encoding='utf-8')
    logger.info(f"  ✅ HTML report saved: {output_file.name}")
    
    return output_file


def generate_statistical_methods_report(
    analysis_results: Dict[str, Any],
    client_label: str = "Unknown",
    output_dir: Optional[Path] = None,
    comparison_df: Optional[pd.DataFrame] = None,
) -> Path:
    """
    Generate statistical methods report documenting all methods applied.
    
    Args:
        analysis_results: Results from analyze_historical_data_for_cos_improvement
        client_label: Client name
        output_dir: Output directory (defaults to REPORTS_DIR)
        comparison_df: Optional DataFrame with Mathematical_COS, ML_Optimized_COS, Hybrid_COS,
            Actual_COS, Brand. If provided, adds a "Mathematical vs ML vs Actual" reliability
            comparison when Actual_COS is available.
    
    Returns:
        Path to generated report file
    """
    if output_dir is None:
        output_dir = REPORTS_DIR
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"{client_label.replace(' ', '_')}_Statistical_Methods_Report_{timestamp}.txt"
    
    logger.info(f"  📄 Generating statistical methods report...")
    
    report_lines = []
    report_lines.append("="*80)
    report_lines.append(f"STATISTICAL METHODS REPORT: {client_label}")
    report_lines.append("="*80)
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append("")
    
    # EDA Results
    if 'eda_results' in analysis_results:
        eda = analysis_results['eda_results']
        report_lines.append("="*80)
        report_lines.append("EXPLORATORY DATA ANALYSIS (EDA)")
        report_lines.append("="*80)
        report_lines.append(f"Total Observations: {eda.get('total_observations', 'N/A')}")
        report_lines.append(f"Number of Brands: {eda.get('brands', 'N/A')}")
        if 'relationship_patterns' in eda:
            r = eda['relationship_patterns'].get('correlation', 0)
            report_lines.append(f"Spend-Revenue Correlation: r={r:.4f}, r²={r**2:.4f}")
        if eda.get('date_range'):
            report_lines.append(f"Date range (modeling): {eda['date_range'][0]} to {eda['date_range'][1]}")
            report_lines.append("  Modeling uses this full range to maximize data; it may be wider than the config when using cached data.")
        if eda.get('n_periods') is not None:
            report_lines.append(f"Unique periods (dates): {eda['n_periods']}")
        report_lines.append("")

        # -----------------------------------------------------------------
        # Revenue calculation explanation
        # -----------------------------------------------------------------
        report_lines.append("Revenue Calculation Logic:")
        report_lines.append("  • For each product/date row, revenue is unified from multiple sources to avoid missing values.")
        report_lines.append("  • Ads Conversion Value (USD) is used as the primary revenue when available.")
        report_lines.append("  • When conversion value is missing or zero, revenue is approximated by multiplying the product price by the number of conversions (Price × Conversions).")
        report_lines.append("  • GA4 revenue is used as an override when GA4 contains matching product/date information; GA4 data does not reduce the dataset size.")
        report_lines.append("  • If revenue is still missing after these steps, it is estimated using dataset-wide averages (revenue per conversion, click, or impression).")
        report_lines.append("  • The column 'Revenue Source' in the joined data indicates which method was used for each row.")
        report_lines.append("")
    
    # Global multivariate model results (if available)
    if 'multivariate_model' in analysis_results and analysis_results['multivariate_model']:
        mm = analysis_results['multivariate_model']
        report_lines.append("="*80)
        report_lines.append("GLOBAL PRODUCT-LEVEL MULTIVARIATE MODEL")
        report_lines.append("="*80)
        report_lines.append("")
        best_name = mm.get('best_model_name', 'N/A')
        best_r2 = mm.get('best_model_r2')
        best_mse = mm.get('best_model_mse')
        feature_names = mm.get('feature_names', [])
        target_col = mm.get('target_col', 'N/A')
        report_lines.append(f"Selected Model: {best_name}")
        if best_r2 is not None:
            report_lines.append(f"R²: {best_r2:.4f}")
        if best_mse is not None and best_mse != float('inf'):
            report_lines.append(f"MSE: {best_mse:.2f}")
        report_lines.append(f"Number of features: {len(feature_names)}")
        report_lines.append(f"Target column: {target_col}")
        report_lines.append("")
        if mm.get('tested_models'):
            report_lines.append("Tested models:")
            for tm in mm['tested_models']:
                r2 = tm.get('r2')
                mse = tm.get('mse')
                r2_str = f"{r2:.4f}" if r2 is not None else "N/A"
                mse_str = f"{mse:.2f}" if mse is not None else "N/A"
                report_lines.append(f"  • {tm.get('model_name', 'N/A')}: R² = {r2_str}, MSE = {mse_str}")
            report_lines.append("")

    # Count brands with models
    brands_with_models = 0
    if 'brand_models' in analysis_results:
        brands_with_models = len([b for b, m in analysis_results['brand_models'].items() if m.get('best_model')])
    
    # Brand Models
    if 'brand_models' in analysis_results:
        report_lines.append("="*80)
        report_lines.append("SPEND-REVENUE RELATIONSHIP MODELS")
        report_lines.append("="*80)
        report_lines.append(f"Brands with Selected Models: {brands_with_models}")
        report_lines.append("")
        if brands_with_models == 0:
            n_brands = analysis_results.get('eda_results', {}).get('brands', 'N/A')
            n_obs = analysis_results.get('eda_results', {}).get('total_observations', 'N/A')
            report_lines.append("  ────────────────────────────────────────────────────────────────────────────────")
            report_lines.append("  WHY 0 SELECTED MODELS? (THE JOIN *DID* USE BRANDS)")
            report_lines.append("  ────────────────────────────────────────────────────────────────────────────────")
            report_lines.append("")
            report_lines.append(f"  The join used Option 3 (Date+Brand). Your report shows 'Number of Brands: {n_brands}'")
            report_lines.append(f"  and 'Total Observations: {n_obs}', so Date×Brand aggregation and GA4-by-Brand")
            report_lines.append("  ran correctly. Brands are present in the aggregated data.")
            report_lines.append("")
            report_lines.append("  The reason for 0 selected spend–revenue models is: Spend (Cost from Google Ads)")
            report_lines.append("  is zero or near‑zero in the source. In the Pre‑join EDA, Google Ads 'Cost (USD)'")
            report_lines.append("  and 'Conversion Value (USD)' often show mean 0 and 1 unique value. Option 3")
            report_lines.append("  distributes Ads metrics by (Date, Brand); if Ads Cost is 0, every (Date,Brand)")
            report_lines.append("  gets 0. No spend–revenue relationship can be fitted → 0 selected models.")
            report_lines.append("")
            report_lines.append("  For LIMITED_FIELDS accounts, Actual_COS is still computed from GA4 Revenue when")
            report_lines.append("  Google Ads Conversion Value is zero; brands then appear in the report with 0% Actual_COS.")
            report_lines.append("")
            report_lines.append("  What to check: Pre‑join EDA → Google Ads (Cost (USD), Conversion Value (USD));")
            report_lines.append("  Google Ads query, date range, and Shopping campaign structure; GA4 revenue.")
            report_lines.append("")
        
        for brand, model_results in analysis_results['brand_models'].items():
            report_lines.append(f"\nBRAND: {brand}")
            if model_results.get('best_model'):
                best = model_results['best_model']
                report_lines.append(f"Selected Model: {best['model_type'].upper()} (AIC = {best.get('aic', 'N/A'):.2f})")
                report_lines.append(f"R²: {best.get('r2', 0):.4f}")
            report_lines.append("")
    
    # Reliability Metrics Table
    if 'brand_models' in analysis_results and brands_with_models > 0:
        report_lines.append("")
        report_lines.append("="*80)
        report_lines.append("RELIABILITY METRICS TABLE")
        report_lines.append("="*80)
        report_lines.append("")
        report_lines.append("This table helps assess the reliability of COS calculations for each brand.")
        report_lines.append("Use these metrics to determine confidence in the COS recommendations.")
        report_lines.append("")
        report_lines.append("RELIABILITY SCORING:")
        report_lines.append("  • Reliable (60-100 points): High confidence - R² ≥ 0.50, good sample size, statistically significant")
        report_lines.append("  • Moderate (40-59 points): Medium confidence - R² ≥ 0.30, adequate sample size")
        report_lines.append("  • Low (0-39 points): Low confidence - R² < 0.30 or small sample size")
        report_lines.append("")
        report_lines.append("METRICS EXPLANATION:")
        report_lines.append("  • R² (R-squared): Model fit quality (0-1, higher is better)")
        report_lines.append("    - R² ≥ 0.80: Excellent fit")
        report_lines.append("    - R² ≥ 0.50: Good fit")
        report_lines.append("    - R² ≥ 0.30: Moderate fit")
        report_lines.append("    - R² < 0.30: Poor fit")
        report_lines.append("  • AIC (Akaike Information Criterion): Model selection metric (lower is better)")
        report_lines.append("  • Sample Size (n): Number of observations used for model training")
        report_lines.append("    - n ≥ 20: Excellent (sufficient for robust models)")
        report_lines.append("    - n ≥ 15: Good (adequate for most models)")
        report_lines.append("    - n ≥ 10: Moderate (minimum for reliable models)")
        report_lines.append("    - n ≥ 8: Minimum (acceptable but limited)")
        report_lines.append("  • Reliability Score: Composite score (0-100) based on R², sample size, and statistical significance")
        report_lines.append("")
        report_lines.append("HOW TO EVALUATE:")
        report_lines.append("  • Reliability Score (0–100): R² up to 50 pts (≥0.80→50, ≥0.50→40, ≥0.30→30, ≥0.15→10);")
        report_lines.append("    p-value up to 30 (<0.001→30, <0.01→25, <0.05→20, <0.10→10); n up to 20 (≥20→20, ≥15→15, ≥10→12, ≥8→8).")
        report_lines.append("    Penalty −5 if n<12 and R²>0.90. Category: 60–100=Reliable, 40–59=Moderate, 0–39=Low.")
        report_lines.append("  • Adj.R²: Prefer close to R²; if much lower, model may overfit. Used in the score (min of R², Adj.R²) when available.")
        report_lines.append("  • p-value: <0.05 = statistically significant; <0.01 = strong; <0.001 = very strong.")
        report_lines.append("  • Hld.R² (holdout): >0 = model generalizes to unseen time; <0 or very negative = overfitting or non‑stationarity. Not in the score.")
        report_lines.append("    When Hld.R² < 0, Low_Holdout_Flag is set for Hybrid/ML-Optimized and the blend shifts more toward Mathematical.")
        report_lines.append("  • Hld.MAE: Mean absolute error on holdout (same units as revenue). Lower is better; compare to brand’s typical revenue scale.")
        report_lines.append("  • Resid_mean: Ideally ≈0; large |mean| suggests systematic bias.")
        report_lines.append("  • Resid_std: Smaller is better (in revenue units).")
        report_lines.append("  • Resid_skew: |skew|<≈1 ≈ symmetric; |skew|>1–2 suggests asymmetry or outliers.")
        report_lines.append("  • Norm_p / Norm_reject: p<0.05 (reject=Yes) = residuals not normal; can flag outliers or misspecification.")
        report_lines.append("  • Mathematical (when used): Reliability 0–100 from input quality: margin present→85, COGS override (margin missing)→70, fallback 50% COGS→55. Not from a fitted model.")
        report_lines.append("")
        
        # Collect all brands with models for sorting
        reliability_data = []
        for brand, model_results in analysis_results['brand_models'].items():
            if model_results.get('best_model'):
                best = model_results['best_model']
                model_type = best.get('model_type', 'N/A').upper()
                r2 = best.get('r2', 0)
                aic = best.get('aic', float('inf'))
                
                # Get sample size from model_results
                sample_size = model_results.get('sample_size', 0)
                if sample_size == 0:
                    # Fallback: try to estimate from all_models if available
                    if 'all_models' in model_results and len(model_results['all_models']) > 0:
                        # Sample size should be consistent across all models
                        # We can't directly get it, so use a reasonable estimate
                        sample_size = 10  # Default estimate (minimum for model validation)
                    else:
                        sample_size = 10  # Default estimate
                
                # Calculate reliability score (with adj_r2 when available)
                p_value = best.get('p_value', None)
                adj_r2 = best.get('adj_r2', None)
                reliability_score, reliability_category = calculate_model_reliability_score(
                    r2, p_value, sample_size, adj_r2=adj_r2
                )
                
                reliability_data.append({
                    'brand': brand,
                    'model_type': model_type,
                    'r2': r2,
                    'adj_r2': adj_r2,
                    'aic': aic,
                    'p_value': p_value,
                    'sample_size': sample_size,
                    'reliability_score': reliability_score,
                    'category': reliability_category,
                    'holdout_r2': best.get('holdout_r2'),
                    'holdout_mae': best.get('holdout_mae'),
                    'residual_mean': best.get('residual_mean'),
                    'residual_std': best.get('residual_std'),
                    'residual_skew': best.get('residual_skew'),
                    'normality_p': best.get('normality_p'),
                    'normality_reject': best.get('normality_reject'),
                })
        
        # Sort by reliability score (descending) for better readability
        reliability_data.sort(key=lambda x: x['reliability_score'], reverse=True)
        
        # Main reliability table (extended with Adj.R², p-value, Holdout R², Holdout MAE)
        report_lines.append("  • Adj.R²: Adjusted R²; p-value: F-test (linear from regression, nonlinear from R²); Hld.R²/MAE: time-based holdout when n≥10.")
        report_lines.append("")
        report_lines.append("-" * 160)
        report_lines.append(f"{'Brand':<28} {'Model':<14} {'R²':<7} {'Adj.R²':<7} {'p-value':<8} {'AIC':<10} {'n':<5} {'Score':<6} {'Cat':<14} {'Hld.R²':<8} {'Hld.MAE':<8}")
        report_lines.append("-" * 165)
        
        for data in reliability_data:
            brand_name = (data['brand'] or '')[:26]
            model_type = (data['model_type'] or '')[:12]
            r2_str = f"{data['r2']:.4f}" if isinstance(data['r2'], (int, float)) else "N/A"
            adj = data.get('adj_r2')
            adj_str = f"{adj:.4f}" if isinstance(adj, (int, float)) and not np.isnan(adj) else "—"
            pv = data.get('p_value')
            pv_str = f"{pv:.4f}" if isinstance(pv, (int, float)) and pv is not None and not np.isnan(pv) else "—"
            aic_str = f"{data['aic']:.2f}" if isinstance(data['aic'], (int, float)) and data['aic'] != float('inf') else "N/A"
            try:
                sample_str = str(int(data['sample_size']))
            except (TypeError, ValueError):
                sample_str = "N/A"
            score_str = f"{data['reliability_score']:.1f}"
            category_str = (data['category'] or '')[:6]
            hr2 = data.get('holdout_r2')
            if hr2 is not None and isinstance(hr2, (int, float)) and hr2 < 0:
                category_str = (category_str + " Hld<0").strip()
            adj = data.get('adj_r2')
            if adj is not None and isinstance(adj, (int, float)) and not np.isnan(adj) and adj <= 0:
                category_str = (category_str + " Adj≤0").strip()
            # P2 #24: No holdout (n<10) when Hld.R²/Hld.MAE omitted
            n_val = data.get('sample_size') or 0
            if (hr2 is None and data.get('holdout_mae') is None) and n_val < 10:
                category_str = (category_str + " NoHld").strip()
            category_str = category_str[:14]
            hr2_str = f"{hr2:.4f}" if isinstance(hr2, (int, float)) and hr2 is not None else "—"
            hmae = data.get('holdout_mae')
            hmae_str = f"{hmae:.2f}" if isinstance(hmae, (int, float)) and hmae is not None else "—"
            report_lines.append(f"{brand_name:<28} {model_type:<14} {r2_str:<7} {adj_str:<7} {pv_str:<8} {aic_str:<10} {sample_str:<5} {score_str:<6} {category_str:<14} {hr2_str:<8} {hmae_str:<8}")
        
        report_lines.append("-" * 160)
        report_lines.append("")
        
        # RESIDUAL CHECKS
        report_lines.append("RESIDUAL CHECKS (on training/fit data):")
        report_lines.append("  mean=residual mean, std=residual std, skew=residual skewness; normality: Shapiro p-value, reject=True if p<0.05.")
        report_lines.append("-" * 100)
        report_lines.append(f"{'Brand':<28} {'Resid_mean':<12} {'Resid_std':<12} {'Resid_skew':<10} {'Norm_p':<10} {'Norm_reject':<10}")
        report_lines.append("-" * 100)
        for data in reliability_data:
            brand_name = (data['brand'] or '')[:26]
            rm = data.get('residual_mean')
            rm_str = f"{rm:.4f}" if isinstance(rm, (int, float)) else "—"
            rstd = data.get('residual_std')
            rstd_str = f"{rstd:.4f}" if isinstance(rstd, (int, float)) else "—"
            rsk = data.get('residual_skew')
            rsk_str = f"{rsk:.3f}" if isinstance(rsk, (int, float)) and not (isinstance(rsk, float) and np.isnan(rsk)) else "—"
            np_ = data.get('normality_p')
            np_str = f"{np_:.4f}" if isinstance(np_, (int, float)) and np_ is not None else "—"
            nrej = data.get('normality_reject')
            nrej_str = "Yes" if nrej is True else ("No" if nrej is False else "—")
            report_lines.append(f"{brand_name:<28} {rm_str:<12} {rstd_str:<12} {rsk_str:<10} {np_str:<10} {nrej_str:<10}")
        report_lines.append("-" * 100)
        report_lines.append("")
        
        # Summary statistics
        if reliability_data:
            scores = [d['reliability_score'] for d in reliability_data if isinstance(d['reliability_score'], (int, float))]
            r2_values = [d['r2'] for d in reliability_data if isinstance(d['r2'], (int, float))]
            
            report_lines.append("SUMMARY STATISTICS:")
            report_lines.append(f"  • Total Brands with Models: {len(reliability_data)}")
            if scores:
                report_lines.append(f"  • Average Reliability Score: {np.mean(scores):.1f}")
                report_lines.append(f"  • Median Reliability Score: {np.median(scores):.1f}")
                report_lines.append(f"  • Min Reliability Score: {min(scores):.1f}")
                report_lines.append(f"  • Max Reliability Score: {max(scores):.1f}")
            if r2_values:
                report_lines.append(f"  • Average R²: {np.mean(r2_values):.4f}")
                report_lines.append(f"  • Median R²: {np.median(r2_values):.4f}")
                report_lines.append(f"  • Min R²: {min(r2_values):.4f}")
                report_lines.append(f"  • Max R²: {max(r2_values):.4f}")
            
            # Count by category
            category_counts = {}
            for d in reliability_data:
                cat = d['category']
                category_counts[cat] = category_counts.get(cat, 0) + 1
            
            report_lines.append("")
            report_lines.append("RELIABILITY DISTRIBUTION:")
            for cat in ['Reliable', 'Moderate', 'Low']:
                count = category_counts.get(cat, 0)
                pct = (count / len(reliability_data)) * 100 if reliability_data else 0
                report_lines.append(f"  • {cat}: {count} brands ({pct:.1f}%)")
            report_lines.append("")
        else:
            report_lines.append("No reliability metrics available (no brands with valid models).")
            report_lines.append("")
        
        # RELIABILITY IMPROVEMENT RECOMMENDATIONS AND NOTES
        report_lines.append("="*80)
        report_lines.append("RELIABILITY IMPROVEMENT RECOMMENDATIONS AND NOTES")
        report_lines.append("="*80)
        report_lines.append("")
        report_lines.append("  • P-value: Linear from linregress; quadratic and nonlinear from F-test (R², n, p).")
        report_lines.append("    Used in the 'Statistical significance' component (up to 30 points) of the reliability score.")
        report_lines.append("  • Adjusted R²: 1 - (1-R²)(n-1)/(n-p-1); used in reliability when lower than R² to reduce overfitting reward.")
        report_lines.append("    When Adj.R² ≤ 0: model is rejected for ML/Hybrid (Mathematical-only); 'Adj≤0' in Cat; COS_Method_Used = 'Mathematical (model rejected, Adj.R²≤0)'.")
        report_lines.append("  • COS method selection (automated for all clients/brands): Rely on model when Hld.R²>0 → ML-Optimized or Hybrid.")
        report_lines.append("    Mathematical-only: no valid model, n<12, Adj.R²≤0, or ml_confidence<0.30. Use cautiously when Hld.R²<0 or |Resid_skew|>2 or Norm_reject:")
        report_lines.append("    never assign ML-Optimized; assign Hybrid (blend shifted toward Math) or Mathematical. Hld.R²<-1: stronger shift to Math in Hybrid.")
        eda = analysis_results.get('eda_results', {})
        report_lines.append("  • Seasonality: prepare_historical_data adds month, month_sin, month_cos (Fourier), and")
        report_lines.append("    revenue_deseason/spend_deseason. Deseasonalized series are used when all values > 0.")
        if eda.get('date_range'):
            report_lines.append(f"    Date range: {eda['date_range'][0]} to {eda['date_range'][1]}.")
        report_lines.append("  • Modeling uses the full date range available in the joined data to maximize data; it may be wider than the config when using cached data.")
        report_lines.append("    (P2 #22) Modeling start can be earlier than the current fetch window when using cached joined data (extended by joined/cache pipeline).")
        report_lines.append("  • Time-based holdout: When n≥10 and Date available, 80/20 train/test; Hld.R² and Hld.MAE in table. When n<10: no holdout (Hld.R²/MAE omitted; 'NoHld' in Cat).")
        report_lines.append("  • Overfitting: Validation rejects n<5 & R²>0.95. Penalty of 5 when n<12 and R²>0.90.")
        report_lines.append("    If n<12 and R²>0.90: Mathematical-only (no valid model for ML/Hybrid).")
        overfit_review = [d for d in reliability_data if (d.get('sample_size') or 0) < 12 and isinstance(d.get('r2'), (int, float)) and d['r2'] > 0.85] if reliability_data else []
        if overfit_review:
            report_lines.append("    Brands to review (n<12 and R²>0.85) — Mathematical-only due to small n and very high R²:")
            for d in overfit_review:
                report_lines.append(f"      - {d['brand']} (n={int(d.get('sample_size', 0))}, R²={d['r2']:.2f})")
        report_lines.append("  • Residuals: mean, std, skew, and Shapiro normality (p, reject) reported in RESIDUAL CHECKS table.")
        # P2 #23: Caution for high |Resid_skew| or Norm_reject
        caution_review = [d for d in (reliability_data or []) if d.get('normality_reject') is True or (isinstance(d.get('residual_skew'), (int, float)) and abs(d['residual_skew']) > 2)]
        if caution_review:
            report_lines.append("    Brands to review (residual Caution: Norm_reject or |Resid_skew|>2):")
            for d in caution_review[:15]:
                rsk = d.get('residual_skew')
                rsk_str = f"{rsk:.2f}" if isinstance(rsk, (int, float)) else "—"
                report_lines.append(f"      - {d['brand']} (Resid_skew={rsk_str}, Norm_reject={d.get('normality_reject', False)})")
        report_lines.append("")
        logger.info("  📋 Reliability: p_value (all models), adj_r2, holdout, residuals, seasonality in report.")
    
    # MATHEMATICAL vs ML vs ACTUAL (reliability comparison when Actual_COS exists)
    if comparison_df is not None and not comparison_df.empty:
        req = ['Mathematical_COS', 'ML_Optimized_COS', 'Hybrid_COS', 'Actual_COS']
        has_all = all(c in comparison_df.columns for c in req)
        brand_col = 'Brand' if 'Brand' in comparison_df.columns else ('Entity' if 'Entity' in comparison_df.columns else None)
        if has_all and brand_col:
            ac = pd.to_numeric(comparison_df['Actual_COS'], errors='coerce')
            valid = ac.notna() & (ac > 0)
            n_valid = int(valid.sum())
            n_with_cos = int(ac.notna().sum())  # brands with Actual_COS computed (including 0%)
            if n_valid > 0:
                df = comparison_df.loc[valid].copy()
                df['_ac'] = pd.to_numeric(df['Actual_COS'], errors='coerce')
                df['MAE_math'] = (pd.to_numeric(df['Mathematical_COS'], errors='coerce').fillna(0) - df['_ac']).abs()
                df['MAE_ml'] = (pd.to_numeric(df['ML_Optimized_COS'], errors='coerce').fillna(0) - df['_ac']).abs()
                df['MAE_hybrid'] = (pd.to_numeric(df['Hybrid_COS'], errors='coerce').fillna(0) - df['_ac']).abs()

                report_lines.append("")
                report_lines.append("="*80)
                report_lines.append("MATHEMATICAL vs ML vs ACTUAL COS (RELIABILITY COMPARISON)")
                report_lines.append("="*80)
                report_lines.append("")
                report_lines.append("  This section measures how close each method (Mathematical, ML-Optimized, Hybrid)")
                report_lines.append("  is to Actual_COS (observed spend/revenue) when Actual_COS is available. It complements")
                report_lines.append("  the Mathematical 'reliability' (85/70/55 from input quality); here we measure empirical")
                report_lines.append("  accuracy vs. the legacy tool's real-world benchmark (Actual COS).")
                report_lines.append("")
                report_lines.append(f"  Brands with valid Actual_COS: {n_valid} (of {len(comparison_df)})")
                report_lines.append("")

                for name, mae_col in [('Mathematical', 'MAE_math'), ('ML-Optimized', 'MAE_ml'), ('Hybrid', 'MAE_hybrid')]:
                    m = df[mae_col]
                    report_lines.append(f"  {name}:")
                    report_lines.append(f"     Mean |error| (pp): {m.mean():.2f}")
                    report_lines.append(f"     Median |error| (pp): {m.median():.2f}")
                    report_lines.append(f"     % within 5 pp of Actual: {(m <= 5).sum() / len(m) * 100:.1f}%")
                    report_lines.append(f"     % within 10 pp of Actual: {(m <= 10).sum() / len(m) * 100:.1f}%")
                    report_lines.append(f"     % within 20 pp of Actual: {(m <= 20).sum() / len(m) * 100:.1f}%")
                    report_lines.append("")

                bm = analysis_results.get('brand_models', {})
                has_model = df[brand_col].astype(str).map(lambda b: bool(bm.get(b, {}).get('best_model')))
                n_model = int(has_model.sum())
                if n_model > 0:
                    sub = df.loc[has_model]
                    ml_beat = (sub['MAE_ml'] < sub['MAE_math']).sum()
                    hy_beat = (sub['MAE_hybrid'] < sub['MAE_math']).sum()
                    report_lines.append("  When a spend–revenue model exists (ML or Hybrid can be used):")
                    report_lines.append(f"     ML-Optimized closer to Actual than Mathematical: {int(ml_beat)} of {n_model} brands")
                    report_lines.append(f"     Hybrid closer to Actual than Mathematical: {int(hy_beat)} of {n_model} brands")
                    report_lines.append("")
                report_lines.append("  Interpretation: Higher % within 5/10 pp and 'closer to Actual' indicate better")
                report_lines.append("  reliability vs. the legacy Mathematical-only tool. When all are Mathematical-only")
                report_lines.append("  (0 models), only Mathematical metrics above apply.")
                report_lines.append("")
            else:
                report_lines.append("")
                report_lines.append("="*80)
                report_lines.append("MATHEMATICAL vs ML vs ACTUAL COS (RELIABILITY COMPARISON)")
                report_lines.append("="*80)
                report_lines.append("")
                if n_with_cos > 0:
                    report_lines.append("  Actual_COS was computed for {} brand(s) (e.g. from GA4 Revenue fallback when Google Ads"
                        " Conversion Value is zero). All values are 0% because Google Ads Cost is zero for this account."
                        " No spend–revenue relationship could be fitted, so the reliability comparison vs. Mathematical/ML/Hybrid"
                        " is not computed.".format(n_with_cos))
                else:
                    report_lines.append("  Not computed: no brands with valid Actual_COS (need non-zero spend and revenue).")
                report_lines.append("")
    
    # When no EDA and no models: explain likely cause (empty historical, missing spend/revenue)
    if 'eda_results' not in analysis_results:
        report_lines.append("")
        report_lines.append("="*80)
        report_lines.append("NO EDA OR SPEND–REVENUE MODELS")
        report_lines.append("="*80)
        report_lines.append("")
        report_lines.append("  No exploratory data analysis or spend–revenue models were produced.")
        report_lines.append("  Common causes:")
        report_lines.append("  • Historical data was empty (0 rows with valid Brand+Date). This can happen when")
        report_lines.append("    the joined/aggregated data has no usable brand (e.g. all-null brand from a bad")
        report_lines.append("    or stale joined cache). See Console for \"Prepared 0 rows for modeling\" and")
        report_lines.append("    \"Brand column 'brand' has no non-null values\".")
        report_lines.append("  • Spend or revenue columns could not be identified in the prepared data.")
        report_lines.append("  Re-run after invalidating the joined cache (or ensure a fresh Option 3 join)")
        report_lines.append("  so that GMC brand is carried through. See Pre-Join EDA and Console Log for details.")
        report_lines.append("")
    
    # ROOT CAUSE when Brands with Selected Models = 0: zero spend/revenue in source (Ads)
    if brands_with_models == 0:
        report_lines.append("")
        report_lines.append("="*80)
        report_lines.append("ROOT CAUSE: ZERO SPEND / REVENUE IN SOURCE (leads to empty models)")
        report_lines.append("="*80)
        report_lines.append("")
        report_lines.append("  Brands with Selected Models = 0 and Spend–Revenue Correlation r ≈ 0. The usual cause is")
        report_lines.append("  zero or near-zero Cost (USD) and Conversion Value (USD) in the Google Ads source.")
        report_lines.append("")
        report_lines.append("  • Check the Pre-join EDA (section 2. GOOGLE ADS): if 'Cost (USD)' and 'Conversion Value")
        report_lines.append("    (USD)' show all zeros (mean 0, unique 1), the COS pipeline cannot fit spend–revenue")
        report_lines.append("    models. Option 3 (Date+Brand) uses Ads for spend; if Ads has no spend, you get N/A.")
        report_lines.append("  • For LIMITED_FIELDS accounts, Actual_COS is still computed from GA4 Revenue when")
        report_lines.append("    Google Ads Conversion Value is zero; brands appear in the report with 0% Actual_COS.")
        report_lines.append("  • Next steps: (1) Verify the Google Ads account has Shopping spend in the date range;")
        report_lines.append("    (2) Ensure the API returns cost_micros and conversions_value (see GAQL and Console);")
        report_lines.append("    (3) Use --cache to try cached data that had non-zero Ads, or run with fresh fetch")
        report_lines.append("    (default) after confirming the Ads query and date range. Product Title with 1 unique")
        report_lines.append("    is OK; the blocker for fitting models is zero spend/revenue from Google Ads.")
        report_lines.append("")
    
    # NO VALID MODEL and N/A ACTUAL COS (always in txt report)
    report_lines.append("")
    report_lines.append("="*80)
    report_lines.append("NO VALID MODEL AND N/A ACTUAL COS")
    report_lines.append("="*80)
    report_lines.append("")
    report_lines.append("  • No valid model: Brands with no selected spend–revenue model use Mathematical COS only. They appear")
    report_lines.append("    in the Excel COS Analysis sheet and in this Statistical Methods report.")
    report_lines.append("  • N/A Actual COS: Zero revenue or missing spend/revenue; Actual_COS cannot be computed (NaN). They appear")
    report_lines.append("    in the Excel COS Analysis sheet and in the Console Log; they are excluded from the HTML report main table.")
    report_lines.append("    Note: For LIMITED_FIELDS accounts, Actual_COS is computed from GA4 Revenue (even when Google Ads Cost=0),")
    report_lines.append("    so brands may have Actual_COS = 0% (not N/A) and appear in the HTML report.")
    report_lines.append("  • Unmatched = post-aggregation rows with #N/A (Missing Brand). Excluded (no brand) = row-level with")
    report_lines.append("    missing/empty brand that aggregate into Unmatched. See Console for 'Excluded (no brand): X rows' summary.")
    report_lines.append("  • Revenue column: After joining, a unified revenue value is created: it uses Google Ads Conversion Value (USD) when available; if")
    report_lines.append("    that value is missing or zero, revenue is estimated by multiplying the product price from GMC (price.value) by the number")
    report_lines.append("    of conversions from Google Ads. For product/date combinations present in the GA4 dataset, this unified revenue is overridden")
    report_lines.append("    by the GA4 revenue. GA4 is not joined directly, so the dataset size remains unchanged.")
    report_lines.append("")
    # P2 #18–19: Brands with no model summary; brands with n<8
    report_lines.append("  • Mathematical-only (no valid model): brands that use Mathematical because no spend–revenue model was")
    report_lines.append("    selected. Common reasons: R²<0.15, n<8, slope rejected, Adj.R²≤0. See RELIABILITY IMPROVEMENT RECOMMENDATIONS.")
    eda = analysis_results.get('eda_results', {})
    ss = eda.get('sample_sizes', {})
    n_lt_8 = ss.get('brands_with_n_lt_8', 0)
    list_lt_8 = ss.get('brands_with_n_lt_8_list', [])
    detail_lt_8 = ss.get('brands_with_n_lt_8_detail', [])
    if n_lt_8 and n_lt_8 > 0:
        names_part = ', '.join(str(b) for b in list_lt_8[:20]) + ('...' if len(list_lt_8) > 20 else '')
        if detail_lt_8:
            examples = ', '.join(f"{b} (n={n})" for b, n in detail_lt_8[:10])
            report_lines.append(f"  • Brands with n<8 (excluded from model testing): {n_lt_8}. Examples: {examples}{'...' if len(detail_lt_8) > 10 else ''}")
        else:
            report_lines.append(f"  • Brands with n<8 (excluded from model testing): {n_lt_8}. Names: {names_part}")
    report_lines.append("")
    
    # Write file
    output_file.write_text("\n".join(report_lines), encoding='utf-8')
    logger.info(f"  ✅ Statistical methods report saved: {output_file.name}")
    logger.info(f"      • Includes Adj.R², p-value, Hld.R²/MAE, RESIDUAL CHECKS, RELIABILITY IMPROVEMENT RECOMMENDATIONS")
    
    return output_file


def compute_comparison_df_with_ideal_cos(
    aggregated_df: pd.DataFrame,
    margin_data: pd.DataFrame,
    business_metrics: Dict[str, Any],
    analysis_results: Dict[str, Any],
    client_label: str = "Unknown",
) -> pd.DataFrame:
    """Merge margin, compute Mathematical/ML/Hybrid/Ideal COS. Returns comparison_df."""
    _lab = 'Entity' if 'Entity' in aggregated_df.columns else 'Brand'
    logger.info(f"  📊 Aggregated DataFrame info:")
    logger.info(f"     • Rows: {len(aggregated_df)}")
    logger.info(f"     • Columns: {list(aggregated_df.columns)[:15]}")
    if _lab in aggregated_df.columns:
        logger.info(f"     • Entities: {aggregated_df[_lab].nunique()}")
        logger.info(f"     • Sample: {aggregated_df[_lab].head(3).tolist()}")

    if not margin_data.empty and 'Brand' in aggregated_df.columns:
        if 'Margin_Pct' not in margin_data.columns:
            logger.error(f"  ❌ margin_data missing 'Margin_Pct' column")
            comparison_df = aggregated_df.copy()
            comparison_df['Margin_Pct'] = np.nan
            comparison_df['Ideal_COS'] = 0
            comparison_df['Actual_COS'] = 0
            comparison_df['Low_Holdout_Flag'] = False
        else:
            aggregated_df = aggregated_df.copy()
            aggregated_df['Brand_Normalized'] = aggregated_df['Brand'].astype(str).str.strip().str.lower()
            margin_data = margin_data.copy()
            margin_data['Brand_Normalized'] = margin_data['Brand'].astype(str).str.strip().str.lower()
            margin_cols = [c for c in ['Brand_Normalized', 'Margin_Pct'] if c in margin_data.columns]
            comparison_df = aggregated_df.merge(margin_data[margin_cols], on='Brand_Normalized', how='left')
            if 'Brand_Normalized' in comparison_df.columns:
                comparison_df = comparison_df.drop('Brand_Normalized', axis=1)
        if 'Margin_Pct' not in comparison_df.columns:
            comparison_df['Margin_Pct'] = np.nan

        logger.info(f"  ✅ Merged margin: {comparison_df['Margin_Pct'].notna().sum()} brands have margin")
        brand_models = analysis_results.get('brand_models', {})

        comparison_df['Mathematical_COS'] = comparison_df.apply(
            lambda row: _ideal_cos_for_row(row, business_metrics)
            if (pd.notna(row.get('Margin_Pct')) or (business_metrics.get('cogs_pct') is not None))
            else 0,
            axis=1
        )
        comparison_df['ML_Optimized_COS'] = 0.0
        comparison_df['ML_Confidence'] = 0.0
        comparison_df['ML_Method'] = 'None'
        comparison_df['Hybrid_COS'] = 0.0
        comparison_df['Ideal_COS'] = 0.0
        comparison_df['COS_Method_Used'] = 'Mathematical'
        comparison_df['COS_Confidence_Pct'] = 100.0
        comparison_df['Low_Holdout_Flag'] = False

        spend_col = next((c for c in comparison_df.columns if c == 'Cost (USD)' or 'Cost (USD)' in str(c)), None) or next((c for c in comparison_df.columns if 'cost' in c.lower() or 'spend' in c.lower()), None)
        
        # Revenue column selection using unified Revenue (USD) if available.
        # Priority: Revenue (USD) > Conversion Value (USD) > GA4 Revenue > generic fallback.
        revenue_col = None
        revenue_source = None

        # 1. Prefer 'Revenue (USD)' if exists and has non-zero total
        unified_rev_col = next((c for c in comparison_df.columns if c == 'Revenue (USD)' or 'Revenue (USD)' in str(c)), None)
        if unified_rev_col and unified_rev_col in comparison_df.columns:
            total_rev = pd.to_numeric(comparison_df[unified_rev_col], errors='coerce').fillna(0).sum()
            if total_rev > 0:
                revenue_col = unified_rev_col
                revenue_source = 'Unified Revenue (Ads + Price×Conversions + GA4 override)'
                logger.info(f"  ✅ Using unified Revenue (USD) for Actual_COS calculation")
                logger.info(f"     • Total Revenue: ${total_rev:,.2f}")

        # 2. Fallback to Google Ads Conversion Value if unified revenue not found or zero
        if revenue_col is None:
            conv_value_col = next((c for c in comparison_df.columns if c == 'Conversion Value (USD)' or 'Conversion Value (USD)' in str(c)), None)
            if conv_value_col and conv_value_col in comparison_df.columns:
                conv_value_total = pd.to_numeric(comparison_df[conv_value_col], errors='coerce').fillna(0).sum()
                if conv_value_total > 0:
                    revenue_col = conv_value_col
                    revenue_source = 'Google Ads Conversion Value'
                    logger.info(f"  ✅ Using Google Ads Conversion Value (USD) for Actual_COS calculation")
                    logger.info(f"     • Total Conversion Value: ${conv_value_total:,.2f}")
                else:
                    logger.warning(f"  ⚠️  Google Ads Conversion Value (USD) is zero (total: ${conv_value_total:,.2f})")

        # 3. Fallback to GA4 Revenue if conversion value is zero or unavailable
        if revenue_col is None:
            ga4_revenue_col = next((c for c in comparison_df.columns if c == 'GA4 Revenue'), None)
            if ga4_revenue_col and ga4_revenue_col in comparison_df.columns:
                ga4_revenue_total = pd.to_numeric(comparison_df[ga4_revenue_col], errors='coerce').fillna(0).sum()
                if ga4_revenue_total > 0:
                    revenue_col = ga4_revenue_col
                    revenue_source = 'GA4 Revenue'
                    logger.info(f"  ✅ Using GA4 Revenue for Actual_COS calculation")
                    logger.info(f"     • GA4 Revenue total: ${ga4_revenue_total:,.2f}")
                else:
                    logger.warning(f"  ⚠️  GA4 Revenue is zero (total: ${ga4_revenue_total:,.2f}) - cannot calculate Actual_COS")

        # 4. As last resort, use any column containing 'revenue' or 'conversion value'
        if revenue_col is None:
            fallback_col = next((c for c in comparison_df.columns if 'revenue' in c.lower() or 'conversion value' in c.lower()), None)
            if fallback_col:
                revenue_col = fallback_col
                revenue_source = f'Fallback ({fallback_col})'
                total_fallback = pd.to_numeric(comparison_df[fallback_col], errors='coerce').fillna(0).sum()
                logger.info(f"  ✅ Using fallback revenue column: {fallback_col} (total: ${total_fallback:,.2f})")

        if spend_col and revenue_col:
            spend_total = pd.to_numeric(comparison_df[spend_col], errors='coerce').fillna(0).sum()
            revenue_total = pd.to_numeric(comparison_df[revenue_col], errors='coerce').fillna(0).sum()
            
            logger.info(f"  📊 Actual_COS Calculation Details:")
            logger.info(f"     • Spend Column: {spend_col}")
            logger.info(f"     • Revenue Column: {revenue_col} ({revenue_source})")
            logger.info(f"     • Total Spend: ${spend_total:,.2f}")
            logger.info(f"     • Total Revenue: ${revenue_total:,.2f}")
            
            comparison_df['Actual_COS'] = (pd.to_numeric(comparison_df[spend_col], errors='coerce') / pd.to_numeric(comparison_df[revenue_col], errors='coerce').replace(0, np.nan)) * 100
            
            # Log Actual_COS statistics
            valid_cos = comparison_df['Actual_COS'].notna() & (comparison_df['Actual_COS'] != np.inf)
            na_cos = comparison_df['Actual_COS'].isna().sum()
            zero_cos = (comparison_df['Actual_COS'] == 0).sum()
            
            if valid_cos.sum() > 0:
                logger.info(f"  ✅ Calculated Actual_COS for {valid_cos.sum()} brands")
                logger.info(f"     • Valid Actual_COS range: {comparison_df.loc[valid_cos, 'Actual_COS'].min():.2f}% to {comparison_df.loc[valid_cos, 'Actual_COS'].max():.2f}%")
                logger.info(f"     • Mean Actual_COS: {comparison_df.loc[valid_cos, 'Actual_COS'].mean():.2f}%")
            else:
                logger.warning(f"  ⚠️  No valid Actual_COS calculated (all NaN or Inf)")
                logger.warning(f"     • This may be due to zero spend or zero revenue for all brands")
            
            logger.info(f"  📊 Actual_COS Summary:")
            logger.info(f"     • Valid Actual_COS: {valid_cos.sum()} brands")
            logger.info(f"     • N/A Actual_COS (zero revenue/missing): {na_cos} brands")
            logger.info(f"     • Zero Actual_COS: {zero_cos} brands")
            
            if revenue_source and "GA4 Revenue" in revenue_source:
                logger.info(f"  ⚠️  IMPORTANT: Actual_COS calculated using GA4 Revenue instead of Google Ads Conversion Value")
                logger.info(f"     • Revenue Source: {revenue_source}")
                logger.info(f"     • Reason: Google Ads Conversion Value (USD) was zero or unavailable")
                logger.info(f"     • Impact: Actual_COS values may differ from Google Ads attribution")
                logger.info(f"     • Note: GA4 Revenue represents actual purchase revenue, not Google Ads attributed revenue")
        else:
            comparison_df['Actual_COS'] = 0
            if not spend_col:
                logger.warning(f"  ⚠️  Spend column not found - Actual_COS set to 0")
            if not revenue_col:
                logger.warning(f"  ⚠️  Revenue column not found - Actual_COS set to 0")

        for idx, row in comparison_df.iterrows():
            brand_name = str(row.get('Brand', ''))
            if brand_name in brand_models and brand_models[brand_name].get('best_model'):
                bm = brand_models[brand_name]
                curr_s = pd.to_numeric(row.get(spend_col, 0), errors='coerce') if spend_col else 0
                curr_r = pd.to_numeric(row.get(revenue_col, 0), errors='coerce') if revenue_col else 0
                ml_cos, ml_conf, ml_meth = calculate_ml_optimized_cos_target(bm, curr_s, curr_r, row.get('Margin_Pct', 0))
                comparison_df.at[idx, 'ML_Optimized_COS'] = ml_cos
                comparison_df.at[idx, 'ML_Confidence'] = ml_conf
                comparison_df.at[idx, 'ML_Method'] = ml_meth
                math_cos = comparison_df.at[idx, 'Mathematical_COS']
                h_r2 = bm.get('best_model', {}).get('holdout_r2')
                rsk, nrej = bm.get('best_model', {}).get('residual_skew'), bm.get('best_model', {}).get('normality_reject')
                res_caut = (isinstance(rsk, (int, float)) and not np.isnan(rsk) and abs(rsk) > 2) or (nrej is True)
                has_m = pd.notna(row.get('Margin_Pct'))
                cogs_ov = (not has_m) and (business_metrics.get('cogs_pct') is not None)
                math_rel = compute_mathematical_reliability(has_m, cogs_ov)
                comparison_df.at[idx, 'Hybrid_COS'] = calculate_hybrid_cos_target(math_cos, ml_cos, ml_conf, holdout_r2=h_r2, math_reliability=math_rel, residual_caution=res_caut)

        for idx, row in comparison_df.iterrows():
            brand_name = str(row.get('Brand', ''))
            best_m = brand_models.get(brand_name, {}).get('best_model')
            adj_r2 = best_m.get('adj_r2') if best_m else None
            adj_rej = adj_r2 is not None and isinstance(adj_r2, (int, float)) and not np.isnan(adj_r2) and adj_r2 <= 0
            has_valid = (brand_name in brand_models and bool(best_m) and not adj_rej)
            sample_sz = brand_models.get(brand_name, {}).get('sample_size')
            h_r2 = brand_models.get(brand_name, {}).get('best_model', {}).get('holdout_r2')
            has_m = pd.notna(row.get('Margin_Pct'))
            cogs_ov = (not has_m) and (business_metrics.get('cogs_pct') is not None)
            rsk = best_m.get('residual_skew') if best_m else None
            nrej = best_m.get('normality_reject') if best_m else None
            res_caut = (isinstance(rsk, (int, float)) and not np.isnan(rsk) and abs(rsk) > 2) or (nrej is True)
            best_cos, method_name, conf_pct = select_best_cos_method_per_brand(
                brand_name=brand_name, mathematical_cos=row.get('Mathematical_COS', 0), ml_cos=row.get('ML_Optimized_COS', 0),
                ml_confidence=row.get('ML_Confidence', 0), ml_method=row.get('ML_Method', 'None'),
                actual_cos=row.get('Actual_COS', 0), has_valid_model=has_valid, sample_size=sample_sz, holdout_r2=h_r2,
                has_margin=has_m, using_cogs_override=cogs_ov, residual_caution=res_caut
            )
            if adj_rej and method_name == "Mathematical":
                method_name = "Mathematical (model rejected, Adj.R²≤0)"
            comparison_df.at[idx, 'Ideal_COS'] = best_cos
            comparison_df.at[idx, 'COS_Method_Used'] = method_name
            comparison_df.at[idx, 'COS_Confidence_Pct'] = conf_pct
            if ("Hybrid" in method_name or "ML-Optimized" in method_name) and h_r2 is not None and h_r2 < 0:
                comparison_df.at[idx, 'Low_Holdout_Flag'] = True

        logger.info(f"  ✅ Ideal_COS for {(comparison_df['Ideal_COS'].notna() & (comparison_df['Ideal_COS'] > 0)).sum()} brands")
    else:
        logger.warning(f"  ⚠️  Margin empty or Brand missing in aggregated_df")
        comparison_df = aggregated_df.copy()
        comparison_df['Ideal_COS'] = 0
        comparison_df['Actual_COS'] = 0
        comparison_df['Low_Holdout_Flag'] = False

    # Attach n_observations per brand (from EDA, valid spend/revenue counts). Same definition as modeling (n≥8 to attempt model). Used for HTML min-observations filter.
    _obs = analysis_results.get('eda_results', {}) or {}
    _obs_map = _obs.get('observations_per_brand') or {}
    _bc = 'Brand' if 'Brand' in comparison_df.columns else ('Entity' if 'Entity' in comparison_df.columns else None)
    if _bc and _obs_map:
        comparison_df['n_observations'] = comparison_df[_bc].astype(str).str.strip().map(_obs_map)
    else:
        comparison_df['n_observations'] = np.nan
    return comparison_df


def build_brand_weekly_for_html(joined_df: pd.DataFrame, final_df: pd.DataFrame, client_label: str = "Unknown") -> Optional[pd.DataFrame]:
    """Build Entity x Week series for HTML time chart. Returns None if not possible."""
    brand_col = 'Brand' if 'Brand' in joined_df.columns else ('brand' if 'brand' in joined_df.columns else None)
    entity_col = brand_col if brand_col else (next((c for c in ['Product Name', 'Product Title', 'Normalized_Product_Name'] if c in joined_df.columns and (joined_df[c].notna() & (joined_df[c].astype(str).str.strip() != '')).any()), None) or brand_col)
    if not entity_col or 'Date' not in joined_df.columns or 'Cost (USD)' not in joined_df.columns:
        return None
    rev_col = 'Conversion Value (USD)' if 'Conversion Value (USD)' in joined_df.columns else ('GA4 Revenue' if 'GA4 Revenue' in joined_df.columns else None)
    if not rev_col:
        return None
    j = joined_df.copy()
    if brand_col:
        j = j[j[brand_col].astype(str) != UNMATCHED_BRAND_LABEL]
    j['_dt'] = pd.to_datetime(j['Date'], errors='coerce')
    j = j.dropna(subset=['_dt'])
    j['_Week'] = j['_dt'].dt.to_period('W').dt.start_time
    g = j.groupby([entity_col, '_Week'], as_index=False).agg({'Cost (USD)': 'sum', rev_col: 'sum'})
    g['Actual_COS'] = np.where(g[rev_col] > 0, 100.0 * g['Cost (USD)'] / g[rev_col], np.nan)
    g = g.rename(columns={entity_col: 'Entity', '_Week': 'Week'})
    if 'Entity' in final_df.columns and 'Ideal_COS' in final_df.columns:
        g = g.merge(final_df[['Entity', 'Ideal_COS']].drop_duplicates('Entity'), on='Entity', how='left')
    elif 'Brand' in final_df.columns and 'Ideal_COS' in final_df.columns:
        g = g.merge(final_df[['Brand', 'Ideal_COS']].drop_duplicates('Brand'), left_on='Entity', right_on='Brand', how='left')
    g['Target_COS'] = g.get('Ideal_COS', np.nan)
    g['Brand'] = g['Entity']
    g['WeekStr'] = pd.to_datetime(g['Week']).dt.strftime('%Y-%m-%d')
    out = g[['Brand', 'WeekStr', 'Actual_COS', 'Target_COS']].copy()
    return None if out.empty else out


# ============================================================================
# RUN COS PIPELINE FROM PRE-FETCHED DATA (for R-script / EDA_5CLIENTS_STANDALONE_R integration)
# ============================================================================

def run_cos_pipeline_from_data(
    client_name: str,
    gmc_df: pd.DataFrame,
    googleads_df: pd.DataFrame,
    ga4_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    margin_data: pd.DataFrame,
    business_metrics: Dict[str, Any],
    use_cache: bool = True,
    log_file: Optional[Path] = None,
    pre_join_eda_path: Optional[Path] = None,
    ga4_original_df: Optional[pd.DataFrame] = None,
) -> None:
    """
    Run the COS analysis pipeline (Steps 3–9) using already-fetched GMC, Google Ads, and GA4 data.
    Used when the caller (e.g. EDA_5CLIENTS_STANDALONE_R) does the fetching with R-style fetchers
    and EDA, then passes DataFrames here for join, aggregation, analysis, and reporting.

    Args:
        client_name: Client name (must be in CLIENT_IDS for paths; used in join and reports)
        gmc_df: GMC products DataFrame (flattened, e.g. from R fetch_gmc)
        googleads_df: Google Ads DataFrame (9+ cols: Campaign Name, Date, Product Title, Cost, etc.)
        ga4_df: GA4 DataFrame (Date, Product Name, GA4 Revenue, GA4 Purchases)
        start_date: Analysis start date
        end_date: Analysis end date
        margin_data: Margin CSV loaded (Brand, Margin_Pct)
        business_metrics: Dict (aov, ltv, cogs_pct, shipping_pct, etc.)
        use_cache: Whether to use cached joined data
        log_file: If set, reconfigure logger to also write to this file
        pre_join_eda_path: If set, logged at end as Pre-Join EDA path; else "from caller (R write_report)"
    """
    global logger
    if log_file is not None:
        logger = setup_logger("COS_OVERSEND", log_file)

    gmc_df = gmc_df if gmc_df is not None else pd.DataFrame()
    googleads_df = googleads_df if googleads_df is not None else pd.DataFrame()
    ga4_df = ga4_df if ga4_df is not None else pd.DataFrame()

    # Step 3: Join data sources
    logger.info("\n" + "="*80)
    logger.info("STEP 3: JOINING DATA SOURCES")
    logger.info("="*80)
    logger.info("  [Join] Starting join (GMC + Google Ads + GA4)...")

    joined_df = join_gmc_googleads_with_ga4_standalone(
        gmc_products=gmc_df,
        googleads_data=googleads_df,
        ga4_data=ga4_df,
        client_label=client_name,
        use_cache=use_cache
    )

    # After joining Ads and GMC, enrich the dataset with a unified revenue column.  The default revenue
    # source is Google Ads "Conversion Value (USD)", but for any product/date combinations that exist in
    # the GA4 dataset we override the revenue with GA4 Revenue.  This enrichment does not drop any rows;
    # it simply fills revenue values where GA4 data is available and otherwise leaves the Ads conversion
    # value in place.  It returns the joined_df with a new column 'Revenue (USD)'.
    if ga4_original_df is not None and isinstance(ga4_original_df, pd.DataFrame):
        try:
            joined_df = enrich_revenue_with_ga4(joined_df, ga4_original_df)
        except Exception as e:
            logger.warning(f"  ⚠️  Revenue enrichment failed: {e}")
    
    if joined_df.empty:
        logger.error("  ❌ Join failed - no data to analyze")
        return
    # Generate a post‑join EDA report so users can see the structure of the combined dataset
    try:
        generate_post_join_eda_report(joined_df, client_label=client_name)
    except Exception as e:
        logger.warning(f"  ⚠️  Failed to generate post‑join EDA report: {e}")
    
    # Step 4: Aggregate by brand
    logger.info("\n" + "="*80)
    logger.info("STEP 4: AGGREGATING BY BRAND")
    logger.info("="*80)
    logger.info("  [Aggregate] Starting aggregation (by product or brand)...")
    aggregated_df, unmatched_df = aggregate_by_brand(joined_df, client_label=client_name)
    
    # Normalize: downstream expects 'Brand'; GMC/join may provide 'brand'
    if "Brand" not in aggregated_df.columns and "brand" in aggregated_df.columns:
        aggregated_df = aggregated_df.rename(columns={"brand": "Brand"})
    
    if aggregated_df.empty:
        logger.error("  ❌ Aggregation failed - no data to analyze")
        return
    
    # Step 5: Prepare historical data for modeling
    logger.info("\n" + "="*80)
    logger.info("STEP 5: PREPARING HISTORICAL DATA FOR MODELING")
    logger.info("="*80)
    
    # Use joined_df (before aggregation) for time-series modeling, not aggregated_df
    historical_data = prepare_historical_data_for_modeling(joined_df, client_label=client_name)
    
    # Step 6: Statistical analysis
    logger.info("\n" + "="*80)
    logger.info("STEP 6: STATISTICAL ANALYSIS")
    logger.info("="*80)
    
    analysis_results = analyze_historical_data_for_cos_improvement(historical_data, client_label=client_name)

    # ---------------------------------------------------------------------
    # Run global multivariate modeling on the product‑level joined data (if possible).
    # This uses all numeric and categorical features to predict revenue and
    # identifies the best multivariate regression model.  The results are
    # stored in analysis_results['multivariate_model'] for later reporting.
    # If scikit‑learn is not available or the data set is too small, the
    # results will be None and skipped gracefully.
    try:
        # Prepare features and target from the joined product‑level data
        multi_X, multi_y, feature_names = prepare_product_level_data_for_modeling(joined_df)
        multi_results = test_multivariate_models(multi_X, multi_y) if (multi_X is not None and multi_y is not None) else None
        if multi_results:
            # Attach feature names and chosen target column for reporting
            multi_results['feature_names'] = feature_names
            # Determine which target column was used (Revenue or Conversion Value)
            if 'Revenue (USD)' in joined_df.columns:
                multi_results['target_col'] = 'Revenue (USD)'
            elif 'Conversion Value (USD)' in joined_df.columns:
                multi_results['target_col'] = 'Conversion Value (USD)'
            analysis_results['multivariate_model'] = multi_results
        else:
            analysis_results['multivariate_model'] = None
    except Exception as e:
        logger.warning(f"  ⚠️  Error running multivariate models: {e}")
        analysis_results['multivariate_model'] = None
    
    # Step 7: Calculate ideal COS targets and compare
    logger.info("\n" + "="*80)
    logger.info("STEP 7: CALCULATING COS TARGETS AND COMPARING")
    logger.info("="*80)
    comparison_df = compute_comparison_df_with_ideal_cos(
        aggregated_df, margin_data, business_metrics, analysis_results, client_label=client_name
    )

    # Step 8: Identify overspenders/underspenders
    logger.info("\n" + "="*80)
    logger.info("STEP 8: IDENTIFYING OVERSENDERS & UNDERSPENDERS")
    logger.info("="*80)
    
    brand_models = analysis_results.get('brand_models', {})
    final_df = identify_overspenders_underspenders(
        comparison_df,
        brand_models,
        client_label=client_name
    )
    
    # Log final_df columns to verify COS method columns are present
    logger.info(f"  📊 Final DataFrame columns: {list(final_df.columns)}")
    if 'COS_Method_Used' in final_df.columns:
        logger.info(f"  ✅ COS_Method_Used column found in final_df")
        logger.info(f"     Sample values: {final_df['COS_Method_Used'].head(3).tolist()}")
    else:
        logger.warning(f"  ⚠️  COS_Method_Used column NOT found in final_df")
    if 'COS_Confidence_Pct' in final_df.columns:
        logger.info(f"  ✅ COS_Confidence_Pct column found in final_df")
        logger.info(f"     Sample values: {final_df['COS_Confidence_Pct'].head(3).tolist()}")
    else:
        logger.warning(f"  ⚠️  COS_Confidence_Pct column NOT found in final_df")
    
    # Step 9: Generate reports
    logger.info("\n" + "="*80)
    logger.info("STEP 9: GENERATING REPORTS")
    logger.info("="*80)
    
    brand_weekly_df = build_brand_weekly_for_html(joined_df, final_df, client_label=client_name)
    if brand_weekly_df is not None:
        logger.info(f"  ✅ Built weekly COS series: {len(brand_weekly_df):,} rows, {brand_weekly_df['Brand'].nunique()} entities")

    html_file = generate_html_report(final_df, client_label=client_name, unmatched_df=unmatched_df, business_metrics=business_metrics, brand_weekly_df=brand_weekly_df)
    stats_file = generate_statistical_methods_report(analysis_results, client_label=client_name, comparison_df=final_df)
    
    # Save Excel: main "COS Analysis" sheet; "Unmatched" sheet when rows with missing brand exist
    excel_ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    excel_file = EXCEL_DIR / f"{client_name.replace(' ', '_')}_COS_Analysis_{excel_ts}.xlsx"
    with pd.ExcelWriter(excel_file, engine='openpyxl') as writer:
        final_df.to_excel(writer, sheet_name='COS Analysis', index=False)
        if unmatched_df is not None and not unmatched_df.empty:
            unmatched_df.to_excel(writer, sheet_name='Unmatched', index=False)
            logger.info(f"  ✅ Excel report saved: {excel_file.name} (sheets: COS Analysis, Unmatched)")
        else:
            logger.info(f"  ✅ Excel report saved: {excel_file.name}")

    # ------------------------------------------------------------------
    # Product-level Excel export (one row per product)
    # ------------------------------------------------------------------
    try:
        product_col = None
        if 'Product' in final_df.columns:
            product_col = 'Product'
        elif 'Normalized_Product_Name' in final_df.columns:
            product_col = 'Normalized_Product_Name'
        elif 'Entity' in final_df.columns:
            # In some paths Entity can represent the product; use it when it is not just the brand.
            if 'Brand' not in final_df.columns:
                product_col = 'Entity'
            else:
                _same = (final_df['Entity'].astype(str).str.strip() == final_df['Brand'].astype(str).str.strip())
                if not _same.all():
                    product_col = 'Entity'

        if product_col is not None:
            product_df = final_df.copy()
            if product_col != 'Product':
                product_df = product_df.rename(columns={product_col: 'Product'})

            # Drop blank product names
            product_df['Product'] = product_df['Product'].astype(str).str.strip()
            product_df = product_df[product_df['Product'] != ""]

            # If there are duplicates (shouldn't happen when we aggregate by product),
            # collapse to one row per product.
            numeric_sum_cols = [
                c for c in ['Cost (USD)', 'Revenue (USD)', 'Conversion Value (USD)', 'Money_Left_on_Table', 'Excess_Spend']
                if c in product_df.columns
            ]
            first_cols = [
                c for c in ['Brand', 'Status', 'Actual_COS', 'Ideal_COS', 'COS_Method_Used', 'COS_Confidence_Pct', 'Revenue Source']
                if c in product_df.columns
            ]

            if product_df.duplicated(subset=['Product']).any():
                agg_dict = {c: 'sum' for c in numeric_sum_cols}
                agg_dict.update({c: 'first' for c in first_cols})
                product_df = product_df.groupby('Product', as_index=False).agg(agg_dict)
                # Recompute Actual_COS from totals when possible
                if 'Cost (USD)' in product_df.columns and 'Revenue (USD)' in product_df.columns:
                    rev = pd.to_numeric(product_df['Revenue (USD)'], errors='coerce')
                    cost = pd.to_numeric(product_df['Cost (USD)'], errors='coerce')
                    product_df['Actual_COS'] = (cost / rev.replace(0, np.nan)) * 100

            # Keep only the key columns (but include everything if missing)
            preferred_cols = [
                'Product', 'Brand', 'Status', 'Actual_COS', 'Ideal_COS', 'COS_Method_Used', 'COS_Confidence_Pct',
                'Cost (USD)', 'Revenue (USD)', 'Conversion Value (USD)', 'Money_Left_on_Table', 'Excess_Spend', 'Revenue Source'
            ]
            cols_out = [c for c in preferred_cols if c in product_df.columns]
            if cols_out:
                product_df = product_df[cols_out]

            product_excel = EXCEL_DIR / f"{client_name.replace(' ', '_')}_Product_COS_{excel_ts}.xlsx"
            product_df.to_excel(product_excel, index=False)
            logger.info(f"  ✅ Product-level Excel saved: {product_excel.name} ({len(product_df):,} products)")
        else:
            logger.warning("  ⚠️  Product-level Excel skipped: no product column found in final_df")
    except Exception as e:
        logger.warning(f"  ⚠️  Failed to save product-level Excel: {e}")
    
    logger.info("\n" + "="*80)
    logger.info("ANALYSIS COMPLETE")
    logger.info("="*80)
    logger.info(f"  📄 HTML Report: {html_file}")
    logger.info(f"  📊 Excel Report: {excel_file}")
    # If product-level export was created, its path was logged above.
    logger.info(f"  📈 Statistical Methods Report: {stats_file}")
    logger.info(f"  📝 Console Log: {log_file}")
    if pre_join_eda_path is not None:
        logger.info(f"  📊 Pre-Join EDA Report: {pre_join_eda_path}")
    else:
        logger.info("  📊 Pre-Join EDA Report: from caller (R write_report)")


# ============================================================================
# MAIN FUNCTION (fetch + pre-join EDA + run_cos_pipeline_from_data)
# ============================================================================

def main(
    client_name: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    use_cache: bool = False  # Changed default to False to force fresh fetch
) -> None:
    """
    Main execution function: load margin, fetch GMC/Ads/GA4, generate pre-join EDA,
    then run the COS pipeline (join → aggregate → analysis → reports) via run_cos_pipeline_from_data.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = REPORTS_DIR / f"{client_name.replace(' ', '_')}_Console_Log_{timestamp}.txt"
    global logger
    logger = setup_logger("COS_OVERSEND", log_file)

    logger.info("="*80)
    logger.info(f"COS OVERSEND/UNDERSPEND ANALYZER - {client_name}")
    logger.info("="*80)
    logger.info(f"  📝 Log file: {log_file}")

    if client_name not in CLIENT_IDS:
        logger.error(f"  ❌ Client '{client_name}' not found in CLIENT_IDS")
        return

    client_ids = CLIENT_IDS[client_name]
    merchant_id = client_ids.get('merchant_id')
    customer_id = client_ids.get('customer_id')
    ga4_id = client_ids.get('ga4_id')

    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = determine_oldest_available_date(client_name)
        logger.info(f"  📅 start_date: {start_date} (oldest available for client, from cache or GA4 minimum)")
    if start_date > end_date:
        start_date = end_date

    logger.info(f"  📅 Date Range: {start_date} to {end_date}")
    logger.info(f"  💾 use_cache: {use_cache}")
    if not use_cache:
        logger.info(f"  🔄 FRESH FETCH MODE: All data will be fetched fresh from APIs (cache will be bypassed)")
        logger.info(f"     • This ensures we get the latest data and can test GA4 Revenue fallback logic")
    else:
        logger.info(f"  💾 CACHE MODE: Using cached data when available (faster but may use stale data)")

    logger.info("\n" + "="*80)
    logger.info("STEP 1: LOADING MARGIN DATA")
    logger.info("="*80)
    margin_data = load_margin_data(client_name)
    business_metrics = load_business_metrics(client_name)

    logger.info("\n" + "="*80)
    logger.info("STEP 2: FETCHING DATA FROM APIs")
    logger.info("="*80)
    try:
        full_cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
        ads_cfg = full_cfg.get("ads") or {}
    except Exception as e:
        logger.error(f"  [Config] Failed to load {CONFIG_PATH}: {e}")
        raise
    if ads_cfg.get("refresh_token") and ads_cfg.get("client_id") and ads_cfg.get("client_secret"):
        access_token = fetch_access_token(ads_cfg)
    else:
        _oauth = load_oauth_config()
        access_token = fetch_access_token(_oauth)
    if ads_cfg.get("developer_token"):
        config_for_ads = ads_cfg
    else:
        config_for_ads = load_oauth_config()

    gmc_products = None
    if merchant_id:
        gmc_products = fetch_gmc_products_standalone(merchant_id=merchant_id, use_cache=use_cache, client_label=client_name)
    googleads_data, ads_diag = None, None
    if customer_id:
        googleads_data, ads_diag = fetch_google_ads_shopping_performance_standalone(
            customer_id=customer_id, config=config_for_ads, access_token=access_token,
            start_date=start_date, end_date=end_date, use_cache=use_cache, client_label=client_name
        )
    ga4_data = None
    if ga4_id:
        ga4_client = ga4_authenticate_standalone()
        if ga4_client:
            ga4_data = fetch_ga4_product_data_standalone(
                ga4_id=ga4_id, client=ga4_client, start_date=start_date, end_date=end_date,
                use_cache=use_cache, client_label=client_name
            )

    logger.info("\n" + "="*80)
    logger.info("STEP 2.5: GENERATING PRE-JOIN EDA REPORT")
    logger.info("="*80)
    gmc_df = gmc_products if gmc_products is not None else pd.DataFrame()
    googleads_df = googleads_data if googleads_data is not None else pd.DataFrame()
    ga4_df = ga4_data if ga4_data is not None else pd.DataFrame()
    pre_join_eda_file = generate_pre_join_eda_report(
        gmc_df=gmc_df, googleads_df=googleads_df, ga4_df=ga4_df,
        client_label=client_name, googleads_diagnostics=ads_diag
    )

    # When mirroring EDA logic, GA4 data is downloaded but not used in the join.  Pass an empty DataFrame
    # into the COS pipeline to ensure GA4 revenue is not merged into the joined dataset.
    run_cos_pipeline_from_data(
        client_name=client_name,
        gmc_df=gmc_df,
        googleads_df=googleads_df,
        # Pass an empty DataFrame for ga4_df to the join so that GA4 data does not reduce the joined size
        ga4_df=pd.DataFrame(),
        start_date=start_date,
        end_date=end_date,
        margin_data=margin_data,
        business_metrics=business_metrics,
        use_cache=use_cache,
        log_file=log_file,
        pre_join_eda_path=pre_join_eda_file,
        # Provide the original GA4 data for revenue enrichment (but not for joining)
        ga4_original_df=ga4_data if ga4_data is not None else None,
    )


if __name__ == "__main__":
    import sys

    # Default: fresh fetch (no cache). Use --cache to enable cache.
    use_cache = False
    explicit_fresh = False
    args = list(sys.argv[1:])
    for flag in ("--no-cache", "--fresh"):
        if flag in args:
            args.remove(flag)
            use_cache = False
            explicit_fresh = True
            break
    if "--cache" in args or "--use-cache" in args:
        for flag in ("--cache", "--use-cache"):
            if flag in args:
                args.remove(flag)
                use_cache = True
                break

    # Parse --clear-cache: delete cache files for the clients about to run (fresh start)
    clear_cache = False
    if "--clear-cache" in args:
        args.remove("--clear-cache")
        clear_cache = True

    # No client args: run default set. With args: run for each client name (e.g. python ... BaseballMonkey "Simply Seattle")
    if args:
        clients = [c.strip() for c in args if c.strip()]
    else:
        clients = [
            "Simply Seattle",
            "BaseballMonkey",
            "GoalieMonkey",
            "LacrosseMonkey",
            "HockeyMonkey CA",
            "HockeyMonkey",
        ]

    # All 6 clients: use cache by default (same as the 3 working clients).
    # If --no-cache/--fresh is passed, all clients use fresh.
    CACHE_FOR_CLIENTS = {
        "Simply Seattle",
        "BaseballMonkey",
        "LacrosseMonkey",
        "GoalieMonkey",
        "HockeyMonkey CA",
        "HockeyMonkey",
    }

    if clear_cache:
        for c in clients:
            safe = c.replace(" ", "_").replace("/", "_")
            files = list(CACHE_DIR.glob(f"{safe}_*.pkl"))
            for f in files:
                try:
                    f.unlink()
                except FileNotFoundError:
                    pass
            print(f"  [CLI] --clear-cache: removed {len(files)} cache file(s) for {c}.")
    if not use_cache:
        print("  [CLI] Using fresh data for all sources (GMC, Google Ads, GA4, join). Use --cache to use cached data.")
    for client_name in clients:
        per_client_cache = use_cache or (client_name in CACHE_FOR_CLIENTS and not explicit_fresh)
        if per_client_cache and client_name in CACHE_FOR_CLIENTS and not use_cache:
            print(f"  [CLI] {client_name}: using cache (previous working version).")
        main(client_name=client_name, use_cache=per_client_cache)
