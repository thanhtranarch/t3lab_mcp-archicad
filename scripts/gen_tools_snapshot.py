"""bridge/tools_snapshot.json from the bridge's own tool list (for T3Lab MCP Control and docs).  python -I scripts/gen_tools_snapshot.py [--check]"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bridge"))
argv, sys.argv = sys.argv, sys.argv[:1]
import t3lab_archicad_bridge as bridge  # noqa: E402

path = os.path.join(ROOT, "bridge", "tools_snapshot.json")
text = json.dumps({"tools": bridge.cached_tools()}, ensure_ascii=False, indent=1) + "\n"
if "--check" in argv:
    same = os.path.isfile(path) and open(path, encoding="utf-8").read() == text
    print("tools_snapshot.json up to date" if same else "tools_snapshot.json is stale: run python -I scripts/gen_tools_snapshot.py")
    sys.exit(0 if same else 1)
with open(path, "w", encoding="utf-8") as f:
    f.write(text)
print("{}: {} tools".format(path, len(bridge.TOOLS)))
