import os
import hashlib
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "auctionx-secret-change-in-prod")

# ─────────────────────────────────────────
#  MySQL CONFIG — reads from env variables
#  (set these in Render dashboard)
# ─────────────────────────────────────────
def get_db_config():
    return {
        "host":     os.environ.get("DB_HOST", "localhost"),
        "port":     int(os.environ.get("DB_PORT", 3306)),
        "user":     os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", "root"),
        "database": os.environ.get("DB_NAME", "auctionx_db"),
    }

def get_conn():
    return mysql.connector.connect(**get_db_config())

# ─────────────────────────────────────────
#  DB INIT
# ─────────────────────────────────────────
def init_db():
    cfg = get_db_config()
    db_name = cfg.pop("database")
    conn = mysql.connector.connect(**cfg)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
    cur.execute(f"USE `{db_name}`;")
    cur.executemany("SELECT 1", [])  # flush

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(60) UNIQUE NOT NULL,
            password VARCHAR(64)        NOT NULL,
            role     ENUM('seller','bidder') NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            seller_id     INT            NOT NULL,
            title         VARCHAR(200)   NOT NULL,
            description   TEXT,
            start_price   DECIMAL(12,2)  NOT NULL,
            current_price DECIMAL(12,2)  NOT NULL,
            status        ENUM('active','sold','unsold') NOT NULL DEFAULT 'active',
            winner_id     INT            DEFAULT NULL,
            created_at    DATETIME       NOT NULL,
            FOREIGN KEY (seller_id) REFERENCES users(id),
            FOREIGN KEY (winner_id) REFERENCES users(id)
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bids (
            id        INT AUTO_INCREMENT PRIMARY KEY,
            item_id   INT           NOT NULL,
            bidder_id INT           NOT NULL,
            amount    DECIMAL(12,2) NOT NULL,
            bid_time  DATETIME      NOT NULL,
            FOREIGN KEY (item_id)   REFERENCES items(id),
            FOREIGN KEY (bidder_id) REFERENCES users(id)
        );
    """)
    # seed demo users
    for uname, pw, role in [("seller1","pass123","seller"),("bidder1","pass123","bidder"),("bidder2","pass456","bidder")]:
        cur.execute("INSERT IGNORE INTO users (username,password,role) VALUES (%s,%s,%s)",
                    (uname, hash_pw(pw), role))
    conn.commit()
    cur.close(); conn.close()

def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

# ─────────────────────────────────────────
#  DB HELPERS
# ─────────────────────────────────────────
def db_login(username, password):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, role FROM users WHERE username=%s AND password=%s", (username, hash_pw(password)))
    row = cur.fetchone(); cur.close(); conn.close()
    return row

def db_register(username, password, role):
    try:
        conn = get_conn(); cur = conn.cursor()
        cur.execute("INSERT INTO users (username,password,role) VALUES (%s,%s,%s)", (username, hash_pw(password), role))
        conn.commit(); cur.close(); conn.close()
        return True
    except Error:
        return False

def db_get_active_items():
    conn = get_conn(); cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT i.id, u.username AS seller, i.title, i.description,
               i.start_price, i.current_price, i.status, i.created_at
        FROM items i JOIN users u ON i.seller_id=u.id
        WHERE i.status='active' ORDER BY i.id DESC
    """)
    rows = cur.fetchall(); cur.close(); conn.close()
    return rows

