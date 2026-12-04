# ML Prediction Demo - Interactive Model Predictions
## Executive Summary for Management

---

## 1. Work Scope: What This Tool Does

**The Big Question:**
Can we predict how many conversions and how much revenue a product will generate based on its attributes (price, clicks, impressions, category, etc.)?

**What This Tool Does:**
- Uses Machine Learning (ML) models to predict conversions and revenue
- Allows you to input product parameters and get predictions
- Shows which features matter most (feature importance)
- Helps understand what drives product performance

**Why This Matters:**
- **Forecasting:** Predict future performance before investing in ads
- **Optimization:** Understand which product attributes drive success
- **Decision Making:** Data-driven insights for product strategy
- **Testing Scenarios:** "What if" analysis for different product configurations

---

## 2. Our Process: How It Works

### The Simple Idea
1. **Smart Data Caching:**
   - **First Run:** Fetches all data from APIs (GMC + Google Ads)
   - **Subsequent Runs:** Uses cached data, only fetches new/incremental data
   - **GMC Products:** Cached as snapshots (rarely change, reused)
   - **Google Ads:** Cached with date ranges (only fetches missing dates)
   - **Result:** Much faster on 2nd+ runs (seconds vs minutes)

2. **Train ML Models:**
   - Uses historical product data (1.5 years, from cache or API)
   - Trains ML models (adaptively selected: Random Forest, Gradient Boosting, Ridge, Lasso, or ElasticNet)
   - Models are automatically selected by Folder 3 Phase 3 based on dataset characteristics
   - **Adaptive regularization:** Automatically adjusts model parameters based on dataset size to prevent overfitting on small datasets
   - **Outlier preservation:** All outliers are preserved as they represent real business signals
   - Models learn patterns from real data

3. **Extract Insights:**
   - Shows which features matter most (feature importance)
   - Shows available parameter ranges from historical data
   - Displays model performance (R² score)

4. **Make Predictions:**
   - You input product parameters (price, clicks, category, etc.)
   - Model predicts conversions and revenue
   - Shows prediction with confidence metrics

### Why Adaptive Model Selection (Phase 3)?
- **Optimal Performance:** Automatically selects the best model type for each dataset
- **Prevents Overfitting:** Adaptive regularization based on dataset size (more aggressive for small datasets)
- **Handles Different Data Characteristics:** 
  - Random Forest: Good for most datasets, handles non-linear relationships (with adaptive parameters)
  - Gradient Boosting: Better for medium datasets with overfitting issues
  - Ridge/Lasso/ElasticNet: Better for very small datasets or extreme overfitting
- **Adaptive Parameters:** Model parameters (trees, depth, min samples) adjust automatically based on dataset size
  - Very small datasets (<1K): Extremely aggressive regularization to prevent overfitting
  - Small datasets (1K-2K): Very aggressive regularization
  - Medium+ datasets: Standard regularization
- **Feature Selection:** Adaptive thresholds (fewer features for smaller datasets to prevent overfitting)
- **Cross-Validation:** Adaptive folds (fewer folds for smaller datasets to ensure sufficient samples per fold)
- **Outlier Preservation:** All outliers preserved as real business signals (Random Forest is robust)
- **Feature Importance:** Shows which attributes matter most (tree-based models) or coefficients (linear models)
- **Robust:** Adapts to dataset size and characteristics automatically

---

## 3. Logic & Thoughts: Why This Methodology

### Why Machine Learning?
- **Complex Relationships:** Product performance depends on many factors
- **Non-Linear Patterns:** Simple formulas can't capture all relationships
- **Data-Driven:** Learns from actual historical performance
- **Adaptive:** Can be retrained as new data comes in

### Why Folder 3 Models?
- **Already Trained:** Uses models from the main analysis pipeline
- **Consistent:** Same models used for all clients
- **Validated:** Models are tested and evaluated
- **Efficient:** Reuses existing models instead of retraining

### Why Interactive?
- **Flexibility:** Test different scenarios quickly
- **Understanding:** See how changes affect predictions
- **Learning:** Understand what drives performance
- **Decision Support:** Get predictions before making decisions

---

## 4. Methodology: Step-by-Step

### Step 1: Select Client
- Choose from list of available clients
- Or use default (HockeyMonkey)
- Each client has its own models trained on their data

