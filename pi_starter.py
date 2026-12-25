# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Pi coding agent harness (`@earendil-works/pi-coding-agent`).

Runs one headless Pi session per task. Pi runs in the serve container while the
task's files live in the task container. `task-tools.ts` replaces Pi's built-in
`read`, `write`, `edit`, and `bash` tools with versions that operate on the task
container through `taskbridge.Relay`, and the task's MCP servers are proxied
through the same relay. Pi's agent loop handles model calls, tool execution,
retries, and conversation compaction, returning its last response as the final
message.

The model is configured from the environment variables set by the evaluator in
`models.json` for each task. Claude and Gemini models use their native APIs
under Pi's built-in provider names (`anthropic` and `google`) so Pi's catalog
supplies their limits, thinking support, and image input capabilities. Any other
model uses the OpenAI-compatible `MODEL_BASE_URL` and `MODEL_API_KEY` under a
custom `model` provider with `UNKNOWN_MODEL` limits.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
from typing import Any

import taskbridge

HERE = pathlib.Path(__file__).resolve().parent
# npm ci, from package-lock.json
PI = shutil.which("pi") or str(HERE / "node_modules" / ".bin" / "pi")
# pi's --thinking level: off, minimal, low, medium, high, xhigh or max
THINKING = "max"
# stop pi this long before the deadline (less on short tasks) so its answer
# arrives
STOP_BEFORE_SEC = 90
CATALOG_TIMEOUT_SEC = 30
# Request features the Google Cloud route for Claude refuses. pi leaves them
# out, and the Anthropic API works without them too.
COMPAT = {
    "supportsStrictTools": False,
    "supportsMidConvoEffort": False,
    "supportsMidConvoSystemMessages": False,
    "supportsMidConvoToolChanges": False,
}
# A model pi's catalog does not know gets these limits; tune them for yours.
UNKNOWN_MODEL = {"input": ["text"], "contextWindow": 128000, "maxTokens": 16384}
# Settings by name prefix for models that pi's catalog does not know. Where
# "reasoning" is set, the chat template takes a thinking switch, not an effort
# level, so "low" turns thinking off.
# Pi would send Gemini 4 a token budget, which the gateway rejects with 400, so
# "reasoning" stays unset and the gateway's default level applies. The context is
# kept below the 1M limit because every turn resends it.
GEMINI = {"input": ["text", "image"], "contextWindow": 262144, "maxTokens": 65536}
MODEL_SETTINGS = {
    "gemini-4-": GEMINI,
    "gemini-helium": GEMINI,
    # With thinking off, Gemma can open an empty thought and end its turn without
    # a reply or tool call.
    "gemma-": {
        "input": ["text", "image"],
        "contextWindow": 262144,
        "maxTokens": 32768,
        "reasoning": True,
        "compat": {
            "supportsDeveloperRole": False,
            "thinkingFormat": "chat-template",
            "chatTemplateKwargs": {"enable_thinking": {"$var": "thinking.enabled"}},
        },
    },
    # Pi drops every image for a model without image input, and a 16k reply limit
    # cuts off this model's reasoning before it can call a tool. A 64k reply can
    # outlast a timed pass, so stop at 32k and resume without thinking.
    "qwen4-": {
        "input": ["text", "image"],
        "contextWindow": 262144,
        "maxTokens": 32768,
        "reasoning": True,
        "compat": {
            "supportsDeveloperRole": False,
            "thinkingFormat": "qwen-chat-template",
        },
    },
}
# A reply cut off at the output limit ends pi, so resume the session this often.
MAX_RESUMES = 4
RESUME = (
    "Your last reply was cut off at the output limit. Do not repeat the long"
    " reasoning. If a requested deliverable is missing or empty, create a simple"
    " valid version of it with your next tool call. Then improve it in small"
    " steps. Keep each reply and tool call short."
)
FINISH = (
    "Your last reply was empty. Inspect the work that already exists and do not"
    " repeat actions on external systems. Finish any missing deliverable, then"
    " reply with a short summary of what you delivered and where."
)
NOTE = (
    "You are working on an engineering task. Your tools act on the task's Linux"
    " container, whose working directory is {workdir}; it has no internet"
    " access. Read the whole instruction and the files it points to, put every"
    " deliverable exactly where and in the format the instruction asks, and"
    " check what you wrote. Save a simple valid version of each deliverable"
    " early, then improve it. Move calculations into scripts instead of long"
    " reasoning. Build a file next to its final path, check that it opens and is"
    " not empty, then move it into place. When you are done, reply with a short summary of"
    " what you delivered and where."
)


