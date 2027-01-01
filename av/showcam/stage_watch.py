"""Puts the stage camera back on the stage by itself after it restarts.

Runs on the office PC, all the time (run-stage-watch.ps1 keeps it up). Nothing to install
beyond Python.

Why it exists (Dec 31 2026): Sam, two nights running: "One of the cameras isn't pointed at
the stage" and "I think one of the cameras is pointed at the pillar?". The stage camera
(the OBSBOT Tail 2 on the pillar, "Media" in OBS) had dropped off the network at 6:16 PM and
come back at 8:27 PM. Two things go wrong every time that camera restarts, and neither
says so:

  1. It wakes up facing the pillar. That is simply where it sits after power-on; it does
     not go back to its saved "Stage" shot by itself.
  2. OBS keeps showing the last picture it got and still says "playing", so the backup
     file of that night's 7 PM show was one still picture of an empty stage. When the
     camera is back OBS does not reconnect, and OBS's own "restart" does nothing.

So once a minute this looks at both and fixes what it finds:

  - Aim: it asks the camera where it is pointing and compares that with its saved shot
    (preset 0, "Stage"). Off by more than 2 degrees on two looks in a row, it sends the
    camera back to the saved shot. This is the same call START SHOW makes, it does not
    touch OBS, and it is done even while a show records: a two-second move beats an hour
    of pillar. It never saves or changes a preset, so re-saving the shot moves the target.
  - Picture: it reads OBS's clock for the camera twice, three seconds apart. A clock that
    stands still is a dead picture. If the camera's video answers again, it makes OBS
    reopen the camera by writing the source's own settings back unchanged.
    NEVER while OBS is recording: it waits for the recording to end.

It gives up politely instead of fighting: at most 3 re-aims an hour (someone may be moving
the camera on purpose) and one reopen every 5 minutes. It cannot power the camera off and
on: when the camera's video stays dead (it answered "500" for an hour on Dec 31) somebody
has to hold its power button, and the log says so.

What it did is in %USERPROFILE%\\.sisyphus\\stage-watch.log. It prints no names or secrets.

    python stage_watch.py            one look, then stop (never re-aims: that takes two looks
                                     in a row, which only --loop remembers)
    python stage_watch.py --loop     look once a minute, forever
    python stage_watch.py --dry-run  say what it would do, change nothing
"""
import argparse
import json
import socket
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import showcam  # noqa: E402  (the OBS client and the camera list live there)

LOG_FILE = showcam.HOME / ".sisyphus" / "stage-watch.log"
STAGE_INPUT = showcam.STAGE_INPUT      # "Media"
PRESET_ID = 0                          # the saved "Stage" shot START SHOW recalls

DEGREES_PER_STEP = 0.075               # the camera counts pan and tilt in steps this big
OFF_BY_DEGREES = 2.0                   # further than this from the saved shot is "off"
LOOKS_BEFORE_MOVING = 2                # off on this many looks in a row before it moves
MAX_AIMS_PER_HOUR = 3                  # then it stops: someone may be aiming it by hand
REOPEN_EVERY = 5 * 60                  # seconds between tries at reopening OBS's picture
CLOCK_GAP = 3                          # seconds between the two reads of OBS's clock
LOOK_EVERY = 60                        # seconds between looks


# ---------------------------------------------------------------------------
# Asking the camera
# ---------------------------------------------------------------------------
def saved_shot(ip, timeout=3):
    """The camera's saved stage shot as {"yaw", "pitch"}, or None when the camera does not
    answer (off the network, or its control service has hung)."""
    try:
        with urllib.request.urlopen(f"http://{ip}/camera/sdk/ptz/preset", timeout=timeout) as r:
            presets = json.loads(r.read().decode("utf-8", "replace")).get("presetList") or []
    except Exception:
        return None
    for p in presets:
        if p.get("id") == PRESET_ID and "yaw" in p and "pitch" in p:
            return {"yaw": float(p["yaw"]), "pitch": float(p["pitch"])}
    return None


