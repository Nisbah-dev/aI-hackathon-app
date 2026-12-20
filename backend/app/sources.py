"""Client data imports and HTTPS feed connections for the active study area."""

import csv
import io
import ipaddress
import json
import os
import socket
import sqlite3
import ssl
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import urllib3
from cryptography.fernet import Fernet, InvalidToken

ROOT = Path(__file__).resolve().parents[2]
FIELDS = {
    "ndvi": (-1, 1),
    "lst_c": (-80, 100),
    "water_constraint": (0, 100),
    "environmental_pressure": (0, 100),
    "feasibility": (0, 100),
}
MAX_BYTES = 2_000_000


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def database():
    url = os.getenv("SITEWISE_SOURCES_DATABASE_URL")
    if url:
        from . import source_postgres

        with source_postgres.connect(url) as conn:
            source_postgres.initialize(conn, url)
            conn.execute("SET LOCAL search_path TO sitewise_sources, public")
            yield source_postgres.Connection(conn)
        return
    directory = Path(os.getenv("SITEWISE_STATE_DIR", ROOT / ".run" / "client-data"))
    directory.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(directory / "sources.sqlite3", timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
          id TEXT PRIMARY KEY, area TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
          url TEXT, secret TEXT, active INTEGER NOT NULL DEFAULT 1, updated_at TEXT, error TEXT,
          interval_minutes INTEGER NOT NULL DEFAULT 0, last_attempt TEXT
        );
        CREATE TABLE IF NOT EXISTS observations (
          area TEXT NOT NULL, block_id TEXT NOT NULL, field TEXT NOT NULL, value REAL NOT NULL,
          source_id TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(area, block_id, field)
        );
        CREATE TABLE IF NOT EXISTS sync_log (
          id INTEGER PRIMARY KEY AUTOINCREMENT, area TEXT NOT NULL, source_id TEXT NOT NULL,
          timestamp TEXT NOT NULL, rows INTEGER NOT NULL
        );
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sources)")}
        if "interval_minutes" not in columns:
            conn.execute("ALTER TABLE sources ADD COLUMN interval_minutes INTEGER NOT NULL DEFAULT 0")
        if "last_attempt" not in columns:
            conn.execute("ALTER TABLE sources ADD COLUMN last_attempt TEXT")
        with conn:
            yield conn
    finally:
        conn.close()


def area_key():
    return os.getenv("STUDY_AREA_ID", "default")


def overlay(data):
    """Apply latest accepted values before scoring. Base geometry remains unchanged."""
    if os.getenv("VERCEL") and not os.getenv("SITEWISE_SOURCES_DATABASE_URL"):
        return data
    with database() as conn:
        rows = conn.execute(
            "SELECT o.*, s.name AS source_name FROM observations o JOIN sources s ON s.id=o.source_id "
            "WHERE o.area = ?",
            (area_key(),),
        ).fetchall()
        revision = conn.execute(
            "SELECT COALESCE(MAX(id),0) FROM sync_log WHERE area = ?", (area_key(),)
        ).fetchone()[0]
    if not rows:
        return data
    by_id = {str(f["properties"]["id"]): f["properties"] for f in data["features"]}
    for row in rows:
        if row["block_id"] in by_id:
            properties = by_id[row["block_id"]]
            properties[row["field"]] = row["value"]
            properties.setdefault("_field_sources", {})[row["field"]] = {
                "source": row["source_name"],
                "updated_at": row["updated_at"],
            }
    metadata = dict(data.get("metadata", {}))
    metadata.update(
        status="Client-updated dataset",
        revision=str(revision),
        note="Client inputs override matching fields. Other fields retain their original values. "
        "Original dataset: " + str(metadata.get("note", "Review original source qualifications.")),
        original_status=metadata.get("status", "Unspecified"),
        original_source=metadata.get("source", "Unspecified"),
    )
    data["metadata"] = metadata
    return data


