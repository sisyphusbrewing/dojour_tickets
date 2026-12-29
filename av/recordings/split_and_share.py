"""
Sisyphus - cut each night's show recording into one clip per comic and put
it on Google Drive (Sam, Nov 4 2026).

Runs on the office PC (DESKTOP-8QOGQGK) every morning at 4 AM from Task
Scheduler (setup.ps1 makes the task; the task runs run-recordings.ps1, which
pulls the newest copy of this file and then runs it). For every OBS recording it hasn't
handled yet:

1. Finds the show it belongs to (public.show_nights) and the stage timer
   presses during it (public.stage_timer_events): START when a comic goes
   up, STOP CLOCK when they're off.
2. If nobody pressed START, finds the sets from the audio instead: it
   transcribes the recording (faster-whisper) and splits at the host's
   intros ("give it up for ... everybody"), naming each clip after the comic
   the host names. Only if that finds nothing does the whole show go up as
   "unsorted" for booking@ to trim.
3. Cuts one clip per set with ffmpeg (picture copied as it is, sound leveled to a normal
   listening volume, 15 s padding each side).
   The longest set is the headliner.
4. Checks the picture 5 minutes in: nearly black, or not looking like the
   stage (%USERPROFILE%\\.sisyphus\\stage-reference.png), gets a CAMERA note
   so booking@ is told and the headliner isn't sent a black video.
5. Uploads the full show and every clip with rclone to
   gdrive:Sisyphus Recordings/<date> <show> <time>/, makes a view-only link,
   and adds a row to public.recordings. recording_mail.py (GitHub Actions,
   9 AM) emails the headliner their link.
6. Moves Drive recordings older than 14 days to the NAS and deletes local
   recordings 7 days after they were uploaded, the backup cameras' own files
   included.

Settings live in %USERPROFILE%\\.sisyphus\\recordings.env (never in the repo):
    RECORDER_PASSWORD=...      password of the staff login "recorder"
    OBS_DIR=C:\\Users\\Sam\\Videos  (where OBS saves recordings)

    python split_and_share.py            do it
    python split_and_share.py --dry-run  print what it would cut and upload
"""
import difflib
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

