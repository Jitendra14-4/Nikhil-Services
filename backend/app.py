"""Flask + SQLite backend for the portfolio website."""
import hmac, logging, os, re, smtplib, sqlite3, threading, time
from datetime import datetime, timezone
from email.message import EmailMessage
from flask import Flask, g, jsonify, request, send_from_directory

BASE = os.path.dirname(os.path.abspath(__file__))
FRONT = os.path.abspath(os.path.join(BASE, "..", "frontend"))
DB = os.environ.get("DB_PATH", os.path.join(BASE, "enquiries.db"))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")

app = Flask(__name__, static_folder=None)
logging.basicConfig(level=logging.INFO)

SCHEMA = """CREATE TABLE IF NOT EXISTS enquiries(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
  service TEXT NOT NULL, message TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'new',
  created_at TEXT NOT NULL)"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()

def init_db():
    with sqlite3.connect(DB) as c:
        c.execute(SCHEMA)

init_db()

# ---- tiny in-memory rate limit: 5 enquiries / 10 min / IP ----
HITS = {}
def limited(ip):
    now = time.time()
    HITS[ip] = [t for t in HITS.get(ip, []) if now - t < 600]
    if len(HITS[ip]) >= 5:
        return True
    HITS[ip].append(now)
    return False

def validate(d):
    name = str(d.get("name", "")).strip()
    email = str(d.get("email", "")).strip()
    phone = str(d.get("phone", "")).strip()
    service = str(d.get("service", "")).strip()
    message = str(d.get("message", "")).strip()
    if not 2 <= len(name) <= 100: return None, "Please enter your name."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(email) > 150: return None, "Please enter a valid email."
    if not re.fullmatch(r"[+\d][\d\s-]{8,14}", phone): return None, "Please enter a valid phone number."
    if not 1 <= len(service) <= 100: return None, "Please choose a service."
    if not 10 <= len(message) <= 2000: return None, "Message must be 10 to 2000 characters."
    return dict(name=name, email=email, phone=phone, service=service, message=message), None

def notify_email(e):
    """Optional: only runs if SMTP settings are configured."""
    host, user, pw, to = (os.environ.get(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS", "NOTIFY_TO"))
    if not all((host, user, pw, to)):
        return
    def send():
        try:
            m = EmailMessage()
            m["Subject"] = f"New enquiry: {e['service']}"
            m["From"], m["To"], m["Reply-To"] = user, to, e["email"]
            m.set_content(f"Name: {e['name']}\nPhone: {e['phone']}\nEmail: {e['email']}\nService: {e['service']}\n\n{e['message']}")
            with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587))) as s:
                s.starttls(); s.login(user, pw); s.send_message(m)
        except Exception:
            logging.exception("Email notification failed")
    threading.Thread(target=send, daemon=True).start()

def is_admin():
    return bool(ADMIN_TOKEN) and hmac.compare_digest(request.headers.get("X-Admin-Token", ""), ADMIN_TOKEN)

@app.get("/api/health")
def health():
    return {"ok": True}

@app.post("/api/contact")
def contact():
    d = request.get_json(silent=True) or {}
    if d.get("website"):  # honeypot: bots fill this hidden field
        return {"ok": True, "message": "Thank you!"}
    if limited(request.remote_addr or "?"):
        return {"ok": False, "error": "Too many enquiries. Please try again later or call me."}, 429
    clean, err = validate(d)
    if err:
        return {"ok": False, "error": err}, 400
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    db().execute("INSERT INTO enquiries(name,email,phone,service,message,created_at) VALUES(?,?,?,?,?,?)",
                 (*clean.values(), now))
    db().commit()
    notify_email(clean)
    return {"ok": True, "message": "Your enquiry has been saved. I will contact you soon."}, 201

@app.get("/api/enquiries")
def list_enquiries():
    if not ADMIN_TOKEN: return {"error": "Admin disabled: set ADMIN_TOKEN."}, 503
    if not is_admin(): return {"error": "Unauthorized"}, 401
    rows = db().execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@app.patch("/api/enquiries/<int:eid>")
def set_status(eid):
    if not is_admin(): return {"error": "Unauthorized"}, 401
    s = (request.get_json(silent=True) or {}).get("status")
    if s not in ("new", "contacted", "closed"): return {"error": "Bad status"}, 400
    db().execute("UPDATE enquiries SET status=? WHERE id=?", (s, eid)); db().commit()
    return {"ok": True}

@app.get("/admin")
def admin():
    return send_from_directory(FRONT, "admin.html")

@app.get("/")
def index():
    return send_from_directory(FRONT, "index.html")

@app.get("/<path:p>")
def static_files(p):
    return send_from_directory(FRONT, p)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("DEBUG") == "1")
