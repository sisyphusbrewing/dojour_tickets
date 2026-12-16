# Nightly backup on the office PC (Sam, Nov 18 2026: "Can we use my PC
# currently as a back up?"). Runs at 3:15 AM from the Task Scheduler task
# "Sisyphus backup", which pulls this file from main first, so a fix here
# reaches the PC without anyone touching it. backup/setup.ps1 sets it up.
#
# What it keeps, as restic snapshots in C:\SisyphusBackup\restic (the PC's 2 TB
# second drive still has no partition): the show recordings and clips, the OBS and Companion
# settings, the Companion backups in Downloads, a copy of this repo and a
# dump of the staff database. Since Nov 30 2026 the same snapshots are also
# copied to the NAS (see "A second copy on the NAS" below), which keeps every
# night for two weeks, a week for two months and a month for a year. This PC
# keeps the last 3 nights once the NAS has them. restic stores each file
# only once, so 30 nights of the same recordings take the space of one.
#
# When it's done it tells the database whether it worked (device_heartbeat),
# and Sam gets an email if it failed or stops running (schedule_notify.py).
# The log says counts and sizes only, never file contents.

$ErrorActionPreference = 'Continue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$state = "$env:USERPROFILE\.sisyphus"
$conf = Get-Content "$state\backup.env" -ErrorAction Stop | ConvertFrom-StringData
$env:RESTIC_REPOSITORY = $conf.RESTIC_REPOSITORY
$env:RESTIC_PASSWORD_FILE = "$state\restic-pass.txt"
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$log = "$state\backup.log"
# winget installs restic as restic_<version>_windows_amd64.exe in its own
# package folder, which isn't always on PATH (found Nov 20 2026). Use the
# newest one there, so a winget upgrade is picked up by itself.
$restic = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\restic.restic*\restic*.exe" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
if (-not $restic) { $restic = (Get-Command restic -ErrorAction Stop).Source }
$problems = @()
function Say($text) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $text" | Add-Content $log }

Say 'Backup starting.'

# A fresh copy of the repo (it's public, so no login is needed).
$staging = "$state\backup-staging"
New-Item -ItemType Directory -Force $staging | Out-Null
try {
    Invoke-WebRequest -UseBasicParsing 'https://github.com/sisyphusbrewing/dojour_tickets/archive/refs/heads/main.zip' -OutFile "$staging\dojour_tickets-main.zip"
} catch { $problems += 'repo download failed' }

# The staff database (tickets, schedule, clock, pay sheet, ...), with the
# read-only "backup_reader" login Sam OKed on Nov 18 2026. Its password is
# only in db-pass.txt on this PC. -Fc is pg_dump's own format, which
# pg_restore can put back whole or one table at a time.
$pgDump = "$env:USERPROFILE\sisyphus-backup\pgsql\bin\pg_dump.exe"
if ($conf.PG_HOST -and (Test-Path $pgDump) -and (Test-Path "$state\db-pass.txt")) {
    $env:PGPASSWORD = (Get-Content "$state\db-pass.txt" -Raw).Trim()
    $env:PGSSLMODE = 'require'
    & $pgDump -h $conf.PG_HOST -p 5432 -U $conf.PG_USER -d postgres -n public -Fc --no-owner --no-privileges -f "$staging\supabase-public.dump" 2>> $log
    if ($LASTEXITCODE -ne 0) { $problems += 'database dump failed' }
    else { Say "Database dump $([math]::Round((Get-Item "$staging\supabase-public.dump").Length / 1MB, 1)) MB." }
    Remove-Item Env:PGPASSWORD
} else { Say 'Database dump skipped (not set up yet).' }

# What to keep. A folder that isn't there is skipped, not an error.
$paths = @(@(
    "$env:USERPROFILE\Videos",               # OBS recordings + "Sisyphus clips"
    "$env:APPDATA\obs-studio",               # OBS scenes, profiles, settings
    "$env:APPDATA\companion",                # Stream Deck / Companion config
    "$state",                                # these settings + logs (the restic password stays out, below)
    $staging
) | Where-Object { Test-Path $_ })
$paths += Get-ChildItem "$env:USERPROFILE\Downloads\*" -File -Include 'companion-backup-*', 'sisyphus-deck-merged-*', 'companion-live-*' -ErrorAction SilentlyContinue | ForEach-Object FullName

$out = & $restic backup --tag nightly --exclude "$state\restic-pass.txt" --exclude "$state\heartbeat-code.txt" --exclude "$state\db-pass.txt" --exclude "$env:APPDATA\obs-studio\logs" --exclude "$env:APPDATA\obs-studio\crashes" @paths 2>&1
if ($LASTEXITCODE -ne 0) { $problems += "restic backup exit $LASTEXITCODE"; Say ($out | Select-Object -Last 5 | Out-String) }
else { Say (($out | Select-String 'Added to the repository|processed') -join ' | ') }

