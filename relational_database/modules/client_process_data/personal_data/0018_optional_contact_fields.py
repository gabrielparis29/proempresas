"""Primer contacto can be saved with just one of name, document number or a photo -- the other
two stay unknown until it's recollected later on desktop, so they can no longer be NOT NULL."""
from alembic import op

revision = "0018_optional_contact_fields"
down_revision = "0017_subprocess_pending_label"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE personal_data ALTER COLUMN client_name DROP NOT NULL")
    op.execute("ALTER TABLE personal_data ALTER COLUMN client_document_number DROP NOT NULL")


def downgrade() -> None:
    op.execute("UPDATE personal_data SET client_name = '' WHERE client_name IS NULL")
    op.execute("UPDATE personal_data SET client_document_number = '' WHERE client_document_number IS NULL")
    op.execute("ALTER TABLE personal_data ALTER COLUMN client_name SET NOT NULL")
    op.execute("ALTER TABLE personal_data ALTER COLUMN client_document_number SET NOT NULL")
