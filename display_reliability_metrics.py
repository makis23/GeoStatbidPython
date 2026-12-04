import json
from pathlib import Path

# Load reliability metrics
metrics_file = Path(__file__).parent / "RELIABILITY_METRICS_TRACKING.json"
with open(metrics_file, 'r') as f:
    data = json.load(f)

print("="*120)
print("UPDATED RELIABILITY METRICS TABLE - ALL CLIENTS")
print("="*120)
print()
print(f"{'Client':<25} {'Score':<8} {'Rating':<12} {'Correlation':<15} {'ML Coverage':<15} {'Best Method':<15} {'MAE':<10} {'ML Conf':<10} {'Overfit':<10}")
print("-"*120)

for client_name, metrics in data['clients'].items():
    print(f"{client_name:<25} {metrics['data_quality_score']}/10{'':<3} {metrics['rating']:<12} "
          f"{metrics['correlation']:.3f} ({metrics['correlation_strength']:<8}) "
          f"{metrics['ml_coverage_pct']:.1f}%{'':<6} {metrics['best_method']:<15} "
          f"{metrics['best_method_mae']:.2f}%{'':<5} {metrics['avg_ml_confidence']:.1f}%{'':<5} "
          f"{metrics['overfitting_rate_pct']:.0f}%")

print()
print("="*120)
print("DETAILED METRICS")
print("="*120)
print()

for client_name, metrics in data['clients'].items():
    print(f"\n{client_name} ({metrics['rating']} - {metrics['data_quality_score']}/10):")
    print(f"  • Correlation: {metrics['correlation']:.3f} ({metrics['correlation_strength']})")
    print(f"  • ML Coverage: {metrics['ml_coverage_pct']:.1f}% ({metrics['ml_coverage_count']})")
    print(f"  • Total Observations: {metrics['total_observations']:,}")
    print(f"  • Mean Obs/Brand: {metrics['mean_obs_per_brand']:.2f}")
    print(f"  • Brands with ≥8 Obs: {metrics['brands_with_8plus_obs']} ({metrics['brands_with_8plus_pct']:.1f}%)")
    print(f"  • COS Drivers R²: {metrics['cos_drivers_r2']:.1f}%")
    print(f"  • Best Method: {metrics['best_method']} (MAE: {metrics['best_method_mae']:.2f}%)")
    print(f"  • Avg ML Confidence: {metrics['avg_ml_confidence']:.1f}%")
    print(f"  • Overfitting Rate: {metrics['overfitting_rate_pct']:.0f}% ({metrics.get('overfitting_count', 'N/A')})")
