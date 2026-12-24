# T3Lab Archicad MCP

> [!IMPORTANT]
> **This repository moved to [t3lab_mcp](https://github.com/thanhtranarch/t3lab_mcp), folder [`hosts/archicad`](https://github.com/thanhtranarch/t3lab_mcp/tree/main/hosts/archicad).** 1.3.0 is the last
> release here; new versions, issues and pull requests are there. An installed 1.2.4 gets 1.3.0 with its **Update** button.
> New install, every T3Lab MCP at once, in PowerShell:
>
> ```powershell
> irm https://github.com/thanhtranarch/t3lab_mcp/releases/latest/download/install.ps1 | iex
> ```

An MCP server that lets **Claude Desktop, Claude Code, Codex (ChatGPT), Cursor, VS Code Copilot, Gemini CLI, Antigravity
and Windsurf** work with **the project open in Archicad**. **Pause** on the T3Lab Agent Bar stops every change.

Unlike the other T3Lab MCPs, there is **no add-in of its own**: Archicad 25+ serves its own **JSON API** (HTTP
127.0.0.1:19723–19743), and the add-on **[Tapir](https://github.com/ENZYME-APD/tapir-archicad-automation)** adds more
commands (selection, move, delete, create columns / slabs, publish…). The bridge calls those commands directly. Tools
marked **[Tapir]** need Tapir; without it they return `tapir_missing` with install steps, and the other tools still work.

Looked at first: [tapir-archicad-mcp](https://pypi.org/project/tapir-archicad-mcp/) and
[archicad-mcp](https://pypi.org/project/archicad-mcp/) (the same JSON API + Tapir approach; none of their code is used).

```
AI app ──stdio MCP──> bridge.py (%APPDATA%\T3LabArchicad) ──HTTP 127.0.0.1:19723-19743──> Archicad JSON API (+ Tapir)
```

| | |
|---|---|
| Supported | Archicad 25+ |
| MCP server | `t3lab-archicad-mcp` |
| Ports | Archicad's JSON API, 19723–19743 |
| Data folder | `%APPDATA%\T3LabArchicad` |
| Environment variables | `T3LABARCHICAD_*` |
| Units | mm (Archicad's API uses metres: the bridge converts); elements by GUID |
| Tools | 27, all in the bridge |

Part of the T3Lab MCP family. All five share one bridge design, MCP Connection, the T3Lab Agent Bar and version 1.2.4:

| App | Repository | How it reaches the app |
|---|---|---|
| `get_status` | đọc | Archicad version, the open project, whether Tapir is installed, the selection count. Start here. |
| `query_elements` | đọc | Elements of the project by type (Wall, Slab, Zone, Door...; omit for all) with optional property values. detail=count first on big projects. |
| `get_selection` | đọc | The elements the user has selected (GUIDs and types). [Tapir] |
| `list_properties` | đọc | Property names (built-in and user-defined) for get / set_property_values. |
| `get_property_values` | đọc | Property values of elements (GUIDs) by property name. |
| `set_property_values` | ghi | Write property values: rows of {guid, property, value}. Values are text, numbers or true/false as the property expects. |
| `get_bounding_boxes` | đọc | 3D bounding boxes of elements in mm (min / max x, y, z). |
| `get_classifications` | đọc | Classification systems of the project, and the classification of elements (GUIDs). |
| `navigator_tree` | đọc | The Navigator: project map (stories, sections...), view map, layout book or publisher sets. |
| `list_stories` | đọc | Stories: index, name, level in mm. [Tapir] |
| `list_hotlinks` | đọc | Hotlinked modules and the files they come from (files Archicad reads in the background). [Tapir] |
| `select_elements` | đọc | Add elements to or remove them from the user's selection. [Tapir] |
| `highlight_elements` | đọc | Show elements in a colour on screen (no model change); empty list clears. [Tapir] |
| `move_elements` | ghi | Move (or copy) elements by a vector in mm. [Tapir] |
| `delete_elements` | ghi | Delete elements (GUIDs). One undo step in Archicad. [Tapir] |
| `create_columns` | ghi | Columns at points [x, y, z] mm, with the default column settings. [Tapir] |
| `create_slabs` | ghi | Slabs from polygons [[x, y], ...] mm at level mm, with the default slab settings. [Tapir] |
| `publish_set` | ghi | Run a publisher set (PDF, DWG, IFC... as it is set up in Archicad). Writes files. [Tapir] |
| `set_classifications` | ghi | Classify elements (writes or overwrites): rows of {guid, system (name, from get_classifications), item (the item id like Wall or a 2.1.3 code, or its name)}. |
| `list_layers` | đọc | Layers: name, hidden, locked, wireframe, intersection group, attribute index. |
| `get_element_details` | đọc | Details of elements: type, story (floor index), layer, draw order and the type's own data (wall begin / end, height...; metres become mm). [Tapir] |
| `set_element_details` | ghi | Change elements' story (floor_index), layer (layer: name from list_layers) or draw order (draw_index 1-8): rows of {guid, floor_index?, layer?, draw_index?}. Overwrites what is given, keeps the rest. [Tapir] |
| `archicad_command` | ghi | Run any Archicad JSON API command (API.*) or Tapir command (tapir=true) with its parameters. Prefer the dedicated tools. |
| `t3lab_narrate` | đọc | Tell the user what you are doing: goal + tasks first, then step=N, done=true at the end. Shown on the T3Lab Agent Bar; changes nothing. |
| `agent_cursors` | ghi | The T3Lab Agent Bar for Archicad: status, on (open the bar), pause (refuse AI changes). Only the user resumes. |

| `list_archicad_instances` | đọc | Các Archicad đang chạy (port, version, Tapir). |
| `switch_archicad_instance` | ghi | Chuyển các call sau sang Archicad khác. |

## Xem trước khi áp dụng (review before apply)

Với **Tapir 2.2.0 trở lên**, bảy tool ghi (`set_property_values`, `set_classifications`, `set_element_details`,
`move_elements`, `delete_elements`, `create_columns`, `create_slabs`) nhận `dry_run: true`: Archicad chạy thật rồi roll back
(qua lệnh `ExecuteCommands` của Tapir), trả danh sách thay đổi và một `preview_token`; gọi lại với cùng tham số và token
để áp dụng đúng thay đổi đó, **một bước Undo**, kèm kết quả kiểm tra (`verify`). `get_status` báo `capabilities: ["dry_run"]`
khi có. Tapir cũ hơn: không quảng bá, và `dry_run` / `preview_token` bị từ chối (`dry_run_unsupported`) trước khi gửi gì
tới Archicad. Chi tiết: `docs/review-before-apply.md`.

## Cài đặt

```powershell
git clone https://github.com/thanhtranarch/t3lab_mcp-archicad
powershell -ExecutionPolicy Bypass -File t3lab_mcp-archicad\scripts\install.ps1
```

The script copies the bridge into `%APPDATA%\T3LabArchicad\` and registers `t3lab-archicad-mcp` with the AI apps it finds.
Nothing goes into Archicad. Install **Tapir** from its release page (recommended) for the tools marked [Tapir].

Options: `-Clients claude-desktop,cursor` (some apps only) · `-NoRegister` · `-Python <path>`.

Check: `python -I "%APPDATA%\T3LabArchicad\bridge.py" status` (exit 0 = Archicad answers).

## Connect AI apps

The installer adds the server `t3lab-archicad-mcp` to every AI app it finds on this PC: Claude Desktop, Claude Code, Codex (ChatGPT), Cursor, VS Code (Copilot), Gemini CLI, Windsurf and Antigravity. It backs up each config file first and leaves other servers alone. Restart each AI app afterwards (Claude Desktop: tray icon › **Quit**, then open it again).

To connect again, check or remove later:

- **MCP Connection › Connect** (see [MCP Connection](#mcp-connection))
- `python -I "%APPDATA%\T3LabArchicad\bridge.py" connect [--check [--json]] [--remove] [--clients=a,b] [--dry-run] [--force]`

Any other MCP client: add this entry to its MCP config (**MCP Connection › Connect › Copy config** gives it with the real paths of this PC):

```json
{
  "mcpServers": {
    "t3lab-archicad-mcp": {
      "command": "C:\\path\\to\\python.exe",
      "args": ["-I", "C:\\Users\\<you>\\AppData\\Roaming\\T3LabArchicad\\bridge.py"]
    }
  }
}
```

## In Archicad

Nothing runs inside Archicad: the bridge talks to Archicad's own JSON API. So Pause / Resume, Agent Cursors and MCP Connection
live on the **T3Lab Agent Bar** (`python -I "%APPDATA%\T3LabArchicad\bridge.py" bar`).

The Agent Bar's footer ends with **MCP Connection** and **Update** (the same Update as the third button of the Revit / AutoCAD
ribbons and the SketchUp toolbar): a newer release on GitHub asks *Update to X.Y.Z? (installed A.B.C)*, and only on **Yes**
downloads it (SHA-256 checked) and installs it for your user in a console window. Nothing newer, no release, or offline:
it nothing to reload: no T3Lab code runs in Archicad and says *You have the latest version (A.B.C).* / *Couldn't check for updates (offline).*
Command line: `bridge.py update` (asks) or `bridge.py update --check`.

- **One Archicad slot for every bridge on this PC:** one lock file (`%APPDATA%\T3LabArchicad\slot.lock`). A call that cannot
  get the slot within `--queue-wait` (default 45 s; lane `auto` at most 10 s) returns `archicad_busy` with who holds it: it never runs late.
- **Pause:** while paused (`%APPDATA%\T3LabArchicad\paused`), write tools return `paused_by_user`; read tools still run.
- Several Archicads at once: `list_archicad_instances` / `switch_archicad_instance` (one JSON API port each).

## MCP Connection

A small window, the same file in all five T3Lab MCPs (`bridge/t3lab_mcp_settings.py`): a short version of MCP Control in T3Lab Lite. Open it from the **MCP Connection** button of the T3Lab Agent Bar (`bridge.py bar`), or `python -I "%APPDATA%\T3LabArchicad\bridge.py" settings`.

| Tab | What it does |
|---|---|
| **Connect** | One row per AI app found on this PC (Claude Desktop + Claude Code are one *Claude* row) with its state: *Connected* (read back from its file), *Update* (old bridge path, missing Python or no `-I`), *Connect*, *Retry* with the reason. *Connect all* · *Remove all* · *Check again* run `register_mcp.py` and read every file again; your own args, env and other servers are kept, each file is backed up first (newest 3 kept). *Details*: each app's config file(s), its state and what the last run wrote there. *Copy config* (*Show* to read it): the `mcpServers` JSON for other AI apps |
| **Settings** | What AI apps may do: *Read only* / *Change* / *Everything* (= `--tier` read · trusted · experimental) · blocked tools (`--deny`) · longest wait for a turn (`--queue-wait`) · audit log · pause AI changes in Archicad (the `paused` file) |

Saved in `%APPDATA%\T3LabArchicad\settings.json`. Every AI app that uses Archicad applies it from its next call: no restart. A `--tier` / `--deny` flag or a `T3LABARCHICAD_*` variable in one AI app's config still wins for that app. No MCP tool can change these settings, only you: the window, or `bridge.py settings set tier=read deny=a,b queue_wait_s=60 audit=off`. The embeddable Python has no tkinter: there the window opens `settings.json` in Notepad instead.

**Theme** (Settings tab; the T3Lab Agent Bar uses it too): *Auto* follows the app's theme when its add-in reports one; Archicad has no T3Lab add-in, so Auto draws Night; *Night* or *Paper* picks one (`bridge.py settings set theme=paper`). The colours are T3 Lattice, the design system of T3Lab Harness. On the cursors, orange marks an AI app from outside T3Lab and cyan marks T3Lab Harness; two agents at once never share a colour.

**Windows on ARM**: nothing of T3Lab runs inside Archicad; the bridge, MCP Connection and the Agent Bar run on the Python 3 you install, ARM64 included.

## Agent Cursors and the T3Lab Agent Bar

Archicad has no bar of its own: **Agent Cursors for Archicad is the T3Lab Agent Bar** (`B bar`, `B cursors on`, or the
`agent_cursors` tool). It shows each AI app's goal and tasks (`t3lab_narrate`), every step and every file it touched
(publish folders, hotlinks…), and has **Pause / Resume** for Archicad.

**T3Lab Agent Bar** (`python -I "%APPDATA%\T3LabArchicad\bridge.py" bar`) is one window for all five T3Lab MCPs on this PC: every step and every file of every AI app, scrollable, filtered by app, with **MCP Connection** and Pause / Resume. It reads `%APPDATA%\T3Lab*\activity.jsonl` (tool names, file names and times; never argument values). Shared design: [`docs/agent-cursors-ui.md`](docs/agent-cursors-ui.md).

## Tools

| Tool | Kind | What it does |
|---|---|---|
| `get_status` | read | Archicad version, the open project, whether Tapir is installed, the selection count. Start here. |
| `query_elements` | read | Elements of the project by type (Wall, Slab, Zone, Door…; omit for all) with optional property values. `detail=count` first on big projects. |
| `get_selection` | read | The elements you have selected (GUIDs and types). [Tapir] |
| `list_properties` | read | Property names (built-in and user-defined) for get / set_property_values. |
| `get_property_values` | read | Property values of elements (GUIDs) by property name. |
| `set_property_values` | write | Write property values: rows of {guid, property, value}. |
| `get_bounding_boxes` | read | 3D bounding boxes of elements in mm (min / max x, y, z). |
| `get_classifications` | read | Classification systems of the project, and the classification of elements. |
| `set_classifications` | write | Classify elements: rows of {guid, system, item}. |
| `navigator_tree` | read | The Navigator: project map (stories, sections…), view map, layout book or publisher sets. |
| `list_stories` | read | Stories: index, name, level in mm. [Tapir] |
| `list_layers` | read | Layers: name, hidden, locked, wireframe, intersection group, attribute index. |
| `list_hotlinks` | read | Hotlinked modules and the files they come from. [Tapir] |
| `get_element_details` | read | Type, story, layer, draw order and the type's own data (wall begin / end, height…; metres become mm). [Tapir] |
| `set_element_details` | write | Change elements' story, layer or draw order; keeps the rest. [Tapir] |
| `select_elements` | read | Add elements to or remove them from your selection. [Tapir] |
| `highlight_elements` | read | Show elements in a colour on screen (no model change); an empty list clears. [Tapir] |
| `move_elements` | write | Move (or copy) elements by a vector in mm. [Tapir] |
| `delete_elements` | write | Delete elements (GUIDs). One Undo step in Archicad. [Tapir] |
| `create_columns` | write | Columns at points [x, y, z] mm, with the default column settings. [Tapir] |
| `create_slabs` | write | Slabs from polygons [[x, y], …] mm at a level in mm, with the default slab settings. [Tapir] |
| `publish_set` | write | Run a publisher set (PDF, DWG, IFC… as set up in Archicad). Writes files. [Tapir] |
| `archicad_command` | write | Run any Archicad JSON API command (`API.*`) or Tapir command (`tapir=true`) with its parameters. Prefer the dedicated tools. |
| `t3lab_narrate` | read | Tell the user what you are doing: goal + tasks first, then step=N, done=true at the end. Shown on the T3Lab Agent Bar. |
| `agent_cursors` | write | The T3Lab Agent Bar for Archicad: status, on (open the bar), pause (refuse AI changes). Only you resume. |
| `list_archicad_instances` | read | Running Archicads with the JSON API (port, version, Tapir). |
| `switch_archicad_instance` | write | Send the following calls to another running Archicad. |

### Example requests

| You say | The AI app uses |
|---|---|
| "How many walls, slabs and doors are in this project?" | `query_elements detail=count` |
| "Set the Fire Rating property of the selected walls to EI 60" | `get_selection` → `set_property_values` |
| "Move these elements to the layer 'A-Furniture'" | `list_layers` → `set_element_details` |
| "Highlight every door without a classification" | `get_classifications` → `highlight_elements` |
| "Run the publisher set 'PDF – Sheets'" | `navigator_tree` → `publish_set` |

## Commands: T3Lab Agent Bar, command line, MCP tools

Everything you can do in Archicad also works from a shell (`B` = `python -I "%APPDATA%\T3LabArchicad\bridge.py"`) and, except what only you may do, from an AI app over MCP.

| Action | T3Lab Agent Bar | Command line | MCP tool |
|---|---|---|---|
| Start / stop the server | — (nothing runs in Archicad; the JSON API is Archicad's own) | `B status` says whether Archicad answers | — |
| Agent Cursors (the Agent Bar) | `B bar` | `B cursors status\|on\|pause` | `agent_cursors` (status · on · pause) |
| Resume | Resume on the Agent Bar | — (you only) | — (you only) |
| Connect AI apps | MCP Connection › Connect | `B connect [--check [--json]] [--remove]` | — |
| MCP Connection | MCP Connection | `B settings` (window) · `B settings show` · `B settings set tier=read ...` | — (you only) |
| Status | MCP Connection › Details | `B status` | `get_status` |
| Update to the latest version | Update | `B update` (asks) · `B update --check` | — (you only) |
| Any tool | — | `B call <tool> --param=value` | the tool itself |
| Check exported files | — | `B verify <file\|folder> --expect=N` | — |

Turning Agent Cursors off and Resume are yours only: an AI app may not hide its work or lift your Pause.

## Command line (CLI)

```
B help                                            # every command
B tools property                                  # tools matching a word
B help set_property_values                        # parameters: type, required, choices
B call query_elements --out=tsv --pick=guid,type  # one row per item, readable in Excel / awk
B verify "D:\Export" --ext=pdf,ifc --expect=12    # exported files exist, are not empty, have the right format

```

Same path as MCP: tier, audit, queue; Agent Cursors shows "cli". `--port=<n>` picks one Archicad (`B status` lists them). Exit codes: 0 done · 1 the tool or Archicad refused or failed (`error_code`) · 2 wrong command or arguments (nothing ran).

## Several AI apps at once · bridge options

Archicad runs one call at a time. Every bridge on this PC shares one Archicad slot (a lock file,
`%APPDATA%\T3LabArchicad\slot.lock`); the lane `auto` waits at most 10 s. A call that cannot start within `queue_wait_s` (default 45 s) does **not** run and returns `{"error_code": "archicad_busy", "nothing_ran": true, "retry_after_s": …, "running": {…}}`, so nothing changes after the AI app has given up.

Add these to the `args` of `t3lab-archicad-mcp` in an AI app's config, or set the variables (own `T3LABARCHICAD_` prefix: the `T3LAB_*` variables of T3Lab pyRevit do not affect it):

| Option | Variable | What it does |
|---|---|---|
| `--tier=read` · `trusted` · `experimental` | `T3LABARCHICAD_TIER` | `read`: read tools only · `trusted` (default): also tools that change the model or write files · `experimental`: also `archicad_command`. A tool above the tier is hidden and refused (`tier_denied`) before it reaches Archicad |
| `--deny=a,b` | `T3LABARCHICAD_DENY` | Turn some tools off for this AI app (`tool_denied`) |
| `--agent=<name>` | `T3LABARCHICAD_AGENT` | Name shown on Agent Cursors and the Agent Bar (default: the AI app's name) |
| `--lane=person` · `task` · `auto` | `T3LABARCHICAD_LANE` | Queue order (autonomous bots: `auto`). Order only, no rights |
| `--queue-wait=45` | `T3LABARCHICAD_QUEUE_WAIT_S` | Longest wait for a turn, in seconds |
| `--audit=0` | `T3LABARCHICAD_AUDIT=0` | Turn off the log `%APPDATA%\T3LabArchicad\audit\<date>.jsonl` (one line per call: agent, tool, ok / error_code, time; never arguments) |

Errors an AI app acts on are JSON `{error_code, message, retryable, nothing_ran, hint}`: `archicad_busy`, `paused_by_user`, `tapir_missing`, `tier_denied`, `tool_denied`, `archicad_not_running`, `timeout`, `bridge_error` (all from the bridge).

## Running beside other T3Lab tools

Every T3Lab MCP can run on the same PC, and T3Lab (pyRevit) too. Nothing is shared but the T3Lab Agent Bar, which reads every `activity.jsonl`; Connect only writes or removes its own server entry.

| | MCP server | Ports | Data folder | Environment variables |
|---|---|---|---|---|
| T3Lab Revit MCP | `t3lab-revit-mcp` | 48910–48918 | `%APPDATA%\T3LabRevit` | `T3LABREVIT_*` |
| T3Lab CAD MCP | `t3lab-cad-mcp` | 48900–48908 | `%APPDATA%\T3LabCAD` | `T3LABCAD_*` |
| T3Lab SketchUp MCP | `t3lab-sketchup-mcp` | 48920–48928 | `%APPDATA%\T3LabSketchUp` | `T3LABSKETCHUP_*` |
| T3Lab Archicad MCP | `t3lab-archicad-mcp` | Archicad's JSON API, 19723–19743 | `%APPDATA%\T3LabArchicad` | `T3LABARCHICAD_*` |
| T3Lab Tekla MCP | `t3lab-tekla-mcp` | 48930–48938 | `%APPDATA%\T3LabTekla` | `T3LABTEKLA_*` |
| T3Lab (pyRevit, t3lab-revit-api) | `t3lab-revit` | 48884–48894 | `%APPDATA%\T3LabAI` | `T3LAB_*` |

## Safety

- The bridge only talks to Archicad's JSON API on `127.0.0.1`.
- Every change is one Undo step in Archicad (as Archicad records it).
- **Pause** refuses every tool that changes the model or writes files; read tools still run. Only you resume.
- The tier decides what an AI app may do (MCP Connection); `archicad_command` needs `experimental`.

- `archicad_command` runs any JSON API or Tapir command: it needs the tier `experimental`.
- `publish_set` writes files where the publisher set says.

## Build and test

No build step: the bridge is Python (standard library only, 3.8+). After adding or changing a tool:
`python -I scripts/gen_tools_snapshot.py`. Package: `python scripts/package.py`.

Tests (no Archicad needed: `tests/mock_archicad.py` stands in for the JSON API and Tapir):

```bash
python -I tests/smoke_bridge.py
python -I tests/test_preview.py
python -I tests/test_register.py
python -I tests/test_settings.py
python -I scripts/gen_tools_snapshot.py --check
```

CI: `.github/workflows/ci.yml`. Notes for agents changing the code: [`AGENTS.md`](AGENTS.md).

## Troubleshooting

| Symptom | What to do |
|---|---|
| The AI app says Archicad is not reachable | Open Archicad 25+ with a project. `bridge.py status` lists the Archicads on 19723–19743 |
| The AI app does not list the server | Quit the AI app fully and open it again (Claude Desktop: tray icon › Quit). `bridge.py connect --check` shows which apps are connected |
| `archicad_busy` | Another AI app is using Archicad (see `running`) or holds the slot. Nothing ran; the AI app tries again after `retry_after_s` |
| `paused_by_user` | You paused AI changes: **Resume** on the T3Lab Agent Bar (or MCP Connection › Settings) |
| `tier_denied` / `tool_denied` | The tool is above the tier or blocked: **MCP Connection › Settings**, or the flags in that AI app's config |
| `tapir_missing` | Install the Tapir add-on (link in the message), restart Archicad. The other tools work without it |
| Logs | The bridge writes to the AI app's MCP log (stderr); calls go to `%APPDATA%\T3LabArchicad\audit\` |

## Status

**NEEDS VERIFICATION in Archicad:** the tests run against a mock Archicad (`tests/mock_archicad.py`). Tapir command names and
parameters follow the Tapir documentation and can differ between Tapir versions: `archicad_command` reaches any command when needed.

## Version history

| Version | Changes |
|---|---|
| 1.2.0 | Settings renamed **MCP Connection**: one Connect press per AI app, with the app's logo and the result of writing its config; rounded window. The Agent Bar footer has **MCP Connection** and **Update**. **Update** checks GitHub for a newer release and installs it for this user (otherwise reloads the MCP server). Agent Cursors: new cursor look, smoother gestures, labels when zoomed out. |
| 1.2.1 | Agent Cursors bar keeps its buttons when made smaller; titles shown once (caption only); a theme picked in MCP Connection applies and saves at once, and the in-app bars follow it; new T3Lab caption icon; MCP Connection is one layer (cards only). |
| 1.2.2 | The full "Agent Cursors" heading is back beside the T3Lab wordmark in the Agent Bar (Archicad, Tekla) and the SketchUp bar (the AutoCAD palette keeps it in the caption only); the Revit Agent Cursors card has a 1 px edge and a soft shadow again. |
| 1.2.3 | Rounded buttons are drawn smooth (no jagged corners) in MCP Connection and the Agent Bar; new ribbon / toolbar icons in ink + T3Lab orange (Agent Cursors, MCP Connection, Update), light and night sets. |
| 1.2.4 | **Update** works without closing the app: press Update, then reopen the app (AutoCAD: the loader is named after its build, so the new one is copied next to the locked one; Revit: the locked loader is renamed aside). Update remembers the installed build, so a release rebuilt under the same version is offered again. Agent Bar buttons and heading show their icons. |
| 1.1.0 | Default tier `trusted`: `archicad_command` now needs tier `experimental` (a tier already saved in MCP Connection is kept). Review before apply through Tapir ExecuteCommands (`dry_run` / `preview_token`). Release workflow: a push to `main` no longer replaces the files of a version that is already published (run the workflow by hand for that). |
| 1.0.0 | First release, version 1.0.0 for every T3Lab MCP (Revit, CAD, SketchUp, Archicad, Tekla): 27 tools on the JSON API + Tapir, one shared Archicad slot (`archicad_busy`), Pause on the T3Lab Agent Bar, MCP Settings. |

## License

© T3Lab
