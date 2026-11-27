"""All the database code lives in this one file (SQLite, from Python's standard library).

Tables
  settings       the Spin PIN hash, the admin password hash and the current "round"
  offers         the 8 offers (text, how often per 100 spins, sentence)
  bag            the shuffled tickets that decide which offer comes next
  spin_tickets   one row per correct PIN entry; a ticket allows exactly ONE spin
  admin_sessions who is logged in as admin

Every change that must not be interrupted happens inside `transaction()`.
It takes SQLite's write lock first, so two spins at the same moment are handled
one after the other and can never draw the same ticket.
"""
import os
import random
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from security import hash_secret

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "kofeely.db"

# ---- Starting data (applied once, on the very first run) -------------------
SEED_PIN = "7236"
SEED_ADMIN_PASSWORD = "11OctKofeelyCoffee"
SEED_OFFERS = [
    {"text": "10% Off", "frequency": 20, "sentence": "Woh!"},
    {"text": "15% Off", "frequency": 20, "sentence": "Woh!"},
    {"text": "20% Off", "frequency": 15, "sentence": "Wohh!"},
    {"text": "30% Off", "frequency": 15, "sentence": "Wooh!"},
    {"text": "40% Off", "frequency": 10, "sentence": "Woohh!"},
    {"text": "50% Off", "frequency": 10, "sentence": "Woohhh!!"},
    {"text": "65% Off", "frequency": 7, "sentence": "Woooohhhhh!!!"},
    {"text": "80% Off", "frequency": 3, "sentence": "Wohhhh!!!!"},
]

