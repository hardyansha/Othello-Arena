import sqlite3
import random
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta

def init_db():
    conn = sqlite3.connect('othello_arena.db')
    cursor = conn.cursor()
    
    cursor.execute('DROP TABLE IF EXISTS users')
    cursor.execute('''
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            avatar_url TEXT,
            score INTEGER DEFAULT 0,
            last_seen TIMESTAMP
        )
    ''')
    
    hashed_pass = generate_password_hash('player123')
    
    # Prefix and Suffix for cool names
    prefixes = ["Cyber", "Neon", "Void", "Matrix", "Quantum", "Glitch", "Zenith", "Apex"]
    suffixes = ["Wraith", "Titan", "Spectre", "Rogue", "Oracle", "Nova", "Pilot", "Slayer"]
    
    players_batch = []
    for i in range(1, 101):
        username = f"{random.choice(prefixes)}_{random.choice(suffixes)}_{i}"
        score = random.randint(500, 4500)
        
        # API based Unique Avatar: Ye link har username ke liye alag robot/monster face generate karega
        # 'set4' use kar raha hoon jo cute cats/monsters deta hai, 'set1' robots ke liye hai.
        avatar_url = f"https://robohash.org/{username}.png?set=set1"
        
        # Random status logic
        if i <= 15: # Pehle 15 players ko live online dikhao
            last_seen = datetime.utcnow()
        else:
            last_seen = datetime.utcnow() - timedelta(hours=random.randint(1, 48))
            
        players_batch.append((username, hashed_pass, avatar_url, score, last_seen))

    cursor.executemany('''
        INSERT INTO users (username, password_hash, avatar_url, score, last_seen) 
        VALUES (?, ?, ?, ?, ?)
    ''', players_batch)

    conn.commit()
    conn.close()
    print("100 Players with unique PFPs added!")

if __name__ == "__main__":
    init_db()