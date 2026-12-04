"""Compare cached (live) data with EDA report snapshots. Run from GeoStatbidPython dir."""
import pickle
from pathlib import Path
import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"

# EDA report stats (from EDA_5Clients_Reports) — range 2025-07-30 to 2026-02-01
EDA_STATS = {
    "BaseballMonkey": {"gmc": (26047, 39), "googleads": (2300986, 9), "ga4": (9461, 4)},
    "LacrosseMonkey": {"gmc": (10171, 39), "googleads": (993064, 9), "ga4": (10002, 4)},
    "GoalieMonkey": {"gmc": (18758, 43), "googleads": (2189977, 9), "ga4": (18513, 4)},
    "HockeyMonkey": {"gmc": (28914, 42), "googleads": (3900349, 9), "ga4": (49699, 4)},
    "HockeyMonkey CA": {"gmc": (18574, 40), "googleads": (2001522, 9), "ga4": (7354, 4)},
}

# Cache label variants (script uses "HockeyMonkey CA", cache may use HockeyMonkey_CA or HockeyMonkeyCA)
CACHE_LABELS = {
    "BaseballMonkey": "BaseballMonkey",
    "LacrosseMonkey": "LacrosseMonkey",
    "GoalieMonkey": "GoalieMonkey",
    "HockeyMonkey": "HockeyMonkey",
    "HockeyMonkey CA": "HockeyMonkey_CA",  # try both
}

def load_pkl(pattern: str):
    files = list(CACHE_DIR.glob(pattern))
    if not files:
        return None, None
    # prefer most recent by mtime
    f = max(files, key=lambda p: p.stat().st_mtime)
    try:
        with open(f, "rb") as fp:
            return pickle.load(fp), f.name
    except Exception as e:
        return None, str(e)

def main():
    print("=" * 80)
    print("LIVE (CACHE) vs EDA REPORT COMPARISON")
    print("EDA reports: date range 2025-07-30 to 2026-02-01")
    print("=" * 80)

    for client, eda in EDA_STATS.items():
        safe = client.replace(" ", "_")
        print(f"\n--- {client} ---")

        # GMC
        gmc_patterns = [f"{safe}_gmc_products_*.pkl"]
        if " " in client:
            gmc_patterns.append(f"{client.replace(' ', '')}_gmc_*.pkl")
        gmc_df, gmc_src = None, None
        for pat in gmc_patterns:
            gmc_df, gmc_src = load_pkl(pat)
            if gmc_df is not None:
                break
        if gmc_df is not None and isinstance(gmc_df, pd.DataFrame):
            live_gmc = (len(gmc_df), len(gmc_df.columns))
            match = "OK" if live_gmc == eda["gmc"] else "DIFF"
            print(f"  GMC:        live {live_gmc[0]:,} rows, {live_gmc[1]} cols  |  EDA {eda['gmc'][0]:,} rows, {eda['gmc'][1]} cols  [{match}]")
            if live_gmc != eda["gmc"]:
                print(f"             delta rows: {live_gmc[0] - eda['gmc'][0]:+,}, cols: {live_gmc[1] - eda['gmc'][1]:+}")
            print(f"             cache: {gmc_src}")
        else:
            print(f"  GMC:        no cache (or error: {gmc_src})")

        # Google Ads — pick one that overlaps EDA range
        ads_files = list(CACHE_DIR.glob(f"{safe}_googleads_*.pkl"))
        if not ads_files and "HockeyMonkey_CA" in client:
            ads_files = list(CACHE_DIR.glob("HockeyMonkeyCA_googleads_*.pkl"))
        if ads_files:
            f = max(ads_files, key=lambda p: p.stat().st_mtime)
            try:
                with open(f, "rb") as fp:
                    ads_df = pickle.load(fp)
                if isinstance(ads_df, pd.DataFrame):
                    live_ads = (len(ads_df), len(ads_df.columns))
                    match = "OK" if live_ads == eda["googleads"] else "DIFF"
                    print(f"  Google Ads: live {live_ads[0]:,} rows, {live_ads[1]} cols  |  EDA {eda['googleads'][0]:,} rows, {eda['googleads'][1]} cols  [{match}]")
                    if live_ads != eda["googleads"]:
                        print(f"             delta rows: {live_ads[0] - eda['googleads'][0]:+,}, cols: {live_ads[1] - eda['googleads'][1]:+}")
                    dc = [c for c in ads_df.columns if 'date' in c.lower() or c == 'Date']
                    if dc:
                        d = pd.to_datetime(ads_df[dc[0]], errors="coerce")
                        print(f"             live date range: {d.min()} to {d.max()}")
                    print(f"             cache: {f.name}")
            except Exception as e:
                print(f"  Google Ads: error loading {e}")
        else:
            print(f"  Google Ads: no cache")

        # GA4
        ga4_files = list(CACHE_DIR.glob(f"{safe}_ga4_product_*.pkl"))
        if not ga4_files and client == "HockeyMonkey CA":
            ga4_files = list(CACHE_DIR.glob("HockeyMonkeyCA_ga4*.pkl")) or list(CACHE_DIR.glob("HockeyMonkey_CA_ga4*.pkl"))
        if ga4_files:
            f = max(ga4_files, key=lambda p: p.stat().st_mtime)
            try:
                with open(f, "rb") as fp:
                    ga4_df = pickle.load(fp)
                if isinstance(ga4_df, pd.DataFrame):
                    live_ga4 = (len(ga4_df), len(ga4_df.columns))
                    match = "OK" if live_ga4 == eda["ga4"] else "DIFF"
                    print(f"  GA4:        live {live_ga4[0]:,} rows, {live_ga4[1]} cols  |  EDA {eda['ga4'][0]:,} rows, {eda['ga4'][1]} cols  [{match}]")
                    if live_ga4 != eda["ga4"]:
                        print(f"             delta rows: {live_ga4[0] - eda['ga4'][0]:+,}, cols: {live_ga4[1] - eda['ga4'][1]:+}")
                    if "Date" in ga4_df.columns:
                        d = pd.to_datetime(ga4_df["Date"], errors="coerce")
                        print(f"             live date range: {d.min()} to {d.max()}")
                    print(f"             cache: {f.name}")
            except Exception as e:
                print(f"  GA4:        error loading {e}")
        else:
            print(f"  GA4:        no cache")

    print("\n" + "=" * 80)
    print("SUMMARY: Differences come from (1) date range used when caching, (2) snapshot vs current")
    print("=" * 80)

if __name__ == "__main__":
    main()
