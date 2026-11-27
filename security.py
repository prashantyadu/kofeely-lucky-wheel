"""Small helpers for secrets: hashing the PIN/password and making random tokens.

The Spin PIN and the admin password are never stored as plain text. We store a
salted hash, so even someone who opens the database file cannot read them.
"""
import hashlib
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

# How many times PBKDF2 repeats. More = slower for an attacker, but also a bit
# slower for us. (The tests lower this number so they run fast.)
ITERATIONS = 200_000


def hash_secret(secret):
    """Turn a PIN or password into a salted hash that is safe to store."""
    return generate_password_hash(secret, method="pbkdf2:sha256:%d" % ITERATIONS)


def check_secret(stored_hash, attempt):
    """True if `attempt` matches the stored hash."""
    if not stored_hash:
        return False
    return check_password_hash(stored_hash, attempt)


def new_token():
    """A long random string for cookies (spin tickets and admin sessions)."""
    return secrets.token_urlsafe(32)


def hash_token(token):
    """We store only the hash of a token, never the token itself."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
