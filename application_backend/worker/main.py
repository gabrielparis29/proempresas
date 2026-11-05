import time

from modules.identity_access.application.activation.send_activation_email import send_activation_email
from modules.document_management.infrastructure.job_queue import claim_job, finish_job, fail_job

HANDLERS = {0: send_activation_email}
SECONDS_BETWEEN_CHECKS = 5


def run_once():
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