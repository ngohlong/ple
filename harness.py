"""Route priced takeoffs through a source-only count and a bounded repair pass."""
import asyncio
import csv
import inspect
import io
import json
from pathlib import Path
import re
import secrets
import shlex

import pi_starter
import taskbridge
from coverage_check import parse_count

HERE = Path(__file__).resolve().parent
TAKEOFF = re.compile(r"\btake[\s-]?off\b|\bbill of materials\b", re.I)
DRAWING = re.compile(r"\b(?:device|drawing|plan|sheet|symbol|fixture)s?\b", re.I)

COUNT_NOTE = """You are the independent drawing reviewer. Use the original task only to establish
scope. Inspect source drawings and legends in read-only fashion. Identify primary plan views,
match lines, locations, schedules, excluded work and unit definitions before counting. Do not
use or change the priced BOM, produce deliverables, or communicate through messaging tools.
Return only CSV with header sheet,item,quantity. Use exact drawing sheet identifiers and
device/catalog codes. One whole-number count per sheet and item. Assign each physical device
to its primary plan view only. For an unreadable drawing, omit the uncertain row.
"""

MAIN_NOTE = """For this device takeoff, create the requested engineering deliverables first.
For tasks requesting a locations table and criteria register, read the drawing title
blocks and criteria manual before generating the tables. Save their printed sheet IDs
and required criterion-family IDs verbatim in {scratch}/source_ids.json as lists
under "sheets" and "families". Include every required family in register.csv, with a
document and clause that actually support the entry; disclose any unmet requirements.
Use title-block IDs in locations.csv and give the supporting sheets for each mark in
the basis. Apply project-wide quantity price bands to the aggregate required quantity
per SKU when specified by the project.
After writing a real deliverable at the location required by the task, record its absolute
path as one line in {scratch}/delivery.path. If an archive is requested, record the final
archive itself. Write revisions to a temporary sibling, verify them, then atomically
replace the previous deliverable. In {scratch}, also save three small UTF-8 CSVs for checking:
evidence.csv (item,instance,sheet,location) with a stable physical ID and traceable drawing
location per device, catalog.csv (item,unit_price) from the independent applicable price list,
and bom.csv (item,quantity,unit_price,extended) from REOPENING the packaged output.
Use primary plan sheet IDs and catalog codes consistently. Normalize prices to matching
units and scope; keep tax, allowances and labor separate. Read legends and resolve
overlapping views before counting. Where a structural bay is required, derive a per-sheet
list of valid bays from the labeled drawing axes and the task's naming convention.
Save it to {scratch}/grid_bays.csv (sheet,grid_bay). Derive it from the source drawing
independently of the output rows. Register plans, enlarged views and architectural overlays
using shared grid intersections before deduplicating symbols or assigning conditions.
Keep equipment IDs separate from structural bays. Check keyed notes, underfloor plans,
schedules and addenda before assigning zero to a mark. Track keyed requirements separately
from visible symbols. For each "one per ..." instruction, identify the controlling sheet
and count its hosts using labeled plan crops and a schedule or equipment list when available.
When the task requests takeoff.csv and keyed requirements apply, save {scratch}/keynotes.csv
(header: type_mark,source,verified_minimum). Record a lower bound supported by the cited
note and host evidence; leave it blank if unresolved. Do not infer absence from a failed
raster extraction. Preserve verified quantities while resolving their structural bays.
Read branch assignments for each mark directly from the governing schedule before selecting
a condition or box assembly. For each occupied mark and
condition, verify the complete component set against the project assembly schedule and
catalog, including accessories. Record unresolved evidence explicitly. Run the provided audit_takeoff.py with those three
files, address supported discrepancies, and regenerate the exports after any revision.
Keep these scratch files outside the deliverables. Confirm the required final archive
opens and contains the named deliverables. Return the paths and any unresolved findings.
"""


