from sqlalchemy import text

from database import engine

QUERY = text("""
    SELECT u.user_id, u.name, t.tier_code, t.description
    FROM users u
    JOIN tier t USING (tier_code)
    WHERE u.user_status_id = 1
    ORDER BY u.name, u.user_id
    LIMIT :limit
""")

def find_sign_in_options(limit):
    with engine.connect() as connection:
        return connection.execute(QUERY, {"limit": limit}).mappings().all()