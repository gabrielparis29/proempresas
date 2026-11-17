from sqlalchemy import text

from database import engine
from modules.identity_access.domain.credential.pin import hash_pin, verify_pin

MAX_WRONG_PINS = 5

# Checked against when the user has no credential, so every failure costs the same time.
DUMMY_HASH = hash_pin("0000")

FIND_LOGIN_USER = text("""
    SELECT u.user_id, u.name, u.user_status_id, t.tier_code, t.description,
           c.pin_hash, c.locked_until, c.locked_until > now() AS is_locked
    FROM users u
    JOIN tier t USING (tier_code)
    JOIN credential c USING (user_id)
    WHERE u.user_id = :user_id
    FOR UPDATE OF c
""")

COUNT_WRONG_PIN = text("""
    UPDATE credential
    SET failed_attempts = CASE WHEN failed_attempts + 1 >= :max THEN 0 ELSE failed_attempts + 1 END,
        locked_until = CASE WHEN failed_attempts + 1 >= :max THEN now() + interval '15 minutes' ELSE locked_until END
    WHERE user_id = :user_id
    RETURNING locked_until, locked_until > now() AS is_locked
""")

CLEAR_WRONG_PINS = text("UPDATE credential SET failed_attempts = 0, locked_until = NULL WHERE user_id = :user_id")

FIND_PIN_HASH = text("SELECT pin_hash FROM credential WHERE user_id = :user_id")

def check_pin(user_id, pin):
    """Returns ("ok", user), ("wrong", None) or ("locked", locked_until)."""
    with engine.begin() as connection:
        user = connection.execute(FIND_LOGIN_USER, {"user_id": user_id}).mappings().first()
        if user is None:
            verify_pin(DUMMY_HASH, pin)
            return "wrong", None
        if user["is_locked"]:
            return "locked", user["locked_until"]
        if verify_pin(user["pin_hash"], pin):
            connection.execute(CLEAR_WRONG_PINS, {"user_id": user_id})
            return "ok", user
        counted = connection.execute(COUNT_WRONG_PIN, {"user_id": user_id, "max": MAX_WRONG_PINS}).mappings().first()
        if counted["is_locked"]:
            return "locked", counted["locked_until"]
        return "wrong", None

def confirm_pin(user_id, pin):
    """A step-up confirmation (e.g. Aprobar) for an already-authenticated user: no lockout tracking,
    separate from login's -- a mistyped confirmation shouldn't strand someone out of the whole app."""
    with engine.connect() as connection:
        row = connection.execute(FIND_PIN_HASH, {"user_id": user_id}).first()
    return row is not None and verify_pin(row.pin_hash, pin)
