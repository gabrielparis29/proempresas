import hashlib
import secrets
import uuid

from sqlalchemy import text

from database import engine

REFRESH_TOKEN_DAYS = 7

CREATE_REFRESH_TOKEN = text("""
    INSERT INTO refresh_token (token_hash, user_id, family_id, expires_at)
    VALUES (:token_hash, :user_id, :family_id, now() + make_interval(days => :days))
""")

FIND_REFRESH_TOKEN = text("""
    SELECT r.family_id, r.rotated_at IS NOT NULL AS is_rotated,
           r.revoked_at IS NULL AND r.expires_at > now() AS is_live,
           u.user_id, u.name, u.user_status_id, t.tier_code, t.description
    FROM refresh_token r
    JOIN users u USING (user_id)
    JOIN tier t USING (tier_code)
    WHERE r.token_hash = :token_hash
    FOR UPDATE OF r
""")

MARK_ROTATED = text("UPDATE refresh_token SET rotated_at = now() WHERE token_hash = :token_hash")

REVOKE_SESSION = text("""
    UPDATE refresh_token SET revoked_at = now()
    WHERE revoked_at IS NULL AND family_id = (
        SELECT family_id FROM refresh_token WHERE token_hash = :token_hash AND user_id = :user_id
    )
""")


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def save_new_token(connection, user_id, family_id):
    token = secrets.token_urlsafe(32)
    connection.execute(CREATE_REFRESH_TOKEN, {
        "token_hash": hash_token(token),
        "user_id": user_id,
        "family_id": family_id,
        "days": REFRESH_TOKEN_DAYS,
    })
    return token


def create_refresh_token(user_id):
    """Starts a new session family and returns the raw token for the cookie."""
    with engine.begin() as connection:
        return save_new_token(connection, user_id, uuid.uuid4())


def rotate_refresh_token(token):
    """Returns ("ok", user, new_token), ("invalid", None, None) or ("not_active", None, None)."""
    token_hash = hash_token(token)
    with engine.begin() as connection:
        found = connection.execute(FIND_REFRESH_TOKEN, {"token_hash": token_hash}).mappings().first()
        if found is None or not found["is_live"]:
            return "invalid", None, None
        if found["is_rotated"]:
            # An old token came back: someone may have stolen it, so end the whole session.
            connection.execute(REVOKE_SESSION, {"token_hash": token_hash, "user_id": found["user_id"]})
            return "invalid", None, None
        if found["user_status_id"] != 1:
            return "not_active", None, None
        connection.execute(MARK_ROTATED, {"token_hash": token_hash})
        return "ok", found, save_new_token(connection, found["user_id"], found["family_id"])


def revoke_session(token, user_id):
    """Ends the session the token belongs to, if it is this user's."""
    with engine.begin() as connection:
        connection.execute(REVOKE_SESSION, {"token_hash": hash_token(token), "user_id": user_id})