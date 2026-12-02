"""Tests for av/showcam/showcam.py, which finds the showroom's gimbal cameras and sets OBS
up to record the crowd camera (Dec 1 2026). A pretend OBS stands in for the real one, so
these need no cameras, no network and no OBS."""
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("showcam", Path(__file__).parent / "av/showcam/showcam.py")
showcam = importlib.util.module_from_spec(spec)
spec.loader.exec_module(showcam)

STAGE_URL = "rtsp://192.168.86.27/stream1"


class PretendObs:
    """OBS as it is today: the stage camera, its backup scene with a recording filter, and
    the show scene with the Blackmagic on top."""

    def __init__(self, recording=False):
        self.recording = recording
        self.stuck_once = False
        self.inputs = {"Media": {"kind": "ffmpeg_source",
                                 "settings": {"input": STAGE_URL, "is_local_file": False,
                                              "ffmpeg_options": "rtsp_transport=tcp", "hw_decode": False}},
                       "Blackmagic": {"kind": "dshow_input", "settings": {}}}
        self.filters = {"Media": [{"filterName": "Match to Blackmagic 22a", "filterKind": "clut_filter",
                                   "filterSettings": {"image_path": "C:/luts/22a.cube"}, "filterEnabled": True},
                                  {"filterName": "Match to Blackmagic 21a", "filterKind": "clut_filter",
                                   "filterSettings": {"image_path": "C:/luts/21a.cube"}, "filterEnabled": False}],
                        "OBSBOT backup": [{"filterName": "Source Record", "filterKind": "source_record_filter",
                                           "filterSettings": {"path": "C:/Users/Sam/Videos/OBSBOT backup",
                                                              "filename_formatting": "OBSBOT %CCYY-%MM-%DD",
                                                              "record_mode": 3, "encoder": "obs_x264"},
                                           "filterEnabled": True}]}
        self.scenes = {"Scene": ["Media", "Blackmagic"], "OBSBOT backup": ["Media"], "Blackmagic wide": ["Blackmagic"]}
        self.transforms = {("OBSBOT backup", "Media"): {"rotation": 90.0, "scaleX": 0.5, "scaleY": 0.5,
                                                         "width": 1920, "height": 1080, "sourceWidth": 2160,
                                                         "sourceHeight": 3840, "boundsType": "OBS_BOUNDS_NONE",
                                                         "boundsWidth": 0, "boundsHeight": 0},
                           ("Scene", "Media"): {"rotation": 90.0, "scaleX": 0.5, "scaleY": 0.5}}
        self.changes = []

    def call(self, request, **d):
        if not request.startswith("Get"):
            self.changes.append((request, d))
        if request == "GetRecordStatus":
            return {"outputActive": self.recording}
        if request == "GetInputList":
            return {"inputs": [{"inputName": n} for n in self.inputs]}
        if request == "GetSceneList":
            return {"scenes": [{"sceneName": n} for n in self.scenes]}
        if request == "GetInputSettings":
            i = self.inputs[d["inputName"]]
            return {"inputSettings": dict(i["settings"]), "inputKind": i["kind"]}
        if request == "GetMediaInputStatus":
            self.asked_state = getattr(self, "asked_state", 0) + 1
            return {"mediaState": "OBS_MEDIA_STATE_ENDED" if self.stuck_once and self.asked_state == 1
                    else "OBS_MEDIA_STATE_PLAYING"}
        if request == "SetInputSettings":
            self.inputs[d["inputName"]]["settings"].update(d["inputSettings"])
            return {}
        if request == "GetSourceFilterList":
            return {"filters": list(self.filters.get(d["sourceName"], []))}
        if request == "GetSceneItemList":
            return {"sceneItems": [{"sourceName": n} for n in self.scenes[d["sceneName"]]]}
        if request == "CreateScene":
            self.scenes[d["sceneName"]] = []
            return {}
        if request == "CreateInput":
            self.inputs[d["inputName"]] = {"kind": d["inputKind"], "settings": d["inputSettings"]}
            self.scenes[d["sceneName"]].append(d["inputName"])
            return {"sceneItemId": 1}
        if request == "CreateSceneItem":
            self.scenes[d["sceneName"]].append(d["sourceName"])
            return {"sceneItemId": 9}
        if request == "SetSceneItemIndex":
            name = self.scenes[d["sceneName"]].pop()
            self.scenes[d["sceneName"]].insert(d["sceneItemIndex"], name)
            return {}
        if request == "CreateSourceFilter":
            self.filters.setdefault(d["sourceName"], []).append(
                {"filterName": d["filterName"], "filterKind": d["filterKind"],
                 "filterSettings": d["filterSettings"], "filterEnabled": True})
            return {}
        if request == "SetSourceFilterEnabled":
            for f in self.filters[d["sourceName"]]:
                if f["filterName"] == d["filterName"]:
                    f["filterEnabled"] = d["filterEnabled"]
            return {}
        if request == "GetSceneItemId":
            if d["sourceName"] not in self.scenes[d["sceneName"]]:
                raise showcam.ObsError("no such item")
            return {"sceneItemId": (d["sceneName"], d["sourceName"])}
        if request == "GetSceneItemTransform":
            return {"sceneItemTransform": dict(self.transforms[d["sceneItemId"]])}
        if request == "SetSceneItemTransform":
            self.transforms[d["sceneItemId"]] = d["sceneItemTransform"]
            return {}
        raise AssertionError(f"unexpected request {request}")


