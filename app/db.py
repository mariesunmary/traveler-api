"""Робота з PostgreSQL: пул з'єднань та ініціалізація схеми."""
import os
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/traveler"
)
DB_DIR = Path(__file__).resolve().parent.parent / "db"
SCHEMA_FILE = DB_DIR / "schema.sql"
MIGRATIONS_DIR = DB_DIR / "migrations"

pool = ConnectionPool(
    DATABASE_URL,
    min_size=int(os.getenv("DB_POOL_MIN", "4")),
    max_size=int(os.getenv("DB_POOL_MAX", "20")),
    kwargs={"row_factory": dict_row},
    open=False,
)


def init_schema() -> None:
    """Створює таблиці, якщо база ще порожня, і застосовує ідемпотентні міграції."""
    with pool.connection() as conn, conn.transaction():
        # кілька воркерів uvicorn стартують одночасно - серіалізуємо ініціалізацію
        conn.execute("SELECT pg_advisory_xact_lock(4567)")
        exists = conn.execute("SELECT to_regclass('public.travel_plans') AS t").fetchone()
        if exists["t"] is None:
            conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            conn.execute(migration.read_text(encoding="utf-8"))
