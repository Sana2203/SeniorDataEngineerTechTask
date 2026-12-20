"""Load phase: write transformed records into SQLite tables (idempotent upserts)."""
import logging
import re
import sqlite3
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_PREFIX = "xx_"  # replace with your initials, e.g. "js_"
SCHEMA_PATH = Path(__file__).resolve().parent.parent / "sql" / "schema_setup.sql"

USER_COLUMNS = (
    "id", "name", "username", "email", "phone", "website", "address_street",
    "address_suite", "address_city", "address_zipcode", "address_geo_lat",
    "address_geo_lng", "company_name", "company_catch_phrase", "company_bs",
)
POST_COLUMNS = ("id", "user_id", "title", "body", "status")
ENRICHED_COLUMNS = (
    "post_id", "user_id", "title", "body", "status", "user_name", "user_username",
    "user_email", "user_phone", "user_website", "user_city", "user_company_name",
)

_PREFIX_RE = re.compile(r"^[a-z][a-z0-9]*_$")


def validate_prefix(prefix: str) -> str:
    """Prefix is interpolated into SQL identifiers, so only allow e.g. 'js_'."""
    if not _PREFIX_RE.match(prefix):
        raise ValueError(
            f"Invalid table prefix {prefix!r}: use lowercase letters/digits ending in '_' (e.g. 'js_')"
        )
    return prefix


def create_schema(conn, prefix, schema_path=SCHEMA_PATH):
    validate_prefix(prefix)
    sql = Path(schema_path).read_text(encoding="utf-8").replace("{prefix}", prefix)
    conn.executescript(sql)


def _upsert(conn, table, columns, rows):
    placeholders = ", ".join(f":{c}" for c in columns)
    sql = f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    conn.executemany(sql, rows)
    logger.info("Loaded %d row(s) into %s", len(rows), table)


def load_all(db_path, users, posts, enriched_posts, prefix=DEFAULT_PREFIX, schema_path=SCHEMA_PATH):
    """Create tables if needed and upsert all rows in a single transaction.

    Either everything is committed or (on error) nothing is. Re-running with the same
    data leaves the tables unchanged.
    """
    validate_prefix(prefix)
    conn = sqlite3.connect(str(db_path))
    try:
        create_schema(conn, prefix, schema_path)
        with conn:  # transaction: commit on success, rollback on exception
            _upsert(conn, f"{prefix}users", USER_COLUMNS, users)
            _upsert(conn, f"{prefix}posts", POST_COLUMNS, posts)
            _upsert(conn, f"{prefix}enriched_posts", ENRICHED_COLUMNS, enriched_posts)
    finally:
        conn.close()
