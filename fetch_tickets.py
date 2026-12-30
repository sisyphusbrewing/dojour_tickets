# Lets the Dojour hold job run on Sam's Mac, which has Python 3.9 (Nov 9 2026).
from __future__ import annotations
import os
import re
import json
import sys
import requests
from datetime import datetime, timezone, timedelta
import zoneinfo

# Optional gspread import for Service Account setup
try:
    import gspread
except ImportError:
    gspread = None

CENTRAL_TZ = zoneinfo.ZoneInfo("America/Chicago")

# Events that ended more than GRACE_HOURS ago are excluded
# (Allows door staff to check people in late at night without the show disappearing)
GRACE_HOURS = 12


# ==============================================================================
# 1. Text & Date Normalization Helpers
# ==============================================================================

def clean_show_title(raw_title: str) -> str:
    if not raw_title:
        return ""

    title = raw_title.strip()
    if title.lower() in ["comedy show", "comedy", "stand-up comedy", "show"]:
        return ""

    for delimiter in ["///", "//", " - Comedy", " – Comedy"]:
        if delimiter in title:
            title = title.split(delimiter)[0].strip()

    title = re.sub(
        r'\s*[-–]\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d+.*$',
        '',
        title,
        flags=re.IGNORECASE
    )
    title = re.sub(r'\s*[-–]\s*\d{1,2}/\d{1,2}.*$', '', title)
    return title.strip()


WEEKDAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def resolve_year(month: int, day: int, hour: int, minute: int,
                 weekday_raw: str | None, reference: datetime) -> datetime | None:
    """
    Picks the right year for a date string that has no year in it.

    1. If a weekday is present ("Sat"), only years where that date really falls
       on that weekday are considered. "Sat, Apr 3" can only be 2027.
    2. Otherwise / then: pick the earliest candidate that isn't long before the
       reference date (order date for Shopify, today for the purge step).
    """
    candidates = []
    for y in (reference.year - 1, reference.year, reference.year + 1):
        try:
            candidates.append(datetime(y, month, day, hour, minute, tzinfo=CENTRAL_TZ))
        except ValueError:
            pass  # e.g. Feb 29 in a non-leap year
    if not candidates:
        return None

    if weekday_raw:
        wd = WEEKDAYS.get(weekday_raw.strip().lower()[:3])
        if wd is not None:
            matching = [c for c in candidates if c.weekday() == wd]
            if matching:
                candidates = matching

    floor = reference - timedelta(days=60)
    future_enough = [c for c in candidates if c >= floor]
    if future_enough:
        return min(future_enough)
    return max(candidates)


def use_current_showtimes(tickets: list, showtimes: dict) -> int:
    """Put each website ticket on its showtime's current day and time. Pure - easy to test.

    An order keeps the showtime's name from the moment it was bought. When a show
    moves (Sam, Dec 15 2026: Nathan Lund from 7 PM to 5 PM, because the Vikings
    play at 7), the people who already bought would stay on a "7:00 PM" door list
    and everyone after them on a second "5:00 PM" one. The ticket is for that
    showtime whatever it is called now, so read the time from the listing.
    A showtime that was deleted, has no readable time, or reads as already over
    is left as the order says. Returns how many tickets moved."""
    moved = 0
    for t in tickets:
        current = showtimes.get(t.get("variant_id"))
        if not current:
            continue
        dt = parse_show_datetime(current.split(" / ")[0].strip())
        if not dt or is_past_event(dt):
            continue
        new_date = format_show_date(dt)
        if new_date != t.get("show_date"):
            t["show_date"] = new_date
            t["_sort_dt"] = dt
            moved += 1
    return moved


