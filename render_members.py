"""Small output helpers for scripts running inside the task container."""
from pathlib import Path
from tempfile import TemporaryDirectory
from math import isfinite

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
