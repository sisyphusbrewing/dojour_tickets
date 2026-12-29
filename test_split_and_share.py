"""Tests for the office-PC recording splitter's audio fallback (Sam, Nov 9 2026):
when nobody presses the stage timer, sets are found from the host's intros."""
import re
import shutil
import subprocess
import tempfile
from unittest import mock
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("split_and_share", Path(__file__).parent / "av/recordings/split_and_share.py")
sas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sas)

KNOWN = ["Joey Hamburger", "Mike Lester", "Ahmed Khalaf", "Kellen Schneider", "Michael Longfellow"]


def talk(start, end, every=20, text="and that's the thing about Minneapolis"):
    """Ordinary set chatter: one short line every `every` seconds."""
    return [{"start": t, "end": t + 8, "text": text} for t in range(start, end, every)]


class AudioSets(unittest.TestCase):
    def show(self):
        segs = talk(0, 600)  # host opener
        segs += [{"start": 600, "end": 605, "text": "Please give it up for Mike Lester, everybody!"}]
        segs += talk(610, 1200)
        segs += [{"start": 1200, "end": 1205, "text": "Make some noise for the very funny Kellyn Schneider, everybody"}]
        segs += talk(1210, 2400)
        segs += [{"start": 2400, "end": 2405, "text": "Welcome to the stage Michael Longfellow, everybody!"}]
        segs += talk(2410, 6000)
        segs += [{"start": 6000, "end": 6004, "text": "One more time for Michael Longfellow! Thanks for coming"}]
        return segs

    def test_splits_at_intros_and_names_each_comic(self):
        sets = sas.audio_sets(self.show(), 6200, KNOWN)
        self.assertEqual([n for _, _, n in sets][1:], ["Mike Lester", "Kellen Schneider", "Michael Longfellow"])
        self.assertEqual([a for a, _, _ in sets][1:], [600, 1200, 2400])
        self.assertAlmostEqual(sets[-1][1], 6009, delta=1)  # ends at the host's sign-off, not the end of the file

    def test_host_opener_is_its_own_set(self):
        a, b, _ = sas.audio_sets(self.show(), 6200, KNOWN)[0]
        self.assertEqual((a, b), (0, 600))

    def test_long_silence_ends_the_show(self):
        segs = self.show()[:-1] + talk(6600, 7200)  # 10 min break, then the next show's crowd
        last = sas.audio_sets(segs, 7300, KNOWN)[-1]
        self.assertLess(last[1], 6100)

    def test_no_intros_in_a_long_file_means_unsorted(self):
        self.assertEqual(sas.audio_sets(talk(0, 6000), 6000, KNOWN), [])

    def test_no_intros_in_a_short_file_is_one_set(self):
        self.assertEqual(len(sas.audio_sets(talk(0, 1800), 1800, KNOWN)), 1)

    def test_intro_without_everybody_counts_for_a_known_comic(self):
        # Sat Nov 14 6 PM: "Please give it up for Gabby Bryan." and no "everybody" after it.
        segs = talk(0, 600) + [{"start": 600, "end": 604, "text": "Please give it up for Gabby Bryan."}] + talk(610, 4000)
        sets = sas.audio_sets(segs, 4100, KNOWN + ["Gabby Bryan"])
        self.assertEqual([(a, n) for a, _, n in sets][-1], (600, "Gabby Bryan"))

    def test_give_it_up_for_a_stranger_is_not_an_intro(self):
        segs = talk(0, 600) + [{"start": 600, "end": 604, "text": "Give it up for Pete Behind The Bar."}] + talk(610, 1800)
        self.assertEqual(len(sas.audio_sets(segs, 1800, KNOWN)), 1)

    def test_same_comic_introduced_twice_is_one_set(self):
        # Sat Nov 14 8 PM: Whisper heard "Lahiru" then "Lehiro" and made two clips of one set.
        segs = talk(0, 300)
        segs += [{"start": 300, "end": 304, "text": "Make some noise for Lahiru Perera, everybody"}] + talk(310, 700)
        segs += [{"start": 700, "end": 704, "text": "Keep it going, welcome Lehiro Perera, everybody"}] + talk(710, 1100)
        segs += [{"start": 1100, "end": 1104, "text": "Please give it up for Mike Lester, everybody"}] + talk(1110, 1800)
        sets = sas.audio_sets(segs, 1800, KNOWN)
        self.assertEqual([(a, b) for a, b, _ in sets][1:], [(300, 1100), (1100, 1800)])

    def test_fix_name_snaps_whisper_spellings(self):
        self.assertEqual(sas.fix_name("Ahmaq Alaf", KNOWN), "Ahmed Khalaf")
        self.assertEqual(sas.fix_name("Dave Chappelle", KNOWN), "Dave Chappelle")  # not on the list: left alone
        self.assertEqual(sas.fix_name("Kellyn Schneider", KNOWN), "Kellen Schneider")
        self.assertEqual(sas.fix_name("Kellen", KNOWN), "Kellen Schneider")


