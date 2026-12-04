"""
Folder 4 ROI Analysis Scanner
Scans all Folder 4 ROI reports across all clients to identify:
- What works well
- What seems weird/abnormal
- Patterns and trends
- Anomalies and outliers
"""

from __future__ import annotations

import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from collections import defaultdict
import pandas as pd
import numpy as np

###############################################################################
# CONFIGURATION
###############################################################################

RESULTS_BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")
OUTPUT_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")
FOLDER4_PATTERN = "**/FOLDER4_ROI/*_ROI_Summary_Product_*.txt"  # Only product-level reports

###############################################################################
# PARSING FUNCTIONS
###############################################################################

def extract_number(text: str, pattern: str) -> Optional[float]:
    """Extract a number from text using regex pattern."""
    match = re.search(pattern, text)
    if match:
        try:
            # Remove commas and convert to float
            return float(match.group(1).replace(',', ''))
        except (ValueError, AttributeError):
            return None
    return None

def extract_percentage(text: str) -> Optional[float]:
    """Extract percentage value from text."""
    match = re.search(r'(\d+\.?\d*)\s*%', text)
    if match:
        return float(match.group(1))
    return None

# Report format version detection
REPORT_FORMAT_VERSION = "1.0"
REPORT_FORMAT_MARKERS = {
    "required_sections": [
        "Total Products Analyzed",
        "Total Cost",
        "Total Revenue",
        "Total Overspenders",
        "Total Underspenders"
    ],
    "optional_sections": [
        "Worth Fixing",
        "Worth Investing",
        "ROI of Fixing",
        "ROI of Investing"
    ]
}

def validate_parsed_metrics(metrics: Dict, file_path: Path) -> Dict[str, Any]:
    """Validate parsed metrics and flag issues.
    
    Returns:
        Dict with validation results: {'valid': bool, 'warnings': List, 'errors': List}
    """
    validation = {
        'valid': True,
        'warnings': [],
        'errors': [],
        'missing_fields': [],
        'unusual_patterns': []
    }
    
    client = metrics.get('client', 'Unknown')
    
    # Check for missing critical fields
    critical_fields = ['total_products', 'total_cost', 'total_revenue']
    for field in critical_fields:
        if metrics.get(field) is None:
            validation['missing_fields'].append(field)
            validation['errors'].append(f"{client}: Missing critical field '{field}'")
            validation['valid'] = False
    
    # Check for null/zero values in critical fields
    if metrics.get('total_products', 0) == 0:
        validation['warnings'].append(f"{client}: Total products is zero")
    
    if metrics.get('total_revenue', 0) == 0 and metrics.get('total_products', 0) > 0:
        validation['warnings'].append(f"{client}: Zero revenue despite {metrics.get('total_products')} products")
    
    # Check for unusual patterns (all zeros, identical values)
    if metrics.get('worth_fixing_count', 0) == 0 and metrics.get('worth_investing_count', 0) == 0:
        if metrics.get('total_products', 0) > 100:
            validation['unusual_patterns'].append(f"{client}: Zero opportunities despite {metrics.get('total_products')} products")
    
    # Check for identical ROI values (suspicious)
    if metrics.get('roi_fixing') == 233.33 and metrics.get('worth_fixing_count', 0) > 10:
        validation['unusual_patterns'].append(f"{client}: All products have identical ROI of 233.33%")
    
    # Check for identical payback periods
    if metrics.get('payback_overspenders') == 164.4 and metrics.get('worth_fixing_count', 0) > 10:
        validation['unusual_patterns'].append(f"{client}: All products have identical payback of 164.4 days")
    
    # Check for negative ROI but marked as worth investing
    if metrics.get('roi_investing') is not None and metrics.get('roi_investing') < 0:
        if metrics.get('worth_investing_count', 0) > 0:
            validation['errors'].append(f"{client}: Negative ROI ({metrics['roi_investing']:.2f}%) but {metrics.get('worth_investing_count')} products marked as worth investing")
            validation['valid'] = False
    
    # Check for investment exceeding revenue
    if metrics.get('investment_growth') and metrics.get('total_revenue'):
        if metrics['investment_growth'] > metrics['total_revenue']:
            validation['warnings'].append(f"{client}: Investment required (${metrics['investment_growth']:,.2f}) exceeds total revenue (${metrics['total_revenue']:,.2f})")
    
    # Check for unrealistic payback periods (>10 years)
    if metrics.get('payback_overspenders') and metrics['payback_overspenders'] > 3650:
        validation['warnings'].append(f"{client}: Payback period ({metrics['payback_overspenders']:.1f} days) exceeds 10 years")
    
    if metrics.get('payback_underspenders') and metrics['payback_underspenders'] > 3650:
        validation['warnings'].append(f"{client}: Payback period ({metrics['payback_underspenders']:.1f} days) exceeds 10 years")
    
    return validation

def detect_report_format(content: str, file_path: Path) -> Dict[str, Any]:
    """Detect report format and validate against expected format.
    
    Returns:
        Dict with format detection results
    """
    format_info = {
        'version_detected': None,
        'format_valid': True,
        'missing_sections': [],
        'unexpected_sections': [],
        'format_errors': []
    }
    
    # Check for required sections
    for section in REPORT_FORMAT_MARKERS['required_sections']:
        if section not in content:
            format_info['missing_sections'].append(section)
            format_info['format_valid'] = False
            format_info['format_errors'].append(f"Missing required section: '{section}'")
    
    # Try to detect version (if version markers exist in future)
    version_match = re.search(r'Report Format Version:\s*([\d.]+)', content)
    if version_match:
        format_info['version_detected'] = version_match.group(1)
        if version_match.group(1) != REPORT_FORMAT_VERSION:
            format_info['format_errors'].append(f"Version mismatch: detected {version_match.group(1)}, expected {REPORT_FORMAT_VERSION}")
    
    return format_info

