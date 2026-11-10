from sqlalchemy import text

from database import engine

FIND_USER = text("""
    SELECT u.user_id, u.name, u.user_status_id, t.tier_code, t.description
    FROM users u
    JOIN tier t USING (tier_code)
    WHERE u.user_id = :user_id
""")


def find_user(user_id):
    with engine.connect() as connection:
        return connection.execute(FIND_USER, {"user_id": user_id}).mappings().first()