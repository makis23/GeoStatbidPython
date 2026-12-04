from ab_testing_db import get_db_connection

conn = get_db_connection()
cur = conn.cursor()
cur.execute("SELECT id, name FROM websites WHERE name LIKE '%ungaree%'")
rows = cur.fetchall()
print("Dungarees match:", rows)
cur.execute("SELECT id, name FROM websites WHERE name LIKE '%eaver%'")
rows2 = cur.fetchall()
print("Weaver entries:", rows2)
conn.close()
