"""Checks for personal_inbox.py: how a conversation in Sam's personal Gmail is
summed up, and what the script may change there. Every name and address here
is made up. Dates are built relative to now so the tests never go stale."""
import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from unittest import mock

import personal_inbox as p

NOW = datetime.now(timezone.utc)
ME = "me@home.example"


def msg(sender, subject, text="", hours_ago=1.0, bulk=False, files=()):
    name, _, addr = sender.rpartition(" ")
    return {"from_name": name, "from_email": addr.strip("<>"), "to": [ME], "subject": subject,
            "text": text, "files": list(files), "bulk": bulk, "date": NOW - timedelta(hours=hours_ago)}


def thread(*messages, key="gm:1"):
    return {"key": key, "link": "https://mail.example/1", "messages": list(messages)}


class SummarizeTest(unittest.TestCase):
    def test_a_person_waiting_on_me(self):
        row = p.summarize(thread(msg("Pat Friend <pat@example.com>", "Re: Dinner Friday?", "Are you two free?")), ME,
                          {"1": {"inbox": True, "unread": True, "starred": False, "tab": None}})
        self.assertEqual((row["waiting_on"], row["automatic"], row["i_wrote"]), ("me", False, False))
        self.assertEqual((row["in_inbox"], row["unread"], row["tab"]), (True, True, "primary"))
        self.assertEqual(row["subject"], "Dinner Friday?")
        self.assertEqual(row["from_email"], "pat@example.com")

    def test_my_reply_last_means_their_turn(self):
        row = p.summarize(thread(msg("Pat Friend <pat@example.com>", "Dinner", "Free Friday?", hours_ago=5),
                                 msg(f"Me <{ME}>", "Re: Dinner", "Yes, 7 works.", hours_ago=1)), ME)
        self.assertEqual((row["waiting_on"], row["i_wrote"]), ("them", True))
        self.assertEqual(row["snippet"], "Free Friday?")          # the other person's words, not mine

    def test_a_thank_you_after_my_reply_needs_nothing(self):
        row = p.summarize(thread(msg("Pat Friend <pat@example.com>", "Dinner", "Free Friday?", hours_ago=5),
                                 msg(f"Me <{ME}>", "Re: Dinner", "Yes.", hours_ago=3),
                                 msg("Pat Friend <pat@example.com>", "Re: Dinner", "Thanks so much!", hours_ago=1)), ME)
        self.assertEqual(row["waiting_on"], "nobody")

    def test_newsletters_and_receipts_wait_on_nobody(self):
        marks = {"1": {"inbox": True, "unread": False, "starred": False, "tab": "promotions"}}
        row = p.summarize(thread(msg("Big Store <deals@store.example>", "50% off", "Buy now", bulk=True)), ME, marks)
        self.assertEqual((row["automatic"], row["waiting_on"], row["tab"]), (True, "nobody", "promotions"))
        row = p.summarize(thread(msg("Bank <no-reply@bank.example>", "Your statement", "It is ready")), ME)
        self.assertTrue(row["automatic"])

    def test_only_my_own_emails_is_not_kept(self):
        self.assertIsNone(p.summarize(thread(msg(f"Me <{ME}>", "Note to self", "milk")), ME))

    def test_attachment_names_are_kept(self):
        row = p.summarize(thread(msg("Pat Friend <pat@example.com>", "Form", "Attached", files=["form.pdf"])), ME)
        self.assertEqual(row["files"], "form.pdf")


class FakeBox:
    """Stands in for Gmail: conversation 111 is junk, Sam wrote in 222, 333 is gone."""
    def __init__(self):
        self.stored = []

    def uid(self, cmd, *args):
        if cmd == "SEARCH":
            return "OK", [{"111": b"1 2", "222": b"3 4", "333": b""}[args[-1]]]
        if cmd == "FETCH":
            fr = {"1": b"From: Spammer <x@spam.example>\r\n", "2": b"From: x@spam.example\r\n",
                  "3": b"From: Pat <pat@example.com>\r\n", "4": b"From: Me <ME@home.example>\r\n"}
            return "OK", [(b"%s (UID %s BODY[...])" % (u.encode(), u.encode()), fr[u]) for u in args[0].split(",")]
        if cmd == "STORE":
            self.stored.append(args)
            return "OK", []
        raise AssertionError(cmd)


def run(action, ids, **kw):
    box = FakeBox()
    with mock.patch.object(p.mail, "THREADS_PER_ASK", 1):
        out = p.act(box, action, ids, ME, **kw)
    return box, out


