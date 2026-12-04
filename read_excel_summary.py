import pandas as pd

file_path = r'HockeyMonkey_GoogleAds_All_Dimensions_Metrics_20251119_215637.xlsx'

xls = pd.ExcelFile(file_path)

with open('excel_summary.txt', 'w', encoding='utf-8') as f:
    f.write("="*80 + "\n")
    f.write("SHEETS FOUND:\n")
    f.write("="*80 + "\n")
    for sheet in xls.sheet_names:
        f.write(f"  - {sheet}\n")
    
    f.write("\n" + "="*80 + "\n")
    f.write("ALL FIELDS SHEET:\n")
    f.write("="*80 + "\n")
    df_all = pd.read_excel(xls, 'All Fields')
    f.write(df_all.to_string())
    f.write(f"\n\nTotal: {len(df_all)} fields\n")
    
    f.write("\n" + "="*80 + "\n")
    f.write("DIMENSIONS SHEET:\n")
    f.write("="*80 + "\n")
    df_dim = pd.read_excel(xls, 'Dimensions')
    f.write(df_dim.to_string())
    f.write(f"\n\nTotal: {len(df_dim)} dimensions\n")
    
    f.write("\n" + "="*80 + "\n")
    f.write("METRICS SHEET:\n")
    f.write("="*80 + "\n")
    df_met = pd.read_excel(xls, 'Metrics')
    f.write(df_met.to_string())
    f.write(f"\n\nTotal: {len(df_met)} metrics\n")
    
    f.write("\n" + "="*80 + "\n")
    f.write("SUMMARY SHEET:\n")
    f.write("="*80 + "\n")
    try:
        df_sum = pd.read_excel(xls, 'Summary')
        f.write(df_sum.to_string())
    except:
        f.write("No Summary sheet\n")
    
    f.write("\n" + "="*80 + "\n")
    f.write("RESOURCE SHEETS:\n")
    f.write("="*80 + "\n")
    for sheet in xls.sheet_names:
        if sheet.startswith('Resource-'):
            df = pd.read_excel(xls, sheet)
            f.write(f"\n{sheet} ({len(df)} fields):\n")
            f.write(df.to_string())
            f.write("\n")

print("Summary written to excel_summary.txt")




