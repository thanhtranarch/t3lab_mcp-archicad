<#
.SYNOPSIS
  Install T3Lab Archicad MCP: the MCP bridge into %APPDATA%\T3LabArchicad and the server into the AI apps on this PC
  (register_mcp.py). Nothing goes into Archicad: the bridge talks to Archicad's own JSON API (Archicad 25+);
  install the Tapir add-on for the tools marked [Tapir] (github.com/ENZYME-APD/tapir-archicad-automation).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\install.ps1
  powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -Clients claude-desktop,cursor

#>
param(
    [string]$Python = "",
    [string]$Clients = "all",
    [switch]$NoRegister
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$env:PYTHONPATH = ""   # pyRevit's PYTHONPATH breaks other interpreters

function Step($text) { Write-Host "`n== $text" -ForegroundColor Cyan }

# ---------------------------------------------------------------- python
if (-not $Python) {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { $Python = (& py -3 -c "import sys; print(sys.executable)").Trim() }
    else {
        $p = Get-Command python -ErrorAction SilentlyContinue
        if ($p) { $Python = $p.Source }
    }
}
if (-not $Python -or -not (Test-Path $Python)) { throw "Python 3.8+ not found. Install it from python.org, then run this again." }
Step "Python: $Python"

# ---------------------------------------------------------------- bridge
$data = Join-Path $env:APPDATA "T3LabArchicad"
Step "Bridge -> $data"
New-Item -ItemType Directory -Force $data | Out-Null
Copy-Item "$root\bridge\t3lab_archicad_bridge.py" (Join-Path $data "bridge.py") -Force
Copy-Item "$root\bridge\t3lab_agent_bar.py" (Join-Path $data "t3lab_agent_bar.py") -Force
Copy-Item "$root\bridge\t3lab_mcp_settings.py" (Join-Path $data "t3lab_mcp_settings.py") -Force   # bridge.py settings
Copy-Item "$root\bridge\tools_snapshot.json" $data -Force
Copy-Item "$root\bridge\t3lab-host.json" $data -Force   # host descriptor: T3Lab Harness reads it next to bridge.py
Copy-Item "$root\scripts\register_mcp.py" $data -Force

# ---------------------------------------------------------------- AI apps
if (-not $NoRegister) {
    Step "Register t3lab-archicad-mcp ($Clients)"
    & $Python -I (Join-Path $data "register_mcp.py") --bridge (Join-Path $data "bridge.py") --python $Python --clients $Clients
    if ($LASTEXITCODE -eq 3) { Write-Warning "Claude Desktop is running: quit it (tray icon > Quit) and run this again to add it there." }
}

Step "Done. Open Archicad with a project, then: $Python -I `"$data\bridge.py`" status"
