# keep-music-output.ps1
#
# WHAT IT DOES
#   Keeps the room music going to the mixer. Spotify plays to whatever Windows
#   calls the "default playback device". That must be the mixer's USB output
#   "OUT 3-4 (... BEHRINGER X-AIR)", which feeds the MUSIC channel (ch 3/4) on
#   the XR18. Once a minute this script looks at the Windows default. If it is
#   anything else, it sets it back and writes one line to watchdog.log.
#
# WHY (Sam, Dec 12 2026)
#   The default has drifted twice and the comedy room went silent both times:
#   Nov 30 2026 to the NVIDIA monitor output after a power-off, and Dec 12 2026
#   to "Speakers (USB Audio)" (the TESmart KVM). Repeat failures get fixed, not
#   reported.
#
# RULES IT FOLLOWS
#   - Finds the mixer output by pattern ("OUT 3-4" and "X-AIR"), because Windows
#     sometimes renames it (the "2- " prefix appeared Nov 30).
#   - If the mixer output is not there (mixer off or unplugged) it changes
#     nothing and says so in the log at most once an hour.
#   - Silent when all is well. Log is trimmed so it stays small.
#   - Touches only the Windows default playback device. Not the mixer, not
#     Spotify, not OBS, not Companion.
#
# RUN BY
#   Scheduled task "Sisyphus music output" (every minute + at logon), through
#   run-hidden.vbs so no window flashes. To switch it off: disable that task.

$ErrorActionPreference = 'Stop'
$dir       = Split-Path -Parent $MyInvocation.MyCommand.Path
$logFile   = Join-Path $dir 'watchdog.log'
$missStamp = Join-Path $dir 'last-missing.txt'

function Write-WatchdogLog([string]$text) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $text
    Add-Content -Path $logFile -Value $line -Encoding UTF8
    $all = @(Get-Content -Path $logFile)
    if ($all.Count -gt 500) { $all | Select-Object -Last 400 | Set-Content -Path $logFile -Encoding UTF8 }
}

try {
Add-Type -Language CSharp -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace SisyphusAudio {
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
        [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice d);
    }

    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
    class MMDeviceEnumeratorCom { }

    // Undocumented but long-stable Windows interface that Sound settings itself uses.
    [ComImport, Guid("F8679F50-850A-41CF-9C72-430F290290C8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IPolicyConfig {
        [PreserveSig] int GetMixFormat();
        [PreserveSig] int GetDeviceFormat();
        [PreserveSig] int ResetDeviceFormat();
        [PreserveSig] int SetDeviceFormat();
        [PreserveSig] int GetProcessingPeriod();
        [PreserveSig] int SetProcessingPeriod();
        [PreserveSig] int GetShareMode();
        [PreserveSig] int SetShareMode();
        [PreserveSig] int GetPropertyValue();
        [PreserveSig] int SetPropertyValue();
        [PreserveSig] int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string id, int role);
    }

    [ComImport, Guid("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9")]
    class PolicyConfigCom { }

    public class Endpoint { public string Id; public string Name; }

    public static class Playback {
        [DllImport("ole32.dll")] static extern int PropVariantClear(ref PROPVARIANT v);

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

        // Every playback device that is plugged in and enabled.
        public static List<Endpoint> Active() {
            var list = new List<Endpoint>();
            var en = (IMMDeviceEnumerator)(new MMDeviceEnumeratorCom());
            IMMDeviceCollection col;
            int hr = en.EnumAudioEndpoints(0, 1, out col);
            if (hr != 0) Marshal.ThrowExceptionForHR(hr);
            uint n; col.GetCount(out n);
            for (uint i = 0; i < n; i++) {
                IMMDevice d; col.Item(i, out d);
                string id; d.GetId(out id);
                list.Add(new Endpoint { Id = id, Name = NameOf(d) });
            }
            return list;
        }

        // role: 0 = console, 1 = multimedia, 2 = communications. Null if none.
        public static Endpoint Default(int role) {
            var en = (IMMDeviceEnumerator)(new MMDeviceEnumeratorCom());
            IMMDevice d;
            if (en.GetDefaultAudioEndpoint(0, role, out d) != 0 || d == null) return null;
            string id; d.GetId(out id);
            return new Endpoint { Id = id, Name = NameOf(d) };
        }

        public static void SetDefault(string id, int role) {
            var pc = (IPolicyConfig)(new PolicyConfigCom());
            int hr = pc.SetDefaultEndpoint(id, role);
            if (hr != 0) Marshal.ThrowExceptionForHR(hr);
        }
    }
}
'@

    # 1. Find the mixer's music output by pattern.
    $target = [SisyphusAudio.Playback]::Active() |
        Where-Object { $_.Name -match 'OUT 3-4' -and $_.Name -match 'X-AIR' } |
        Select-Object -First 1

    if (-not $target) {
        # Mixer off or unplugged: change nothing, mention it at most once an hour.
        $due = $true
        if (Test-Path $missStamp) {
            $due = ((Get-Date) - (Get-Item $missStamp).LastWriteTime).TotalMinutes -ge 60
        }
        if ($due) {
            $cur = [SisyphusAudio.Playback]::Default(1)
            $curName = if ($cur) { $cur.Name } else { 'none' }
            Write-WatchdogLog "X-AIR OUT 3-4 not found (mixer off or unplugged). Default left as '$curName'. Nothing changed."
            Set-Content -Path $missStamp -Value (Get-Date -Format s) -Encoding UTF8
        }
        exit 0
    }
    if (Test-Path $missStamp) { Remove-Item $missStamp -Force -Confirm:$false }

    # 2. Check the two roles Spotify and Windows sounds use; fix any that drifted.
    $was = @()
    foreach ($role in 0, 1) {
        $cur = [SisyphusAudio.Playback]::Default($role)
        if (-not $cur -or $cur.Id -ne $target.Id) {
            $curName = if ($cur) { $cur.Name } else { 'none' }
            if ($was -notcontains $curName) { $was += $curName }
            [SisyphusAudio.Playback]::SetDefault($target.Id, $role)
        }
    }
    if ($was.Count -gt 0) {
        Write-WatchdogLog "Default playback was '$($was -join "' / '")'. Set back to '$($target.Name)'."
    }
}
catch {
    try { Write-WatchdogLog "ERROR: $($_.Exception.Message)" } catch { }
    exit 1
}
