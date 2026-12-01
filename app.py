import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(APP_DIR, "cloudplay.db"))

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-this-secret")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
)

GAMES = [
    {"id": "demo", "name": "Pixel Arena", "genre": "アクション", "description": "配信接続を試すためのデモ枠", "tag": "DEMO", "art": "arena"},
    {"id": "racer", "name": "Neon Racer", "genre": "レース", "description": "ゲームホストに接続するとプレイできます", "tag": "RACING", "art": "racer"},
    {"id": "adventure", "name": "Sky Adventure", "genre": "アドベンチャー", "description": "ゲームホストに接続するとプレイできます", "tag": "ADVENTURE", "art": "sky"},
    {"id": "sandbox", "name": "Block World", "genre": "サンドボックス", "description": "ゲームホストに接続するとプレイできます", "tag": "SANDBOX", "art": "block"},
]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS play_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                game_id TEXT NOT NULL,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ended_at TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)

init_db()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

@app.get("/")
def index():
    return render_template("index.html", games=GAMES)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 24:
            flash("ユーザー名は3〜24文字にしてください。", "error")
        elif len(password) < 8:
            flash("パスワードは8文字以上にしてください。", "error")
        else:
            try:
                with db() as conn:
                    cur = conn.execute(
                        "INSERT INTO users(username, password_hash) VALUES (?, ?)",
                        (username, generate_password_hash(password))
                    )
                    session.clear()
                    session["user_id"] = cur.lastrowid
                    session["username"] = username
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("そのユーザー名は既に使われています。", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with db() as conn:
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("ユーザー名またはパスワードが違います。", "error")
    return render_template("auth.html", mode="login")

@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", games=GAMES, username=session.get("username"))

@app.get("/play/<game_id>")
@login_required
def play(game_id):
    game = next((g for g in GAMES if g["id"] == game_id), None)
    if not game:
        return "Game not found", 404
    with db() as conn:
        conn.execute(
            "INSERT INTO play_sessions(user_id, game_id) VALUES (?, ?)",
            (session["user_id"], game_id)
        )
    return render_template("play.html", game=game)

@app.get("/api/status")
@login_required
def status():
    return jsonify({
        "site": "online",
        "streaming": "host_not_configured",
        "message": "Webアプリは稼働中です。実際のゲーム配信には別途ゲームホストが必要です。"
    })

@app.get("/health")
def health():
    return jsonify({"ok": True})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
