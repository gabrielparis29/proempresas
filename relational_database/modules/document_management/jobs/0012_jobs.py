"""The job and email outbox the worker reads."""
from alembic import op

from catalogs import create_catalog

revision = "0012_jobs"
down_revision = "0011_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("job_type", "job_type_id", {0: "SEND_ACTIVATION_EMAIL", 1: "GENERATE_DOCUMENT"})
    create_catalog("job_status", "job_status_id", {0: "PENDING", 1: "RUNNING", 2: "SUCCEEDED", 3: "FAILED"})
    op.execute(
        """
        CREATE TABLE job (
            job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            job_type_id integer NOT NULL REFERENCES job_type ON DELETE RESTRICT,
            job_status_id integer NOT NULL DEFAULT 0 REFERENCES job_status ON DELETE RESTRICT,
            user_id uuid REFERENCES users ON DELETE RESTRICT,
            document_id uuid REFERENCES document ON DELETE CASCADE,
            attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
            run_after timestamptz NOT NULL DEFAULT now(),
            locked_until timestamptz,
            last_error text,
            created_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            CONSTRAINT job_target_matches_type CHECK (
                (job_type_id = 0 AND user_id IS NOT NULL AND document_id IS NULL)
                OR (job_type_id = 1 AND document_id IS NOT NULL AND user_id IS NULL)
            )
        )
        """
    )
    op.execute("CREATE INDEX job_next_to_run_idx ON job (run_after) WHERE job_status_id = 0")


def downgrade() -> None:
    op.execute("DROP TABLE job, job_status, job_type")
