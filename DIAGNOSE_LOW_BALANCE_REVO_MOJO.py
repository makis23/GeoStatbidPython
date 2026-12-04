"""
Diagnostic script to identify outlier products in Revo and MojoMotoSport
that are causing low balance scores (97.85% and 97.58%)
"""
import pandas as pd
import numpy as np
from pathlib import Path

def diagnose_client(client_name, csv_path):
    """Analyze a client's split CSV to find outliers"""
    print("\n" + "="*80)
    print(f"DIAGNOSING: {client_name.upper()}")
    print("="*80)
    
    try:
        df = pd.read_csv(csv_path)
        print(f"\n✓ Loaded split CSV: {csv_path}")
        print(f"  Total products: {len(df):,}")
        
        # Check columns
        print(f"\nColumns: {list(df.columns)}")
        
        # Get revenue and purchase columns (may vary)
        rev_col = None
        purch_col = None
        group_col = None
        
        for col in df.columns:
            if 'revenue' in col.lower() or 'rev' in col.lower():
                rev_col = col
            if 'purchase' in col.lower() or 'items' in col.lower():
                purch_col = col
            if 'group' in col.lower() or 'assignment' in col.lower():
                group_col = col
        
        if not rev_col:
            print("  ❌ Could not find revenue column")
            return
        
        print(f"\n  Revenue column: {rev_col}")
        if purch_col:
            print(f"  Purchase column: {purch_col}")
        if group_col:
            print(f"  Group column: {group_col}")
        
        # Calculate totals by group
        if group_col:
            group_totals = df.groupby(group_col).agg({
                rev_col: 'sum'
            }).reset_index()
            if purch_col:
                group_totals_purch = df.groupby(group_col)[purch_col].sum()
                print(f"\n  Revenue by group:")
                for _, row in group_totals.iterrows():
                    group = row[group_col]
                    rev = row[rev_col]
                    pct = (rev / df[rev_col].sum()) * 100
                    purch = group_totals_purch[group] if purch_col else 0
                    print(f"    {group}: ${rev:,.2f} ({pct:.2f}%) - {purch:,.0f} purchases")
        
        # Find top products by revenue
        df_sorted = df.sort_values(rev_col, ascending=False)
        total_revenue = df[rev_col].sum()
        
        print(f"\n  Top 10 products by revenue:")
        print(f"  {'Product Name':<50} {'Group':<10} {'Revenue':>15} {'% of Total':>12}")
        print(f"  {'-'*50} {'-'*10} {'-'*15} {'-'*12}")
        
        top_products = []
        for idx, row in df_sorted.head(10).iterrows():
            product_name = str(row.get('Product', row.get('product', 'Unknown')))[:48]
            group = row.get(group_col, 'Unknown') if group_col else 'N/A'
            revenue = row[rev_col]
            pct = (revenue / total_revenue) * 100
            top_products.append({
                'product': product_name,
                'group': group,
                'revenue': revenue,
                'pct': pct
            })
            print(f"  {product_name:<50} {str(group):<10} ${revenue:>14,.2f} {pct:>11.2f}%")
        
        # Calculate imbalance
        if group_col:
            control_rev = df[df[group_col].str.contains('Control', case=False, na=False)][rev_col].sum()
            test_rev = df[df[group_col].str.contains('Test', case=False, na=False)][rev_col].sum()
            
            if control_rev + test_rev > 0:
                control_pct = (control_rev / (control_rev + test_rev)) * 100
                test_pct = (test_rev / (control_rev + test_rev)) * 100
                imbalance = abs(control_pct - test_pct)
                
                print(f"\n  📊 BALANCE ANALYSIS:")
                print(f"    Control: ${control_rev:,.2f} ({control_pct:.2f}%)")
                print(f"    Test:    ${test_rev:,.2f} ({test_pct:.2f}%)")
                print(f"    Difference: {imbalance:.2f} percentage points")
        
        # Identify potential outliers
        print(f"\n  🔍 OUTLIER ANALYSIS:")
        
        # Products that represent >5% of total revenue
        threshold_5pct = total_revenue * 0.05
        outliers_5pct = df[df[rev_col] >= threshold_5pct].copy()
        
        if len(outliers_5pct) > 0:
            print(f"\n    Products representing >5% of total revenue:")
            for idx, row in outliers_5pct.iterrows():
                product_name = str(row.get('Product', row.get('product', 'Unknown')))
                group = row.get(group_col, 'Unknown') if group_col else 'N/A'
                revenue = row[rev_col]
                pct = (revenue / total_revenue) * 100
                print(f"      • {product_name[:60]}")
                print(f"        Group: {group}, Revenue: ${revenue:,.2f} ({pct:.2f}%)")
        
        # Check for products with suspicious names (like test products)
        suspicious_keywords = ['test', 'payment', 'custom', 'dollar', 'request', 'sample', 'demo']
        suspicious_products = []
        product_col = 'Product' if 'Product' in df.columns else ('product' if 'product' in df.columns else df.columns[0])
        
        for idx, row in df.iterrows():
            product_name = str(row.get(product_col, '')).lower()
            for keyword in suspicious_keywords:
                if keyword in product_name:
                    suspicious_products.append({
                        'product': row.get(product_col, 'Unknown'),
                        'revenue': row[rev_col],
                        'group': row.get(group_col, 'Unknown') if group_col else 'N/A'
                    })
                    break
        
        if suspicious_products:
            print(f"\n    ⚠️  Products with suspicious names (possible test/internal products):")
            for prod in suspicious_products:
                pct = (prod['revenue'] / total_revenue) * 100
                print(f"      • {prod['product'][:60]}")
                print(f"        Group: {prod['group']}, Revenue: ${prod['revenue']:,.2f} ({pct:.2f}%)")
        
        # Calculate what balance would be if we exclude top outliers
        if len(outliers_5pct) > 0 and group_col:
            print(f"\n  💡 REMOVAL SIMULATION:")
            for num_to_remove in [1, 2, 3]:
                if num_to_remove <= len(outliers_5pct):
                    top_n = outliers_5pct.nlargest(num_to_remove, rev_col)
                    products_to_remove = top_n[product_col].tolist()
                    
                    df_filtered = df[~df[product_col].isin(products_to_remove)].copy()
                    
                    control_rev_filt = df_filtered[df_filtered[group_col].str.contains('Control', case=False, na=False)][rev_col].sum()
                    test_rev_filt = df_filtered[df_filtered[group_col].str.contains('Test', case=False, na=False)][rev_col].sum()
                    
                    if control_rev_filt + test_rev_filt > 0:
                        control_pct_filt = (control_rev_filt / (control_rev_filt + test_rev_filt)) * 100
                        test_pct_filt = (test_rev_filt / (control_rev_filt + test_rev_filt)) * 100
                        imbalance_filt = abs(control_pct_filt - test_pct_filt)
                        balance_score_filt = 100 - imbalance_filt
                        
                        print(f"\n    If we remove top {num_to_remove} outlier(s):")
                        for prod_name in products_to_remove:
                            print(f"      - {prod_name[:60]}")
                        print(f"      → New balance: {balance_score_filt:.2f}%")
                        print(f"      → Control: {control_pct_filt:.2f}%, Test: {test_pct_filt:.2f}%")
        
        print("\n" + "="*80)
        
    except Exception as e:
        print(f"\n❌ Error analyzing {client_name}: {e}")
        import traceback
        traceback.print_exc()

# Main execution
if __name__ == "__main__":
    base_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython")
    
    # Revo
    revo_csv = base_dir / "REVO_report" / "csvs" / "REVO_PRODUCT_SPLIT_20251104.csv"
    if revo_csv.exists():
        diagnose_client("REVO", revo_csv)
    else:
        print(f"❌ Revo CSV not found: {revo_csv}")
    
    # MojoMotoSport
    mojo_csv = base_dir / "MOJOMOTOSPORT_report" / "csvs" / "MOJOMOTOSPORT_PRODUCT_SPLIT_20251104.csv"
    if mojo_csv.exists():
        diagnose_client("MOJOMOTOSPORT", mojo_csv)
    else:
        print(f"❌ MojoMotoSport CSV not found: {mojo_csv}")
    
    print("\n✅ Diagnostic complete!")




























