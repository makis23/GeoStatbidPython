"""
Print Reliability Metrics Table with Improvements and Recommendations
=====================================================================
"""

import json
from pathlib import Path
from datetime import datetime

# Load reliability metrics
METRICS_FILE = Path(__file__).parent / "RELIABILITY_METRICS_TRACKING.json"

def calculate_improvement(current, previous):
    """Calculate improvement percentage"""
    if previous is None or previous == 0:
        return None
    if current is None:
        return None
    improvement = ((current - previous) / previous) * 100
    return improvement

def format_improvement(improvement):
    """Format improvement as string"""
    if improvement is None:
        return "—"
    if improvement > 0:
        return f"↗️ +{improvement:.1f}%"
    elif improvement < 0:
        return f"↘️ {improvement:.1f}%"
    else:
        return "➖ 0.0%"

def get_rating_emoji(rating):
    """Get emoji for rating"""
    if rating == "EXCELLENT":
        return "🟢"
    elif rating == "GOOD":
        return "🟡"
    elif rating == "MODERATE":
        return "🟠"
    elif rating == "POOR":
        return "🔴"
    else:
        return "⚪"

# Load metrics
with open(METRICS_FILE, 'r') as f:
    metrics_data = json.load(f)

clients = metrics_data.get("clients", {})

# Print header
print("=" * 120)
print("RELIABILITY METRICS TABLE - ALL CLIENTS")
print("=" * 120)
print(f"Last Updated: {metrics_data.get('last_updated', 'Unknown')}")
print("=" * 120)
print()

# Table header
print(f"{'Client':<20} {'Rating':<12} {'Data Quality':<12} {'Correlation':<15} {'ML Coverage':<15} {'Best Method':<15} {'MAE':<10} {'ML Conf':<10} {'Overfit':<10} {'Improvements':<20}")
print("-" * 120)

# Print each client
for client_name, client_data in clients.items():
    rating = client_data.get("rating", "UNKNOWN")
    rating_emoji = get_rating_emoji(rating)
    data_quality = client_data.get("data_quality_score", 0)
    correlation = client_data.get("correlation", 0)
    correlation_strength = client_data.get("correlation_strength", "UNKNOWN")
    ml_coverage = client_data.get("ml_coverage_pct", 0)
    best_method = client_data.get("best_method", "Unknown")
    mae = client_data.get("best_method_mae", 0)
    ml_conf = client_data.get("avg_ml_confidence", 0)
    overfit_rate = client_data.get("overfitting_rate_pct", 0)
    
    # Get history for improvements
    history = client_data.get("history", [])
    if len(history) >= 2:
        prev = history[-2]
        curr = history[-1]
        
        data_quality_imp = calculate_improvement(curr.get("data_quality_score"), prev.get("data_quality_score"))
        correlation_imp = calculate_improvement(curr.get("correlation"), prev.get("correlation"))
        ml_coverage_imp = calculate_improvement(curr.get("ml_coverage_pct"), prev.get("ml_coverage_pct"))
        cos_drivers_imp = calculate_improvement(curr.get("cos_drivers_r2"), prev.get("cos_drivers_r2"))
        mae_imp = calculate_improvement(prev.get("best_method_mae"), curr.get("best_method_mae"))  # Lower is better
        overfit_imp = calculate_improvement(prev.get("overfitting_rate_pct"), curr.get("overfitting_rate_pct"))  # Lower is better
        
        improvements = []
        if data_quality_imp is not None and data_quality_imp != 0:
            improvements.append(f"DQ:{format_improvement(data_quality_imp)}")
        if correlation_imp is not None and abs(correlation_imp) > 1:
            improvements.append(f"Corr:{format_improvement(correlation_imp)}")
        if ml_coverage_imp is not None and abs(ml_coverage_imp) > 1:
            improvements.append(f"ML:{format_improvement(ml_coverage_imp)}")
        if cos_drivers_imp is not None and abs(cos_drivers_imp) > 1:
            improvements.append(f"R²:{format_improvement(cos_drivers_imp)}")
        if mae_imp is not None and abs(mae_imp) > 1:
            improvements.append(f"MAE:{format_improvement(mae_imp)}")
        if overfit_imp is not None and abs(overfit_imp) > 1:
            improvements.append(f"Overfit:{format_improvement(overfit_imp)}")
        
        improvements_str = ", ".join(improvements) if improvements else "—"
    else:
        improvements_str = "— (no history)"
    
    # Format values
    correlation_str = f"{correlation:.3f} ({correlation_strength[:4]})"
    ml_coverage_str = f"{ml_coverage:.1f}%"
    mae_str = f"{mae:.2f}%"
    ml_conf_str = f"{ml_conf:.1f}%"
    overfit_str = f"{overfit_rate:.0f}%"
    
    print(f"{client_name:<20} {rating_emoji} {rating:<10} {data_quality:<12.1f} {correlation_str:<15} {ml_coverage_str:<15} {best_method:<15} {mae_str:<10} {ml_conf_str:<10} {overfit_str:<10} {improvements_str:<20}")

