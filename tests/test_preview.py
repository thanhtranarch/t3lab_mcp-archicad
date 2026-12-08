"""Review before apply, the parts without Archicad: Tapir version gate, canonical argument hash, token store, fingerprint.

    python -I tests/test_preview.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bridge"))
sys.argv = sys.argv[:1]
import t3lab_archicad_bridge as b  # noqa: E402

failed = []


def check(label, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + label + ("" if ok else "  -> " + str(detail)[:400]))
    if not ok:
        failed.append(label)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def main():
    check("Tapir 2.2.0 and later have previews", all(b.previews_with(v) for v in ("2.2.0", "2.2.1", "2.10.0", "3.0", "v2.2.0")))
    check("older or no Tapir: no previews", not any(b.previews_with(v) for v in ("2.1.9", "1.2.0", "2", "", None, "beta")))

    h = b.args_hash({"rows": [{"guid": "W-1", "property": "P", "value": 1}], "dry_run": True})
    check("hash leaves out dry_run, preview_token and the port pin",
          h == b.args_hash({"rows": [{"guid": "W-1", "property": "P", "value": 1}], "preview_token": "pv1:x", "archicad_port": 19723}))
    check("hash: key case and order, nulls, 1 == 1.0",
          h == b.args_hash({"ROWS": [{"value": 1.0, "Property": "P", "guid": "W-1", "note": None}]}))
    check("hash: text '1' is not the number 1", h != b.args_hash({"rows": [{"guid": "W-1", "property": "P", "value": "1"}]}))
    check("hash: list order matters", b.args_hash({"guids": ["a", "b"]}) != b.args_hash({"guids": ["b", "a"]}))
    check("hash is 64 hex", re.match(r"^[0-9a-f]{64}$", h))

    clock = Clock()
    store = b.PreviewTokens(ttl=900, capacity=3, now=clock)
    t = store.issue("set_property_values", h, "C:/P/Villa.pln", "S1", {"rows": []})
    check("token is pv1: + 64 hex", re.match(r"^pv1:[0-9a-f]{64}$", t), t)
    check("two tokens differ", t != store.issue("x", h, "d", "s", None))
    reason, ticket = store.redeem(t, "set_property_values", h, "c:/p/villa.pln", "S1")
    check("redeem: ok (document key case-insensitive)", reason is None and ticket["payload"] == {"rows": []}, reason)
    check("redeem twice: already_used", store.redeem(t, "set_property_values", h, "C:/P/Villa.pln", "S1")[0] == "already_used")
    check("unknown token", store.redeem("pv1:" + "0" * 64, "a", h, "d", "s")[0] == "unknown_token")
    check("no token", store.redeem(None, "a", h, "d", "s")[0] == "unknown_token")
    for tool, args, doc, state, want in (("other", h, "d", "s", "other_tool"), ("a", h, "e", "s", "other_document"),
                                         ("a", "x", "d", "s", "arguments_changed"), ("a", h, "d", "changed", "model_changed")):
        tok = store.issue("a", h, "d", "s", None)
        check("refused: " + want, store.redeem(tok, tool, args, doc, state)[0] == want)
        check("a refused token is spent (" + want + ")", store.redeem(tok, "a", h, "d", "s")[0] == "already_used")
    tok = store.issue("a", h, "d", "s", None)
    clock.t += 901
    check("after 15 minutes: expired", store.redeem(tok, "a", h, "d", "s")[0] == "expired")
    toks = [store.issue("a", h, "d", "s", i) for i in range(4)]
    check("capacity: the oldest token goes", store.redeem(toks[0], "a", h, "d", "s")[0] == "unknown_token"
          and store.redeem(toks[3], "a", h, "d", "s")[0] is None)

    f = b.fingerprint("C:/Villa.pln", {("W-1", "P"): "a", ("W-2", "P"): "b"})
    check("fingerprint: order of the touched values does not matter", f == b.fingerprint("C:/Villa.pln", {("W-2", "P"): "b", ("W-1", "P"): "a"}))
    check("fingerprint: a changed value changes it", f != b.fingerprint("C:/Villa.pln", {("W-1", "P"): "a", ("W-2", "P"): "c"}))
    check("fingerprint: another project changes it", f != b.fingerprint("C:/Other.pln", {("W-1", "P"): "a", ("W-2", "P"): "b"}))

    check("same_value: mm tolerance and text", b.same_value([1000.0, 0, 0], [1000.2, 0, 0]) and not b.same_value([1000, 0, 0], [1001, 0, 0])
          and b.same_value("A-101", "A-101") and not b.same_value("A", "B") and b.same_value(True, "true") and b.same_value(3000, "3000,0"))
    check("text_value: what Tapir's PropertyValue takes", [b.text_value(x) for x in (True, 2.0, 2.5, "x", None)] == ["true", "2", "2.5", "x", ""])

    no_preview = {t["name"] for t in b.cached_tools(False) if "dry_run" in t["inputSchema"]["properties"]}
    with_preview = sorted(t["name"] for t in b.cached_tools() if "preview_token" in t["inputSchema"]["properties"])
    check("schemas: preview arguments only on the planned tools, and only when listed", not no_preview and with_preview == sorted(b.PREVIEW_PLANS))
    check("every planned tool is a write tool", all(b.HANDLERS[n]["kind"] == "write" for n in b.PREVIEW_PLANS))
    print("ALL PASS" if not failed else "{} FAILED".format(len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
