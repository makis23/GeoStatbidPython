"""
Script to read all client unified reports and create individual summary files
"""
import os
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Sequence

import pandas as pd
import matplotlib.pyplot as plt

DEFAULT_BASE_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython")

def extract_report_summary(report_path, client_name):
    """Extract key information from a unified report"""
    try:
        with open(report_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        summary = {
            'client': client_name,
            'balance_score': None,
            'products': None,
            'revenue': None,
            'control_revenue': None,
            'control_revenue_pct': None,
            'test_revenue': None,
            'test_revenue_pct': None,
            'control_purchases': None,
            'test_purchases': None,
            'baseline_period': None,
            'test_period': None,
            'control_baseline_revenue': None,
            'control_test_revenue': None,
            'test_baseline_revenue': None,
            'test_test_revenue': None,
            'control_revenue_lift': None,
            'test_revenue_lift': None,
            'relative_revenue_lift': None,
            'relative_purchase_lift': None,
            'baseline_seasonality': None,
            'test_seasonality': None,
            'seasonality_difference': None,
            'outlier_products': [],
            'revenue_t_stat': None,
            'revenue_p_value': None,
            'purchases_t_stat': None,
            'purchases_p_value': None,
            'revenue_significant': None,
            'revenue_direction': None,
            'purchases_significant': None,
            'purchases_direction': None,
            'revenue_bayes_prob': None,
            'revenue_bayes_ci_lower': None,
            'revenue_bayes_ci_upper': None,
            'revenue_bayes_significant': None,
            'revenue_bayes_direction': None,
            'purchases_bayes_prob': None,
            'purchases_bayes_ci_lower': None,
            'purchases_bayes_ci_upper': None,
            'purchases_bayes_significant': None,
            'purchases_bayes_direction': None,
            'shopping_metrics': {},
            'shopping_diagnostic': {},
            'shopping_insight': None
        }
        
        # Balance score
        balance_match = re.search(r'Balance Score:\s*([\d.]+)%', content)
        if balance_match:
            summary['balance_score'] = float(balance_match.group(1))
        
        # Products
        products_match = re.search(r'Total Products:\s*([\d,]+)', content)
        if products_match:
            summary['products'] = products_match.group(1).replace(',', '')
        
        # Total revenue
        revenue_match = re.search(r'Total Revenue Analyzed:\s*\$([\d,.]+)', content)
        if revenue_match:
            summary['revenue'] = revenue_match.group(1)
        
        # Control/Test split
        control_match = re.search(r'Control Group:.*?Revenue:\s*\$([\d,.]+)\s*\(([\d.]+)%', content, re.DOTALL)
        if control_match:
            summary['control_revenue'] = control_match.group(1)
            summary['control_revenue_pct'] = control_match.group(2)
        
        test_match = re.search(r'Test Group.*?Revenue:\s*\$([\d,.]+)\s*\(([\d.]+)%', content, re.DOTALL)
        if test_match:
            summary['test_revenue'] = test_match.group(1)
            summary['test_revenue_pct'] = test_match.group(2)
        
        # Purchases
        control_purch_match = re.search(r'Control Group:.*?Purchases:\s*([\d,]+)\s*\(([\d.]+)%', content, re.DOTALL)
        if control_purch_match:
            summary['control_purchases'] = control_purch_match.group(1).replace(',', '')
        
        test_purch_match = re.search(r'Test Group.*?Purchases:\s*([\d,]+)\s*\(([\d.]+)%', content, re.DOTALL)
        if test_purch_match:
            summary['test_purchases'] = test_purch_match.group(1).replace(',', '')
        
        # Periods
        baseline_match = re.search(r'Baseline Period:\s*([^\n]+)', content)
        if baseline_match:
            summary['baseline_period'] = baseline_match.group(1).strip()
        
        test_match = re.search(r'Test Period:\s*([^\n]+)', content)
        if test_match:
            summary['test_period'] = test_match.group(1).strip()
        
        # Monitoring metrics - extract from BASELINE PERIOD RESULTS and TEST PERIOD RESULTS sections
        # Format: BASELINE PERIOD RESULTS -> Control Group: -> Total Revenue: $X
        #         BASELINE PERIOD RESULTS -> Test Group: -> Total Revenue: $Y
        #         TEST PERIOD RESULTS -> Control Group: -> Total Revenue: $X
        #         TEST PERIOD RESULTS -> Test Group: -> Total Revenue: $Y
        
        # Extract baseline period section
        baseline_section_match = re.search(r'BASELINE PERIOD RESULTS(.*?)TEST PERIOD RESULTS', content, re.DOTALL | re.IGNORECASE)
        if baseline_section_match:
            baseline_section = baseline_section_match.group(1)
            # Control baseline revenue - match "Control Group:" followed by "Total Revenue: $X"
            cb_match = re.search(r'Control Group:.*?Total Revenue:\s*\$([\d,.]+)', baseline_section, re.DOTALL | re.IGNORECASE)
            if cb_match:
                summary['control_baseline_revenue'] = cb_match.group(1)
            # Test baseline revenue - match "Test Group:" followed by "Total Revenue: $X"
            tb_match = re.search(r'Test Group:.*?Total Revenue:\s*\$([\d,.]+)', baseline_section, re.DOTALL | re.IGNORECASE)
            if tb_match:
                summary['test_baseline_revenue'] = tb_match.group(1)
        
        # Extract test period section
        test_section_match = re.search(r'TEST PERIOD RESULTS(.*?)(?:SEASONALITY|MARGIN OF ERROR|KEY INSIGHTS|RECOMMENDATIONS|$)', content, re.DOTALL | re.IGNORECASE)
        if test_section_match:
            test_section = test_section_match.group(1)
            # Control test revenue - match first "Control Group:" followed by "Total Revenue: $X" in test section
            ct_match = re.search(r'Control Group:.*?Total Revenue:\s*\$([\d,.]+)', test_section, re.DOTALL | re.IGNORECASE)
            if ct_match:
                summary['control_test_revenue'] = ct_match.group(1)
            # Test test revenue - match first "Test Group:" followed by "Total Revenue: $X" in test section
            tt_match = re.search(r'Test Group:.*?Total Revenue:\s*\$([\d,.]+)', test_section, re.DOTALL | re.IGNORECASE)
            if tt_match:
                summary['test_test_revenue'] = tt_match.group(1)
        
        # Lifts
        control_lift_match = re.search(r'Control.*?Change from Baseline:\s*([+-]?[\d.]+)%', content, re.DOTALL | re.IGNORECASE)
        if control_lift_match:
            summary['control_revenue_lift'] = control_lift_match.group(1)
        
        test_lift_match = re.search(r'Test Group.*?Change from Baseline:\s*([+-]?[\d.]+)%', content, re.DOTALL | re.IGNORECASE)
        if test_lift_match:
            summary['test_revenue_lift'] = test_lift_match.group(1)
        
        # Relative performance - match format: "performed X% relatively for revenue and Y% relatively for purchases"
        rel_perf_match = re.search(r'Relative Performance:.*?performed\s+([+-]?[\d.]+)%\s+relatively\s+for\s+revenue\s+and\s+([+-]?[\d.]+)%\s+relatively\s+for\s+purchases', content, re.DOTALL | re.IGNORECASE)
        if rel_perf_match:
            summary['relative_revenue_lift'] = rel_perf_match.group(1)
            summary['relative_purchase_lift'] = rel_perf_match.group(2)
        else:
            # Fallback: try to match separately if format is different
            rel_rev_match = re.search(r'Relative Performance:.*?revenue.*?([+-]?[\d.]+)%', content, re.DOTALL | re.IGNORECASE)
            if rel_rev_match:
                summary['relative_revenue_lift'] = rel_rev_match.group(1)
            
            rel_purch_match = re.search(r'Relative Performance:.*?purchases.*?([+-]?[\d.]+)%', content, re.DOTALL | re.IGNORECASE)
            if rel_purch_match:
                summary['relative_purchase_lift'] = rel_purch_match.group(1)
        
        # Seasonality
        baseline_season_match = re.search(r'Baseline Period Seasonality Index:\s*([\d.]+)x', content)
        if baseline_season_match:
            summary['baseline_seasonality'] = baseline_season_match.group(1)
        
        test_season_match = re.search(r'Test Period Seasonality Index:\s*([\d.]+)x', content)
        if test_season_match:
            summary['test_seasonality'] = test_season_match.group(1)
        
        diff_season_match = re.search(r'Index Difference:\s*([\d.]+)x', content)
        if diff_season_match:
            summary['seasonality_difference'] = diff_season_match.group(1)

        # Shopping metrics table
        shopping_section_match = re.search(
            r'GOOGLE SHOPPING FEED TITLE TEST METRICS.*?Metric[\s\S]+?(?:(?:\n\nDiagnostic Totals)|(?:\nMARGIN OF ERROR)|$)',
            content,
            re.IGNORECASE | re.DOTALL
        )
        if shopping_section_match:
            table_text = shopping_section_match.group(0)
            rows_text_match = re.search(r'Metric.*?\n(.+?)(?:\n\nDiagnostic Totals|\nMARGIN OF ERROR|$)', table_text, re.DOTALL)
            if rows_text_match:
                rows_text = rows_text_match.group(1)
                shopping_metrics = {}
                for line in rows_text.strip().splitlines():
                    line = line.strip()
                    if not line or set(line) <= set('- '):
                        continue
                    parts = re.split(r'\s{2,}', line)
                    if len(parts) >= 3:
                        metric_name = parts[0]
                        # Ensure five columns (baseline, test, delta, delta%)
                        baseline_val = parts[1]
                        test_val = parts[2]
                        delta_val = parts[3] if len(parts) > 3 else ''
                        delta_pct_val = parts[4] if len(parts) > 4 else ''
                        shopping_metrics[metric_name] = {
                            'baseline': baseline_val,
                            'test': test_val,
                            'delta': delta_val,
                            'delta_pct': delta_pct_val
                        }
                summary['shopping_metrics'] = shopping_metrics

            diagnostic_match = re.search(
                r'Diagnostic Totals \(from aggregated revenue/purchases\):\s*(.+?)(?:\n\n|\nMARGIN OF ERROR|\nSEASONALITY|\nKEY INSIGHTS|$)',
                content,
                re.DOTALL | re.IGNORECASE
            )
            if diagnostic_match:
                diag_lines = {}
                for line in diagnostic_match.group(1).strip().splitlines():
                    cleaned = line.strip().lstrip('•').strip()
                    if not cleaned:
                        continue
                    parts = cleaned.split(':', 1)
                    if len(parts) == 2:
                        diag_lines[parts[0].strip()] = parts[1].strip()
                summary['shopping_diagnostic'] = diag_lines

        # Shopping insight (key insight line)
        shopping_insight_match = re.search(
            r'Shopping acquisition metrics:\s*(.+)',
            content,
            re.IGNORECASE
        )
        if shopping_insight_match:
            summary['shopping_insight'] = shopping_insight_match.group(1).strip()

        # Statistical significance section
        significance_match = re.search(
            r'STATISTICAL SIGNIFICANCE \(TEST PERIOD\)(.*?)(?:GOOGLE SHOPPING FEED TITLE TEST METRICS|MARGIN OF ERROR|KEY INSIGHTS|RECOMMENDATIONS|$)',
            content,
            re.DOTALL | re.IGNORECASE
        )
        if significance_match:
            significance_text = significance_match.group(1)
            revenue_match = re.search(
                r'Revenue Welch t-test:\s*t\s*=\s*([-+]?\d*\.?\d+),\s*p\s*=\s*([-+]?\d*\.?\d+)',
                significance_text,
                re.IGNORECASE
            )
            if revenue_match:
                summary['revenue_t_stat'] = float(revenue_match.group(1))
                summary['revenue_p_value'] = float(revenue_match.group(2))
                summary['revenue_significant'] = summary['revenue_p_value'] < 0.05
                if summary['revenue_t_stat'] is not None:
                    summary['revenue_direction'] = (
                        'Test > Control' if summary['revenue_t_stat'] > 0 else 'Test < Control'
                    )

            purchase_match = re.search(
                r'Purchases Welch t-test:\s*t\s*=\s*([-+]?\d*\.?\d+),\s*p\s*=\s*([-+]?\d*\.?\d+)',
                significance_text,
                re.IGNORECASE
            )
            if purchase_match:
                summary['purchases_t_stat'] = float(purchase_match.group(1))
                summary['purchases_p_value'] = float(purchase_match.group(2))
                summary['purchases_significant'] = summary['purchases_p_value'] < 0.05
                if summary['purchases_t_stat'] is not None:
                    summary['purchases_direction'] = (
                        'Test > Control' if summary['purchases_t_stat'] > 0 else 'Test < Control'
                    )
        
        bayesian_match = re.search(
            r'BAYESIAN SUMMARY \(TEST PERIOD\)(.*?)(?:GOOGLE SHOPPING FEED TITLE TEST METRICS|MARGIN OF ERROR|KEY INSIGHTS|RECOMMENDATIONS|$)',
            content,
            re.DOTALL | re.IGNORECASE
        )
        if bayesian_match:
            bayes_text = bayesian_match.group(1)

            def parse_bayes_line(pattern):
                match = re.search(pattern, bayes_text, re.IGNORECASE)
                if not match:
                    return None
                prob = float(match.group(1))
                lower = float(match.group(2).replace('$', '').replace(',', ''))
                upper = float(match.group(3).replace('$', '').replace(',', ''))
                significant = match.group(4).strip().lower().startswith('significant')
                direction = match.group(5).strip()
                return prob, lower, upper, significant, direction

            revenue_bayes = parse_bayes_line(
                r'Revenue:\s*P\(Test > Control\)\s*=\s*([0-9]*\.?[0-9]+),\s*95% credible interval \(Test - Control\)\s*=\s*\[(?:\$)?([-+0-9,\.]+),\s*(?:\$)?([-+0-9,\.]+)\]\s*\(([^,]+),\s*([^)]+)\)'
            )
            if revenue_bayes:
                summary['revenue_bayes_prob'], summary['revenue_bayes_ci_lower'], summary['revenue_bayes_ci_upper'], summary['revenue_bayes_significant'], summary['revenue_bayes_direction'] = revenue_bayes

            purchases_bayes = parse_bayes_line(
                r'Purchases:\s*P\(Test > Control\)\s*=\s*([0-9]*\.?[0-9]+),\s*95% credible interval \(Test - Control\)\s*=\s*\[(?:\$)?([-+0-9,\.]+),\s*(?:\$)?([-+0-9,\.]+)\]\s*\(([^,]+),\s*([^)]+)\)'
            )
            if purchases_bayes:
                summary['purchases_bayes_prob'], summary['purchases_bayes_ci_lower'], summary['purchases_bayes_ci_upper'], summary['purchases_bayes_significant'], summary['purchases_bayes_direction'] = purchases_bayes

        # Outlier notes
        exclusion_match = re.search(
            r'DATA FILTERING APPLIED:(.*?)(?:PART 1:|PART 1 -|PART 1\n|$)',
            content,
            re.DOTALL | re.IGNORECASE
        )
        if exclusion_match:
            exclusion_block = exclusion_match.group(1)
            products = []
            for line in exclusion_block.strip().splitlines():
                text = line.strip()
                if not text:
                    continue
                if text.startswith("•"):
                    text = text[1:].strip()
                if text and not text.upper().startswith("THE FOLLOWING PRODUCTS WERE EXCLUDED"):
                    products.append(text)
            summary['outlier_products'] = products

        return summary
        
    except Exception as e:
        print(f"Error reading {report_path}: {e}")
        return None

def create_summary_file(summary, output_path, verbose=True):
    """Create a formatted summary file for a client"""
    status = "✅ READY FOR TESTING" if summary['balance_score'] and summary['balance_score'] >= 99 else \
             "⚠️ GOOD - MINOR REVIEW" if summary['balance_score'] and summary['balance_score'] >= 90 else \
             "❌ NEEDS REGENERATION"
    
    lines = []
    lines.append("="*80)
    lines.append(f"CLIENT SUMMARY: {summary['client'].upper()}")
    lines.append("="*80)
    lines.append("")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Status: {status}")
    lines.append("")
    lines.append("-"*80)
    lines.append("SPLIT GENERATION")
    lines.append("-"*80)
    lines.append(f"Balance Score: {summary['balance_score']:.2f}%" if summary['balance_score'] else "Balance Score: N/A")
    if summary['products']:
        try:
            products_int = int(summary['products'].replace(',', ''))
            lines.append(f"Total Products: {products_int:,}")
        except:
            lines.append(f"Total Products: {summary['products']}")
    else:
        lines.append("Total Products: N/A")
    lines.append(f"Total Revenue Analyzed: ${summary['revenue']}" if summary['revenue'] else "Total Revenue: N/A")
    lines.append("")
    lines.append("Revenue Split:")
    if summary['control_revenue']:
        lines.append(f"  • Control Group: ${summary['control_revenue']} ({summary['control_revenue_pct']}%)")
    if summary['test_revenue']:
        lines.append(f"  • Test Group: ${summary['test_revenue']} ({summary['test_revenue_pct']}%)")
    lines.append("")
    lines.append("Purchase Split:")
    if summary['control_purchases']:
        try:
            control_purch_int = int(summary['control_purchases'].replace(',', ''))
            lines.append(f"  • Control Group: {control_purch_int:,} purchases")
        except:
            lines.append(f"  • Control Group: {summary['control_purchases']} purchases")
    if summary['test_purchases']:
        try:
            test_purch_int = int(summary['test_purchases'].replace(',', ''))
            lines.append(f"  • Test Group: {test_purch_int:,} purchases")
        except:
            lines.append(f"  • Test Group: {summary['test_purchases']} purchases")
    lines.append("")

    if summary['outlier_products']:
        lines.append("Outlier Adjustments:")
        for product in summary['outlier_products']:
            lines.append(f"  • {product}")
        lines.append("")
    
    if summary['baseline_period'] or summary['test_period']:
        lines.append("-"*80)
        lines.append("TEST MONITORING")
        lines.append("-"*80)
        if summary['baseline_period']:
            lines.append(f"Baseline Period: {summary['baseline_period']}")
        if summary['test_period']:
            lines.append(f"Test Period: {summary['test_period']}")
        lines.append("")
        
        if summary['control_baseline_revenue'] or summary['test_baseline_revenue']:
            lines.append("Baseline Period Performance:")
            if summary['control_baseline_revenue']:
                lines.append(f"  • Control Group Revenue: ${summary['control_baseline_revenue']}")
            if summary['test_baseline_revenue']:
                lines.append(f"  • Test Group Revenue: ${summary['test_baseline_revenue']}")
            lines.append("")
        
        if summary['control_test_revenue'] or summary['test_test_revenue']:
            lines.append("Test Period Performance:")
            if summary['control_test_revenue']:
                lines.append(f"  • Control Group Revenue: ${summary['control_test_revenue']}")
            if summary['test_test_revenue']:
                lines.append(f"  • Test Group Revenue: ${summary['test_test_revenue']}")
            lines.append("")
        
        if summary['control_revenue_lift'] or summary['test_revenue_lift']:
            lines.append("Period-over-Period Changes:")
            if summary['control_revenue_lift']:
                lines.append(f"  • Control Group: {summary['control_revenue_lift']}%")
            if summary['test_revenue_lift']:
                lines.append(f"  • Test Group: {summary['test_revenue_lift']}%")
            lines.append("")
        
        if summary['relative_revenue_lift'] or summary['relative_purchase_lift']:
            lines.append("Relative Performance (Test vs Control):")
            if summary['relative_revenue_lift']:
                lines.append(f"  • Revenue: {summary['relative_revenue_lift']}%")
            if summary['relative_purchase_lift']:
                lines.append(f"  • Purchases: {summary['relative_purchase_lift']}%")
            lines.append("")

        if summary['revenue_t_stat'] is not None or summary['purchases_t_stat'] is not None:
            lines.append("Statistical Significance (Frequentist):")
            if summary['revenue_t_stat'] is not None and summary['revenue_p_value'] is not None:
                rev_status = "SIGNIFICANT" if summary.get('revenue_significant') else "not significant"
                rev_direction = summary.get('revenue_direction') or 'N/A'
                lines.append(
                    f"  • Revenue Welch t-test: t = {summary['revenue_t_stat']:.2f}, "
                    f"p = {summary['revenue_p_value']:.4f} ({rev_status}, {rev_direction})"
                )
            else:
                lines.append("  • Revenue Welch t-test: N/A")
            if summary['purchases_t_stat'] is not None and summary['purchases_p_value'] is not None:
                pur_status = "SIGNIFICANT" if summary.get('purchases_significant') else "not significant"
                pur_direction = summary.get('purchases_direction') or 'N/A'
                lines.append(
                    f"  • Purchases Welch t-test: t = {summary['purchases_t_stat']:.2f}, "
                    f"p = {summary['purchases_p_value']:.4f} ({pur_status}, {pur_direction})"
                )
            else:
                lines.append("  • Purchases Welch t-test: N/A")
            lines.append("")

        if summary['revenue_bayes_prob'] is not None or summary['purchases_bayes_prob'] is not None:
            lines.append("Bayesian Summary (Test Period):")
            if summary['revenue_bayes_prob'] is not None:
                rev_status = "SIGNIFICANT" if summary.get('revenue_bayes_significant') else "not significant"
                rev_direction = summary.get('revenue_bayes_direction') or 'N/A'
                lines.append(
                    f"  • Revenue: P(Test > Control) = {summary['revenue_bayes_prob']:.3f}, "
                    f"95% credible interval = [${summary['revenue_bayes_ci_lower']:,.2f}, ${summary['revenue_bayes_ci_upper']:,.2f}] "
                    f"({rev_status}, {rev_direction})"
                )
            else:
                lines.append("  • Revenue: Not enough data for Bayesian estimate.")

            if summary['purchases_bayes_prob'] is not None:
                pur_status = "SIGNIFICANT" if summary.get('purchases_bayes_significant') else "not significant"
                pur_direction = summary.get('purchases_bayes_direction') or 'N/A'
                lines.append(
                    f"  • Purchases: P(Test > Control) = {summary['purchases_bayes_prob']:.3f}, "
                    f"95% credible interval = [{summary['purchases_bayes_ci_lower']:,.2f}, {summary['purchases_bayes_ci_upper']:,.2f}] "
                    f"({pur_status}, {pur_direction})"
                )
            else:
                lines.append("  • Purchases: Not enough data for Bayesian estimate.")
            lines.append("")
    
    if summary['shopping_metrics']:
        lines.append("-"*80)
        lines.append("SHOPPING FEED METRICS")
        lines.append("-"*80)
        for metric_name, metric_data in summary['shopping_metrics'].items():
            baseline_val = metric_data.get('baseline', 'N/A')
            test_val = metric_data.get('test', 'N/A')
            delta_val = metric_data.get('delta', '')
            delta_pct_val = metric_data.get('delta_pct', '')
            delta_text_parts = []
            if delta_val:
                delta_text_parts.append(f"Δ {delta_val}")
            if delta_pct_val:
                delta_text_parts.append(f"Δ% {delta_pct_val}")
            delta_text = f" ({'; '.join(delta_text_parts)})" if delta_text_parts else ""
            lines.append(f"  • {metric_name}: Baseline {baseline_val}, Test {test_val}{delta_text}")
        lines.append("")

        if summary['shopping_diagnostic']:
            lines.append("  Diagnostic Totals:")
            for label, value in summary['shopping_diagnostic'].items():
                lines.append(f"    - {label}: {value}")
            lines.append("")

        if summary['shopping_insight']:
            lines.append(f"  Insight: {summary['shopping_insight']}")
            lines.append("")

    if summary['baseline_seasonality'] or summary['test_seasonality']:
        lines.append("-"*80)
        lines.append("SEASONALITY ANALYSIS")
        lines.append("-"*80)
        if summary['baseline_seasonality']:
            lines.append(f"Baseline Period Seasonality Index: {summary['baseline_seasonality']}x (vs average)")
        if summary['test_seasonality']:
            lines.append(f"Test Period Seasonality Index: {summary['test_seasonality']}x (vs average)")
        if summary['seasonality_difference']:
            lines.append(f"Index Difference: {summary['seasonality_difference']}x")
        lines.append("")
    
    lines.append("="*80)
    
    # Write to file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    if verbose:
        print(f"✓ Created summary: {output_path}")


def generate_client_summaries(
    base_dir: Optional[Path] = None,
    report_suffixes: Optional[Sequence[str]] = None,
    verbose: bool = True,
) -> Dict[str, Optional[str]]:
    """Generate client summaries and consolidated tables."""
    base_dir = Path(base_dir) if base_dir else DEFAULT_BASE_DIR
    suffixes = list(report_suffixes) if report_suffixes else ["_report", "_report_filtered"]

    printer = print if verbose else (lambda *args, **kwargs: None)

    summaries_dir = base_dir / "CLIENT_SUMMARIES"
    summaries_dir.mkdir(exist_ok=True)

    client_folders: List[str] = []
    for entry in os.listdir(base_dir):
        entry_path = base_dir / entry
        if not entry_path.is_dir():
            continue
        if any(entry.endswith(suffix) for suffix in suffixes):
            client_folders.append(entry)
    client_folders.sort()

    printer(f"Found {len(client_folders)} client folders")
    printer("=" * 80)

    summaries_created = 0
    summary_rows_for_csv: List[Dict] = []
    metrics_csv_path = None
    table_image_path = None

    for folder in client_folders:
        reports_dir = base_dir / folder / "reports"
        if not reports_dir.exists():
            continue

        report_files = [f.name for f in reports_dir.glob("*_UNIFIED_REPORT_*.txt")]
        if not report_files:
            continue

        latest_report = sorted(report_files)[-1]
        report_path = reports_dir / latest_report

        client_name = folder.replace("_report", "").replace("_", " ").title()
        client_name = client_name.replace("Com", ".com").replace("Ca", " CA")

        summary = extract_report_summary(report_path, client_name)

        if not summary:
            continue

        summary_filename = f"{folder.replace('_report', '')}_SUMMARY.txt"
        summary_path = summaries_dir / summary_filename
        create_summary_file(summary, summary_path, verbose=verbose)
        summaries_created += 1

        row = {
            "client": summary["client"],
            "report_path": str(report_path),
            "balance_score": summary.get("balance_score", ""),
            "outlier_count": len(summary.get("outlier_products") or []),
            "outlier_products": "; ".join(summary.get("outlier_products") or []),
            "revenue_t_stat": summary.get("revenue_t_stat"),
            "revenue_p_value": summary.get("revenue_p_value"),
            "purchases_t_stat": summary.get("purchases_t_stat"),
            "purchases_p_value": summary.get("purchases_p_value"),
            "revenue_significant": summary.get("revenue_significant"),
            "revenue_direction": summary.get("revenue_direction"),
            "purchases_significant": summary.get("purchases_significant"),
            "purchases_direction": summary.get("purchases_direction"),
        }

        if summary.get("revenue_bayes_prob") is not None:
            row.update(
                {
                    "revenue_bayes_prob": summary["revenue_bayes_prob"],
                    "revenue_bayes_ci_lower": summary["revenue_bayes_ci_lower"],
                    "revenue_bayes_ci_upper": summary["revenue_bayes_ci_upper"],
                    "revenue_bayes_significant": summary["revenue_bayes_significant"],
                    "revenue_bayes_direction": summary["revenue_bayes_direction"],
                }
            )
        if summary.get("purchases_bayes_prob") is not None:
            row.update(
                {
                    "purchases_bayes_prob": summary["purchases_bayes_prob"],
                    "purchases_bayes_ci_lower": summary["purchases_bayes_ci_lower"],
                    "purchases_bayes_ci_upper": summary["purchases_bayes_ci_upper"],
                    "purchases_bayes_significant": summary["purchases_bayes_significant"],
                    "purchases_bayes_direction": summary["purchases_bayes_direction"],
                }
            )

        if summary.get("shopping_metrics"):
            for metric_name, metric_data in summary["shopping_metrics"].items():
                metric_slug = (
                    metric_name.lower()
                    .replace(" ", "_")
                    .replace("/", "_")
                    .replace("(", "")
                    .replace(")", "")
                    .replace("%", "pct")
                    .replace("-", "_")
                )
                row[f"{metric_slug}_baseline"] = metric_data.get("baseline", "")
                row[f"{metric_slug}_test"] = metric_data.get("test", "")
                row[f"{metric_slug}_delta"] = metric_data.get("delta", "")
                row[f"{metric_slug}_delta_pct"] = metric_data.get("delta_pct", "")

        summary_rows_for_csv.append(row)

    if summary_rows_for_csv:
        metrics_summary_df = pd.DataFrame(summary_rows_for_csv)
        metrics_csv_path = summaries_dir / "CLIENT_SHOPPING_METRICS_SUMMARY.csv"
        metrics_summary_df.to_csv(metrics_csv_path, index=False)

        delta_cols = [col for col in metrics_summary_df.columns if col.endswith("_delta_pct")]
        display_cols = ["client"] + delta_cols if delta_cols else ["client"]
        display_df = metrics_summary_df[display_cols].copy()

        rename_map = {"client": "Client"}
        for col in delta_cols:
            metric_name = col.replace("_delta_pct", "").replace("_", " ").title()
            rename_map[col] = f"{metric_name} Δ%"
        display_df.rename(columns=rename_map, inplace=True)

        table_image_path = summaries_dir / "CLIENT_SHOPPING_METRICS_SUMMARY.png"
        fig, ax = plt.subplots(
            figsize=(
                max(8, len(display_df.columns) * 1.6),
                max(2.5, len(display_df) * 0.5 + 1),
            )
        )
        ax.axis("off")
        table = ax.table(
            cellText=display_df.fillna("").values,
            colLabels=display_df.columns,
            cellLoc="center",
            loc="center",
        )
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.2)
        for cell in table.get_celld().values():
            cell.set_edgecolor("black")
        fig.tight_layout()
        plt.savefig(table_image_path, dpi=300, bbox_inches="tight")
        plt.close(fig)

        printer(f"\n✅ Consolidated Shopping metrics CSV saved to: {metrics_csv_path}")
        printer(f"✅ Table image saved to: {table_image_path}")

    printer("=" * 80)
    printer(f"\n✅ Created {summaries_created} client summary files in: {summaries_dir}")
    printer("\nAll summaries are ready for review!")

    return {
        "client_count": len(client_folders),
        "summaries_created": summaries_created,
        "summaries_dir": str(summaries_dir),
        "csv_path": str(metrics_csv_path) if metrics_csv_path else None,
        "table_image_path": str(table_image_path) if table_image_path else None,
    }

# Main execution
if __name__ == "__main__":
    generate_client_summaries()

