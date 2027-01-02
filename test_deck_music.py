"""Tests for "music follows the show" on the showroom Stream Deck (Sam, Nov 13 2026:
"the music didn't automatically turn down when I hit start show").

START SHOW has to fade the music out, END SHOW has to bring it back, and nothing may
"remember" the music level while it is already faded out (it would remember silence, and
the music would never come back). These read the deck the generator builds; they don't
need Companion or the mixer."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)

MUSIC_CHANNEL = 3


def control(page, row, col):
    return deck.PAGES[page]["controls"][(row, col)]


def presses(ctrl):
    """What each press choice does: a list (one per choice) of (action, options) pairs."""
    out = []
    for i in sorted(ctrl["steps"], key=int):
        out.append([(a["definitionId"], {k: v["value"] for k, v in a["options"].items()})
                    for a in ctrl["steps"][i]["action_sets"]["down"]])
    return out


def names(step):
    return [name for name, _ in step]


def music(step, name):
    """The mixer actions called `name` on the MUSIC channel in one press choice."""
    return [opts for n, opts in step if n == name and opts.get("num") == MUSIC_CHANNEL]


def sets(step, variable):
    return [opts["value"] for n, opts in step if n == "custom_variable_set_value" and opts["name"] == variable]


class StartShow(unittest.TestCase):
    def setUp(self):
        self.key = control(deck.PAGE_HOME, 0, 2)
        self.normal, self.show_already_on, self.music_already_out = presses(self.key)

    def test_picks_the_right_choice(self):
        self.assertEqual(self.key["options"]["stepProgression"], "expression")
        self.assertEqual(self.key["options"]["stepExpression"],
                         "$(custom:room_look) == 'show' ? 2 : ($(custom:music_out) == 1 ? 3 : 1)")

    def test_fades_the_music_out(self):
        step = names(self.normal)
        self.assertEqual(len(music(self.normal, "fad_s")), 1)
        fade = music(self.normal, "fad")
        self.assertEqual(len(fade), 1)
        self.assertEqual(fade[0]["fad"], "0.0")            # all the way down
        self.assertEqual(fade[0]["duration"], 3000)        # over 3 seconds
        # the level is remembered before the fade starts, or it would remember silence
        self.assertLess(step.index("fad_s"), step.index("fad"))
        self.assertEqual(sets(self.normal, "music_out"), ["1"])
        self.assertEqual(sets(self.normal, "room_look"), ["show"])

    def test_show_already_on_only_opens_the_show_screen(self):
        # It also re-reads the open mic lineup (Nov 17 2026), which touches no lights or sound.
        lineup = [n for n, o in self.show_already_on if n == "post" and o["url"].endswith("/rpc/mic_deck")]
        self.assertEqual(len(lineup), 1)
        # ... and tonight's walk-on songs (Nov 19 2026), a GET to the office PC's helper.
        walkons = [o["url"] for n, o in self.show_already_on if n == "get"]
        self.assertEqual(walkons, [deck.WALKON_URL + "/load"])
        self.assertEqual([n for n in names(self.show_already_on) if n not in ("post", "get")], ["set_page"])

    def test_music_already_out_is_not_remembered_again(self):
        self.assertEqual(music(self.music_already_out, "fad_s"), [])
        self.assertEqual(music(self.music_already_out, "fad"), [])
        self.assertEqual(sets(self.music_already_out, "room_look"), ["show"])   # the show still starts


class EndShow(unittest.TestCase):
    def setUp(self):
        self.key = control(deck.PAGE_END, 1, 1)
        self.music_in, self.music_out = presses(self.key)

    def test_brings_the_music_back_when_it_is_out(self):
        self.assertEqual(self.key["options"]["stepExpression"], "$(custom:music_out) == 1 ? 2 : 1")
        back = music(self.music_out, "fad_r")
        self.assertEqual(len(back), 1)
        self.assertTrue(back[0]["faderLim"])               # never louder than 0 dB
        self.assertEqual(sets(self.music_out, "music_out"), ["0"])

    def test_leaves_the_music_alone_when_staff_already_brought_it_back(self):
        self.assertEqual(music(self.music_in, "fad_r"), [])
        self.assertEqual(sets(self.music_in, "music_out"), [])

    def test_both_choices_still_end_the_show(self):
        for step in (self.music_in, self.music_out):
            self.assertEqual(sets(step, "room_look"), ["pre"])
            self.assertEqual(names(step)[-1], "set_page")


class MusicKnob(unittest.TestCase):
    def test_push_brings_music_back_instead_of_pausing_it(self):
        for page in (deck.PAGE_HOME, deck.PAGE_SHOW, deck.PAGE_MUSIC, deck.PAGE_CLOCK):
            knob = control(page, 3, 1)
            play_pause, bring_back = presses(knob)
            self.assertEqual(knob["options"]["stepExpression"], "$(custom:music_out) == 1 ? 2 : 1")
            self.assertIn("exec", names(play_pause))           # the PC's play/pause key
            self.assertNotIn("exec", names(bring_back))        # which would pause the music it just raised
            self.assertEqual(len(music(bring_back, "fad_r")), 1)
            self.assertEqual(sets(bring_back, "music_out"), ["0"])

    def test_turning_works_the_same_either_way(self):
        knob = control(deck.PAGE_SHOW, 3, 1)
        turns = [[a["definitionId"] for a in knob["steps"][i]["action_sets"][side]]
                 for i in knob["steps"] for side in ("rotate_left", "rotate_right")]
        self.assertEqual(turns, [["fad_a"]] * 4)


class Bluetooth(unittest.TestCase):
    """The Bluetooth receiver on the mixer's line in (Sam, Dec 6 2026). Its keys must only
    ever touch the Aux In strip, never the MUSIC channel or a mic."""

    def test_keys_move_only_the_aux_in(self):
        off, quieter, louder = (control(deck.PAGE_MUSIC, 1, c) for c in (0, 2, 3))
        self.assertEqual(presses(off), [[("usbMute", {"mute": "2"})]])
        for key, ticks in ((quieter, "-3"), (louder, "3")):
            (name, opts), = presses(key)[0]
            self.assertEqual(name, "usbFad_a")
            self.assertEqual(opts["ticks"], ticks)
            self.assertTrue(opts["faderLim"])   # never louder than 0 dB
            self.assertNotIn("num", opts)

    def test_off_key_turns_red_when_muted(self):
        fb, = control(deck.PAGE_MUSIC, 1, 0)["feedbacks"]
        self.assertEqual(fb["definitionId"], "rtn_aux")
        self.assertEqual(fb["options"]["state"]["value"], "1")
        self.assertIn("f_rtn_aux_p", control(deck.PAGE_MUSIC, 1, 0)["style"]["text"])


class Battery(unittest.TestCase):
    """The deck's battery is always on the top-right key (Sam, Dec 6 2026), and the low
    warning still wins when it is low."""

    def check(self, key, name):
        fbs = key["feedbacks"]
        texts = [fb["style"].get("text", "") for fb in fbs]
        readout = [t for t in texts if "battery $(custom:deck_battery)%" in t]
        self.assertTrue(readout and all(t.startswith(name) for t in readout))
        self.assertIn("$(custom:deck_battery) > 0", fbs[texts.index(readout[0])]["options"]["expression"]["value"])
        self.assertIn("PLUG IN DECK", texts[-1])   # last one wins on the key

    def test_home_and_show(self):
        self.check(control(deck.PAGE_HOME, 0, 3), "ALL OFF")
        self.check(control(deck.PAGE_SHOW, 0, 3), "END SHOW")


class WholeDeck(unittest.TestCase):
    def test_level_is_only_remembered_where_music_out_is_checked(self):
        """Any control that remembers the music level must pick its press by music_out,
        and may only remember it in a choice it picks when the music is not out: the first
        choice, or for the walk-on fade (Nov 19 2026) the "4"/"5" side of "music_out == 1 ? 5 : 4"."""
        found = []
        for page in deck.PAGES.values():
            for spot, ctrl in page["controls"].items():
                expression = ctrl["options"]["stepExpression"]
                for i, step in enumerate(presses(ctrl)):
                    if music(step, "fad_s"):
                        found.append((page["name"], spot))
                        self.assertIn("$(custom:music_out) == 1", expression)
                        if i > 0:
                            self.assertIn(f"$(custom:music_out) == 1 ? {i + 2} : {i + 1}", expression)
        # START SHOW, FADE MUSIC OUT, and the walk-on fade on WALK-ON and START CLOCK
        self.assertEqual(sorted(found), sorted([("HOME", (0, 2)), ("MUSIC", (1, 1)), ("SHOW", (0, 1)), ("SHOW", (1, 1))]))

    def test_music_out_variable_starts_at_zero(self):
        self.assertEqual(deck.CUSTOM_VARIABLES["music_out"][1], 0)


class PreShowStartsTheMusic(unittest.TestCase):
    """Sam, Dec 15 2026: "As part of the preshow on the stream deck it should make sure
    music is playing"."""

    def setUp(self):
        self.key = control(deck.PAGE_HOME, 0, 1)
        self.plain, self.keep_rec, self.music_out, self.keep_rec_music_out = presses(self.key)

    def starts(self, step):
        return [opts["path"] for n, opts in step if n == "exec" and "start-music.ps1" in opts["path"]]

    def test_picks_the_right_choice(self):
        self.assertEqual(self.key["options"]["stepExpression"],
                         "($(custom:rec_hand) == 1 ? 2 : 1) + ($(custom:music_out) == 1 ? 2 : 0)")

    def test_every_choice_starts_the_music_and_unmutes_it(self):
        for step in presses(self.key):
            self.assertEqual(len(self.starts(step)), 1)
            self.assertEqual(music(step, "mute")[-1]["mute"], "1")   # "1" is un-muted on this mixer

    def test_it_runs_a_local_file_never_a_download(self):
        path = self.starts(self.plain)[0]
        self.assertIn('-File "C:\\Users\\Sam\\sisyphus-av\\music\\start-music.ps1"', path)
        self.assertNotIn("http", path.lower())

    def test_it_never_presses_play_pause(self):
        # the play/pause key would PAUSE music that is already playing
        for step in presses(self.key):
            self.assertFalse([o for n, o in step if n == "exec" and "SendKeys" in o["path"]])

    def test_music_faded_out_is_brought_back_not_remembered(self):
        for step in (self.music_out, self.keep_rec_music_out):
            self.assertEqual(len(music(step, "fad_r")), 1)
            self.assertEqual([int(v) for v in sets(step, "music_out")], [0])
            self.assertEqual(music(step, "fad_s"), [])
        for step in (self.plain, self.keep_rec):
            self.assertEqual(music(step, "fad_r"), [])

    def test_music_comes_first_so_the_lights_hold_nothing_back(self):
        for step in presses(self.key):
            self.assertEqual(names(step)[0], "exec")

    def test_the_script_only_ever_says_play(self):
        script = (Path(__file__).parent / "av/music/start-music.ps1").read_text()
        self.assertIn("$MEDIA_PLAY = 46", script)
        self.assertLess(script.index("Tell $window $MEDIA_PLAY"), script.index("$MEDIA_PLAY_PAUSE\n"))


