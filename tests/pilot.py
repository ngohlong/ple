"""Deterministic regression fixture. No model or benchmark data is used."""
import argparse
import csv
import io
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile

import fitz
import openpyxl

from audit_takeoff import reconcile


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def make_drawings(path):
    with fitz.open() as pdf:
        for sheet, devices in [
            ("E-101", ["SO.01", "SO.02", "LT.01"]),
            ("E-102", ["SO.03", "LT.02", "LT.03"]),
        ]:
            page = pdf.new_page(width=550, height=340)
            page.insert_text((20, 30), f"{sheet} | Fictional pilot plan")
            page.draw_rect(fitz.Rect(20, 55, 360, 260))
            page.insert_text((30, 82), "PLAN")
            for idx, tag in enumerate(devices):
                pt = fitz.Point(50 + idx * 105, 145)
                page.draw_circle(pt, 7)
                page.insert_text(pt + (0, 30), tag)
            page.insert_text((390, 82), "DETAIL / REFERENCE")
            page.insert_text((390, 130), devices[0])
        pdf.save(path)


def evidence_from_pdf(path):
    records = []
    with fitz.open(path) as pdf:
        for page in pdf:
            words = page.get_text("words", sort=True)
            sheet = words[0][4]
            # This rectangle is part of the invented fixture layout.
            for x, y, _, _, tag, *_ in page.get_text("words", clip=fitz.Rect(20, 55, 360, 260)):
                if tag.startswith(("SO.", "LT.")):
                    records.append((tag.split(".")[0], tag, sheet, f"({x:.0f},{y:.0f})pt"))
    return records


def export_delivered_bom(folder, name, lines):
    book = openpyxl.Workbook()
    ws = book.active
    ws.title = "Priced BOM"
    ws.append(["item", "quantity", "unit_price", "extended"])
    for row in lines:
        ws.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    path = folder / f"{name}.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr("priced_bom.xlsx", buffer.getvalue())
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        with archive.open("priced_bom.xlsx") as raw:
            saved = openpyxl.load_workbook(io.BytesIO(raw.read()), data_only=True, read_only=True)
            rows = iter(saved["Priced BOM"].values)
            write_csv(folder / f"{name}.csv", next(rows), rows)
            saved.close()
    return folder / f"{name}.csv"


def run(folder):
    drawing = folder / "plan.pdf"
    make_drawings(drawing)
    observed = evidence_from_pdf(drawing)
    assert len(observed) == 6 and len({r[1] for r in observed}) == 6
    evidence = folder / "evidence.csv"
    header = ["item", "instance", "sheet", "location"]
    write_csv(evidence, header, observed)
    catalog = folder / "catalog.csv"
    write_csv(catalog, ["item", "unit_price"], [("SO", 12), ("LT", 25)])
    clean = [("SO", 3, 12, 36), ("LT", 3, 25, 75)]
    cases = {
        "clean": (clean, observed, []),
        "missed_device": ([("SO", 2, 12, 24), clean[1]], observed, ["drawing count"]),
        "detail_counted_twice": ([("SO", 4, 12, 48), clean[1]],
                                 observed + [("SO", "SO.01", "E-101", "detail")],
                                 ["Repeated physical device", "drawing count"]),
        "wrong_unit_price": ([clean[0], ("LT", 3, 26, 78)], observed, ["differs from catalog"]),
        "stale_line_total": ([("SO", 3, 12, 24), clean[1]], observed, ["line extension"]),
        "shared_omission_blind_spot": ([("SO", 2, 12, 24), clean[1]],
                                       [r for r in observed if r[1] != "SO.01"], []),
        "missing_item_class": ([clean[0]], observed, ["LT: drawing count"]),
    }
    outcomes = {}
    for name, (lines, observations, expected) in cases.items():
        write_csv(evidence, header, observations)
        bom = export_delivered_bom(folder, name, lines)
        result = reconcile(evidence, catalog, bom)
        actual = result["issues"]
        if len(expected) != len(actual) or any(not any(text in issue for issue in actual) for text in expected):
            raise AssertionError((name, actual, expected))
        outcomes[name] = result
    write_csv(evidence, header, observed)
    print(json.dumps({"type": "synthetic regression", "cases": outcomes}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-directory", type=Path, help="Retain the generated fixtures here")
    args = parser.parse_args()
    if args.new_directory:
        args.new_directory.mkdir(parents=True)
        run(args.new_directory)
    else:
        with tempfile.TemporaryDirectory() as scratch:
            run(Path(scratch))