def parse_roi_summary(file_path: Path) -> Optional[Dict]:
    """Parse a Folder 4 ROI summary report and extract key metrics with validation."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        print(f"  ⚠️  Error reading {file_path.name}: {e}")
        return None
    
    # Detect and validate report format
    format_info = detect_report_format(content, file_path)
    if not format_info['format_valid']:
        print(f"  ⚠️  Format validation failed for {file_path.name}:")
        for error in format_info['format_errors']:
            print(f"      - {error}")
        if format_info['missing_sections']:
            print(f"      Missing sections: {', '.join(format_info['missing_sections'])}")
        # Continue parsing anyway, but flag it
    
    # Extract client name from file path
    client_name = file_path.parent.parent.name.replace('_', ' ')
    
    # Extract timestamp from filename
    timestamp_match = re.search(r'(\d{8}_\d{6})', file_path.name)
    timestamp = timestamp_match.group(1) if timestamp_match else None
    
    metrics = {
        'client': client_name,
        'file_path': str(file_path),
        'timestamp': timestamp,
        'file_date': datetime.strptime(timestamp, '%Y%m%d_%H%M%S') if timestamp else None,
        'format_info': format_info,  # Store format detection info
    }
    
    # 1. ANALYSIS OVERVIEW
    metrics['total_products'] = extract_number(content, r'Total Products Analyzed:\s*(\d[\d,]*)')
    metrics['total_cost'] = extract_number(content, r'Total Cost:\s*\$([\d,]+\.?\d*)')
    metrics['total_revenue'] = extract_number(content, r'Total Revenue:\s*\$([\d,]+\.?\d*)')
    metrics['overall_roi'] = extract_percentage(content.replace('Overall ROI:', '').split('\n')[0])
    
    # 2. OVERSENDER ANALYSIS
    metrics['total_overspenders'] = extract_number(content, r'Total Overspenders:\s*(\d[\d,]*)')
    metrics['worth_fixing_count'] = extract_number(content, r'Worth Fixing.*?:\s*(\d[\d,]*)')
    metrics['overspender_high_conf'] = extract_number(content, r'HIGH Confidence:\s*(\d[\d,]*)')
    metrics['overspender_medium_conf'] = extract_number(content, r'MEDIUM Confidence:\s*(\d[\d,]*)')
    metrics['overspender_low_conf'] = extract_number(content, r'LOW Confidence:\s*(\d[\d,]*)')
    
    # Potential savings from overspenders
    metrics['potential_savings'] = extract_number(content, r'Total Potential Savings:\s*\$([\d,]+\.?\d*)')
    metrics['investment_fixing'] = extract_number(content, r'Total Investment Required:\s*\$([\d,]+\.?\d*)')
    metrics['net_gain_fixing'] = extract_number(content, r'Net Gain:\s*\$([\d,]+\.?\d*)')
    metrics['roi_fixing'] = extract_percentage(content.split('ROI of Fixing:')[1].split('\n')[0] if 'ROI of Fixing:' in content else '')
    metrics['payback_overspenders'] = extract_number(content, r'Weighted Average Payback Period:\s*(\d+\.?\d*)\s*days')
    
    # 3. UNDERSPENDER ANALYSIS
    metrics['total_underspenders'] = extract_number(content, r'Total Underspenders:\s*(\d[\d,]*)')
    metrics['worth_investing_count'] = extract_number(content, r'Worth Investing.*?:\s*(\d[\d,]*)')
    metrics['underspender_high_conf'] = extract_number(content, r'HIGH Confidence:\s*(\d[\d,]*)')
    metrics['underspender_medium_conf'] = extract_number(content, r'MEDIUM Confidence:\s*(\d[\d,]*)')
    metrics['underspender_low_conf'] = extract_number(content, r'LOW Confidence:\s*(\d[\d,]*)')
    
    # Potential revenue from underspenders
    metrics['additional_revenue'] = extract_number(content, r'Total Additional Revenue:\s*\$([\d,]+\.?\d*)')
    metrics['investment_growth'] = extract_number(content, r'Total Investment Required:\s*\$([\d,]+\.?\d*)')
    metrics['net_gain_growth'] = extract_number(content, r'Net Gain:\s*\$([\d,]+\.?\d*)')
    metrics['roi_investing'] = extract_percentage(content.split('ROI of Investing:')[1].split('\n')[0] if 'ROI of Investing:' in content else '')
    metrics['payback_underspenders'] = extract_number(content, r'Weighted Average Payback Period:\s*(\d+\.?\d*)\s*days')
    
    # Combined metrics
    metrics['combined_gain'] = extract_number(content, r'Combined Potential Gain:\s*\$([\d,]+\.?\d*)')
    metrics['total_investment'] = extract_number(content, r'Total Investment Required:\s*\$([\d,]+\.?\d*)')
    
    # Calculate derived metrics
    if metrics['total_overspenders'] and metrics['total_overspenders'] > 0:
        metrics['overspender_fix_rate'] = (metrics['worth_fixing_count'] or 0) / metrics['total_overspenders'] * 100
    else:
        metrics['overspender_fix_rate'] = None
    
    if metrics['total_underspenders'] and metrics['total_underspenders'] > 0:
        metrics['underspender_invest_rate'] = (metrics['worth_investing_count'] or 0) / metrics['total_underspenders'] * 100
    else:
        metrics['underspender_invest_rate'] = None
    
    if metrics['total_cost'] and metrics['total_cost'] > 0:
        metrics['cost_efficiency'] = (metrics['total_revenue'] or 0) / metrics['total_cost']
    else:
        metrics['cost_efficiency'] = None
    
    # Calculate average values per product
    if metrics['worth_fixing_count'] and metrics['worth_fixing_count'] > 0:
        metrics['avg_savings_per_product'] = (metrics['potential_savings'] or 0) / metrics['worth_fixing_count']
    else:
        metrics['avg_savings_per_product'] = None
    
    if metrics['worth_investing_count'] and metrics['worth_investing_count'] > 0:
        metrics['avg_revenue_per_product'] = (metrics['additional_revenue'] or 0) / metrics['worth_investing_count']
    else:
        metrics['avg_revenue_per_product'] = None
    
    # Validate parsed metrics
    validation = validate_parsed_metrics(metrics, file_path)
    metrics['validation'] = validation
    
    # Print warnings if any
    if validation['warnings']:
        print(f"  ⚠️  Warnings for {client_name}:")
        for warning in validation['warnings'][:3]:  # Show first 3
            print(f"      - {warning}")
        if len(validation['warnings']) > 3:
            print(f"      ... and {len(validation['warnings']) - 3} more warnings")
    
    # Print errors if any
    if validation['errors']:
        print(f"  ❌ Errors for {client_name}:")
        for error in validation['errors']:
            print(f"      - {error}")
    
    return metrics

def find_all_folder4_reports() -> List[Path]:
    """Find all Folder 4 ROI summary reports."""
    reports = []
    if RESULTS_BASE_DIR.exists():
        for report_path in RESULTS_BASE_DIR.glob(FOLDER4_PATTERN):
            reports.append(report_path)
    return sorted(reports, key=lambda x: x.stat().st_mtime, reverse=True)  # Most recent first

def parse_breakdown_file(file_path: Path) -> Optional[Dict]:
    """Parse a Folder 4 ROI breakdown file to extract per-product metrics."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception as e:
        return None
    
    client_name = file_path.parent.parent.name.replace('_', ' ')
    
    metrics = {
        'client': client_name,
        'payback_periods': [],
        'roi_fixing_values': [],
        'investment_ratios': [],
        'unique_payback_count': 0,
        'total_products_analyzed': 0
    }
    
    # Extract payback periods from breakdown
    payback_pattern = r'(\d+\.?\d*)\s+days'
    payback_matches = re.findall(payback_pattern, content)
    if payback_matches:
        metrics['payback_periods'] = [float(p) for p in payback_matches]
        metrics['unique_payback_count'] = len(set(metrics['payback_periods']))
        metrics['total_products_analyzed'] = len(metrics['payback_periods'])
    
    # Extract ROI fixing values
    roi_pattern = r'ROI of Fixing:\s*(\d+\.?\d*)%'
    roi_matches = re.findall(roi_pattern, content)
    if roi_matches:
        metrics['roi_fixing_values'] = [float(r) for r in roi_matches]
    
    return metrics

