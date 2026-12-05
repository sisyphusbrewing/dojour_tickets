"""Tests for ad_program.plan(): which shows get which ad plan, and what is due.
Dates are built relative to today so the tests never go stale."""
import unittest
from datetime import datetime, time, timedelta, timezone

from ad_program import CENTRAL, HEAVY, LIGHT, PUSH, STANDARD, plan, ticket_day

NOW = datetime.now(timezone.utc)
TODAY = NOW.astimezone(CENTRAL).date()


def show(title, days, price=29, seats=90, hour=19):
    """An exchange_showtimes row `days` from today at `hour` Central."""
    day = TODAY + timedelta(days=days)
    at = datetime.combine(day, time(hour), CENTRAL)
    return {"show_title": title, "starts_at": at.astimezone(timezone.utc).isoformat(), "price": price, "seats_left": seats}


def sold(title, days, n, source="Website", email="a@b.c", hour="7:00 PM"):
    """A tickets row the way the ticket list writes the show date."""
    day = TODAY + timedelta(days=days)
    return {"show_title": title, "show_date": f"{day:%a, %b} {day.day} • {hour}", "source": source,
            "tickets": n, "email": email}


def one(rows, title):
    got = [r for r in rows if r["title"] == title]
    assert len(got) == 1, got
    return got[0]


class TierTest(unittest.TestCase):
    def test_slow_two_show_run_is_standard(self):
        rows = plan([show("Pat Example", 30), show("Pat Example", 31)], [sold("Pat Example", 30, 10)], [], NOW)
        r = one(rows, "Pat Example")
        self.assertEqual((r["kind"], r["tier"], r["budget"], r["showtimes"]), ("headliner", "standard", STANDARD, 2))
        self.assertEqual((r["sold"], r["seats_left"], r["pct_sold"]), (10, 180, 5))

    def test_slow_run_of_four_showtimes_is_heavy(self):
        times = [show("Pat Example", 30), show("Pat Example", 30, hour=21), show("Pat Example", 31), show("Pat Example", 31, hour=21)]
        self.assertEqual(one(plan(times, [], [], NOW), "Pat Example")["budget"], HEAVY)

    def test_half_sold_is_light(self):
        rows = plan([show("Pat Example", 30, seats=40)], [sold("Pat Example", 30, 50)], [], NOW)
        self.assertEqual(one(rows, "Pat Example")["budget"], LIGHT)

    def test_nearly_sold_out_gets_no_ads(self):
        rows = plan([show("Pat Example", 5, seats=10)], [sold("Pat Example", 5, 80)], [], NOW)
        r = one(rows, "Pat Example")
        self.assertEqual((r["status"], r["tier"], r["budget"], r["todo"]), ("no_ads", "none", 0, None))

    def test_sold_out_gets_no_ads_even_with_no_ticket_rows(self):
        r = one(plan([show("Pat Example", 5, seats=0)], [], [], NOW), "Pat Example")
        self.assertEqual(r["status"], "no_ads")

    def test_sams_dojour_holds_are_not_sales(self):
        tix = [sold("Pat Example", 30, 40, source="Dojour", email=""), sold("Pat Example", 30, 5, source="Dojour")]
        self.assertEqual(one(plan([show("Pat Example", 30)], tix, [], NOW), "Pat Example")["sold"], 5)

    def test_tickets_for_another_night_or_show_dont_count(self):
        tix = [sold("Pat Example", 60, 30), sold("Someone Else", 30, 30)]
        self.assertEqual(one(plan([show("Pat Example", 30)], tix, [], NOW), "Pat Example")["sold"], 0)

    def test_ga_and_vip_seats_of_one_showtime_add_up(self):
        r = one(plan([show("Pat Example", 30, seats=70), show("Pat Example", 30, seats=10)], [], [], NOW), "Pat Example")
        self.assertEqual((r["showtimes"], r["seats_left"]), (1, 80))

    def test_ticket_date_with_or_without_a_year(self):
        self.assertEqual(ticket_day("Fri, Jan 8, 2027 • 7:00 PM"), (1, 8))
        self.assertEqual(ticket_day("Sun, Dec 6 • 5:00 PM"), (12, 6))
        self.assertIsNone(ticket_day("soon"))


class KindTest(unittest.TestCase):
    def test_house_show_gets_the_small_push_a_week_before(self):
        r = one(plan([show("Advice Column!", 30, price=8)], [], [], NOW), "Advice Column!")
        self.assertEqual((r["kind"], r["tier"], r["budget"]), ("house", "push", PUSH))
        self.assertEqual(r["start_on"], (TODAY + timedelta(days=23)).isoformat())
        self.assertIsNone(r["check_on"])

    def test_free_monthly_show_gets_the_push_ten_days_before(self):
        r = one(plan([show("Blingo!", 30, price=0)], [], [], NOW), "Blingo!")
        self.assertEqual((r["kind"], r["budget"]), ("free", PUSH))
        self.assertEqual(r["start_on"], (TODAY + timedelta(days=20)).isoformat())

    def test_weekly_free_nights_are_one_row_already_covered(self):
        times = [show("Tuesday Open Mic", d, price=0) for d in (3, 10, 17, 24)]
        r = one(plan(times, [], [], NOW), "Tuesday Open Mic")
        self.assertEqual((r["status"], r["budget"], r["todo"], r["key"]), ("covered", 0, None, "tuesday open mic|weekly"))

    def test_each_monthly_edition_is_its_own_row(self):
        rows = plan([show("Advice Column!", 20, price=8), show("Advice Column!", 48, price=8)], [], [], NOW)
        self.assertEqual(len(rows), 2)

    def test_cancelled_show_gets_no_row(self):
        self.assertEqual(plan([show("Pat Example - CANCELLED", 30)], [], [], NOW), [])

    def test_far_off_show_waits(self):
        self.assertEqual(plan([show("Pat Example", 200)], [], [], NOW), [])


