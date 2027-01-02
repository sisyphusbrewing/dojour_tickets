"""The front taproom's track lights follow the sun.

Sam, Dec 25 2026: "I think we should base how bright the track lights are by the brightness
level of outdoors? via sunrise and sunset times", "It's better to dim as the sun goes down",
and "we can have those lights scheduled to come up 30 mins before we open each day".

What it does, once a minute, on the office PC:

  - 30 minutes before we open, the track lights come on.
  - While it is light out they sit at DAY_LEVEL. From 45 minutes before sunset to 30 minutes
    after, they fade down to NIGHT_LEVEL, a little each minute so nobody sees a step. After
    dark they stay there. (Sam: "We might need to adjust the percentages but that's the idea":
    the two numbers are just below.)
  - It never turns them off. ALL OFF on the showroom deck and BAR LIGHTS OFF / CLOSE UP at the
    front bar do that. Once someone has turned them off it leaves them off until the next
    day's opening, unless someone turns them back on: BAR LIGHTS ON or DAYTIME on a deck
    (it reads the deck's note of whether the bar lights are on, bar_look), or the wall
    switch. Then it takes over again.
  - While they are on, a level set by hand at the wall lasts a minute at most: the sun wins.
  - A closed day (a day with no hours, and holidays marked closed on the Schedule) gets nothing.

Opening hours are not kept here. They are the hours the staff Schedule already uses
(staffing_settings.hours in the database, read through taproom_hours()), so changing them
there moves the lights too. Sunrise and sunset are worked out here from the date; nothing is
looked up online for them.

The track lights are a Lutron Caseta dimmer ("Taproom Track lighting", added Dec 25 2026).
This talks to the same small helper on this PC that the deck uses for the comedy room's
house lights (http://127.0.0.1:8790/house). It has no Govee bulbs on it, so dimming it is safe.
The other new dimmer, "Taproom Tables", feeds Govee bulbs and must stay at 100%: this script
never touches it.

Run:  py -3 track_sun.py --loop      (what run-track-sun.ps1 does)
      py -3 track_sun.py --plan      (prints today's plan and changes nothing)
"""
import json
import math
import re
import sys
import time
import urllib.request
from datetime import date, datetime, time as clock, timedelta, timezone
from pathlib import Path

DAY_LEVEL = 100    # percent while it is light out
NIGHT_LEVEL = 30   # percent after dark
FADE_BEFORE = timedelta(minutes=45)  # the fade starts this long before sunset
FADE_AFTER = timedelta(minutes=30)   # and ends this long after it
OPEN_LEAD = timedelta(minutes=30)    # on this long before we open
NIGHT_ENDS = clock(4, 0)             # a night's lights belong to the day before until 4 AM

# The club: 712 Ontario Ave W, Minneapolis.
LATITUDE, LONGITUDE = 44.977, -93.288

HOUSE_URL = "http://127.0.0.1:8790/house"
# Companion (the Stream Decks) on this PC, asked only for bar_look: on, dim or off.
COMPANION_URLS = ("http://127.0.0.1:8000", "http://192.168.86.42:8000")
ZONE = "taptrack"
SUPABASE_URL = "https://idsdwkubqnavkazlteis.supabase.co"
# The website's public key (the same one every staff page carries in staff.js). It can only
# call what the database lets anyone call; taproom_hours() gives opening hours and closed days.
SUPABASE_KEY = ("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imlkc2R3a3VicW5hdmthemx0ZWlzIiwi"
                "cm9sZSI6ImFub24iLCJpYXQiOjE3OTAwOTA2MTMsImV4cCI6MjEwNTY2NjYxM30.EUnNEOHYlNup7nBFvs--pCiyis-NYPiL_TeoiMEjDRQ")
HOURS_EVERY = 6 * 3600  # ask the database for the hours again this often (seconds)

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "track-sun-state.json"
HOURS_FILE = HERE / "track-sun-hours.json"
LOG_FILE = HERE / "track-sun.log"
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


