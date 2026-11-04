"""Loans, their guarantees and their catalogs."""
from alembic import op

from catalogs import create_catalog

revision = "0005_loan_data"
down_revision = "0004_personal_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("loan_status", "loan_status_id", {0: "PENDING", 1: "ACTIVE", 2: "TERMINATED", 3: "OVERDUE"})
    create_catalog(
        "loan_destination",
        "loan_destination_id",
        {0: "Capital de Trabajo", 1: "Compra de Cartera", 2: "Activo Fijo"},
    )
    create_catalog("loan_payment_frequency", "loan_payment_frequency_id", {0: "Semanal", 1: "Mensual", 2: "Anual"})
    create_catalog("portfolio", "portfolio_id", {0: "Promociones", 1: "Finnet", 2: "Finance", 3: "Oscorp"})
    create_catalog(
        "property_type",
        "property_type_id",
        {
            0: "Apartamento",
            1: "Casa",
            2: "Local comercial",
            3: "Oficina",
            4: "Bodega",
            5: "Finca",
            6: "Terreno urbano",
            7: "Lote rural",
            8: "Depósito",
            9: "Copropiedad sobre inmueble",
        },
    )
    create_catalog(
        "vehicle_type",
        "vehicle_type_id",
        {
            0: "Otro",
            1: "Automóvil particular",
            2: "Camioneta SUV",
            3: "Camioneta Pickup",
            4: "Furgón / Van",
            5: "Taxi",
            6: "Motocicleta",
            7: "Motocarro",
            8: "Camión ligero",
            9: "Camión pesado",
            10: "Tractocamión",
            11: "Bus",
            12: "Microbús / Buseta",
            13: "Maquinaria amarilla",
            14: "Tractor agrícola",
            15: "Remolque / Semirremolque",
        },
    )
    create_catalog(
        "personal_guarantee_kinship",
        "personal_guarantee_kinship_id",
        {
            0: "Conocido",
            1: "Socio / Coasociado",
            2: "Hijo / Hija",
            3: "Padre / Madre",
            4: "Nieto / Nieta",
            5: "Abuelo / Abuela",
            6: "Hermano / Hermana",
            7: "Tío / Tía",
            8: "Sobrino / Sobrina",
            9: "Primo / Prima",
            10: "Cónyuge",
            11: "Suegro / Suegra",
            12: "Cuñado / Cuñada",
            13: "Otro",
        },
    )
    create_catalog("personal_guarantee_type", "personal_guarantee_type_id", {0: "Suficiente", 1: "Insuficiente"})

    # loan_id is text, not uuid: loans will get their own id algorithm later, and
    # only this default changes then. Until that, it matches every other id.
    op.execute(
        """
        CREATE TABLE loan_data (
            loan_id text PRIMARY KEY DEFAULT gen_random_uuid()::text,
            client_id uuid NOT NULL REFERENCES client ON DELETE RESTRICT,
            loan_status_id integer NOT NULL REFERENCES loan_status ON DELETE RESTRICT,
            intended_ciiu_code text REFERENCES ciiu_code ON DELETE RESTRICT,
            loan_destination_id integer REFERENCES loan_destination ON DELETE RESTRICT,
            loan_payment_frequency_id integer REFERENCES loan_payment_frequency ON DELETE RESTRICT,
            portfolio_id integer REFERENCES portfolio ON DELETE RESTRICT,
            loan_amount numeric(15, 2) CHECK (loan_amount > 0),
            loan_term integer CHECK (loan_term > 0),
            loan_rate numeric(7, 4) CHECK (loan_rate BETWEEN 0 AND 100),
            payday integer CHECK (payday BETWEEN 1 AND 31),
            monthly_fee numeric(15, 2) CHECK (monthly_fee > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (loan_id, client_id)
        )
        """
    )
    op.execute("CREATE INDEX loan_data_client_id_idx ON loan_data (client_id)")
    op.execute(
        """
        CREATE TABLE personal_guarantee (
            personal_guarantee_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            loan_id text NOT NULL REFERENCES loan_data ON DELETE RESTRICT,
            personal_guarantee_kinship_id integer REFERENCES personal_guarantee_kinship ON DELETE RESTRICT,
            personal_guarantee_type_id integer REFERENCES personal_guarantee_type ON DELETE RESTRICT,
            name text,
            user_document_type integer REFERENCES user_document_type ON DELETE RESTRICT,
            guarantee_document_number text
        )
        """
    )
    op.execute("CREATE INDEX personal_guarantee_loan_id_idx ON personal_guarantee (loan_id)")

    # A loan has any number of personal guarantees, but at most one of each of
    # these three kinds (Architecture, Files).
    op.execute(
        """
        CREATE TABLE property_guarantee (
            property_guarantee_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            loan_id text NOT NULL UNIQUE REFERENCES loan_data ON DELETE RESTRICT,
            property_type_id integer REFERENCES property_type ON DELETE RESTRICT,
            property_registration_number text,
            property_commercial_value numeric(15, 2) CHECK (property_commercial_value > 0),
            property_cadastral_value numeric(15, 2) CHECK (property_cadastral_value > 0),
            description text
        )
        """
    )
    op.execute(
        """
        CREATE TABLE vehicular_guarantee (
            vehicular_guarantee_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            loan_id text NOT NULL UNIQUE REFERENCES loan_data ON DELETE RESTRICT,
            vehicle_type_id integer REFERENCES vehicle_type ON DELETE RESTRICT,
            license_plate text,
            market_value numeric(15, 2) CHECK (market_value > 0),
            real_value numeric(15, 2) CHECK (real_value > 0),
            description text
        )
        """
    )
    op.execute(
        """
        CREATE TABLE extra_guarantee (
            extra_guarantee_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            loan_id text NOT NULL UNIQUE REFERENCES loan_data ON DELETE RESTRICT,
            identification_number text,
            market_value numeric(15, 2) CHECK (market_value > 0),
            real_value numeric(15, 2) CHECK (real_value > 0),
            description text
        )
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TABLE extra_guarantee, vehicular_guarantee, property_guarantee, personal_guarantee, "
        "loan_data, personal_guarantee_type, personal_guarantee_kinship, vehicle_type, property_type, "
        "portfolio, loan_payment_frequency, loan_destination, loan_status"
    )
