import unittest
from unittest.mock import AsyncMock, patch

import harness


class TakeoffCheckpoint(unittest.IsolatedAsyncioTestCase):
    async def test_checkpoint_defers_ledger_until_main_pass(self):
        session = AsyncMock()
        session.instruction = "Prepare a device takeoff from the drawings."
        session.workdir = "/work"
        session.time_left = lambda: 3600
        session.exec.return_value = {"exit_code": 0}
        with patch.object(harness.pi_starter, "solve",
                          side_effect=[TimeoutError(), "saved", "finished"]) as solve:
            self.assertEqual(await harness.deliver(session), "finished")
        _, checkpoint, main = solve.await_args_list
        self.assertIn("delivery.path", checkpoint.kwargs["note"])
        self.assertIn("absolute path on one line", checkpoint.kwargs["note"])
        self.assertNotIn("evidence.csv", checkpoint.kwargs["note"])
        self.assertEqual(checkpoint.kwargs["thinking"], "low")
        self.assertIn("evidence.csv", main.kwargs["note"])
        self.assertIn("Reopen the early delivery", main.kwargs["note"])
        self.assertNotIn("thinking", main.kwargs)
