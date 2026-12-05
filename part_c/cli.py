"""Subcommand-driven CLI for the Daily Brew internal support tool (Part C)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

from part_c import DEFAULT_REF_DATE
from part_c.benchmark import format_benchmark_report, run_benchmark
from part_c.db import (
    DEFAULT_DB_PATH,
    DEFAULT_ORDERS_CSV,
    DEFAULT_TICKETS_CSV,
    build_database,
    get_connection,
)
from part_c.flags import get_delayed_shipments, get_multi_open_ticket_customers
from part_c.generate_data import generate_datasets
from part_c.replies import (
    build_suggested_reply,
    fetch_latest_order,
    get_open_tickets_with_context,
    record_sent_reply,
)
from part_c.search import lookup_customer


def ensure_database(
    db_path: Path = DEFAULT_DB_PATH,
    orders_csv: Path = DEFAULT_ORDERS_CSV,
    tickets_csv: Path = DEFAULT_TICKETS_CSV,
) -> None:
    """Auto-build SQLite DB from tracked CSVs if missing (since *.db is gitignored)."""
    if db_path.exists():
        return
    if not orders_csv.exists() or not tickets_csv.exists():
        generate_datasets(orders_csv=orders_csv, tickets_csv=tickets_csv)
    build_database(db_path=db_path, orders_csv=orders_csv, tickets_csv=tickets_csv)


def _format_order_line(order: dict[str, object], delayed_ids: set[str]) -> str:
    oid = str(order["order_id"])
    flag = " [FLAG: SHIPPED >7 DAYS]" if oid in delayed_ids else ""
    courier = order["courier"] or "-"
    awb = order["awb"] or "-"
    return (
        f"  {oid} | {order['created_at']} | {str(order['status']).upper():<9} | "
        f"{courier} ({awb}) | PIN {order['pincode']} | ₹{order['total']} | {order['items']}{flag}"
    )


def cmd_generate(args: argparse.Namespace) -> int:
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
    db_orders, db_tickets = build_database(
        db_path=args.db_path,
        orders_csv=args.orders_csv,
        tickets_csv=args.tickets_csv,
    )
    print(f"Built indexed SQLite DB ({db_orders} orders, {db_tickets} tickets) -> {args.db_path}")
    return 0


def cmd_init_db(args: argparse.Namespace) -> int:
    db_orders, db_tickets = build_database(
        db_path=args.db_path,
        orders_csv=args.orders_csv,
        tickets_csv=args.tickets_csv,
    )
    print(f"Loaded {db_orders} orders and {db_tickets} tickets into {args.db_path}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    ensure_database(args.db_path, args.orders_csv, args.tickets_csv)
    conn = get_connection(args.db_path)
    try:
        res = lookup_customer(conn, args.query, ref_date=args.ref_date)
        if res.classification.query_type == "invalid":
            print(f"[INVALID INPUT] {res.classification.error}")
            return 2

        if not res.found:
            print(
                f"No orders or tickets found for {res.classification.query_type} "
                f"{res.classification.normalized}."
            )
            return 1

        header_name = res.customer_name or "Unknown (no orders on record)"
        print(
            f"Customer: {header_name} | Phone: {res.customer_phone} | "
            f"Matched via {res.classification.query_type}={res.classification.normalized}"
        )

        # Highlight active customer-level flags
        if res.has_multi_open_tickets:
            print(f"[FLAG] Customer has {res.open_ticket_count} open tickets (>1 open ticket)")
        if res.delayed_order_ids:
            delayed_list = ", ".join(sorted(res.delayed_order_ids))
            print(f"[FLAG] Shipped >7 days ago & not delivered: {delayed_list}")

        print(f"\nOrders ({len(res.orders)}, newest first):")
        if not res.orders:
            print("  Orders: None on record")
        else:
            for order in res.orders:
                print(_format_order_line(order, res.delayed_order_ids))

        print(f"\nTickets ({len(res.tickets)}, newest first):")
        if not res.tickets:
            print("  Tickets: None")
        else:
            for ticket in res.tickets:
                print(
                    f"  {ticket['ticket_id']} | {ticket['created_at']} | "
                    f"{ticket['channel']:<8} | {str(ticket['status']).upper():<6} | "
                    f"{ticket['message']}"
                )

        # Show grounded suggested reply for latest open ticket (or generic status draft)
        open_tickets = [t for t in res.tickets if t["status"] == "open"]
        ref_message = str(open_tickets[0]["message"]) if open_tickets else ""
        template_key, suggested = build_suggested_reply(
            customer_phone=str(res.customer_phone),
            latest_order=res.latest_order,
            ticket_message=ref_message,
            ref_date=args.ref_date,
        )
        print(f"\nSuggested Reply ({template_key}):")
        print(f"  {suggested}")
        return 0
    finally:
        conn.close()


def cmd_tickets(args: argparse.Namespace) -> int:
    ensure_database(args.db_path, args.orders_csv, args.tickets_csv)
    conn = get_connection(args.db_path)
    try:
        items = get_open_tickets_with_context(conn, ref_date=args.ref_date)
        if args.only_flagged:
            items = [i for i in items if i["is_multi_open"] or i["is_delayed_latest"]]

        total_count = len(items)
        shown = items[: args.limit] if args.limit and args.limit > 0 else items
        print(f"Open Tickets ({len(shown)} shown of {total_count} matching; ref_date={args.ref_date}):")
        for item in shown:
            t = item["ticket"]
            latest = item["latest_order"]
            flags: list[str] = []
            if item["is_multi_open"]:
                flags.append(f"{item['open_ticket_count']} OPEN TICKETS")
            if item["is_delayed_latest"]:
                flags.append("SHIPPED >7D")
            flag_str = f" | FLAGS: {', '.join(flags)}" if flags else ""
            if latest:
                order_summary = (
                    f"{latest['order_id']} ({latest['status']}, {latest['created_at']}, "
                    f"{latest['courier'] or '-'} / {latest['awb'] or '-'})"
                )
            else:
                order_summary = "Orders: None on record"

            print("-" * 78)
            print(
                f"{t['ticket_id']} | {t['customer_phone']} | {t['channel']} | "
                f"{t['created_at']}{flag_str}"
            )
            print(f"  Message:      {t['message']}")
            print(f"  Latest Order: {order_summary}")
            print(f"  Draft ({item['template_key']}): {item['suggested_text']}")
        return 0
    finally:
        conn.close()


def cmd_flags(args: argparse.Namespace) -> int:
    ensure_database(args.db_path, args.orders_csv, args.tickets_csv)
    conn = get_connection(args.db_path)
    try:
        delayed = get_delayed_shipments(conn, ref_date=args.ref_date)
        multi_open = get_multi_open_ticket_customers(conn)

        print(f"=== FLAG 1: Shipped >7 Days Ago & Not Delivered ({len(delayed)} orders; ref_date={args.ref_date}) ===")
        if not delayed:
            print("  None")
        else:
            for row in delayed:
                print(
                    f"  {row['order_id']} | {row['created_at']} | {row['customer_phone']} "
                    f"({row['customer_name']}) | {row['courier']} {row['awb']}"
                )

        print(f"\n=== FLAG 2: Customers With >1 Open Ticket ({len(multi_open)} customers) ===")
        if not multi_open:
            print("  None")
        else:
            for row in multi_open:
                print(
                    f"  {row['customer_phone']} | {row['open_ticket_count']} open | "
                    f"Tickets: {row['open_ticket_ids']}"
                )
        return 0
    finally:
        conn.close()


def _edit_via_editor_or_inline(initial_text: str) -> str | None:
    editor = os.environ.get("EDITOR")
    if sys.stdin.isatty() and editor:
        with tempfile.NamedTemporaryFile("w+", suffix=".txt", encoding="utf-8", delete=False) as tf:
            tf.write(initial_text)
            tmp_path = Path(tf.name)
        try:
            subprocess.run([*shlex.split(editor), str(tmp_path)], check=True)
            return tmp_path.read_text(encoding="utf-8").strip()
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"Editor failed ({exc}); cancelled without logging.")
            return None
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    print("Enter edited reply on a single line (or leave blank to keep suggested):")
    raw_line = sys.stdin.readline()
    if raw_line == "":
        print("\nNo input available during edit (EOF); nothing logged.")
        return None
    edited = raw_line.strip()
    return edited if edited else initial_text


def cmd_reply(args: argparse.Namespace) -> int:
    ensure_database(args.db_path, args.orders_csv, args.tickets_csv)
    conn = get_connection(args.db_path)
    try:
        ticket_id = args.ticket_id.strip().upper()
        ticket = conn.execute(
            "SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        if ticket is None:
            print(f"Ticket {ticket_id} not found.")
            return 1

        phone = str(ticket["customer_phone"])
        latest = fetch_latest_order(conn, phone)
        template_key, suggested = build_suggested_reply(
            customer_phone=phone,
            latest_order=latest,
            ticket_message=str(ticket["message"]),
            ref_date=args.ref_date,
        )

        print(f"Ticket {ticket['ticket_id']} ({ticket['status']}, {ticket['channel']}) | Phone: {phone}")
        print(f"Message: {ticket['message']}")
        if latest:
            print(
                f"Latest Order: {latest['order_id']} | {latest['status']} | "
                f"{latest['courier'] or '-'} | {latest['awb'] or '-'} | {latest['created_at']}"
            )
        else:
            print("Latest Order: None on record")
        print(f"\nSuggested Reply ({template_key}):\n{suggested}\n")

        if args.accept:
            final_text = suggested
        elif args.edit_text is not None:
            final_text = args.edit_text.strip()
        else:
            try:
                choice = input("[A]ccept as-is / [E]dit / [C]ancel: ").strip().lower()
            except EOFError:
                print(
                    "\nNo input available (non-interactive); nothing logged. "
                    "Use --accept or --edit-text to log a simulated send non-interactively."
                )
                return 2
            if choice in ("", "c", "cancel"):  # Enter alone must never log a customer reply
                print("Cancelled; nothing logged.")
                return 0
            if choice in ("e", "edit"):
                edited_text = _edit_via_editor_or_inline(suggested)
                if edited_text is None:
                    return 2
                final_text = edited_text
            elif choice in ("a", "accept"):
                final_text = suggested
            else:
                print(f"Unrecognized choice '{choice}'. Cancelled.")
                return 2

        if not final_text:
            print("Empty reply cannot be sent. Cancelled.")
            return 2

        order_id = str(latest["order_id"]) if latest else None
        reply_id = record_sent_reply(
            conn=conn,
            ticket_id=ticket_id,
            order_id=order_id,
            customer_phone=phone,
            suggested_text=suggested,
            final_text=final_text,
        )
        was_edited = int(final_text.strip() != suggested.strip())
        print(f"[SIMULATED SEND] reply_id={reply_id} ticket_id={ticket_id} was_edited={was_edited}")
        print(f"Sent text: {final_text}")
        return 0
    finally:
        conn.close()


def cmd_benchmark(args: argparse.Namespace) -> int:
    scales = (1_000, 100_000, 1_000_000) if args.include_1m else (1_000, 100_000)
    report = run_benchmark(scales=scales, trials=args.trials)
    print(format_benchmark_report(report))
    if args.output:
        import json

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nSaved benchmark JSON -> {args.output}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m part_c",
        description="Daily Brew Part C internal support tool (SQLite + CLI).",
    )
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--orders-csv", type=Path, default=DEFAULT_ORDERS_CSV)
    parser.add_argument("--tickets-csv", type=Path, default=DEFAULT_TICKETS_CSV)

    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate deterministic CSVs and rebuild SQLite DB")
    p_gen.add_argument("--orders", type=int, default=1000)
    p_gen.add_argument("--tickets", type=int, default=120)
    p_gen.add_argument("--seed", type=int, default=42)
    p_gen.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    p_gen.set_defaults(func=cmd_generate)

    p_init = sub.add_parser("init-db", help="Rebuild indexed SQLite DB from CSV files")
    p_init.set_defaults(func=cmd_init_db)

    p_search = sub.add_parser("search", help="Search by phone, Order ID, or AWB")
    p_search.add_argument("query", type=str)
    p_search.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    p_search.set_defaults(func=cmd_search)

    p_tickets = sub.add_parser("tickets", help="List open tickets with latest order & suggested reply")
    p_tickets.add_argument("--limit", type=int, default=15)
    p_tickets.add_argument("--only-flagged", action="store_true")
    p_tickets.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    p_tickets.set_defaults(func=cmd_tickets)

    p_flags = sub.add_parser("flags", help="Show delayed shipments (>7d) and >1 open ticket flags")
    p_flags.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    p_flags.set_defaults(func=cmd_flags)

    p_reply = sub.add_parser(
        "reply",
        help="Review, optionally edit, and log a simulated ticket reply (no live message sent)",
    )
    p_reply.add_argument("ticket_id", type=str)
    p_reply.add_argument("--ref-date", type=str, default=DEFAULT_REF_DATE)
    reply_mode = p_reply.add_mutually_exclusive_group()
    reply_mode.add_argument("--accept", action="store_true", help="Accept suggested reply as-is")
    reply_mode.add_argument("--edit-text", type=str, default=None, help="Supply edited reply directly")
    p_reply.set_defaults(func=cmd_reply)

    p_bench = sub.add_parser("benchmark", help="Run 1k / 100k (/ 1M) SQLite index benchmarks")
    p_bench.add_argument("--trials", type=int, default=40)
    p_bench.add_argument("--include-1m", action="store_true")
    p_bench.add_argument("--output", type=Path, default=None)
    p_bench.set_defaults(func=cmd_benchmark)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
