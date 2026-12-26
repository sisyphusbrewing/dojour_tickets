"""Tests for the front taproom's track lights following the sun (Dec 25 2026).

Sam: "base how bright the track lights are by the brightness level of outdoors", "It's better
to dim as the sun goes down", and they "come up 30 mins before we open each day". These check
the sums and the rules in av/house-lights/track_sun.py and the deck's side of it. They need
no lights, no internet and no particular date: every day used here is built from a fixed
calendar date or from today."""
import importlib.util
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, HERE / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sun = load("track_sun", "av/house-lights/track_sun.py")
deck = load("deck", "av/companion/build_companion_config.py")

CST = timezone(timedelta(hours=-6))
HOURS = {"tue": ["16:00", "21:00"], "wed": ["16:00", "21:00"], "thu": ["16:00", "23:00"],
         "fri": ["13:00", "23:00"], "sat": ["13:00", "23:00"], "sun": ["13:00", "18:00"]}
SAT = date(2026, 12, 26)   # a Saturday: opens 1 PM, sunset about 4:37 PM
MON = date(2026, 12, 28)


def at(day, h, m=0):
    return datetime(day.year, day.month, day.day, h, m, tzinfo=CST)


class TheSun(unittest.TestCase):
    def test_sunset_is_right_to_a_few_minutes(self):
        # Minneapolis almanac: Dec 25 sets 4:36 PM CST; Jun 21 sets 9:03 PM CDT (8:03 CST).
        for day, (h, m) in ((date(2026, 12, 25), (16, 36)), (date(2027, 6, 21), (20, 3))):
            _, sunset = sun.sun_times(day)
            self.assertLess(abs(sunset - at(day, h, m)), timedelta(minutes=4))

    def test_bright_by_day_low_after_dark_and_a_smooth_fade_between(self):
        _, sunset = sun.sun_times(SAT)
        self.assertEqual(sun.sun_level(at(SAT, 13), SAT), sun.DAY_LEVEL)
        self.assertEqual(sun.sun_level(sunset - sun.FADE_BEFORE, SAT), sun.DAY_LEVEL)
        self.assertEqual(sun.sun_level(sunset + sun.FADE_AFTER, SAT), sun.NIGHT_LEVEL)
        self.assertEqual(sun.sun_level(at(SAT, 22), SAT), sun.NIGHT_LEVEL)
        self.assertEqual(sun.sun_level(at(SAT + timedelta(days=1), 1), SAT), sun.NIGHT_LEVEL)
        last, minute = sun.DAY_LEVEL, sunset - sun.FADE_BEFORE
        while minute <= sunset + sun.FADE_AFTER:
            level = sun.sun_level(minute, SAT)
            self.assertLessEqual(level, last, "it only ever goes down")
            self.assertLessEqual(last - level, 2, "no step anyone could see")
            last, minute = level, minute + timedelta(minutes=1)
        self.assertEqual(last, sun.NIGHT_LEVEL)


class TheDay(unittest.TestCase):
    def test_lights_come_on_30_minutes_before_we_open(self):
        self.assertIsNone(sun.business_day(at(SAT, 12, 29), HOURS, []))
        day, start, closes = sun.business_day(at(SAT, 12, 30), HOURS, [])
        self.assertEqual((day, start, closes), (SAT, at(SAT, 12, 30), at(SAT, 23)))

    def test_after_midnight_still_belongs_to_the_night_before(self):
        sunday = SAT + timedelta(days=1)
        self.assertEqual(sun.business_day(at(sunday, 1), HOURS, [])[0], SAT)
        self.assertIsNone(sun.business_day(at(sunday, 5), HOURS, []))

    def test_closed_days_get_nothing(self):
        self.assertIsNone(sun.business_day(at(MON, 17), HOURS, []))          # Mondays
        self.assertIsNone(sun.business_day(at(SAT, 17), HOURS, [SAT.isoformat()]))  # a holiday
        self.assertIsNone(sun.step(at(MON, 17), {}, 0, HOURS, [])[1])


