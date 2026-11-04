"""Identity and access: users, PINs and sessions."""
from alembic import op

from catalogs import create_catalog

revision = "0001_identity_access"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_catalog("tier", "tier_code", {0: "Administrador", 1: "Ejecutivo"})
    create_catalog("user_status", "user_status_id", {0: "PENDING", 1: "ACTIVATED", 2: "DEACTIVATED"})
    create_catalog("user_document_type", "user_document_type", {0: "NIT", 1: "CC", 2: "CE"})

    # "user" is a reserved word in PostgreSQL, so this one table is plural.
    op.execute(
        """
        CREATE TABLE users (
            user_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tier_code integer NOT NULL REFERENCES tier ON DELETE RESTRICT,
            user_status_id integer NOT NULL REFERENCES user_status ON DELETE RESTRICT,
            name text NOT NULL,
            email text NOT NULL UNIQUE,
            contact_number text NOT NULL UNIQUE,
            user_document_type integer NOT NULL REFERENCES user_document_type ON DELETE RESTRICT,
            document_number text NOT NULL,
            UNIQUE (user_document_type, document_number)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE credential (
            credential_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL UNIQUE REFERENCES users ON DELETE RESTRICT,
            pin_hash text NOT NULL,
            established_at timestamptz NOT NULL DEFAULT now(),
            failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
            locked_until timestamptz
        )
        """
    )
    op.execute(
        """
        CREATE TABLE activation_token (
            token_hash text PRIMARY KEY,
            user_id uuid NOT NULL UNIQUE REFERENCES users ON DELETE RESTRICT,
            expires_at timestamptz NOT NULL,
            used_state boolean NOT NULL DEFAULT false
        )
        """
    )
    op.execute(
        """
        CREATE TABLE refresh_token (
            token_hash text PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users ON DELETE RESTRICT,
            family_id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            rotated_at timestamptz,
            revoked_at timestamptz
        )
        """
    )
    op.execute("CREATE INDEX refresh_token_family_id_idx ON refresh_token (family_id)")
    op.execute("CREATE INDEX refresh_token_user_id_idx ON refresh_token (user_id)")


def downgrade() -> None:
    op.execute(
        "DROP TABLE refresh_token, activation_token, credential, users, "
        "user_document_type, user_status, tier"
    )
