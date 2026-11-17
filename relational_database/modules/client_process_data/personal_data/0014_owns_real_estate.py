"""Whether the client owns real estate (propiedad raíz)."""
from alembic import op

revision = "0014_owns_real_estate"
down_revision = "0013_loan_status_labels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE personal_data ADD COLUMN owns_real_estate boolean")


def downgrade() -> None:
    op.execute("ALTER TABLE personal_data DROP COLUMN owns_real_estate")