def parse_records(content, format_name, valid_ids):
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ValueError("File exceeds the 2 MB limit.")
    if format_name == "csv":
        reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")))
        if not reader.fieldnames or "id" not in reader.fieldnames:
            raise ValueError("CSV requires an id column.")
        records = list(reader)
    elif format_name == "geojson":
        document = json.loads(content)
        if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
            raise ValueError("GeoJSON must be a FeatureCollection.")
        features = document.get("features", [])
        if not isinstance(features, list) or any(
            not isinstance(f, dict) or not isinstance(f.get("properties"), dict) for f in features
        ):
            raise ValueError("Each GeoJSON feature must have properties.")
        records = [f["properties"] for f in features]
    else:
        raise ValueError("Use CSV or GeoJSON.")
    if not records or len(records) > 10000:
        raise ValueError("Provide between 1 and 10,000 records.")
    result, seen = [], set()
    for record in records:
        ident = str(record.get("id", "")).strip()
        if ident not in valid_ids or ident in seen:
            raise ValueError(f"Unknown or duplicate block ID: {ident[:80]}")
        seen.add(ident)
        values = {}
        for field, (low, high) in FIELDS.items():
            raw = record.get(field)
            if raw is None or raw == "":
                continue
            try:
                value = float(raw)
            except (ValueError, TypeError) as exc:
                raise ValueError(f"{ident}: invalid {field}.") from exc
            if not low <= value <= high:
                raise ValueError(f"{ident}: {field} must be between {low} and {high}.")
            values[field] = value
        if not values:
            raise ValueError(f"{ident}: no supported data fields.")
        result.append((ident, values))
    return result


def save_records(source_id, records, name=None, kind="file"):
    stamp = now()
    with database() as conn:
        if name:
            conn.execute(
                "INSERT INTO sources(id,area,name,kind,updated_at) VALUES(?,?,?,?,?)",
                (source_id, area_key(), name, kind, stamp),
            )
        else:
            conn.execute(
                "UPDATE sources SET updated_at=?, error=NULL WHERE id=? AND area=?",
                (stamp, source_id, area_key()),
            )
        for ident, values in records:
            for field, value in values.items():
                conn.execute(
                    """INSERT INTO observations VALUES(?,?,?,?,?,?)
                  ON CONFLICT(area,block_id,field) DO UPDATE SET value=excluded.value,
                    source_id=excluded.source_id, updated_at=excluded.updated_at""",
                    (area_key(), ident, field, value, source_id, stamp),
                )
        conn.execute(
            "INSERT INTO sync_log(area,source_id,timestamp,rows) VALUES(?,?,?,?)",
            (area_key(), source_id, stamp, len(records)),
        )
    return {"rows": len(records), "updated_at": stamp}


def cipher():
    key = os.getenv("SITEWISE_CONNECTOR_KEY")
    if not key:
        raise ValueError("Server encryption key is required for authenticated feeds.")
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as exc:
        raise ValueError("Server connector encryption key is invalid.") from exc


def validate_url(url):
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.fragment
        or parts.query
        or parts.port not in (None, 443)
    ):
        raise ValueError(
            "Use a public HTTPS URL on port 443 without credentials, query parameters or fragments."
        )
    return parts


def fetch_feed(url, secret=None):
    parts = validate_url(url)
    try:
        addresses = {
            item[4][0] for item in socket.getaddrinfo(parts.hostname, 443, socket.AF_INET, socket.SOCK_STREAM)
        }
        if not addresses or any(
            not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast for a in addresses
        ):
            raise ValueError("Feed must resolve to a public IPv4 address.")
        # Pin the validated address while verifying TLS against the original hostname.
        pool = urllib3.HTTPSConnectionPool(
            sorted(addresses)[0],
            port=443,
            server_hostname=parts.hostname,
            assert_hostname=parts.hostname,
            cert_reqs=ssl.CERT_REQUIRED,
            timeout=urllib3.Timeout(connect=8, read=15),
            retries=False,
        )
        headers = {"Host": parts.hostname, "Accept": "application/json,text/csv"}
        if secret:
            headers["Authorization"] = "Bearer " + secret
        target = parts.path or "/"
        if parts.query:
            target += "?" + parts.query
        try:
            response = pool.request("GET", target, headers=headers, redirect=False, preload_content=False)
            try:
                if response.status != 200:
                    raise ValueError(f"Feed returned HTTP {response.status}. Redirects are not followed.")
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise ValueError("Feed exceeds the 2 MB limit.")
                return body.decode("utf-8-sig")
            finally:
                response.close()
        finally:
            pool.close()
    except (OSError, urllib3.exceptions.HTTPError, UnicodeError) as exc:
        raise ValueError("Could not reach the feed securely. Check its URL and availability.") from exc


