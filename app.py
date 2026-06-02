from flask import Flask, render_template, redirect, request, session, url_for, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from datetime import datetime, timedelta
import sqlite3
import os
import random

app = Flask(__name__)
app.secret_key = "othello_final_vault_777"
app.permanent_session_lifetime = timedelta(minutes=20)

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "othello_arena.db")

rooms_players = {} 

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    print(f"Initializing database at: {DB_PATH}")
    with get_db() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'player',
            rank INTEGER DEFAULT 100,
            score INTEGER DEFAULT 0,
            avatar_url TEXT DEFAULT '',
            wins INTEGER DEFAULT 0,
            losses INTEGER DEFAULT 0,
            is_online INTEGER DEFAULT 0,
            last_seen TIMESTAMP
        )''')
        
        
        try:
            conn.execute("ALTER TABLE users ADD COLUMN score INTEGER DEFAULT 0")
            conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT DEFAULT ''")
            conn.execute("ALTER TABLE users ADD COLUMN last_seen TIMESTAMP")
        except sqlite3.OperationalError:
            pass 

        # Default Admins
        conn.execute("INSERT OR IGNORE INTO users (username, password, role, rank) VALUES ('tamanna', 'pass1', 'admin', 500)")
        conn.execute("INSERT OR IGNORE INTO users (username, password, role, rank) VALUES ('hardyansha', 'pass2', 'admin', 500)")
        conn.commit()

init_db()

def broadcast_online_list():
    with get_db() as conn:
        online_data = conn.execute("SELECT username, rank, wins FROM users WHERE is_online = 1 AND role = 'player'").fetchall()
        users_list = [{"username": u["username"], "rank": u["rank"], "wins": u["wins"]} for u in online_data]
    
    socketio.emit('update_online_list', users_list)

@app.before_request
def make_session_permanent():
    session.permanent = True

    session.modified = False

    if "user" in session:
        with get_db() as conn:
            conn.execute(
                "UPDATE users SET last_seen = ? WHERE username = ?",
                (datetime.utcnow(), session["user"])
            )
            conn.commit()      

@socketio.on('connect')
def handle_connect():
    if "user" in session:
        username = session["user"]
        with get_db() as conn:
            conn.execute("UPDATE users SET is_online = 1 WHERE username = ?", (username,))
            conn.commit()
        broadcast_online_list()

@socketio.on('disconnect')
def handle_disconnect():
    if "user" in session:
        username = session["user"]
        with get_db() as conn:
            conn.execute("UPDATE users SET is_online = 0 WHERE username = ?", (username,))
            conn.commit()
        broadcast_online_list()

@socketio.on('leave_battle')
def handle_leave_battle(data):
    room = data.get('room')
    username = session.get('user')
    if username and room in rooms_players:
        if username in rooms_players[room]:
            rooms_players[room].remove(username)
            if not rooms_players[room]:
                del rooms_players[room]
        leave_room(room)
        
@socketio.on('join_game')
def on_join(data):
    room = data.get('room')
    username = session.get('user')
    if not username or not room: return

    join_room(room)
    if room not in rooms_players:
        rooms_players[room] = []
    
    if username not in rooms_players[room] and len(rooms_players[room]) < 2:
        rooms_players[room].append(username)
    
    p1 = rooms_players[room][0]
    p2 = rooms_players[room][1] if len(rooms_players[room]) > 1 else "Waiting..."
    
    my_color = 'black' if p1 == username else 'white'
    opponent = p2 if my_color == 'black' else p1
    
    emit('assign_color', {'color': my_color, 'opponent': opponent}, room=request.sid)
    emit('player_joined', {'player': username, 'count': len(rooms_players[room])}, room=room)

@socketio.on('send_move')
def handle_move(data):
    emit('receive_move', data, room=data['room'], include_self=False)

@socketio.on('send_chat')
def handle_chat(data):
    emit('receive_chat', {'user': session.get('user'), 'msg': data['msg']}, room=data['room'])

# --- ROUTES ---

@app.route("/")
def home():
    if "user" in session:
        return redirect(url_for("admin_panel")) if session.get("role") == "admin" else redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        u = request.form.get("username", "").strip().lower() 
        p = request.form.get("password", "").strip()
        r = request.form.get("role", "player") 
        
        if not u or not p:
            return render_template("signup.html", error="Khali mat chhodo!")
            
        try:
            with get_db() as conn:
                existing = conn.execute("SELECT username FROM users WHERE username = ?", (u,)).fetchone()
                if existing:
                    return render_template("signup.html", error="Already taken, choose another username!")
                
                random_rank = random.randint(80, 150)
                conn.execute("INSERT INTO users (username, password, role, rank) VALUES (?, ?, ?, ?)", (u, p, r, random_rank))
                conn.commit()
                print(f"DEBUG: User {u} signed up with role {r}") 
            return redirect(url_for("home"))
        except Exception as e:
            return render_template("signup.html", error=f"Database error: {e}")
    return render_template("signup.html")

@app.route("/check_users")
def check_users():
    with get_db() as conn:
        users = conn.execute("SELECT * FROM users").fetchall()

    result = ""
    for u in users:
        result += f"{u['username']} | {u['role']} | Rank: {u['rank']} <br>"

    return result

@app.route("/login", methods=["POST"])
def login():
    u = request.form.get("username", "").strip().lower()
    p = request.form.get("password", "").strip()
    r = request.form.get("role", "player") 
    
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE username = ? AND password = ? AND role = ?", 
                           (u, p, r)).fetchone()
        
        if user:
            session.clear()
            session["user"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("admin_panel" if user["role"] == "admin" else "dashboard"))
        else:
            print(f"DEBUG: Login failed for {u} with role {r}")
            return render_template("invalid.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("home"))

    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (session["user"],)
        ).fetchone()

        if not user:
            session.clear()
            return redirect(url_for("home"))

        players = conn.execute(
            "SELECT * FROM users WHERE is_online = 1 AND username != ? AND role = 'player'",
            (user["username"],)
        ).fetchall()

    return render_template("dashboard.html", user=user, players=players)

@app.route('/api/online_players')
def online_players():
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        threshold = datetime.utcnow() - timedelta(minutes=5)

        users = cursor.execute('''
            SELECT username, score, avatar_url, last_seen, wins
            FROM users
            WHERE role = 'player'
            ORDER BY score DESC
        ''').fetchall()

        player_data = []

        for index, u in enumerate(users, start=1):

            is_online = False

            if u['last_seen']:
                try:
                    last_seen_dt = datetime.strptime(
                        u['last_seen'].split('.')[0],
                        '%Y-%m-%d %H:%M:%S'
                    )

                    is_online = last_seen_dt > threshold

                except:
                    is_online = False

            player_data.append({
                "username": u['username'],
                "rank": index,
                "score": u['score'],
                "wins": u['wins'],
                "avatar": u['avatar_url'] if u['avatar_url']
                else f"https://api.dicebear.com/7.x/avataaars/svg?seed={u['username']}",
                "status": "Online" if is_online else "Offline"
            })

        conn.close()

        return jsonify({"players": player_data})

    except Exception as e:
        print(f"API ERROR: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/game/online")
def play_online():
    if "user" not in session: return redirect(url_for("home"))
    room = request.args.get('room', 'global_battle')
    return render_template("online_game.html", room=room)

@app.route("/update_rank", methods=["POST"])
def update_rank():

    if "user" not in session:
        return {"success": False}, 403

    data = request.json
    result = data.get("result")

    points = 15 if result == "win" else (-10 if result == "loss" else 0)

    with get_db() as conn:

        conn.execute("""
            UPDATE users 
            SET 
                score = score + ?,
                wins = wins + (CASE WHEN ?='win' THEN 1 ELSE 0 END),
                losses = losses + (CASE WHEN ?='loss' THEN 1 ELSE 0 END)
            WHERE username = ?
        """, (points, result, result, session["user"]))

        conn.commit()

    return {"success": True}

@app.route("/logout")
def logout():
    if "user" in session:
        with get_db() as conn:
            conn.execute("UPDATE users SET is_online = 0 WHERE username = ?", (session["user"],))
            conn.commit()
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin_panel")
def admin_panel():
    if session.get("role") != "admin": return redirect(url_for("home"))
    with get_db() as conn:
        admins = conn.execute("SELECT * FROM users WHERE role = 'admin'").fetchall()
        players = conn.execute("SELECT * FROM users WHERE role = 'player'").fetchall()
    return render_template("admin.html", admins=admins, players=players)

@app.route("/game/computer")
def play_computer():
    if "user" not in session: return redirect(url_for("home"))
    return render_template("game.html")

if __name__ == "__main__":
    socketio.run(app)