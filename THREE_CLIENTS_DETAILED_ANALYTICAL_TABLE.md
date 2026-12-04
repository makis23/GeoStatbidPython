# THREE CLIENTS - DETAILED ANALYTICAL COMPARISON TABLE

## Generated: 2026-01-21

---

## COMPREHENSIVE ANALYTICAL COMPARISON

| **Category** | **Metric** | **Daniel House Club** | **Simply Seattle** | **GroveMade** |
|--------------|-----------|----------------------|-------------------|---------------|
| **DATA CHARACTERISTICS** | | | | |
| | Data Range | 3.7 years (1,338 days) | 5.5 years (2,004 days) | 5.5 years (2,004 days) |
| | Date Range | 2022-05-23 to 2026-01-19 | 2020-07-26 to 2026-01-19 | 2020-07-26 to 2026-01-19 |
| | Total Brands/Products | 213 | 91 | 85 |
| | Total Revenue | $390,491.65 | $953,485.77 | $7,265,442.88 |
| | Total Observations | 510 | 1,392 | 4,011 |
| | Observations per Brand (Mean) | 2.39 | 15.30 | 47.19 |
| | Observations per Brand (Median) | 1.00 | 10.50 | 25.00 |
| | Revenue Concentration (Top 10%) | 82.8% (HIGH) | 88.9% (HIGH) | 82.9% (HIGH) |
| | Revenue Concentration (Top 20%) | N/A | 91.7% | 92.8% |
| | | | | |
| **ML MODEL COVERAGE & QUALITY** | | | | |
| | Brands with ML-Optimized COS | 4 (1.9%) | 62 (68.1%) | 79 (92.9%) |
| | Brands with Revenue Data | 86 (40.4%) | 62 (68.1%) | 79 (92.9%) |
| | Brand-Specific Models | 4 brands | 22 brands | 22 brands |
| | Global Fallback Model Usage | 209 brands (98.1%) | 69 brands (75.8%) | 63 brands (74.1%) |
| | Brands with ≥8 Observations | 22 (10.3%) | 38 (41.8%) | 54 (63.5%) |
| | Brands with ≥20 Observations | 5 (2.3%) | 19 (20.9%) | 44 (51.8%) |
| | Average ML Confidence | 30.5% | 64.5% | 41.1% |
| | High Confidence Models (R² ≥ 70%) | 0 brands | 1 brand | 0 brands |
| | Medium Confidence Models (R² 50-70%) | 4 brands | 59 brands | 4 brands |
| | Low Confidence Models (R² < 50%) | 0 brands | 2 brands | 75 brands |
| | Global Model R² | 0.8163 | 0.8163 | 0.5088 |
| | Global Model Type | Quadratic | Quadratic | Power Law |
| | | | | |
| **COS DRIVERS MODEL** | | | | |
| | COS Drivers R² | 0.2888 (28.9%) | 0.5762 (57.6%) | 0.4424 (44.2%) |
| | Model Quality Rating | 🔴 CRITICAL (Very Low) | ⚠️ MODERATE | ⚠️ MODERATE |
| | Selected Feature Method | All Features (Baseline) | All Features (Baseline) | Forward Selection |
| | Total Features Used | 10 features | 10 features | 9 features |
| | Features-to-Samples Ratio | 0.047 (10/213) ✅ GOOD | 0.110 (10/91) ⚠️ HIGH | 0.106 (9/85) ⚠️ HIGH |
| | Top Feature (Importance) | Product_Lifecycle_Stage (25.86) | Product_Lifecycle_Stage (9.19) | Quality_Score (11.80) |
| | | | | |
| **BEST METHOD SELECTION** | | | | |
| | 🏆 Best Overall Method | **Hybrid** | **Hybrid** | **Mathematical** |
| | Selection Criteria | Lowest MAE | Lowest MAE | Lowest MAE |
| | Best Method MAE | 15.53% | 10.58% | 12.03% |
| | Best Method RMSE | 24.06% | 14.11% | 16.35% |
| | | | | |
| **METHOD DISTRIBUTION** | | | | |
| | Hybrid | 134 brands (62.9%) | 55 brands (60.4%) | 13 brands (15.3%) |
| | Mathematical | 78 brands (36.6%) | 20 brands (22.0%) | 64 brands (75.3%) |
| | ML-Optimized | 1 brand (0.5%) | 16 brands (17.6%) | 8 brands (9.4%) |
| | | | | |
| **MATHEMATICAL METHOD METRICS** | | | | |
| | MAE (Mean Absolute Error) | 15.56% | 15.54% | 12.03% |
| | RMSE (Root Mean Squared Error) | 24.15% | 19.51% | 16.35% |
| | MAPE (Mean Absolute % Error) | 150.88% | 120.61% | 43.77% |
| | Correlation with Actual COS | -0.1048 | 0.0093 | -0.1367 |
| | Variance (Consistency) | 40.86 | 186.67 | 15.83 |
| | Sample Size (Brands) | 80 brands | 59 brands | 72 brands |
| | COS Range | 0.00% - 80.10% | 0.00% - 80.10% | 19.60% - 37.60% |
| | Mean COS | 31.56% | 31.56% | 24.57% |
| | Median COS | 28.60% | 28.60% | 24.60% |
| | Std Dev COS | 16.08% | 16.08% | 4.11% |
| | Confidence | 100% | 100% | 100% |
| | | | | |
| **ML-OPTIMIZED METHOD METRICS** | | | | |
| | MAE (Mean Absolute Error) | 20.83% | 15.34% | 22.46% |
| | RMSE (Root Mean Squared Error) | 29.64% | 19.58% | 26.97% |
| | MAPE (Mean Absolute % Error) | 74.87% | 64.39% | 66.84% |
| | Correlation with Actual COS | 0.0000 | 0.0000 | 0.0000 |
| | Variance (Consistency) | 49.13 | 19.76 | 31.04 |
| | Sample Size (Brands) | 4 brands | 59 brands | 72 brands |
| | COS Range | 5.42% - 19.02% | 0.08% - 16.34% | 0.34% - 26.31% |
| | Mean COS | 12.23% | 7.17% | 8.67% |
| | Median COS | 12.23% | 7.03% | 7.31% |
| | Std Dev COS | 5.81% | 4.55% | 5.54% |
| | Average Confidence | 30.5% | 64.5% | 41.1% |
| | High Confidence (R² ≥ 70%) | 0 brands | 1 brand | 0 brands |
| | Model Types Used | Sigmoid (2), Power Law (2) | Various (22 models) | Linear, Power Law, Sigmoid, etc. |
| | | | | |
| **HYBRID METHOD METRICS** | | | | |
| | MAE (Mean Absolute Error) | 15.53% | 10.58% | 13.69% |
| | RMSE (Root Mean Squared Error) | 24.06% | 14.11% | 18.43% |
| | MAPE (Mean Absolute % Error) | 150.54% | 72.25% | 41.99% |
| | Correlation with Actual COS | 0.0000 | 0.0000 | 0.0000 |
| | Variance (Consistency) | 40.20 | 63.55 | 12.46 |
| | Sample Size (Brands) | 80 brands | 59 brands | 72 brands |
| | COS Range | 2.10% - 80.10% | 2.10% - 80.10% | 14.44% - 29.56% |
| | Mean COS | 25.37% | 25.37% | 20.22% |
| | Median COS | 21.95% | 21.95% | 20.10% |
| | Std Dev COS | 14.51% | 14.51% | 3.59% |
| | Average Math Weight | 99.6% | 73.3% | 73.0% |
| | Average ML Weight | 0.4% | 26.7% | 27.0% |
| | Average Confidence | 99.7% | 90.6% | 84.1% |
| | | | | |
| **METHOD COMPARISON (Absolute Differences)** | | | | |
| | ML vs Math (MAE) | +5.26% (+33.8%) | -0.21% (-1.3%) | +10.43% (+86.7%) |
| | ML vs Math (RMSE) | +5.49% (+22.7%) | +0.06% (+0.3%) | +10.62% (+65.0%) |
| | ML vs Math (Correlation) | +0.1048 (+100.0%) | -0.0093 (-100.0%) | +0.1367 (+100.0%) |
| | Hybrid vs Math (MAE) | -0.03% (-0.2%) | -4.96% (-31.9%) | +1.66% (+13.8%) |
| | Hybrid vs Math (RMSE) | -0.09% (-0.4%) | -5.40% (-27.7%) | +2.08% (+12.7%) |
| | Hybrid vs Math (Correlation) | +0.1048 (+100.0%) | -0.0093 (-100.0%) | +0.1367 (+100.0%) |
| | Hybrid vs ML (MAE) | -5.30% (-25.4%) | -4.75% (-31.0%) | -8.77% (-39.0%) |
| | Hybrid vs ML (RMSE) | -5.58% (-18.8%) | -5.47% (-27.9%) | -8.54% (-31.7%) |
| | | | | |
| **BRAND-LEVEL METHOD PERFORMANCE** | | | | |
| | Mathematical Avg Error | 14.93% | 9.51% | 12.98% |
| | Mathematical Min Error | 0.13% | 0.83% | 0.13% |
| | Mathematical Max Error | 77.28% | 31.66% | 53.36% |
| | Mathematical Std Dev | 17.86% | 9.44% | 12.71% |
| | ML-Optimized Avg Error | N/A (1 brand) | 7.61% | 3.96% |
| | ML-Optimized Min Error | N/A | 0.10% | 0.62% |
| | ML-Optimized Max Error | N/A | 14.10% | 8.73% |
| | ML-Optimized Std Dev | N/A | 3.81% | 2.84% |
| | Hybrid Avg Error | 9.52% (1 brand) | 4.21% | 2.91% |
| | Hybrid Min Error | 9.52% | 0.12% | 0.20% |
| | Hybrid Max Error | 9.52% | 9.64% | 7.55% |
| | Hybrid Std Dev | N/A | 2.93% | 2.64% |
| | | | | |
| **DATA QUALITY METRICS** | | | | |
| | Spend-Revenue Correlation (r) | 0.216 (WEAK) | 0.977 (STRONG) | 0.773 (MODERATE) |
| | Spend-Revenue Correlation² (r²) | 0.047 | 0.954 | 0.597 |
| | Power Law Exponent (b) | 0.647 | 0.996 | 0.869 |
| | Diminishing Returns (b < 1) | ✅ Yes | ✅ Yes | ✅ Yes |
| | Saturation Evidence | ✅ Yes (p=0.0160) | ✅ Yes (p=0.0432) | ✅ Yes (p=0.1694) |
| | Threshold Evidence | ✅ Yes | ✅ Yes | ✅ Yes |
| | Mean Revenue per Spend | 98.34 | 30.92 | 40.90 |
| | Median Revenue per Spend | 18.30 | 7.76 | 5.02 |
| | | | | |
| **SPEND-REVENUE MODEL TYPES** | | | | |
| | Linear Models | 0 | 8 brands | 8 brands |
| | Quadratic Models | 0 | 0 | 1 brand |
| | Logarithmic Models | 0 | 0 | 1 brand |
| | Power Law Models | 2 brands | 1 brand | 6 brands |
| | Exponential Decay Models | 0 | 1 brand | 3 brands |
| | Hill Function Models | 0 | 0 | 0 |
| | Sigmoid Models | 2 brands | 12 brands | 3 brands |
| | | | | |
| **TOP PERFORMING BRANDS (Best Accuracy)** | | | | |
| | Best Brand (Mathematical) | Bjorn Wiinblad (0.13% error) | Gear (0.83% error) | Grovemade MagSafe Stand (0.13% error) |
| | Best Brand (ML-Optimized) | Modway (57.10% error) | Discount Mugs (0.10% error) | Grovemade Wool Felt Desk Pad (0.62% error) |
| | Best Brand (Hybrid) | Surya (9.52% error) | The Great PNW (0.12% error) | Grovemade Desk Shelf Solid Maple (0.20% error) |
| | | | | |
| **WORST PERFORMING BRANDS (Highest Error)** | | | | |
| | Worst Brand (Mathematical) | Buster + Punch (77.28% error) | Old World Christmas (31.66% error) | Grovemade MagSafe Stand Maple (53.36% error) |
| | Worst Brand (ML-Optimized) | Modway (57.10% error) | Strideline (14.10% error) | N/A (all < 9%) |
| | Worst Brand (Hybrid) | Surya (9.52% error) | American Classics (1.49% error) | Grovemade Desk Shelf Maple (0.65% error) |
| | | | | |
| **TIER GROUP ANALYSIS** | | | | |
| | High Margin + High Performance | N/A | N/A | N/A |
| | High Margin + Low Performance | N/A | 16 brands | 5 brands |
| | Medium Margin + High Performance | 2 brands | 2 brands | N/A |
| | Medium Margin + Medium Performance | 2 brands | 2 brands | 4 brands |
| | Medium Margin + Low Performance | 21 brands | 30 brands | 13 brands |
| | Low Margin + High Performance | N/A | N/A | 1 brand |
| | Low Margin + Low Performance | 4 brands | 6 brands | 56 brands |
| | | | | |
| **INPUT PARAMETERS** | | | | |
| | Shipping % Range | 5.00% - 17.50% | 12.50% - 17.50% | 7.50% - 12.50% |
| | Shipping % Mean | 8.75% | 13.72% | 9.81% |
| | Shipping % Median | 7.50% | 12.50% | 7.50% |
| | AOV Range | $36.74 - $1,835.97 | $26.78 - $103.56 | $93.11 - $413.64 |
| | AOV Mean | $582.63 | $68.30 | $235.00 |
| | AOV Median | $277.78 | $67.91 | $201.06 |
| | Processing Fees | 2.9% (default) | 2.9% (default) | 2.9% (default) |
| | Other Fees | 0% (default) | 0% (default) | 0% (default) |
| | | | | |
| **CROSS-VALIDATION RESULTS** | | | | |
| | Brands with CV Performed | 2 brands | 16 brands | 15 brands |
| | Brands with Overfitting Detected | 2 brands | 12 brands | 10 brands |
| | Average CV R² (where available) | -2.29 (poor) | 0.15 (moderate) | 0.20 (moderate) |
| | Average Train-CV R² Difference | 4.92 | 0.45 | 0.24 |
| | | | | |
| **MODEL TYPE DISTRIBUTION** | | | | |
| | Brand Models: Linear | 0 | 8 | 8 |
| | Brand Models: Quadratic | 0 | 0 | 1 |
| | Brand Models: Logarithmic | 0 | 0 | 1 |
| | Brand Models: Power Law | 2 | 1 | 6 |
| | Brand Models: Exponential Decay | 0 | 1 | 3 |
| | Brand Models: Sigmoid | 2 | 12 | 3 |
| | Global Model Type | Quadratic | Quadratic | Power Law |
| | Global Model R² | 0.8163 | 0.8163 | 0.5088 |
| | | | | |
| **FEATURE IMPORTANCE (COS Drivers)** | | | | |
| | Top Feature 1 | Product_Lifecycle_Stage (25.86) | Product_Lifecycle_Stage (9.19) | Quality_Score (11.80) |
| | Top Feature 2 | Price_Tier (1.66) | Conversion_Efficiency_Tier (8.46) | ConvRate_Manual (2.13) |
| | Top Feature 3 | Price_Tier_Numeric (1.66) | Avg CPC (USD) (8.26) | Product_Lifecycle_Stage (0.63) |
| | Top Feature 4 | Shipping_Volume_Interaction (0.52) | Quality_Score (5.97) | Margin_PriceTier_Interaction (0.15) |
| | Top Feature 5 | Price_Positioning (0.32) | CTR (%) (2.75) | Conversion_Efficiency_Tier (0.13) |
| | | | | |
| **DATA SPARSITY ANALYSIS** | | | | |
| | Brands with 1 Observation | 18 (20.9%) | 8 (12.9%) | 7 (8.9%) |
| | Brands with 2-3 Observations | 27 (31.4%) | 9 (14.5%) | 10 (12.7%) |
| | Brands with 4-7 Observations | 19 (22.1%) | 7 (11.3%) | 8 (10.1%) |
| | Brands with 8+ Observations | 22 (25.6%) | 38 (61.3%) | 54 (68.4%) |
| | Brands with 20+ Observations | 5 (5.8%) | 19 (30.6%) | 44 (55.7%) |
| | Mean Observations per Brand | 5.93 | 22.45 | 50.77 |
| | Median Observations per Brand | 3.00 | 10.50 | 25.00 |
| | | | | |
| **REVENUE CONCENTRATION DETAILS** | | | | |
| | Top 10% Revenue % | 82.8% | 88.9% | 82.9% |
| | Top 20% Revenue % | N/A | 91.7% | 92.8% |
| | Concentration Level | HIGH | HIGH | HIGH |
| | Weighted Regression Applied | ✅ Yes | ✅ Yes | ✅ Yes |
| | | | | |
| **TEMPORAL COVERAGE** | | | | |
| | Unique Dates | 1,248 | 1,963 | 1,997 |
| | Days Span | 1,337 days | 2,003 days | 2,003 days |
| | Temporal Coverage % | 100.0% | 100.0% | 100.0% |
| | Observations per Date (Mean) | 2,207.73 | 1,549.59 | 116.32 |
| | | | | |
| **CORRELATION ANALYSIS** | | | | |
| | Spend-Revenue Correlation (Linear) | 0.216 (WEAK) | 0.977 (STRONG) | 0.773 (MODERATE) |
| | Spend-Revenue Correlation (Log-Log) | 0.594 | N/A | N/A |
| | Correlation Interpretation | Weak relationship | Strong relationship | Moderate relationship |
| | | | | |
| **SATURATION ANALYSIS** | | | | |
| | Efficiency Trend | -1.7747 | -0.0192 | -0.0250 |
| | Has Saturation | ✅ Yes | ✅ Yes | ✅ Yes |
| | Saturation p-value | 0.0160 | 0.0432 | 0.1694 |
| | Statistical Significance | ✅ Significant | ✅ Significant | ⚠️ Not Significant |
| | | | | |
| **THRESHOLD ANALYSIS** | | | | |
| | Low Spend Efficiency (Bottom 10%) | 459.03 | 180.84 | 332.36 |
| | High Spend Efficiency (Top 90%) | 57.38 | 14.02 | 8.44 |
| | Efficiency Ratio | 0.13x | 0.08x | 0.03x |
| | Has Threshold Effect | ✅ Yes | ✅ Yes | ✅ Yes |
| | | | | |
| **METHOD RELIABILITY SCORES** | | | | |
| | Mathematical Reliability | 100% | 100% | 100% |
| | ML-Optimized Reliability (Avg) | 30.5% | 64.5% | 41.1% |
| | Hybrid Reliability (Avg) | 99.7% | 90.6% | 84.1% |
| | | | | |
| **RECOMMENDATIONS** | | | | |
| | Primary Method | Hybrid | Hybrid | Mathematical |
| | Action Required | Collect more data | Continue current approach | Improve ML models |
| | Data Collection Priority | 🔴 HIGH | 🟢 LOW | 🟡 MEDIUM |
| | COS Drivers Improvement | 🔴 CRITICAL | 🟡 MODERATE | 🟡 MODERATE |
| | ML Model Improvement | 🔴 CRITICAL | 🟢 GOOD | 🟡 MODERATE |

