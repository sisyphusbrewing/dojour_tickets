"""Tests for push to talk on the god mic (Sam, Dec 7 2026: "Need push to talk god mic").

The announcer's mic in the office must be live only while its key is held: pressing switches
channel 5 on, letting go switches it off, and neither may be a "flip it" (a missed let-go
would then turn the next press into off and the next let-go into on, backwards for the rest
of the night). These read the deck the generator builds; no Companion or mixer needed."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

GOD_CHANNEL = 5
ON, OFF, FLIP = "1", "0", "2"


def mixer_mutes(actions):
    return [{k: v["value"] for k, v in a["options"].items()}
            for a in actions if a["definitionId"] == "mute"]


def god_keys():
    """Every key on the deck that says GOD MIC and switches the mic (not the volume keys)."""
    found = []
    for page in deck.PAGES.values():
        for where, ctrl in page["controls"].items():
            if "GOD MIC" in ctrl["style"]["text"] and "IS LIVE" in ctrl["style"]["text"]:
                found.append((page["name"], where, ctrl))
    return found


class PushToTalk(unittest.TestCase):
    def test_home_and_show_both_have_the_key(self):
        self.assertEqual({name for name, _, _ in god_keys()}, {"HOME", "SHOW"})

    def test_press_is_on_and_let_go_is_off(self):
        for name, where, ctrl in god_keys():
            for step in ctrl["steps"].values():
                down = mixer_mutes(step["action_sets"]["down"])
                up = mixer_mutes(step["action_sets"]["up"])
                self.assertEqual([(m["num"], m["mute"]) for m in down], [(GOD_CHANNEL, ON)], (name, where))
                self.assertEqual([(m["num"], m["mute"]) for m in up], [(GOD_CHANNEL, OFF)], (name, where))

    def test_nothing_on_the_deck_flips_the_god_mic(self):
        for page in deck.PAGES.values():
            for where, ctrl in page["controls"].items():
                for step in ctrl["steps"].values():
                    for acts in step["action_sets"].values():
                        for m in mixer_mutes(acts):
                            if m.get("type") == "/ch/" and m.get("num") == GOD_CHANNEL:
                                self.assertNotEqual(m["mute"], FLIP, (page["name"], where))

    def test_key_says_hold_when_off(self):
        for name, where, ctrl in god_keys():
            self.assertIn("hold to talk", ctrl["feedbacks"][0]["style"]["text"], (name, where))


if __name__ == "__main__":
    unittest.main()