### Step 2: Load or Train Models
- **If models exist:** Loads them from memory (fast)
- **If models don't exist:** Trains new models (2-5 minutes)
  - **Smart Caching System:**
    - Checks for cached GMC products (product snapshots)
    - Checks for cached Google Ads data (time-series with date ranges)
    - Only fetches new/incremental data if needed
    - Merges cached + new data automatically
  - Fetches 1.5 years of historical data (or uses cache)
  - Joins GMC + Google Ads data
  - Trains ML models (adaptively selected by Folder 3 Phase 3)
  - Evaluates model performance
  - Saves all data to cache for future runs

### Step 3: Extract Model Information
- **Model Parameters:** Shows how models are configured
- **Feature Importance:** Shows which features matter most
- **Parameter Ranges:** Shows available values from historical data
- **Model Performance:** Shows R² scores (how accurate models are)

### Step 4: Get User Input
- **Interactive Interface:** Prompts for each parameter
- **Shows Available Values:** Displays ranges/options from historical data
- **Validates Input:** Ensures values are within reasonable ranges
- **Date Selection:** Choose prediction date

### Step 5: Make Prediction
- **Preprocess Input:** Transforms input to match model format
- **Run Models:** Predicts conversions and revenue
- **Display Results:** Shows predictions with confidence metrics

### Step 6: Repeat (Optional)
- Make multiple predictions
- Test different scenarios
- Compare results

---

## 5. Required Scripts and Files

### Main Scripts (Required)

1. **`prediction_demo.py`**
   - Main script - the prediction tool
   - Interactive interface for making predictions

2. **`EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`**
   - Main analysis module
   - Contains ML model training functions
   - Handles data fetching and joining
   - **CRITICAL:** This script must be in the same folder

### Config Files (Required for API Access)

4. **`google-ads.yaml`**
   - Google Ads API configuration
   - Contains: developer_token, client_id, client_secret, refresh_token, login_customer_id
   - **Location:** Same folder as scripts (or parent directory if paths are configured)

5. **`credentials.json`**
   - Google Ads API OAuth2 credentials
   - **Location:** Same folder as scripts (or parent directory if paths are configured)

### Optional Files

6. **`PREDICTION_DEMO_README.md`**
   - This documentation file

---

## 6. How to Run the Script

### Prerequisites

**Required Access:**
- Google Merchant Center (GMC) API access
- Google Ads API access
- Google Analytics 4 (GA4) API access (optional, but recommended)