# The arrow can stop at 8 squares: N, NE, E, SE, S, SW, W, NW.
SQUARE_COUNT = 8

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS offers (
    slot       INTEGER PRIMARY KEY CHECK (slot BETWEEN 1 AND 8),
    offer_text TEXT    NOT NULL,
    frequency  INTEGER NOT NULL CHECK (frequency BETWEEN 0 AND 100),
    sentence   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS bag (
    position INTEGER PRIMARY KEY AUTOINCREMENT,
    slot     INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS spin_tickets (
    token_hash TEXT PRIMARY KEY,
    round      INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    used_at    INTEGER,
    slot       INTEGER,
    square     INTEGER,
    offer_text TEXT,
    sentence   TEXT
);
CREATE TABLE IF NOT EXISTS admin_sessions (
    token_hash TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
"""

# SystemRandom uses the operating system's random source (not guessable).
_rng = random.SystemRandom()


# ---- Connecting -------------------------------------------------------------
def connect(path=None):
    """Open the database file (it is created if it does not exist yet)."""
    path = path or os.environ.get("KOFEELY_DB") or str(DEFAULT_DB_PATH)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # isolation_level=None means "autocommit": we start transactions ourselves.
    conn = sqlite3.connect(str(path), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def transaction(conn):
    """BEGIN IMMEDIATE takes the write lock straight away, then COMMIT or ROLLBACK."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def init_db(conn):
    """Create the tables and, on the very first run only, add the starting data."""
    conn.executescript(SCHEMA)
    with transaction(conn):
        if get_setting(conn, "pin_hash") is None:
            set_setting(conn, "pin_hash", hash_secret(SEED_PIN))
            set_setting(conn, "admin_hash", hash_secret(SEED_ADMIN_PASSWORD))
            set_setting(conn, "round", 1)
            _replace_offers(conn, SEED_OFFERS)


# ---- Settings ---------------------------------------------------------------
def get_setting(conn, key):
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(conn, key, value):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))


def get_round(conn):
    """The round number goes up every time the Spin PIN is changed."""
    return int(get_setting(conn, "round") or 1)


def change_pin(conn, new_pin):
    """Save a new Spin PIN and start a new round (so everyone may spin again)."""
    new_hash = hash_secret(new_pin)
    with transaction(conn):
        set_setting(conn, "pin_hash", new_hash)
        set_setting(conn, "round", get_round(conn) + 1)


def change_admin_password(conn, new_password, keep_token_hash=None):
    """Save a new admin password and log everybody else out."""
    new_hash = hash_secret(new_password)
    with transaction(conn):
        set_setting(conn, "admin_hash", new_hash)
        conn.execute("DELETE FROM admin_sessions WHERE token_hash != ?", (keep_token_hash or "",))


# ---- Offers and the shuffled bag -------------------------------------------
def get_offers(conn):
    rows = conn.execute("SELECT slot, offer_text, frequency, sentence FROM offers ORDER BY slot").fetchall()
    return [
        {"slot": r["slot"], "text": r["offer_text"], "frequency": r["frequency"], "sentence": r["sentence"]}
        for r in rows
    ]


def _replace_offers(conn, offers):
    """Replace all 8 offers and start a fresh bag (call inside a transaction)."""
    conn.execute("DELETE FROM offers")
    for slot, offer in enumerate(offers, start=1):
        conn.execute(
            "INSERT INTO offers (slot, offer_text, frequency, sentence) VALUES (?, ?, ?, ?)",
            (slot, offer["text"], offer["frequency"], offer["sentence"]),
        )
    refill_bag(conn)


def save_offers(conn, offers):
    """Save the offers from Page 7. The new settings apply from the next spin."""
    with transaction(conn):
        _replace_offers(conn, offers)


def refill_bag(conn):
    """Fill the bag with 100 tickets (one per frequency point) and shuffle them."""
    tickets = []
    for row in conn.execute("SELECT slot, frequency FROM offers ORDER BY slot").fetchall():
        tickets.extend([row["slot"]] * row["frequency"])
    _rng.shuffle(tickets)
    conn.execute("DELETE FROM bag")
    conn.executemany("INSERT INTO bag (slot) VALUES (?)", [(slot,) for slot in tickets])


def draw_slot(conn):
    """Take the next ticket out of the bag (call inside a transaction).

    Tickets are drawn WITHOUT replacement. When the bag is empty it is refilled
    and reshuffled, so every block of 100 spins matches the frequencies exactly.
    """
    row = conn.execute("SELECT position, slot FROM bag ORDER BY position LIMIT 1").fetchone()
    if row is None:
        refill_bag(conn)
        row = conn.execute("SELECT position, slot FROM bag ORDER BY position LIMIT 1").fetchone()
    if row is None:
        raise RuntimeError("The bag is empty: the offers have no frequencies.")
    conn.execute("DELETE FROM bag WHERE position = ?", (row["position"],))
    return row["slot"]


# ---- Spin tickets ------------------------------------------------------------
def issue_ticket(conn, token_hash, round_number, now, lifetime):
    """Create a single-use spin ticket (called after a correct PIN)."""
    with transaction(conn):
        conn.execute("DELETE FROM spin_tickets WHERE created_at < ?", (now - 2 * 24 * 3600,))
        conn.execute(
            "INSERT INTO spin_tickets (token_hash, round, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_hash, round_number, now, now + lifetime),
        )


def get_ticket(conn, token_hash):
    return conn.execute("SELECT * FROM spin_tickets WHERE token_hash = ?", (token_hash,)).fetchone()


def ticket_state(ticket, current_round, now):
    """'ready' (can spin), 'spun' (already used, result stored) or 'none'.

    A ticket from an older round (the PIN was changed since) is 'none'.
    An unused ticket that is too old is 'none'. A used ticket keeps showing its
    result for as long as its round is current.
    """
    if ticket is None or ticket["round"] != current_round:
        return "none"
    if ticket["used_at"] is not None:
        return "spun"
    if ticket["expires_at"] <= now:
        return "none"
    return "ready"


def ticket_result(ticket):
    return {"offer": ticket["offer_text"], "sentence": ticket["sentence"], "square": ticket["square"]}


def spin(conn, token_hash, now):
    """Use up a ticket: draw the offer and pick the square, all in one transaction.

    Returns (outcome, round, result):
      ("ok", round, {...})  the first and only spin of this ticket
      ("used", None, None)  the ticket was already used
      ("invalid", None, None) no ticket, expired ticket, or an old round
    """
    with transaction(conn):
        ticket = get_ticket(conn, token_hash)
        current_round = get_round(conn)
        state = ticket_state(ticket, current_round, now)
        if state == "spun":
            return "used", None, None
        if state != "ready":
            return "invalid", None, None
        slot = draw_slot(conn)
        offer = conn.execute("SELECT offer_text, sentence FROM offers WHERE slot = ?", (slot,)).fetchone()
        # The square is chosen separately from the offer, so its position never hints at the prize.
        square = _rng.randrange(SQUARE_COUNT)
        conn.execute(
            "UPDATE spin_tickets SET used_at = ?, slot = ?, square = ?, offer_text = ?, sentence = ? "
            "WHERE token_hash = ?",
            (now, slot, square, offer["offer_text"], offer["sentence"], token_hash),
        )
    return "ok", current_round, {"offer": offer["offer_text"], "sentence": offer["sentence"], "square": square}


# ---- Admin sessions ----------------------------------------------------------
def create_admin_session(conn, token_hash, now, lifetime):
    with transaction(conn):
        conn.execute("DELETE FROM admin_sessions WHERE expires_at < ?", (now,))
        conn.execute("INSERT INTO admin_sessions (token_hash, expires_at) VALUES (?, ?)", (token_hash, now + lifetime))


def admin_session_valid(conn, token_hash, now):
    row = conn.execute(
        "SELECT 1 FROM admin_sessions WHERE token_hash = ? AND expires_at > ?", (token_hash, now)
    ).fetchone()
    return row is not None


def delete_admin_session(conn, token_hash):
    conn.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (token_hash,))
