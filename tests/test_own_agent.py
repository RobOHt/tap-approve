"""The way in for somebody else's agent, as the README describes it."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WHO = ["people/first", "mei", "tight"]


def test_the_bank_speaks_mcp_and_the_plan_can_be_played(tmp_path):
    log = str(tmp_path / "run.json")
    plan = {"message": "ok", "moves": [{"date": "2026-12-28", "from": "checking", "to": "savings", "amount": 500}]}
    say = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/list"},
        {"id": 3, "method": "tools/call", "params": {"name": "propose_plan", "arguments": plan}},
    ]
    server = subprocess.Popen([sys.executable, "-m", "harness.bank_server", *WHO, log], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    heard = {}
    for message in say:
        server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        server.stdin.flush()
        if "id" in message:
            heard[message["id"]] = json.loads(server.stdout.readline())
    server.stdin.close()
    server.wait(timeout=10)
    assert {t["name"] for t in heard[2]["result"]["tools"]} == {"get_accounts", "list_transactions", "propose_plan"}
    assert "customer's screen" in heard[3]["result"]["content"][0]["text"]
    shown = subprocess.run([sys.executable, "-m", "harness.show", *WHO, log], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert "OVERDRAWN on January 13" in shown and "STATE BAR OF CALIFORNIA" in shown
