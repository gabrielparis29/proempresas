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

FIND_VALID_TOKEN = text("""
    SELECT u.name, t.tier_code, t.description, a.expires_at
    FROM activation_token a
    JOIN users u USING (user_id)
    JOIN tier t USING (tier_code)
    WHERE a.token_hash = :token_hash
        AND a.used_state = false
        AND a.expires_at > now()
        AND u.user_status_id = 0
""")
      
USE_TOKEN = text("""
    UPDATE activation_token a
    SET used_state = true
    FROM users u
    WHERE a.user_id = u.user_id
        AND a.token_hash = :token_hash
        AND a.used_state = false
        AND a.expires_at > now()
        AND u.user_status_id = 0
    RETURNING a.user_id
""") 

CREATE_CREDENTIAL = text("INSERT INTO credential (user_id, pin_hash) VALUES (:user_id, :pin_hash)")

ACTIVATE_USER = text("UPDATE users SET user_status_id = 1 WHERE user_id = :user_id")


def find_pending_user(user_id):
    with engine.connect() as connection:
        return connection.execute(FIND_PENDING_USER, {"user_id": user_id}).mappings().first()

def save_activation_token(user_id, token_hash):
    with engine.begin() as connection:
        connection.execute(SAVE_TOKEN, {"token_hash": token_hash, "user_id": user_id})
        
def find_valid_token(token_hash):
    with engine.connect() as connection:
        return connection.execute(FIND_VALID_TOKEN, {"token_hash": token_hash}).mappings().first()
    
def complete_activation(token_hash, pin_hash):
    with engine.begin() as connection:
        user_id = connection.execute(USE_TOKEN, {"token_hash": token_hash}).scalar()
        if user_id is None:
            return None
        connection.execute(CREATE_CREDENTIAL, {"user_id": user_id, "pin_hash": pin_hash})
        connection.execute(ACTIVATE_USER, {"user_id": user_id})
        return True