"""Checks for wave_books.py: it only ever reads from Wave, it walks every page,
and it never prints a name or an amount (this repo's logs are public)."""

import contextlib
import datetime as dt
import io
import unittest
from unittest import mock

import wave_books as wb

TODAY = dt.date.today()


def node(i, balance="10.00", kind="INCOME"):
    return {"id": f"acct{i}", "name": f"Secret account {i}", "displayId": "", "isArchived": False,
            "normalBalanceType": "CREDIT", "balanceInBusinessCurrency": balance,
            "currency": {"code": "USD"}, "type": {"value": kind}, "subtype": {"value": "INCOME"}}


def fake_wave(accounts_per_page):
    """A stand-in for Wave: one live business, one archived, accounts over several pages."""
    asked = []

    def ask(question, variables=None):
        asked.append(question)
        if "__type" in question:
            return {"q": {"fields": [{"name": "businesses"}]}, "b": {"fields": [{"name": "accounts"}]}}
        if "accounts(" in question:
            page = variables["page"]
            return {"business": {"accounts": {"pageInfo": {"currentPage": page, "totalPages": len(accounts_per_page)},
                                              "edges": [{"node": n} for n in accounts_per_page[page - 1]]}}}
        return {"businesses": {"pageInfo": {"currentPage": 1, "totalPages": 1}, "edges": [
            {"node": {"id": "biz1", "name": "Secret Club LLC", "isPersonal": False, "isArchived": False}},
            {"node": {"id": "old", "name": "Closed", "isPersonal": False, "isArchived": True}}]}}

    return ask, asked


class ReadOnly(unittest.TestCase):
    def test_every_question_the_script_asks_is_a_plain_read(self):
        for q in (wb.BUSINESSES, wb.ACCOUNTS, wb.OFFERS):
            self.assertTrue(wb.read_only(q))

    def test_a_change_is_refused_before_anything_is_sent(self):
        sent = mock.Mock()
        for q in ("mutation { accountCreate(input: {}) { didSucceed } }",
                  "# just a query\nmutation { x }",
                  "query { a } mutation { b }",
                  "subscription { x }",
                  "{ businesses { edges { node { id } } } }"):
            with self.assertRaises(ValueError):
                wb.ask(q, post=sent)
        sent.assert_not_called()


class Reading(unittest.TestCase):
    def test_every_page_of_accounts_is_read_and_archived_businesses_are_skipped(self):
        ask, asked = fake_wave([[node(1), node(2)], [node(3)]])
        businesses, rows = wb.read_books(TODAY, ask)
        self.assertEqual([b["id"] for b in businesses], ["biz1"])
        self.assertEqual([r["account_id"] for r in rows], ["acct1", "acct2", "acct3"])
        self.assertTrue(all(r["taken_on"] == TODAY.isoformat() and r["business_id"] == "biz1" for r in rows))

    def test_a_row_keeps_the_kind_and_the_balance(self):
        row = wb.account_row({"id": "biz1", "name": "Club"}, node(1, "1,234.50", "EXPENSE"), TODAY)
        self.assertEqual((row["type"], row["balance"], row["currency"], row["normal_balance"]),
                         ("EXPENSE", "1234.50", "USD", "CREDIT"))
        self.assertIsNone(row["display_id"])

    def test_a_missing_balance_stays_empty_not_zero(self):
        self.assertIsNone(wb.account_row({"id": "b"}, node(1, None), TODAY)["balance"])


class Offers(unittest.TestCase):
    def test_wave_refusing_to_say_what_it_offers_does_not_stop_the_run(self):
        def refuses(question, variables=None):
            raise RuntimeError("400")

        def exits(question, variables=None):
            raise SystemExit("Wave answered with an error")
        self.assertIsNone(wb.what_wave_offers(refuses))
        self.assertIsNone(wb.what_wave_offers(exits))

    def test_the_names_are_kept_when_wave_answers(self):
        ask, _ = fake_wave([[node(1)]])
        self.assertEqual(wb.what_wave_offers(ask), {"query": ["businesses"], "business": ["accounts"]})


class PublicLog(unittest.TestCase):
    def test_a_run_prints_counts_only(self):
        ask, _ = fake_wave([[node(1, "98765.43")]])
        out = io.StringIO()
        with mock.patch.object(wb, "ask", ask), mock.patch.object(wb, "WAVE_TOKEN", "t"), \
                mock.patch.dict("os.environ", {"DRY_RUN": "1"}), contextlib.redirect_stdout(out):
            wb.main()
        text = out.getvalue()
        self.assertIn("1 business(es), 1 accounts", text)
        for secret in ("Secret", "98765", "biz1", "acct1"):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
