"""Stand-in for Archicad's JSON API (+ a few Tapir commands) on one port:  python -I tests/mock_archicad.py 49931 [--no-tapir]

Three elements (2 walls, 1 slab), property General_ElementID, selection = the first wall. Tapir "Sleep" {"s": n}
holds the call (the fair-slot test). Used by tests/smoke_bridge.py.
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ELEMENTS = [("W-1", "Wall"), ("W-2", "Wall"), ("S-1", "Slab")]
TAPIR = "--no-tapir" not in sys.argv
SET_DETAILS = []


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
    if cmd == "API.GetAllElements":
        return ok({"elements": els([g for g, _ in ELEMENTS])})
    if cmd == "API.GetElementsByType":
        return ok({"elements": els([g for g, t in ELEMENTS if t == p.get("elementType")])})
    if cmd == "API.GetTypesOfElements":
        kinds = dict(ELEMENTS)
        return ok({"typesOfElements": [{"typeOfElement": {"elementType": kinds.get(e["elementId"]["guid"], "?")}} for e in p["elements"]]})
    if cmd == "API.GetPropertyIds":
        return ok({"properties": [{"propertyId": {"guid": "P-ID"}} if q.get("nonLocalizedName") == "General_ElementID" else {"error": {}} for q in p["properties"]]})
    if cmd == "API.GetPropertyValuesOfElements":
        return ok({"propertyValuesForElements": [{"propertyValues": [{"propertyValue": {"value": "ID-" + e["elementId"]["guid"], "status": "normal"}}]} for e in p["elements"]]})
    if cmd == "API.Get3DBoundingBoxes":
        return ok({"boundingBoxes3D": [{"boundingBox3D": {"xMin": 0, "yMin": 0, "zMin": 0, "xMax": 5.0, "yMax": 0.25, "zMax": 3.0}} for _ in p["elements"]]})
    if cmd == "API.GetAllClassificationSystems":
        return ok({"classificationSystems": [{"name": "ARCHICAD Classification", "version": "v 2.0", "classificationSystemId": {"guid": "CS-1"}}]})
    if cmd == "API.GetAllClassificationsInSystem":
        return ok({"classificationItems": [{"classificationItem": {"classificationItemId": {"guid": "CI-WALL"}, "id": "Wall", "name": "Wall", "children": []}}]})
    if cmd == "API.SetClassificationsOfElements":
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
            return ok({"addOnCommandResponse": {"version": "1.2.0"}})
        if name == "GetSelectedElements":
            return ok({"addOnCommandResponse": {"elements": els(["W-1"])}})
        if name == "GetProjectInfo":
            return ok({"addOnCommandResponse": {"projectName": "Villa", "projectLocation": "C:/Projects/Villa.pln", "isTeamwork": False}})
        if name == "Sleep":
            time.sleep(float(q.get("s", 1)))
            return ok({"addOnCommandResponse": {"slept": q.get("s")}})
        if name == "GetDetailsOfElements":
            return ok({"addOnCommandResponse": {"detailsOfElements": [{"type": "Wall", "floorIndex": 0, "layerIndex": 1, "drawIndex": 3, "details": {"height": 3.0}} for _ in q["elements"]]}})
        if name == "SetDetailsOfElements":
            SET_DETAILS.append(q)
            return ok({"addOnCommandResponse": {"executionResults": [{"success": True} for _ in q["elementsWithDetails"]]}})
        if name in ("MoveElements", "DeleteElements", "PublishPublisherSet"):
            return ok({"addOnCommandResponse": {}})
        return fail("Unknown Tapir command " + name)
    return fail("Unknown command " + cmd)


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