def db_get_seller_items(seller_id):
    conn = get_conn(); cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT i.id, i.title, i.start_price, i.current_price,
               i.status, w.username AS winner
        FROM items i LEFT JOIN users w ON i.winner_id=w.id
        WHERE i.seller_id=%s ORDER BY i.id DESC
    """, (seller_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return rows

def db_get_item(item_id):
    conn = get_conn(); cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM items WHERE id=%s", (item_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    return row

def db_add_item(seller_id, title, desc, start_price):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO items (seller_id,title,description,start_price,current_price,created_at)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (seller_id, title, desc, start_price, start_price,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit(); cur.close(); conn.close()

def db_place_bid(item_id, bidder_id, amount):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT current_price, status FROM items WHERE id=%s", (item_id,))
    row = cur.fetchone()
    if not row or row[1] != 'active':
        cur.close(); conn.close()
        return False, "Item not available."
    if float(amount) <= float(row[0]):
        cur.close(); conn.close()
        return False, f"Bid must exceed current price ₹{float(row[0]):.2f}"
    cur.execute("UPDATE items SET current_price=%s WHERE id=%s", (amount, item_id))
    cur.execute("INSERT INTO bids (item_id,bidder_id,amount,bid_time) VALUES (%s,%s,%s,%s)",
                (item_id, bidder_id, amount, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit(); cur.close(); conn.close()
    return True, "Bid placed!"

def db_close_auction(item_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT bidder_id FROM bids WHERE item_id=%s ORDER BY amount DESC LIMIT 1", (item_id,))
    winner = cur.fetchone()
    if winner:
        cur.execute("UPDATE items SET status='sold', winner_id=%s WHERE id=%s", (winner[0], item_id))
    else:
        cur.execute("UPDATE items SET status='unsold' WHERE id=%s", (item_id,))
    conn.commit(); cur.close(); conn.close()
    return ("sold" if winner else "unsold"), (winner[0] if winner else None)

def db_get_bid_history(item_id):
    conn = get_conn(); cur = conn.cursor(dictionary=True)
    cur.execute("""SELECT u.username, b.amount, b.bid_time
                   FROM bids b JOIN users u ON b.bidder_id=u.id
                   WHERE b.item_id=%s ORDER BY b.amount DESC""", (item_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return rows

def db_get_item_with_seller(item_id):
    conn = get_conn(); cur = conn.cursor(dictionary=True)
    cur.execute("""SELECT i.*, u.username AS seller_name
                   FROM items i JOIN users u ON i.seller_id=u.id
                   WHERE i.id=%s""", (item_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    return row

# ─────────────────────────────────────────
#  AUTH ROUTES
# ─────────────────────────────────────────
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    error = None
    if request.method == "POST":
        u = request.form.get("username","").strip()
        p = request.form.get("password","")
        row = db_login(u, p)
        if row:
            session["user_id"]  = row[0]
            session["username"] = u
            session["role"]     = row[1]
            return redirect(url_for("dashboard"))
        error = "Invalid credentials."
    return render_template("login.html", error=error)

@app.route("/register", methods=["GET","POST"])
def register():
    error = None
    if request.method == "POST":
        u    = request.form.get("username","").strip()
        p    = request.form.get("password","")
        role = request.form.get("role","bidder")
        if not u or not p:
            error = "Fill all fields."
        elif len(p) < 4:
            error = "Password must be ≥ 4 characters."
        elif db_register(u, p, role):
            return redirect(url_for("login"))
        else:
            error = "Username already taken."
    return render_template("register.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

# ─────────────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    if session["role"] == "seller":
        items = db_get_seller_items(session["user_id"])
        return render_template("seller.html", items=items)
    else:
        items = db_get_active_items()
        return render_template("bidder.html", items=items)

# ─────────────────────────────────────────
#  SELLER ROUTES
# ─────────────────────────────────────────
@app.route("/seller/list", methods=["POST"])
@login_required
def seller_list():
    if session["role"] != "seller":
        return redirect(url_for("dashboard"))
    title = request.form.get("title","").strip()
    desc  = request.form.get("description","").strip()
    price = float(request.form.get("start_price", 0))
    if title and price > 0:
        db_add_item(session["user_id"], title, desc, price)
    return redirect(url_for("dashboard"))

# ─────────────────────────────────────────
#  BIDDER ROUTES
# ─────────────────────────────────────────
@app.route("/item/<int:item_id>")
@login_required
def item_detail(item_id):
    item    = db_get_item_with_seller(item_id)
    history = db_get_bid_history(item_id)
    if not item:
        return redirect(url_for("dashboard"))
    return render_template("item.html", item=item, history=history)

@app.route("/bid/<int:item_id>", methods=["POST"])
@login_required
def place_bid(item_id):
    if session["role"] != "bidder":
        return jsonify({"ok": False, "msg": "Only bidders can bid."})
    amount = float(request.form.get("amount", 0))
    ok, msg = db_place_bid(item_id, session["user_id"], amount)
    return jsonify({"ok": ok, "msg": msg})

@app.route("/close/<int:item_id>", methods=["POST"])
@login_required
def close_auction(item_id):
    """Called by JS after 5-second countdown expires."""
    item = db_get_item(item_id)
    if item and item["status"] == "active":
        db_close_auction(item_id)
    return jsonify({"ok": True})

# ─────────────────────────────────────────
#  API — polling for live price updates
# ─────────────────────────────────────────
@app.route("/api/item/<int:item_id>")
@login_required
def api_item(item_id):
    item    = db_get_item(item_id)
    history = db_get_bid_history(item_id)
    if not item:
        return jsonify({})
    return jsonify({
        "current_price": float(item["current_price"]),
        "status":        item["status"],
        "history": [
            {"bidder": r["username"],
             "amount": float(r["amount"]),
             "time":   str(r["bid_time"])[11:19]}
            for r in history
        ]
    })

@app.route("/api/items")
@login_required
def api_items():
    items = db_get_active_items()
    return jsonify([{
        "id":            i["id"],
        "title":         i["title"],
        "seller":        i["seller"],
        "current_price": float(i["current_price"]),
        "status":        i["status"],
    } for i in items])

# ─────────────────────────────────────────
#  ENTRY
# ─────────────────────────────────────────
if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