**Required Python Packages:**
- pandas
- numpy
- scikit-learn
- matplotlib
- All packages from `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

### Running the Script

1. **Open Command Prompt or PowerShell**

2. **Navigate to folder:**
   ```powershell
   cd C:\Users\User\Documents\GeoStatbidPython
   ```

3. **Run the script:**
   ```powershell
   python prediction_demo.py
   ```

4. **Follow the prompts:**
   - Select a client from the list
   - Wait for models to load/train (2-5 minutes if training)
   - Review model information
   - Enter product parameters
   - Get predictions

### What Happens

**First Time (Training Models):**
1. Script fetches 1.5 years of historical data from APIs
   - GMC products: ~30,000 products (snapshot)
   - Google Ads: ~10M+ rows (time-series, 549 days)
2. Saves all data to cache (for future runs)
3. Joins GMC + Google Ads data
4. Trains ML models (adaptively selected by Folder 3 Phase 3)
   - Evaluates multiple model types (Random Forest, Gradient Boosting, Ridge, Lasso, ElasticNet)
   - Selects best model based on cross-validation performance
   - May use different models for Conversions vs Revenue
5. Saves models in memory
6. Shows model performance (R² scores) and selected model types
7. **Time:** 2-5 minutes (depending on data size and model selection)

**Second Run (With Cache):**
1. Script checks cache:
   - ✅ GMC products: Uses cached data (instant)
   - ✅ Google Ads: Checks date range in cache
   - ✅ If cache covers requested range: Uses cached data (no API calls)
   - ⚠️ If cache missing dates: Fetches only incremental data (much faster)
2. Merges cached + new data automatically
3. Trains/retrains models if needed
4. Goes to prediction interface
5. **Time:** 10-30 seconds (if cache complete) or 1-2 minutes (if incremental fetch needed)

**Subsequent Runs (Models in Memory):**
1. Script loads models from memory (fast)
2. Skips data fetching and training
3. Goes straight to prediction interface
4. **Time:** 5-10 seconds

---

## 7. Understanding the Output

### Model Information

**Model Parameters:**
- Shows how models are configured (varies by model type)
- **Random Forest:** n_estimators, max_depth, min_samples_split, etc.
- **Gradient Boosting:** n_estimators, learning_rate, max_depth, etc.
- **Ridge/Lasso/ElasticNet:** alpha (regularization strength), l1_ratio (ElasticNet only)
- These are optimized based on dataset size and characteristics
- Model type is automatically selected by Folder 3 Phase 3

**Feature Importance:**
- Shows which features matter most for predictions
- **Tree-based models (Random Forest, Gradient Boosting):** Uses feature_importances_
- **Linear models (Ridge, Lasso, ElasticNet):** Uses absolute coefficients as importance
- Higher importance = more impact on predictions
- Helps understand what drives performance

**Model Performance (R² Score):**
- **R² = 1.0:** Perfect predictions (rare)
- **R² > 0.7:** Good model (reliable predictions)
- **R² 0.5-0.7:** Moderate model (somewhat reliable)
- **R² < 0.5:** Poor model (unreliable predictions)
- **R² < 0:** Model is worse than guessing (overfitting)

**Cross-Validation R²:**
- Tests model on data it hasn't seen
- More reliable than training R²
- **Negative CV R²:** Model is overfitting (not reliable)

### Parameter Ranges

**Numeric Parameters:**
- Shows min, max, mean, median from historical data
- Helps you enter realistic values
- Based on actual client data

**Categorical Parameters:**
- Shows available values from historical data
- Only shows values that exist in client's data
- Helps ensure valid inputs

### Predictions

**Output:**
- **Predicted Conversions:** Expected number of conversions
- **Predicted Revenue:** Expected revenue in dollars
- **Model Confidence:** Based on R² scores
- **Input Summary:** Shows what parameters were used

**Interpretation:**
- Predictions are estimates based on historical patterns
- Actual results may vary
- Use for planning and decision-making, not guarantees

---

## 8. Example Workflow

### Scenario: Predicting Performance for New Product

1. **Run Script:**
   ```powershell
   python prediction_demo.py
   ```

2. **Select Client:**
   - Choose client from list (e.g., "HockeyMonkey")

3. **Wait for Models:**
   - If first time: 2-5 minutes (training)
   - If models exist: 10-30 seconds (loading)

4. **Review Model Info:**
   - Check which model types were selected (Conversions and Revenue may differ)
   - Check R² scores (should be > 0.5 for reliable predictions)
   - Review feature importance (see what matters most)
   - Check parameter ranges (see available values)

5. **Enter Product Parameters:**
   - Product price: $99.99
   - Expected clicks: 100
   - Expected impressions: 1000
   - Category: "Hockey Sticks"
   - Device: "Desktop"
   - (Other parameters as prompted)

6. **Get Prediction:**
   - Predicted Conversions: 5.2
   - Predicted Revenue: $519.48
   - Model Confidence: Good (R² = 0.75)

7. **Test Scenarios:**
   - Try different prices
   - Try different click volumes
   - Compare predictions
   - Make data-driven decisions

---

## 9. Key Features

### Interactive Interface
- Step-by-step prompts
- Shows available values
- Validates inputs
- Clear error messages

### Model Insights
- Model type display (shows which model was selected for each target)
- Feature importance ranking (tree-based: feature_importances_, linear: coefficients)
- Model parameter display (varies by model type)
- Performance metrics
- Visual plots (feature importance charts)

### Flexible Predictions
- Test multiple scenarios
- Compare different configurations
- Understand what drives performance
- Make informed decisions

### Client-Specific
- Each client has its own models
- Trained on their historical data
- Parameter ranges from their data
- Accurate for their business

---

## 10. Limitations and Considerations

### Model Accuracy
- **Predictions are estimates:** Based on historical patterns
- **Not guarantees:** Actual results may vary
- **Context matters:** External factors not captured in model
- **Data quality:** Predictions depend on training data quality

### Model Overfitting
- **Negative CV R²:** Model is overfitting (not reliable)
- **Solution:** Folder 3 Phase 3 automatically tries alternative models (Gradient Boosting, Ridge, Lasso, ElasticNet) when overfitting is detected
- **Warning:** Script will warn if models are overfitting
- **Automatic Selection:** The script automatically selects the best model type to minimize overfitting

### Data Requirements
- **Minimum data:** Need sufficient historical data to train models
- **Data quality:** Predictions depend on data quality
- **Time period:** Uses 1.5 years of data (may need adjustment)

### Feature Limitations
- **Only uses available features:** Can't predict based on features not in training data
- **Categorical values:** Only values seen in historical data
- **Numeric ranges:** Based on historical min/max

---

## 11. Troubleshooting

### Error: "Models not in memory - training new models..."
**Solution:** This is normal for first run. Wait 2-5 minutes for training.

### Cache Not Working / Still Fetching All Data
**Possible Causes:**
- Cache metadata missing or corrupted
- Cache files deleted or moved
- Date range changed significantly

**Solution:**
- First run will always fetch all data (this is normal)
- Second run should use cache (check console for "✅ Using cached data")
- If cache isn't working, delete cache folder and rerun (will rebuild cache)
- Cache location: `prediction_cache\{ClientName}\`

### Error: "Failed to load or train models"
**Possible Causes:**
- Missing API credentials
- API access issues
- Insufficient data
- Network problems

**Solution:**
- Check `google-ads.yaml` and `credentials.json` exist
- Verify API access
- Check internet connection
- Ensure client has sufficient historical data

### Error: "Could not extract parameter ranges"
**Solution:** This is a warning, not an error. You can still enter values manually.

### Models Show Negative CV R²
**Meaning:** Models are overfitting (not reliable)

**Solution:**
- Use predictions with caution
- Consider retraining with more data
- May need to adjust model parameters

### "Feature not found" Error
**Solution:**
- Check that feature name matches exactly
- Use values from parameter ranges
- Ensure feature exists in training data

---

## 12. Best Practices

### When to Use This Tool

✅ **Good Use Cases:**
- Forecasting product performance
- Testing "what if" scenarios
- Understanding feature importance
- Planning product strategy
- Budget allocation decisions

❌ **Not Recommended For:**
- Guaranteeing results
- Replacing business judgment
- Making decisions without context
- Ignoring external factors

### How to Get Best Results

1. **Use Realistic Values:**
   - Stay within parameter ranges
   - Use values similar to historical data
   - Don't enter extreme outliers

2. **Check Model Performance:**
   - Ensure R² > 0.5 for reliable predictions
   - Check CV R² is positive
   - Review feature importance

3. **Test Multiple Scenarios:**
   - Don't rely on single prediction
   - Compare different configurations
   - Understand sensitivity

4. **Consider Context:**
   - External factors not in model
   - Market conditions
   - Seasonality
   - Competition

---

## 13. Data Caching System

### How Caching Works

**Purpose:**
- Dramatically speeds up subsequent runs (10-30x faster)
- Reduces API calls and server load
- Enables incremental data updates (only fetch what's new)

**What Gets Cached:**
1. **GMC Products** (`gmc_products_cache.pkl`)
   - Product snapshots (current product catalog)
   - Rarely changes, reused across runs
   - ~30,000 products per client

2. **Google Ads Data** (`googleads_data_cache.pkl`)
   - Time-series performance data
   - Cached with date range metadata
   - ~10M+ rows per client (549 days)

3. **Joined Data** (`joined_data_cache.pkl`)
   - Combined GMC + Google Ads data
   - Used for model training

4. **Cache Metadata** (`metadata.json`)
   - Stores date ranges for cached data
   - Tracks last update time
   - Enables smart incremental fetching

### Cache Behavior

**First Run:**
- No cache exists
- Fetches all data from APIs
- Saves everything to cache
- Takes 2-5 minutes

**Second Run (Cache Exists):**
- Checks cache metadata for date ranges
- **If cache covers requested range:**
  - Uses cached data (no API calls)
  - Takes 10-30 seconds
- **If cache missing dates:**
  - Fetches only incremental data (new dates)
  - Merges with cached data automatically
  - Takes 1-2 minutes (much faster than full fetch)

**Cache Management:**
- Cache is stored in: `prediction_cache\{ClientName}\`
- Cache persists between runs
- Cache is automatically updated when new data is fetched
- Cache can be manually deleted to force full refresh

### Cache Benefits

✅ **Speed:** 10-30x faster on subsequent runs
✅ **Efficiency:** Only fetches new/incremental data
✅ **Reliability:** Works offline if cache exists
✅ **Cost:** Reduces API quota usage

### Cache Limitations

⚠️ **Cache Size:** Large datasets (10M+ rows) take disk space
⚠️ **Staleness:** Old cache may not reflect latest products
⚠️ **Date Ranges:** Cache must cover requested date range

---

## 14. Technical Details (For Reference)

### Model Architecture

**Adaptive Model Selection (Folder 3 Phase 3):**
- **Algorithm Selection:** Automatically chooses best model type based on dataset characteristics
- **Available Models:**
  - **Random Forest:** Ensemble of decision trees (default for most cases)
  - **Gradient Boosting:** Sequential ensemble with early stopping (for medium datasets with overfitting)
  - **Ridge Regression:** Linear model with L2 regularization (for very small datasets)
  - **Lasso Regression:** Linear model with L1 regularization (for very small datasets)
  - **ElasticNet:** Linear model with L1+L2 regularization (for very small datasets)
- **Features:** Log-transformed numeric, label-encoded categorical
- **Targets:** Conversions (count), Revenue (dollars)
- **Regularization:** Adaptive based on dataset size and characteristics

**Model Selection Logic:**
- **Very small datasets (<500 products) or extreme overfitting (CV R² < -2.0):** Tries Ridge, Lasso, ElasticNet
- **Small datasets (500-5000) with overfitting (CV R² < -0.5):** Tries Ridge Regression
- **Medium datasets (5K-50K) with overfitting (CV R² < 0):** Tries Gradient Boosting with early stopping
- **Large datasets (>50K) or good Random Forest performance:** Uses Random Forest
- **Very sparse data (>95% zeros):** Prioritizes Gradient Boosting with aggressive regularization

**Model Parameters (Adaptive by Dataset Size):**
- **Random Forest:**
  - Very small datasets (<1K): n_estimators=10, max_depth=3, min_samples_split=100, min_samples_leaf=50
  - Small datasets (1K-2K): n_estimators=15, max_depth=4, min_samples_split=75, min_samples_leaf=30
  - Medium datasets (2K-10K): n_estimators=20, max_depth=5, min_samples_split=50, min_samples_leaf=20
  - Medium-large datasets (10K-100K): n_estimators=30, max_depth=7, min_samples_split=60, min_samples_leaf=25
  - Very large datasets (>100K): n_estimators=25, max_depth=6, min_samples_split=100, min_samples_leaf=30
- **Gradient Boosting:** n_estimators=100-200, learning_rate=0.05-0.1, early stopping enabled
- **Ridge/Lasso/ElasticNet:** Alpha values tuned via grid search (0.001 to 100)

**Feature Selection (Adaptive by Dataset Size):**
- **Very small datasets (<1K):** Max 5 features, min 3% importance, keep top 3
- **Small datasets (1K-2K):** Max 8 features, min 2% importance, keep top 4
- **Medium+ datasets:** Standard thresholds (max 15 features, min 1% importance, keep top 5)

**Cross-Validation (Adaptive by Dataset Size):**
- **Very small datasets (<1K):** 3-fold CV
- **Small datasets (1K-5K):** 4-fold CV
- **Larger datasets (≥5K):** 5-fold CV

**Outlier Handling:**
- **All outliers are preserved:** No capping or removal
- **Rationale:** Outliers represent real business signals (high-revenue products, successful campaigns)
- **Robustness:** Random Forest is naturally robust to outliers, and log transformation compresses large values naturally

### Data Processing

**Feature Engineering:**
- Log transformation for numeric features (log1p)
- Label encoding for categorical features
- Standard scaling for model input

**Data Sources:**
- Google Merchant Center (product data)
- Google Ads (performance data)
- Google Analytics 4 (conversion data, optional)

### Model Evaluation

**Metrics:**
- **R² Score:** How well model fits training data
- **CV R²:** Cross-validation score (more reliable)
- **RMSE:** Root Mean Squared Error
- **MAE:** Mean Absolute Error

---

## 15. Quick Reference

### Commands

**Run Prediction Demo:**
```powershell
cd C:\Users\User\Documents\GeoStatbidPython
python prediction_demo.py
```

### File Locations

**Scripts:**
- `C:\Users\User\Documents\GeoStatbidPython\prediction_demo.py`
- `C:\Users\User\Documents\GeoStatbidPython\EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

