"""
Sisyphus - reads the ticketing@ box office inbox for what customers wrote.

ticketing@sisyphusbrewing.com is the address every ticket email goes out from,
so it is where customers answer: "can I get a refund", "I bought the wrong
night", "I never got my tickets". Nobody could read it but Sam on his own
phone. On Dec 23 2026, a snowstorm night, 45 ticket holders were told "reply
to this email and we'll refund your tickets" and the replies sat unseen all
evening (Sam, Dec 23 2026: "Can you help handle the refund process
automatically when the replies are coming back", and the next morning "Why
can't you read that?").

Every hour the "Ticketing inbox" action runs this and, for each conversation
from the last few days in which a customer wrote:

  1. Throws out the noise: receipts, newsletters, our own automatic emails
     and the copies of what we sent.
  2. Notes whether they are asking for their money back (wants_refund) and
     whose turn it is to write back.
  3. Saves one row per conversation in Supabase (ticketing_threads).

It only ever READS the mailbox: nothing is marked read, moved, labeled or
answered, no email is sent, and no refund is made. A refund stays Sam's own
click in Shopify. What is saved is the subject, who wrote and the first
couple of lines; never whole emails or attachments. Only the service key can
read the table.

Signs in with TICKETING_IMAP_PASS if that secret exists; otherwise with the
box office mailer's own SMTP_USER and SMTP_PASS, which are already an app
password for ticketing@ (the same password opens the mailbox for reading).

    python ticketing_inbox.py             the last 3 days
    DAYS=14 python ticketing_inbox.py     look further back
    DRY_RUN=1 python ticketing_inbox.py   count what it would save, save nothing

This repo and its Actions logs are public, so it prints counts only: never
names, addresses or subject lines.
"""
import imaplib
import json
import os
import re
import sys

import requests

import booking_inbox as mail   # the read-only mailbox reader and its small helpers

SUPABASE_URL = mail.SUPABASE_URL
SERVICE_KEY = mail.SERVICE_KEY
BOX = "ticketing@sisyphusbrewing.com"
IMAP_USER = (os.environ.get("TICKETING_IMAP_USER") or os.environ.get("SMTP_USER") or BOX).strip()
IMAP_PASS = (os.environ.get("TICKETING_IMAP_PASS") or os.environ.get("SMTP_PASS") or "").replace(" ", "").strip()
DAYS = int(os.environ.get("DAYS") or 3)
DRY_RUN = os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes")

# Asking for money back, or saying they won't be there after we offered it.
REFUND_WORDS = re.compile(
    r"refund|money back|reimburs|credit (my|the|our) card|cancel (my|our|the|these|those) (tickets?|order|seats?)|"
    r"(can'?t|cannot|won'?t|will not|not going to|unable to|not able to) (make it|make the show|come|attend|be there|be able)|"
    r"(rather|going to|gonna|have to|need to|will) (stay|staying) (home|in)\b|stay(ing)? home|not (risk|driv)", re.I)
# "No refund needed, see you tonight!" is not an ask.
NO_REFUND = re.compile(r"no (refund|need)|don'?t (need|want) a refund|not (asking for|requesting) a refund|we'?ll be there|see you (tonight|there)", re.I)


def wants_refund(text):
    text = text or ""
    return bool(REFUND_WORDS.search(text)) and not (NO_REFUND.search(text) and not re.search(r"\brefund (me|us|my|our|please)", text, re.I))


