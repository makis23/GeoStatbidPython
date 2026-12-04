import pandas as pd

file_path = r'C:\Users\User\Documents\GeoStatbidPython\HockeyMonkey_GoogleAds_All_Dimensions_Metrics_20251119_215637.xlsx'

xls = pd.ExcelFile(file_path)
print("="*80)
print("SHEETS FOUND:")
print("="*80)
for sheet in xls.sheet_names:
    print(f"  - {sheet}")

print("\n" + "="*80)
print("ALL FIELDS SHEET:")
print("="*80)
df_all = pd.read_excel(xls, 'All Fields')
print(df_all.to_string())

print("\n" + "="*80)
print("DIMENSIONS SHEET:")
print("="*80)
df_dim = pd.read_excel(xls, 'Dimensions')
print(df_dim.to_string())

print("\n" + "="*80)
print("METRICS SHEET:")
print("="*80)
df_met = pd.read_excel(xls, 'Metrics')
print(df_met.to_string())

print("\n" + "="*80)
print("SUMMARY:")
print("="*80)
try:
    df_sum = pd.read_excel(xls, 'Summary')
    print(df_sum.to_string())
except:
    print("No Summary sheet")

print("\n" + "="*80)
print("RESOURCE SHEETS:")
print("="*80)
for sheet in xls.sheet_names:
    if sheet.startswith('Resource-'):
        print(f"\n{sheet}:")
        df = pd.read_excel(xls, sheet)
        print(df.to_string())




