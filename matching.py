"""Deterministic checks on a single batch of synthetic, single-line USD invoices."""
import csv
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).parent / "data"


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cents(value):
    price = Decimal(value)
    if not price.is_finite() or price <= 0 or price != price.quantize(Decimal("0.01")):
        raise ValueError("Expected a positive USD price with at most two decimals")
    return int(price * 100)


def match(invoices, orders):
    lookup = {o["po"]: o for o in orders}
    if len(lookup) != len(orders) or len({i["id"] for i in invoices}) != len(invoices):
        raise ValueError("PO keys and row IDs must be unique")
    seen, result = {}, []
    for i in invoices:
        qty, price = int(i["qty"]), cents(i["unit_price"])
        if qty <= 0:
            raise ValueError("Invoice quantity must be positive")
        key = (i["vendor"].strip().casefold(), i["invoice"].strip().casefold())
        po = lookup.get(i["po"])
        flags = []
        ordered = received = rate = None
        if po and po["vendor"].strip().casefold() == key[0]:
            ordered, received, rate = int(po["ordered"]), int(po["received"]), cents(po["unit_price"])
            if ordered <= 0 or received < 0:
                raise ValueError("Invalid purchase order quantities")
        if key in seen:
            flags.append(f"Duplicate invoice · first seen on row {seen[key]}")
        elif ordered is None:
            flags.append("Missing purchase order or vendor mismatch")
        else:
            if qty > ordered:
                flags.append(f"Ordered quantity exceeded by {qty - ordered} units")
            if min(qty, ordered) > received:
                flags.append(f"Receipt shortfall · {min(qty, ordered) - received} units unconfirmed")
            if price > rate:
                flags.append(f"Unit price variance · ${(price - rate)/100:,.2f} above order")
        seen.setdefault(key, i["id"])
        total = qty * price
        supported = 0 if ordered is None or flags and flags[0].startswith("Duplicate") else (
            min(qty, ordered, received) * min(price, rate)
        )
        result.append({**i, "qty": qty, "unit_price": price, "ordered": ordered,
                       "received": received, "rate": rate, "flags": flags,
                       "total": total, "exposure": total - supported})
    return result


def batch():
    return match(rows("invoices.csv"), rows("orders.csv"))
