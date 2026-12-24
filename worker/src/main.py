"""The live half of the page: one agent, one invented person, one request in the visitor's own words."""
import asyncio
import json

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from js import JSON
from people_data import PEOPLE
from pydantic import BaseModel, Field
from workers import DurableObject, asgi

from preflight.agent import run
from preflight.desk import Desk
from preflight.people import build
from preflight.story import outcome

MODEL = "@cf/thinkingmachines/inkling-2-small"
# The free allowance is 10,000 a day for the whole account. A question costs 200 to 300.
DAILY_NEURONS = 9000
SECONDS_PER_ANSWER = 30

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CORSMiddleware, allow_origins=["https://roboht.github.io", "http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["GET", "POST"], allow_headers=["content-type"])


class Meter(DurableObject):
    """Counts the model time used today."""

    async def used(self, day: str) -> float:
        return float(await self.ctx.storage.get(day) or 0)

    async def add(self, day: str, neurons: float) -> float:
        total = float(await self.ctx.storage.get(day) or 0) + neurons
        await self.ctx.storage.put(day, total)
        return total


class Ask(BaseModel):
    person: str
    words: str = Field(min_length=3, max_length=300)
    how_far: bool = False
    bills: bool = False
    check: bool = False
    roomy: bool = False


def today() -> str:
    from datetime import UTC, datetime
    return datetime.now(UTC).date().isoformat()


@app.get("/api/ready")
async def ready(request: Request):
    meter = request.scope["env"].METER
    used = await meter.get(meter.idFromName("all")).used(today())
    return {"ready": used < DAILY_NEURONS, "used": round(used)}


@app.post("/api/ask")
async def ask(body: Ask, request: Request):
    env = request.scope["env"]
    raw = PEOPLE.get(body.person)
    if not raw:
        return JSONResponse({"problem": "Nobody here by that name."}, status_code=404)
    allowed = await env.LIMITER.limit(JSON.parse(json.dumps({"key": request.headers.get("cf-connecting-ip", "none")})))
    if not allowed.success:
        return JSONResponse({"problem": "That was a lot of questions in one minute. Give it a moment."}, status_code=429)
    meter = env.METER.get(env.METER.idFromName("all"))
    if await meter.used(today()) >= DAILY_NEURONS:
        return JSONResponse({"problem": "The free model time for today is used up. It comes back at midnight UTC."}, status_code=503)
    desk = Desk(build(raw, "roomy" if body.roomy else "tight"), how_far=body.how_far, bills=body.bills, check=body.check)

    async def complete(messages: list[dict], tools: list[dict]) -> dict:
        wanted = json.dumps({"messages": messages, "tools": tools, "max_tokens": 2500, "temperature": 0.3, "reasoning_effort": "low"})
        for last_try in (False, True):
            try:
                reply = await asyncio.wait_for(env.AI.run(MODEL, JSON.parse(wanted)), SECONDS_PER_ANSWER)
                break
            except Exception:
                if last_try:
                    raise
        reply = reply.to_py() if hasattr(reply, "to_py") else reply
        await meter.add(today(), float((reply.get("usage") or {}).get("neurons") or 50))
        return reply["choices"][0]["message"]

    async def events():
        line = lambda d: json.dumps(d) + "\n"
        try:
            async for event in run(desk, body.words, complete):
                yield line(event)
            steps = [{"tool": s.tool, "args": s.args, "rows": s.rows} for s in desk.steps]
            yield line({"type": "done", "sent_back": desk.sent_back, **outcome(desk.person, desk.plan, steps)})
        except Exception as problem:  # The page shows a recorded run instead.
            print("ask failed", repr(problem))
            yield line({"type": "problem", "text": "The model did not answer this time."})

    return StreamingResponse(events(), media_type="application/x-ndjson", headers={"cache-control": "no-store"})


Default = asgi.entrypoint(app)