CHECK_DELIVERY = """from pathlib import Path
from zipfile import ZipFile
import sys
receipt = Path("delivery.path")
if not receipt.is_file():
    sys.exit("No delivery.path. Locate the requested output and save its absolute path.")
path = Path(receipt.read_text().strip())
if not path.is_absolute() or not path.is_file() or path.stat().st_size == 0:
    sys.exit(f"Missing or empty deliverable: {path}")
if path.suffix.lower() == ".zip":
    with ZipFile(path) as archive:
        if not any(not member.is_dir() and member.file_size for member in archive.infolist()):
            sys.exit(f"No nonempty member in {path}")
        if archive.testzip() is not None:
            sys.exit(f"Damaged member in {path}")
print(path)
"""

def validate_takeoff(stream):
    rows = csv.DictReader(stream)
    if not {"type_mark", "description", "quantity"}.issubset(rows.fieldnames or ()):
        raise ValueError("Expected type_mark, description and quantity columns in takeoff.csv.")
    for row in rows:
        quantity = (row.get("quantity") or "").strip()
        if ((row.get("type_mark") or "").strip() and (row.get("description") or "").strip()
                and quantity.isdecimal() and int(quantity) > 0):
            return
    raise ValueError("No measured count. Inspect one actual plan region or an explicit schedule "
                     "quantity. Return one verified subtotal and cite its source after PLE-END.")


CHECK_TAKEOFF = "import csv\n" + inspect.getsource(validate_takeoff) + """
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
import sys

target = Path(Path("delivery.path").read_text().strip())
with ZipFile(target) as archive:
    if archive.namelist().count("takeoff.csv") != 1:
        sys.exit("Expected one root-level takeoff.csv in the delivered ZIP.")
    with archive.open("takeoff.csv") as raw:
        try:
            validate_takeoff(TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        except (ValueError, csv.Error) as exc:
            sys.exit(str(exc))
"""

CHECK_GRID = """import csv
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
import sys

path = Path(Path("delivery.path").read_text().strip())
if path.suffix.lower() != ".zip":
    sys.exit(0)
with ZipFile(path) as archive:
    for member in archive.namelist():
        if Path(member).name.lower() != "locations.csv":
            continue
        with archive.open(member) as raw:
            rows = csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig"))
            if not {"sheet", "grid_bay"}.issubset(rows.fieldnames or []):
                continue
            with open("grid_bays.csv", encoding="utf-8-sig", newline="") as source:
                bays = {(r["sheet"].strip(), r["grid_bay"].strip()) for r in csv.DictReader(source)}
            invalid = set()
            for row in rows:
                key = (row["sheet"].strip(), row["grid_bay"].strip())
                if not all(key) or key not in bays:
                    invalid.add(key)
            if invalid:
                sys.exit(f"{len(invalid)} unverified sheet/bay pairs: {sorted(invalid)[:12]}. "
                         "Recheck the sheet axes and device positions in the drawings.")
"""

CHECK_SOURCE_IDS = r"""import csv
import json
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
import sys

path = Path(Path("delivery.path").read_text().strip())
if path.suffix.lower() != ".zip":
    sys.exit(0)
with ZipFile(path) as archive:
    names = {Path(name).name.lower(): name for name in archive.namelist()}
    if not {"locations.csv", "register.csv"}.issubset(names):
        sys.exit(0)

    def column(name, key):
        with archive.open(names[name]) as stream:
            rows = csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))
            if key not in (rows.fieldnames or []):
                return None
            return {(row[key] or "").strip() for row in rows}

    sheets = column("locations.csv", "sheet")
    families = column("register.csv", "family")
    if sheets is None or families is None:
        sys.exit(0)
    contract = Path("source_ids.json")
    if not contract.is_file():
        sys.exit("Read the source title blocks and criteria list and write source_ids.json.")
    ids = json.loads(contract.read_text())
    for field in ("sheets", "families"):
        values = ids.get(field)
        if not isinstance(values, list) or not values or not all(isinstance(v, str) and v.strip() for v in values):
            sys.exit(f"Missing source identifiers for {field}")
    unknown = sheets - {v.strip() for v in ids["sheets"]}
    missing = {v.strip() for v in ids["families"]} - {v.split(" (")[0] for v in families}
    if unknown or missing:
        sys.exit(f"Unrecognized sheet IDs: {sorted(unknown)}. Missing register families: {sorted(missing)}.")
"""

