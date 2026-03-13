# 🔨 AuctionX — Flask Web App

Real-time auction platform with Seller & Bidder logins, 5-second bid countdown, and MySQL backend.

---

## 🚀 Deploy on Render (Free)

### Step 1 — Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/auctionx.git
git push -u origin main
```

### Step 2 — Get a free MySQL database

Render's free tier does **not** include MySQL, so use a free external provider:

**Option A — Aiven (recommended, free 1 month trial, then free hobby tier)**
1. Go to https://aiven.io → Sign up free
2. Create a **MySQL** service → choose Free plan → any region
3. Once running, copy: Host, Port, User, Password, Database name

**Option B — PlanetScale (free tier)**
1. Go to https://planetscale.com → Sign up free
2. Create a database → Connect → copy credentials

**Option C — Railway (easiest, free $5/month credits)**
1. Go to https://railway.app → New Project → Add MySQL
2. Copy the DATABASE_URL variables from the MySQL service

---

### Step 3 — Deploy on Render

1. Go to https://render.com → Sign up / Log in
2. Click **"New +"** → **"Web Service"**
3. Connect your GitHub repo
4. Fill in:
   - **Name:** `auctionx`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2`
5. Click **"Advanced"** → **"Add Environment Variable"** and add:

| Key           | Value                          |
|---------------|-------------------------------|
| `SECRET_KEY`  | any random string (e.g. `xK9#mP2!qR`)  |
| `DB_HOST`     | your MySQL host                |
| `DB_PORT`     | `3306`                         |
| `DB_USER`     | your MySQL username            |
| `DB_PASSWORD` | your MySQL password            |
| `DB_NAME`     | `auctionx_db`                  |

6. Click **"Create Web Service"** — Render will build and deploy automatically.
7. Your app will be live at: `https://auctionx.onrender.com` (or similar)

---

### Step 4 — Initialize the database

The app auto-creates tables and seeds demo accounts on first request.

**Demo credentials:**
| Username | Password | Role   |
|----------|----------|--------|
| seller1  | pass123  | Seller |
| bidder1  | pass123  | Bidder |
| bidder2  | pass456  | Bidder |

---

## 🏃 Run Locally

```bash
pip install -r requirements.txt

# Set environment variables (or edit DB_CONFIG defaults in app.py)
export DB_HOST=localhost
export DB_USER=root
export DB_PASSWORD=root
export DB_NAME=auctionx_db
export SECRET_KEY=dev-secret

python app.py
# → Open http://localhost:5000
```

---

## 📁 File Structure

```
auctionx-web/
├── app.py              ← Flask app + all routes + DB layer
├── requirements.txt    ← Dependencies
├── Procfile            ← Render/Heroku start command
├── render.yaml         ← Render blueprint (optional)
├── .gitignore
├── README.md
└── templates/
    ├── base.html       ← Shared layout + styles
    ├── login.html      ← Login + Register (tabbed)
    ├── register.html
    ├── seller.html     ← Seller dashboard
    ├── bidder.html     ← Live auctions list
    └── item.html       ← Bidding page + 5s countdown
```

---

## ⚙️ How It Works

- **5-second timer** starts only after the **first bid** is placed on an item
- Each new bid **resets** the timer back to 5 seconds
- When the timer hits 0 — the auction closes, highest bidder wins
- Live prices **auto-refresh** every 3–5 seconds for all users
- Multiple bidders can bid on the same item simultaneously
