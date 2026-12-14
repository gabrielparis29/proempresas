from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import text

from database import engine
from modules.client_process_data.infrastructure import object_storage

CONTENT_TYPE_TO_FORMAT = {
    "application/pdf": 0,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": 1,
    "image/jpeg": 2,
    "image/png": 3,
}

# Formats each slot accepts, per Architecture's "File types" table: 1 (Image, many), 2-4
# (Image, many, one per guarantee), 5-7 (PDF, one), 8 (XLSX, one), 9 (Image or PDF, many,
# optional), 10 (XLSX, one), 11 (PDF, one -- Garantía Bien Inmueble's own Seguro contra incendios).
ALLOWED_FORMATS_BY_TYPE = {
    1: {2, 3}, 2: {2, 3}, 3: {2, 3}, 4: {2, 3}, 9: {0, 2, 3},
    5: {0}, 6: {0}, 7: {0}, 11: {0},
    8: {1}, 10: {1},
}
SINGLE_FILE_TYPES = {5, 6, 7, 8, 10, 11}

# shortcut: no file size limit is documented anywhere in Architecture or the contract; 25MB
# comfortably covers a scanned financial-statement PDF, confirmed against a real one that a 10MB
# cap was rejecting. Upgrade this to vary by file_type_id if images and documents ever need
# different caps.
MAX_SIZE_BYTES = 25 * 1024 * 1024

INSERT_UPLOAD = text("""
    INSERT INTO upload (upload_id, user_id, file_type_id, file_format_id, storage_key, original_name, size_bytes, expires_at)
    VALUES (:upload_id, :user_id, :file_type_id, :file_format_id, :storage_key, :original_name, :size_bytes, now() + interval '24 hours')
    RETURNING expires_at
""")

FIND_UPLOAD_FOR_CALLER = text("""
    SELECT upload_id, file_type_id, file_format_id, file_id, storage_key, original_name, size_bytes, expires_at
    FROM upload WHERE upload_id = :upload_id AND user_id = :user_id
""")

DELETE_STAGED_UPLOAD = text("""
    DELETE FROM upload WHERE upload_id = :upload_id AND user_id = :user_id AND file_id IS NULL
    RETURNING storage_key
""")

FIND_INSTANCE_FOR_FILES = text("""
    SELECT pi.process_instance_id, pi.process_id, pi.current_step, pi.current_responsible_user_id,
           pi.process_instance_status_id, pi.client_id, pi.loan_id, pda.process_data_id, pda.consolidation_status_id
    FROM process_instance pi
    LEFT JOIN process_data pda ON pda.process_instance_id = pi.process_instance_id
    WHERE pi.process_instance_id = :process_instance_id
""")

FIND_SUPPORTING_FILE = text("""
    SELECT file_id, file_type_id, file_format_id, original_name, size_bytes, created_at
    FROM supporting_file_reference WHERE file_id = :file_id
""")

FIND_EXISTING_FILE_OF_TYPE = text("""
    SELECT file_id, storage_key FROM supporting_file_reference
    WHERE process_instance_id = :process_instance_id AND file_type_id = :file_type_id
""")

DELETE_SUPPORTING_FILE = text("DELETE FROM supporting_file_reference WHERE file_id = :file_id")

INSERT_SUPPORTING_FILE = text("""
    INSERT INTO supporting_file_reference
        (loan_id, process_instance_id, file_type_id, file_format_id, storage_key, original_name, size_bytes)
    VALUES (:loan_id, :process_instance_id, :file_type_id, :file_format_id, :storage_key, :original_name, :size_bytes)
    RETURNING file_id, created_at
""")

SET_UPLOAD_FILE_ID = text("UPDATE upload SET file_id = :file_id WHERE upload_id = :upload_id")

FIND_FILE_FOR_DOWNLOAD = text("""
    SELECT process_instance_id, storage_key FROM supporting_file_reference WHERE file_id = :file_id
""")

FIND_FILE_FOR_DELETE = text("""
    SELECT file_id, storage_key FROM supporting_file_reference
    WHERE file_id = :file_id AND process_instance_id = :process_instance_id
""")

FIND_FILE_TYPE = text("""
    SELECT file_type_id FROM supporting_file_reference
    WHERE file_id = :file_id AND process_instance_id = :process_instance_id
""")

FIND_FILES_FOR_GENERATION = text("""
    SELECT file_id, file_type_id, file_format_id, storage_key, original_name
    FROM supporting_file_reference
    WHERE process_instance_id = :process_instance_id
    ORDER BY file_type_id, created_at
""")

SWEEP_EXPIRED_UPLOADS = text("""
    DELETE FROM upload WHERE file_id IS NULL AND expires_at < now() RETURNING upload_id, storage_key
""")


def format_fits_type(file_type_id, file_format_id):
    return file_format_id in ALLOWED_FORMATS_BY_TYPE.get(file_type_id, set())


