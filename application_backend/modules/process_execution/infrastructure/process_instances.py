import base64
import json
from datetime import datetime

from fastapi.exceptions import RequestValidationError
from sqlalchemy import text

from database import engine
from modules.client_process_data.infrastructure.clients import create_client, find_client_by_document, update_client
from modules.client_process_data.infrastructure.process_data_entries import (
    REQUIRED_SECTIONS,
    compute_completion,
    count_client_operations,
    file_counts_of,
    requires_mortgage_for,
    update_completion_percent,
)
from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.uploads import attach_file

# Fotos de la actividad, Primer Contacto's optional Foto rápida -- the only file type Guardar
ACTIVITY_PHOTO_FILE_TYPE = 1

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
    "INSERT INTO process_data (process_instance_id, consolidation_status_id) VALUES (:process_instance_id, 0) "
    "RETURNING process_data_id"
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
    SELECT {INSTANCE_FIELDS}, vr.code AS viewport_rules_code, s.pending_label,
           COALESCE((pde.payload -> '_meta' ->> 'first_contact_locked')::boolean, false) AS first_contact_locked
    FROM process_instance pi
    JOIN process p ON p.process_id = pi.process_id
    JOIN personal_data pd ON pd.client_id = pi.client_id
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    JOIN process_subprocess psub ON psub.process_id = pi.process_id AND psub.step_position = pi.current_step
    JOIN subprocess s ON s.subprocess_id = psub.subprocess_id
    JOIN viewport_rules vr ON vr.viewport_rules_id = s.viewport_rules_id
    LEFT JOIN process_data_entry pde ON pde.process_data_id = pda.process_data_id AND pde.subprocess_id = s.subprocess_id
    WHERE pi.current_responsible_user_id = :user_id
      AND pi.process_instance_status_id = :status
      AND (:q = '' OR pd.client_name ILIKE '%' || :q || '%' OR pd.client_document_number ILIKE '%' || :q || '%')
      AND (CAST(:after_started_at AS timestamptz) IS NULL
           OR (pi.started_at, pi.process_instance_id) < (CAST(:after_started_at AS timestamptz), CAST(:after_id AS uuid)))
      -- Mirrors resumable_for exactly, so nothing ever shows here that Reanudar would then
      -- refuse: a subprocess with no viewport rule (code 0) always shows; one that hands off
      -- between viewports (Levantamiento's Primer Contacto -> desktop, and any future process
      -- using the same pattern) always shows on desktop (which can pick it up at either stage),
      -- but only shows on phone before that hand-off -- phone has nothing left to do with it after.
      AND (vr.code = 0 OR :viewport = 'desktop'
           OR NOT COALESCE((pde.payload -> '_meta' ->> 'first_contact_locked')::boolean, false))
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

FIND_INSTANCE_FOR_ACTION = text("""
    SELECT pi.process_instance_id, pi.process_id, pi.client_id, pi.loan_id, pi.current_step, pi.process_instance_status_id,
           pi.current_responsible_user_id, pda.process_data_id, pda.version, pda.consolidation_status_id
    FROM process_instance pi
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    WHERE pi.process_instance_id = :process_instance_id
""")

FIND_ENTRY_META = text("""
    SELECT COALESCE((payload -> '_meta' ->> 'first_contact_locked')::boolean, false) AS first_contact_locked
    FROM process_data_entry
    WHERE process_data_id = :process_data_id AND subprocess_id = :subprocess_id
""")

LOCK_FIRST_CONTACT = text("""
    INSERT INTO process_data_entry (process_data_id, subprocess_id, payload)
    VALUES (:process_data_id, :subprocess_id, jsonb_build_object('_meta', jsonb_build_object('first_contact_locked', true)))
    ON CONFLICT (process_data_id, subprocess_id) DO UPDATE
    SET payload = jsonb_set(process_data_entry.payload, '{_meta,first_contact_locked}', 'true', true),
        updated_at = now()
""")

FIND_ENTRY_PAYLOAD = text("""
    SELECT payload FROM process_data_entry
    WHERE process_data_id = :process_data_id AND subprocess_id = :subprocess_id
""")

ADVANCE_STEP = text(
    "UPDATE process_instance SET current_step = current_step + 1 WHERE process_instance_id = :process_instance_id"
)

# last_completed_step lives on process_data (GET .../data's header), separate from
# process_instance.current_step (which one is active now) -- advance must keep both in step.
BUMP_LAST_COMPLETED_STEP = text("""
    UPDATE process_data SET last_completed_step = :step
    WHERE process_instance_id = :process_instance_id AND last_completed_step < :step
""")

FIND_SUPPORTING_FILES_FOR_DELETE = text(
    "SELECT file_id, storage_key FROM supporting_file_reference WHERE process_instance_id = :process_instance_id"
)

DELETE_SUPPORTING_FILES = text(
    "DELETE FROM supporting_file_reference WHERE process_instance_id = :process_instance_id"
)

DELETE_ENTRIES = text("""
    DELETE FROM process_data_entry
    WHERE process_data_id = (SELECT process_data_id FROM process_data WHERE process_instance_id = :process_instance_id)
""")

