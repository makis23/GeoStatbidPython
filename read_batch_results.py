# C:\Users\User\Documents\GeoStatbidPython\read_batch_results.py
# Reads all product split results from the DB and prints a formatted summary.

from ab_testing_db import get_db_connection

conn = get_db_connection()
cur = conn.cursor()

cur.execute("""
    SELECT
        t.id,
        w.name AS website,
        g.analysis_start_date,
        g.analysis_end_date,
        g.composite_rmse,
        ctrl.baseline_revenue   AS ctrl_rev,
        ctrl.baseline_transactions AS ctrl_purch,
        tst.baseline_revenue    AS test_rev,
        tst.baseline_transactions  AS test_purch,
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = ctrl.id) AS ctrl_products,
        (SELECT COUNT(*) FROM ab_test_units u WHERE u.group_id = tst.id)  AS test_products
    FROM ab_tests t
    JOIN websites w          ON w.id = t.website_id
    JOIN ab_test_generations g ON g.id = t.launched_snapshot_id
    JOIN ab_test_groups ctrl   ON ctrl.generation_id = g.id AND ctrl.group_role = 'control'
    JOIN ab_test_groups tst    ON tst.generation_id  = g.id AND tst.group_role  = 'test'
    WHERE t.test_type = 'product'
    ORDER BY (ctrl.baseline_revenue + tst.baseline_revenue) DESC
""")

rows = cur.fetchall()
cur.close()
conn.close()

print()
print("=" * 110)
print(f"  PRODUCT SPLIT RESULTS — {len(rows)} websites")
print("=" * 110)
print(
    f"  {'Website':<35}  {'RMSE':>8}  "
    f"{'Ctrl$':>12}  {'Test$':>12}  "
    f"{'Bal%':>6}  "
    f"{'CtrP':>5}  {'TstP':>5}  "
    f"{'CtrTx':>7}  {'TstTx':>7}  "
    f"{'Note'}"
)
print("  " + "-" * 108)

for row in rows:
    (
        test_id, website,
        start_date, end_date,
        rmse,
        ctrl_rev, ctrl_purch,
        test_rev, test_purch,
        ctrl_products, test_products,
    ) = row

    ctrl_rev   = float(ctrl_rev   or 0)
    test_rev   = float(test_rev   or 0)
    ctrl_purch = int(ctrl_purch   or 0)
    test_purch = int(test_purch   or 0)
    rmse       = float(rmse       or 0)

    total_rev = ctrl_rev + test_rev
    bal_pct   = (ctrl_rev / total_rev * 100) if total_rev > 0 else 0
    bal_str   = f"{bal_pct:.1f}%"

    notes = []
    if rmse > 0.20:
        notes.append("*** VERY HIGH RMSE")
    elif rmse > 0.05:
        notes.append("* HIGH RMSE")
    total_products = (ctrl_products or 0) + (test_products or 0)
    if total_products <= 2:
        notes.append("TOO FEW PRODUCTS")

    note_str = "  ".join(notes)

    ctrl_rev_str = f"${ctrl_rev:>10,.0f}"
    test_rev_str = f"${test_rev:>10,.0f}"

    print(
        f"  {website:<35}  {rmse:>8.6f}  "
        f"{ctrl_rev_str}  {test_rev_str}  "
        f"{bal_str:>6}  "
        f"{ctrl_products:>5}  {test_products:>5}  "
        f"{ctrl_purch:>7}  {test_purch:>7}  "
        f"{note_str}"
    )

print()
high_rmse = [r for r in rows if float(r[4] or 0) > 0.05]
print(f"  Flagged high RMSE (>0.05): {len(high_rmse)}")
print()
