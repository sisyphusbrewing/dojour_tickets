"""Tests for the stage mics on the showroom Stream Deck: mics 1 to 4 on the MIC screen, mics 5
and 6 (mixer channels 11 and 12) one tap further (Sam, Dec 29 2026: "Add 11 and 12 to the deck
as well"). These read the deck the generator builds; they don't need Companion or the mixer."""
import importlib.util
import json
import unittest
from pathlib import Path

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("deck", HERE / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)


def acts(ctrl, when="down"):
    return [(a["definitionId"], {k: v["value"] for k, v in a["options"].items()})
            for step in ctrl["steps"].values() for a in step["action_sets"].get(when, [])]


class Mics(unittest.TestCase):
    WHERE = {  # mic name: (page, column, mixer channel)
        "MIC 1": (deck.PAGE_MIC, 0, 1), "MIC 2": (deck.PAGE_MIC, 1, 2),
        "MIC 3": (deck.PAGE_MIC, 2, 9), "MIC 4": (deck.PAGE_MIC, 3, 10),
        "MIC 5": (deck.PAGE_MIC_MORE, 0, 11), "MIC 6": (deck.PAGE_MIC_MORE, 1, 12),
        "GOD MIC": (deck.PAGE_MIC_MORE, 2, 5),
    }

    def test_key_tile_and_knob_all_work_the_same_channel(self):
        for name, (page, col, ch) in self.WHERE.items():
            controls = deck.PAGES[page]["controls"]
            self.assertIn(name, json.dumps(controls[(1, col)]))
            for row in (1, 2, 3):
                for action, opts in acts(controls[(row, col)]):
                    self.assertEqual((action, opts["num"], opts["mute"]), ("mute", ch, "2"), name)
            for turn in ("rotate_left", "rotate_right"):
                turned = acts(controls[(3, col)], turn)
                self.assertEqual([(a, o["num"]) for a, o in turned], [("fad_a", ch)], name)
                self.assertTrue(turned[0][1]["faderLim"], name)  # never pushed past 0 dB

    def test_mics_5_and_6_are_one_tap_from_the_mic_screen_and_back(self):
        there = deck.PAGES[deck.PAGE_MIC]["controls"][(0, 3)]
        back = deck.PAGES[deck.PAGE_MIC_MORE]["controls"][(0, 0)]
        self.assertEqual([o["page"] for _, o in acts(there)], [deck.PAGE_MIC_MORE])
        self.assertEqual([o["page"] for _, o in acts(back)], [deck.PAGE_MIC])

    def test_the_committed_deck_file_has_the_new_screen(self):
        saved = json.loads(deck.OUT.read_text())
        self.assertEqual(saved["pages"][str(deck.PAGE_MIC_MORE)]["name"], "MICS 5 + 6")


if __name__ == "__main__":
    unittest.main()
