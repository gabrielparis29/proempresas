import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

engine = create_engine(make_url(os.environ["DATABASE_URL"]).set(drivername="postgresql+psycopg"))


def database_reachable():
    """For the admin dashboard's service-status check -- any failure just means it reads as down."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
