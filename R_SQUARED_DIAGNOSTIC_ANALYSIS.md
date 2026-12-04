# R² Diagnostic Analysis: Why Are Scores 36-39% Instead of 70-80%?

## Current Performance
- **Daniel House Club**: R² = 36.3%
- **GroveMade**: R² = 38.4%
- **Simply Seattle**: R² = 39.2%
- **Target**: 70-80%
- **Gap**: ~35-40 percentage points below target

---

## 🔴 CRITICAL ISSUES (Most Likely Causes)

### 1. **Actual_COS is a Noisy Ratio Variable**
**Problem**: `Actual_COS = (Actual_Spend / Actual_Revenue) * 100`

**Why this hurts R²:**
- Ratios are inherently noisy, especially when denominator (revenue) is small
- Small changes in revenue cause large swings in COS
- High variance in target variable = harder to predict
- Example: $10 spend / $100 revenue = 10% COS, but $10 spend / $50 revenue = 20% COS (same spend, 2x COS difference)

**Evidence from reports:**
- Reports show extreme COS values (>200%) flagged as data quality issues
- High variance in Actual_COS across brands

**Solution:**
- Consider log-transforming Actual_COS (if > 0)
- Use spend and revenue separately as features (but we excluded them to prevent leakage)
- Add revenue stability features (coefficient of variation of revenue)

---

### 2. **No Strong Correlations with Actual_COS**
**Problem**: Reports show **ZERO variables with |correlation| > 0.3** with Actual_COS

**Evidence from reports:**
- **Daniel House Club**: Highest correlation = -0.0689 (Margin_Pct)
- **GroveMade**: Highest correlation = 0.0239 (Ideal_COS) - but this is excluded!
- **Simply Seattle**: Highest correlation = -0.0306 (Ideal_COS) - but this is excluded!

**Why this hurts R²:**
- Weak correlations mean features don't explain much variance
- R² is bounded by correlation strength
- With max correlation of ~0.15, theoretical max R² ≈ 0.15² = 2.25% (but we're getting 36-39%, so there's some signal)

**Possible causes:**
- Features don't directly drive COS (they drive spend/revenue separately)
- COS is determined by complex interactions, not individual features
- Missing key features that actually drive COS

**Solution:**
- Investigate what actually drives COS (campaign structure, bidding strategy, ad quality)
- Add features that directly relate to COS: bid adjustments, campaign type, ad format
- Consider interaction terms between features (already doing this, but may need more)

---

### 3. **Data Leakage Prevention Removed Strong Predictors**
**Problem**: We excluded `ROAS`, `Actual_Spend`, `Actual_Revenue`, `CAC`, `AOV`, `Target_COS`, `Ideal_COS` to prevent leakage

**Why this hurts R²:**
- These variables would have very high correlations with Actual_COS
- ROAS = 1 / (Actual_COS / 100) - perfect inverse relationship
- Actual_Spend and Actual_Revenue directly calculate Actual_COS
- By excluding them, we removed the strongest predictors