def provider() -> tuple[str, dict[str, Any]]:
  """Returns the Pi provider name and its `models.json` entry.

  Returns:
    A tuple of `(provider_name, provider_config)`.
  """
  if os.environ.get("ANTHROPIC_BASE_URL"):
    return "anthropic", {
        "baseUrl": os.environ["ANTHROPIC_BASE_URL"],
        "api": "anthropic-messages",
        "apiKey": "$ANTHROPIC_API_KEY",
        "compat": COMPAT,
    }
  if os.environ.get("GOOGLE_GEMINI_BASE_URL"):
    return "google", {
        "baseUrl": os.environ["GOOGLE_GEMINI_BASE_URL"] + "/v1beta",
        "api": "google-generative-ai",
        "apiKey": "$GEMINI_API_KEY",
    }
  return "model", {
      "baseUrl": os.environ["MODEL_BASE_URL"],
      "api": "openai-completions",
      "apiKey": "$MODEL_API_KEY",
  }


def in_catalog(name: str, model: str, env: dict[str, str]) -> bool:
  """Checks whether Pi's built-in model catalog recognizes `model`.

  If the probe hangs beyond `CATALOG_TIMEOUT_SEC` or fails, returns `True` so
  the model keeps the catalog's own limits.

  Args:
    name: Provider name (`anthropic`, `google`, or `model`).
    model: Model identifier string.
    env: Subprocess environment variables for the Pi CLI probe.

  Returns:
    `True` if `(name, model)` appears in `pi --list-models` or the probe fails,
    else `False`.
  """
  try:
    out = subprocess.run(
        [PI, "--offline", "--list-models", model],
        env=env,
        capture_output=True,
        text=True,
        timeout=CATALOG_TIMEOUT_SEC,
        check=False,
    ).stdout
  except (subprocess.TimeoutExpired, OSError):
    # Pi itself rejects a model it does not know. The fallback limits would
    # silently drop images for one that it does know.
    return True
  return any(line.split()[:2] == [name, model] for line in out.splitlines())


def model_settings(model: str) -> dict[str, Any]:
  """Returns the `MODEL_SETTINGS` settings for `model`, or an empty dictionary."""
  return next((v for k, v in MODEL_SETTINGS.items() if model.startswith(k)), {})


def configure(
    agent_dir: pathlib.Path,
    relay: taskbridge.Relay,
    session: taskbridge.Session,
    env: dict[str, str],
) -> tuple[str, str]:
  """Writes Pi's model, settings, and MCP configuration files for a task.

  Args:
    agent_dir: Directory where Pi reads its configuration files.
    relay: Local HTTP relay for the task container and its MCP servers.
    session: Active task session.
    env: Environment dictionary passed to Pi subprocesses.

  Returns:
    A tuple of `(provider_name, model_name)`.
  """
  model = os.environ["MODEL_NAME"]
  name, config = provider()
  models = agent_dir / "models.json"
  # `pi --list-models` reads the provider here
  models.write_text(json.dumps({"providers": {name: config}}))
  if model_settings(model) or not in_catalog(name, model, env):
    config["models"] = [{"id": model, "name": model, **UNKNOWN_MODEL, **model_settings(model)}]
    models.write_text(json.dumps({"providers": {name: config}}))
  settings = {
      "defaultProjectTrust": "never",
      "quietStartup": True,
      "cacheWarming": "off",
      "retry": {"maxRetries": 6, "maxAgentDelayMs": 60000},
  }
  if limit := model_settings(model).get("maxTokens"):
    # Pi limits a compaction summary to a share of this reserve
    settings["compaction"] = {"reserveTokens": limit}
  (agent_dir / "settings.json").write_text(json.dumps(settings))
  servers = {
      s["name"]: {"url": relay.mcp_url(s["name"]), "timeout": 300}
      for s in session.mcp_servers
  }
  (agent_dir / "mcp.json").write_text(json.dumps({"mcpServers": servers}))
  return name, model


