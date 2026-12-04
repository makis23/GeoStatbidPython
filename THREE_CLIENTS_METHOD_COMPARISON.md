# THREE CLIENTS - COS METHOD COMPARISON TABLE

## Generated: 2026-01-21

---

## COMPREHENSIVE COMPARISON TABLE

| **Feature** | **Daniel House Club** | **Simply Seattle** | **GroveMade** |
|-------------|----------------------|-------------------|---------------|
| **DATA CHARACTERISTICS** | | | |
| Data Range | 3.7 years (1,338 days) | 5.5 years (2,004 days) | 5.5 years (2,004 days) |
| Total Brands | 213 | 91 | 85 |
| Total Revenue | $390,491.65 | $953,485.77 | $7,265,442.88 |
| Revenue Concentration | 82.8% (HIGH) | 88.9% (HIGH) | 82.9% (HIGH) |
| | | | |
| **ML MODEL COVERAGE** | | | |
| Brands with ML-Optimized COS | 4 (1.9%) | 62 (68.1%) | 79 (92.9%) |
| Brand-Specific Models | 4 brands | 22 brands | 22 brands |
| Global Fallback Usage | 209 brands (98.1%) | 69 brands (75.8%) | 63 brands (74.1%) |
| | | | |
| **COS DRIVERS MODEL** | | | |
| COS Drivers R² | 0.2888 (28.9%) | 0.5762 (57.6%) | 0.4424 (44.2%) |
| Model Quality | 🔴 CRITICAL (Very Low) | ⚠️ MODERATE | ⚠️ MODERATE |
| Selected Method | All Features (Baseline) | All Features (Baseline) | Forward Selection |
| Features Used | 10 features | 10 features | 9 features |
| | | | |
| **BEST METHOD SELECTION** | | | |
| 🏆 Best Overall Method | **Hybrid** | **Hybrid** | **Mathematical** |
| Selection Criteria | Lowest MAE | Lowest MAE | Lowest MAE |
| | | | |
| **METHOD DISTRIBUTION** | | | |
| Hybrid | 134 brands (62.9%) | 55 brands (60.4%) | 13 brands (15.3%) |
| Mathematical | 78 brands (36.6%) | 20 brands (22.0%) | 64 brands (75.3%) |
| ML-Optimized | 1 brand (0.5%) | 16 brands (17.6%) | 8 brands (9.4%) |
| | | | |
| **ACCURACY METRICS - MATHEMATICAL** | | | |
| MAE (Mean Absolute Error) | 15.56% | 15.54% | 12.03% |
| RMSE (Root Mean Squared) | 24.15% | 19.51% | 16.35% |
| MAPE (Mean Absolute % Error) | 150.88% | 120.61% | 43.77% |
| Correlation with Actual COS | -0.1048 | 0.0093 | -0.1367 |
| Variance (Consistency) | 40.86 | 186.67 | 15.83 |
| Sample Size | 80 brands | 59 brands | 72 brands |
| Confidence | 100% | 100% | 100% |
| | | | |
| **ACCURACY METRICS - ML-OPTIMIZED** | | | |
| MAE (Mean Absolute Error) | 20.83% | 15.34% | 22.46% |
| RMSE (Root Mean Squared) | 29.64% | 19.58% | 26.97% |
| MAPE (Mean Absolute % Error) | 74.87% | 64.39% | 66.84% |
| Correlation with Actual COS | 0.0000 | 0.0000 | 0.0000 |
| Variance (Consistency) | 49.13 | 19.76 | 31.04 |
| Sample Size | 4 brands | 59 brands | 72 brands |
| Average Confidence | 30.5% | 64.5% | 41.1% |
| High Confidence (R² ≥ 70%) | 0 brands | 1 brand | 0 brands |
| | | | |
| **ACCURACY METRICS - HYBRID** | | | |
| MAE (Mean Absolute Error) | 15.53% | 10.58% | 13.69% |
| RMSE (Root Mean Squared) | 24.06% | 14.11% | 18.43% |
| MAPE (Mean Absolute % Error) | 150.54% | 72.25% | 41.99% |
| Correlation with Actual COS | 0.0000 | 0.0000 | 0.0000 |
| Variance (Consistency) | 40.20 | 63.55 | 12.46 |
| Sample Size | 80 brands | 59 brands | 72 brands |
| Average Math Weight | 99.6% | 73.3% | 73.0% |
| Average ML Weight | 0.4% | 26.7% | 27.0% |
| Average Confidence | 99.7% | 90.6% | 84.1% |
| | | | |
| **METHOD COMPARISON** | | | |
| ML vs Math (MAE Difference) | +5.26% (+33.8%) | -0.21% (-1.3%) | +10.43% (+86.7%) |
| Hybrid vs Math (MAE Difference) | -0.03% (-0.2%) | -4.96% (-31.9%) | +1.66% (+13.8%) |
| Hybrid vs ML (MAE Difference) | -5.30% (-25.4%) | -4.75% (-31.0%) | -8.77% (-39.0%) |
| | | | |
| **KEY INSIGHTS** | | | |
| **Daniel House Club:** | | | |
| • Very low ML coverage (1.9%) - most brands use Mathematical/Hybrid | | | |
| • Hybrid method wins by tiny margin (0.03% better than Mathematical) | | | |
| • Hybrid gives 99.6% weight to Mathematical (ML models unreliable) | | | |
| • COS Drivers model has very low R² (28.9%) - poor feature prediction | | | |
| • Recommendation: Collect more data to enable ML models | | | |
| | | | |
| **Simply Seattle:** | | | |
| • Good ML coverage (68.1%) - most brands have ML models | | | |
| • Hybrid method significantly outperforms (31.9% better than Mathematical) | | | |
| • Hybrid gives balanced weights (73% Math, 27% ML) | | | |
| • COS Drivers model has moderate R² (57.6%) - reasonable feature prediction | | | |
| • Strong correlation (r=0.977) between spend and revenue | | | |
| • Recommendation: Hybrid method is optimal for this client | | | |
| | | | |
| **GroveMade:** | | | |
| • Excellent ML coverage (92.9%) - almost all brands have ML models | | | |
| • Mathematical method wins (13.8% better than Hybrid) | | | |
| • ML models have low confidence (avg 41.1%, none ≥70%) | | | |
| • Hybrid gives 73% weight to Mathematical (ML models unreliable) | | | |
| • COS Drivers model has moderate R² (44.2%) - reasonable feature prediction | | | |
| • Recommendation: Use Mathematical until ML models improve | | | |
| | | | |
| **OVERALL PATTERNS** | | | |
| 1. **Revenue Concentration:** All three clients have HIGH concentration (82-89%) | | | |
|    → Weighted regression automatically applied for all | | | |
| | | | |
| 2. **ML Model Quality:** | | | |
|    • Daniel House Club: Very poor (only 4 brands, avg confidence 30.5%) | | | |
|    • Simply Seattle: Good (62 brands, avg confidence 64.5%) | | | |
|    • GroveMade: Moderate (79 brands, avg confidence 41.1%) | | | |
| | | | |
| 3. **Best Method Selection:** | | | |
|    • Daniel House Club: Hybrid (but essentially Mathematical due to low ML weight) | | | |
|    • Simply Seattle: Hybrid (balanced, best performance) | | | |
|    • GroveMade: Mathematical (ML models unreliable despite high coverage) | | | |
| | | | |
| 4. **COS Drivers Model Performance:** | | | |
|    • Daniel House Club: 🔴 CRITICAL (R² = 28.9%) | | | |
|    • Simply Seattle: ⚠️ MODERATE (R² = 57.6%) | | | |
|    • GroveMade: ⚠️ MODERATE (R² = 44.2%) | | | |
| | | | |
| 5. **Data Quality:** | | | |
|    • Simply Seattle: Best data quality (5.5 years, strong correlation) | | | |
|    • GroveMade: Good data quality (5.5 years, moderate correlation) | | | |
|    • Daniel House Club: Poor data quality (3.7 years, weak correlation) | | | |

---

## SUMMARY RECOMMENDATIONS

### For Daniel House Club:
- **Primary Method:** Hybrid (but effectively Mathematical)
- **Action:** Collect significantly more data to enable ML models
- **COS Drivers:** Improve feature engineering (R² too low)

### For Simply Seattle:
- **Primary Method:** Hybrid (optimal choice)
- **Action:** Continue current approach - working well
- **COS Drivers:** Continue improving features to reach 70%+ R²

### For GroveMade:
- **Primary Method:** Mathematical (ML models unreliable)
- **Action:** Improve ML model quality (collect more data per brand, better feature engineering)
- **COS Drivers:** Continue improving features to reach 50%+ R²

---

## METHOD SELECTION LOGIC SUMMARY

| **Client** | **Best Method** | **Why?** | **ML Confidence** | **Data Quality** |
|-----------|----------------|----------|------------------|------------------|
| Daniel House Club | Hybrid | Lowest MAE (15.53%) | Very Low (30.5%) | Poor |
| Simply Seattle | Hybrid | Lowest MAE (10.58%) | Moderate (64.5%) | Good |
| GroveMade | Mathematical | Lowest MAE (12.03%) | Low (41.1%) | Good |

---

**End of Comparison Report**
