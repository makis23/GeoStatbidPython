##############################################################################
# DIAGNOSTIC SCRIPT FOR LOW BALANCE CLIENTS
# Identifies outliers causing poor split balance
##############################################################################

import pandas as pd
import numpy as np
import os

def diagnose_client(client_name, csv_path):
    """Diagnose a client's split data for balance issues"""
    
    print("\n" + "="*100)
    print(f"DIAGNOSING: {client_name}")
    print("="*100)
    
    # Load split data
    df = pd.read_csv(csv_path)
    
    print(f"\nTotal Products: {len(df):,}")
    print(f"Total Revenue: ${df['Revenue'].sum():,.2f}")
    print(f"Total Purchases: {df['Purchases'].sum():,.2f}")
    
    # Calculate group statistics
    control = df[df['Group'] == 'Control Group']
    test = df[df['Group'] == 'Test Group 1']
    
    control_revenue = control['Revenue'].sum()
    test_revenue = test['Revenue'].sum()
    total_revenue = control_revenue + test_revenue
    
    control_purchases = control['Purchases'].sum()
    test_purchases = test['Purchases'].sum()
    total_purchases = control_purchases + test_purchases
    
    revenue_diff = abs(control_revenue - test_revenue) / total_revenue * 100
    purch_diff = abs(control_purchases - test_purchases) / total_purchases * 100
    balance_score = 100 - ((revenue_diff + purch_diff) / 2)
    
    print(f"\nBalance Metrics:")
    print(f"  Revenue Difference: {revenue_diff:.2f}%")
    print(f"  Purchase Difference: {purch_diff:.2f}%")
    print(f"  Balance Score: {balance_score:.2f}%")
    
    # Identify outliers
    print(f"\n{'='*100}")
    print("OUTLIER ANALYSIS")
    print("="*100)
    
    # Top 10 products by revenue
    print("\nTop 10 Products by Revenue:")
    print("-" * 100)
    top_revenue = df.nlargest(10, 'Revenue')[['Product', 'Revenue', 'Purchases', 'Group']]
    for idx, row in top_revenue.iterrows():
        pct_revenue = (row['Revenue'] / total_revenue) * 100
        print(f"{row['Product'][:60]:60s} | ${row['Revenue']:>15,.2f} ({pct_revenue:5.2f}%) | {row['Purchases']:>10,.0f} | {row['Group']}")
    
    # Check for single product dominance
    top_product_revenue = df.nlargest(1, 'Revenue')['Revenue'].values[0]
    top_product_pct = (top_product_revenue / total_revenue) * 100
    
    if top_product_pct > 10:
        print(f"\n⚠️  WARNING: Top product represents {top_product_pct:.1f}% of total revenue!")
        print(f"   This is likely causing the imbalance.")
    
    # Top 10 products by purchases
    print("\n\nTop 10 Products by Purchases:")
    print("-" * 100)
    top_purchases = df.nlargest(10, 'Purchases')[['Product', 'Revenue', 'Purchases', 'Group']]
    for idx, row in top_purchases.iterrows():
        pct_purchases = (row['Purchases'] / total_purchases) * 100
        print(f"{row['Product'][:60]:60s} | ${row['Revenue']:>15,.2f} | {row['Purchases']:>10,.0f} ({pct_purchases:5.2f}%) | {row['Group']}")
    
    # Check for purchase outliers
    top_product_purchases = df.nlargest(1, 'Purchases')['Purchases'].values[0]
    top_product_purch_pct = (top_product_purchases / total_purchases) * 100
    
    if top_product_purch_pct > 10:
        print(f"\n⚠️  WARNING: Top product represents {top_product_purch_pct:.1f}% of total purchases!")
        print(f"   This is likely causing the imbalance.")
    
    # Group distribution
    print(f"\n{'='*100}")
    print("GROUP DISTRIBUTION")
    print("="*100)
    
    print(f"\nControl Group:")
    print(f"  Products: {len(control):,}")
    print(f"  Revenue: ${control_revenue:,.2f} ({control_revenue/total_revenue*100:.2f}%)")
    print(f"  Purchases: {control_purchases:,.0f} ({control_purchases/total_purchases*100:.2f}%)")
    
    print(f"\nTest Group:")
    print(f"  Products: {len(test):,}")
    print(f"  Revenue: ${test_revenue:,.2f} ({test_revenue/total_revenue*100:.2f}%)")
    print(f"  Purchases: {test_purchases:,.0f} ({test_purchases/total_purchases*100:.2f}%)")
    
    # Revenue distribution stats
    print(f"\n{'='*100}")
    print("REVENUE DISTRIBUTION STATISTICS")
    print("="*100)
    print(f"\nMean Revenue per Product: ${df['Revenue'].mean():,.2f}")
    print(f"Median Revenue per Product: ${df['Revenue'].median():,.2f}")
    print(f"Std Deviation: ${df['Revenue'].std():,.2f}")
    print(f"Max Revenue: ${df['Revenue'].max():,.2f}")
    print(f"Min Revenue (non-zero): ${df[df['Revenue']>0]['Revenue'].min():,.2f}")
    
    # Products with zero revenue
    zero_revenue = df[df['Revenue'] == 0]
    print(f"\nProducts with $0 revenue: {len(zero_revenue):,} ({len(zero_revenue)/len(df)*100:.1f}%)")
    
    # Check for suspicious product names
    print(f"\n{'='*100}")
    print("SUSPICIOUS PRODUCT NAMES")
    print("="*100)
    suspicious_keywords = ['request payment', 'customization', 'test', 'placeholder', 'not set', 'unknown']
    for keyword in suspicious_keywords:
        matches = df[df['Product'].str.lower().str.contains(keyword, na=False)]
        if len(matches) > 0:
            print(f"\n⚠️  Products containing '{keyword}': {len(matches)}")
            for idx, row in matches.head(5).iterrows():
                print(f"  - {row['Product']:70s} | ${row['Revenue']:>15,.2f} | {row['Purchases']:>10,.0f} | {row['Group']}")
    
    # Recommendations
    print(f"\n{'='*100}")
    print("RECOMMENDATIONS")
    print("="*100)
    
    if top_product_pct > 10:
        print(f"\n1. CRITICAL: Remove or correct the outlier product '{df.nlargest(1, 'Revenue')['Product'].values[0]}'")
        print(f"   It represents {top_product_pct:.1f}% of total revenue.")
    
    if top_product_purch_pct > 10:
        print(f"\n2. CRITICAL: Check the purchase data for '{df.nlargest(1, 'Purchases')['Product'].values[0]}'")
        print(f"   It has an unusually high purchase count: {top_product_purchases:,.0f}")
    
    if balance_score < 90:
        print(f"\n3. Consider regenerating the split after cleaning the data.")
        print(f"   Current balance score: {balance_score:.2f}% (target: >90%)")
    else:
        print(f"\n✓ Balance score acceptable ({balance_score:.2f}%)")
    
    return balance_score

##############################################################################
# MAIN EXECUTION
##############################################################################

print("\n" + "="*100)
print("LOW BALANCE CLIENT DIAGNOSTIC ANALYSIS")
print("="*100)

# Diagnose Grovemade
groved_csv = r"C:\Users\User\Documents\GeoStatbidPython\GROVEMADE_report\csvs\GROVEMADE_PRODUCT_SPLIT_20251103.csv"
groved_score = diagnose_client("Grovemade", groved_csv)

# Diagnose Weaver Equine
weaver_csv = r"C:\Users\User\Documents\GeoStatbidPython\WEAVEREQUINE_report\csvs\WEAVEREQUINE_PRODUCT_SPLIT_20251103.csv"
weaver_score = diagnose_client("Weaver Equine", weaver_csv)

# Summary
print("\n\n" + "="*100)
print("SUMMARY")
print("="*100)
print(f"\nGrovemade Balance Score: {groved_score:.2f}%")
print(f"Weaver Equine Balance Score: {weaver_score:.2f}%")
print(f"\nBoth clients need data cleaning before regenerating splits.")
