class TheRules(unittest.TestCase):
    def look(self, when, state, current, bar_look=None):
        return sun.step(when, state, current, HOURS, [], bar_look)

    def test_a_new_day_turns_them_on_at_the_suns_level(self):
        state, level = self.look(at(SAT, 12, 30), {"day": "2026-12-24", "off": True}, 0)
        self.assertEqual(level, sun.DAY_LEVEL)
        self.assertEqual((state["day"], state["off"]), (SAT.isoformat(), False))
        # opening after dark (a winter Tuesday at 4 PM is already fading)
        tue = date(2026, 12, 29)
        _, level = self.look(at(tue, 15, 30), {}, 0)
        self.assertEqual(level, sun.DAY_LEVEL)
        _, level = self.look(at(tue, 17, 30), {}, 0)
        self.assertEqual(level, sun.NIGHT_LEVEL)

    def test_it_follows_the_sun_and_says_nothing_when_already_right(self):
        state = {"day": SAT.isoformat(), "off": False}
        self.assertIsNone(self.look(at(SAT, 14), state, sun.DAY_LEVEL)[1])
        self.assertEqual(self.look(at(SAT, 20), state, sun.DAY_LEVEL)[1], sun.NIGHT_LEVEL)
        self.assertEqual(self.look(at(SAT, 14), state, 55)[1], sun.DAY_LEVEL)  # a nudge at the wall

    def test_turned_off_stays_off_until_the_deck_turns_the_bar_lights_back_on(self):
        state = {"day": SAT.isoformat(), "off": False}
        state, level = self.look(at(SAT, 21), state, 0, "off")     # ALL OFF or BAR LIGHTS OFF
        self.assertIsNone(level)
        self.assertTrue(state["off"])
        state, level = self.look(at(SAT, 21, 1), state, 0, "off")
        self.assertIsNone(level)
        state, level = self.look(at(SAT, 21, 2), state, 0, None)   # the deck didn't answer
        self.assertIsNone(level)
        state, level = self.look(at(SAT, 21, 3), state, 0, "on")   # BAR LIGHTS ON
        self.assertEqual(level, sun.NIGHT_LEVEL)
        self.assertFalse(state["off"])

    def test_off_at_the_wall_is_not_undone_by_a_deck_that_still_says_on(self):
        state = {"day": SAT.isoformat(), "off": False}
        for minute in range(3):
            state, level = self.look(at(SAT, 21, minute), state, 0, "on")
            self.assertIsNone(level)
        # back on at the wall: it takes over again
        state, level = self.look(at(SAT, 21, 5), state, 80, "on")
        self.assertEqual(level, sun.NIGHT_LEVEL)

    def test_it_never_sets_zero(self):
        when = at(SAT, 12, 30)
        while when < at(SAT + timedelta(days=1), 4):
            _, level = self.look(when, {"day": SAT.isoformat()}, 50)
            self.assertGreaterEqual(level, sun.NIGHT_LEVEL)
            when += timedelta(minutes=30)

    def test_a_first_look_after_closing_leaves_dark_lights_dark(self):
        state, level = self.look(at(SAT, 23, 30), {"day": "2026-12-24"}, 0, "off")
        self.assertIsNone(level)
        self.assertTrue(state["off"])
        self.assertIsNone(self.look(at(SAT, 23, 31), state, 0, "off")[1])

    def test_reading_the_helper(self):
        text = "/zone/1 100%, /zone/2 100%, /zone/3 (taptables) 100%, /zone/4 (taptrack) 42%"
        self.assertEqual(sun.level_in(text), 42)
        self.assertEqual(sun.level_in('{"taptables": 100, "taptrack": "0%"}'), 0)
        self.assertIsNone(sun.level_in("/zone/1 100%, /zone/2 100%"))


def opts(a):
    return {k: v["value"] for k, v in a["options"].items()}


def tap_calls(actions):
    """(zone, percent) for every call to one of the two taproom dimmers."""
    out = []
    for a in actions:
        url = opts(a).get("url", "")
        if url.startswith(deck.HOUSE_URL) and "zone=tap" in url:
            q = dict(part.split("=") for part in url.split("?")[1].split("&"))
            out.append((q["zone"], int(q["pct"])))
    return out


class TheDeck(unittest.TestCase):
    def test_bulbs_on_or_dim_put_the_tables_dimmer_at_full_and_leave_the_track_to_the_sun(self):
        for on in (True, "dim"):
            self.assertEqual(tap_calls(deck.taproom(on)), [(deck.TAP_TABLES, 100)])

    def test_bulbs_off_turns_the_track_off_and_never_cuts_power_to_the_bulbs(self):
        self.assertEqual(tap_calls(deck.taproom(False)), [(deck.TAP_TRACK, 0)])
        for look in (deck.look_daytime(), deck.look_preshow(), deck.look_show(), deck.look_off(),
                     deck.front_off()):
            for zone, pct in tap_calls(look):
                if zone == deck.TAP_TABLES:
                    self.assertEqual(pct, 100)

    def test_a_show_leaves_the_track_lights_alone(self):
        self.assertEqual(tap_calls(deck.look_preshow() + deck.look_show()), [])

    def test_the_saved_deck_file_has_them(self):
        saved = (HERE / "av/companion/sisyphus-deck.companionconfig").read_text(encoding="utf-8")
        self.assertIn(f"zone={deck.TAP_TABLES}&pct=100", saved)
        self.assertIn(f"zone={deck.TAP_TRACK}&pct=0", saved)


if __name__ == "__main__":
    unittest.main()
