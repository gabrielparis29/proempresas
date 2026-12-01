"""Loan consecutive number, assigned once at loan creation for the pagaré/crédito numbering
scheme (Estructura Numeración Pagarés y Créditos). The sequence guarantees it's race-free and
immutable; the human-readable number itself (which also needs the loan's portfolio) is derived
from it on read, not stored.
"""
from alembic import op

revision = "0019_loan_external_number"
down_revision = "0018_optional_contact_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE loan_consecutive_number_seq")
    op.execute("""
        ALTER TABLE loan_data
        ADD COLUMN consecutive_number integer NOT NULL DEFAULT nextval('loan_consecutive_number_seq')
    """)
    op.execute("ALTER SEQUENCE loan_consecutive_number_seq OWNED BY loan_data.consecutive_number")


def downgrade() -> None:
    op.execute("ALTER TABLE loan_data DROP COLUMN consecutive_number")
    op.execute("DROP SEQUENCE IF EXISTS loan_consecutive_number_seq")
