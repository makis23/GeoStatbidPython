"""
Multivariate Feature Selection – Standalone Script
===================================================
Loads cached joined_data for each client, builds the feature matrix, and runs:
  • Global multivariate: Ridge, Lasso, RandomForest, GradientBoosting on selected features
    (includes Conversions and categoricals from final dataset; choose model by holdout metrics).
  • Two-variable ML: spend vs revenue (linear, quadratic, log); best by AIC.
  • By-brand models: one Ridge per brand (when enough rows); metrics show reliability.
  • Per-product models: one Ridge + two-var per product (when enough rows).
  • EDA and feature selection reports; no fixed thresholds – models chosen by their metrics.

Usage:
  python multivariate_feature_selection_standalone.py              # run all clients with cache
  python multivariate_feature_selection_standalone.py all          # same
  python multivariate_feature_selection_standalone.py GoalieMonkey # single client
"""

import pickle
import warnings
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any

import pandas as pd
import numpy as np

warnings.filterwarnings("ignore")

try:
    from scipy.optimize import curve_fit
    from scipy.stats import linregress
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

# Paths (same as main analyzer)
BASE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASE_DIR / "cache"
OUTPUT_DIR = BASE_DIR / "results" / "Multivariate_Feature_Selection"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Default client (single run)
DEFAULT_CLIENT = "BaseballMonkey"
# All 5 clients that typically have joined_data cache (Monkey family + same pipeline)
ALL_CACHED_CLIENTS = [
    "BaseballMonkey",
    "GoalieMonkey",
    "HockeyMonkey",
    "LacrosseMonkey",
    "HockeyMonkey CA",
]
TARGET_PREFERENCE = ["Revenue (USD)", "Conversion Value (USD)"]
LEAKAGE_AND_ID_COLS = {
    "revenue (usd)", "conversion value (usd)", "ga4 revenue", "ga4 purchases",
    "id", "offerid", "title", "product_title", "product name", "link", "imagelink",
    "description", "gtin", "mpn", "itemgroupid",
}
MAX_CAT_LEVELS = 25


def get_cache_path(client_label: str) -> Path:
    safe = client_label.replace(" ", "_").replace("/", "_")
    return CACHE_DIR / f"{safe}_joined_data.pkl"


def load_cached_joined_data(client_label: str) -> Optional[pd.DataFrame]:
    path = get_cache_path(client_label)
    if not path.exists():
        print(f"  Cache not found: {path}")
        return None
    try:
        with open(path, "rb") as f:
            df = pickle.load(f)
        print(f"  Loaded {len(df):,} rows, {len(df.columns)} columns from {path.name}")
        return df
    except Exception as e:
        print(f"  Error loading cache: {e}")
        return None


def load_margin_data(client_name: str) -> pd.DataFrame:
    margin_file = BASE_DIR / f"{client_name} Margin.csv"
    if not margin_file.exists():
        if client_name == "HockeyMonkey CA":
            margin_file = BASE_DIR / "HockeyMonkeyCA Margin.csv"
        elif client_name == "HockeyMonkey":
            margin_file = BASE_DIR / "HockeyMonkeyUS Margin.csv"
    if not margin_file.exists():
        return pd.DataFrame()
    try:
        df = pd.read_csv(margin_file)
        if "Brand" not in df.columns and "brand" in df.columns:
            df["Brand"] = df["brand"]
        if "Margin_Pct" not in df.columns and "margin" in df.columns:
            m = pd.to_numeric(df["margin"], errors="coerce")
            df["Margin_Pct"] = m * 100 if m.max() <= 1.5 else m
        return df
    except Exception:
        return pd.DataFrame()


