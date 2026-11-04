"""Generated documents. The PDFs live in object storage."""
from alembic import op

from catalogs import create_catalog

revision = "0011_documents"
down_revision = "0010_uploads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("document_type", "document_type_id", {0: "VISIT_RECORD"})
    create_catalog(
        "document_status",
        "document_status_id",
        {0: "GENERATING", 1: "GENERATED", 2: "IN_REVIEW", 3: "FAILED", 4: "APPROVED", 5: "FINALIZED"},
    )
    # storage_key has no value until the worker stores the PDF.
    op.execute(
        """
        CREATE TABLE document (
            document_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            document_status_id integer NOT NULL REFERENCES document_status ON DELETE RESTRICT,
            document_type_id integer NOT NULL REFERENCES document_type ON DELETE RESTRICT,
            process_instance_id uuid NOT NULL REFERENCES process_instance ON DELETE RESTRICT,
            storage_key text UNIQUE,
            generated_at timestamptz,
            approved_at timestamptz,
            approved_by_user_id uuid REFERENCES users ON DELETE RESTRICT
        )
        """
    )
    op.execute("CREATE INDEX document_process_instance_id_idx ON document (process_instance_id)")


def downgrade() -> None:
    op.execute("DROP TABLE document, document_status, document_type")
