"""Derive the answer from the sources first, then compare it with the delivery."""
import asyncio
import secrets
import shlex

import pi_starter
import taskbridge

MIN_LEFT = 600

DERIVE_NOTE = """You are an independent engineer. Another engineer will prepare the deliverables
later and will not see your reply until then. Do not create or change deliverables, project
files or records in any application, and do not send messages. Keep scripts in {scratch}.
Work from the primary sources:
1. List each decision, value and statement that the brief asks for.
2. Find every record that bears on it: criteria, drawings, logs, calculations, letters, data
files and earlier revisions. Open them. Do not rely on a summary or on a file name.
3. For each controlling value, give the document, the clause or page, and the unit. Say where
two records disagree and which one governs, and why.
4. Test the premises. Check that the condition a document assumes is the condition that the
other records show, that its inputs come from the revision in force, and that a limit or test
result applies to the item it is used for.
5. Say which records the decision needs but the files do not hold. Do not fill a gap with an
assumption.
6. Recompute calculated values with a script. Check each result against its limit and against
physical sense.
Then state the decision that the evidence supports, and what stays open and who must settle it.
Reply with numbered findings, the most consequential first, each with its source. Use at most
1500 words."""

REVISE_NOTE = """You are the checking engineer for work that is already delivered. Improve it in
place. Keep correct content. Edit a copy, check that it opens, then move it over the original.
Keep scripts in {scratch}. Do not repeat a message, post or record that already exists in an
application; correct the existing one if it is wrong."""

REVISE = """{brief}

---
The brief above has been worked on. This is the engineer's closing message:
{summary}

An independent engineer read the same sources without seeing that work and found:
{findings}

Neither side is automatically right. Do this:
1. Reopen each deliverable as delivered, not from memory.
2. Where the two sides differ on a decision, a value or a source, open the primary record and
decide from it. If the conclusion changes, correct every statement that depends on it.
3. Add each finding that the brief needs and the deliverable omits, with its source. Name
conflicts between records and missing records plainly.
4. List the binding requirements and limits. Recompute each one from the delivered files with a
script, for every item and every case. Correct each violation and check again.
5. Run every check, validator or command that the brief names on the final files. Treat each
reported error as a defect to fix. Do not explain it away.
6. Confirm the file names, locations and formats that the brief requires.
Finish with a short summary of what is delivered and where, and what stays open."""

# Runs in the task container. "save" keeps the files made since the marker that the brief
# names or that sit in an output folder. "check" puts them back if one is lost or damaged.
KEEP = r'''import json, os, shutil, sys
from pathlib import Path
from zipfile import ZipFile, BadZipFile

mode, store = sys.argv[1], Path(sys.argv[2])
manifest, brief = store / "manifest.json", (store / "brief.txt").read_text()
SKIP = {"proc", "sys", "dev", "tmp", "run", "usr", "var", "etc", "root", "boot"}
PACKED = {".zip", ".docx", ".xlsx", ".pptx", ".xlsm"}


def members(path):
    if path.suffix.lower() not in PACKED:
        return []
    with ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise BadZipFile(path)
        return [i.filename for i in archive.infolist() if i.file_size] if path.suffix.lower() == ".zip" else []


if mode == "save":
    since, kept = (store / "marker").stat().st_mtime, {}
    root = sys.argv[3] if len(sys.argv) > 3 else "/"
    for top, dirs, files in os.walk(root):
        if top == "/":
            dirs[:] = [d for d in dirs if d not in SKIP]
        dirs[:] = [d for d in dirs if not d.startswith((".", "__")) and d != "node_modules"]
        for name in files:
            path = Path(top, name)
            try:
                info = path.lstat()
                wanted = name in brief or {"output", "outputs", "deliverables"} & set(path.parts)
                if path.is_symlink() or not wanted or max(info.st_mtime, info.st_ctime) < since or not 0 < info.st_size < 2e8:
                    continue
                inside = members(path)
                copy = store / str(len(kept))
                shutil.copy2(path, copy)
                kept[str(path)] = [copy.name, inside]
            except (OSError, BadZipFile):
                continue
    manifest.write_text(json.dumps(kept))
    print(len(kept), "files kept:", ", ".join(list(kept)[:12]))
    sys.exit()

kept, bad = json.loads(manifest.read_text()), []
for name, (copy, inside) in kept.items():
    path = Path(name)
    try:
        if not path.is_file() or not path.stat().st_size or not set(inside) <= set(members(path)):
            bad.append(name)
    except (OSError, BadZipFile):
        bad.append(name)
if mode == "restore" or bad:
    for name, (copy, _) in kept.items():
        Path(name).parent.mkdir(parents=True, exist_ok=True)
        part = Path(name + ".restore")
        shutil.copy2(store / copy, part)
        part.replace(name)
    print("restored", len(kept), "files;", "damaged: " + ", ".join(bad) if bad else "requested")
    sys.exit(3)
print("intact")
'''


