"""Kofeely Lucky Wheel - the web server.

The pages are plain HTML files in public/. This file decides who may open them
and answers the small JSON requests the pages send (check the PIN, spin, admin
changes). The secrets (Spin PIN, admin password) are only ever checked here.

Run it with:  python app.py
"""
import os
import time
from functools import wraps
from pathlib import Path

from flask import Flask, abort, g, jsonify, redirect, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

import database as db
import security
import validators

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"

SPIN_COOKIE = "spin_ticket"
ADMIN_COOKIE = "admin_session"
TICKET_LIFETIME = 15 * 60               # an unused spin ticket expires after 15 minutes
SPIN_COOKIE_AGE = 24 * 60 * 60          # the browser keeps the ticket (and so the result) for a day
ADMIN_SESSION_LIFETIME = 12 * 60 * 60   # an admin login lasts 12 hours

# Every sentence the server sends back lives here, so it is easy to find and edit.
MESSAGES = {
    "wrong_pin": "Please ask the cart owner for the correct PIN.",
    "wrong_login": "Incorrect password, try again",
    "wrong_admin_password": "Enter the correct admin password",
    "login_required": "Please log in as admin first.",
    "pin_saved": "Spin PIN updated.",
    "password_saved": "Admin password updated.",
    "offers_saved": "Offers saved. They apply from the next spin.",
    "bad_request": "That request was not valid.",
}

STATIC_FOLDERS = ("assets", "css", "js")


def now():
    return int(time.time())


