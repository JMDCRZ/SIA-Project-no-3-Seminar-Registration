import hmac
import io
import os
import re
import uuid
import threading
from datetime import datetime, timedelta, timezone

import qrcode
from flask import Flask, jsonify, request, send_file, send_from_directory

#for automated email delivery
import smtplib
import ssl
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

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
    # checked_in / checked_in_at are filled in when the QR code is scanned.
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


UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def make_qr_png(text):
    """Turn text (the ticket ID) into a QR code PNG image in memory."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def send_ticket_email(to_email, full_name, ticket_id):
    # Create the email
    msg = EmailMessage()
    msg["Subject"] = "Your Seminar Registration Confirmation"
    msg["From"] = os.environ["SMTP_EMAIL"]
    msg["To"] = to_email

    msg.set_content(
        f"Hello {full_name}!\n\n"
        "Thank you for registering for our seminar.\n"
        "Your registration has been confirmed.\n"
        f"Your Ticket ID is: {ticket_id}\n\n"
        "Please present your QR code during check-in.\n\n"
        "Event Registration Team"
    )

    # Generate the QR code
    qr_buffer = make_qr_png(ticket_id)

    # Create HTML email
    html_body = f"""
    <html>
        <body>
            <h2>Hello, {full_name}!</h2>
            <p>Thank you for registering for our seminar.</p>
            <p>Your registration has been confirmed.</p>
            <p>Here is your QR ticket:</p>
            <img src="cid:ticket-qr" width="200">
            <p>Ticket ID: {ticket_id}</p>
            <p>Please present this QR code during check-in.</p>
            <p>Event Registration Team</p>
        </body>
    </html>
    """

    msg.add_alternative(html_body, subtype="html")

    # Attach QR code inline
    html_part = msg.get_payload()[-1]
    html_part.add_related(
        qr_buffer.getvalue(),
        maintype="image",
        subtype="png",
        cid="<ticket-qr>",
        filename="seminar-ticket.png",
        disposition="inline"
    )

    # Connect to Gmail SMTP
    context = ssl.create_default_context()

    with smtplib.SMTP(
        os.environ["SMTP_SERVER"],
        int(os.environ["SMTP_PORT"]),
        timeout=10
    ) as server:

        server.starttls(context=context)

        server.login(
            os.environ["SMTP_EMAIL"],
            os.environ["SMTP_PASSWORD"]
        )

        server.send_message(msg)


def send_ticket_email(to_email, full_name, ticket_id):
    msg = EmailMessage()

    msg["Subject"] = "Your Seminar Registration Confirmation"
    msg["From"] = os.environ["SMTP_EMAIL"]
    msg["To"] = to_email

    msg.set_content(
        f"Hello {full_name}!\n\n"
        "Thank you for registering for our seminar.\n"
        "Your registration has been confirmed.\n"
        f"Ticket ID: {ticket_id}\n\n"
        "Please present your QR code during check-in.\n\n"
        "Event Registration Team"
    )

    # Generate QR code
    qr_buffer = make_qr_png(ticket_id)

    # HTML email
    html_body = f"""
    <html>
        <body>
            <h2>Hello, {full_name}!</h2>
            <p>Thank you for registering for our seminar.</p>
            <p>Your registration has been confirmed.</p>
            <p>Here is your QR ticket:</p>
            <img src="cid:ticket-qr" width="200">
            <p>Ticket ID: {ticket_id}</p>
            <p>Please present this QR code during check-in.</p>
            <p>Event Registration Team</p>
        </body>
    </html>
    """

    msg.add_alternative(html_body, subtype="html")

    # Embed QR image
    html_part = msg.get_payload()[-1]

    html_part.add_related(
        qr_buffer.getvalue(),
        maintype="image",
        subtype="png",
        cid="<ticket-qr>",
        filename="seminar-ticket.png",
        disposition="inline"
    )

    # Send email through Gmail SMTP
    context = ssl.create_default_context()

    with smtplib.SMTP(
        os.environ["SMTP_SERVER"],
        int(os.environ["SMTP_PORT"]),
        timeout=10
    ) as server:

        server.starttls(context=context)

        server.login(
            os.environ["SMTP_EMAIL"],
            os.environ["SMTP_PASSWORD"]
        )

        server.send_message(msg)


def send_ticket_email_background(email, full_name, ticket_id):
    try:
        send_ticket_email(email, full_name, ticket_id)

        app.logger.info(
            "Confirmation email sent for ticket %s",
            ticket_id
        )

    except Exception:
        app.logger.exception(
            "Failed to send confirmation email for ticket %s",
            ticket_id
        )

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


# Check-in scanner page for the staff (the page is public, but the check-in
# API behind it needs the staff key).
@app.route("/scan")
def scan_page():
    return send_from_directory(BASE_DIR, "scan.html")


@app.route("/scan.js")
def scan_script():
    return send_from_directory(BASE_DIR, "scan.js")


@app.route("/attendees")
def attendees_page():
    return send_from_directory(BASE_DIR, "attendees.html")


@app.route("/attendees.js")
def attendees_script():
    return send_from_directory(BASE_DIR, "attendees.js")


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

    # Send email in the background so registration
    # does not have to wait for Gmail.
    threading.Thread(
    target=send_ticket_email_background,
    args=(email, full_name, ticket_id),
    daemon=True
    ).start()

    # Return the registration result immediately.
    return jsonify(
    id=ticket_id,
    qr_url="/api/qr/" + ticket_id + ".png",
    email_status="pending"
    ), 201

# Lets an attendee get their ticket back (for example after closing the tab).
# Both the email AND the contact number must match what they registered with.
@app.route("/api/recover", methods=["POST"])
def recover():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    contact_digits = re.sub(r"\D", "", data.get("contact_number") or "")

    row = query("SELECT id, contact_number FROM attendees WHERE email = %s", (email,), "one")
    saved_digits = re.sub(r"\D", "", row["contact_number"]) if row else ""
    if not row or not contact_digits or contact_digits != saved_digits:
        return jsonify(error="No registration found with that email and contact number."), 404
    return jsonify(id=row["id"], qr_url="/api/qr/" + row["id"] + ".png")


# The QR code image for one ticket. Add ?download=1 to make it a file download.
@app.route("/api/qr/<ticket_id>.png")
def qr_image(ticket_id):
    if not UUID_RE.match(ticket_id):
        return jsonify(error="Invalid ticket ID."), 400
    if not query("SELECT id FROM attendees WHERE id = %s", (ticket_id,), "one"):
        return jsonify(error="Ticket not found."), 404
    return send_file(
        make_qr_png(ticket_id),
        mimetype="image/png",
        as_attachment=request.args.get("download") == "1",
        download_name="seminar-qr-ticket.png",
        max_age=0,
    )


# Called by the scanner page (or a USB barcode scanner) with the scanned text.
@app.route("/api/checkin", methods=["POST"])
def checkin():
    if not is_admin():
        return jsonify(error="Staff key required."), 401

    data = request.get_json(silent=True) or {}
    ticket_id = (data.get("id") or "").strip().lower()
    if not UUID_RE.match(ticket_id):
        return jsonify(status="invalid", error="This is not a valid ticket QR code."), 400

    attendee = query(
        "SELECT full_name, organization, checked_in, checked_in_at FROM attendees WHERE id = %s",
        (ticket_id,),
        "one",
    )
    if not attendee:
        return jsonify(status="not_found", error="Ticket not found."), 404

    if attendee["checked_in"]:
        return jsonify(
            status="already_checked_in",
            full_name=attendee["full_name"],
            organization=attendee["organization"],
            checked_in_at=attendee["checked_in_at"],
        )

    # "AND checked_in = 0" stops two scanners from checking in the same person twice.
    checked_in_at = now_text()
    changed = query(
        "UPDATE attendees SET checked_in = 1, checked_in_at = %s WHERE id = %s AND checked_in = 0",
        (checked_in_at, ticket_id),
    )
    if not changed:
        return jsonify(status="already_checked_in", full_name=attendee["full_name"],
                       organization=attendee["organization"], checked_in_at=checked_in_at)
    return jsonify(
        status="checked_in",
        full_name=attendee["full_name"],
        organization=attendee["organization"],
        checked_in_at=checked_in_at,
    )


# Staff-only list so the team can verify that entries are saved.
# Open: /api/attendees?key=YOUR_ADMIN_KEY
@app.route("/api/attendees")
def list_attendees():
    if not is_admin():
        return jsonify(error="Staff key required."), 401
    return jsonify(query("SELECT * FROM attendees ORDER BY registered_at DESC", (), "all"))


# Resend confirmation email to an existing attendee
@app.route("/api/attendees/<ticket_id>/resend", methods=["POST"])
def resend_attendee_email(ticket_id):

    # Check staff authorization
    if not is_admin():
        return jsonify(error="Staff key required."), 401

    # Validate ticket ID
    if not UUID_RE.match(ticket_id):
        return jsonify(error="Invalid ticket ID."), 400

    # Find the attendee in the database
    attendee = query(
        "SELECT id, full_name, email FROM attendees WHERE id = %s",
        (ticket_id,),
        "one",
    )

    if not attendee:
        return jsonify(error="Attendee not found."), 404

    # Send the email in the background
    threading.Thread(
        target=send_ticket_email_background,
        args=(
            attendee["email"],
            attendee["full_name"],
            attendee["id"]
        ),
        daemon=True,
    ).start()

    return jsonify(
        message="Resend requested. Email is being sent."
    ), 202


if __name__ == "__main__":
    app.run(debug=True)
