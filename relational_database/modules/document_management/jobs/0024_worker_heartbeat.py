"""A single row the worker updates every tick, so a dashboard can tell a dead worker from one
that's simply idle -- the job queue alone can't, since an empty queue looks the same either way."""
from alembic import op

revision = "0024_worker_heartbeat"
down_revision = "0023_firma_personal_label"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE worker_heartbeat (
            worker_name text PRIMARY KEY,
            last_seen_at timestamptz NOT NULL
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE worker_heartbeat")
