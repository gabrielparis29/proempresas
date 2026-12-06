""""El mismo cliente" reads as a third party's own relationship to the client, when this kinship
actually means the client is signing for themselves -- "Firma personal" says that directly."""
import sqlalchemy as sa
from alembic import op

revision = "0023_firma_personal_label"
down_revision = "0022_birth_and_address_cities"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.get_bind().execute(
        sa.text("UPDATE personal_guarantee_kinship SET description = 'Firma personal' WHERE personal_guarantee_kinship_id = 14")
    )


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("UPDATE personal_guarantee_kinship SET description = 'El mismo cliente' WHERE personal_guarantee_kinship_id = 14")
    )
