"""Read and summarize all results across all clients."""

import os
import re
from pathlib import Path
from datetime import datetime

results_dir = Path(r"C:\Users\User\Documents\GeoStatbidPython\results")
output_file = Path(r"C:\Users\User\Documents\GeoStatbidPython\ALL_CLIENTS_COMPREHENSIVE_RESULTS.md")

clients_data = []

for client_dir in sorted(results_dir.iterdir()):
    if not client_dir.is_dir():
        continue
    
    client_name = client_dir.name
    client_data = {
        "name": client_name,
        "folder1": {},
        "folder2": {},
        "folder3": {},
        "folder4_product": {},
        "folder4_campaign": {},
        "folder5": {},
        "folder6": {}
    }
    
    # Folder 1: COS
    folder1_path = client_dir / "FOLDER1_COS"
    if folder1_path.exists():
        cos_files = list(folder1_path.glob("*_COS_Summary_*.txt"))
        if cos_files:
            latest = max(cos_files, key=lambda x: x.stat().st_mtime)
            with open(latest, 'r', encoding='utf-8') as f:
                content = f.read()
                if "Total Campaigns Analyzed:" in content:
                    match = re.search(r"Total Campaigns Analyzed: (\d+)", content)
                    if match:
                        client_data["folder1"]["campaigns"] = int(match.group(1))
                if "Overall ROI:" in content:
                    match = re.search(r"Overall ROI: ([\d.]+)%", content)
                    if match:
                        client_data["folder1"]["roi"] = float(match.group(1))
    
    # Folder 3: ML
    folder3_path = client_dir / "FOLDER3_ML"
    if folder3_path.exists():
        ml_files = list(folder3_path.glob("*_ML_Summary_Product_*.txt"))
        if ml_files:
            latest = max(ml_files, key=lambda x: x.stat().st_mtime)
            with open(latest, 'r', encoding='utf-8') as f:
                content = f.read()
                match = re.search(r"Total Products: ([\d,]+)", content)
                if match:
                    client_data["folder3"]["products"] = int(match.group(1).replace(',', ''))
                
                # Conversions CV R²
                match = re.search(r"MODEL RESULTS: CONVERSIONS.*?Random Forest:.*?CV R² \(mean\): ([-\d.]+)", content, re.DOTALL)
                if match:
                    client_data["folder3"]["conv_cv_r2"] = float(match.group(1))
                
                # Revenue CV R²
                match = re.search(r"MODEL RESULTS: REVENUE.*?Random Forest:.*?CV R² \(mean\): ([-\d.]+)", content, re.DOTALL)
                if match:
                    client_data["folder3"]["rev_cv_r2"] = float(match.group(1))
    
    # Folder 4: ROI Product
    folder4_path = client_dir / "FOLDER4_ROI"
    if folder4_path.exists():
        prod_files = list(folder4_path.glob("*_ROI_Summary_Product_*.txt"))
        if prod_files:
            latest = max(prod_files, key=lambda x: x.stat().st_mtime)
            with open(latest, 'r', encoding='utf-8') as f:
                content = f.read()
                match = re.search(r"Total Products Analyzed: ([\d,]+)", content)
                if match:
                    client_data["folder4_product"]["products"] = int(match.group(1).replace(',', ''))
                
                match = re.search(r"Total Cost: \$([\d,]+\.\d+)", content)
                if match:
                    client_data["folder4_product"]["cost"] = float(match.group(1).replace(',', ''))
                
                match = re.search(r"Total Revenue: \$([\d,]+\.\d+)", content)
                if match:
                    client_data["folder4_product"]["revenue"] = float(match.group(1).replace(',', ''))
                
                match = re.search(r"Overall ROI: ([\d.]+)%", content)
                if match:
                    client_data["folder4_product"]["roi"] = float(match.group(1))
                
                match = re.search(r"Worth Fixing.*?(\d+) products", content)
                if match:
                    client_data["folder4_product"]["overspenders_fix"] = int(match.group(1))
                
                match = re.search(r"Total Potential Savings: \$([\d,]+\.\d+)", content)
                if match:
                    client_data["folder4_product"]["overspenders_savings"] = float(match.group(1).replace(',', ''))
                
                match = re.search(r"Worth Investing.*?(\d+) products", content)
                if match:
                    client_data["folder4_product"]["underspenders_invest"] = int(match.group(1))
                
                match = re.search(r"Total Additional Revenue: \$([\d,]+\.\d+)", content)
                if match:
                    client_data["folder4_product"]["underspenders_revenue"] = float(match.group(1).replace(',', ''))
        
        # Folder 4: ROI Campaign
        camp_files = list(folder4_path.glob("*_ROI_Summary_Campaign_*.txt"))
        if camp_files:
            latest = max(camp_files, key=lambda x: x.stat().st_mtime)
            with open(latest, 'r', encoding='utf-8') as f:
                content = f.read()
                match = re.search(r"Total Campaigns Analyzed: (\d+)", content)
                if match:
                    client_data["folder4_campaign"]["campaigns"] = int(match.group(1))
                
                match = re.search(r"Worth Fixing.*?(\d+) campaigns", content)
                if match:
                    client_data["folder4_campaign"]["overspenders_fix"] = int(match.group(1))
                else:
                    client_data["folder4_campaign"]["overspenders_fix"] = 0
                
                match = re.search(r"Worth Investing.*?(\d+) campaigns", content)
                if match:
                    client_data["folder4_campaign"]["underspenders_invest"] = int(match.group(1))
                else:
                    client_data["folder4_campaign"]["underspenders_invest"] = 0
    
    clients_data.append(client_data)

