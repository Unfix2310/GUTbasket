"""Deterministic synthetic data generator for Daily Brew Part C."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta
from pathlib import Path
import random
from typing import NamedTuple

from part_c import DEFAULT_REF_DATE
from part_c.db import DEFAULT_DB_PATH, DEFAULT_ORDERS_CSV, DEFAULT_TICKETS_CSV, build_database


class Sku(NamedTuple):
    name: str
    unit_price: int


SKU_CATALOG: tuple[Sku, ...] = (
    Sku("Cold Brew 6-pack", 540),
    Sku("Hazelnut Cold Brew 6-pack", 540),
    Sku("Beans 250g", 399),
    Sku("Instant Coffee", 249),
    Sku("Cold Brew 200ml", 99),
)

COURIERS: tuple[tuple[str, str, float], ...] = (
    ("Delhivery", "DL", 0.35),
    ("BlueDart", "BD", 0.25),
    ("Xpressbees", "XB", 0.20),
    ("DTDC", "DT", 0.10),
    ("Ecom Express", "EE", 0.10),
)

FIRST_NAMES: tuple[str, ...] = (
    "Aarav",
    "Aditi",
    "Akash",
    "Ananya",
    "Arjun",
    "Bhavna",
    "Deepak",
    "Divya",
    "Gaurav",
    "Harsh",
    "Isha",
    "Kabir",
    "Kavya",
    "Kiran",
    "Lakshmi",
    "Manish",
    "Meera",
    "Neha",
    "Nikhil",
    "Pooja",
    "Pranav",
    "Priya",
    "Rahul",
    "Riya",
    "Rohan",
    "Sanya",
    "Siddharth",
    "Sneha",
    "Tanvi",
    "Varun",
    "Vikram",
    "Yash",
)

LAST_INITIALS_OR_SURNAMES: tuple[str, ...] = (
    "Sharma",
    "Nair",
    "Deshmukh",
    "Iyer",
    "Patel",
    "Krishnan",
    "Verma",
    "Kulkarni",
    "Reddy",
    "Menon",
    "Gupta",
    "Joshi",
    "Banerjee",
    "Chatterjee",
    "Kapoor",
    "Bhat",
    "Rao",
    "Mishra",
    "Mehta",
    "Agarwal",
)

# Curated real India Post PIN codes across postal zones 1-8 (never 0 or 9).
PINCODES: tuple[str, ...] = (
    "110001",  # Delhi
    "110017",  # South Delhi
    "122001",  # Gurugram
    "201301",  # Noida
    "226001",  # Lucknow
    "302001",  # Jaipur
    "380015",  # Ahmedabad
    "395007",  # Surat
    "400050",  # Mumbai Bandra
    "400001",  # Mumbai Fort
    "411001",  # Pune
    "462001",  # Bhopal
    "500034",  # Hyderabad
    "560034",  # Bengaluru Koramangala
    "560001",  # Bengaluru MG Road
    "600004",  # Chennai
    "682001",  # Kochi
    "700019",  # Kolkata
    "751001",  # Bhubaneswar
    "800001",  # Patna
)

OPEN_TICKET_MESSAGES: tuple[str, ...] = (
    "where is my order??",
    "Still waiting for tracking update on my coffee order",
    "Hi team, please share current delivery status",
    "Order hasn't arrived yet, can you check with courier?",
    "Any update on dispatch? Need this before the weekend",
    "My parcel shows no movement for days, please help",
    "I never got my coffee, refund please",
    "Order was returned, please check and help with refund",
)

CLOSED_TICKET_MESSAGES: tuple[str, ...] = (
    "Thanks, received the parcel in good condition!",
    "Wanted to update my delivery pin code before dispatch",
    "Courier delivered it today afternoon, closing this",
    "Got the tracking ID, thanks for the quick help",
)

CHANNELS: tuple[str, ...] = ("whatsapp", "email", "phone", "chat")

ORDER_HEADER = [
    "order_id",
    "customer_phone",
    "customer_name",
    "created_at",
    "status",
    "courier",
    "awb",
    "pincode",
    "items",
    "total",
]

TICKET_HEADER = [
    "ticket_id",
    "customer_phone",
    "created_at",
    "channel",
    "message",
    "status",
]


def _fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def _build_items_and_total(rng: random.Random) -> tuple[str, int]:
    num_skus = rng.choices((1, 2, 3), weights=(0.65, 0.25, 0.10), k=1)[0]
    chosen_indices = rng.sample(range(len(SKU_CATALOG)), k=num_skus)
    parts: list[str] = []
    total = 0
    for idx in sorted(chosen_indices):
        sku = SKU_CATALOG[idx]
        qty = rng.choices((1, 2, 3), weights=(0.60, 0.30, 0.10), k=1)[0]
        parts.append(f"{sku.name} x{qty}")
        total += sku.unit_price * qty
    return ", ".join(parts), total


def _next_unique_awb(rng: random.Random, prefix: str, used_awbs: set[str]) -> str:
    while True:
        digits = rng.randint(100000, 99999999)
        awb = f"{prefix}{digits}"
        if awb not in used_awbs:
            used_awbs.add(awb)
            return awb


def _pick_courier(rng: random.Random) -> tuple[str, str]:
    names = [(name, prefix) for name, prefix, _ in COURIERS]
    weights = [w for _, _, w in COURIERS]
    return rng.choices(names, weights=weights, k=1)[0]


def _seed_fixtures(ref_dt: datetime) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Build prompt sample rows + deliberate edge-case fixtures."""
    orders: list[dict[str, object]] = [
        # Exact 4 sample rows from the assignment specification
        {
            "order_id": "DB10231",
            "customer_phone": "9876500011",
            "customer_name": "Asha R",
            "created_at": "2026-11-20T10:12:00",
            "status": "shipped",
            "courier": "Delhivery",
            "awb": "DL883201",
            "pincode": "560034",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        {
            "order_id": "DB10232",
            "customer_phone": "9876500022",
            "customer_name": "Rohit K",
            "created_at": "2026-11-21T14:40:00",
            "status": "delivered",
            "courier": "BlueDart",
            "awb": "BD772110",
            "pincode": "400050",
            "items": "Beans 250g x2",
            "total": 798,
        },
        {
            "order_id": "DB10233",
            "customer_phone": "9876500011",
            "customer_name": "Asha R",
            "created_at": "2026-11-25T09:05:00",
            "status": "packed",
            "courier": "",
            "awb": "",
            "pincode": "560034",
            "items": "Instant Coffee x3",
            "total": 747,
        },
        {
            "order_id": "DB10234",
            "customer_phone": "9876500033",
            "customer_name": "Meera S",
            "created_at": "2026-11-18T18:22:00",
            "status": "returned",
            "courier": "Delhivery",
            "awb": "DL883355",
            "pincode": "110017",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        # Deliberate edge-case orders (DB10001 - DB10019)
        # 1. Shipped >7d fixtures: 14d, 10d, 8d, 7d 1h, and exact same calendar day (7d 2h)
        {
            "order_id": "DB10001",
            "customer_phone": "9876500101",
            "customer_name": "Vikram Patel",
            "created_at": _fmt_dt(ref_dt - timedelta(days=14)),
            "status": "shipped",
            "courier": "Delhivery",
            "awb": "DL100001",
            "pincode": "380015",
            "items": "Cold Brew 6-pack x1, Beans 250g x1",
            "total": 939,
        },
        {
            "order_id": "DB10002",
            "customer_phone": "9876500102",
            "customer_name": "Ananya Iyer",
            "created_at": _fmt_dt(ref_dt - timedelta(days=10, hours=2, minutes=30)),
            "status": "shipped",
            "courier": "DTDC",
            "awb": "DT100002",
            "pincode": "600004",
            "items": "Beans 250g x2",
            "total": 798,
        },
        {
            "order_id": "DB10003",
            "customer_phone": "9876500103",
            "customer_name": "Rohan Deshmukh",
            "created_at": _fmt_dt(ref_dt - timedelta(days=8)),
            "status": "shipped",
            "courier": "Xpressbees",
            "awb": "XB100003",
            "pincode": "411001",
            "items": "Hazelnut Cold Brew 6-pack x1",
            "total": 540,
        },
        {
            "order_id": "DB10004",
            "customer_phone": "9876500114",
            "customer_name": "Kabir Verma",
            "created_at": _fmt_dt(ref_dt - timedelta(days=7, hours=1)),
            "status": "shipped",
            "courier": "BlueDart",
            "awb": "BD100004",
            "pincode": "110001",
            "items": "Instant Coffee x2",
            "total": 498,
        },
        {
            # Same calendar day 7 days prior (10:00:00 vs ref 12:00:00): catches SQLite 'T' vs space bug
            "order_id": "DB10005",
            "customer_phone": "9876500115",
            "customer_name": "Sneha Kulkarni",
            "created_at": _fmt_dt(ref_dt - timedelta(days=7, hours=2)),
            "status": "shipped",
            "courier": "Ecom Express",
            "awb": "EE100005",
            "pincode": "400001",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        {
            # Boundary control: 6d 23h before ref_dt -> MUST NOT trigger >7d flag
            "order_id": "DB10006",
            "customer_phone": "9876500116",
            "customer_name": "Priya Nair",
            "created_at": _fmt_dt(ref_dt - timedelta(days=6, hours=23)),
            "status": "shipped",
            "courier": "BlueDart",
            "awb": "BD100006",
            "pincode": "682001",
            "items": "Beans 250g x1",
            "total": 399,
        },
        # Non-shipped >7d controls: delivered, returned, packed -> MUST NOT trigger >7d flag
        {
            "order_id": "DB10007",
            "customer_phone": "9876500117",
            "customer_name": "Arjun Menon",
            "created_at": _fmt_dt(ref_dt - timedelta(days=12)),
            "status": "delivered",
            "courier": "BlueDart",
            "awb": "BD100007",
            "pincode": "682001",
            "items": "Cold Brew 6-pack x2",
            "total": 1080,
        },
        {
            "order_id": "DB10008",
            "customer_phone": "9876500118",
            "customer_name": "Neha Gupta",
            "created_at": _fmt_dt(ref_dt - timedelta(days=11)),
            "status": "returned",
            "courier": "Delhivery",
            "awb": "DL100008",
            "pincode": "700019",
            "items": "Instant Coffee x1",
            "total": 249,
        },
        {
            "order_id": "DB10009",
            "customer_phone": "9876500119",
            "customer_name": "Siddharth Rao",
            "created_at": _fmt_dt(ref_dt - timedelta(days=9)),
            "status": "packed",
            "courier": "",
            "awb": "",
            "pincode": "500034",
            "items": "Beans 250g x1",
            "total": 399,
        },
        # Packed order linked to multi-open-ticket customer
        {
            "order_id": "DB10010",
            "customer_phone": "9876500103",
            "customer_name": "Rohan Deshmukh",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=18)),
            "status": "packed",
            "courier": "",
            "awb": "",
            "pincode": "411001",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        # Multi-order customer with mixed statuses where newest order_id < older order_id alphabetically
        {
            "order_id": "DB10018",
            "customer_phone": "9876500104",
            "customer_name": "Meera Krishnan",
            "created_at": _fmt_dt(ref_dt - timedelta(days=20)),
            "status": "delivered",
            "courier": "BlueDart",
            "awb": "BD100018",
            "pincode": "600004",
            "items": "Beans 250g x1",
            "total": 399,
        },
        {
            "order_id": "DB10019",
            "customer_phone": "9876500104",
            "customer_name": "Meera Krishnan",
            "created_at": _fmt_dt(ref_dt - timedelta(days=10)),
            "status": "returned",
            "courier": "Delhivery",
            "awb": "DL100019",
            "pincode": "600004",
            "items": "Instant Coffee x2",
            "total": 498,
        },
        {
            "order_id": "DB10016",
            "customer_phone": "9876500104",
            "customer_name": "Meera Krishnan",
            "created_at": _fmt_dt(ref_dt - timedelta(days=2)),
            "status": "shipped",
            "courier": "Xpressbees",
            "awb": "XB100016",
            "pincode": "600004",
            "items": "Hazelnut Cold Brew 6-pack x1",
            "total": 540,
        },
        # Delivered order for multi-open-ticket customer
        {
            "order_id": "DB10014",
            "customer_phone": "9876500105",
            "customer_name": "Aarav Sharma",
            "created_at": _fmt_dt(ref_dt - timedelta(days=5)),
            "status": "delivered",
            "courier": "BlueDart",
            "awb": "BD100014",
            "pincode": "110001",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        # Returned order linked to secondary refund ticket
        {
            "order_id": "DB10015",
            "customer_phone": "9876500112",
            "customer_name": "Kavya Joshi",
            "created_at": _fmt_dt(ref_dt - timedelta(days=13)),
            "status": "returned",
            "courier": "Ecom Express",
            "awb": "EE100015",
            "pincode": "302001",
            "items": "Cold Brew 6-pack x1",
            "total": 540,
        },
        # Order for control customer (1 open + 2 closed tickets)
        {
            "order_id": "DB10017",
            "customer_phone": "9876500107",
            "customer_name": "Divya Chatterjee",
            "created_at": _fmt_dt(ref_dt - timedelta(days=3)),
            "status": "shipped",
            "courier": "Delhivery",
            "awb": "DL100017",
            "pincode": "700019",
            "items": "Instant Coffee x2",
            "total": 498,
        },
    ]

    tickets: list[dict[str, object]] = [
        # Exact 2 sample tickets from assignment specification
        {
            "ticket_id": "T501",
            "customer_phone": "9876500011",
            "created_at": "2026-11-26T11:00:00",
            "channel": "whatsapp",
            "message": "where is my order??",
            "status": "open",
        },
        {
            "ticket_id": "T502",
            "customer_phone": "9876500033",
            "created_at": "2026-11-26T12:30:00",
            "channel": "email",
            "message": "I never got my coffee, refund please",
            "status": "open",
        },
        # Customer 9876500101: 3 open tickets (delayed >7d order DB10001)
        {
            "ticket_id": "T503",
            "customer_phone": "9876500101",
            "created_at": _fmt_dt(ref_dt - timedelta(days=3)),
            "channel": "whatsapp",
            "message": "Order DB10001 has not reached Ahmedabad yet",
            "status": "open",
        },
        {
            "ticket_id": "T504",
            "customer_phone": "9876500101",
            "created_at": _fmt_dt(ref_dt - timedelta(days=1)),
            "channel": "email",
            "message": "Still waiting on DB10001, any update?",
            "status": "open",
        },
        {
            "ticket_id": "T505",
            "customer_phone": "9876500101",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=4)),
            "channel": "phone",
            "message": "Please escalate Delhivery delivery immediately",
            "status": "open",
        },
        # Customer 9876500102: 2 open tickets (delayed >7d order DB10002)
        {
            "ticket_id": "T506",
            "customer_phone": "9876500102",
            "created_at": _fmt_dt(ref_dt - timedelta(days=2)),
            "channel": "whatsapp",
            "message": "Where is my DTDC shipment?",
            "status": "open",
        },
        {
            "ticket_id": "T507",
            "customer_phone": "9876500102",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=6)),
            "channel": "chat",
            "message": "Following up again on my coffee beans order",
            "status": "open",
        },
        # Customer 9876500103: 4 open tickets (newest order DB10010 is packed)
        {
            "ticket_id": "T508",
            "customer_phone": "9876500103",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=14)),
            "channel": "whatsapp",
            "message": "Has my new cold brew pack shipped?",
            "status": "open",
        },
        {
            "ticket_id": "T509",
            "customer_phone": "9876500103",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=10)),
            "channel": "email",
            "message": "Checking AWB for my recent order",
            "status": "open",
        },
        {
            "ticket_id": "T510",
            "customer_phone": "9876500103",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=5)),
            "channel": "whatsapp",
            "message": "Also DB10003 from last week is still pending",
            "status": "open",
        },
        {
            "ticket_id": "T511",
            "customer_phone": "9876500103",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=2)),
            "channel": "chat",
            "message": "Need an update today please",
            "status": "open",
        },
        # Customer 9876500104: 2 open tickets + mixed orders (DB10018/DB10019/DB10016)
        {
            "ticket_id": "T512",
            "customer_phone": "9876500104",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=20)),
            "channel": "whatsapp",
            "message": "When will my hazelnut cold brew arrive?",
            "status": "open",
        },
        {
            "ticket_id": "T513",
            "customer_phone": "9876500104",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=3)),
            "channel": "email",
            "message": "Can you share tracking details for latest order?",
            "status": "open",
        },
        # Customer 9876500105: 2 open tickets + delivered order DB10014
        {
            "ticket_id": "T514",
            "customer_phone": "9876500105",
            "created_at": _fmt_dt(ref_dt - timedelta(days=1)),
            "channel": "whatsapp",
            "message": "App says delivered but security guard has no parcel",
            "status": "open",
        },
        {
            "ticket_id": "T515",
            "customer_phone": "9876500105",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=7)),
            "channel": "phone",
            "message": "Please check proof of delivery for DB10014",
            "status": "open",
        },
        # Customer 9876500106: 2 open tickets + ZERO orders
        {
            "ticket_id": "T516",
            "customer_phone": "9876500106",
            "created_at": _fmt_dt(ref_dt - timedelta(days=1, hours=2)),
            "channel": "whatsapp",
            "message": "I placed an order from another number, where is it?",
            "status": "open",
        },
        {
            "ticket_id": "T517",
            "customer_phone": "9876500106",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=5)),
            "channel": "email",
            "message": "Following up on my delivery inquiry",
            "status": "open",
        },
        # Control customer 9876500107: 1 open + 2 closed tickets (MUST NOT trigger multi-open flag)
        {
            "ticket_id": "T518",
            "customer_phone": "9876500107",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=8)),
            "channel": "whatsapp",
            "message": "Where is my instant coffee pack right now?",
            "status": "open",
        },
        {
            "ticket_id": "T519",
            "customer_phone": "9876500107",
            "created_at": _fmt_dt(ref_dt - timedelta(days=15)),
            "channel": "email",
            "message": "Earlier inquiry about brew ratio",
            "status": "closed",
        },
        {
            "ticket_id": "T520",
            "customer_phone": "9876500107",
            "created_at": _fmt_dt(ref_dt - timedelta(days=12)),
            "channel": "chat",
            "message": "Invoice copy request",
            "status": "closed",
        },
        # Control customer 9876500108: 0 open + 3 closed tickets (MUST NOT trigger)
        {
            "ticket_id": "T521",
            "customer_phone": "9876500108",
            "created_at": _fmt_dt(ref_dt - timedelta(days=20)),
            "channel": "whatsapp",
            "message": "Previous order resolved",
            "status": "closed",
        },
        {
            "ticket_id": "T522",
            "customer_phone": "9876500108",
            "created_at": _fmt_dt(ref_dt - timedelta(days=18)),
            "channel": "email",
            "message": "Address correction done",
            "status": "closed",
        },
        {
            "ticket_id": "T523",
            "customer_phone": "9876500108",
            "created_at": _fmt_dt(ref_dt - timedelta(days=14)),
            "channel": "phone",
            "message": "Delivered on time, thanks",
            "status": "closed",
        },
        # Additional zero-order open tickets
        {
            "ticket_id": "T524",
            "customer_phone": "9876500109",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=9)),
            "channel": "whatsapp",
            "message": "Do you ship cold brew to Jaipur?",
            "status": "open",
        },
        {
            "ticket_id": "T525",
            "customer_phone": "9876500110",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=11)),
            "channel": "chat",
            "message": "Payment debited but no order confirmation yet",
            "status": "open",
        },
        {
            "ticket_id": "T526",
            "customer_phone": "9876500111",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=13)),
            "channel": "email",
            "message": "Messaged from my work phone, checking order status",
            "status": "open",
        },
        # Secondary returned + refund ask fixture
        {
            "ticket_id": "T527",
            "customer_phone": "9876500112",
            "created_at": _fmt_dt(ref_dt - timedelta(hours=15)),
            "channel": "email",
            "message": "My order was returned last week, please process my refund ASAP",
            "status": "open",
        },
    ]

    return orders, tickets