CHECK_KEYNOTES = r"""import csv
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
import sys

ledger = Path("keynotes.csv")
if not ledger.exists():
    sys.exit(0)
package = Path(Path("delivery.path").read_text().strip())
if package.suffix.lower() != ".zip":
    sys.exit(0)
with ZipFile(package) as archive:
    for member in archive.namelist():
        if Path(member).name.lower() != "takeoff.csv":
            continue
        with archive.open(member) as raw:
            rows = csv.DictReader(TextIOWrapper(raw, encoding="utf-8-sig"))
            if not {"type_mark", "quantity"}.issubset(rows.fieldnames or []):
                continue
            totals = {}
            for row in rows:
                mark = row["type_mark"].strip()
                totals[mark] = totals.get(mark, 0) + int(row["quantity"])
        issues = []
        with ledger.open(encoding="utf-8-sig", newline="") as src:
            for row in csv.DictReader(src):
                mark = row["type_mark"].strip()
                minimum = row["verified_minimum"].strip()
                source = row["source"].strip()
                if not minimum:
                    issues.append(f"{mark}: resolve the host count from {source} or disclose uncertainty")
                elif not source or int(minimum) < 0:
                    issues.append(f"{mark}: invalid or unsourced lower bound")
                elif totals.get(mark, 0) < int(minimum):
                    issues.append(f"{mark}: delivered {totals.get(mark, 0)}, source {source} supports at least {minimum}")
        if issues:
            sys.exit("\n".join(issues[:20]))
"""

PACKAGE_CHECKPOINT = """from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import os
import sys

root = Path(__file__).resolve().parent
receipt = root / "delivery.path"
if not receipt.is_file():
    sys.exit("Record the task's absolute delivery path first.")
target = Path(receipt.read_text().strip())
if not target.is_absolute():
    sys.exit("Delivery path must be absolute.")
if target.exists() or target.suffix.lower() != ".zip":
    sys.exit(0)
stage = root / "ready"
if (root / "validate_takeoff.py").is_file():
    from validate_takeoff import validate_takeoff
    with (stage / "takeoff.csv").open(encoding="utf-8-sig", newline="") as stream:
        validate_takeoff(stream)
files = sorted(p for p in stage.rglob("*") if p.is_file() and not p.is_symlink()
               and p.resolve().is_relative_to(stage.resolve()) and p.stat().st_size)
if not files:
    sys.exit("No completed deliverable files in the ready directory.")
target.parent.mkdir(parents=True, exist_ok=True)
with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
    temporary = Path(stream.name)
try:
    with ZipFile(temporary, "w", ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(stage))
    with ZipFile(temporary) as archive:
        if archive.testzip() is not None:
            sys.exit("Checkpoint ZIP failed verification.")
    try:
        os.link(temporary, target)
    except FileExistsError:
        pass
finally:
    temporary.unlink(missing_ok=True)
"""

MATCH_CROP = """from argparse import ArgumentParser
from PIL import Image
import numpy as np
from scipy.signal import correlate
from scipy.ndimage import maximum_filter

parser = ArgumentParser(description="Locate legend glyph candidates within a plan region.")
parser.add_argument("legend")
parser.add_argument("plan")
parser.add_argument("--glyph", nargs=4, type=int, required=True, metavar=("L","T","R","B"))
parser.add_argument("--region", nargs=4, type=int, required=True, metavar=("L","T","R","B"))
parser.add_argument("--scale", type=float, default=1.0)
args = parser.parse_args()

def crop(file, box):
    with Image.open(file) as image:
        l, t, r, b = box
        if not (0 <= l < r <= image.width and 0 <= t < b <= image.height):
            parser.error("crop outside image")
        return image.crop(box).convert("L")

glyph = crop(args.legend, args.glyph)
plan = crop(args.plan, args.region)
if not 0.25 <= args.scale <= 4 or max(plan.size) > 2048:
    parser.error("use a bounded scale and a plan crop at most 2048 pixels per side")
shape = tuple(max(1, round(v * args.scale)) for v in glyph.size)
if any(a > b for a, b in zip(shape, plan.size)):
    parser.error("scaled glyph exceeds plan crop")
pattern = np.asarray(glyph.resize(shape), dtype=float) < 128
pixels = (np.asarray(plan, dtype=float) < 128).astype(float)
centered = pattern - pattern.mean()
energy = np.sum(centered ** 2)
if energy == 0:
    parser.error("constant glyph crop")
h, w = pattern.shape
integral = np.pad(pixels.cumsum(0).cumsum(1), ((1,0),(1,0)))
ink = integral[h:,w:] - integral[:-h,w:] - integral[h:,:-w] + integral[:-h,:-w]
norm = np.sqrt(energy * np.maximum(0, ink - ink**2 / pattern.size))
scores = np.zeros_like(norm)
np.divide(correlate(pixels, centered, mode="valid", method="fft"), norm, out=scores, where=norm>0)
peaks = (scores >= 0.7) & (scores == maximum_filter(scores, size=(h,w)))
ys, xs = np.where(peaks)
for i in np.argsort(-scores[ys,xs])[:20]:
    x, y = xs[i], ys[i]
    print(f"candidate center=({args.region[0]+x+w//2},{args.region[1]+y+h//2}) score={scores[y,x]:.3f}")
print("Verify candidates against the drawing before counting.")
"""

