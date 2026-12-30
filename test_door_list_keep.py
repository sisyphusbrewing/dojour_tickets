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


class KeepBuyersShopifyNoLongerShows(unittest.TestCase):
    """Shopify only returns the last 60 days of orders. A show that sold out earlier
    than that must keep its door list (Dec 30 2026: Geoff Asmus & Tommy Brennan sold
    out Oct 25-26 and all three lists were wiped the day before the first show)."""

    def setUp(self):
        self.now = datetime.now(CENTRAL_TZ)
        self.oldest_seen = self.now - timedelta(days=60)

    def row(self, days_ago, uid="shopify_1_2"):
        bought = None if days_ago is None else (self.now - timedelta(days=days_ago)).isoformat()
        return {"unique_id": uid, "show_date": show(1), "show_title": "Sold Out Early", "purchased_at": bought}

    def test_show_sold_out_before_the_read_is_kept(self):
        rows = [self.row(66), self.row(65, "shopify_3_4")]
        self.assertEqual(shows_to_purge(rows, [], True, oldest_order_seen=self.oldest_seen), set())

    def test_row_with_no_purchase_date_is_kept(self):
        self.assertEqual(shows_to_purge([self.row(None)], [], True, oldest_order_seen=self.oldest_seen), set())

    def test_recent_show_missing_from_feed_is_still_dropped(self):
        rows = [self.row(10)]
        self.assertEqual(shows_to_purge(rows, [], True, oldest_order_seen=self.oldest_seen),
                         {(show(1), "Sold Out Early")})

    def test_old_show_is_still_dropped_once_it_is_over(self):
        d = show(-3)
        rows = [{"unique_id": "shopify_1_2", "show_date": d, "show_title": "Done",
                 "purchased_at": (self.now - timedelta(days=90)).isoformat()}]
        self.assertEqual(shows_to_purge(rows, [], True, oldest_order_seen=self.oldest_seen), {(d, "Done")})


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
