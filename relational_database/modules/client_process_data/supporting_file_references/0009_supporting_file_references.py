"""Files attached to an instance. The bytes live in object storage."""
from alembic import op

from catalogs import create_catalog

revision = "0009_supporting_files"
down_revision = "0008_process_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog(
        "file_type",
        "file_type_id",
        {
            0: "Documentos Generados y Consolidados",
            1: "Negocio e Inventario",
            2: "Garantía Inmueble",
            3: "Garantía Vehicular",
            4: "Garantía - Otras Prendas",
            5: "Consulta CR - Cédula + Autorización",
            6: "Consulta CR",
            7: "Certificado de Tradición y Libertad",
            8: "Información Financiera",
            9: "Imágenes Información Financiera",
            10: "Información Codeudores",
        },
    )
    create_catalog("file_format", "file_format_id", {0: "PDF", 1: "XLSX", 2: "JPG", 3: "PNG"})
    op.execute(
        """
        CREATE TABLE supporting_file_reference (
            file_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            loan_id text NOT NULL REFERENCES loan_data ON DELETE RESTRICT,
            process_instance_id uuid NOT NULL REFERENCES process_instance ON DELETE RESTRICT,
            file_type_id integer NOT NULL REFERENCES file_type ON DELETE RESTRICT,
            file_format_id integer NOT NULL REFERENCES file_format ON DELETE RESTRICT,
            storage_key text NOT NULL UNIQUE,
            original_name text NOT NULL,
            size_bytes bigint NOT NULL CHECK (size_bytes > 0),
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE INDEX supporting_file_reference_instance_idx
        ON supporting_file_reference (process_instance_id)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE supporting_file_reference, file_format, file_type")
