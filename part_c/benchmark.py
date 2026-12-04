"""Empirical SQLite index & EXPLAIN QUERY PLAN benchmark across 1k, 100k, and 1M orders."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import random
import sqlite3
import statistics
import tempfile
import time

from part_c import DEFAULT_REF_DATE
from part_c.db import apply_indexes, explain_query_plan, init_schema
from part_c.flags import DELAYED_SHIPMENTS_SQL, MULTI_OPEN_TICKETS_SQL, compute_7day_cutoff_iso
from part_c.replies import LATEST_ORDER_SQL
from part_c.search import lookup_customer


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def _measure_ms(fn, trials: int) -> dict[str, float]:
    samples: list[float] = []
    for i in range(trials):
        t0 = time.perf_counter()
        fn(i)
        samples.append((time.perf_counter() - t0) * 1000.0)
    samples.sort()
    return {
        "median_ms": round(statistics.median(samples), 4),
        "p95_ms": round(_percentile(samples, 95.0), 4),
    }


def _populate_synthetic_db(
    db_path: Path,
    n_orders: int,
    n_tickets: int,
    seed: int = 42,
    uniform_shipped_dates: bool = False,
) -> tuple[list[str], list[str], list[str]]:
    """Populate an unindexed SQLite DB quickly for scaling benchmarks."""
    rng = random.Random(seed)
    ref_dt = datetime.strptime(DEFAULT_REF_DATE, "%Y-%m-%dT%H:%M:%S")
    n_customers = max(100, n_orders // 3)
    phones = [f"{rng.choice(('6', '7', '8', '9'))}{i:09d}" for i in range(n_customers)]
    couriers = (("Delhivery", "DL"), ("BlueDart", "BD"), ("Xpressbees", "XB"), ("DTDC", "DT"), ("Ecom Express", "EE"))
    pincodes = ("560034", "400050", "110001", "600004", "700019", "380015", "411001", "302001")

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode = OFF;")
    conn.execute("PRAGMA synchronous = OFF;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    init_schema(conn, create_indexes=False)

    sample_phones: list[str] = []
    sample_order_ids: list[str] = []
    sample_awbs: list[str] = []

    batch_size = 20_000
    order_batch: list[tuple[object, ...]] = []
    for i in range(1, n_orders + 1):
        order_id = f"DB{10000 + i}"
        phone = phones[rng.randrange(n_customers)]
        name = f"Customer {i % 500}"
        if uniform_shipped_dates:
            # Naive uniform distribution across 30 days (~10% delayed shipped match rate)
            days_ago = rng.randint(0, 30)
            created_dt = ref_dt - timedelta(days=days_ago, seconds=rng.randint(0, 86399))
            status = rng.choices(("delivered", "shipped", "packed", "returned"), weights=(0.70, 0.14, 0.08, 0.08), k=1)[0]
        elif rng.random() < 0.77:
            days_ago = rng.randint(8, 45)
            created_dt = ref_dt - timedelta(days=days_ago, seconds=rng.randint(0, 86399))
            status = rng.choices(("delivered", "returned", "shipped"), weights=(0.88, 0.105, 0.015), k=1)[0]
        else:
            status = rng.choices(("shipped", "packed", "delivered"), weights=(0.53, 0.35, 0.12), k=1)[0]
            max_hours = 48 if status == "packed" else 6 * 24 + 20
            created_dt = ref_dt - timedelta(hours=rng.randint(1, max_hours), minutes=rng.randint(0, 59))

        if status == "packed":
            courier = None
            awb = None
        else:
            c_name, c_prefix = couriers[i % len(couriers)]
            courier = c_name
            awb = f"{c_prefix}{1000000 + i}"

        if len(sample_order_ids) < 100 and (i % max(1, n_orders // 100) == 0):
            sample_phones.append(phone)
            sample_order_ids.append(order_id)
            if awb:
                sample_awbs.append(awb)

        order_batch.append(
            (
                order_id,
                phone,
                name,
                created_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                status,
                courier,
                awb,
                pincodes[i % len(pincodes)],
                "Cold Brew 6-pack x1",
                540,
            )
        )
        if len(order_batch) >= batch_size:
            conn.executemany(
                "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                order_batch,
            )
            order_batch.clear()
    if order_batch:
        conn.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            order_batch,
        )

    ticket_batch: list[tuple[object, ...]] = []
    for i in range(1, n_tickets + 1):
        ticket_id = f"T{1000 + i}"
        phone = phones[rng.randrange(n_customers)]
        t_status = "open" if rng.random() < 0.10 else "closed"
        created_dt = ref_dt - timedelta(hours=rng.randint(1, 300))
        ticket_batch.append(
            (
                ticket_id,
                phone,
                created_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                "whatsapp",
                "where is my order?",
                t_status,
            )
        )
        if len(ticket_batch) >= batch_size:
            conn.executemany(
                "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)",
                ticket_batch,
            )
            ticket_batch.clear()
    if ticket_batch:
        conn.executemany(
            "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)",
            ticket_batch,
        )

    conn.commit()
    conn.close()
    return sample_phones, sample_order_ids, sample_awbs


def _run_suite_on_db(
    db_path: Path,
    phones: list[str],
    order_ids: list[str],
    awbs: list[str],
    trials: int,
    cutoff_iso: str,
) -> dict[str, object]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    # Warm SQLite page cache cleanly before timed trials.
    conn.execute("SELECT COUNT(*) FROM orders").fetchone()
    conn.execute("SELECT COUNT(*) FROM tickets").fetchone()

    def q_phone_orders_only(i: int):
        p = phones[i % len(phones)]
        return conn.execute(
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
            (p,),
        ).fetchall()

    def q_lookup_phone(i: int):
        return lookup_customer(conn, phones[i % len(phones)], ref_date=DEFAULT_REF_DATE)

    def q_lookup_order_id(i: int):
        return lookup_customer(conn, order_ids[i % len(order_ids)], ref_date=DEFAULT_REF_DATE)

    def q_lookup_awb(i: int):
        return lookup_customer(conn, awbs[i % len(awbs)], ref_date=DEFAULT_REF_DATE)

    def q_flag_delayed(_i: int):
        return conn.execute(DELAYED_SHIPMENTS_SQL, (cutoff_iso,)).fetchall()

    def q_flag_multi_open(_i: int):
        return conn.execute(MULTI_OPEN_TICKETS_SQL).fetchall()

    delayed_rows = len(q_flag_delayed(0))
    multi_open_rows = len(q_flag_multi_open(0))

    metrics = {
        "phone_lookup_orders_only": _measure_ms(q_phone_orders_only, trials),
        "lookup_customer_phone": _measure_ms(q_lookup_phone, trials),
        "lookup_customer_order_id": _measure_ms(q_lookup_order_id, trials),
        "lookup_customer_awb": _measure_ms(q_lookup_awb, trials),
        "flag_delayed_shipped": _measure_ms(q_flag_delayed, trials),
        "flag_multi_open_tickets": _measure_ms(q_flag_multi_open, trials),
        "delayed_match_count": delayed_rows,
        "multi_open_match_count": multi_open_rows,
    }
    conn.close()
    return metrics


def collect_query_plans(db_path: Path, cutoff_iso: str) -> dict[str, list[str]]:
    """Collect EXPLAIN QUERY PLAN output for all core Part C queries."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        queries = {
            "1a_orders_by_phone_sorted": (
                "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC, order_id DESC",
                ("9876500011",),
            ),
            "1b_tickets_by_phone_sorted": (
                "SELECT ticket_id, customer_phone, created_at, channel, message, status "
                "FROM tickets WHERE customer_phone = ? ORDER BY created_at DESC, ticket_id DESC",
                ("9876500011",),
            ),
            "2_order_id_pk": (
                "SELECT * FROM orders WHERE order_id = ?",
                ("DB10231",),
            ),
            "3_awb_lookup": (
                "SELECT customer_phone FROM orders WHERE awb = ?",
                ("DL883201",),
            ),
            "4_latest_order_limit1": (
                LATEST_ORDER_SQL,
                ("9876500011",),
            ),
            "5a_delayed_shipped_sargable": (
                DELAYED_SHIPMENTS_SQL,
                (cutoff_iso,),
            ),
            "5b_delayed_shipped_julianday_antipattern": (
                "SELECT order_id FROM orders WHERE status = 'shipped' AND julianday(?) - julianday(created_at) > 7.0",
                (DEFAULT_REF_DATE,),
            ),
            "6_multi_open_tickets": (
                MULTI_OPEN_TICKETS_SQL,
                (),
            ),
        }
        return {name: explain_query_plan(conn, sql, params) for name, (sql, params) in queries.items()}
    finally:
        conn.close()


