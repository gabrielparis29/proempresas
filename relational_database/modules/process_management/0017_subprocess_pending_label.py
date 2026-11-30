"""Subprocess pending_label: what Pendientes calls an instance while this subprocess's own
viewport hand-off hasn't happened yet. NULL for every subprocess except Levantamiento's, which
needs its own name here -- any future process that adopts the same phone-then-desktop
viewport_rules pattern just sets this to opt in, instead of a new hardcoded label somewhere."""
from alembic import op

revision = "0017_subprocess_pending_label"
down_revision = "0016_document_page_manifest"
branch_labels = None
depends_on = None

SUBPROCESS_1 = "00000000-0000-0000-0000-000000000201"  # Levantamiento


def upgrade() -> None:
    op.execute("ALTER TABLE subprocess ADD COLUMN pending_label text")
    op.execute(f"UPDATE subprocess SET pending_label = 'Primer Contacto' WHERE subprocess_id = '{SUBPROCESS_1}'")


def downgrade() -> None:
    op.execute("ALTER TABLE subprocess DROP COLUMN pending_label")
