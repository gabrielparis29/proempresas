from sqlalchemy import text
from database import engine

MAX_ATTEMPTS = 5

QUEUE_ACTIVATION_EMAIL = text("INSERT INTO job (job_type_id, user_id) VALUES (0, :user_id)")

QUEUE_DOCUMENT_GENERATION = text("INSERT INTO job (job_type_id, document_id) VALUES (1, :document_id)")

CLAIM_JOB = text("""
    UPDATE job
    SET job_status_id = 1, attempts = attempts + 1, locked_until = now() + interval '5 minutes'
    WHERE job_id = (
        SELECT job_id FROM job
        WHERE (job_status_id = 0 AND run_after <= now())
            OR (job_status_id = 1 AND locked_until < now())
        ORDER BY run_after
        FOR UPDATE SKIP LOCKED
        LIMIT 1
    )
    RETURNING job_id, job_type_id, user_id, document_id, attempts
""")

FINISH_JOB = text("""
    UPDATE job
    SET job_status_id = 2, finished_at = now(), locked_until = NULL, last_error = NULL
    WHERE job_id = :job_id
""")

RETRY_JOB = text("""
    UPDATE job
    SET job_status_id = 0, locked_until = NULL, last_error = :error,
        run_after = now() + :attempts * interval '1 minute'
    WHERE job_id = :job_id
""")

GIVE_UP_JOB = text("""
    UPDATE job
    SET job_status_id = 3, finished_at = now(), locked_until = NULL, last_error = :error
    WHERE job_id = :job_id
""")

TOUCH_HEARTBEAT = text("""
    INSERT INTO worker_heartbeat (worker_name, last_seen_at) VALUES (:worker_name, now())
    ON CONFLICT (worker_name) DO UPDATE SET last_seen_at = now()
""")


def claim_job():
    with engine.begin() as connection:
        return connection.execute(CLAIM_JOB).mappings().first()
    

def finish_job(job_id):
    with engine.begin() as connection:
        connection.execute(FINISH_JOB, {"job_id": job_id})
        

def fail_job(job, error):
    with engine.begin() as connection:
        if job["attempts"] >= MAX_ATTEMPTS:
            connection.execute(GIVE_UP_JOB, {"job_id": job["job_id"], "error": error})
        else:
            connection.execute(RETRY_JOB, {"job_id": job["job_id"], "error": error, "attempts": job["attempts"]})
            
            
def queue_activation_email(user_id):
    with engine.begin() as connection:
        connection.execute(QUEUE_ACTIVATION_EMAIL, {"user_id": user_id})
        
        
def queue_document_generation(document_id):
    with engine.begin() as connection:
        connection.execute(QUEUE_DOCUMENT_GENERATION, {"document_id": document_id})


def touch_heartbeat(worker_name):
    with engine.begin() as connection:
        connection.execute(TOUCH_HEARTBEAT, {"worker_name": worker_name})