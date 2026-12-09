"""
Sisyphus - reads the books from Wave, once a day, and never changes them.

Sam keeps the club's accounting in Wave (Sam, Dec 9 2026: "I'm in Wave and I
can make an app with an api"). Until now Claude worked from old exports when
it built a settlement, did the math on a new building or wrote an update for
Lindsey. This gives it today's numbers.

What Wave's API hands over is the list of accounts (Sales, Rent, Checking,
...) with each one's balance today. It does not hand over transactions or
reports. So every day the "Wave books" action runs this:

  1. Asks Wave for Sam's businesses and every account in each.
  2. Saves one row per account for today in wave_accounts (running it twice
     in a day just refreshes today's rows). What happened in a month is the
     difference between two days' rows.
  3. Notes in wave_runs what Wave's API offers that day, so we notice if Wave
     ever starts handing over transactions.

READ ONLY. Wave only makes keys that could also write, so the promise is kept
here: ask() refuses to send anything but a plain question (a GraphQL "query"),
and test_wave_books.py fails if that guard is ever taken out.

This repo's logs are public, so the script prints counts only: never an
account name, a business name or an amount. The tables answer to the service
key only (no staff or manager login).

The key is the GitHub secret WAVE_API_TOKEN (made by Sam at
developer.waveapps.com > Manage Applications > Create token).

Run with DRY_RUN=1 to count what it would save without saving anything.
"""

import datetime as dt
import os
import re
import sys
from zoneinfo import ZoneInfo

import requests

CENTRAL = ZoneInfo("America/Chicago")
WAVE_URL = "https://gql.waveapps.com/graphql/public"
WAVE_TOKEN = os.environ.get("WAVE_API_TOKEN", "")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
PAGE = 100

BUSINESSES = """
query ($page: Int!, $size: Int!) {
  businesses(page: $page, pageSize: $size) {
    pageInfo { currentPage totalPages }
    edges { node { id name isPersonal isArchived } }
  }
}"""

ACCOUNTS = """
query ($id: ID!, $page: Int!, $size: Int!) {
  business(id: $id) {
    accounts(page: $page, pageSize: $size) {
      pageInfo { currentPage totalPages }
      edges { node {
        id name displayId isArchived normalBalanceType balanceInBusinessCurrency
        currency { code } type { value } subtype { value }
      } }
    }
  }
}"""

OFFERS = """
query {
  q: __type(name: "Query") { fields { name } }
  b: __type(name: "Business") { fields { name } }
}"""


def read_only(question):
    """Whether this is a plain question. Anything that could change the books
    (a GraphQL mutation or subscription) is not."""
    text = re.sub(r"#[^\n]*", "", question).strip()
    return text.startswith("query") and not re.search(r"\b(mutation|subscription)\b", text)


def ask(question, variables=None, post=requests.post):
    """Ask Wave one question. Refuses anything that isn't read-only."""
    if not read_only(question):
        raise ValueError("wave_books.py only reads. It will not send a change to Wave.")
    r = post(WAVE_URL, json={"query": question, "variables": variables or {}},
             headers={"Authorization": f"Bearer {WAVE_TOKEN}", "Content-Type": "application/json"}, timeout=60)
    if r.status_code == 401:
        sys.exit("Wave said no to the key (WAVE_API_TOKEN). Make a new token in Wave and save it as the secret.")
    r.raise_for_status()
    body = r.json()
    if body.get("errors"):
        # Wave's error text can quote what was asked, never the books, but
        # keep to the short codes anyway: this log is public.
        codes = sorted({(e.get("extensions") or {}).get("code", "error") for e in body["errors"]})
        sys.exit(f"Wave answered with an error ({', '.join(codes)}).")
    return body["data"]


def pages(question, variables, pick, ask=ask):
    """Every row of a list Wave hands over a page at a time."""
    page = 1
    while True:
        part = pick(ask(question, {**variables, "page": page, "size": PAGE}))
        for edge in part["edges"]:
            yield edge["node"]
        if page >= (part["pageInfo"].get("totalPages") or 1):
            return
        page += 1


def account_row(business, node, day):
    """One account as a row for wave_accounts."""
    amount = node.get("balanceInBusinessCurrency")
    return {
        "taken_on": day.isoformat(),
        "account_id": node["id"],
        "business_id": business["id"],
        "business_name": business.get("name"),
        "name": node.get("name"),
        "display_id": node.get("displayId") or None,
        "type": (node.get("type") or {}).get("value"),
        "subtype": (node.get("subtype") or {}).get("value"),
        "normal_balance": node.get("normalBalanceType"),
        "currency": (node.get("currency") or {}).get("code"),
        "balance": None if amount in (None, "") else str(amount).replace(",", ""),
        "archived": bool(node.get("isArchived")),
    }


def read_books(day, ask=ask):
    """(businesses, rows): every account of every business that isn't archived."""
    businesses = [b for b in pages(BUSINESSES, {}, lambda d: d["businesses"], ask) if not b.get("isArchived")]
    rows = []
    for b in businesses:
        for node in pages(ACCOUNTS, {"id": b["id"]}, lambda d: d["business"]["accounts"], ask):
            rows.append(account_row(b, node, day))
    return businesses, rows


def what_wave_offers(ask=None):
    """The names of what Wave's API lets a key read, or None when Wave won't
    say (on Dec 9 2026 it answered this question with a 400). A nice-to-know:
    it must never stop the day's balances from being saved."""
    try:
        got = (ask or globals()["ask"])(OFFERS)
        return {"query": sorted(f["name"] for f in got["q"]["fields"]),
                "business": sorted(f["name"] for f in got["b"]["fields"])}
    except (Exception, SystemExit):
        return None


def auth():
    return {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}"}


def save(table, rows, conflict=None):
    for i in range(0, len(rows), 500):
        r = requests.post(f"{SUPABASE_URL}/rest/v1/{table}", params={"on_conflict": conflict} if conflict else None,
                          headers={**auth(), "Content-Type": "application/json",
                                   "Prefer": "resolution=merge-duplicates,return=minimal"},
                          json=rows[i:i + 500], timeout=60)
        if r.status_code >= 300:
            sys.exit(f"Could not save to {table} (HTTP {r.status_code}).")


def main():
    dry = os.environ.get("DRY_RUN", "").lower() in ("1", "true", "yes")
    if not WAVE_TOKEN:
        sys.exit("No WAVE_API_TOKEN secret yet. Sam makes it in Wave (developer.waveapps.com > Manage Applications).")
    day = dt.datetime.now(CENTRAL).date()
    businesses, rows = read_books(day, ask)
    offers = what_wave_offers()
    with_balance = sum(1 for r in rows if r["balance"] is not None)
    print(f"Wave: {len(businesses)} business(es), {len(rows)} accounts, {with_balance} with a balance.")
    if offers and "transactions" in offers["business"]:
        print("Wave's API now offers transactions. Worth teaching this script to read them.")
    if dry:
        print("Dry run: nothing saved.")
        return
    if not (SUPABASE_URL and SERVICE_KEY):
        sys.exit("No database address or key to save with.")
    save("wave_accounts", rows, "taken_on,account_id")
    save("wave_runs", [{"businesses": len(businesses), "accounts": len(rows), "api_offers": offers}])
    print("Saved.")


if __name__ == "__main__":
    main()