def parse_show_datetime(date_val, order_created_at: datetime | None = None) -> datetime | None:
    """
    Parses various date formats into a timezone-aware datetime in Central Time.
    Never artificially rolls past events into next year.
    """
    if not date_val:
        return None

    # Epoch timestamp
    if isinstance(date_val, (int, float)):
        if 1500000000 <= date_val <= 2500000000:
            return datetime.fromtimestamp(date_val, CENTRAL_TZ)
        elif 1500000000000 <= date_val <= 2500000000000:
            return datetime.fromtimestamp(date_val / 1000.0, CENTRAL_TZ)
        return None

    raw_str = str(date_val).strip()
    now = datetime.now(CENTRAL_TZ)

    # 1. ISO-8601 timestamps (Dojour and standard timestamps)
    try:
        iso_str = raw_str.replace("Z", "+00:00")
        if re.search(r'[+-]\d{4}$', iso_str):
            iso_str = iso_str[:-2] + ":" + iso_str[-2:]
        if " " in iso_str and "T" not in iso_str:
            iso_str = iso_str.replace(" ", "T")
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is not None:
            return dt.astimezone(CENTRAL_TZ)
        return dt.replace(tzinfo=CENTRAL_TZ)
    except Exception:
        pass

    # 2. Formatted string: e.g. "Sat, Sep 19 • 7:00 PM" or "Sat, Nov 14, 2026 • 7:00 PM"
    m_formatted = re.match(
        r'^([A-Z][a-z]{2}),?\s+([A-Z][a-z]{2})\s+(\d{1,2})(?:,?\s+(\d{4}))?\s+•\s+(\d{1,2}):(\d{2})\s+(AM|PM)$',
        raw_str,
        re.IGNORECASE
    )
    if m_formatted:
        weekday_s, month_s, day_s, year_s, hour_s, min_s, ampm = m_formatted.groups()
        try:
            month_num = datetime.strptime(month_s.capitalize()[:3], "%b").month
            day = int(day_s)
            hour = int(hour_s)
            minute = int(min_s)
            if ampm.upper() == "PM" and hour < 12:
                hour += 12
            elif ampm.upper() == "AM" and hour == 12:
                hour = 0

            if year_s:
                return datetime(int(year_s), month_num, day, hour, minute, tzinfo=CENTRAL_TZ)
            return resolve_year(month_num, day, hour, minute, weekday_s, order_created_at or now)
        except Exception:
            pass

    # 3. Natural DOM text: 'Saturday, September 19th | 7:00pm' or 'Friday, Feb 15 at 8pm'
    dom_match = re.search(
        r'(?:([A-Za-z]+),?\s+)?([A-Za-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\s*(?:[|@•\-,\s]\s*|\s+at\s+)(\d{1,2})(?::(\d{2}))?\s*(am|pm)',
        raw_str,
        re.IGNORECASE
    )
    if dom_match:
        weekday_raw, month_raw, day_raw, year_raw, hour_raw, min_raw, ampm_raw = dom_match.groups()
        try:
            month = month_raw[:3].capitalize()
            month_num = datetime.strptime(month, "%b").month
            day = int(day_raw)
            hour = int(hour_raw)
            minute = int(min_raw) if min_raw else 0
            ampm = ampm_raw.upper()

            if ampm == "PM" and hour < 12:
                hour += 12
            elif ampm == "AM" and hour == 12:
                hour = 0

            if year_raw:
                return datetime(int(year_raw), month_num, day, hour, minute, tzinfo=CENTRAL_TZ)
            return resolve_year(month_num, day, hour, minute, weekday_raw, order_created_at or now)
        except Exception:
            pass

    return None


def format_show_date(dt: datetime | None) -> str:
    if not dt:
        return ""
    now = datetime.now(CENTRAL_TZ)
    # Built by hand: "%-d" / "%-I" only work on Linux, and the Dojour hold job
    # runs on the office PC (Windows) because Dojour refuses GitHub's servers.
    day = f"{dt:%a}, {dt:%b} {dt.day}"
    if dt.year != now.year:
        day += f", {dt.year}"
    return f"{day} • {dt.hour % 12 or 12}:{dt:%M %p}"


def is_past_event(dt: datetime | None) -> bool:
    """Returns True if the event occurred before current Central Time minus grace period."""
    if not dt:
        return True  # If no date could be parsed, do not allow it to leak into the door list
    cutoff = datetime.now(CENTRAL_TZ) - timedelta(hours=GRACE_HOURS)
    return dt < cutoff


def extract_tickets_count(res: dict) -> int:
    if isinstance(res.get("full_ticket_set"), list) and len(res["full_ticket_set"]) > 0:
        return len(res["full_ticket_set"])

    if isinstance(res.get("option_set"), list) and len(res["option_set"]) > 0:
        qty = 0
        for opt in res["option_set"]:
            if isinstance(opt, dict):
                q = opt.get("quantity") or opt.get("count") or opt.get("tickets") or opt.get("num_tickets") or 1
                try:
                    qty += int(q)
                except (ValueError, TypeError):
                    qty += 1
            elif isinstance(opt, (int, str)) and str(opt).isdigit():
                qty += int(opt)
            else:
                qty += 1
        if qty > 0:
            return qty

    for k in ["party_size", "tickets", "quantity", "num_tickets", "num_guests", "seats", "count"]:
        val = res.get(k)
        if val is not None:
            try:
                t = int(val)
                if t > 0:
                    return t
            except (ValueError, TypeError):
                pass

    return 1