print("-" * 120)
print()

# Print recommendations
print("=" * 120)
print("RECOMMENDATIONS FOR EACH CLIENT")
print("=" * 120)
print()

recommendations = {
    "GroveMade": {
        "primary": "Use Mathematical method (best method - 86.6% more accurate than ML-Optimized)",
        "findings": [
            "Mathematical is 86.6% more accurate (12.03% MAE vs 22.46% ML-Optimized)",
            "GroveMade Paradox: High ML coverage (92.9%) but ML performs WORSE",
            "Average ML confidence: 41.1% (low) - models are fitting noise",
            "COS Drivers R² = 44.3% (low) - indicates missing features or data quality issues",
            "Method Distribution: Mathematical: 64 brands (75.3%), Hybrid: 13 brands (15.3%), ML-Optimized: 8 brands (9.4%)"
        ],
        "actions": [
            "Aggressively prefer Mathematical for all brands",
            "Use Hybrid only when ML is 40%+ better (rare)",
            "Collect more data to improve COS Drivers R² (target: 70%+)",
            "Investigate why ML models are less accurate despite high coverage"
        ]
    },
    "Simply Seattle": {
        "primary": "Use Hybrid method (best method - 31.9% more accurate than Mathematical)",
        "findings": [
            "Hybrid is 31.9% more accurate (10.58% MAE vs 15.54% Mathematical)",
            "Hybrid is 31.0% more accurate than ML-Optimized (10.58% vs 15.34% MAE)",
            "Excellent correlation (0.977, r²=0.954) - strong spend-revenue relationship",
            "Average ML confidence: 64.5% (medium) - strong data quality enables reliable ML models",
            "COS Drivers R² = 57.6% (moderate, better than GroveMade)",
            "Method Distribution: Hybrid: 55 brands (60.4%), Mathematical: 20 brands (22.0%), ML-Optimized: 16 brands (17.6%)"
        ],
        "actions": [
            "Aggressively prefer Hybrid for all brands (even with lower ML confidence R²≥30%)",
            "Leverage strong correlation (0.977) to use Hybrid more often",
            "Continue collecting data to improve COS Drivers R² (target: 70%+)",
            "Monitor overfitting (75% rate) - use Hybrid for stability"
        ]
    },
    "LacrosseMonkey": {
        "primary": "Use ML-Optimized method (best method - 74.7% more accurate than Mathematical)",
        "findings": [
            "ML-Optimized is 74.7% more accurate (7.93% MAE vs 31.39% Mathematical)",
            "ML-Optimized is 145.5% more accurate than Hybrid (7.93% vs 19.48% MAE)",
            "Strong correlation (0.880, r²=0.774) - excellent data quality",
            "Average ML confidence: 53.8% (medium) - but ML still significantly outperforms",
            "COS Drivers R² = 63.4% (moderate, better than GroveMade)",
            "LacrosseMonkey Excellence: ML-Optimized significantly outperforms despite limited temporal coverage (1.5 years)",
            "Method Distribution: ML-Optimized: 29 brands (40.3%), Hybrid: 42 brands (58.3%), Mathematical: 1 brands (1.4%)"
        ],
        "actions": [
            "Aggressively prefer ML-Optimized (even with lower ML confidence R²≥30%)",
            "Use Hybrid only for severe overfitting cases (CV R² < 0)",
            "Use Mathematical only for extreme overfitting (CV R² < -1.0) or when ML is not better",
            "Collect more data to increase ML coverage (currently 48.6%, target: 70%+)",
            "Collect more temporal data (currently 1.5 years, target: 2+ years for full seasonality)"
        ]
    },
    "BaseballMonkey": {
        "primary": "Use ML-Optimized method (best method - 60.2% more accurate than Mathematical)",
        "findings": [
            "ML-Optimized is 60.2% more accurate (11.01% MAE vs 27.64% Mathematical)",
            "Good correlation (0.860) - strong spend-revenue relationship",
            "Average ML confidence: 46.3% (moderate) - but ML still significantly outperforms",
            "Overfitting rate: 60% - many brands show severe overfitting",
            "Method Distribution: ML-Optimized: preferred when available and better"
        ],
        "actions": [
            "Aggressively prefer ML-Optimized when available and better (even with moderate confidence R²≥40%)",
            "Use Hybrid for severe overfitting cases (CV R² < 0)",
            "Use Mathematical only for extreme overfitting (CV R² < -1.0) or when ML is not better",
            "Collect more data to increase ML coverage (currently 61.7%, target: 70%+)",
            "Monitor overfitting closely - use Hybrid for stability when needed"
        ]
    },
    "Daniel House Club": {
        "primary": "Use Hybrid method (best method - slight edge over Mathematical)",
        "findings": [
            "Hybrid is slightly more accurate (15.53% MAE vs 15.56% Mathematical)",
            "Weak correlation (0.216) - poor spend-revenue relationship",
            "Very low ML coverage (1.9%) - most brands lack sufficient data",
            "Average ML confidence: 30.5% (low) - ML models are unreliable",
            "Overfitting rate: 100% - all ML models show overfitting",
            "COS Drivers R² = 28.9% (low) - indicates missing features or data quality issues"
        ],
        "actions": [
            "Prefer Hybrid as primary method (slight edge over Mathematical)",
            "Avoid ML-Optimized (poor performance - 20.83% MAE)",
            "Collect significantly more data per brand (target: ≥20 observations)",
            "Investigate weak correlation - may indicate data quality issues",
            "Improve COS Drivers R² (currently 28.9%, target: 50%+)"
        ]
    }
}

