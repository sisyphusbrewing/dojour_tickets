"""Checks for the LED stage clock (timer/led/code.py) and its green room twin.

The clock's code runs on a small board, not on a computer, so these checks run
it here against stand-ins for the board's parts (the panel, the Wi-Fi, the
buttons). They prove two things:
  - the green room clock tells the right Minneapolis time on any date, through
    both daylight saving changes, with nobody setting it;
  - the stage clock still shows what it always did, and the green room one
    (CLOCK_ROOM = "green" in its settings) differs only where it should.
Run: python -m unittest test_stage_clock
"""
import ast
import datetime as dt
import pathlib
import sys
import types
import unittest
from zoneinfo import ZoneInfo

CODE = pathlib.Path(__file__).parent / "timer" / "led" / "code.py"
UTC = dt.timezone.utc
CENTRAL = ZoneInfo("America/Chicago")


def iso(t):
    return t.astimezone(UTC).isoformat(timespec="microseconds")


def pure_functions():
    """stamp() and wall_clock() lifted out of code.py, which can't be imported whole."""
    tree = ast.parse(CODE.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("stamp", "wall_clock", "seconds_between")]
    space = {}
    exec(compile(ast.Module(keep, []), str(CODE), "exec"), space)
    return space


class Stop(Exception):
    pass


class Thing:
    """Stands in for any part of the board: takes any setting, answers any call."""

    def __init__(self, *a, **k):
        self.__dict__.update(k)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = Thing()
        self.__dict__[name] = value
        return value

    def __call__(self, *a, **k):
        return Thing()

    def __setitem__(self, k, v):
        pass

    def __getitem__(self, k):
        return bytes(4) if isinstance(k, slice) else 0

    def append(self, x):
        pass

    def fill(self, x):
        pass


def run_clock(room, states, frames=400, tonight=None, presses=None):
    """Run the board's loop for a while. states: what the server answers, in turn
    (the last one repeats). Returns every (big text, small text) it put up.
    tonight: what the calendar says is on (clock_tonight's answer). presses:
    {frame number: "UP" or "DOWN"}, the SNOOZE bar is UP. After a run,
    run_clock.film has one entry per frame: (which screen is up: "clock",
    "fx" or "kevin", the animation's big words, its small words)."""
    seen, clock, answers = [], [1000.0], list(states)
    film, groups, screen, taps = [], [], Thing(), dict(presses or {})
    run_clock.film, run_clock.asked = film, []

    class Label(Thing):
        pass

    made = []

    def make_label(*a, **k):
        lab = Label(text=k.get("text", ""), color=k.get("color"))
        made.append(lab)
        return lab

    class Response:
        status_code = 200
        content = b""

        def __init__(self, data):
            self.data = data

        def json(self):
            return dict(self.data)

        def close(self):
            pass

    class Http:
        def __init__(self, *a):
            pass

        def post(self, url="", *a, **k):
            if "clock_tonight" in url:
                run_clock.asked.append(clock[0])
                if tonight is None:
                    raise OSError("no answer")
                return Response(tonight)
            s = answers.pop(0) if len(answers) > 1 else answers[0]
            return Response(s(clock[0]) if callable(s) else s)

        def get(self, *a, **k):
            return Response({})

    fake_time = types.ModuleType("time")
    fake_time.monotonic = lambda: clock[0]
    fake_time.monotonic_ns = lambda: int(clock[0] * 1e9)

    def sleep(s):
        clock[0] += max(s, 0.05)
        if len(made) >= 2:
            seen.append((made[0].text, made[1].text))
            up = groups.index(screen.root_group) if screen.root_group in groups else 0
            film.append((("clock", "fx", "kevin")[up], made[2].text, made[3].text))
        if len(seen) >= frames:
            raise Stop

    fake_time.sleep = sleep
    import os as real_os
    import random  # noqa: F401  (loaded before os is swapped out below)
    fake_os = types.ModuleType("os")
    fake_os.__dict__.update({k: v for k, v in real_os.__dict__.items() if not k.startswith("__")})
    fake_os.getenv = lambda k, d=None: {"CLOCK_ROOM": room}.get(k, d) if room else d

    mods = {"time": fake_time, "os": fake_os}
    for name in ("adafruit_connection_manager", "bitmaptools", "board", "displayio", "microcontroller",
                 "keypad", "terminalio", "wifi", "adafruit_display_text", "adafruit_display_text.label",
                 "adafruit_matrixportal", "adafruit_matrixportal.matrix"):
        m = types.ModuleType(name)
        m.__getattr__ = lambda attr, _n=name: Thing()
        mods[name] = m
    mods["adafruit_display_text"].label = mods["adafruit_display_text.label"]
    mods["adafruit_display_text.label"].Label = make_label
    mods["wifi"].radio = Thing(connected=True)

    def next_press():
        key = taps.pop(len(seen), None)
        return Thing(pressed=True, key_number=("UP", "DOWN").index(key)) if key else None

    def make_group(*a, **k):
        groups.append(Thing())  # in the order code.py makes them: the clock, the animations, Kevin
        return groups[-1]

    mods["keypad"].Keys = lambda *a, **k: Thing(events=Thing(get=next_press))
    mods["displayio"].Group = make_group
    mods["adafruit_matrixportal.matrix"].Matrix = lambda *a, **k: Thing(display=screen)
    req = types.ModuleType("adafruit_requests")
    req.Session = Http
    mods["adafruit_requests"] = req
    mods["microcontroller"].nvm = Thing()
    kevin_dir = str(CODE.parent)
    old = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    sys.path.insert(0, kevin_dir)
    try:
        exec(compile(CODE.read_text(), str(CODE), "exec"), {"__name__": "__main__"})
    except Stop:
        pass
    finally:
        sys.path.remove(kevin_dir)
        sys.modules.pop("kevin", None)
        for k, v in old.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return seen