class SplitRecording(unittest.TestCase):
    """Nov 19 2026: OBS saved the open mic as three files and each was going to
    upload as the same "full show.mp4", overwriting the one before."""

    def test_later_files_of_a_show_get_their_own_names(self):
        import tempfile
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            first = datetime(2026, 11, 20, 2, 49, tzinfo=timezone.utc)   # 8:49 PM Central
            later = datetime(2026, 11, 20, 2, 54, tzinfo=timezone.utc)   # 8:54 PM Central
            self.assertEqual(sas.piece_label(out, Path("2026-11-19 20-49-25.mkv"), first), "")
            self.assertEqual(sas.piece_label(out, Path("2026-11-19 20-54-17.mkv"), later), "from 8.54PM")
            # A re-run of either file gets the same name back.
            self.assertEqual(sas.piece_label(out, Path("2026-11-19 20-49-25.mkv"), first), "")
            self.assertEqual(sas.piece_label(out, Path("2026-11-19 20-54-17.mkv"), later), "from 8.54PM")


class Cleanup(unittest.TestCase):
    """Old clip folders go even when they hold a "transcripts" folder (the
    Nov 18 2026 run stopped with Access denied on one)."""
    def test_old_folder_with_subfolder_is_removed(self):
        import os, tempfile, time
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "clips"
            old = out / "2026-01-01 show"
            (old / "transcripts").mkdir(parents=True)
            (old / "transcripts" / "a.json").write_text("{}")
            (old / "full show.mp4").write_text("x")
            new = out / "today show"
            new.mkdir()
            past = time.time() - 30 * 86400
            os.utime(old, (past, past))
            with mock.patch.object(sas, "OUT_DIR", out), mock.patch.object(sas, "DRY", False), \
                 mock.patch.object(sas.subprocess, "run"), mock.patch.dict(os.environ, {"OBS_DIR": tmp}):
                sas.cleanup({})
            self.assertFalse(old.exists())
            self.assertTrue(new.exists())



class RenamedRecording(unittest.TestCase):
    """A handled recording that someone renamed must not be cut again (Nov 25 2026: the 4 AM run
    re-cut four renamed Gabby Bryan recordings over clips whose sound had been fixed by hand)."""
    DONE = {"2026-11-13 20-10-31.mp4": "2026-11-18T05:35:00+00:00"}
    SIZES = {"1116776481": "2026-11-13 20-10-31.mp4"}

    def test_same_size_under_a_new_name_is_the_old_recording(self):
        self.assertEqual(sas.renamed_copy("2026-11-13 Early.mp4", 1116776481, self.DONE, self.SIZES),
                         "2026-11-13 20-10-31.mp4")

    def test_a_new_recording_is_not_mistaken_for_an_old_one(self):
        self.assertIsNone(sas.renamed_copy("2026-11-20 19-58-02.mp4", 1066438181, self.DONE, self.SIZES))

    def test_the_original_name_is_not_called_renamed(self):
        self.assertIsNone(sas.renamed_copy("2026-11-13 20-10-31.mp4", 1116776481, self.DONE, self.SIZES))