def dojour_ticket_type(res: dict):
    """"VIP / Reserved Seating" (or a VIP/Premium tier name) when a Dojour reservation bought that tier, else None.
    Dojour names a tier like "Reserved Seating - Sam Jay /// October 15-18"."""
    names = []
    for key in ("option_set", "full_ticket_set"):
        for entry in res.get(key) or []:
            if not isinstance(entry, dict):
                continue
            for d in (entry, entry.get("option"), entry.get("ticket_option")):
                if isinstance(d, dict):
                    names += [str(d.get(k) or "") for k in ("title", "name", "label")]
    for name in names:
        if re.search(r"vip|premium|reserved", name, re.I):
            tier = name.split(" - ", 1)[0].strip()
            # Match the website's "VIP / Reserved Seating" so the door list says VIP.
            return tier if re.search(r"vip|premium", tier, re.I) else f"VIP / {tier}"
    return None


# ==============================================================================
# 2. Dojour Ticket Fetcher
# ==============================================================================

def dojour_purchase_time(res: dict):
    """When a Dojour buyer placed the order (the reservation's "timestamp"), as
    Dojour sends it, e.g. "2026-10-03T21:07:22+0000". Feeds the sales-by-day page,
    which shows how many tickets still sell on Dojour each day (Sam, Nov 9 2026)."""
    ts = res.get("timestamp") or res.get("created") or res.get("created_at")
    if not ts or not isinstance(ts, str):
        return None
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").isoformat()
    except ValueError:
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).isoformat()
        except ValueError:
            return None


def refresh_sales_by_day():
    """Copy today's ticket rows into the per-day totals (ticket_sales_daily). The
    tickets table forgets a show once it's over; the daily totals keep it."""
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not url or not key:
        return
    try:
        r = requests.post(f"{url.rstrip('/')}/rest/v1/rpc/refresh_ticket_sales_daily",
                          headers={"apikey": key, "Authorization": f"Bearer {key}",
                                   "Content-Type": "application/json"}, json={}, timeout=30)
        if r.status_code == 200:
            print(f"Sales by day updated ({r.text} show/day/source rows).")
        else:
            print(f"Notice: sales by day not updated ({r.status_code}): {r.text[:200]}")
    except Exception as e:
        print(f"Notice: sales by day not updated: {e}")


def get_dojour_token() -> str:
    token = os.environ.get("DOJOUR_TOKEN")
    if token:
        return token.strip()

    state_val = os.environ.get("DOJOUR_STATE", "")
    state_data = {}
    if state_val:
        if os.path.exists(state_val):
            with open(state_val, "r", encoding="utf-8") as f:
                state_data = json.load(f)
        else:
            try:
                state_data = json.loads(state_val)
            except Exception:
                pass

    if not state_data and os.path.exists("dojour_state.json"):
        with open("dojour_state.json", "r", encoding="utf-8") as f:
            state_data = json.load(f)

    for cookie in state_data.get("cookies", []):
        if cookie.get("name") == "usertoken":
            return cookie.get("value")

    raise ValueError("Could not find 'usertoken' cookie in DOJOUR_STATE or DOJOUR_TOKEN.")


