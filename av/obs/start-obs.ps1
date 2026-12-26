# start-obs.ps1
#
# WHAT IT DOES
#   Starts OBS on the office PC so that it comes up ready to record, even after
#   a power cut. The PC's Startup shortcut for OBS runs this local file instead
#   of obs64.exe itself:
#     powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\Users\Sam\sisyphus-av\obs\start-obs.ps1
#
# WHY (Dec 25 2026; the same thing happened Nov 30 2026)
#   When the PC loses power, OBS never gets to say goodbye. On its next start it
#   finds its own "I was running" marker and stops on a box, "OBS Studio Crash
#   Detected", waiting for someone to click. Until someone does, nothing can
#   record and the deck's START SHOW key talks to nobody. On Dec 25 it sat
#   there from 4:51 PM until we happened to look, the night before a show.
#   OBS 33 has no setting or start-up flag that skips the box. The marker is a
#   file named run_<something> in %APPDATA%\obs-studio\.sentinel, so this
#   script removes those files first and OBS starts as if it had closed cleanly.
#   Repeat failures get fixed, not reported.
#
# RULES IT FOLLOWS
#   - If OBS is already running it does nothing at all: it never touches the
#     marker of a running OBS, and never starts a second one.
#   - It only deletes files named run_* inside OBS's own .sentinel folder.
#   - It starts OBS the plain way (no Safe Mode), from OBS's own folder, which
#     OBS needs to find its parts.
#   - It writes one line per start to start-obs.log beside this file.
#   The trade-off: after a real OBS crash the box would have offered Safe Mode.
#   That offer is gone. Safe Mode turns off the plugin that records each
#   camera, so we never wanted it here anyway.
#
# The file is copied to the PC by hand (not auto-updated).
param(
    [string]$Obs = 'C:\Program Files\obs-studio\bin\64bit\obs64.exe',
    [switch]$DryRun   # say what it would do, change nothing
)
$here = Split-Path $MyInvocation.MyCommand.Path
$log = Join-Path $here 'start-obs.log'
function Say($text) {
    $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $text
    if ($DryRun) { Write-Output "(dry run) $line" } else { Add-Content -Path $log -Value $line }
}

if (Get-Process -Name obs64 -ErrorAction SilentlyContinue) {
    Say 'OBS is already running; nothing done'
    exit 0
}
if (-not (Test-Path $Obs)) {
    Say "OBS not found at $Obs; nothing done"
    exit 1
}

$sentinel = Join-Path $env:APPDATA 'obs-studio\.sentinel'
$markers = @(Get-ChildItem -Path $sentinel -Filter 'run_*' -File -ErrorAction SilentlyContinue)
foreach ($m in $markers) {
    if (-not $DryRun) { Remove-Item -LiteralPath $m.FullName -Force -ErrorAction SilentlyContinue }
}
if ($markers.Count) { Say "cleared $($markers.Count) leftover marker(s) from an unclean stop" }

if ($DryRun) { Say 'would start OBS'; exit 0 }
Start-Process -FilePath $Obs -WorkingDirectory (Split-Path $Obs)
Say 'started OBS'
