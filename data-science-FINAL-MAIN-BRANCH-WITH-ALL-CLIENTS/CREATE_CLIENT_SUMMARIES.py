"""
Script to read all client unified reports and create individual summary files
"""
import os
import re
from pathlib import Path
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt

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
        
        return summary
        
    except Exception as e:
        print(f"Error reading {report_path}: {e}")
        return None

def create_summary_file(summary, output_path):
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
    
    print(f"✓ Created summary: {output_path}")

# Main execution
if __name__ == "__main__":
    base_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython")
    summaries_dir = base_dir / "CLIENT_SUMMARIES"
    summaries_dir.mkdir(exist_ok=True)
    
    # Find all client folders
    client_folders = sorted([d for d in os.listdir(base_dir) if d.endswith('_report') and os.path.isdir(base_dir / d)])
    
    print(f"Found {len(client_folders)} client folders")
    print("="*80)
    
    summaries_created = 0
    summary_rows_for_csv = []
    
    for folder in client_folders:
        reports_dir = base_dir / folder / "reports"
        if not reports_dir.exists():
            continue
        
        # Get latest report
        report_files = [f for f in os.listdir(reports_dir) if 'UNIFIED_REPORT' in f and f.endswith('.txt')]
        if not report_files:
            continue
        
        latest_report = sorted(report_files)[-1]
        report_path = reports_dir / latest_report
        
        # Extract client name
        client_name = folder.replace('_report', '').replace('_', ' ').title()
        client_name = client_name.replace('Com', '.com').replace('Ca', ' CA')
        
        # Extract summary
        summary = extract_report_summary(report_path, client_name)
        
        if summary:
            # Create summary file
            summary_filename = f"{folder.replace('_report', '')}_SUMMARY.txt"
            summary_path = summaries_dir / summary_filename
            create_summary_file(summary, summary_path)
            summaries_created += 1

            # Prepare row for consolidated CSV
            row = {
                'client': summary['client'],
                'report_path': str(report_path)
            }

            balance_score = summary.get('balance_score')
            if balance_score is not None:
                row['balance_score'] = balance_score
            else:
                row['balance_score'] = ''

            if summary.get('shopping_metrics'):
                for metric_name, metric_data in summary['shopping_metrics'].items():
                    metric_slug = metric_name.lower().replace(' ', '_').replace('/', '_').replace('(', '').replace(')', '').replace('%', 'pct').replace('-', '_')
                    row[f'{metric_slug}_baseline'] = metric_data.get('baseline', '')
                    row[f'{metric_slug}_test'] = metric_data.get('test', '')
                    row[f'{metric_slug}_delta'] = metric_data.get('delta', '')
                    row[f'{metric_slug}_delta_pct'] = metric_data.get('delta_pct', '')

            summary_rows_for_csv.append(row)
    
    # Write consolidated CSV if we have shopping metric data
    if summary_rows_for_csv:
        metrics_summary_df = pd.DataFrame(summary_rows_for_csv)

        metrics_summary_dir = summaries_dir
        metrics_summary_dir.mkdir(exist_ok=True)
        metrics_csv_path = metrics_summary_dir / "CLIENT_SHOPPING_METRICS_SUMMARY.csv"
        metrics_summary_df.to_csv(metrics_csv_path, index=False)

        # Create table image (focus on Δ% columns for readability)
        delta_cols = [col for col in metrics_summary_df.columns if col.endswith('_delta_pct')]
        display_cols = ['client'] + delta_cols
        display_df = metrics_summary_df[display_cols].copy()

        # Friendly column names
        rename_map = {'client': 'Client'}
        for col in delta_cols:
            metric_name = col.replace('_delta_pct', '').replace('_', ' ').title()
            rename_map[col] = f"{metric_name} Δ%"
        display_df.rename(columns=rename_map, inplace=True)

        table_image_path = metrics_summary_dir / "CLIENT_SHOPPING_METRICS_SUMMARY.png"
        fig, ax = plt.subplots(figsize=(max(8, len(display_df.columns) * 1.6), max(2.5, len(display_df) * 0.5 + 1)))
        ax.axis('off')
        table = ax.table(cellText=display_df.fillna('').values,
                         colLabels=display_df.columns,
                         cellLoc='center',
                         loc='center')
        table.auto_set_font_size(False)
        table.set_fontsize(8)
        table.scale(1, 1.2)
        for cell in table.get_celld().values():
            cell.set_edgecolor('black')
        fig.tight_layout()
        plt.savefig(table_image_path, dpi=300, bbox_inches='tight')
        plt.close(fig)

        print(f"\n✅ Consolidated Shopping metrics CSV saved to: {metrics_csv_path}")
        print(f"✅ Table image saved to: {table_image_path}")

    print("="*80)
    print(f"\n✅ Created {summaries_created} client summary files in: {summaries_dir}")
    print("\nAll summaries are ready for review!")

