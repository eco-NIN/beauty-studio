from functools import lru_cache
from os import environ

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def database_url() -> str:
    url = environ.get("DATABASE_URL", "").strip()
    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError("Configure DATABASE_URL with a postgresql+psycopg:// URL.")
    return url


@lru_cache
def get_engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)
