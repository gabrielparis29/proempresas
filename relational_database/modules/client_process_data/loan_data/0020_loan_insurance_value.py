"""Valor del seguro -- a flat charge added on top of the amortized installment (Valor cuota),
not amortized itself, so it's its own loan_data column alongside the loan's other terms.
"""
from alembic import op

revision = "0020_loan_insurance_value"
down_revision = "0019_loan_external_number"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE loan_data ADD COLUMN insurance_value numeric(15, 2) CHECK (insurance_value > 0)")


def downgrade() -> None:
    op.execute("ALTER TABLE loan_data DROP COLUMN insurance_value")
