# AGENTS.md — T3Lab Archicad MCP

**This repository moved to [t3lab_mcp](https://github.com/thanhtranarch/t3lab_mcp) (`hosts/archicad`): change the code there, not here.** Only the last release
(`.github/workflows/last-release.yml`) is kept here, for copies up to 1.2.4 that still ask this repository for updates.

| Part | Path | Notes |
|---|---|---|
| Bridge (MCP stdio + tools) | `bridge/t3lab_archicad_bridge.py` | Standard library only, Python 3.8+, runs with `-I`. Tools are `@tool(...)` functions calling Archicad's JSON API (`ac`) or Tapir (`tapir`). Lengths mm in tools, metres on the wire (`MM`). |
| Archicad slot | `Slot` in the bridge | One lock file for every bridge on the PC; `archicad_busy` (`nothing_ran`) past `--queue-wait`. |
| Agent Bar | `bridge/t3lab_agent_bar.py`, `bridge/t3lab_mcp_settings.py` + `tests/test_settings.py` | Same file in all five T3Lab MCP repos. Pause / Resume for Archicad = `%APPDATA%\T3LabArchicad\paused`. |
| Mock | `tests/mock_archicad.py` | JSON API + Tapir stand-in; add the commands a new tool uses. |

Rules:
- After adding or changing a tool: `python -I scripts/gen_tools_snapshot.py`.
- Gates (CI): `python -I scripts/gen_tools_snapshot.py --check`, `python -I tests/smoke_bridge.py`, `python -I tests/test_preview.py`, `python -I tests/test_register.py`, `python scripts/package.py`.
- Error codes: `archicad_busy`, `paused_by_user`, `tapir_missing`, `tier_denied`, `tool_denied`, `archicad_not_running`, `timeout`, `bridge_error`, `stale_preview`, `dry_run_unsupported`. Keep them stable.
- Review before apply (`docs/review-before-apply.md`): needs Tapir >= 2.2.0 (`ExecuteCommands` with `dryRun`). A tool gets `dry_run` / `preview_token` only through `PREVIEW_PLANS` (a plan made of commands `ExecuteCommands` accepts). Never send `dryRun` to Archicad outside that path: a command that does not know it would just run.
- `bridge/t3lab-host.json` is the host descriptor T3Lab Harness reads (ports, health app, data folder, server name, `--agent` / `--lane` variables, execute tools). It ships in the release zip and next to `bridge.py`. Change it with the bridge constants it mirrors: `python -I tests/test_host_descriptor.py` (CI) checks they match. `tests/test_host_descriptor.py` is the same file in all five repos.
- Show on model (Agent Cursors for Archicad, docs §8): `show_on_model()` in the bridge highlights what a create / modify step changed via Tapir `HighlightElements`, clears after 3.5 s; off while `%APPDATA%\T3LabArchicad\show_on_model.off` exists. Test: `tests/test_show_on_model.py`.
- Shared across the T3Lab MCPs (change together): the activity block, `tests/test_cursor_layout.py` + `tests/cursor_layout_cases.json`, `bridge/t3lab_agent_bar.py`, `docs/agent-cursors-ui.md`, the CLI words, the version (1.2.4 for every T3Lab MCP).
- Nothing here is verified inside Archicad by CI. Say "NEEDS VERIFICATION in Archicad" for behaviour you could not run.
