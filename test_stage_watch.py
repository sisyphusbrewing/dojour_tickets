"""Tests for av/showcam/stage_watch.py, which puts the stage camera back on the stage and its
picture back in OBS after the camera restarts (Dec 31 2026). A pretend OBS and a pretend
camera stand in, so these need no camera, no network and no OBS."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("stage_watch", Path(__file__).parent / "av/showcam/stage_watch.py")
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)

STAGE = {"yaw": -69.8, "pitch": -4.05}          # the saved shot, as the camera gave it Dec 31 2026
PILLAR = {"yaw": -108.8, "pitch": -2.9}         # where it sat after each power-on that night


class PretendObs:
    def __init__(self, recording=False, live=True):
        self.recording = recording
        self.live = live
        self.clock = 189544133
        self.settings = {"input": "rtsp://192.168.86.68/stream1", "ffmpeg_options": "rtsp_transport=tcp"}
        self.changes = []

    def call(self, request, **d):
        if request == "GetInputSettings":
            return {"inputSettings": dict(self.settings)}
        if request == "GetMediaInputStatus":
            if self.live:
                self.clock += 3000
            return {"mediaState": "OBS_MEDIA_STATE_PLAYING", "mediaCursor": self.clock}
        if request == "GetRecordStatus":
            return {"outputActive": self.recording}
        if request == "SetInputSettings":
            self.changes.append(d)
            self.live = True
            return {}
        raise AssertionError(f"unexpected request {request}")


class PretendCamera:
    def __init__(self, pointing=STAGE, shot=STAGE, video=True, obeys=True):
        self.pointing, self.shot, self.video, self.obeys = dict(pointing), shot, video, obeys
        self.moves = 0

    def saved_shot(self, ip):
        return self.shot

    def where_pointing(self, ip):
        return dict(self.pointing)

    def video_answers(self, ip):
        return self.video

    def go_to_saved_shot(self, ip):
        if not self.obeys:
            return False
        self.moves += 1
        self.pointing = dict(self.shot)
        return True


def no_wait(_):
    pass


def looks(obs, cam, times, memory=None, start=1000.0, **kw):
    """Look `times` times, a minute apart. Returns every note written."""
    memory = {} if memory is None else memory
    notes = []
    for i in range(times):
        notes += watch.look(obs, cam, memory, now=start + 60 * i, pause=no_wait, **kw)
    return notes


class ReadingTheCamera(unittest.TestCase):
    def test_the_real_answer_from_the_stage_shot(self):
        reply = bytes.fromhex("01 11 00 0b 00 00 00 07 90 50 0f 0c 05 0e 0f 0f 0c 0a ff")
        at = watch.read_position_reply(reply)
        self.assertAlmostEqual(at["yaw"], -69.75)
        self.assertAlmostEqual(at["pitch"], -4.05)

    def test_an_answer_that_is_not_a_position_is_nothing(self):
        self.assertIsNone(watch.read_position_reply(bytes.fromhex("01 11 00 04 00 00 00 07 90 60 02 ff")))
        self.assertIsNone(watch.read_position_reply(b""))


class Aim(unittest.TestCase):
    def test_on_its_shot_nothing_happens(self):
        obs, cam = PretendObs(), PretendCamera()
        self.assertEqual(looks(obs, cam, 5), [])
        self.assertEqual(cam.moves, 0)
        self.assertEqual(obs.changes, [])

    def test_facing_the_pillar_it_is_sent_back_on_the_second_look(self):
        obs, cam, memory = PretendObs(), PretendCamera(pointing=PILLAR), {}
        looks(obs, cam, 1, memory)
        self.assertEqual(cam.moves, 0)          # one odd reading is not enough
        notes = looks(obs, cam, 1, memory, start=1060.0)
        self.assertEqual(cam.moves, 1)
        self.assertIn("sent it back to the stage", notes[0])

    def test_it_is_re_aimed_even_while_a_show_records(self):
        obs, cam = PretendObs(recording=True), PretendCamera(pointing=PILLAR)
        looks(obs, cam, 2)
        self.assertEqual(cam.moves, 1)
        self.assertEqual(obs.changes, [])       # and OBS is not touched

    def test_a_small_wobble_is_left_alone(self):
        cam = PretendCamera(pointing={"yaw": -68.5, "pitch": -4.8})
        looks(PretendObs(), cam, 5)
        self.assertEqual(cam.moves, 0)

    def test_it_stops_after_three_re_aims_in_an_hour(self):
        class KeepsDrifting(PretendCamera):
            def where_pointing(self, ip):
                return dict(PILLAR)             # someone is holding it somewhere else

        cam = KeepsDrifting()
        notes = looks(PretendObs(), cam, 30)
        self.assertEqual(cam.moves, 3)
        self.assertEqual(sum("leaving it" in n for n in notes), 1)   # said once, not every minute

    def test_a_camera_that_does_not_answer_is_said_once_and_not_moved(self):
        cam = PretendCamera(shot=None)
        notes = looks(PretendObs(), cam, 10)
        self.assertEqual(cam.moves, 0)
        self.assertEqual(sum("does not answer" in n for n in notes), 1)

    def test_dry_run_moves_nothing(self):
        obs, cam = PretendObs(live=False), PretendCamera(pointing=PILLAR)
        notes = looks(obs, cam, 3, dry_run=True)
        self.assertEqual(cam.moves, 0)
        self.assertEqual(obs.changes, [])
        self.assertTrue(any("would re-aim" in n for n in notes))
        self.assertTrue(any("would reopen" in n for n in notes))


class PictureInObs(unittest.TestCase):
    def test_a_frozen_picture_is_reopened_with_the_same_settings(self):
        obs = PretendObs(live=False)
        before = dict(obs.settings)
        notes = looks(obs, PretendCamera(), 1)
        self.assertEqual(len(obs.changes), 1)
        self.assertEqual(obs.changes[0]["inputName"], "Media")
        self.assertEqual(obs.changes[0]["inputSettings"], before)
        self.assertIn("reopened it", notes[0])

    def test_never_while_obs_is_recording(self):
        obs = PretendObs(live=False, recording=True)
        notes = looks(obs, PretendCamera(), 10)
        self.assertEqual(obs.changes, [])
        self.assertEqual(sum("leaving OBS alone" in n for n in notes), 1)

    def test_it_is_reopened_once_the_recording_ends(self):
        obs, memory = PretendObs(live=False, recording=True), {}
        looks(obs, PretendCamera(), 3, memory)
        obs.recording = False
        looks(obs, PretendCamera(), 1, memory, start=1180.0)
        self.assertEqual(len(obs.changes), 1)

    def test_not_if_a_recording_starts_at_the_last_moment(self):
        class StartsRecording(PretendObs):
            asked = 0

            def call(self, request, **d):
                if request == "GetRecordStatus":
                    self.asked += 1
                    return {"outputActive": self.asked > 1}
                return super().call(request, **d)

        obs = StartsRecording(live=False)
        looks(obs, PretendCamera(), 1)
        self.assertEqual(obs.changes, [])

    def test_a_camera_that_will_not_hand_out_video_needs_its_power_button(self):
        obs = PretendObs(live=False)
        notes = looks(obs, PretendCamera(video=False), 10)
        self.assertEqual(obs.changes, [])
        self.assertEqual(sum("power button" in n for n in notes), 1)

    def test_a_reopen_that_did_not_take_is_not_hammered(self):
        class StaysDead(PretendObs):
            def call(self, request, **d):
                out = super().call(request, **d)
                if request == "SetInputSettings":
                    self.live = False
                return out

        obs = StaysDead(live=False)
        looks(obs, PretendCamera(), 10)         # ten minutes
        self.assertEqual(len(obs.changes), 2)   # one try every five


if __name__ == "__main__":
    unittest.main()
