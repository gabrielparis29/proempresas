import json

from sqlalchemy import text

from database import engine
from modules.client_process_data.infrastructure.consolidation import consolidate

FIND_ACTIVE_DOCUMENT = text("""
    SELECT document_id FROM document WHERE process_instance_id = :process_instance_id AND document_status_id != 3
""")

CREATE_DOCUMENT = text("""
    INSERT INTO document (document_status_id, document_type_id, process_instance_id)
    VALUES (0, :document_type_id, :process_instance_id)
    RETURNING document_id
""")

SET_CONSOLIDATION_STATUS = text("UPDATE process_data SET consolidation_status_id = :status WHERE process_data_id = :process_data_id")

FIND_DOCUMENT_FOR_ACCESS = text("""
    SELECT d.document_id, d.process_instance_id, d.document_type_id, d.document_status_id, d.storage_key,
           d.generated_at, d.approved_at, d.approved_by_user_id, u.name AS approved_by_name,
           d.section_pages, d.page_count, d.progress_current, d.progress_total,
           pi.current_responsible_user_id, pi.process_instance_status_id, pi.client_id, pi.loan_id,
           pi.process_id, pi.current_step, pda.process_data_id
    FROM document d
    JOIN process_instance pi ON pi.process_instance_id = d.process_instance_id
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    LEFT JOIN users u ON u.user_id = d.approved_by_user_id
    WHERE d.document_id = :document_id
""")

FIND_DOCUMENTS = text("""
    SELECT d.document_id, d.process_instance_id, d.document_type_id, d.document_status_id,
           d.generated_at, d.approved_at, d.approved_by_user_id, u.name AS approved_by_name,
           d.section_pages, d.page_count, d.progress_current, d.progress_total
    FROM document d
    LEFT JOIN users u ON u.user_id = d.approved_by_user_id
    WHERE d.process_instance_id = :process_instance_id
    ORDER BY d.generated_at NULLS LAST
""")

MARK_GENERATED = text("""
    UPDATE document SET document_status_id = 1, generated_at = now(), storage_key = :storage_key,
        section_pages = CAST(:section_pages AS jsonb), page_count = :page_count
    WHERE document_id = :document_id
""")

MARK_FAILED = text("UPDATE document SET document_status_id = 3 WHERE document_id = :document_id")

UPDATE_PROGRESS = text("""
    UPDATE document SET progress_current = :current, progress_total = :total WHERE document_id = :document_id
""")

START_REVIEW = text("UPDATE document SET document_status_id = 2 WHERE document_id = :document_id AND document_status_id = 1")

DELETE_DOCUMENT = text("DELETE FROM document WHERE document_id = :document_id")

COMPLETE_INSTANCE = text("UPDATE process_instance SET process_instance_status_id = 1, completed_at = now() WHERE process_instance_id = :process_instance_id")

CONSOLIDATE_PROCESS_DATA = text("UPDATE process_data SET consolidation_status_id = 2, consolidated_at = now() WHERE process_data_id = :process_data_id")

FINALIZE_DOCUMENT = text("""
    UPDATE document SET document_status_id = 5, approved_at = now(), approved_by_user_id = :user_id
    WHERE document_id = :document_id
""")

CIIU_CODE_EXISTS = text("SELECT 1 FROM ciiu_code WHERE ciiu_code = :code")

FIND_GENERATION_CONTEXT = text("""
    SELECT d.document_id, pi.process_instance_id, pi.process_id, p.name AS process_name,
           pi.current_step, pi.started_at, pda.process_data_id,
           pd.client_name, pd.user_document_type, pd.client_document_number,
           pi.current_responsible_user_id AS responsible_user_id,
           ru.name AS responsible_user_name, ld.consecutive_number
    FROM document d
    JOIN process_instance pi ON pi.process_instance_id = d.process_instance_id
    JOIN process p ON p.process_id = pi.process_id
    JOIN personal_data pd ON pd.client_id = pi.client_id
    JOIN users ru ON ru.user_id = pi.current_responsible_user_id
    JOIN loan_data ld ON ld.loan_id = pi.loan_id
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    WHERE d.document_id = :document_id
""")


def find_active_document(process_instance_id):
    with engine.connect() as connection:
        row = connection.execute(FIND_ACTIVE_DOCUMENT, {"process_instance_id": process_instance_id}).first()
    return row.document_id if row else None


def create_document(process_instance_id, process_data_id, document_type_id):
    with engine.begin() as connection:
        document_id = connection.execute(CREATE_DOCUMENT, {
            "process_instance_id": process_instance_id, "document_type_id": document_type_id,
        }).scalar_one()
        connection.execute(SET_CONSOLIDATION_STATUS, {"process_data_id": process_data_id, "status": 1})
    return document_id


def find_document_for_access(document_id):
    with engine.connect() as connection:
        return connection.execute(FIND_DOCUMENT_FOR_ACCESS, {"document_id": document_id}).mappings().first()


def find_documents(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_DOCUMENTS, {"process_instance_id": process_instance_id}).mappings().all()


def mark_generated(document_id, storage_key, section_pages, page_count):
    with engine.begin() as connection:
        connection.execute(MARK_GENERATED, {
            "document_id": document_id, "storage_key": storage_key,
            "section_pages": json.dumps(section_pages), "page_count": page_count,
        })


def mark_failed(document_id):
    with engine.begin() as connection:
        connection.execute(MARK_FAILED, {"document_id": document_id})


def update_document_progress(document_id, current, total):
    """Its own short transaction (like every other write here) so the frontend's poll sees each
    section land as soon as it's rendered, instead of only once the whole job commits."""
    with engine.begin() as connection:
        connection.execute(UPDATE_PROGRESS, {"document_id": document_id, "current": current, "total": total})


def start_review(document_id):
    with engine.begin() as connection:
        connection.execute(START_REVIEW, {"document_id": document_id})


def return_to_edit(document_id, process_data_id):
    """Deletes the document row and reopens editing. The caller deletes its S3 object after this commits."""
    with engine.begin() as connection:
        connection.execute(DELETE_DOCUMENT, {"document_id": document_id})
        connection.execute(SET_CONSOLIDATION_STATUS, {"process_data_id": process_data_id, "status": 0})


def ciiu_code_exists(code):
    with engine.connect() as connection:
        return connection.execute(CIIU_CODE_EXISTS, {"code": code}).first() is not None


def find_generation_context(document_id):
    with engine.connect() as connection:
        return connection.execute(FIND_GENERATION_CONTEXT, {"document_id": document_id}).mappings().first()


def approve_document(document_id, process_instance_id, process_data_id, client_id, loan_id, payload, user_id):
    """Aprobar: consolidates the draft, completes the visit and finalizes the document. One transaction."""
    with engine.begin() as connection:
        consolidate(connection, client_id, loan_id, payload)
        connection.execute(COMPLETE_INSTANCE, {"process_instance_id": process_instance_id})
        connection.execute(CONSOLIDATE_PROCESS_DATA, {"process_data_id": process_data_id})
        connection.execute(FINALIZE_DOCUMENT, {"document_id": document_id, "user_id": user_id})