"""Tests for the green room lights on the showroom Stream Deck (Dec 1 2026).

Sam put Govee lights in the green room and asked for a variety of scenes. These read the
deck the generator builds; they don't need Companion or the lights."""
import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

GREEN_IDS = {d for _, d in deck.GREEN_ROOM_BULBS.values()} | {deck.GREEN_ROOM_FLOOR_LAMP[1]}


def control(page, row, col):
    return deck.PAGES[page]["controls"][(row, col)]


def govee_sent(actions):
    """The Govee commands in a list of actions, as (device id, instance, value)."""
    out = []
    for a in actions:
        opts = {k: v["value"] for k, v in a["options"].items()}
        if opts.get("url") == deck.GOVEE_URL:
            p = json.loads(opts["body"])["payload"]
            out.append((p["device"], p["capability"]["instance"], p["capability"]["value"]))
    return out


def press(ctrl, step="0"):
    return ctrl["steps"][step]["action_sets"]["down"]


def green_only(sent):
    return [s for s in sent if s[0] in GREEN_IDS]


class Scenes(unittest.TestCase):
    def test_every_scene_sets_every_light(self):
        for scene, (_, _, look) in deck.GREEN_ROOM_SCENES.items():
            self.assertEqual(set(look), set(deck.GREEN_ROOM_BULBS) | {"Floor lamp"}, scene)
            sent = govee_sent(deck.green_room(scene))
            self.assertEqual({d for d, _, _ in sent}, GREEN_IDS, scene)
            for device in GREEN_IDS:
                mine = [(i, v) for d, i, v in sent if d == device]
                self.assertEqual(mine[0], ("powerSwitch", 1), scene)
                self.assertEqual(mine[-1][0], "brightness", scene)
                self.assertTrue(1 <= mine[-1][1] <= 100, scene)

    def test_no_key_sends_one_lamp_more_than_six_commands(self):
        # Govee slows down a device that is sent too many commands at once.
        for scene in deck.GREEN_ROOM_SCENES:
            sent = govee_sent(deck.green_room(scene))
            for device in GREEN_IDS:
                self.assertLessEqual(len([s for s in sent if s[0] == device]), 6, scene)

    def test_floor_lamp_bands_cover_the_whole_column_once(self):
        lamp = deck.GREEN_ROOM_FLOOR_LAMP[1]
        for scene in deck.GREEN_ROOM_SCENES:
            segments = [n for d, i, v in govee_sent(deck.green_room(scene))
                        if d == lamp and i == "segmentedColorRgb" for n in v["segment"]]
            if segments:
                self.assertEqual(sorted(segments), list(range(deck.FLOOR_LAMP_SEGMENTS)), scene)

    def test_white_stays_inside_what_the_bulbs_can_do(self):
        for scene in deck.GREEN_ROOM_SCENES:
            for _, instance, value in govee_sent(deck.green_room(scene)):
                if instance == "colorTemperatureK":
                    self.assertTrue(2700 <= value <= 6500, scene)

    def test_off_turns_all_six_off_and_nothing_else(self):
        sent = govee_sent(deck.green_room("off"))
        self.assertEqual(sorted(sent), sorted((d, "powerSwitch", 0) for d in GREEN_IDS))

    def test_a_scene_touches_only_the_green_room(self):
        for scene in [*deck.GREEN_ROOM_SCENES, "off"]:
            sent = govee_sent(deck.green_room(scene))
            self.assertEqual(sent, green_only(sent), scene)


class OneStepAtATime(unittest.TestCase):
    """Govee drops or reorders commands that reach one light in the same instant, so a scene
    goes out as: every light on, a pause, colours, a pause, brightness."""

    def test_on_then_colour_then_brightness_with_pauses_between(self):
        for scene in deck.GREEN_ROOM_SCENES:
            parts = [[]]
            for a in deck.green_room(scene):
                if a["definitionId"] == "wait":
                    self.assertEqual(a["options"]["time"]["value"], deck.GREEN_STEP_MS)
                    parts.append([])
                else:
                    parts[-1].append(a)
            on, colour, level = (govee_sent(p) for p in parts)
            self.assertEqual({i for _, i, _ in on}, {"powerSwitch"}, scene)
            self.assertLessEqual({i for _, i, _ in colour}, {"colorRgb", "colorTemperatureK", "segmentedColorRgb"}, scene)
            self.assertEqual({i for _, i, _ in level}, {"brightness"}, scene)
            for part in (on, colour, level):
                self.assertEqual({d for d, _, _ in part}, GREEN_IDS, scene)


