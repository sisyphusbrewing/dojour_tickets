"""
Sisyphus - reads Sam's personal Gmail so Claude can help him keep up with it.

Sam, Dec 8 2026: "Can we link [my personal Gmail] to this as well? I need help
with that inbox as well". Claude's Gmail connection is on sam@, and it only
holds one mailbox, so the personal one is reached the way booking@ and
events@ are: with an "app password" kept as a GitHub secret.

It does two jobs.

READ (every hour, and by hand). For each conversation with an email in the
last few days it saves one row in Supabase (personal_threads): who wrote, the
subject, the first lines of the latest email, whether it is still in the
inbox and unread, which Gmail tab it sits under (promotions, social, ...),
and whose turn it is. Reading changes nothing in the mailbox: nothing is
marked read, moved or labeled.

DO (by hand only). Claude names conversations and one thing to do to them:

    archive   take them out of the inbox (they stay in All Mail)
    trash     move them to Trash. Never a permanent delete: Gmail keeps Trash
              for 30 days. Refused for any conversation Sam wrote in.
    spam      move them to Spam, which also teaches Gmail what junk looks
              like (Sam, Dec 8 2026: "I get a lot of spam messages in this
              inbox too"). Gmail keeps Spam for 30 days. Refused for any
              conversation Sam wrote in.
    label     put a Gmail label on them
    unlabel   take a Gmail label off them
    sweep     needs no list: takes out of the inbox everything Gmail itself
              files under Promotions, Social or Forums, and everything under
              Updates (receipts, notices, statements) older than two weeks.
              Archive only: every email stays in All Mail. (Sam, Dec 8 2026,
              picked "Same routine, plus clear old mail".)

It never sends an email and never writes one. Anything that goes out as Sam
needs his OK on the exact words first, and that is not this script's job.

This is Sam's own mail, not the club's, so:
  - personal_threads can only be read with the service key. No staff login,
    not even a manager's, can see it.
  - His address is not written in this repo (the repo is public). It is kept
    in the database, in personal_inbox_settings.
  - As an action it prints counts only: never names, addresses or subjects.

Needs the secret PERSONAL_IMAP_PASS: an app password for that Google account
(myaccount.google.com/apppasswords). Until it exists the script says so and
stops without an error.

    python personal_inbox.py                                  read the last 3 days
    DAYS=14 python personal_inbox.py                          read further back
    ACTION=archive KEYS=gm:123,gm:456 python personal_inbox.py
    ACTION=label LABEL="Needs Sam" KEYS=gm:123 python personal_inbox.py
    ACTION=sweep python personal_inbox.py
    DRY_RUN=1 ...                                             change nothing, save nothing
"""
import imaplib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

import booking_inbox as mail            # the read-only mailbox reader and its small helpers
from inbox_trash import parse_keys

SUPABASE_URL = mail.SUPABASE_URL
SERVICE_KEY = mail.SERVICE_KEY
IMAP_PASS = (os.environ.get("PERSONAL_IMAP_PASS") or "").replace(" ", "").strip()
DAYS = int(os.environ.get("DAYS") or 3)
DRY_RUN = os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes")

ACTIONS = ("read", "archive", "trash", "spam", "label", "unlabel", "sweep")
MAX_PER_RUN = 200                       # conversations changed in one go, at most
TABS = ("promotions", "social", "updates", "forums")
# What the sweep takes out of the inbox, in Gmail's own search words.
SWEEP = ("in:inbox category:promotions", "in:inbox category:social", "in:inbox category:forums",
         "in:inbox category:updates older_than:14d")
SWEEP_MAX = 30000                       # emails archived by one sweep, at most (the next run carries on)
# A label name is plain words. Nothing that could end the quotes around it.
LABEL_OK = re.compile(r"^[\w][\w &./'-]{0,48}$")


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