class ActTest(unittest.TestCase):
    def test_trash_refuses_a_conversation_i_wrote_in(self):
        box, (done, refused, missing) = run("trash", ["111", "222", "333"])
        self.assertEqual((done, refused, missing), (["111"], 1, 1))
        self.assertEqual(box.stored, [("1,2", "+X-GM-LABELS", "(\\Trash)")])

    def test_archive_takes_it_out_of_the_inbox_even_when_i_wrote(self):
        box, (done, refused, _) = run("archive", ["111", "222"])
        self.assertEqual((done, refused), (["111", "222"], 0))
        self.assertEqual(box.stored[1], ("3,4", "-X-GM-LABELS", "(\\Inbox)"))

    def test_label_and_unlabel(self):
        box, _ = run("label", ["111"], label="Needs Sam")
        self.assertEqual(box.stored, [("1,2", "+X-GM-LABELS", '("Needs Sam")')])
        box, _ = run("unlabel", ["111"], label="Needs Sam")
        self.assertEqual(box.stored, [("1,2", "-X-GM-LABELS", '("Needs Sam")')])

    def test_a_label_that_could_break_out_of_its_quotes_is_refused(self):
        for bad in ('x") +FLAGS (\\Deleted', "", "\\Trash", "a" * 60):
            with self.assertRaises(ValueError):
                run("label", ["111"], label=bad)

    def test_spam_refuses_a_conversation_i_wrote_in(self):
        box, (done, refused, _) = run("spam", ["111", "222"])
        self.assertEqual((done, refused), (["111"], 1))
        self.assertEqual(box.stored, [("1,2", "+X-GM-LABELS", "(\\Spam)")])

    def test_sweep_archives_what_gmail_files_as_noise_and_nothing_else(self):
        class Box:
            asked, stored = [], []

            def uid(self, cmd, *args):
                if cmd == "SEARCH":
                    self.asked.append(args[-1])
                    return "OK", [b"5 6" if "promotions" in args[-1] else b"9" if "updates" in args[-1] else b""]
                self.stored.append(args)
                return "OK", []
        box = Box()
        self.assertEqual(p.sweep(box), 3)
        self.assertEqual(box.stored, [(b"5,6", "-X-GM-LABELS", "(\\Inbox)"), (b"9", "-X-GM-LABELS", "(\\Inbox)")])
        for words in box.asked:
            self.assertIn("in:inbox", words)                    # never reaches past the inbox
            self.assertIn("-is:starred", words)                 # a starred email stays put
            self.assertNotIn("primary", words)
        self.assertTrue(any("category:updates older_than:14d" in w for w in box.asked))   # fresh receipts stay
        box.stored.clear()
        self.assertEqual(p.sweep(box, dry_run=True), 3)
        self.assertEqual(box.stored, [])
        self.assertEqual(p.sweep(box, limit=1), 1)              # stops at the most for one run

    def test_dry_run_changes_nothing(self):
        box, (done, _, _) = run("trash", ["111"], dry_run=True)
        self.assertEqual((done, box.stored), (["111"], []))


class MarksTest(unittest.TestCase):
    def test_marks_by_conversation(self):
        class Box:
            def uid(self, cmd, *args):
                if cmd == "SEARCH":
                    words = args[-1]
                    return "OK", [{"in:inbox": b"1 2", "is:unread": b"2", "category:promotions": b"2"}
                                  .get(words.strip('"').split(" newer_than")[0], b"")]
                return "OK", [b"1 (X-GM-THRID 900 UID 1)", b"2 (X-GM-THRID 901 UID 2)"]
        marks = p.gmail_marks(Box(), 3)
        self.assertEqual(marks["900"], {"inbox": True, "unread": False, "starred": False, "tab": None})
        self.assertEqual(marks["901"], {"inbox": True, "unread": True, "starred": False, "tab": "promotions"})


class MainTest(unittest.TestCase):
    def test_no_password_yet_stops_quietly(self):
        out = io.StringIO()
        with mock.patch.object(p, "IMAP_PASS", ""), mock.patch.dict("os.environ", {"ACTION": "read"}), redirect_stdout(out):
            self.assertEqual(p.main(), 0)
        self.assertIn("PERSONAL_IMAP_PASS is not set", out.getvalue())

    def test_the_log_never_names_anyone(self):
        out = io.StringIO()
        t = thread(msg("Pat Friend <pat@example.com>", "Secret plans", "Very private words"))
        with mock.patch.object(p.mail, "read_mailbox", return_value=[t]), mock.patch.object(p, "read_marks", return_value={}), \
                mock.patch.object(p, "save") as save, mock.patch.object(p, "IMAP_PASS", "x"), redirect_stdout(out):
            p.do_read(ME)
        save.assert_called_once()
        for private in ("Pat", "pat@example.com", "Secret", "private", ME):
            self.assertNotIn(private, out.getvalue())


if __name__ == "__main__":
    unittest.main()