FIRST_PASS = """Your only assignment in this pass is to deliver the first piece of real work.
Read the task brief for the requested output path and package contents. Your FIRST write is
{scratch}/delivery.path containing the exact absolute path requested, even before it exists.
For a ZIP task: pick one requested file you can start from directly readable source evidence
(e.g. a verified schedule entry or a cited governing revision for a requested basis document).
Write that deliverable in its requested format under {scratch}/ready/, with its final member
name. Move completed files there atomically. Keep scripts, inputs and notes elsewhere.
Immediately run python3 {scratch}/package_checkpoint.py and end this pass. It creates the
first ZIP at the path you recorded. For single-file delivery write directly to the requested
path. Leave drawing-wide counting, OCR development, and reconciliation for the next pass.
Use actual verified facts; keep unmeasured quantities explicitly unresolved."""


async def stage_first_member(session, scratch, reply):
    text = reply.strip()
    header = re.search(r"^PLE-FILE[ \t]*\r?\nTarget: ([^\r\n]+)\r?\nMember: ([^\r\n]+)\r?\n\r?\n",
                       text, re.MULTILINE)
    if header:
        target, member = (value.strip() for value in header.groups())
        content, end, _ = text[header.end():].partition("\nPLE-END")
        if not end:
            raise ValueError("incomplete PLE-FILE response")
    else:
        if text.startswith("```json\n") and text.endswith("\n```"):
            text = text[8:-4]
        item = json.loads(text)
        if not isinstance(item, dict):
            raise ValueError("expected a file response")
        target, member, content = (item.get(key) for key in ("target", "member", "content"))
    if not all(isinstance(value, str) and value.strip() for value in (target, member, content)):
        raise ValueError("missing target, member or content")
    path = Path(target)
    if (not path.is_absolute() or not path.is_relative_to(session.workdir)
            or ".." in path.parts or path.suffix.lower() != ".zip"):
        raise ValueError("expected a ZIP path in the task workspace")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_. -]*\.(?:md|txt|csv)", member, re.I):
        raise ValueError("expected a plain text member filename")
    if "takeoff.csv" in session.instruction.lower() and member != "takeoff.csv":
        raise ValueError("return the requested takeoff.csv as the first file")
    if member == "takeoff.csv":
        validate_takeoff(io.StringIO(content.removeprefix("\ufeff"), newline=""))
    await session.write_file(f"{scratch}/ready/{member}", content)
    await session.write_file(f"{scratch}/delivery.path", target + "\n")


async def audit(session, scratch, commands):
    findings = []
    for command in commands:
        try:
            result = await session.exec(f"cd {shlex.quote(scratch)} && {command}", timeout_sec=15)
        except taskbridge.TaskError as exc:
            findings.append(f"Could not run audit: {exc}")
            continue
        if result.get("exit_code") != 0:
            findings.append(str(result.get("output", ""))[:3500] or "Audit did not complete")
    return findings


