"""
Quick investigation script to check what data is in the cached files
for LIMITED_FIELDS accounts.
"""

import pickle
import pandas as pd
from pathlib import Path

CACHE_DIR = Path("cache")

# Check GoalieMonkey
print("="*80)
print("GOALIEMONKEY (6278923025)")
print("="*80)

goalie_ads = CACHE_DIR / "GoalieMonkey_googleads_6278923025_2023-07-13_2026-01-28.pkl"
if goalie_ads.exists():
    with open(goalie_ads, 'rb') as f:
        df = pickle.load(f)
    print(f"\nGoogle Ads Cache:")
    print(f"  Rows: {len(df):,}")
    print(f"  Columns: {list(df.columns)[:10]}")
    if 'Cost (USD)' in df.columns:
        cost = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
        print(f"  Cost Total: ${cost.sum():,.2f}")
        print(f"  Cost Non-Zero: {(cost > 0).sum():,} / {len(df):,}")
    if 'Conversion Value (USD)' in df.columns:
        conv = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0)
        print(f"  Conversion Value Total: ${conv.sum():,.2f}")
        print(f"  Conversion Value Non-Zero: {(conv > 0).sum():,} / {len(df):,}")

goalie_joined = CACHE_DIR / "GoalieMonkey_joined_data.pkl"
if goalie_joined.exists():
    with open(goalie_joined, 'rb') as f:
        df = pickle.load(f)
    print(f"\nJoined Data Cache:")
    print(f"  Rows: {len(df):,}")
    if 'Cost (USD)' in df.columns:
        cost = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
        print(f"  Cost Total: ${cost.sum():,.2f}")
    if 'GA4 Revenue' in df.columns:
        ga4 = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0)
        print(f"  GA4 Revenue Total: ${ga4.sum():,.2f}")
        print(f"  GA4 Revenue Non-Zero: {(ga4 > 0).sum():,} / {len(df):,}")

# Check HockeyMonkey CA
print("\n" + "="*80)
print("HOCKEYMONKEY CA (7378211911)")
print("="*80)

hmca_ads = CACHE_DIR / "HockeyMonkey_CA_googleads_7378211911_2023-07-26_2026-01-28.pkl"
if hmca_ads.exists():
    with open(hmca_ads, 'rb') as f:
        df = pickle.load(f)
    print(f"\nGoogle Ads Cache:")
    print(f"  Rows: {len(df):,}")
    if 'Cost (USD)' in df.columns:
        cost = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
        print(f"  Cost Total: ${cost.sum():,.2f}")
        print(f"  Cost Non-Zero: {(cost > 0).sum():,} / {len(df):,}")
    if 'Conversion Value (USD)' in df.columns:
        conv = pd.to_numeric(df['Conversion Value (USD)'], errors='coerce').fillna(0)
        print(f"  Conversion Value Total: ${conv.sum():,.2f}")
        print(f"  Conversion Value Non-Zero: {(conv > 0).sum():,} / {len(df):,}")

hmca_joined = CACHE_DIR / "HockeyMonkeyCA_joined_data.pkl"
if hmca_joined.exists():
    with open(hmca_joined, 'rb') as f:
        df = pickle.load(f)
    print(f"\nJoined Data Cache:")
    print(f"  Rows: {len(df):,}")
    if 'Cost (USD)' in df.columns:
        cost = pd.to_numeric(df['Cost (USD)'], errors='coerce').fillna(0)
        print(f"  Cost Total: ${cost.sum():,.2f}")
    if 'GA4 Revenue' in df.columns:
        ga4 = pd.to_numeric(df['GA4 Revenue'], errors='coerce').fillna(0)
        print(f"  GA4 Revenue Total: ${ga4.sum():,.2f}")
        print(f"  GA4 Revenue Non-Zero: {(ga4 > 0).sum():,} / {len(df):,}")

print("\n" + "="*80)
print("KEY FINDINGS:")
print("="*80)
print("1. Check if Google Ads Cost is zero in cache")
print("2. Check if GA4 Revenue is available in joined data")
print("3. If GA4 Revenue exists but Cost is zero, we can't calculate Actual_COS")
print("4. Need to investigate why fallback mechanisms didn't work")