def classify(thread):
    """thread = {"key", "link", "messages": [...]} as read by the mailbox
    reader. Returns the ticketing_threads row, or None when no customer wrote
    in it (our own copies, receipts, newsletters)."""
    messages = [m for m in thread.get("messages") or [] if m.get("date")]
    if not messages:
        return None
    messages.sort(key=lambda m: m["date"])
    subject = mail.clean_subject(messages[0].get("subject") or messages[-1].get("subject"))

    people = []
    for m in messages:
        addr = (m.get("from_email") or "").lower()
        if mail.is_ours(addr) or mail.NOISE.search(addr) or mail.SIGNERS.search(addr) or m.get("bulk"):
            continue
        people.append({"name": m.get("from_name") or addr, "email": addr,
                       "text": mail.new_text(m.get("text")), "date": m["date"]})
    if not people:
        return None

    latest = max(people, key=lambda p: p["date"])
    last = messages[-1]
    wrote_out = any(not mail.is_ours(a) for a in last.get("to") or [])
    waiting = "them" if (mail.is_ours(last.get("from_email")) and wrote_out) else "us"
    # Did we write back after their latest message?
    answered = any(mail.is_ours(m.get("from_email")) and m["date"] > latest["date"] for m in messages)
    if answered and waiting == "us":
        waiting = "them"
    # Only what the customer wrote counts, never the email of ours they quoted
    # ("reply to this email and we'll refund your tickets" is in every reply).
    theirs = " . ".join(p["text"] for p in people)[:3000]
    return {
        "key": thread["key"],
        "subject": subject[:200],
        "from_name": (latest["name"] or "")[:120],
        "from_email": latest["email"][:200],
        "wants_refund": wants_refund(theirs),
        "snippet": latest["text"][:260] or None,
        "link": thread.get("link"),
        "first_at": messages[0]["date"].isoformat(),
        "last_at": last["date"].isoformat(),
        "msg_count": len(messages),
        "waiting_on": waiting,
    }


def save(rows):
    """Add or refresh the rows. Only the columns we send are touched, so a
    note or a call made on a conversation (refunded, answered) is kept."""
    headers = {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}", "Content-Type": "application/json",
               "Prefer": "resolution=merge-duplicates,return=minimal"}
    for i in range(0, len(rows), 100):
        r = requests.post(f"{SUPABASE_URL}/rest/v1/ticketing_threads", params={"on_conflict": "key"},
                          headers=headers, data=json.dumps(rows[i:i + 100]), timeout=60)
        r.raise_for_status()


def main():
    if not IMAP_PASS:
        print("No app password for ticketing@ (TICKETING_IMAP_PASS or SMTP_PASS), so there is no way into the inbox. Nothing to do.")
        return
    if IMAP_USER.lower() != BOX:
        # The mailer's login is some other mailbox: reading it would file the wrong mail.
        sys.exit("The login is not the ticketing@ mailbox; not reading. Add the secret TICKETING_IMAP_PASS.")
    if not SERVICE_KEY and not DRY_RUN:
        sys.exit("SUPABASE_SERVICE_ROLE_KEY is required")
    try:
        threads = mail.read_mailbox(DAYS, IMAP_USER, IMAP_PASS)
    except imaplib.IMAP4.error:
        sys.exit("Google refused the sign-in to ticketing@ for reading. Add the secret TICKETING_IMAP_PASS "
                 "(an app password for ticketing@, myaccount.google.com/apppasswords).")
    rows, unreadable = [], 0
    for t in threads:
        try:
            row = classify(t)
        except Exception:
            unreadable += 1                              # counted, not shown: the log is public
            continue
        if row:
            rows.append(row)
    refunds = sum(1 for r in rows if r["wants_refund"])
    ours = sum(1 for r in rows if r["waiting_on"] == "us")
    print(f"Read {len(threads)} conversations from the last {DAYS} days; a customer wrote in {len(rows)}: "
          f"{refunds} asking for a refund, {ours} waiting on us"
          + (f". {unreadable} could not be read." if unreadable else "."))
    if DRY_RUN:
        return
    if rows:
        save(rows)
    print("Saved.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if not os.environ.get("GITHUB_ACTIONS"):
            raise
        # Public log: say where it broke, never the error text (it can quote an email).
        import traceback
        print("Stopped on an error:", type(exc).__name__,
              getattr(getattr(exc, "response", None), "status_code", ""))
        print("".join(traceback.format_tb(exc.__traceback__)))
        sys.exit(1)
