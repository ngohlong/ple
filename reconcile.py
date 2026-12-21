"""Read-only consistency checks for paired equipment schedules and calculation books."""
from io import BytesIO, StringIO
from math import isclose, isfinite
from pathlib import Path
import re
import sys
from zipfile import ZipFile


def key(text):
    return re.sub("[^a-z0-9]", "", str(text).lower())


def compare(label, drawing, book):
    import ezdxf
    from openpyxl import load_workbook

    schedule = {}
    doc = ezdxf.read(StringIO(drawing.decode("utf-8-sig", errors="replace")))
    for entity in doc.modelspace().query("TEXT MTEXT"):
        fields = entity.plain_text().split(None, 2)
        if len(fields) == 3 and key(fields[0]) == "plant":
            schedule[key(fields[1])] = fields[2]
    wb = load_workbook(BytesIO(book), data_only=True, read_only=True)
    values = {}
    bins = []
    for sheet in wb:
        rows = sheet.values
        columns = [key(c) for c in next(rows, ())]
        if "hours" in columns and "totalkw" in columns:
            bins = [dict(zip(columns, row)) for row in rows if any(x is not None for x in row)]
        elif len(columns) == 2:
            values.update({key(r[0]): r[1] for r in rows if len(r) == 2})
    wb.close()
    issues = []

    def check(name, expected, upper=False, tol=0.01):
        if key(name) not in values or expected is None:
            return
        try:
            actual, limit = float(values[key(name)]), float(expected)
        except (ValueError, TypeError):
            issues.append(f"{label} {name}: check numeric units")
            return
        if not (isfinite(actual) and isfinite(limit)) or (
            not isclose(actual, limit, abs_tol=tol, rel_tol=0.001) and
            (not upper or actual > limit)
        ):
            issues.append(f"{label} {name}={actual:g}, {'limit' if upper else 'compare'} {limit:g}")

    for field, column in [('wbdesign','DesignWetBulb_F'), ('cwsdesign','CWS_F'),
                          ('gpmtotal','CWFlow_gpm'), ('rangedesign','Range_F'),
                          ('approachdesign','Approach_F'), ('coc','CyclesOfConcentration')]:
        check(column, schedule.get(field))
    check("PeakCoincidentDemand_kW", values.get("mccsparecapacitykw"), upper=True)
    check("CyclesOfConcentration", values.get("maxallowablecoc"), upper=True)
    if bins:
        try:
            check("PeakCoincidentDemand_kW", max(float(r["totalkw"]) for r in bins))
            for column, name, factor in [('totalkw','AnnualPlantEnergy_kWh',1),
                                         ('makeupgpm','AnnualMakeup_kgal',0.06)]:
                if column in bins[0]:
                    check(name, sum(float(r[column])*float(r["hours"])*factor for r in bins))
        except (ValueError, TypeError, KeyError):
            issues.append(f"{label} check missing or nonnumeric scenario rates/hours")
    return issues


def comparable_pairs(archive):
    pairs = {}
    for name in archive.namelist():
        member = Path(name)
        ext = member.suffix.lower()
        if ext in {".dxf", ".xlsx"}:
            label = member.stem.rsplit("_", 1)[-1].upper()
            pairs.setdefault(label, {}).setdefault(ext, []).append(name)
    for label, files in pairs.items():
        if all(len(files.get(ext, [])) == 1 for ext in (".dxf", ".xlsx")):
            yield label, files[".dxf"][0], files[".xlsx"][0]


def inspect(path):
    with ZipFile(path) as archive:
        for label, drawing, book in comparable_pairs(archive):
            yield from compare(label, archive.read(drawing), archive.read(book))


def coverage(path):
    """Track comparable fields so dropping columns cannot remove warnings."""
    import ezdxf
    from openpyxl import load_workbook

    fields = set()
    with ZipFile(path) as archive:
        fields.update(comparable_pairs(archive))
        for name in archive.namelist():
            if name.lower().endswith(".xlsx"):
                book = load_workbook(BytesIO(archive.read(name)), read_only=True, data_only=True)
                for sheet in book:
                    rows = sheet.values
                    header = next(rows, ())
                    for col in header:
                        fields.add((name, sheet.title, key(col)))
                    if len(header) == 2:
                        for row in rows:
                            if len(row) == 2 and row[1] is not None:
                                fields.add((name, sheet.title, key(row[0])))
                    else:
                        for i, row in enumerate(rows):
                            if any(value is not None for value in row):
                                fields.add((name, sheet.title, i))
                book.close()
            if name.lower().endswith(".dxf"):
                doc = ezdxf.read(StringIO(archive.read(name).decode("utf-8-sig", errors="replace")))
                for item in doc.modelspace().query("TEXT MTEXT"):
                    parts = item.plain_text().split(None, 2)
                    if len(parts) == 3 and key(parts[0]) == "plant":
                        fields.add((name, key(parts[1])))
    return fields


if __name__ == "__main__":
    if len(sys.argv) == 3 and coverage(sys.argv[2]) - coverage(sys.argv[1]):
        sys.exit("candidate drops comparable pairs, fields or scenario rows")
    for finding in inspect(sys.argv[1]):
        print(finding)
