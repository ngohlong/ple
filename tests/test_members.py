import importlib.util
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import harness
import render_members


class Session:
    instruction = """For P in {A, B, C}
1. `plan_P.dxf`
2. `calc_P.xlsx`
3. `register.csv` columns `document,clause,requirement`
4. `design_basis.md`"""
    final_message = ""

    def __init__(self, folder):
        self.workdir = folder
        self.events = []

    def time_left(self):
        return 5000

    async def log(self, event):
        self.events.append(event)

    async def write_file(self, name, data):
        path = Path(name)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())

    async def exec(self, command, timeout_sec=120):
        run = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=timeout_sec)
        return dict(exit_code=run.returncode, output=run.stdout + run.stderr)


class ArchiveRecovery(unittest.TestCase):
    def test_writers_receive_late_excerpts(self):
        evidence = harness.Evidence(None)
        for i in range(80):
            evidence.remember(f"source {i} ".ljust(160, "."), f"text {i} ".ljust(2400, "x"))
        context, sent = evidence.context()
        self.assertLessEqual(len(context), 160000)
        self.assertEqual(sent, sum(f"source {i} " in context for i in range(80)))
        self.assertGreater(sent, 60)
        self.assertTrue(all(context.count(f"text {i} ".ljust(2400, "x")) for i in (0, 5, 78, 79)))

    def test_empty_target_requires_complete_staging(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "submission.zip"
            target.touch()
            ready = Path(folder) / "ready"
            ready.mkdir()
            (ready / "plan.dxf").write_bytes(b"plan")
            command = [sys.executable, "-c", harness.PACK_READY, str(ready), str(target),
                       "plan.dxf", "calc.xlsx"]
            partial = subprocess.run(command, capture_output=True, text=True)
            self.assertIn('Incomplete staging for empty ZIP', partial.stderr)
            self.assertEqual(target.read_bytes(), b"")
            (ready / "calc.xlsx").write_bytes(b"calc")
            subprocess.run(command, check=True)
            with ZipFile(target) as archive:
                self.assertEqual(archive.read("plan.dxf"), b"plan")
                self.assertEqual(archive.read("calc.xlsx"), b"calc")


class WriterSource(unittest.TestCase):
    def test_fences(self):
        for reply in ["x=1", "```python\nx=1", "Here:\n```Python3\r\nx=1\r\n```\nDone"]:
            self.assertEqual(harness.writer_source(reply), "x=1\n")

    def test_reject(self):
        for reply in ["", "(pi stopped without a final message)", "```python\nx=(", "# todo", "return 1"]:
            with self.assertRaises(ValueError):
                harness.writer_source(reply)


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("ezdxf", "openpyxl")), "needs ezdxf and openpyxl")
class Members(unittest.IsolatedAsyncioTestCase):
    async def test_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            target = Path(folder) / "submission.zip"
            attempts = []

            async def fake(s, instruction="", tools=True, **kwargs):
                if instruction.startswith("Your sole"):
                    return "Here is the register\ndocument,clause,requirement\nD,1,Example"
                if isinstance(s, harness.Evidence):
                    await s.exec("echo source-example")
                    raise TimeoutError
                if tools:
                    raise TimeoutError
                self.assertIn("source-example", instruction)
                attempts.append(1)
                if len(attempts) == 1:
                    return "(pi stopped without a final message)"
                if len(attempts) == 2:
                    return "raise ValueError('bad script')"
                if len(attempts) == 3:
                    self.assertIn("bad script", instruction)
                    return """```python
from render_members import drawing
for label in 'ABC':
    drawing('plan_'+label+'.dxf',[('notes',0,1,2,label)],[('roof',1,2,3,4)])"""
                self.assertIn("Also write ['design_basis.md']", instruction)
                return """from render_members import workbook, READY
(READY / 'design_basis.md').write_text('Synthetic example for A, B, C')
for label in 'ABC':
    workbook('calc_'+label+'.xlsx',{'Cost':[['name','cost'],[label,42]]})"""

            scratch = Path("/tmp/ple-output-" + Path(folder).name)
            self.addCleanup(shutil.rmtree, scratch, True)
            with patch.object(harness.secrets, "token_hex", return_value=Path(folder).name), \
                 patch.object(harness.pi_starter, "solve", fake):
                await harness.solve_archive(session, str(target))
            self.assertEqual(len(attempts), 4)
            self.assertTrue(any("rejected before execution" in e for e in session.events))
            self.assertFalse(any("SyntaxError" in e for e in session.events))
            with ZipFile(target) as archive:
                self.assertEqual(len(archive.namelist()), 8)
                self.assertIn(b"Synthetic", archive.read("design_basis.md"))
                self.assertIsNone(archive.testzip())
                self.assertIn(b"D,1,Example", archive.read("register.csv"))

    def test_atomic(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(render_members, "READY", Path(folder)):
            render_members.workbook("a.xlsx", {"Test": [[1]]})
            before = (Path(folder) / "a.xlsx").read_bytes()
            with self.assertRaises(ValueError):
                render_members.workbook("a.xlsx", {"Test": [[float("nan")]]})
            self.assertEqual(before, (Path(folder) / "a.xlsx").read_bytes())
            with self.assertRaises(ValueError):
                render_members.drawing("bad.dxf", [], [("L", 1, 2, -2, 4)])
            self.assertFalse((Path(folder) / "bad.dxf").exists())

@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("ezdxf", "openpyxl")), "needs ezdxf and openpyxl")
class Review(unittest.IsolatedAsyncioTestCase):
    async def test_candidate(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(render_members, "READY", Path(folder)):
            session = Session(folder)
            target = Path(folder) / "output.zip"
            names = ["plan_X.dxf", "calc_X.xlsx"]
            render_members.drawing(names[0], [("schedule", 1, 1, 1, "PLANT COC 3")], [])
            def build(path, rows):
                render_members.workbook(names[1], {"Water": [["Key","Value"], *rows]})
                with ZipFile(path, "w") as z:
                    for name in names:
                        z.write(Path(folder) / name, name)
            build(target, [["CyclesOfConcentration", 4]])

            async def add_duplicate(*args, **kwargs):
                candidate = Path(folder) / "candidate.zip"
                shutil.copyfile(target, candidate)
                with ZipFile(candidate, "a") as z:
                    z.write(Path(folder) / names[1], "backup_X.xlsx")

            before = target.read_bytes()
            with patch.object(harness.pi_starter, "solve", add_duplicate):
                await harness.review_package(session, folder, str(target), names, "review")
            self.assertEqual(target.read_bytes(), before)

            for rows, accept in [([["Other", 9]], False), ([["CyclesOfConcentration", 3]], True)]:
                before = target.read_bytes()
                async def fix(*args, **kwargs):
                    build(Path(folder) / "candidate.zip", rows)
                with patch.object(harness.pi_starter, "solve", fix):
                    await harness.review_package(session, folder, str(target), names, "review")
                self.assertEqual(before != target.read_bytes(), accept)


class RecoveryBudget(unittest.IsolatedAsyncioTestCase):
    async def test_repair_uses_lower_effort_after_missing_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            session.instruction = "Create submission.zip containing the calculation."
            target = Path(folder) / "submission.zip"
            calls = []

            async def solve(session, **kwargs):
                calls.append(kwargs)
                if len(calls) == 1:
                    return "(pi stopped without a final message)"
                with ZipFile(target, "w") as archive:
                    archive.writestr("calculation.csv", "value\n12\n")
                return "Recovered"

            scratch = Path("/tmp/ple-output-" + Path(folder).name)
            self.addCleanup(shutil.rmtree, scratch, True)
            with patch.object(harness.secrets, "token_hex", return_value=Path(folder).name), \
                 patch.object(harness.pi_starter, "solve", solve):
                result = await harness.solve_archive(session, str(target))
            self.assertEqual(result, "Recovered")
            self.assertEqual(len(calls), 2)
            self.assertNotIn("thinking", calls[0])
            self.assertEqual(calls[1]["thinking"], "low")
            self.assertIn("Missing deliverable", calls[1]["instruction"])