###############################################################################
# ANALYSIS FUNCTIONS
###############################################################################

def analyze_zero_invest_opportunities(df: pd.DataFrame) -> Dict:
    """Analyze why some clients have zero invest opportunities despite many underspenders."""
    zero_invest_analysis = {
        'clients_with_zero_invest': [],
        'potential_reasons': []
    }
    
    for idx, row in df.iterrows():
        client = row['client']
        total_underspenders = row.get('total_underspenders', 0)
        worth_investing = row.get('worth_investing_count', 0)
        invest_rate = row.get('underspender_invest_rate', 0)
        
        if total_underspenders > 100 and worth_investing == 0:
            # This client has many underspenders but zero worth investing
            analysis = {
                'client': client,
                'total_underspenders': total_underspenders,
                'worth_investing': worth_investing,
                'invest_rate': invest_rate,
                'potential_reasons': []
            }
            
            # Check if they have revenue data
            if row.get('total_revenue', 0) > 0:
                revenue_per_underspender = row['total_revenue'] / total_underspenders
                analysis['avg_revenue_per_underspender'] = revenue_per_underspender
                
                # High revenue per underspender might indicate growth caps are limiting
                if revenue_per_underspender > 1000:
                    analysis['potential_reasons'].append('High average revenue per underspender - growth caps may be limiting opportunities')
            
            # Check overall ROI
            if row.get('overall_roi') is not None:
                if row['overall_roi'] < 100:
                    analysis['potential_reasons'].append(f'Low overall ROI ({row["overall_roi"]:.2f}%) - underspenders may not have enough headroom')
                elif row['overall_roi'] > 1000:
                    analysis['potential_reasons'].append(f'Very high overall ROI ({row["overall_roi"]:.2f}%) - may indicate strict ROI thresholds')
            
            # Check if they have any additional revenue potential
            if row.get('additional_revenue', 0) == 0:
                analysis['potential_reasons'].append('Zero additional revenue estimated - likely due to growth caps or efficiency factors')
            
            zero_invest_analysis['clients_with_zero_invest'].append(analysis)
    
    return zero_invest_analysis

