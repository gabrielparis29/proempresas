import base64
import json

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine

SEARCH_CLIENTS = text("""
    SELECT c.client_id, pd.client_name, pd.user_document_type, pd.client_document_number
    FROM client c
    JOIN personal_data pd ON pd.client_id = c.client_id
    WHERE (:q = '' OR pd.client_name ILIKE '%' || :q || '%' OR pd.client_document_number ILIKE '%' || :q || '%')
      AND (CAST(:after_name AS text) IS NULL
           OR (pd.client_name, c.client_id) > (CAST(:after_name AS text), CAST(:after_id AS uuid)))
    ORDER BY pd.client_name, c.client_id
    LIMIT :limit
""")

FIND_CLIENT_EXISTS = text("SELECT 1 FROM client WHERE client_id = :client_id")

FIND_CONSOLIDATED_CLIENT = text("""
    SELECT c.client_id, c.client_type_id, pd.client_name, pd.user_document_type, pd.client_document_number,
           pd.birth_date, pd.client_ciiu_code, pd.client_email, pd.client_contact_number,
           pd.client_main_address, pd.client_height, pd.client_weight, pd.qualitative_report, pd.owns_real_estate
    FROM client c
    JOIN personal_data pd ON pd.client_id = c.client_id
    WHERE c.client_id = :client_id AND pd.client_ciiu_code IS NOT NULL
""")

FIND_FAMILY_REFERENCES = text("""
    SELECT family_reference_id, reference_name, reference_contact_number, reference_occupation, kinship_id, observations
    FROM family_references WHERE client_id = :client_id ORDER BY family_reference_id
""")

FIND_SECTOR_REFERENCES = text("""
    SELECT sector_reference_id, name, reference_address, observations
    FROM sector_references WHERE client_id = :client_id ORDER BY sector_reference_id
""")

FIND_COMMERCIAL_REFERENCES = text("""
    SELECT commercial_reference_id, name, reference_address, reference_contact_number, reference_business_relation,
           reference_birth_date, payment_method_id, reference_amount, observations
    FROM commercial_references WHERE client_id = :client_id ORDER BY commercial_reference_id
""")

FIND_CLIENT_LOANS = text("""
    SELECT loan_id, client_id, loan_status_id, loan_destination_id, intended_ciiu_code, loan_payment_frequency_id,
           portfolio_id, loan_amount, loan_term, loan_rate, payday, insurance_value, monthly_fee, created_at
    FROM loan_data WHERE client_id = :client_id AND intended_ciiu_code IS NOT NULL ORDER BY created_at
""")

FIND_CONSOLIDATED_LOAN = text("""
    SELECT loan_id, client_id, loan_status_id, loan_destination_id, intended_ciiu_code, loan_payment_frequency_id,
           portfolio_id, loan_amount, loan_term, loan_rate, payday, insurance_value, monthly_fee, created_at
    FROM loan_data WHERE loan_id = :loan_id AND intended_ciiu_code IS NOT NULL
""")

FIND_PERSONAL_GUARANTEES = text("""
    SELECT personal_guarantee_id, personal_guarantee_kinship_id, name, personal_guarantee_type_id,
           user_document_type, guarantee_document_number
    FROM personal_guarantee WHERE loan_id = :loan_id ORDER BY personal_guarantee_id
""")

FIND_PROPERTY_GUARANTEE = text("""
    SELECT property_guarantee_id, property_type_id, property_registration_number,
           property_commercial_value, property_cadastral_value, fire_insurance_value, description
    FROM property_guarantee WHERE loan_id = :loan_id
""")

FIND_VEHICULAR_GUARANTEE = text("""
    SELECT vehicular_guarantee_id, vehicle_type_id, license_plate, market_value, real_value, description
    FROM vehicular_guarantee WHERE loan_id = :loan_id
""")

FIND_EXTRA_GUARANTEE = text("""
    SELECT extra_guarantee_id, identification_number, market_value, real_value, description
    FROM extra_guarantee WHERE loan_id = :loan_id
""")


def encode_client_cursor(client_name, client_id):
    data = json.dumps([client_name, str(client_id)]).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("utf-8")


def decode_client_cursor(cursor):
    try:
        client_name, client_id = json.loads(base64.urlsafe_b64decode(cursor.encode("utf-8")))
        return client_name, client_id
    except (ValueError, TypeError):
        raise RequestValidationError([{"loc": ["query", "cursor"], "msg": "Invalid cursor", "type": "value_error"}]) 


def search_clients(q, limit, cursor):
    """Up to limit clients, alphabetical by name, plus next_cursor (None on the last page)."""
    after_name, after_id = decode_client_cursor(cursor) if cursor else (None, None)
    with engine.connect() as connection:
        rows = connection.execute(SEARCH_CLIENTS, {
            "q": q or "", "after_name": after_name, "after_id": after_id, "limit": limit + 1
        }).mappings().all()
    page = rows[:limit]
    has_next_page = len(rows) > limit
    next_cursor = encode_client_cursor(page[-1]["client_name"], page[-1]["client_id"]) if has_next_page else None
    return page, next_cursor


def client_exists(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_CLIENT_EXISTS, {"client_id": client_id}).first() is not None


def find_consolidated_client(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_CONSOLIDATED_CLIENT, {"client_id": client_id}).mappings().first()


def find_family_references(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_FAMILY_REFERENCES, {"client_id": client_id}).mappings().all()


def find_sector_references(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_SECTOR_REFERENCES, {"client_id": client_id}).mappings().all()


def find_commercial_references(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_COMMERCIAL_REFERENCES, {"client_id": client_id}).mappings().all()


def find_client_loans(client_id):
    with engine.connect() as connection:
        return connection.execute(FIND_CLIENT_LOANS, {"client_id": client_id}).mappings().all()


def find_consolidated_loan(loan_id):
    with engine.connect() as connection:
        return connection.execute(FIND_CONSOLIDATED_LOAN, {"loan_id": loan_id}).mappings().first()


def find_personal_guarantees(loan_id):
    with engine.connect() as connection:
        return connection.execute(FIND_PERSONAL_GUARANTEES, {"loan_id": loan_id}).mappings().all()


def find_property_guarantee(loan_id):
    with engine.connect() as connection:
        return connection.execute(FIND_PROPERTY_GUARANTEE, {"loan_id": loan_id}).mappings().first()


def find_vehicular_guarantee(loan_id):
    with engine.connect() as connection:
        return connection.execute(FIND_VEHICULAR_GUARANTEE, {"loan_id": loan_id}).mappings().first()


def find_extra_guarantee(loan_id):
    with engine.connect() as connection:
        return connection.execute(FIND_EXTRA_GUARANTEE, {"loan_id": loan_id}).mappings().first()
    
    