def quiet(*_):
    pass


class AddTheCrowdCamera(unittest.TestCase):
    def test_it_is_set_up_like_the_stage_camera_at_its_own_address(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        cam = obs.inputs["Crowd cam"]
        self.assertEqual(cam["kind"], "ffmpeg_source")
        self.assertEqual(cam["settings"]["input"], "rtsp://192.168.86.40/stream1")
        self.assertEqual(cam["settings"]["ffmpeg_options"], "rtsp_transport=tcp")
        self.assertIs(cam["settings"]["hw_decode"], False)
        # The stage camera itself is untouched.
        self.assertEqual(obs.inputs["Media"]["settings"]["input"], STAGE_URL)

    def test_it_records_to_a_folder_of_its_own(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        (rec,) = obs.filters["Crowd cam backup"]
        self.assertEqual(rec["filterKind"], "source_record_filter")
        self.assertEqual(rec["filterSettings"]["path"], "C:/Users/Sam/Videos/Crowd cam backup")
        self.assertEqual(rec["filterSettings"]["filename_formatting"], "Crowd cam %CCYY-%MM-%DD")
        self.assertEqual(rec["filterSettings"]["encoder"], "obs_x264")
        # And the stage camera's file still goes where it went.
        self.assertEqual(obs.filters["OBSBOT backup"][0]["filterSettings"]["path"],
                         "C:/Users/Sam/Videos/OBSBOT backup")

    def test_the_stage_cameras_color_filters_come_over_switched_off(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        self.assertEqual({f["filterName"]: f["filterEnabled"] for f in obs.filters["Crowd cam"]},
                         {"Match to Blackmagic 22a": False, "Match to Blackmagic 21a": False})
        self.assertTrue(obs.filters["Media"][0]["filterEnabled"])   # the stage camera keeps its own

    def test_it_sits_under_everything_in_the_show_scene(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        self.assertEqual(obs.scenes["Scene"], ["Crowd cam", "Media", "Blackmagic"])
        self.assertEqual(obs.scenes["Crowd cam backup"], ["Crowd cam"])

    def test_it_is_not_given_the_stage_cameras_crop_or_turn(self):
        # The two cameras send different shapes; the stage camera's crop cut this one to nothing.
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        self.assertNotIn("SetSceneItemTransform", [c[0] for c in obs.changes])

    def test_a_second_run_changes_nothing(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        obs.changes.clear()
        self.assertEqual(showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet), [])
        self.assertEqual(obs.changes, [])

    def test_a_dry_run_changes_nothing_but_says_what_it_would_do(self):
        obs = PretendObs()
        said = []
        done = showcam.add_crowd_cam(obs, "192.168.86.40", dry_run=True, say=said.append)
        self.assertEqual(obs.changes, [])
        self.assertGreaterEqual(len(done), 5)
        self.assertTrue(all(line.startswith("would ") for line in said))

    def test_nothing_is_touched_while_a_show_records(self):
        obs = PretendObs(recording=True)
        with self.assertRaises(showcam.ObsError):
            showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        with self.assertRaises(showcam.ObsError):
            showcam.repoint(obs, {"A": ["192.168.86.99"]}, {"stage": "A"}, say=quiet)
        self.assertEqual(obs.changes, [])


class TellingTheCamerasApart(unittest.TestCase):
    def test_the_camera_obs_already_uses_is_the_stage_camera(self):
        found = {"OLD1": ["192.168.86.27"], "NEW2": ["192.168.86.40"]}
        self.assertEqual(showcam.work_out_roles(found, {}, "192.168.86.27"), {"stage": "OLD1", "crowd": "NEW2"})

    def test_a_camera_answering_on_two_addresses_is_still_one_camera(self):
        # Dec 1 2026: the stage camera answered on .27 and .48 and was taken for a stranger.
        answers = {"192.168.86.27": "OLD1", "192.168.86.48": "OLD1", "192.168.86.40": "NEW2"}
        found = showcam.scan(ask=answers.get)
        self.assertEqual(found, {"OLD1": ["192.168.86.27", "192.168.86.48"], "NEW2": ["192.168.86.40"]})
        self.assertEqual(showcam.work_out_roles(found, {}, "192.168.86.27"), {"stage": "OLD1", "crowd": "NEW2"})
        obs = PretendObs()
        self.assertEqual(showcam.repoint(obs, found, {"stage": "OLD1"}, say=quiet, pause=quiet), [])

    def test_once_written_down_an_address_change_does_not_swap_them(self):
        found = {"OLD1": ["192.168.86.40"], "NEW2": ["192.168.86.27"]}   # they traded addresses
        saved = {"stage": "OLD1", "crowd": "NEW2"}
        self.assertEqual(showcam.work_out_roles(found, saved, "192.168.86.27"), saved)

    def test_it_does_not_guess_when_it_cannot_tell(self):
        found = {"A": ["192.168.86.50"], "B": ["192.168.86.51"]}
        self.assertEqual(showcam.work_out_roles(found, {}, "192.168.86.27"), {})
        three = {"OLD1": ["192.168.86.27"], "B": ["192.168.86.51"], "C": ["192.168.86.52"]}
        self.assertEqual(showcam.work_out_roles(three, {}, "192.168.86.27"), {"stage": "OLD1"})

    def test_the_serial_is_found_wherever_the_camera_puts_it(self):
        self.assertEqual(showcam.find_serial({"sn": "ABC123"}), "ABC123")
        self.assertEqual(showcam.find_serial({"data": {"device": {"serialNumber": "XYZ"}}}), "XYZ")
        self.assertEqual(showcam.find_serial({"info": [{"model": "Tail 2"}, {"device_sn": "Q9"}]}), "Q9")
        self.assertIsNone(showcam.find_serial({"model": "Tail 2", "version": "7.2"}))

    def test_scanning_keeps_only_addresses_where_a_camera_answered(self):
        answers = {"192.168.86.27": "OLD1", "192.168.86.40": "NEW2"}
        self.assertEqual(showcam.scan(ask=answers.get), {"OLD1": ["192.168.86.27"], "NEW2": ["192.168.86.40"]})


class AfterAnAddressMoved(unittest.TestCase):
    def test_each_input_follows_its_own_camera(self):
        obs = PretendObs()
        showcam.add_crowd_cam(obs, "192.168.86.40", say=quiet)
        found = {"OLD1": ["192.168.86.31"], "NEW2": ["192.168.86.40"]}    # the stage camera moved
        obs.stuck_once = True      # the first try leaves OBS with no picture
        changed = showcam.repoint(obs, found, {"stage": "OLD1", "crowd": "NEW2"}, say=quiet, pause=quiet)
        self.assertEqual([c[0] for c in obs.changes if c[1].get("inputName") == "Media"],
                         ["SetInputSettings", "SetInputSettings"])   # so it is applied a second time
        self.assertEqual(changed, [("stage", "192.168.86.31")])
        self.assertEqual(obs.inputs["Media"]["settings"]["input"], "rtsp://192.168.86.31/stream1")
        self.assertEqual(obs.inputs["Crowd cam"]["settings"]["input"], "rtsp://192.168.86.40/stream1")

    def test_a_camera_that_is_off_is_left_alone(self):
        obs = PretendObs()
        self.assertEqual(showcam.repoint(obs, {}, {"stage": "OLD1"}, say=quiet), [])
        self.assertEqual(obs.inputs["Media"]["settings"]["input"], STAGE_URL)

    def test_the_address_swap_keeps_the_rest_of_the_stream_address(self):
        self.assertEqual(showcam.url_with_host("rtsp://192.168.86.27:554/stream1?x=1", "192.168.86.9"),
                         "rtsp://192.168.86.9:554/stream1?x=1")


if __name__ == "__main__":
    unittest.main()
