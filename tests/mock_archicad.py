"""Stand-in for Archicad's JSON API (+ a few Tapir commands) on one port:
    python -I tests/mock_archicad.py 49931 [--no-tapir] [--tapir=2.2.0]

Three elements (2 walls, 1 slab), property General_ElementID, selection = the first wall. Tapir "Sleep" {"s": n}
holds the call (the fair-slot test). The model is kept in memory (property values, positions, details, classifications,
elements), so writes can be read back. Tapir ExecuteCommands (2.2.0+) runs its commands in order, rolls everything back
when one fails or on dryRun, and counts undo steps (Tapir "MockUndoSteps" reads the count). An element whose GUID starts
with LOCKED fails every write (a Teamwork element not reserved). Used by tests/smoke_bridge.py.
"""
import copy
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TAPIR = "--no-tapir" not in sys.argv
TAPIR_VERSION = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--tapir=")), "1.2.0")
SET_DETAILS = []


def fresh_model():
    guids = [("W-1", "Wall"), ("W-2", "Wall"), ("S-1", "Slab"), ("LOCKED-1", "Wall")] if "--locked" in sys.argv else \
        [("W-1", "Wall"), ("W-2", "Wall"), ("S-1", "Slab")]
    return {"elements": [list(e) for e in guids], "props": {g: {"P-ID": "ID-" + g} for g, _ in guids},
            "pos": {g: [0.0, 0.0, 0.0] for g, _ in guids}, "details": {g: {"floorIndex": 0, "layerIndex": 1, "drawIndex": 3} for g, _ in guids},
            "class": {}, "undo": 0, "seq": 0}


M = fresh_model()
ELEMENTS = M["elements"]


def ok(result):
    return {"succeeded": True, "result": result}


def fail(msg):
    return {"succeeded": False, "error": {"code": 1, "message": msg}}