# ---------- the sun ----------
def sun_times(day):
    """Sunrise and sunset at the club on this date, in UTC (the usual almanac sums, good to a
    minute or two). Minneapolis always has both."""
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    lat = math.radians(LATITUDE)
    hour_angle = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(lat) * math.cos(decl))
                                        - math.tan(lat) * math.tan(decl)))
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    noon_minutes = 720 - 4 * LONGITUDE - eqtime
    return (midnight + timedelta(minutes=noon_minutes - 4 * hour_angle),
            midnight + timedelta(minutes=noon_minutes + 4 * hour_angle))


def sun_level(now, day):
    """How bright the track lights should be at this moment of this business day."""
    sunrise, sunset = sun_times(day)
    if now >= sunset + FADE_AFTER:
        return NIGHT_LEVEL
    if now > sunset - FADE_BEFORE:
        done = (now - (sunset - FADE_BEFORE)) / (FADE_BEFORE + FADE_AFTER)
        return round(DAY_LEVEL + (NIGHT_LEVEL - DAY_LEVEL) * done)
    # The morning mirrors the evening, for a day that ever opens before the sun is up.
    if now <= sunrise - FADE_AFTER:
        return NIGHT_LEVEL
    if now < sunrise + FADE_BEFORE:
        done = (now - (sunrise - FADE_AFTER)) / (FADE_BEFORE + FADE_AFTER)
        return round(NIGHT_LEVEL + (DAY_LEVEL - NIGHT_LEVEL) * done)
    return DAY_LEVEL


# ---------- which business day is it ----------
def business_day(now, hours, closed):
    """The open day this moment belongs to, when its lights come on and when we close:
    (date, start, close), or None when we are closed or it is too early. `now` carries the club's local time.
    `hours` is {"tue": ["16:00", "21:00"], ...}; `closed` is a list of "YYYY-MM-DD"."""
    for back in (0, 1):
        day = now.date() - timedelta(days=back)
        span = hours.get(DAYS[day.weekday()])
        if not span or len(span) < 2 or day.isoformat() in closed:
            continue
        opens, closes = (datetime.combine(day, clock(*map(int, t.split(":")[:2])), now.tzinfo) for t in span[:2])
        if closes <= opens:  # open past midnight
            closes += timedelta(days=1)
        start = opens - OPEN_LEAD
        end = datetime.combine(day + timedelta(days=1), NIGHT_ENDS, now.tzinfo)
        if start <= now < end:
            return day, start, closes
    return None


def step(now, state, current, hours, closed, bar_look=None):
    """One look. Returns (new state, level to set or None).
    state = {"day": "YYYY-MM-DD", "off": bool, "deck_off": bool}: the business day we last
    worked, whether someone has turned the lights off since, and whether the deck has said
    the bar lights are off since then. `current` is the dimmer's level right now; `bar_look`
    is the deck's note (on, dim, off), or None if the deck didn't answer."""
    today = business_day(now, hours, closed)
    if today is None:
        return state, None
    day, _, closes = today
    target = sun_level(now, day)
    fresh = {"day": day.isoformat(), "off": False, "deck_off": False}
    if state.get("day") != day.isoformat():
        # First look of a new day: the lights come on, whatever last night left. If that first
        # look is after closing (the PC was off all evening), dark lights stay dark.
        if current == 0 and now >= closes:
            return dict(fresh, off=True, deck_off=bar_look == "off"), None
        return fresh, (target if current != target else None)
    if current == 0:
        # Someone turned them off (ALL OFF, BAR LIGHTS OFF, CLOSE UP or the wall). Leave them,
        # until a deck that said "off" says the bar lights are on again.
        deck_off = bool(state.get("deck_off")) or bar_look == "off"
        if state.get("off") and deck_off and bar_look in ("on", "dim"):
            return fresh, target
        return dict(fresh, off=True, deck_off=deck_off), None
    # They are on: follow the sun (this also picks up after the wall switch turned them on).
    return fresh, (target if current != target else None)


# ---------- talking to things ----------
def log(text):
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 1_000_000:
            LOG_FILE.replace(LOG_FILE.with_suffix(".log.old"))
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")
    except OSError:
        pass


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def level_in(status_text):
    """The track lights' level out of the helper's /house/status answer, e.g.
    '/zone/3 (taptables) 100%, /zone/4 (taptrack) 42%'. None if it isn't there."""
    found = re.search(re.escape(ZONE) + r"\D{0,12}?(\d{1,3})(?:\.\d+)?\s*%", status_text)
    return int(found.group(1)) if found else None


