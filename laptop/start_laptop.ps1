# Starts both laptop programs: face recognition and the Baxi page.
# Usage:  .\start_laptop.ps1            or   .\start_laptop.ps1 -Pi http://10.0.0.5:5000
# Add -Activity to also tell Baxi one word about what you are doing, such as "code" or "fun" (see activity.py).
param([string]$Pi = "http://baxi.local:5000", [switch]$Activity)
$python = Join-Path (Split-Path $PSScriptRoot) ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { Write-Host "Set up the laptop first: see docs\SETUP_LAPTOP.md"; exit 1 }
$face = Start-Process $python -ArgumentList "face_to_pi.py", "--pi", $Pi -WorkingDirectory $PSScriptRoot -PassThru
$busy = if ($Activity) { Start-Process $python -ArgumentList "activity.py", "--pi", $Pi -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Minimized }
try { & $python (Join-Path $PSScriptRoot "talk_app.py") --pi $Pi }
finally { foreach ($p in $face, $busy) { if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id } } }
