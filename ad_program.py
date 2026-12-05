"""
Sisyphus - one ad plan for every show, so nothing goes unpromoted.

Sam, Dec 4 2026: "let's just standardize an ad program for all of our events
so we don't miss something being promoted". He approved the plan the same
night and picked "a card for every show": nothing is ever spent before he
OKs the budget and the words.

Every morning the "Ad program" action runs this. It buys nothing and talks to
no ad platform. It reads the website's showtimes and ticket counts and keeps
one row per show in the ad_plans table saying what that show should get and
what is due today:

  Headliner run (tickets $20 and up)
      Built switched off 21 days before the first night, Sam gets one card,
      ads run from 14 days out and end 30 minutes before the last showtime.
      The budget is set by how the run is selling:
        over 85% sold                          no ads
        half to 85% sold                       Light, $60
        under half sold                        Standard, $120
        under half sold, 4 or more showtimes   Heavy, $200
      7 days out, a run still under half sold gets one "add $50?" card.
  House ticketed show (under $20: Magicians' Open Mic, Advice Column)
      $20 awareness push, the 7 days before each edition.
  Free show that isn't weekly (Blingo)
      $20 awareness push, the 10 days before. It needs notice.
  Weekly free nights (Tuesday mic, Thursday showcase)
      Already covered by the always-on Weekly Mics campaign.
  Sold out
      "No ads", written down, so it is a decision and not a miss.

The row's `todo` says what the daily Claude task (which holds the Meta
connection) should do next: build, top_up or close. That task writes back
where things stand (waiting on Sam, running, done). The Booking board shows
each show's row as its "Ads" line.

    python ad_program.py
    DRY_RUN=1 python ad_program.py   prints the plan, saves nothing

This repo's logs are public: it prints show names, dates and counts of
tickets only, never a buyer.
"""
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

SUPABASE_URL = (os.environ.get("SUPABASE_URL") or "https://idsdwkubqnavkazlteis.supabase.co").rstrip("/")
SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""
DRY_RUN = os.environ.get("DRY_RUN", "").strip().lower() in ("1", "true", "yes")
CENTRAL = ZoneInfo("America/Chicago")

# The clock for a headliner run, in days before its first night (Sam, Dec 4 2026).
BUILD_DAYS = 21      # build it switched off and send Sam the card
START_DAYS = 14      # ads start
CHECK_DAYS = 7       # still under half sold? offer $50 more, once
TOP_UP = 50
END_MINUTES = 30     # ads end this long before the last showtime starts

# Budgets for a whole run, in dollars (Sam, Dec 4 2026).
LIGHT, STANDARD, HEAVY = 60, 120, 200
PUSH = 20            # the small awareness push for house and free shows
HOUSE_PUSH_DAYS = 7
FREE_PUSH_DAYS = 10

HEADLINER_PRICE = 20   # tickets at or above this are a headliner run
RUN_GAP_DAYS = 7       # nights of one show up to a week apart are one run
LOOK_AHEAD_DAYS = 75   # plan this far ahead

# Never advertised: a show that is off.
OFF = re.compile(r"cancel|postpon", re.IGNORECASE)
# The weekly free nights the always-on Weekly Mics campaign already covers.
WEEKLY = re.compile(r"\bmic\b|showcase", re.IGNORECASE)

# Where a row stands. This script only ever sets the first four; the Claude
# task sets the rest, and once it has, this script leaves the status, the
# tier and the budget alone.
OURS = ("not_yet", "due", "no_ads", "covered")
LIVE = ("waiting_sam", "running")          # something exists on Meta
# Others the task may set: done, skipped (Sam said no), by_hand (another
# thread made this show's ads before the program existed).


def family(title):
    """The comic's name without the tour tail, lowercased. Same rule as
    public.show_family() in Supabase and family() in advance_auto.py."""
    t = re.sub(r"\s*(\(|:|\s[-–—|]\s).*$", "", title or "")
    return re.sub(r"\s+", " ", t).strip().lower()


def when(ts):
    return datetime.fromisoformat(str(ts).replace("Z", "+00:00").replace(" ", "T")).astimezone(CENTRAL)


def kind_of(title, price):
    if float(price or 0) >= HEADLINER_PRICE:
        return "headliner"
    if float(price or 0) > 0:
        return "house"
    return "weekly" if WEEKLY.search(title or "") else "free"


MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def ticket_day(text):
    """(month, day) from a ticket's show date as the ticket list writes it,
    'Fri, Jan 8, 2027 • 7:00 PM' or 'Sun, Dec 6 • 5:00 PM'. None if unreadable."""
    m = re.search(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})\b", text or "")
    if not m or m.group(1).lower() not in MONTHS:
        return None
    return MONTHS[m.group(1).lower()], int(m.group(2))


def sold_for(fam, days, tickets):
    """Tickets out for this run: website + Dojour + comps. Sam's own Dojour
    holds (rows with no buyer email) are not sales and are left out."""
    wanted = {(d.month, d.day) for d in days}
    n = 0
    for t in tickets:
        if family(t.get("show_title")) != fam or ticket_day(t.get("show_date")) not in wanted:
            continue
        if t.get("source") == "Dojour" and not (t.get("email") or "").strip():
            continue
        n += int(t.get("tickets") or 1)
    return n


def runs(showtimes, today):
    """Upcoming shows grouped into runs. A weekly free night is one row for
    the whole show; everything else is split wherever nights are more than a
    week apart, so each monthly edition is its own run."""
    shows = {}
    for row in showtimes:
        title = (row.get("show_title") or "").strip()
        if not title or OFF.search(title) or not row.get("starts_at"):
            continue
        at = when(row["starts_at"])
        if at.date() < today or (at.date() - today).days > LOOK_AHEAD_DAYS:
            continue
        s = shows.setdefault(family(title), {"title": title, "price": 0.0, "times": {}})
        s["price"] = max(s["price"], float(row.get("price") or 0))
        # GA and VIP of one showtime are two rows: add their open seats together.
        s["times"][at] = s["times"].get(at, 0) + max(0, int(row.get("seats_left") or 0))
    out = []
    for fam, s in shows.items():
        kind = kind_of(s["title"], s["price"])
        times = sorted(s["times"])
        groups = [times] if kind == "weekly" else []
        if kind != "weekly":
            for at in times:
                if groups and (at.date() - groups[-1][-1].date()).days <= RUN_GAP_DAYS:
                    groups[-1].append(at)
                else:
                    groups.append([at])
        for g in groups:
            out.append({"family": fam, "title": s["title"], "kind": kind,
                        "first": g[0].date(), "last": g[-1].date(), "last_at": g[-1],
                        "showtimes": len(g), "seats_left": sum(s["times"][at] for at in g),
                        "days": sorted({at.date() for at in g})})
    return sorted(out, key=lambda r: (r["first"], r["family"]))


def tier_for(kind, pct_sold, showtimes, seats_left):
    """(tier, budget) for a show, by what kind it is and how it is selling."""
    if kind == "weekly":
        return "covered", 0
    if seats_left <= 0:
        return "none", 0
    if kind in ("house", "free"):
        return "push", PUSH
    if pct_sold > 85:
        return "none", 0
    if pct_sold >= 50:
        return "light", LIGHT
    return ("heavy", HEAVY) if showtimes >= 4 else ("standard", STANDARD)


def clock(run):
    """(build_on, start_on, check_on) for a run."""
    first = run["first"]
    if run["kind"] == "headliner":
        return (first - timedelta(days=BUILD_DAYS), first - timedelta(days=START_DAYS),
                first - timedelta(days=CHECK_DAYS))
    lead = HOUSE_PUSH_DAYS if run["kind"] == "house" else FREE_PUSH_DAYS
    # The push is built three days before it starts, so Sam has time to answer.
    return first - timedelta(days=lead + 3), first - timedelta(days=lead), None


def covers(run, row):
    """True when a saved row is this same run. Compared against the row's
    whole stretch of nights, because once a run has started its first night
    has dropped off the showtime list."""
    if row.get("family") != run["family"]:
        return False
    if run["kind"] == "weekly" or row.get("kind") == "weekly":
        return run["kind"] == row.get("kind")
    a = date.fromisoformat(row["first_night"])
    b = date.fromisoformat(row.get("last_night") or row["first_night"])
    gap = timedelta(days=RUN_GAP_DAYS)
    return a - gap <= run["last"] and run["first"] <= b + gap


