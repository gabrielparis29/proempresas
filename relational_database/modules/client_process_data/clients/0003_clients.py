"""Clients and their three reference lists."""
from alembic import op

from catalogs import create_catalog

revision = "0003_clients"
down_revision = "0002_process_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("client_type", "client_type_id", {0: "Natural", 1: "Jurídico"})
    create_catalog(
        "kinship",
        "kinship_id",
        {
            0: "Hijo / Hija",
            1: "Padre / Madre",
            2: "Nieto / Nieta",
            3: "Abuelo / Abuela",
            4: "Hermano / Hermana",
            5: "Tío / Tía",
            6: "Sobrino / Sobrina",
            7: "Primo / Prima",
            8: "Cónyuge",
            9: "Suegro / Suegra",
            10: "Cuñado / Cuñada",
            11: "Otro",
        },
    )
    create_catalog("payment_method", "payment_method_id", {0: "Contado", 1: "A crédito"})

    op.execute(
        """
        CREATE TABLE client (
            client_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            responsible_user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            client_type_id integer NOT NULL REFERENCES client_type ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE TABLE family_references (
            family_reference_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            client_id uuid NOT NULL REFERENCES client ON DELETE RESTRICT,
            kinship_id integer REFERENCES kinship ON DELETE RESTRICT,
            reference_name text,
            reference_contact_number text,
            reference_occupation text,
            observations text
        )
        """
    )
    op.execute(
        """
        CREATE TABLE sector_references (
            sector_reference_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            client_id uuid NOT NULL REFERENCES client ON DELETE RESTRICT,
            name text,
            reference_address text,
            observations text
        )
        """
    )
    op.execute(
        """
        CREATE TABLE commercial_references (
            commercial_reference_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            client_id uuid NOT NULL REFERENCES client ON DELETE RESTRICT,
            name text,
            reference_address text,
            reference_contact_number text,
            reference_business_relation text,
            reference_birth_date date,
            payment_method_id integer REFERENCES payment_method ON DELETE RESTRICT,
            reference_amount numeric(15, 2) CHECK (reference_amount > 0),
            observations text
        )
        """
    )
    op.execute("CREATE INDEX family_references_client_id_idx ON family_references (client_id)")
    op.execute("CREATE INDEX sector_references_client_id_idx ON sector_references (client_id)")
    op.execute("CREATE INDEX commercial_references_client_id_idx ON commercial_references (client_id)")


def downgrade() -> None:
    op.execute(
        "DROP TABLE commercial_references, sector_references, family_references, client, "
        "payment_method, kinship, client_type"
    )