def fetch_dojour_tickets():
    token = get_dojour_token()
    session = requests.Session()
    session.cookies.set("usertoken", token, domain="dojour.us")
    headers = {
        "Authorization": f"Token {token}",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0"
    }

    api_url = "https://dojour.us/api/event_instances/reserve_reports/?page_size=100&upcoming=true"
    instance_ids = []
    initial_meta = {}

    try:
        while api_url:
            resp = session.get(api_url, headers=headers, timeout=20)
            if resp.status_code != 200:
                break
            data = resp.json()
            results = data.get("results", []) if isinstance(data, dict) else data

            for item in results:
                inst_id = str(item.get("id") or item.get("event_instance_id") or "")
                if not inst_id:
                    continue

                show_dt = parse_show_datetime(item.get("start_dt"))
                if is_past_event(show_dt):
                    continue

                if inst_id not in instance_ids:
                    instance_ids.append(inst_id)

                opt_title = ""
                if item.get("option_set") and isinstance(item["option_set"], list) and len(item["option_set"]) > 0:
                    opt_title = item["option_set"][0].get("title", "")

                initial_meta[inst_id] = {
                    "show_title": clean_show_title(opt_title or item.get("title", "")),
                    "show_datetime": show_dt
                }

            api_url = data.get("next") if isinstance(data, dict) else None
    except Exception as e:
        print(f"Notice during Dojour schedule discovery: {e}")

    print(f"Found {len(instance_ids)} upcoming active Dojour shows.")
    dojour_tickets = []

    for inst_id in instance_ids:
        meta = initial_meta.get(inst_id, {"show_title": "", "show_datetime": None})
        report_url = f"https://dojour.us/api/event_instances/{inst_id}/reserve_report/"
        report_data = None

        try:
            resp = session.get(report_url, headers=headers, timeout=15)
            if resp.status_code == 404:
                resp = session.get(f"https://dojour.us/api/event_instances/{inst_id}/reserve_report", headers=headers, timeout=15)
            if resp.status_code == 200:
                report_data = resp.json()
        except Exception as e:
            print(f"Error querying Dojour instance {inst_id}: {e}")

        if not report_data or not isinstance(report_data, dict):
            continue

        res_list = report_data.get("reservation_set", [])
        detected_title = meta["show_title"]
        detected_dt = meta["show_datetime"]

        if not detected_dt and res_list:
            for r in res_list:
                if r.get("start_dt"):
                    detected_dt = parse_show_datetime(r["start_dt"])
                    break

        if is_past_event(detected_dt):
            continue

        if not detected_title and res_list:
            for r in res_list:
                if r.get("event_title"):
                    detected_title = clean_show_title(r["event_title"])
                    break

        if not detected_title and report_data.get("option_set") and len(report_data["option_set"]) > 0:
            detected_title = clean_show_title(report_data["option_set"][0].get("title", ""))

        formatted_date = format_show_date(detected_dt)

        for r_idx, res in enumerate(res_list):
            if not isinstance(res, dict):
                continue
            if res.get("is_cancelled") is True:
                continue
            if res.get("waitlist") is True or res.get("is_on_waitlist") is True:
                continue
            if res.get("checkout_complete") is False:
                continue

            r_dt = parse_show_datetime(res.get("start_dt")) or detected_dt
            if is_past_event(r_dt):
                continue

            pk = str(res.get("encrypted_pk") or res.get("id") or r_idx)
            unique_id = f"dj_{inst_id}_{pk}"
            r_title = clean_show_title(res.get("event_title")) or detected_title

            first = (res.get("first_name") or "").strip()
            last = (res.get("last_name") or "").strip()
            guest_name = f"{first} {last}".strip()
            if not guest_name:
                user = res.get("user") if isinstance(res.get("user"), dict) else {}
                u_first = (user.get("first_name") or "").strip()
                u_last = (user.get("last_name") or "").strip()
                guest_name = f"{u_first} {u_last}".strip()
            if not guest_name:
                guest_name = res.get("name") or "Guest"

            email = (res.get("email") or "").strip()
            if not email and isinstance(res.get("user"), dict):
                email = (res["user"].get("email") or "").strip()

            tickets = extract_tickets_count(res)

            row = {
                "unique_id": unique_id,
                "show_date": format_show_date(r_dt) or formatted_date,
                "show_title": r_title,
                "guest_name": guest_name,
                "email": email,
                "tickets": tickets,
                "source": "Dojour",
                "purchased_at": dojour_purchase_time(res),
                "_sort_dt": r_dt or detected_dt
            }
            # Only send a ticket type when Dojour names a VIP tier, so a VIP tag set by hand
            # on the door list survives the next sync.
            vip_type = dojour_ticket_type(res)
            if vip_type:
                row["ticket_type"] = vip_type
            dojour_tickets.append(row)

    print(f"Retrieved {len(dojour_tickets)} upcoming Dojour attendee reservations.")
    return dojour_tickets


# ==============================================================================
# 3. Shopify Ticket Fetcher (With Strict Past Event Filtering)
# ==============================================================================
def get_shopify_access_token() -> str:
    direct_token = os.environ.get("SHOPIFY_ACCESS_TOKEN") or os.environ.get("SHOPIFY_ADMIN_API_TOKEN")
    if direct_token:
        return direct_token.strip()

    client_id = os.environ.get("SHOPIFY_CLIENT_ID")
    client_secret = os.environ.get("SHOPIFY_CLIENT_SECRET")
    store = os.environ.get("SHOPIFY_STORE", "").strip()
    if not store.endswith(".myshopify.com"):
        store = f"{store}.myshopify.com"

    if not client_id or not client_secret:
        raise ValueError("Missing SHOPIFY_CLIENT_ID or SHOPIFY_CLIENT_SECRET.")

    token_url = f"https://{store}/admin/oauth/access_token"
    payload = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "client_credentials"
    }
    resp = requests.post(token_url, json=payload, timeout=20)
    resp.raise_for_status()
    return resp.json().get("access_token")


def fetch_current_product_titles(store: str, headers: dict, product_ids, showtimes: dict | None = None) -> dict:
    """{product_id: current title}. Deleted products are simply missing.
    Pass a dict as `showtimes` and it is filled with {variant_id: the showtime's
    current name}, read in the same request."""
    titles = {}
    ids = sorted(product_ids)
    for i in range(0, len(ids), 250):
        batch = ",".join(str(x) for x in ids[i:i + 250])
        try:
            resp = requests.get(f"https://{store}/admin/api/2024-01/products.json"
                                f"?ids={batch}&fields=id,title,variants&limit=250", headers=headers, timeout=25)
            resp.raise_for_status()
            for prod in resp.json().get("products", []):
                titles[prod["id"]] = prod.get("title") or ""
                if showtimes is not None:
                    for v in prod.get("variants") or []:
                        showtimes[v.get("id")] = v.get("title") or ""
        except Exception as e:
            print(f"Notice: could not look up current product titles ({e}); using order titles.")
    return titles