def share(session, cap, part):
    """Return a time limit for one pass, or None when too little time is left."""
    left = session.time_left()
    if left is None:
        return cap
    return min(cap, left * part) if left >= MIN_LEFT else None


async def derive(session):
    """Return findings from a session that never sees the deliverables."""
    limit = share(session, 1800, 0.2)
    if limit is None:
        return ""
    scratch = "/tmp/ple-derive-" + secrets.token_hex(8)
    findings = ""
    session.final_message = ""
    try:
        async with asyncio.timeout(limit):
            findings = await pi_starter.solve(session, note=DERIVE_NOTE.format(scratch=scratch), reserve=60)
    except (TimeoutError, RuntimeError, taskbridge.TaskError) as exc:
        await session.log(f"Independent findings unavailable ({type(exc).__name__})")
    finally:
        session.final_message = ""
    if findings.startswith("(pi stopped"):
        findings = ""
    await session.log(f"Independent findings: {len(findings)} characters")
    try:
        await session.exec("rm -rf " + shlex.quote(scratch))
    except taskbridge.TaskError:
        pass
    return findings[:16000]


async def solve(session, deliver):
    """Run `deliver` between an independent derivation and one guarded revision."""
    findings = await derive(session)
    store = "/tmp/ple-keep-" + secrets.token_hex(8)
    keep = shlex.join(["python3", store + "/keep.py"])
    try:
        await session.write_file(store + "/brief.txt", session.instruction)
        await session.write_file(store + "/keep.py", KEEP)
        await session.exec("touch " + shlex.quote(store + "/marker"))
        guarded = True
    except taskbridge.TaskError as exc:
        await session.log(f"Revision guard unavailable ({exc})")
        guarded = False
    summary = await deliver(session)
    limit = share(session, 2700, 0.5)
    if not guarded or limit is None:
        return summary
    try:
        saved = await session.exec(f"{keep} save {shlex.quote(store)}", timeout_sec=120)
    except taskbridge.TaskError as exc:
        saved = {"exit_code": 1, "output": str(exc)}
    await session.log("Before revision: " + str(saved.get("output", ""))[:600])
    if saved.get("exit_code") != 0:
        session.final_message = summary
        return summary
    revised, mode = None, "check"
    session.final_message = ""
    try:
        async with asyncio.timeout(limit):
            revised = await pi_starter.solve(
                session, instruction=REVISE.format(brief=session.instruction, summary=summary[-4000:],
                                                   findings=findings or "(no findings available)"),
                note=pi_starter.NOTE.format(workdir=session.workdir) + "\n"
                + REVISE_NOTE.format(scratch=store + "/work"))
    except (TimeoutError, RuntimeError, taskbridge.TaskError) as exc:
        await session.log(f"Revision interrupted ({type(exc).__name__})")
        mode = "restore"
    if revised is None or revised.startswith("(pi stopped"):
        mode = "restore"
    try:
        result = await session.exec(f"{keep} {mode} {shlex.quote(store)}", timeout_sec=120)
        await session.log("After revision: " + str(result.get("output", ""))[:600])
        kept = result.get("exit_code") == 0
    except taskbridge.TaskError as exc:
        await session.log(f"Revision check failed ({exc})")
        kept = mode == "check"
    session.final_message = revised if kept and revised else summary
    return session.final_message
