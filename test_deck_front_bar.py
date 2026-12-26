"""Tests for the front bar's own Stream Deck page (Dec 7 2026).

Sam ordered a small second deck for the front bar: "it would just run lights and other basic
functions for the bar". The rule these hold: nothing on that deck touches the comedy show
(mics, stage, house lights, hallway, green room, candles, recording, the comic's clock), CLOSE
UP included (Sam, Dec 16 2026: "The front bar stream deck shouldn't be able to do stuff to the
comedy show"). CLOSE UP asks first and turns off the front of the house only.
These read the deck the generator builds; they don't need Companion or the lights."""
import importlib.util
import json
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

FRONT = deck.PAGES[deck.PAGE_FRONT]["controls"]
CLOSE = deck.PAGES[deck.PAGE_FRONT_CLOSE]["controls"]
TAPROOM = {d for _, d in deck.TAPROOM_BULBS.values()}


def steps(control):
    return [control["steps"][k]["action_sets"]["down"] for k in sorted(control["steps"])]


def opts(a):
    return {k: v["value"] for k, v in a["options"].items()}


def govee_sent(actions):
    out = []
    for a in actions:
        o = opts(a)
        if o.get("url") == deck.GOVEE_URL:
            p = json.loads(o["body"])["payload"]
            out.append((p["device"], p["capability"]["instance"], p["capability"]["value"]))
    return out


def tap_dimmers(actions):
    """Calls to the front taproom's own two wall dimmers (Dec 25 2026): the bulbs' circuit,
    held at full, and the track lights, which go off with the bar lights. The helper is the
    comedy room's, but these names are the front of the house."""
    return [a for a in actions
            if opts(a).get("url", "").startswith(deck.HOUSE_URL + "/level?zone=tap")]


def var_set(actions, name):
    return [opts(a)["value"] for a in actions
            if a["definitionId"] == "custom_variable_set_value" and opts(a)["name"] == name]


def pages_opened(actions):
    return [opts(a)["page"] for a in actions if a["definitionId"] == "set_page"]


