# Keeps stage_watch.py running: it puts the stage camera back on the stage, and
# its picture back in OBS, after the camera restarts (Dec 31 2026: two nights of
# "one of the cameras is pointed at the pillar"). Started at logon by the
# "Sisyphus stage camera" task, which runs this local file (never a
# download-and-run line; Defender blocks those, Nov 20 2026). Safe to run again:
# exits if another copy is already running. Restarts the script if it ever
# stops. What it did is in %USERPROFILE%\.sisyphus\stage-watch.log.
# Copied to the PC by hand with stage_watch.py and showcam.py (not auto-updated).
$here = Split-Path $MyInvocation.MyCommand.Path
$mutex = New-Object Threading.Mutex($false, 'Global\SisyphusStageWatch')
if (-not $mutex.WaitOne(0)) { exit 0 }
while ($true) {
    & py -3 "$here\stage_watch.py" --loop
    Start-Sleep -Seconds 30
}
