"""Strictly data-grounded suggested reply templates and simulated-send audit logging."""

from __future__ import annotations

from datetime import datetime, timezone
import re
import sqlite3

from part_c import DEFAULT_REF_DATE
from part_c.flags import compute_7day_cutoff_iso, get_multi_open_ticket_customers

_REFUND_INTENT_RE = re.compile(
    r"\b(refund|money\s*back|cancel|return\s*amount|paise\s*wapas|paisa\s*wapas)\b",
    re.IGNORECASE,
)

LATEST_ORDER_SQL = """
SELECT order_id, customer_phone, customer_name, created_at,
       status, courier, awb, pincode, items, total
FROM orders
WHERE customer_phone = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 1
"""


def has_refund_intent(message: str) -> bool:
    """Return True if the ticket message asks for a refund or cancellation payout."""
    return bool(_REFUND_INTENT_RE.search(message or ""))


def fetch_latest_order(
    conn: sqlite3.Connection, customer_phone: str
) -> dict[str, object] | None:
    """Fetch a customer's newest order deterministically by created_at DESC, order_id DESC."""
    row = conn.execute(LATEST_ORDER_SQL, (customer_phone,)).fetchone()
    return dict(row) if row is not None else None


def build_suggested_reply(
    customer_phone: str,
    latest_order: dict[str, object] | None,
    ticket_message: str = "",
    ref_date: str | datetime = DEFAULT_REF_DATE,
) -> tuple[str, str]:
    """Generate (template_key, suggested_text) strictly from verified DB columns.

    Never invents courier URLs, delivery ETAs, or unauthorized refund approvals,
    and never renders Python None into customer-facing text.
    """
    if latest_order is None:
        return (
            "no_orders",
            (
                f"Hi there, thanks for reaching out! We could not find an order linked to "
                f"phone number {customer_phone}. Could you please share your Order ID "
                f"(starting with DB) or the phone number used at checkout so our team can "
                f"look this up?"
            ),
        )

    customer_name = str(latest_order["customer_name"])
    order_id = str(latest_order["order_id"])
    status = str(latest_order["status"])
    courier = latest_order.get("courier")
    awb = latest_order.get("awb")
    created_at = str(latest_order["created_at"])

    if status == "packed":
        return (
            "packed",
            (
                f"Hi {customer_name}, thanks for reaching out! Your order {order_id} is "
                f"currently packed at our warehouse and awaiting courier pickup. We do not "
                f"have a courier assignment or AWB tracking number yet, and we will share "
                f"those details once it is dispatched."
            ),
        )

    courier_str = str(courier) if courier else "our courier partner"
    awb_str = str(awb) if awb else "pending"

    if status == "shipped":
        cutoff_iso = compute_7day_cutoff_iso(ref_date)
        if created_at < cutoff_iso:
            return (
                "shipped_delayed",
                (
                    f"Hi {customer_name}, we see your order {order_id} was shipped via "
                    f"{courier_str} (AWB {awb_str}) over 7 days ago and is still not marked "
                    f"delivered. We are escalating this to our logistics team to check with "
                    f"{courier_str} and will update you once they confirm the status."
                ),
            )
        return (
            "shipped",
            (
                f"Hi {customer_name}, your order {order_id} has been shipped via "
                f"{courier_str} with AWB {awb_str}. Because we do not have a live delivery "
                f"date in our system right now, please let us know if you need us to "
                f"escalate a transit check with the courier."
            ),
        )

    if status == "delivered":
        return (
            "delivered",
            (
                f"Hi {customer_name}, our records show order {order_id} (shipped via "
                f"{courier_str}, AWB {awb_str}) is marked as delivered. If you have not "
                f"received the parcel or have an issue with any item, please reply here so "
                f"our team can investigate."
            ),
        )

    if status == "returned":
        if has_refund_intent(ticket_message):
            return (
                "returned_refund_request",
                (
                    f"Hi {customer_name}, thank you for contacting us regarding order "
                    f"{order_id} ({courier_str}, AWB {awb_str}), which shows as returned in "
                    f"our records. I cannot confirm or approve a refund directly from here, "
                    f"so I have handed your request over to our refunds team to review the "
                    f"order and follow up with you."
                ),
            )
        return (
            "returned",
            (
                f"Hi {customer_name}, our records show order {order_id} ({courier_str}, "
                f"AWB {awb_str}) is marked as returned. I am sharing your ticket with our "
                f"support and operations team to review the next steps and get back to you."
            ),
        )

    raise ValueError(f"Unsupported order status: {status!r}")


def get_open_tickets_with_context(
    conn: sqlite3.Connection,
    ref_date: str | datetime = DEFAULT_REF_DATE,
) -> list[dict[str, object]]:
    """Fetch open tickets enriched with latest order, operational flags, and suggested reply."""
    cutoff_iso = compute_7day_cutoff_iso(ref_date)

    multi_open_rows = get_multi_open_ticket_customers(conn)
    multi_open_map = {str(r["customer_phone"]): int(r["open_ticket_count"]) for r in multi_open_rows}

    open_tickets = conn.execute(
        """
        SELECT ticket_id, customer_phone, created_at, channel, message, status
        FROM tickets
        WHERE status = 'open'
        ORDER BY created_at DESC, ticket_id DESC
        """
    ).fetchall()

    enriched: list[dict[str, object]] = []
    for ticket in open_tickets:
        phone = str(ticket["customer_phone"])
        latest = fetch_latest_order(conn, phone)
        template_key, suggested_text = build_suggested_reply(
            customer_phone=phone,
            latest_order=latest,
            ticket_message=str(ticket["message"]),
            ref_date=ref_date,
        )
        is_delayed_latest = bool(
            latest is not None
            and latest["status"] == "shipped"
            and str(latest["created_at"]) < cutoff_iso
        )
        open_count = multi_open_map.get(phone, 1)
        enriched.append(
            {
                "ticket": dict(ticket),
                "latest_order": latest,
                "template_key": template_key,
                "suggested_text": suggested_text,
                "open_ticket_count": open_count,
                "is_multi_open": open_count > 1,
                "is_delayed_latest": is_delayed_latest,
            }
        )
    return enriched


def record_sent_reply(
    conn: sqlite3.Connection,
    ticket_id: str,
    order_id: str | None,
    customer_phone: str,
    suggested_text: str,
    final_text: str,
    sent_at: str | None = None,
) -> int:
    """Persist a simulated support reply in sent_replies and return reply_id."""
    cleaned_final = final_text.strip()
    if not cleaned_final:
        raise ValueError("final_text cannot be empty")
    timestamp = sent_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    was_edited = int(cleaned_final != suggested_text.strip())
    with conn:
        cursor = conn.execute(
            """
            INSERT INTO sent_replies (
                ticket_id, order_id, customer_phone,
                suggested_text, final_text, was_edited, sent_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                order_id,
                customer_phone,
                suggested_text,
                cleaned_final,
                was_edited,
                timestamp,
            ),
        )
    return int(cursor.lastrowid)