def gmail_marks(box, days):
    """{conversation id: {"inbox", "unread", "starred", "tab"}} for the last
    `days` days, asked in Gmail's own search words. `box` is already open on
    All Mail, read-only."""
    asks = [("inbox", "in:inbox"), ("unread", "is:unread"), ("starred", "is:starred")]
    asks += [(tab, "category:" + tab) for tab in TABS]
    by_mark, every = {}, set()
    for mark, words in asks:
        try:
            status, data = box.uid("SEARCH", None, "X-GM-RAW", f'"{words} newer_than:{days}d"')
            uids = data[0].split() if status == "OK" and data and data[0] else []
        except imaplib.IMAP4.error:
            uids = []
        by_mark[mark] = set(uids)
        every |= set(uids)
    # Which conversation is each of those emails in?
    thread_of, every = {}, sorted(every, key=int)
    for i in range(0, len(every), 200):
        _, rows = box.uid("FETCH", b",".join(every[i:i + 200]), "(X-GM-THRID)")
        for row in rows:
            t = re.search(rb"X-GM-THRID (\d+)", mail._line(row))
            u = re.search(rb"UID (\d+)", mail._line(row))
            if t and u:
                thread_of[u.group(1)] = t.group(1).decode()
    marks = {}
    for mark, uids in by_mark.items():
        for u in uids:
            t = thread_of.get(u)
            if not t:
                continue
            m = marks.setdefault(t, {"inbox": False, "unread": False, "starred": False, "tab": None})
            if mark in TABS:
                m["tab"] = m["tab"] or mark
            else:
                m[mark] = True
    return marks


def read_marks(address, password, days):
    box = imaplib.IMAP4_SSL(mail.IMAP_HOST)
    box.login(address, password)
    try:
        status, _ = box.select('"[Gmail]/All Mail"', readonly=True)
        return gmail_marks(box, days) if status == "OK" else {}
    finally:
        try:
            box.logout()
        except Exception:
            pass


def summarize(thread, me, marks=None):
    """thread = {"key", "link", "messages"} as read by the mailbox reader.
    Returns the personal_threads row, or None when nobody but Sam wrote."""
    me = (me or "").lower()
    messages = [m for m in thread.get("messages") or [] if m.get("date")]
    if not messages:
        return None
    messages.sort(key=lambda m: m["date"])
    others = [m for m in messages if (m.get("from_email") or "").lower() != me]
    if not others:
        return None                       # only Sam's own emails: nothing to keep up with
    who, last = others[-1], messages[-1]
    # A person, or a machine? A newsletter says so in its headers, and
    # no-reply style addresses give themselves away.
    automatic = all(m.get("bulk") or mail.NOISE.search(m.get("from_email") or "") for m in others)
    i_wrote = len(others) < len(messages)
    if automatic:
        waiting = "nobody"
    elif (last.get("from_email") or "").lower() == me:
        waiting = "them"
    elif i_wrote and mail.just_thanks(mail.new_text(last.get("text"))):
        waiting = "nobody"                # "Thanks so much!" needs no answer
    else:
        waiting = "me"
    mark = (marks or {}).get(thread["key"].split(":", 1)[-1]) or {}
    return {
        "key": thread["key"],
        "subject": mail.clean_subject(messages[0].get("subject") or last.get("subject"))[:200],
        "from_name": (who.get("from_name") or who.get("from_email") or "")[:120],
        "from_email": (who.get("from_email") or "")[:200],
        "snippet": mail.new_text(who.get("text"))[:500] or None,
        "files": ", ".join(f for m in others for f in m.get("files") or [])[:300] or None,
        "link": thread.get("link"),
        "first_at": messages[0]["date"].isoformat(),
        "last_at": last["date"].isoformat(),
        "msg_count": len(messages),
        "i_wrote": i_wrote,
        "automatic": automatic,
        "waiting_on": waiting,
        "in_inbox": bool(mark.get("inbox")),
        "unread": bool(mark.get("unread")),
        "starred": bool(mark.get("starred")),
        "tab": mark.get("tab") or "primary",
    }


# ---------------------------------------------------------------------------
# Doing
# ---------------------------------------------------------------------------

def from_me(raw_headers, me):
    """True when an email's From is Sam's own address."""
    m = re.search(rb"^From:(.*(?:\r?\n[ \t].*)*)", raw_headers, re.I | re.M)
    if not m:
        return False
    found = re.findall(r"[\w.+-]+@[\w.-]+", m.group(1).decode("utf-8", "replace"))
    return any(a.lower() == me.lower() for a in found)


