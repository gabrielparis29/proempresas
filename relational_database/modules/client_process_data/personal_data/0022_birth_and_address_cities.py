"""City of birth and city of main address -- a searchable catalog (like ciiu_code) rather than
free text, loaded from seed_data the same way. Not the full DANE list of 1,122 municipios, just
the capitals and other commonly-referenced ones; more rows can be added the same way later."""
import csv
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "0022_birth_and_address_cities"
down_revision = "0021_self_guarantee_values"
branch_labels = None
depends_on = None

CITIES_CSV = Path(__file__).parents[1] / "seed_data" / "cities.csv"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE city (
            city_id integer PRIMARY KEY,
            description text NOT NULL UNIQUE
        )
        """
    )
    with CITIES_CSV.open(encoding="utf-8", newline="") as rows:
        target = sa.table("city", sa.column("city_id", sa.Integer), sa.column("description", sa.Text))
        op.bulk_insert(target, [{"city_id": int(row["city_id"]), "description": row["description"]} for row in csv.DictReader(rows)])

    op.execute(
        """
        ALTER TABLE personal_data
            ADD COLUMN birth_city_id integer REFERENCES city ON DELETE RESTRICT,
            ADD COLUMN main_address_city_id integer REFERENCES city ON DELETE RESTRICT
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE personal_data DROP COLUMN birth_city_id, DROP COLUMN main_address_city_id")
    op.execute("DROP TABLE city")
