"""The Acta's page manifest (one start_page per section), for the frontend's Índice sidebar."""
from alembic import op

revision = "0016_document_page_manifest"
down_revision = "0015_create_user_process"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE document ADD COLUMN section_pages jsonb")
    op.execute("ALTER TABLE document ADD COLUMN page_count integer")


def downgrade() -> None:
    op.execute("ALTER TABLE document DROP COLUMN section_pages")
    op.execute("ALTER TABLE document DROP COLUMN page_count")