def server(started_ago=None, set_seconds=600, light_now=False):
    """What timer_state answers: stopped, or a set that began started_ago seconds ago."""
    base = dt.datetime.now(UTC).replace(hour=1, minute=41, second=0, microsecond=0)  # 7:41 or 8:41 PM Central

    def answer(mono):
        now = base + dt.timedelta(seconds=mono - 1000)
        return {"now": iso(now), "set_seconds": set_seconds, "light_seconds": 60, "light_now": light_now,
                "started_at": None if started_ago is None else iso(base - dt.timedelta(seconds=started_ago))}

    return answer, base


class WallClock(unittest.TestCase):
    def test_right_time_all_year(self):
        f = pure_functions()
        year = dt.datetime.now(UTC).year
        t = dt.datetime(year, 1, 1, tzinfo=UTC)
        while t.year < year + 2:  # every 37 minutes for two years
            local = t.astimezone(CENTRAL)
            want = ("%d:%02d" % ((local.hour + 11) % 12 + 1, local.minute), "PM" if local.hour >= 12 else "AM")
            self.assertEqual(f["wall_clock"](iso(t)), want, t)
            t += dt.timedelta(minutes=37)

    def test_the_hour_around_each_change(self):
        f = pure_functions()
        for year in range(2026, 2036):
            for month in (3, 11):
                t = dt.datetime(year, month, 1, tzinfo=UTC)
                while t.month == month and t.day <= 15:  # every minute, first half of the month
                    local = t.astimezone(CENTRAL)
                    want = "%d:%02d" % ((local.hour + 11) % 12 + 1, local.minute)
                    self.assertEqual(f["wall_clock"](iso(t))[0], want, t)
                    t += dt.timedelta(minutes=1)

    def test_server_stamps_with_short_fractions(self):
        # The server drops zeros off the end of the fraction of a second, so about
        # one answer in ten is short. That crashed the green room clock (Dec 14 2026).
        f = pure_functions()
        for tail in ("", ".9", ".9432", ".94320", ".943216"):
            text = "2027-01-09T01:59:30" + tail + "+00:00"
            self.assertEqual(f["wall_clock"](text), ("7:59", "PM"), text)
            self.assertAlmostEqual(f["stamp"](text)[1], 7170 + float("0" + tail), 2, text)
        self.assertAlmostEqual(
            f["seconds_between"]("2027-01-09T01:59:30.5+00:00", "2027-01-09T02:00:00+00:00"), 29.5, 2)

    def test_counts_on_between_answers(self):
        f = pure_functions()
        t = dt.datetime(2027, 1, 9, 1, 59, 30, tzinfo=UTC)
        self.assertEqual(f["wall_clock"](iso(t), 45), ("8:00", "PM"))


class Rooms(unittest.TestCase):
    def test_stage_waits_on_ready(self):
        answer, _ = server()
        seen = run_clock("", [answer])
        self.assertEqual(seen[-1], ("READY", ""))

    def test_green_room_is_a_wall_clock_when_nobody_is_on(self):
        answer, base = server()
        seen = run_clock("green", [answer])
        local = base.astimezone(CENTRAL)
        self.assertEqual(seen[-1], ("%d:41" % ((local.hour + 11) % 12 + 1), "PM"))
        self.assertNotIn("READY", [big for big, _ in seen])

    def test_both_show_the_same_set(self):
        for room in ("", "green"):
            answer, _ = server(started_ago=125)  # 2:05 in, 7:55 left
            seen = run_clock(room, [answer], frames=300)
            bigs = {big for big, _ in seen[5:]}
            self.assertTrue(bigs and all(b.startswith("2:") for b in bigs), (room, bigs))
            smalls = {small for _, small in seen[5:]}
            self.assertTrue(any(s.endswith(" LEFT") and s.startswith("7:") for s in smalls), (room, smalls))
            self.assertEqual("ON STAGE" in smalls, room == "green", (room, smalls))

    def test_both_say_wrap_it_up(self):
        for room in ("", "green"):
            answer, _ = server(light_now=True)
            seen = run_clock(room, [answer])
            self.assertEqual(seen[-1], ("10:00", "WRAP IT UP"), room)

    def test_nothing_is_too_wide_for_the_panel(self):
        # big text is 12 dots a letter, small 6, on a panel 64 dots wide
        for room in ("", "green"):
            for kwargs in ({}, {"started_ago": 125}, {"started_ago": 3725, "set_seconds": 7200}):
                answer, _ = server(**kwargs)
                for big, small in run_clock(room, [answer], frames=200):
                    self.assertLessEqual(len(big), 5, (room, big))
                    self.assertLessEqual(len(small), 10, (room, small))