def fetch_shopify_tickets() -> list:
    global OLDEST_ORDER_SEEN
    store = os.environ.get("SHOPIFY_STORE", "").strip()
    if not store:
        print("SHOPIFY_STORE not configured. Skipping Shopify sync.")
        return []
    if not store.endswith(".myshopify.com"):
        store = f"{store}.myshopify.com"

    try:
        token = get_shopify_access_token()
    except Exception as e:
        print(f"Shopify auth error: {e}")
        return []

    headers = {
        "X-Shopify-Access-Token": token,
        "Content-Type": "application/json"
    }

    # Look back far enough to catch tickets bought months ahead of the show.
    # (Shopify only returns orders older than 60 days if the app has the read_all_orders scope.)
    lookback_days = int(os.environ.get("SHOPIFY_LOOKBACK_DAYS", "365"))
    created_at_min = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = f"https://{store}/admin/api/2024-01/orders.json?status=any&limit=250&created_at_min={created_at_min}"
    shopify_tickets = []
    product_ids = set()   # to look up each show's current title (see below)
    skipped = []          # (order name, created, item, reason) for the debug report
    orders_seen = 0
    recent_cutoff = datetime.now(CENTRAL_TZ) - timedelta(days=14)
    exclude_re = re.compile(
        r'\b(tips?|donations?|fees?|gratuity|service charge|room rental|event deposit|exchange)\b',
        re.IGNORECASE)

    try:
        while url:
            resp = requests.get(url, headers=headers, timeout=25)
            resp.raise_for_status()
            data = resp.json()
            orders = data.get("orders", [])

            for order in orders:
                orders_seen += 1
                order_label = order.get("name") or str(order.get("id"))
                order_created = order.get("created_at") or ""

                def skip(item_desc, reason):
                    skipped.append((order_label, order_created, item_desc, reason))

                if order.get("cancelled_at"):
                    skip("(whole order)", "order cancelled")
                    continue
                fin = order.get("financial_status")
                if fin not in ["paid", "partially_refunded", "authorized", "pending"]:
                    skip("(whole order)", f"financial_status={fin}")
                    continue

                order_id = str(order.get("id"))
                order_created_str = order.get("created_at")
                order_dt = None
                if order_created_str:
                    try:
                        order_dt = datetime.fromisoformat(order_created_str.replace("Z", "+00:00")).astimezone(CENTRAL_TZ)
                    except Exception:
                        pass
                # Remember how far back this read reached (see shows_to_purge).
                if order_dt and (OLDEST_ORDER_SEEN is None or order_dt < OLDEST_ORDER_SEEN):
                    OLDEST_ORDER_SEEN = order_dt

                customer = order.get("customer") or {}
                guest_name = f"{customer.get('first_name') or ''} {customer.get('last_name') or ''}".strip()
                if not guest_name:
                    billing = order.get("billing_address") or {}
                    guest_name = billing.get("name") or order.get("email") or "Guest"

                email = customer.get("email") or order.get("email") or ""

                for item in order.get("line_items", []):
                    item_title = item.get("title") or ""
                    variant_title = item.get("variant_title") or ""

                    item_desc = f"{item_title} / {variant_title}"
                    if exclude_re.search(f"{item_title} {variant_title}"):
                        skip(item_desc, "looks like a tip/fee/donation line")
                        continue

                    show_title = clean_show_title(item_title)
                    if item.get("product_id"):
                        product_ids.add(item["product_id"])

                    date_cands = [variant_title]
                    for prop in item.get("properties") or []:
                        if any(k in (prop.get("name") or "").lower() for k in ["date", "time", "show"]):
                            date_cands.insert(0, str(prop.get("value", "")))
                    date_cands.append(item_title)

                    show_dt = None
                    for cand in date_cands:
                        parsed = parse_show_datetime(cand, order_created_at=order_dt)
                        if parsed:
                            show_dt = parsed
                            break

                    if not show_dt:
                        skip(item_desc, "could not read a show date (add it to the variant, e.g. 'Sat, Oct 17 • 7:00 PM')")
                        continue
                    if is_past_event(show_dt):
                        skip(item_desc, f"show already happened ({show_dt:%Y-%m-%d %I:%M %p})")
                        continue

                    formatted_date = format_show_date(show_dt)
                    item_id = str(item.get("id"))
                    unique_id = f"shopify_{order_id}_{item_id}"
                    # current_quantity drops when a line is edited out of the order
                    # (a ticket exchange, see exchange_ticket.py); quantity never does.
                    tickets_count = int(item.get("current_quantity", item.get("quantity", 1)))
                    if tickets_count <= 0:
                        skip(item_desc, "removed from the order (exchanged)")
                        continue

                    # Ticket type is the part of the variant after the showtime:
                    # "Thu, Oct 15 • 8:00 PM / VIP / Reserved Seating" -> "VIP / Reserved Seating"
                    ticket_type = variant_title.split(" / ", 1)[1].strip() if " / " in variant_title else ""

                    shopify_tickets.append({
                        "unique_id": unique_id,
                        "show_date": formatted_date,
                        "show_title": show_title,
                        "guest_name": guest_name,
                        "email": email,
                        "tickets": tickets_count,
                        "ticket_type": ticket_type or None,
                        "source": "Website",
                        "order_name": order.get("name"),
                        "variant_id": item.get("variant_id"),
                        "purchased_at": order_created_str or None,
                        "_product_id": item.get("product_id"),
                        "_sort_dt": show_dt
                    })

            link_header = resp.headers.get("Link", "")
            next_url = None
            if link_header:
                for link_part in link_header.split(","):
                    if 'rel="next"' in link_part:
                        match = re.search(r'<(.*?)>', link_part)
                        if match:
                            next_url = match.group(1)
            url = next_url

    except Exception as e:
        print(f"Error fetching Shopify orders: {e}")

    # An order keeps the product title from the moment it was bought, so renaming a
    # show ("Advice Column" -> "Advice Column - Spooky Edition") split one night into
    # two shows. Use each product's current title so every order lands on one show.
    current_showtimes = {}
    current_titles = fetch_current_product_titles(store, headers, product_ids, current_showtimes)
    for t in shopify_tickets:
        current = clean_show_title(current_titles.get(t.pop("_product_id", None)) or "")
        if current:
            t["show_title"] = current
    # The same goes for a showtime that moved to a new time or day.
    moved = use_current_showtimes(shopify_tickets, current_showtimes)
    if moved:
        print(f"Moved {moved} ticket lines to their showtime's new day or time.")

    print(f"Scanned {orders_seen} Shopify orders from the last {lookback_days} days.")
    print(f"Retrieved {len(shopify_tickets)} upcoming tickets from Shopify.")

    # Show why recent orders were left out (older skips are almost always past shows)
    recent_skips = []
    for label, created, desc, reason in skipped:
        try:
            created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except Exception:
            created_dt = None
        if created_dt is None or created_dt >= recent_cutoff:
            recent_skips.append((label, created[:10], desc, reason))
    if recent_skips:
        print(f"Skipped {len(recent_skips)} line items from orders in the last 14 days:")
        for label, created, desc, reason in recent_skips:
            print(f"  - {label} ({created}) {desc}  ->  {reason}")

    return shopify_tickets


