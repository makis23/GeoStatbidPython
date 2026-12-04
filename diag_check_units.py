# C:\Users\User\Documents\GeoStatbidPython\diag_check_units.py
# Checks what per-product data is stored in ab_test_units for the 3 flagged websites.

from ab_testing_db import get_db_connection

conn = get_db_connection()
cur  = conn.cursor()

# ── Find the test IDs for the 3 flagged websites ─────────────────────────────
cur.execute("""
    SELECT t.id, w.name, t.website_id
    FROM ab_tests t
    JOIN websites w ON w.id = t.website_id
    WHERE t.test_type = 'product'
      AND w.name IN ('Grovemade', 'Weaver Equine', 'Windsor Plywood')
""")
tests = cur.fetchall()
print("\nFlagged tests in DB:")
for row in tests:
    print(f"  test_id={row[0]}  website={row[1]}  website_id={row[2]}")

# ── Describe ab_test_units columns ───────────────────────────────────────────
cur.execute("DESCRIBE ab_test_units")
cols = cur.fetchall()
print("\nab_test_units columns:")
for c in cols:
    print(f"  {c[0]:30s} {c[1]}")

# ── For each flagged test, pull units with any revenue columns ────────────────
for test_id, website, website_id in tests:
    # get generation id via launched_snapshot_id
    cur.execute("""
        SELECT t.launched_snapshot_id,
               ctrl.id AS ctrl_gid,
               tst.id  AS tst_gid
        FROM ab_tests t
        JOIN ab_test_generations g ON g.id = t.launched_snapshot_id
        JOIN ab_test_groups ctrl   ON ctrl.generation_id = g.id AND ctrl.group_role = 'control'
        JOIN ab_test_groups tst    ON tst.generation_id  = g.id AND tst.group_role  = 'test'
        WHERE t.id = %s
    """, (test_id,))
    gen_row = cur.fetchone()
    if not gen_row:
        print(f"\n{website}: no launched generation found")
        continue
    gen_id, ctrl_gid, tst_gid = gen_row

    # Sample first 5 units from control group
    cur.execute("""
        SELECT * FROM ab_test_units
        WHERE group_id = %s
        LIMIT 5
    """, (ctrl_gid,))
    sample = cur.fetchall()
    print(f"\n{website} (test_id={test_id}, gen_id={gen_id})  ctrl_gid={ctrl_gid}  tst_gid={tst_gid}")
    print("  Sample units (first 5):")
    for s in sample:
        print(f"    {s}")

cur.close()
conn.close()
