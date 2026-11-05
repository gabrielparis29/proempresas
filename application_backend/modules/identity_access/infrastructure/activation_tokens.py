from sqlalchemy import text
from database import engine

FIND_PENDING_USER = text("""
    SELECT name, email
    FROM users
    WHERE user_id = :user_id AND user_status_id = 0
""")

SAVE_TOKEN = text("""
    INSERT INTO activation_token (token_hash, user_id, expires_at)
    VALUES (:token_hash, :user_id, now() + interval '72 hours')
    ON CONFLICT (user_id) DO UPDATE
    SET token_hash = EXCLUDED.token_hash, expires_at = EXCLUDED.expires_at, used_state = false
""")


def find_pending_user(user_id):
    with engine.begin() as connection:
        return connection.execute(FIND_PENDING_USER, {"user_id": user_id}).mappings().first()

def save_activation_token(user_id, token_hash):
    with engine.begin() as connection:
        connection.execute(SAVE_TOKEN, {"token_hash": token_hash, "user_id": user_id})