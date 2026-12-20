"""Apply versioned SQL migrations under a PostgreSQL advisory lock."""

import os
from pathlib import Path

import psycopg

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"


def migrate(conn):
    conn.execute("SELECT pg_advisory_xact_lock(74281031)")
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY)")
    for file in sorted(MIGRATIONS.glob("*.sql")):
        if not conn.execute("SELECT 1 FROM schema_migrations WHERE version = %s", (file.name,)).fetchone():
            conn.execute(file.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations VALUES (%s)", (file.name,))


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        migrate(connection)
