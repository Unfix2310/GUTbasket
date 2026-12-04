"""Deterministic input normalization, classification, and parameterized SQLite lookups."""

from __future__ import annotations

from dataclasses import dataclass
import re
import sqlite3
from typing import Literal

from part_c import DEFAULT_REF_DATE
from part_c.flags import compute_7day_cutoff_iso

QueryType = Literal["order_id", "awb", "phone", "invalid"]

_ORDER_ID_RE = re.compile(r"^DB\d{4,}$")
_ALPHA_AWB_RE = re.compile(r"^[A-Z]{2}\d{6,}$")
_INDIAN_MOBILE_RE = re.compile(r"^(\+?91|0)?[6-9]\d{9}$")
_NUMERIC_AWB_RE = re.compile(r"^\d{8,16}$")
_COMPACT_RE = re.compile(r"[\s\-()]+")


@dataclass(frozen=True)
class QueryClassification:
    query_type: QueryType
    normalized: str
    raw: str
    error: str | None = None


@dataclass(frozen=True)
class LookupResult:
    classification: QueryClassification
    found: bool
    customer_phone: str | None
    customer_name: str | None
    orders: list[dict[str, object]]
    tickets: list[dict[str, object]]
    delayed_order_ids: set[str]
    open_ticket_count: int

    @property
    def has_orders(self) -> bool:
        return len(self.orders) > 0

    @property
    def has_multi_open_tickets(self) -> bool:
        return self.open_ticket_count > 1

    @property
    def latest_order(self) -> dict[str, object] | None:
        return self.orders[0] if self.orders else None


def classify_query(raw: str) -> QueryClassification:
    """Deterministically normalize and classify a raw support query string.

    Order of precedence prevents collisions:
    1. Empty input rejection
    2. Order ID (^DB\\d{4,}$)
    3. Alphanumeric Courier AWB (^[A-Z]{2}\\d{6,}$)
    4. Indian Mobile (^(\\+?91|0)?[6-9]\\d{9}$) -> canonical 10 digits
    5. Numeric AWB fallback (^\\d{8,16}$)
    6. Reject anything else safely with a format hint
    """
    trimmed = raw.strip()
    if not trimmed:
        return QueryClassification(
            query_type="invalid",
            normalized="",
            raw=raw,
            error=(
                "Empty query. Enter a 10-digit Indian phone number, "
                "Order ID (e.g., DB10231), or AWB (e.g., DL883201)."
            ),
        )

    compacted = _COMPACT_RE.sub("", trimmed).upper()

    if _ORDER_ID_RE.match(compacted):
        return QueryClassification(query_type="order_id", normalized=compacted, raw=raw)

    if _ALPHA_AWB_RE.match(compacted):
        return QueryClassification(query_type="awb", normalized=compacted, raw=raw)

    if _INDIAN_MOBILE_RE.match(compacted):
        digits = compacted.lstrip("+")
        return QueryClassification(query_type="phone", normalized=digits[-10:], raw=raw)

    if _NUMERIC_AWB_RE.match(compacted):
        return QueryClassification(query_type="awb", normalized=compacted, raw=raw)

    return QueryClassification(
        query_type="invalid",
        normalized="",
        raw=raw,
        error=(
            f"Unrecognized query '{trimmed}'. Enter a 10-digit Indian phone number "
            "(+91/0 optional), Order ID (DB10231), or AWB (DL883201 or 8-16 digits)."
        ),
    )


def _fetch_customer_history(
    conn: sqlite3.Connection,
    customer_phone: str,
    classification: QueryClassification,
    ref_date: str = DEFAULT_REF_DATE,
) -> LookupResult:
    order_rows = conn.execute(
        """
        SELECT order_id, customer_phone, customer_name, created_at,
               status, courier, awb, pincode, items, total
        FROM orders
        WHERE customer_phone = ?
        ORDER BY created_at DESC, order_id DESC
        """,
        (customer_phone,),
    ).fetchall()

    ticket_rows = conn.execute(
        """
        SELECT ticket_id, customer_phone, created_at, channel, message, status
        FROM tickets
        WHERE customer_phone = ?
        ORDER BY created_at DESC, ticket_id DESC
        """,
        (customer_phone,),
    ).fetchall()

    orders = [dict(row) for row in order_rows]
    tickets = [dict(row) for row in ticket_rows]
    found = bool(orders or tickets)
    customer_name = str(orders[0]["customer_name"]) if orders else None

    cutoff_iso = compute_7day_cutoff_iso(ref_date)
    delayed_order_ids = {
        str(o["order_id"])
        for o in orders
        if o["status"] == "shipped" and str(o["created_at"]) < cutoff_iso
    }
    open_ticket_count = sum(1 for t in tickets if t["status"] == "open")

    return LookupResult(
        classification=classification,
        found=found,
        customer_phone=customer_phone,
        customer_name=customer_name,
        orders=orders,
        tickets=tickets,
        delayed_order_ids=delayed_order_ids,
        open_ticket_count=open_ticket_count,
    )


def lookup_customer(
    conn: sqlite3.Connection,
    raw_query: str,
    ref_date: str = DEFAULT_REF_DATE,
) -> LookupResult:
    """Resolve phone, order_id, or AWB and return all customer orders (newest first) and tickets."""
    classification = classify_query(raw_query)
    if classification.query_type == "invalid":
        return LookupResult(
            classification=classification,
            found=False,
            customer_phone=None,
            customer_name=None,
            orders=[],
            tickets=[],
            delayed_order_ids=set(),
            open_ticket_count=0,
        )

    if classification.query_type == "phone":
        return _fetch_customer_history(conn, classification.normalized, classification, ref_date)

    if classification.query_type == "order_id":
        row = conn.execute(
            "SELECT customer_phone FROM orders WHERE order_id = ?",
            (classification.normalized,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT customer_phone FROM orders WHERE awb = ?",
            (classification.normalized,),
        ).fetchone()

    if row is None:
        return LookupResult(
            classification=classification,
            found=False,
            customer_phone=None,
            customer_name=None,
            orders=[],
            tickets=[],
            delayed_order_ids=set(),
            open_ticket_count=0,
        )

    return _fetch_customer_history(conn, str(row["customer_phone"]), classification, ref_date)