# Sundays: read back a slice of the stored data to prove it's still good.
if ((Get-Date).DayOfWeek -eq 'Sunday') {
    & $restic check --read-data-subset=5% 2>&1 | Add-Content $log
    if ($LASTEXITCODE -ne 0) { $problems += 'restic check found a problem' }
}

# A second copy on the NAS (Sam, Nov 30 2026: the Synology arrived and he made
# it a folder and a login, "officepc", whose password is kept only in this
# PC's Windows credential store). restic copies the snapshots across as they
# are, still encrypted with the same password, so the NAS holds nothing
# readable. To point it somewhere else, put NAS_REPOSITORY=\\<name>\sisyphus\restic
# in backup.env. Once a copy has worked, a night without one counts as a
# problem and Sam is told (see below for how often); before that it is only
# noted in the log.
$nas = if ($conf.NAS_REPOSITORY) { $conf.NAS_REPOSITORY } else { '\\sisyphus.lan\sisyphus\restic' }
$nasWorked = "$state\nas-copy-ok.txt"
$nasNote = 'no NAS copy'
$nasProblem = $null

# Is the NAS really at that address? (Dec 14 2026.) The NAS dropped off the
# network on Dec 7 2026 and the router handed its address to another device,
# twice. So before this PC offers the NAS login to whatever answers there, it
# checks the network card's own number (the MAC), which no other device has.
# A new NAS would need NAS_MAC=<its number> in backup.env.
$nasMac = if ($conf.NAS_MAC) { $conf.NAS_MAC } else { '90-09-D0-A7-0C-8F' }
# The NAS is found by its name, "sisyphus.lan", not by a number (Dec 15 2026).
# The router gives the NAS whatever address is free and keeps that name
# pointing at it, so when the address moves (it did twice in Dec 2026, and
# the saved login stopped working each time) nothing here has to change.
# Windows keeps a login per exact name, so the saved "officepc" login, this
# line and the recordings job must all spell it the same way.
$nasHost = $nas.TrimStart('\').Split('\')[0]
$nasThere = $false
$nasIp = $nasHost
if ($nasHost -notmatch '^\d+\.\d+\.\d+\.\d+$') {
    $nasIp = Resolve-DnsName $nasHost -Type A -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress } | Select-Object -First 1 -ExpandProperty IPAddress
}
if ($nasIp) {
    ping -n 2 -w 1000 $nasIp | Out-Null
    $seen = Get-NetNeighbor -IPAddress $nasIp -ErrorAction SilentlyContinue | Where-Object { $_.LinkLayerAddress -and $_.State -ne 'Unreachable' }
    $nasThere = [bool]($seen | Where-Object { ($_.LinkLayerAddress -replace '[^0-9A-Fa-f]', '') -eq ($nasMac -replace '[^0-9A-Fa-f]', '') })
}

