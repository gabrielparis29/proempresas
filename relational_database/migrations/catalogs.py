"""Shared by the migrations: a catalog is an integer id plus a unique text."""
import sqlalchemy as sa
from alembic import op


def create_catalog(table: str, id_column: str, values: dict[int, str]) -> None:
    op.execute(
        f"""
        CREATE TABLE {table} (
            {id_column} integer PRIMARY KEY,
            description text NOT NULL UNIQUE
        )
        """
    )
    target = sa.table(table, sa.column(id_column, sa.Integer), sa.column("description", sa.Text))
    op.bulk_insert(target, [{id_column: k, "description": v} for k, v in values.items()])
