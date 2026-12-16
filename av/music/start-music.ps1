# Makes sure music is playing in the comedy room. The deck's PRE-SHOW key runs this
# (Sam, Dec 15 2026: "As part of the preshow on the stream deck it should make sure music
# is playing"). It lives on the office PC as C:\Users\Sam\sisyphus-av\music\start-music.ps1.
#
# Four things can leave the room silent, and this checks each one in order:
#   1. Windows is sending sound somewhere other than the mixer. On Dec 12 2026 plugging in
#      the desk's TESmart switch moved it to "Speakers (USB Audio)"; on Nov 30 a power-off
#      moved it to the NVIDIA output. keep-music-output.ps1 (next to this file) puts it
#      back on "OUT 3-4 (BEHRINGER X-AIR)".
#   2. Spotify is closed. It gets opened.
#   3. Spotify is paused. It gets told to play. This is a real "play", not the play/pause
#      key, so pressing PRE-SHOW twice never pauses the music.
#   4. Spotify says a song is playing but no sound leaves the PC. On Dec 15 2026 it was
#      tied to another Spotify device ("Web Player (Chrome)") and played there instead.
#      So after Spotify says it is playing, this listens to the mixer output for about
#      6 seconds. If it hears nothing and Spotify shows "Playing on <another device>",
#      it picks "This computer" in Spotify's device list and listens again. If that does
#      not bring sound, it closes and reopens Spotify ONCE, tells it to play and listens
#      again. (Reopening alone does not take the music back from another device; picking
#      "This computer" does. Tested Dec 16 2026.) A quiet gap between two songs is
#      shorter than 6 seconds, so it does not set this off.
#
# It never touches the mixer (the deck does that), never signs in to anything, and writes
# what it did to start-music.log beside it. Run it with -Check to only look and report.
# It ends with 0 when music is playing and heard, and 1 when it is not.
param([switch]$Check)

$here = Split-Path $MyInvocation.MyCommand.Path
$log = Join-Path $here 'start-music.log'

function Note($text) {
    $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $text
    Write-Host $line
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
[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr window);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr window, int how);
'@
$WM_APPCOMMAND = 0x319
$MEDIA_PLAY = 46          # "play", which does nothing if it is already playing
$MEDIA_PLAY_PAUSE = 14    # the play/pause key, only as a second try

function Tell($window, $command) {
    [void][Sisyphus.Win]::SendMessage($window.MainWindowHandle, $WM_APPCOMMAND,
        $window.MainWindowHandle, [IntPtr]($command -shl 16))
}

# Opens Spotify and waits for its window. True when the window is there.
function OpenSpotify {
    $exe = Join-Path $env:APPDATA 'Spotify\Spotify.exe'
    if (Test-Path $exe) { Start-Process $exe }
    else { Start-Process explorer.exe 'shell:AppsFolder\SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify' }
    if (-not (WaitFor { SpotifyWindow } 30)) { return $false }
    Start-Sleep -Seconds 4   # let it finish signing in before asking it to play
    return $true
}

# Tells Spotify to play until its window shows a song. "Play" is safe to repeat. The
# play/pause key is used once at the end, and only after looking again to be sure it is
# still paused, so it can never pause music that is playing.
function StartPlaying($seconds) {
    $until = (Get-Date).AddSeconds($seconds)
    do {
        $window = SpotifyWindow
        if (IsPlaying $window) { return $true }
        if ($window) { Tell $window $MEDIA_PLAY }
        if (WaitFor { IsPlaying (SpotifyWindow) } 4) { return $true }
    } while ((Get-Date) -lt $until)
    $window = SpotifyWindow
    if ($window -and -not (IsPlaying $window)) {
        Tell $window $MEDIA_PLAY_PAUSE
        if (WaitFor { IsPlaying (SpotifyWindow) } 5) { return $true }
    }
    return $false
}

# Reads how loud the sound going out of the PC to the mixer is right now (0 = silence).
# This is the same level meter Windows shows beside the device in Sound settings.
Add-Type -Language CSharp -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

namespace SisyphusMusic {
    [StructLayout(LayoutKind.Sequential)]
    public struct PROPERTYKEY { public Guid fmtid; public uint pid; }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    public struct PROPVARIANT {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public IntPtr p;
    }