SUPABASE_URL = "https://idsdwkubqnavkazlteis.supabase.co"
ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imlkc2R3a3VicW5hdmthemx0ZWlzIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTAwOTA2MTMsImV4cCI6MjEwNTY2NjYxM30.EUnNEOHYlNup7nBFvs--pCiyis-NYPiL_TeoiMEjDRQ"  # public anon key, same as staff.js
LOGIN = "recorder@sisyphusbrewing.com"
REMOTE = "gdrive:Sisyphus Recordings"
CHICAGO = ZoneInfo("America/Chicago")
PAD = timedelta(seconds=15)
MIN_SET = timedelta(seconds=60)       # shorter than this was a mis-press
# Two weeks on Google Drive, then the NAS (Sam, Dec 5 2026, picked "2 weeks on
# Drive, archive on the NAS"). It was 60 days, but shows add 7 to 14 GB a night
# and Drive holds 180 GB with everything else in it, so 60 days never fit: on
# Dec 5 2026 Drive had 19 GB left. recording_mail.py tells comics the same
# number of days (its KEEP_DAYS), and test_split_and_share keeps the two equal.
KEEP_DRIVE_DAYS = 14
# By name, not by number: the router moves the NAS's address but keeps this
# name on it (Dec 15 2026). The saved NAS login on the PC is for this name.
NAS_ARCHIVE = r"\\sisyphus.lan\sisyphus\recordings"   # NAS_RECORDINGS in recordings.env overrides it
KEEP_LOCAL_DAYS = 7
ROOM_TO_SPARE = 5 * 1024 ** 3       # bytes kept free while cutting, for OBS and Windows
HOME = Path(os.environ.get("USERPROFILE") or Path.home())
STATE_DIR = HOME / ".sisyphus"
DONE_FILE = STATE_DIR / "recordings-done.json"
# The size in bytes of every recording already handled, so a recording that was only RENAMED is not
# taken for a new one. On Nov 25 2026 the four Gabby Bryan recordings (Nov 13-14) had been renamed
# ("2026-11-13 Early.mp4"...); the 4 AM run cut them again from scratch and uploaded the clips over
# the ones whose sound had been lined up by hand, and Gabby got out-of-sync videos a second time.
SIZES_FILE = STATE_DIR / "recordings-done-sizes.json"
STAGE_REF = STATE_DIR / "stage-reference.png"  # a good stage frame, 320x180 gray
COMICS_FILE = STATE_DIR / "comics.txt"          # comics who play here, one per line, to fix Whisper's spelling
OUT_DIR = HOME / "Videos" / "Sisyphus clips"
VIDEO = (".mkv", ".mp4", ".mov")
DRY = "--dry-run" in sys.argv
# Re-cutting a recording made before Nov 17 2026, when OBS had no audio sync offset and the sound ran
# ~0.79 s ahead of the picture (the camera picture comes over the network, late):
#     python split_and_share.py --redo "2026-11-14 18-03-45.mp4" --audio-delay 0.79
AUDIO_DELAY = float(sys.argv[sys.argv.index("--audio-delay") + 1]) if "--audio-delay" in sys.argv else 0.0
REDO = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--redo"]
# Every clip's sound is brought up to a normal listening level (Sam, Dec 28 2026: "I just watched
# Jake's video and it was hard to hear the sound"; he OKed a test copy made this way: "that's
# better"). What OBS records off the board is far too quiet for a phone: eight clips from Dec 12
# to Dec 26 measured -22 to -35 LUFS, and phones and YouTube expect about -16. So each clip's
# sound is: rumble under 80 Hz cut, a small lift at 4 kHz so words are crisper, quiet lines and
# loud lines pulled closer together, then the whole thing set to -16 LUFS with peaks kept under
# -1.5 dB. The picture is never re-made, only copied. The raw recording on the PC is not changed.
# --no-level cuts the sound exactly as recorded.
LEVEL = "--no-level" not in sys.argv
LEVEL_LUFS = -16
LEVEL_SOUND = ("highpass=f=80,equalizer=f=4000:t=q:w=1:g=4,"
               "acompressor=threshold=-32dB:ratio=3:attack=10:release=250:makeup=6,"
               f"loudnorm=I={LEVEL_LUFS}:TP=-1.5:LRA=11,aresample=48000")

# Host intros: "please give a warm welcome to the very funny Mike Lester, everybody!"
INTRO = re.compile(r"welcome|give it up|make (it|some|a lot of) (loud|noise)|make it loud|round of applause|"
                   r"hands together|next comic|keep it loud for your", re.I)
NOT_INTRO = re.compile(r"comedy (debut|review)|one more time|everyone we|friends we", re.I)
OUTRO = re.compile(r"one more time for|keep it (going|loud) for|good ?night|thank(s| you)( all| guys)?( so much)? for "
                   r"coming", re.I)
EVERYBODY = re.compile(r"everybody|everyone|y'all", re.I)
NAME_BEFORE = re.compile(r"([A-Z][\w'-]+(?: [A-Z][\w'-]+){1,2}),? (?:everybody|everyone)")
NAME_AFTER = re.compile(r"(?:for|to|welcome) ([A-Z][\w'-]+(?: [A-Z][\w'-]+){1,2})")
SELF_NAME = re.compile(r"(?i:my name is|I'm) ([A-Z][\w'-]+(?: [A-Z][\w'-]+)?)")
OUTRO_NAME = re.compile(r"(?:one more time for|keep it (?:going|loud) for|[Cc]ome on,?) ([A-Z][\w'-]+(?: [A-Z][\w'-]+){1,2})")
AUDIO_MIN_SET = 150    # s; anything shorter between intros is the host's bit, folded into the set before
BREAK = 240            # s without speech = the show's over (or it's the break between shows)
MUSIC = 120            # s; Whisper writes walk-in music as one endless "lyric" line, real speech lines are short
ONE_SET_MAX = 90 * 60  # a file with no intros shorter than this is one set (OBS was restarted at the walk-on)
CAMERA_DARK = 15       # mean brightness (0-255) 5 min in; a lit stage is ~65, a dead camera ~0
CAMERA_SIMILAR = 0.2   # SSIM against the stage reference; good nights 0.34-0.74, Nov 8 (aimed at a table) 0.002


