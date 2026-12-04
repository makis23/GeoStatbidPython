from ab_testing_db import get_db_connection
conn = get_db_connection()
cur = conn.cursor()
cur.execute("SELECT id, name, ga4 FROM websites WHERE name IN ('Grovemade', 'Weaver Equine', 'Windsor Plywood')")
for r in cur.fetchall():
    print(r)
conn.close()
