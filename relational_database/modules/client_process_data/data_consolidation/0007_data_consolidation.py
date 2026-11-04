"""The consolidation status of an instance's working data."""
from alembic import op

from catalogs import create_catalog

revision = "0007_data_consolidation"
down_revision = "0006_process_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog(
        "data_consolidation_status",
        "consolidation_status_id",
        {0: "IN_PROGRESS", 1: "PENDING_REVIEW", 2: "CONSOLIDATED"},
    )


def downgrade() -> None:
    op.execute("DROP TABLE data_consolidation_status")
