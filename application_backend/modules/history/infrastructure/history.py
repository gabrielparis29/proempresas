import base64
import json
from datetime import datetime

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine

FIND_COMPLETED_YEARS = text("""
    SELECT DISTINCT EXTRACT(YEAR FROM pi.completed_at AT TIME ZONE 'America/Bogota')::int AS year
    FROM process_instance pi
    JOIN process_instance_assignments pa ON pa.process_instance_id = pi.process_instance_id AND pa.user_id = :user_id
    WHERE pi.process_instance_status_id = 1
    ORDER BY year DESC
""")

FIND_DOCUMENTS = text("""
    SELECT d.document_id, d.process_instance_id, d.document_type_id, d.document_status_id,
           d.generated_at, d.approved_at, d.approved_by_user_id, u.name AS approved_by_name
    FROM document d
    LEFT JOIN users u ON u.user_id = d.approved_by_user_id
    WHERE d.process_instance_id = :process_instance_id
    ORDER BY d.generated_at NULLS LAST
""")


def encode_history_cursor(completed_at, process_instance_id):
    data = json.dumps([completed_at.isoformat(), str(process_instance_id)]).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("utf-8")


def decode_history_cursor(cursor):
    try:
        completed_at, process_instance_id = json.loads(base64.urlsafe_b64decode(cursor.encode("utf-8")))
        return datetime.fromisoformat(completed_at), process_instance_id
    except (ValueError, TypeError):
        raise RequestValidationError([{"loc": ["query", "cursor"], "msg": "Invalid cursor", "type": "value_error"}])


def list_history_years(user_id):
    """Years (America/Bogotá) with at least one completed instance the caller was involved in, newest first."""
    with engine.connect() as connection:
        rows = connection.execute(FIND_COMPLETED_YEARS, {"user_id": user_id}).all()
    return [row.year for row in rows]


def list_history(user_id, year, q, limit, cursor):
    """Up to limit finished visits the caller was involved in, newest completed_at first.

    Built per call, not as a module-level constant like the other queries here, because the
    number of search words in q changes how many AND-clauses the query needs.
    """
    after_completed_at, after_id = decode_history_cursor(cursor) if cursor else (None, None)
    params = {
        "user_id": user_id, "year": year, "after_completed_at": after_completed_at,
        "after_id": after_id, "limit": limit + 1,
    }
    # Every word must match the client name, document number, process name, or a date
    # (YYYY, YYYY-MM or YYYY-MM-DD) -- a date is a prefix match, everything else a substring.
    clauses = []
    for i, word in enumerate((q or "").split()):
        sub_key, date_key = f"sub{i}", f"date{i}"
        params[sub_key], params[date_key] = f"%{word}%", f"{word}%"
        clauses.append(f"""(
            pd.client_name ILIKE :{sub_key} OR pd.client_document_number ILIKE :{sub_key}
            OR p.name ILIKE :{sub_key}
            OR to_char(pi.completed_at AT TIME ZONE 'America/Bogota', 'YYYY-MM-DD') LIKE :{date_key}
        )""")
    search_sql = (" AND " + " AND ".join(clauses)) if clauses else ""

    query = text(f"""
        SELECT pi.process_instance_id, pi.completed_at, pi.process_id, p.name AS process_name,
               pi.client_id, pd.client_name, pd.user_document_type, pd.client_document_number,
               doc.document_id
        FROM process_instance pi
        JOIN process_instance_assignments pa ON pa.process_instance_id = pi.process_instance_id AND pa.user_id = :user_id
        JOIN process p ON p.process_id = pi.process_id
        JOIN personal_data pd ON pd.client_id = pi.client_id
        JOIN document doc ON doc.process_instance_id = pi.process_instance_id AND doc.document_status_id = 5
        WHERE pi.process_instance_status_id = 1
          AND (CAST(:year AS integer) IS NULL
               OR EXTRACT(YEAR FROM pi.completed_at AT TIME ZONE 'America/Bogota') = :year)
          AND (CAST(:after_completed_at AS timestamptz) IS NULL
               OR (pi.completed_at, pi.process_instance_id)
                  < (CAST(:after_completed_at AS timestamptz), CAST(:after_id AS uuid)))
          {search_sql}
        ORDER BY pi.completed_at DESC, pi.process_instance_id DESC
        LIMIT :limit
    """)
    with engine.connect() as connection:
        rows = connection.execute(query, params).mappings().all()
    page = rows[:limit]
    has_next_page = len(rows) > limit
    next_cursor = encode_history_cursor(page[-1]["completed_at"], page[-1]["process_instance_id"]) if has_next_page else None
    return page, next_cursor


def find_documents(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_DOCUMENTS, {"process_instance_id": process_instance_id}).mappings().all()