def run_benchmark(
    scales: tuple[int, ...] = (1_000, 100_000),
    trials: int = 40,
    include_selectivity_contrast: bool = True,
) -> dict[str, object]:
    """Run empirical No-Index vs. Indexed benchmarks in an isolated temporary directory."""
    cutoff_iso = compute_7day_cutoff_iso(DEFAULT_REF_DATE)
    results: dict[str, object] = {
        "sqlite_version": sqlite3.sqlite_version,
        "trials_per_query": trials,
        "scales": {},
        "query_plans": {},
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for n_orders in scales:
            n_tickets = max(100, n_orders // 10)
            base_db = tmp / f"orders_{n_orders}_noindex.db"
            idx_db = tmp / f"orders_{n_orders}_indexed.db"

            phones, order_ids, awbs = _populate_synthetic_db(base_db, n_orders, n_tickets, seed=42)
            idx_db.write_bytes(base_db.read_bytes())

            t_idx0 = time.perf_counter()
            conn = sqlite3.connect(str(idx_db))
            apply_indexes(conn)
            conn.close()
            index_build_ms = round((time.perf_counter() - t_idx0) * 1000.0, 2)

            no_idx_metrics = _run_suite_on_db(base_db, phones, order_ids, awbs, trials, cutoff_iso)
            idx_metrics = _run_suite_on_db(idx_db, phones, order_ids, awbs, trials, cutoff_iso)

            size_no_idx_mb = round(base_db.stat().st_size / (1024 * 1024), 3)
            size_idx_mb = round(idx_db.stat().st_size / (1024 * 1024), 3)

            results["scales"][str(n_orders)] = {
                "orders": n_orders,
                "tickets": n_tickets,
                "db_size_no_index_mb": size_no_idx_mb,
                "db_size_indexed_mb": size_idx_mb,
                "index_build_ms": index_build_ms,
                "no_index": no_idx_metrics,
                "indexed": idx_metrics,
            }

            if n_orders == scales[-1]:
                results["query_plans"] = {
                    "no_index": collect_query_plans(base_db, cutoff_iso),
                    "indexed": collect_query_plans(idx_db, cutoff_iso),
                }

        if include_selectivity_contrast:
            u_base = tmp / "orders_100k_uniform_noindex.db"
            u_idx = tmp / "orders_100k_uniform_indexed.db"
            phones, order_ids, awbs = _populate_synthetic_db(
                u_base, 100_000, 10_000, seed=42, uniform_shipped_dates=True
            )
            u_idx.write_bytes(u_base.read_bytes())
            conn = sqlite3.connect(str(u_idx))
            apply_indexes(conn)
            conn.close()
            u_no_idx = _run_suite_on_db(u_base, phones, order_ids, awbs, trials, cutoff_iso)
            u_yes_idx = _run_suite_on_db(u_idx, phones, order_ids, awbs, trials, cutoff_iso)
            results["selectivity_contrast_100k_uniform"] = {
                "delayed_match_count": u_yes_idx["delayed_match_count"],
                "no_index": u_no_idx["flag_delayed_shipped"],
                "indexed": u_yes_idx["flag_delayed_shipped"],
            }

    return results


def format_benchmark_report(report: dict[str, object]) -> str:
    lines = [
        f"SQLite {report['sqlite_version']} Benchmark ({report['trials_per_query']} trials/query)",
        "=" * 78,
    ]
    scales = report["scales"]
    for key, data in scales.items():
        no_idx = data["no_index"]
        idx = data["indexed"]
        lines.append(
            f"\nScale: {data['orders']:,} orders, {data['tickets']:,} tickets | "
            f"DB size: {data['db_size_no_index_mb']} MB -> {data['db_size_indexed_mb']} MB | "
            f"Index build: {data['index_build_ms']} ms"
        )
        for metric_key, label in (
            ("phone_lookup_orders_only", "Orders Only (Phone)"),
            ("lookup_customer_phone", "End-to-End (Phone)"),
            ("lookup_customer_order_id", "End-to-End (Order ID)"),
            ("lookup_customer_awb", "End-to-End (AWB)"),
            ("flag_delayed_shipped", "Flag: Shipped >7d"),
            ("flag_multi_open_tickets", "Flag: >1 Open Ticket"),
        ):
            m0 = no_idx[metric_key]["median_ms"]
            m1 = idx[metric_key]["median_ms"]
            p95_1 = idx[metric_key]["p95_ms"]
            speedup = (m0 / m1) if m1 > 0 else 0.0
            lines.append(
                f"  {label:<22} No-Idx: {m0:8.4f} ms | Idx: {m1:8.4f} ms (p95 {p95_1:.4f} ms) | {speedup:6.1f}x"
            )

    if "selectivity_contrast_100k_uniform" in report:
        sc = report["selectivity_contrast_100k_uniform"]
        m0 = sc["no_index"]["median_ms"]
        m1 = sc["indexed"]["median_ms"]
        lines.append(
            f"\n100k Uniform-Date Selectivity Contrast ({sc['delayed_match_count']:,} delayed rows): "
            f"No-Idx {m0:.4f} ms vs Idx {m1:.4f} ms"
        )

    lines.append("\nEXPLAIN QUERY PLAN (Indexed):")
    for qname, plan_lines in report["query_plans"]["indexed"].items():
        lines.append(f"  {qname}: {' | '.join(plan_lines)}")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Part C SQLite queries across scales.")
    parser.add_argument("--trials", type=int, default=40)
    parser.add_argument("--include-1m", action="store_true", help="Also benchmark 1,000,000 orders")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()

    scales = (1_000, 100_000, 1_000_000) if args.include_1m else (1_000, 100_000)
    report = run_benchmark(scales=scales, trials=args.trials)
    print(format_benchmark_report(report))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nSaved benchmark JSON -> {args.output}")


if __name__ == "__main__":
    main()