# ==============================================================================
# 4. Supabase Upsert Sync & Comprehensive Past-Event Purge
# ==============================================================================
def sync_to_google_sheets(tickets: list):
    """
    Syncs the consolidated ticket list to Google Sheets.
    Supports either:
      1. GOOGLE_SHEET_WEBHOOK_URL (Google Apps Script Web App - simplest, no GCP keys)
      2. gspread with GOOGLE_SHEET_ID and service account credentials
    """
    if not tickets:
        return

    # Method A: Google Apps Script Webhook (Recommended & Simplest)
    webhook_url = os.environ.get("GOOGLE_SHEET_WEBHOOK_URL")
    if webhook_url:
        print("Syncing ticket roster to Google Sheets via Webhook...")
        try:
            resp = requests.post(webhook_url, json={"tickets": tickets}, timeout=30)
            if resp.status_code == 200:
                print("Successfully synced records to Google Sheets via Webhook.")
                return
            else:
                print(f"Google Sheet Webhook returned status {resp.status_code}: {resp.text}")
        except Exception as e:
            print(f"Error calling Google Sheet Webhook: {e}")

    # Method B: gspread with Service Account
    sheet_id = os.environ.get("GOOGLE_SHEET_ID") or os.environ.get("GOOGLE_SHEET_NAME")
    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")

    if not sheet_id:
        print("Note: Set GOOGLE_SHEET_WEBHOOK_URL or GOOGLE_SHEET_ID to enable Google Sheets export.")
        return

    if not gspread:
        print("gspread library not installed. Run 'pip install gspread' or use GOOGLE_SHEET_WEBHOOK_URL.")
        return

    try:
        if sa_json:
            if os.path.exists(sa_json):
                gc = gspread.service_account(filename=sa_json)
            else:
                sa_data = json.loads(sa_json)
                gc = gspread.service_account_from_dict(sa_data)
        elif os.path.exists("credentials.json"):
            gc = gspread.service_account(filename="credentials.json")
        else:
            print("No service account credentials found for gspread.")
            return

        # Open sheet by key or name
        if sheet_id.isalnum() and len(sheet_id) > 25:
            sh = gc.open_by_key(sheet_id)
        else:
            sh = gc.open(sheet_id)

        worksheet = sh.get_worksheet(0)
        worksheet.clear()

        headers = ["Unique ID", "Show Date", "Show Title", "Guest Name", "Email", "Tickets", "Source"]
        rows = [headers]
        for t in tickets:
            rows.append([
                t.get("unique_id", ""),
                t.get("show_date", ""),
                t.get("show_title", ""),
                t.get("guest_name", ""),
                t.get("email", ""),
                t.get("tickets", 1),
                t.get("source", "")
            ])

        worksheet.update(rows)
        print(f"Successfully wrote {len(tickets)} rows to Google Sheet '{sh.title}'.")
    except Exception as e:
        print(f"Error syncing to Google Sheet via gspread: {e}")