class NotesFiles(unittest.TestCase):
    """Dec 5 2026: the office PC's disk filled during a run and left two notes
    files empty; every later run would have crashed on them."""
    def test_an_empty_file_counts_as_nothing_noted(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "recordings-done-sizes.json"
            f.write_text("")
            self.assertEqual(sas.read_book(f), {})
            self.assertEqual(sas.read_book(Path(tmp) / "missing.json"), {})

    def test_a_damaged_done_list_stops_the_run(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "recordings-done.json"
            f.write_text("")
            with self.assertRaises(SystemExit):
                sas.read_book(f, must=True)

    def test_a_failed_save_keeps_the_old_file(self):
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "recordings-done.json"
            sas.write_book(f, {"a.mp4": "then"})
            with mock.patch.object(sas.os, "replace", side_effect=OSError(28, "No space left on device")):
                with self.assertRaises(OSError):
                    sas.write_book(f, {"a.mp4": "then", "b.mp4": "now"})
            self.assertEqual(sas.read_book(f, must=True), {"a.mp4": "then"})

    def test_no_cutting_without_room_on_the_disk(self):
        import collections, tempfile
        from unittest import mock
        usage = collections.namedtuple("usage", "total used free")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "show.mp4"
            src.write_bytes(b"x" * 1000)
            with mock.patch.object(sas, "ROOM_TO_SPARE", 500):
                with mock.patch.object(sas.shutil, "disk_usage", return_value=usage(10000, 8000, 2000)):
                    self.assertFalse(sas.room_for(src, tmp))
                with mock.patch.object(sas.shutil, "disk_usage", return_value=usage(10000, 7000, 3000)):
                    self.assertTrue(sas.room_for(src, tmp))


class BackupCameras(unittest.TestCase):
    """Dec 5 2026: nothing cleared the backup cameras' folders and they filled the disk."""
    def run_it(self, waiting_main=False):
        import os, tempfile, time
        from datetime import datetime, timedelta, timezone
        self.tmp = tempfile.TemporaryDirectory()
        obs = Path(self.tmp.name)
        old, new = time.time() - 10 * 86400, time.time() - 3600
        files = {}
        for folder in ("OBSBOT backup", "Crowd cam backup", "Sisyphus clips"):
            (obs / folder).mkdir()
            for name, when in (("old.mp4", old), ("new.mp4", new)):
                f = obs / folder / name
                f.write_text("x")
                os.utime(f, (when, when))
                files[folder, name] = f
        main = obs / "main old.mp4"
        main.write_text("x")
        os.utime(main, (old + 600, old + 600))
        done = {} if waiting_main else {"main old.mp4": "then"}
        sas.clear_backup_cameras(obs, done, datetime.now(timezone.utc) - timedelta(days=7))
        return files, main

    def tearDown(self):
        self.tmp.cleanup()

    def test_week_old_backup_files_go_and_newer_ones_stay(self):
        files, main = self.run_it()
        self.assertFalse(files["OBSBOT backup", "old.mp4"].exists())
        self.assertFalse(files["Crowd cam backup", "old.mp4"].exists())
        self.assertTrue(files["OBSBOT backup", "new.mp4"].exists())
        self.assertTrue(files["Crowd cam backup", "new.mp4"].exists())

    def test_only_the_backup_folders_are_touched(self):
        files, main = self.run_it()
        self.assertTrue(files["Sisyphus clips", "old.mp4"].exists())
        self.assertTrue(main.exists())

    def test_kept_while_that_nights_main_recording_waits_to_be_cut(self):
        files, main = self.run_it(waiting_main=True)
        self.assertTrue(files["OBSBOT backup", "old.mp4"].exists())
        self.assertTrue(files["Crowd cam backup", "old.mp4"].exists())


class DriveToNas(unittest.TestCase):
    """Sam, Dec 5 2026: two weeks on Drive, then the NAS."""
    def test_nothing_leaves_drive_when_the_nas_is_away(self):
        import os, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sas.subprocess, "run") as run, \
             mock.patch.dict(os.environ, {"NAS_RECORDINGS": str(Path(tmp) / "gone" / "recordings")}):
            self.assertFalse(sas.archive_old_drive_videos())
            run.assert_not_called()

    def test_old_videos_are_moved_not_deleted(self):
        import os, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sas.subprocess, "run") as run, \
             mock.patch.dict(os.environ, {"NAS_RECORDINGS": str(Path(tmp) / "recordings")}):
            run.return_value.returncode = 0
            self.assertTrue(sas.archive_old_drive_videos())
            first = run.call_args_list[0].args[0]
            self.assertEqual(first[:4], ["rclone", "move", sas.REMOTE, str(Path(tmp) / "recordings")])
            self.assertIn(f"{sas.KEEP_DRIVE_DAYS}d", first)
            self.assertIn("_*/**", first)  # the check-picture folders stay
            self.assertFalse(any(call.args[0][1] in ("delete", "purge") for call in run.call_args_list))

    def test_tonights_clips_are_copied_to_the_nas_in_the_same_folders(self):
        import os, tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sas.subprocess, "run") as run, \
             mock.patch.object(sas, "OUT_DIR", Path(tmp)), mock.patch.object(sas, "DRY", False), \
             mock.patch.dict(os.environ, {"NAS_RECORDINGS": str(Path(tmp) / "recordings")}):
            run.return_value.returncode = 0
            self.assertTrue(sas.copy_clips_to_nas())
            self.assertEqual(run.call_args.args[0][:4], ["rclone", "copy", tmp, str(Path(tmp) / "recordings")])

    def test_comics_are_told_the_same_number_of_days(self):
        import re
        mail = (Path(__file__).parent / "recording_mail.py").read_text()
        self.assertEqual(int(re.search(r"^KEEP_DAYS = (\d+)", mail, re.M).group(1)), sas.KEEP_DRIVE_DAYS)


