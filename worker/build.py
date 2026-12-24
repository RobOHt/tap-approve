"""Puts the shared package and the people next to the Worker's code, since a Worker can only carry Python files.

    python worker/build.py people/test
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "worker" / "src"

shutil.rmtree(SRC / "preflight", ignore_errors=True)
shutil.copytree(ROOT / "preflight", SRC / "preflight", ignore=shutil.ignore_patterns("__pycache__"))
people = {p.stem: json.loads(p.read_text()) for p in sorted((ROOT / sys.argv[1]).glob("*.json"))}
(SRC / "people_data.py").write_text(f"import json\n\nPEOPLE = json.loads({json.dumps(json.dumps(people))})\n")
print(f"{len(people)} people packed")