DELETE_PROCESS_DATA = text("DELETE FROM process_data WHERE process_instance_id = :process_instance_id")

DELETE_ASSIGNMENTS = text(
    "DELETE FROM process_instance_assignments WHERE process_instance_id = :process_instance_id"
)

DELETE_INSTANCE = text(
    "DELETE FROM process_instance WHERE process_instance_id = :process_instance_id RETURNING client_id, loan_id"
)

DELETE_LOAN = text("DELETE FROM loan_data WHERE loan_id = :loan_id AND client_id = :client_id")

COUNT_OTHER_LOANS = text("SELECT count(*) FROM loan_data WHERE client_id = :client_id")

DELETE_PERSONAL_DATA = text("DELETE FROM personal_data WHERE client_id = :client_id")

DELETE_CLIENT = text("DELETE FROM client WHERE client_id = :client_id")


def start_process_instance(user_id, process_id, user_document_type, client_document_number, client_name, upload_ids):
    """One transaction for the client (if new), its loan and the ProcessInstance. upload_ids
    (Fotos de la actividad, Foto rápida) are optional and best-effort: each is attached in its
    own transaction afterward, the same as a later POST .../files, now that the instance exists
    to attach it to. A upload_id that's missing, expired, someone else's or already attached is
    simply skipped -- Guardar must succeed with or without photos.

    Returns {"outcome": "duplicate", "client_id", "process_instance_id" (or None)}, or
    {"outcome": "started", "process_instance_id", "process_data_id", "client_id", "loan_id",
    "started_at", "completion_percent"}.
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

        client_id, loan_id = create_client(connection, user_id, user_document_type, client_document_number, client_name)
        instance = connection.execute(INSERT_PROCESS_INSTANCE, {
            "process_id": process_id, "client_id": client_id, "loan_id": loan_id, "user_id": user_id,
        }).one()
        process_data_id = connection.execute(INSERT_PROCESS_DATA, {"process_instance_id": instance.process_instance_id}).scalar_one()
        connection.execute(INSERT_ASSIGNMENT, {"process_instance_id": instance.process_instance_id, "user_id": user_id})

    for upload_id in upload_ids:
        attach_file(instance.process_instance_id, loan_id, upload_id, ACTIVITY_PHOTO_FILE_TYPE, user_id)

    # Pendientes (and this same POST's own response) read completion_percent back from here, not
    # by recomputing it -- without this, a photo attached above wouldn't count until whatever
    # later PATCH happens to touch this instance's data entries first.
    completion_percent = compute_completion({}, file_counts_of(instance.process_instance_id))["percent"]
    update_completion_percent(process_data_id, completion_percent)

    return {
        "outcome": "started",
        "process_instance_id": instance.process_instance_id,
        "process_data_id": process_data_id,
        "client_id": client_id,
        "loan_id": loan_id,
        "started_at": instance.started_at,
        "completion_percent": completion_percent,
    }


def update_instance_client(client_id, user_document_type, client_document_number, client_name):
    """Updates the Primer Contacto fields of an existing client. Returns {"outcome": "updated"},
    or {"outcome": "duplicate", "client_id"} when the new document already belongs to a
    different client."""
    with engine.begin() as connection:
        existing_client_id = find_client_by_document(connection, user_document_type, client_document_number)
        if existing_client_id is not None and existing_client_id != client_id:
            return {"outcome": "duplicate", "client_id": existing_client_id}
        update_client(connection, client_id, user_document_type, client_document_number, client_name)
    return {"outcome": "updated"}


def encode_instance_cursor(started_at, process_instance_id):
    data = json.dumps([started_at.isoformat(), str(process_instance_id)]).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("utf-8")


def decode_instance_cursor(cursor):
    try:
        started_at, instance_id = json.loads(base64.urlsafe_b64decode(cursor.encode("utf-8")))
        return datetime.fromisoformat(started_at), instance_id
    except (ValueError, TypeError):
        raise RequestValidationError([{"loc": ["query", "cursor"], "msg": "Invalid cursor", "type": "value_error"}])


def resumable_for(viewport, viewport_rules_code, first_contact_locked):
    """Whether Reanudar would work for viewport, given the current subprocess's rule and lock state."""
    if viewport_rules_code == 0 or viewport == "desktop":
        return True
    return not first_contact_locked


def pending_display_name(process_name, pending_label, first_contact_locked):
    """The process name Pendientes shows -- pending_label while this subprocess's own hand-off
    hasn't happened yet (Levantamiento's "Primer Contacto"), the process's own name once it has,
    or always, for a subprocess with no hand-off state (first_contact_locked just stays false)."""
    return pending_label if pending_label and not first_contact_locked else process_name