def build_feature_matrix_and_meta(
    joined_df: pd.DataFrame,
    client_name: str,
) -> Optional[Tuple[pd.DataFrame, np.ndarray, Optional[pd.DataFrame], List[str], Optional[np.ndarray], List[str], str]]:
    """
    Build X (DataFrame), y, df_meta, feature_names, dates, zero_var_dropped, target_col.
    Same logic as prepare_product_level_data_for_modeling; returns also list of dropped zero-var columns and target name.
    """
    if joined_df is None or joined_df.empty:
        return None

    df = joined_df.copy()
    target_col = None
    for col in TARGET_PREFERENCE:
        if col in df.columns:
            target_col = col
            break
    if target_col is None:
        print("  No target column (Revenue (USD) or Conversion Value (USD)) found.")
        return None

    df[target_col] = pd.to_numeric(df[target_col], errors="coerce")
    df = df[df[target_col].notna() & (df[target_col] > 0)].copy()
    if df.empty:
        print("  No rows with positive revenue.")
        return None

    # Numeric features
    numeric_cols = []
    for col in df.columns:
        if col == target_col:
            continue
        col_l = str(col).lower()
        if col_l in LEAKAGE_AND_ID_COLS:
            continue
        if any(k in col_l for k in ["margin_pct", "cost_product", "cogs"]):
            continue
        if any(k in col_l for k in ["cost", "click", "impression", "conversion", "revenue", "purchase", "price"]):
            numeric_cols.append(col)
        elif "shippingweight" in col_l:
            numeric_cols.append(col)

    X_num = pd.DataFrame(index=df.index)
    for col in numeric_cols:
        try:
            X_num[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        except Exception:
            continue

    # No Target COS / margin / COGS in this script – ML methods only

    # Categorical
    cat_keywords = [
        "brand", "googleproductcategory", "google product category",
        "producttypes", "product types", "color", "sizes", "agegroup", "age group",
        "gender", "availability", "shippinglabel", "shipping label", "channel",
        "customlabel2", "customlabel0", "condition",
    ]
    cat_cols = []
    for col in df.columns:
        col_l = str(col).lower().replace(" ", "")
        if col_l in LEAKAGE_AND_ID_COLS:
            continue
        if col_l in ["brand", "googleproductcategory"]:
            cat_cols.append(col)
        elif any(kw in col_l for kw in cat_keywords):
            cat_cols.append(col)

    X_cat = pd.DataFrame(index=df.index)
    for col in cat_cols:
        try:
            s = df[col].astype(str).fillna("unknown")
            top_levels = s.value_counts().head(MAX_CAT_LEVELS).index.tolist()
            s_limited = s.where(s.isin(top_levels), "other")
            dummies = pd.get_dummies(s_limited, prefix=col, drop_first=True)
            X_cat = pd.concat([X_cat, dummies], axis=1)
        except Exception:
            continue

    # Date features
    dates_arr = None
    X_date = pd.DataFrame(index=df.index)
    if "Date" in df.columns:
        dt = pd.to_datetime(df["Date"], errors="coerce")
        dates_arr = dt.values
        X_date["month"] = dt.dt.month.fillna(0).astype(int)
        X_date["dayofweek"] = dt.dt.dayofweek.fillna(0).astype(int)
        if dt.dt.year.nunique() > 1:
            X_date["year"] = dt.dt.year.fillna(0).astype(int)

    X_all = pd.concat([X_num, X_cat, X_date], axis=1)

    # Drop zero variance (for modeling we would drop; for EDA we report before and after)
    zero_var_cols = [c for c in X_all.columns if X_all[c].nunique() <= 1]
    X_all_after = X_all.drop(columns=zero_var_cols) if zero_var_cols else X_all.copy()

    if X_all_after.empty:
        print("  No features left after dropping zero-variance.")
        return None

    y = df[target_col].values
    feature_names = list(X_all_after.columns)
    brand_col = next((c for c in ["Brand", "brand"] if c in df.columns), None)
    cost_col = next((c for c in ["Cost (USD)", "Cost"] if c in df.columns), None)
    entity_col = next((c for c in ["Product Name", "Product Title", "Normalized_Product_Name"] if c in df.columns), None) or brand_col
    if brand_col and cost_col:
        df_meta = df[[brand_col, cost_col, entity_col]].copy()
        df_meta.columns = ["Brand", "Cost", "Entity"]
    else:
        df_meta = None

    return (X_all_after, y, df_meta, feature_names, dates_arr, zero_var_cols, target_col)


def run_eda_and_feature_selection(
    X: pd.DataFrame,
    y: np.ndarray,
    feature_names: List[str],
    zero_var_dropped: List[str],
    target_col_name: str,
    client_label: str,
) -> Tuple[List[str], List[str]]:
    """Generate EDA and Feature Selection report lines. Returns (eda_lines, fs_lines)."""
    n_rows, n_features = X.shape
    y_min, y_max = float(np.nanmin(y)), float(np.nanmax(y))
    y_mean, y_median = float(np.nanmean(y)), float(np.nanmedian(y))
    y_std = float(np.nanstd(y)) if len(y) > 1 else 0.0

    # --- EDA report ---
    eda_lines = [
        "=" * 80,
        f"MULTIVARIATE EDA – {client_label}",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "1. DATASET SUMMARY",
        "-" * 40,
        f"  Rows (positive revenue): {n_rows:,}",
        f"  Features (after zero-variance drop): {n_features}",
        f"  Target: {target_col_name}",
        f"  Target stats: min={y_min:.2f}, max={y_max:.2f}, mean={y_mean:.2f}, median={y_median:.2f}, std={y_std:.2f}",
        "",
        "2. ZERO-VARIANCE FEATURES DROPPED (not suitable for model)",
        "-" * 40,
    ]
    if zero_var_dropped:
        eda_lines.append(f"  Count: {len(zero_var_dropped)}")
        for c in zero_var_dropped[:50]:
            eda_lines.append(f"    • {c}")
        if len(zero_var_dropped) > 50:
            eda_lines.append(f"    ... and {len(zero_var_dropped) - 50} more")
    else:
        eda_lines.append("  None.")
    eda_lines.extend(["", "3. FEATURE-BY-FEATURE SUMMARY", "-" * 40])

    # Per-feature: type, non-null count, % null, variance (numeric), unique (cat), correlation with y (numeric)
    numeric_feature_names = X.select_dtypes(include=[np.number]).columns.tolist()
    for col in feature_names:
        s = X[col]
        n_ok = s.notna().sum()
        pct_null = 100.0 * (1 - n_ok / len(s)) if len(s) else 0
        if col in numeric_feature_names:
            var = float(s.var()) if n_ok > 1 else 0.0
            try:
                corr = float(np.corrcoef(s.values.astype(float), y)[0, 1]) if n_ok > 1 and np.std(y) > 0 else np.nan
            except Exception:
                corr = np.nan
            corr_str = f", corr_with_target={corr:.4f}" if not np.isnan(corr) else ", corr_with_target=N/A"
            eda_lines.append(f"  • {col}: numeric, n_ok={n_ok}, null%={pct_null:.2f}, var={var:.6g}{corr_str}")
        else:
            n_unique = s.nunique()
            eda_lines.append(f"  • {col}: categorical/dummy, n_ok={n_ok}, null%={pct_null:.2f}, unique={n_unique}")

    eda_lines.extend([
        "",
        "4. CORRELATION WITH TARGET (numeric features only, ranked by |r|)",
        "-" * 40,
    ])
    corr_list = []
    for col in numeric_feature_names:
        try:
            r = np.corrcoef(X[col].values.astype(float), y)[0, 1]
            if np.isfinite(r):
                corr_list.append((col, float(r)))
        except Exception:
            pass
    corr_list.sort(key=lambda x: -abs(x[1]))
    for col, r in corr_list[:40]:
        eda_lines.append(f"  • {col}: r = {r:.4f}")
    if len(corr_list) > 40:
        eda_lines.append(f"  ... and {len(corr_list) - 40} more numeric features")

    # --- Feature selection report ---
    fs_lines = [
        "=" * 80,
        f"FEATURE SELECTION REPORT – {client_label}",
        "=" * 80,
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "HOW TO USE THIS REPORT (for you or for an AI assistant)",
        "-" * 40,
        "  This report supports deciding which model and scope to use. Share the full report (or",
        "  Section 11 + the tier sections you care about) and ask: which method/tier to choose?",
        "  • Section 9  = GLOBAL MULTIVARIATE (Ridge, Lasso, RF, GBM) – one model, all data; features chosen at runtime (top M by Ridge |coef| on train).",
        "  • Section 10 = GLOBAL TWO-VARIABLE (spend vs revenue: linear, quadratic, logarithmic).",
        "  • Section 11 = COMPARISON – all methods side-by-side (Holdout R² and MAE).",
        "  • Section 12a = BY-BRAND – multi + two-var per brand; pooled holdout R² and MAE per method.",
        "  • Section 12  = PER-PRODUCT – multi + two-var per product; pooled holdout R² and MAE per method.",
        "  Metrics: Holdout R² (higher = better fit on unseen data), Holdout MAE (lower = better).",
        "  No single 'best' is chosen in the script – you (or an AI) decide from these numbers.",
        "",
        "1. CURRENT STATE",
        "-" * 40,
        f"  Total features after zero-variance drop: {n_features}",
        f"  Zero-variance features dropped: {len(zero_var_dropped)}",
        "",
        "2. ISSUES THAT CAN MAKE MULTIVARIATE MODEL 'NOT WORK'",
        "-" * 40,
        "  • No fixed reliability thresholds: choose models by holdout R² and MAE.",
        "  • Too many features vs. samples → overfitting (e.g. 150+ features, 30k rows may still overfit with trees)",
        "  • Leaky or redundant features (e.g. cost/revenue proxies) inflate R² but do not generalize",
        "  • Categorical one-hot with many levels → many dummy columns, sparse and noisy",
        "  • Multicollinearity among predictors → unstable coefficients (linear models)",
        "  • Near-zero variance (already dropped) or constant-like columns",
        "",
        "3. FEATURE COUNTS BY ORIGIN",
        "-" * 40,
    ]
    num_numeric = len(numeric_feature_names)
    num_dummy = n_features - num_numeric
    fs_lines.append(f"  Numeric (performance + date-derived; no Target COS/margin): {num_numeric}")
    fs_lines.append(f"  Dummy (one-hot from categorical): {num_dummy}")
    fs_lines.append("")

    # Low variance (e.g. variance < 1e-6 or very small)
    low_var = []
    for col in numeric_feature_names:
        var = float(X[col].var())
        if var < 1e-6 and var >= 0:
            low_var.append((col, var))
    fs_lines.extend([
        "4. LOW-VARIANCE NUMERIC FEATURES (var < 1e-6) – consider dropping",
        "-" * 40,
    ])
    if low_var:
        for col, var in low_var[:30]:
            fs_lines.append(f"  • {col}: var = {var:.2e}")
        if len(low_var) > 30:
            fs_lines.append(f"  ... and {len(low_var) - 30} more")
    else:
        fs_lines.append("  None.")
    fs_lines.append("")

    # Multicollinearity: high |r| between pairs of numeric features
    fs_lines.extend([
        "5. HIGH CORRELATION BETWEEN FEATURES (|r| > 0.95) – multicollinearity",
        "-" * 40,
    ])
    X_num = X[numeric_feature_names]
    if len(numeric_feature_names) <= 1:
        fs_lines.append("  Not enough numeric features to compute.")
    else:
        try:
            corr_mat = X_num.corr()
            high_r_pairs = []
            for i, c1 in enumerate(numeric_feature_names):
                for c2 in numeric_feature_names[i + 1 :]:
                    r = corr_mat.loc[c1, c2]
                    if abs(r) > 0.95 and np.isfinite(r):
                        high_r_pairs.append((c1, c2, float(r)))
            if high_r_pairs:
                for c1, c2, r in high_r_pairs[:25]:
                    fs_lines.append(f"  • {c1} <-> {c2}: r = {r:.4f}")
                if len(high_r_pairs) > 25:
                    fs_lines.append(f"  ... and {len(high_r_pairs) - 25} more pairs")
            else:
                fs_lines.append("  No pairs with |r| > 0.95.")
        except Exception as e:
            fs_lines.append(f"  Error computing correlation matrix: {e}")
    fs_lines.append("")

    # Model-based importance (sklearn)
    try:
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.linear_model import Ridge
        from sklearn.preprocessing import StandardScaler
    except ImportError:
        fs_lines.extend([
            "6. MODEL-BASED FEATURE IMPORTANCE",
            "-" * 40,
            "  sklearn not available – skipping.",
        ])
        return eda_lines, fs_lines

    fs_lines.extend([
        "6. MODEL-BASED FEATURE IMPORTANCE (top 25)",
        "-" * 40,
    ])
    try:
        X_clean = X.replace([np.inf, -np.inf], np.nan).fillna(0)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_clean)
        # Random Forest
        rf = RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=20, random_state=42)
        rf.fit(X_scaled, y)
        imp = rf.feature_importances_
        idx = np.argsort(-imp)
        fs_lines.append("  RandomForest (importance):")
        for i in idx[:25]:
            fs_lines.append(f"    • {feature_names[i]}: {imp[i]:.4f}")
        # Ridge (abs coefficient on scaled data)
        ridge = Ridge(alpha=1.0)
        ridge.fit(X_scaled, y)
        coef = np.abs(ridge.coef_)
        idx_r = np.argsort(-coef)
        fs_lines.append("  Ridge (|coefficient| on scaled features):")
        for i in idx_r[:25]:
            fs_lines.append(f"    • {feature_names[i]}: {coef[i]:.4f}")
    except Exception as e:
        fs_lines.append(f"  Error: {e}")
    fs_lines.append("")
    fs_lines.extend([
        "7. RECOMMENDATIONS",
        "-" * 40,
        "  • Use top-K features by importance (e.g. top 20–30) to reduce overfitting.",
        "  • Drop or combine one of each highly correlated pair (|r| > 0.95).",
        "  • Drop low-variance numeric features (var < 1e-6).",
        "  • Ensure no leakage: exclude any column that directly encodes revenue or conversion value.",
        "  • Consider reducing one-hot levels (e.g. top 10 categories per categorical, rest as 'other').",
        "",
        "8. SCIENTIFICALLY SOUND FEATURES TO KEEP",
        "-" * 40,
        "  Goal: predict revenue (Conversion Value) from inputs that are either causal (spend, exposure)",
        "  or product attributes (price, category), without using the target or direct revenue proxies.",
        "",
        "  KEEP – Numeric (causal or structural, no leakage):",
        "    • Cost (USD)     – Spend drives reach and conversions; revenue = f(spend, ...) is the core relationship.",
        "    • Clicks         – Ad engagement; upstream of conversions and revenue.",
        "    • Impressions    – Reach; upstream of clicks and conversions.",
        "    • price.value    – Product price; revenue is linked to price and quantity sold.",
        "    • salePrice.value – List/sale price; same rationale as price.value (keep one if highly correlated).",
        "    (Target COS / margin / COGS not used in this script – ML only.)",
        "    • month, dayofweek, year – Seasonality and trend; no leakage.",
        "    • shippingWeight.value – Product attribute (if variance sufficient); can affect shipping/position.",
        "",
        "  Conversions (count) – Included in selected features; model metrics (holdout R², MAE) show reliability.",
        "  Choose the model (Ridge, Lasso, RF, GBM) by comparing holdout metrics, not by fixed thresholds.",
        "",
        "  KEEP – Categorical (product type; reduce to top-K to avoid overfitting):",
        "    • brand          – Top 10 by frequency (included in global multi).",
        "    • googleProductCategory or productTypes – Top 10 categories (included).",
        "    • shippingLabel  – Top 10 (included; often important in importance reports).",
        "    • color          – Top 5 (included). ageGroup – Top 5 (included).",
        "  Avoid or downweight: dummies that are mostly 'nan' or 'other' (uninterpretable, noisy).",
        "",
        "  NEVER USE – Leakage:",
        "    • Revenue (USD), Conversion Value (USD), GA4 Revenue – These are the target or direct proxies.",
        "",
        "  PRACTICAL SET FOR EXPECTED COS / REVENUE PREDICTION:",
        "    Numeric: Cost (USD), Clicks, Impressions, Conversions, price.value, month, dayofweek [, year].",
        "    Optionally: salePrice.value, shippingWeight.value. Categorical: top-K brand + category dummies.",
        "    Choose model and feature set by holdout R² and MAE (no fixed thresholds).",
        "",
    ])
    return eda_lines, fs_lines


