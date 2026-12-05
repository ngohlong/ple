"""Parse a drawing-only count and compare it with the primary agent's evidence."""
import csv
from collections import Counter
import io

from audit_takeoff import rows


def parse_count(report):
    text = report.strip()
    if text.startswith("```") and text.endswith("```"):
        text = "\n".join(text.splitlines()[1:-1])
    reader = csv.DictReader(io.StringIO(text), strict=True)
    if reader.fieldnames != ["sheet", "item", "quantity"]:
        raise ValueError("Expected sheet,item,quantity")
    result = {}
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed count row")
        sheet, item, qty = (row[k].strip() for k in reader.fieldnames)
        if not sheet or not item or not qty.isascii() or not qty.isdecimal():
            raise ValueError("Missing item/sheet or invalid quantity")
        key = (sheet, item)
        if key in result:
            raise ValueError(f"Duplicate count row {key}")
        result[key] = int(qty)
    if not result:
        raise ValueError("No count rows")
    return result


def compare(coverage, evidence):
    observed = Counter()
    seen = set()
    for item, instance, sheet, _ in rows(evidence, ["item", "instance", "sheet", "location"]):
        if instance not in seen:
            observed[sheet, item] += 1
            seen.add(instance)
    differences = []
    for sheet, item in sorted(coverage.keys() | observed.keys()):
        key = (sheet, item)
        if key not in coverage:
            differences.append(f"{sheet}/{item}: no independent count; ledger {observed[key]}")
        elif coverage[key] != observed[key]:
            differences.append(f"{sheet}/{item}: independent count {coverage[key]}; ledger {observed[key]}")
    return differences


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser()
    p.add_argument("coverage", type=Path)
    p.add_argument("evidence", type=Path)
    args = p.parse_args()
    diffs = compare(parse_count(args.coverage.read_text()), args.evidence)
    print("\n".join(diffs) if diffs else "Independent counts reconcile")
    raise SystemExit(bool(diffs))