if ($nasThere -and (Test-Path (Split-Path $nas -Parent))) {
    $fromLocal = @('--from-repo', $conf.RESTIC_REPOSITORY, '--from-password-file', "$state\restic-pass.txt")
    if (-not (Test-Path "$nas\config")) {
        # First night: make the NAS store, cut the same way as the PC's so nothing is stored twice.
        & $restic -r $nas init --copy-chunker-params @fromLocal 2>&1 | Add-Content $log
        if ($LASTEXITCODE -ne 0) { $nasProblem = 'could not start the NAS copy' }
    }
    if (-not $nasProblem) {
        & $restic -r $nas copy @fromLocal 2>&1 | Select-Object -Last 3 | Add-Content $log
        if ($LASTEXITCODE -ne 0) { $nasProblem = "NAS copy exit $LASTEXITCODE" }
    }
    if (-not $nasProblem) {
        & $restic -r $nas forget --tag nightly --group-by host --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune 2>&1 | Select-Object -Last 3 | Add-Content $log
        if ($LASTEXITCODE -ne 0) { $nasProblem = 'NAS forget/prune failed' }
    }
    if (-not $nasProblem) {
        $nasSnaps = (& $restic -r $nas snapshots --json 2>$null | ConvertFrom-Json).Count
        $nasNote = "NAS copy $nasSnaps snapshots"
        Set-Content $nasWorked (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    }
} else { $nasProblem = 'NAS not reachable' }

# How many nights the NAS has gone without a copy, and whether to tell Sam
# tonight. (Sam, Dec 11 2026: "repeat failures get fixed, not reported".) The
# NAS was off the network from Dec 7 2026 and the same "backup failed" email
# went out every morning for over a week, though this PC's own backup worked
# every one of those nights. So a missing NAS is now said on the first night
# and then once a week, not daily. The nights in between still say it in the
# note, which the 10-minute check-in carries, so it is never hidden.
$nasNights = 0
if ($nasProblem) {
    Say "NAS: $nasProblem."
    if (Test-Path $nasWorked) {
        $last = [datetime]::MinValue
        [void][datetime]::TryParse((Get-Content $nasWorked -Raw).Trim(), [ref]$last)
        $nasNights = [math]::Max(1, [int]((Get-Date).Date - $last.Date).TotalDays)
        if ($nasNights % 7 -eq 1) { $problems += "$nasProblem for $nasNights night$(if ($nasNights -ne 1) { 's' }), this PC's own copy is fine" }
        else { $nasNote = "NAS away $nasNights nights, this PC's own copy is fine" }
    } else { $nasNote = "NAS copy not working yet ($nasProblem)" }
}

# The staff database, one small file a night, kept for 60 nights beside the
# store (Dec 14 2026). It is about 1 MB, so it costs nothing, and it means the
# short history below never shortens how far back the database can be put back.
$dumps = Join-Path (Split-Path $conf.RESTIC_REPOSITORY -Parent) 'db-dumps'
if (Test-Path "$staging\supabase-public.dump") {
    New-Item -ItemType Directory -Force $dumps | Out-Null
    Copy-Item "$staging\supabase-public.dump" "$dumps\supabase-public-$(Get-Date -Format 'yyyy-MM-dd').dump" -Force
    Get-ChildItem "$dumps\supabase-public-*.dump" | Sort-Object Name -Descending | Select-Object -Skip 60 | Remove-Item -Force
}

# How long this PC's own store keeps a night (Dec 5 2026). The long history,
# 14 nights, 8 weeks and 12 months, lives on the NAS, which has room for it.
# This PC's store sits on the same disk as the videos themselves, and with the
# long history it had grown to 224 GB: every show recording stayed in it for
# months after it was cleared from Videos, and on Dec 5 2026 the disk filled
# up in the middle of cutting a show. So once tonight's copy to the NAS has
# worked, this PC keeps only the last 3 nights.
# On a night the NAS copy did not work, nothing is dropped here beyond the
# long history, so no night is lost before the NAS has it. That has a cost:
# with the NAS gone for a week in Dec 2026 the store grew from 198 to 365 GB
# and the disk was filling up again. Dropping history that has no second
# copy can't be undone, so it is Sam's call, not this script's: only when
# backup.env has KEEP_NIGHTS_NAS_AWAY=7 (or another number) does this PC keep
# just that many nights while the NAS is away, and 3 once the disk is under
# 150 GB free. Without that line it keeps the long history, as before.
# "--group-by host" matters: without it restic sorts the nights into piles by
# which folders and files were backed up, a new Companion backup file in
# Downloads starts a new pile, and "keep 3" keeps 3 of every pile.
$repoDrive = Get-PSDrive -Name ($conf.RESTIC_REPOSITORY.Substring(0, 1)) -ErrorAction SilentlyContinue
$tight = $repoDrive -and ($repoDrive.Free / 1GB) -lt 150
$keepAway = 0
[void][int]::TryParse("$($conf.KEEP_NIGHTS_NAS_AWAY)", [ref]$keepAway)
if (-not $nasProblem) {
    & $restic forget --tag nightly --group-by host --keep-daily 3 --prune 2>&1 | Add-Content $log
} elseif ($keepAway -gt 0) {
    $keepNights = if ($tight) { [math]::Min(3, $keepAway) } else { $keepAway }
    & $restic forget --tag nightly --group-by host --keep-daily $keepNights --prune 2>&1 | Add-Content $log
} else {
    & $restic forget --tag nightly --group-by host --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune 2>&1 | Add-Content $log
}
if ($LASTEXITCODE -ne 0) { $problems += 'restic forget/prune failed' }

$drive = Get-PSDrive -Name ($conf.RESTIC_REPOSITORY.Substring(0, 1)) -ErrorAction SilentlyContinue
$freeGb = if ($drive) { [math]::Round($drive.Free / 1GB) } else { -1 }
$snaps = (& $restic snapshots --json 2>$null | ConvertFrom-Json).Count
if ($freeGb -ge 0 -and $freeGb -lt 100) { $problems += "backup drive has only $freeGb GB free" }

$ok = $problems.Count -eq 0
$note = if ($ok) { "$snaps snapshots, $freeGb GB free, $nasNote" } else { ($problems -join '; ') + " ($snaps snapshots, $freeGb GB free)" }
Say "Backup finished. ok=$ok. $note"
& "$PSScriptRoot\heartbeat.ps1" -BackupOk $ok -Note $note
