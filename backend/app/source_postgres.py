"""PostgreSQL storage for source observations in serverless deployments."""

import threading

import psycopg

_lock = threading.Lock()
_initialized = set()

SCHEMA = """
CREATE SCHEMA IF NOT EXISTS sitewise_sources;
CREATE TABLE IF NOT EXISTS sitewise_sources.sources (
  id TEXT PRIMARY KEY, area TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
  url TEXT, secret TEXT, active INTEGER NOT NULL DEFAULT 1, updated_at TEXT, error TEXT,
  interval_minutes INTEGER NOT NULL DEFAULT 0, last_attempt TEXT
);
CREATE TABLE IF NOT EXISTS sitewise_sources.observations (
  area TEXT NOT NULL, block_id TEXT NOT NULL, field TEXT NOT NULL, value DOUBLE PRECISION NOT NULL,
  source_id TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(area, block_id, field)
);
CREATE TABLE IF NOT EXISTS sitewise_sources.sync_log (
  id BIGSERIAL PRIMARY KEY, area TEXT NOT NULL, source_id TEXT NOT NULL,
  timestamp TEXT NOT NULL, rows INTEGER NOT NULL
);
"""


class Row(dict):
    """Support the named and positional access used by the SQLite implementation."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


def row_factory(cursor):
    names = [column.name for column in cursor.description] if cursor.description else []
    return lambda values: Row(zip(names, values))


class Connection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        sql = sql.replace("?", "%s").replace(
            "ORDER BY rowid DESC", "ORDER BY updated_at DESC NULLS LAST, id"
        ).replace(
            "(julianday('now') - julianday(last_attempt)) * 1440 >= interval_minutes",
            "EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - CAST(last_attempt AS timestamptz))) / 60 >= interval_minutes",
        )
        return self.connection.execute(sql, params)


def initialize(connection, url):
    with _lock:
        if url in _initialized:
            return
        # Serialize schema creation across independent function instances.
        connection.execute("SELECT pg_advisory_xact_lock(783219045)")
        connection.execute(SCHEMA)
        connection.commit()
        _initialized.add(url)


def connect(url):
    return psycopg.connect(url, row_factory=row_factory, connect_timeout=10)
