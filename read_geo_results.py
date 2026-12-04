# C:\Users\User\Documents\GeoStatbidPython\read_geo_results.py
# Reads all geo split results grouped by client.

from ab_testing_db import get_db_connection
from collections import defaultdict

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
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = ctrl.id) AS ctrl_units,
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = tst.id)  AS test_units
    FROM ab_tests t
    JOIN websites w              ON w.id  = t.website_id
    JOIN clients  cl             ON cl.id = w.client_id
    JOIN ab_test_generations g   ON g.id  = t.launched_snapshot_id
    JOIN ab_test_groups ctrl     ON ctrl.generation_id = g.id AND ctrl.group_role = 'control'
    JOIN ab_test_groups tst      ON tst.generation_id  = g.id AND tst.group_role  = 'test'
    WHERE t.test_type = 'geo'
    ORDER BY cl.name, (ctrl.baseline_revenue + tst.baseline_revenue) DESC
""")

rows = cur.fetchall()
cur.close()
conn.close()

by_client = defaultdict(list)
for row in rows:
    client_name, website, rmse, ctrl_rev, test_rev, ctrl_purch, test_purch, ctrl_u, test_u = row
    by_client[client_name].append({
        "website":    website,
        "rmse":       float(rmse or 0),
        "ctrl_rev":   float(ctrl_rev or 0),
        "test_rev":   float(test_rev or 0),
        "ctrl_purch": int(ctrl_purch or 0),
        "test_purch": int(test_purch or 0),
        "ctrl_u":     int(ctrl_u or 0),
        "test_u":     int(test_u or 0),
    })

print()
print("=" * 105)
print(f"  GEO SPLIT RESULTS BY CLIENT  ({len(by_client)} clients, {len(rows)} websites)")
print("=" * 105)

total_ctrl_rev = 0
total_test_rev = 0
flagged = []

for client in sorted(by_client.keys()):
    sites = by_client[client]
    print()
    print(f"  CLIENT: {client}  ({len(sites)} website{'s' if len(sites) > 1 else ''})")
    print(f"  {'Website':<35}  {'RMSE':>8}  {'Ctrl$':>12}  {'Test$':>12}  {'Bal%':>6}  {'CStates':>7}  {'TStates':>7}  Note")
    print(f"  {'-'*35}  {'-'*8}  {'-'*12}  {'-'*12}  {'-'*6}  {'-'*7}  {'-'*7}  {'-'*20}")

    for s in sites:
        total = s["ctrl_rev"] + s["test_rev"]
        bal   = (s["ctrl_rev"] / total * 100) if total > 0 else 0
        total_states = s["ctrl_u"] + s["test_u"]

        notes = []
        if s["rmse"] > 0.10:
            notes.append("HIGH CONC.")
        elif s["rmse"] > 0.05:
            notes.append("MOD CONC.")
        if total_states < 10:
            notes.append("FEW STATES")

        note_str = "  ".join(notes)
        if notes:
            flagged.append((client, s["website"], s["rmse"], total_states, note_str))

        print(
            f"  {s['website']:<35}  {s['rmse']:>8.6f}  "
            f"${s['ctrl_rev']:>11,.0f}  ${s['test_rev']:>11,.0f}  "
            f"{bal:>5.1f}%  "
            f"{s['ctrl_u']:>7}  {s['test_u']:>7}  "
            f"{note_str}"
        )
        total_ctrl_rev += s["ctrl_rev"]
        total_test_rev += s["test_rev"]

print()
print("=" * 105)
print(f"  TOTAL REVENUE IN SPLITS:  Control ${total_ctrl_rev:,.0f}   Test ${total_test_rev:,.0f}")
print("=" * 105)

if flagged:
    print()
    print(f"  FLAGGED ({len(flagged)} websites):")
    for client, website, rmse, n_states, note in flagged:
        print(f"    {website:<35}  RMSE={rmse:.6f}  states={n_states}  {note}")
print()
