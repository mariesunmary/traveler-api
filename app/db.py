"""Робота з PostgreSQL: пул з'єднань та ініціалізація схеми."""
import os
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/traveler"
)
SCHEMA_FILE = Path(__file__).resolve().parent.parent / "db" / "schema.sql"

pool = ConnectionPool(
    DATABASE_URL,
    min_size=int(os.getenv("DB_POOL_MIN", "4")),
    max_size=int(os.getenv("DB_POOL_MAX", "20")),
    kwargs={"row_factory": dict_row},
    open=False,
)


def init_schema() -> None:
    """Створює таблиці, якщо база ще порожня."""
    with pool.connection() as conn:
        exists = conn.execute("SELECT to_regclass('public.travel_plans') AS t").fetchone()
        if exists["t"] is None:
            conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
