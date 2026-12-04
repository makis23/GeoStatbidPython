# Recent Changes Summary Report
## January 2026 - All Scripts Updates

**Report Date:** January 4, 2026

---

## Machine Learning Model Improvements

The machine learning models now automatically adjust their parameters based on dataset size to prevent overfitting on small datasets. Very small datasets (under 1,000 products) use extremely aggressive regularization with fewer trees and shallower depth, while larger datasets use standard settings. Feature selection also adapts automatically, selecting fewer features for smaller datasets to reduce noise. Cross-validation folds are now adaptive as well, using 3-fold for very small datasets, 4-fold for small datasets, and 5-fold for larger ones. All outliers are now preserved as they represent real business signals like high-revenue products. Linear Regression has been removed from all model comparisons and reports as it was not performing well and was taking up space.

---

## ROI Analysis Improvements

The investment cost calculation has been changed from a fixed 30% rate to a variable tiered system that ranges from 25% to 35% based on the savings amount and product characteristics. Smaller savings use lower rates (25-28%) while larger savings use higher rates (32-35%), with additional adjustments based on product value and cost efficiency. Payback period calculations now use product-specific active days instead of a fixed data period, meaning each product's payback period is calculated based on its actual date range from first to last activity. This fixed the issue where all products had identical payback periods of 164.4 days. ROI values are now varied and realistic instead of showing identical values like 233.33% for many products.

---

## Reporting and Visualization Improvements

All plots have been cleaned up by removing Linear Regression references and improving legend positioning to prevent overlapping text. Cross-validation R² scores are now displayed alongside regular R² scores in model comparison plots. Fit level and generalization level information has been integrated into existing legends rather than creating separate overlapping text boxes. All references to Linear Regression have been removed from reports to provide more space for important information.

---

## Anomaly Detection and Analysis

The Folder 4 analysis scanner now detects when many products have identical payback periods or identical ROI values, which indicates calculation issues. It also flags cases where investment costs are exactly 30% of savings, indicating the old fixed rate is still being used. A new analysis function explains why some clients have zero worth-investing opportunities by examining the number of underspenders, their average ROI, payback period distribution, and investment size requirements. Data handling has been improved to prevent errors when converting columns to numeric types.

---

## Client-Specific Analysis Scripts

Simply Seattle incrementality analysis scripts handle Seattle-specific data requirements including test design, Google Ads-only analysis, and one-time execution workflows. Grovemade analysis scripts handle Grovemade's unique situation where only Google Ads data is available (no GA4) and use campaign-based split analysis since product categories are not available. These scripts include unified analysis, branded shopping test design, complete incrementality analysis, and specialized mobile campaign data fetching.

---

## Prediction and Documentation

The prediction tool automatically inherits all improvements from the main analysis system without requiring any code changes. Documentation has been updated to reflect all adaptive improvements, explain outlier preservation rationale, and provide guidance on the new variable investment cost system and product-specific payback periods.

---

**Last Updated:** January 4, 2026
