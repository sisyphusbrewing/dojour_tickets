"""The door database keeps Dojour buyers until their show, even if Dojour stops
listing the event (Sam, Nov 10 2026, winding Dojour down)."""
import unittest
from datetime import datetime, timedelta

from fetch_tickets import CENTRAL_TZ, format_show_date, shows_to_purge, use_current_showtimes


def show(days):
    return format_show_date((datetime.now(CENTRAL_TZ) + timedelta(days=days)).replace(hour=19, minute=0, second=0, microsecond=0))


class KeepDojourBuyers(unittest.TestCase):
    def test_dojour_show_missing_from_feed_is_kept(self):
        d = show(30)
        rows = [{"unique_id": "dj_86885_abc", "show_date": d, "show_title": "Ian Fidance"}]
        self.assertEqual(shows_to_purge(rows, [], sources_ok=True), set())

    def test_website_show_missing_from_feed_is_dropped(self):
        d = show(30)
        rows = [{"unique_id": "shopify_1_2", "show_date": d, "show_title": "Old Show"}]
        self.assertEqual(shows_to_purge(rows, [], sources_ok=True), {(d, "Old Show")})

    def test_past_dojour_show_is_dropped(self):
        d = show(-3)
        rows = [{"unique_id": "dj_1_x", "show_date": d, "show_title": "Done"}]
        self.assertEqual(shows_to_purge(rows, [], sources_ok=True), {(d, "Done")})

    def test_listed_show_is_kept(self):
        d = show(10)
        rows = [{"unique_id": "shopify_1_2", "show_date": d, "show_title": "Live"}]
        active = [{"show_date": d, "show_title": "Live"}]
        self.assertEqual(shows_to_purge(rows, active, sources_ok=True), set())


def listing_name(days, hour):
    """A showtime's name the way the website writes it, e.g. 'Sat Dec 26 • 5:00 PM'."""
    dt = (datetime.now(CENTRAL_TZ) + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
    return f"{dt:%a} {dt:%b} {dt.day}, {dt.year} • {dt.hour % 12 or 12}:00 PM", format_show_date(dt)


class MovedShowtime(unittest.TestCase):
    """A show that moves keeps one door list (Sam, Dec 15 2026: Nathan Lund 7 PM to 5 PM)."""

    def test_earlier_buyers_follow_the_new_time(self):
        _, old = listing_name(10, 19)
        name, new = listing_name(10, 17)
        tickets = [{"variant_id": 1, "show_date": old}, {"variant_id": 1, "show_date": new}]
        self.assertEqual(use_current_showtimes(tickets, {1: name}), 1)
        self.assertEqual([t["show_date"] for t in tickets], [new, new])

    def test_vip_showtime_name_is_read(self):
        _, old = listing_name(10, 19)
        name, new = listing_name(10, 17)
        tickets = [{"variant_id": 2, "show_date": old}]
        use_current_showtimes(tickets, {2: name + " / VIP / Reserved Seating"})
        self.assertEqual(tickets[0]["show_date"], new)

    def test_deleted_unreadable_or_past_showtime_changes_nothing(self):
        _, old = listing_name(10, 19)
        past, _ = listing_name(-3, 19)
        tickets = [{"variant_id": 1, "show_date": old}, {"variant_id": 2, "show_date": old},
                   {"variant_id": 3, "show_date": old}, {"variant_id": None, "show_date": old}]
        self.assertEqual(use_current_showtimes(tickets, {2: "General Admission", 3: past}), 0)
        self.assertEqual({t["show_date"] for t in tickets}, {old})


if __name__ == "__main__":
    unittest.main()
