"""Small output helpers for scripts running inside the task container."""
from pathlib import Path
from tempfile import TemporaryDirectory
from math import fsum, isfinite
import re

READY = Path(__file__).parent / "ready"


def publish(name, suffix, build):
    if Path(name).name != name or not name.lower().endswith(suffix):
        raise ValueError("expected a root member with suffix " + suffix)
    READY.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=READY, prefix=".draft-") as tmp:
        path = Path(tmp) / name
        build(path)
        path.replace(READY / name)


def workbook(name, sheets):
    """sheets maps sheet name to rows, including headers."""
    from openpyxl import Workbook, load_workbook

    def build(path):
        book = Workbook()
        book.remove(book.active)
        for title, rows in sheets.items():
            sheet = book.create_sheet(title)
            for row in rows:
                values = list(row)
                if any(isinstance(x, float) and not isfinite(x) for x in values):
                    raise ValueError("nonfinite number")
                sheet.append(values)
        book.save(path)
        check = load_workbook(path)
        if check.sheetnames != list(sheets) or any(
            not any(c.value is not None for row in sheet for c in row)
            for sheet in check
        ):
            raise ValueError("empty or renamed sheet")
        check.close()
    publish(name, ".xlsx", build)


def drawing(name, texts, rectangles):
    """Use model-space insertion points and closed axis-aligned outlines."""
    import ezdxf

    def build(path):
        doc = ezdxf.new("R2010")
        space = doc.modelspace()
        for layer, x, y, height, value in texts:
            if layer not in doc.layers:
                doc.layers.add(layer)
            if height <= 0 or not all(map(isfinite, (x, y, height))):
                raise ValueError("invalid text geometry")
            space.add_text(str(value), dxfattribs={"height": height, "layer": layer,
                                                   "insert": (x, y)})
        for layer, x, y, width, height in rectangles:
            if layer not in doc.layers:
                doc.layers.add(layer)
            if min(width, height) <= 0 or not all(map(isfinite, (x, y, width, height))):
                raise ValueError("invalid outline")
            space.add_lwpolyline([(x, y), (x+width, y), (x+width, y+height), (x, y+height)],
                                 close=True, dxfattribs={"layer": layer})
        doc.saveas(path)
        check = ezdxf.readfile(path)
        if not len(check.modelspace()) or check.audit().has_errors:
            raise ValueError("empty or invalid drawing")
    publish(name, ".dxf", build)


def scenario_rules(brief):
    """Read minimum row counts from named workbook sheets in the brief."""
    tolerance = re.search(r"hours summing to the year within (\d+(?:\.\d+)?)\s*%", brief, re.I)
    rules = []
    for line in brief.splitlines():
        sheet = re.match(r"\s*\|\s*`([^`]+)`\s*\|", line)
        minimum = re.search(r"at least (\d+) rows\b", line, re.I)
        if sheet and minimum and "`Hours`" in line:
            annual = re.search(r"summing to the year\b", line, re.I)
            fraction = float(tolerance[1]) / 100 if annual and tolerance else None
            rules.append((sheet[1], int(minimum[1]), fraction))
    return rules


def scenario_issues(rows, minimum, tolerance):
    header = next(rows, ())
    if "Hours" not in header:
        return ["Missing Hours column"]
    column = header.index("Hours")
    hours = [row[column] if column < len(row) else None for row in rows
             if any(value is not None for value in row)]
    issues = []
    if len(hours) < minimum:
        issues.append(f"{len(hours)} rows, need at least {minimum}")
    if any(type(h) not in (int, float) or not isfinite(h) or h < 0 for h in hours):
        issues.append("Hours must be finite nonnegative numbers")
    elif tolerance is not None:
        total = fsum(hours)
        # The brief may leave the calendar year to a separate design document.
        if not 365 * 24 * (1 - tolerance) <= total <= 366 * 24 * (1 + tolerance):
            issues.append(f"{total:g} hours outside annual range, check the specified year")
    return issues


if __name__ == "__main__":
    import json
    import sys
    from zipfile import BadZipFile
    from openpyxl import load_workbook

    rules = json.loads(sys.argv[1])
    findings = []
    for name in sys.argv[2:]:
        path = READY / name
        if not path.is_file():
            continue
        try:
            book = load_workbook(path, read_only=True, data_only=True)
        except (BadZipFile, OSError, ValueError, KeyError):
            findings.append(f"{name}: cannot open workbook")
            continue
        try:
            for sheet, minimum, tolerance in rules:
                if sheet in book.sheetnames:
                    for issue in scenario_issues(book[sheet].values, minimum, tolerance):
                        findings.append(f"{name} / {sheet}: {issue}")
        finally:
            book.close()
    if findings:
        sys.exit("\n".join(findings))
