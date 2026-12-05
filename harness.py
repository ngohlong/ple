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
In {scratch}, also save three small UTF-8 CSVs for checking:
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
    summary = await pi_starter.solve(session, note=main_note, reserve=600)
    if count is not None:
        await session.write_file(f"{scratch}/coverage.csv", count)
    # Only now expose the independent count. A fresh Pi process handled each pass.
    commands = ["python3 audit_takeoff.py evidence.csv catalog.csv bom.csv"]
    if count is not None:
        commands.append("python3 coverage_check.py coverage.csv evidence.csv")
    findings = await audit(session, scratch, commands)
    if not findings:
        await session.log("Primary audit passed; independent count " + ("passed" if count is not None else "unavailable"))
        return summary
    await session.log(f"Takeoff audit reported {len(findings)} failed check(s)")
    if session.time_left() is not None and session.time_left() < 60:
        return summary + "\nAudit still needs review: " + "\n".join(findings)

    repair = (session.instruction + "\n\nA first pass saved deliverables. Inspect those files. "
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
