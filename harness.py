"""Route priced takeoffs through a source-only count and a bounded repair pass."""
import asyncio
import csv
import io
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
After writing a real deliverable at the location required by the task, record its absolute
path as one line in {scratch}/delivery.path. If an archive is requested, record the final
archive itself. Write revisions to a temporary sibling, verify them, then atomically
replace the previous deliverable. In {scratch}, also save three small UTF-8 CSVs for checking:
evidence.csv (item,instance,sheet,location) with a stable physical ID and traceable drawing
location per device, catalog.csv (item,unit_price) from the independent applicable price list,
and bom.csv (item,quantity,unit_price,extended) from REOPENING the packaged output.
Use primary plan sheet IDs and catalog codes consistently. Normalize prices to matching
units and scope; keep tax, allowances and labor separate. Read legends and resolve
overlapping views before counting. Run the provided audit_takeoff.py with those three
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

FIRST_PASS = """Make an early, usable delivery before extended drawing analysis. Read
the task and identify the exact output location, required formats, and contents.
Use a small set of verified source observations to create the actual requested files.
Clearly mark unfinished quantities as unknown. Save and reopen the package now,
record its path in {scratch}/delivery.path, and end this pass. A later pass will
extend the same files. Do not spend this pass running a full-plan census."""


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


ZIP_AUDIT = """from pathlib import Path
from zipfile import ZipFile
import sys

target = Path(sys.argv[1])
if not target.is_file():
    sys.exit(f"Missing deliverable at {target}")
with ZipFile(target) as archive:
    files = [item for item in archive.infolist() if not item.is_dir() and item.file_size]
    if not files:
        sys.exit(f"No nonempty files in {target}")
    if archive.testzip() is not None:
        sys.exit(f"Damaged archive at {target}")
    missing = sorted(set(sys.argv[2:]) - {item.filename for item in files})
    if missing:
        sys.exit("Missing required members: " + ", ".join(missing))
"""


PACK_READY = """from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import sys

ready, target = map(Path, sys.argv[1:3])
required = set(sys.argv[3:])
if (target.exists() and not required) or not ready.is_dir() or ready.is_symlink():
    sys.exit(0)
files = [p for p in sorted(ready.rglob("*"))
         if p.is_file() and not p.is_symlink() and p.stat().st_size
         and not any(part.startswith((".", "~")) for part in p.relative_to(ready).parts)
         and p.suffix.lower() not in {".tmp", ".part", ".bak"}]
if not files:
    sys.exit('No completed files in staging directory')
target.parent.mkdir(parents=True, exist_ok=True)
with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
    temp = Path(stream.name)
try:
    with ZipFile(temp, "w", ZIP_DEFLATED) as archive:
        staged = {file.relative_to(ready).as_posix(): file for file in files}
        if target.exists():
            with ZipFile(target) as previous:
                for item in previous.infolist():
                    if item.file_size and not item.is_dir():
                        archive.writestr(item, previous.read(item))
                        staged.pop(item.filename, None)
        for name, file in staged.items():
            if not required or name in required:
                archive.write(file, name)
    with ZipFile(temp) as archive:
        if archive.testzip() is not None:
            sys.exit("Staged ZIP failed integrity check")
    if target.exists() and required:
        temp.replace(target)
    else:
        target.hardlink_to(temp)
finally:
    temp.unlink(missing_ok=True)
"""


ANNUAL_TOTALS = '''"""Summarize hourly rates across mutually exclusive scenario bins."""
from math import fsum, isclose, isfinite


def annual_totals(rows, hours_key, power_keys, flow_keys, expected_hours):
    """Input rates are kW and US gallons/min. Return energy, peak kW and kgal."""
    rows = list(rows)
    power_keys, flow_keys = tuple(power_keys), tuple(flow_keys)
    if not rows or not power_keys or len(set(power_keys)) != len(power_keys):
        raise ValueError("Supply bins and unique component power columns")

    def number(row, key):
        value = float(row[key])
        if not isfinite(value) or value < 0:
            raise ValueError(f"Invalid {key}: {value}")
        return value

    hours = [number(row, hours_key) for row in rows]
    if expected_hours <= 0 or not isclose(fsum(hours), expected_hours, abs_tol=1e-6):
        raise ValueError("Bin hours do not match the specified period")

    def weighted(key):
        return fsum(number(row, key) * duration for row, duration in zip(rows, hours))

    energy = {key: weighted(key) for key in power_keys}
    demands = [fsum(number(row, key) for key in power_keys) for row in rows]
    return dict(component_kwh=energy, total_kwh=fsum(energy.values()),
                peak_kw=max(demands), kgal={key: weighted(key) * 60 / 1000 for key in flow_keys})
'''