class Run:
  """Tracks JSON stream events from a single Pi subprocess run."""

  def __init__(self, session: taskbridge.Session, model: str):
    self.session, self.model, self.replies = session, model, 0
    self.stop_reason, self.has_text, self.args = None, False, {}

  async def on_event(self, event: dict[str, Any]) -> None:
    """Processes a parsed JSON event from Pi, updating final message and usage.

    Args:
      event: Decoded JSON event dictionary from Pi's stdout stream.
    """
    kind, message = event.get("type"), event.get("message") or {}
    if kind == "message_end" and message.get("role") == "assistant":
      self.stop_reason = message.get("stopReason")
      if message.get("stopReason") != "error":
        self.replies += 1
      text = "\n".join(
          b.get("text", "")
          for b in message.get("content") or []
          if b.get("type") == "text"
      )
      self.has_text = bool(text.strip())
      if text.strip() and message.get("stopReason") != "error":
        self.session.final_message = text.strip()
      if message.get("stopReason") == "length":
        await self.session.log("pi: response reached token limit")
      if message.get("stopReason") == "error":
        await self.session.log(
            f"pi: model error: {message.get('errorMessage')}"
        )
      # input_tokens counts cached prompt tokens too
      u = message.get("usage") or {}
      await self.session.usage(
          self.model,
          input_tokens=u.get("input", 0)
          + u.get("cacheRead", 0)
          + u.get("cacheWrite", 0),
          output_tokens=u.get("output", 0),
          cache_read_tokens=u.get("cacheRead", 0),
      )
    elif kind == "tool_execution_start":
      self.args[event.get("toolCallId")] = event.get("args")
      await self.session.log(
          f"pi: {event.get('toolName')} {json.dumps(event.get('args'))[:300]}"
      )
    elif kind == "tool_execution_end":
      args = self.args.pop(event.get("toolCallId"), None)
      # bash reports every nonzero exit as an error, and its output is logged
      if event.get("isError") and event.get("toolName") != "bash":
        sizes = {k: len(str(v)) for k, v in args.items()} if isinstance(args, dict) else None
        await self.session.log(
            f"pi: {event.get('toolName')} failed; argument sizes {json.dumps(sizes)}"
        )
    elif kind == "compaction_end":
      await self.session.log(
          f"pi: compaction_end {event.get('errorMessage') or 'ok'}"[:300]
      )
    elif kind in ("auto_retry_start", "compaction_start"):
      await self.session.log(f"pi: {kind} {json.dumps(event)[:300]}")

  async def on_line(self, line: bytes) -> None:
    """Parses a raw stdout line from Pi as JSON and forwards it to `on_event`.

    Args:
      line: Raw line bytes emitted by Pi.
    """
    try:
      event = json.loads(line)
    except ValueError:
      return
    if isinstance(event, dict):
      await self.on_event(event)


