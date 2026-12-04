"""
Check which clients have cached Google Ads data that exists and is non-empty.
Run: python check_googleads_cache.py       (loads each file, verifies DataFrame and row count)
Run: python check_googleads_cache.py --quick   (only list files by client, no load; fast)
"""
import pickle
import sys
from pathlib import Path
import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "cache"
if not CACHE_DIR.exists():
    print(f"Cache dir not found: {CACHE_DIR}")
    sys.exit(1)

# All pkl files whose name contains "googleads" (standard naming: Client_googleads_...)
files = sorted(CACHE_DIR.glob("*googleads*.pkl"))
print(f"Found {len(files)} Google Ads cache file(s).\n")

# Parse client from filename: prefix before "_googleads"
def client_from_path(p: Path) -> str:
    name = p.stem  # no .pkl
    if "_googleads_" in name:
        return name.split("_googleads_")[0].replace("_", " ")
    if name.endswith("_googleads_data"):
        return name.replace("_googleads_data", "").replace("_", " ")
    return name

def customer_id_from_path(p: Path) -> str:
    rest = p.stem
    if "_googleads_" in rest:
        rest = rest.split("_googleads_", 1)[1]
        parts = rest.split("_")
        return parts[0] if parts else "?"
    return "?"

quick = "--quick" in sys.argv
if quick:
    # Group by (client, customer_id), show one file per group and size (no load)
    by_key = {}
    for path in files:
        client = client_from_path(path)
        cid = customer_id_from_path(path)
        key = (client, cid)
        size_mb = path.stat().st_size / (1024 * 1024)
        if key not in by_key or size_mb > by_key[key][1]:
            by_key[key] = (path.name, size_mb)
    print("Clients with Google Ads cache files (--quick: file size only, not verified non-empty):")
    print("-" * 80)
    for (client, cid), (fname, size_mb) in sorted(by_key.items(), key=lambda x: (-x[1][1], x[0][0])):
        print(f"  {client:35}  customer_id={cid:12}  size={size_mb:>8.1f} MB  {fname[:45]}")
    print("\nUnique clients:", ", ".join(sorted(set(k[0] for k in by_key))))
    sys.exit(0)

# Full run: load each file and check non-empty DataFrame
results = []
for i, path in enumerate(files):
    client_label = client_from_path(path)
    customer_id = customer_id_from_path(path)
    try:
        with open(path, "rb") as f:
            data = pickle.load(f)
        if isinstance(data, pd.DataFrame):
            n = len(data)
            results.append((client_label, customer_id, path.name, n, "OK" if n > 0 else "empty"))
        else:
            results.append((client_label, customer_id, path.name, 0, f"not DataFrame ({type(data).__name__})"))
    except Exception as e:
        results.append((client_label, customer_id, path.name, 0, f"error: {e}"))
    if (i + 1) % 10 == 0:
        print(f"  Loaded {i + 1}/{len(files)} ...")

# Group by client: keep best (non-empty, max rows)
by_client = {}
for client, cid, fname, rows, status in results:
    key = (client, cid)
    if key not in by_client or (status == "OK" and rows > by_client[key][2]):
        by_client[key] = (fname, rows, status)

# Report: clients with at least one non-empty cache
non_empty = [(k[0], k[1], v[0], v[1], v[2]) for k, v in by_client.items() if v[2] == "OK" and v[1] > 0]
non_empty.sort(key=lambda x: (-x[3], x[0]))

print("\nClients with NON-EMPTY cached Google Ads data (verified by loading):")
print("-" * 80)
for client, customer_id, fname, rows, _ in non_empty:
    print(f"  {client:35}  customer_id={customer_id:12}  rows={rows:>12,}  file={fname[:50]}")

clients_with_data = sorted(set(c[0] for c in non_empty))
print()
print("Unique clients (with at least one non-empty Ads cache):")
print("  " + ", ".join(clients_with_data))

# Dungarees check
if not any(c[0] == "Dungarees" for c in non_empty):
    print()
    print("  Note: Dungarees has no non-empty Google Ads cache in this folder.")
