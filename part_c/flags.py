"""Operational triage flags backed by index-aligned SQLite queries."""

from __future__ import annotations

from datetime import datetime, timedelta
import sqlite3

from part_c import DEFAULT_REF_DATE

DELAYED_SHIPMENTS_SQL = """
SELECT order_id, customer_phone, customer_name, courier, awb, pincode, items, total, created_at
FROM orders
WHERE status = 'shipped'
  AND created_at < ?
ORDER BY created_at ASC
"""

MULTI_OPEN_TICKETS_SQL = """
SELECT customer_phone,
       COUNT(*) AS open_ticket_count,
       GROUP_CONCAT(ticket_id, ', ') AS open_ticket_ids
FROM tickets
WHERE status = 'open'
GROUP BY customer_phone
HAVING COUNT(*) > 1
ORDER BY open_ticket_count DESC, customer_phone ASC
"""


def parse_ref_date(ref_date: str | datetime) -> datetime:
    """Parse an ISO-8601 date or timestamp string into a naive datetime."""
    if isinstance(ref_date, datetime):
        return ref_date
    return datetime.fromisoformat(ref_date.strip())


def compute_7day_cutoff_iso(ref_date: str | datetime = DEFAULT_REF_DATE) -> str:
    """Compute a 'T'-separated ISO-8601 cutoff matching stored created_at timestamps."""
    ref_dt = parse_ref_date(ref_date)
    return (ref_dt - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")


def get_delayed_shipments(
    conn: sqlite3.Connection,
    ref_date: str | datetime = DEFAULT_REF_DATE,
) -> list[dict[str, object]]:
    """Return orders with status='shipped' created strictly more than 7 days before ref_date."""
    cutoff_iso = compute_7day_cutoff_iso(ref_date)
    rows = conn.execute(DELAYED_SHIPMENTS_SQL, (cutoff_iso,)).fetchall()
    return [dict(row) for row in rows]


def get_multi_open_ticket_customers(conn: sqlite3.Connection) -> list[dict[str, object]]:
    """Return customers holding strictly more than 1 open ticket (excluding closed tickets)."""
    rows = conn.execute(MULTI_OPEN_TICKETS_SQL).fetchall()
    return [dict(row) for row in rows]