def current_level():
    with urllib.request.urlopen(f"{HOUSE_URL}/status", timeout=5) as r:
        return level_in(r.read().decode("utf-8", "replace"))


def bar_look():
    """What the deck last set the bar lights to: on, dim or off. None if it can't be read."""
    for base in COMPANION_URLS:
        try:
            with urllib.request.urlopen(f"{base}/api/custom-variable/bar_look/value", timeout=3) as r:
                look = r.read().decode("utf-8", "replace").strip().strip('"')
            return look if look in ("on", "dim", "off") else None
        except OSError:
            continue
    return None


def set_level(pct):
    with urllib.request.urlopen(f"{HOUSE_URL}/level?zone={ZONE}&pct={pct}&fade=20", timeout=5) as r:
        r.read()


def opening_hours():
    """Hours and closed days from the database, kept in a file beside this one so a night
    without internet still runs on the last ones it saw."""
    saved = read_json(HOURS_FILE, {})
    if time.time() - saved.get("asked", 0) < HOURS_EVERY and "hours" in saved:
        return saved
    try:
        req = urllib.request.Request(
            f"{SUPABASE_URL}/rest/v1/rpc/taproom_hours", data=b"{}", method="POST",
            headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}",
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            got = json.loads(r.read())
        saved = {"asked": time.time(), "hours": got["hours"], "closed": got.get("closed", [])}
        HOURS_FILE.write_text(json.dumps(saved), encoding="utf-8")
    except Exception as e:  # no internet, or the database is down: use what we had
        if saved.get("said") != "no hours":
            log(f"could not read the opening hours ({type(e).__name__}); using the last ones saved")
        saved["said"] = "no hours"
    return saved


def look_once():
    hours = opening_hours()
    if "hours" not in hours:
        return
    now = datetime.now().astimezone()
    try:
        current = current_level()
    except OSError:
        return  # the helper is not up; try again next minute
    if current is None:
        return
    state = read_json(STATE_FILE, {})
    look = bar_look() if current == 0 else None  # only asked when it could matter
    new_state, level = step(now, state, current, hours["hours"], hours.get("closed", []), look)
    if level is not None:
        try:
            set_level(level)
        except OSError:
            return
        if new_state.get("day") != state.get("day"):
            log(f"new day {new_state['day']}: track lights on at {level}%")
        elif level in (DAY_LEVEL, NIGHT_LEVEL) or state.get("off"):
            log(f"track lights to {level}%")
    elif new_state.get("off") and not state.get("off"):
        log("track lights were turned off; leaving them off")
    if new_state != state:
        STATE_FILE.write_text(json.dumps(new_state), encoding="utf-8")


def plan():
    hours = opening_hours()
    now = datetime.now().astimezone()
    today = business_day(now, hours.get("hours", {}), hours.get("closed", []))
    sunrise, sunset = (t.astimezone(now.tzinfo) for t in sun_times(now.date()))
    print(f"now {now:%a %b %d %H:%M}   sunrise {sunrise:%H:%M}   sunset {sunset:%H:%M}")
    print(f"fade {sunset - FADE_BEFORE:%H:%M} to {sunset + FADE_AFTER:%H:%M}, {DAY_LEVEL}% down to {NIGHT_LEVEL}%")
    if today:
        print(f"business day {today[0]}, lights on from {today[1]:%H:%M}; right now the sun says {sun_level(now, today[0])}%")
    else:
        print("closed right now, or not yet 30 minutes before opening: nothing to do")
    try:
        print(f"track lights read {current_level()}%")
    except OSError:
        print("the house lights helper did not answer")


if __name__ == "__main__":
    if "--plan" in sys.argv:
        plan()
    elif "--loop" in sys.argv:
        log("started")
        while True:
            try:
                look_once()
            except Exception as e:  # never let one bad minute stop the lights for the night
                log(f"a look failed: {type(e).__name__}: {e}")
            time.sleep(60)
    else:
        look_once()
