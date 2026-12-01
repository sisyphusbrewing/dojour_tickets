"""Find the showroom's gimbal cameras on the club network and set OBS up to record them.

Runs on the office PC, by hand. It needs nothing installed beyond Python.

Why it exists (Dec 1 2026): the showroom got a second OBSBOT Tail 2, the crowd camera
(Sam, Nov 30 2026: "3rd camera got delivered today, I want to get that running tomorrow").
And on Nov 30 a power cut moved the first one to a new address, which quietly broke OBS
and the deck. This script does the computer side of both jobs:

    python showcam.py find          list every OBSBOT camera on the network
    python showcam.py add           add the new camera to OBS as "Crowd cam", recorded to
                                    its own file whenever a show records
    python showcam.py repoint       after an address moved: point OBS back at each camera

    add and repoint take --dry-run, which says what would change and changes nothing.

How it tells the cameras apart: by serial number, never by address. The first time it runs,
the camera OBS already uses (the input called "Media") is written down as the stage camera,
and any other OBSBOT it finds is the crowd camera. That list is kept on the PC only, in
%USERPROFILE%\\.sisyphus\\showcams.json.

What "add" makes in OBS, copied from what the stage camera already has so the two are set
up the same way:
  - an input "Crowd cam" with the stage camera's stream settings and the new address
  - its color filters, copied from "Media" (same model of camera, so a fair first guess)
  - a scene "Crowd cam backup" holding it, with the same recording filter the scene
    "OBSBOT backup" has, writing to Videos\\Crowd cam backup
  - the camera tucked under the Blackmagic in the show scene, like the stage camera is,
    so OBS keeps its stream open during a show

It refuses to touch OBS while a recording is running: nothing changes during a show.
It never changes anything that already exists; run it twice and the second run does nothing.
"""
import argparse
import base64
import concurrent.futures
import hashlib
import json
import os
import socket
import struct
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

HOME = Path(os.environ.get("USERPROFILE") or Path.home())
ROLES_FILE = HOME / ".sisyphus" / "showcams.json"
SUBNET = "192.168.86."                    # the club network
INFO_PATH = "/camera/sdk/device/info"     # every OBSBOT Tail 2 answers here

STAGE_INPUT = "Media"                     # the first gimbal camera's input in OBS
STAGE_BACKUP_SCENE = "OBSBOT backup"      # the scene whose filter records it to its own file
SHOW_SCENE = "Scene"                      # the one scene a show is recorded on
CROWD_INPUT = "Crowd cam"
CROWD_BACKUP_SCENE = "Crowd cam backup"
RECORD_FILTER_KIND = "source_record_filter"


# ---------------------------------------------------------------------------
# Finding cameras
# ---------------------------------------------------------------------------
def find_serial(info):
    """The serial number somewhere inside the camera's answer. The answer's exact layout
    isn't documented, so look for any key that reads like "sn" or "serial"."""
    if isinstance(info, dict):
        for key, value in info.items():
            k = str(key).lower()
            if isinstance(value, str) and value.strip() and (
                    k in ("sn", "serial") or "serial" in k or k.endswith("_sn") or k.endswith("sn")):
                return value.strip()
        for value in info.values():
            found = find_serial(value)
            if found:
                return found
    elif isinstance(info, list):
        for value in info:
            found = find_serial(value)
            if found:
                return found
    return None


def ask_camera(ip, timeout=1.5):
    """One address: its camera's serial, or None when no OBSBOT answers there."""
    try:
        with urllib.request.urlopen(f"http://{ip}{INFO_PATH}", timeout=timeout) as r:
            if r.status != 200:
                return None
            info = json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None
    return find_serial(info) or f"unknown-at-{ip}"


def scan(ask=ask_camera):
    """Every OBSBOT on the club network: {serial: [its addresses]}.

    One camera can answer on two addresses at once. On Dec 1 2026 the stage camera answered
    on both .27 and .48, and keeping only one of them made it look like a camera OBS had
    never seen. So every address is kept."""
    ips = [f"{SUBNET}{n}" for n in range(1, 255)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=64) as pool:
        answers = list(pool.map(ask, ips))
    found = {}
    for ip, serial in zip(ips, answers):
        if serial:
            found.setdefault(serial, []).append(ip)
    return found


def url_host(url):
    return urlsplit(url).hostname


