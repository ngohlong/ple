import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from zipfile import ZipFile

import cross_check
import harness


class Keep(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root, self.store = Path(folder.name, "work"), Path(folder.name, "store")
        for path in (self.root, self.store):
            path.mkdir()
        (self.store / "brief.txt").write_text("Save memo.docx and pack.zip.")
        (self.store / "marker").touch()
        with ZipFile(self.root / "pack.zip", "w") as archive:
            archive.writestr("a.csv", "1")
            archive.writestr("b.csv", "2")
        (self.root / "notes.txt").write_text("scratch")
        self.assertIn("1 files kept", self.run_keep("save", str(self.root)).stdout)

    def run_keep(self, mode, *extra):
        return subprocess.run([sys.executable, "-c", cross_check.KEEP, mode, str(self.store), *extra],
                              capture_output=True, text=True)

    def test_added_member_is_accepted(self):
        with ZipFile(self.root / "pack.zip", "a") as archive:
            archive.writestr("c.csv", "3")
        self.assertEqual(self.run_keep("check").returncode, 0)

    def test_lost_member_missing_and_damaged_files_are_restored(self):
        target = self.root / "pack.zip"
        original = target.read_bytes()

        def drop():
            with ZipFile(target, "w") as archive:
                archive.writestr("a.csv", "1")
        for damage in (drop, target.unlink, lambda: target.write_bytes(b"broken")):
            damage()
            self.assertEqual(self.run_keep("check").returncode, 3)
            self.assertEqual(target.read_bytes(), original)

    def test_interrupted_revision_is_rolled_back(self):
        target = self.root / "pack.zip"
        original = target.read_bytes()
        with ZipFile(target, "a") as archive:
            archive.writestr("half.csv", "?")
        self.assertEqual(self.run_keep("restore").returncode, 3)
        self.assertEqual(target.read_bytes(), original)


class Order(unittest.IsolatedAsyncioTestCase):
    def session(self, left=20000):
        session = AsyncMock()
        session.instruction, session.workdir = "Write memo.docx.", "/work"
        session.time_left = lambda: left
        session.exec.return_value = {"exit_code": 0, "output": "intact"}
        return session

    async def test_findings_reach_only_the_revision(self):
        with patch.object(cross_check.pi_starter, "solve",
                          side_effect=["FINDING", "draft", "revised"]) as solve:
            self.assertEqual(await harness.solve(self.session()), "revised")
        derive, main, revise = solve.await_args_list
        self.assertNotIn("FINDING", str(main))
        self.assertIn("FINDING", revise.kwargs["instruction"])
        self.assertIn("draft", revise.kwargs["instruction"])

    async def test_interrupted_revision_restores_files_and_message(self):
        session = self.session()
        with patch.object(cross_check.pi_starter, "solve", side_effect=["F", "draft", TimeoutError()]):
            self.assertEqual(await harness.solve(session), "draft")
        self.assertEqual(session.final_message, "draft")
        self.assertIn(" restore ", session.exec.await_args.args[0])

    async def test_failed_derivation_still_delivers(self):
        with patch.object(cross_check.pi_starter, "solve", side_effect=[RuntimeError(), "draft", "revised"]):
            self.assertEqual(await harness.solve(self.session()), "revised")

    async def test_short_deadline_runs_only_the_main_pass(self):
        with patch.object(cross_check.pi_starter, "solve", side_effect=["draft"]):
            self.assertEqual(await harness.solve(self.session(300)), "draft")


class Route(unittest.TestCase):
    def test_passing_mention_is_not_a_takeoff(self):
        long = "# Study\n" + "Read the drawing sheets. " * 200 + "Report its take-off and hours."
        self.assertFalse(harness.is_takeoff(long))
        self.assertTrue(harness.is_takeoff("# Device takeoff\n" + long))
        self.assertTrue(harness.is_takeoff("Prepare a takeoff from the drawings."))
