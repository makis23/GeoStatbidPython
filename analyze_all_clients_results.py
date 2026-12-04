"""
Analyze results across ALL clients, not just Grovemade.
Extracts key metrics from ROI and ML reports.
"""

from pathlib import Path
import re
from collections import defaultdict

RESULTS_DIR = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")

def extract_roi_metrics(file_path):
    """Extract key metrics from ROI summary file."""
    metrics = {}
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
            # Extract key values
            patterns = {
                'total_products': r'Total Products Analyzed:\s*(\d+)',
                'total_cost': r'Total Cost:\s*\$?([\d,]+\.?\d*)',
                'total_revenue': r'Total Revenue:\s*\$?([\d,]+\.?\d*)',
                'overall_roi': r'Overall ROI:\s*([\d,]+\.?\d*)%',
                'overspenders_worth_fixing': r'Worth Fixing.*?:\s*(\d+)\s*products',
                'underspenders_worth_investing': r'Worth Investing.*?:\s*(\d+)\s*products',
                'potential_savings': r'Total Potential Savings:\s*\$?([\d,]+\.?\d*)',
                'additional_revenue': r'Total Additional Revenue:\s*\$?([\d,]+\.?\d*)',
            }
            
            for key, pattern in patterns.items():
                match = re.search(pattern, content, re.IGNORECASE)
                if match:
                    value = match.group(1).replace(',', '')
                    try:
                        metrics[key] = float(value)
                    except:
                        metrics[key] = value
    except Exception as e:
        pass
    
    return metrics

def extract_ml_metrics(file_path):
    """Extract key metrics from ML summary file."""
    metrics = {}
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
            # Extract R² scores
            conv_r2_match = re.search(r'Conversions.*?Random Forest.*?R² Score:\s*([-\d.]+)', content, re.DOTALL | re.IGNORECASE)
            rev_r2_match = re.search(r'Revenue.*?Random Forest.*?R² Score:\s*([-\d.]+)', content, re.DOTALL | re.IGNORECASE)
            
            if conv_r2_match:
                metrics['ml_conv_r2'] = float(conv_r2_match.group(1))
            if rev_r2_match:
                metrics['ml_rev_r2'] = float(rev_r2_match.group(1))
            
            # Extract total products
            total_match = re.search(r'Total Products:\s*(\d+)', content, re.IGNORECASE)
            if total_match:
                metrics['ml_total_products'] = int(total_match.group(1))
    except Exception as e:
        pass
    
    return metrics

