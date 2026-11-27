"""Checks for everything an admin can type.

The server always re-checks these rules, because the browser can be bypassed.
Every function returns (clean_value, error_message). Exactly one of the two is None.
"""
import re

OFFER_COUNT = 8
MAX_OFFER_TEXT = 24
MAX_SENTENCE = 80

_PIN_RE = re.compile(r"[0-9]{4,8}")
_WHOLE_NUMBER_RE = re.compile(r"[0-9]{1,3}")


def check_pin(value):
    """Spin PIN: 4 to 8 digits."""
    if isinstance(value, str) and _PIN_RE.fullmatch(value.strip()):
        return value.strip(), None
    return None, "Spin PIN must be 4 to 8 digits."


def check_password(value):
    """Admin password: at least 8 characters (we also cap it at 128)."""
    if isinstance(value, str) and 8 <= len(value) <= 128:
        return value, None
    return None, "Admin password must be 8 to 128 characters."


def _whole_number(value):
    """Return value as an int if it is a whole number, otherwise None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and _WHOLE_NUMBER_RE.fullmatch(value.strip()):
        return int(value.strip())
    return None


def _text(value, max_length):
    """Trim the text and check its length. Returns the clean text or None."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if 1 <= len(value) <= max_length and value.isprintable():
        return value
    return None


def check_offers(raw):
    """The 8 offers from Page 7: text, frequency per 100 spins, sentence."""
    if not isinstance(raw, list) or len(raw) != OFFER_COUNT:
        return None, "Please send exactly %d offers." % OFFER_COUNT

    clean = []
    total = 0
    for number, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            return None, "Offer %d is not valid." % number
        text = _text(item.get("text"), MAX_OFFER_TEXT)
        if text is None:
            return None, "Offer %d: the offer text must be 1 to %d characters." % (number, MAX_OFFER_TEXT)
        sentence = _text(item.get("sentence"), MAX_SENTENCE)
        if sentence is None:
            return None, "Offer %d: the sentence must be 1 to %d characters." % (number, MAX_SENTENCE)
        frequency = _whole_number(item.get("frequency"))
        if frequency is None or not 0 <= frequency <= 100:
            return None, "Offer %d: the frequency must be a whole number from 0 to 100." % number
        total += frequency
        clean.append({"text": text, "frequency": frequency, "sentence": sentence})

    if total != 100:
        return None, "Frequencies must add up to 100 (now %d)" % total
    return clean, None