def identify_anomalies(df: pd.DataFrame, breakdown_data: Dict = None) -> Dict:
    """Identify anomalies and weird patterns in the data with enhanced detection."""
    anomalies = {
        'zero_opportunities': [],
        'extreme_roi': [],
        'unusual_ratios': [],
        'missing_data': [],
        'suspicious_patterns': [],
        'identical_payback_periods': [],
        'identical_roi_values': [],
        'suspicious_calculations': [],
        'negative_roi_investments': [],  # NEW: Negative ROI but worth investing
        'excessive_payback_periods': [],  # NEW: Payback > product lifetime
        'excessive_investments': [],  # NEW: Investment > revenue
        'confidence_mismatches': [],  # NEW: Confidence doesn't match data quality
        'roi_statistical_outliers': []  # NEW: Statistical outliers in ROI
    }
    
    for idx, row in df.iterrows():
        client = row['client']
        
        # Zero opportunities
        if (row.get('worth_fixing_count', 0) == 0 and row.get('worth_investing_count', 0) == 0):
            if row.get('total_products', 0) > 100:  # Only flag if significant product count
                anomalies['zero_opportunities'].append({
                    'client': client,
                    'reason': 'No worth-fixing overspenders AND no worth-investing underspenders',
                    'total_products': row.get('total_products'),
                    'overspenders': row.get('total_overspenders'),
                    'underspenders': row.get('total_underspenders')
                })
        
        # Extreme ROI values
        if row.get('overall_roi') is not None:
            if row['overall_roi'] > 10000:  # > 10,000%
                anomalies['extreme_roi'].append({
                    'client': client,
                    'metric': 'Overall ROI',
                    'value': row['overall_roi'],
                    'reason': 'Extremely high ROI (>10,000%)'
                })
            elif row['overall_roi'] < 0:  # Negative ROI
                anomalies['extreme_roi'].append({
                    'client': client,
                    'metric': 'Overall ROI',
                    'value': row['overall_roi'],
                    'reason': 'Negative overall ROI'
                })
        
        # Unusual ratios
        if row.get('overspender_fix_rate') is not None:
            if row['overspender_fix_rate'] > 99:  # >99% fix rate
                anomalies['unusual_ratios'].append({
                    'client': client,
                    'metric': 'Overspender Fix Rate',
                    'value': row['overspender_fix_rate'],
                    'reason': 'Very high fix rate (>99%) - might indicate all overspenders are worth fixing'
                })
            elif row['overspender_fix_rate'] < 1 and row.get('total_overspenders', 0) > 100:
                anomalies['unusual_ratios'].append({
                    'client': client,
                    'metric': 'Overspender Fix Rate',
                    'value': row['overspender_fix_rate'],
                    'reason': 'Very low fix rate (<1%) despite many overspenders'
                })
        
        if row.get('underspender_invest_rate') is not None:
            if row['underspender_invest_rate'] < 0.01 and row.get('total_underspenders', 0) > 1000:
                anomalies['unusual_ratios'].append({
                    'client': client,
                    'metric': 'Underspender Invest Rate',
                    'value': row['underspender_invest_rate'],
                    'reason': 'Extremely low invest rate (<0.01%) despite many underspenders'
                })
        
        # Missing critical data
        missing = []
        if pd.isna(row.get('total_products')) or row.get('total_products', 0) == 0:
            missing.append('total_products')
        if pd.isna(row.get('total_revenue')) or row.get('total_revenue', 0) == 0:
            missing.append('total_revenue')
        if missing:
            anomalies['missing_data'].append({
                'client': client,
                'missing_fields': missing
            })
        
        # Suspicious patterns
        if row.get('potential_savings') and row.get('additional_revenue'):
            if row['potential_savings'] > 0 and row['additional_revenue'] == 0:
                if row.get('total_underspenders', 0) > 1000:
                    anomalies['suspicious_patterns'].append({
                        'client': client,
                        'pattern': 'Has savings opportunities but zero revenue opportunities',
                        'total_underspenders': row.get('total_underspenders')
                    })
        
        # Check for identical ROI fixing values (should vary by product)
        if row.get('roi_fixing') is not None:
            if row['roi_fixing'] == 233.33:  # Common suspicious value
                if row.get('worth_fixing_count', 0) > 100:
                    anomalies['identical_roi_values'].append({
                        'client': client,
                        'roi_value': row['roi_fixing'],
                        'product_count': row.get('worth_fixing_count'),
                        'reason': 'All products have identical ROI of 233.33% (suggests calculation issue)'
                    })
        
        # Check payback period patterns
        if row.get('payback_overspenders') is not None:
            payback = row['payback_overspenders']
            if payback == 164.4:  # Common suspicious value
                if row.get('worth_fixing_count', 0) > 100:
                    anomalies['identical_payback_periods'].append({
                        'client': client,
                        'payback_days': payback,
                        'product_count': row.get('worth_fixing_count'),
                        'reason': 'Weighted average payback is exactly 164.4 days (suspicious - may indicate identical paybacks for all products)'
                    })
    
    # Check breakdown data for identical payback periods
    if breakdown_data:
        for client, bd in breakdown_data.items():
            if bd.get('total_products_analyzed', 0) > 50:
                unique_payback = bd.get('unique_payback_count', 0)
                total_products = bd.get('total_products_analyzed', 0)
                if unique_payback == 1 and total_products > 50:
                    payback_periods = bd.get('payback_periods', [])
                    if payback_periods:
                        anomalies['identical_payback_periods'].append({
                            'client': client,
                            'payback_days': payback_periods[0],
                            'product_count': total_products,
                            'unique_payback_count': unique_payback,
                            'reason': f'ALL {total_products} products have IDENTICAL payback period ({payback_periods[0]} days) - CRITICAL ANOMALY'
                        })
                elif unique_payback < total_products * 0.1:  # Less than 10% unique values
                    anomalies['identical_payback_periods'].append({
                        'client': client,
                        'product_count': total_products,
                        'unique_payback_count': unique_payback,
                        'reason': f'Only {unique_payback} unique payback periods for {total_products} products ({unique_payback/total_products*100:.1f}% unique) - suggests calculation issue'
                    })
    
    # Check for suspicious calculation patterns
    for idx, row in df.iterrows():
        client = row['client']
        
        # Check if ROI fixing is always 233.33% (which happens when investment = 30% of savings)
        if row.get('roi_fixing') == 233.33 and row.get('worth_fixing_count', 0) > 0:
            if row.get('investment_fixing') and row.get('potential_savings'):
                expected_investment = row['potential_savings'] * 0.3
                actual_investment = row['investment_fixing']
                if abs(expected_investment - actual_investment) < 0.01:  # Exactly 30%
                    anomalies['suspicious_calculations'].append({
                        'client': client,
                        'pattern': 'Investment exactly 30% of savings for all products (suggests fixed formula, not per-product calculation)',
                        'roi_fixing': row['roi_fixing']
                    })
        
        # ENHANCED: Check for negative ROI but marked as worth investing
        if row.get('roi_investing') is not None and row.get('roi_investing') < 0:
            if row.get('worth_investing_count', 0) > 0:
                anomalies['negative_roi_investments'].append({
                    'client': client,
                    'roi_investing': row['roi_investing'],
                    'worth_investing_count': row.get('worth_investing_count'),
                    'reason': f"Negative ROI ({row['roi_investing']:.2f}%) but {row.get('worth_investing_count')} products marked as worth investing"
                })
        
        # ENHANCED: Check for payback periods exceeding product lifetime (assume 5 years = 1825 days)
        max_reasonable_payback = 1825  # 5 years
        if row.get('payback_overspenders') and row['payback_overspenders'] > max_reasonable_payback:
            anomalies['excessive_payback_periods'].append({
                'client': client,
                'payback_days': row['payback_overspenders'],
                'type': 'overspenders',
                'reason': f"Payback period ({row['payback_overspenders']:.1f} days) exceeds reasonable product lifetime"
            })
        
        if row.get('payback_underspenders') and row['payback_underspenders'] > max_reasonable_payback:
            anomalies['excessive_payback_periods'].append({
                'client': client,
                'payback_days': row['payback_underspenders'],
                'type': 'underspenders',
                'reason': f"Payback period ({row['payback_underspenders']:.1f} days) exceeds reasonable product lifetime"
            })
        
        # ENHANCED: Check for investment amounts exceeding total revenue
        if row.get('investment_growth') and row.get('total_revenue'):
            if row['investment_growth'] > row['total_revenue']:
                anomalies['excessive_investments'].append({
                    'client': client,
                    'investment': row['investment_growth'],
                    'total_revenue': row['total_revenue'],
                    'ratio': row['investment_growth'] / row['total_revenue'],
                    'reason': f"Investment required (${row['investment_growth']:,.2f}) exceeds total revenue (${row['total_revenue']:,.2f})"
                })
        
        if row.get('investment_fixing') and row.get('total_revenue'):
            if row['investment_fixing'] > row['total_revenue']:
                anomalies['excessive_investments'].append({
                    'client': client,
                    'investment': row['investment_fixing'],
                    'total_revenue': row['total_revenue'],
                    'ratio': row['investment_fixing'] / row['total_revenue'],
                    'reason': f"Investment required (${row['investment_fixing']:,.2f}) exceeds total revenue (${row['total_revenue']:,.2f})"
                })
        
        # ENHANCED: Check confidence levels vs data quality
        # High confidence but low data quality indicators
        high_conf_count = (row.get('overspender_high_conf', 0) or 0) + (row.get('underspender_high_conf', 0) or 0)
        total_opportunities = (row.get('worth_fixing_count', 0) or 0) + (row.get('worth_investing_count', 0) or 0)
        
        if total_opportunities > 0:
            conf_ratio = high_conf_count / total_opportunities
            # If >90% high confidence but we have validation errors, it's suspicious
            if conf_ratio > 0.9:
                # Check if validation found issues
                validation = row.get('validation', {})
                if validation and validation.get('errors'):
                    anomalies['confidence_mismatches'].append({
                        'client': client,
                        'high_conf_ratio': conf_ratio * 100,
                        'validation_errors': len(validation.get('errors', [])),
                        'reason': f"High confidence ratio ({conf_ratio*100:.1f}%) but validation found {len(validation.get('errors', []))} errors"
                    })
    
    # ENHANCED: Statistical outliers in ROI distributions
    if len(df) > 3:  # Need at least 3 data points for outlier detection
        roi_fixing_values = df['roi_fixing'].dropna()
        roi_investing_values = df['roi_investing'].dropna()
        
        # Use IQR method for outlier detection
        for roi_values, roi_type in [(roi_fixing_values, 'fixing'), (roi_investing_values, 'investing')]:
            if len(roi_values) > 3:
                Q1 = roi_values.quantile(0.25)
                Q3 = roi_values.quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                
                outliers = roi_values[(roi_values < lower_bound) | (roi_values > upper_bound)]
                for outlier_value in outliers:
                    client_idx = roi_values[roi_values == outlier_value].index[0]
                    client = df.loc[client_idx, 'client']
                    anomalies['roi_statistical_outliers'].append({
                        'client': client,
                        'roi_type': roi_type,
                        'roi_value': outlier_value,
                        'lower_bound': lower_bound,
                        'upper_bound': upper_bound,
                        'reason': f"ROI {roi_type} value ({outlier_value:.2f}%) is a statistical outlier (outside [{lower_bound:.2f}, {upper_bound:.2f}])"
                    })
    
    return anomalies

