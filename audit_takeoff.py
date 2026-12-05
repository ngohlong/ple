"""Reconcile normalized exports of drawing observations, a catalog, and a delivered BOM."""
import argparse
import csv
import json
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path


def rows(path, fields):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(fields).issubset(reader.fieldnames or []):
            raise ValueError(f"{path} requires columns: {', '.join(fields)}")
        for line, row in enumerate(reader, 2):
            values = [(row.get(key) or "").strip() for key in fields]
            if not all(values):
                raise ValueError(f"{path}:{line}: missing value")
            yield values


def number(value):
    amount = Decimal(value)
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"Expected a finite nonnegative number, got {value}")
    return amount


def reconcile(evidence, catalog, bom):
    issues = []
    counts = Counter()
    instances = {}
    prices = {}
    billed = Counter()
    for item, instance, sheet, location in rows(evidence, ["item", "instance", "sheet", "location"]):
        if instance in instances:
            issues.append(f"Repeated physical device {instance}: {instances[instance]} and {sheet}/{location}")
            continue
        instances[instance] = f"{sheet}/{location}"
        counts[item] += 1
    for item, price in rows(catalog, ["item", "unit_price"]):
        if item in prices:
            raise ValueError(f"Ambiguous catalog price for {item}")
        prices[item] = number(price)
    for item, qty, price, extended in rows(bom, ["item", "quantity", "unit_price", "extended"]):
        qty, price, extended = map(number, [qty, price, extended])
        if qty != qty.to_integral_value():
            issues.append(f"{item}: fractional device count {qty}")
        billed[item] += qty
        if item not in prices or price != prices[item]:
            issues.append(f"{item}: BOM price {price} differs from catalog {prices.get(item)}")
        if abs(qty * price - extended) > Decimal("0.005"):
            issues.append(f"{item}: line extension {extended} differs from {qty} × {price}")
    for item in sorted(counts.keys() | billed.keys()):
        if counts[item] != billed[item]:
            issues.append(f"{item}: drawing count {counts[item]}, BOM quantity {billed[item]}")
    if not counts and not billed:
        issues.append("No observed or billed devices to reconcile")
    return {"unique_devices": len(instances), "items_observed": len(counts), "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["evidence", "catalog", "bom"]:
        parser.add_argument(name)
    args = parser.parse_args()
    try:
        result = reconcile(args.evidence, args.catalog, args.bom)
    except (OSError, ValueError, InvalidOperation, csv.Error) as exc:
        parser.exit(2, f"Input error: {exc}\n")
    print(json.dumps(result, indent=2))
    return int(bool(result["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