def load_env():
    env = STATE_DIR / "recordings.env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def sign_in():
    r = requests.post(f"{SUPABASE_URL}/auth/v1/token?grant_type=password",
                      headers={"apikey": ANON_KEY, "Content-Type": "application/json"},
                      json={"email": LOGIN, "password": os.environ["RECORDER_PASSWORD"]}, timeout=30)
    r.raise_for_status()
    return {"apikey": ANON_KEY, "Authorization": "Bearer " + r.json()["access_token"]}


def rest(h, table, params):
    r = requests.get(f"{SUPABASE_URL}/rest/v1/{table}", headers=h, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def recording_start(path):
    """OBS names files by their start time: 2026-11-06 19-02-11.mkv (local time)."""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})[ _](\d{2})-(\d{2})-(\d{2})", path.stem)
    if m:
        return datetime(*map(int, m.groups()), tzinfo=CHICAGO)
    return datetime.fromtimestamp(path.stat().st_ctime, CHICAGO)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return timedelta(seconds=float(out))


def find_sets(events, rec_start, rec_end):
    """Pairs each START with the STOP (or next START) after it."""
    sets, current = [], None
    for e in events:
        at = ts(e["at"])
        if e["kind"] == "start":
            if current and at - current < MIN_SET:
                continue  # pressed again to pick another length: same set
            if current:
                sets.append((current, at))
            current = at
        elif current:
            sets.append((current, at))
            current = None
    if current:
        sets.append((current, rec_end))
    return [(max(a - PAD, rec_start), min(b + PAD, rec_end)) for a, b in sets if b - a >= MIN_SET]


def timer_covers_show(sets, rec_start, rec_end):
    """True when the stage timer presses can be trusted to cut the show: at least two sets that
    together cover half the recording. Fewer means someone pressed it once or twice and forgot."""
    covered = sum(((b - a) for a, b, *_ in sets), timedelta())
    return len(sets) >= 2 and covered >= (rec_end - rec_start) / 2


def transcribe(src):
    """[{start, end, text}] in seconds from the file start. GPU if the CUDA wheels are there, else CPU."""
    for d in glob.glob(str(Path(sys.prefix) / "Lib/site-packages/nvidia/*/bin")):
        os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    import numpy as np
    from faster_whisper import WhisperModel
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
    except Exception:
        model = WhisperModel("small", device="cpu", compute_type="int8")
    # ffmpeg decodes (the pip PyAV build doesn't match faster-whisper's decode_audio).
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le",
                          "-"], capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
    segments, _ = model.transcribe(audio, language="en", beam_size=1, vad_filter=True,
                                   condition_on_previous_text=False)
    return [{"start": round(s.start, 1), "end": round(s.end, 1), "text": s.text.strip()} for s in segments]


def intro_name(window, known):
    m = NAME_BEFORE.search(window) or NAME_AFTER.search(window)
    return fix_name(m.group(1), known) if m else None


def fix_name(name, known):
    """Whisper spells comics creatively ("Kellyn", "Ahmaq Alaf", "Med"): snap to a known name when close."""
    full = {k.lower(): k for k in known}
    first = {k.split()[0].lower(): k for k in known if " " in k}
    pool = full if " " in name else {**first, **full}
    hit = difflib.get_close_matches(name.lower(), list(pool), n=1, cutoff=0.6)
    return pool[hit[0]] if hit else name


def find_name(segs, a, b, known):
    """No name in the intro: comics say it in the first minute and a half or in the sign-off
    ("thank you, I'm Kellen Schneider"), and the host says it on the way out ("one more time for ...")."""
    for lo, hi, pat in ((a, a + 90, SELF_NAME), (b - 90, b + 5, SELF_NAME), (b - 60, b + 30, OUTRO_NAME)):
        for s in segs:
            if lo <= s["start"] <= hi and pat.search(s["text"]):
                return fix_name(pat.search(s["text"]).group(1), known)
    return None


