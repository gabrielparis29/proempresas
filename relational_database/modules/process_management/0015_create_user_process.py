"""Crear usuario as a Process: Administrador-only, a single Inputs subprocess."""
from alembic import op

revision = "0015_create_user_process"
down_revision = "0014_owns_real_estate"
branch_labels = None
depends_on = None

# Fixed ids, same convention as Process 1 in 0002_process_management.
RULE_0 = "00000000-0000-0000-0000-000000000000"
PROCESS_2 = "00000000-0000-0000-0000-000000000102"
SUBPROCESS_2 = "00000000-0000-0000-0000-000000000202"
METHOD_2 = "00000000-0000-0000-0000-000000000302"


def upgrade() -> None:
    op.execute(
        f"""
        INSERT INTO process (process_id, name, description, first_tier_required_code)
        VALUES ('{PROCESS_2}', 'CREAR USUARIO', 'Registrar un nuevo usuario ejecutivo', 0)
        """
    )
    op.execute(
        f"""
        INSERT INTO subprocess (subprocess_id, tier_code, name, viewport_rules_id)
        VALUES ('{SUBPROCESS_2}', 0, 'Inputs', '{RULE_0}')
        """
    )
    op.execute(f"INSERT INTO method (method_id, subprocess_id, code) VALUES ('{METHOD_2}', '{SUBPROCESS_2}', 1)")
    op.execute(
        f"""
        INSERT INTO process_subprocess (process_id, subprocess_id, step_position)
        VALUES ('{PROCESS_2}', '{SUBPROCESS_2}', 0)
        """
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM process_subprocess WHERE process_id = '{PROCESS_2}'")
    op.execute(f"DELETE FROM method WHERE subprocess_id = '{SUBPROCESS_2}'")
    op.execute(f"DELETE FROM subprocess WHERE subprocess_id = '{SUBPROCESS_2}'")
    op.execute(f"DELETE FROM process WHERE process_id = '{PROCESS_2}'")
