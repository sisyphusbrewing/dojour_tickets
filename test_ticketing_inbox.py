"""Tests for ticketing_inbox.classify(): which conversations in the ticketing@
box office inbox are a customer writing, and which of those are asking for a
refund. Every name and email here is made up. Dates are built relative to now
so the tests never go stale."""
import unittest
from datetime import datetime, timedelta, timezone

from ticketing_inbox import classify, wants_refund

NOW = datetime.now(timezone.utc)
BOX = "ticketing@sisyphusbrewing.com"
OURS = ("On Wed, Dec 23 Sisyphus Box Office <ticketing@sisyphusbrewing.com> wrote:\n"
        "> If you'd rather not travel in the snow, reply to this email and we'll refund your tickets.")


def msg(sender, subject, text="", to=(BOX,), hours_ago=1.0, bulk=False):
    name, _, addr = sender.rpartition(" ")
    return {"from_name": name, "from_email": addr.strip("<>"), "to": list(to), "subject": subject,
            "text": text, "files": [], "bulk": bulk, "date": NOW - timedelta(hours=hours_ago)}


def thread(*messages):
    return {"key": "gm:1", "link": "https://mail.example/1", "messages": list(messages)}


def sent(to, hours_ago=5.0):
    return msg(f"Sisyphus Box Office <{BOX}>", "Show is still on tonight",
               "Reply to this email and we'll refund your tickets.", to=(to,), hours_ago=hours_ago)


class ClassifyTest(unittest.TestCase):
    def test_a_reply_asking_for_a_refund(self):
        row = classify(thread(sent("pat@example.com"),
                              msg("Pat Buyer <pat@example.com>", "Re: Show is still on tonight",
                                  "Thanks, we'd like a refund please.\n\n" + OURS)))
        self.assertTrue(row["wants_refund"])
        self.assertEqual((row["from_email"], row["waiting_on"], row["msg_count"]), ("pat@example.com", "us", 2))

    def test_staying_home_is_a_refund_ask(self):
        row = classify(thread(sent("lee@example.com"),
                              msg("Lee Guest <lee@example.com>", "Re: Show is still on tonight",
                                  "We're going to stay home tonight, the roads are bad.\n\n" + OURS)))
        self.assertTrue(row["wants_refund"])

    def test_our_own_quoted_offer_is_not_an_ask(self):
        # Every reply quotes "we'll refund your tickets". Only their words count.
        row = classify(thread(sent("jo@example.com"),
                              msg("Jo Fan <jo@example.com>", "Re: Show is still on tonight",
                                  "Great, see you tonight!\n\n" + OURS)))
        self.assertFalse(row["wants_refund"])

    def test_no_refund_needed_is_not_an_ask(self):
        row = classify(thread(msg("Jo Fan <jo@example.com>", "Re: Show is still on tonight",
                                  "No refund needed, we'll be there.")))
        self.assertFalse(row["wants_refund"])

    def test_the_copy_of_what_we_sent_is_not_a_conversation(self):
        self.assertIsNone(classify(thread(sent("pat@example.com"))))

    def test_receipts_and_newsletters_are_dropped(self):
        self.assertIsNone(classify(thread(msg("Shopify <no-reply@shopify.com>", "Order #1234 confirmed", "refund policy"))))
        self.assertIsNone(classify(thread(msg("A List <news@list.example>", "Refund season deals", "refund", bulk=True))))

    def test_once_we_answer_it_waits_on_them(self):
        row = classify(thread(msg("Pat Buyer <pat@example.com>", "Wrong night", "Can I get a refund?", hours_ago=3),
                              msg(f"Sisyphus Box Office <{BOX}>", "Re: Wrong night", "Done, refunded.",
                                  to=("pat@example.com",), hours_ago=1)))
        self.assertEqual(row["waiting_on"], "them")
        self.assertTrue(row["wants_refund"])

    def test_a_question_that_is_not_a_refund(self):
        row = classify(thread(msg("Sky Guest <sky@example.com>", "Parking?", "Where do we park for the 7 PM show?")))
        self.assertFalse(row["wants_refund"])
        self.assertEqual(row["waiting_on"], "us")


class WordsTest(unittest.TestCase):
    def test_refund_phrases(self):
        for text in ("Please refund us", "can't make it tonight", "We won't be able to come", "I'd like my money back",
                     "Please cancel our tickets"):
            self.assertTrue(wants_refund(text), text)
        for text in ("See you tonight!", "Thanks for the heads up", "", "We don't need a refund"):
            self.assertFalse(wants_refund(text), text)


if __name__ == "__main__":
    unittest.main()
