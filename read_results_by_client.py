# C:\Users\User\Documents\GeoStatbidPython\read_results_by_client.py
# Reads all product split results grouped by client, showing each website under its client.

from ab_testing_db import get_db_connection

conn = get_db_connection()
cur  = conn.cursor()

cur.execute("""
    SELECT
        cl.name AS client_name,
        w.name  AS website,
        g.composite_rmse,
        ctrl.baseline_revenue      AS ctrl_rev,
        tst.baseline_revenue       AS test_rev,
        ctrl.baseline_transactions AS ctrl_purch,
        tst.baseline_transactions  AS test_purch,
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = ctrl.id) AS ctrl_products,
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = tst.id)  AS test_products
    FROM ab_tests t
    JOIN websites w              ON w.id  = t.website_id
    JOIN clients  cl             ON cl.id = w.client_id
    JOIN ab_test_generations g   ON g.id  = t.launched_snapshot_id
    JOIN ab_test_groups ctrl     ON ctrl.generation_id = g.id AND ctrl.group_role = 'control'
    JOIN ab_test_groups tst      ON tst.generation_id  = g.id AND tst.group_role  = 'test'
    WHERE t.test_type = 'product'
    ORDER BY cl.name, (ctrl.baseline_revenue + tst.baseline_revenue) DESC
""")

rows = cur.fetchall()
cur.close()
conn.close()

# Group by client
from collections import defaultdict
by_client = defaultdict(list)
for row in rows:
    client_name, website, rmse, ctrl_rev, test_rev, ctrl_purch, test_purch, ctrl_p, test_p = row
    by_client[client_name].append({
        "website":     website,
        "rmse":        float(rmse or 0),
        "ctrl_rev":    float(ctrl_rev or 0),
        "test_rev":    float(test_rev or 0),
        "ctrl_purch":  int(ctrl_purch or 0),
        "test_purch":  int(test_purch or 0),
        "ctrl_p":      int(ctrl_p or 0),
        "test_p":      int(test_p or 0),
    })

print()
print("=" * 110)
print(f"  PRODUCT SPLIT RESULTS BY CLIENT  ({len(by_client)} clients, {len(rows)} websites)")
print("=" * 110)

total_ctrl_rev = 0
total_test_rev = 0

for client in sorted(by_client.keys()):
    sites = by_client[client]
    print()
    print(f"  CLIENT: {client}  ({len(sites)} website{'s' if len(sites) > 1 else ''})")
    print(f"  {'Website':<38}  {'RMSE':>8}  {'Ctrl$':>12}  {'Test$':>12}  {'Bal%':>6}  {'CtrP':>5}  {'TstP':>5}  Note")
    print(f"  {'-'*38}  {'-'*8}  {'-'*12}  {'-'*12}  {'-'*6}  {'-'*5}  {'-'*5}  {'-'*20}")

    for s in sites:
        total = s["ctrl_rev"] + s["test_rev"]
        bal   = (s["ctrl_rev"] / total * 100) if total > 0 else 0
        notes = []
        if s["rmse"] > 0.20:
            notes.append("VERY HIGH RMSE")
        elif s["rmse"] > 0.05:
            notes.append("HIGH RMSE")
        total_products = s["ctrl_p"] + s["test_p"]
        if total_products <= 2:
            notes.append("TOO FEW PRODUCTS")

        print(
            f"  {s['website']:<38}  {s['rmse']:>8.6f}  "
            f"${s['ctrl_rev']:>11,.0f}  ${s['test_rev']:>11,.0f}  "
            f"{bal:>5.1f}%  "
            f"{s['ctrl_p']:>5}  {s['test_p']:>5}  "
            f"{'  '.join(notes)}"
        )
        total_ctrl_rev += s["ctrl_rev"]
        total_test_rev += s["test_rev"]

print()
print("=" * 110)
print(f"  TOTAL REVENUE IN SPLITS:  Control ${total_ctrl_rev:,.0f}   Test ${total_test_rev:,.0f}")
print("=" * 110)
print()
