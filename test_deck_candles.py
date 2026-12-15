"""Checks the table candles' keys on the deck: every ON and every OFF goes out as four pulses,
two seconds apart, to each of the three IR blasters (Sam, Dec 14 2026: "it should turn them on 4
pulses spaced out and then when you turn them off 4 spaced out pulses", then "let's do 2 second
pauses")."""
import os
import sys
import unittest
from urllib.parse import unquote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "av", "companion"))
import build_companion_config as deck  # noqa: E402


def url_of(act):
    """A deck step's web address, or None for a step that isn't a web call."""
    url = act.get("options", {}).get("url")
    return url.get("value") if isinstance(url, dict) else url


def commands(on):
    """What each blaster is told, as plain text."""
    out = []
    for act in deck.candles(on):
        out.append(unquote(url_of(act).split("cmnd=", 1)[1]))
    return out


class CandlePulses(unittest.TestCase):
    def test_four_pulses_two_seconds_apart_on_and_off(self):
        for on in (True, False):
            sent = commands(on)
            self.assertEqual(len(sent), len(deck.CANDLE_BLASTERS))
            for cmd in sent:
                self.assertTrue(cmd.startswith("Backlog "))
                parts = cmd[len("Backlog "):].split(";")
                if not parts[0].startswith("IRsend "):
                    parts = parts[1:]  # this blaster's wait for its turn, checked below
                pulses = [p for p in parts if p.startswith("IRsend ")]
                gaps = [p for p in parts if p.startswith("Delay ")]
                self.assertEqual(len(pulses), 4)
                self.assertEqual(gaps, ["Delay 20"] * 3)
                # pulse, gap, pulse, gap ... never two pulses back to back
                self.assertEqual(len(parts), 7)
                for p in pulses:
                    self.assertIn(deck.CANDLE_CODES[on], p)
                    self.assertNotIn(deck.CANDLE_CODES[not on], p)

    def test_the_blasters_take_turns(self):
        """No two blasters fire at the same moment: with all three at once, OFF left candles
        lit (crowd camera, Dec 14 2026). Each pulse time, in tenths of a second from the key
        press, must be at least half a second from every other blaster's."""
        self.assertEqual(len(deck.CANDLE_STAGGER), len(deck.CANDLE_BLASTERS))
        for on in (True, False):
            times = []
            for cmd in commands(on):
                t, mine = 0, []
                for part in cmd[len("Backlog "):].split(";"):
                    if part.startswith("Delay "):
                        t += int(part.split()[1])
                    else:
                        mine.append(t)
                times.append(mine)
            for i, a in enumerate(times):
                for b in times[i + 1:]:
                    for x in a:
                        for y in b:
                            self.assertGreaterEqual(abs(x - y), 5)

    def test_every_look_and_key_uses_the_same_pulses(self):
        # PRE-SHOW, DAYTIME, ALL OFF and the CANDLES key all go through candles_set().
        for on in (True, False):
            urls = [url_of(a) for a in deck.candles_set(on) if url_of(a)]
            self.assertEqual(urls, [url_of(a) for a in deck.candles(on)])


if __name__ == "__main__":
    unittest.main()
