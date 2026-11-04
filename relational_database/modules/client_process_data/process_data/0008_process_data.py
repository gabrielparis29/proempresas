"""The working data of an instance, one JSON payload per subprocess."""
from alembic import op

revision = "0008_process_data"
down_revision = "0007_data_consolidation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE process_data (
            process_data_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            process_instance_id uuid NOT NULL UNIQUE REFERENCES process_instance ON DELETE RESTRICT,
            consolidation_status_id integer NOT NULL
                REFERENCES data_consolidation_status ON DELETE RESTRICT,
            last_completed_step integer NOT NULL DEFAULT 0 CHECK (last_completed_step >= 0),
            completion_percent integer NOT NULL DEFAULT 0 CHECK (completion_percent BETWEEN 0 AND 100),
            consolidated_at timestamptz,
            version integer NOT NULL DEFAULT 0 CHECK (version >= 0)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE process_data_entry (
            process_data_id uuid NOT NULL REFERENCES process_data ON DELETE RESTRICT,
            subprocess_id uuid NOT NULL REFERENCES subprocess ON DELETE RESTRICT,
            payload jsonb NOT NULL DEFAULT '{}',
            updated_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (process_data_id, subprocess_id)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE process_data_entry, process_data")