def generate_datasets(
    orders_csv: str | Path = DEFAULT_ORDERS_CSV,
    tickets_csv: str | Path = DEFAULT_TICKETS_CSV,
    total_orders: int = 1000,
    total_tickets: int = 120,
    seed: int = 42,
    ref_date: str = DEFAULT_REF_DATE,
) -> tuple[int, int]:
    """Generate deterministic orders.csv and tickets.csv preserving sample & fixture rows."""
    rng = random.Random(seed)
    ref_dt = datetime.strptime(ref_date, "%Y-%m-%dT%H:%M:%S")

    orders, tickets = _seed_fixtures(ref_dt)
    used_order_ids = {str(o["order_id"]) for o in orders}
    used_awbs = {str(o["awb"]) for o in orders if o["awb"]}
    reserved_phones = {str(o["customer_phone"]) for o in orders} | {
        str(t["customer_phone"]) for t in tickets
    }

    remaining_orders = max(0, total_orders - len(orders))

    # Build a customer pool sized for ~2.8 orders/customer with tiered repeat frequency.
    target_customers = max(1, round(remaining_orders / 2.8))
    customers: list[tuple[str, str, str]] = []
    used_phones = set(reserved_phones)
    while len(customers) < target_customers:
        prefix = rng.choice(("6", "7", "8", "9"))
        suffix = f"{rng.randint(0, 999_999_999):09d}"
        phone = f"{prefix}{suffix}"
        if phone in used_phones:
            continue
        used_phones.add(phone)
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS_OR_SURNAMES)}"
        pin = rng.choice(PINCODES)
        customers.append((phone, name, pin))

    # Assign tiered order counts (55% 1-order, 35% 2-4, 10% 5-10), then adjust to exact total.
    customer_order_counts: list[int] = []
    for _ in customers:
        tier = rng.random()
        if tier < 0.55:
            cnt = 1
        elif tier < 0.90:
            cnt = rng.randint(2, 4)
        else:
            cnt = rng.randint(5, 10)
        customer_order_counts.append(cnt)

    current_sum = sum(customer_order_counts)
    idx = 0
    while current_sum > remaining_orders:
        if customer_order_counts[idx] > 1:
            customer_order_counts[idx] -= 1
            current_sum -= 1
        elif current_sum > remaining_orders and len(customer_order_counts) > 1:
            # Trim excess 1-order customers from the end if target_customers exceeded remaining_orders.
            removed = customer_order_counts.pop()
            customers.pop()
            current_sum -= removed
            continue
        idx = (idx + 1) % max(1, len(customer_order_counts))

    while current_sum < remaining_orders:
        customer_order_counts[idx] += 1
        current_sum += 1
        idx = (idx + 1) % len(customer_order_counts)

    next_order_num = 10235
    bulk_customer_phones: list[str] = []
    for (phone, name, primary_pin), count in zip(customers, customer_order_counts):
        bulk_customer_phones.append(phone)
        for _ in range(count):
            while f"DB{next_order_num}" in used_order_ids:
                next_order_num += 1
            order_id = f"DB{next_order_num}"
            used_order_ids.add(order_id)
            next_order_num += 1

            # Correlate status with age:
            # ~77% of orders >7 days old (mostly terminal delivered/returned, ~1.5% stuck shipped)
            # ~23% of orders <=7 days old (packed in 0-2d, active shipped in 0-6d, some fast delivered)
            is_older = rng.random() < 0.77
            if is_older:
                days_ago = rng.randint(8, 45)
                secs_offset = rng.randint(0, 86399)
                created_dt = ref_dt - timedelta(days=days_ago, seconds=secs_offset)
                status = rng.choices(
                    ("delivered", "returned", "shipped"),
                    weights=(0.88, 0.105, 0.015),
                    k=1,
                )[0]
            else:
                status = rng.choices(
                    ("shipped", "packed", "delivered"),
                    weights=(0.53, 0.35, 0.12),
                    k=1,
                )[0]
                if status == "packed":
                    hours_ago = rng.randint(1, 48)
                    created_dt = ref_dt - timedelta(hours=hours_ago, minutes=rng.randint(0, 59))
                elif status == "shipped":
                    hours_ago = rng.randint(12, 6 * 24 + 20)
                    created_dt = ref_dt - timedelta(hours=hours_ago, minutes=rng.randint(0, 59))
                else:
                    hours_ago = rng.randint(72, 6 * 24 + 22)
                    created_dt = ref_dt - timedelta(hours=hours_ago, minutes=rng.randint(0, 59))

            if status == "packed":
                courier = ""
                awb = ""
            else:
                courier, prefix = _pick_courier(rng)
                awb = _next_unique_awb(rng, prefix, used_awbs)

            pincode = primary_pin if rng.random() < 0.90 else rng.choice(PINCODES)
            items, total = _build_items_and_total(rng)
            orders.append(
                {
                    "order_id": order_id,
                    "customer_phone": phone,
                    "customer_name": name,
                    "created_at": _fmt_dt(created_dt),
                    "status": status,
                    "courier": courier,
                    "awb": awb,
                    "pincode": pincode,
                    "items": items,
                    "total": total,
                }
            )

    # Generate remaining tickets deterministically up to total_tickets.
    next_ticket_num = 528
    remaining_tickets = max(0, total_tickets - len(tickets))
    for _ in range(remaining_tickets):
        ticket_id = f"T{next_ticket_num}"
        next_ticket_num += 1
        phone = rng.choice(bulk_customer_phones)
        t_status = "open" if rng.random() < 0.35 else "closed"
        hours_ago = rng.randint(1, 14 * 24)
        created_dt = ref_dt - timedelta(hours=hours_ago, minutes=rng.randint(0, 59))
        channel = rng.choice(CHANNELS)
        message = rng.choice(
            OPEN_TICKET_MESSAGES if t_status == "open" else CLOSED_TICKET_MESSAGES
        )
        tickets.append(
            {
                "ticket_id": ticket_id,
                "customer_phone": phone,
                "created_at": _fmt_dt(created_dt),
                "channel": channel,
                "message": message,
                "status": t_status,
            }
        )

    orders_path = Path(orders_csv)
    tickets_path = Path(tickets_csv)
    orders_path.parent.mkdir(parents=True, exist_ok=True)
    tickets_path.parent.mkdir(parents=True, exist_ok=True)

    with open(orders_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=ORDER_HEADER)
        writer.writeheader()
        writer.writerows(orders)

    with open(tickets_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=TICKET_HEADER)
        writer.writeheader()
        writer.writerows(tickets)

    return len(orders), len(tickets)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate realistic Daily Brew orders & tickets CSVs.")
    parser.add_argument("--orders-csv", type=Path, default=DEFAULT_ORDERS_CSV)
    parser.add_argument("--tickets-csv", type=Path, default=DEFAULT_TICKETS_CSV)
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--orders", type=int, default=1000)
    parser.add_argument("--tickets", type=int, default=120)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    parser.add_argument("--no-db", action="store_true", help="Only write CSVs without rebuilding SQLite DB")
    args = parser.parse_args()

    n_orders, n_tickets = generate_datasets(
        orders_csv=args.orders_csv,
        tickets_csv=args.tickets_csv,
        total_orders=args.orders,
        total_tickets=args.tickets,
        seed=args.seed,
        ref_date=args.ref_date,
    )
    print(f"Generated {n_orders} orders -> {args.orders_csv}")
    print(f"Generated {n_tickets} tickets -> {args.tickets_csv}")
    if not args.no_db:
        db_orders, db_tickets = build_database(
            db_path=args.db_path,
            orders_csv=args.orders_csv,
            tickets_csv=args.tickets_csv,
        )
        print(f"Built SQLite DB ({db_orders} orders, {db_tickets} tickets) -> {args.db_path}")


if __name__ == "__main__":
    main()
