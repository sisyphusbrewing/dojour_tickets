"""Tests for "a show can't record silent" on the showroom Stream Deck (Nov 20 2026).

Only one OBS scene has the room's sound on it. A recording started while OBS sits on any
other scene has a picture and no sound, so every key that starts the recording has to put
OBS on that scene first. These read the deck the generator builds; they don't need
Companion or OBS."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "deck", Path(__file__).parent / "av/companion/build_companion_config.py")
deck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deck)


def control(page, row, col):
    return deck.PAGES[page]["controls"][(row, col)]


def presses(ctrl):
    """What each press choice does: a list (one per choice) of (connection, action, options)."""
    out = []
    for i in sorted(ctrl["steps"], key=int):
        out.append([(a["connectionId"], a["definitionId"], {k: v["value"] for k, v in a["options"].items()})
                    for a in ctrl["steps"][i]["action_sets"]["down"]])
    return out


def obs(step):
    """The OBS actions in one press choice, in the order the deck sends them."""
    return [(name, opts) for conn, name, opts in step if conn == deck.OBS]


def every_press():
    """Every press choice of every key, knob and touch tile on the deck."""
    for page in deck.PAGES.values():
        for ctrl in page["controls"].values():
            for step in presses(ctrl):
                yield step


class StartingTheRecording(unittest.TestCase):
    def test_start_show_goes_to_the_show_scene_then_records(self):
        normal, show_already_on, music_already_out = presses(control(deck.PAGE_HOME, 0, 2))
        for step in (normal, music_already_out):
            self.assertEqual(obs(step), [("set_scene", {"scene": deck.OBS_SHOW_SCENE}),
                                         ("recording", {"action": "start"})])
        # The deck restarted mid-show: the key only opens the SHOW screen and must not
        # touch OBS (a scene change would show up in the recording).
        self.assertEqual(obs(show_already_on), [])

    def test_the_tap_to_record_key_does_the_same(self):
        (step,) = presses(control(deck.PAGE_SHOW, 0, 0))
        self.assertEqual(obs(step), [("set_scene", {"scene": deck.OBS_SHOW_SCENE}),
                                     ("recording", {"action": "start"})])

    def test_nothing_starts_a_recording_without_the_scene_first(self):
        starts = 0
        for step in every_press():
            actions = obs(step)
            for i, (name, opts) in enumerate(actions):
                if name == "recording" and opts.get("action") in ("start", "toggle"):
                    starts += 1
                    self.assertIn(("set_scene", {"scene": deck.OBS_SHOW_SCENE}), actions[:i])
        self.assertGreaterEqual(starts, 4)   # START SHOW (two of its three choices), tap = record, START RECORDING

    def test_the_scene_is_only_changed_when_a_recording_starts(self):
        # Stopping, the other looks and every other key leave OBS's scene alone.
        for step in every_press():
            names = [name for name, _ in obs(step)]
            if "set_scene" in names:
                self.assertIn("recording", names)

    def test_the_other_looks_only_stop_the_recording(self):
        for col in (0, 1):   # DAYTIME, PRE-SHOW
            # PRE-SHOW has two more choices (music faded out, Dec 15 2026): the odd ones are
            # the normal press, the even ones a recording started by hand.
            for normal in presses(control(deck.PAGE_HOME, 0, col))[0::2]:
                self.assertEqual(obs(normal), [("recording", {"action": "stop"})])
        (all_off,) = presses(control(deck.PAGE_HOME, 0, 3))
        self.assertEqual(obs(all_off), [("recording", {"action": "stop"})])


def variables_set(step):
    return {o["name"]: o["value"] for conn, name, o in step if name == "custom_variable_set_value"}


def pages_opened(step):
    return [o["page"] for conn, name, o in step if name == "set_page"]


class StartRecordingKey(unittest.TestCase):
    """START RECORDING on HOME (Sam, Dec 9 2026): for a show that doesn't use our lights, so
    nobody presses START SHOW. It records and changes nothing else."""

    def key(self):
        return control(deck.PAGE_HOME, 1, 1)

    def test_it_starts_the_recording_on_the_scene_with_sound_and_touches_nothing_else(self):
        start, already_recording = presses(self.key())
        self.assertEqual(obs(start), [("set_scene", {"scene": deck.OBS_SHOW_SCENE}),
                                      ("recording", {"action": "start"})])
        self.assertEqual(variables_set(start), {"rec_hand": "1"})
        # Only OBS, the two camera aims and its own note: no mixer, no lights, no music, no page.
        for conn, name, opts in start:
            if conn == deck.HTTP:
                self.assertTrue(opts["url"].endswith("/ptz/preset"), opts["url"])
            else:
                self.assertIn(conn, (deck.OBS, deck.INTERNAL))
        self.assertEqual(pages_opened(start), [])

    def test_a_tap_while_recording_asks_first_and_stops_nothing(self):
        start, already_recording = presses(self.key())
        self.assertEqual(obs(already_recording), [])
        self.assertEqual(pages_opened(already_recording), [deck.PAGE_REC_STOP])
        self.assertIn("obs:recording", self.key()["options"]["stepExpression"])

    def test_the_question_page_no_is_under_the_finger_and_yes_only_stops(self):
        (no,) = presses(control(deck.PAGE_REC_STOP, 1, 1))   # same spot as the key itself
        self.assertEqual(obs(no), [])
        self.assertEqual(pages_opened(no), [deck.PAGE_HOME])
        (yes,) = presses(control(deck.PAGE_REC_STOP, 0, 3))
        self.assertEqual(obs(yes), [("recording", {"action": "stop"})])
        self.assertEqual(variables_set(yes), {"rec_hand": "0"})
        self.assertEqual(pages_opened(yes), [deck.PAGE_HOME])
        self.assertEqual([c for c, n, o in yes if c not in (deck.OBS, deck.INTERNAL)], [])

    def test_daytime_and_pre_show_leave_a_hand_started_recording_running(self):
        for col in (0, 1):
            key = control(deck.PAGE_HOME, 0, col)
            choices = presses(key)
            self.assertIn("rec_hand", key["options"]["stepExpression"])
            # PRE-SHOW has two more choices (music faded out, Dec 15 2026): each pair is the
            # normal press, then the same press with a recording started by hand.
            for normal, by_hand in zip(choices[0::2], choices[1::2]):
                self.assertEqual(obs(by_hand), [])
                # Apart from the recording, the look does exactly what it always does.
                self.assertEqual([a for a in normal if a[0] != deck.OBS], by_hand)

    def test_every_action_on_the_look_keys_has_its_own_id(self):
        for col in (0, 1):
            ids = [a["id"] for step in control(deck.PAGE_HOME, 0, col)["steps"].values()
                   for a in step["action_sets"]["down"]]
            self.assertEqual(len(ids), len(set(ids)))

    def test_start_show_and_all_off_forget_the_hand_start(self):
        normal, _, music_out = presses(control(deck.PAGE_HOME, 0, 2))
        for step in (normal, music_out):
            self.assertEqual(variables_set(step).get("rec_hand"), "0")
        (all_off,) = presses(control(deck.PAGE_HOME, 0, 3))
        self.assertEqual(variables_set(all_off).get("rec_hand"), "0")


class AimingTheCameras(unittest.TestCase):
    """START SHOW swings each gimbal camera back to its saved shot (Dec 1 2026: two of them)."""

    def aims(self):
        return [o["url"] for conn, name, o in [(a["connectionId"], a["definitionId"],
                {k: v["value"] for k, v in a["options"].items()}) for a in deck.record(True)]
                if conn == deck.HTTP]

    def test_the_stage_camera_is_aimed_and_the_crowd_camera_only_once_it_has_an_address(self):
        before = deck.CROWD_CAMERA_URL
        try:
            deck.CROWD_CAMERA_URL = None
            self.assertEqual(self.aims(), [deck.CAMERA_URL + "/ptz/preset"])
            deck.CROWD_CAMERA_URL = "http://192.168.86.200/camera/sdk"
            self.assertEqual(self.aims(), [deck.CAMERA_URL + "/ptz/preset",
                                           "http://192.168.86.200/camera/sdk/ptz/preset"])
        finally:
            deck.CROWD_CAMERA_URL = before


if __name__ == "__main__":
    unittest.main()