def url_with_host(url, ip):
    """The same stream address on a new host, keeping the path (and a port or login if any)."""
    parts = urlsplit(url)
    netloc = ip
    if parts.port:
        netloc += f":{parts.port}"
    if parts.username:
        login = parts.username + (f":{parts.password}" if parts.password else "")
        netloc = f"{login}@{netloc}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def work_out_roles(found, saved, stage_ip):
    """Which serial is the stage camera and which the crowd camera.

    found    {serial: [addresses]} from the scan
    saved    {"stage": serial, "crowd": serial} from the last run (either may be missing)
    stage_ip the address OBS's stage input uses right now
    """
    roles = {k: v for k, v in (saved or {}).items() if k in ("stage", "crowd") and v}
    if "stage" not in roles:
        for serial, ips in found.items():
            if stage_ip in ips:
                roles["stage"] = serial
    if "crowd" not in roles:
        others = [s for s in found if s != roles.get("stage")]
        if len(others) == 1 and "stage" in roles:
            roles["crowd"] = others[0]
    return roles


# ---------------------------------------------------------------------------
# Talking to OBS (its built-in WebSocket, 127.0.0.1:4455). A small client of our own so the
# PC needs nothing installed.
# ---------------------------------------------------------------------------
class ObsError(Exception):
    pass


class Obs:
    def __init__(self, host="127.0.0.1", port=4455, password=None, timeout=10):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
                           f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                           "Sec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1)
            if not chunk:
                raise ObsError("OBS closed the connection")
            head += chunk
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise ObsError("OBS did not accept the connection")
        self.n = 0
        hello = self._recv()
        identify = {"rpcVersion": 1, "eventSubscriptions": 0}
        auth = hello["d"].get("authentication")
        if auth:
            if not password:
                raise ObsError("OBS wants its WebSocket password and none was found")
            secret = base64.b64encode(hashlib.sha256((password + auth["salt"]).encode()).digest()).decode()
            identify["authentication"] = base64.b64encode(
                hashlib.sha256((secret + auth["challenge"]).encode()).digest()).decode()
        self._send({"op": 1, "d": identify})
        if self._recv()["op"] != 2:
            raise ObsError("OBS refused the sign-in")

    def _send(self, message):
        data = json.dumps(message).encode()
        mask = os.urandom(4)
        n = len(data)
        if n < 126:
            head = bytes([0x81, 0x80 | n])
        elif n < 65536:
            head = bytes([0x81, 0x80 | 126]) + struct.pack(">H", n)
        else:
            head = bytes([0x81, 0x80 | 127]) + struct.pack(">Q", n)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        out = b""
        while len(out) < n:
            chunk = self.sock.recv(n - len(out))
            if not chunk:
                raise ObsError("OBS closed the connection")
            out += chunk
        return out

    def _recv(self):
        text = b""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            body = self._read(n)
            op = b1 & 0x0F
            if op == 8:
                raise ObsError("OBS closed the connection")
            if op == 9:      # a ping: answer it and keep waiting
                mask = os.urandom(4)
                self.sock.sendall(bytes([0x8A, 0x80 | len(body)]) + mask
                                  + bytes(b ^ mask[i % 4] for i, b in enumerate(body)))
                continue
            if op in (0, 1):
                text += body
                if b1 & 0x80:
                    return json.loads(text.decode())

    def call(self, request, **data):
        self.n += 1
        rid = str(self.n)
        self._send({"op": 6, "d": {"requestType": request, "requestId": rid, "requestData": data}})
        while True:
            answer = self._recv()
            if answer["op"] == 7 and answer["d"]["requestId"] == rid:
                status = answer["d"]["requestStatus"]
                if not status["result"]:
                    raise ObsError(f"{request}: {status.get('comment') or status.get('code')}")
                return answer["d"].get("responseData") or {}

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def obs_password():
    """OBS keeps its WebSocket password in its own settings file on this PC."""
    path = Path(os.environ.get("APPDATA") or HOME) / "obs-studio/plugin_config/obs-websocket/config.json"
    try:
        cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    return cfg.get("server_password") if cfg.get("auth_required") else None


# ---------------------------------------------------------------------------
# The changes themselves. Each takes anything with a .call(request, **data), so the tests
# can hand in a pretend OBS.
# ---------------------------------------------------------------------------
def swap_text(value, old, new):
    """Copy of a settings value with every `old` in its text swapped for `new` (file paths)."""
    if isinstance(value, str):
        return value.replace(old, new)
    if isinstance(value, dict):
        return {k: swap_text(v, old, new) for k, v in value.items()}
    if isinstance(value, list):
        return [swap_text(v, old, new) for v in value]
    return value


READ_ONLY_TRANSFORM = ("width", "height", "sourceWidth", "sourceHeight")


def placeable(transform):
    """A scene item's position as OBS will take it back: without the sizes OBS works out
    itself, and without an empty box (OBS refuses a box 0 wide when there is no box)."""
    t = {k: v for k, v in transform.items() if k not in READ_ONLY_TRANSFORM}
    if t.get("boundsType") in (None, "OBS_BOUNDS_NONE"):
        for k in ("boundsType", "boundsWidth", "boundsHeight", "boundsAlignment"):
            t.pop(k, None)
    return t