def read_position_reply(reply):
    """Pan and tilt in degrees from the camera's answer to "where are you pointing".

    The answer is 8 bytes of envelope, then 90 50, four half-bytes of pan, four of tilt, FF.
    Each is a signed 16-bit count of 0.075 degree steps. Returns None if it isn't that."""
    body = reply[8:]
    if len(body) < 11 or body[0] != 0x90 or body[1] != 0x50 or body[10] != 0xFF:
        return None

    def signed(four):
        n = 0
        for b in four:
            n = (n << 4) | (b & 0x0F)
        return n - 0x10000 if n & 0x8000 else n

    return {"yaw": signed(body[2:6]) * DEGREES_PER_STEP, "pitch": signed(body[6:10]) * DEGREES_PER_STEP}


def where_pointing(ip, timeout=2):
    """Where the camera points now, {"yaw", "pitch"} in degrees, or None. The camera's web
    page has no way to ask this; its VISCA port (UDP 52381) does."""
    ask = bytes.fromhex("01 10 00 05 00 00 00 01 81 09 06 12 FF")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout)
            s.sendto(ask, (ip, 52381))
            reply, _ = s.recvfrom(64)
    except Exception:
        return None
    return read_position_reply(reply)


def video_answers(ip, timeout=4):
    """True when the camera will hand out its video. Its port stays open even when it
    won't (Dec 31 2026: it answered "500" for an hour), so this asks properly. Asking
    starts no stream, so it is fine during a show."""
    ask = (f"DESCRIBE rtsp://{ip}/stream1 RTSP/1.0\r\nCSeq: 1\r\nAccept: application/sdp\r\n\r\n").encode()
    try:
        with socket.create_connection((ip, 554), timeout=timeout) as s:
            s.sendall(ask)
            first = s.recv(256).split(b"\r\n")[0]
    except Exception:
        return False
    return first.startswith(b"RTSP/1.0 200")


