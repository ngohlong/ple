import unittest
from unittest.mock import AsyncMock

from pi_starter import Run


class ReplyAccounting(unittest.IsolatedAsyncioTestCase):
  async def test_connection_failure_is_not_a_reply(self):
    session = AsyncMock()
    session.final_message = ""
    run = Run(session, "local")
    error = {"role": "assistant", "stopReason": "error", "errorMessage": "Connection error."}
    for _ in range(7):
      await run.on_event({"type": "message_end", "message": error})
    self.assertEqual(run.replies, 0)
    self.assertEqual(session.final_message, "")
    self.assertEqual(session.usage.await_count, 7)

  async def test_valid_tool_reply_survives_later_error(self):
    session = AsyncMock()
    run = Run(session, "local")
    for reason in ("toolUse", "error"):
      await run.on_event({"type": "message_end",
                          "message": {"role": "assistant", "stopReason": reason}})
    self.assertEqual(run.replies, 1)