async def solve(session: taskbridge.Session, *, instruction: str | None = None,
                note: str | None = None, reserve: float = STOP_BEFORE_SEC, tools: bool = True,
                thinking: str = THINKING) -> str:
  """Runs Pi on a single task and returns the final response.

  Creates an isolated temporary agent home, configures tools and MCP servers to
  communicate through `taskbridge.Relay`, and feeds the task instruction on
  standard input.

  Args:
    session: Active task session.

  Returns:
    The final message produced by Pi.

  Raises:
    RuntimeError: If Pi exits before the model produces any assistant reply.
  """
  with tempfile.TemporaryDirectory(
      prefix="pi-",
      dir=os.environ.get("HOME") or None,
      ignore_cleanup_errors=True,
  ) as scratch:
    agent_dir, work = (
        pathlib.Path(scratch) / "agent",
        pathlib.Path(scratch) / "work",
    )
    agent_dir.mkdir()
    work.mkdir()
    async with taskbridge.Relay(session) as relay:
      env = relay.env()
      env.update(
          PI_CODING_AGENT_DIR=str(agent_dir),
          PI_OFFLINE="1",
          PI_SKIP_VERSION_CHECK="1",
          PI_TELEMETRY="0",
          NODE_NO_WARNINGS="1",
          TASK_WORKDIR=session.workdir,
      )
      name, model = await asyncio.to_thread(
          configure, agent_dir, relay, session, env
      )
      entry = json.loads((agent_dir / "models.json").read_text())["providers"][name]
      limits = {k: v for k, v in entry.get("models", [{}])[0].items() if k in UNKNOWN_MODEL}
      await session.log(f"Model limits for {model}: {limits or 'from the pi catalog'}")
      level = thinking if tools else "low"
      switch = "reasoning" in model_settings(model)
      if switch and level == "low":
        level = "off"
      argv = [
          PI,
          "--print",
          "--mode",
          "json",
          *(["--session-dir", str(pathlib.Path(scratch) / "sessions")] if tools else ["--no-session"]),
          "-nc",
          "-ns",
          "-np",
          "-na",
          *(["-e", str(HERE / "task-tools.ts")] if tools else ["--no-tools"]),
          "--provider",
          name,
          "--model",
          model,
          "--thinking",
          level,
          "--append-system-prompt",
          NOTE.format(workdir=session.workdir) if note is None else note,
      ]
      run = Run(session, model)
      prompt = session.instruction if instruction is None else instruction
      emptied = False
      for resumes in range(MAX_RESUMES + 1):
        run.stop_reason, run.has_text = None, False
        done = await taskbridge.run_process(
            argv,
            session,
            env=env,
            cwd=str(work),
            on_line=run.on_line,
            stdin=prompt.encode(),
            stop_before_sec=reserve,
            log_prefix="pi: ",
        )
        left = session.time_left()
        await session.log(
            f"pi: exit code={done.code} stopped={done.stopped}"
            f" stop_reason={run.stop_reason} text={run.has_text}"
        )
        truncated = run.stop_reason == "length"
        empty = (run.stop_reason == "stop" and not run.has_text
                 and done.code == 0 and not emptied)
        if (not tools or done.stopped or not (truncated or empty)
            or resumes == MAX_RESUMES or (left is not None and left < reserve + 60)):
          break
        emptied = emptied or empty
        prompt = RESUME if truncated else FINISH
        await session.log(
            f"pi: resuming after {'truncated' if truncated else 'empty'} reply"
            f" ({resumes + 1}/{MAX_RESUMES})"
        )
        if not resumes:
          argv.append("--continue")
        flag = argv.index("--thinking") + 1
        if truncated and switch:
          # pi drops the truncated thought, so thinking again repeats it
          argv[flag] = "off"
        elif truncated and thinking == THINKING:
          argv[flag] = "medium"
        elif empty and argv[flag] == "off":
          argv[flag] = thinking
  if not run.replies:
    raise RuntimeError(
        f"pi exited with {done.code} before the model answered:"
        f" {done.stderr[-2000:]}"
    )
  return session.final_message or "(pi stopped without a final message)"