# Selected numeric features (no Target COS / margin / COGS – this script is ML only)
SELECTED_NUMERIC = [
    "Cost (USD)", "Clicks", "Impressions", "Conversions", "price.value",
    "month", "dayofweek", "year", "salePrice.value", "shippingWeight.value",
]
TOP_BRAND = 10
TOP_CATEGORY = 10
TOP_SHIPPING_LABEL = 10
TOP_COLOR = 5
TOP_AGE_GROUP = 5
# Global multi: max features to use; selection is by Ridge |coef| on train at runtime
TOP_M_BY_IMPORTANCE = 50


def get_selected_columns(X: pd.DataFrame) -> List[str]:
    """Return list of column names for the selected feature set (includes Conversions and key categoricals)."""
    out = []
    for c in SELECTED_NUMERIC:
        if c in X.columns:
            out.append(c)
    # Top K brand dummies (by frequency = sum) – prefix may be "Brand" or "brand"
    brand_cols = [c for c in X.columns if c.lower().startswith("brand_") and c.lower() not in ("brand_nan", "brand_other")]
    if brand_cols:
        freq = X[brand_cols].sum()
        top_brand = freq.nlargest(TOP_BRAND).index.tolist()
        out.extend(top_brand)
    # Top K googleProductCategory dummies
    gpc_cols = [c for c in X.columns if "googleproductcategory" in c.replace(" ", "").lower() or "google product category" in c.lower()]
    if not gpc_cols:
        gpc_cols = [c for c in X.columns if "producttypes" in c.replace(" ", "").lower()]
    if gpc_cols:
        freq = X[gpc_cols].sum()
        top_cat = freq.nlargest(TOP_CATEGORY).index.tolist()
        out.extend(top_cat)
    # shippingLabel – often important in reports (e.g. Standard, Free Shipping)
    ship_cols = [c for c in X.columns if "shippinglabel" in c.replace(" ", "").lower() or ("shipping" in c.lower() and "label" in c.lower())]
    if ship_cols:
        freq = X[ship_cols].sum()
        top_ship = freq.nlargest(TOP_SHIPPING_LABEL).index.tolist()
        out.extend(top_ship)
    # color – can matter for product-level revenue
    color_cols = [c for c in X.columns if c.lower().startswith("color_")]
    if color_cols:
        freq = X[color_cols].sum()
        top_color = freq.nlargest(TOP_COLOR).index.tolist()
        out.extend(top_color)
    # ageGroup – can matter for demand
    age_cols = [c for c in X.columns if c.lower().startswith("agegroup_")]
    if age_cols:
        freq = X[age_cols].sum()
        top_age = freq.nlargest(TOP_AGE_GROUP).index.tolist()
        out.extend(top_age)
    return [c for c in out if c in X.columns]


