"""CIIU codes, loaded from seed_data, and each client's personal data."""
import csv
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0004_personal_data"
down_revision = "0003_clients"
branch_labels = None
depends_on = None

CIIU_CSV = Path(__file__).parents[1] / "seed_data" / "ciiu_codes.csv"


def upgrade() -> None:
    op.execute(
        r"""
        CREATE TABLE ciiu_code (
            ciiu_code text PRIMARY KEY CHECK (ciiu_code ~ '^[0-9]{4}$'),
            description text NOT NULL UNIQUE,
            aliases text NOT NULL DEFAULT ''
        )
        """
    )
    with CIIU_CSV.open(encoding="utf-8", newline="") as rows:
        target = sa.table(
            "ciiu_code",
            sa.column("ciiu_code", sa.Text),
            sa.column("description", sa.Text),
            sa.column("aliases", sa.Text),
        )
        op.bulk_insert(target, list(csv.DictReader(rows)))

    # client_ciiu_code stays NULL until Aprobar; the API enforces the rest.
    op.execute(
        """
        CREATE TABLE personal_data (
            client_id uuid PRIMARY KEY REFERENCES client ON DELETE RESTRICT,
            user_document_type integer NOT NULL REFERENCES user_document_type ON DELETE RESTRICT,
            client_document_number text NOT NULL,
            client_name text NOT NULL,
            birth_date date,
            client_main_address text,
            client_email text,
            client_contact_number text,
            client_ciiu_code text REFERENCES ciiu_code ON DELETE RESTRICT,
            client_height numeric(5, 2),
            client_weight numeric(5, 2),
            qualitative_report text,
            UNIQUE (user_document_type, client_document_number)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE personal_data, ciiu_code")
