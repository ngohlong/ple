import csv
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import harness
from test_members import Session

COLUMNS = ["id", "document", "clause", "requirement", "value"]
BRIEF = "6. `constraint_register.csv` — columns `id, document, clause, requirement, value`: cite each clause."


def package(path, rows, header=COLUMNS, extra=("plan.csv",)):
    text = io.StringIO()
    csv.writer(text).writerows([header, *rows])
    with ZipFile(path, "w") as archive:
        archive.writestr("constraint_register.csv", text.getvalue())
        for name in extra:
            archive.writestr(name, "x")


def rows(count, width=5):
    return [[str(i), "Spec, Rev 3", f"3.{i}", "limit", "4"][:width] for i in range(count)]


class RegisterReview(unittest.IsolatedAsyncioTestCase):
    async def review(self, before, candidate, brief=BRIEF):
        """Return the member rows after a review in which the agent writes `candidate`."""
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            session.instruction, session.final_message = brief, "summary"
            target = Path(folder) / "submission.zip"
            package(target, **before)
            calls = []

            async def fake(s, instruction="", **kwargs):
                calls.append(instruction)
                s.final_message = "register done"
                if candidate:
                    package(Path(folder) / "register.zip", **candidate)

            with patch.object(harness.pi_starter, "solve", fake):
                await harness.complete_register(session, folder, str(target), [])
            self.assertEqual(session.final_message, "summary")
            with ZipFile(target) as archive:
                table = list(csv.reader(io.StringIO(archive.read("constraint_register.csv").decode())))
            return len(table) - 1, table[0], calls

    async def test_longer_register_replaces_the_original(self):
        count, _, _ = await self.review(dict(rows=rows(8)), dict(rows=rows(30)))
        self.assertEqual(count, 30)

    async def test_wrong_header_is_reported_and_repaired(self):
        bad = dict(rows=rows(7, 4), header=["Constraint", "Limit", "Source", "Status"])
        count, header, calls = await self.review(bad, dict(rows=rows(7)))
        self.assertIn("missing columns id, document, clause, requirement, value", calls[0])
        self.assertEqual((count, header), (7, COLUMNS))

    async def test_worse_candidates_are_rejected(self):
        for candidate in (None, dict(rows=rows(1)), dict(rows=rows(30), extra=()),
                          dict(rows=rows(30) + [["1", "a", "b", "c", "d", "e", "f"]])):
            count, _, _ = await self.review(dict(rows=rows(8)), candidate)
            self.assertEqual(count, 8)

    async def test_briefs_without_a_sourced_register_are_skipped(self):
        _, _, calls = await self.review(dict(rows=rows(8)), None, brief="Close item 51 on the register.")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
