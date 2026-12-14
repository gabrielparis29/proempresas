"""Each portfolio's own legal name, to replace the Acta cover's hardcoded placeholder names
alongside the real NIT 0025_portfolio_nit added.
"""
from alembic import op

revision = "0026_portfolio_legal_name"
down_revision = "0025_portfolio_nit"
branch_labels = None
depends_on = None

# portfolio_id -> legal name, matched the same way 0025_portfolio_nit matched NITs.
LEGAL_NAMES = {
    0: "Promociones Empresariales SAS",
    1: "Finnet Gestores Financieros S.A.S.",
    2: "DSH Finance SAS",
    3: "Promociones Empresariales Oscorp SAS",
}


def upgrade() -> None:
    op.execute("ALTER TABLE portfolio ADD COLUMN legal_name text")
    for portfolio_id, legal_name in LEGAL_NAMES.items():
        op.execute(f"UPDATE portfolio SET legal_name = '{legal_name}' WHERE portfolio_id = {portfolio_id}")
    op.execute("ALTER TABLE portfolio ALTER COLUMN legal_name SET NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE portfolio DROP COLUMN legal_name")
