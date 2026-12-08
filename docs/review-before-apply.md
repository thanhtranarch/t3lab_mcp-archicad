# Review before apply (`dry_run` → `preview_token`)

A client (an AI app, or T3Lab Harness) can see what a write would change, show it to the person, and then apply exactly
that, or nothing. The contract is the one T3Lab Revit uses (its `docs/review-before-apply.md`), with the additions of the
Harness design (roadmap K.3, Archicad in K.4.3): text ids (`id`), `preview_fidelity`, `undo_name` and `verify`.

Archicad has no add-in of ours, so the **bridge** is the host part: it plans the call, sends it to Tapir, and keeps the
tokens in its own memory. Code: the "review before apply" block of `bridge/t3lab_archicad_bridge.py`. Tests:
`tests/test_preview.py` (hash, tokens, fingerprint) and the preview part of `tests/smoke_bridge.py` (mock Archicad).

## Needs Tapir 2.2.0

Previews run through Tapir's **`ExecuteCommands`** (new in Tapir 2.2.0, `docs/archicad-addon/command_definitions.js` at
tag `2.2.0`): it runs several Tapir commands "as one undo step", rolls everything back when one fails, and with `dryRun`
"runs every command as a real run does, returns their answers, and then Archicad rolls back everything it did … the
project is left unchanged, with no undo step".

- With Tapir **2.2.0 or later**: `get_status` answers `"capabilities": ["dry_run"]` and `"preview": {"fidelity":
  "executed", "token_ttl_s": 900, "tools": [...]}`, and `tools/list` lists `dry_run` and `preview_token` on the tools below.
- With an **older Tapir, or none**: `get_status` answers `"capabilities": []` and `"preview": {"available": false,
  "needs": "Tapir 2.2.0 or later"}`; `tools/list` leaves both arguments out; a call that sends them anyway is refused with
  `dry_run_unsupported` (`nothing_ran: true`) **before anything is sent to Archicad**. The bridge reads Tapir's version
  (`GetAddOnVersion`) again on every preview or apply call, under the Archicad slot.
- When the version seen changes (Archicad restarted with another Tapir), the bridge sends
  `notifications/tools/list_changed`. `bridge/tools_snapshot.json` shows the tools as they are with Tapir 2.2.0.

## Which tools

`set_property_values`, `set_classifications`, `set_element_details`, `move_elements`, `delete_elements`,
`create_columns`, `create_slabs`: each is one Tapir command that `ExecuteCommands` accepts (`SetPropertyValuesOfElements`,
`SetClassificationsOfElements`, `SetDetailsOfElements`, `MoveElements`, `DeleteElements`, `CreateColumns`, `CreateSlabs`).
Every other tool refuses `dry_run` / `preview_token` with `dry_run_unsupported`: `publish_set` (writes files),
`archicad_command` (any command), `select_elements`, `highlight_elements`, `agent_cursors`.

A call **without** `dry_run` and `preview_token` runs as in 1.0.0 (`set_property_values` and `set_classifications` keep
the official JSON API commands there). Only the preview and its apply use the Tapir batch.

## 1. Preview: the arguments plus `"dry_run": true`

```json
{
  "set": 1, "failed": [], "changed_guids": ["W-1"],
  "dry_run": true, "tool": "set_property_values", "preview_fidelity": "executed",
  "changes": [{"id": "W-1", "category": "Wall", "field": "General_ElementID", "before": "ID-W-1", "after": "A-101"}],
  "changes_total": 1, "warnings": [], "errors": [], "effects": {"created": 0, "modified": 1, "deleted": 0},
  "can_apply": true, "preview_token": "pv1:<64 hex>", "expires_in_s": 900, "rolled_back": true,
  "undo_name": "T3Lab: Set property values", "document": "Villa", "state_check": "the elements this change touches"
}
```

- Rows: `id` is the element GUID. Fields: the property name; `Classification: <system>` (item ids as text);
  `floor_index`, `layer` (by name), `draw_index`; `position` (bounding-box minimum corner, mm, `unit: "mm"`); `exists`
  (`false → true` created, `true → false` deleted). "Before" values are read from Archicad before the batch; "after" is
  what the call asks for.
