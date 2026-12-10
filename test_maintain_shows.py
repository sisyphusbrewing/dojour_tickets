"""Checks for the daily show maintenance: which listings come off the website.

Dates are built from "now" so the checks never depend on today's date.
"""
import unittest
from datetime import datetime, timedelta

from show_dates import CENTRAL_TZ, in_date_order
import maintain_shows


NOW = datetime.now(CENTRAL_TZ).replace(hour=12, minute=0, second=0, microsecond=0)


def name(when, clock=True):
    """A showtime the way the website names it, e.g. "Sun Nov 15 • 3:00 PM"."""
    if clock:
        return f"{when:%a %b} {when.day} • {when:%-I:%M %p}"
    return f"Starts {when:%A %B} {when.day}th - Multiple Week Class"


def product(title, names, made, tags=(), kind="Tickets"):
    return {"id": "gid://shopify/Product/1", "title": title, "handle": "x", "productType": kind,
            "tags": list(tags), "isGiftCard": False, "createdAt": made.isoformat(),
            "variants": {"nodes": [{"id": f"v{i}", "title": n, "selectedOptions": []}
                                   for i, n in enumerate(names)]}}


def archived(p):
    return [x["title"] for x, _ in maintain_shows.plan([p], NOW)["archive"]]


class FinishedClasses(unittest.TestCase):
    def test_a_multi_week_class_comes_down_eight_weeks_after_it_starts(self):
        start = NOW - timedelta(days=59)
        p = product("Stand-Up Comedy - Intro Class", [name(start, clock=False)], start - timedelta(days=20))
        self.assertEqual(archived(p), ["Stand-Up Comedy - Intro Class"])

    def test_a_long_finished_class_is_not_read_as_next_years_class(self):
        start = NOW - timedelta(days=150)
        p = product("Stand-Up Comedy - Intro Class", [name(start, clock=False)], start - timedelta(days=20))
        self.assertEqual(archived(p), ["Stand-Up Comedy - Intro Class"])

    def test_a_class_that_is_still_running_stays_up(self):
        start = NOW - timedelta(days=21)
        p = product("Stand-Up Comedy - Intro Class", [name(start, clock=False)], start - timedelta(days=20))
        self.assertEqual(archived(p), [])

    def test_a_class_that_has_not_started_stays_up(self):
        start = NOW + timedelta(days=30)
        p = product("Improv Workshop", [name(start, clock=False)], NOW - timedelta(days=5))
        self.assertEqual(archived(p), [])

    def test_a_class_showcase_comes_down_once_it_has_happened(self):
        when = (NOW - timedelta(days=3)).replace(hour=15)
        p = product("Stand-Up Class Showcase", [name(when)], when - timedelta(days=30), kind="Class")
        self.assertEqual(archived(p), ["Stand-Up Class Showcase"])

    def test_an_upcoming_class_showcase_stays_up(self):
        when = (NOW + timedelta(days=3)).replace(hour=15)
        p = product("Stand-Up Class Showcase", [name(when)], NOW - timedelta(days=30), kind="Class")
        self.assertEqual(archived(p), [])

    def test_no_auto_archive_still_keeps_anything_up(self):
        when = (NOW - timedelta(days=3)).replace(hour=15)
        p = product("Stand-Up Class Showcase", [name(when)], when - timedelta(days=30),
                    tags=["no-auto-archive"], kind="Class")
        self.assertEqual(archived(p), [])

    def test_a_class_with_no_readable_date_is_left_alone(self):
        p = product("Pottery Class", ["General Admission"], NOW - timedelta(days=200))
        self.assertEqual(archived(p), [])

    def test_other_scripts_still_see_a_class_as_not_a_show(self):
        p = product("Stand-Up Comedy - Intro Class", ["x"], NOW)
        self.assertEqual(maintain_shows.skip_reason(p), "class/workshop")


class OrdinaryShows(unittest.TestCase):
    def test_a_finished_show_is_archived_and_a_past_date_is_trimmed(self):
        past = (NOW - timedelta(days=2)).replace(hour=19)
        soon = (NOW + timedelta(days=2)).replace(hour=19)
        done = product("Over", [name(past)], NOW - timedelta(days=40))
        half = product("Half", [name(past), name(soon)], NOW - timedelta(days=40))
        plan = maintain_shows.plan([done, half], NOW)
        self.assertEqual([p["title"] for p, _ in plan["archive"]], ["Over"])
        self.assertEqual([(p["title"], [v["title"] for v, _ in vs]) for p, vs in plan["remove_dates"]],
                         [("Half", [name(past)])])


class ShowtimesInOrder(unittest.TestCase):
    def test_dates_typed_out_of_order_are_put_soonest_first(self):
        a = (NOW + timedelta(days=10)).replace(hour=17)
        b = (NOW + timedelta(days=6)).replace(hour=19)
        self.assertEqual(in_date_order([name(a), name(b)], now=NOW), [name(b), name(a)])

    def test_two_shows_the_same_night_keep_early_before_late(self):
        d = NOW + timedelta(days=6)
        late, early = name(d.replace(hour=21)), name(d.replace(hour=19))
        self.assertEqual(in_date_order([late, early], now=NOW), [early, late])

    def test_a_name_with_no_date_leaves_the_list_as_typed(self):
        a = name((NOW + timedelta(days=10)).replace(hour=17))
        self.assertEqual(in_date_order([a, "General Admission"], now=NOW), [a, "General Admission"])


if __name__ == "__main__":
    unittest.main()