def create_upload(user_id, file_type_id, content_type, size_bytes, original_name):
    """Stages an upload and returns {upload_id, upload_url, upload_headers, expires_at}, or
    {"outcome": "upload_invalid"} when the format or size doesn't fit the slot."""
    file_format_id = CONTENT_TYPE_TO_FORMAT[content_type]
    if not format_fits_type(file_type_id, file_format_id) or size_bytes > MAX_SIZE_BYTES:
        return {"outcome": "upload_invalid"}

    upload_id = uuid4()
    storage_key = f"staging/{upload_id}"
    with engine.begin() as connection:
        row = connection.execute(INSERT_UPLOAD, {
            "upload_id": upload_id, "user_id": user_id, "file_type_id": file_type_id,
            "file_format_id": file_format_id, "storage_key": storage_key,
            "original_name": original_name, "size_bytes": size_bytes,
        }).one()

    upload_url, upload_headers = object_storage.presigned_put_url(storage_key, content_type)
    return {
        "outcome": "staged", "upload_id": upload_id, "upload_url": upload_url,
        "upload_headers": upload_headers, "expires_at": row.expires_at,
    }


def delete_staged_upload(upload_id, user_id):
    """True if a staged (not yet attached) upload belonging to user_id was removed."""
    with engine.begin() as connection:
        row = connection.execute(DELETE_STAGED_UPLOAD, {"upload_id": upload_id, "user_id": user_id}).first()
    if row is None:
        return False
    object_storage.delete_object(row.storage_key)
    return True


def find_instance_for_files(process_instance_id):
    with engine.connect() as connection:
        return connection.execute(FIND_INSTANCE_FOR_FILES, {"process_instance_id": process_instance_id}).mappings().first()


def attach_file(process_instance_id, loan_id, upload_id, file_type_id, user_id):
    """Attaches a staged upload to a slot.

    Returns {"outcome": "attached"|"already_attached", "file": {...}} or
    {"outcome": "not_found"|"upload_missing"|"upload_invalid"}.
    """
    with engine.connect() as connection:
        upload = connection.execute(FIND_UPLOAD_FOR_CALLER, {"upload_id": upload_id, "user_id": user_id}).mappings().first()
    if upload is None:
        return {"outcome": "not_found"}

    if upload["file_id"] is not None:
        with engine.connect() as connection:
            file = connection.execute(FIND_SUPPORTING_FILE, {"file_id": upload["file_id"]}).mappings().first()
        return {"outcome": "already_attached", "file": dict(file)}

    if upload["expires_at"] < datetime.now(timezone.utc):
        return {"outcome": "not_found"}
    if not format_fits_type(file_type_id, upload["file_format_id"]):
        return {"outcome": "upload_invalid"}
    if not object_storage.object_exists(upload["storage_key"]):
        return {"outcome": "upload_missing"}

    destination_key = f"supporting-files/{upload_id}"
    with engine.begin() as connection:
        if file_type_id in SINGLE_FILE_TYPES:
            existing = connection.execute(FIND_EXISTING_FILE_OF_TYPE, {
                "process_instance_id": process_instance_id, "file_type_id": file_type_id,
            }).mappings().first()
            if existing is not None:
                connection.execute(DELETE_SUPPORTING_FILE, {"file_id": existing["file_id"]})
                object_storage.delete_object(existing["storage_key"])

        file = connection.execute(INSERT_SUPPORTING_FILE, {
            "loan_id": loan_id, "process_instance_id": process_instance_id, "file_type_id": file_type_id,
            "file_format_id": upload["file_format_id"], "storage_key": destination_key,
            "original_name": upload["original_name"], "size_bytes": upload["size_bytes"],
        }).one()
        connection.execute(SET_UPLOAD_FILE_ID, {"upload_id": upload_id, "file_id": file.file_id})

    object_storage.copy_object(upload["storage_key"], destination_key)
    object_storage.delete_object(upload["storage_key"])
    return {"outcome": "attached", "file": {
        "file_id": file.file_id, "file_type_id": file_type_id, "file_format_id": upload["file_format_id"],
        "original_name": upload["original_name"], "size_bytes": upload["size_bytes"], "created_at": file.created_at,
    }}


def find_file_for_download(file_id):
    with engine.connect() as connection:
        return connection.execute(FIND_FILE_FOR_DOWNLOAD, {"file_id": file_id}).mappings().first()


def find_files_for_generation(process_instance_id):
    """Every attached file for the Acta worker to embed, storage_key included -- unlike find_files
    (process_data_entries.py), which is the public /files listing and never exposes storage_key."""
    with engine.connect() as connection:
        return connection.execute(FIND_FILES_FOR_GENERATION, {"process_instance_id": process_instance_id}).mappings().all()
    

def find_file_type(process_instance_id, file_id):
    """The file's own file_type_id, scoped to this instance -- read server-side so the delete
    gate (desktop-only, except Fotos de la actividad) can't be fooled by a client-supplied type."""
    with engine.connect() as connection:
        row = connection.execute(FIND_FILE_TYPE, {"file_id": file_id, "process_instance_id": process_instance_id}).first()
    return row.file_type_id if row else None


def delete_file(process_instance_id, file_id):
    """True if the file (scoped to this instance) was removed."""
    with engine.begin() as connection:
        file = connection.execute(FIND_FILE_FOR_DELETE, {"file_id": file_id, "process_instance_id": process_instance_id}).mappings().first()
        if file is None:
            return False
        connection.execute(DELETE_SUPPORTING_FILE, {"file_id": file_id})
    object_storage.delete_object(file["storage_key"])
    return True


def sweep_expired_uploads():
    """Deletes every staged upload past its expires_at, and its bytes. Used by the worker."""
    with engine.begin() as connection:
        rows = connection.execute(SWEEP_EXPIRED_UPLOADS).mappings().all()
    for row in rows:
        object_storage.delete_object(row["storage_key"])