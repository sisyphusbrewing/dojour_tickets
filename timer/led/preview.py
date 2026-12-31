"""Draws what the LED clock would show, as a GIF, without the clock.

It runs the real code.py on this computer against stand-ins for the panel, the
Wi-Fi and the buttons, and saves every frame. Use it to show Sam a change
before it goes onto the clocks (both load code.py by themselves once it merges).
The letters are a look-alike font, so spacing is close but not exact.

  pip install pillow
  python timer/led/preview.py out.gif --room green --press 2:UP \
      --tonight '{"shows": [{"title": "Some Comic", "times": ["7:00"]}]}' --seconds 20

--press is seconds:UP or seconds:DOWN (UP is the green room's SNOOZE bar) and
can be given more than once. --set 125 starts with a set 125 seconds in.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys
import types

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).parent
FONT = ImageFont.load_default()
DOT = 10  # picture pixels per LED


class Stop(Exception):
    pass


class Thing:
    def __init__(self, *a, **k):
        self.__dict__.update(k)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        self.__dict__[name] = value = Thing()
        return value

    def __call__(self, *a, **k):
        return Thing()

    def __getitem__(self, k):
        return bytes(4) if isinstance(k, slice) else 0

    def __setitem__(self, k, v):
        pass


class Bitmap:
    def __init__(self, w, h, colors):
        self.w, self.h, self.px = w, h, [0] * (w * h)

    def __setitem__(self, xy, c):
        self.px[xy[1] * self.w + xy[0]] = c

    def __getitem__(self, xy):
        return self.px[xy[1] * self.w + xy[0]]

    def fill(self, c):
        self.px = [c] * (self.w * self.h)


class Palette(list):
    def __init__(self, n):
        super().__init__([0] * n)
        self.clear_at = None

    def make_transparent(self, i):
        self.clear_at = i


class TileGrid:
    def __init__(self, bitmap, pixel_shader=None, **k):
        self.bitmap, self.palette = bitmap, pixel_shader

    def draw(self, img):
        b = self.bitmap
        for i, c in enumerate(b.px):
            if c and c != self.palette.clear_at or (c == 0 and self.palette.clear_at is None and self.palette[0]):
                img.putpixel((i % b.w, i // b.w), rgb(self.palette[c]))


class Group(list):
    def draw(self, img):
        for item in self:
            item.draw(img)


class Label:
    def __init__(self, font=None, text="", color=0xFFFFFF, scale=1, x=None, y=None, **k):
        self.text, self.color, self.scale, self.x, self.y = text, color, scale, x, y
        self.anchor_point, self.anchored_position = None, None

    def draw(self, img):
        if not self.text:
            return
        w, h = 6 * len(self.text), 12
        cell = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(cell)
        for i, ch in enumerate(self.text):
            d.text((i * 6, 0), ch, fill=255, font=FONT)
        cell = cell.resize((w * self.scale, h * self.scale), Image.NEAREST)
        if self.anchor_point and self.anchored_position:
            left = self.anchored_position[0] - self.anchor_point[0] * cell.width
            top = self.anchored_position[1] - self.anchor_point[1] * cell.height
        else:
            left, top = self.x or 0, (self.y or 0) - cell.height / 2
        img.paste(Image.new("RGB", cell.size, rgb(self.color)), (int(left), int(top)), cell.point(lambda v: 255 if v > 100 else 0))


def rgb(c):
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def fill_region(bmp, x0, y0, x1, y1, c):
    for y in range(y0, y1):
        for x in range(x0, x1):
            bmp[x, y] = c


def run(room, tonight, presses, seconds, set_ago):
    frames, clock, screen = [], [1000.0], Thing()
    base = dt.datetime.now(dt.timezone.utc).replace(hour=1, minute=41, second=0, microsecond=0)
    taps = sorted(presses)

    class Response:
        status_code, content = 200, b""

        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data

        def close(self):
            pass

    class Http:
        def __init__(self, *a):
            pass

        def post(self, url="", *a, **k):
            if "clock_tonight" in url:
                return Response(tonight or {"shows": []})
            now = base + dt.timedelta(seconds=clock[0] - 1000)
            started = None if set_ago is None else (base - dt.timedelta(seconds=set_ago)).isoformat(timespec="microseconds")
            return Response({"now": now.isoformat(timespec="microseconds"), "set_seconds": 600,
                             "light_seconds": 60, "light_now": False, "started_at": started})

        def get(self, *a, **k):
            return Response({})

    def sleep(s):
        clock[0] += 0.05
        img = Image.new("RGB", (64, 32))
        if isinstance(screen.root_group, Group):
            screen.root_group.draw(img)
        frames.append(img)
        if clock[0] - 1000 >= seconds:
            raise Stop

    def next_press():
        if taps and clock[0] - 1000 >= taps[0][0]:
            return Thing(pressed=True, key_number=("UP", "DOWN").index(taps.pop(0)[1]))
        return None

    fake_time = types.ModuleType("time")
    fake_time.monotonic = lambda: clock[0]
    fake_time.monotonic_ns = lambda: int(clock[0] * 1e9)
    fake_time.sleep = sleep
    import os as real_os
    import random  # noqa: F401  (loaded before os is swapped out)
    fake_os = types.ModuleType("os")
    fake_os.__dict__.update({k: v for k, v in real_os.__dict__.items() if not k.startswith("__")})
    fake_os.getenv = lambda k, d=None: room if k == "CLOCK_ROOM" and room else d
    mods = {"time": fake_time, "os": fake_os}
    for name in ("adafruit_connection_manager", "bitmaptools", "board", "displayio", "microcontroller", "keypad",
                 "terminalio", "wifi", "adafruit_display_text", "adafruit_display_text.label",
                 "adafruit_matrixportal", "adafruit_matrixportal.matrix", "adafruit_requests"):
        m = types.ModuleType(name)
        m.__getattr__ = lambda attr: Thing()
        mods[name] = m
    mods["adafruit_display_text"].label = mods["adafruit_display_text.label"]
    mods["adafruit_display_text.label"].Label = Label
    mods["displayio"].Bitmap, mods["displayio"].Palette = Bitmap, Palette
    mods["displayio"].TileGrid, mods["displayio"].Group = TileGrid, Group
    mods["bitmaptools"].fill_region = fill_region
    mods["wifi"].radio = Thing(connected=True)
    mods["keypad"].Keys = lambda *a, **k: Thing(events=Thing(get=next_press))
    mods["adafruit_matrixportal.matrix"].Matrix = lambda *a, **k: Thing(display=screen)
    mods["adafruit_requests"].Session = Http
    mods["microcontroller"].nvm = Thing()
    old = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    sys.path.insert(0, str(HERE))
    try:
        exec(compile((HERE / "code.py").read_text(), "code.py", "exec"), {"__name__": "__main__"})
    except Stop:
        pass
    finally:  # give this computer its own clock back
        sys.path.remove(str(HERE))
        for k, v in old.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return frames


def panel(img):
    """One frame as it looks on the wall: round dots on black."""
    big = Image.new("RGB", (64 * DOT, 32 * DOT), (8, 8, 8))
    d = ImageDraw.Draw(big)
    for y in range(32):
        for x in range(64):
            c = img.getpixel((x, y))
            if c != (0, 0, 0):
                d.ellipse((x * DOT + 1, y * DOT + 1, x * DOT + DOT - 2, y * DOT + DOT - 2), fill=c)
    return big


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--room", default="")
    ap.add_argument("--tonight", default="")
    ap.add_argument("--press", action="append", default=[])
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--set", type=float, default=None, dest="set_ago")
    a = ap.parse_args()
    presses = [(float(p.split(":")[0]), p.split(":")[1].upper()) for p in a.press]
    shots = run(a.room, json.loads(a.tonight) if a.tonight else None, presses, a.seconds, a.set_ago)
    shots = [panel(f) for f in shots[::2]]  # 10 pictures a second
    shots[0].save(a.out, save_all=True, append_images=shots[1:], duration=100, loop=0)
    print(len(shots), "frames ->", a.out)
