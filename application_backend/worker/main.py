import time

from modules.identity_access.application.activation.send_activation_email import send_activation_email
from modules.document_management.application.document_generation.worker import generate_document_pdf
from modules.document_management.infrastructure.job_queue import claim_job, finish_job, fail_job, touch_heartbeat
from modules.client_process_data.infrastructure.uploads import sweep_expired_uploads

HANDLERS = {0: send_activation_email, 1: generate_document_pdf}
SECONDS_BETWEEN_CHECKS = 5
WORKER_NAME = "default"


def run_once():
    # A dead worker and an idle one (empty queue) look the same from the job table alone -- this
    # heartbeat is what lets a dashboard tell them apart, at least every SECONDS_BETWEEN_CHECKS.
    touch_heartbeat(WORKER_NAME)
    # Uploads expire within the hour, not instantly, so sweeping once per tick (every job, or
    # every SECONDS_BETWEEN_CHECKS when idle) is more often than needed but cheap and simple.
    sweep_expired_uploads()
    job = claim_job()
    if job is None:
        return False
    try:
        HANDLERS[job["job_type_id"]](job)
        finish_job(job["job_id"])
    except Exception as error:
        fail_job(job, str(error)[:500])
    return True


if __name__ == "__main__":
    while True:
        if not run_once():
            time.sleep(SECONDS_BETWEEN_CHECKS)