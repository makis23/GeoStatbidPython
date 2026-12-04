import pickle, pandas as pd, os

path = r"C:\Users\User\Documents\GeoStatbidPython\allclients_cache\BaseballMonkey_6153786_8050129282_ga4_data.pkl"
with open(path, "rb") as f:
    data = pickle.load(f)

print("Type:", type(data))
if isinstance(data, pd.DataFrame):
    print("Shape:", data.shape)
    print("Columns:", list(data.columns))
    print(data.dtypes.to_string())
    print("\nHead:")
    print(data.head(5).to_string())
elif isinstance(data, dict):
    print("Keys:", list(data.keys()))
    for k, v in data.items():
        print(k, type(v), getattr(v, "shape", ""))
        if isinstance(v, pd.DataFrame):
            print("  cols:", list(v.columns))
