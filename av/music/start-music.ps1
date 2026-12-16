# Makes sure music is playing in the comedy room. The deck's PRE-SHOW key runs this
# (Sam, Dec 15 2026: "As part of the preshow on the stream deck it should make sure music
# is playing"). It lives on the office PC as C:\Users\Sam\sisyphus-av\music\start-music.ps1.
#
# Three things can leave the room silent, and this checks each one in order:
#   1. Windows is sending sound somewhere other than the mixer. On Dec 12 2026 plugging in
#      the desk's TESmart switch moved it to "Speakers (USB Audio)"; on Nov 30 a power-off
#      moved it to the NVIDIA output. keep-music-output.ps1 (next to this file) puts it
#      back on "OUT 3-4 (BEHRINGER X-AIR)".
#   2. Spotify is closed. It gets opened.
#   3. Spotify is paused. It gets told to play. This is a real "play", not the play/pause
#      key, so pressing PRE-SHOW twice never pauses the music.
#
# It never touches the mixer (the deck does that), never signs in to anything, and writes
# what it did to start-music.log beside it. Run it with -Check to only look and report.
param([switch]$Check)

$here = Split-Path $MyInvocation.MyCommand.Path
$log = Join-Path $here 'start-music.log'

function Note($text) {
    $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $text
    Write-Output $line
    if ((Test-Path $log) -and (Get-Item $log).Length -gt 200KB) { Move-Item $log "$log.old" -Force }
    Add-Content -Path $log -Value $line
}

# Spotify's window is named after the song while one is playing ("Artist - Song") and is
# just "Spotify", "Spotify Premium" or "Spotify Free" while it is paused.
function SpotifyWindow {
    Get-Process -Name Spotify -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle } | Select-Object -First 1
}
function IsPlaying($window) {
    $window -and ($window.MainWindowTitle -notmatch '^Spotify( Premium| Free)?$')
}
function WaitFor([scriptblock]$test, $seconds) {
    $until = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $until) {
        if (& $test) { return $true }
        Start-Sleep -Milliseconds 500
    }
    return [bool](& $test)
}

Add-Type -Namespace Sisyphus -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr window, uint message, IntPtr w, IntPtr l);
'@
$WM_APPCOMMAND = 0x319
$MEDIA_PLAY = 46          # "play", which does nothing if it is already playing
$MEDIA_PLAY_PAUSE = 14    # the play/pause key, only as a second try

function Tell($window, $command) {
    [void][Sisyphus.Win]::SendMessage($window.MainWindowHandle, $WM_APPCOMMAND,
        $window.MainWindowHandle, [IntPtr]($command -shl 16))
}

# 1. Sound goes to the mixer.
$output = Join-Path $here 'keep-music-output.ps1'
if ($Check) {
    Note 'check only: nothing will be changed'
} elseif (Test-Path $output) {
    try { & $output | Out-Null } catch { Note "sound output check failed: $($_.Exception.Message)" }
} else {
    Note 'keep-music-output.ps1 is missing, so the sound output was not checked'
}

# 2. Spotify is open.
$window = SpotifyWindow
if (-not $window) {
    if ($Check) { Note 'Spotify is closed'; exit 1 }
    $exe = Join-Path $env:APPDATA 'Spotify\Spotify.exe'
    if (Test-Path $exe) { Start-Process $exe }
    else { Start-Process explorer.exe 'shell:AppsFolder\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify' }
    if (-not (WaitFor { SpotifyWindow } 30)) { Note 'Spotify did not open within 30 seconds'; exit 1 }
    Start-Sleep -Seconds 4   # let it finish signing in before asking it to play
    $window = SpotifyWindow
    Note 'Spotify was closed: opened it'
}

# 3. Spotify is playing.
if (IsPlaying $window) { Note 'music is already playing'; exit 0 }
if ($Check) { Note 'Spotify is open but paused'; exit 1 }

Tell $window $MEDIA_PLAY
if (WaitFor { IsPlaying (SpotifyWindow) } 5) { Note 'Spotify was paused: started it'; exit 0 }

Tell (SpotifyWindow) $MEDIA_PLAY_PAUSE
if (WaitFor { IsPlaying (SpotifyWindow) } 5) { Note 'Spotify was paused: started it (second try)'; exit 0 }

Note 'Spotify is open but would not start playing (signed out, or nothing picked to play)'
exit 1
