from sqlalchemy import text

from database import engine

QUERY = text("""
    SELECT u.user_id, u.name, t.tier_code, t.description
    FROM users u
    JOIN tier t USING (tier_code)
    WHERE u.user_status_id = 1
        AND (CAST(:name AS text) IS NULL OR (u.name COLLATE "es-x-icu", u.user_id) > (CAST(:name AS text) COLLATE "es-x-icu", CAST(:user_id AS uuid)))
    ORDER BY u.name COLLATE "es-x-icu", u.user_id
    LIMIT :limit
""")

def find_sign_in_options(limit, name=None, user_id=None):
    with engine.connect() as connection:
        return connection.execute(QUERY, {"limit": limit, "name": name, "user_id": user_id}).mappings().all()