def stage_address(obs):
    settings = obs.call("GetInputSettings", inputName=STAGE_INPUT)["inputSettings"]
    return url_host(settings.get("input") or "")


def add_crowd_cam(obs, crowd_ip, dry_run=False, say=print):
    """Set OBS up for the crowd camera at crowd_ip. Returns the list of things it did."""
    if obs.call("GetRecordStatus").get("outputActive"):
        raise ObsError("OBS is recording. Nothing is changed during a show; run this after.")

    done = []

    def do(what, request, **data):
        done.append(what)
        say(("would " if dry_run else "") + what)
        return {} if dry_run else obs.call(request, **data)

    inputs = {i["inputName"] for i in obs.call("GetInputList")["inputs"]}
    scenes = {s["sceneName"] for s in obs.call("GetSceneList")["scenes"]}
    stage = obs.call("GetInputSettings", inputName=STAGE_INPUT)

    # 1. Its own scene, and the camera in it with the stage camera's stream settings.
    if CROWD_BACKUP_SCENE not in scenes:
        do(f'make the scene "{CROWD_BACKUP_SCENE}"', "CreateScene", sceneName=CROWD_BACKUP_SCENE)
    if CROWD_INPUT not in inputs:
        settings = dict(stage["inputSettings"])
        settings["input"] = url_with_host(settings["input"], crowd_ip)
        do(f'add the input "{CROWD_INPUT}" at {crowd_ip}', "CreateInput",
           sceneName=CROWD_BACKUP_SCENE, inputName=CROWD_INPUT, inputKind=stage["inputKind"],
           inputSettings=settings, sceneItemEnabled=True)
        if not dry_run:
            _copy_place(obs, STAGE_BACKUP_SCENE, CROWD_BACKUP_SCENE, say)
        # The stage camera's color filters, as a first guess for the same model of camera.
        for f in obs.call("GetSourceFilterList", sourceName=STAGE_INPUT)["filters"]:
            do(f'copy the filter "{f["filterName"]}" ({"on" if f["filterEnabled"] else "off"})',
               "CreateSourceFilter", sourceName=CROWD_INPUT, filterName=f["filterName"],
               filterKind=f["filterKind"], filterSettings=f["filterSettings"])
            if not f["filterEnabled"]:
                do(f'  switch "{f["filterName"]}" off like the stage camera\'s', "SetSourceFilterEnabled",
                   sourceName=CROWD_INPUT, filterName=f["filterName"], filterEnabled=False)

    # 2. The recording filter on that scene: a file of its own whenever a show records.
    have = set()
    if CROWD_BACKUP_SCENE in scenes:
        have = {f["filterKind"] for f in obs.call("GetSourceFilterList", sourceName=CROWD_BACKUP_SCENE)["filters"]}
    if RECORD_FILTER_KIND not in have:
        source = [f for f in obs.call("GetSourceFilterList", sourceName=STAGE_BACKUP_SCENE)["filters"]
                  if f["filterKind"] == RECORD_FILTER_KIND]
        if not source:
            raise ObsError(f'the scene "{STAGE_BACKUP_SCENE}" has no recording filter to copy')
        f = source[0]
        do(f'add the recording filter, saving to "{CROWD_BACKUP_SCENE}"', "CreateSourceFilter",
           sourceName=CROWD_BACKUP_SCENE, filterName=f["filterName"], filterKind=f["filterKind"],
           filterSettings=swap_text(f["filterSettings"], STAGE_BACKUP_SCENE, CROWD_BACKUP_SCENE))
        if not f["filterEnabled"]:
            do("  leave it off, as the stage camera's is off", "SetSourceFilterEnabled",
               sourceName=CROWD_BACKUP_SCENE, filterName=f["filterName"], filterEnabled=False)

    # 3. Under everything in the show scene, where the stage camera sits too.
    in_show = {i["sourceName"] for i in obs.call("GetSceneItemList", sceneName=SHOW_SCENE)["sceneItems"]}
    if CROWD_INPUT not in in_show:
        item = do(f'put "{CROWD_INPUT}" at the bottom of "{SHOW_SCENE}", under the Blackmagic',
                  "CreateSceneItem", sceneName=SHOW_SCENE, sourceName=CROWD_INPUT, sceneItemEnabled=True)
        if not dry_run:
            obs.call("SetSceneItemIndex", sceneName=SHOW_SCENE, sceneItemId=item["sceneItemId"], sceneItemIndex=0)
            _copy_place(obs, SHOW_SCENE, SHOW_SCENE, say)

    if not done:
        say("Nothing to do: OBS already has the crowd camera set up.")
    return done


