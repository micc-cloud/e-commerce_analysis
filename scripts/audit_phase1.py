"""Phase 1 cancellation data audit — e-commerce cancelled order diagnosis.

Locked scope (revised detailed report, approved 2026-12-15; Jensen handoff):
- Audit only. No category ranking in this version.
- Unfiltered baseline: all sales_channel retained, no cross-channel comparison.
- Counting rule: exact match of `status` == 'Cancelled' on the cleaned CSV;
  do NOT use `courier_status` or `qty`. Group by `order_id`; an order counts
  as carrying the Cancelled label only if EVERY observed row is 'Cancelled'.
  Mixed status = one order with more than one distinct non-empty `status`.
- Wording: "all observed rows are marked `Cancelled`", never "confirmed fully
  cancelled". `Pending` is retained, never treated as confirmed non-cancelled.
  Observed status and verified final outcome are kept separate: 'Shipped -
  Delivered to Buyer' is read as "snapshot marks as delivered", 'Shipped' as
  "snapshot marks as shipped"; without event history neither is a verified
  final outcome. The 854 in-processing orders are only the subtotal of the
  three labels explicitly still in processing in the snapshot, not the count
  of all orders whose final outcome is unverified (that is every order).
  The status table keeps the three in-processing detail rows and adds one
  subtotal row (row_type=subtotal, excluded from the 120,378 total).
- No causal claims, no prediction, no profit inference, no external joins.

This script reproduces the Phase 7 baseline independently and asserts it:
rows 128,969; distinct orders 120,378; all-Cancelled-label orders 17,185;
mixed-status orders 0; cross-category orders 1,713.

Outputs (written next to this script's work dir):
- reports/phase1_order_status_table.csv  (order-level status classification)
- reports/phase1_cross_category.csv      (single vs cross-category coverage)
- stdout: full reconciliation numbers for the Markdown audit report.

Exit code non-zero on any assertion failure.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

WORK = Path(__file__).resolve().parents[1]
CLEANED = WORK / "data" / "cleaned" / "amazon_sale_report_cleaned.csv"
REPORTS = WORK / "reports"

# Phase 7 baseline (Yujin 2026-12-14, unfiltered, all sales_channel retained)
EXPECTED_ROWS = 128_969
EXPECTED_ORDERS = 120_378
EXPECTED_ALL_CANCELLED = 17_185
EXPECTED_MIXED = 0
EXPECTED_CROSS_CATEGORY = 1_713
EXPECTED_AMAZON_IN_LINES = 128_845
EXPECTED_NON_AMAZON_LINES = 124


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def main() -> None:
    df = pd.read_csv(CLEANED, dtype="object")
    print(f"file: {CLEANED.name}  bytes: {CLEANED.stat().st_size:,}")
    print(f"columns ({len(df.columns)}): {list(df.columns)}")

    # ---- Baseline reconciliation -------------------------------------------
    n_rows = len(df)
    print(f"rows: {n_rows:,}  (expected {EXPECTED_ROWS:,})")
    if n_rows != EXPECTED_ROWS:
        fail(f"row count {n_rows:,} != {EXPECTED_ROWS:,}")

    n_orders = df["order_id"].nunique(dropna=False)
    print(f"distinct order_id: {n_orders:,}  (expected {EXPECTED_ORDERS:,})")
    if n_orders != EXPECTED_ORDERS:
        fail(f"order count {n_orders:,} != {EXPECTED_ORDERS:,}")

    dates = pd.to_datetime(df["date"], errors="coerce")
    print(f"date range: {dates.min().date()} to {dates.max().date()}")
    if str(dates.min().date()) != "2022-03-31" or str(dates.max().date()) != "2022-06-29":
        fail("date range does not match 2022-03-31 to 2022-06-29")

    ch = df["sales_channel"].value_counts(dropna=False)
    print("sales_channel (lines):")
    for k, v in ch.items():
        print(f"  {k!r}: {v:,}")
    if int(ch.get("Amazon.in", 0)) != EXPECTED_AMAZON_IN_LINES:
        fail("Amazon.in line count mismatch")
    if int(ch.get("Non-Amazon", 0)) != EXPECTED_NON_AMAZON_LINES:
        fail("Non-Amazon line count mismatch")

    amount = pd.to_numeric(df["amount"], errors="coerce")
    print(f"amount: sum INR {amount.sum():,.2f}; populated {amount.notna().mean()*100:.2f}%")
    if abs(amount.sum() - 78_600_000) > 200_000:
        fail("amount sum far from published INR 78.6M")

    # ---- Line-level status profile -----------------------------------------
    print("\nline-level status values (exact strings, case-sensitive):")
    st = df["status"].value_counts(dropna=False)
    for k, v in st.items():
        print(f"  {k!r}: {v:,}")
    n_blank_status_lines = int(df["status"].isna().sum())
    print(f"blank status lines: {n_blank_status_lines:,}")

    # ---- Order-level classification ----------------------------------------
    # Distinct non-empty statuses per order.
    g = df.groupby("order_id")["status"].agg(
        n_rows="size",
        n_distinct_nonempty=lambda s: s.dropna().astype(str).str.strip().nunique(),
        statuses=lambda s: tuple(sorted(s.dropna().astype(str).str.strip().unique())),
    )
    g["all_cancelled"] = g["statuses"].apply(lambda t: t == ("Cancelled",))
    g["mixed"] = g["n_distinct_nonempty"] > 1
    g["no_status"] = g["n_distinct_nonempty"] == 0

    n_all_cancelled = int(g["all_cancelled"].sum())
    n_mixed = int(g["mixed"].sum())
    n_no_status = int(g["no_status"].sum())
    print(f"\norders with every observed row 'Cancelled': {n_all_cancelled:,}  "
          f"(expected {EXPECTED_ALL_CANCELLED:,})")
    if n_all_cancelled != EXPECTED_ALL_CANCELLED:
        fail("all-Cancelled order count mismatch")
    print(f"mixed-status orders (>1 distinct non-empty status): {n_mixed:,}  "
          f"(expected {EXPECTED_MIXED})")
    if n_mixed != EXPECTED_MIXED:
        fail("mixed-status order count mismatch")
    print(f"orders with no non-empty status at all: {n_no_status:,}")
    if n_no_status != 0:
        fail("unexpected orders with blank status")

    # Remaining orders: exactly one distinct non-empty status, not Cancelled.
    rest = g[(~g["all_cancelled"]) & (~g["mixed"]) & (~g["no_status"])].copy()
    rest["single_status"] = rest["statuses"].apply(lambda t: t[0])
    single_counts = rest["single_status"].value_counts()
    print("\norders by single non-Cancelled status (each order counted once):")
    for k, v in single_counts.items():
        print(f"  {k!r}: {v:,}")

    # ---- Order status table (reconciles to total orders) -------------------
    rows = [{"order_status": "All observed rows marked Cancelled",
             "orders": n_all_cancelled,
             "share_pct": round(n_all_cancelled / n_orders * 100, 2),
             "row_type": "detail"}]
    for status, count in single_counts.items():
        rows.append({"order_status": f"Single status: {status}",
                     "orders": int(count),
                     "share_pct": round(int(count) / n_orders * 100, 2),
                     "row_type": "detail"})
    if n_mixed:
        rows.append({"order_status": "Mixed status (>1 distinct non-empty status)",
                     "orders": n_mixed,
                     "share_pct": round(n_mixed / n_orders * 100, 2),
                     "row_type": "detail"})
    if n_no_status:
        rows.append({"order_status": "No non-empty status observed",
                     "orders": n_no_status,
                     "share_pct": round(n_no_status / n_orders * 100, 2),
                     "row_type": "detail"})
    detail_total = sum(r["orders"] for r in rows)
    print(f"\nstatus table total (detail rows only): {detail_total:,}  "
          f"(expected {EXPECTED_ORDERS:,})")
    if detail_total != EXPECTED_ORDERS:
        fail("status table does not reconcile to total orders")

    # In-processing subtotal (Yujin clarification): the three labels explicitly
    # still in processing in the snapshot. Marked row_type=subtotal and excluded
    # from the total; it is NOT a 14th status and NOT "unknown status".
    in_processing = ["Pending", "Pending - Waiting for Pick Up", "Shipping"]
    subtotal = sum(int(single_counts.get(s, 0)) for s in in_processing)
    print(f"in-processing subtotal (Pending + Pending-Waiting + Shipping): {subtotal:,}")
    if subtotal != 854:
        fail("in-processing subtotal is not 854")
    subtotal_row = {"order_status": f"快照標記為仍在處理：{subtotal:,} 張（小計，不另計入總數）",
                    "orders": subtotal,
                    "share_pct": round(subtotal / n_orders * 100, 2),
                    "row_type": "subtotal"}
    # Insert right after the last in-processing detail row (Shipping).
    insert_at = next(i for i, r in enumerate(rows)
                     if r["order_status"] == "Single status: Shipping") + 1
    rows.insert(insert_at, subtotal_row)

    table = pd.DataFrame(rows, columns=["order_status", "orders", "share_pct", "row_type"])
    REPORTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(REPORTS / "phase1_order_status_table.csv", index=False)
    print(table.to_string(index=False))

    # ---- Cross-category coverage -------------------------------------------
    cat = df.groupby("order_id")["category"].agg(
        n_distinct_nonempty=lambda s: s.dropna().astype(str).str.strip().nunique(),
    )
    n_cross = int((cat["n_distinct_nonempty"] > 1).sum())
    n_single = int((cat["n_distinct_nonempty"] == 1).sum())
    n_no_cat = int((cat["n_distinct_nonempty"] == 0).sum())
    print(f"\ncross-category orders (>1 distinct non-empty category): {n_cross:,}  "
          f"(expected {EXPECTED_CROSS_CATEGORY:,})")
    print(f"single-category orders: {n_single:,}  ({n_single/n_orders*100:.2f}%)")
    print(f"orders with no non-empty category: {n_no_cat:,}")
    if n_cross != EXPECTED_CROSS_CATEGORY:
        fail("cross-category order count mismatch")
    if n_single + n_cross + n_no_cat != n_orders:
        fail("category coverage does not reconcile to total orders")
    cov = pd.DataFrame([
        {"category_coverage": "Single category", "orders": n_single,
         "share_pct": round(n_single / n_orders * 100, 2)},
        {"category_coverage": "Cross-category (>1 distinct category)", "orders": n_cross,
         "share_pct": round(n_cross / n_orders * 100, 2)},
        {"category_coverage": "No non-empty category", "orders": n_no_cat,
         "share_pct": round(n_no_cat / n_orders * 100, 2)},
    ])
    cov.to_csv(REPORTS / "phase1_cross_category.csv", index=False)
    print(cov.to_string(index=False))

    print("\nALL PHASE 1 CHECKS PASS")


if __name__ == "__main__":
    main()
