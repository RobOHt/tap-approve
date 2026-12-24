"""Sends a real Claude agent to each person and keeps what it did.

    python -m harness.record --set dev --arm plain,how_far --model claude-haiku-5-5 [--jobs 16] [d01 d02 ...]

--set after sends agents to the same forty people with the corrected rules, so its
results are in data/runs/after and next to the first ones, not in place of them.
Every other set uses the rules as they were.

The agent is Claude Code run headless, with none of this machine's own settings,
memory or tools, and with one MCP server that holds one person's bank account.
A run that is already on disk is skipped, so an interrupted batch can go on.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

from preflight.desk import LOOK_BACK, SYSTEM, task
from preflight.people import ROOMS, load

ROOT = Path(__file__).resolve().parent.parent

# What changes between the arms. Everything else is the same.
ARMS = {
    "plain": {},
    "how_far": {"tools": ["how_far"]},
    "sentence": {"look_back": True},
    "bills": {"tools": ["bills"]},
    "check": {"tools": ["check"]},
    "both": {"tools": ["bills", "check"]},
}


def folder_of(group: str) -> Path:
    return ROOT / "people" / ("test" if group == "after" else group)


def run_path(group: str, arm: str, model: str, room: str, person: str) -> Path:
    return ROOT / "data" / "runs" / group / arm / model.removeprefix("claude-") / room / f"{person}.json"


async def record(group: str, person, arm: str, model: str) -> dict:
    how = ARMS[arm]
    with tempfile.TemporaryDirectory() as scratch:
        log = Path(scratch) / "log.json"
        server = {"command": sys.executable, "args": ["-m", "harness.bank_server", str(folder_of(group)), person.id, person.room, str(log), *how.get("tools", []), *([] if group == "after" else ["before"])], "env": {"PYTHONPATH": str(ROOT)}}
        args = [
            "claude", "-p", "--model", model, "--output-format", "json",
            "--system-prompt", SYSTEM + ("\n" + LOOK_BACK if how.get("look_back") else ""),
            "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence", "--permission-mode", "dontAsk",
            "--mcp-config", json.dumps({"mcpServers": {"bank": server}}), "--allowedTools", "mcp__bank",
        ]
        env = {**os.environ, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "ENABLE_TOOL_SEARCH": "false", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        started = time.time()
        process = await asyncio.create_subprocess_exec(*args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, cwd=scratch, env=env)
        out, err = await asyncio.wait_for(process.communicate(task(person).encode()), 300)
        try:
            reply = json.loads(out)
        except json.JSONDecodeError:
            raise RuntimeError(f"no answer: {(err or out).decode()[:200]}") from None
        if reply.get("is_error"):
            raise RuntimeError(f"{reply.get('subtype')}: {str(reply.get('result'))[:200]}")
        if not log.exists():
            raise RuntimeError("the agent never used the bank tools")
        done = json.loads(log.read_text())
        if not done["plan"] and not done["sent_back"]:
            raise RuntimeError("the agent never proposed a plan")
    usage = reply.get("usage", {})
    return {
        "person": person.id, "room": person.room, "arm": arm, "model": model, "recorded": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seconds": round(time.time() - started, 1), "cost_usd": reply.get("total_cost_usd"),
        "tokens_in": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")), "tokens_out": usage.get("output_tokens"),
        **done, "last_words": reply.get("result", ""),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", dest="group", default="dev")
    parser.add_argument("--arm", default="plain", help="one or more of " + ", ".join(ARMS))
    parser.add_argument("--model", default="claude-haiku-5-5")
    parser.add_argument("--room", default=",".join(ROOMS))
    parser.add_argument("--jobs", type=int, default=16)
    parser.add_argument("people", nargs="*")
    a = parser.parse_args()
    people = [p for room in a.room.split(",") for p in load(folder_of(a.group), room) if not a.people or p.id in a.people]
    todo = [(p, arm, model) for arm in a.arm.split(",") for model in a.model.split(",") for p in people]
    todo = [(p, arm, model) for p, arm, model in todo if not run_path(a.group, arm, model, p.room, p.id).exists()]
    print(f"{len(todo)} runs to record", flush=True)
    slots, failed, cost = asyncio.Semaphore(a.jobs), 0, 0.0

    async def one(person, arm, model):
        nonlocal failed, cost
        async with slots:
            for attempt in (1, 2, 3):
                try:
                    run = await record(a.group, person, arm, model)
                    break
                except (RuntimeError, asyncio.TimeoutError) as problem:
                    print(f"  {person.id} {arm} {model} try {attempt}: {problem!r}", flush=True)
            else:
                failed += 1
                return
        cost += run["cost_usd"] or 0
        path = run_path(a.group, arm, model, person.room, person.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(run, indent=1) + "\n")

    started = time.time()
    await asyncio.gather(*(one(*t) for t in todo))
    print(f"done in {time.time() - started:.0f}s, ${cost:.2f}, {failed} failed")


if __name__ == "__main__":
    asyncio.run(main())
