"""Smoke test for bridge/t3lab_archicad_bridge.py against tests/mock_archicad.py (no Archicad).

    python -I tests/smoke_bridge.py

Archicad down -> archicad_not_running; up -> status, query (types, properties, mm), selection, bounding boxes, a Tapir
write; Tapir missing -> tapir_missing; the shared slot (a second bridge waits, then archicad_busy, nothing ran); pause
from the Agent Bar -> paused_by_user for changes, reads still run; --tier=read; activity log + Agent Bar --dump; CLI;
review before apply (docs/review-before-apply.md): refused with Tapir 1.2.0, dry_run -> preview_token -> apply with
Tapir 2.2.0 (ExecuteCommands), stale tokens, a locked element, pause. Ports 49930-49932 and a temporary APPDATA.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIDGE = os.path.join(ROOT, "bridge", "t3lab_archicad_bridge.py")
BAR = os.path.join(ROOT, "bridge", "t3lab_agent_bar.py")
MOCK = os.path.join(ROOT, "tests", "mock_archicad.py")
failed = []


def check(label, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + label + ("" if ok else "  -> " + str(detail)[:400]))
    if not ok:
        failed.append(label)


class Client:
    def __init__(self, env, *args):
        self.proc = subprocess.Popen([sys.executable, "-I", BRIDGE] + list(args), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=env)
        self.n = 0
        self.lock = threading.Lock()

    def request(self, method, params=None):
        with self.lock:
            self.n += 1
            my = self.n
            msg = {"jsonrpc": "2.0", "id": my, "method": method}
            if params is not None:
                msg["params"] = params
            self.proc.stdin.write((json.dumps(msg) + "\n").encode())
            self.proc.stdin.flush()
            while True:
                reply = json.loads(self.proc.stdout.readline())
                if reply.get("id") == my:
                    return reply

    def init(self, name="claude-ai"):
        return self.request("initialize", {"protocolVersion": "2025-06-18", "clientInfo": {"name": name, "version": "1"}})

    def call(self, name, args=None):
        return self.request("tools/call", {"name": name, "arguments": args or {}})["result"]

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(10)


def body(result):
    try:
        return json.loads(result["content"][0]["text"])
    except ValueError:
        return {"text": result["content"][0]["text"]}


def mock(port, *flags):
    p = subprocess.Popen([sys.executable, "-I", MOCK, str(port)] + list(flags), stdout=subprocess.PIPE)
    p.stdout.readline()
    return p


def undo_steps(c):
    return body(c.call("archicad_command", {"command": "MockUndoSteps", "tapir": True}))


def preview_tests(env, appdata):
    """Review before apply with Tapir 2.2.0 (mock ExecuteCommands: runs, then rolls back on dryRun or a failure)."""
    import re
    c = Client(env, "--tier=experimental")
    c.init()
    st = body(c.call("get_status"))
    check("Tapir 2.2.0: get_status capabilities dry_run", st.get("capabilities") == ["dry_run"] and st["preview"]["fidelity"] == "executed"
          and "set_property_values" in st["preview"]["tools"], st)
    tools = {t["name"]: t for t in c.request("tools/list")["result"]["tools"]}
    with_preview = sorted(n for n, t in tools.items() if "preview_token" in (t.get("inputSchema") or {}).get("properties", {}))
    check("Tapir 2.2.0: the seven tools list dry_run and preview_token", with_preview == sorted(
        ["set_property_values", "set_classifications", "set_element_details", "move_elements", "delete_elements", "create_columns", "create_slabs"])
        and all("dry_run" in tools[n]["inputSchema"]["properties"] for n in with_preview), with_preview)
    r = body(c.call("publish_set", {"publisher_set": "PDF", "dry_run": True}))
    check("a tool without a preview refuses dry_run (nothing ran)", r.get("error_code") == "dry_run_unsupported" and r.get("nothing_ran"), r)

    args = {"rows": [{"guid": "W-1", "property": "General_ElementID", "value": "A-101"}]}
    undo0 = undo_steps(c)["undo"]
    p = body(c.call("set_property_values", dict(args, dry_run=True)))
    check("dry run: change row before -> after", p.get("dry_run") is True and p["changes"] == [
        {"id": "W-1", "category": "Wall", "field": "General_ElementID", "before": "ID-W-1", "after": "A-101"}], p)
    check("dry run: executed fidelity, token, can_apply, effects", p.get("preview_fidelity") == "executed" and p.get("can_apply") is True
          and re.match(r"^pv1:[0-9a-f]{64}$", p.get("preview_token") or "") and p["effects"] == {"created": 0, "modified": 1, "deleted": 0}
          and p.get("undo_name") == "T3Lab: Set property values", p)
    v = body(c.call("get_property_values", {"guids": ["W-1"], "properties": ["General_ElementID"]}))
    check("dry run: nothing changed, no undo step", v["rows"][0]["General_ElementID"] == "ID-W-1" and undo_steps(c)["undo"] == undo0, v)
    a = body(c.call("set_property_values", dict(args, preview_token=p["preview_token"])))
    check("apply: applied_preview, verify verified, undo name", a.get("applied_preview") is True and a["verify"]["outcome"] == "verified"
          and a["verify"]["checked"] == 1 and a.get("set") == 1 and a.get("undo_name") == "T3Lab: Set property values", a)
    v = body(c.call("get_property_values", {"guids": ["W-1"], "properties": ["General_ElementID"]}))
    check("apply: the value landed, as one undo step", v["rows"][0]["General_ElementID"] == "A-101" and undo_steps(c)["undo"] == undo0 + 1, v)
    r = body(c.call("set_property_values", dict(args, preview_token=p["preview_token"])))
    check("token is single use: stale_preview already_used", r.get("error_code") == "stale_preview" and r.get("reason") == "already_used" and r.get("nothing_ran"), r)

    p = body(c.call("set_property_values", dict(args, dry_run=True)))
    other = {"rows": [{"guid": "W-1", "property": "General_ElementID", "value": "A-999"}]}
    r = body(c.call("set_property_values", dict(other, preview_token=p["preview_token"])))
    check("other arguments: stale_preview arguments_changed", r.get("reason") == "arguments_changed", r)
    r = body(c.call("move_elements", {"guids": ["W-1"], "vector": [1, 0, 0], "preview_token": p["preview_token"]}))
    check("spent token on another tool: stale_preview", r.get("error_code") == "stale_preview", r)

    p = body(c.call("set_property_values", dict(args, dry_run=True)))
    c.call("archicad_command", {"command": "SetPropertyValuesOfElements", "tapir": True, "parameters": {"elementPropertyValues": [
        {"elementId": {"guid": "W-1"}, "propertyId": {"guid": "P-ID"}, "propertyValue": {"value": "by someone else"}}]}})
    r = body(c.call("set_property_values", dict(args, preview_token=p["preview_token"])))
    v = body(c.call("get_property_values", {"guids": ["W-1"], "properties": ["General_ElementID"]}))
    check("element changed since the preview: model_changed, nothing ran", r.get("reason") == "model_changed"
          and v["rows"][0]["General_ElementID"] == "by someone else", r)
    r = body(c.call("set_property_values", dict(args, preview_token="pv1:" + "a" * 64)))
    check("unknown token: stale_preview unknown_token", r.get("reason") == "unknown_token", r)
    r = body(c.call("set_property_values", dict({"rows": [{"property": "General_ElementID", "value": "A-101", "guid": "W-1"}]},
                                                 preview_token=body(c.call("set_property_values", dict(args, dry_run=True)))["preview_token"])))
    check("same arguments in another key order apply", r.get("applied_preview") is True, r)

    p = body(c.call("move_elements", {"guids": ["W-2"], "vector": [1000, 0, 0], "dry_run": True}))
    check("move dry run: position row in mm", p["changes"] == [{"id": "W-2", "category": "Wall", "field": "position", "before": [0.0, 0.0, 0.0],
                                                               "after": [1000.0, 0.0, 0.0], "unit": "mm"}], p)
    a = body(c.call("move_elements", {"guids": ["W-2"], "vector": [1000, 0, 0], "preview_token": p["preview_token"]}))
    bb = body(c.call("get_bounding_boxes", {"guids": ["W-2"]}))
    check("move apply: verified, moved", a["verify"]["outcome"] == "verified" and bb["rows"][0]["min"] == [1000.0, 0.0, 0.0], [a, bb])

    n0 = undo_steps(c)["elements"]
    p = body(c.call("create_columns", {"points": [[0, 0, 0], [5000, 0, 0]], "dry_run": True}))
    check("create dry run: two provisional created rows, nothing created", [x["field"] for x in p["changes"]] == ["exists", "exists"]
          and all(x["provisional"] and x["after"] is True for x in p["changes"]) and p["effects"]["created"] == 2
          and undo_steps(c)["elements"] == n0, p)
    a = body(c.call("create_columns", {"points": [[0, 0, 0], [5000, 0, 0]], "preview_token": p["preview_token"]}))
    check("create apply: real GUIDs, verified", len(a["created"]) == 2 and a["verify"]["outcome"] == "verified"
          and undo_steps(c)["elements"] == n0 + 2 and not any(x.get("provisional") for x in a["changes"]), a)

    p = body(c.call("delete_elements", {"guids": ["S-1"], "dry_run": True}))
    still = body(c.call("query_elements", {"type": "Slab", "detail": "count"}))["count"]
    check("delete dry run: exists true -> false, still there", p["changes"] == [{"id": "S-1", "category": "Slab", "field": "exists", "before": True, "after": False}]
          and still == 1, p)
    a = body(c.call("delete_elements", {"guids": ["S-1"], "preview_token": p["preview_token"]}))
    check("delete apply: gone, verified", a["verify"]["outcome"] == "verified" and body(c.call("query_elements", {"type": "Slab", "detail": "count"}))["count"] == 0, a)

    p = body(c.call("set_element_details", {"rows": [{"guid": "W-1", "layer": "A-SLAB"}], "dry_run": True}))
    check("details dry run: layer names", p["changes"][0]["field"] == "layer" and p["changes"][0]["before"] == "A-WALL" and p["changes"][0]["after"] == "A-SLAB", p)
    a = body(c.call("set_element_details", {"rows": [{"guid": "W-1", "layer": "A-SLAB"}], "preview_token": p["preview_token"]}))
    check("details apply: verified", a["verify"]["outcome"] == "verified", a)
    p = body(c.call("set_classifications", {"rows": [{"guid": "W-1", "system": "ARCHICAD Classification", "item": "Wall"}], "dry_run": True}))
    check("classification dry run: none -> Wall", p["changes"][0]["before"] is None and p["changes"][0]["after"] == "Wall", p)
    a = body(c.call("set_classifications", {"rows": [{"guid": "W-1", "system": "ARCHICAD Classification", "item": "Wall"}], "preview_token": p["preview_token"]}))
    check("classification apply: verified", a["verify"]["outcome"] == "verified", a)

    rows = {"rows": [{"guid": "W-1", "property": "General_ElementID", "value": "B"}, {"guid": "LOCKED-1", "property": "General_ElementID", "value": "B"}]}
    p = body(c.call("set_property_values", dict(rows, dry_run=True)))
    check("not reserved element: can_apply false, no token, error listed", p.get("can_apply") is False and p.get("preview_token") is None
          and any("reserved" in (e.get("message") or "") for e in p["errors"]), p)
    v = body(c.call("get_property_values", {"guids": ["W-1"], "properties": ["General_ElementID"]}))
    check("failed dry run rolled back", v["rows"][0]["General_ElementID"] == "A-101", v)

    pause = os.path.join(appdata, "T3LabArchicad", "paused")
    open(pause, "w").close()
    try:
        p = body(c.call("set_property_values", dict(args, dry_run=True)))
        check("paused: a dry run still runs (it changes nothing)", p.get("can_apply") is True, p)
        r = body(c.call("set_property_values", dict(args, preview_token=p["preview_token"])))
        check("paused: apply refused", r.get("error_code") == "paused_by_user", r)
    finally:
        os.remove(pause)
    c.close()


def main():
    appdata = tempfile.mkdtemp(prefix="t3lab_ac_")
    env = dict(os.environ, APPDATA=appdata, T3LABARCHICAD_PORT_RANGE="49930-49932")
    env.pop("HTTP_PROXY", None)
    env.pop("HTTPS_PROXY", None)

    c = Client(env)
    info = c.init()["result"]["serverInfo"]
    check("initialize: t3lab-archicad-mcp 1.1.0", info == {"name": "t3lab-archicad-mcp", "title": "T3Lab Archicad", "version": "1.1.0"}, info)
    names = [t["name"] for t in c.request("tools/list")["result"]["tools"]]
    check("tools/list without Archicad, default tier trusted: set_property_values listed, archicad_command hidden", "query_elements" in names and "set_property_values" in names and "archicad_command" not in names and "list_archicad_instances" in names, names)
    check("down: archicad_not_running", body(c.call("get_status")).get("error_code") == "archicad_not_running")
    c.close()

    m = mock(49931)
    try:
        c = Client(env)
        c.init()
        st = body(c.call("get_status"))
        check("get_status: version, Tapir, project, selection", st.get("archicad") == 28 and st.get("tapir") == "1.2.0"
              and st["project"]["projectName"] == "Villa" and st.get("selection") == 1 and st.get("elements") == 3, st)
        q = body(c.call("query_elements", {"detail": "count"}))
        check("query_elements count by type", q == {"count": 3, "by_type": {"Wall": 2, "Slab": 1}}, q)
        q = body(c.call("query_elements", {"type": "Wall", "properties": ["General_ElementID"]}))
        check("query_elements with a property", q["rows"] == [{"guid": "W-1", "type": "Wall", "General_ElementID": "ID-W-1"},
                                                              {"guid": "W-2", "type": "Wall", "General_ElementID": "ID-W-2"}], q)
        r = c.call("get_property_values", {"guids": ["W-1"], "properties": ["Nope"]})
        check("unknown property: a readable error", r.get("isError") and "list_properties" in r["content"][0]["text"], r)
        bb = body(c.call("get_bounding_boxes", {"guids": ["W-1"]}))
        check("bounding boxes in mm", bb["rows"][0]["max"] == [5000.0, 250.0, 3000.0], bb)
        mv = body(c.call("move_elements", {"guids": ["W-1"], "vector": [1000, 0, 0]}))
        check("move_elements (Tapir)", mv.get("moved") == 1, mv)
        r = body(c.call("set_classifications", {"rows": [{"guid": "W-1", "system": "ARCHICAD Classification", "item": "wall"}]}))
        check("set_classifications by system name + item id", r == {"set": 1, "failed": []}, r)
        r = body(c.call("list_layers"))
        check("list_layers", [x["name"] for x in r["rows"]] == ["A-WALL", "A-SLAB"] and r["rows"][1]["hidden"] is True, r)
        r = body(c.call("set_element_details", {"rows": [{"guid": "W-1", "layer": "a-slab", "floor_index": 1}]}))
        check("set_element_details: layer by name -> index", r.get("set") == 1, r)
        r = c.call("set_element_details", {"rows": [{"guid": "W-1", "layer": "nope"}]})
        check("set_element_details: unknown layer refused", r.get("isError") and "list_layers" in r["content"][0]["text"], r)
        r = body(c.call("get_element_details", {"guids": ["W-1"]}))
        check("get_element_details: reads back the layer set above", r["rows"][0]["layerIndex"] == 2, r)
        check("select via Tapir", body(c.call("get_selection"))["rows"] == [{"guid": "W-1", "type": "Wall"}])

        # review before apply with Tapir 1.2.0: not advertised, and dry_run / preview_token never reach Archicad
        check("Tapir 1.2.0: no dry_run capability", st.get("capabilities") == [] and st["preview"]["available"] is False, st)
        tools = {t["name"]: t for t in c.request("tools/list")["result"]["tools"]}
        check("Tapir 1.2.0: tools/list has no preview arguments", "dry_run" not in tools["set_property_values"]["inputSchema"]["properties"], tools["set_property_values"])
        r = body(c.call("set_property_values", {"rows": [{"guid": "W-2", "property": "General_ElementID", "value": "NO"}], "dry_run": True}))
        check("Tapir 1.2.0: dry_run refused, nothing ran", r.get("error_code") == "dry_run_unsupported" and r.get("nothing_ran") and r.get("tapir") == "1.2.0", r)
        r = body(c.call("set_property_values", {"rows": [{"guid": "W-2", "property": "General_ElementID", "value": "NO"}], "preview_token": "pv1:" + "0" * 64}))
        check("Tapir 1.2.0: preview_token refused, nothing ran", r.get("error_code") == "dry_run_unsupported", r)
        v = body(c.call("get_property_values", {"guids": ["W-2"], "properties": ["General_ElementID"]}))
        check("Tapir 1.2.0: the value did not change", v["rows"][0]["General_ElementID"] == "ID-W-2", v)

        # the shared slot: a slow call in one bridge; another bridge with a 1 s wait gets archicad_busy
        slow = Client(env, "--tier=experimental")
        slow.init("cursor")
        quick = Client(env, "--queue-wait=1")
        quick.init("codex")
        out = {}
        t = threading.Thread(target=lambda: out.update(r=slow.call("archicad_command", {"command": "Sleep", "tapir": True, "parameters": {"s": 2.5}})))
        t.start()
        time.sleep(0.6)
        busy = body(quick.call("get_selection"))
        t.join()
        check("slot: a second AI app gets archicad_busy, nothing ran", busy.get("error_code") == "archicad_busy" and busy.get("nothing_ran"), busy)
        check("slot: says who holds Archicad", (busy.get("running") or {}).get("agent") == "cursor" and busy["running"]["tool"] == "archicad_command", busy)
        check("the slow call finished", body(out["r"]).get("slept") == 2.5, out)
        check("after it, the slot is free again", body(quick.call("get_selection")).get("count") == 1)
        slow.close()
        quick.close()

        # pause from the Agent Bar (a file): changes refused, reads run
        os.makedirs(os.path.join(appdata, "T3LabArchicad"), exist_ok=True)
        open(os.path.join(appdata, "T3LabArchicad", "paused"), "w").close()
        check("paused: a change is refused", body(c.call("delete_elements", {"guids": ["W-2"]})).get("error_code") == "paused_by_user")
        check("paused: reads still run", body(c.call("query_elements", {"detail": "count"})).get("count") == 3)
        os.remove(os.path.join(appdata, "T3LabArchicad", "paused"))
        c.call("t3lab_narrate", {"goal": "Tidy walls", "tasks": ["find", "move"], "step": 1})
        c.call("publish_set", {"publisher_set": "PDF A1", "output_folder": "C:/Out/Publish"})
        c.close()

        ro = Client(env, "--tier=read")
        ro.init()
        names = [t["name"] for t in ro.request("tools/list")["result"]["tools"]]
        check("--tier=read hides changes", "query_elements" in names and "delete_elements" not in names and "archicad_command" not in names)
        check("--tier=read refuses", body(ro.call("delete_elements", {"guids": ["W-1"]})).get("error_code") == "tier_denied")
        ro.close()

        lines = [json.loads(x) for x in open(os.path.join(appdata, "T3LabArchicad", "activity.jsonl"), encoding="utf-8")]
        check("activity: start + end per call, narrate line", sum(x["phase"] == "start" for x in lines) == sum(x["phase"] == "end" for x in lines)
              and any(x["phase"] == "narrate" for x in lines), len(lines))
        dump = json.loads(subprocess.run([sys.executable, "-I", BAR, "--dump"], env=env, capture_output=True, text=True).stdout)
        check("Agent Bar: Archicad steps in RECENT", dump["hosts"] == ["Archicad"] and len(dump["recent"]) >= 17, len(dump["recent"]))
        check("Agent Bar: the publish folder in FILES", any(f["name"] == "Publish" and f["host"] == "Archicad" for f in dump["files"]), dump["files"])
        cli = subprocess.run([sys.executable, "-I", BRIDGE, "call", "query_elements", "--type=Wall", "--out=tsv", "--pick=guid"],
                             env=env, capture_output=True, text=True)
        check("CLI call --out=tsv", cli.returncode == 0 and cli.stdout.split() == ["guid", "W-1", "W-2"], cli.stdout + cli.stderr)
        st = subprocess.run([sys.executable, "-I", BRIDGE, "status"], env=env, capture_output=True, text=True)
        check("CLI status exit 0", st.returncode == 0 and json.loads(st.stdout)["instances"][0]["tapir"] == "1.2.0", st.stdout)
    finally:
        m.kill()

    m = mock(49932, "--no-tapir")
    try:
        c = Client(env)
        c.init()
        r = body(c.call("get_selection"))
        check("no Tapir: tapir_missing with the install hint", r.get("error_code") == "tapir_missing" and "Tapir" in r.get("hint", ""), r)
        check("no Tapir: the official API tools still work", body(c.call("query_elements", {"detail": "count"})).get("count") == 3)
        c.close()
    finally:
        m.kill()
    m = mock(49930, "--tapir=2.2.0", "--locked")
    try:
        preview_tests(env, appdata)
    finally:
        m.kill()
    print("ALL PASS" if not failed else "{} FAILED".format(len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
