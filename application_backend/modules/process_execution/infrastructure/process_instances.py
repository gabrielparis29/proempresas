import base64
import json
from datetime import datetime

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine
from modules.client_process_data.infrastructure.clients import create_client, find_client_by_document

FIND_OPEN_INSTANCE = text("""
    SELECT process_instance_id FROM process_instance
    WHERE client_id = :client_id AND process_id = :process_id AND process_instance_status_id = 0
""")

INSERT_PROCESS_INSTANCE = text("""
    INSERT INTO process_instance
        (process_id, client_id, loan_id, initiating_user_id, current_responsible_user_id, process_instance_status_id)
    VALUES (:process_id, :client_id, :loan_id, :user_id, :user_id, 0)
    RETURNING process_instance_id, started_at
""")

INSERT_PROCESS_DATA = text(
    "INSERT INTO process_data (process_instance_id, consolidation_status_id) VALUES (:process_instance_id, 0)"
)

INSERT_ASSIGNMENT = text("""
    INSERT INTO process_instance_assignments (process_instance_id, user_id, assigned_by_user_id)
    VALUES (:process_instance_id, :user_id, :user_id)
""")

INSTANCE_FIELDS = """
    pi.process_instance_id, pi.process_id, p.name AS process_name,
    pi.client_id, pd.client_name, pd.user_document_type, pd.client_document_number,
    pi.started_at, COALESCE(pda.completion_percent, 0) AS completion_percent
"""

LIST_PENDING = text(f"""
    SELECT {INSTANCE_FIELDS}
    FROM process_instance pi
    JOIN process p ON p.process_id = pi.process_id
    JOIN personal_data pd ON pd.client_id = pi.client_id
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    WHERE pi.current_responsible_user_id = :user_id
      AND pi.process_instance_status_id = :status
      AND (:q = '' OR pd.client_name ILIKE '%' || :q || '%' OR pd.client_document_number ILIKE '%' || :q || '%')
      AND (CAST(:after_started_at AS timestamptz) IS NULL
           OR (pi.started_at, pi.process_instance_id) < (CAST(:after_started_at AS timestamptz), CAST(:after_id AS uuid)))
    ORDER BY pi.started_at DESC, pi.process_instance_id DESC
    LIMIT :limit
""")

FIND_INSTANCE = text(f"""
    SELECT {INSTANCE_FIELDS},
           pi.loan_id, pi.initiating_user_id, iu.name AS initiating_user_name,
           pi.current_responsible_user_id, ru.name AS current_responsible_user_name,
           pi.current_step, pi.process_instance_status_id, pi.completed_at
    FROM process_instance pi
    JOIN process p ON p.process_id = pi.process_id
    JOIN personal_data pd ON pd.client_id = pi.client_id
    JOIN users iu ON iu.user_id = pi.initiating_user_id
    JOIN users ru ON ru.user_id = pi.current_responsible_user_id
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    WHERE pi.process_instance_id = :process_instance_id
""")

FIND_ASSIGNMENT = text("""
    SELECT 1 FROM process_instance_assignments
    WHERE process_instance_id = :process_instance_id AND user_id = :user_id
    LIMIT 1
""")


def start_process_instance(user_id, process_id, user_document_type, client_document_number, client_name, upload_ids):
    """One transaction: the client (if new), its loan, and the ProcessInstance.

    Returns {"outcome": "duplicate", "client_id", "process_instance_id" (or None)},
    {"outcome": "upload_missing"}, or {"outcome": "started", "process_instance_id", "client_id", "loan_id", "started_at"}.
    """
    with engine.begin() as connection:
        existing_client_id = find_client_by_document(connection, user_document_type, client_document_number)
        if existing_client_id is not None:
            open_instance = connection.execute(FIND_OPEN_INSTANCE, {
                "client_id": existing_client_id, "process_id": process_id,
            }).first()
            return {
                "outcome": "duplicate",
                "client_id": existing_client_id,
                "process_instance_id": open_instance.process_instance_id if open_instance else None,
            }

        if upload_ids:
            # Uploads don't exist until M13 adds MinIO; any id given here is necessarily unknown.
            return {"outcome": "upload_missing"}

        client_id, loan_id = create_client(connection, user_id, user_document_type, client_document_number, client_name)
        instance = connection.execute(INSERT_PROCESS_INSTANCE, {
            "process_id": process_id, "client_id": client_id, "loan_id": loan_id, "user_id": user_id,
        }).one()
        connection.execute(INSERT_PROCESS_DATA, {"process_instance_id": instance.process_instance_id})
        connection.execute(INSERT_ASSIGNMENT, {"process_instance_id": instance.process_instance_id, "user_id": user_id})
        return {
            "outcome": "started",
            "process_instance_id": instance.process_instance_id,
            "client_id": client_id,
            "loan_id": loan_id,
            "started_at": instance.started_at,
        }


def encode_instance_cursor(started_at, process_instance_id):
    data = json.dumps([started_at.isoformat(), str(process_instance_id)]).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("utf-8")


def decode_instance_cursor(cursor):
    try:
        started_at, instance_id = json.loads(base64.urlsafe_b64decode(cursor.encode("utf-8")))
        return datetime.fromisoformat(started_at), instance_id
    except (ValueError, TypeError):
        raise RequestValidationError([{"loc": ["query", "cursor"], "msg": "Invalid cursor", "type": "value_error"}])


def list_pending_instances(user_id, status, q, limit, cursor):
    """Up to limit PENDIENTES cards, newest first, plus next_cursor (None on the last page)."""
    after_started_at, after_id = decode_instance_cursor(cursor) if cursor else (None, None)
    with engine.connect() as connection:
        rows = connection.execute(LIST_PENDING, {
            "user_id": user_id, "status": status, "q": q or "",
            "after_started_at": after_started_at, "after_id": after_id, "limit": limit + 1,
        }).mappings().all()
    page = rows[:limit]
    has_next_page = len(rows) > limit
    next_cursor = encode_instance_cursor(page[-1]["started_at"], page[-1]["process_instance_id"]) if has_next_page else None
    return page, next_cursor


def find_process_instance(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_INSTANCE, {"process_instance_id": process_instance_id}).mappings().first()


def is_involved(process_instance_id, user_id):
    with engine.connect() as connection:
        return connection.execute(FIND_ASSIGNMENT, {
            "process_instance_id": process_instance_id, "user_id": user_id,
        }).first() is not None