**Config Files:**
- `C:\Users\User\Documents\GeoStatbidPython\google-ads.yaml`
- `C:\Users\User\Documents\GeoStatbidPython\credentials.json`

**Outputs:**
- Feature importance plots saved to: `C:\Users\User\Documents\GeoStatbidPython\`

**Cache Files (Auto-Generated):**
- GMC products cache: `prediction_cache\{ClientName}\gmc_products_cache.pkl`
- Google Ads cache: `prediction_cache\{ClientName}\googleads_data_cache.pkl`
- Joined data cache: `prediction_cache\{ClientName}\joined_data_cache.pkl`
- Cache metadata: `prediction_cache\{ClientName}\metadata.json`
- **Location:** `C:\Users\User\Documents\GeoStatbidPython\prediction_cache\`

### Key Concepts

- **R² Score:** Model accuracy (higher is better, >0.5 is good)
- **CV R²:** Cross-validation score (tests on unseen data)
- **Feature Importance:** Which attributes matter most
- **Parameter Ranges:** Available values from historical data

### Interpretation Guide

- **R² > 0.7:** Good model, reliable predictions ✅
- **R² 0.5-0.7:** Moderate model, somewhat reliable ⚠️
- **R² < 0.5:** Poor model, unreliable predictions ❌
- **CV R² < 0:** Model overfitting, not reliable ❌

---

## 16. Summary

### What This Tool Does

- Uses ML models (adaptively selected: Random Forest, Gradient Boosting, Ridge, Lasso, or ElasticNet) to predict product performance
- Automatically selects the best model type for each dataset via Folder 3 Phase 3
- Interactive interface for testing scenarios
- Shows feature importance and model insights
- Displays which model type was selected for Conversions and Revenue
- Helps make data-driven decisions

### What You Need

**Scripts:**
- `prediction_demo.py`
- `EXPORT_HOCKEYMONKEY_GMC_GOOGLEADS_JOINED.py`

**Config Files:**
- `google-ads.yaml`
- `credentials.json`

**Access:**
- GMC API access
- Google Ads API access
- GA4 API access (optional)

### How to Use

1. Run script
2. Select client
3. Wait for models (2-5 min first time)
4. Enter product parameters
5. Get predictions
6. Test scenarios

### Key Takeaways

- **Predictions are estimates:** Not guarantees
- **Check model performance:** R² > 0.5 for reliability
- **Use realistic values:** Stay within parameter ranges
- **Test multiple scenarios:** Don't rely on single prediction
- **Consider context:** External factors not in model

---

**Questions?** Contact the analytics team for support with model interpretation or troubleshooting.

**Last Updated:** January 4, 2026

**Recent Updates:**
- ✅ **Phase 3 Integration:** Now supports adaptive model selection (Random Forest, Gradient Boosting, Ridge, Lasso, ElasticNet)
- ✅ **Model Type Display:** Shows which model type was selected for Conversions and Revenue
- ✅ **Feature Importance:** Handles both tree-based models (feature_importances_) and linear models (coefficients)
- ✅ **Model Parameters:** Extracts and displays parameters for all model types
- ✅ **Adaptive Improvements for Small Datasets (Jan 2026):**
  - Adaptive regularization based on dataset size (very small <1K, small 1K-2K, medium 2K-10K, etc.)
  - Adaptive feature selection thresholds (fewer features for smaller datasets)
  - Adaptive cross-validation folds (3-fold for <1K, 4-fold for 1K-5K, 5-fold for ≥5K)
  - Outlier preservation (all outliers kept as real business signals)
  - Prevents overfitting on small datasets while maintaining performance on larger datasets
- ✅ Added smart caching system for GMC products and Google Ads data
- ✅ Incremental data fetching (only new dates, not full history)
- ✅ Automatic cache management (saves/loads date ranges)
- ✅ 10-30x faster on subsequent runs when cache is available