def act(box, action, thread_ids, me, label="", dry_run=False):
    """Does one thing to each named conversation. `box` is open on All Mail.
    Returns (done ids, refused count, missing count)."""
    if action in ("label", "unlabel") and not LABEL_OK.match(label or ""):
        raise ValueError("not a label name")
    change = {"archive": ("-X-GM-LABELS", "(\\Inbox)"),
              "trash": ("+X-GM-LABELS", "(\\Trash)"),
              "spam": ("+X-GM-LABELS", "(\\Spam)"),
              "label": ("+X-GM-LABELS", f'("{label}")'),
              "unlabel": ("-X-GM-LABELS", f'("{label}")')}[action]
    done, refused, missing = [], 0, 0
    found = mail._thread_uids(box, thread_ids)
    for t in thread_ids:
        uids = found.get(t) or []
        if not uids:
            missing += 1
            continue
        ask = ",".join(str(u) for u in uids)
        if action in ("trash", "spam"):
            # A conversation Sam wrote in is a real one, never junk.
            _, parts = box.uid("FETCH", ask, "(BODY.PEEK[HEADER.FIELDS (FROM)])")
            if any(from_me(p[1], me) for p in parts if isinstance(p, tuple)):
                refused += 1
                continue
        if not dry_run:
            status, _ = box.uid("STORE", ask, *change)
            if status != "OK":
                refused += 1
                continue
        done.append(t)
    return done, refused, missing


def sweep(box, dry_run=False, limit=SWEEP_MAX):
    """Archives what the SWEEP searches find. `box` is open on All Mail.
    Starred emails are left where they are. Returns how many emails it took
    out of the inbox (or would have)."""
    taken = 0
    for words in SWEEP:
        status, data = box.uid("SEARCH", None, "X-GM-RAW", f'"{words} -is:starred"')
        uids = data[0].split() if status == "OK" and data and data[0] else []
        uids = uids[:max(0, limit - taken)]
        for i in range(0, len(uids), 500):
            group = uids[i:i + 500]
            if not dry_run:
                status, _ = box.uid("STORE", b",".join(group), "-X-GM-LABELS", "(\\Inbox)")
                if status != "OK":
                    return taken
            taken += len(group)
    return taken


# ---------------------------------------------------------------------------
# Supabase
# ---------------------------------------------------------------------------

def my_address():
    """Sam's personal address, kept in the database and not in this repo."""
    r = requests.get(f"{SUPABASE_URL}/rest/v1/personal_inbox_settings", params={"select": "address", "id": "eq.1"},
                     headers=mail.auth(), timeout=30)
    r.raise_for_status()
    rows = r.json()
    return (rows[0].get("address") or "").strip().lower() if rows else ""


def save(rows):
    """Add or refresh the rows. Only the columns we send are touched, so a
    note Claude left on a conversation (status, note) is never overwritten."""
    for i in range(0, len(rows), 100):
        r = requests.post(f"{SUPABASE_URL}/rest/v1/personal_threads", params={"on_conflict": "key"},
                          headers={**mail.auth(), "Content-Type": "application/json",
                                   "Prefer": "resolution=merge-duplicates,return=minimal"},
                          data=json.dumps(rows[i:i + 100]), timeout=60)
        r.raise_for_status()


def mark_rows(action, thread_ids):
    """After a change in Gmail, make the saved rows say the same."""
    if not thread_ids or action not in ("archive", "trash", "spam"):
        return
    body = {"in_inbox": False}
    if action in ("trash", "spam"):
        body.update({"status": "trashed" if action == "trash" else "spam", "status_at": "now()"})
    for i in range(0, len(thread_ids), 100):
        keys = ",".join(f'"gm:{t}"' for t in thread_ids[i:i + 100])
        requests.patch(f"{SUPABASE_URL}/rest/v1/personal_threads?key=in.({keys})",
                       headers={**mail.auth(), "Content-Type": "application/json", "Prefer": "return=minimal"},
                       json=body, timeout=30).raise_for_status()


# ---------------------------------------------------------------------------