def analyze_all_clients():
    """Analyze all clients' results."""
    
    print("=" * 80)
    print("ANALYZING ALL CLIENTS' RESULTS")
    print("=" * 80)
    print()
    
    # Find all client directories
    client_dirs = [d for d in RESULTS_DIR.iterdir() if d.is_dir()]
    client_dirs.sort()
    
    all_client_data = {}
    
    for client_dir in client_dirs:
        client_name = client_dir.name
        
        # Find ROI summary
        roi_files = list(client_dir.rglob("*ROI_Summary_Product*.txt"))
        ml_files = list(client_dir.rglob("*ML_Summary_Product*.txt"))
        campaign_files = list(client_dir.rglob("*ROI_Summary_Campaign*.txt"))
        
        client_data = {
            'has_roi': len(roi_files) > 0,
            'has_ml': len(ml_files) > 0,
            'has_campaign': len(campaign_files) > 0,
            'roi_metrics': {},
            'ml_metrics': {}
        }
        
        # Extract ROI metrics
        if roi_files:
            client_data['roi_metrics'] = extract_roi_metrics(roi_files[0])
        
        # Extract ML metrics
        if ml_files:
            client_data['ml_metrics'] = extract_ml_metrics(ml_files[0])
        
        all_client_data[client_name] = client_data
    
    # Print summary
    print("CLIENT-BY-CLIENT SUMMARY")
    print("-" * 80)
    
    clients_with_data = {k: v for k, v in all_client_data.items() if v['has_roi'] or v['has_ml']}
    
    for client_name, data in sorted(clients_with_data.items()):
        print(f"\n{client_name}:")
        if data['has_roi'] and data['roi_metrics']:
            metrics = data['roi_metrics']
            print(f"  ROI Analysis:")
            if 'total_products' in metrics:
                print(f"    Products: {int(metrics['total_products']):,}")
            if 'overall_roi' in metrics:
                print(f"    Overall ROI: {metrics['overall_roi']:.1f}%")
            if 'overspenders_worth_fixing' in metrics:
                print(f"    Overspenders worth fixing: {int(metrics['overspenders_worth_fixing'])}")
            if 'underspenders_worth_investing' in metrics:
                print(f"    Underspenders worth investing: {int(metrics['underspenders_worth_investing'])}")
            if 'potential_savings' in metrics:
                print(f"    Potential savings: ${metrics['potential_savings']:,.2f}")
            if 'additional_revenue' in metrics:
                print(f"    Additional revenue: ${metrics['additional_revenue']:,.2f}")
        
        if data['has_ml'] and data['ml_metrics']:
            metrics = data['ml_metrics']
            print(f"  ML Analysis:")
            if 'ml_total_products' in metrics:
                print(f"    Products: {int(metrics['ml_total_products']):,}")
            if 'ml_conv_r2' in metrics:
                print(f"    Conversions R²: {metrics['ml_conv_r2']:.4f}")
            if 'ml_rev_r2' in metrics:
                print(f"    Revenue R²: {metrics['ml_rev_r2']:.4f}")
        
        if data['has_campaign']:
            print(f"  Campaign Analysis: ✅ Available")
    
    # Aggregate statistics
    print("\n\n" + "=" * 80)
    print("AGGREGATE STATISTICS")
    print("=" * 80)
    
    # ROI statistics
    roi_clients = [v for v in all_client_data.values() if v['has_roi'] and v['roi_metrics']]
    if roi_clients:
        total_products = sum([v['roi_metrics'].get('total_products', 0) for v in roi_clients])
        total_cost = sum([v['roi_metrics'].get('total_cost', 0) for v in roi_clients])
        total_revenue = sum([v['roi_metrics'].get('total_revenue', 0) for v in roi_clients])
        total_overspenders = sum([v['roi_metrics'].get('overspenders_worth_fixing', 0) for v in roi_clients])
        total_underspenders = sum([v['roi_metrics'].get('underspenders_worth_investing', 0) for v in roi_clients])
        total_savings = sum([v['roi_metrics'].get('potential_savings', 0) for v in roi_clients])
        total_additional_revenue = sum([v['roi_metrics'].get('additional_revenue', 0) for v in roi_clients])
        
        roi_values = [v['roi_metrics'].get('overall_roi', 0) for v in roi_clients if 'overall_roi' in v['roi_metrics']]
        avg_roi = sum(roi_values) / len(roi_values) if roi_values else 0
        
        print(f"\nROI Analysis (across {len(roi_clients)} clients):")
        print(f"  Total Products Analyzed: {int(total_products):,}")
        print(f"  Total Cost: ${total_cost:,.2f}")
        print(f"  Total Revenue: ${total_revenue:,.2f}")
        print(f"  Average ROI: {avg_roi:.1f}%")
        print(f"  Total Overspenders Worth Fixing: {int(total_overspenders):,}")
        print(f"  Total Underspenders Worth Investing: {int(total_underspenders):,}")
        print(f"  Total Potential Savings: ${total_savings:,.2f}")
        print(f"  Total Additional Revenue: ${total_additional_revenue:,.2f}")
    
    # ML statistics
    ml_clients = [v for v in all_client_data.values() if v['has_ml'] and v['ml_metrics']]
    if ml_clients:
        ml_total_products = sum([v['ml_metrics'].get('ml_total_products', 0) for v in ml_clients])
        conv_r2_values = [v['ml_metrics'].get('ml_conv_r2', 0) for v in ml_clients if 'ml_conv_r2' in v['ml_metrics']]
        rev_r2_values = [v['ml_metrics'].get('ml_rev_r2', 0) for v in ml_clients if 'ml_rev_r2' in v['ml_metrics']]
        
        avg_conv_r2 = sum(conv_r2_values) / len(conv_r2_values) if conv_r2_values else 0
        avg_rev_r2 = sum(rev_r2_values) / len(rev_r2_values) if rev_r2_values else 0
        
        print(f"\nML Analysis (across {len(ml_clients)} clients):")
        print(f"  Total Products: {int(ml_total_products):,}")
        print(f"  Average Conversions R²: {avg_conv_r2:.4f}")
        print(f"  Average Revenue R²: {avg_rev_r2:.4f}")
    
    # Campaign analysis
    campaign_clients = [k for k, v in all_client_data.items() if v['has_campaign']]
    print(f"\nCampaign Analysis:")
    print(f"  Clients with campaign analysis: {len(campaign_clients)}")
    if campaign_clients:
        print(f"  Clients: {', '.join(campaign_clients[:10])}")
        if len(campaign_clients) > 10:
            print(f"    ... and {len(campaign_clients) - 10} more")
    
    print("\n" + "=" * 80)

if __name__ == '__main__':
    analyze_all_clients()





