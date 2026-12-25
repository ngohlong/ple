import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import pi_starter
import taskbridge


def session(left=3600):
  s = AsyncMock()
  s.workdir, s.instruction, s.final_message, s.mcp_servers = "/w", "do it", "", []
  s.time_left = MagicMock(return_value=left)
  return s


class ResumeAfterTruncation(unittest.IsolatedAsyncioTestCase):
  async def run_solve(self, reasons, s=None, stopped=False, model="local", **kwargs):
    calls, reasons, empty = [], iter(reasons), ("empty",)

    async def fake(argv, session, *, stdin, on_line, **_):
      calls.append((list(argv), stdin.decode()))
      reason = next(reasons)
      if reason is None:  # pi died without an event
        return taskbridge.Finished(1, "", False)
      message = {"role": "assistant", "stopReason": reason,
                 "content": [{"type": "text", "text": "" if reason in empty else f"reply {len(calls)}"}]}
      if reason == "empty":
        message["stopReason"] = "stop"
      await on_line(json.dumps({"type": "message_end", "message": message}).encode())
      return taskbridge.Finished(0, "", stopped)

    def configure(agent_dir, *_):
      (agent_dir / "models.json").write_text(json.dumps({"providers": {"model": {}}}))
      return "model", model

    relay = MagicMock()
    relay.return_value.__aenter__ = AsyncMock(return_value=MagicMock(env=dict))
    relay.return_value.__aexit__ = AsyncMock(return_value=None)
    with patch.object(taskbridge, "run_process", fake), \
        patch.object(taskbridge, "Relay", relay), \
        patch.object(pi_starter, "configure", side_effect=configure):
      return await pi_starter.solve(s or session(), **kwargs), calls

  async def test_truncated_reply_resumes_same_session(self):
    result, calls = await self.run_solve(["length", "stop"])
    self.assertEqual(result, "reply 2")
    first, second = calls
    self.assertEqual((first[1], second[1]), ("do it", pi_starter.RESUME))
    self.assertNotIn("--continue", first[0])
    self.assertIn("--continue", second[0])
    where = first[0].index("--session-dir") + 1
    self.assertEqual(first[0][where], second[0][where])
    self.assertEqual(second[0][second[0].index("--thinking") + 1], "medium")

  def test_failed_catalog_probe_does_not_downgrade_the_model(self):
    for model in ("qwen4-35b-a3b", "gemma-4-26b", "claude-opus-5-5"):
      with tempfile.TemporaryDirectory() as tmp, \
          patch.dict(os.environ, {"MODEL_NAME": model, "MODEL_BASE_URL": "http://m/v1"}, clear=True), \
          patch.object(pi_starter.subprocess, "run", side_effect=subprocess.TimeoutExpired("pi", 30)):
        name, _ = pi_starter.configure(pathlib.Path(tmp), MagicMock(), session(), {})
        entry = json.loads((pathlib.Path(tmp) / "models.json").read_text())["providers"][name]
      if model.startswith("claude"):
        self.assertNotIn("models", entry)
      else:
        self.assertEqual((entry["models"][0]["input"], entry["models"][0]["maxTokens"]), (["text", "image"], 32768))

  async def test_low_thinking_is_not_raised(self):
    for model in ("local", "gemini-4-neon"):
      _, calls = await self.run_solve(["length", "stop"], thinking="low", model=model)
      self.assertEqual(calls[1][0][calls[1][0].index("--thinking") + 1], "low")

  async def test_switched_models_resume_without_thinking_until_a_reply_is_empty(self):
    for model in ("gemma-4-26b", "qwen4-35b-a3b"):
      _, calls = await self.run_solve(["length", "empty", "stop"], model=model)
      levels = [c[0][c[0].index("--thinking") + 1] for c in calls]
      self.assertEqual(levels, [pi_starter.THINKING, "off", pi_starter.THINKING])
      for extra in ({"thinking": "low"}, {"tools": False}):
        _, calls = await self.run_solve(["stop"], model=model, **extra)
        self.assertEqual(calls[0][0][calls[0][0].index("--thinking") + 1], "off")

  async def test_resumes_are_bounded(self):
    _, calls = await self.run_solve(["length"] * 10)
    self.assertEqual(len(calls), pi_starter.MAX_RESUMES + 1)
    self.assertEqual(calls[-1][0].count("--continue"), 1)

  async def test_failed_resume_keeps_last_valid_reply(self):
    for reason in ("error", None):
      result, calls = await self.run_solve(["length", reason])
      self.assertEqual((result, len(calls)), ("reply 1", 2))

  async def test_empty_reply_is_retried_once(self):
    result, calls = await self.run_solve(["empty", "stop"])
    self.assertEqual((result, len(calls)), ("reply 2", 2))
    self.assertEqual(calls[1][1], pi_starter.FINISH)
    self.assertIn("--continue", calls[1][0])
    self.assertEqual(calls[1][0][calls[1][0].index("--thinking") + 1], pi_starter.THINKING)
    result, calls = await self.run_solve(["empty", "empty", "stop"])
    self.assertEqual((result, len(calls)), ("(pi stopped without a final message)", 2))

  async def test_empty_reply_after_truncation_keeps_one_continue(self):
    _, calls = await self.run_solve(["empty", "length", "stop"])
    self.assertEqual([c[1] for c in calls[1:]], [pi_starter.FINISH, pi_starter.RESUME])
    self.assertEqual(calls[2][0].count("--continue"), 1)
    self.assertEqual(calls[2][0][calls[2][0].index("--thinking") + 1], "medium")

  async def test_failed_tool_call_logs_sizes_only(self):
    s = session()
    run = pi_starter.Run(s, "m")
    await run.on_event({"type": "tool_execution_start", "toolCallId": "1",
                        "toolName": "write", "args": {"text": "x" * 500}})
    await run.on_event({"type": "tool_execution_end", "toolCallId": "1",
                        "toolName": "write", "isError": True})
    self.assertEqual(s.log.await_args.args[0], 'pi: write failed; argument sizes {"text": 500}')

  async def test_no_resume_when_finished_writing_or_out_of_time(self):
    for reasons, s, extra in [
        (["stop"], None, {}),
        (["length"], None, {"tools": False}),
        (["empty"], None, {"tools": False}),
        (["empty"], session(left=100), {}),
        (["length"], session(left=100), {}),
        (["length"], None, {"stopped": True}),
    ]:
      _, calls = await self.run_solve(reasons, s, **extra)
      self.assertEqual(len(calls), 1)


class ModelConfiguration(unittest.TestCase):
  def test_models_get_their_own_settings(self):
    for model, switch, images, reserve in (
        ("gemma-4-26b", True, True, 32768),
        ("qwen4-35b-a3b", True, True, 32768),
        ("gemini-4-neon", False, True, 65536),
        ("gemini-helium", False, True, 65536),
        ("gpt-oss-120b", False, False, None),
    ):
      with tempfile.TemporaryDirectory() as tmp, \
          patch.dict(os.environ, {"MODEL_NAME": model, "MODEL_BASE_URL": "http://m/v1"}, clear=True), \
          patch.object(pi_starter, "in_catalog", return_value=False):
        pi_starter.configure(pathlib.Path(tmp), MagicMock(), session(), {})
        entry = json.loads((pathlib.Path(tmp) / "models.json").read_text())["providers"]["model"]["models"][0]
        settings = json.loads((pathlib.Path(tmp) / "settings.json").read_text())
      self.assertEqual("compat" in entry, switch)
      self.assertEqual("image" in entry["input"], images)
      self.assertEqual(settings.get("compaction", {}).get("reserveTokens"), reserve)


if __name__ == "__main__":
  unittest.main()
