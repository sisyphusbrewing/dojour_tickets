"""Checks for the weekly mic stories (social/weekly-mics/mic_story.js): when a
story is posted and when it is not, and that a comic's name can't break the
picture. The drawing itself needs a browser and is looked at by eye; this checks
the deciding. Runs the script's own functions through node."""
import json
import shutil
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
SCRIPT = HERE / "social" / "weekly-mics" / "mic_story.js"


def ask(expr):
    """Run one line of JavaScript against the script and give back its answer."""
    code = f"const m = require({json.dumps(str(SCRIPT))}); console.log(JSON.stringify({expr}))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class MicStory(unittest.TestCase):
    def lineup(self, n, **more):
        rows = [{"name": f"Comic {i}", "first": i == 2} for i in range(n)]
        return json.dumps({"mic_date": "2026-12-15", "host_name": "A Host", "lineup": rows, **more})

    def test_no_list_no_story(self):
        self.assertFalse(ask("m.tuesdayPlan(null)")["post"])
        self.assertFalse(ask(f"m.tuesdayPlan({self.lineup(0)})")["post"])
        self.assertFalse(ask(f"m.tuesdayPlan({self.lineup(2)})")["post"])

    def test_a_list_is_posted_in_order(self):
        plan = ask(f"m.tuesdayPlan({self.lineup(12)})")
        self.assertTrue(plan["post"])
        self.assertEqual([x["name"] for x in plan["names"]], [f"Comic {i}" for i in range(12)])
        self.assertEqual([x["first"] for x in plan["names"]].count(True), 1)
        self.assertEqual(plan["host"], "A Host")
        self.assertEqual(plan["more"], 0)

    def test_a_very_long_night_still_fits(self):
        plan = ask(f"m.tuesdayPlan({self.lineup(26)})")
        self.assertEqual(len(plan["names"]), ask("m.MAX_NAMES"))
        self.assertEqual(plan["more"], 26 - ask("m.MAX_NAMES"))

    def test_a_name_cannot_break_the_picture(self):
        bad = json.dumps({"mic_date": "2026-12-15", "host_name": None, "lineup": [
            {"name": "  <b>Bobby</b> \n Tables  ", "first": False},
            {"name": "x" * 90, "first": True}, {"name": "", "first": False},
            {"name": "O'Neil & Sons", "first": False}, {"name": "Plain Name", "first": False}]})
        plan = ask(f"m.tuesdayPlan({bad})")
        self.assertEqual(len(plan["names"]), 4)                 # the empty one is dropped
        self.assertEqual(plan["names"][0]["name"], "<b>Bobby</b> Tables")
        self.assertLessEqual(len(plan["names"][1]["name"]), 40)
        html = ask(f"m.tuesdayHtml(m.tuesdayPlan({bad}))")
        self.assertNotIn("<b>Bobby", html)
        self.assertIn("&lt;b&gt;Bobby&lt;/b&gt; Tables", html)
        self.assertIn("O&#39;Neil &amp; Sons", html)

    def test_day_label(self):
        self.assertEqual(ask('m.dayLabel("2026-12-15")'), "TUE DEC 15")
        self.assertEqual(ask('m.dayLabel("2027-01-07")'), "THU JAN 7")

    def test_thursday_needs_a_showcase_on_the_calendar_today(self):
        # Built from now, so the check never depends on today's date.
        now = datetime.now(timezone.utc)
        today = ask("m.ctParts().date")
        tonight = json.dumps([{"starts_at": now.isoformat()}])
        other_day = json.dumps([{"starts_at": (now + timedelta(days=3)).isoformat()}])
        week = json.dumps({"thursday": {"date": today, "host": " Some  Curator "}})
        plan = ask(f"m.thursdayPlan({week}, {tonight}, {json.dumps(today)})")
        self.assertTrue(plan["post"])
        self.assertEqual(plan["host"], "Some Curator")
        self.assertFalse(ask(f"m.thursdayPlan({week}, {other_day}, {json.dumps(today)})")["post"])
        self.assertFalse(ask(f"m.thursdayPlan({week}, [], {json.dumps(today)})")["post"])
        not_today = json.dumps({"thursday": {"date": "2000-01-06", "host": None}})
        self.assertFalse(ask(f"m.thursdayPlan({not_today}, {tonight}, {json.dumps(today)})")["post"])
        no_host = json.dumps({"thursday": {"date": today, "host": None}})
        self.assertEqual(ask(f"m.thursdayPlan({no_host}, {tonight}, {json.dumps(today)})")["host"], "")


if __name__ == "__main__":
    unittest.main()
