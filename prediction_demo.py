"""
Prediction Demo - Interactive ML Model Predictions
Uses Folder 3 ML models (adaptively selected: Random Forest, Gradient Boosting, Ridge, Lasso, or ElasticNet)
to predict conversions and revenue for custom parameters.

This script:
1. Loads or trains Folder 3 ML models (best model selected via Phase 3 adaptive selection)
2. Extracts available parameter ranges/values from training data
3. Provides interactive interface to input parameters
4. Predicts conversions and revenue for a specified future date

Note: The actual model type (Random Forest, Gradient Boosting, Ridge, Lasso, or ElasticNet) 
is automatically selected by Folder 3 based on dataset characteristics.

IMPORTANT: This script follows the same principle as the main analysis module:
- StatBid ROI rules are unchanged
- If data quality is poor (CV R² < 0.3), fix data quality FIRST - don't adjust growth caps
- Growth cap multipliers (if any) are only applied with clear, data-driven evidence (not instinct)
- This script imports EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED, which contains the growth cap multiplier
  configuration. All multipliers are currently commented out pending data-driven review.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import pickle
import json

# Import the main analysis module
import EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED as analysis_module

# Import sklearn components
from sklearn.preprocessing import LabelEncoder, StandardScaler

###############################################################################
# CONFIGURATION
###############################################################################

OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
CACHE_DIR = OUTPUT_DIR / "prediction_demo_cache"
CACHE_DIR.mkdir(exist_ok=True)

# Client list (all available clients)
CLIENTS_LIST = [
    {"name": "HockeyMonkey", "merchant_id": "5630726", "customer_id": "8349021709", "ga4_id": "338496321"},
    {"name": "GoalieMonkey", "merchant_id": "6027366", "customer_id": "6278923025", "ga4_id": "314709220"},
    {"name": "BaseballMonkey", "merchant_id": "6153786", "customer_id": "8050129282", "ga4_id": "314681190"},
    {"name": "LacrosseMonkey", "merchant_id": "5630446", "customer_id": "8730313021", "ga4_id": "314664061"},
    {"name": "HockeyMonkey CA", "merchant_id": "123140838", "customer_id": "7378211911", "ga4_id": "314721579"},
    {"name": "Dungarees", "merchant_id": "1162823", "customer_id": "7768735979", "ga4_id": "321286219"},
    {"name": "TackleDirect", "merchant_id": None, "customer_id": "2535347594", "ga4_id": "306388981"},
    {"name": "Outdoor Research", "merchant_id": "10093030", "customer_id": "3071397038", "ga4_id": "359642707"},
    {"name": "RoyalSwimmingPools.com", "merchant_id": "385770", "customer_id": "9744442392", "ga4_id": "333681847"},
    {"name": "Skid Steer Solutions", "merchant_id": "100003059", "customer_id": "5299282160", "ga4_id": "347386050"},
    {"name": "MojoMotoSport", "merchant_id": "7189068", "customer_id": "4627964051", "ga4_id": "385380170"},
    {"name": "Grovemade", "merchant_id": "112090882", "customer_id": "7628371067", "ga4_id": "316843262"},
    {"name": "People's Choice Beef Jerky", "merchant_id": "100835897", "customer_id": "9100328406", "ga4_id": "320579204"},
    {"name": "Weaver Leather Supply", "merchant_id": "11022658", "customer_id": "4247630085", "ga4_id": "316832699"},
    {"name": "123Inkjets.com", "merchant_id": "5289177", "customer_id": "2601934797", "ga4_id": "375678135"},
    {"name": "QuickShipToner.com", "merchant_id": "2798429", "customer_id": "8793810935", "ga4_id": "376174326"},
    {"name": "orchardvalleysupply.com", "merchant_id": "319563374", "customer_id": "4656339546", "ga4_id": "312463414"},
    {"name": "Chantelle US", "merchant_id": "9478567", "customer_id": "7815676732", "ga4_id": "330975747"},
    {"name": "Adventure Wagon", "merchant_id": "5308181335", "customer_id": "8049072258", "ga4_id": "336199735"},
    {"name": "ScaffoldMart", "merchant_id": "100542550", "customer_id": "3672071092", "ga4_id": "378355568"},
    {"name": "Daniel House Club", "merchant_id": "528306214", "customer_id": "8879181709", "ga4_id": "341449667"},
    {"name": "Revo", "merchant_id": "134557187", "customer_id": "4680780528", "ga4_id": "325627509"},
    {"name": "Taylor Toolworks", "merchant_id": "142439541", "customer_id": "1908446271", "ga4_id": "343877510"},
    {"name": "Simply Seattle", "merchant_id": "145364643", "customer_id": "2230355745", "ga4_id": "314888812"},
    {"name": "Weaver Livestock", "merchant_id": "125924953", "customer_id": "4247630085", "ga4_id": "316836036"},
    {"name": "Weaver Equine", "merchant_id": "571127580", "customer_id": "4247630085", "ga4_id": "316893385"},
    {"name": "Microscope.com", "merchant_id": "9032503", "customer_id": "1317845210", "ga4_id": "332946043"},
    {"name": "Burts Powersports", "merchant_id": None, "customer_id": "8178348435", "ga4_id": None},
    {"name": "LocalMonkey", "merchant_id": None, "customer_id": "1038901390", "ga4_id": None},
]

# Default client (can be overridden by user selection)
DEFAULT_CLIENT = CLIENTS_LIST[0]  # HockeyMonkey

###############################################################################
# CACHING FUNCTIONS
###############################################################################

def get_cache_path(client_info: Dict[str, Optional[str]], data_type: str) -> Path:
    """Get cache file path for a specific client and data type."""
    client_slug = client_info["name"].replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{client_slug}_{data_type}.pkl"

def get_cache_metadata_path(client_info: Dict[str, Optional[str]]) -> Path:
    """Get cache metadata file path (stores date ranges, etc.)."""
    client_slug = client_info["name"].replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{client_slug}_metadata.json"

def load_cached_data(client_info: Dict[str, Optional[str]], data_type: str) -> Optional[pd.DataFrame]:
    """Load cached data if it exists."""
    cache_path = get_cache_path(client_info, data_type)
    if cache_path.exists():
        try:
            with open(cache_path, 'rb') as f:
                data = pickle.load(f)
            print(f"   ✅ Loaded cached {data_type}: {len(data):,} rows")
            return data
        except Exception as e:
            print(f"   ⚠️  Could not load cached {data_type}: {e}")
    return None

def save_cached_data(client_info: Dict[str, Optional[str]], data_type: str, data: pd.DataFrame):
    """Save data to cache."""
    cache_path = get_cache_path(client_info, data_type)
    try:
        with open(cache_path, 'wb') as f:
            pickle.dump(data, f)
        print(f"   ✅ Cached {data_type}: {len(data):,} rows")
    except Exception as e:
        print(f"   ⚠️  Could not save cache for {data_type}: {e}")

def load_cache_metadata(client_info: Dict[str, Optional[str]]) -> Dict[str, Any]:
    """Load cache metadata (date ranges, etc.)."""
    metadata_path = get_cache_metadata_path(client_info)
    if metadata_path.exists():
        try:
            with open(metadata_path, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_cache_metadata(client_info: Dict[str, Optional[str]], metadata: Dict[str, Any]):
    """Save cache metadata."""
    metadata_path = get_cache_metadata_path(client_info)
    try:
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2, default=str)
    except Exception as e:
        print(f"   ⚠️  Could not save metadata: {e}")

def merge_incremental_data(cached_df: pd.DataFrame, new_df: pd.DataFrame, date_col: str = "Date") -> pd.DataFrame:
    """Merge cached data with new data, removing duplicates and keeping latest."""
    if cached_df.empty:
        return new_df
    if new_df.empty:
        return cached_df
    
    # Ensure date column exists
    if date_col not in cached_df.columns or date_col not in new_df.columns:
        # If no date column, just concatenate and drop duplicates
        combined = pd.concat([cached_df, new_df], ignore_index=True)
        return combined.drop_duplicates()
    
    # Convert date columns to datetime
    cached_df[date_col] = pd.to_datetime(cached_df[date_col], errors='coerce')
    new_df[date_col] = pd.to_datetime(new_df[date_col], errors='coerce')
    
    # Get date ranges
    cached_dates = set(cached_df[date_col].dropna().dt.date)
    new_dates = set(new_df[date_col].dropna().dt.date)
    
    # Find overlapping dates (keep new data for these)
    overlapping_dates = cached_dates & new_dates
    if overlapping_dates:
        print(f"   ℹ️  Found {len(overlapping_dates)} overlapping dates - using new data for these dates")
        # Remove overlapping dates from cached data (we'll use new data instead)
        cached_df = cached_df[~cached_df[date_col].dt.date.isin(overlapping_dates)]
    
    # Find truly new dates
    truly_new_dates = new_dates - cached_dates
    if truly_new_dates:
        print(f"   ✅ Found {len(truly_new_dates)} new dates to add")
    
    # Combine: cached (minus overlapping) + ALL new data (includes both overlapping and new dates)
    # We use ALL new_df because:
    # - Overlapping dates: new data replaces cached (already removed from cached_df)
    # - New dates: new data adds to cached
    combined = pd.concat([cached_df, new_df], ignore_index=True)
    return combined.sort_values(date_col).reset_index(drop=True)

###############################################################################
# HELPER FUNCTIONS
###############################################################################


def load_or_train_models(client_info: Dict[str, Optional[str]]) -> tuple:
    """
    Load or train Folder 3 ML models (adaptively selected: Random Forest, Gradient Boosting, Ridge, Lasso, or ElasticNet).
    
    Returns:
        tuple: (conv_model, rev_model, scaler, label_encoders, feature_columns, training_data, r2_conv, r2_rev)
               where conv_model and rev_model are the best models selected by Folder 3 Phase 3
    """
    print("=" * 80)
    print("LOADING OR TRAINING ML MODELS")
    print("=" * 80)
    
    # Set client-specific variables
    analysis_module.HOCKEYMONKEY_MERCHANT_ID = client_info.get("merchant_id") or ""
    analysis_module.HOCKEYMONKEY_CUSTOMER_ID = client_info.get("customer_id") or ""
    analysis_module.HOCKEYMONKEY_GA4_ID = client_info.get("ga4_id") or ""
    analysis_module.CLIENT_LABEL = client_info["name"]
    
    # Check if models are already trained (in memory)
    if (analysis_module.FOLDER3_RF_CONV_MODEL is not None and 
        analysis_module.FOLDER3_RF_REV_MODEL is not None and
        analysis_module.FOLDER3_SCALER is not None and
        analysis_module.FOLDER3_LABEL_ENCODERS is not None and
        analysis_module.FOLDER3_FEATURE_COLUMNS is not None):
        print("✅ Models already loaded in memory")
        r2_conv = getattr(analysis_module, 'FOLDER3_RF_CONV_R2', None)
        r2_rev = getattr(analysis_module, 'FOLDER3_RF_REV_R2', None)
        return (
            analysis_module.FOLDER3_RF_CONV_MODEL,
            analysis_module.FOLDER3_RF_REV_MODEL,
            analysis_module.FOLDER3_SCALER,
            analysis_module.FOLDER3_LABEL_ENCODERS,
            analysis_module.FOLDER3_FEATURE_COLUMNS,
            None,  # Training data not available from memory
            r2_conv,  # R² score for conversions
            r2_rev   # R² score for revenue
        )
    
    # Models not in memory - need to train them
    print("📥 Models not in memory - training new models...")
    print("   This requires fetching and joining GMC + Google Ads data...")
    
    # Reload module to ensure fresh state
    import importlib
    importlib.reload(analysis_module)
    
    # Set client variables again after reload
    analysis_module.HOCKEYMONKEY_MERCHANT_ID = client_info.get("merchant_id") or ""
    analysis_module.HOCKEYMONKEY_CUSTOMER_ID = client_info.get("customer_id") or ""
    analysis_module.HOCKEYMONKEY_GA4_ID = client_info.get("ga4_id") or ""
    analysis_module.CLIENT_LABEL = client_info["name"]
    
    # Determine date range
    try:
        config = analysis_module.load_oauth_config()
        access_token = analysis_module.fetch_access_token(config)
        start_date, end_date = analysis_module.find_combined_date_range(
            client_info.get("merchant_id"),
            client_info.get("customer_id"),
            config,
            access_token
        )
        data_period_days = 548  # 1.5 years
        print(f"   Date range: {start_date:%Y-%m-%d} to {end_date:%Y-%m-%d}")
    except Exception as e:
        print(f"   ⚠️  Using fallback date range: {e}")
        today = date.today()
        start_date = today - timedelta(days=548)
        end_date = today
        data_period_days = 548
        config = None
        access_token = None
    
    # Load cache metadata to check date ranges
    cache_metadata = load_cache_metadata(client_info)
    cached_start = None
    cached_end = None
    
    # First try to get date range from metadata
    if cache_metadata.get("data_start_date"):
        try:
            cached_start = pd.to_datetime(cache_metadata.get("data_start_date")).date()
        except:
            cached_start = None
    if cache_metadata.get("data_end_date"):
        try:
            cached_end = pd.to_datetime(cache_metadata.get("data_end_date")).date()
        except:
            cached_end = None
    
    # If metadata doesn't exist, check the actual cached Google Ads data
    if cached_start is None or cached_end is None:
        cached_ads_check = load_cached_data(client_info, "googleads_data")
        if cached_ads_check is not None and not cached_ads_check.empty:
            # Find date column in cached data
            date_col = None
            for col in ["segments.date", "Date", "date"]:
                if col in cached_ads_check.columns:
                    date_col = col
                    break
            
            if date_col:
                try:
                    dates = pd.to_datetime(cached_ads_check[date_col], errors='coerce').dropna()
                    if not dates.empty:
                        if cached_start is None:
                            cached_start = dates.min().date()
                        if cached_end is None:
                            cached_end = dates.max().date()
                        print(f"   ℹ️  Found date range in cached Google Ads data: {cached_start} to {cached_end}")
                except:
                    pass
    
    # Ensure start_date and end_date are date objects (not datetime)
    if isinstance(start_date, pd.Timestamp):
        start_date = start_date.date()
    elif isinstance(start_date, datetime):
        start_date = start_date.date()
    if isinstance(end_date, pd.Timestamp):
        end_date = end_date.date()
    elif isinstance(end_date, datetime):
        end_date = end_date.date()
    
    # Determine what data we need to fetch
    # Note: GMC products are snapshots (not time-series), so we handle them separately
    need_gmc = True  # Will be set to False if cached GMC exists
    need_ads = True
    fetch_start = start_date
    fetch_end = end_date
    
    # Check Google Ads cache (time-series data with date ranges)
    if cached_start and cached_end:
        # We have cached data - check if we need to extend
        if cached_start <= start_date and cached_end >= end_date:
            print(f"   ✅ Cached Google Ads data covers requested range ({start_date} to {end_date})")
            print(f"   ✅ Using cached Google Ads data (no API calls needed)")
            need_ads = False
        elif cached_end < end_date:
            # Need to fetch new data from cached_end to end_date
            print(f"   ℹ️  Cached Google Ads data exists: {cached_start} to {cached_end}")
            print(f"   ℹ️  Fetching new Google Ads data: {cached_end} to {end_date}")
            fetch_start = cached_end + timedelta(days=1)
            fetch_end = end_date
        elif cached_start > start_date:
            # Need to fetch older data
            print(f"   ℹ️  Cached Google Ads data exists: {cached_start} to {cached_end}")
            print(f"   ℹ️  Fetching older Google Ads data: {start_date} to {cached_start}")
            fetch_start = start_date
            fetch_end = cached_start - timedelta(days=1)
    
    # Check GMC products cache (snapshot data, no date ranges)
    # GMC products are always used from cache if available (they're current product snapshots)
    cached_gmc_check = load_cached_data(client_info, "gmc_products")
    if cached_gmc_check is not None and len(cached_gmc_check) > 0:
        need_gmc = False  # Use cached GMC products
    
    # Fetch data (with caching)
    print("   Loading GMC products...")
    gmc_products_df = pd.DataFrame()
    
    # GMC products are snapshots (not time-series), so we check cache first
    cached_gmc = load_cached_data(client_info, "gmc_products")
    
    if client_info.get("merchant_id"):
        if cached_gmc is not None and not need_gmc:
            # Cache exists and we don't need to fetch
            print(f"   ✅ Using cached GMC products: {len(cached_gmc):,} rows")
            gmc_products_df = cached_gmc
        elif cached_gmc is not None and need_gmc:
            # Cache exists but we need to refresh (e.g., date range extended)
            print(f"   ℹ️  Cached GMC products exist ({len(cached_gmc):,} rows), but fetching fresh data...")
            try:
                print("   Fetching GMC products from API...")
                new_gmc = analysis_module.fetch_gmc_products()
                # Merge with cached data (keep latest)
                gmc_products_df = merge_incremental_data(cached_gmc, new_gmc, date_col="updateTime" if "updateTime" in new_gmc.columns else None)
                save_cached_data(client_info, "gmc_products", gmc_products_df)
                print(f"   ✅ Updated GMC cache: {len(gmc_products_df):,} rows")
            except Exception as e:
                print(f"   ⚠️  GMC fetch failed: {e}")
                print(f"   ✅ Using cached GMC data instead")
                gmc_products_df = cached_gmc
        elif cached_gmc is None and need_gmc:
            # No cache, need to fetch
            try:
                print("   Fetching GMC products from API...")
                gmc_products_df = analysis_module.fetch_gmc_products()
                save_cached_data(client_info, "gmc_products", gmc_products_df)
                print(f"   ✅ Cached GMC products: {len(gmc_products_df):,} rows")
            except Exception as e:
                print(f"   ⚠️  GMC fetch failed: {e}")
        elif cached_gmc is not None:
            # Fallback: use cache if available
            print(f"   ✅ Using cached GMC products: {len(cached_gmc):,} rows")
            gmc_products_df = cached_gmc
    
    print("   Loading Google Ads data...")
    googleads_df = pd.DataFrame()
    if need_ads and client_info.get("customer_id") and config and access_token:
        # Try to load from cache first
        cached_ads = load_cached_data(client_info, "googleads_data")
        if cached_ads is not None and not need_ads:
            googleads_df = cached_ads
        else:
            try:
                # Ensure fetch_start and fetch_end are date objects (not datetime)
                # fetch_start and fetch_end are already date objects from earlier logic
                # Just ensure they're proper date objects
                if isinstance(fetch_start, (pd.Timestamp, datetime)):
                    fetch_start_date = fetch_start.date()
                elif isinstance(fetch_start, date):
                    fetch_start_date = fetch_start
                else:
                    # Convert string or other type to date
                    fetch_start_date = pd.to_datetime(fetch_start).date()
                
                if isinstance(fetch_end, (pd.Timestamp, datetime)):
                    fetch_end_date = fetch_end.date()
                elif isinstance(fetch_end, date):
                    fetch_end_date = fetch_end
                else:
                    # Convert string or other type to date
                    fetch_end_date = pd.to_datetime(fetch_end).date()
                
                print(f"   Fetching Google Ads data from API ({fetch_start_date} to {fetch_end_date})...")
                new_ads = analysis_module.fetch_google_ads_shopping_performance(
                    client_info.get("customer_id"), config, access_token, fetch_start_date, fetch_end_date
                )
                if cached_ads is not None:
                    # Merge with cached data
                    googleads_df = merge_incremental_data(cached_ads, new_ads, date_col="segments.date" if "segments.date" in new_ads.columns else "Date")
                else:
                    googleads_df = new_ads
                save_cached_data(client_info, "googleads_data", googleads_df)
                
                # Update cache metadata with Google Ads date range
                date_col = "segments.date" if "segments.date" in googleads_df.columns else "Date"
                if date_col in googleads_df.columns:
                    dates = pd.to_datetime(googleads_df[date_col], errors='coerce').dropna()
                    if not dates.empty:
                        cache_metadata = load_cache_metadata(client_info)  # Reload to avoid overwriting
                        cache_metadata["data_start_date"] = str(dates.min().date())
                        cache_metadata["data_end_date"] = str(dates.max().date())
                        save_cache_metadata(client_info, cache_metadata)
                        print(f"   ✅ Updated cache metadata: {dates.min().date()} to {dates.max().date()}")
            except Exception as e:
                print(f"   ⚠️  Google Ads fetch failed: {e}")
                if cached_ads is not None:
                    print(f"   ✅ Using cached Google Ads data instead")
                    googleads_df = cached_ads
    elif not need_ads:
        # Use cached data
        cached_ads = load_cached_data(client_info, "googleads_data")
        if cached_ads is not None:
            googleads_df = cached_ads
    
    # Join data
    print("   Joining data...")
    joined_df = analysis_module.join_gmc_googleads_with_ga4(
        gmc_products_df,
        pd.DataFrame(),  # statuses
        pd.DataFrame(),  # inventory
        pd.DataFrame(),  # regional inventory
        pd.DataFrame(),  # local inventory
        {},  # reports
        googleads_df,
        pd.DataFrame(),  # ga4
        start_date,
        end_date,
    )
    
    if joined_df.empty:
        raise ValueError("No data available to train models. Please check data fetching.")
    
    print(f"   ✅ Joined data: {len(joined_df):,} rows")
    
    # Cache joined data and update metadata
    save_cached_data(client_info, "joined_data", joined_df)
    
    # Update cache metadata with date range
    if "Date" in joined_df.columns or "segments.date" in joined_df.columns:
        date_col = "Date" if "Date" in joined_df.columns else "segments.date"
        dates = pd.to_datetime(joined_df[date_col], errors='coerce').dropna()
        if not dates.empty:
            cache_metadata["data_start_date"] = str(dates.min().date())
            cache_metadata["data_end_date"] = str(dates.max().date())
            cache_metadata["last_updated"] = datetime.now().isoformat()
            save_cache_metadata(client_info, cache_metadata)
    
    # Run ML analysis to train models
    print("   Training ML models...")
    analysis_module.run_ml_analysis(joined_df, googleads_df)
    
    # Extract training data for parameter extraction
    training_data = joined_df.copy()
    
    # Get R² scores (stored globally after training)
    r2_conv = getattr(analysis_module, 'FOLDER3_RF_CONV_R2', None)
    r2_rev = getattr(analysis_module, 'FOLDER3_RF_REV_R2', None)
    
    # Return models, training data, and R² scores
    return (
        analysis_module.FOLDER3_RF_CONV_MODEL,
        analysis_module.FOLDER3_RF_REV_MODEL,
        analysis_module.FOLDER3_SCALER,
        analysis_module.FOLDER3_LABEL_ENCODERS,
        analysis_module.FOLDER3_FEATURE_COLUMNS,
        training_data,
        r2_conv,  # R² score for conversions
        r2_rev    # R² score for revenue
    )


def extract_parameter_ranges(training_data: pd.DataFrame, feature_columns: List[str], 
                            label_encoders: Dict[str, LabelEncoder]) -> Dict[str, Any]:
    """
    Extract available parameter ranges and unique values from training data.
    Only shows values that actually exist in THIS client's data.
    
    CRITICAL: Numeric features are identified by checking if they're in label_encoders.
    If a feature is NOT in label_encoders, it's numeric (even if stored as string in training data).
    
    Returns:
        Dict with 'numeric' and 'categorical' keys containing parameter info
    """
    if training_data is None or training_data.empty:
        return {"numeric": {}, "categorical": {}}
    
    numeric_features = []
    categorical_features = []
    
    # Identify numeric vs categorical features
    # KEY RULE: If feature is in label_encoders, it's categorical. Otherwise, it's numeric.
    for feat in feature_columns:
        if feat in label_encoders:
            # Categorical feature (has label encoder)
            categorical_features.append(feat)
        else:
            # Numeric feature (no label encoder = numeric)
            numeric_features.append(feat)
    
    param_ranges = {
        "numeric": {},
        "categorical": {}
    }
    
    # Extract numeric ranges - find original column names for .value features
    for feat in numeric_features:
        # For .value features, try to find the original column (before log transformation)
        original_col = feat.replace('.value', '') if feat.endswith('.value') else feat
        
        # Try to find the original column in training data
        if original_col in training_data.columns:
            # Get original values (before log transformation)
            original_values = pd.to_numeric(training_data[original_col], errors='coerce').fillna(0)
            original_min = float(original_values.min())
            original_max = float(original_values.max())
            original_mean = float(original_values.mean())
            original_median = float(original_values.median())
        elif feat in training_data.columns:
            # Feature exists but might be log-transformed - try to reverse
            log_values = pd.to_numeric(training_data[feat], errors='coerce').fillna(0)
            # Reverse log1p: expm1(log1p(x)) = x
            original_values = np.expm1(log_values)
            original_min = float(original_values.min())
            original_max = float(original_values.max())
            original_mean = float(original_values.mean())
            original_median = float(original_values.median())
        else:
            # Feature not found - use defaults
            original_min = 0.0
            original_max = 1000.0
            original_mean = 100.0
            original_median = 100.0
        
        param_ranges["numeric"][feat] = {
            "min": original_min,
            "max": original_max,
            "mean": original_mean,
            "median": original_median,
        }
    
    # Extract categorical unique values - ONLY from this client's data
    for feat in categorical_features:
        original_col = feat
        if original_col in training_data.columns:
            # Handle comma-separated values and remove NaN/None
            cat_values = training_data[original_col].astype(str)
            # Filter out NaN, None, empty strings
            cat_values = cat_values[~cat_values.isin(['nan', 'None', '', 'NaN', 'null', 'Null'])]
            cat_values = cat_values.str.split(',').str[0].str.strip()
            # Remove any remaining empty or invalid values
            cat_values = cat_values[cat_values != '']
            unique_vals = sorted(cat_values.unique().tolist())
            # Remove any remaining invalid values
            unique_vals = [v for v in unique_vals if v and v.lower() not in ['nan', 'none', 'null', '']]
            param_ranges["categorical"][feat] = {
                "unique_values": unique_vals,
                "count": len(unique_vals)
            }
        elif feat in label_encoders:
            # Try to find original column name
            # LabelEncoder was created from a column, try common variations
            possible_cols = [feat, feat.replace('_', ''), feat.lower(), feat.title()]
            found_col = None
            for col in possible_cols:
                if col in training_data.columns:
                    found_col = col
                    break
            
            if found_col:
                cat_values = training_data[found_col].astype(str)
                cat_values = cat_values[~cat_values.isin(['nan', 'None', '', 'NaN', 'null', 'Null'])]
                cat_values = cat_values.str.split(',').str[0].str.strip()
                cat_values = cat_values[cat_values != '']
                unique_vals = sorted(cat_values.unique().tolist())
                unique_vals = [v for v in unique_vals if v and v.lower() not in ['nan', 'none', 'null', '']]
                param_ranges["categorical"][feat] = {
                    "unique_values": unique_vals,
                    "count": len(unique_vals)
                }
    
    return param_ranges


def extract_model_parameters(conv_model, rev_model) -> Dict[str, Any]:
    """
    Extract model tuning parameters from trained models (supports multiple model types).
    
    Returns:
        Dict with model parameters and their explanations
    """
    if conv_model is None or rev_model is None:
        return {}
    
    # Detect model type
    model_type_conv = type(conv_model).__name__
    model_type_rev = type(rev_model).__name__
    
    params = {}
    explanations = {}
    
    # Extract parameters based on model type
    if 'RandomForest' in model_type_conv or 'RandomForest' in model_type_rev:
        # Random Forest parameters
        if 'RandomForest' in model_type_conv:
            params['conversions_model_type'] = 'Random Forest'
            params['n_estimators_conv'] = getattr(conv_model, 'n_estimators', None)
            params['max_depth_conv'] = getattr(conv_model, 'max_depth', None)
            params['min_samples_split_conv'] = getattr(conv_model, 'min_samples_split', None)
            params['min_samples_leaf_conv'] = getattr(conv_model, 'min_samples_leaf', None)
            params['max_features_conv'] = getattr(conv_model, 'max_features', None)
        if 'RandomForest' in model_type_rev:
            params['revenue_model_type'] = 'Random Forest'
            params['n_estimators_rev'] = getattr(rev_model, 'n_estimators', None)
            params['max_depth_rev'] = getattr(rev_model, 'max_depth', None)
            params['min_samples_split_rev'] = getattr(rev_model, 'min_samples_split', None)
            params['min_samples_leaf_rev'] = getattr(rev_model, 'min_samples_leaf', None)
            params['max_features_rev'] = getattr(rev_model, 'max_features', None)
    elif 'GradientBoosting' in model_type_conv or 'GradientBoosting' in model_type_rev:
        # Gradient Boosting parameters
        if 'GradientBoosting' in model_type_conv:
            params['conversions_model_type'] = 'Gradient Boosting'
            params['n_estimators_conv'] = getattr(conv_model, 'n_estimators', None)
            params['learning_rate_conv'] = getattr(conv_model, 'learning_rate', None)
            params['max_depth_conv'] = getattr(conv_model, 'max_depth', None)
            params['min_samples_split_conv'] = getattr(conv_model, 'min_samples_split', None)
            params['min_samples_leaf_conv'] = getattr(conv_model, 'min_samples_leaf', None)
        if 'GradientBoosting' in model_type_rev:
            params['revenue_model_type'] = 'Gradient Boosting'
            params['n_estimators_rev'] = getattr(rev_model, 'n_estimators', None)
            params['learning_rate_rev'] = getattr(rev_model, 'learning_rate', None)
            params['max_depth_rev'] = getattr(rev_model, 'max_depth', None)
            params['min_samples_split_rev'] = getattr(rev_model, 'min_samples_split', None)
            params['min_samples_leaf_rev'] = getattr(rev_model, 'min_samples_leaf', None)
    elif 'Ridge' in model_type_conv or 'Ridge' in model_type_rev:
        # Ridge Regression parameters
        if 'Ridge' in model_type_conv:
            params['conversions_model_type'] = 'Ridge Regression'
            params['alpha_conv'] = getattr(conv_model, 'alpha', None)
        if 'Ridge' in model_type_rev:
            params['revenue_model_type'] = 'Ridge Regression'
            params['alpha_rev'] = getattr(rev_model, 'alpha', None)
    elif 'Lasso' in model_type_conv or 'Lasso' in model_type_rev:
        # Lasso Regression parameters
        if 'Lasso' in model_type_conv:
            params['conversions_model_type'] = 'Lasso Regression'
            params['alpha_conv'] = getattr(conv_model, 'alpha', None)
        if 'Lasso' in model_type_rev:
            params['revenue_model_type'] = 'Lasso Regression'
            params['alpha_rev'] = getattr(rev_model, 'alpha', None)
    elif 'ElasticNet' in model_type_conv or 'ElasticNet' in model_type_rev:
        # ElasticNet parameters
        if 'ElasticNet' in model_type_conv:
            params['conversions_model_type'] = 'ElasticNet'
            params['alpha_conv'] = getattr(conv_model, 'alpha', None)
            params['l1_ratio_conv'] = getattr(conv_model, 'l1_ratio', None)
        if 'ElasticNet' in model_type_rev:
            params['revenue_model_type'] = 'ElasticNet'
            params['alpha_rev'] = getattr(rev_model, 'alpha', None)
            params['l1_ratio_rev'] = getattr(rev_model, 'l1_ratio', None)
    
    # Add model type info
    params['conversions_model'] = model_type_conv
    params['revenue_model'] = model_type_rev
    
    # Add explanations
    explanations['model_selection'] = f'Models are automatically selected by Folder 3 Phase 3 adaptive selection based on dataset characteristics. Conversions: {model_type_conv}, Revenue: {model_type_rev}.'
    
    return {
        'parameters': params,
        'explanations': explanations
    }

def extract_feature_importance(conv_model, rev_model, feature_columns: List[str]) -> Dict[str, pd.DataFrame]:
    """
    Extract feature importance from both models (supports Random Forest, Gradient Boosting, and linear models).
    
    Note: Models are trained on selected features only. We use FOLDER3_SELECTED_FEATURES_CONV/REV
    if available, otherwise fall back to using the length of importances/coef to slice feature_columns.
    
    Returns:
        Dict with 'conversions' and 'revenue' DataFrames containing feature importance
    """
    importance_dict = {}
    
    # Get selected features from global variables if available
    selected_features_conv = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_CONV', None)
    selected_features_rev = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_REV', None)
    
    # Conversions model
    if conv_model is not None:
        if hasattr(conv_model, 'feature_importances_'):
            # Tree-based models (Random Forest, Gradient Boosting)
            importances = conv_model.feature_importances_
            n_importances = len(importances)
            
            # Use selected features if available and lengths match exactly
            if selected_features_conv is not None:
                selected_len = len(selected_features_conv)
                if selected_len == n_importances:
                    model_features = list(selected_features_conv)  # Ensure it's a list
                else:
                    # Lengths don't match - use fallback
                    print(f"  ℹ️  Selected features length ({selected_len}) doesn't match importances ({n_importances}), using feature_columns")
                    if n_importances <= len(feature_columns):
                        model_features = list(feature_columns[:n_importances])
                    else:
                        # Shouldn't happen, but handle gracefully - truncate importances
                        print(f"  ⚠️  Warning: Model has {n_importances} features but feature_columns has {len(feature_columns)} - truncating")
                        importances = importances[:len(feature_columns)]
                        model_features = list(feature_columns)
            else:
                # No selected features available - use length-based slicing from feature_columns
                if n_importances <= len(feature_columns):
                    model_features = list(feature_columns[:n_importances])
                else:
                    # Shouldn't happen, but handle gracefully - truncate importances
                    print(f"  ⚠️  Warning: Model has {n_importances} features but feature_columns has {len(feature_columns)} - truncating")
                    importances = importances[:len(feature_columns)]
                    model_features = list(feature_columns)
            
            # Final length check - ensure exact match
            final_len = min(len(model_features), len(importances))
            if len(model_features) != len(importances):
                print(f"  ⚠️  Warning: Truncating to match lengths: {len(model_features)} features, {len(importances)} importances -> {final_len}")
                model_features = model_features[:final_len]
                importances = importances[:final_len]
            
            conv_importance = pd.DataFrame({
                'Feature': model_features,
                'Importance': importances
            }).sort_values('Importance', ascending=False)
            importance_dict['conversions'] = conv_importance
        elif hasattr(conv_model, 'coef_'):
            # Linear models (Ridge, Lasso, ElasticNet) - use absolute coefficients as importance
            coef = conv_model.coef_
            if coef.ndim > 1:
                coef = coef[0]  # Handle multi-output case
            coef = np.abs(coef)
            n_coef = len(coef)
            
            # Use selected features if available and lengths match exactly
            if selected_features_conv is not None:
                selected_len = len(selected_features_conv)
                if selected_len == n_coef:
                    model_features = list(selected_features_conv)  # Ensure it's a list
                else:
                    # Lengths don't match - use fallback
                    print(f"  ℹ️  Selected features length ({selected_len}) doesn't match coefficients ({n_coef}), using feature_columns")
                    if n_coef <= len(feature_columns):
                        model_features = list(feature_columns[:n_coef])
                    else:
                        # Shouldn't happen, but handle gracefully - truncate coef
                        print(f"  ⚠️  Warning: Model has {n_coef} features but feature_columns has {len(feature_columns)} - truncating")
                        coef = coef[:len(feature_columns)]
                        model_features = list(feature_columns)
            else:
                # No selected features available - use length-based slicing from feature_columns
                if n_coef <= len(feature_columns):
                    model_features = list(feature_columns[:n_coef])
                else:
                    # Shouldn't happen, but handle gracefully - truncate coef
                    print(f"  ⚠️  Warning: Model has {n_coef} features but feature_columns has {len(feature_columns)} - truncating")
                    coef = coef[:len(feature_columns)]
                    model_features = list(feature_columns)
            
            # Final length check - ensure exact match
            final_len = min(len(model_features), len(coef))
            if len(model_features) != len(coef):
                print(f"  ⚠️  Warning: Truncating to match lengths: {len(model_features)} features, {len(coef)} coefficients -> {final_len}")
                model_features = model_features[:final_len]
                coef = coef[:final_len]
            
            conv_importance = pd.DataFrame({
                'Feature': model_features,
                'Importance': coef
            }).sort_values('Importance', ascending=False)
            importance_dict['conversions'] = conv_importance
    
    # Revenue model
    if rev_model is not None:
        if hasattr(rev_model, 'feature_importances_'):
            # Tree-based models (Random Forest, Gradient Boosting)
            importances = rev_model.feature_importances_
            n_importances = len(importances)
            
            # Use selected features if available and lengths match exactly
            if selected_features_rev is not None:
                selected_len = len(selected_features_rev)
                if selected_len == n_importances:
                    model_features = list(selected_features_rev)  # Ensure it's a list
                else:
                    # Lengths don't match - use fallback
                    print(f"  ℹ️  Selected features length ({selected_len}) doesn't match importances ({n_importances}), using feature_columns")
                    if n_importances <= len(feature_columns):
                        model_features = list(feature_columns[:n_importances])
                    else:
                        # Shouldn't happen, but handle gracefully - truncate importances
                        print(f"  ⚠️  Warning: Model has {n_importances} features but feature_columns has {len(feature_columns)} - truncating")
                        importances = importances[:len(feature_columns)]
                        model_features = list(feature_columns)
            else:
                # No selected features available - use length-based slicing from feature_columns
                if n_importances <= len(feature_columns):
                    model_features = list(feature_columns[:n_importances])
                else:
                    # Shouldn't happen, but handle gracefully - truncate importances
                    print(f"  ⚠️  Warning: Model has {n_importances} features but feature_columns has {len(feature_columns)} - truncating")
                    importances = importances[:len(feature_columns)]
                    model_features = list(feature_columns)
            
            # Final length check - ensure exact match
            final_len = min(len(model_features), len(importances))
            if len(model_features) != len(importances):
                print(f"  ⚠️  Warning: Truncating to match lengths: {len(model_features)} features, {len(importances)} importances -> {final_len}")
                model_features = model_features[:final_len]
                importances = importances[:final_len]
            
            rev_importance = pd.DataFrame({
                'Feature': model_features,
                'Importance': importances
            }).sort_values('Importance', ascending=False)
            importance_dict['revenue'] = rev_importance
        elif hasattr(rev_model, 'coef_'):
            # Linear models (Ridge, Lasso, ElasticNet) - use absolute coefficients as importance
            coef = rev_model.coef_
            if coef.ndim > 1:
                coef = coef[0]  # Handle multi-output case
            coef = np.abs(coef)
            n_coef = len(coef)
            
            # Use selected features if available and lengths match exactly
            if selected_features_rev is not None:
                selected_len = len(selected_features_rev)
                if selected_len == n_coef:
                    model_features = list(selected_features_rev)  # Ensure it's a list
                else:
                    # Lengths don't match - use fallback
                    print(f"  ℹ️  Selected features length ({selected_len}) doesn't match coefficients ({n_coef}), using feature_columns")
                    if n_coef <= len(feature_columns):
                        model_features = list(feature_columns[:n_coef])
                    else:
                        # Shouldn't happen, but handle gracefully - truncate coef
                        print(f"  ⚠️  Warning: Model has {n_coef} features but feature_columns has {len(feature_columns)} - truncating")
                        coef = coef[:len(feature_columns)]
                        model_features = list(feature_columns)
            else:
                # No selected features available - use length-based slicing from feature_columns
                if n_coef <= len(feature_columns):
                    model_features = list(feature_columns[:n_coef])
                else:
                    # Shouldn't happen, but handle gracefully - truncate coef
                    print(f"  ⚠️  Warning: Model has {n_coef} features but feature_columns has {len(feature_columns)} - truncating")
                    coef = coef[:len(feature_columns)]
                    model_features = list(feature_columns)
            
            # Final length check - ensure exact match
            final_len = min(len(model_features), len(coef))
            if len(model_features) != len(coef):
                print(f"  ⚠️  Warning: Truncating to match lengths: {len(model_features)} features, {len(coef)} coefficients -> {final_len}")
                model_features = model_features[:final_len]
                coef = coef[:final_len]
            
            rev_importance = pd.DataFrame({
                'Feature': model_features,
                'Importance': coef
            }).sort_values('Importance', ascending=False)
            importance_dict['revenue'] = rev_importance
    
    return importance_dict

def plot_feature_importance(importance_dict: Dict[str, pd.DataFrame], output_dir: Path, client_name: str):
    """
    Create and save feature importance plots for both models.
    
    Args:
        importance_dict: Dict with 'conversions' and 'revenue' DataFrames
        output_dir: Directory to save the plot
        client_name: Client name for filename
    """
    if not importance_dict:
        return None
    
    # Create figure with subplots
    n_models = len(importance_dict)
    fig, axes = plt.subplots(1, n_models, figsize=(12 * n_models, 8))
    
    if n_models == 1:
        axes = [axes]
    
    plot_idx = 0
    
    # Plot conversions importance
    if 'conversions' in importance_dict:
        df = importance_dict['conversions'].head(20)  # Top 20 features
        ax = axes[plot_idx]
        ax.barh(range(len(df)), df['Importance'], color='#4dabf7')
        ax.set_yticks(range(len(df)))
        ax.set_yticklabels(df['Feature'], fontsize=9)
        ax.set_xlabel('Feature Importance', fontsize=11, fontweight='bold')
        ax.set_title(f'Top 20 Features - Conversions Model\n(Total: {len(importance_dict["conversions"])} features)', 
                    fontsize=12, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='x')
        ax.invert_yaxis()  # Top feature at top
        plot_idx += 1
    
    # Plot revenue importance
    if 'revenue' in importance_dict:
        df = importance_dict['revenue'].head(20)  # Top 20 features
        ax = axes[plot_idx]
        ax.barh(range(len(df)), df['Importance'], color='#51cf66')
        ax.set_yticks(range(len(df)))
        ax.set_yticklabels(df['Feature'], fontsize=9)
        ax.set_xlabel('Feature Importance', fontsize=11, fontweight='bold')
        ax.set_title(f'Top 20 Features - Revenue Model\n(Total: {len(importance_dict["revenue"])} features)', 
                    fontsize=12, fontweight='bold')
        ax.grid(True, alpha=0.3, axis='x')
        ax.invert_yaxis()  # Top feature at top
    
    plt.tight_layout()
    
    # Save plot
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    plot_path = output_dir / f"{client_name}_Feature_Importance_{timestamp}.png"
    plt.savefig(plot_path, dpi=150, bbox_inches='tight')
    plt.close()
    
    return plot_path

def display_model_info(model_params: Dict[str, Any], importance_dict: Dict[str, pd.DataFrame], 
                      plot_path: Optional[Path] = None):
    """
    Display model tuning parameters and feature importance information.
    """
    print("\n" + "=" * 80)
    print("MODEL TUNING PARAMETERS")
    print("=" * 80)
    
    if model_params and 'parameters' in model_params:
        params = model_params['parameters']
        explanations = model_params.get('explanations', {})
        
        print("\n📊 Current Model Configuration:\n")
        for param_name, param_value in params.items():
            if param_name == 'random_state' and param_value is None:
                continue
            explanation = explanations.get(param_name, '')
            print(f"  {param_name}: {param_value}")
            if explanation:
                print(f"    ℹ️  {explanation}")
            print()
    else:
        print("⚠️  Model parameters not available")
    
    print("\n" + "=" * 80)
    print("FEATURE IMPORTANCE")
    print("=" * 80)
    
    if importance_dict:
        if 'conversions' in importance_dict:
            print("\n📈 Top 10 Features - Conversions Model:")
            print("-" * 80)
            top_conv = importance_dict['conversions'].head(10)
            for idx, row in top_conv.iterrows():
                print(f"  {row['Feature']:40s} {row['Importance']:8.4f} ({row['Importance']*100:5.2f}%)")
        
        if 'revenue' in importance_dict:
            print("\n💰 Top 10 Features - Revenue Model:")
            print("-" * 80)
            top_rev = importance_dict['revenue'].head(10)
            for idx, row in top_rev.iterrows():
                print(f"  {row['Feature']:40s} {row['Importance']:8.4f} ({row['Importance']*100:5.2f}%)")
        
        if plot_path:
            print(f"\n📊 Full feature importance plot saved: {plot_path.name}")
            print(f"   Location: {plot_path}")
            print(f"   💡 Review this plot to see which features matter most before setting parameters!")
    else:
        print("⚠️  Feature importance not available")
    
    print("\n" + "=" * 80)
    print("💡 TIP: Features with higher importance have more impact on predictions.")
    print("   Focus on setting values for the top features shown above.")
    print("=" * 80)

def display_available_parameters(param_ranges: Dict[str, Any], importance_dict: Optional[Dict[str, pd.DataFrame]] = None):
    """Display available parameter ranges and values (filtered to this client's data only)."""
    print("\n" + "=" * 80)
    print("AVAILABLE PARAMETERS (Filtered to this client's data)")
    print("=" * 80)
    print("ℹ️  Only values that exist in this client's data are shown.")
    
    # Show feature importance ranking if available
    if importance_dict:
        print("\n💡 FEATURE IMPORTANCE RANKING:")
        print("   (Features are ordered by importance - most important first)")
        
        # Combine importance from both models (average)
        if 'conversions' in importance_dict and 'revenue' in importance_dict:
            conv_imp = importance_dict['conversions'].set_index('Feature')['Importance']
            rev_imp = importance_dict['revenue'].set_index('Feature')['Importance']
            combined_imp = ((conv_imp + rev_imp) / 2).sort_values(ascending=False)
            
            print("\n   Top 15 Features (by average importance):")
            for i, (feat, imp) in enumerate(combined_imp.head(15).items(), 1):
                marker = "⭐" if i <= 5 else "  "
                print(f"   {marker} {i:2d}. {feat:40s} {imp*100:5.2f}%")
        elif 'conversions' in importance_dict:
            print("\n   Top 15 Features (Conversions model):")
            for i, (idx, row) in enumerate(importance_dict['conversions'].head(15).iterrows(), 1):
                marker = "⭐" if i <= 5 else "  "
                print(f"   {marker} {i:2d}. {row['Feature']:40s} {row['Importance']*100:5.2f}%")
        elif 'revenue' in importance_dict:
            print("\n   Top 15 Features (Revenue model):")
            for i, (idx, row) in enumerate(importance_dict['revenue'].head(15).iterrows(), 1):
                marker = "⭐" if i <= 5 else "  "
                print(f"   {marker} {i:2d}. {row['Feature']:40s} {row['Importance']*100:5.2f}%")
    
    print("\n")
    
    if param_ranges["numeric"]:
        print("📊 NUMERIC PARAMETERS (enter any value within the range):")
        print("-" * 80)
        for feat, info in param_ranges["numeric"].items():
            print(f"\n  {feat}:")
            print(f"    Range: {info['min']:.6f} to {info['max']:.6f}")
            print(f"    Mean: {info['mean']:.6f}")
            print(f"    Median: {info['median']:.6f}")
            print(f"    ⚠️  You can enter any decimal value within this range (e.g., {info['min']:.6f} to {info['max']:.6f})")
    
    if param_ranges["categorical"]:
        print("\n📋 CATEGORICAL PARAMETERS (select from available values):")
        print("-" * 80)
        for feat, info in param_ranges["categorical"].items():
            print(f"\n  {feat}:")
            if info['count'] <= 20:
                print(f"    Available values ({info['count']}): {', '.join(info['unique_values'])}")
            else:
                print(f"    Available values ({info['count']}): {', '.join(info['unique_values'][:20])}")
                print(f"    ... and {info['count'] - 20} more values")
    
    print("\n💡 TIP: You can skip any parameter by pressing Enter (will use default/median value)")
    print()


def get_user_input(param_ranges: Dict[str, Any], feature_columns: List[str], 
                   label_encoders: Dict[str, LabelEncoder]) -> Dict[str, Any]:
    """Get user input for all parameters with validation."""
    user_input = {}
    
    print("\n" + "=" * 80)
    print("ENTER PARAMETER VALUES")
    print("=" * 80)
    print("\nEnter values for each parameter:")
    print("  - Press Enter to SKIP (parameter will not be used)")
    print("  - For numeric: enter any decimal value within the range")
    print("  - For categorical: enter one of the available values\n")
    
    # Get numeric inputs
    for feat in param_ranges.get("numeric", {}):
        info = param_ranges["numeric"][feat]
        min_val = info["min"]
        max_val = info["max"]
        default_val = info.get("median", info.get("mean", min_val))
        
        prompt = f"  {feat} [Range: {min_val:.6f} to {max_val:.6f}] (Enter to skip, default: {default_val:.6f}): "
        
        while True:
            try:
                val_str = input(prompt).strip()
                if not val_str:
                    # User skipped - don't include in input
                    print(f"    ⚠️  Skipped (parameter will use default/median)")
                    user_input[feat] = None  # Mark as skipped
                    break
                else:
                    val = float(val_str)
                    # Validate range
                    if val < min_val or val > max_val:
                        print(f"    ⚠️  Value {val:.6f} is outside range [{min_val:.6f}, {max_val:.6f}]")
                        print(f"    ⚠️  Please enter a value between {min_val:.6f} and {max_val:.6f}")
                        continue
                    user_input[feat] = val
                    print(f"    ✅ Accepted: {val:.6f}")
                    break
            except ValueError:
                print("    ⚠️  Invalid input. Please enter a number or press Enter to skip.")
    
    # Get categorical inputs (ONLY for features that are truly categorical)
    for feat in param_ranges.get("categorical", {}):
        # Double-check: if this feature is actually numeric (not in label_encoders), skip it
        # It should have been handled in numeric section above
        if feat not in label_encoders:
            # This is actually a numeric feature that got misclassified - skip it
            continue
            
        info = param_ranges["categorical"][feat]
        unique_vals = info["unique_values"]
        
        if not unique_vals:
            print(f"\n  {feat}: No values available (skipping)")
            user_input[feat] = None
            continue
        
        default_val = unique_vals[0]
        
        print(f"\n  {feat}:")
        if len(unique_vals) <= 10:
            print(f"    Available: {', '.join(unique_vals)}")
        else:
            print(f"    Available ({len(unique_vals)} values): {', '.join(unique_vals[:10])}...")
            print(f"    (Type to see if your value exists, or press Enter to skip)")
        prompt = f"    Enter value (Enter to skip, default: {default_val}): "
        
        while True:
            val = input(prompt).strip()
            if not val:
                # User skipped
                print(f"    ⚠️  Skipped (parameter will use default)")
                user_input[feat] = None
                break
            elif val not in unique_vals:
                print(f"    ⚠️  '{val}' not in available values for this client.")
                print(f"    ⚠️  Available: {', '.join(unique_vals[:10])}{'...' if len(unique_vals) > 10 else ''}")
                print(f"    ⚠️  Please enter one of the values above or press Enter to skip")
                continue
            else:
                user_input[feat] = val
                print(f"    ✅ Accepted: {val}")
                break
    
    # Get future date
    print("\n" + "-" * 80)
    while True:
        try:
            date_str = input("  Enter future date for prediction (YYYY-MM-DD, Enter for tomorrow): ").strip()
            if not date_str:
                future_date = date.today() + timedelta(days=1)
                print(f"    Using default: {future_date}")
            else:
                future_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            
            if future_date <= date.today():
                print("    ⚠️  Date must be in the future. Using tomorrow instead.")
                future_date = date.today() + timedelta(days=1)
            
            user_input["prediction_date"] = future_date
            break
        except ValueError:
            print("    ⚠️  Invalid date format. Use YYYY-MM-DD or press Enter for tomorrow.")
    
    return user_input


def preprocess_user_input(user_input: Dict[str, Any], feature_columns: List[str],
                         label_encoders: Dict[str, LabelEncoder], scaler: StandardScaler,
                         training_data: Optional[pd.DataFrame] = None,
                         selected_features: Optional[List[str]] = None) -> pd.DataFrame:
    """Preprocess user input the same way Folder 3 does.
    
    If user_input[feat] is None, uses median/default from training data.
    
    Args:
        selected_features: The actual features used by the model (if None, uses feature_columns)
        
    Note: The scaler was fit on ALL features, so we need to:
    1. Process ALL features first (to match scaler expectations)
    2. Scale ALL features
    3. Then select only the selected_features for the model
    """
    # Create a DataFrame with one row - process ALL features first (for scaler)
    X = pd.DataFrame(index=[0])
    
    # Process numeric features (apply log transformation) - process ALL features
    for feat in feature_columns:
        if feat in user_input and feat not in label_encoders:
            # Numeric feature
            val = user_input[feat]
            if val is None:
                # User skipped - use median from training data
                if training_data is not None and feat in training_data.columns:
                    # Get original column if .value feature
                    original_col = feat.replace('.value', '') if feat.endswith('.value') else feat
                    if original_col in training_data.columns:
                        median_val = float(training_data[original_col].median())
                    else:
                        median_val = float(training_data[feat].median())
                    val = median_val
                else:
                    val = 0.0
            
            # Apply log1p transformation (same as Folder 3)
            if isinstance(val, (int, float)):
                X[feat] = np.log1p(max(0, val))  # log1p(x) = log(1+x)
            else:
                X[feat] = 0.0
        elif feat in label_encoders:
            # Categorical feature - encode it
            le = label_encoders[feat]
            cat_val = user_input.get(feat)
            
            if cat_val is None:
                # User skipped - use most common value from training data
                if training_data is not None:
                    # Try to find original column
                    original_col = feat
                    possible_cols = [feat, feat.replace('_', ''), feat.lower(), feat.title()]
                    found_col = None
                    for col in possible_cols:
                        if col in training_data.columns:
                            found_col = col
                            break
                    
                    if found_col:
                        cat_values = training_data[found_col].astype(str)
                        cat_values = cat_values[~cat_values.isin(['nan', 'None', '', 'NaN', 'null', 'Null'])]
                        cat_values = cat_values.str.split(',').str[0].str.strip()
                        cat_values = cat_values[cat_values != '']
                        if len(cat_values) > 0:
                            cat_val = cat_values.mode()[0] if len(cat_values.mode()) > 0 else cat_values.iloc[0]
                        else:
                            cat_val = "Unknown"
                    else:
                        cat_val = "Unknown"
                else:
                    cat_val = "Unknown"
            
            # Handle comma-separated values
            cat_val = str(cat_val).split(',')[0].strip()
            try:
                # Try to transform - if value not seen, use 0 (Unknown)
                if cat_val in le.classes_:
                    X[feat] = le.transform([cat_val])[0]
                else:
                    # Value not in training - use 0 or most common
                    X[feat] = 0
            except Exception:
                X[feat] = 0
        else:
            # Missing feature - fill with 0
            X[feat] = 0.0
    
    # Ensure all feature columns are present (scaler expects ALL features)
    missing_cols = set(feature_columns) - set(X.columns)
    for col in missing_cols:
        X[col] = 0.0
    
    # Reorder columns to match training (scaler expects ALL features in correct order)
    X = X[feature_columns]
    
    # Scale ALL features first (scaler was fit on all features)
    X_scaled = scaler.transform(X)
    X_scaled = pd.DataFrame(X_scaled, columns=feature_columns)
    
    # Now select only the selected features for the model (if available)
    if selected_features is not None:
        # Ensure we only have the features the model expects
        # Verify all selected features exist in X_scaled
        missing = set(selected_features) - set(X_scaled.columns)
        if missing:
            print(f"  ⚠️  Warning: Selected features {missing} not found in scaled data - will skip")
            selected_features = [f for f in selected_features if f in X_scaled.columns]
        
        # CRITICAL: Select features in the EXACT order they appear in selected_features
        # This order must match the order the model was trained on
        X_scaled = X_scaled[selected_features].copy()  # Use .copy() to ensure we get a new DataFrame
        
        # Verify we have exactly the right features in the right order
        if list(X_scaled.columns) != selected_features:
            print(f"  ⚠️  Warning: Feature order mismatch! Reordering to match model expectations...")
            print(f"  Expected order: {selected_features}")
            print(f"  Got order: {list(X_scaled.columns)}")
            # Reorder to match exactly
            X_scaled = X_scaled[selected_features].copy()
        
        if set(X_scaled.columns) != set(selected_features):
            print(f"  ⚠️  Warning: Feature mismatch after selection!")
            print(f"  Expected: {set(selected_features)}")
            print(f"  Got: {set(X_scaled.columns)}")
        else:
            print(f"  ✅ Preprocessed data has {len(X_scaled.columns)} features in correct order matching model expectations")
    
    return X_scaled


def make_prediction(X_scaled_conv: pd.DataFrame, X_scaled_rev: pd.DataFrame, conv_model, rev_model,
                   training_data: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
    """Make predictions using trained models with confidence intervals.
    
    Args:
        X_scaled_conv: Preprocessed features for conversions model (in correct order)
        X_scaled_rev: Preprocessed features for revenue model (in correct order)
        conv_model: Conversions model
        rev_model: Revenue model
        training_data: Training data for calculating prediction intervals
        
    Returns:
        Dict with predictions and confidence intervals
    """
    # Debug: Verify features match model expectations
    print(f"  ℹ️  Passing {len(X_scaled_conv.columns)} features to conversions model: {list(X_scaled_conv.columns)}")
    predicted_conversions = conv_model.predict(X_scaled_conv)[0]
    
    print(f"  ℹ️  Passing {len(X_scaled_rev.columns)} features to revenue model: {list(X_scaled_rev.columns)}")
    predicted_revenue = rev_model.predict(X_scaled_rev)[0]
    
    # Handle multi-output case (if model returns array)
    if isinstance(predicted_conversions, np.ndarray):
        predicted_conversions = predicted_conversions[0]
    if isinstance(predicted_revenue, np.ndarray):
        predicted_revenue = predicted_revenue[0]
    
    # Calculate confidence intervals (95% prediction intervals)
    # For tree-based models, we can use prediction variance if available
    # For linear models, we use residual standard error
    conv_ci_lower, conv_ci_upper = None, None
    rev_ci_lower, rev_ci_upper = None, None
    
    try:
        # Try to get prediction intervals from tree-based models
        if hasattr(conv_model, 'estimators_') and len(conv_model.estimators_) > 0:
            # Random Forest or Gradient Boosting - use quantile prediction
            try:
                # Get predictions from all trees
                tree_preds = np.array([tree.predict(X_scaled_conv)[0] for tree in conv_model.estimators_])
                conv_ci_lower = np.percentile(tree_preds, 2.5)
                conv_ci_upper = np.percentile(tree_preds, 97.5)
            except:
                pass
        
        if hasattr(rev_model, 'estimators_') and len(rev_model.estimators_) > 0:
            try:
                tree_preds = np.array([tree.predict(X_scaled_rev)[0] for tree in rev_model.estimators_])
                rev_ci_lower = np.percentile(tree_preds, 2.5)
                rev_ci_upper = np.percentile(tree_preds, 97.5)
            except:
                pass
        
        # Fallback: Use residual-based intervals if training data available
        if (conv_ci_lower is None or conv_ci_upper is None) and training_data is not None:
            # Estimate prediction interval using residual standard error
            # This is a simplified approach - for production, use proper prediction intervals
            try:
                from sklearn.metrics import mean_squared_error
                # Get training predictions
                if hasattr(conv_model, 'predict'):
                    # Estimate residual std (simplified)
                    conv_std = np.std([predicted_conversions]) * 0.2  # Rough estimate
                    conv_ci_lower = max(0, predicted_conversions - 1.96 * conv_std)
                    conv_ci_upper = predicted_conversions + 1.96 * conv_std
            except:
                pass
        
        if (rev_ci_lower is None or rev_ci_upper is None) and training_data is not None:
            try:
                rev_std = np.std([predicted_revenue]) * 0.2  # Rough estimate
                rev_ci_lower = max(0, predicted_revenue - 1.96 * rev_std)
                rev_ci_upper = predicted_revenue + 1.96 * rev_std
            except:
                pass
    except Exception as e:
        print(f"  ⚠️  Could not calculate confidence intervals: {e}")
    
    return {
        "conversions": max(0, float(predicted_conversions)),
        "revenue": max(0, float(predicted_revenue)),
        "conversions_ci": (conv_ci_lower, conv_ci_upper) if conv_ci_lower is not None else None,
        "revenue_ci": (rev_ci_lower, rev_ci_upper) if rev_ci_lower is not None else None
    }


def display_results(predictions: Dict[str, Any], prediction_date: date, user_input: Dict[str, Any],
                   r2_conv: Optional[float] = None, r2_rev: Optional[float] = None,
                   model_type_conv: Optional[str] = None, model_type_rev: Optional[str] = None,
                   training_data: Optional[pd.DataFrame] = None, user_input_dict: Optional[Dict] = None):
    """Display prediction results with model performance metrics and confidence intervals."""
    print("\n" + "=" * 80)
    print("PREDICTION RESULTS")
    print("=" * 80)
    print(f"\n📅 Prediction Date: {prediction_date}")
    
    # Display model types
    if model_type_conv or model_type_rev:
        print(f"\n🤖 MODEL TYPES:")
        if model_type_conv:
            print(f"   Conversions: {model_type_conv}")
        if model_type_rev:
            print(f"   Revenue: {model_type_rev}")
    
    print(f"\n📊 PREDICTED METRICS:")
    print(f"   Conversions: {predictions['conversions']:.2f}")
    
    # Display confidence intervals if available
    if predictions.get('conversions_ci'):
        ci_lower, ci_upper = predictions['conversions_ci']
        print(f"   Conversions 95% CI: [{ci_lower:.2f}, {ci_upper:.2f}]")
        print(f"   Uncertainty Range: ±{((ci_upper - ci_lower) / 2):.2f}")
    
    print(f"   Revenue (USD): ${predictions['revenue']:,.2f}")
    
    if predictions.get('revenue_ci'):
        ci_lower, ci_upper = predictions['revenue_ci']
        print(f"   Revenue 95% CI: [${ci_lower:,.2f}, ${ci_upper:,.2f}]")
        print(f"   Uncertainty Range: ±${((ci_upper - ci_lower) / 2):,.2f}")
    
    # Check if predictions are outside training data range
    if training_data is not None and user_input_dict:
        print(f"\n⚠️  DATA RANGE VALIDATION:")
        warnings = []
        for key, val in user_input_dict.items():
            if key != "prediction_date" and val is not None and key in training_data.columns:
                try:
                    training_vals = pd.to_numeric(training_data[key], errors='coerce').dropna()
                    if not training_vals.empty:
                        min_val = training_vals.min()
                        max_val = training_vals.max()
                        if val < min_val or val > max_val:
                            warnings.append(f"   {key}: {val} is outside training range [{min_val:.2f}, {max_val:.2f}]")
                except:
                    pass
        
        if warnings:
            print("   ⚠️  WARNING: Some inputs are outside training data range:")
            for warning in warnings[:5]:  # Show first 5
                print(warning)
            if len(warnings) > 5:
                print(f"   ... and {len(warnings) - 5} more warnings")
            print("   Predictions may be less reliable for these values.")
        else:
            print("   ✅ All inputs are within training data range")
    
    # Display model performance (R² scores)
    if r2_conv is not None or r2_rev is not None:
        print(f"\n📈 MODEL PERFORMANCE (R² Score):")
        if r2_conv is not None:
            print(f"   Conversions Model R²: {r2_conv:.4f} ({r2_conv*100:.2f}% variance explained)")
            if r2_conv < 0.3:
                print(f"      ⚠️  Low R² - model has limited predictive power for conversions")
            elif r2_conv < 0.6:
                print(f"      ℹ️  Moderate R² - model explains some variance")
            else:
                print(f"      ✅ Good R² - model has strong predictive power")
        if r2_rev is not None:
            print(f"   Revenue Model R²: {r2_rev:.4f} ({r2_rev*100:.2f}% variance explained)")
            if r2_rev < 0.3:
                print(f"      ⚠️  Low R² - model has limited predictive power for revenue")
            elif r2_rev < 0.6:
                print(f"      ℹ️  Moderate R² - model explains some variance")
            else:
                print(f"      ✅ Good R² - model has strong predictive power")
        print(f"\n   💡 R² Interpretation:")
        print(f"      - R² = 1.0: Perfect predictions (100% variance explained)")
        print(f"      - R² = 0.7: Good model (70% variance explained)")
        print(f"      - R² = 0.5: Moderate model (50% variance explained)")
        print(f"      - R² = 0.0: Model performs no better than average")
        print(f"      - R² < 0.0: Model performs worse than average")
    
    print(f"\n📋 INPUT PARAMETERS USED:")
    for key, val in user_input.items():
        if key != "prediction_date":
            if val is None:
                print(f"   {key}: [Skipped - using default]")
            else:
                print(f"   {key}: {val}")
    print("\n" + "=" * 80)


###############################################################################
# MAIN EXECUTION
###############################################################################


def select_client() -> Dict[str, Optional[str]]:
    """Allow user to select a client from the CLIENTS_LIST."""
    print("\n" + "=" * 80)
    print("SELECT CLIENT")
    print("=" * 80)
    print("\nAvailable clients:\n")
    
    clients = CLIENTS_LIST
    for i, client in enumerate(clients, 1):
        print(f"  {i:2d}. {client['name']}")
    
    print(f"\n  {len(clients) + 1:2d}. Use default ({DEFAULT_CLIENT['name']})")
    
    while True:
        try:
            choice = input(f"\nSelect client (1-{len(clients) + 1}): ").strip()
            if not choice:
                choice = str(len(clients) + 1)  # Default to last option
            
            choice_num = int(choice)
            if 1 <= choice_num <= len(clients):
                selected = clients[choice_num - 1]
                print(f"\n✅ Selected: {selected['name']}")
                return selected
            elif choice_num == len(clients) + 1:
                print(f"\n✅ Using default: {DEFAULT_CLIENT['name']}")
                return DEFAULT_CLIENT
            else:
                print(f"⚠️  Please enter a number between 1 and {len(clients) + 1}")
        except ValueError:
            print("⚠️  Please enter a valid number")
        except Exception as e:
            print(f"⚠️  Error: {e}")


def main():
    """Main function for prediction demo."""
    print("=" * 80)
    print("ML PREDICTION DEMO")
    print("=" * 80)
    print("\nThis tool uses Folder 3 ML models (adaptively selected: Random Forest,")
    print("Gradient Boosting, Ridge, Lasso, or ElasticNet) to predict conversions")
    print("and revenue based on product attributes.")
    print("\n⚠️  NOTE: This will gather data and train models for the selected client only.")
    print("   It does NOT need to gather data for all clients.")
    print("   The best model type is automatically selected by Folder 3 Phase 3.\n")
    
    # Select client
    client_info = select_client()
    
    # Load or train models
    try:
        print("\n⏳ This will fetch 1.5 years of data for the selected client.")
        print("   This process cannot be faster - it needs historical data to train accurate models.")
        print("   Estimated time: 2-5 minutes depending on data size.\n")
        
        rf_conv, rf_rev, scaler, label_encoders, feature_columns, training_data, r2_conv, r2_rev = load_or_train_models(client_info)
        
        if rf_conv is None or rf_rev is None:
            print("❌ ERROR: Failed to load or train models")
            return
        
        print("✅ Models ready!")
        if r2_conv is not None and r2_rev is not None:
            print(f"   Model Performance: Conversions R²={r2_conv:.4f}, Revenue R²={r2_rev:.4f}")
        
        # Extract model tuning parameters
        print("\nExtracting model tuning parameters...")
        model_params = extract_model_parameters(rf_conv, rf_rev)
        
        # Display model types
        if model_params and 'parameters' in model_params:
            params = model_params['parameters']
            conv_type = params.get('conversions_model', 'Unknown')
            rev_type = params.get('revenue_model', 'Unknown')
            print(f"   ✅ Conversions model: {conv_type}")
            print(f"   ✅ Revenue model: {rev_type}")
        
        # Extract feature importance
        print("Extracting feature importance...")
        importance_dict = extract_feature_importance(rf_conv, rf_rev, feature_columns)
        
        # Create and save feature importance plot
        plot_path = None
        if importance_dict:
            print("Creating feature importance plot...")
            plot_path = plot_feature_importance(importance_dict, OUTPUT_DIR, client_info["name"])
            if plot_path:
                print(f"   ✅ Plot saved: {plot_path.name}")
        
        # Display model info (parameters + feature importance)
        display_model_info(model_params, importance_dict, plot_path)
        
        # Show model type info
        if model_params and 'parameters' in model_params:
            params = model_params['parameters']
            conv_type = params.get('conversions_model', 'Unknown')
            rev_type = params.get('revenue_model', 'Unknown')
            print(f"\n💡 Model Types Selected by Folder 3 Phase 3:")
            print(f"   Conversions: {conv_type}")
            print(f"   Revenue: {rev_type}")
            print(f"   (These models were automatically selected based on dataset characteristics)")
        
        # Extract parameter ranges (filtered to this client's data only)
        print("\nExtracting available parameter ranges (filtered to this client's data)...")
        param_ranges = extract_parameter_ranges(training_data, feature_columns, label_encoders)
        
        if not param_ranges["numeric"] and not param_ranges["categorical"]:
            print("⚠️  WARNING: Could not extract parameter ranges from training data")
            print("   You can still enter values manually, but ranges won't be shown.")
        
        # Display available parameters (with importance ranking)
        display_available_parameters(param_ranges, importance_dict)
        
        # Get user input
        user_input = get_user_input(param_ranges, feature_columns, label_encoders)
        prediction_date = user_input.pop("prediction_date")
        
        # Preprocess input
        print("\nPreprocessing input...")
        # Get selected features for conversions model (these are the features the model was actually trained on)
        # IMPORTANT: We need separate feature lists for conv and rev models as they may differ
        selected_features_conv = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_CONV', None)
        selected_features_rev = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_REV', None)
        
        # For conversions model, get features in the exact order the model expects
        if selected_features_conv is None:
            # If not stored, try to get from the model itself (sklearn stores feature names in training order)
            if hasattr(rf_conv, 'feature_names_in_'):
                selected_features_conv = list(rf_conv.feature_names_in_)
                print(f"  ℹ️  Got selected features from conversions model: {len(selected_features_conv)} features in order: {selected_features_conv}")
            else:
                print(f"  ⚠️  No selected features available for conversions model, using all features")
        else:
            print(f"  ℹ️  Using stored selected features for conversions: {len(selected_features_conv)} features")
        
        # Preprocess for conversions model (we'll preprocess separately for revenue if needed)
        X_scaled_conv = preprocess_user_input(user_input, feature_columns, label_encoders, scaler, training_data, selected_features=selected_features_conv)
        
        # For revenue model, get features in the exact order it expects
        if selected_features_rev is None:
            if hasattr(rf_rev, 'feature_names_in_'):
                selected_features_rev = list(rf_rev.feature_names_in_)
                print(f"  ℹ️  Got selected features from revenue model: {len(selected_features_rev)} features in order: {selected_features_rev}")
        else:
            print(f"  ℹ️  Using stored selected features for revenue: {len(selected_features_rev)} features")
        
        # Preprocess for revenue model (if different from conv)
        if selected_features_rev is not None and selected_features_rev != selected_features_conv:
            X_scaled_rev = preprocess_user_input(user_input, feature_columns, label_encoders, scaler, training_data, selected_features=selected_features_rev)
        else:
            X_scaled_rev = X_scaled_conv.copy()
        
        # Use conversions features for prediction (both models may use same features)
        X_scaled = X_scaled_conv
        
        # Make prediction
        print("Making prediction...")
        predictions = make_prediction(X_scaled_conv, X_scaled_rev, rf_conv, rf_rev)
        
        # Display results
        display_results(predictions, prediction_date, user_input, r2_conv, r2_rev)
        
        # Ask if user wants to make another prediction
        while True:
            again = input("\nMake another prediction? (y/n): ").strip().lower()
            if again == 'y':
                user_input = get_user_input(param_ranges, feature_columns, label_encoders)
                prediction_date = user_input.pop("prediction_date")
                # Get selected features (same as first prediction)
                selected_features_conv = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_CONV', None)
                if selected_features_conv is None and hasattr(rf_conv, 'feature_names_in_'):
                    selected_features_conv = list(rf_conv.feature_names_in_)
                
                selected_features_rev = getattr(analysis_module, 'FOLDER3_SELECTED_FEATURES_REV', None)
                if selected_features_rev is None and hasattr(rf_rev, 'feature_names_in_'):
                    selected_features_rev = list(rf_rev.feature_names_in_)
                
                # Preprocess for both models
                X_scaled_conv = preprocess_user_input(user_input, feature_columns, label_encoders, scaler, training_data, selected_features=selected_features_conv)
                if selected_features_rev is not None and selected_features_rev != selected_features_conv:
                    X_scaled_rev = preprocess_user_input(user_input, feature_columns, label_encoders, scaler, training_data, selected_features=selected_features_rev)
                else:
                    X_scaled_rev = X_scaled_conv.copy()
                
                predictions = make_prediction(X_scaled_conv, X_scaled_rev, rf_conv, rf_rev)
                display_results(predictions, prediction_date, user_input, r2_conv, r2_rev)
            elif again == 'n':
                print("\n✅ Demo complete!")
                break
            else:
                print("Please enter 'y' or 'n'")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

