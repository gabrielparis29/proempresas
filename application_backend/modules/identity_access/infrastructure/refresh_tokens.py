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


def create_refresh_token(user_id):
    """Starts a new session family and returns the raw token for the cookie."""
    token = secrets.token_urlsafe(32)
    with engine.begin() as connection:
        connection.execute(CREATE_REFRESH_TOKEN, {
            "token_hash": hashlib.sha256(token.encode()).hexdigest(),
            "user_id": user_id,
            "family_id": uuid.uuid4(),
            "days": REFRESH_TOKEN_DAYS,
        })
    return token