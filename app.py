"""SmartStudy AI: local Flask application with SQLite accounts and workspaces."""
import json
import re
import secrets
import sqlite3
from rag_engine import run, ModelError, MODEL
from pathlib import Path
from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
DATA = Path(__file__).resolve().parent / "instance"
DATA.mkdir(exist_ok=True)
KEY = DATA / "session.key"
if not KEY.exists():
    try:
        with KEY.open("x", encoding="utf-8") as handle:
            handle.write(secrets.token_hex(32))
    except FileExistsError:
        pass
app.config.update(SECRET_KEY=KEY.read_text(encoding="utf-8").strip(),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=12 * 1024 * 1024)
DB = DATA / "smartstudy.db"

def connect():
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS workspaces (
            user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
            state_json TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)

init_db()

def token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]

def check_csrf():
    given = request.headers.get("X-CSRF-Token") or request.form.get("csrf", "")
    expected = session.get("csrf", "")
    if not expected or not secrets.compare_digest(expected, given):
        abort(403)

def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    with connect() as db:
        return db.execute("SELECT id, name, email FROM users WHERE id = ?", (uid,)).fetchone()

@app.after_request
def privacy_headers(response):
    if request.path == "/" or not request.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response

@app.get("/")
def home():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    return render_template("index.html", user=user, csrf=token())

def auth_page(mode, error=None, name="", email=""):
    return render_template("auth.html", mode=mode, error=error,
                           name=name, email=email, csrf=token())

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("home"))
    if request.method == "GET":
        return auth_page("register")
    check_csrf()
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm", "")
    if not 2 <= len(name) <= 40:
        return auth_page("register", "Enter a name between 2 and 40 characters.", name, email)
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return auth_page("register", "Enter a valid email address.", name, email)
    if not 8 <= len(password) <= 128:
        return auth_page("register", "Use a password with 8 to 128 characters.", name, email)
    if password != confirm:
        return auth_page("register", "Passwords do not match.", name, email)
    try:
        with connect() as db:
            uid = db.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                             (name, email, generate_password_hash(password))).lastrowid
    except sqlite3.IntegrityError:
        return auth_page("register", "An account with that email already exists. Please sign in.", name, email)
    session.clear()
    session["user_id"] = uid
    token()
    return redirect(url_for("home"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("home"))
    if request.method == "GET":
        return auth_page("login")
    check_csrf()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    with connect() as db:
        user = db.execute("SELECT id,password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if not user or len(password) > 128 or not check_password_hash(user["password_hash"], password):
        return auth_page("login", "Email or password is incorrect.", email=email)
    session.clear()
    session["user_id"] = user["id"]
    token()
    return redirect(url_for("home"))

@app.post("/logout")
def logout():
    check_csrf()
    session.clear()
    return redirect(url_for("login"))

@app.route("/api/workspace", methods=["GET", "POST"])
def workspace():
    user = current_user()
    if not user:
        return jsonify(error="Please sign in again."), 401
    uid = user["id"]
    if request.method == "GET":
        with connect() as db:
            row = db.execute("SELECT state_json FROM workspaces WHERE user_id = ?", (uid,)).fetchone()
        return jsonify(name=user["name"], state=json.loads(row["state_json"]) if row else None)
    check_csrf()
    payload = request.get_json(silent=True)
    required = {"name", "docs", "activities", "scores", "questions", "reviewed", "evaluations"}
    if not isinstance(payload, dict) or not required.issubset(payload):
        return jsonify(error="Invalid workspace."), 400
    if not isinstance(payload["name"], str) or not 1 <= len(payload["name"]) <= 40:
        return jsonify(error="Invalid display name."), 400
    if any(not isinstance(payload[k], list) for k in ("docs", "activities", "scores", "evaluations")):
        return jsonify(error="Invalid workspace."), 400
    if any(type(payload[k]) is not int or payload[k] < 0 for k in ("questions", "reviewed")):
        return jsonify(error="Invalid progress."), 400
    if any(not isinstance(score, (int, float)) or not 0 <= score <= 100 for score in payload["scores"]):
        return jsonify(error="Invalid score."), 400
    for document in payload["docs"]:
        if (not isinstance(document, dict) or any(not isinstance(document.get(k), str)
            for k in ("id", "title", "subject", "date")) or not isinstance(document.get("pages"), list)):
            return jsonify(error="Invalid document."), 400
        for page in document["pages"]:
            if not isinstance(page, dict) or type(page.get("page")) is not int or not isinstance(page.get("text"), str):
                return jsonify(error="Invalid document page."), 400
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    if len(encoded.encode("utf-8")) > 10 * 1024 * 1024:
        return jsonify(error="Workspace storage limit reached (10 MB)."), 413
    with connect() as db:
        db.execute("""INSERT INTO workspaces(user_id,state_json) VALUES(?,?)
                   ON CONFLICT(user_id) DO UPDATE SET state_json=excluded.state_json,
                   updated_at=CURRENT_TIMESTAMP""", (uid, encoded))
    return jsonify(saved=True)


@app.post("/api/ai")
def ai():
    user = current_user()
    if not user:
        return jsonify(error="Please sign in again."), 401
    check_csrf()
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify(error="Invalid request."), 400
    question = data.get("question", "")
    mode = data.get("mode")
    doc_id = data.get("document_id")
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 600 or mode not in ("rag", "baseline"):
        return jsonify(error="Enter a question of 1–600 characters."), 400
    document = None
    if mode == "rag":
        with connect() as db:
            row = db.execute("SELECT state_json FROM workspaces WHERE user_id = ?", (user["id"],)).fetchone()
        documents = json.loads(row["state_json"])["docs"] if row else []
        document = next((d for d in documents if d["id"] == doc_id), None)
        if document is None:
            return jsonify(error="Select and save a document first."), 404
    try:
        return jsonify(run(question.strip(), document, mode))
    except ModelError as error:
        return jsonify(error=str(error)), 503

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