async def seed_register(session, ready):
    # Only handle a single explicitly named root CSV with a declared column list.
    declarations = re.findall(
        r"^[ \t]*(?:\d+[.)]|[-*])?\s*\x60([\w-]*register\.csv)\x60[^\n]*?\bcolumns\s*:?\s*\x60([^\x60\n]+)\x60",
        session.instruction, re.I | re.M)
    if len(declarations) != 1:
        return
    name, columns = declarations[0]
    keys = [key.strip() for key in columns.split(",")]
    if not {"document", "clause", "requirement"}.issubset(keys):
        return
    remaining = session.time_left()
    budget = min(360, remaining * 0.1) if remaining is not None else 360
    if budget < 60:
        return
    prompt = (
        f"Your sole assignment is an initial source register, {name}. Header: {','.join(keys)}. "
        "Read the controlling project criteria and applicable revisions. Return CSV only, "
        "starting with the header, as soon as you identify up to eight binding requirements "
        "with precise document and clause references. Quote fields containing commas. "
        "Include only fully sourced rows. Leave calculations and all other files to the next "
        "agent. The following brief is reference material:\n" + session.instruction
    )
    try:
        async with asyncio.timeout(budget):
            reply = await pi_starter.solve(session, instruction=prompt,
                                           note="Extract governing clauses only. Use read-only tools.")
        text = reply.strip().removeprefix("\x60\x60\x60csv").removesuffix("\x60\x60\x60").strip()
        rows = csv.reader(io.StringIO(text), strict=True)
        if [field.strip() for field in next(rows, [])] != keys:
            raise ValueError("unexpected register header")
        records = [row for row in rows if len(row) == len(keys) and all(v.strip() for v in row)]
        if not records:
            raise ValueError("no complete rows")
        output = io.StringIO()
        csv.writer(output).writerows([keys, *records])
        await session.write_file(f"{ready}/{name}", output.getvalue())
        await session.log(f"Register staged: {len(records)} rows in {name}")
    except (TimeoutError, RuntimeError, taskbridge.TaskError, csv.Error, ValueError) as exc:
        await session.log(f"Register extraction skipped ({type(exc).__name__})")
    finally:
        session.final_message = ""


def repeated_deliverables(instruction):
    """Expand numbered filenames with a single explicitly enumerated variable."""
    match = re.search(r"\b([A-Z])\s+in\s+\{([\w, -]+)\}", instruction)
    if not match:
        return [], []
    variable, choices = match.groups()
    labels = [item.strip() for item in choices.split(",")]
    if not 2 <= len(labels) <= 12 or not all(re.fullmatch(r"[\w-]+", item) for item in labels):
        return [], []
    templates = re.findall(r"^\s*\d+\.\s+\x60([\w.-]+\.\w+)\x60", instruction[match.end():], re.M)
    groups = {}
    shared = []
    for name in dict.fromkeys(templates):
        stem, suffix = name.rsplit(".", 1)
        if stem.endswith("_" + variable):
            groups.setdefault(suffix, []).extend(stem[:-1] + label + "." + suffix for label in labels)
        else:
            shared.append(name)
    if not groups:
        return [], []
    return list(groups.values()), shared