def audio_sets(segs, total, known=()):
    """Set boundaries from host intros: [(start_s, end_s, name or None)].

    A set starts at an intro line that names someone "... everybody" (within the
    next two lines) and runs to the next intro. Intros less than a minute and a
    half apart are one walk-on (the host's bits before the real intro), so the
    last of them wins, and anything under 2.5 minutes is folded into the set
    before. The stretch before the first intro is the host's opener. The last
    set ends at the final "one more time for ..." / "thanks for coming", and any
    set ends early at 4 minutes without speech (the break between two shows).
    A file with no intros at all is one set (OBS was restarted at the walk-on).
    """
    if not segs:
        return []
    intros = []
    for i, s in enumerate(segs):
        window = " ".join(x["text"] for x in segs[i:i + 3])
        every = EVERYBODY.search(window)
        hosted = every and not NOT_INTRO.search(window[:every.end()])
        # Or no "everybody" but it names a comic we know: "Please give it up for Gabby Bryan." (Nov 14 6 PM)
        named = not NOT_INTRO.search(s["text"]) and names_known_comic(s["text"], known)
        if INTRO.search(s["text"]) and (hosted or named):
            if intros and s["start"] - intros[-1][0] < 90:
                intros.pop()
            intros.append((s["start"], intro_name(window, known)))
    if not intros and total > ONE_SET_MAX:
        return []
    first = segs[0]["start"]
    starts = [(first, None)] + intros if not intros or intros[0][0] - first >= MIN_SET.total_seconds() else intros
    raw = []
    for k, (a, name) in enumerate(starts):
        if k + 1 < len(starts):
            b = starts[k + 1][0]
        else:
            ends = [s["end"] for s in segs if s["start"] > a + MIN_SET.total_seconds() and OUTRO.search(s["text"])]
            b = min(ends[-1] + 5, total) if ends else total
        after = [s for s in segs if a + MIN_SET.total_seconds() <= s["start"] < b]
        for prev, nxt in zip(after, after[1:]):
            if nxt["start"] - prev["end"] >= BREAK or nxt["end"] - nxt["start"] >= MUSIC:
                b = prev["end"] + 5
                break
        if b - a < AUDIO_MIN_SET:
            if raw and raw[-1][1] == a:  # the host's bit right after a set: keep it with that set
                raw[-1][1] = b
            continue
        raw.append([a, b, name])
    named = [[a, b, name or find_name(segs, a, b, known)] for a, b, name in raw if b - a >= MIN_SET.total_seconds()]
    merged = []
    for a, b, name in named:
        # The host re-introducing the same comic ("Lahiru" then "Lehiro", Nov 14 8 PM) is one set.
        if merged and merged[-1][1] == a and same_name(merged[-1][2], name):
            merged[-1][1] = b
            continue
        merged.append([a, b, name])
    return [tuple(x) for x in merged]


def names_known_comic(text, known):
    """True when an intro line names someone on the comics list (snapped for Whisper's spelling)."""
    m = NAME_AFTER.search(text)
    return bool(m) and fix_name(m.group(1), known) in set(known)


def same_name(x, y):
    if not x or not y:
        return False
    x, y = x.lower(), y.lower()
    return x == y or difflib.SequenceMatcher(None, x.split()[0], y.split()[0]).ratio() >= 0.6


def known_names(h, title):
    """The headliner (show title), %USERPROFILE%\\.sisyphus\\comics.txt (one comic per line) and every comic
    we've scored, for fixing Whisper's spelling."""
    names = {title}
    if COMICS_FILE.exists():
        names |= {line.strip() for line in COMICS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}
    try:
        names |= {r["comedian"] for r in rest(h, "comic_scores", {"select": "comedian"}) if r.get("comedian")}
    except Exception:
        pass
    return sorted(names)


def camera_check(src, dur):
    """None if the picture looks like the stage 5 minutes in, else a CAMERA note."""
    at = min(300.0, dur.total_seconds() / 2)
    frame = STATE_DIR / "check-frame.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(src), "-frames:v", "1",
                    "-vf", "scale=320:180,format=gray", str(frame)], check=True)
    y = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(frame), "-vf",
                        "signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.search(r"YAVG=([\d.]+)", y)
    if m and float(m.group(1)) < CAMERA_DARK:
        return f"CAMERA: the picture is nearly black {at / 60:.0f} min in (brightness {float(m.group(1)):.0f}/255)"
    if STAGE_REF.exists():
        s = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(frame), "-i", str(STAGE_REF), "-lavfi", "ssim",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"All:([\d.]+)", s)
        if m and float(m.group(1)) < CAMERA_SIMILAR:
            return f"CAMERA: the picture {at / 60:.0f} min in doesn't look like the stage (similarity {float(m.group(1)):.2f})"
    return None


