import unittest
from unittest.mock import AsyncMock, patch

import harness

from render_members import scenario_issues, scenario_rules


class ScenarioChecks(unittest.TestCase):
    brief = ("| `Weather` | `Load`, `Hours` — at least 3 rows, Hours summing to the year |\n"
             "The table's hours summing to the year within 2 %.")

    def check(self, rows):
        rules = scenario_rules(self.brief)
        self.assertEqual(rules, [('Weather', 3, 0.02)])
        return scenario_issues(iter(rows), *rules[0][1:])

    def test_short_and_overlong(self):
        issues = self.check([['Load', 'Hours'], [1, 5000], [2, 4989], [None, None]])
        self.assertEqual(len(issues), 2)
        self.assertIn('2 rows', issues[0])
        self.assertIn('9989', issues[1])

    def test_calendar_and_rounded_hours(self):
        for total in (365 * 24, 366 * 24, 8760.3):
            self.assertEqual(self.check([['Hours']] + [[total / 3]] * 3), [])

    def test_invalid_hours(self):
        for bad in (None, True, -1, float('nan'), 'unknown'):
            self.assertTrue(self.check([['Load', 'Hours'], [1, bad], [2, 5000], [3, 3760]]))
        self.assertTrue(self.check([['Load'], [1], [2], [3]]))

    def test_no_inferred_annual_limit(self):
        self.assertEqual(scenario_rules('At least 40 rows in the register'), [])
        rules = scenario_rules('| `Summer` | `Hours` — at least 2 rows |')
        self.assertEqual(rules, [('Summer', 2, None)])
        self.assertEqual(scenario_issues(iter([['Hours'], [10], [15]]), 2, None), [])


class ScenarioFeedback(unittest.IsolatedAsyncioTestCase):
    async def test_feedback_before_packaging_without_drawings(self):
        session = AsyncMock()
        session.workdir = "/work"
        session.time_left = lambda: 900
        session.instruction = ("For P in {A, B}\n1. `plan_P.dxf`\n2. `calc_P.xlsx`\n"
                               + ScenarioChecks.brief)
        warning = "calc_A.xlsx / Weather: 2 rows, need at least 3"
        session.exec.side_effect = [
            {"exit_code": 0},  # create staging directory
            {"exit_code": 1, "output": warning},
            {"exit_code": 0},  # package after main pass
        ]
        with patch.object(harness, "seed_register"), patch.object(harness, "build_members"), \
             patch.object(harness, "review_package"), patch.object(harness.pi_starter, "solve") as solve:
            await harness.solve_archive(session, "/work/submission.zip")
        command = session.exec.await_args_list[1].args[0]
        self.assertIn("render_members.py", command)
        self.assertIn("calc_A.xlsx calc_B.xlsx", command)
        self.assertNotIn(".dxf", command)
        self.assertIn(warning, solve.await_args.kwargs["note"])
