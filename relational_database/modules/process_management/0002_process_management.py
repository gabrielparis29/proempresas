"""Process definitions, read-only in the prototype, and Process 1."""
from alembic import op

revision = "0002_process_management"
down_revision = "0001_identity_access"
branch_labels = None
depends_on = None

# Seeded rows keep fixed ids, so every environment has the same definitions.
RULE_0 = "00000000-0000-0000-0000-000000000000"
RULE_1 = "00000000-0000-0000-0000-000000000001"
PROCESS_1 = "00000000-0000-0000-0000-000000000101"
SUBPROCESS_1 = "00000000-0000-0000-0000-000000000201"
METHOD_1 = "00000000-0000-0000-0000-000000000301"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE viewport_rules (
            viewport_rules_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            code integer NOT NULL UNIQUE CHECK (code >= 0)
        )
        """
    )
    op.execute(
        f"""
        INSERT INTO viewport_rules (viewport_rules_id, code)
        VALUES ('{RULE_0}', 0), ('{RULE_1}', 1)
        """
    )
    op.execute(
        """
        CREATE TABLE process (
            process_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name text NOT NULL,
            description text NOT NULL,
            first_tier_required_code integer NOT NULL REFERENCES tier ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        f"""
        CREATE TABLE subprocess (
            subprocess_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tier_code integer NOT NULL REFERENCES tier ON DELETE RESTRICT,
            name text NOT NULL,
            viewport_rules_id uuid NOT NULL DEFAULT '{RULE_0}'
                REFERENCES viewport_rules ON DELETE RESTRICT
        )
        """
    )
    op.execute(
        """
        CREATE TABLE method (
            method_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            subprocess_id uuid NOT NULL REFERENCES subprocess ON DELETE RESTRICT,
            code integer NOT NULL CHECK (code >= 0)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE process_subprocess (
            process_id uuid NOT NULL REFERENCES process ON DELETE RESTRICT,
            subprocess_id uuid NOT NULL REFERENCES subprocess ON DELETE RESTRICT,
            step_position integer NOT NULL CHECK (step_position >= 0),
            PRIMARY KEY (process_id, subprocess_id),
            UNIQUE (process_id, step_position)
        )
        """
    )
    op.execute(
        f"""
        INSERT INTO process (process_id, name, description, first_tier_required_code)
        VALUES ('{PROCESS_1}', 'LEVANTAMIENTO', 'Recopilación de información', 1)
        """
    )
    op.execute(
        f"""
        INSERT INTO subprocess (subprocess_id, tier_code, name, viewport_rules_id)
        VALUES ('{SUBPROCESS_1}', 1, 'Levantamiento', '{RULE_1}')
        """
    )
    op.execute(f"INSERT INTO method (method_id, subprocess_id, code) VALUES ('{METHOD_1}', '{SUBPROCESS_1}', 1)")
    op.execute(
        f"""
        INSERT INTO process_subprocess (process_id, subprocess_id, step_position)
        VALUES ('{PROCESS_1}', '{SUBPROCESS_1}', 0)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE process_subprocess, method, subprocess, process, viewport_rules")