def _copy_place(obs, from_scene, to_scene, say):
    """Give the crowd camera the same size and turn the stage camera has in from_scene."""
    try:
        src = obs.call("GetSceneItemId", sceneName=from_scene, sourceName=STAGE_INPUT)["sceneItemId"]
        dst = obs.call("GetSceneItemId", sceneName=to_scene, sourceName=CROWD_INPUT)["sceneItemId"]
        transform = obs.call("GetSceneItemTransform", sceneName=from_scene, sceneItemId=src)["sceneItemTransform"]
        obs.call("SetSceneItemTransform", sceneName=to_scene, sceneItemId=dst,
                 sceneItemTransform=placeable(transform))
        say(f'  sized and turned like the stage camera in "{from_scene}"')
    except ObsError as e:
        # Not worth stopping for: the picture is there, only its size on the canvas is OBS's own.
        say(f'  left at OBS\'s own size in "{to_scene}" ({e})')


def repoint(obs, found, roles, dry_run=False, say=print, pause=time.sleep):
    """After an address moved: set each camera's input in OBS to where that camera is now."""
    if obs.call("GetRecordStatus").get("outputActive"):
        raise ObsError("OBS is recording. Nothing is changed during a show; run this after.")
    inputs = {i["inputName"] for i in obs.call("GetInputList")["inputs"]}
    changed = []
    for role, name in (("stage", STAGE_INPUT), ("crowd", CROWD_INPUT)):
        serial = roles.get(role)
        if name not in inputs or not serial:
            continue
        if serial not in found:
            say(f"The {role} camera is not answering on the network. Is it switched on?")
            continue
        settings = obs.call("GetInputSettings", inputName=name)["inputSettings"]
        now = url_host(settings.get("input") or "")
        if now in found[serial]:
            say(f"The {role} camera is where OBS expects it ({now}).")
            continue
        ip = found[serial][0]
        new = url_with_host(settings["input"], ip)
        say(("would point" if dry_run else "pointing") + f' "{name}" at {ip}')
        if not dry_run:
            obs.call("SetInputSettings", inputName=name, inputSettings={"input": new}, overlay=True)
            # The first try can leave OBS showing nothing (seen Dec 1 2026); the same
            # settings a second time reopen the stream.
            pause(3)
            if obs.call("GetMediaInputStatus", inputName=name).get("mediaState") != "OBS_MEDIA_STATE_PLAYING":
                obs.call("SetInputSettings", inputName=name, inputSettings={"input": new}, overlay=True)
        changed.append((role, ip))
    if changed:
        say("The deck aims each camera by address too. If an address changed, tell Claude so "
            "the deck gets the new one, and give the camera a reserved address on the router.")
    return changed


# ---------------------------------------------------------------------------
def load_roles():
    try:
        return json.loads(ROLES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_roles(roles):
    ROLES_FILE.parent.mkdir(parents=True, exist_ok=True)
    ROLES_FILE.write_text(json.dumps(roles, indent=2), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Showroom gimbal cameras: find them, add the crowd camera to OBS.")
    ap.add_argument("what", choices=["find", "add", "repoint"])
    ap.add_argument("--dry-run", action="store_true", help="say what would change, change nothing")
    ap.add_argument("--ip", help="the new camera's address, if you already know it (add only)")
    args = ap.parse_args(argv)

    print("Looking for cameras on the club network...")
    found = scan()
    if not found:
        print("No OBSBOT camera answered. Are they switched on and plugged into the PoE switch?")
    obs = None
    try:
        obs = Obs(password=obs_password())
        stage_ip = stage_address(obs)
    except (OSError, ObsError) as e:
        stage_ip = None
        if args.what != "find":
            print(f"Could not reach OBS ({e}). Is OBS open?")
            return 1
    roles = work_out_roles(found, load_roles(), stage_ip)
    names = {v: k for k, v in roles.items()}
    for serial, ips in sorted(found.items(), key=lambda kv: kv[1]):
        print(f"  {' and '.join(ips)}  {names.get(serial, 'not placed yet')} camera  (serial ends {serial[-4:]})")
    if args.what == "find":
        return 0

    try:
        if args.what == "add":
            ip = args.ip or (found.get(roles.get("crowd")) or [None])[0]
            if not ip:
                print("Can't tell which camera is the new one. Run 'find', then 'add --ip <its address>'.")
                return 1
            add_crowd_cam(obs, ip, dry_run=args.dry_run)
        else:
            repoint(obs, found, roles, dry_run=args.dry_run)
    except ObsError as e:
        print(f"Stopped: {e}")
        return 1
    finally:
        obs.close()
    if not args.dry_run and roles:
        save_roles(roles)
    return 0


if __name__ == "__main__":
    sys.exit(main())