def answer(cmd, p):
    els = lambda guids: [{"elementId": {"guid": g}} for g in guids]  # noqa: E731
    if cmd == "API.IsAlive":
        return ok({"isAlive": True})
    if cmd == "API.GetProductInfo":
        return ok({"version": 28, "buildNumber": 3001, "languageCode": "INT"})
    ELEMENTS = M["elements"]
    if cmd == "API.GetAllElements":
        return ok({"elements": els([g for g, _ in ELEMENTS])})
    if cmd == "API.GetElementsByType":
        return ok({"elements": els([g for g, t in ELEMENTS if t == p.get("elementType")])})
    if cmd == "API.GetTypesOfElements":
        kinds = dict((g, t) for g, t in ELEMENTS)
        return ok({"typesOfElements": [{"typeOfElement": {"elementType": kinds.get(e["elementId"]["guid"], "?")}} for e in p["elements"]]})
    if cmd == "API.GetPropertyIds":
        return ok({"properties": [{"propertyId": {"guid": "P-ID"}} if q.get("nonLocalizedName") == "General_ElementID" else {"error": {}} for q in p["properties"]]})
    if cmd == "API.GetPropertyValuesOfElements":
        return ok({"propertyValuesForElements": [{"propertyValues": [{"propertyValue": {"value": M["props"].get(e["elementId"]["guid"], {}).get("P-ID"), "status": "normal"}}]} for e in p["elements"]]})
    if cmd == "API.SetPropertyValuesOfElements":
        for item in p["elementPropertyValues"]:
            M["props"].setdefault(item["elementId"]["guid"], {})[item["propertyId"]["guid"]] = item["propertyValue"]["value"]
        M["undo"] += 1
        return ok({"executionResults": [{"success": True} for _ in p["elementPropertyValues"]]})
    if cmd == "API.Get3DBoundingBoxes":
        boxes = []
        for e in p["elements"]:
            x, y, z = M["pos"].get(e["elementId"]["guid"], [0, 0, 0])
            boxes.append({"boundingBox3D": {"xMin": x, "yMin": y, "zMin": z, "xMax": x + 5.0, "yMax": y + 0.25, "zMax": z + 3.0}})
        return ok({"boundingBoxes3D": boxes})
    if cmd == "API.GetClassificationsOfElements":
        out = []
        for e in p["elements"]:
            item = M["class"].get(e["elementId"]["guid"])
            ids_ = []
            for s_ in p["classificationSystemIds"]:
                cid = {"classificationSystemId": s_["classificationSystemId"]}
                if item:
                    cid["classificationItemId"] = {"guid": item}
                ids_.append({"classificationId": cid})
            out.append({"classificationIds": ids_})
        return ok({"elementClassifications": out})
    if cmd == "API.GetAllClassificationSystems":
        return ok({"classificationSystems": [{"name": "ARCHICAD Classification", "version": "v 2.0", "classificationSystemId": {"guid": "CS-1"}}]})
    if cmd == "API.GetAllClassificationsInSystem":
        return ok({"classificationItems": [{"classificationItem": {"classificationItemId": {"guid": "CI-WALL"}, "id": "Wall", "name": "Wall", "children": []}},
                                           {"classificationItem": {"classificationItemId": {"guid": "CI-SLAB"}, "id": "Slab", "name": "Slab", "children": []}}]})
    if cmd == "API.SetClassificationsOfElements":
        for item in p["elementClassifications"]:
            M["class"][item["elementId"]["guid"]] = item["classificationId"]["classificationItemId"]["guid"]
        M["undo"] += 1
        return ok({"executionResults": [{"success": True} for _ in p["elementClassifications"]]})
    if cmd == "API.GetAttributesByType":
        return ok({"attributeIds": [{"attributeId": {"guid": "L-1"}}, {"attributeId": {"guid": "L-2"}}]})
    if cmd == "API.GetLayerAttributes":
        return ok({"attributes": [{"layerAttribute": {"attributeId": {"guid": "L-1", "index": 1}, "name": "A-WALL", "isHidden": False, "isLocked": False, "isWireframe": False, "intersectionGroupNumber": 1}},
                                  {"layerAttribute": {"attributeId": {"guid": "L-2", "index": 2}, "name": "A-SLAB", "isHidden": True, "isLocked": False, "isWireframe": False, "intersectionGroupNumber": 1}}]})
    if cmd == "API.ExecuteAddOnCommand":
        if not TAPIR:
            return fail("The add-on command is not registered.")
        name = p["addOnCommandId"]["commandName"]
        q = p.get("addOnCommandParameters") or {}
        if name == "GetAddOnVersion":
            return ok({"addOnCommandResponse": {"version": TAPIR_VERSION}})
        if name == "GetSelectedElements":
            return ok({"addOnCommandResponse": {"elements": els(["W-1"])}})
        if name == "GetProjectInfo":
            return ok({"addOnCommandResponse": {"projectName": "Villa", "projectLocation": "C:/Projects/Villa.pln", "isTeamwork": False, "isUntitled": False}})
        if name == "Sleep":
            time.sleep(float(q.get("s", 1)))
            return ok({"addOnCommandResponse": {"slept": q.get("s")}})
        if name == "GetDetailsOfElements":
            return ok({"addOnCommandResponse": {"detailsOfElements": [dict({"type": "Wall", "details": {"height": 3.0}}, **M["details"].get(e["elementId"]["guid"], {})) for e in q["elements"]]}})
        if name == "MockUndoSteps":
            return ok({"addOnCommandResponse": {"undo": M["undo"], "elements": len(M["elements"])}})
        if name == "PublishPublisherSet":
            return ok({"addOnCommandResponse": {}})
        if name == "ExecuteCommands":
            if tuple(int(x) for x in TAPIR_VERSION.split(".")) < (2, 2, 0):
                return fail("Unknown Tapir command ExecuteCommands")
            return ok({"addOnCommandResponse": execute_commands(q)})
        if name in WRITES:
            if q.get("dryRun"):
                return fail("the mock answers dryRun only inside ExecuteCommands")
            res = WRITES[name](q)
            if any(x.get("success") is False for x in res.get("executionResults") or []):
                return ok({"addOnCommandResponse": res})
            M["undo"] += 1
            if name == "SetDetailsOfElements":
                SET_DETAILS.append(q)
            return ok({"addOnCommandResponse": res})
        return fail("Unknown Tapir command " + name)
    return fail("Unknown command " + cmd)


def result_for(guid):
    if guid.startswith("LOCKED"):
        return {"success": False, "error": {"code": -1, "message": "The element is not reserved in Teamwork."}}
    if guid not in M["pos"]:
        return {"success": False, "error": {"code": -1, "message": "No element " + guid}}
    return {"success": True}


