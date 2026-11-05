import os

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

engine = create_engine(make_url(os.environ["DATABASE_URL"]).set(drivername="postgresql+psycopg"))