def list_pending_instances(user_id, status, q, limit, cursor, viewport):
    """Up to limit PENDIENTES cards, newest first, plus next_cursor (None on the last page).

    LIST_PENDING already excludes anything resumable_for(viewport, ...) would refuse, so every
    row returned here is resumable on viewport -- that flag is kept anyway since the frontend
    already reads it, not because a row could still fail it after this filtering.
    """
    after_started_at, after_id = decode_instance_cursor(cursor) if cursor else (None, None)
    with engine.connect() as connection:
        rows = connection.execute(LIST_PENDING, {
            "user_id": user_id, "status": status, "q": q or "", "viewport": viewport,
            "after_started_at": after_started_at, "after_id": after_id, "limit": limit + 1,
        }).mappings().all()
    page = rows[:limit]
    has_next_page = len(rows) > limit
    next_cursor = encode_instance_cursor(page[-1]["started_at"], page[-1]["process_instance_id"]) if has_next_page else None
    items = [{
        **row,
        "resumable": resumable_for(viewport, row["viewport_rules_code"], row["first_contact_locked"]),
        "process_name": pending_display_name(row["process_name"], row["pending_label"], row["first_contact_locked"]),
    } for row in page]
    return items, next_cursor


def find_process_instance(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_INSTANCE, {"process_instance_id": process_instance_id}).mappings().first()


def is_involved(process_instance_id, user_id):
    with engine.connect() as connection:
        return connection.execute(FIND_ASSIGNMENT, {
            "process_instance_id": process_instance_id, "user_id": user_id,
        }).first() is not None


def find_instance_for_action(process_instance_id):
    """The fields resume/advance/delete need: role, status, current step and process_data version."""
    with engine.connect() as connection:
        return connection.execute(FIND_INSTANCE_FOR_ACTION, {"process_instance_id": process_instance_id}).mappings().first()


def is_first_contact_locked(process_data_id, subprocess_id):
    with engine.connect() as connection:
        row = connection.execute(FIND_ENTRY_META, {
            "process_data_id": process_data_id, "subprocess_id": subprocess_id,
        }).first()
    return row.first_contact_locked if row else False


def lock_first_contact(process_data_id, subprocess_id):
    with engine.begin() as connection:
        connection.execute(LOCK_FIRST_CONTACT, {"process_data_id": process_data_id, "subprocess_id": subprocess_id})


def missing_required_sections(process_instance_id, process_data_id, subprocess_id, client_id, loan_id):
    """Required section keys not yet satisfied, in order. Shares its completeness rule with
    completion.percent (compute_completion), so a section means the same thing in both places --
    when Codeudores recomendados' own Hipoteca case applies, Garantía - Bien Inmueble
    (property_guarantee) replaces Codeudores (personal_guarantees and its own co_debtors file) in
    the required set, since a mortgage makes co-debtors unnecessary to fill at all."""
    with engine.connect() as connection:
        row = connection.execute(FIND_ENTRY_PAYLOAD, {
            "process_data_id": process_data_id, "subprocess_id": subprocess_id,
        }).first()
    payload = (row.payload if row else {}) or {}
    operation_number = count_client_operations(client_id, loan_id)
    mortgage_required = requires_mortgage_for(payload, operation_number)
    sections = compute_completion(payload, file_counts_of(process_instance_id), mortgage_required)["sections"]
    if mortgage_required:
        required = [section for section in REQUIRED_SECTIONS if section not in ("personal_guarantees", "co_debtors")] + ["property_guarantee"]
    else:
        required = REQUIRED_SECTIONS
    return [section for section in required if not sections[section]]


def advance_process_instance(process_instance_id, completed_step):
    with engine.begin() as connection:
        connection.execute(ADVANCE_STEP, {"process_instance_id": process_instance_id})
        connection.execute(BUMP_LAST_COMPLETED_STEP, {"process_instance_id": process_instance_id, "step": completed_step})


def delete_process_instance(process_instance_id):
    """Deletes the instance and everything it created: its working data, assignments, any
    supporting files (Fotos de la actividad and the like -- their foreign keys are ON DELETE
    RESTRICT, so they have to go first or the instance/loan delete below fails), the loan, and its
    client when the client has no other loan. responsible_instance's own data_locked check already
    keeps this from ever running while a document exists, so documents aren't part of this cascade."""
    with engine.begin() as connection:
        files = connection.execute(FIND_SUPPORTING_FILES_FOR_DELETE, {"process_instance_id": process_instance_id}).mappings().all()
        connection.execute(DELETE_SUPPORTING_FILES, {"process_instance_id": process_instance_id})
        connection.execute(DELETE_ENTRIES, {"process_instance_id": process_instance_id})
        connection.execute(DELETE_PROCESS_DATA, {"process_instance_id": process_instance_id})
        connection.execute(DELETE_ASSIGNMENTS, {"process_instance_id": process_instance_id})
        instance = connection.execute(DELETE_INSTANCE, {"process_instance_id": process_instance_id}).one()
        connection.execute(DELETE_LOAN, {"loan_id": instance.loan_id, "client_id": instance.client_id})
        other_loans = connection.execute(COUNT_OTHER_LOANS, {"client_id": instance.client_id}).scalar_one()
        if other_loans == 0:
            connection.execute(DELETE_PERSONAL_DATA, {"client_id": instance.client_id})
            connection.execute(DELETE_CLIENT, {"client_id": instance.client_id})

    for file in files:
        object_storage.delete_object(file["storage_key"])