def sync_to_supabase(tickets: list):
    supabase_url = os.environ.get("SUPABASE_URL")
    supabase_key = os.environ.get("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_KEY environment variables.")

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }

    chunk_size = 300
    endpoint = f"{supabase_url.rstrip('/')}/rest/v1/tickets?on_conflict=unique_id"

    # Supabase needs every row in a batch to have the same fields, so rows with a ticket type
    # and rows without one go in separate batches. Rows without one (most Dojour sales) leave
    # the stored ticket type alone, so a VIP tag set by hand is kept.
    # Website rows also carry order_name / variant_id, so batch by the exact set of fields.
    groups = {}
    for t in tickets:
        groups.setdefault(frozenset(t), []).append(t)
    chunks = [g[i:i + chunk_size] for g in groups.values() for i in range(0, len(g), chunk_size)]
    include_ticket_type = True

    for chunk in chunks:
        if not include_ticket_type:
            chunk = [{k: v for k, v in t.items() if k != "ticket_type"} for t in chunk]
        resp = requests.post(endpoint, headers=headers, json=chunk, timeout=30)
        if resp.status_code not in [200, 201] and include_ticket_type and "ticket_type" in resp.text:
            # The ticket_type column hasn't been added in Supabase yet - sync without it.
            print("Note: Supabase has no ticket_type column yet; syncing without ticket types (no VIP badges).")
            include_ticket_type = False
            chunk = [{k: v for k, v in t.items() if k != "ticket_type"} for t in chunk]
            resp = requests.post(endpoint, headers=headers, json=chunk, timeout=30)
        if resp.status_code not in [200, 201]:
            print(f"Supabase upsert error ({resp.status_code}): {resp.text}")
            resp.raise_for_status()

    print(f"Successfully upserted {len(tickets)} records into Supabase.")


# The oldest website order the last Shopify read could see (set by fetch_shopify_tickets).
OLDEST_ORDER_SEEN = None


def _when(value):
    """A saved date as a datetime, or None if it is missing or unreadable."""
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def shows_to_purge(existing_rows: list, active_upcoming_tickets: list, sources_ok: bool,
                   oldest_order_seen: datetime | None = None) -> set:
    """Which (show_date, show_title) pairs to delete from the door database.

    A show goes once its date has passed. Before that, a show is also dropped when
    neither Shopify nor Dojour lists it any more (a cancelled or renamed show).

    Shows with Dojour buyers are never dropped that way (Sam, Nov 10 2026): Sisyphus
    is winding Dojour down, and if Dojour ever stops listing an event, the people who
    already bought there must still be on the door list. Their rows stay until the
    show has happened. Comps, added from the door app, are kept the same way.

    So are website buyers whose order is older than Shopify lets this script read
    (Dec 30 2026). Shopify only hands over the last 60 days of orders. Geoff Asmus &
    Tommy Brennan sold out on Oct 25-26, so by Dec 29 none of those orders were in
    the read, the show looked unlisted, and all three door lists were wiped the day
    before the first show. `oldest_order_seen` is the oldest order the read did
    return: a website row bought before that (or with no purchase date) says nothing
    about the show being gone, so its show stays until the show has happened.
    """
    active_show_keys = set(f"{t['show_date']} • {t['show_title']}" for t in active_upcoming_tickets)
    # Two days of slack, so an order right at the edge of the read is never dropped.
    seen_from = oldest_order_seen + timedelta(days=2) if oldest_order_seen else None
    for r in existing_rows:
        uid = str(r.get("unique_id") or "")
        keep = uid.startswith("comp_") or uid.startswith("dj_")
        if not keep and seen_from and uid.startswith("shopify_"):
            bought = _when(r.get("purchased_at"))
            keep = bought is None or bought < seen_from
        if keep:
            active_show_keys.add(f"{r.get('show_date') or ''} • {r.get('show_title') or ''}")
    remove = set()
    for r in existing_rows:
        s_date = r.get("show_date") or ""
        s_title = r.get("show_title") or ""
        if sources_ok and f"{s_date} • {s_title}" not in active_show_keys:
            remove.add((s_date, s_title))
            continue
        if is_past_event(parse_show_datetime(s_date)):
            remove.add((s_date, s_title))
    return remove