def slug(text):
    return re.sub(r"[^A-Za-z0-9 ,'&()-]+", "", text).strip()[:80]


def cut_command(src, at, length, dest, level=True):
    """The ffmpeg line that cuts one clip. The picture is always copied as it is; with `level` the
    sound is made over through LEVEL_SOUND, without it the sound is copied too."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", str(at), "-i", str(src)]
    if AUDIO_DELAY:
        # Recordings made before OBS got its audio sync offset (Nov 17 2026): the sound is ~0.79 s ahead of
        # the picture, so take the sound from slightly earlier in the file.
        # -itsoffset (not an earlier -ss) so it also works for a clip that starts at 0:00, the full show
        # and the first comic (Nov 18: those came out unshifted).
        cmd += ["-itsoffset", str(AUDIO_DELAY), "-ss", str(at), "-i", str(src), "-map", "0:v:0", "-map", "1:a:0"]
    cmd += ["-t", str(length)]
    if level:
        cmd += ["-c:v", "copy", "-af", LEVEL_SOUND, "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-c", "copy"]
    return cmd + ["-movflags", "+faststart", str(dest)]


def cut(src, rec_start, a, b, dest):
    if DRY:
        print(f"  cut {a - rec_start} to {b - rec_start} -> {dest.name}")
        return
    at, length = (a - rec_start).total_seconds(), (b - a).total_seconds()
    if LEVEL:
        # If the leveling fails for any reason the comic still gets a clip, just a quiet one.
        if subprocess.run(cut_command(src, at, length, dest, level=True), check=False).returncode == 0:
            return
        print(f"  could not level the sound of {dest.name}; cutting it as recorded")
    subprocess.run(cut_command(src, at, length, dest, level=False), check=True)


def upload(local, folder):
    path = f"{REMOTE}/{folder}/{local.name}"
    if DRY:
        print(f"  upload {local.name} -> {path}")
        return path, None
    subprocess.run(["rclone", "copyto", str(local), path], check=True)
    link = subprocess.run(["rclone", "link", path], capture_output=True, text=True, check=True).stdout.strip()
    return path, link


def save_row(h, row):
    if DRY:
        return
    if not row.get("note"):
        row.pop("note", None)
    r = requests.post(f"{SUPABASE_URL}/rest/v1/recordings", params={"on_conflict": "starts_at,part"},
                      headers={**h, "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates"},
                      json=row, timeout=30)
    if r.status_code == 400 and "note" in row and "note" in r.text:  # recordings.note migration not applied yet
        print(f"  (no recordings.note column; note was: {row.pop('note')})")
        return save_row(h, row)
    r.raise_for_status()


def read_book(path, must=False):
    """What a small notes file (.json) holds, or {} when it isn't there.

    On Dec 5 2026 the office PC's disk filled up in the middle of a run and two
    of these files were left empty (0 bytes). An empty file isn't valid JSON, so
    every run after that would have stopped at its first line, clean-up included,
    and the disk would never have been cleared. An empty or broken file now
    counts as "nothing noted yet". The one exception is the list of recordings
    already handled (must=True): starting that over would cut and upload every
    recording still on the PC again, over clips fixed by hand, so a broken one
    stops the run with a plain message instead.
    """
    try:
        text = path.read_text()
    except FileNotFoundError:
        return {}
    try:
        found = json.loads(text)
        if isinstance(found, dict):
            return found
    except ValueError:
        pass
    if must:
        sys.exit(f"{path.name} is empty or damaged. Not guessing which recordings are done: "
                 f"put back the newest good copy, then run again.")
    print(f"{path.name} was empty or damaged; starting it fresh.")
    return {}


def write_book(path, what):
    """Save a notes file in one step: written beside itself first, then swapped
    in. A full disk then leaves the old file as it was, never an empty one."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(what, indent=1))
    os.replace(tmp, path)


