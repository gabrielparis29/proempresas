"""Seguro contra incendios: Garantía - Bien Inmueble's own fire-insurance value (amortized across
loan_data.loan_term and added to the monthly fee, like insurance_value but divided first instead
of flat) plus its own file type for the policy PDF.
"""
import sqlalchemy as sa
from alembic import op

revision = "0028_property_fire_insurance"
down_revision = "0027_executive_portfolio_codes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE property_guarantee ADD COLUMN fire_insurance_value numeric(15, 2) CHECK (fire_insurance_value > 0)"
    )
    bind = op.get_bind()
    bind.execute(sa.text("INSERT INTO file_type (file_type_id, description) VALUES (11, 'Seguro Contra Incendios')"))


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM file_type WHERE file_type_id = 11"))
    op.execute("ALTER TABLE property_guarantee DROP COLUMN fire_insurance_value")
