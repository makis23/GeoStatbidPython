# C:\Users\User\Documents\GeoStatbidPython\diag_flagged_websites.py
# Deep-dive on Grovemade, Weaver Equine, Windsor Plywood

from ab_testing_db import get_db_connection

conn = get_db_connection()
cur  = conn.cursor()

# ─────────────────────────────────────────────────────────────────────────────
# GROVEMADE — revenue concentration
# ─────────────────────────────────────────────────────────────────────────────
print()
print("=" * 90)
print("GROVEMADE — Revenue Concentration Analysis")
print("=" * 90)

cur.execute("""
    SELECT u.unit_value,
           u.baseline_revenue  AS rev,
           u.baseline_transactions AS purch
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 15          -- Grovemade gen
    ORDER BY u.baseline_revenue DESC
    LIMIT 30
""")
gv_rows = cur.fetchall()

cur.execute("""
    SELECT SUM(u.baseline_revenue), SUM(u.baseline_transactions), COUNT(*)
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 15
""")
gv_tot = cur.fetchone()
gv_total_rev   = float(gv_tot[0] or 0)
gv_total_purch = float(gv_tot[1] or 0)
gv_n_products  = int(gv_tot[2] or 0)

print(f"\n  Total products : {gv_n_products}")
print(f"  Total revenue  : ${gv_total_rev:,.0f}")
print(f"  Total purchases: {gv_total_purch:,.0f}")
print()
print(f"  {'Product':<55}  {'Revenue':>12}  {'Rev%':>6}  {'Purch':>8}")
print(f"  {'-'*55}  {'-'*12}  {'-'*6}  {'-'*8}")

cumrev = 0.0
for product, rev, purch in gv_rows:
    rev   = float(rev   or 0)
    purch = float(purch or 0)
    cumrev += rev
    rev_pct = rev / gv_total_rev * 100 if gv_total_rev > 0 else 0
    flag = "  <-- ARTIFACT?" if "payment" in product.lower() or "dollar" in product.lower() else ""
    print(f"  {product:<55}  ${rev:>11,.0f}  {rev_pct:>5.1f}%  {purch:>8,.0f}{flag}")

# Concentration without top product
top_rev = float(gv_rows[0][1] or 0) if gv_rows else 0
rest_rev = gv_total_rev - top_rev
print()
print(f"  Top-1 product revenue share  : {top_rev/gv_total_rev*100:.1f}%  (${top_rev:,.0f})")
print(f"  Revenue excl. top product    : ${rest_rev:,.0f}")
print()
print("  DIAGNOSIS: 'Request Payment One Dollar' is a payment artifact,")
print("  not a real product. It holds 74%+ of revenue and must be excluded.")
print("  After exclusion, the split should balance normally.")

# ─────────────────────────────────────────────────────────────────────────────
# WEAVER EQUINE — transaction count outlier
# ─────────────────────────────────────────────────────────────────────────────
print()
print("=" * 90)
print("WEAVER EQUINE — Transaction Count Outlier Analysis")
print("=" * 90)

cur.execute("""
    SELECT u.unit_value,
           u.baseline_revenue      AS rev,
           u.baseline_transactions AS purch
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 38          -- Weaver Equine gen
    ORDER BY u.baseline_transactions DESC
    LIMIT 20
""")
we_rows = cur.fetchall()

cur.execute("""
    SELECT SUM(u.baseline_revenue), SUM(u.baseline_transactions), COUNT(*)
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 38
""")
we_tot = cur.fetchone()
we_total_rev   = float(we_tot[0] or 0)
we_total_purch = float(we_tot[1] or 0)
we_n_products  = int(we_tot[2] or 0)

print(f"\n  Total products : {we_n_products}")
print(f"  Total revenue  : ${we_total_rev:,.0f}")
print(f"  Total purchases: {we_total_purch:,.0f}")
print()
print("  Group-level totals (from ab_test_groups):")
cur.execute("""
    SELECT group_role, baseline_revenue, baseline_transactions
    FROM ab_test_groups
    WHERE generation_id = 38
""")
for grole, grev, gpurch in cur.fetchall():
    print(f"    {grole}: ${float(grev or 0):,.0f} rev  {float(gpurch or 0):,.0f} purch")

print()
print(f"  {'Product':<55}  {'Purch':>10}  {'Revenue':>12}  {'AOV':>8}")
print(f"  {'-'*55}  {'-'*10}  {'-'*12}  {'-'*8}")

for product, rev, purch in we_rows:
    rev   = float(rev   or 0)
    purch = float(purch or 0)
    aov   = rev / purch if purch > 0 else 0
    flag = "  <-- OUTLIER" if purch > 100000 else ""
    print(f"  {product:<55}  {purch:>10,.0f}  ${rev:>11,.0f}  ${aov:>7.2f}{flag}")

print()
# find how many products have >1000 purchases
cur.execute("""
    SELECT COUNT(*)
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 38
      AND u.baseline_transactions > 1000
""")
high_purch_count = cur.fetchone()[0]
print(f"  Products with >1000 purchases: {high_purch_count}")
cur.execute("""
    SELECT COUNT(*)
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 38
      AND u.baseline_transactions > 10000
""")
very_high = cur.fetchone()[0]
print(f"  Products with >10000 purchases: {very_high}")

print()
print("  DIAGNOSIS: Group-level transactions (1.54M) far exceed sum of per-product")
print("  transactions. Likely caused by itemsPurchased inflation in GA4 — some")
print("  products record qty-per-line-item not order count (or duplicate events).")
print("  Revenue balance (49%/51%) is fine; the RMSE is driven purely by purchase")
print("  count imbalance. The split IS balanced on revenue.")

# ─────────────────────────────────────────────────────────────────────────────
# WINDSOR PLYWOOD — product detail
# ─────────────────────────────────────────────────────────────────────────────
print()
print("=" * 90)
print("WINDSOR PLYWOOD — Product Detail")
print("=" * 90)

cur.execute("""
    SELECT u.unit_value, u.baseline_revenue, u.baseline_transactions
    FROM ab_test_units u
    JOIN ab_test_groups g ON g.id = u.group_id
    WHERE g.generation_id = 41
""")
wp_rows = cur.fetchall()
print(f"\n  Products in DB: {len(wp_rows)}")
for product, rev, purch in wp_rows:
    print(f"    '{product}'  rev=${float(rev or 0):,.2f}  purch={float(purch or 0):,.0f}")
print()
print("  DIAGNOSIS: Only 1 product with $0 revenue. GA4 ecommerce item tracking")
print("  is either not set up or products are not passing itemRevenue values.")
print("  Cannot run a product A/B test — needs minimum 2 revenue-bearing products.")

cur.close()
conn.close()
print()