for client_name, rec in recommendations.items():
    if client_name in clients:
        print(f"{'='*120}")
        print(f"CLIENT: {client_name}")
        print(f"{'='*120}")
        print()
        print(f"PRIMARY RECOMMENDATION: {rec['primary']}")
        print()
        print("KEY FINDINGS:")
        for finding in rec['findings']:
            print(f"  • {finding}")
        print()
        print("ACTIONABLE STEPS:")
        for i, action in enumerate(rec['actions'], 1):
            print(f"  {i}. {action}")
        print()
        print()

print("=" * 120)
print("SUMMARY")
print("=" * 120)
print()
print("CLIENT PRIORITY RANKING (by accuracy advantage):")
print("  1. LacrosseMonkey: ML-Optimized 74.7% more accurate (BEST MAE: 7.93%)")
print("  2. BaseballMonkey: ML-Optimized 60.2% more accurate (MAE: 11.01%)")
print("  3. Simply Seattle: Hybrid 31.9% more accurate (MAE: 10.58%)")
print("  4. GroveMade: Mathematical 86.6% more accurate (MAE: 12.03%)")
print("  5. Daniel House Club: Hybrid slight edge (MAE: 15.53%)")
print()
print("COMMON RECOMMENDATIONS:")
print("  • Collect more data per brand (target: ≥20 observations)")
print("  • Improve COS Drivers R² (target: 70%+)")
print("  • Monitor overfitting rates and use Hybrid for stability")
print("  • Collect more temporal data (target: 2+ years for full seasonality)")
print("=" * 120)
