import importlib.util
import shutil
from pathlib import Path
import subprocess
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
3. `register.csv` columns `document,clause,requirement`"""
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
                    return "raise ValueError('bad script')"
                if len(attempts) == 2:
                    self.assertIn("bad script", instruction)
                    return """from render_members import drawing
for label in 'ABC':
    drawing('plan_'+label+'.dxf',[('notes',0,1,2,label)],[('roof',1,2,3,4)])"""
                return """from render_members import workbook
for label in 'ABC':
    workbook('calc_'+label+'.xlsx',{'Cost':[['name','cost'],[label,42]]})"""

            scratch = Path("/tmp/ple-output-" + Path(folder).name)
            self.addCleanup(shutil.rmtree, scratch, True)
            with patch.object(harness.secrets, "token_hex", return_value=Path(folder).name), \
                 patch.object(harness.pi_starter, "solve", fake):
                await harness.solve_archive(session, str(target))
            self.assertEqual(len(attempts), 3)
            with ZipFile(target) as archive:
                self.assertEqual(len(archive.namelist()), 7)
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
