import psycopg
from psycopg.rows import dict_row
from .settings import DB, ROOT


def connect(dsn=None):
    return psycopg.connect(dsn or DB, row_factory=dict_row)


def initialize():
    with connect() as conn:
        conn.execute((ROOT / "app/schema.sql").read_text(), prepare=False)
