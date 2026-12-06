"""Two catalog values for a codeudor placeholder that stands for the client themselves ("Firma el
cliente"), not a third party: a kinship meaning "the client's own signature", and a guarantee type
that's only ever valid paired with it (process_data_entries.SELF_GUARANTEE_KINSHIP_ID /
PERSONAL_GUARANTEE_TYPE_ID).
"""
import sqlalchemy as sa
from alembic import op

revision = "0021_self_guarantee_values"
down_revision = "0020_loan_insurance_value"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa.text("INSERT INTO personal_guarantee_kinship (personal_guarantee_kinship_id, description) VALUES (14, 'El mismo cliente')")
    )
    bind.execute(
        sa.text("INSERT INTO personal_guarantee_type (personal_guarantee_type_id, description) VALUES (2, 'Personal')")
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM personal_guarantee_type WHERE personal_guarantee_type_id = 2"))
    bind.execute(sa.text("DELETE FROM personal_guarantee_kinship WHERE personal_guarantee_kinship_id = 14"))