def identify_what_works_well(df: pd.DataFrame) -> Dict:
    """Identify what works well across clients."""
    insights = {
        'high_roi_clients': [],
        'high_opportunity_clients': [],
        'efficient_clients': [],
        'balanced_clients': [],
        'quick_payback_clients': []
    }
    
    # High overall ROI
    if 'overall_roi' in df.columns:
        df_roi = df[df['overall_roi'].notna()].copy()
        df_roi['overall_roi'] = pd.to_numeric(df_roi['overall_roi'], errors='coerce')
        if len(df_roi) > 0:
            high_roi_threshold = df_roi['overall_roi'].quantile(0.75)  # Top 25%
            for idx, row in df_roi[df_roi['overall_roi'] >= high_roi_threshold].iterrows():
                insights['high_roi_clients'].append({
                    'client': row['client'],
                    'overall_roi': row['overall_roi'],
                    'total_revenue': row.get('total_revenue'),
                    'total_cost': row.get('total_cost')
                })
    
    # High opportunity (combined gain)
    if 'combined_gain' in df.columns:
        df_gain = df[df['combined_gain'].notna()].copy()
        df_gain['combined_gain'] = pd.to_numeric(df_gain['combined_gain'], errors='coerce')
        if len(df_gain) > 0:
            high_opp_threshold = df_gain['combined_gain'].quantile(0.75)  # Top 25%
            for idx, row in df_gain[df_gain['combined_gain'] >= high_opp_threshold].iterrows():
                insights['high_opportunity_clients'].append({
                    'client': row['client'],
                    'combined_gain': row['combined_gain'],
                    'potential_savings': row.get('potential_savings'),
                    'additional_revenue': row.get('additional_revenue'),
                    'total_investment': row.get('total_investment')
                })
    
    # Cost efficiency (revenue/cost ratio)
    if 'cost_efficiency' in df.columns:
        df_eff = df[df['cost_efficiency'].notna()].copy()
        df_eff['cost_efficiency'] = pd.to_numeric(df_eff['cost_efficiency'], errors='coerce')
        if len(df_eff) > 0:
            high_eff_threshold = df_eff['cost_efficiency'].quantile(0.75)  # Top 25%
            for idx, row in df_eff[df_eff['cost_efficiency'] >= high_eff_threshold].iterrows():
                insights['efficient_clients'].append({
                    'client': row['client'],
                    'cost_efficiency': row['cost_efficiency'],
                    'total_revenue': row.get('total_revenue'),
                    'total_cost': row.get('total_cost')
                })
    
    # Balanced (both fixing and investing opportunities)
    for idx, row in df.iterrows():
        if (row.get('worth_fixing_count', 0) > 0 and 
            row.get('worth_investing_count', 0) > 0 and
            row.get('potential_savings', 0) > 0 and
            row.get('additional_revenue', 0) > 0):
            insights['balanced_clients'].append({
                'client': row['client'],
                'fixing_opportunities': row.get('worth_fixing_count'),
                'investing_opportunities': row.get('worth_investing_count'),
                'combined_gain': row.get('combined_gain')
            })
    
    # Quick payback
    for idx, row in df.iterrows():
        if row.get('payback_overspenders') and row.get('payback_overspenders') < 90:
            insights['quick_payback_clients'].append({
                'client': row['client'],
                'payback_days': row['payback_overspenders'],
                'potential_savings': row.get('potential_savings')
            })
    
    return insights

def generate_statistics(df: pd.DataFrame) -> Dict:
    """Generate summary statistics across all clients."""
    stats = {}
    
    numeric_cols = ['total_products', 'total_cost', 'total_revenue', 'overall_roi',
                   'total_overspenders', 'worth_fixing_count', 'potential_savings',
                   'total_underspenders', 'worth_investing_count', 'additional_revenue',
                   'combined_gain', 'total_investment', 'overspender_fix_rate',
                   'underspender_invest_rate', 'cost_efficiency']
    
    for col in numeric_cols:
        if col in df.columns:
            col_data = df[col].dropna()
            if len(col_data) > 0:
                stats[col] = {
                    'count': len(col_data),
                    'mean': col_data.mean(),
                    'median': col_data.median(),
                    'std': col_data.std(),
                    'min': col_data.min(),
                    'max': col_data.max(),
                    'q25': col_data.quantile(0.25),
                    'q75': col_data.quantile(0.75)
                }
    
    return stats