class TheSexyTrap(unittest.TestCase):
    """SEXY is a joke key: red for a moment, an alarm flash, then plain bright white."""

    def steps(self):
        """The Govee commands between each wait, and the waits."""
        parts, waits = [[]], []
        for a in deck.green_sexy():
            if a["definitionId"] == "wait":
                waits.append(a["options"]["time"]["value"])
                parts.append([])
            else:
                parts[-1].append(a)
        return [govee_sent(p) for p in parts], waits

    def test_it_baits_then_flashes_then_ends_bright(self):
        (on, colour, level, up, down, up_again, white), waits = self.steps()
        bait = on + colour + level
        self.assertEqual(waits, [deck.GREEN_STEP_MS] * 2 + [deck.SEXY_BAIT_MS] + [deck.SEXY_FLASH_MS] * 3)
        self.assertEqual({d for d, _, _ in bait}, GREEN_IDS)
        self.assertIn(("colorRgb", deck.SEXY_BAIT[1]["rgb"]), {(i, v) for _, i, v in bait})
        for part, value in ((up, 100), (down, 5), (up_again, 100)):
            self.assertEqual(sorted(part), sorted((d, "brightness", value) for d in GREEN_IDS))
        self.assertEqual(sorted(white), sorted((d, "colorTemperatureK", 4000) for d in GREEN_IDS))

    def test_the_deck_ends_up_saying_bright(self):
        names = [a["options"]["value"]["value"] for a in deck.green_sexy()
                 if a["options"].get("name", {}).get("value") == "green_look"]
        self.assertEqual(names, ["sexy", "bright"])

    def test_it_does_nothing_while_a_show_is_on(self):
        # Sam, Dec 2 2026: the alarm must not go off backstage in the middle of a show.
        key = control(deck.PAGE_GREEN, 2, 1)
        self.assertEqual(key["options"]["stepExpression"], deck.SHOW_IS_ON_STEP)
        normal, during_show = (press(key, step) for step in sorted(key["steps"], key=int))
        self.assertEqual(govee_sent(normal), govee_sent(deck.green_sexy()))
        self.assertEqual(during_show, [])

    def test_no_light_gets_more_than_seven_commands(self):
        sent = govee_sent(deck.green_sexy())
        for device in GREEN_IDS:
            self.assertLessEqual(len([s for s in sent if s[0] == device]), 7)


class OnTheDeck(unittest.TestCase):
    def test_every_scene_has_a_key_and_there_is_an_off(self):
        page = deck.PAGES[deck.PAGE_GREEN]["controls"]
        on_page = set()
        for ctrl in page.values():
            for a in press(ctrl):
                opts = {k: v["value"] for k, v in a["options"].items()}
                if opts.get("name") == "green_look":
                    on_page.add(opts["value"])
        self.assertEqual(on_page, set(deck.GREEN_ROOM_SCENES) | {"off", "sexy"})

    def test_lights_page_opens_it_and_back_returns(self):
        opens = [a["options"]["page"]["value"] for a in press(control(deck.PAGE_LIGHTS, 2, 3))]
        self.assertEqual(opens, [deck.PAGE_GREEN])
        back = [a["options"]["page"]["value"] for a in press(control(deck.PAGE_GREEN, 0, 0))]
        self.assertEqual(back, [deck.PAGE_LIGHTS])

    def test_all_off_turns_the_green_room_off(self):
        sent = green_only(govee_sent(press(control(deck.PAGE_HOME, 0, 3))))
        self.assertEqual(sorted(sent), sorted((d, "powerSwitch", 0) for d in GREEN_IDS))

    def test_pre_show_warms_it_up_but_ending_a_show_leaves_it_alone(self):
        self.assertEqual(green_only(govee_sent(press(control(deck.PAGE_HOME, 0, 1)))),
                         govee_sent(deck.green_room("warm")))
        yes = control(deck.PAGE_END, 1, 1)
        for step in yes["steps"]:
            self.assertEqual(green_only(govee_sent(press(yes, step))), [])

    def test_starting_a_show_and_daytime_leave_it_alone(self):
        for col in (0, 2):
            key = control(deck.PAGE_HOME, 0, col)
            for step in key["steps"]:
                self.assertEqual(green_only(govee_sent(press(key, step))), [])


if __name__ == "__main__":
    unittest.main()