def room_for(src, folder):
    """True when the disk has room to cut this recording (Dec 5 2026).

    Cutting writes the whole show once more plus one clip per comic, so it
    needs about twice the recording's size; 5 GB more is left for OBS and
    Windows. Without room the recording is left for the next run, and nothing
    half-written is uploaded or sent to a comic.
    """
    need = 2 * src.stat().st_size + ROOM_TO_SPARE
    return shutil.disk_usage(folder).free >= need


def piece_label(out, src, rec_start):
    """'' for the first OBS file of a show, else 'from 8.54PM' (Nov 19 2026).

    OBS sometimes saves one show as several files (the Nov 19 open mic came out
    as three). Each file used to be cut as the same "<show> - full show.mp4"
    and the same database rows, so each upload overwrote the one before. Now
    the first file a show sees keeps the plain names and every later file gets
    its recording's start time added. The pick is kept in the show's folder
    (pieces.json) so a re-run gives a file the same name again.
    """
    book = out / "pieces.json"
    seen = read_book(book)
    if src.name not in seen:
        local = rec_start.astimezone(CHICAGO)
        clock = f"{local.hour % 12 or 12}.{local.minute:02d}{'PM' if local.hour >= 12 else 'AM'}"
        seen[src.name] = f"from {clock}" if seen else ""
        write_book(book, seen)
    return seen[src.name]


def handle(h, src):
    rec_start = recording_start(src)
    dur = duration(src)
    rec_end = rec_start + dur
    r = requests.post(f"{SUPABASE_URL}/rest/v1/rpc/recording_shows", headers=h, timeout=30,
                      json={"p_from": (rec_start - timedelta(hours=2)).isoformat(), "p_to": rec_end.isoformat()})
    r.raise_for_status()
    shows = r.json()
    if not shows:
        print(f"{src.name}: no show on the calendar then, skipping")
        return True
    # The show whose start is closest to when the recording began.
    show = min(shows, key=lambda s: abs(ts(s["starts_at"]) - rec_start))
    starts = ts(show["starts_at"])
    local = starts.astimezone(CHICAGO)
    hour = f"{local.hour % 12 or 12}{'' if not local.minute else f'.{local.minute:02d}'}{'PM' if local.hour >= 12 else 'AM'}"
    folder = slug(f"{local:%Y-%m-%d} {show['title']} {hour}")
    out = OUT_DIR / folder
    out.mkdir(parents=True, exist_ok=True)
    events = rest(h, "stage_timer_events", {"select": "kind,at", "order": "at",
                                            "at": [f"gte.{rec_start.isoformat()}", f"lte.{rec_end.isoformat()}"]})
    sets = [(a, b, None) for a, b in find_sets(events, rec_start, rec_end)]
    notes = []
    if sets and not timer_covers_show(sets, rec_start, rec_end):
        # Nov 13 2026: one press for the first comic and none after, so the "headliner" clip was
        # the opener and Gabby Bryan's set never got its own clip. Too few presses = use the audio.
        print(f"{src.name}: the stage timer only covers part of the show, finding the sets from the audio")
        sets = []
    if not sets:
        print(f"{src.name}: no stage timer presses, finding the sets from the audio")
        segs = transcribe(src)
        (out / f"{src.stem} transcript.json").write_text(json.dumps(segs, indent=0))
        found = audio_sets(segs, dur.total_seconds(), known_names(h, show["title"]))
        sets = [(max(rec_start + timedelta(seconds=a) - PAD, rec_start), min(rec_start + timedelta(seconds=b) + PAD, rec_end), n)
                for a, b, n in found]
        if sets:
            notes.append("Sets found from the host's intros (nobody pressed the stage timer); names are from the audio.")
    camera = camera_check(src, dur)
    if camera:
        notes.append(camera)
    print(f"{src.name}: {show['title']} {local:%a %b %d %I:%M %p}, {len(sets)} set(s)" + "".join(f"\n  {n}" for n in notes))

    piece = piece_label(out, src, rec_start)
    tail = f", {piece}" if piece else ""        # file names: "... - full show, from 8.54PM.mp4"
    more = f" ({piece})" if piece else ""       # database part: "unsorted (from 8.54PM)"
    if piece:
        print(f"  another recording of the same show, named {piece!r} so it doesn't overwrite the first")
    full = out / f"{folder} - full show{tail}.mp4"
    cut(src, rec_start, rec_start, rec_end, full)
    parts = [(("full" if sets else "unsorted") + more, rec_start, rec_end, full, " ".join(notes) or None)]
    if sets:
        longest = max(range(len(sets)), key=lambda i: sets[i][1] - sets[i][0])
        for i, (a, b, name) in enumerate(sets):
            part = "headliner" if i == longest else f"set {i + 1}"
            label = slug(name) if name else part
            dest = out / f"{folder} - {label}{tail}.mp4"
            cut(src, rec_start, a, b, dest)
            parts.append((part + more, a, b, dest, None))
    for part, a, b, local_file, note in parts:
        path, link = upload(local_file, folder)
        save_row(h, {"show_title": show["title"], "starts_at": show["starts_at"], "part": part,
                     "clip_start": a.isoformat(), "clip_end": b.isoformat(), "drive_path": path, "link": link,
                     "note": note})
    return True


