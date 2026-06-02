import sqlite3

conn = sqlite3.connect("database.db")
cur = conn.cursor()

cur.execute("ALTER TABLE users ADD COLUMN role TEXT")
cur.execute("ALTER TABLE users ADD COLUMN profile_pic TEXT")

conn.commit()

print("Columns Added")