async def prepare_groups(session, scratch, ready, groups):
    for names in groups:
        left = session.time_left()
        budget = min(1200, left * 0.2) if left is not None else 1200
        if budget < 90:
            break
        files = ", ".join(names)
        await session.log("Preparing members: " + files)
        prompt = (
            "Your assignment is one group of deliverables. Other passes handle remaining files. "
            f"Write only {files} under {ready}. Start with {names[0]} and save it as soon as "
            "the source evidence supports it. Reuse a script for the other variants. "
            f"Inspect {ready} and {scratch}/progress.md for earlier work. Save your decisions, "
            f"source references, assumptions and reusable inputs in {scratch}/progress.md. "
            "For drawings, prioritize equipment selections, actual schedule values and layout. "
            "For calculations, read the saved designs, use consistent inputs and report limitations. "
            f"Use {scratch}/annual.py for scenario rollups where applicable. "
            "Keep scripts outside the delivery folder. Do not assemble a ZIP. "
            "Read only the sources needed for your group. Reference brief:\n" + session.instruction
        )
        session.final_message = ""
        try:
            async with asyncio.timeout(budget):
                await pi_starter.solve(session, instruction=prompt,
                                       note="Complete your assigned group in the shared task filesystem.")
        except (TimeoutError, RuntimeError, taskbridge.TaskError) as exc:
            await session.log(f"Group pass ended ({type(exc).__name__})")
        finally:
            session.final_message = ""
        missing = await audit(session, ready, [
            f"test -s {shlex.quote(name)} || {{ echo {shlex.quote(name)}; exit 1; }}" for name in names
        ])
        await session.log("Missing staged members: " + (", ".join(missing).strip() or "none"))


async def solve_archive(session, target):
    scratch = "/tmp/ple-output-" + secrets.token_hex(8)
    ready = scratch + "/ready"
    await session.write_file(scratch + "/pack.py", PACK_READY)
    await session.write_file(scratch + "/annual.py", ANNUAL_TOTALS)
    await session.exec("mkdir -p " + shlex.quote(ready))
    await seed_register(session, ready)
    note = pi_starter.NOTE.format(workdir=session.workdir) + (
        f"\nDeliver {target}. Create {ready} for finished archive members only. "
        f"Inspect {ready} first. Check any seeded register against the sources, expand it "
        "and include it in the archive. For scenario bins use annual_totals from "
        f"{scratch}/annual.py on numeric rows with component power keys only. "
        "Use the required member paths under it. Build files elsewhere and move them "
        "into this folder atomically. Keep working notes, raw extracts and drafts outside it. "
        "The harness can package this folder if the ZIP is missing. Update your ZIP "
        "atomically and check its contents before finishing. "
        f"Maintain a short {scratch}/progress.md with source references, computed values, "
        "scripts and outstanding work. Resume from it after context compaction. "
        "Use filtered extracts, not long document dumps. For life-cycle calculations, "
        "implement a reproducible calculation for one feasible candidate first. Save a "
        "requested output with its inputs, units, assumptions and limitations before "
        "expanding the comparison. For specifications with a register, extract all "
        "binding requirements first. Map each to its source and corresponding section "
        "and clause as you draft. Reopen the workbook and reconcile the register against "
        "the required list. Correct omissions and flag unsupported items."
    )
    groups, shared = repeated_deliverables(session.instruction)
    required = [name for group in groups for name in group] + shared
    pack = shlex.join(["python3", scratch + "/pack.py", ready, target, *required])
    if groups:
        await prepare_groups(session, scratch, ready, groups)
        note += "\nReview the staged groups first. Complete missing work and package: " + ", ".join(required)
    check = shlex.join(["python3", "-c", ZIP_AUDIT, target, *required])
    remaining = session.time_left()
    reserve = min(900, remaining * 0.2) if remaining is not None else 900
    try:
        summary = await pi_starter.solve(session, note=note, reserve=reserve)
    except (RuntimeError, taskbridge.TaskError, TimeoutError) as exc:
        summary = f"Primary pass interrupted ({type(exc).__name__})"
        await session.log(summary)
    findings = await audit(session, session.workdir, [check])
    if not findings:
        await session.log("Delivery ZIP verified: " + target)
        return summary

    await session.log("Delivery ZIP check failed: " + findings[0][:500])
    remaining = session.time_left()
    budget = min(900, remaining - 45) if remaining is not None else 900
    if budget >= 60:
        session.final_message = ""
        recovery = (
            session.instruction + "\n\nThe previous pass ended with a delivery issue: "
            + findings[0] + f"\nRead {scratch}/progress.md and list {ready} first. "
            "Prioritize producing the requested files from existing scripts and calculations. "
            "Package completed "
            "deliverables at the exact requested path now. Recover missing work from the "
            "source documents within the remaining time. Disclose unresolved items."
            + "\nPrevious progress:\n" + summary[-1500:]
        )
        try:
            async with asyncio.timeout(budget):
                summary = await pi_starter.solve(session, instruction=recovery, note=note, reserve=30)
        except (TimeoutError, RuntimeError, taskbridge.TaskError) as exc:
            await session.log(f"ZIP recovery ended ({type(exc).__name__})")
        findings = await audit(session, session.workdir, [check])
        if not findings:
            await session.log("Delivery ZIP recovered: " + target)
            return summary
    failures = await audit(session, session.workdir, [pack])
    if failures:
        await session.log("Staging failed: " + failures[0][:500])
    findings = await audit(session, session.workdir, [check])
    if not findings:
        await session.log("Delivery ZIP verified after staging: " + target)
        return summary + "\nArchive verified after recovery. Check completeness."
    await session.log("Delivery ZIP unresolved: " + findings[0][:500])
    return summary + "\nDelivery issue: " + findings[0]