def _select_top_features_by_ridge(
    X_train: pd.DataFrame, y_train: np.ndarray, top_m: int
) -> List[str]:
    """Select top_m features by Ridge |coefficient| on scaled X_train. Used at runtime for global multi."""
    try:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge
    except ImportError:
        return list(X_train.columns[: min(top_m, X_train.shape[1])])
    X_clean = X_train.replace([np.inf, -np.inf], np.nan).fillna(0)
    if X_clean.shape[1] <= top_m:
        return list(X_clean.columns)
    scaler = StandardScaler()
    X_s = scaler.fit_transform(X_clean)
    ridge = Ridge(alpha=1.0)
    ridge.fit(X_s, y_train)
    coef = np.abs(ridge.coef_)
    idx = np.argsort(-coef)
    n_use = min(top_m, len(idx))
    return [X_clean.columns[i] for i in idx[:n_use]]


def run_multivariate_selected(
    X: pd.DataFrame,
    y: np.ndarray,
    dates_arr: Optional[np.ndarray],
    client_label: str,
) -> Tuple[List[str], Dict[str, float]]:
    """Run Ridge, Lasso, RF, GBM on features selected at runtime (top M by Ridge |coef| on train). Return report lines and metrics."""
    lines = []
    metrics: Dict[str, float] = {}
    try:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge, Lasso
        from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
        from sklearn.metrics import r2_score, mean_squared_error
    except ImportError:
        lines.append("  sklearn not available – multivariate model skipped.")
        return lines, metrics

    X_full = X.replace([np.inf, -np.inf], np.nan).fillna(0)
    n = len(y)
    if n < 10:
        lines.extend(["  Insufficient rows for global multi.", ""])
        return lines, metrics
    # Split first (time-based or random)
    if dates_arr is not None and len(dates_arr) == n and n >= 100:
        idx = np.argsort(pd.to_datetime(dates_arr, errors="coerce"))
        cut = int(0.8 * n)
        X_train_full = X_full.iloc[idx[:cut]]
        X_test_full = X_full.iloc[idx[cut:]]
        y_train, y_test = y[idx[:cut]], y[idx[cut:]]
        split_note = f"Time-based holdout: train n={cut}, test n={n - cut}"
    else:
        from sklearn.model_selection import train_test_split
        X_train_full, X_test_full, y_train, y_test = train_test_split(
            X_full, y, test_size=0.2, random_state=42
        )
        split_note = "Random 80/20 holdout (no dates or n<100)"

    # Select top M features by Ridge |coef| on train (choice happens while algo runs)
    top_m = min(TOP_M_BY_IMPORTANCE, X_train_full.shape[1])
    selected = _select_top_features_by_ridge(X_train_full, y_train, top_m)
    if len(selected) < 2:
        lines.extend(["  Runtime feature selection yielded < 2 features.", ""])
        return lines, metrics

    X_train = X_train_full[selected]
    X_test = X_test_full[selected]
    scaler = StandardScaler()
    X_tr_s = scaler.fit_transform(X_train)
    X_te_s = scaler.transform(X_test)
    model_results = []
    # Ridge
    ridge = Ridge(alpha=1.0)
    ridge.fit(X_tr_s, y_train)
    pred_r = ridge.predict(X_te_s)
    r2_r = r2_score(y_test, pred_r)
    mae_r = float(np.mean(np.abs(y_test - pred_r)))
    mse_r = mean_squared_error(y_test, pred_r)
    metrics["multi_ridge_holdout_r2"] = r2_r
    metrics["multi_ridge_holdout_mae"] = mae_r
    metrics["multi_ridge_holdout_mse"] = mse_r
    model_results.append(("Ridge (alpha=1.0)", r2_r, mae_r, mse_r))
    # Lasso
    lasso = Lasso(alpha=0.01)
    lasso.fit(X_tr_s, y_train)
    pred_l = lasso.predict(X_te_s)
    r2_l = r2_score(y_test, pred_l)
    mae_l = float(np.mean(np.abs(y_test - pred_l)))
    mse_l = mean_squared_error(y_test, pred_l)
    metrics["multi_lasso_holdout_r2"] = r2_l
    metrics["multi_lasso_holdout_mae"] = mae_l
    model_results.append(("Lasso (alpha=0.01)", r2_l, mae_l, mse_l))
    # RandomForest
    rf = RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=20, random_state=42)
    rf.fit(X_tr_s, y_train)
    pred_rf = rf.predict(X_te_s)
    r2_rf = r2_score(y_test, pred_rf)
    mae_rf = float(np.mean(np.abs(y_test - pred_rf)))
    mse_rf = mean_squared_error(y_test, pred_rf)
    metrics["multi_rf_holdout_r2"] = r2_rf
    metrics["multi_rf_holdout_mae"] = mae_rf
    metrics["multi_rf_holdout_mse"] = mse_rf
    model_results.append(("RandomForest (n_est=50, max_depth=8)", r2_rf, mae_rf, mse_rf))
    # GradientBoosting
    gbm = GradientBoostingRegressor(n_estimators=50, max_depth=4, min_samples_leaf=20, random_state=42)
    gbm.fit(X_tr_s, y_train)
    pred_g = gbm.predict(X_te_s)
    r2_g = r2_score(y_test, pred_g)
    mae_g = float(np.mean(np.abs(y_test - pred_g)))
    mse_g = mean_squared_error(y_test, pred_g)
    metrics["multi_gbm_holdout_r2"] = r2_g
    metrics["multi_gbm_holdout_mae"] = mae_g
    model_results.append(("GradientBoosting (n_est=50, max_depth=4)", r2_g, mae_g, mse_g))
    lines.extend([
        "9. MULTIVARIATE GLOBAL – all methods tried, no selection (report only)",
        "-" * 40,
        f"  Selected features: {len(selected)} (top by Ridge |coef| on train): " + ", ".join(selected[:10]) + (" ..." if len(selected) > 10 else ""),
        f"  No Target COS staff. Split: {split_note}.",
        "",
    ])
    for name, r2, mae, mse in model_results:
        lines.append(f"  {name}:")
        lines.append(f"    Holdout R² = {r2:.4f}, Holdout MAE = {mae:.2f}, Holdout MSE = {mse:.2f}")
    lines.append("")
    return lines, metrics


def _fit_linear(spend: np.ndarray, revenue: np.ndarray) -> Optional[Dict]:
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return None
    try:
        slope, intercept, r_value, _, _ = linregress(spend, revenue)
        r2 = r_value ** 2
        mse = np.mean((revenue - (slope * spend + intercept)) ** 2)
        aic = len(spend) * np.log(mse) + 2 * 2
        return {"model_type": "linear", "r2": r2, "aic": aic, "predict_func": lambda s, a=slope, b=intercept: a * s + b}
    except Exception:
        return None


