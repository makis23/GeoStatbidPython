# CLIENT COMPARISON TABLE

## Main Features Comparison: Daniel House Club vs GroveMade vs Simply Seattle

| Feature | Daniel House Club | GroveMade | Simply Seattle |
|---------|-------------------|-----------|----------------|
| **BASIC METRICS** | | | |
| Total Brands/Products | 213 | 85 | 91 |
| Brands with Revenue Data | 86 (40.4%) | 79 (92.9%) | 62 (68.1%) |
| Total Revenue | $390,491.65 | $7,265,442.88 | $953,485.77 |
| Average Margin | 23.56% | 37.46% | 48.21% |
| Average Ideal COS | 8.86% | 22.56% | 33.51% |
| | | | |
| **DATA QUALITY** | | | |
| Historical Data Range | 3.7 years (1,338 days)<br>2022-05-23 to 2026-01-19 | 5.5 years (2,004 days)<br>2020-07-26 to 2026-01-19 | 5.5 years (2,004 days)<br>2020-07-26 to 2026-01-19 |
| Total Observations | 510 | 4,011 | 1,392 |
| Observations per Brand (Mean) | 5.93 | 50.77 | 22.45 |
| Observations per Brand (Median) | 3.0 | 25.0 | 10.5 |
| | | | |
| **REVENUE CONCENTRATION** | | | |
| Top 10% Revenue Share | 82.8% | 82.9% | 88.9% |
| Concentration Level | High | High | Very High |
| Weighted Regression Applied | ✅ Yes | ✅ Yes | ✅ Yes |
| | | | |
| **BRAND-SPECIFIC MODELS** | | | |
| Brands with ≥8 Observations | 22 (25.6%) | 54 (68.4%) | 38 (61.3%) |
| Brand-Specific Models Created | 4 | 22 | 22 |
| Brands Using Global Fallback | 209 (98.1%) | 63 (74.1%) | 69 (75.8%) |
| | | | |
| **TOP BRAND MODELS (R²)** | | | |
| Best Model R² | Jaipur Living: 0.5129 (51.3%) | Grovemade Desk Shelf (Walnut): 0.5338 (53.4%) | Mitchell & Ness: 0.8249 (82.5%) |
| 2nd Best R² | Modway: 0.3807 (38.1%) | Grovemade Matte Desk Pad (Dark Green): 0.6067 (60.7%) | New Era: 0.8574 (85.7%) |
| 3rd Best R² | Rove Concepts: 0.3916 (39.2%) | Grovemade Display Rail (Walnut): 0.6442 (64.4%) | 47 Brand: 0.7541 (75.4%) |
| | | | |
| **ML-OPTIMIZED COS STATUS** | | | |
| ML-Optimized COS Calculated | 0 brands (0.0%) | 0 brands (0.0%) | 0 brands (0.0%) |
| Issue | Brand name matching | Brand name matching | Brand name matching |
| | | | |
| **COS METHOD DISTRIBUTION** | | | |
| Mathematical Method | 213 brands (100.0%) | 85 brands (100.0%) | 59 brands (64.8%) |
| Hybrid Method | 0 brands (0.0%) | 0 brands (0.0%) | 32 brands (35.2%) |
| ML-Optimized Method | 0 brands (0.0%) | 0 brands (0.0%) | 0 brands (0.0%) |
| | | | |
| **METHOD ACCURACY** | | | |
| Mathematical MAE | 15.56% | 12.03% | 15.54% |
| Mathematical RMSE | 24.15% | 16.35% | 19.51% |
| Best Overall Method | Mathematical | Mathematical | Hybrid |
| | | | |
| **COS DRIVERS MODEL** | | | |
| COS Drivers R² | 0.2888 (28.9%) | 0.4424 (44.2%) | 0.5762 (57.6%) |
| Selected Method | All Features (Baseline) | Forward Selection | All Features (Baseline) |
| Features Selected | 10 | 9 | 10 |
| | | | |
| **DATA SPARSITY ISSUES** | | | |
| Brands with <8 Observations | 64 (74.4%) | 25 (31.6%) | 24 (38.7%) |
| Brands with <3 Observations | 29 (33.7%) | 14 (17.7%) | 11 (17.7%) |
| Brands with 1 Observation | 18 (20.9%) | 7 (8.9%) | 8 (12.9%) |
| | | | |
| **KEY INSIGHTS** | | | |
| Primary Issue | Very low data coverage (40.4%)<br>Only 4 brand models | Good data coverage (92.9%)<br>22 brand models but 0% ML usage | Moderate data coverage (68.1%)<br>22 brand models but 0% ML usage |
| Strengths | - Good margin range<br>- Long data history | - Excellent data coverage<br>- Strong brand models<br>- High revenue | - Strongest brand models (R² up to 85.7%)<br>- Best COS drivers model |
| Weaknesses | - Very sparse data<br>- Few brand models<br>- Low revenue | - Brand name matching issue<br>- No ML-Optimized COS | - Brand name matching issue<br>- No ML-Optimized COS |
| | | | |
| **RECOMMENDATIONS** | | | |
| Priority Actions | 1. Collect more historical data<br>2. Aggregate low-activity brands<br>3. Use hierarchical models | 1. Fix brand name matching<br>2. Enable ML-Optimized COS<br>3. Monitor high-revenue brands | 1. Fix brand name matching<br>2. Enable ML-Optimized COS<br>3. Leverage strong models (R² >80%) |

---

## Summary Statistics

| Metric | Daniel House Club | GroveMade | Simply Seattle | Best |
|--------|-------------------|-----------|----------------|------|
| **Data Coverage** | 40.4% | 92.9% | 68.1% | GroveMade |
| **Brand Models Created** | 4 | 22 | 22 | GroveMade/Simply Seattle |
| **Best Model R²** | 51.3% | 53.4% | 82.5% | Simply Seattle |
| **COS Drivers R²** | 28.9% | 44.2% | 57.6% | Simply Seattle |
| **Method Accuracy (MAE)** | 15.56% | 12.03% | 15.54% | GroveMade |
| **Total Revenue** | $390K | $7.3M | $953K | GroveMade |
| **Average Margin** | 23.6% | 37.5% | 48.2% | Simply Seattle |

---

## Critical Issues Across All Clients

🔴 **ALL THREE CLIENTS SHARE THE SAME ISSUE:**
- **0 brands (0.0%) are getting ML-Optimized COS** despite having brand-specific models
- **Root Cause**: Brand name matching between model dictionary keys and comparison DataFrame
- **Impact**: Missing out on data-driven COS optimization for brands with strong models (R² >50%)
- **Fix Applied**: Enhanced brand name matching with 3-stage process (exact → case-insensitive → normalized → fuzzy)

---

*Generated: 2026-01-21*
*Data Source: Statistical Methods Reports*