if __name__ == "__main__":
    unittest.main()


class PreShowKeepsTheGodMicLive(unittest.TestCase):
    """Sam, Dec 29 2026: "The god mic can be live during preshow now - added a mic that is
    push to talk". The mic's own button does the muting, so PRE-SHOW switches its channel on."""
    GOD_MIC_CHANNEL = 5

    def god(self, step):
        return [opts for n, opts in step if n == "mute" and opts.get("num") == self.GOD_MIC_CHANNEL]

    def test_every_choice_of_pre_show_switches_it_on(self):
        for step in presses(control(deck.PAGE_HOME, 0, 1)):
            self.assertEqual([o["mute"] for o in self.god(step)], ["1"])   # "1" is un-muted, never a toggle

    def test_no_other_look_key_touches_it(self):
        # DAYTIME, START SHOW, ALL OFF and END SHOW leave the god mic as the GOD MIC key left it
        for page, row, col in [(deck.PAGE_HOME, 0, 0), (deck.PAGE_HOME, 0, 2), (deck.PAGE_HOME, 0, 3)]:
            for step in presses(control(page, row, col)):
                self.assertEqual(self.god(step), [], (page, row, col))
        for ctrl in deck.PAGES[deck.PAGE_END]["controls"].values():
            for step in presses(ctrl) if ctrl.get("steps") else []:
                self.assertEqual(self.god(step), [])

    def test_the_god_mic_key_still_turns_it_off_by_hand(self):
        keys = [c for p in deck.PAGES.values() for c in p["controls"].values()
                if "GOD MIC\\nIS LIVE" in str(c.get("style", {}).get("text", ""))]
        self.assertTrue(keys)
        for key in keys:
            self.assertEqual([o["mute"] for step in presses(key) for o in self.god(step)], ["2"])

    def test_reset_sound_loads_the_show_mix_then_switches_it_back_on(self):
        # Sam, Jan 1 2027: "fix reset sound". The saved show mix has the god mic muted.
        keys = [c for p in deck.PAGES.values() for c in p["controls"].values()
                if str(c.get("style", {}).get("text", "")).startswith("RESET\\nSOUND")]
        self.assertTrue(keys)
        for key in keys:
            (step,) = presses(key)
            self.assertEqual(names(step), ["load_snap", "wait", "mute"])
            self.assertEqual(step[0][1]["snap"], "1")
            self.assertGreaterEqual(int(step[1][1]["time"]), 500)
            self.assertEqual([o["mute"] for o in self.god(step)], ["1"])
