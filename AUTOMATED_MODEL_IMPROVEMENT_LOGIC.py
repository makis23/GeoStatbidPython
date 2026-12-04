"""
AUTOMATED MODEL IMPROVEMENT LOGIC
==================================

This module provides automated decision-making logic for:
1. Overfitting detection and mitigation
2. Smart method selection (Mathematical, ML-Optimized, Hybrid)
3. Model type optimization
4. Reliability metrics tracking
5. Automated alerts and recommendations

All decisions are based on statistical findings and applied automatically.
"""

import pandas as pd
import numpy as np
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class MethodType(Enum):
    """COS calculation method types"""
    MATHEMATICAL = "Mathematical"
    ML_OPTIMIZED = "ML-Optimized"
    HYBRID = "Hybrid"


class OverfittingSeverity(Enum):
    """Overfitting severity levels"""
    NONE = "none"
    SLIGHT = "slight"
    MODERATE = "moderate"
    SEVERE = "severe"


class DataQualityLevel(Enum):
    """Data quality levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class BrandAnalysis:
    """Analysis results for a single brand"""
    brand_name: str
    observations: int
    ml_r2: float
    ml_error: float
    math_error: float
    hybrid_error: float
    train_r2: Optional[float] = None
    cv_r2: Optional[float] = None
    model_type: Optional[str] = None
    revenue: float = 0.0
    current_method: Optional[str] = None
    correlation: Optional[float] = None  # Spend-revenue correlation for client-specific logic
    client_name: Optional[str] = None  # Client name for client-specific recommendations


@dataclass
class ImprovementRecommendation:
    """Recommendation for a brand"""
    brand_name: str
    recommended_method: MethodType
    recommended_model_type: Optional[str]
    action: str
    reason: str
    priority: str
    expected_improvement: Optional[str] = None


class AutomatedModelImprover:
    """
    Automated model improvement logic that makes decisions based on findings.
    """
    
    def __init__(self):
        self.overfitting_threshold_slight = 0.1
        self.overfitting_threshold_moderate = 0.3
        self.overfitting_threshold_severe = 0.5
        self.high_confidence_r2 = 0.70
        self.medium_confidence_r2 = 0.50
        self.low_confidence_r2 = 0.30
        self.min_observations = 8
        self.optimal_observations = 20
        
    def detect_overfitting(self, train_r2: float, cv_r2: Optional[float]) -> Tuple[OverfittingSeverity, str]:
        """
        Detect overfitting severity based on train vs CV R².
        
        Returns:
            (severity, reason)
        """
        if cv_r2 is None:
            return OverfittingSeverity.NONE, "No CV data available"
        
        diff = train_r2 - cv_r2
        
        # Extreme overfitting (CV R² < -1000) - like Rove Concepts
        if cv_r2 < -1000:
            return OverfittingSeverity.SEVERE, f"EXTREME overfitting: CV R² extremely negative ({cv_r2:.2f}) - model completely unreliable"
        elif cv_r2 < 0:
            return OverfittingSeverity.SEVERE, f"Severe overfitting: CV R² negative ({cv_r2:.4f})"
        elif diff > self.overfitting_threshold_severe:
            return OverfittingSeverity.SEVERE, f"Severe overfitting: diff {diff:.4f} > {self.overfitting_threshold_severe}"
        elif diff > self.overfitting_threshold_moderate:
            return OverfittingSeverity.MODERATE, f"Moderate overfitting: diff {diff:.4f} > {self.overfitting_threshold_moderate}"
        elif diff > self.overfitting_threshold_slight:
            return OverfittingSeverity.SLIGHT, f"Slight overfitting: diff {diff:.4f} > {self.overfitting_threshold_slight}"
        else:
            return OverfittingSeverity.NONE, f"No overfitting detected (diff: {diff:.4f})"
    
    def select_best_method(self, brand: BrandAnalysis) -> Tuple[MethodType, str]:
        """
        Automatically select the best method based on:
        - ML confidence (R²)
        - Prediction accuracy (error)
        - Overfitting status
        - Data availability
        - Client-specific recommendations
        
        Returns:
            (recommended_method, reason)
        """
        # CLIENT-SPECIFIC RECOMMENDATIONS
        client_name = brand.client_name or ""
        
        # NOTE: Client-specific method selection removed per user request
        # Focus is on improving reliability metrics first, not forcing method selection
        # The general logic below will handle method selection based on standard criteria
        
        # Detect overfitting
        overfitting_severity, overfitting_reason = self.detect_overfitting(
            brand.train_r2 or brand.ml_r2, brand.cv_r2
        )
        
        # Extreme overfitting (CV R² < -1000) - use Mathematical (global fallback)
        if brand.cv_r2 is not None and brand.cv_r2 < -1000:
            return MethodType.MATHEMATICAL, f"EXTREME overfitting (CV R² {brand.cv_r2:.2f}) - brand-specific ML model completely unreliable, use Mathematical"
        
        # High confidence ML (R² ≥ 70%) - use ML-Optimized
        if brand.ml_r2 >= self.high_confidence_r2:
            if overfitting_severity == OverfittingSeverity.SEVERE:
                return MethodType.HYBRID, f"High ML confidence (R²={brand.ml_r2:.1%}) but severe overfitting - use Hybrid for stability"
            elif overfitting_severity == OverfittingSeverity.MODERATE:
                return MethodType.HYBRID, f"High ML confidence (R²={brand.ml_r2:.1%}) but moderate overfitting - use Hybrid for stability"
            else:
                return MethodType.ML_OPTIMIZED, f"High ML confidence (R²={brand.ml_r2:.1%}) - use ML-Optimized"
        
        # Medium confidence ML (R² 50-70%) - check accuracy
        elif brand.ml_r2 >= self.medium_confidence_r2:
            # If ML is significantly more accurate (20%+ better)
            if brand.ml_error < brand.math_error * 0.8:
                if overfitting_severity == OverfittingSeverity.SEVERE:
                    return MethodType.HYBRID, f"Medium ML confidence (R²={brand.ml_r2:.1%}), better accuracy, but severe overfitting - use Hybrid"
                else:
                    return MethodType.ML_OPTIMIZED, f"Medium ML confidence (R²={brand.ml_r2:.1%}) and better accuracy ({brand.ml_error:.2%} vs {brand.math_error:.2%})"
            else:
                return MethodType.HYBRID, f"Medium ML confidence (R²={brand.ml_r2:.1%}) but similar accuracy - use Hybrid for stability"
        
        # Low confidence ML (R² 30-50%) - check if still better
        elif brand.ml_r2 >= self.low_confidence_r2:
            # If ML is much more accurate (30%+ better)
            if brand.ml_error < brand.math_error * 0.7:
                if overfitting_severity == OverfittingSeverity.SEVERE:
                    # For severe overfitting with low confidence, prefer Mathematical
                    return MethodType.MATHEMATICAL, f"Low ML confidence (R²={brand.ml_r2:.1%}) + severe overfitting - use Mathematical (more reliable)"
                else:
                    return MethodType.HYBRID, f"Low ML confidence (R²={brand.ml_r2:.1%}) but better accuracy - use Hybrid for stability"
            # If ML is slightly better (10-30% better)
            elif brand.ml_error < brand.math_error * 0.9:
                # For GroveMade-like cases: High ML coverage but ML unreliable
                # Prefer Mathematical when ML only slightly better (more reliable)
                return MethodType.MATHEMATICAL, f"Low ML confidence (R²={brand.ml_r2:.1%}) and only slightly better accuracy - use Mathematical (more reliable)"
            else:
                return MethodType.MATHEMATICAL, f"Low ML confidence (R²={brand.ml_r2:.1%}) and similar/poor accuracy - use Mathematical"
        
        # Very low confidence (R² < 30%) - use Mathematical
        else:
            # For very low confidence, always use Mathematical
            if overfitting_severity == OverfittingSeverity.SEVERE:
                return MethodType.MATHEMATICAL, f"Very low ML confidence (R²={brand.ml_r2:.1%} < {self.low_confidence_r2:.0%}) + severe overfitting - use Mathematical"
            else:
                return MethodType.MATHEMATICAL, f"Very low ML confidence (R²={brand.ml_r2:.1%} < {self.low_confidence_r2:.0%}) - use Mathematical"
    
    def optimize_model_type(self, brand: BrandAnalysis, data_characteristics: Dict) -> Tuple[Optional[str], str]:
        """
        Optimize model type based on data characteristics.
        
        Args:
            brand: Brand analysis data
            data_characteristics: Dict with keys like 'has_saturation', 'power_law_b', 'correlation', etc.
        
        Returns:
            (recommended_model_type, reason)
        """
        # If severe overfitting, use simpler model
        overfitting_severity, _ = self.detect_overfitting(
            brand.train_r2 or brand.ml_r2, brand.cv_r2
        )
        
        # Extreme overfitting (CV R² < -1000) - use global fallback
        if brand.cv_r2 is not None and brand.cv_r2 < -1000:
            return "USE_GLOBAL_FALLBACK", "EXTREME overfitting (CV R² < -1000) - brand-specific model completely unreliable, use global fallback"
        
        if overfitting_severity == OverfittingSeverity.SEVERE:
            # For severe overfitting, prefer simplest model
            if brand.observations < 15:
                return "LINEAR", "Severe overfitting + small sample - use simplest Linear model"
            else:
                return "LINEAR", "Severe overfitting detected - use simpler Linear model"
        
        # Check for saturation
        if data_characteristics.get('has_saturation', False) and data_characteristics.get('saturation_p', 1.0) < 0.05:
            if brand.observations < 15:
                return "EXPONENTIAL_DECAY", "Saturation detected, small sample - use Exponential Decay"
            else:
                return "HILL_FUNCTION", "Saturation detected, large sample - use Hill Function"
        
        # Check for diminishing returns
        power_law_b = data_characteristics.get('power_law_b', 1.0)
        if power_law_b < 1.0:
            if brand.observations < 20:
                return "POWER_LAW", "Diminishing returns detected, small sample - use Power Law"
            else:
                return "LOGARITHMIC", "Diminishing returns detected, large sample - use Logarithmic"
        
        # Check for linear relationship
        correlation = data_characteristics.get('correlation', 0.0)
        if correlation > 0.9:
            return "LINEAR", "Strong linear relationship (r > 0.9) - use Linear"
        
        # Default: keep current or use AIC-based selection
        return None, "Use AIC-based model selection (current approach)"
    
    def assess_data_quality(self, brand: BrandAnalysis) -> Tuple[DataQualityLevel, str]:
        """
        Assess data quality level for a brand.
        
        Returns:
            (quality_level, reason)
        """
        # Critical: Only 1 observation
        if brand.observations == 1:
            return DataQualityLevel.CRITICAL, f"CRITICAL: Only 1 observation - cannot build any statistical model"
        # Critical: < minimum observations
        elif brand.observations < self.min_observations:
            return DataQualityLevel.CRITICAL, f"Insufficient data: {brand.observations} < {self.min_observations} observations (need {self.min_observations - brand.observations} more)"
        elif brand.observations < self.optimal_observations:
            return DataQualityLevel.HIGH, f"Limited data: {brand.observations} < {self.optimal_observations} observations (need {self.optimal_observations - brand.observations} more)"
        elif brand.ml_r2 < self.low_confidence_r2:
            return DataQualityLevel.MEDIUM, f"Sufficient data but low model quality: R²={brand.ml_r2:.1%} < {self.low_confidence_r2:.0%}"
        else:
            return DataQualityLevel.LOW, f"Good data quality: {brand.observations} observations, R²={brand.ml_r2:.1%}"
    
    def generate_recommendation(self, brand: BrandAnalysis, data_characteristics: Dict) -> ImprovementRecommendation:
        """
        Generate comprehensive improvement recommendation for a brand.
        
        Returns:
            ImprovementRecommendation object
        """
        # Select best method
        recommended_method, method_reason = self.select_best_method(brand)
        
        # Optimize model type
        recommended_model_type, model_reason = self.optimize_model_type(brand, data_characteristics)
        
        # Assess data quality
        data_quality, data_reason = self.assess_data_quality(brand)
        
        # Detect overfitting
        overfitting_severity, overfitting_reason = self.detect_overfitting(
            brand.train_r2 or brand.ml_r2, brand.cv_r2
        )
        
        # Determine action
        actions = []
        
        # Extreme overfitting actions
        if brand.cv_r2 is not None and brand.cv_r2 < -1000:
            actions.append("USE GLOBAL FALLBACK MODEL - brand-specific model completely unreliable")
        elif overfitting_severity == OverfittingSeverity.SEVERE:
            if brand.observations < 15:
                actions.append("Switch to LINEAR model (simplest) or use global fallback")
            else:
                actions.append("Apply strong regularization or switch to simpler model")
        elif overfitting_severity == OverfittingSeverity.MODERATE:
            actions.append("Apply light regularization")
        
        # Data quality actions
        if data_quality == DataQualityLevel.CRITICAL:
            if brand.observations == 1:
                actions.append(f"CRITICAL: Collect {self.min_observations - brand.observations} more observations (currently only 1)")
            else:
                actions.append(f"Collect more data (need {self.min_observations - brand.observations} more observations)")
        elif data_quality == DataQualityLevel.HIGH:
            actions.append(f"Continue collecting data (target: {self.optimal_observations} observations, need {self.optimal_observations - brand.observations} more)")
        
        if recommended_method != MethodType.ML_OPTIMIZED and brand.ml_r2 < self.medium_confidence_r2:
            actions.append("Improve ML model quality (add features, collect more data)")
        
        action = "; ".join(actions) if actions else "Continue current approach"
        
        # Determine priority
        if overfitting_severity == OverfittingSeverity.SEVERE or data_quality == DataQualityLevel.CRITICAL:
            priority = "HIGH"
        elif overfitting_severity == OverfittingSeverity.MODERATE or data_quality == DataQualityLevel.HIGH:
            priority = "MEDIUM"
        else:
            priority = "LOW"
        
        # Expected improvement
        expected_improvement = None
        if overfitting_severity == OverfittingSeverity.SEVERE:
            expected_improvement = "Reduce overfitting, improve generalization (CV R² should improve)"
        elif data_quality == DataQualityLevel.CRITICAL:
            expected_improvement = f"Increase observations to {self.min_observations}+ for brand-specific model"
        elif brand.ml_r2 < self.medium_confidence_r2:
            expected_improvement = f"Improve ML R² from {brand.ml_r2:.1%} to ≥{self.medium_confidence_r2:.0%}"
        
        return ImprovementRecommendation(
            brand_name=brand.brand_name,
            recommended_method=recommended_method,
            recommended_model_type=recommended_model_type,
            action=action,
            reason=f"{method_reason}. {overfitting_reason}. {data_reason}.",
            priority=priority,
            expected_improvement=expected_improvement
        )
    
    def analyze_all_brands(self, brands_data: List[BrandAnalysis], 
                          data_characteristics: Dict) -> List[ImprovementRecommendation]:
        """
        Analyze all brands and generate recommendations.
        
        Args:
            brands_data: List of BrandAnalysis objects
            data_characteristics: Global data characteristics
        
        Returns:
            List of ImprovementRecommendation objects
        """
        recommendations = []
        
        for brand in brands_data:
            # Get brand-specific characteristics if available
            brand_characteristics = data_characteristics.get(brand.brand_name, data_characteristics)
            
            recommendation = self.generate_recommendation(brand, brand_characteristics)
            recommendations.append(recommendation)
        
        return recommendations
    
    def calculate_reliability_metrics(self, brands_data: List[BrandAnalysis]) -> Dict:
        """
        Calculate overall reliability metrics for tracking improvement.
        
        Returns:
            Dict with reliability metrics
        """
        if not brands_data:
            return {}
        
        total_brands = len(brands_data)
        
        # ML Confidence Distribution
        high_confidence = sum(1 for b in brands_data if b.ml_r2 >= self.high_confidence_r2)
        medium_confidence = sum(1 for b in brands_data if self.medium_confidence_r2 <= b.ml_r2 < self.high_confidence_r2)
        low_confidence = sum(1 for b in brands_data if b.ml_r2 < self.medium_confidence_r2)
        
        # Overfitting Rate
        overfitting_count = 0
        for brand in brands_data:
            severity, _ = self.detect_overfitting(brand.train_r2 or brand.ml_r2, brand.cv_r2)
            if severity != OverfittingSeverity.NONE:
                overfitting_count += 1
        
        # Data Quality Distribution
        critical_data = sum(1 for b in brands_data if b.observations < self.min_observations)
        high_priority_data = sum(1 for b in brands_data if self.min_observations <= b.observations < self.optimal_observations)
        sufficient_data = sum(1 for b in brands_data if b.observations >= self.optimal_observations)
        
        # Average metrics
        avg_ml_r2 = np.mean([b.ml_r2 for b in brands_data if b.ml_r2 > 0])
        avg_observations = np.mean([b.observations for b in brands_data])
        avg_ml_error = np.mean([b.ml_error for b in brands_data if b.ml_error > 0])
        
        return {
            'total_brands': total_brands,
            'ml_confidence_distribution': {
                'high_confidence_pct': (high_confidence / total_brands) * 100,
                'medium_confidence_pct': (medium_confidence / total_brands) * 100,
                'low_confidence_pct': (low_confidence / total_brands) * 100,
            },
            'overfitting_rate_pct': (overfitting_count / total_brands) * 100,
            'data_quality_distribution': {
                'critical_pct': (critical_data / total_brands) * 100,
                'high_priority_pct': (high_priority_data / total_brands) * 100,
                'sufficient_pct': (sufficient_data / total_brands) * 100,
            },
            'average_metrics': {
                'avg_ml_r2': avg_ml_r2,
                'avg_observations': avg_observations,
                'avg_ml_error': avg_ml_error,
            }
        }


def apply_automated_improvements(df: pd.DataFrame, 
                                 reliability_metrics: Optional[Dict] = None) -> pd.DataFrame:
    """
    Apply automated improvements to a DataFrame with brand analysis results.
    
    This function integrates the automated improvement logic into the main analysis pipeline.
    
    Args:
        df: DataFrame with columns: Brand, Observations, ML_R², ML_Error, Math_Error, 
            Hybrid_Error, Train_R², CV_R², Model_Type, Revenue, Current_Method
        reliability_metrics: Optional dict with previous reliability metrics for comparison
    
    Returns:
        DataFrame with added columns: Recommended_Method, Recommended_Model_Type, 
        Action, Reason, Priority, Expected_Improvement
    """
    improver = AutomatedModelImprover()
    
    # Convert DataFrame to BrandAnalysis objects
    brands_data = []
    for _, row in df.iterrows():
        brand = BrandAnalysis(
            brand_name=row.get('Brand', ''),
            observations=int(row.get('Observations', 0)),
            ml_r2=float(row.get('ML_R²', 0)),
            ml_error=float(row.get('ML_Error', 0)),
            math_error=float(row.get('Math_Error', 0)),
            hybrid_error=float(row.get('Hybrid_Error', 0)),
            train_r2=row.get('Train_R²', None),
            cv_r2=row.get('CV_R²', None),
            model_type=row.get('Model_Type', None),
            revenue=float(row.get('Revenue', 0)),
            current_method=row.get('Current_Method', None)
        )
        brands_data.append(brand)
    
    # Get data characteristics (simplified - should be passed from main analysis)
    data_characteristics = {
        'has_saturation': True,  # Should be calculated from actual data
        'saturation_p': 0.0004,  # From report
        'power_law_b': 0.88,  # From report
        'correlation': 0.860,  # From report
    }
    
    # Generate recommendations
    recommendations = improver.analyze_all_brands(brands_data, data_characteristics)
    
    # Add recommendations to DataFrame
    df['Recommended_Method'] = [r.recommended_method.value for r in recommendations]
    df['Recommended_Model_Type'] = [r.recommended_model_type for r in recommendations]
    df['Action'] = [r.action for r in recommendations]
    df['Reason'] = [r.reason for r in recommendations]
    df['Priority'] = [r.priority for r in recommendations]
    df['Expected_Improvement'] = [r.expected_improvement for r in recommendations]
    
    # Calculate reliability metrics
    current_metrics = improver.calculate_reliability_metrics(brands_data)
    
    # Compare with previous metrics if available
    if reliability_metrics:
        improvement_summary = compare_reliability_metrics(reliability_metrics, current_metrics)
        df.attrs['reliability_improvement'] = improvement_summary
    
    df.attrs['reliability_metrics'] = current_metrics
    
    return df


def compare_reliability_metrics(previous: Dict, current: Dict) -> Dict:
    """
    Compare previous and current reliability metrics to track improvement.
    
    Returns:
        Dict with improvement indicators
    """
    improvements = {}
    
    # ML Confidence improvements
    if 'ml_confidence_distribution' in previous and 'ml_confidence_distribution' in current:
        prev_high = previous['ml_confidence_distribution'].get('high_confidence_pct', 0)
        curr_high = current['ml_confidence_distribution'].get('high_confidence_pct', 0)
        improvements['high_confidence_change'] = curr_high - prev_high
        
        prev_avg = previous.get('average_metrics', {}).get('avg_ml_r2', 0)
        curr_avg = current.get('average_metrics', {}).get('avg_ml_r2', 0)
        improvements['avg_ml_r2_change'] = curr_avg - prev_avg
    
    # Overfitting improvements
    if 'overfitting_rate_pct' in previous and 'overfitting_rate_pct' in current:
        improvements['overfitting_rate_change'] = (
            current['overfitting_rate_pct'] - previous['overfitting_rate_pct']
        )
    
    # Data quality improvements
    if 'data_quality_distribution' in previous and 'data_quality_distribution' in current:
        prev_sufficient = previous['data_quality_distribution'].get('sufficient_pct', 0)
        curr_sufficient = current['data_quality_distribution'].get('sufficient_pct', 0)
        improvements['sufficient_data_change'] = curr_sufficient - prev_sufficient
    
    return improvements


if __name__ == "__main__":
    # Example usage
    sample_data = pd.DataFrame({
        'Brand': ['Rawlings', 'All-Star', 'Easton'],
        'Observations': [79, 70, 61],
        'ML_R²': [0.456, 0.467, 0.407],
        'ML_Error': [0.0203, 0.0037, 0.0223],
        'Math_Error': [0.2496, 0.3317, 0.2071],
        'Hybrid_Error': [0.1650, 0.2250, 0.1408],
        'Train_R²': [0.5404, 0.2818, 0.3977],
        'CV_R²': [0.4564, 0.0482, 0.4068],
        'Model_Type': ['LOGARITHMIC', 'EXPONENTIAL_DECAY', 'EXPONENTIAL_DECAY'],
        'Revenue': [411611.68, 175492.14, 158023.53],
        'Current_Method': ['ML-Optimized', 'ML-Optimized', 'ML-Optimized']
    })
    
    improved_df = apply_automated_improvements(sample_data)
    print(improved_df[['Brand', 'Recommended_Method', 'Action', 'Priority']])