---

## DETAILED METHOD ACCURACY BREAKDOWN

### Daniel House Club

| **Method** | **MAE** | **RMSE** | **MAPE** | **Correlation** | **Variance** | **Sample** | **Confidence** |
|-----------|---------|----------|----------|----------------|--------------|------------|----------------|
| Mathematical | 15.56% | 24.15% | 150.88% | -0.1048 | 40.86 | 80 brands | 100% |
| ML-Optimized | 20.83% | 29.64% | 74.87% | 0.0000 | 49.13 | 4 brands | 30.5% |
| Hybrid | 15.53% | 24.06% | 150.54% | 0.0000 | 40.20 | 80 brands | 99.7% |

**Winner:** Hybrid (by 0.03% MAE improvement)
**Key Issue:** Very low ML coverage (1.9%) - essentially using Mathematical

### Simply Seattle

| **Method** | **MAE** | **RMSE** | **MAPE** | **Correlation** | **Variance** | **Sample** | **Confidence** |
|-----------|---------|----------|----------|----------------|--------------|------------|----------------|
| Mathematical | 15.54% | 19.51% | 120.61% | 0.0093 | 186.67 | 59 brands | 100% |
| ML-Optimized | 15.34% | 19.58% | 64.39% | 0.0000 | 19.76 | 59 brands | 64.5% |
| Hybrid | 10.58% | 14.11% | 72.25% | 0.0000 | 63.55 | 59 brands | 90.6% |