def cleanup_past_shows_from_supabase(active_upcoming_tickets: list, sources_ok: bool = True):
    """
    Purges any shows from Supabase that are not part of the active upcoming roster,
    or whose parsed date is in the past. This immediately eliminates past shows
    like Emma Dalenberg, Alex D, and any lingering 2027 test artifacts.
    """
    supabase_url = os.environ.get("SUPABASE_URL")
    supabase_key = os.environ.get("SUPABASE_KEY")
    if not supabase_url or not supabase_key:
        return

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
        "Content-Type": "application/json"
    }

    try:
        # Fetch every row (Supabase caps each request at 1000 rows, so page through)
        existing_rows = []
        page_size = 1000
        offset = 0
        while True:
            endpoint = (f"{supabase_url.rstrip('/')}/rest/v1/tickets"
                        f"?select=unique_id,show_date,show_title,purchased_at&order=unique_id&limit={page_size}&offset={offset}")
            resp = requests.get(endpoint, headers=headers, timeout=20)
            if resp.status_code != 200:
                print(f"Notice: could not read Supabase for cleanup ({resp.status_code}); skipping purge.")
                return
            page = resp.json() or []
            existing_rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

        shows_to_remove = shows_to_purge(existing_rows, active_upcoming_tickets, sources_ok,
                                         oldest_order_seen=OLDEST_ORDER_SEEN)

        if not shows_to_remove:
            print("Supabase door database is clean (no past shows detected).")
            return

        print(f"Purging {len(shows_to_remove)} past/stale shows from Supabase...")
        for s_date, s_title in shows_to_remove:
            query = f"show_date=eq.{requests.utils.quote(s_date)}&show_title=eq.{requests.utils.quote(s_title)}"
            del_url = f"{supabase_url.rstrip('/')}/rest/v1/tickets?{query}"
            del_resp = requests.delete(del_url, headers=headers, timeout=20)
            if del_resp.status_code in [200, 204]:
                print(f"  ✓ Purged past show: {s_date} • {s_title}")
    except Exception as e:
        print(f"Notice during past show cleanup: {e}")


# ==============================================================================
# 5. Main Execution
# ==============================================================================

def refresh_shopify_only():
    """Pull live website (Shopify) sales into Supabase and touch nothing else.

    Used right before an agent's on-demand report so its numbers are up to the
    minute. DoJour stays as of the daily sync (it is being phased out), and no
    purging runs, since only one source was loaded.
    """
    tickets = fetch_shopify_tickets()
    for t in tickets:
        t.pop("_sort_dt", None)
    if tickets:
        sync_to_supabase(tickets)
        refresh_sales_by_day()
    print(f"Live Shopify refresh: {len(tickets)} upcoming website tickets.")


def main():
    if "--shopify-only" in sys.argv:
        refresh_shopify_only()
        return
    print("Starting Sisyphus Ticket Consolidation to Supabase & Google Sheets...")
    shopify_tickets = []
    dojour_tickets = []
    sources_ok = True

    try:
        shopify_tickets = fetch_shopify_tickets()
    except Exception as e:
        sources_ok = False
        print(f"Shopify sync error: {e}")

    try:
        dojour_tickets = fetch_dojour_tickets()
    except Exception as e:
        sources_ok = False
        print(f"Dojour sync error: {e}")

    if not shopify_tickets or not dojour_tickets:
        # An empty source usually means an auth/API failure, not zero sales.
        sources_ok = False
        print("Warning: one ticket source returned nothing; only date-based purging will run.")

    all_tickets = shopify_tickets + dojour_tickets

    # Sort strictly chronologically
    max_future_dt = datetime.max.replace(tzinfo=CENTRAL_TZ)
    all_tickets.sort(key=lambda t: t.get("_sort_dt") or max_future_dt)

    for t in all_tickets:
        t.pop("_sort_dt", None)

    print(f"Consolidated upcoming total: {len(all_tickets)} tickets (strictly upcoming).")

    if all_tickets:
        sync_to_supabase(all_tickets)
        sync_to_google_sheets(all_tickets)
    else:
        print("No upcoming ticket records found.")

    # Purge any shows that have ended from Supabase
    cleanup_past_shows_from_supabase(all_tickets, sources_ok=sources_ok)
    refresh_sales_by_day()
    print("Database and Sheet sync complete!")


if __name__ == "__main__":
    main()