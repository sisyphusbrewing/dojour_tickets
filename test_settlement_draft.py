"""Checks the settlement draft's money math with Shopify and Dojour stubbed out.

    python -m pytest test_settlement_draft.py   (or just: python test_settlement_draft.py)
"""
import settlement_draft as sd


def test_door_and_pool():
    sd.shopify_sales = lambda t: ([], {
        (t, "Fri Nov 6 • 7:00 PM"): {"tickets": 50, "orders": 30, "gross": 48 * 28.0, "refunded_tickets": 0, "comps": 2},
    })
    sd.dojour_sales = lambda t: {(t, "Sat, Nov 7 2026 • 7:00 PM"): {"tickets": 10, "orders": 5, "vip": 0, "revenue": 250.0}}
    body = sd.draft("Test Comic")
    # web: 48 paid x $25 door = 1200; Dojour keeps its full 250 (no $3 taken, Sam Nov 8 2026)
    assert "Tickets: 60" in body
    assert "Door to the headliner: $1,450.00" in body
    # pool: website only, 48 x $3 = 144, host 48, feature 96
    assert "Host/feature pool: $144.00 (host $48.00, feature $96.00)" in body
    assert "2 free" in body


def test_dojour_down_still_drafts():
    sd.shopify_sales = lambda t: ([], {})
    def boom(t):
        raise RuntimeError("login expired")
    sd.dojour_sales = boom
    body = sd.draft("Test Comic")
    assert "Dojour couldn't be read" in body and "Tickets: 0" in body


def test_venue_holds_are_not_sales():
    # Sam's "Shopify Sales" / "Website Hold" rows have no buyer email (Nov 8 2026).
    import sales_report as sr
    assert sr.is_venue_row({"first_name": "Shopify", "last_name": "Sales", "email": ""})
    assert sr.is_venue_row({"first_name": "Website", "last_name": "Hold"})
    assert not sr.is_venue_row({"first_name": "Pat", "email": "pat@example.com"})
    assert not sr.is_venue_row({"user": {"email": "pat@example.com"}})


def test_past_years_left_out():
    # Home For The Holidays repeats every year; only this run counts (Nov 29 2026).
    sd.shopify_sales = lambda t: ([], {
        (t, "Fri Nov 27 2026 • 7:00 PM"): {"tickets": 90, "orders": 40, "gross": 90 * 18.0, "refunded_tickets": 0, "comps": 0},
        (t, "Sat Nov 28 2026 • 7:00 PM"): {"tickets": 90, "orders": 40, "gross": 90 * 18.0, "refunded_tickets": 0, "comps": 0},
    })
    sd.dojour_sales = lambda t: {
        (t, "Wed, Nov 21 2018 • 8:00 PM"): {"tickets": 85, "orders": 40, "vip": 0, "revenue": 850.0},
        (t, "Sat, Nov 29 2025 • 6:00 PM"): {"tickets": 54, "orders": 30, "vip": 0, "revenue": 1080.0},
        (t, "Fri, Nov 27 2026 • 7:00 PM"): {"tickets": 3, "orders": 2, "vip": 0, "revenue": 60.0},
    }
    body = sd.draft("Home For The Holidays")
    assert "Tickets: 183" in body
    assert "Door to the headliner: $2,760.00" in body
    assert "2018" not in body and "2025" not in body
    assert "Left out: 2 older shows" in body


if __name__ == "__main__":
    test_past_years_left_out()
    test_door_and_pool()
    test_dojour_down_still_drafts()
    test_venue_holds_are_not_sales()
    print("ok")