**Winner:** Hybrid (by 31.9% MAE improvement)
**Key Strength:** Balanced ML-Math combination working well

### GroveMade

| **Method** | **MAE** | **RMSE** | **MAPE** | **Correlation** | **Variance** | **Sample** | **Confidence** |
|-----------|---------|----------|----------|----------------|--------------|------------|----------------|
| Mathematical | 12.03% | 16.35% | 43.77% | -0.1367 | 15.83 | 72 brands | 100% |
| ML-Optimized | 22.46% | 26.97% | 66.84% | 0.0000 | 31.04 | 72 brands | 41.1% |
| Hybrid | 13.69% | 18.43% | 41.99% | 0.0000 | 12.46 | 72 brands | 84.1% |

**Winner:** Mathematical (by 13.8% MAE improvement)
**Key Issue:** ML models unreliable despite high coverage (92.9%)

---

## MODEL TYPE DISTRIBUTION BY CLIENT

### Daniel House Club
- **Sigmoid:** 2 brands (Jaipur Living, Modway)
- **Power Law:** 2 brands (Rove Concepts, Surya)
- **Total Brand Models:** 4

### Simply Seattle
- **Sigmoid:** 12 brands (47 Brand, Champion, Homefield, Lakeshirts, Wincraft, etc.)
- **Linear:** 8 brands (BCS Apparel, Chalo, College Traditions, New Era, Starter, etc.)
- **Exponential Decay:** 1 brand ('47 brand)
- **Power Law:** 1 brand (Mitchell & Ness)
- **Total Brand Models:** 22

### GroveMade
- **Linear:** 8 brands (Desk Shelf Maple, Desk Shelf Walnut, Matte Desk Pad Dark Green, etc.)
- **Power Law:** 6 brands (Desk Hardwood Maple, Leather Desk Pad Tan, Matte Desk Pad Black, etc.)
- **Sigmoid:** 3 brands (Desk Shelf Solid Walnut, Wood Monitor Stand Walnut, Notepad Black)
- **Exponential Decay:** 3 brands (Matte Desk Pad Dark Grey, Wool Felt Desk Pad Dark Grey, etc.)
- **Quadratic:** 1 brand (Leather Desk Pad Black)
- **Logarithmic:** 1 brand (Matte Desk Pad Light Grey)
- **Total Brand Models:** 22

---

## FEATURE ENGINEERING COMPARISON

| **Feature Type** | **Daniel House Club** | **Simply Seattle** | **GroveMade** |
|-----------------|----------------------|-------------------|---------------|
| Lagged Features | ✅ Spend_Lag1, Spend_Lag2, Revenue_Lag1, Revenue_Lag2, COS_Lag1, COS_Lag2 | ✅ Same | ✅ Same |
| Campaign Features | ✅ Campaign Type, Bidding Strategy, Device, Network | ✅ Same | ✅ Same |
| GMC Features | ✅ Price_Tier, Discount_Pct, Availability_Flag, Price_Positioning | ✅ Same | ✅ Same |
| Interaction Terms | ✅ CTR_CPC, ConvRate_AOV, Margin_ROAS, Quality_ConvRate | ✅ Same | ✅ Same |
| Seasonality Features | ❌ No Date column | ❌ No Date column | ❌ No Date column |
| Product Lifecycle | ✅ New/Growing/Mature | ✅ Same | ✅ Same |
| Market Competition | ✅ Competition_Intensity, Market_Share_Pct | ✅ Same | ✅ Same |

---

## STATISTICAL SIGNIFICANCE ANALYSIS

| **Client** | **Brand Models with p < 0.05** | **Brand Models with p < 0.01** | **Brand Models with p < 0.001** |
|-----------|-------------------------------|-------------------------------|--------------------------------|
| Daniel House Club | 0 brands | 0 brands | 0 brands |
| Simply Seattle | 5 brands | 3 brands | 2 brands |
| GroveMade | 4 brands | 2 brands | 2 brands |

---

## CROSS-VALIDATION PERFORMANCE

| **Client** | **Brands with CV** | **Avg Train R²** | **Avg CV R²** | **Avg Difference** | **Overfitting Rate** |
|-----------|-------------------|------------------|---------------|-------------------|---------------------|
| Daniel House Club | 2 brands | 0.35 | -2.29 | 2.64 | 100% (2/2) |
| Simply Seattle | 16 brands | 0.45 | 0.15 | 0.30 | 75% (12/16) |
| GroveMade | 15 brands | 0.28 | 0.20 | 0.08 | 67% (10/15) |

---

## METHOD WEIGHT DISTRIBUTION (HYBRID)

| **Client** | **Math Weight Range** | **ML Weight Range** | **Avg Math Weight** | **Avg ML Weight** |
|-----------|----------------------|---------------------|-------------------|-------------------|
| Daniel House Club | 70.9% - 100.0% | 0.0% - 29.1% | 99.6% | 0.4% |
| Simply Seattle | 56.2% - 76.9% | 23.1% - 43.8% | 73.3% | 26.7% |
| GroveMade | 66.1% - 73.3% | 26.7% - 33.9% | 73.0% | 27.0% |

**Interpretation:**
- **Daniel House Club:** Hybrid is essentially Mathematical (99.6% weight)
- **Simply Seattle:** Balanced hybrid (73% Math, 27% ML)
- **GroveMade:** Balanced hybrid (73% Math, 27% ML) but Mathematical still wins overall

---

## DATA QUALITY SCORES

| **Client** | **Score** | **Rating** | **Correlation** | **ML Coverage** | **Observations** |
|-----------|-----------|-----------|----------------|----------------|------------------|
| **Daniel House Club** | **3/10** | 🔴 **POOR** | **0.216**<br>(WEAK) | **1.9%**<br>(4 brands) | **510** |
| **Simply Seattle** | **8/10** | ✅ **GOOD** | **0.977**<br>(STRONG) | **68.1%**<br>(62 brands) | **1,392** |
| **GroveMade** | **6/10** | 🟡 **MODERATE** | **0.773**<br>(MODERATE) | **92.9%**<br>(79 brands) | **4,011** |

### Data Sparsity Interpretation

- **<8 Observations:** Insufficient for brand-specific ML models (uses global fallback)
- **<3 Observations:** Critical sparsity - cannot build reliable models
- **1 Observation:** Single data point - no statistical modeling possible
- **8+ Observations:** Minimum threshold for brand-specific models
- **20+ Observations:** Optimal for reliable statistical modeling

### Quality Score Breakdown

**Daniel House Club (3/10):**
- 🔴 **Critical Issues:** Very weak correlation (0.216), sparse data (30.0% brands have <8 obs, mean 2.39 obs/brand), poor COS Drivers model (28.9% R²)
- ⚠️ **Impact:** Most brands rely on global fallback model, limited ML insights, only 10.3% of brands have sufficient data (8+ obs)

**Simply Seattle (8/10):**
- ✅ **Strengths:** Excellent correlation (0.977), good data coverage (41.8% brands have 8+ obs, mean 15.30 obs/brand), solid COS Drivers model (57.6% R²)
- ✅ **Impact:** Strong foundation for ML models, reliable predictions, 20.9% of brands have optimal data (20+ obs)

**GroveMade (6/10):**
- 🟡 **Mixed:** Moderate correlation (0.773), excellent ML coverage (92.9%) but lower model quality (44.2% COS Drivers R²)
- ⚠️ **Impact:** Good data quantity (63.5% brands have 8+ obs, mean 47.19 obs/brand, 51.8% have 20+ obs) but model accuracy needs improvement

---

**End of Detailed Analytical Comparison**
