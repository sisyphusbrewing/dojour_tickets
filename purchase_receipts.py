"""
Sisyphus - saves store receipts from Sam's personal Gmail, so a card charge
in the books can be matched to what was bought.

Sam puts both club and personal Amazon orders on the same cards. When Claude
sorts his transactions in Wave it has to know which is which (Sam, Dec 9
2026: "amazon sometimes is personal and some are business - you can reference
my e-mail for receipts to see which is which"). The bank line only says
"AMAZON MKTPL" and an amount; the order email says what it was.

Once a day the "Purchase receipts" action runs this:

  1. Opens Sam's personal Gmail the way personal_inbox.py does (same app
     password, same address kept in the database), read-only. Nothing is
     marked read, moved or labeled.
  2. Finds the order emails from each store in STORES for the last few days.
  3. Saves one row per email in purchase_receipts: the day, the order number,
     the total and the words of the receipt, with the links taken out.

This is Sam's own shopping. The table answers to the service key only, and
this repo's logs are public, so the script prints counts only: never a
subject, an item or an amount.

    python purchase_receipts.py            the last 7 days
    DAYS=200 python purchase_receipts.py   further back (the first catch-up)
    DRY_RUN=1 ...                          count, save nothing
"""
import imaplib
import json
import os
import re
import sys

import requests

import booking_inbox as mail            # the read-only mailbox reader and its small helpers
import personal_inbox as personal       # where Sam's address and app password come from

DAYS = int(os.environ.get("DAYS") or 7)
DRY_RUN = os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes")
BODY_MAX = 6000

# store -> how to find its order emails, in Gmail's own search words. A new
# store is one new line here.
STORES = {
    "amazon": "from:amazon.com {subject:Ordered subject:order subject:refund}",
}

ORDER_ID = re.compile(r"\b\d{3}-\d{7}-\d{7}\b")
# Amazon writes "Grand Total:" and then "27.66 USD" on the next line; older
# emails and other stores write "$27.66".
TOTAL = re.compile(r"(?i)\b(?:grand total|order total)\b[^$\d]{0,40}\$?\s*([\d,]+\.\d{2})")


def tidy(text):
    """The receipt's words: links and the long runs of blank space taken out."""
    text = re.sub(r"https?://\S+", " ", text or "")
    text = re.sub(r"[ \t\xa0‌​]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()[:BODY_MAX]


def receipt_row(store, msg_id, message):
    """One order email as a row for purchase_receipts."""
    body = tidy(message.get("text"))
    both = (message.get("subject") or "") + "\n" + body
    ids = sorted(set(ORDER_ID.findall(both)))
    totals = [float(t.replace(",", "")) for t in TOTAL.findall(body)]
    return {
        "key": f"{store}:{msg_id}",
        "store": store,
        "sent_at": message["date"].isoformat() if message.get("date") else None,
        "subject": (message.get("subject") or "")[:300],
        "order_ids": ",".join(ids) or None,
        # An email that lists a subtotal and a total ends on the real total.
        "total": totals[-1] if totals else None,
        "body": body,
    }


def read_store(box, store, words, days):
    """Every order email from one store in the last `days` days, as rows."""
    try:
        status, data = box.uid("SEARCH", None, "X-GM-RAW", f'"{words} newer_than:{days}d"')
    except imaplib.IMAP4.error:
        return []
    uids = [int(u) for u in data[0].split()] if status == "OK" and data and data[0] else []
    rows = []
    for i in range(0, len(uids), 25):
        group = uids[i:i + 25]
        for uid, raw in mail._download(box, group).items():
            rows.append(receipt_row(store, uid, mail.parse_message(raw)))
    return rows


def save(rows):
    for i in range(0, len(rows), 50):
        r = requests.post(f"{mail.SUPABASE_URL}/rest/v1/purchase_receipts", params={"on_conflict": "key"},
                          headers={**mail.auth(), "Content-Type": "application/json",
                                   "Prefer": "resolution=merge-duplicates,return=minimal"},
                          data=json.dumps(rows[i:i + 50]), timeout=60)
        if r.status_code >= 300:
            sys.exit(f"Could not save the receipts (HTTP {r.status_code}).")


def main():
    if not personal.IMAP_PASS:
        print("No PERSONAL_IMAP_PASS secret. Nothing read.")
        return 0
    address = personal.my_address()
    if not address:
        print("No address in personal_inbox_settings. Nothing read.")
        return 0
    box = imaplib.IMAP4_SSL(mail.IMAP_HOST)
    box.login(address, personal.IMAP_PASS)
    try:
        status, _ = box.select('"[Gmail]/All Mail"', readonly=True)
        if status != "OK":
            print("Couldn't open All Mail. Nothing read.")
            return 1
        rows = []
        for store, words in STORES.items():
            found = read_store(box, store, words, DAYS)
            print(f"{store}: {len(found)} order emails in the last {DAYS} days, "
                  f"{sum(1 for r in found if r['total'] is not None)} with a total.")
            rows += found
    finally:
        try:
            box.logout()
        except Exception:
            pass
    if DRY_RUN:
        print("Dry run: nothing saved.")
        return 0
    save(rows)
    print("Saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