class FrontBar(unittest.TestCase):
    def test_it_fits_a_neo(self):
        # two rows of four keys, then one row for the touch spots and the little screen
        for page in (FRONT, CLOSE):
            for row, col in page:
                self.assertIn(row, (0, 1, 2))
                self.assertIn(col, (0, 1, 2, 3))
            for (row, col), control in page.items():
                self.assertFalse(control["options"]["rotaryActions"], "the Neo has no knobs")

    def test_light_keys_only_touch_the_front_bar_bulbs(self):
        for col, look in ((0, "on"), (1, "dim"), (2, "off")):
            (actions,) = steps(FRONT[(0, col)])
            sent = govee_sent(actions)
            self.assertEqual({d for d, _, _ in sent}, TAPROOM)
            self.assertEqual(var_set(actions, "bar_look"), [look])
            # every action is a Govee call to a front bar bulb, one call to a front taproom
            # wall dimmer, or the note of which look is on
            self.assertEqual(len(tap_dimmers(actions)), 1)
            self.assertEqual(len(actions), len(sent) + 2)

    def test_dim_is_the_same_colours_and_never_brighter(self):
        on = govee_sent(steps(FRONT[(0, 0)])[0])
        dim = govee_sent(steps(FRONT[(0, 1)])[0])
        colour = lambda sent: {(d, i): v for d, i, v in sent if i != "brightness"}  # noqa: E731
        level = lambda sent: {d: v for d, i, v in sent if i == "brightness"}  # noqa: E731
        self.assertEqual(colour(on), colour(dim))
        for bulb, pct in level(on).items():
            self.assertLess(level(dim)[bulb], pct)
            self.assertGreaterEqual(level(dim)[bulb], 5)

    def test_off_turns_every_front_bar_bulb_off(self):
        sent = govee_sent(steps(FRONT[(0, 2)])[0])
        self.assertEqual(sorted(sent), sorted((d, "powerSwitch", 0) for d in TAPROOM))

    def test_no_key_leaves_for_a_showroom_page(self):
        allowed = {deck.PAGE_FRONT, deck.PAGE_FRONT_CLOSE}
        for page in (FRONT, CLOSE):
            for control in page.values():
                for actions in steps(control):
                    self.assertLessEqual(set(pages_opened(actions)), allowed)

    def test_no_key_on_either_page_reaches_the_comedy_show(self):
        # every key, every step, on the front bar page and on its "are you sure?" page
        front_only = TAPROOM | {deck.CLOSET[1]}
        for name, page in (("front", FRONT), ("close", CLOSE)):
            for spot, control in page.items():
                for actions in steps(control):
                    for a in actions:
                        where = (name, spot)
                        self.assertNotIn(a["connectionId"], (deck.XAIR, deck.OBS), where)
                        url = opts(a).get("url", "")
                        for helper in (deck.STAGE_URL, deck.WALKON_URL, deck.CAMERA_URL, deck.HUBSPACE):
                            self.assertNotIn(helper, url, where)
                        # the comedy room's house lights: only the taproom's own two dimmers
                        if deck.HOUSE_URL in url:
                            self.assertEqual(tap_dimmers([a]), [a], where)
                            self.assertRegex(url, r"zone=(taptables|taptrack)&", where)
                        for var in ("room_look", "candles", "green_look", "rec_hand"):
                            self.assertEqual(var_set([a], var), [], where)
                    self.assertLessEqual({d for d, _, _ in govee_sent(actions)}, front_only,
                                         (name, spot))

    def test_close_up_asks_first_and_is_dead_during_a_show(self):
        key = FRONT[(0, 3)]
        self.assertEqual(key["options"]["stepExpression"], deck.SHOW_IS_ON_STEP)
        ask, during_show = steps(key)
        self.assertEqual(pages_opened(ask), [deck.PAGE_FRONT_CLOSE])
        self.assertEqual(len(ask), 1)
        self.assertEqual(during_show, [])

    def test_yes_turns_off_the_front_only_and_no_does_nothing(self):
        yes = CLOSE[(1, 1)]
        self.assertEqual(yes["options"]["stepExpression"], deck.SHOW_IS_ON_STEP)
        close, during_show = steps(yes)
        sent = govee_sent(close)
        self.assertEqual(sorted(sent),
                         sorted((d, "powerSwitch", 0) for d in TAPROOM | {deck.CLOSET[1]}))
        self.assertEqual(var_set(close, "bar_look"), ["off"])
        # nothing else at all: the Govee calls, the track lights off, the note that the bar
        # is off, and back a page
        self.assertEqual([opts(a)["url"].split("?")[1].split("&")[:2] for a in tap_dimmers(close)],
                         [["zone=taptrack", "pct=0"]])
        self.assertEqual(len(close), len(sent) + 3)
        self.assertEqual(pages_opened(close), [deck.PAGE_FRONT])
        self.assertEqual([a["definitionId"] for a in during_show], ["set_page"])
        (no,) = steps(CLOSE[(0, 3)])
        self.assertEqual([a["definitionId"] for a in no], ["set_page"])
        self.assertEqual(pages_opened(no), [deck.PAGE_FRONT])

    def test_the_page_name_sits_on_the_neos_little_screen(self):
        self.assertEqual(FRONT[(2, 1)]["style"]["text"], "FRONT BAR")
        self.assertNotIn((2, 2), FRONT)

    def test_the_showroom_decks_bar_page_still_works_with_dim(self):
        bar = deck.PAGES[deck.PAGE_BAR]["controls"]
        off_fb = bar[(0, 2)]["feedbacks"][0]
        self.assertIn("== 'off'", opts(off_fb)["expression"])

    def test_every_action_id_is_unique(self):
        ids = []
        for page in deck.PAGES.values():
            for control in page["controls"].values():
                for actions in steps(control):
                    ids += [a["id"] for a in actions]
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
