# One-time setup on Windows 10/11. In PowerShell, from this folder:
#   powershell -ExecutionPolicy Bypass -File setup\setup-windows.ps1
# Installs git, ffmpeg, Node.js and uv with winget, the Python packages, the HyperFrames renderer, the Parakeet speech
# model (about 640 MB) and the HyperFrames skills for Claude, then checks everything. Safe to run again.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$hfVersion = (Select-String -Path "tools\common.py" -Pattern '^HF_VERSION = "(.+)"').Matches[0].Groups[1].Value
$hf = "hyperframes@$hfVersion"
$env:HYPERFRAMES_SKIP_SKILLS = "1"

function Step($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
  Write-Host "winget is missing. Install 'App Installer' from the Microsoft Store, then run this script again."
  exit 1
}

Step "git, ffmpeg, Node.js, uv (winget)"
$tools = @(
  @{ cmd = "git"; id = "Git.Git" },
  @{ cmd = "ffmpeg"; id = "Gyan.FFmpeg" },
  @{ cmd = "node"; id = "OpenJS.NodeJS.LTS" },
  @{ cmd = "uv"; id = "astral-sh.uv" }
)
foreach ($t in $tools) {
  if (Get-Command $t.cmd -ErrorAction SilentlyContinue) {
    Write-Host "ok: $($t.cmd)"
  } else {
    winget install -e --id $t.id --accept-source-agreements --accept-package-agreements
    Refresh-Path
  }
}
Refresh-Path

Step "Python packages"
uv sync
if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }

Step "HyperFrames $hfVersion"
npx --yes $hf --version

Step "Parakeet speech model (once, ~640 MB)"
npx --yes $hf models install parakeet

Step "HyperFrames skills for Claude (motion graphics)"
Remove-Item Env:HYPERFRAMES_SKIP_SKILLS
npx --yes $hf skills
if ($LASTEXITCODE -ne 0) { Write-Host "skills not installed (optional): run 'npx --yes $hf skills' later" }

Step "Check"
uv run tools/doctor.py
Write-Host ""
Write-Host "Done. Quit VS Code completely and open it again (same folder), so it finds the new programs."
Write-Host "If a command was not found above, run this script again after restarting."