def renamed_copy(name, size, done, sizes):
    """The earlier name of a recording that was handled already and has since been renamed, or None.
    Two different show recordings are a gigabyte or so each and never the same size to the byte."""
    old = sizes.get(str(size))
    if old and old != name and name not in done:
        return old
    return None


def nas_archive():
    """The NAS folder show videos are kept in for good, or None when the NAS can't be reached."""
    nas = os.environ.get("NAS_RECORDINGS") or NAS_ARCHIVE
    return nas if Path(nas).parent.exists() else None


def copy_clips_to_nas():
    """Put a copy of every clip still on this PC on the NAS, in the same folders as on Drive.

    It goes over the club's own network, a minute or two a night. Because the
    NAS then already holds each video, moving it off Drive two weeks later
    needs no download: rclone sees the same file is there and only removes the
    Drive one.
    """
    nas = nas_archive()
    if DRY or not nas or not OUT_DIR.exists():
        return False
    done = subprocess.run(["rclone", "copy", str(OUT_DIR), nas, "--include", "*.{mp4,mkv,mov}"], check=False)
    if done.returncode:
        print(f"Copying clips to the NAS ended with a problem (rclone exit {done.returncode}); trying again tomorrow.")
    return not done.returncode


def archive_old_drive_videos():
    """Move Drive videos older than two weeks to the NAS, keeping their folders.

    rclone copies each file to the NAS (or finds it already there), checks the
    copy against the original, and only then removes it from Drive, for good
    and not into Drive's trash (the trash still counts against Drive's space
    for 30 days). When the NAS can't be reached nothing is removed from Drive
    at all: a video is never deleted without its copy. Folders whose names
    start with "_" (camera and lineup check pictures) are left alone.
    Returns False when it couldn't run.
    """
    nas = nas_archive()
    if not nas:
        print("The NAS can't be reached, so old Drive videos stay on Drive tonight. Drive may fill up.")
        return False
    done = subprocess.run(["rclone", "move", REMOTE, nas, "--min-age", f"{KEEP_DRIVE_DAYS}d",
                           "--exclude", "_*/**", "--drive-use-trash=false"], check=False)
    if done.returncode:
        print(f"Moving old Drive videos to the NAS ended with a problem (rclone exit {done.returncode}); "
              f"whatever wasn't copied is still on Drive.")
    subprocess.run(["rclone", "rmdirs", REMOTE, "--leave-root"], check=False)
    return not done.returncode


def clear_backup_cameras(obs, done, cutoff):
    """Delete the backup cameras' files once they are a week old (Sam, Dec 5 2026:
    "We need to clean up the video files once we are done with them").

    Each show also records the gimbal camera and the crowd camera by themselves,
    into "OBSBOT backup" and "Crowd cam backup" beside the main recordings. They
    are only there in case the main picture is bad. Nothing ever cleared them,
    and by Dec 5 2026 they were 109 GB and the office PC's disk was full in the
    middle of cutting a show. Any folder there whose name ends in "backup" is
    treated the same way, so a third camera needs no change here.

    A backup file is kept while a main recording from the same night (started
    within 12 hours of it) still waits to be cut: if that one turns out to have
    a bad picture, the backup is what saves the show.
    """
    waiting = [p.stat().st_mtime for p in obs.iterdir()
               if p.is_file() and p.suffix.lower() in VIDEO and p.name not in done]
    gone = 0
    for folder in obs.iterdir():
        if not (folder.is_dir() and folder.name.lower().endswith("backup")):
            continue
        for p in folder.iterdir():
            if not (p.is_file() and p.suffix.lower() in VIDEO):
                continue
            made = p.stat().st_mtime
            if datetime.fromtimestamp(made, timezone.utc) >= cutoff:
                continue
            if any(abs(made - w) < 12 * 3600 for w in waiting):
                continue
            try:
                size = p.stat().st_size
                p.unlink()
                gone += size
            except OSError as err:
                print(f"Couldn't remove an old backup-camera file ({type(err).__name__}); trying again tomorrow.")
    if gone:
        print(f"Cleared {gone / 1024 ** 3:.1f} GB of backup-camera files more than {KEEP_LOCAL_DAYS} days old.")


