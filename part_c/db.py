"""SQLite schema, CSV ingestion, secondary index management, and query-plan helpers."""

from __future__ import annotations

import csv
from pathlib import Path
import sqlite3
from typing import Iterable

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = PACKAGE_DIR / "data"
DEFAULT_ORDERS_CSV = DEFAULT_DATA_DIR / "orders.csv"
DEFAULT_TICKETS_CSV = DEFAULT_DATA_DIR / "tickets.csv"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "support.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS orders (
    order_id       TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    customer_name  TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('packed', 'shipped', 'delivered', 'returned')),
    courier        TEXT,
    awb            TEXT,
    pincode        TEXT NOT NULL,
    items          TEXT NOT NULL,
    total          INTEGER NOT NULL CHECK (total >= 0),
    CHECK (
        (status = 'packed' AND courier IS NULL AND awb IS NULL)
        OR (status != 'packed' AND courier IS NOT NULL AND awb IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS tickets (
    ticket_id      TEXT PRIMARY KEY,
    customer_phone TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    channel        TEXT NOT NULL CHECK (channel IN ('whatsapp', 'email', 'phone', 'chat')),
    message        TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('open', 'closed'))
);

CREATE TABLE IF NOT EXISTS sent_replies (
    reply_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id      TEXT NOT NULL REFERENCES tickets(ticket_id),
    order_id       TEXT REFERENCES orders(order_id),
    customer_phone TEXT NOT NULL,
    suggested_text TEXT NOT NULL,
    final_text     TEXT NOT NULL,
    was_edited     INTEGER NOT NULL CHECK (was_edited IN (0, 1)),
    sent_at        TEXT NOT NULL
);
"""

INDEX_STATEMENTS: tuple[str, ...] = (
    # Composite index: serves customer_phone equality + newest-first sort (with deterministic order_id tie-break)
    """
    CREATE INDEX IF NOT EXISTS idx_orders_phone_created
        ON orders(customer_phone, created_at DESC, order_id DESC);
    """,
    # Partial unique index: enforces unique AWBs on dispatched shipments while allowing unlimited NULLs on packed orders
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_awb_unique
        ON orders(awb) WHERE awb IS NOT NULL;
    """,
    # Partial index: isolates active 'shipped' rows ordered by created_at for the >7-day SLA flag
    """
    CREATE INDEX IF NOT EXISTS idx_orders_shipped_created
        ON orders(created_at) WHERE status = 'shipped';
    """,
    # Covering partial index: streams open tickets grouped by customer_phone with zero table lookups
    """
    CREATE INDEX IF NOT EXISTS idx_tickets_open_phone
        ON tickets(customer_phone, ticket_id) WHERE status = 'open';
    """,
    # Composite index: serves all-status ticket history per customer newest-first in lookup_customer
    """
    CREATE INDEX IF NOT EXISTS idx_tickets_phone_created
        ON tickets(customer_phone, created_at DESC, ticket_id DESC);
    """,
)


def get_connection(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(conn: sqlite3.Connection, create_indexes: bool = True) -> None:
    """Create tables and optionally build secondary indexes."""
    conn.executescript(SCHEMA_SQL)
    if create_indexes:
        apply_indexes(conn)


def apply_indexes(conn: sqlite3.Connection) -> None:
    """Create secondary indexes and update SQLite planner statistics."""
    for stmt in INDEX_STATEMENTS:
        conn.execute(stmt)
    conn.execute("ANALYZE;")
    conn.commit()


def _clean_nullable(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def load_orders_from_csv(conn: sqlite3.Connection, orders_csv: str | Path) -> int:
    """Bulk-insert orders from CSV, normalizing empty courier/awb strings to SQL NULL."""
    rows: list[tuple[object, ...]] = []
    with open(orders_csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            status = row["status"].strip()
            courier = _clean_nullable(row.get("courier"))
            awb = _clean_nullable(row.get("awb"))
            if status == "packed":
                courier = None
                awb = None
            rows.append(
                (
                    row["order_id"].strip(),
                    row["customer_phone"].strip(),
                    row["customer_name"].strip(),
                    row["created_at"].strip(),
                    status,
                    courier,
                    awb,
                    row["pincode"].strip(),
                    row["items"].strip(),
                    int(row["total"]),
                )
            )
    conn.executemany(
        """
        INSERT INTO orders (
            order_id, customer_phone, customer_name, created_at,
            status, courier, awb, pincode, items, total
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return len(rows)


def load_tickets_from_csv(conn: sqlite3.Connection, tickets_csv: str | Path) -> int:
    """Bulk-insert tickets from CSV."""
    rows: list[tuple[object, ...]] = []
    with open(tickets_csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                (
                    row["ticket_id"].strip(),
                    row["customer_phone"].strip(),
                    row["created_at"].strip(),
                    row["channel"].strip(),
                    row["message"].strip(),
                    row["status"].strip(),
                )
            )
    conn.executemany(
        """
        INSERT INTO tickets (
            ticket_id, customer_phone, created_at, channel, message, status
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    return len(rows)


def build_database(
    db_path: str | Path = DEFAULT_DB_PATH,
    orders_csv: str | Path = DEFAULT_ORDERS_CSV,
    tickets_csv: str | Path = DEFAULT_TICKETS_CSV,
    create_indexes: bool = True,
    overwrite: bool = True,
) -> tuple[int, int]:
    """Create a fresh SQLite database from CSVs (load rows first, then index)."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    if overwrite and db_file.exists():
        db_file.unlink()

    conn = get_connection(db_file)
    try:
        # Load rows before building secondary indexes to avoid per-row index write amplification.
        init_schema(conn, create_indexes=False)
        with conn:
            order_count = load_orders_from_csv(conn, orders_csv)
            ticket_count = load_tickets_from_csv(conn, tickets_csv)
        if create_indexes:
            apply_indexes(conn)
        return order_count, ticket_count
    finally:
        conn.close()


def explain_query_plan(
    conn: sqlite3.Connection, sql: str, params: Iterable[object] = ()
) -> list[str]:
    """Return formatted EXPLAIN QUERY PLAN lines for a parameterized query."""
    rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}", tuple(params)).fetchall()
    return [str(row["detail"]) for row in rows]
