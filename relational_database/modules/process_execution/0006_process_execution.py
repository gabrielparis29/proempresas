"""Process instances and the history of their responsible users."""
from alembic import op

from catalogs import create_catalog

revision = "0006_process_execution"
down_revision = "0005_loan_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("process_instance_status", "process_instance_status_id", {0: "IN_PROGRESS", 1: "COMPLETED"})
    op.execute(
        """
        CREATE TABLE process_instance (
            process_instance_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            process_id uuid NOT NULL REFERENCES process ON DELETE RESTRICT,
            client_id uuid NOT NULL REFERENCES client ON DELETE RESTRICT,
            loan_id text NOT NULL REFERENCES loan_data ON DELETE RESTRICT,
            initiating_user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            current_responsible_user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            current_step integer NOT NULL DEFAULT 0 CHECK (current_step >= 0),
            process_instance_status_id integer NOT NULL
                REFERENCES process_instance_status ON DELETE RESTRICT,
            started_at timestamptz NOT NULL DEFAULT now(),
            completed_at timestamptz,
            FOREIGN KEY (loan_id, client_id) REFERENCES loan_data (loan_id, client_id) ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE INDEX process_instance_pending_idx
        ON process_instance (current_responsible_user_id, process_instance_status_id)
        """
    )
    op.execute("CREATE INDEX process_instance_client_id_idx ON process_instance (client_id)")
    op.execute(
        """
        CREATE TABLE process_instance_assignments (
            process_instance_id uuid NOT NULL REFERENCES process_instance ON DELETE RESTRICT,
            assigned_at timestamptz NOT NULL DEFAULT now(),
            user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            assigned_by_user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            PRIMARY KEY (process_instance_id, assigned_at)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE process_instance_assignments, process_instance, process_instance_status")
