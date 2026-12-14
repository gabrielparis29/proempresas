from sqlalchemy import text

from database import engine
from modules.document_management.infrastructure.job_queue import QUEUE_ACTIVATION_EMAIL

FIND_USER = text("""
    SELECT u.user_id, u.name, u.user_status_id, t.tier_code, t.description,
           u.user_document_type, u.document_number, u.email, u.contact_number
    FROM users u
    JOIN tier t USING (tier_code)
    WHERE u.user_id = :user_id
""")

CREATE_USER = text("""
    INSERT INTO users (name, user_document_type, document_number, tier_code, email, contact_number, user_status_id)
    VALUES (:name, :user_document_type, :document_number, :tier_code, :email, :contact_number, 0)
    ON CONFLICT DO NOTHING
    RETURNING user_id
""")

FIND_DUPLICATE = text("""
    SELECT user_id,
           CASE WHEN email = :email THEN 'email'
                WHEN contact_number = :contact_number THEN 'contact_number'
                ELSE 'document_number' END AS field
    FROM users
    WHERE email = :email
       OR contact_number = :contact_number
       OR (user_document_type = :user_document_type AND document_number = :document_number)
    LIMIT 1
""")


FIND_EXECUTIVE_CODE = text("""
    SELECT code FROM executive_portfolio_code WHERE user_id = :user_id AND code_group = :code_group
""")

CREATE_EXECUTIVE_CODE = text("""
    INSERT INTO executive_portfolio_code (user_id, code_group, code) VALUES (:user_id, :code_group, :code)
""")

# finnet_finance_code is one combined pool shared by both portfolios; promociones_code/oscorp_code
# share their own combined pool of two-digit codes (relational_database migration 0027).
FIND_DUPLICATE_CODE = text("""
    SELECT user_id, 'finnet_finance_code' AS field FROM executive_portfolio_code
    WHERE code_group = 'finnet_finance' AND code = :finnet_finance_code
    UNION ALL
    SELECT user_id, 'promociones_code' FROM executive_portfolio_code
    WHERE code_group IN ('promociones', 'oscorp') AND code = :promociones_code
    UNION ALL
    SELECT user_id, 'oscorp_code' FROM executive_portfolio_code
    WHERE code_group IN ('promociones', 'oscorp') AND code = :oscorp_code
    LIMIT 1
""")


def find_user(user_id):
    with engine.connect() as connection:
        return connection.execute(FIND_USER, {"user_id": user_id}).mappings().first()


def find_executive_code(user_id, code_group):
    with engine.connect() as connection:
        return connection.execute(FIND_EXECUTIVE_CODE, {"user_id": user_id, "code_group": code_group}).scalar()


def create_user(values):
    """Returns ("created", user_id) or ("duplicate", {"user_id", "field"}). Queues the activation email in the same transaction."""
    with engine.begin() as connection:
        duplicate_code = connection.execute(FIND_DUPLICATE_CODE, values).mappings().first()
        if duplicate_code is not None:
            return "duplicate", duplicate_code
        user_id = connection.execute(CREATE_USER, values).scalar()
        if user_id is None:
            return "duplicate", connection.execute(FIND_DUPLICATE, values).mappings().first()
        for code_group, code in (
            ("finnet_finance", values["finnet_finance_code"]),
            ("promociones", values["promociones_code"]),
            ("oscorp", values["oscorp_code"]),
        ):
            connection.execute(CREATE_EXECUTIVE_CODE, {"user_id": user_id, "code_group": code_group, "code": code})
        connection.execute(QUEUE_ACTIVATION_EMAIL, {"user_id": user_id})
        return "created", user_id