class ClockTest(unittest.TestCase):
    def test_more_than_three_weeks_out_is_not_due(self):
        r = one(plan([show("Pat Example", 30)], [], [], NOW), "Pat Example")
        self.assertEqual((r["status"], r["todo"]), ("not_yet", None))
        self.assertEqual(r["build_on"], (TODAY + timedelta(days=9)).isoformat())
        self.assertEqual(r["start_on"], (TODAY + timedelta(days=16)).isoformat())

    def test_inside_three_weeks_is_due_to_build(self):
        r = one(plan([show("Pat Example", 21)], [], [], NOW), "Pat Example")
        self.assertEqual((r["status"], r["todo"]), ("due", "build"))

    def test_ads_end_half_an_hour_before_the_last_showtime(self):
        r = one(plan([show("Pat Example", 30), show("Pat Example", 31, hour=21)], [], [], NOW), "Pat Example")
        last = datetime.combine(TODAY + timedelta(days=31), time(20, 30), CENTRAL)
        self.assertEqual(datetime.fromisoformat(r["ends_at"]), last)


class SavedRowTest(unittest.TestCase):
    def saved(self, **kw):
        first = TODAY + timedelta(days=kw.pop("days", 10))
        row = {"key": "pat example|" + first.isoformat(), "family": "pat example", "kind": "headliner",
               "first_night": first.isoformat(), "last_night": (first + timedelta(days=1)).isoformat(),
               "status": "running", "tier": "standard", "budget": 120}
        row.update(kw)
        return row

    def test_a_built_campaign_keeps_its_status_tier_and_budget(self):
        old = self.saved(status="waiting_sam", budget=200, tier="heavy")
        r = one(plan([show("Pat Example", 10, seats=5)], [sold("Pat Example", 10, 85)], [old], NOW), "Pat Example")
        self.assertEqual((r["status"], r["tier"], r["budget"], r["todo"]), ("waiting_sam", "heavy", 200, None))

    def test_slow_running_campaign_a_week_out_is_offered_more_once(self):
        old = self.saved(days=6)
        r = one(plan([show("Pat Example", 6), show("Pat Example", 7)], [], [old], NOW), "Pat Example")
        self.assertEqual(r["todo"], "top_up")
        old["top_up_offered_at"] = NOW.isoformat()
        r = one(plan([show("Pat Example", 6), show("Pat Example", 7)], [], [old], NOW), "Pat Example")
        self.assertIsNone(r["todo"])

    def test_running_campaign_selling_fine_is_left_alone(self):
        old = self.saved(days=6)
        r = one(plan([show("Pat Example", 6, seats=30)], [sold("Pat Example", 6, 60)], [old], NOW), "Pat Example")
        self.assertIsNone(r["todo"])

    def test_run_that_has_started_keeps_its_row(self):
        # Friday has played and dropped off the list; Saturday is still on it.
        old = self.saved(days=-1)
        rows = plan([show("Pat Example", 0, hour=23)], [], [old], NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["key"], rows[0]["first_night"]), (old["key"], old["first_night"]))

    def test_finished_run_still_spending_is_flagged_to_close(self):
        old = self.saved(days=-3, ends_at=(NOW - timedelta(days=1)).isoformat(), title="Pat Example")
        rows = plan([], [], [old], NOW)
        self.assertEqual([(r["key"], r["todo"]) for r in rows], [(old["key"], "close")])

    def test_finished_and_closed_run_is_left_out(self):
        old = self.saved(days=-3, status="done", ends_at=(NOW - timedelta(days=1)).isoformat())
        self.assertEqual(plan([], [], [old], NOW), [])

    def test_sams_no_is_remembered(self):
        old = self.saved(days=10, status="skipped", budget=0)
        r = one(plan([show("Pat Example", 10)], [], [old], NOW), "Pat Example")
        self.assertEqual((r["status"], r["todo"]), ("skipped", None))

    def test_next_months_edition_is_not_last_months_row(self):
        old = self.saved(days=-20, status="done", family="advice column!", key="advice column!|x", kind="house")
        rows = plan([show("Advice Column!", 9, price=8)], [], [old], NOW)
        self.assertEqual((len(rows), rows[0]["status"], rows[0]["todo"]), (1, "due", "build"))


if __name__ == "__main__":
    unittest.main()