def _fit_quadratic(spend: np.ndarray, revenue: np.ndarray) -> Optional[Dict]:
    if not SCIPY_AVAILABLE or len(spend) < 3:
        return None
    try:
        def f(x, a, b, c):
            return a * x**2 + b * x + c
        popt, _ = curve_fit(f, spend, revenue, maxfev=10000)
        pred = f(spend, *popt)
        ss_res = np.sum((revenue - pred) ** 2)
        ss_tot = np.sum((revenue - np.mean(revenue)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        mse = ss_res / len(spend)
        aic = len(spend) * np.log(mse) + 2 * 3
        return {"model_type": "quadratic", "r2": r2, "aic": aic, "predict_func": lambda s, p=popt: f(s, *p)}
    except Exception:
        return None


def _fit_log(spend: np.ndarray, revenue: np.ndarray) -> Optional[Dict]:
    if not SCIPY_AVAILABLE or len(spend) < 2:
        return None
    try:
        valid = spend > 0
        if valid.sum() < 2:
            return None
        sp, rev = spend[valid], revenue[valid]
        def f(x, a, b):
            return a * np.log(np.maximum(x, 0.01)) + b
        popt, _ = curve_fit(f, sp, rev, maxfev=10000)
        pred = f(sp, *popt)
        ss_res = np.sum((rev - pred) ** 2)
        ss_tot = np.sum((rev - np.mean(rev)) ** 2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        mse = ss_res / len(sp)
        aic = len(sp) * np.log(mse) + 2 * 2
        return {"model_type": "logarithmic", "r2": r2, "aic": aic, "predict_func": lambda s, p=popt: f(np.maximum(s, 0.01), *p)}
    except Exception:
        return None


def run_twovar_ml(
    spend: np.ndarray,
    y: np.ndarray,
    dates_arr: Optional[np.ndarray],
    client_label: str,
) -> Tuple[List[str], Dict[str, float]]:
    """Run two-variable (spend vs revenue) curve fits with time-based holdout. Return report lines and metrics."""
    lines = []
    metrics: Dict[str, float] = {}
    n = len(y)
    if n < 10:
        lines.append("  Insufficient data for two-variable ML (n<10).")
        return lines, metrics
    if dates_arr is not None and len(dates_arr) == n:
        idx = np.argsort(pd.to_datetime(dates_arr, errors="coerce"))
        spend, y = spend[idx], y[idx]
        cut = int(0.8 * n)
        sp_train, sp_test = spend[:cut], spend[cut:]
        y_train, y_test = y[:cut], y[cut:]
        split_note = f"Time-based holdout: train n={cut}, test n={n - cut}"
    else:
        from sklearn.model_selection import train_test_split
        sp_train, sp_test, y_train, y_test = train_test_split(spend, y, test_size=0.2, random_state=42)
        split_note = "Random 80/20 holdout"
    models = []
    for name, fitter in [("linear", _fit_linear), ("quadratic", _fit_quadratic), ("logarithmic", _fit_log)]:
        res = fitter(sp_train, y_train)
        if res:
            res["name"] = name
            pred_te = np.asarray(res["predict_func"](sp_test), dtype=float)
            ss_res = np.sum((y_test - pred_te) ** 2)
            ss_tot = np.sum((y_test - np.mean(y_test)) ** 2)
            res["holdout_r2"] = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0
            res["holdout_mae"] = float(np.mean(np.abs(y_test - pred_te)))
            models.append(res)
    if not models:
        lines.append("  Two-variable ML: no valid curve fit (scipy required).")
        return lines, metrics
    lines.extend([
        "10. TWO-VARIABLE ML GLOBAL (spend vs revenue) – all methods, no selection",
        "-" * 40,
        "  Models: linear, quadratic, logarithmic. All reported; choose by metrics if needed.",
        f"  Split: {split_note}.",
        "",
    ])
    for m in models:
        lines.append(f"  {m['name']}: train R² = {m['r2']:.4f}, AIC = {m['aic']:.2f}, Holdout R² = {m['holdout_r2']:.4f}, Holdout MAE = {m['holdout_mae']:.2f}")
        metrics[f"twovar_{m['name']}_holdout_r2"] = m["holdout_r2"]
        metrics[f"twovar_{m['name']}_holdout_mae"] = m["holdout_mae"]
    best = min(models, key=lambda x: x["aic"])
    metrics["twovar_holdout_r2"] = best["holdout_r2"]
    metrics["twovar_holdout_mae"] = best["holdout_mae"]
    metrics["twovar_model"] = best["model_type"]
    lines.append("")
    return lines, metrics


# Per-product and per-brand: minimal features to avoid overfitting when n is small
PER_PRODUCT_FEATURES = ["Cost (USD)", "Clicks", "Impressions"]
MIN_ROWS_PER_PRODUCT = 20  # need enough for 80/20 and at least a few in test
MIN_ROWS_PER_BRAND = 10    # brand-level: lower min so more brands get a model; metrics show reliability
# Cap R² to [-1, 1] for stable means; clip predictions to avoid extrapolation explosions
R2_CAP_LOW, R2_CAP_HIGH = -1.0, 1.0


def run_brand_level_models(
    X: pd.DataFrame,
    y: np.ndarray,
    dates_arr: Optional[np.ndarray],
    brand: np.ndarray,
    cost_col: Optional[str],
    client_label: str,
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Fit one small model per brand (entity = brand). Same minimal features as per-product.
    Time-based 80/20 within each brand. Reliability = holdout metrics (no fixed thresholds).
    """
    lines = []
    metrics: Dict[str, Any] = {}
    n = len(y)
    if cost_col not in X.columns:
        cost_col = next((c for c in PER_PRODUCT_FEATURES if c in X.columns), None)
    if cost_col is None:
        lines.extend(["  By-brand: no cost column found; skipped.", ""])
        return lines, metrics
    feats = [c for c in PER_PRODUCT_FEATURES if c in X.columns][:3]
    if len(feats) < 1:
        lines.extend(["  By-brand: no usable features; skipped.", ""])
        return lines, metrics
    brand_flat = np.asarray(brand).ravel()
    if len(brand_flat) != n:
        lines.extend([f"  By-brand: brand length {len(brand_flat)} != n {n}; skipped.", ""])
        return lines, metrics
    try:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge, Lasso
        from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
        from sklearn.metrics import r2_score
    except ImportError:
        lines.extend(["  By-brand: sklearn not available; skipped.", ""])
        return lines, metrics

    unique_brands, brand_counts = np.unique(brand_flat, return_counts=True)
    enough = unique_brands[brand_counts >= MIN_ROWS_PER_BRAND]
    if len(enough) == 0:
        lines.extend([
            f"  No brand with >= {MIN_ROWS_PER_BRAND} rows. By-brand models skipped.",
            f"  Brand count distribution: max={brand_counts.max()}, unique brands={len(unique_brands)}.",
            "",
        ])
        return lines, metrics

    all_holdout_y = []
    multi_preds: Dict[str, List[float]] = {"Ridge": [], "Lasso": [], "RF": [], "GBM": []}
    twovar_preds: Dict[str, List[float]] = {"linear": [], "quadratic": [], "logarithmic": []}
    dates_ok = dates_arr is not None and len(dates_arr) == n
    n_brands_fitted = 0

    for b in enough:
        idx = np.where(brand_flat == b)[0]
        if len(idx) < MIN_ROWS_PER_BRAND:
            continue
        if dates_ok:
            order = np.argsort(pd.to_datetime(dates_arr[idx], errors="coerce"))
            idx = idx[order]
        cut = max(1, int(0.8 * len(idx)))
        train_idx, test_idx = idx[:cut], idx[cut:]
        if len(test_idx) < 2:
            continue
        X_ent = X[feats].iloc[train_idx].replace([np.inf, -np.inf], np.nan).fillna(0)
        X_te = X[feats].iloc[test_idx].replace([np.inf, -np.inf], np.nan).fillna(0)
        y_train = y[train_idx]
        y_test = y[test_idx]
        if np.std(y_train) < 1e-10 or X_ent.std().min() < 1e-10:
            continue
        scaler = StandardScaler()
        X_tr_s = scaler.fit_transform(X_ent)
        X_te_s = scaler.transform(X_te)
        y_max = float(np.nanmax(y_train)) if len(y_train) else 1.0
        clip_max = max(2 * y_max, 1.0)
        all_holdout_y.extend(y_test.tolist())
        n_brands_fitted += 1

        for name, model in [
            ("Ridge", Ridge(alpha=1.0)),
            ("Lasso", Lasso(alpha=0.01)),
            ("RF", RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=20, random_state=42)),
            ("GBM", GradientBoostingRegressor(n_estimators=50, max_depth=4, min_samples_leaf=20, random_state=42)),
        ]:
            try:
                model.fit(X_tr_s, y_train)
                pred = np.clip(model.predict(X_te_s), 0, None)
                multi_preds[name].extend(pred.tolist())
            except Exception:
                multi_preds[name].extend([np.nan] * len(y_test))

        sp_train = X[cost_col].iloc[train_idx].values.astype(float)
        sp_test = X[cost_col].iloc[test_idx].values.astype(float)
        sp_train = np.nan_to_num(sp_train, nan=0.0)
        sp_test = np.nan_to_num(sp_test, nan=0.0)
        for curve_name, fitter in [("linear", _fit_linear), ("quadratic", _fit_quadratic), ("logarithmic", _fit_log)]:
            res = fitter(sp_train, y_train)
            if res:
                pred_2v = np.clip(np.asarray(res["predict_func"](sp_test), dtype=float), 0, clip_max)
                twovar_preds[curve_name].extend(pred_2v.tolist())
            else:
                twovar_preds[curve_name].extend([np.nan] * len(y_test))

    n_test_rows = len(all_holdout_y)
    if n_test_rows < 2:
        lines.extend(["  By-brand: no valid holdout rows; skipped.", ""])
        return lines, metrics
    y_ho = np.array(all_holdout_y)

    def pooled_r2_mae(pred_list: List[float]) -> Tuple[float, float]:
        p = np.array(pred_list, dtype=float)
        valid = np.isfinite(p) & np.isfinite(y_ho)
        if valid.sum() < 2:
            return float("nan"), float("nan")
        p = np.clip(p, 0, max(2 * np.nanmax(y_ho), 1.0))
        ss_tot = np.sum((y_ho[valid] - np.mean(y_ho[valid])) ** 2)
        r2 = float(np.clip(1 - np.sum((y_ho[valid] - p[valid]) ** 2) / ss_tot if ss_tot > 0 else 0, R2_CAP_LOW, R2_CAP_HIGH))
        mae = float(np.mean(np.abs(y_ho[valid] - p[valid])))
        return r2, mae

    lines.extend([
        "12a. BY-BRAND MODELS – all methods tried, no selection (report only)",
        "-" * 40,
        f"  Entity = brand. Min rows per brand: {MIN_ROWS_PER_BRAND}. Features: {feats}.",
        f"  Split: time-based 80/20 within each brand.",
        "",
    ])
    for name in ["Ridge", "Lasso", "RF", "GBM"]:
        if len(multi_preds[name]) == n_test_rows:
            r2, mae = pooled_r2_mae(multi_preds[name])
            lines.append(f"  Multi {name}: pooled holdout R² = {r2:.4f}, MAE = {mae:.2f}")
    lines.append("")
    for curve_name in ["linear", "quadratic", "logarithmic"]:
        if len(twovar_preds[curve_name]) == n_test_rows:
            r2, mae = pooled_r2_mae(twovar_preds[curve_name])
            lines.append(f"  Two-var {curve_name}: pooled holdout R² = {r2:.4f}, MAE = {mae:.2f}")
    lines.append(f"  Brands with enough data (fitted): {n_brands_fitted}. Total holdout rows: {n_test_rows}.")
    lines.append("")
    metrics["brand_n_entities"] = n_brands_fitted
    return lines, metrics


def run_per_product_models(
    X: pd.DataFrame,
    y: np.ndarray,
    dates_arr: Optional[np.ndarray],
    entity: np.ndarray,
    cost_col: Optional[str],
    client_label: str,
) -> Tuple[List[str], Dict[str, Any]]:
    """
    Fit one small model per product (entity). Uses 2–3 features only (Cost, Clicks, Impressions).
    Time-based 80/20 within each product. Returns report lines and metrics (e.g. mean R² across products).
    """
    lines = []
    metrics: Dict[str, Any] = {}
    n = len(y)
    if cost_col not in X.columns:
        cost_col = next((c for c in PER_PRODUCT_FEATURES if c in X.columns), None)
    if cost_col is None:
        lines.extend(["  Per-product: no cost column found; skipped.", ""])
        return lines, metrics
    # Features that exist in X (max 3 for small n)
    feats = [c for c in PER_PRODUCT_FEATURES if c in X.columns][:3]
    if len(feats) < 1:
        lines.extend(["  Per-product: no usable features; skipped.", ""])
        return lines, metrics
    entity_flat = np.asarray(entity).ravel()
    if len(entity_flat) != n:
        lines.extend([f"  Per-product: entity length {len(entity_flat)} != n {n}; skipped.", ""])
        return lines, metrics
    try:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import Ridge, Lasso
        from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
        from sklearn.metrics import r2_score
    except ImportError:
        lines.extend(["  Per-product: sklearn not available; skipped.", ""])
        return lines, metrics

    unique_entities, entity_counts = np.unique(entity_flat, return_counts=True)
    enough = unique_entities[entity_counts >= MIN_ROWS_PER_PRODUCT]
    if len(enough) == 0:
        lines.extend([
            f"  No product (entity) with >= {MIN_ROWS_PER_PRODUCT} rows. Per-product models skipped.",
            f"  Entity count distribution: max={entity_counts.max()}, unique entities={len(unique_entities)}.",
            "",
        ])
        return lines, metrics

    all_holdout_y = []
    multi_preds = {"Ridge": [], "Lasso": [], "RF": [], "GBM": []}
    twovar_preds = {"linear": [], "quadratic": [], "logarithmic": []}
    dates_ok = dates_arr is not None and len(dates_arr) == n
    n_products_fitted = 0

    for e in enough:
        idx = np.where(entity_flat == e)[0]
        if len(idx) < MIN_ROWS_PER_PRODUCT:
            continue
        if dates_ok:
            order = np.argsort(pd.to_datetime(dates_arr[idx], errors="coerce"))
            idx = idx[order]
        cut = max(1, int(0.8 * len(idx)))
        train_idx, test_idx = idx[:cut], idx[cut:]
        if len(test_idx) < 2:
            continue
        X_ent = X[feats].iloc[train_idx].replace([np.inf, -np.inf], np.nan).fillna(0)
        X_te = X[feats].iloc[test_idx].replace([np.inf, -np.inf], np.nan).fillna(0)
        y_train = y[train_idx]
        y_test = y[test_idx]
        if np.std(y_train) < 1e-10 or X_ent.std().min() < 1e-10:
            continue
        scaler = StandardScaler()
        X_tr_s = scaler.fit_transform(X_ent)
        X_te_s = scaler.transform(X_te)
        y_max = float(np.nanmax(y_train)) if len(y_train) else 1.0
        clip_max = max(2 * y_max, 1.0)
        all_holdout_y.extend(y_test.tolist())
        n_products_fitted += 1

        for name, model in [
            ("Ridge", Ridge(alpha=1.0)),
            ("Lasso", Lasso(alpha=0.01)),
            ("RF", RandomForestRegressor(n_estimators=50, max_depth=8, min_samples_leaf=20, random_state=42)),
            ("GBM", GradientBoostingRegressor(n_estimators=50, max_depth=4, min_samples_leaf=20, random_state=42)),
        ]:
            try:
                model.fit(X_tr_s, y_train)
                pred = np.clip(model.predict(X_te_s), 0, None)
                multi_preds[name].extend(pred.tolist())
            except Exception:
                multi_preds[name].extend([np.nan] * len(y_test))

        sp_train = X[cost_col].iloc[train_idx].values.astype(float)
        sp_test = X[cost_col].iloc[test_idx].values.astype(float)
        sp_train = np.nan_to_num(sp_train, nan=0.0)
        sp_test = np.nan_to_num(sp_test, nan=0.0)
        for curve_name, fitter in [("linear", _fit_linear), ("quadratic", _fit_quadratic), ("logarithmic", _fit_log)]:
            res = fitter(sp_train, y_train)
            if res:
                pred_2v = np.clip(np.asarray(res["predict_func"](sp_test), dtype=float), 0, clip_max)
                twovar_preds[curve_name].extend(pred_2v.tolist())
            else:
                twovar_preds[curve_name].extend([np.nan] * len(y_test))

    n_test_rows = len(all_holdout_y)
    if n_test_rows < 2:
        lines.extend(["  Per-product: no valid holdout rows; skipped.", ""])
        return lines, metrics
    y_ho = np.array(all_holdout_y)

    def _pooled_r2_mae(pred_list: List[float]) -> Tuple[float, float]:
        p = np.array(pred_list, dtype=float)
        valid = np.isfinite(p) & np.isfinite(y_ho)
        if valid.sum() < 2:
            return float("nan"), float("nan")
        p = np.clip(p, 0, max(2 * np.nanmax(y_ho), 1.0))
        ss_tot = np.sum((y_ho[valid] - np.mean(y_ho[valid])) ** 2)
        r2 = float(np.clip(1 - np.sum((y_ho[valid] - p[valid]) ** 2) / ss_tot if ss_tot > 0 else 0, R2_CAP_LOW, R2_CAP_HIGH))
        mae = float(np.mean(np.abs(y_ho[valid] - p[valid])))
        return r2, mae

    metrics["per_product_n_entities"] = n_products_fitted
    lines.extend([
        "12. PER-PRODUCT MODELS – all methods tried, no selection (report only)",
        "-" * 40,
        f"  Entity = product. Min rows per product: {MIN_ROWS_PER_PRODUCT}. Features: {feats}.",
        f"  Split: time-based 80/20 within each product. Products fitted: {n_products_fitted}. Holdout rows: {n_test_rows}.",
        "",
    ])
    for name in ["Ridge", "Lasso", "RF", "GBM"]:
        if len(multi_preds[name]) == n_test_rows:
            r2, mae = _pooled_r2_mae(multi_preds[name])
            lines.append(f"  Multi {name}: pooled holdout R² = {r2:.4f}, MAE = {mae:.2f}")
    lines.append("")
    for curve_name in ["linear", "quadratic", "logarithmic"]:
        if len(twovar_preds[curve_name]) == n_test_rows:
            r2, mae = _pooled_r2_mae(twovar_preds[curve_name])
            lines.append(f"  Two-var {curve_name}: pooled holdout R² = {r2:.4f}, MAE = {mae:.2f}")
    lines.append("")
    return lines, metrics


def _remove_old_per_product_ridge_only():
    pred_ho_r = np.array([])
    ss_res = np.sum((y_ho - pred_ho_r) ** 2)
    ss_tot = np.sum((y_ho - np.mean(y_ho)) ** 2)
    pooled_r2_ridge_raw = float(1 - ss_res / ss_tot) if ss_tot > 0 else 0.0
    pooled_r2_ridge = float(np.clip(pooled_r2_ridge_raw, R2_CAP_LOW, R2_CAP_HIGH))
    pooled_mae_ridge = float(np.mean(np.abs(y_ho - pred_ho_r)))
    metrics["per_product_pooled_r2_ridge"] = pooled_r2_ridge
    metrics["per_product_pooled_mae_ridge"] = pooled_mae_ridge

    lines.extend([
        "12. PER-PRODUCT MODELS (one model per entity/product)",
        "-" * 40,
        f"  Entity = product identifier (e.g. Product Name). Min rows per product: {MIN_ROWS_PER_PRODUCT}.",
        f"  Features per product: {feats} (minimal to avoid overfitting).",
        f"  R² capped to [{R2_CAP_LOW}, {R2_CAP_HIGH}] for stable reporting; predictions clipped to non-negative / sane range.",
        f"  Split: time-based 80/20 within each product.",
        f"  Products with enough data: {n_ent}.",
        "",
        "  Ridge (2–3 features) – across products:",
        f"    Mean holdout R² = {mean_r2_ridge:.4f}, median = {median_r2_ridge:.4f}",
        f"    Mean holdout MAE = {mean_mae_ridge:.2f}, median = {median_mae_ridge:.2f}",
        "  Pooled holdout (all products’ test rows combined):",
        f"    R² = {pooled_r2_ridge:.4f}, MAE = {pooled_mae_ridge:.2f}",
        "",
    ])

    if all_r2_twovar:
        n_2v = len(all_r2_twovar)
        r2_2v_arr = np.array(all_r2_twovar)
        r2_2v_valid = r2_2v_arr[np.isfinite(r2_2v_arr)]
        mean_r2_2v = float(np.mean(r2_2v_valid)) if len(r2_2v_valid) else 0.0
        median_r2_2v = float(np.median(r2_2v_valid)) if len(r2_2v_valid) else 0.0
        mean_mae_2v = float(np.mean(all_mae_twovar))
        pred_ho_2v = np.array(all_holdout_pred_twovar, dtype=float)
        valid = np.isfinite(pred_ho_2v)
        if valid.sum() >= 2:
            y_v = y_ho[valid]
            p_v = pred_ho_2v[valid]
            # Clip predictions to [0, 2*max(y)] for pooled metric stability
            p_v = np.clip(p_v, 0, max(2 * np.nanmax(y_ho), 1.0))
            ss_tot_v = np.sum((y_v - np.mean(y_v)) ** 2)
            pooled_r2_2v_raw = float(1 - np.sum((y_v - p_v) ** 2) / ss_tot_v) if ss_tot_v > 0 else 0.0
            pooled_r2_2v = float(np.clip(pooled_r2_2v_raw, R2_CAP_LOW, R2_CAP_HIGH))
            pooled_mae_2v = float(np.mean(np.abs(y_v - p_v)))
        else:
            pooled_r2_2v = float("nan")
            pooled_mae_2v = float("nan")
        metrics["per_product_mean_r2_twovar"] = mean_r2_2v
        metrics["per_product_pooled_r2_twovar"] = pooled_r2_2v
        metrics["per_product_pooled_mae_twovar"] = pooled_mae_2v
        lines.extend([
            "  Two-variable (spend vs revenue) – across products:",
            f"    Mean holdout R² = {mean_r2_2v:.4f}, median = {median_r2_2v:.4f}",
            f"    Mean holdout MAE = {mean_mae_2v:.2f}",
            "  Pooled holdout:",
            f"    R² = {pooled_r2_2v:.4f}, MAE = {pooled_mae_2v:.2f}",
            "",
        ])
    else:
        lines.append("  Two-variable per product: no valid fits.")
        lines.append("")

    return lines, metrics


def main(client_label: str = DEFAULT_CLIENT) -> None:
    print(f"Client: {client_label}")
    print(f"Cache path: {get_cache_path(client_label)}")
    joined_df = load_cached_joined_data(client_label)
    if joined_df is None:
        return

    out = build_feature_matrix_and_meta(joined_df, client_label)
    if out is None:
        print("  Skipping client (no data for modeling).")
        return
    X_all_after, y, df_meta, feature_names, dates_arr, zero_var_dropped, target_col = out

    # Build X as DataFrame (same as X_all_after)
    X = X_all_after
    eda_lines, fs_lines = run_eda_and_feature_selection(
        X, y, feature_names, zero_var_dropped, target_col, client_label
    )

    # Spend column for two-variable ML (Cost (USD) or first cost-like column)
    cost_col = "Cost (USD)" if "Cost (USD)" in X.columns else None
    if cost_col is None:
        for c in X.columns:
            if "cost" in c.lower() and "usd" in c.lower():
                cost_col = c
                break
    if cost_col is None:
        for c in X.columns:
            if "cost" in c.lower():
                cost_col = c
                break
    spend = np.asarray(X[cost_col], dtype=float).ravel() if cost_col else np.zeros(len(y))
    if cost_col is None or np.all(np.isnan(spend)) or np.nanmax(spend) <= 0:
        spend = np.maximum(np.zeros(len(y)), np.nan_to_num(spend, nan=0.0))

    # Run multivariate model on selected features
    multi_lines, multi_metrics = run_multivariate_selected(X, y, dates_arr, client_label)
    fs_lines.extend(multi_lines)

    # Run two-variable ML (spend vs revenue)
    twovar_lines, twovar_metrics = run_twovar_ml(spend, y, dates_arr, client_label)
    fs_lines.extend(twovar_lines)

    # By-brand models (one model per brand)
    brand_vec = df_meta["Brand"].astype(str).values if df_meta is not None and "Brand" in df_meta.columns else np.array(["global"] * len(y), dtype=object)
    brand_lines, brand_metrics = run_brand_level_models(X, y, dates_arr, brand_vec, cost_col, client_label)
    fs_lines.extend(brand_lines)

    # Per-product models (one model per entity)
    entity_vec = df_meta["Entity"].astype(str).values if df_meta is not None and "Entity" in df_meta.columns else np.arange(len(y), dtype=object)
    per_product_lines, per_product_metrics = run_per_product_models(X, y, dates_arr, entity_vec, cost_col, client_label)
    fs_lines.extend(per_product_lines)

    # Comparison: Multi vs Two-var
    fs_lines.extend([
        "11. COMPARISON – MULTIVARIATE (SELECTED) vs TWO-VARIABLE ML",
        "-" * 40,
    ])
    if multi_metrics and twovar_metrics:
        r2_ridge = multi_metrics.get("multi_ridge_holdout_r2", float("nan"))
        r2_rf = multi_metrics.get("multi_rf_holdout_r2", float("nan"))
        mae_ridge = multi_metrics.get("multi_ridge_holdout_mae", float("nan"))
        mae_rf = multi_metrics.get("multi_rf_holdout_mae", float("nan"))
        r2_twovar = twovar_metrics.get("twovar_holdout_r2", float("nan"))
        mae_twovar = twovar_metrics.get("twovar_holdout_mae", float("nan"))
        fs_lines.append("  Holdout R²:")
        fs_lines.append(f"    Ridge (multi): {r2_ridge:.4f}")
        if "multi_lasso_holdout_r2" in multi_metrics:
            fs_lines.append(f"    Lasso (multi): {multi_metrics['multi_lasso_holdout_r2']:.4f}")
        fs_lines.append(f"    RandomForest (multi): {r2_rf:.4f}")
        if "multi_gbm_holdout_r2" in multi_metrics:
            fs_lines.append(f"    GradientBoosting (multi): {multi_metrics['multi_gbm_holdout_r2']:.4f}")
        for k in ["linear", "quadratic", "logarithmic"]:
            key = f"twovar_{k}_holdout_r2"
            if key in twovar_metrics:
                fs_lines.append(f"    Two-var {k}: {twovar_metrics[key]:.4f}")
        fs_lines.append(f"    Two-variable (best by AIC): {r2_twovar:.4f}")
        fs_lines.append("  Holdout MAE:")
        fs_lines.append(f"    Ridge (multi): {mae_ridge:.2f}")
        if "multi_lasso_holdout_mae" in multi_metrics:
            fs_lines.append(f"    Lasso (multi): {multi_metrics['multi_lasso_holdout_mae']:.2f}")
        fs_lines.append(f"    RandomForest (multi): {mae_rf:.2f}")
        if "multi_gbm_holdout_mae" in multi_metrics:
            fs_lines.append(f"    GradientBoosting (multi): {multi_metrics['multi_gbm_holdout_mae']:.2f}")
        for k in ["linear", "quadratic", "logarithmic"]:
            key = f"twovar_{k}_holdout_mae"
            if key in twovar_metrics:
                fs_lines.append(f"    Two-var {k}: {twovar_metrics[key]:.2f}")
        fs_lines.append(f"    Two-variable (best by AIC): {mae_twovar:.2f}")
        fs_lines.append("")
    else:
        fs_lines.append("  (One or both model runs were skipped; see sections 9 and 10.)")
        fs_lines.append("")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = client_label.replace(" ", "_")
    eda_path = OUTPUT_DIR / f"{safe}_Multivariate_EDA_{ts}.txt"
    fs_path = OUTPUT_DIR / f"{safe}_Feature_Selection_Report_{ts}.txt"

    with open(eda_path, "w", encoding="utf-8") as f:
        f.write("\n".join(eda_lines))
    print(f"  Wrote EDA: {eda_path}")

    with open(fs_path, "w", encoding="utf-8") as f:
        f.write("\n".join(fs_lines))
    print(f"  Wrote Feature Selection: {fs_path}")


def get_clients_with_cache() -> List[str]:
    """Return client labels that have joined_data cache present."""
    return [c for c in ALL_CACHED_CLIENTS if get_cache_path(c).exists()]


if __name__ == "__main__":
    import sys
    # No arg or "all" → run all cached clients; one arg (client name) → run that client only
    arg = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    run_all = arg.lower() == "all" or arg == ""
    if run_all:
        clients_to_run = get_clients_with_cache()
        if not clients_to_run:
            print("  No cache found for any of: " + ", ".join(ALL_CACHED_CLIENTS))
            sys.exit(1)
        print(f"  Running for all {len(clients_to_run)} clients with cache: " + ", ".join(clients_to_run))
        for i, client in enumerate(clients_to_run, 1):
            print(f"\n{'='*60}\n  [{i}/{len(clients_to_run)}] {client}\n{'='*60}")
            main(client)
        print("\n  Done: all clients processed.")
    else:
        main(arg)
