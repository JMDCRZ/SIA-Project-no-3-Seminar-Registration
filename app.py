import hmac
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Secret key for the staff-only attendee list.
ADMIN_KEY = os.environ.get("ADMIN_KEY", "")

# If TIDB_HOST is set we use TiDB Cloud (online). Otherwise we use a local SQLite
# file, which is handy for testing on your own computer.
USE_TIDB = bool(os.environ.get("TIDB_HOST"))

if USE_TIDB:
    import certifi
    import pymysql
    from pymysql.cursors import DictCursor

    IntegrityError = pymysql.err.IntegrityError
else:
    import sqlite3

    IntegrityError = sqlite3.IntegrityError

PH_TZ = timezone(timedelta(hours=8))  # Philippine time


def now_text():
    return datetime.now(PH_TZ).isoformat(timespec="seconds")


# ---------------------------------------------------------------- database
def get_db():
    if USE_TIDB:
        return pymysql.connect(
            host=os.environ["TIDB_HOST"],
            port=int(os.environ.get("TIDB_PORT", "4000")),
            user=os.environ["TIDB_USER"],
            password=os.environ["TIDB_PASSWORD"],
            database=os.environ.get("TIDB_DB_NAME", "test"),
            ssl_ca=os.environ.get("CA_PATH") or certifi.where(),
            ssl_verify_cert=True,
            ssl_verify_identity=True,
            cursorclass=DictCursor,
        )
    conn = sqlite3.connect(os.path.join(BASE_DIR, "attendees.db"))
    conn.row_factory = sqlite3.Row
    return conn


def query(sql, params=(), fetch=None):
    """Run ONE SQL statement. Write %s for values; they become ? on SQLite.
    fetch = "one" -> one row (or None), "all" -> list of rows, None -> rows changed."""
    conn = get_db()
    try:
        if not USE_TIDB:
            sql = sql.replace("%s", "?")
        cur = conn.cursor()
        cur.execute(sql, params)
        if fetch == "one":
            row = cur.fetchone()
            result = dict(row) if row else None
        elif fetch == "all":
            result = [dict(r) for r in cur.fetchall()]
        else:
            result = cur.rowcount
        conn.commit()
        return result
    finally:
        conn.close()


def init_db():
    # checked_in / checked_in_at are left here for the check-in step later.
    query(
        """
        CREATE TABLE IF NOT EXISTS attendees (
            id VARCHAR(36) PRIMARY KEY,
            full_name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL UNIQUE,
            organization VARCHAR(255) NOT NULL,
            contact_number VARCHAR(30) NOT NULL,
            checked_in INT NOT NULL DEFAULT 0,
            checked_in_at VARCHAR(40),
            registered_at VARCHAR(40) NOT NULL
        )
        """
    )


# Runs when the app starts (also under gunicorn on Render).
init_db()


# ---------------------------------------------------------------- helpers
def is_admin():
    """Staff check. No ADMIN_KEY: allowed on your own computer, denied on Render."""
    if not ADMIN_KEY:
        return not os.environ.get("RENDER")
    supplied = request.headers.get("X-Admin-Key") or request.args.get("key", "")
    return hmac.compare_digest(supplied, ADMIN_KEY)


# ---------------------------------------------------------------- pages
@app.route("/")
def index():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/style.css")
def style():
    return send_from_directory(BASE_DIR, "style.css")


@app.route("/script.js")
def script():
    return send_from_directory(BASE_DIR, "script.js")


# ---------------------------------------------------------------- API
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    organization = (data.get("organization") or "").strip()
    contact_number = (data.get("contact_number") or "").strip()

    if not (full_name and organization):
        return jsonify(error="Name and organization are required."), 400
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        return jsonify(error="Please enter a valid email address."), 400
    if not re.match(r"^[0-9+\-\s()]{7,15}$", contact_number):
        return jsonify(error="Please enter a valid contact number."), 400

    ticket_id = str(uuid.uuid4())
    try:
        query(
            "INSERT INTO attendees (id, full_name, email, organization, contact_number, registered_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (ticket_id, full_name, email, organization, contact_number, now_text()),
        )
    except IntegrityError:
        return jsonify(error="This email is already registered."), 409

    # NEXT STEPS GO HERE: generate the QR code from ticket_id (Step 2) and
    # email it (Step 3). See the separate "other parts" files.
    return jsonify(id=ticket_id), 201


# Staff-only list so the team can verify that entries are saved.
# Open: /api/attendees?key=YOUR_ADMIN_KEY
@app.route("/api/attendees")
def list_attendees():
    if not is_admin():
        return jsonify(error="Staff key required."), 401
    return jsonify(query("SELECT * FROM attendees ORDER BY registered_at DESC", (), "all"))


if __name__ == "__main__":
    app.run(debug=True)
