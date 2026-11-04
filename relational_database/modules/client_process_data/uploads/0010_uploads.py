"""Staged uploads: the record of a file waiting to be attached."""
from alembic import op

revision = "0010_uploads"
down_revision = "0009_supporting_files"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE upload (
            upload_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            file_type_id integer NOT NULL REFERENCES file_type ON DELETE RESTRICT,
            file_format_id integer NOT NULL REFERENCES file_format ON DELETE RESTRICT,
            file_id uuid UNIQUE REFERENCES supporting_file_reference ON DELETE SET NULL,
            storage_key text NOT NULL UNIQUE,
            original_name text NOT NULL,
            size_bytes bigint NOT NULL CHECK (size_bytes > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL
        )
        """
    )
    # What the worker's hourly cleanup looks for.
    op.execute("CREATE INDEX upload_expired_idx ON upload (expires_at) WHERE file_id IS NULL")


def downgrade() -> None:
    op.execute("DROP TABLE upload")
