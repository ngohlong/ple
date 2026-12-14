"""Route priced takeoffs through a source-only count and a bounded repair pass."""
import asyncio
import csv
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
"""


async def solve_archive(session, target):
    note = pi_starter.NOTE.format(workdir=session.workdir) + (
        f"\nDeliver the requested files in {target}. Save the first source-supported "
        "deliverable there as soon as it is ready. Update the archive atomically as you "
        "complete more work. Reopen it and check the required names and contents before finishing."
    )
    check = "python3 -c " + shlex.quote(ZIP_AUDIT) + " " + shlex.quote(target)
    remaining = session.time_left()
    reserve = min(900, remaining * 0.2) if remaining is not None else 900
    summary = await pi_starter.solve(session, note=note, reserve=reserve)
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
            + findings[0] + "\nInspect existing work and scripts first. Package completed "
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
