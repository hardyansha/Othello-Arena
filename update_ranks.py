import sqlite3
import random
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "othello_arena.db")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Saare users nikal lo
users = cursor.execute("SELECT username FROM users").fetchall()

for u in users:
    # 500 se 4500 ke beech mein random rank de do
    random_rank = random.randint(500, 4500)
    
    # Har user ki rank database mein update kar do
    cursor.execute("UPDATE users SET rank = ? WHERE username = ?", (random_rank, u[0]))

conn.commit()
conn.close()
print("✅ Saare players ki rank randomize ho gayi hai!")