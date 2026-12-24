import csv
import importlib.util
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
NAME = "constraint_register.csv"


def rows(count, width=5):
    return [[str(i), "Spec, Rev 3", f"3.{i}", "limit", "4"][:width] for i in range(count)]


def table(content, header=COLUMNS):
    text = io.StringIO()
    csv.writer(text).writerows([header, *content])
    return text.getvalue()


def package(path, members):
    with ZipFile(path, "w") as archive:
        for name, data in members:
            archive.writestr(name, data)


class RegisterReview(unittest.IsolatedAsyncioTestCase):
    async def review(self, before, candidate, brief=BRIEF, damage=None, times=None):
        """Return the delivered members after a review in which the agent writes `candidate`."""
        with tempfile.TemporaryDirectory() as folder:
            session = Session(folder)
            session.instruction, session.final_message = brief, "summary"
            if times:
                left = iter(times)
                session.time_left = lambda: next(left, times[-1])
            target = Path(folder) / "submission.zip"
            package(target, before)
            self.prompts, self.events = [], session.events

            async def fake(s, instruction="", **kwargs):
                self.prompts.append(instruction)
                s.final_message = "register done"
                if candidate:
                    package(Path(folder) / "register.zip", candidate)
                if damage:
                    package(target, damage)

            with patch.object(harness.pi_starter, "solve", fake):
                await harness.complete_register(session, folder, str(target))
            self.assertEqual(session.final_message, "summary")
            with ZipFile(target) as archive:
                return {n: archive.read(n).decode("latin-1") for n in archive.namelist()}

    def count(self, members):
        return len(list(csv.reader(io.StringIO(members[NAME])))) - 1

    async def test_better_register_is_merged_and_other_members_are_kept(self):
        result = await self.review([(NAME, table(rows(8))), ("plan.pdf", "good")],
                                   [(NAME, table(rows(30))), ("plan.pdf", "broken"), ("new.txt", "x")])
        self.assertEqual((self.count(result), result["plan.pdf"], len(result)), (30, "good", 2))

    async def test_wrong_header_is_reported_and_repaired(self):
        bad = table(rows(7, 4), ["Constraint", "Limit", "Source", "Status"])
        result = await self.review([(NAME, bad)], [(NAME, table(rows(7)))])
        self.assertIn("missing columns id, document, clause, requirement, value", self.prompts[0])
        self.assertEqual(self.count(result), 7)

    async def test_worse_candidates_are_rejected(self):
        good = rows(8)
        for bad in (rows(1), good + [good[0]] * 9, good + [["9", "", "", "x", "1"]] * 3,
                    rows(30) + [["1", "a", "b", "c", "d", "e"]],
                    [[str(i), "Other", f"9.{i}", "limit", "4"] for i in range(30)], rows(30)[1:]):
            result = await self.review([(NAME, table(good))], [(NAME, table(bad))])
            self.assertEqual(self.count(result), 8)
        result = await self.review([(NAME, table(good))], [(NAME, table(rows(30))), (NAME, table(good))])
        self.assertEqual(self.count(result), 8)

    async def test_requirement_sharing_a_clause_is_kept(self):
        old = [["1", "A", "1", "pressure", "5"], ["2", "A", "1", "temperature", "6"]]
        new = [old[0], ["2", "B", "2", "flow", "7"], ["3", "C", "3", "speed", "8"]]
        result = await self.review([(NAME, table(old))], [(NAME, table(new))])
        self.assertEqual(self.count(result), 2)
        result = await self.review([(NAME, table(old))], [(NAME, table(old + new[1:]))])
        self.assertEqual(self.count(result), 4)

    async def test_second_register_cannot_hide_a_loss(self):
        other = "device_register.csv"
        result = await self.review([(NAME, table(rows(8))), (other, table(rows(8)))],
                                   [(NAME, table(rows(2))), (other, table(rows(40)))])
        self.assertEqual(self.count(result), 8)
        self.assertEqual(len(result[other].splitlines()), 41)

    async def test_damaged_delivery_is_restored(self):
        for candidate in (None, [(NAME, table(rows(30)))]):
            result = await self.review([(NAME, table(rows(8))), ("plan.pdf", "good")], candidate,
                                       damage=[("plan.pdf", "broken")])
            self.assertEqual((self.count(result), result["plan.pdf"]), (30 if candidate else 8, "good"))

    async def test_time_is_checked_again_before_the_agent_runs(self):
        await self.review([(NAME, table(rows(8)))], None, times=[400, 400, 100])
        self.assertEqual(self.prompts, [])

    async def test_briefs_without_a_sourced_register_are_skipped(self):
        await self.review([(NAME, table(rows(8)))], None, brief="Close item 51 on the register.")
        self.assertEqual(self.prompts, [])

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "needs openpyxl")
    async def test_workbook_register_keeps_other_sheets(self):
        from openpyxl import Workbook

        def book(cost, **sheets):
            stream, work = io.BytesIO(), Workbook()
            work.active.append(["total", cost])
            for title, count in sheets.items():
                sheet = work.create_sheet(title)
                for row in [["Requirements"], COLUMNS, *rows(count)]:
                    sheet.append(row)
            work.save(stream)
            return stream.getvalue()

        for new, expected in ((book(5, Register=20, Codes=3), True), (book(6, Register=20, Codes=3), False),
                              (book(5, Register=40), False), (book(5, Register=40, Codes=1), False)):
            result = await self.review([("specs.xlsx", book(5, Register=8, Codes=3))], [("specs.xlsx", new)])
            self.assertEqual(result["specs.xlsx"] == new.decode("latin-1"), expected)


if __name__ == "__main__":
    unittest.main()