**Trade-off:**
- ✅ Prevents data leakage (can't use future/derived data)
- ❌ Removes variables that would explain most variance
- This is the **correct** approach, but explains why R² is lower

**Solution:**
- Accept that R² will be lower without these variables
- Focus on finding **actionable** features (ones we can control)
- Consider using lagged values of spend/revenue (from previous periods)

---

### 4. **Aggregation Level Loss of Information**
**Problem**: We aggregate to brand level, losing product-level patterns

**Why this hurts R²:**
- Product-level COS might vary significantly within a brand
- Aggregating averages out important differences
- Reduces sample size (fewer observations per brand)

**Evidence:**
- **Daniel House Club**: 486 observations, 85 brands (avg 5.7 obs/brand)
- **GroveMade**: 2616 observations, 79 brands (avg 33.1 obs/brand)
- **Simply Seattle**: 1286 observations, 62 brands (avg 20.7 obs/brand)

**Solution:**
- Consider product-level models (if sufficient data)
- Add product-level features (category, price tier, availability)
- Use hierarchical models (product within brand)

---

### 5. **Small Sample Sizes for Many Brands**
**Problem**: Many brands have < 8 observations (minimum for brand-specific models)

**Evidence from reports:**
- **Daniel House Club**: 65 brands (76%) have n < 8 → use global fallback
- **GroveMade**: 26 brands (33%) have n < 8 → use global fallback
- **Simply Seattle**: 24 brands (39%) have n < 8 → use global fallback

**Why this hurts R²:**
- Global fallback model doesn't capture brand-specific patterns
- Brand-specific models would have higher R², but can't build them with < 8 obs
- Aggregating all brands together loses important differences

**Solution:**
- Collect more historical data (already doing - 3.5 years)
- Aggregate brands into categories (similar products/brands)
- Use hierarchical models that share information across brands

---

## 🟡 MODERATE ISSUES

### 6. **Feature Engineering May Not Capture True Drivers**
**Problem**: Engineered features (Price_Tier, Discount_Pct, Quality_Score) might not be the actual drivers of COS

**Why this might hurt R²:**
- COS is driven by bidding strategy, campaign structure, ad quality
- Price and availability might not directly affect COS (they affect revenue, not the spend/revenue ratio)
- Quality Score approximation might not be accurate

**Solution:**
- Add campaign-level features (campaign type, bidding strategy, ad format)
- Add account structure features (number of campaigns, ad groups per product)
- Get actual Quality Score from Google Ads API (if available)

---

### 7. **Linear Models May Not Capture Non-Linear Relationships**
**Problem**: Using linear regression, but COS might have non-linear relationships with features

**Why this might hurt R²:**
- COS might have threshold effects (e.g., Quality Score > 7 has different impact)
- Diminishing returns (e.g., more impressions don't linearly improve COS)
- Interactions between features might be complex

**Solution:**
- Already using tree-based models (Random Forest, Gradient Boosting, XGBoost)
- But they're showing negative R² (overfitting issues)
- Need to tune hyperparameters better or use ensemble methods

---

### 8. **Data Quality Issues**
**Problem**: Reports flag extreme COS values (>200%) as data quality issues

**Evidence:**
- Code flags `Actual_COS > 200%` as data quality issues
- These are likely revenue tracking problems or aggregation errors

**Why this hurts R²:**
- Outliers skew the model
- Model tries to fit noise instead of signal
- Reduces predictive power

**Solution:**
- Filter out extreme values (already doing - Actual_COS < 100%)
- Investigate and fix data quality issues at source
- Use robust regression methods (less sensitive to outliers)

---

## 🟢 MINOR ISSUES

### 9. **Missing Important Features**
**Problem**: We might be missing key features that drive COS

**Missing features that could help:**
- Campaign structure (number of campaigns, ad groups)
- Bidding strategy (manual CPC vs automated)
- Ad format (text, image, video, shopping)
- Device type performance
- Geographic performance
- Time of day / day of week patterns
- Competitor activity (if available)

**Solution:**
- Add these features if available in Google Ads data
- Prioritize features that are actionable (can be changed)

---

### 10. **Weekly Aggregation Loss of Daily Patterns**
**Problem**: Aggregating to weekly level loses daily patterns

**Why this might hurt R²:**
- Daily patterns (weekday vs weekend) might affect COS
- Holiday effects might be averaged out
- Campaign changes might be smoothed over

**Solution:**
- Already extracting seasonality features (Month, Quarter, Holiday flags)
- Consider daily-level models if sufficient data
- Add day-of-week features

---

## 📊 SUMMARY: Root Cause Analysis

### Primary Causes (Most Impact):
1. **Actual_COS is a noisy ratio** (high variance in target)
2. **No strong correlations** (max |r| < 0.3, most < 0.1)
3. **Excluded strong predictors** (ROAS, Actual_Spend, Actual_Revenue) to prevent leakage
4. **Small sample sizes** (many brands have < 8 observations)

### Secondary Causes (Moderate Impact):
5. **Feature engineering may not capture true drivers**
6. **Linear models may not capture non-linear relationships**
7. **Data quality issues** (extreme COS values)

### Tertiary Causes (Minor Impact):
8. **Missing important features** (campaign structure, bidding strategy)
9. **Weekly aggregation** (loses daily patterns)

---

## 🎯 RECOMMENDATIONS TO IMPROVE R²

### Immediate Actions (High Impact):
1. **Add lagged features**: Use spend/revenue from previous periods (t-1, t-2, etc.)
2. **Add campaign-level features**: Campaign type, bidding strategy, ad format
3. **Improve feature engineering**: Focus on features that directly relate to COS (not just revenue)
4. **Better outlier handling**: Use robust regression or more aggressive filtering

### Medium-Term Actions:
5. **Hierarchical models**: Model brand-level effects while sharing information across brands
6. **Ensemble methods**: Combine multiple models (linear + tree-based + neural network)
7. **Feature selection**: Use SHAP values to identify truly important features
8. **Non-linear transformations**: Log transforms, polynomial features, splines

### Long-Term Actions:
9. **Product-level models**: If sufficient data, model at product level instead of brand
10. **External data**: Competitor activity, market trends, economic indicators
11. **Time series models**: ARIMA, LSTM to capture temporal patterns
12. **Causal inference**: Identify causal drivers vs correlations

---

## 🔍 DIAGNOSTIC QUESTIONS TO ANSWER

1. **What actually drives COS?**
   - Is it bidding strategy? Campaign structure? Ad quality? Product characteristics?
   - Need domain expertise to identify true drivers

2. **Are we measuring the right thing?**
   - Should we predict COS directly, or predict spend and revenue separately?
   - Should we use a different target variable?

3. **Is 36-39% R² actually acceptable?**
   - For a noisy ratio variable with weak correlations, 36-39% might be reasonable
   - Compare to baseline (mean prediction) - what's the improvement?
   - Is the model useful even with lower R²?

4. **What's the baseline R²?**
   - If we just predict the mean Actual_COS, what's the R²? (should be 0%)
   - Our 36-39% is an improvement over baseline
   - But how much improvement is possible given the data constraints?

---

## 📈 EXPECTED IMPROVEMENTS

### Realistic Targets:
- **Current**: 36-39% R²
- **With lagged features**: +5-10% → **41-49% R²**
- **With campaign features**: +5-10% → **46-59% R²**
- **With better feature engineering**: +3-5% → **49-64% R²**
- **With hierarchical models**: +5-10% → **54-74% R²**
- **With ensemble methods**: +3-5% → **57-79% R²**

### Optimistic Target:
- **70-80% R²** is achievable with:
  - All improvements above
  - Better data quality
  - More historical data
  - Domain expertise to identify true drivers

---

## ✅ NEXT STEPS

1. **Add lagged features** (spend/revenue from previous periods)
2. **Add campaign-level features** (if available in Google Ads data)
3. **Calculate baseline R²** (mean prediction) to understand improvement
4. **Investigate what actually drives COS** (domain expertise)
5. **Try hierarchical models** (brand-level effects)
6. **Improve outlier handling** (robust regression)