def cleanup(done):
    if DRY:
        return
    archive_old_drive_videos()
    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_LOCAL_DAYS)
    for name, when in list(done.items()):
        if ts(when) < cutoff:
            for p in [Path(os.environ["OBS_DIR"]) / name]:
                if p.exists():
                    p.unlink()
    clear_backup_cameras(Path(os.environ["OBS_DIR"]), done, cutoff)
    for folder in OUT_DIR.glob("*"):
        if folder.is_dir() and datetime.fromtimestamp(folder.stat().st_mtime, timezone.utc) < cutoff:
            # A show folder can hold a "transcripts" folder too; unlinking a
            # folder is "Access denied" on Windows and stopped the Nov 18 run.
            # One folder that won't go must not stop the rest.
            try:
                shutil.rmtree(folder)
            except OSError as err:
                print(f"Couldn't remove an old clips folder ({type(err).__name__}); trying again tomorrow.")


def main():
    load_env()
    STATE_DIR.mkdir(exist_ok=True)
    done = read_book(DONE_FILE, must=True)
    sizes = read_book(SIZES_FILE)
    h = sign_in()
    obs = Path(os.environ.get("OBS_DIR") or HOME / "Videos")
    # Clear out what is old enough BEFORE cutting anything, so last week's files
    # make room for last night's (Dec 5 2026: the disk filled mid-cut and the
    # clean-up at the end never ran).
    cleanup(done)
    # Note the size of every handled recording that is still here (also those handled before Nov 26 2026).
    for p in obs.iterdir():
        if p.name in done and p.suffix.lower() in VIDEO:
            sizes[str(p.stat().st_size)] = p.name
    short = False
    # Skip a file OBS may still be writing (changed in the last 10 minutes).
    fresh = datetime.now().timestamp() - 600
    for src in sorted(p for p in obs.iterdir() if p.suffix.lower() in VIDEO):
        if REDO and src.name not in REDO:
            continue
        if (src.name in done and src.name not in REDO) or src.stat().st_mtime > fresh:
            continue
        if src.name not in REDO and renamed_copy(src.name, src.stat().st_size, done, sizes):
            # Handled already under another name: remember the new name and leave its clips alone.
            print(f"{src.name}: handled before under another name; not cutting it again.")
            if not DRY:
                done[src.name] = datetime.now(timezone.utc).isoformat()
                write_book(DONE_FILE, done)
            continue
        if not DRY and not room_for(src, OUT_DIR if OUT_DIR.exists() else obs):
            print(f"{src.name}: NOT ENOUGH DISK SPACE to cut it; left for the next run.")
            short = True
            continue
        try:
            # A fresh sign-in for every file: the login lasts an hour and one show's transcript can take
            # longer, so on Sun Nov 15 the 8 PM upload failed with 401 and waited a day.
            h = sign_in()
            if handle(h, src) and not DRY:
                done[src.name] = datetime.now(timezone.utc).isoformat()
                write_book(DONE_FILE, done)
                sizes[str(src.stat().st_size)] = src.name
        except Exception as ex:  # one bad file must not stop the rest
            print(f"{src.name}: FAILED {ex}")
    if not DRY:
        write_book(SIZES_FILE, sizes)
    copy_clips_to_nas()
    cleanup(done)
    if short:
        sys.exit(3)  # the log's last line then reads "exit 3": a recording is waiting for disk space


if __name__ == "__main__":
    main()