- Created elements: GUIDs from the dry run's answer, `provisional: true` (they no longer exist after the roll back; the
  apply answer has the real ones). `move_elements` with `copy: true` gives rows `id: "copy of <guid>"`, because
  `MoveElements` does not answer the copies' GUIDs.
- When the batch fails (an element locked, on a hidden or locked layer, or not reserved in Teamwork), `errors` says why,
  `can_apply` is false and `preview_token` is null. Archicad rolled back what had run.
- A preview is allowed while the user paused AI changes on the Agent Bar (it changes nothing).

## 2. Apply: the same tool, the same arguments, plus `"preview_token"`

The bridge reads the touched elements again, redeems the token, then sends the same batch to `ExecuteCommands` without
`dryRun` and with `undoName` = `undo_name`: **one undo step**. The answer is the tool's result plus
`"applied_preview": true`, `changes` (created rows with their real GUIDs), `warnings`, `errors`, `effects`, `undo_name` and:

```json
"verify": {"checked": 1, "matched": 1, "mismatched": [], "outcome": "verified"}
```

`verify` reads every changed element again (property values, classifications, details, bounding boxes, existence) and
compares it with the previewed "after"; `partial` lists up to 200 rows that did not land; `not_checked` when nothing could
be read. If Archicad fails the batch, it rolls back everything and the answer is an error with `nothing_ran: true`.

## Token rules

`pv1:` + 64 random hex, kept in the bridge process only (a bridge or client restart ends every token). The Harness's
native agent and its review panel use the same bridge process; another AI app runs its own bridge and cannot redeem it.

| Bound to / rule | Refused with `reason` |
|---|---|
| never issued by this bridge process | `unknown_token` |
| single use: applied, or refused once | `already_used` |
| 15 minutes | `expired` |
| the same tool | `other_tool` |
| the same project (`GetProjectInfo` location, or `untitled@<port>`) | `other_document` |
| SHA-256 of the canonical arguments (keys lower-cased and sorted, nulls, `dry_run`, `preview_token` and `archicad_port` left out, 1 = 1.0) | `arguments_changed` |
| the **fingerprint**: SHA-256 of the project key and the "before" value of every element and field the call touches | `model_changed` |

The JSON API has no change counter, so the state check is the fingerprint (K.3 rule 7): it sees changes to the touched
elements only, not to the rest of the project. For `create_columns` / `create_slabs` it covers only the project key.

```json
{"error_code": "stale_preview", "reason": "model_changed", "message": "'Villa' changed since the preview of set_property_values (the elements it touches). Nothing was changed.",
 "retryable": true, "nothing_ran": true, "hint": "Call the tool again with dry_run=true, show the new changes, then apply with the new preview_token."}
```

## Not verified inside Archicad

CI runs against `tests/mock_archicad.py` only. NEEDS VERIFICATION in Archicad (27 and 29, with Tapir 2.2.0):

- [ASSUMPTION] A Tapir 2.2.0 build exists for each Archicad version we support (check its release assets).
- [ASSUMPTION] The dry run of `ExecuteCommands` leaves no element, no undo step and no changed tool default behind, as its
  description says, for each of the seven commands; and the apply is one Undo.
- [ASSUMPTION] The answer of `ExecuteCommands` comes back inside `addOnCommandResponse` like any Tapir command, with
  `success`, `results [{command, response}]`, `failure`, `rolledBack` as its 2.2.0 schema says.
- [ASSUMPTION] Tapir's `SetPropertyValuesOfElements` takes values as text (its `PropertyValue` schema): numbers are sent
  as text and booleans as `true` / `false`; check a length, a number and a boolean property.
- [ASSUMPTION] A Teamwork element not reserved by the user fails the batch (a failed execution result), so the dry run
  says `can_apply: false`.
- [ASSUMPTION] The official `API.GetClassificationsOfElements` answer shape the bridge reads for the "before" values.
- `MoveElements` does not answer the GUIDs of copies; the change list shows `copy of <guid>` and verify skips them.
