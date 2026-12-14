"""Each portfolio's own NIT, needed wherever a document has to state who the fund belongs to."""
from alembic import op

revision = "0025_portfolio_nit"
down_revision = "0024_worker_heartbeat"
branch_labels = None
depends_on = None

# portfolio_id -> NIT, from 0005_loan_data's seed values.
NITS = {
    0: "900591007-0",  # Promociones -> Promociones Empresariales SAS
    1: "901905773-8",  # Finnet -> Finnet Gestores Financieros S.A.S.
    2: "901888543-7",  # Finance -> DSH Finance SAS
    3: "900709310-8",  # Oscorp -> Promociones Empresariales Oscorp SAS
}


def upgrade() -> None:
    op.execute("ALTER TABLE portfolio ADD COLUMN nit text")
    for portfolio_id, nit in NITS.items():
        op.execute(f"UPDATE portfolio SET nit = '{nit}' WHERE portfolio_id = {portfolio_id}")
    op.execute("ALTER TABLE portfolio ALTER COLUMN nit SET NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE portfolio DROP COLUMN nit")
