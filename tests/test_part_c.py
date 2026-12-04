"""Offline acceptance and regression tests for Part C."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sqlite3

import pytest

from part_c import DEFAULT_REF_DATE
from part_c.cli import main as cli_main
from part_c.db import (
    DEFAULT_ORDERS_CSV,
    DEFAULT_TICKETS_CSV,
    build_database,
    explain_query_plan,
    get_connection,
    init_schema,
)
from part_c.flags import (
    DELAYED_SHIPMENTS_SQL,
    MULTI_OPEN_TICKETS_SQL,
    compute_7day_cutoff_iso,
    get_delayed_shipments,
    get_multi_open_ticket_customers,
)
from part_c.generate_data import generate_datasets
from part_c.replies import (
    LATEST_ORDER_SQL,
    build_suggested_reply,
    fetch_latest_order,
    record_sent_reply,
)
from part_c.search import classify_query, lookup_customer

REF_DATE = DEFAULT_REF_DATE  # "2026-11-26T12:00:00"


@pytest.fixture()
def seeded_conn(tmp_path: Path) -> sqlite3.Connection:
    """Create a deterministic, small indexed SQLite DB in tmp_path."""
    db_path = tmp_path / "test_support.db"
    conn = get_connection(db_path)
    init_schema(conn, create_indexes=False)

    orders = [
        # Asha R: 2 orders (packed newest, shipped older)
        ("DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", 540),
        ("DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", None, None, "560034", "Instant Coffee x3", 747),
        # Meera S: returned order
        ("DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", 540),
        # Boundary shipped orders around 7-day cutoff (2026-11-19T12:00:00)
        ("DB20001", "9876500201", "Boundary Safe", "2026-11-19T12:01:00", "shipped", "BlueDart", "BD200001", "400050", "Beans 250g x1", 399),
        ("DB20002", "9876500202", "Boundary Late", "2026-11-19T11:59:00", "shipped", "BlueDart", "BD200002", "400050", "Beans 250g x1", 399),
        ("DB20003", "9876500203", "SameDay TBug", "2026-11-19T10:00:00", "shipped", "Delhivery", "DL200003", "110001", "Cold Brew 6-pack x1", 540),
        # Non-shipped >7d controls (must never appear in delayed-shipped flag)
        ("DB20004", "9876500204", "Old Delivered", "2026-11-10T10:00:00", "delivered", "BlueDart", "BD200004", "600004", "Beans 250g x1", 399),
        ("DB20005", "9876500205", "Old Returned", "2026-11-10T10:00:00", "returned", "DTDC", "DT200005", "700019", "Instant Coffee x1", 249),
        ("DB20006", "9876500206", "Old Packed", "2026-11-10T10:00:00", "packed", None, None, "560001", "Instant Coffee x1", 249),
        # Multi-order mixed statuses where newest order_id < older order_id alphabetically
        ("DB20020", "9876500207", "Mixed User", "2026-11-05T10:00:00", "delivered", "BlueDart", "BD200020", "560034", "Beans 250g x1", 399),
        ("DB20021", "9876500207", "Mixed User", "2026-11-12T10:00:00", "returned", "Delhivery", "DL200021", "560034", "Instant Coffee x1", 249),
        ("DB20015", "9876500207", "Mixed User", "2026-11-25T15:00:00", "shipped", "Xpressbees", "XB200015", "560034", "Cold Brew 6-pack x1", 540),
        # Numeric AWB order
        ("DB20030", "9876500208", "Numeric AWB User", "2026-11-23T09:00:00", "delivered", "Delhivery", "1234567890123", "380015", "Cold Brew 6-pack x1", 540),
    ]
    tickets = [
        ("T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"),
        ("T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"),
        # 2 open tickets -> flagged
        ("T601", "9876500202", "2026-11-25T10:00:00", "whatsapp", "Still waiting", "open"),
        ("T602", "9876500202", "2026-11-26T09:00:00", "email", "Any update?", "open"),
        # 1 open + 3 closed -> NOT flagged
        ("T603", "9876500204", "2026-11-26T08:00:00", "whatsapp", "Invoice copy?", "open"),
        ("T604", "9876500204", "2026-11-12T08:00:00", "email", "Old 1", "closed"),
        ("T605", "9876500204", "2026-11-13T08:00:00", "email", "Old 2", "closed"),
        ("T606", "9876500204", "2026-11-14T08:00:00", "chat", "Old 3", "closed"),
        # Ticket-only phone (zero orders)
        ("T607", "9876500999", "2026-11-26T10:30:00", "whatsapp", "Order check from alt number", "open"),
    ]
    with conn:
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", orders)
        conn.executemany("INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)", tickets)

    from part_c.db import apply_indexes

    apply_indexes(conn)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# 1. Input Classification & Normalization
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw_input", "expected_type", "expected_norm"),
    [
        ("9876500011", "phone", "9876500011"),
        ("+91 98765 00011", "phone", "9876500011"),
        ("+91-98765-00011", "phone", "9876500011"),
        ("09876500011", "phone", "9876500011"),
        ("919876500011", "phone", "9876500011"),
        ("(+91) 98765 00011", "phone", "9876500011"),
        (" db10231 ", "order_id", "DB10231"),
        ("DB-10231", "order_id", "DB10231"),
        (" dl883201 ", "awb", "DL883201"),
        ("BD 772110", "awb", "BD772110"),
        ("1234567890123", "awb", "1234567890123"),
        ("5123456789", "awb", "5123456789"),
        ("", "invalid", ""),
        ("   ", "invalid", ""),
        ("abc", "invalid", ""),
        ("DB12", "invalid", ""),
        ("' OR 1=1 --", "invalid", ""),
        ("9876500011; DROP TABLE orders;", "invalid", ""),
    ],
)
def test_classify_query_precedence_and_sanitization(
    raw_input: str, expected_type: str, expected_norm: str
) -> None:
    res = classify_query(raw_input)
    assert res.query_type == expected_type
    assert res.normalized == expected_norm
    if expected_type == "invalid":
        assert res.error is not None


# ---------------------------------------------------------------------------
# 2. Search Resolution & Order History
# ---------------------------------------------------------------------------
def test_search_resolves_full_customer_history_newest_first(seeded_conn: sqlite3.Connection) -> None:
    for query in ("+91 98765-00011", "db10231", "DL 883201"):
        res = lookup_customer(seeded_conn, query, ref_date=REF_DATE)
        assert res.found is True
        assert res.customer_phone == "9876500011"
        assert [o["order_id"] for o in res.orders] == ["DB10233", "DB10231"]
        assert [t["ticket_id"] for t in res.tickets] == ["T501"]

    # Mixed-status customer: MAX(created_at) selects DB20015 over alphabetically higher DB20021
    mixed = lookup_customer(seeded_conn, "9876500207", ref_date=REF_DATE)
    assert [o["order_id"] for o in mixed.orders] == ["DB20015", "DB20021", "DB20020"]
    assert mixed.latest_order is not None
    assert mixed.latest_order["order_id"] == "DB20015"

    # Numeric 13-digit AWB lookup
    num_awb = lookup_customer(seeded_conn, "1234567890123", ref_date=REF_DATE)
    assert num_awb.found is True
    assert num_awb.orders[0]["order_id"] == "DB20030"


def test_search_unmatched_and_ticket_only_customer(seeded_conn: sqlite3.Connection) -> None:
    empty_res = lookup_customer(seeded_conn, "9876599999", ref_date=REF_DATE)
    assert empty_res.found is False
    assert empty_res.orders == []
    assert empty_res.tickets == []

    ticket_only = lookup_customer(seeded_conn, "9876500999", ref_date=REF_DATE)
    assert ticket_only.found is True
    assert ticket_only.has_orders is False
    assert ticket_only.orders == []
    assert [t["ticket_id"] for t in ticket_only.tickets] == ["T607"]


# ---------------------------------------------------------------------------
# 3. Schema Constraints & EXPLAIN QUERY PLAN
# ---------------------------------------------------------------------------
def test_partial_unique_awb_and_null_packed_constraints(seeded_conn: sqlite3.Connection) -> None:
    # Two packed orders with NULL courier/AWB succeed
    with seeded_conn:
        seeded_conn.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("DB90001", "9876500888", "Test A", "2026-11-26T10:00:00", "packed", None, None, "560034", "Beans 250g x1", 399),
        )
        seeded_conn.execute(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("DB90002", "9876500889", "Test B", "2026-11-26T10:05:00", "packed", None, None, "560034", "Beans 250g x1", 399),
        )

    # Empty string AWB on packed order violates CHECK constraint
    with pytest.raises(sqlite3.IntegrityError):
        with seeded_conn:
            seeded_conn.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("DB90003", "9876500890", "Test C", "2026-11-26T10:10:00", "packed", "", "", "560034", "Beans 250g x1", 399),
            )

    # Duplicate non-NULL AWB violates partial unique index
    with pytest.raises(sqlite3.IntegrityError):
        with seeded_conn:
            seeded_conn.execute(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("DB90004", "9876500891", "Test D", "2026-11-26T10:15:00", "shipped", "Delhivery", "DL883201", "560034", "Beans 250g x1", 399),
            )


def test_explain_query_plans_use_indexes_without_temp_btrees(seeded_conn: sqlite3.Connection) -> None:
    cutoff_iso = compute_7day_cutoff_iso(REF_DATE)

    phone_plan = " | ".join(
        explain_query_plan(
            seeded_conn,
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
            ("9876500011",),
        )
    )
    assert "USING INDEX idx_orders_phone_created" in phone_plan
    assert "SCAN orders" not in phone_plan
    assert "USE TEMP B-TREE" not in phone_plan

    tickets_phone_plan = " | ".join(
        explain_query_plan(
            seeded_conn,
            "SELECT ticket_id, customer_phone, created_at, channel, message, status "
            "FROM tickets WHERE customer_phone = ? ORDER BY created_at DESC, ticket_id DESC",
            ("9876500011",),
        )
    )
    assert "USING INDEX idx_tickets_phone_created" in tickets_phone_plan
    assert "SCAN tickets" not in tickets_phone_plan
    assert "USE TEMP B-TREE" not in tickets_phone_plan

    awb_plan = " | ".join(
        explain_query_plan(
            seeded_conn,
            "SELECT customer_phone FROM orders WHERE awb = ?",
            ("DL883201",),
        )
    )
    assert "USING INDEX idx_orders_awb_unique" in awb_plan
    assert "SCAN orders" not in awb_plan

    latest_plan = " | ".join(
        explain_query_plan(seeded_conn, LATEST_ORDER_SQL, ("9876500011",))
    )
    assert "USING INDEX idx_orders_phone_created" in latest_plan
    assert "USE TEMP B-TREE" not in latest_plan

    delayed_plan = " | ".join(
        explain_query_plan(seeded_conn, DELAYED_SHIPMENTS_SQL, (cutoff_iso,))
    )
    assert "SEARCH orders USING INDEX idx_orders_shipped_created" in delayed_plan
    assert "USE TEMP B-TREE" not in delayed_plan

    # Anti-pattern check: wrapping created_at in julianday() loses B-tree range SEARCH
    antipattern_plan = " | ".join(
        explain_query_plan(
            seeded_conn,
            "SELECT order_id FROM orders WHERE status = 'shipped' AND julianday(?) - julianday(created_at) > 7.0",
            (REF_DATE,),
        )
    )
    assert "SEARCH orders USING INDEX" not in antipattern_plan

    multi_open_plan = " | ".join(
        explain_query_plan(seeded_conn, MULTI_OPEN_TICKETS_SQL)
    )
    assert "USING COVERING INDEX idx_tickets_open_phone" in multi_open_plan
    assert "USE TEMP B-TREE FOR GROUP BY" not in multi_open_plan

    # No redundant manual indexes on order_id or standalone customer_phone
    index_names = {
        r[0]
        for r in seeded_conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        ).fetchall()
    }
    assert index_names >= {
        "idx_orders_phone_created",
        "idx_orders_awb_unique",
        "idx_orders_shipped_created",
        "idx_tickets_open_phone",
        "idx_tickets_phone_created",
    }
    assert len([n for n in index_names if not n.startswith("sqlite_autoindex_")]) == 5


# ---------------------------------------------------------------------------
# 4. Flag & Reference-Date Boundary Logic
# ---------------------------------------------------------------------------
def test_delayed_shipments_boundary_and_t_separator(seeded_conn: sqlite3.Connection) -> None:
    delayed = get_delayed_shipments(seeded_conn, ref_date=REF_DATE)
    delayed_ids = {r["order_id"] for r in delayed}

    # Included: 7d 1m old (DB20002) and same calendar day 7 days earlier (DB20003)
    assert "DB20002" in delayed_ids
    assert "DB20003" in delayed_ids

    # Excluded: 6d 23h 59m old (DB20001), DB10231 (6d 1h 48m), and delivered/returned/packed
    assert "DB20001" not in delayed_ids
    assert "DB10231" not in delayed_ids
    assert "DB20004" not in delayed_ids
    assert "DB20005" not in delayed_ids
    assert "DB20006" not in delayed_ids


def test_multi_open_tickets_excludes_closed_tickets(seeded_conn: sqlite3.Connection) -> None:
    flagged = get_multi_open_ticket_customers(seeded_conn)
    phones = {r["customer_phone"]: r for r in flagged}

    assert "9876500202" in phones
    assert phones["9876500202"]["open_ticket_count"] == 2
    assert phones["9876500202"]["open_ticket_ids"] == "T601, T602"

    # Control customer with 1 open + 3 closed tickets MUST NOT be flagged
    assert "9876500204" not in phones


# ---------------------------------------------------------------------------
# 5. Reply Templates, Grounding Guardrails & Audit Log
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("status", "created_at", "courier", "awb", "msg", "expected_key"),
    [
        ("packed", "2026-11-25T09:05:00", None, None, "where is my order?", "packed"),
        ("shipped", "2026-11-24T12:00:00", "Delhivery", "DL111111", "tracking?", "shipped"),
        ("shipped", "2026-11-15T12:00:00", "Delhivery", "DL222222", "still waiting", "shipped_delayed"),
        ("delivered", "2026-11-21T14:40:00", "BlueDart", "BD772110", "not received", "delivered"),
        ("returned", "2026-11-18T18:22:00", "Delhivery", "DL883355", "status?", "returned"),
        ("returned", "2026-11-18T18:22:00", "Delhivery", "DL883355", "I never got my coffee, refund please", "returned_refund_request"),
    ],
)
def test_reply_templates_are_strictly_grounded(
    status: str,
    created_at: str,
    courier: str | None,
    awb: str | None,
    msg: str,
    expected_key: str,
) -> None:
    order = {
        "order_id": "DB99999",
        "customer_phone": "9876500099",
        "customer_name": "Asha R",
        "created_at": created_at,
        "status": status,
        "courier": courier,
        "awb": awb,
    }
    key, text = build_suggested_reply("9876500099", order, ticket_message=msg, ref_date=REF_DATE)
    assert key == expected_key
    assert "None" not in text
    assert "http://" not in text.lower()
    assert "https://" not in text.lower()
    for banned in ("refund approved", "will be credited", "processed your refund", "arrive tomorrow", "2-3 business days"):
        assert banned not in text.lower()

    if expected_key == "packed":
        assert "DB99999" in text
        assert "awaiting courier pickup" in text
    if expected_key == "returned_refund_request":
        assert "cannot confirm or approve a refund" in text.lower()
        assert "refunds team" in text.lower()


def test_no_orders_template_and_sent_replies_audit_log(seeded_conn: sqlite3.Connection) -> None:
    key, text = build_suggested_reply("9876500999", None, ticket_message="where is my order?", ref_date=REF_DATE)
    assert key == "no_orders"
    assert "9876500999" in text
    assert "None" not in text

    latest_asha = fetch_latest_order(seeded_conn, "9876500011")
    assert latest_asha is not None
    assert latest_asha["order_id"] == "DB10233"

    _, suggested = build_suggested_reply("9876500011", latest_asha, "where is my order??", REF_DATE)
    id1 = record_sent_reply(
        seeded_conn,
        ticket_id="T501",
        order_id="DB10233",
        customer_phone="9876500011",
        suggested_text=suggested,
        final_text=suggested,
        sent_at="2026-11-26T12:05:00",
    )
    id2 = record_sent_reply(
        seeded_conn,
        ticket_id="T501",
        order_id="DB10233",
        customer_phone="9876500011",
        suggested_text=suggested,
        final_text=suggested + " Thank you for your patience!",
        sent_at="2026-11-26T12:06:00",
    )
    rows = seeded_conn.execute(
        "SELECT reply_id, was_edited FROM sent_replies ORDER BY reply_id ASC"
    ).fetchall()
    assert [(r["reply_id"], r["was_edited"]) for r in rows] == [(id1, 0), (id2, 1)]


# ---------------------------------------------------------------------------
# 6. Determinism, Tracked CSV Integrity, & CLI End-to-End
# ---------------------------------------------------------------------------
def test_generator_is_byte_deterministic(tmp_path: Path) -> None:
    o1, t1 = tmp_path / "o1.csv", tmp_path / "t1.csv"
    o2, t2 = tmp_path / "o2.csv", tmp_path / "t2.csv"
    generate_datasets(o1, t1, total_orders=200, total_tickets=40, seed=42, ref_date=REF_DATE)
    generate_datasets(o2, t2, total_orders=200, total_tickets=40, seed=42, ref_date=REF_DATE)

    assert hashlib.sha256(o1.read_bytes()).hexdigest() == hashlib.sha256(o2.read_bytes()).hexdigest()
    assert hashlib.sha256(t1.read_bytes()).hexdigest() == hashlib.sha256(t2.read_bytes()).hexdigest()


def test_tracked_csvs_preserve_seed_rows_and_cli_roundtrip(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert DEFAULT_ORDERS_CSV.exists()
    assert DEFAULT_TICKETS_CSV.exists()
    db_path = tmp_path / "e2e.db"
    n_orders, n_tickets = build_database(db_path, DEFAULT_ORDERS_CSV, DEFAULT_TICKETS_CSV)
    assert n_orders == 1000
    assert n_tickets == 120

    assert cli_main(["--db-path", str(db_path), "search", "+91 98765 00033"]) == 0
    out_search = capsys.readouterr().out
    assert "Meera S" in out_search
    assert "DB10234" in out_search
    assert "cannot confirm or approve a refund" in out_search

    assert cli_main(["--db-path", str(db_path), "search", "' OR 1=1 --"]) == 2
    assert "INVALID INPUT" in capsys.readouterr().out

    assert cli_main(["--db-path", str(db_path), "reply", "T502", "--accept"]) == 0
    assert "[SIMULATED SEND] reply_id=1 ticket_id=T502 was_edited=0" in capsys.readouterr().out

    assert cli_main(["--db-path", str(db_path), "reply", "T501", "--edit-text", "Custom edited reply"]) == 0
    assert "[SIMULATED SEND] reply_id=2 ticket_id=T501 was_edited=1" in capsys.readouterr().out