def create_app(db_path=None):
    """Build the app. `db_path` is only used by the tests (a temporary database)."""
    app = Flask(__name__, static_folder=None)
    app.config["DB_PATH"] = db_path
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024      # no request body bigger than 64 KB
    # Behind the host's HTTPS proxy, trust X-Forwarded-Proto so cookies get the Secure flag.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)

    # Create the tables and the starting data the first time the app runs.
    setup = db.connect(db_path)
    try:
        db.init_db(setup)
    finally:
        setup.close()

    # ---- Helpers --------------------------------------------------------------
    def get_db():
        """One database connection per request, closed automatically afterwards."""
        if "db" not in g:
            g.db = db.connect(app.config["DB_PATH"])
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def json_body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def set_cookie(response, name, token, max_age):
        # HttpOnly: JavaScript cannot read it. SameSite=Lax: other sites cannot send it with a POST.
        response.set_cookie(name, token, max_age=max_age, httponly=True, samesite="Lax",
                            secure=request.is_secure, path="/")

    def find_ticket():
        """The spin ticket belonging to this browser (from its cookie), or None."""
        token = request.cookies.get(SPIN_COOKIE)
        if not token:
            return None
        return db.get_ticket(get_db(), security.hash_token(token))

    # ---- Rules that apply to every request -------------------------------------
    @app.before_request
    def json_only_for_changes():
        # Our pages always send JSON. A plain cross-site <form> cannot, so this blocks CSRF.
        if request.path.startswith("/api/") and request.method in ("POST", "PUT", "DELETE"):
            if not request.is_json:
                return jsonify(ok=False, message=MESSAGES["bad_request"]), 415

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        )
        if response.mimetype in ("text/html", "application/json"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def page(filename):
        return send_from_directory(PUBLIC_DIR, filename)

    # ---- Static files (only these three folders are public) -----------------------
    @app.get("/<folder>/<path:filename>")
    def static_files(folder, filename):
        if folder not in STATIC_FOLDERS:
            abort(404)
        return send_from_directory(PUBLIC_DIR / folder, filename)

    # ---- Page 1: customer entry --------------------------------------------------
    @app.get("/")
    def home():
        return page("index.html")

    @app.post("/api/enter")
    def api_enter():
        """Customer typed the Spin PIN. A correct PIN gets a single-use spin ticket."""
        conn = get_db()
        pin = json_body().get("pin")
        if (not isinstance(pin, str) or len(pin) > 32
                or not security.check_secret(db.get_setting(conn, "pin_hash"), pin.strip())):
            return jsonify(ok=False, message=MESSAGES["wrong_pin"])

        current_round = db.get_round(conn)
        response = jsonify(ok=True)
        # If this browser already spun in this round, keep its used ticket: no second spin.
        existing = find_ticket()
        already_spun = (existing is not None and existing["round"] == current_round
                        and existing["used_at"] is not None)
        if not already_spun:
            token = security.new_token()
            db.issue_ticket(conn, security.hash_token(token), current_round, now(), TICKET_LIFETIME)
            set_cookie(response, SPIN_COOKIE, token, SPIN_COOKIE_AGE)
        return response

    # ---- Page 2: the lucky wheel ----------------------------------------------------
    def ticket_status():
        """(ticket, current round, state) for this browser. State: ready / spun / none."""
        conn = get_db()
        ticket = find_ticket()
        current_round = db.get_round(conn)
        return ticket, current_round, db.ticket_state(ticket, current_round, now())

    @app.get("/wheel")
    def wheel_page():
        # Only reachable after a correct PIN (a valid ticket, or a used one that still shows its result).
        _ticket, _round, state = ticket_status()
        if state == "none":
            return redirect("/")
        return page("wheel.html")

    @app.get("/api/wheel/state")
    def api_wheel_state():
        """Tells the wheel page whether this browser may spin, or shows the result it already got."""
        ticket, current_round, state = ticket_status()
        if state == "none":
            return jsonify(status="none", redirect="/"), 401
        body = {"status": state, "round": current_round}
        if state == "spun":
            body["result"] = db.ticket_result(ticket)
        return jsonify(body)

    @app.post("/api/spin")
    def api_spin():
        """The one and only spin of a ticket. The SERVER picks the offer and the square."""
        token = request.cookies.get(SPIN_COOKIE)
        if not token:
            return jsonify(ok=False, redirect="/"), 401
        outcome, round_number, result = db.spin(get_db(), security.hash_token(token), now())
        if outcome == "ok":
            return jsonify(ok=True, round=round_number, result=result)
        # Used ticket (409), or missing / expired / old-round ticket (401): back to Page 1.
        return jsonify(ok=False, redirect="/"), (409 if outcome == "used" else 401)

    # ---- Admin: who is logged in ----------------------------------------------------
    def admin_token_hash():
        token = request.cookies.get(ADMIN_COOKIE)
        return security.hash_token(token) if token else None

    def is_admin():
        token_hash = admin_token_hash()
        return token_hash is not None and db.admin_session_valid(get_db(), token_hash, now())

    def admin_page(view):
        """Pages 4-7: not logged in? Go to the login page (Page 3)."""
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not is_admin():
                return redirect("/admin/login")
            return view(*args, **kwargs)
        return wrapper

    def admin_api(view):
        """The admin APIs: not logged in? 401, and the page sends you to the login page."""
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not is_admin():
                return jsonify(ok=False, message=MESSAGES["login_required"], redirect="/admin/login"), 401
            return view(*args, **kwargs)
        return wrapper

    def admin_password_ok(conn, value):
        return isinstance(value, str) and len(value) <= 200 and security.check_secret(db.get_setting(conn, "admin_hash"), value)

    # ---- Page 3: admin login ---------------------------------------------------------
    @app.get("/admin/login")
    def admin_login_page():
        return page("admin-login.html")

    @app.post("/api/admin/login")
    def api_admin_login():
        conn = get_db()
        if not admin_password_ok(conn, json_body().get("password")):
            return jsonify(ok=False, message=MESSAGES["wrong_login"])
        token = security.new_token()
        db.create_admin_session(conn, security.hash_token(token), now(), ADMIN_SESSION_LIFETIME)
        response = jsonify(ok=True, redirect="/admin")
        set_cookie(response, ADMIN_COOKIE, token, ADMIN_SESSION_LIFETIME)
        return response

    @app.post("/api/admin/logout")
    def api_admin_logout():
        token_hash = admin_token_hash()
        if token_hash:
            db.delete_admin_session(get_db(), token_hash)
        response = jsonify(ok=True)
        response.delete_cookie(ADMIN_COOKIE, path="/")
        return response

    # ---- Pages 4-7: the admin area (all need an admin login) --------------------------
    @app.get("/admin")
    @admin_page
    def admin_menu_page():
        return page("admin.html")

    @app.get("/admin/pin")
    @admin_page
    def admin_pin_page():
        return page("admin-pin.html")

    @app.get("/admin/password")
    @admin_page
    def admin_password_page():
        return page("admin-password.html")

    @app.get("/admin/offers")
    @admin_page
    def admin_offers_page():
        return page("admin-offers.html")

    @app.post("/api/admin/pin")
    @admin_api
    def api_admin_pin():
        """Page 5. Needs the admin password again, then saves the new Spin PIN."""
        conn = get_db()
        data = json_body()
        if not admin_password_ok(conn, data.get("password")):
            return jsonify(ok=False, message=MESSAGES["wrong_admin_password"])
        new_pin, error = validators.check_pin(data.get("newPin"))
        if error:
            return jsonify(ok=False, message=error)
        db.change_pin(conn, new_pin)            # the old PIN stops working; a new round starts
        return jsonify(ok=True, message=MESSAGES["pin_saved"])

    @app.post("/api/admin/password")
    @admin_api
    def api_admin_password():
        """Page 6. Needs the current admin password, then saves the new one."""
        conn = get_db()
        data = json_body()
        if not admin_password_ok(conn, data.get("password")):
            return jsonify(ok=False, message=MESSAGES["wrong_admin_password"])
        new_password, error = validators.check_password(data.get("newPassword"))
        if error:
            return jsonify(ok=False, message=error)
        db.change_admin_password(conn, new_password, keep_token_hash=admin_token_hash())
        return jsonify(ok=True, message=MESSAGES["password_saved"])

    @app.get("/api/admin/offers")
    @admin_api
    def api_get_offers():
        return jsonify(ok=True, offers=db.get_offers(get_db()))

    @app.put("/api/admin/offers")
    @admin_api
    def api_put_offers():
        """Page 7. Validates all 8 rows on the server, then saves them at once."""
        offers, error = validators.check_offers(json_body().get("offers"))
        if error:
            return jsonify(ok=False, message=error)
        conn = get_db()
        db.save_offers(conn, offers)            # also starts a fresh shuffled bag
        return jsonify(ok=True, message=MESSAGES["offers_saved"], offers=db.get_offers(conn))

    return app


if __name__ == "__main__":
    # Local test server. On a real host the WSGI file (wsgi.py) is used instead.
    create_app().run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
