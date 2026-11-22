"""Drive a host agent headless through a task set, one research run per task.

resnyn calls no model, so evaluating it means running the agent that does: `claude -p` or
`codex exec`, on the plan that agent is already signed in to. For each task the agent is
started in an empty directory with this resnyn server as its MCP server and is told to
research the question and finish the run. Only the question reaches the agent; a task's
reference answer and gold sources stay here for scoring.

Nothing in this module writes into a run: runs are created by the server the agent
starts. The run a task produced is found afterwards by its question.
"""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from resnyn import config
from resnyn.runs import metrics, store
from resnyn.runs.store import Run, RunError

HOSTS = ("claude", "codex")
SERVER = "resnyn"


def prompt(question: str, playbook: str) -> str:
    """What the headless agent is asked to do for one task."""
    return (
        f"Research the question below with the {SERVER} MCP tools and finish the run. "
        "Nobody is available to answer questions, so make reasonable choices yourself.\n\n"
        f"1. Call start_run with playbook \"{playbook}\" and exactly this question:\n"
        f"{question}\n"
        "2. Follow the playbook that start_run returns.\n"
        "3. Call finish_run. The task counts only once finish_run has succeeded.\n"
    )


def command(host: str, model: str = "") -> list[str]:
    """The argv that starts `host` headless with this resnyn as its MCP server.

    The prompt goes in on stdin. The server is this interpreter's resnyn, pointed at the
    runs and cache directories in use here, so the runs land where `resnyn eval` reads.
    """
    args = ["-m", "resnyn"]
    # Absolute, because the agent (and so the server) starts in a scratch directory.
    env = {"RESNYN_RUNS_DIR": str(store.runs_dir().resolve()),
           "RESNYN_CACHE_DIR": str(Path(config.CACHE_DIR).expanduser().resolve())}
    if model:
        # The client announces its name, not its model; the server stores this label in
        # the manifest so `resnyn eval --by host` can tell two models of one agent apart.
        env["RESNYN_HOST_MODEL"] = model
    if host == "claude":
        servers = {SERVER: {"command": sys.executable, "args": args, "env": env}}
        # Without --strict-mcp-config a second resnyn from the user's own settings could
        # take the calls. Tools outside the allow list are refused, not prompted for.
        argv = ["claude", "-p", "--mcp-config", json.dumps({"mcpServers": servers}),
                "--strict-mcp-config", "--no-session-persistence",
                "--allowedTools", f"mcp__{SERVER},WebSearch,WebFetch"]
        return argv + (["--model", model] if model else [])
    if host == "codex":
        # -c values are TOML; a JSON string or array of strings is the same in both.
        table = "{" + ", ".join(f"{k} = {json.dumps(v)}" for k, v in env.items()) + "}"
        argv = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "read-only",
                "-c", f"mcp_servers.{SERVER}.command={json.dumps(sys.executable)}",
                "-c", f"mcp_servers.{SERVER}.args={json.dumps(args)}",
                "-c", f"mcp_servers.{SERVER}.env={table}"]
        return argv + (["--model", model] if model else []) + ["-"]
    raise RunError(f"unknown host {host!r}; choose from {', '.join(HOSTS)}")


def run_task(task: dict[str, Any], host: str, playbook: str, timeout: float,
             model: str = "") -> dict[str, Any]:
    """Run the host agent on one task and find the run it produced.

    Returns {"task", "run_id" (None when the agent started no run for this question),
    "status" (the run's, or "no run"), "seconds", "exit" (None on timeout), "error"
    (the end of the agent's stderr when it failed)}.
    """
    argv = command(host, model)
    before = _run_ids()
    started = time.monotonic()
    exit_code: int | None = None
    error = ""
    with tempfile.TemporaryDirectory(prefix="resnyn-bench-") as workdir:
        try:
            exit_code, output = _spawn(argv, prompt(str(task["question"]), playbook),
                                       workdir, timeout)
            if exit_code:
                error = output.strip()[-300:]
        except subprocess.TimeoutExpired:
            error = f"timed out after {timeout:g} s"
        except FileNotFoundError as exc:
            raise RunError(f"{argv[0]} is not on PATH; install it and sign in first") from exc
    result = {"task": task["id"], "run_id": None, "status": "no run",
              "seconds": round(time.monotonic() - started, 1), "exit": exit_code, "error": error}
    # Newest first: an agent that restarted its run leaves the abandoned one behind.
    for run_id in sorted(_run_ids() - before, reverse=True):
        run = Run.open(run_id)
        if metrics.task_for(run, [task]):
            return {**result, "run_id": run_id, "status": run.manifest["status"]}
    return result


def _spawn(argv: list[str], stdin: str, cwd: str, timeout: float) -> tuple[int, str]:
    """Run `argv` to its end and return (exit status, stderr or else stdout).

    Raises subprocess.TimeoutExpired after `timeout` seconds, once the agent is dead.
    """
    # Its own session, so a timeout can kill the agent together with what it started.
    # Killing the agent alone leaves its MCP server and tools holding the output pipes,
    # and reading them would then block for as long as they live.
    process = subprocess.Popen(
        argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, cwd=cwd, start_new_session=True)
    try:
        out, err = process.communicate(stdin, timeout=timeout)
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (AttributeError, OSError):  # no process groups (Windows), or already gone
            process.kill()
        process.communicate()
        raise
    return process.returncode, err or out or ""


def _run_ids() -> set[str]:
    """Ids of every run directory present now."""
    return {path.name for path in store.runs_dir().iterdir()
            if (path / "manifest.json").exists()}