def generate_report(df: pd.DataFrame, anomalies: Dict, insights: Dict, stats: Dict, zero_invest_analysis: Dict = None) -> str:
    """Generate a comprehensive analysis report."""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_lines = []
    
    report_lines.append("=" * 100)
    report_lines.append("FOLDER 4 ROI ANALYSIS - CROSS-CLIENT SCAN REPORT")
    report_lines.append("=" * 100)
    report_lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report_lines.append(f"Total Clients Analyzed: {len(df)}")
    report_lines.append("")
    
    # 1. EXECUTIVE SUMMARY
    report_lines.append("1. EXECUTIVE SUMMARY")
    report_lines.append("-" * 100)
    
    # Convert to numeric for calculations
    df_calc = df.copy()
    if 'combined_gain' in df_calc.columns:
        df_calc['combined_gain'] = pd.to_numeric(df_calc['combined_gain'], errors='coerce')
    if 'total_investment' in df_calc.columns:
        df_calc['total_investment'] = pd.to_numeric(df_calc['total_investment'], errors='coerce')
    if 'worth_fixing_count' in df_calc.columns:
        df_calc['worth_fixing_count'] = pd.to_numeric(df_calc['worth_fixing_count'], errors='coerce').fillna(0)
    if 'worth_investing_count' in df_calc.columns:
        df_calc['worth_investing_count'] = pd.to_numeric(df_calc['worth_investing_count'], errors='coerce').fillna(0)
    
    total_combined_gain = df_calc['combined_gain'].sum() if 'combined_gain' in df_calc.columns else 0
    total_investment = df_calc['total_investment'].sum() if 'total_investment' in df_calc.columns else 0
    total_clients_with_opportunities = len(df_calc[(df_calc['worth_fixing_count'] > 0) | 
                                                   (df_calc['worth_investing_count'] > 0)])
    
    report_lines.append(f"Total Combined Potential Gain Across All Clients: ${total_combined_gain:,.2f}")
    report_lines.append(f"Total Investment Required: ${total_investment:,.2f}")
    report_lines.append(f"Clients with Opportunities: {total_clients_with_opportunities} / {len(df)}")
    report_lines.append("")
    
    # 2. WHAT WORKS WELL
    report_lines.append("2. WHAT WORKS WELL")
    report_lines.append("-" * 100)
    
    if insights['high_roi_clients']:
        report_lines.append("2.1 High ROI Clients (Top 25%):")
        for item in sorted(insights['high_roi_clients'], key=lambda x: x['overall_roi'], reverse=True)[:10]:
            report_lines.append(f"  • {item['client']}: {item['overall_roi']:.2f}% ROI")
        report_lines.append("")
    
    if insights['high_opportunity_clients']:
        report_lines.append("2.2 High Opportunity Clients (Top 25% by Combined Gain):")
        for item in sorted(insights['high_opportunity_clients'], key=lambda x: x['combined_gain'], reverse=True)[:10]:
            report_lines.append(f"  • {item['client']}: ${item['combined_gain']:,.2f} potential gain")
        report_lines.append("")
    
    if insights['efficient_clients']:
        report_lines.append("2.3 Cost-Efficient Clients (Top 25% by Revenue/Cost Ratio):")
        for item in sorted(insights['efficient_clients'], key=lambda x: x['cost_efficiency'], reverse=True)[:10]:
            report_lines.append(f"  • {item['client']}: {item['cost_efficiency']:.2f}x efficiency")
        report_lines.append("")
    
    if insights['balanced_clients']:
        report_lines.append("2.4 Balanced Clients (Both Fixing & Investing Opportunities):")
        for item in insights['balanced_clients'][:10]:
            report_lines.append(f"  • {item['client']}: {item['fixing_opportunities']} fixing + {item['investing_opportunities']} investing opportunities")
        report_lines.append("")
    
    if insights['quick_payback_clients']:
        report_lines.append("2.5 Quick Payback Clients (<90 days):")
        for item in sorted(insights['quick_payback_clients'], key=lambda x: x['payback_days'])[:10]:
            report_lines.append(f"  • {item['client']}: {item['payback_days']:.1f} days payback, ${item['potential_savings']:,.2f} savings")
        report_lines.append("")
    
    # 3. ANOMALIES & WEIRD PATTERNS
    report_lines.append("3. ANOMALIES & WEIRD PATTERNS")
    report_lines.append("-" * 100)
    
    if anomalies['zero_opportunities']:
        report_lines.append("3.1 Zero Opportunities (No Worth-Fixing or Worth-Investing):")
        for item in anomalies['zero_opportunities']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['total_products']} products, {item['overspenders']} overspenders, {item['underspenders']} underspenders")
        report_lines.append("")
    
    if anomalies['extreme_roi']:
        report_lines.append("3.2 Extreme ROI Values:")
        for item in anomalies['extreme_roi']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['metric']} = {item['value']:.2f}% ({item['reason']})")
        report_lines.append("")
    
    if anomalies['unusual_ratios']:
        report_lines.append("3.3 Unusual Ratios:")
        for item in anomalies['unusual_ratios']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['metric']} = {item['value']:.2f}% ({item['reason']})")
        report_lines.append("")
    
    if anomalies['missing_data']:
        report_lines.append("3.4 Missing Critical Data:")
        for item in anomalies['missing_data']:
            report_lines.append(f"  ⚠️  {item['client']}: Missing {', '.join(item['missing_fields'])}")
        report_lines.append("")
    
    if anomalies['suspicious_patterns']:
        report_lines.append("3.5 Suspicious Patterns:")
        for item in anomalies['suspicious_patterns']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['pattern']}")
        report_lines.append("")
    
    if anomalies['identical_payback_periods']:
        report_lines.append("3.6 IDENTICAL PAYBACK PERIODS (CRITICAL):")
        for item in anomalies['identical_payback_periods']:
            if 'unique_payback_count' in item:
                report_lines.append(f"  🚨 {item['client']}: {item['reason']}")
            else:
                report_lines.append(f"  ⚠️  {item['client']}: {item['reason']}")
        report_lines.append("")
    
    if anomalies['identical_roi_values']:
        report_lines.append("3.7 IDENTICAL ROI VALUES (CRITICAL):")
        for item in anomalies['identical_roi_values']:
            report_lines.append(f"  🚨 {item['client']}: {item['reason']}")
        report_lines.append("")
    
    if anomalies['suspicious_calculations']:
        report_lines.append("3.8 SUSPICIOUS CALCULATIONS:")
        for item in anomalies['suspicious_calculations']:
            report_lines.append(f"  🚨 {item['client']}: {item['pattern']}")
        report_lines.append("")
    
    # ENHANCED: New anomaly types
    if anomalies['negative_roi_investments']:
        report_lines.append("3.9 NEGATIVE ROI BUT WORTH INVESTING:")
        for item in anomalies['negative_roi_investments']:
            report_lines.append(f"  🚨 {item['client']}: {item['reason']}")
        report_lines.append("")
    
    if anomalies['excessive_payback_periods']:
        report_lines.append("3.10 EXCESSIVE PAYBACK PERIODS (>5 years):")
        for item in anomalies['excessive_payback_periods']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['reason']}")
        report_lines.append("")
    
    if anomalies['excessive_investments']:
        report_lines.append("3.11 INVESTMENT EXCEEDS REVENUE:")
        for item in anomalies['excessive_investments']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['reason']} (ratio: {item['ratio']:.2f}x)")
        report_lines.append("")
    
    if anomalies['confidence_mismatches']:
        report_lines.append("3.12 CONFIDENCE LEVEL MISMATCHES:")
        for item in anomalies['confidence_mismatches']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['reason']}")
        report_lines.append("")
    
    if anomalies['roi_statistical_outliers']:
        report_lines.append("3.13 ROI STATISTICAL OUTLIERS:")
        for item in anomalies['roi_statistical_outliers'][:10]:  # Limit to top 10
            report_lines.append(f"  ⚠️  {item['client']}: {item['reason']}")
        if len(anomalies['roi_statistical_outliers']) > 10:
            report_lines.append(f"  ... and {len(anomalies['roi_statistical_outliers']) - 10} more outliers")
        report_lines.append("")
    
    # Zero Invest Opportunities Analysis
    if zero_invest_analysis and zero_invest_analysis.get('clients_with_zero_invest'):
        report_lines.append("3.9 ZERO INVEST OPPORTUNITIES ANALYSIS:")
        for item in zero_invest_analysis['clients_with_zero_invest']:
            report_lines.append(f"  ⚠️  {item['client']}: {item['total_underspenders']:.0f} underspenders, {item['worth_investing']:.0f} worth investing ({item['invest_rate']:.2f}%)")
            if item.get('potential_reasons'):
                for reason in item['potential_reasons']:
                    report_lines.append(f"      → {reason}")
            if item.get('avg_revenue_per_underspender'):
                report_lines.append(f"      → Average revenue per underspender: ${item['avg_revenue_per_underspender']:,.2f}")
        report_lines.append("")
    
    # 4. STATISTICAL SUMMARY
    report_lines.append("4. STATISTICAL SUMMARY")
    report_lines.append("-" * 100)
    
    key_metrics = ['overall_roi', 'combined_gain', 'overspender_fix_rate', 
                   'underspender_invest_rate', 'cost_efficiency']
    
    for metric in key_metrics:
        if metric in stats:
            s = stats[metric]
            report_lines.append(f"{metric.replace('_', ' ').title()}:")
            report_lines.append(f"  Mean: {s['mean']:.2f}, Median: {s['median']:.2f}")
            report_lines.append(f"  Range: {s['min']:.2f} to {s['max']:.2f}")
            report_lines.append(f"  Q25: {s['q25']:.2f}, Q75: {s['q75']:.2f}")
            report_lines.append("")
    
    # 5. TOP CLIENTS BY CATEGORY
    report_lines.append("5. TOP CLIENTS BY CATEGORY")
    report_lines.append("-" * 100)
    
    if 'combined_gain' in df.columns:
        report_lines.append("5.1 Top 10 by Combined Potential Gain:")
        # Filter out NaN values and ensure numeric type
        df_gain = df[df['combined_gain'].notna()].copy()
        df_gain['combined_gain'] = pd.to_numeric(df_gain['combined_gain'], errors='coerce')
        if len(df_gain) > 0:
            top_gain = df_gain.nlargest(10, 'combined_gain')[['client', 'combined_gain', 'potential_savings', 'additional_revenue']]
            for idx, row in top_gain.iterrows():
                report_lines.append(f"  {row['client']}: ${row['combined_gain']:,.2f} (${row.get('potential_savings', 0):,.2f} savings + ${row.get('additional_revenue', 0):,.2f} revenue)")
        else:
            report_lines.append("  No valid combined gain data available")
        report_lines.append("")
    
    if 'overall_roi' in df.columns:
        report_lines.append("5.2 Top 10 by Overall ROI:")
        # Filter out NaN values and ensure numeric type
        df_roi = df[df['overall_roi'].notna()].copy()
        df_roi['overall_roi'] = pd.to_numeric(df_roi['overall_roi'], errors='coerce')
        if len(df_roi) > 0:
            top_roi = df_roi.nlargest(10, 'overall_roi')[['client', 'overall_roi', 'total_revenue', 'total_cost']]
            for idx, row in top_roi.iterrows():
                report_lines.append(f"  {row['client']}: {row['overall_roi']:.2f}% ROI (${row.get('total_revenue', 0):,.2f} revenue, ${row.get('total_cost', 0):,.2f} cost)")
        else:
            report_lines.append("  No valid ROI data available")
        report_lines.append("")
    
    if 'worth_fixing_count' in df.columns:
        report_lines.append("5.3 Top 10 by Worth-Fixing Count:")
        # Filter out NaN values and ensure numeric type
        df_fixing = df[df['worth_fixing_count'].notna()].copy()
        df_fixing['worth_fixing_count'] = pd.to_numeric(df_fixing['worth_fixing_count'], errors='coerce')
        if len(df_fixing) > 0:
            top_fixing = df_fixing.nlargest(10, 'worth_fixing_count')[['client', 'worth_fixing_count', 'potential_savings']]
            for idx, row in top_fixing.iterrows():
                report_lines.append(f"  {row['client']}: {row['worth_fixing_count']:.0f} products, ${row.get('potential_savings', 0):,.2f} savings")
        else:
            report_lines.append("  No valid worth-fixing data available")
        report_lines.append("")
    
    if 'worth_investing_count' in df.columns:
        report_lines.append("5.4 Top 10 by Worth-Investing Count:")
        # Filter out NaN values and ensure numeric type
        df_investing = df[df['worth_investing_count'].notna()].copy()
        df_investing['worth_investing_count'] = pd.to_numeric(df_investing['worth_investing_count'], errors='coerce')
        if len(df_investing) > 0:
            top_investing = df_investing.nlargest(10, 'worth_investing_count')[['client', 'worth_investing_count', 'additional_revenue']]
            for idx, row in top_investing.iterrows():
                report_lines.append(f"  {row['client']}: {row['worth_investing_count']:.0f} products, ${row.get('additional_revenue', 0):,.2f} revenue")
        else:
            report_lines.append("  No valid worth-investing data available")
        report_lines.append("")
    
    # 6. CRITICAL FINDINGS SUMMARY
    report_lines.append("6. CRITICAL FINDINGS SUMMARY")
    report_lines.append("-" * 100)
    
    critical_count = (len(anomalies.get('identical_payback_periods', [])) + 
                     len(anomalies.get('identical_roi_values', [])) + 
                     len(anomalies.get('suspicious_calculations', [])) +
                     len(anomalies.get('negative_roi_investments', [])))
    
    if critical_count > 0:
        report_lines.append("🚨 CRITICAL ISSUES DETECTED:")
        report_lines.append("")
        report_lines.append("1. IDENTICAL PAYBACK PERIODS:")
        report_lines.append("   - Many/all products have the same payback period (164.4 days)")
        report_lines.append("   - This suggests the payback calculation uses a fixed formula")
        report_lines.append("   - Payback should vary by product based on individual metrics")
        report_lines.append("   - Root cause: Payback = Investment / Daily Savings")
        report_lines.append("     where Daily Savings = Savings / data_period_days")
        report_lines.append("     If Investment = 0.3 × Savings and data_period_days = 548,")
        report_lines.append("     then Payback = 0.3 × 548 = 164.4 days (FIXED)")
        report_lines.append("")
        report_lines.append("2. IDENTICAL ROI VALUES (233.33%):")
        report_lines.append("   - All products have ROI of exactly 233.33%")
        report_lines.append("   - This is mathematically correct IF Investment = 30% of Savings")
        report_lines.append("   - However, it suggests a fixed formula rather than per-product calculation")
        report_lines.append("   - Formula: ROI = (Savings - 0.3×Savings) / (0.3×Savings) = 233.33%")
        report_lines.append("")
        report_lines.append("3. INVESTMENT = 30% OF SAVINGS (FIXED):")
        report_lines.append("   - All products use Investment = 30% of Potential Savings")
        report_lines.append("   - This is a fixed optimization cost estimate")
        report_lines.append("   - May not reflect actual per-product optimization complexity")
        report_lines.append("")
        report_lines.append("RECOMMENDATIONS:")
        report_lines.append("   - Review payback period calculation to use product-specific metrics")
        report_lines.append("   - Consider variable investment costs based on product complexity")
        report_lines.append("   - Verify that data_period_days is correctly set per product")
        report_lines.append("   - Check if payback calculation should use actual historical patterns")
    else:
        report_lines.append("✓ No critical calculation issues detected")
    
    report_lines.append("")
    report_lines.append("=" * 100)
    
    return "\n".join(report_lines)