if __name__ == "__main__":
    unittest.main()


class TimerCoverage(unittest.TestCase):
    """Nov 13 2026: one stage-timer press for the first comic only, and the cutter called that set the
    headliner. Presses that don't cover the show mean: find the sets from the audio instead."""

    def setUp(self):
        from datetime import datetime, timedelta, timezone
        self.t0 = datetime(2030, 1, 1, 2, 0, tzinfo=timezone.utc)
        self.m = lambda minutes: self.t0 + timedelta(minutes=minutes)

    def test_one_short_press_is_not_trusted(self):
        sets = [(self.m(5), self.m(32), None)]
        self.assertFalse(sas.timer_covers_show(sets, self.t0, self.m(100)))

    def test_presses_for_every_comic_are_trusted(self):
        sets = [(self.m(5), self.m(20), None), (self.m(20), self.m(35), None), (self.m(35), self.m(95), None)]
        self.assertTrue(sas.timer_covers_show(sets, self.t0, self.m(100)))

    def test_two_short_presses_in_a_long_show_are_not_trusted(self):
        sets = [(self.m(5), self.m(15), None), (self.m(15), self.m(25), None)]
        self.assertFalse(sas.timer_covers_show(sets, self.t0, self.m(100)))


class NightlyTaskCommand(unittest.TestCase):
    """Nov 20 2026: the 4 AM task was one hidden PowerShell line that downloaded this script from GitHub and
    ran it. Microsoft Defender judged that line to be malware and stopped the task, so no recording was cut
    or sent that night. The task must only ever run a plain local file."""

    def setUp(self):
        folder = Path(__file__).parent / "av/recordings"
        self.setup = (folder / "setup.ps1").read_text()
        self.runner = folder / "run-recordings.ps1"

    def test_the_task_runs_a_local_file_not_a_one_liner(self):
        actions = [line for line in self.setup.splitlines() if "New-ScheduledTaskAction" in line]
        self.assertEqual(len(actions), 1)
        self.assertIn("-File", actions[0])
        self.assertIn("run-recordings.ps1", actions[0])
        self.assertNotIn("-Command", actions[0])
        self.assertNotIn("Invoke-WebRequest", actions[0])
        self.assertNotIn("http", actions[0])

    def test_setup_puts_the_runner_on_the_pc(self):
        self.assertTrue(self.runner.exists())
        self.assertIn("'run-recordings.ps1'", self.setup)

    def test_the_runner_keeps_the_working_script_when_the_download_is_bad(self):
        text = self.runner.read_text()
        # downloads to a side file, checks it is Python, and only then replaces the real one
        self.assertIn("split_and_share.new.py", text)
        self.assertIn("py_compile", text)
        self.assertLess(text.index("py_compile"), text.index("Move-Item -Force $new $script"))
        self.assertIn("py -3 $script @args", text)

    def test_the_runner_writes_the_log_in_one_encoding(self):
        # Windows PowerShell's ">>" writes UTF-16; mixing that with UTF-8 made recordings.log unreadable
        # on Nov 20 2026. Everything goes through Log (UTF-8) instead.
        code = [line for line in self.runner.read_text().splitlines() if not line.lstrip().startswith("#")]
        self.assertFalse([line for line in code if ">>" in line])
        self.assertTrue(any("Add-Content" in line and "-Encoding UTF8" in line for line in code))


