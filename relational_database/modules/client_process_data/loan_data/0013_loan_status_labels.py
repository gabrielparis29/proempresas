"""Relabel loan_status to the real, Spanish-facing loan states.

Process 1 (the visit) only ever creates a loan "Por confirmar": a later subprocess is what
confirms it. The ids are unchanged, only the catalog's own text, so no other code changes.
"""
import sqlalchemy as sa
from alembic import op

revision = "0013_loan_status_labels"
down_revision = "0012_jobs"
branch_labels = None
depends_on = None

LABELS = {0: "Por confirmar", 1: "Al día", 2: "Cancelado", 3: "En mora"}
ORIGINAL_LABELS = {0: "PENDING", 1: "ACTIVE", 2: "TERMINATED", 3: "OVERDUE"}


def relabel(labels: dict[int, str]) -> None:
    bind = op.get_bind()
    for loan_status_id, description in labels.items():
        bind.execute(
            sa.text("UPDATE loan_status SET description = :description WHERE loan_status_id = :id"),
            {"description": description, "id": loan_status_id},
        )


def upgrade() -> None:
    relabel(LABELS)


def downgrade() -> None:
    relabel(ORIGINAL_LABELS)
