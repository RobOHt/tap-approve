"""Puts the shared package and the people next to the Worker's code, since a Worker can only carry Python files.

    .venv/bin/python worker/build.py people/first

Drawing 400 months for somebody takes a moment, so that is done here and packed with them.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from preflight.people import build, settle  # noqa: E402

SRC = ROOT / "worker" / "src"

shutil.rmtree(SRC / "preflight", ignore_errors=True)
shutil.copytree(ROOT / "preflight", SRC / "preflight", ignore=shutil.ignore_patterns("__pycache__"))
people = {}
for path in sorted((ROOT / sys.argv[1]).glob("*.json")):
    raw = json.loads(path.read_text())
    person = build(raw)
    person.ahead = [c for c in person.ahead if c.what != "Shopping"]
    people[path.stem] = {**raw, "settled": settle(person)}
    assert build(people[path.stem]) == build(raw)
(SRC / "people_data.py").write_text(f"import json\n\nPEOPLE = json.loads({json.dumps(json.dumps(people))})\n")
print(f"{len(people)} people packed")