def plan(showtimes, tickets, saved, now):
    """Every row ad_plans should hold after today's run. Pure, for the tests.
    saved = the rows there now. Returns the rows to save, upcoming shows first,
    then rows whose show is over but whose ads still need closing."""
    today = now.astimezone(CENTRAL).date()
    out, seen = [], set()
    for run in runs(showtimes, today):
        old = next((r for r in saved if covers(run, r)), None) or {}
        seen.add(old.get("key"))
        first = min(run["first"], date.fromisoformat(old["first_night"])) if old.get("first_night") else run["first"]
        sold = sold_for(run["family"], run["days"], tickets)
        total = sold + run["seats_left"]
        pct = round(100 * sold / total) if total else 0
        build_on, start_on, check_on = clock(dict(run, first=first))
        row = {"key": old.get("key") or (run["family"] + "|" + ("weekly" if run["kind"] == "weekly" else first.isoformat())),
               "family": run["family"], "title": run["title"], "kind": run["kind"],
               "first_night": first.isoformat(), "last_night": run["last"].isoformat(),
               "showtimes": run["showtimes"], "sold": sold, "seats_left": run["seats_left"], "pct_sold": pct,
               "build_on": build_on.isoformat(), "start_on": start_on.isoformat(),
               "check_on": check_on.isoformat() if check_on else None,
               "ends_at": (run["last_at"] - timedelta(minutes=END_MINUTES)).astimezone(timezone.utc).isoformat(),
               "status": old.get("status") or "not_yet", "tier": old.get("tier"), "budget": old.get("budget"),
               "todo": None}
        if row["status"] in OURS:
            # Nothing built yet: the tier follows the sales until it is.
            row["tier"], row["budget"] = tier_for(run["kind"], pct, run["showtimes"], run["seats_left"])
            if row["tier"] == "covered":
                row["status"] = "covered"
            elif row["tier"] == "none":
                row["status"] = "no_ads"
            elif today >= build_on:
                row["status"], row["todo"] = "due", "build"
            else:
                row["status"] = "not_yet"
        elif row["status"] == "running" and run["kind"] == "headliner" and check_on and today >= check_on \
                and pct < 50 and run["seats_left"] > 0 and not old.get("top_up_offered_at"):
            row["todo"] = "top_up"
        out.append(row)
    # A show that has played is off the showtime list. If its ads were never
    # closed out, keep saying so until the task marks it done.
    for old in saved:
        if old.get("key") in seen or old.get("status") not in LIVE:
            continue
        if old.get("ends_at") and when(old["ends_at"]) <= now.astimezone(CENTRAL):
            out.append(dict(old, todo="close"))
    return out


def summary(row):
    """One plain line per show for the log."""
    d = date.fromisoformat(row["first_night"])
    money = f"${row['budget']}" if row.get("budget") else "no spend"
    return (f"{d:%b %-d}  {row['title'][:44]:<44}  {row['kind']:<9}  {row['pct_sold']:>3}% sold  "
            f"{row['status']:<11}  {row.get('tier') or '':<8}  {money:<8}  {row.get('todo') or ''}")


# ---------- Supabase ----------

def sb(method, path, **kw):
    h = {"apikey": SERVICE_KEY, "Authorization": f"Bearer {SERVICE_KEY}", "Content-Type": "application/json"}
    h.update(kw.pop("headers", {}))
    r = requests.request(method, f"{SUPABASE_URL}/rest/v1/{path}", headers=h, timeout=30, **kw)
    r.raise_for_status()
    return r.json() if r.text else None


# The columns this script owns. The task's own columns (campaign id, what Sam
# OKed, notes) are never sent, so an upsert can't wipe them.
SAVE = ("key", "family", "title", "kind", "first_night", "last_night", "showtimes", "sold", "seats_left",
        "pct_sold", "build_on", "start_on", "check_on", "ends_at", "status", "tier", "budget", "todo")


def main():
    now = datetime.now(timezone.utc)
    showtimes = sb("GET", "exchange_showtimes?select=show_title,starts_at,price,seats_left&limit=5000")
    tickets, page = [], 0
    while True:   # the ticket list is long; read it a page at a time
        got = sb("GET", "tickets?select=show_title,show_date,source,tickets,email&show_title=not.is.null"
                        f"&order=unique_id&limit=1000&offset={page * 1000}")
        tickets += got
        page += 1
        if len(got) < 1000:
            break
    saved = sb("GET", "ad_plans?select=*&limit=2000")
    rows = plan(showtimes, tickets, saved, now)
    for row in rows:
        print(summary(row))
    due = sum(1 for r in rows if r.get("todo"))
    print(f"{len(rows)} shows planned, {due} with something due today.")
    if DRY_RUN:
        print("Dry run: nothing saved.")
        return
    stamp = now.isoformat()
    body = [dict({k: r.get(k) for k in SAVE}, updated_at=stamp) for r in rows]
    if body:
        sb("POST", "ad_plans?on_conflict=key", json=body,
           headers={"Prefer": "resolution=merge-duplicates,return=minimal"})


if __name__ == "__main__":
    main()