###############################################################################
# MAIN EXECUTION
###############################################################################

def main():
    print("=" * 100)
    print("FOLDER 4 ROI ANALYSIS SCANNER")
    print("=" * 100)
    print()
    
    # Find all reports
    print("Step 1: Finding all Folder 4 ROI reports...")
    reports = find_all_folder4_reports()
    print(f"  Found {len(reports)} reports")
    
    if len(reports) == 0:
        print("  ⚠️  No reports found. Make sure Folder 4 analysis has been run for at least one client.")
        return
    
    # Parse all reports
    print("\nStep 2: Parsing reports...")
    all_metrics = []
    breakdown_files = {}
    
    for report_path in reports:
        print(f"  Parsing: {report_path.name}")
        metrics = parse_roi_summary(report_path)
        if metrics:
            all_metrics.append(metrics)
            
            # Also try to find and parse breakdown file
            client_name = metrics['client']
            breakdown_pattern = report_path.parent / f"{report_path.stem.replace('_Summary_', '_Breakdown_')}.txt"
            if breakdown_pattern.exists():
                breakdown_metrics = parse_breakdown_file(breakdown_pattern)
                if breakdown_metrics:
                    breakdown_files[client_name] = breakdown_metrics
    
    if len(all_metrics) == 0:
        print("  ⚠️  No valid reports could be parsed.")
        return
    
    print(f"  Successfully parsed {len(all_metrics)} reports")
    print(f"  Found {len(breakdown_files)} breakdown files for detailed analysis")
    
    # Create DataFrame
    print("\nStep 3: Creating analysis DataFrame...")
    df = pd.DataFrame(all_metrics)
    
    # Get most recent report per client
    print("  Getting most recent report per client...")
    df['file_date'] = pd.to_datetime(df['file_date'], errors='coerce')
    df_sorted = df.sort_values('file_date', ascending=False)
    df_latest = df_sorted.groupby('client').first().reset_index()
    
    # Convert numeric columns to proper numeric types (handle None/NaN)
    print("  Converting numeric columns...")
    numeric_cols = ['total_products', 'total_cost', 'total_revenue', 'overall_roi',
                   'total_overspenders', 'worth_fixing_count', 'potential_savings',
                   'total_underspenders', 'worth_investing_count', 'additional_revenue',
                   'combined_gain', 'total_investment', 'overspender_fix_rate',
                   'underspender_invest_rate', 'cost_efficiency', 'roi_fixing', 'roi_investing',
                   'payback_overspenders', 'payback_underspenders', 'investment_fixing',
                   'investment_growth', 'net_gain_fixing', 'net_gain_growth',
                   'avg_savings_per_product', 'avg_revenue_per_product']
    
    for col in numeric_cols:
        if col in df_latest.columns:
            df_latest[col] = pd.to_numeric(df_latest[col], errors='coerce')
    
    print(f"  Analyzing {len(df_latest)} unique clients")
    
    # Run analyses
    print("\nStep 4: Identifying anomalies...")
    anomalies = identify_anomalies(df_latest, breakdown_files)
    
    print("\nStep 5: Analyzing zero invest opportunities...")
    zero_invest_analysis = analyze_zero_invest_opportunities(df_latest)
    
    print("\nStep 6: Identifying what works well...")
    insights = identify_what_works_well(df_latest)
    
    print("\nStep 7: Generating statistics...")
    stats = generate_statistics(df_latest)
    
    # Generate report
    print("\nStep 8: Generating comprehensive report...")
    report = generate_report(df_latest, anomalies, insights, stats, zero_invest_analysis)
    
    # Save report
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_path = OUTPUT_DIR / f"Folder4_Cross_Client_Analysis_{timestamp}.txt"
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n✓ Analysis complete!")
    print(f"  Report saved: {report_path}")
    print(f"\nSummary:")
    print(f"  - Clients analyzed: {len(df_latest)}")
    print(f"  - Total potential gain: ${df_latest['combined_gain'].sum():,.2f}")
    print(f"  - Anomalies found: {sum(len(v) for v in anomalies.values())}")
    print(f"  - High-performing clients: {len(insights['high_roi_clients'])}")

if __name__ == "__main__":
    main()