# Generate comprehensive report
with open(output_file, 'w', encoding='utf-8') as f:
    f.write("# All Clients - Comprehensive Results Analysis\n")
    f.write(f"**Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}**\n\n")
    f.write("=" * 80 + "\n\n")
    
    # Summary Statistics
    f.write("## 📊 SUMMARY STATISTICS\n\n")
    
    total_clients = len([c for c in clients_data if c["folder4_product"]])
    f.write(f"**Total Clients with Results:** {total_clients}\n\n")
    
    # Clients with campaign-level opportunities
    clients_with_campaigns = [c for c in clients_data 
                             if c["folder4_campaign"].get("overspenders_fix", 0) > 0 
                             or c["folder4_campaign"].get("underspenders_invest", 0) > 0]
    f.write(f"**Clients with Campaign-Level Opportunities:** {len(clients_with_campaigns)}\n")
    for c in clients_with_campaigns:
        f.write(f"  - {c['name']}: {c['folder4_campaign'].get('overspenders_fix', 0)} overspenders, "
                f"{c['folder4_campaign'].get('underspenders_invest', 0)} underspenders\n")
    f.write("\n")
    
    # Top opportunities
    f.write("## 🎯 TOP OPPORTUNITIES\n\n")
    
    # Top overspenders (product level)
    top_overspenders = sorted([c for c in clients_data if c["folder4_product"].get("overspenders_savings", 0) > 0],
                              key=lambda x: x["folder4_product"].get("overspenders_savings", 0), reverse=True)[:10]
    f.write("### Top 10 Clients by Overspender Savings (Product Level):\n\n")
    for i, c in enumerate(top_overspenders, 1):
        savings = c["folder4_product"].get("overspenders_savings", 0)
        count = c["folder4_product"].get("overspenders_fix", 0)
        f.write(f"{i}. **{c['name']}**: ${savings:,.2f} savings from {count:,} products\n")
    f.write("\n")
    
    # Top underspenders (product level)
    top_underspenders = sorted([c for c in clients_data if c["folder4_product"].get("underspenders_revenue", 0) > 0],
                              key=lambda x: x["folder4_product"].get("underspenders_revenue", 0), reverse=True)[:10]
    f.write("### Top 10 Clients by Underspender Revenue (Product Level):\n\n")
    for i, c in enumerate(top_underspenders, 1):
        revenue = c["folder4_product"].get("underspenders_revenue", 0)
        count = c["folder4_product"].get("underspenders_invest", 0)
        f.write(f"{i}. **{c['name']}**: ${revenue:,.2f} revenue from {count:,} products\n")
    f.write("\n")
    
    # Model Performance
    f.write("## 🤖 MODEL PERFORMANCE (Folder 3)\n\n")
    f.write("### Clients with Positive CV R² (Good Generalization):\n\n")
    good_models = [c for c in clients_data 
                  if c["folder3"].get("conv_cv_r2", -999) > 0 or c["folder3"].get("rev_cv_r2", -999) > 0]
    for c in good_models:
        conv_cv = c["folder3"].get("conv_cv_r2", "N/A")
        rev_cv = c["folder3"].get("rev_cv_r2", "N/A")
        f.write(f"- **{c['name']}**: Conv CV R²={conv_cv}, Rev CV R²={rev_cv}\n")
    f.write("\n")
    
    f.write("### Clients with Negative CV R² (Needs Improvement):\n\n")
    bad_models = [c for c in clients_data 
                 if c["folder3"].get("conv_cv_r2", 0) < 0 or c["folder3"].get("rev_cv_r2", 0) < 0]
    for c in bad_models:
        conv_cv = c["folder3"].get("conv_cv_r2", "N/A")
        rev_cv = c["folder3"].get("rev_cv_r2", "N/A")
        f.write(f"- **{c['name']}**: Conv CV R²={conv_cv}, Rev CV R²={rev_cv}\n")
    f.write("\n")
    
    # Detailed Client-by-Client Breakdown
    f.write("## 📋 DETAILED CLIENT BREAKDOWN\n\n")
    
    for client in sorted(clients_data, key=lambda x: x["name"]):
        if not client["folder4_product"]:
            continue
        
        f.write(f"### {client['name']}\n\n")
        
        # Folder 3: ML
        if client["folder3"]:
            f.write("**Folder 3 (ML Analysis):**\n")
            if "products" in client["folder3"]:
                f.write(f"  - Products: {client['folder3']['products']:,}\n")
            if "conv_cv_r2" in client["folder3"]:
                f.write(f"  - Conversions CV R²: {client['folder3']['conv_cv_r2']:.4f}\n")
            if "rev_cv_r2" in client["folder3"]:
                f.write(f"  - Revenue CV R²: {client['folder3']['rev_cv_r2']:.4f}\n")
            f.write("\n")
        
        # Folder 4: Product
        if client["folder4_product"]:
            f.write("**Folder 4 (ROI Analysis - Product Level):**\n")
            if "products" in client["folder4_product"]:
                f.write(f"  - Products: {client['folder4_product']['products']:,}\n")
            if "roi" in client["folder4_product"]:
                f.write(f"  - Overall ROI: {client['folder4_product']['roi']:.2f}%\n")
            if "overspenders_fix" in client["folder4_product"]:
                savings = client["folder4_product"].get("overspenders_savings", 0)
                f.write(f"  - Overspenders Worth Fixing: {client['folder4_product']['overspenders_fix']:,} products (${savings:,.2f} savings)\n")
            if "underspenders_invest" in client["folder4_product"]:
                revenue = client["folder4_product"].get("underspenders_revenue", 0)
                f.write(f"  - Underspenders Worth Investing: {client['folder4_product']['underspenders_invest']:,} products (${revenue:,.2f} revenue)\n")
            f.write("\n")
        
        # Folder 4: Campaign
        if client["folder4_campaign"]:
            f.write("**Folder 4 (ROI Analysis - Campaign Level):**\n")
            if "campaigns" in client["folder4_campaign"]:
                f.write(f"  - Campaigns: {client['folder4_campaign']['campaigns']}\n")
            overs_fix = client["folder4_campaign"].get("overspenders_fix", 0)
            unders_inv = client["folder4_campaign"].get("underspenders_invest", 0)
            f.write(f"  - Overspenders Worth Fixing: {overs_fix} campaigns\n")
            f.write(f"  - Underspenders Worth Investing: {unders_inv} campaigns\n")
            if overs_fix == 0 and unders_inv == 0:
                f.write("  - ⚠️ **NO CAMPAIGN-LEVEL OPPORTUNITIES** (all campaigns hit StatBid thresholds or growth caps)\n")
            f.write("\n")
        
        f.write("---\n\n")

print(f"Comprehensive report generated: {output_file}")





