# Keeps track_sun.py running: the front taproom's track lights follow the sun
# (Sam, Dec 25 2026). Started at logon by the "Sisyphus track lights" task, which
# runs this local file (never a download-and-run line; Defender blocks those,
# Nov 20 2026). Safe to run again: exits if another copy is already running.
# Restarts the script if it ever stops. What it did is in track-sun.log.
$here = Split-Path $MyInvocation.MyCommand.Path
$mutex = New-Object Threading.Mutex($false, 'Global\SisyphusTrackSun')
if (-not $mutex.WaitOne(0)) { exit 0 }
while ($true) {
    & py -3 "$here\track_sun.py" --loop
    Start-Sleep -Seconds 30
}