class LeveledSound(unittest.TestCase):
    """Every clip's sound is brought up to a normal listening level (Sam, Dec 28 2026: Jake
    Silberman's Dec 26 set "was hard to hear"; the clips measured -22 to -35 LUFS)."""

    def test_the_picture_is_copied_and_only_the_sound_is_made_over(self):
        cmd = sas.cut_command("show.mp4", 60.0, 480.0, "clip.mp4", level=True)
        self.assertEqual(cmd[cmd.index("-c:v") + 1], "copy")
        self.assertEqual(cmd[cmd.index("-af") + 1], sas.LEVEL_SOUND)
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "aac")
        self.assertNotIn("-c", cmd)
        self.assertEqual(cmd[-1], "clip.mp4")

    def test_the_target_is_a_normal_listening_level(self):
        self.assertIn(f"loudnorm=I={sas.LEVEL_LUFS}", sas.LEVEL_SOUND)
        self.assertTrue(-18 <= sas.LEVEL_LUFS <= -14)
        self.assertTrue(sas.LEVEL)  # on unless --no-level is given

    def test_without_leveling_nothing_is_re_made(self):
        cmd = sas.cut_command("show.mp4", 60.0, 480.0, "clip.mp4", level=False)
        self.assertEqual(cmd[cmd.index("-c") + 1], "copy")
        self.assertNotIn("-af", cmd)

    def test_a_failed_leveling_still_gives_the_comic_a_clip(self):
        from datetime import datetime, timedelta, timezone
        start = datetime.now(timezone.utc)
        ran = []

        def run(cmd, check=False, **kw):
            ran.append(cmd)
            return mock.Mock(returncode=1 if "-af" in cmd else 0)

        with mock.patch.object(sas.subprocess, "run", run), mock.patch.object(sas, "DRY", False), \
                mock.patch.object(sas, "LEVEL", True), mock.patch("builtins.print"):
            sas.cut("show.mp4", start, start, start + timedelta(minutes=8), Path("clip.mp4"))
        self.assertEqual(len(ran), 2)
        self.assertIn("-af", ran[0])
        self.assertNotIn("-af", ran[1])

    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg, which the office PC has")
    def test_a_quiet_clip_comes_out_at_listening_level(self):
        # A made-up quiet "voice" (tone bursts at about -30 dB), cut for real, then measured.
        with tempfile.TemporaryDirectory() as d:
            src, dest = Path(d) / "show.mp4", Path(d) / "clip.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=10:d=30",
                            "-f", "lavfi", "-i", "sine=f=300:d=30,volume=-22dB,tremolo=f=2:d=0.9",
                            "-shortest", "-c:v", "libx264", "-c:a", "aac", str(src)], check=True)
            subprocess.run(sas.cut_command(src, 2, 25, dest, level=True), check=True)
            out = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(dest), "-af", "ebur128", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            loud = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", out)[-1])
            self.assertAlmostEqual(loud, sas.LEVEL_LUFS, delta=2.5)