def w_props(q):
    res = []
    for item in q["elementPropertyValues"]:
        r = result_for(item["elementId"]["guid"])
        if r["success"]:
            M["props"][item["elementId"]["guid"]][item["propertyId"]["guid"]] = item["propertyValue"]["value"]
        res.append(r)
    return {"executionResults": res}


def w_class(q):
    res = []
    for item in q["elementClassifications"]:
        r = result_for(item["elementId"]["guid"])
        if r["success"]:
            M["class"][item["elementId"]["guid"]] = item["classificationId"]["classificationItemId"]["guid"]
        res.append(r)
    return {"executionResults": res}


def w_details(q):
    res = []
    for item in q["elementsWithDetails"]:
        r = result_for(item["elementId"]["guid"])
        if r["success"]:
            M["details"][item["elementId"]["guid"]].update(item["details"])
        res.append(r)
    return {"executionResults": res}


def new_guid(kind):
    M["seq"] += 1
    guid = "{}-NEW-{}".format(kind[0], M["seq"])
    M["elements"].append([guid, kind])
    M["props"][guid] = {"P-ID": "ID-" + guid}
    M["pos"][guid] = [0.0, 0.0, 0.0]
    M["details"][guid] = {"floorIndex": 0, "layerIndex": 1, "drawIndex": 3}
    return guid


def w_move(q):
    res = []
    for item in q["elementsWithMoveVectors"]:
        g = item["elementId"]["guid"]
        r = result_for(g)
        if r["success"]:
            v = item["moveVector"]
            target = new_guid(dict((a, b) for a, b in M["elements"])[g]) if item.get("copy") else g
            M["pos"][target] = [a + b for a, b in zip(M["pos"][g], (v["x"], v["y"], v["z"]))]
        res.append(r)
    return {"executionResults": res}


def w_delete(q):
    res = []
    for e in q["elements"]:
        g = e["elementId"]["guid"]
        r = result_for(g)
        if r["success"]:
            M["elements"][:] = [x for x in M["elements"] if x[0] != g]
            for k in ("props", "pos", "details", "class"):
                M[k].pop(g, None)
        res.append(r)
    return {"executionResults": res}


def w_create(kind, key):
    def run(q):
        return {"elements": [{"elementId": {"guid": new_guid(kind)}} for _ in q[key]]}
    return run


WRITES = {"SetPropertyValuesOfElements": w_props, "SetClassificationsOfElements": w_class, "SetDetailsOfElements": w_details,
          "MoveElements": w_move, "DeleteElements": w_delete, "CreateColumns": w_create("Column", "columnsData"),
          "CreateSlabs": w_create("Slab", "slabsData")}


def execute_commands(q):
    """Tapir 2.2.0 ExecuteCommands: in order, one undo step; on a failure or dryRun everything is rolled back."""
    saved = copy.deepcopy({k: v for k, v in M.items() if k != "elements"})
    saved_elements = copy.deepcopy(M["elements"])
    results, failure = [], None
    for i, c in enumerate(q.get("commands") or []):
        fn = WRITES.get(c.get("command"))
        if fn is None:
            failure = {"commandIndex": i, "command": c.get("command"), "message": "not allowed in a batch"}
            break
        res = fn(c.get("parameters") or {})
        results.append({"command": c["command"], "response": res})
        bad = [x for x in res.get("executionResults") or [] if x.get("success") is False]
        if bad:
            failure = {"commandIndex": i, "command": c["command"], "message": bad[0]["error"]["message"]}
            break
    ran = bool(results)
    if failure or q.get("dryRun"):
        seq = M["seq"]
        M.update(saved)
        M["seq"] = seq            # created GUIDs are not reused after a roll back, as in Archicad
        M["elements"][:] = saved_elements
        out = {"success": failure is None, "results": results, "rolledBack": ran}
        if failure:
            out["failure"] = failure
        if q.get("dryRun"):
            out["dryRun"] = True
        return out
    M["undo"] += 1
    return {"success": True, "results": results}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        data = json.dumps(answer(body["command"], body.get("parameters") or {})).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler)
    print("mock archicad on", sys.argv[1], flush=True)
    server.serve_forever()