def connect(name, url, token=None, format_name="geojson", interval_minutes=0):
    validate_url(url)
    if token and ("\n" in token or "\r" in token):
        raise ValueError("Invalid bearer token.")
    encrypted = (
        cipher().encrypt(json.dumps({"token": token, "format": format_name}).encode()).decode()
        if token
        else None
    )
    # Format is stored separately from encrypted credentials without exposing the token.
    ident = str(uuid4())
    with database() as conn:
        conn.execute(
            "INSERT INTO sources(id,area,name,kind,url,secret,interval_minutes) VALUES(?,?,?,?,?,?,?)",
            (ident, area_key(), name, format_name, url, encrypted, interval_minutes),
        )
    return {"id": ident}


def sync(ident, valid_ids):
    with database() as conn:
        source = conn.execute(
            "SELECT * FROM sources WHERE id=? AND area=? AND active=1 AND url IS NOT NULL",
            (ident, area_key()),
        ).fetchone()
    if not source:
        raise ValueError("Connection not found.")
    with database() as conn:
        conn.execute("UPDATE sources SET last_attempt=? WHERE id=? AND area=?", (now(), ident, area_key()))
    token = None
    try:
        if source["secret"]:
            token = json.loads(cipher().decrypt(source["secret"].encode()))["token"]
        content = fetch_feed(source["url"], token)
        records = parse_records(content, source["kind"], valid_ids)
        return save_records(ident, records)
    except (ValueError, InvalidToken, KeyError, TypeError) as exc:
        message = str(exc) if isinstance(exc, ValueError) else "Invalid feed or credential."
        with database() as conn:
            conn.execute("UPDATE sources SET error=? WHERE id=? AND area=?", (message, ident, area_key()))
        raise ValueError(message) from exc


def list_sources():
    with database() as conn:
        sources = [
            dict(row)
            for row in conn.execute(
                "SELECT id,name,kind,url,updated_at,error,interval_minutes,last_attempt FROM sources "
                "WHERE area=? AND active=1 ORDER BY rowid DESC",
                (area_key(),),
            )
        ]
        history = [
            dict(row)
            for row in conn.execute(
                "SELECT l.timestamp,l.rows,s.name FROM sync_log l JOIN sources s ON s.id=l.source_id "
                "WHERE l.area=? ORDER BY l.id DESC LIMIT 20",
                (area_key(),),
            )
        ]
    return {
        "sources": sources,
        "history": history,
        "fields": list(FIELDS),
        "authenticated_feeds_enabled": bool(os.getenv("SITEWISE_CONNECTOR_KEY")),
    }


def disconnect(ident):
    """Remove feed credentials while retaining imported observations and audit history."""
    with database() as conn:
        cursor = conn.execute(
            "UPDATE sources SET active=0, secret=NULL WHERE id=? AND area=? AND url IS NOT NULL AND active=1",
            (ident, area_key()),
        )
        return cursor.rowcount > 0


def due_sources():
    with database() as conn:
        return [
            row[0]
            for row in conn.execute(
                "SELECT id FROM sources WHERE area=? AND active=1 AND url IS NOT NULL AND interval_minutes > 0 "
                "AND (last_attempt IS NULL OR (julianday('now') - julianday(last_attempt)) * 1440 >= interval_minutes) "
                "ORDER BY last_attempt LIMIT 5",
                (area_key(),),
            )
        ]
