from sqlalchemy import text

from database import engine
from modules.client_process_data.infrastructure import object_storage

JOB_COUNTS = text("""
    SELECT job_status_id, count(*) AS count FROM job
    WHERE job_status_id IN (0, 1, 3)
    GROUP BY job_status_id
""")

OLDEST_PENDING_JOB_AGE = text("""
    SELECT EXTRACT(EPOCH FROM (now() - created_at))::int AS age_seconds
    FROM job WHERE job_status_id = 0
    ORDER BY created_at LIMIT 1
""")

WORKER_HEARTBEAT_AGE = text("""
    SELECT EXTRACT(EPOCH FROM (now() - last_seen_at))::int AS age_seconds
    FROM worker_heartbeat WHERE worker_name = :worker_name
""")

STORAGE_FILES = text("""
    SELECT sfr.file_id, sfr.file_type_id, ft.description, sfr.storage_key, sfr.original_name
    FROM supporting_file_reference sfr
    JOIN file_type ft USING (file_type_id)
""")

LOCKED_ACCOUNTS = text("""
    SELECT u.user_id, u.name FROM credential c
    JOIN users u USING (user_id)
    WHERE c.locked_until > now()
    ORDER BY u.name
""")

# Rotation leaves the old, pre-rotation row live (not revoked) until it expires on its own --
# counting rows would double-count a session every time it rotates, so this counts sessions
# (families) instead.
ACTIVE_SESSION_COUNT = text("""
    SELECT count(DISTINCT family_id) AS count FROM refresh_token
    WHERE revoked_at IS NULL AND expires_at > now()
""")

# A session only gets a fresh row when it actually renews its (15-minute) access token, so the
# newest row's created_at is the closest thing to a "last seen" we have without new infra --
# counting those from the last half hour is a reasonable proxy for "in use right now".
RECENTLY_ACTIVE_SESSION_COUNT = text("""
    SELECT count(*) FROM (
        SELECT family_id, max(created_at) AS last_seen FROM refresh_token
        WHERE revoked_at IS NULL AND expires_at > now()
        GROUP BY family_id
        HAVING max(created_at) > now() - interval '30 minutes'
    ) t
""")

USERS_BY_STATUS = text("SELECT user_status_id, count(*) AS count FROM users GROUP BY user_status_id")

ADMIN_COUNT = text("SELECT count(*) AS count FROM users WHERE tier_code = 0 AND user_status_id = 1")

OPEN_PROCESSES_BY_EXECUTIVE = text("""
    SELECT u.user_id, u.name, count(*) AS open_count
    FROM process_instance pi
    JOIN users u ON u.user_id = pi.current_responsible_user_id
    WHERE pi.process_instance_status_id = 0
    GROUP BY u.user_id, u.name
    ORDER BY open_count DESC, u.name
""")


def job_queue_summary():
    with engine.connect() as connection:
        counts = {row.job_status_id: row.count for row in connection.execute(JOB_COUNTS)}
        oldest_pending_seconds = connection.execute(OLDEST_PENDING_JOB_AGE).scalar()
    return {
        "pending": counts.get(0, 0),
        "running": counts.get(1, 0),
        "failed": counts.get(3, 0),
        "oldest_pending_seconds": oldest_pending_seconds,
    }


def worker_heartbeat_age_seconds(worker_name="default"):
    with engine.connect() as connection:
        return connection.execute(WORKER_HEARTBEAT_AGE, {"worker_name": worker_name}).scalar()


def _storage_files():
    """Every supporting-file row paired with its real size in the bucket -- a stale DB row whose
    object is gone (LocalStack's dev storage doesn't persist across resets) reads as 0 bytes /
    missing rather than the upload-time size it no longer backs."""
    with engine.connect() as connection:
        rows = connection.execute(STORAGE_FILES).mappings().all()
    real_sizes = object_storage.list_objects("supporting-files/")
    return [
        {**row, "bytes": real_sizes.get(row["storage_key"], 0), "exists": row["storage_key"] in real_sizes}
        for row in rows
    ]


def storage_usage():
    totals = {}
    for file in _storage_files():
        if not file["exists"]:
            continue
        key = (file["file_type_id"], file["description"])
        totals[key] = totals.get(key, 0) + file["bytes"]
    return [
        {"file_type_id": file_type_id, "file_type": description, "bytes": bytes}
        for (file_type_id, description), bytes in sorted(totals.items(), key=lambda item: -item[1])
    ]


def storage_files_of_type(file_type_id):
    return [
        {"file_id": file["file_id"], "original_name": file["original_name"], "bytes": file["bytes"], "exists": file["exists"]}
        for file in _storage_files()
        if file["file_type_id"] == file_type_id
    ]


def open_processes_by_executive():
    with engine.connect() as connection:
        rows = connection.execute(OPEN_PROCESSES_BY_EXECUTIVE).mappings().all()
    return [{"user_id": row["user_id"], "name": row["name"], "open_count": row["open_count"]} for row in rows]


def security_summary():
    with engine.connect() as connection:
        locked = connection.execute(LOCKED_ACCOUNTS).mappings().all()
        active_sessions = connection.execute(ACTIVE_SESSION_COUNT).scalar()
        recently_active_sessions = connection.execute(RECENTLY_ACTIVE_SESSION_COUNT).scalar()
        by_status = {row.user_status_id: row.count for row in connection.execute(USERS_BY_STATUS)}
        admin_count = connection.execute(ADMIN_COUNT).scalar()
    return {
        "locked_accounts": [{"user_id": row["user_id"], "name": row["name"]} for row in locked],
        "active_sessions": active_sessions,
        "recently_active_sessions": recently_active_sessions,
        "users_pending": by_status.get(0, 0),
        "users_active": by_status.get(1, 0),
        "users_deactivated": by_status.get(2, 0),
        "admin_count": admin_count,
    }