async def solve(session):
    if not (TAKEOFF.search(session.instruction) and DRAWING.search(session.instruction)):
        paths = set(re.findall(r"(?<![\w./-])(?:/[\w.-]+)*/submission\.zip\b", session.instruction))
        if len(paths) == 1:
            target = Path(paths.pop())
            if target.is_relative_to(session.workdir) and ".." not in target.parts:
                return await solve_archive(session, str(target))
        return await pi_starter.solve(session)

    scratch = "/tmp/ple-takeoff-" + secrets.token_hex(8)
    for name in ["audit_takeoff.py", "coverage_check.py"]:
        await session.write_file(f"{scratch}/{name}", (HERE / name).read_bytes())

    remaining = session.time_left()
    budget = min(600, 0.15 * remaining) if remaining is not None else 600
    count = None
    if budget >= 30:
        try:
            async with asyncio.timeout(budget):
                report = await pi_starter.solve(session, note=COUNT_NOTE, reserve=30)
            parse_count(report)
            count = report
        except (TimeoutError, ValueError, csv.Error, RuntimeError, taskbridge.TaskError) as exc:
            await session.log(f"Independent count unavailable ({type(exc).__name__})")
        finally:
            session.final_message = ""

    main_note = pi_starter.NOTE.format(workdir=session.workdir) + "\n" + MAIN_NOTE.format(scratch=scratch)
    delivery_check = "python3 -c " + shlex.quote(CHECK_DELIVERY)
    remaining = session.time_left()
    checkpoint_budget = min(600, remaining * 0.15) if remaining is not None else 600
    if checkpoint_budget >= 30:
        try:
            async with asyncio.timeout(checkpoint_budget):
                await pi_starter.solve(session, note=main_note + "\n" + FIRST_PASS.format(scratch=scratch))
        except (TimeoutError, RuntimeError, taskbridge.TaskError) as exc:
            await session.log(f"Early delivery pass ended ({type(exc).__name__})")
        finally:
            session.final_message = ""
        problems = await audit(session, scratch, [delivery_check])
        if problems:
            await session.log("Early delivery check: " + " ".join(problems))
            main_note += "\nFirst recover the missing package: " + " ".join(problems)
        else:
            await session.log("Early delivery file verified")
            main_note += "\nReopen the early delivery and complete it from the sources."
    summary = await pi_starter.solve(session, note=main_note, reserve=600)
    if count is not None:
        await session.write_file(f"{scratch}/coverage.csv", count)
    # Only now expose the independent count. A fresh Pi process handled each pass.
    commands = [delivery_check, "python3 audit_takeoff.py evidence.csv catalog.csv bom.csv"]
    if count is not None:
        commands.append("python3 coverage_check.py coverage.csv evidence.csv")
    findings = await audit(session, scratch, commands)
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
        remaining_findings = await audit(session, scratch, commands)
        if remaining_findings:
            return repaired + "\nFinal audit still needs review: " + "\n".join(remaining_findings)
        return repaired
    except (RuntimeError, taskbridge.TaskError):
        return summary + "\nRepair did not finish; recheck: " + "\n".join(findings)
