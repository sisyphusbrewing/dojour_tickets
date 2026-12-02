"""Tests for Dial a Mood, the wall dial that sets the green room lights (Dec 2 2026).

The dial holds no scenes of its own: each click presses one key on the deck's GREEN ROOM
page. So the list in dial/src/moods.h has to point at the keys the deck really has. Move a
key on the deck without moving it here and the dial would set the wrong mood; these catch
that. They also run the dial's own arithmetic check when a C++ compiler is at hand."""
import importlib.util
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("deck", HERE / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

MOODS_H = (HERE / "dial/src/moods.h").read_text()
# {"WARM UP", 0, 1, true},
MOODS = [(name, int(row), int(col), flag == "true")
         for name, row, col, flag in re.findall(r'\{"([^"]+)",\s*(-?\d+),\s*(-?\d+),\s*(true|false)\}', MOODS_H)]

# What the deck calls each mood on the dial (the value its key puts in green_look).
DECK_NAME = {"OFF": "off", "WARM UP": "warm", "BRIGHT": "bright", "SISYPHUS": "sisyphus", "SHOW TIME": "show",
             "SUNSET": "sunset", "LATE NIGHT": "late", "ACTUALLY GREEN": "green", "PARTY": "party",
             "WONKA": "wonka", "SEXY": "sexy"}


def key_sets(row, col):
    """The first green_look value the key at (row, col) on the GREEN ROOM page sets."""
    key = deck.PAGES[deck.PAGE_GREEN]["controls"][(row, col)]
    for a in key["steps"]["0"]["action_sets"]["down"]:
        opts = {k: v["value"] for k, v in a["options"].items()}
        if opts.get("name") == "green_look":
            return opts["value"]
    return None


class TheDialMatchesTheDeck(unittest.TestCase):
    def test_twelve_clicks(self):
        self.assertEqual(len(MOODS), 12)
        self.assertEqual(MOODS[0][0], "OFF")

    def test_the_page_number_is_the_decks(self):
        self.assertEqual(int(re.search(r"GREEN_PAGE = (\d+)", MOODS_H).group(1)), deck.PAGE_GREEN)

    def test_every_click_presses_the_key_for_its_own_mood(self):
        for name, row, col, _ in MOODS:
            if name == "SURPRISE ME":
                self.assertEqual((row, col), (-1, -1))
                continue
            self.assertEqual(key_sets(row, col), DECK_NAME[name], name)

    def test_every_deck_mood_is_on_the_dial(self):
        on_dial = {DECK_NAME[name] for name, *_ in MOODS if name in DECK_NAME}
        self.assertEqual(on_dial, set(deck.GREEN_ROOM_SCENES) | {"off", "sexy"})

    def test_surprise_never_lands_on_a_working_light_or_the_trap(self):
        may = {name for name, _, _, ok in MOODS if ok}
        self.assertFalse(may & {"OFF", "BRIGHT", "SHOW TIME", "SEXY", "SURPRISE ME"})
        self.assertGreaterEqual(len(may), 5)


@unittest.skipUnless(shutil.which("g++"), "no C++ compiler here")
class TheDialsArithmetic(unittest.TestCase):
    def test_host_check_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "moods_test"
            subprocess.run(["g++", "-std=c++17", "-I", str(HERE / "dial/src"),
                            str(HERE / "dial/test/host/moods_test.cpp"), "-o", str(exe)], check=True)
            self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip(), "ok")


if __name__ == "__main__":
    unittest.main()
