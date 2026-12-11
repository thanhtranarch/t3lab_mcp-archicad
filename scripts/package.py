"""Assemble the T3Lab Archicad MCP release: dist/T3LabArchicad.zip

    python scripts/package.py

T3LabArchicad/bridge.py, t3lab_agent_bar.py, t3lab_mcp_settings.py, tools_snapshot.json, t3lab-host.json, register_mcp.py + manifest.json {"name", "version", "bridge"}
(the same layout as T3LabCAD.zip / T3LabSketchUp.zip for T3Lab MCP Control). Standard library only.
"""
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def version():
    with open(os.path.join(ROOT, "bridge", "t3lab_archicad_bridge.py"), encoding="utf-8") as f:
        return re.search(r'BRIDGE_VERSION = "([^"]+)"', f.read()).group(1)


def build(out_dir=None):
    out_dir = out_dir or os.path.join(ROOT, "dist")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "T3LabArchicad.zip")
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(ROOT, "bridge", "t3lab_archicad_bridge.py"), "T3LabArchicad/bridge.py")
        z.write(os.path.join(ROOT, "bridge", "t3lab_agent_bar.py"), "T3LabArchicad/t3lab_agent_bar.py")
        z.write(os.path.join(ROOT, "bridge", "t3lab_mcp_settings.py"), "T3LabArchicad/t3lab_mcp_settings.py")
        z.write(os.path.join(ROOT, "bridge", "tools_snapshot.json"), "T3LabArchicad/tools_snapshot.json")
        z.write(os.path.join(ROOT, "bridge", "t3lab-host.json"), "T3LabArchicad/t3lab-host.json")   # host descriptor (T3Lab Harness)
        z.write(os.path.join(ROOT, "scripts", "register_mcp.py"), "T3LabArchicad/register_mcp.py")
        z.writestr("manifest.json", json.dumps({"name": "T3LabArchicad", "version": version(), "bridge": "T3LabArchicad/bridge.py"}, indent=2))
    return dest


if __name__ == "__main__":
    path = build(sys.argv[1] if len(sys.argv) > 1 else None)
    print("{} ({} bytes)".format(path, os.path.getsize(path)))
