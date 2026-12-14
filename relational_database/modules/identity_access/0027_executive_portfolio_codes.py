"""Each Ejecutivo's own code for the loan id (Estructura Numeración Pagarés y Créditos):
one shared letter for Finnet/Finance, and a separate two-digit code each for Promociones and
Oscorp. finnet_finance is one combined pool (the executive's single letter covers both
portfolios, so it's stored once, not as two colliding rows); promociones/oscorp share a
separate combined pool of two-digit codes, so no two executives -- and no executive against
another's Promociones/Oscorp code -- can collide.

Existing Ejecutivos get random, already-unique codes assigned here; going forward every new
Ejecutivo gets theirs at creation (see modules/identity_access/application/user_management).
"""
import random

import sqlalchemy as sa
from alembic import op

revision = "0027_executive_portfolio_codes"
down_revision = "0026_portfolio_legal_name"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE executive_portfolio_code (
            user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            code_group text NOT NULL CHECK (code_group IN ('finnet_finance', 'promociones', 'oscorp')),
            code text NOT NULL CHECK (
                (code_group = 'finnet_finance' AND code ~ '^[A-Z]$') OR
                (code_group IN ('promociones', 'oscorp') AND code ~ '^[0-9]{2}$')
            ),
            PRIMARY KEY (user_id, code_group)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX executive_portfolio_code_letter_idx ON executive_portfolio_code (code)
        WHERE code_group = 'finnet_finance'
    """)
    op.execute("""
        CREATE UNIQUE INDEX executive_portfolio_code_digit_idx ON executive_portfolio_code (code)
        WHERE code_group IN ('promociones', 'oscorp')
    """)

    connection = op.get_bind()
    user_ids = [row[0] for row in connection.execute(sa.text("SELECT user_id FROM users WHERE tier_code = 1"))]

    random.seed(0)
    letters = random.sample([chr(c) for c in range(ord("A"), ord("Z") + 1)], len(user_ids))
    digits = random.sample([f"{n:02d}" for n in range(100)], len(user_ids) * 2)

    rows = []
    for i, user_id in enumerate(user_ids):
        rows.append({"user_id": user_id, "code_group": "finnet_finance", "code": letters[i]})
        rows.append({"user_id": user_id, "code_group": "promociones", "code": digits[2 * i]})
        rows.append({"user_id": user_id, "code_group": "oscorp", "code": digits[2 * i + 1]})
    if rows:
        connection.execute(
            sa.text("INSERT INTO executive_portfolio_code (user_id, code_group, code) VALUES (:user_id, :code_group, :code)"),
            rows,
        )


def downgrade() -> None:
    op.execute("DROP TABLE executive_portfolio_code")