def go_to_saved_shot(ip, timeout=5):
    """Send the camera to its saved stage shot: the call START SHOW makes."""
    body = json.dumps({"operation": "call", "id": PRESET_ID}).encode()
    req = urllib.request.Request(f"http://{ip}/camera/sdk/ptz/preset", data=body, method="PUT",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


class Camera:
    """The real camera. The tests hand in a pretend one with the same five questions."""
    saved_shot = staticmethod(saved_shot)
    where_pointing = staticmethod(where_pointing)
    video_answers = staticmethod(video_answers)
    go_to_saved_shot = staticmethod(go_to_saved_shot)


# ---------------------------------------------------------------------------
# One look
# ---------------------------------------------------------------------------
def is_off(now, shot):
    return (abs(now["yaw"] - shot["yaw"]) > OFF_BY_DEGREES
            or abs(now["pitch"] - shot["pitch"]) > OFF_BY_DEGREES)


def picture_is_dead(obs, pause=time.sleep):
    """OBS's clock for the camera, read twice. It says "playing" whether or not a picture
    is arriving, so the clock standing still is the only honest sign."""
    first = obs.call("GetMediaInputStatus", inputName=STAGE_INPUT).get("mediaCursor")
    pause(CLOCK_GAP)
    second = obs.call("GetMediaInputStatus", inputName=STAGE_INPUT).get("mediaCursor")
    return first == second


def reopen_picture(obs):
    """Make OBS open the camera again by writing the source's own settings back, unchanged.
    (OBS's "restart" on this source does nothing: tried Dec 31 2026.)"""
    settings = obs.call("GetInputSettings", inputName=STAGE_INPUT)["inputSettings"]
    obs.call("SetInputSettings", inputName=STAGE_INPUT, inputSettings=settings, overlay=True)


def look(obs, cam, memory, now=None, dry_run=False, pause=time.sleep):
    """One look at the stage camera. `memory` is a dict this keeps between looks.
    Returns the list of things worth writing in the log (empty when all is well)."""
    now = time.time() if now is None else now
    notes = []

    def note_once(key, text):
        """Say a standing problem once, not every minute."""
        if memory.get("said") != key:
            memory["said"] = key
            notes.append(text)

    ip = showcam.stage_address(obs)
    if not ip:
        note_once("no-address", "OBS's stage camera source has no address: nothing to watch")
        return notes

    # --- Aim -----------------------------------------------------------------
    shot = cam.saved_shot(ip)
    pointing = cam.where_pointing(ip) if shot else None
    if shot is None:
        memory["off_looks"] = 0
        note_once("camera-gone", "stage camera does not answer (off the network or hung)")
    elif pointing is None:
        memory["off_looks"] = 0
    elif is_off(pointing, shot):
        memory["off_looks"] = memory.get("off_looks", 0) + 1
        recent = [t for t in memory.get("aims", []) if now - t < 3600]
        if memory["off_looks"] >= LOOKS_BEFORE_MOVING:
            if len(recent) >= MAX_AIMS_PER_HOUR:
                note_once("aim-gave-up", f"stage camera is off its shot again after {MAX_AIMS_PER_HOUR} "
                                         "re-aims this hour: leaving it, someone may be aiming it by hand")
            else:
                where = f"yaw {pointing['yaw']:.1f}, pitch {pointing['pitch']:.1f}"
                if dry_run:
                    notes.append(f"would re-aim the stage camera ({where})")
                elif cam.go_to_saved_shot(ip):
                    memory["aims"] = recent + [now]
                    memory["off_looks"] = 0
                    memory["said"] = None
                    notes.append(f"stage camera was off its shot ({where}): sent it back to the stage")
                else:
                    note_once("aim-refused", "stage camera is off its shot and refused the move")
    else:
        memory["off_looks"] = 0
        if memory.get("said") in ("camera-gone", "aim-gave-up", "aim-refused"):
            memory["said"] = None
            notes.append("stage camera answers and is on its shot")

    # --- Picture in OBS ------------------------------------------------------
    if not picture_is_dead(obs, pause):
        if memory.get("said_picture"):
            memory["said_picture"] = None
            notes.append("stage camera's picture in OBS is live")
        return notes

    def picture_once(key, text):
        if memory.get("said_picture") != key:
            memory["said_picture"] = key
            notes.append(text)

    if obs.call("GetRecordStatus").get("outputActive"):
        picture_once("recording", "stage camera's picture in OBS is frozen, and OBS is recording: "
                                  "leaving OBS alone until the recording ends")
    elif not cam.video_answers(ip):
        picture_once("no-video", "stage camera's picture in OBS is frozen and the camera will not hand out "
                                 "video: it needs its power button held off, then on")
    elif now - memory.get("reopened", 0) < REOPEN_EVERY:
        pass
    elif dry_run:
        notes.append("would reopen the stage camera's picture in OBS")
    else:
        # Asked a moment ago, but a show can start any second: ask again right before.
        if obs.call("GetRecordStatus").get("outputActive"):
            return notes
        reopen_picture(obs)
        memory["reopened"] = now
        memory["said_picture"] = "reopened"
        notes.append("stage camera's picture in OBS was frozen: reopened it")
    return notes


# ---------------------------------------------------------------------------
def write_log(notes, path=LOG_FILE):
    if not notes:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "a", encoding="utf-8") as f:
        for n in notes:
            f.write(f"{stamp}  {n}\n")
            print(f"{stamp}  {n}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Keep the stage camera on the stage after a restart.")
    ap.add_argument("--loop", action="store_true", help="look once a minute, forever")
    ap.add_argument("--dry-run", action="store_true", help="say what it would do, change nothing")
    args = ap.parse_args(argv)

    memory = {}
    while True:
        obs = None
        try:
            obs = showcam.Obs(password=showcam.obs_password())
            write_log(look(obs, Camera, memory, dry_run=args.dry_run))
            memory.pop("said_obs", None)
        except (showcam.ObsError, OSError) as e:
            # OBS closed (or mid-restart) is ordinary: say it once and keep looking.
            if not memory.get("said_obs"):
                memory["said_obs"] = True
                write_log([f"could not ask OBS ({type(e).__name__}): will keep trying"])
        finally:
            if obs:
                obs.close()
        if not args.loop:
            return 0
        time.sleep(LOOK_EVERY)


if __name__ == "__main__":
    sys.exit(main())