    [ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPropertyStore {
        [PreserveSig] int GetCount(out uint c);
        [PreserveSig] int GetAt(uint i, out PROPERTYKEY k);
        [PreserveSig] int GetValue(ref PROPERTYKEY k, out PROPVARIANT v);
    }

    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice {
        [PreserveSig] int Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o);
        [PreserveSig] int OpenPropertyStore(int access, out IPropertyStore store);
        [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
        [PreserveSig] int GetState(out int state);
    }

    [ComImport, Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceCollection {
        [PreserveSig] int GetCount(out uint c);
        [PreserveSig] int Item(uint i, out IMMDevice d);
    }

    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator {
        [PreserveSig] int EnumAudioEndpoints(int flow, int stateMask, out IMMDeviceCollection c);
    }

    [ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioMeterInformation {
        [PreserveSig] int GetPeakValue(out float peak);
    }

    public static class MixerOutput {
        [DllImport("ole32.dll")] static extern int PropVariantClear(ref PROPVARIANT v);
        static IAudioMeterInformation meter;

        static string NameOf(IMMDevice d) {
            IPropertyStore ps;
            if (d.OpenPropertyStore(0, out ps) != 0 || ps == null) return "";
            PROPERTYKEY k = new PROPERTYKEY();
            k.fmtid = new Guid("a45c254e-df1c-4efd-8020-67d146a850e0"); // friendly name
            k.pid = 14;
            PROPVARIANT v;
            string s = "";
            if (ps.GetValue(ref k, out v) == 0) {
                if (v.vt == 31 && v.p != IntPtr.Zero) s = Marshal.PtrToStringUni(v.p);
                PropVariantClear(ref v);
            }
            return s ?? "";
        }

        // Finds "OUT 3-4 (... X-AIR)" among the plugged-in playback devices.
        // False when the mixer is off or unplugged.
        public static bool Find() {
            meter = null;
            // Made by its Windows id, not as a named class, because keep-music-output.ps1
            // runs in this same PowerShell and already has a class for that id.
            Type t = Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E"));
            var en = (IMMDeviceEnumerator)Activator.CreateInstance(t);
            IMMDeviceCollection col;
            if (en.EnumAudioEndpoints(0, 1, out col) != 0) return false;
            uint n; col.GetCount(out n);
            for (uint i = 0; i < n; i++) {
                IMMDevice d; col.Item(i, out d);
                string name = NameOf(d);
                if (name.IndexOf("OUT 3-4", StringComparison.OrdinalIgnoreCase) < 0) continue;
                if (name.IndexOf("X-AIR", StringComparison.OrdinalIgnoreCase) < 0) continue;
                Guid iid = new Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064");
                object o;
                if (d.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) return false;
                meter = (IAudioMeterInformation)o;
                return true;
            }
            return false;
        }

        // 0 = silence, 1 = full level.
        public static float Peak() {
            float p = 0;
            if (meter != null) meter.GetPeakValue(out p);
            return p;
        }
    }
}
'@

# Listens to the mixer output for up to $seconds. Answers 'heard' as soon as sound shows
# up twice, 'silent' if there was none the whole time, or 'no mixer' if the X-AIR output
# is not there (mixer off or unplugged).
function Listen($seconds) {
    try { if (-not [SisyphusMusic.MixerOutput]::Find()) { return 'no mixer' } } catch { return 'no mixer' }
    $hits = 0
    $until = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $until) {
        if ([SisyphusMusic.MixerOutput]::Peak() -gt 0.0005) { $hits++ }
        if ($hits -ge 2) { return 'heard' }
        Start-Sleep -Milliseconds 250
    }
    return 'silent'
}

# Spotify can play on another device (a phone, a browser tab, a TV) while this computer
# only shows the song. These two look at Spotify's own buttons, the way a screen reader
# does, with no mouse, no keyboard and no sign-in.
#   OtherDevice         the other device's name, read from the "Playing on ..." bar at
#                       the bottom of Spotify, or '' when it is playing on this computer.
#   PlayOnThisComputer  opens "Connect to a device" and picks "This computer". It only
#                       ever picks the entry with exactly that name, never a TV.
function SpotifyButton($name, [switch]$StartsWith) {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $window = SpotifyWindow
    if (-not $window) { return $null }
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($window.MainWindowHandle)
    $isButton = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
    foreach ($button in $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $isButton)) {
        $label = $button.Current.Name
        if ($label -eq $name -or ($StartsWith -and $label -like "$name*")) { return $button }
    }
    return $null
}
function OtherDevice {
    try {
        # Spotify only fills in its list of buttons once something asks, so ask a few times.
        for ($try = 0; $try -lt 6; $try++) {
            if (SpotifyButton 'Connect to a device') { break }
            Start-Sleep -Milliseconds 700
        }
        $bar = SpotifyButton 'Playing on ' -StartsWith
        if ($bar) { return ($bar.Current.Name -replace '^Playing on ', '') }
    } catch { }
    return ''
}
function PlayOnThisComputer {
    try {
        # A minimized Spotify does not draw its device list, so bring its window back
        # first (shown, but without taking the keyboard away from whoever is typing).
        $window = SpotifyWindow
        if ($window -and [Sisyphus.Win]::IsIconic($window.MainWindowHandle)) {
            [void][Sisyphus.Win]::ShowWindow($window.MainWindowHandle, 4)
            Start-Sleep -Seconds 1
        }
        $here = SpotifyButton 'This computer'
        if (-not $here) {
            $connect = SpotifyButton 'Connect to a device'
            if (-not $connect) { return $false }
            $connect.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern).Toggle()
            for ($try = 0; $try -lt 10 -and -not $here; $try++) {
                Start-Sleep -Milliseconds 500
                $here = SpotifyButton 'This computer'
            }
        }
        if (-not $here) { return $false }
        $here.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
        Start-Sleep -Seconds 2
        return $true
    } catch { return $false }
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
$did = 'music is already playing'
if (-not (SpotifyWindow)) {
    if ($Check) { Note 'Spotify is closed'; exit 1 }
    if (-not (OpenSpotify)) { Note 'Spotify did not open within 30 seconds'; exit 1 }
    $did = 'Spotify was closed: opened it and started it'
}

# 3. Spotify is playing.
if (-not (IsPlaying (SpotifyWindow))) {
    if ($Check) { Note 'Spotify is open but paused'; exit 1 }
    if ($did -notmatch 'closed') { $did = 'Spotify was paused: started it' }
    if (-not (StartPlaying 12)) {
        Note 'Spotify is open but would not start playing (signed out, or nothing picked to play)'
        exit 1
    }
}

# 4. The sound really reaches the mixer.
$sound = Listen 6
if ($sound -eq 'heard') { Note "$did, and sound is reaching the mixer"; exit 0 }
if ($sound -eq 'no mixer') {
    Note "$did, but the X-AIR OUT 3-4 output is not there (mixer off or unplugged), so no sound can reach the room"
    exit 1
}
$other = OtherDevice
if ($Check) {
    if ($other) { Note "Spotify is playing on another device ('$other'), so no sound is reaching the mixer" }
    else { Note 'Spotify says it is playing but no sound is reaching the mixer' }
    exit 1
}

# First fix: if Spotify is playing on another device, bring it back to this computer.
if ($other) {
    Note "$did, but no sound reached the mixer for 6 seconds: Spotify is playing on another device ('$other')"
    if (PlayOnThisComputer) {
        [void](StartPlaying 8)
        if ((Listen 8) -eq 'heard') { Note "moved Spotify from '$other' back to this computer, and sound is reaching the mixer"; exit 0 }
        Note 'picked "This computer" in Spotify but there is still no sound'
    } else {
        Note 'could not pick "This computer" in Spotify''s device list'
    }
} else {
    Note "$did, but no sound reached the mixer for 6 seconds"
}

# Second fix, once only: close and reopen Spotify.
Note 'closing and reopening Spotify once'
$window = SpotifyWindow
if ($window) { [void]$window.CloseMainWindow() }
if (-not (WaitFor { -not (Get-Process -Name Spotify -ErrorAction SilentlyContinue) } 4)) {
    Get-Process -Name Spotify -ErrorAction SilentlyContinue | Stop-Process -Force
    [void](WaitFor { -not (Get-Process -Name Spotify -ErrorAction SilentlyContinue) } 5)
}
if (-not (OpenSpotify)) { Note 'Spotify did not reopen within 30 seconds'; exit 1 }
if (-not (StartPlaying 12)) { Note 'Spotify reopened but would not start playing'; exit 1 }
if ((Listen 8) -eq 'heard') { Note 'after reopening Spotify, sound is reaching the mixer'; exit 0 }

# Reopening does not by itself take the music back from another device, so ask again.
$other = OtherDevice
if ($other -and (PlayOnThisComputer)) {
    [void](StartPlaying 8)
    if ((Listen 8) -eq 'heard') { Note "after reopening, moved Spotify from '$other' back to this computer, and sound is reaching the mixer"; exit 0 }
}

Note 'STILL SILENT after reopening Spotify. Look at Spotify: it may be playing on another device (the "Connect to a device" button), or its volume is at zero'
exit 1