SHOW = {"night": "2027-01-08", "shows": [{"title": "Geoff Asmus & Tommy Brennan", "times": ["7:00", "9:30"]}]}


class Snooze(unittest.TestCase):
    """The green room's SNOOZE bar (the board's UP button) on a show night."""

    def test_snooze_puts_tonights_show_up_then_the_clock_comes_back(self):
        answer, _ = server()
        seen = run_clock("green", [answer], frames=700, tonight=SHOW, presses={40: "UP"})
        film = run_clock.film
        self.assertEqual({f[0] for f in film[:40]}, {"clock"})
        fx = [f for f in film if f[0] == "fx"]
        words = [f[1] + "|" + f[2] for f in fx]
        order = []
        for w in words:
            if w != "|" and (not order or order[-1] != w):
                order.append(w)
        self.assertEqual(order, ["|TONIGHT", "GEOFF ASMUS & TOMMY BRENNAN|", "7:00|EARLY SHOW", "9:30|LATE SHOW"])
        self.assertLess(len(fx) * 0.05, 20, "the marquee should be over in under 20 seconds")
        self.assertEqual(film[-1][0], "clock")  # back by itself, nobody pressed anything
        self.assertEqual(seen[-1][1], "PM")  # the wall clock again

    def test_no_show_tonight_is_kevin(self):
        answer, _ = server()
        for tonight in ({"night": "2027-01-04", "shows": []}, None):  # a dark night, or the calendar didn't answer
            run_clock("green", [answer], tonight=tonight, presses={40: "UP"})
            self.assertEqual(run_clock.film[-1][0], "kevin", tonight)
            self.assertNotIn("fx", {f[0] for f in run_clock.film})

    def test_the_stage_clock_never_changes(self):
        # the stage clock has no SNOOZE bar: UP is Kevin, and it never asks about tonight
        answer, _ = server()
        run_clock("", [answer], tonight=SHOW, presses={40: "UP"})
        self.assertEqual(run_clock.film[-1][0], "kevin")
        self.assertEqual(run_clock.asked, [])

    def test_second_press_is_kevin_and_down_is_the_clock(self):
        answer, _ = server()
        run_clock("green", [answer], tonight=SHOW, presses={40: "UP", 80: "UP"})
        self.assertEqual([run_clock.film[i][0] for i in (60, 100, 399)], ["fx", "kevin", "kevin"])
        run_clock("green", [answer], tonight=SHOW, presses={40: "UP", 80: "UP", 120: "UP"})
        self.assertEqual(run_clock.film[-1][0], "clock")
        run_clock("green", [answer], tonight=SHOW, presses={40: "UP", 80: "DOWN"})
        self.assertEqual([run_clock.film[i][0] for i in (60, 100, 399)], ["fx", "clock", "clock"])

    def test_asks_the_calendar_rarely_and_never_mid_set(self):
        answer, _ = server()
        run_clock("green", [answer], frames=3000, tonight=SHOW)  # about two and a half minutes
        self.assertEqual(len(run_clock.asked), 1)
        running, _ = server(started_ago=125)
        run_clock("green", [running], tonight=SHOW)
        self.assertEqual(run_clock.asked, [])

    def test_any_show_name_fits_the_panel(self):
        f = snooze_functions()
        self.assertEqual(f["clean"]("Beyonc\u00e9\u2019s  \u201cBig\u201d Night \u2022 Live"), "BEYONC'S BIG NIGHT LIVE")
        long = f["clean"]("Draught Knights: Magic: The Gathering Booster Draft")
        self.assertLessEqual(len(long), 40)
        self.assertEqual(long, "DRAUGHT KNIGHTS: MAGIC: THE GATHERING")
        shows = f["read_tonight"]({"shows": [{"title": "A", "times": ["7:00", "9:30", "11:00", "12:00"]},
                                             {"title": "\u2022"}, {"title": "B"}, {"title": "C"}, {"title": "D"}]})
        self.assertEqual(shows, [("A", ["7:00", "9:30", "11:00"]), ("B", [])])
        for when, kind, n, text in f["plan_tonight"]([("BLINGO!", ["7:00"]), ("TUESDAY OPEN MIC", ["10:30", "11:30", "12:30"])]):
            if kind == "time":
                big, small = text.split("|")
                self.assertLessEqual(len(big), 5, text)
                self.assertLessEqual(len(small), 10, text)
            elif kind == "intro":
                self.assertLessEqual(len(text), 10, text)
        self.assertEqual(f["read_tonight"]({}), [])


def snooze_functions():
    """clean(), read_tonight() and plan_tonight() lifted out of code.py."""
    tree = ast.parse(CODE.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("clean", "read_tonight", "plan_tonight")]
    space = {"NAME_SPEED": 55}
    exec(compile(ast.Module(keep, []), str(CODE), "exec"), space)
    return space


if __name__ == "__main__":
    unittest.main()