async def solve(session):
    if not (TAKEOFF.search(session.instruction) and DRAWING.search(session.instruction)):
        return await pi_starter.solve(session)

    scratch = "/tmp/ple-takeoff-" + secrets.token_hex(8)
    for name in ["audit_takeoff.py", "coverage_check.py"]:
        await session.write_file(f"{scratch}/{name}", (HERE / name).read_bytes())

    await session.write_file(f"{scratch}/package_checkpoint.py", PACKAGE_CHECKPOINT)
    main_note = pi_starter.NOTE.format(workdir=session.workdir) + "\n" + MAIN_NOTE.format(scratch=scratch)
    delivery_check = "python3 -c " + shlex.quote(CHECK_DELIVERY)
    named_takeoff = "takeoff.csv" in session.instruction.lower()
    if named_takeoff:
        delivery_check += " && python3 -c " + shlex.quote(CHECK_TAKEOFF)
    checkpoint_note = pi_starter.NOTE.format(workdir=session.workdir) + "\n" + FIRST_PASS.format(scratch=scratch)
    remaining = session.time_left()
    checkpoint_budget = min(600, remaining * 0.15) if remaining is not None else 600
    if checkpoint_budget < 30:
        return await pi_starter.solve(session, note=main_note)
    reply = ""
    zip_requested = bool(re.search(r"\bzip\b", session.instruction, re.I))
    try:
        async with asyncio.timeout(checkpoint_budget):
            if zip_requested:
                brief = ("Prepare ONE requested text member for a partial ZIP now. Read the "
                         "brief below as reference. Use focused read-only inspections "
                         "of project documents. Pick the requested quantity table when available "
                         "and write its first substantive, source-cited section. State which "
                         "quantities remain unresolved. Use this exact response format, with a "
                         "blank line before the file contents and PLE-END on its own final line:\n"
                         "PLE-FILE\nTarget: <absolute ZIP path>\nMember: <requested filename>\n\n"
                         "<actual complete text for this member>\nPLE-END\n"
                         "The harness writes it. Defer project-wide analysis.\n\nReference brief:\n"
                         + session.instruction)
                brief += ("\nFor a requested CSV device takeoff, the first file must be the actual "
                          "takeoff table, using the requested header. Inspect a single legible "
                          "sheet region or applicable schedule and legend. Count verified physical "
                          "devices of one type and emit the measured subtotal immediately. "
                          "Do not substitute a basis document, fabricate quantities, count legend "
                          "symbols, or claim a partial observation covers the whole project. "
                          "After PLE-END, cite the sheet, region and counted mark for later review.")
                if named_takeoff:
                    await session.write_file(f"{scratch}/validate_takeoff.py",
                                             "import csv\n" + inspect.getsource(validate_takeoff))
                    await session.write_file(f"{scratch}/match_crop.py", MATCH_CROP)
                    brief += (f"\nUse {scratch}/match_crop.py LEGEND.png PLAN.png --glyph L T R B "
                              "--region L T R B [--scale 1.0] for ranked pixel candidates. "
                              "Identify just one clear legend glyph. Use a bounded primary plan "
                              "crop and verify each distinct instance you count in context. "
                              "Skip OCR development and whole-sheet scans. Immediately after a "
                              "verified observation, use the write tool to save the absolute ZIP "
                              f"path in {scratch}/delivery.path and the CSV in {scratch}/ready/takeoff.csv. "
                              "Leave unresolved rows out. End the pass when both writes succeed.")
                for attempt in range(2):
                    session.final_message = ""
                    reply = await pi_starter.solve(session, instruction=brief,
                                                   note="Complete the single partial deliverable requested.")
                    if named_takeoff:
                        ready = await session.exec(f"test -s {scratch}/ready/takeoff.csv && test -s {scratch}/delivery.path")
                        if ready.get("exit_code") == 0:
                            failures = await audit(session, scratch, ["python3 package_checkpoint.py"])
                            if not failures:
                                break
                    try:
                        await stage_first_member(session, scratch, reply)
                        break
                    except (ValueError, csv.Error) as exc:
                        await session.log(f"Checkpoint response {attempt + 1}: {exc} "
                                          f"({len(reply)} characters)")
                        if attempt:
                            return f"Checkpoint validation failed after two responses: {exc}"
                        brief += (f"\nYour previous response failed validation ({exc}). Return the file in "
                                  "the PLE-FILE format above.\nPrevious response:\n" + reply[:4000])
            else:
                await pi_starter.solve(session, note=checkpoint_note)
    except (TimeoutError, RuntimeError, ValueError, csv.Error, taskbridge.TaskError) as exc:
        await session.log(f"Delivery attempt ended ({type(exc).__name__})")
    finally:
        session.final_message = ""
    package_check = "python3 package_checkpoint.py"
    problems = await audit(session, scratch, [package_check]) or await audit(session, scratch, [delivery_check])
    if problems and zip_requested:
        reason = "ZIP checkpoint failed: " + " ".join(problems)
        await session.log(reason)
        return reason
    if problems:
        await session.log("Early delivery pending; starting main pass: " + " ".join(problems))
        main_note += ("\nContinue the first pass's work in the task filesystem. Read the recorded "
                      "delivery.path if present and reuse scripts and evidence already created. "
                      "Write a source-supported deliverable directly at the required path as soon "
                      "as possible. For ZIP delivery you can stage finished members under "
                      f"{scratch}/ready/ and run python3 {scratch}/package_checkpoint.py to "
                      "save the first archive. Finish and atomically replace that archive.")
    else:
        await session.log("Early delivery file verified")
        main_note += ("\nReopen the early delivery. Extend its measured rows and add the other "
                      "requested files to the same ZIP. Preserve completed members when replacing "
                      "the ZIP. Record the first observed sheet and count in evidence.csv before "
                      "further drawing analysis.")
        if "PLE-END" in reply:
            main_note += "\nFirst-pass source note: " + reply.rsplit("PLE-END", 1)[1][:1500]

    remaining = session.time_left()
    budget = min(600, 0.15 * remaining) if remaining is not None else 600
    count = None
    if not problems and budget >= 30:
        try:
            async with asyncio.timeout(budget):
                report = await pi_starter.solve(session, note=COUNT_NOTE, reserve=30)
            parse_count(report)
            count = report
        except (TimeoutError, ValueError, csv.Error, RuntimeError, taskbridge.TaskError) as exc:
            await session.log(f"Independent count unavailable ({type(exc).__name__})")
        finally:
            session.final_message = ""

    summary = await pi_starter.solve(session, note=main_note, reserve=600)
    if problems:
        await audit(session, scratch, [package_check])
    if count is not None:
        await session.write_file(f"{scratch}/coverage.csv", count)
    # Only now expose the independent count. A fresh Pi process handled each pass.
    commands = ["python3 -c " + shlex.quote(CHECK_SOURCE_IDS), "python3 -c " + shlex.quote(CHECK_GRID),
                "python3 -c " + shlex.quote(CHECK_KEYNOTES), "python3 audit_takeoff.py evidence.csv catalog.csv bom.csv"]
    if count is not None:
        commands.append("python3 coverage_check.py coverage.csv evidence.csv")
    findings = await audit(session, scratch, [delivery_check]) or await audit(session, scratch, commands)
    if not findings:
        await session.log("Primary audit passed; independent count " + ("passed" if count is not None else "unavailable"))
        return summary
    await session.log(f"Takeoff audit reported {len(findings)} failed check(s)")
    if session.time_left() is not None and session.time_left() < 60:
        return summary + "\nAudit still needs review: " + "\n".join(findings)

    repair = (session.instruction + "\n\nInspect the required output location. If a deliverable is missing, create it first. "
              "The checks below indicate disagreements, which may include label or scope differences. "
              "Return to the cited drawings before changing a quantity. Repair only errors the source "
              "supports, refresh the archived deliverable and CSV exports, rerun the applicable checks "
              "in the scratch directory, and state any unresolved discrepancy in the final summary.\n"
              + "\n".join(findings))
    try:
        session.final_message = ""
        repaired = await pi_starter.solve(session, instruction=repair, note=main_note)
        remaining_findings = await audit(session, scratch, [delivery_check]) or await audit(session, scratch, commands)
        if remaining_findings:
            return repaired + "\nFinal audit still needs review: " + "\n".join(remaining_findings)
        return repaired
    except (RuntimeError, taskbridge.TaskError):
        return summary + "\nRepair did not finish; recheck: " + "\n".join(findings)