def do_read(address):
    threads = mail.read_mailbox(DAYS, address, IMAP_PASS)
    marks = read_marks(address, IMAP_PASS, DAYS)
    rows, unreadable = [], 0
    for t in threads:
        try:
            row = summarize(t, address, marks)
        except Exception:
            unreadable += 1                              # counted, not shown: the log is public
            continue
        if row:
            rows.append(row)
    people = sum(1 for r in rows if not r["automatic"])
    print(f"Read {len(threads)} conversations from the last {DAYS} days; kept {len(rows)}: "
          f"{people} from people, {len(rows) - people} automatic, "
          f"{sum(1 for r in rows if r['in_inbox'])} still in the inbox"
          + (f". {unreadable} could not be read." if unreadable else "."))
    if DRY_RUN:
        return 0
    if rows:
        save(rows)
    print("Saved.")
    return 0


def do_change(action, address):
    try:
        thread_ids = parse_keys(os.environ.get("KEYS"))
    except ValueError:
        print("A key wasn't a conversation key (gm:<number>). Nothing done.")
        return 1
    if not thread_ids:
        print("No conversations given. Nothing to do.")
        return 0
    if len(thread_ids) > MAX_PER_RUN:
        print(f"{len(thread_ids)} conversations is more than {MAX_PER_RUN} at once. Nothing done.")
        return 1
    label = (os.environ.get("LABEL") or "").strip()
    if action in ("label", "unlabel") and not LABEL_OK.match(label):
        print("That isn't a label name. Nothing done.")
        return 1
    box = imaplib.IMAP4_SSL(mail.IMAP_HOST)
    box.login(address, IMAP_PASS)
    try:
        status, _ = box.select('"[Gmail]/All Mail"')
        if status != "OK":
            print("Couldn't open All Mail. Nothing done.")
            return 1
        done, refused, missing = act(box, action, thread_ids, address, label, DRY_RUN)
    finally:
        try:
            box.logout()
        except Exception:
            pass
    if not DRY_RUN:
        mark_rows(action, done)
    print(f"{action}: {'would change' if DRY_RUN else 'changed'} {len(done)} conversation(s); "
          f"{refused} left alone; {missing} not found.")
    return 0


def do_sweep(address):
    box = imaplib.IMAP4_SSL(mail.IMAP_HOST)
    box.login(address, IMAP_PASS)
    try:
        status, _ = box.select('"[Gmail]/All Mail"')
        if status != "OK":
            print("Couldn't open All Mail. Nothing done.")
            return 1
        taken = sweep(box, DRY_RUN)
    finally:
        try:
            box.logout()
        except Exception:
            pass
    if not DRY_RUN and taken:
        # The saved rows for those tabs are out of the inbox now too.
        cutoff = (datetime.now(timezone.utc) - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
        requests.patch(f"{SUPABASE_URL}/rest/v1/personal_threads",
                       params={"in_inbox": "is.true", "starred": "is.false",
                               "or": f"(tab.in.(promotions,social,forums),and(tab.eq.updates,last_at.lt.{cutoff}))"},
                       headers={**mail.auth(), "Content-Type": "application/json", "Prefer": "return=minimal"},
                       json={"in_inbox": False}, timeout=30).raise_for_status()
    print(f"sweep: {'would take' if DRY_RUN else 'took'} {taken} email(s) out of the inbox"
          + (" (that is the most for one run; run it again)." if taken >= SWEEP_MAX else "."))
    return 0


def main():
    action = (os.environ.get("ACTION") or "read").strip().lower()
    if action not in ACTIONS:
        print("ACTION must be one of: " + ", ".join(ACTIONS) + ".")
        return 1
    if not IMAP_PASS:
        print("PERSONAL_IMAP_PASS is not set yet, so there is no way into that inbox. Nothing to do.")
        return 0
    if not SERVICE_KEY:
        sys.exit("SUPABASE_SERVICE_ROLE_KEY is required")
    address = my_address()
    if not address:
        print("No address is saved in personal_inbox_settings. Nothing to do.")
        return 1
    if action == "read":
        return do_read(address)
    return do_sweep(address) if action == "sweep" else do_change(action, address)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        if not os.environ.get("GITHUB_ACTIONS"):
            raise
        # Public log: say where it broke, never the error text (it can quote an email).
        import traceback
        print("Stopped on an error:", type(exc).__name__,
              getattr(getattr(exc, "response", None), "status_code", ""))
        print("".join(traceback.format_tb(exc.__traceback__)))
        sys.exit(1)
