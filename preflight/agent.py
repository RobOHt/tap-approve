"""The live agent on the page. Same tools and same words as the recorded runs, with an open model behind it."""
from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable

from .desk import LOOK_BACK, SYSTEM, Desk, task

MOST_TURNS = 10

# complete(messages, tools) returns the model's next message in the usual chat format.
Complete = Callable[[list[dict], list[dict]], Awaitable[dict]]


def as_functions(desk: Desk) -> list[dict]:
    return [{"type": "function", "function": {"name": n, "description": t["description"], "parameters": t["input"]}} for n, t in desk.tools.items()]


async def run(desk: Desk, words: str, complete: Complete, look_back: bool = False) -> AsyncIterator[dict]:
    """Yields what the agent does as it does it. The plan, if there is one, ends up in desk.plan."""
    messages = [
        {"role": "system", "content": SYSTEM + ("\n" + LOOK_BACK if look_back else "")},
        {"role": "user", "content": task(desk.person, words)},
    ]
    tools = as_functions(desk)
    nudged = False
    for _ in range(MOST_TURNS):
        reply = await complete(messages, tools)
        calls = reply.get("tool_calls") or []
        messages.append({"role": "assistant", "content": reply.get("content") or "", **({"tool_calls": calls} if calls else {})})
        if not calls:
            if nudged:
                # It keeps answering in words. The customer gets the words, and nothing moves.
                if reply.get("content"):
                    desk.plan = {"message": reply["content"], "moves": []}
                return
            nudged = True
            messages.append({"role": "user", "content": "Finish by calling propose_plan."})
            continue
        for call in calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            sent_back = len(desk.sent_back)
            answer = desk.call(name, args if isinstance(args, dict) else {})
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "name": name, "content": answer})
            if len(desk.sent_back) > sent_back:
                yield {"type": "sent_back", "text": desk.sent_back[-1], "plan": args}
            elif name != "propose_plan":
                yield {"type": "step", "tool": name, "args": args, "rows": len(desk.steps[-1].rows)}
            if desk.done:
                return
