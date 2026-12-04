"""Tests for the barrel room and check-in table lights on the showroom Stream Deck (Dec 3 2026).

Sam added Govee lights in the barrel room ("warm but dim") and on the check-in table in the
hallway. They have no keys: the room looks on HOME set them. These read the deck the
generator builds; they don't need Companion or the lights."""
import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

BARREL = {d for _, d in deck.BARREL_ROOM_BULBS.values()}
TABLE = deck.CHECK_IN_TABLE[1]


def govee_sent(actions):
    out = []
    for a in actions:
        opts = {k: v["value"] for k, v in a["options"].items()}
        if opts.get("url") == deck.GOVEE_URL:
            p = json.loads(opts["body"])["payload"]
            out.append((p["device"], p["capability"]["instance"], p["capability"]["value"]))
    return out


def home_key(col):
    return deck.PAGES[deck.PAGE_HOME]["controls"][(0, col)]["steps"]["0"]["action_sets"]["down"]


def last(sent, device, instance):
    return [v for d, i, v in sent if d == device and i == instance][-1]


class SideRooms(unittest.TestCase):
    def test_barrel_room_is_warm_and_dim_by_day_and_before_a_show(self):
        for col in (0, 1):  # DAYTIME, PRE-SHOW
            sent = govee_sent(home_key(col))
            for bulb in BARREL:
                self.assertEqual(last(sent, bulb, "powerSwitch"), 1)
                self.assertLessEqual(last(sent, bulb, "brightness"), 30)
                rgb = last(sent, bulb, "colorRgb")
                red, green, blue = rgb >> 16, (rgb >> 8) & 255, rgb & 255
                self.assertTrue(red > green > blue, "a warm colour")

    def test_check_in_table_goes_with_the_hallway(self):
        day, pre = govee_sent(home_key(0)), govee_sent(home_key(1))
        self.assertEqual(last(day, TABLE, "colorTemperatureK"), 2700)
        self.assertEqual(last(pre, TABLE, "colorRgb"), deck.HALL_PRESHOW["Hallway 1"][1]["rgb"])
        self.assertEqual(last(pre, TABLE, "brightness"), 100)

    def test_all_off_turns_them_off(self):
        sent = govee_sent(home_key(3))
        for light in BARREL | {TABLE}:
            self.assertEqual([(i, v) for d, i, v in sent if d == light], [("powerSwitch", 0)])

    def test_they_come_last_so_their_pauses_hold_nothing_back(self):
        for col in (0, 1):
            actions = home_key(col)
            ours = [n for n, a in enumerate(actions)
                    if (g := govee_sent([a])) and g[0][0] in BARREL | {TABLE}]
            self.assertEqual(ours[-1], len(actions) - 1)
            after_first = govee_sent(actions[ours[0]:])
            self.assertTrue(all(d in BARREL | {TABLE} for d, _, _ in after_first))

    def test_starting_a_show_does_not_touch_them(self):
        for step in deck.PAGES[deck.PAGE_HOME]["controls"][(0, 2)]["steps"].values():
            sent = govee_sent(step["action_sets"]["down"]) if isinstance(step, dict) else []
            self.assertFalse([s for s in sent if s[0] in BARREL | {TABLE}])


class TheSavedDeckFile(unittest.TestCase):
    """The office PC loads the saved file, not the generator. On Dec 3 2026 the generator
    was changed and the file was not written again, so the load that night changed nothing."""

    def test_saved_file_is_what_the_generator_builds(self):
        saved = json.loads(deck.OUT.read_text())
        self.assertEqual(saved, deck.build(),
                         "Run av/companion/build_companion_config.py and commit the file it writes.")


if __name__ == "__main__":
    unittest.main()
