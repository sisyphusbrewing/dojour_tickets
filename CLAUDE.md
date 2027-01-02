# Sisyphus tickets & staff tools

Read this first. It is the map of this repo for any Claude working on it.

Sisyphus is a brewery and 90-seat comedy club in Minneapolis, owned by Sam
Harriman. The public website is a Shopify store (sisyphusbrewing.com). This
repo is everything around it: the scripts that keep ticket counts honest, the
staff web pages, and the scheduled jobs that email people.

## What lives where

- **Python scripts at the top level** do the work. Each one starts with a
  docstring saying what it does; read that before the code. They run as
  GitHub Actions, never on a server.
- **`.github/workflows/`** runs those scripts, on a schedule (cron, in UTC) or
  by hand (`workflow_dispatch`). Most only need `pip install requests`.
- **Folders with an `index.html`** (`staff/`, `manager/`,
  `exchange/`, `advance/`, `payouts/`, `css/`, `sign/`, `home/`, the comic
  game folders, ...) are static pages served by GitHub Pages at
  **https://staff.sisyphusbrewing.com/** (see `CNAME`). Merging to `main`
  publishes them. Shared styles and helpers: `staff.css`, `staff.js`.
- **`supabase/`** is the database (project `idsdwkubqnavkazlteis`):
  `migrations/` for tables and policies, `functions/` for Edge Functions.
  Apply migrations and deploy functions with the Supabase connector; committing
  a file here does not deploy it.
- **`theme/`** is a partial copy of Shopify theme files for reference and for
  building a duplicate theme. It is not the live site.
- **`tools/`** holds one-off diagnostics (read-only probes).
- **Website pages kept here:** `mic/shopify-page.html` (Open Mic page) and
  `pages/*.html` hold the text of Shopify pages (Online Store > Pages, not
  the theme). Merging a change pushes it live through `shopify_pages.py`
  (workflow "Shopify pages"). Edit the file, not the page in Shopify, or the
  next merge overwrites the edit. As of Nov 17 2026 the repo's Shopify app
  lacks the `read_content`/`write_content` scopes, so that workflow fails
  with ACCESS_DENIED; until Sam adds them, push the same text with the
  Shopify connector (`pageUpdate`) and check the live page matches the file.

## The ticket flow (the core of the repo)

Tickets sell in two places that share the same seats: Shopify (the website)
and Dojour. Counts always mean Shopify + Dojour together.

- `fetch_tickets.py` pulls sales from both into Supabase.
- `sync_inventory.py` mirrors Dojour sales into Shopify inventory so the
  website never oversells. Stock is capped at 90.
- `dojour_holds.py` blocks website-sold seats on Dojour with "Website Hold"
  reservations. Dojour's 90-seat cap is shared across a run's showtimes, so
  per-show blocking has to be done with holds.
- `daily_sync.yml` runs the sync every 4 hours.
- `maintain_shows.py` (same run) takes finished shows off the website. A
  class or workshop comes down too once it is over (Sam, Dec 9 2026: "The
  Stand up intro class shouldn't be showing up anymore"): a class showcase
  like any show, a multi-week class 8 weeks after its start day. Tag
  `no-auto-archive` keeps a listing up. The theme sorts the shows page by
  date itself and puts anything with no upcoming date last, so a finished
  listing left up looks like broken date sorting. Checks:
  `test_maintain_shows.py`.
- **The website fee is $4** since Nov 18 2026 (Sam OKed the preview): $3 to
  the host and feature as before, $1 to cover card processing. It is inside
  the price (all-in pricing). `ticket_fee.py` holds it; each show's product
  carries `custom.card_fee` and `custom.card_fee_since`, so settlements and
  swaps know which tickets were sold at the old $3. The $1 is never door or
  comic money. Advice Column stays at $3 (Sam's pick).

Dojour gotchas, learned the hard way:
- Dojour **rejects add-reservation calls made by scripts** ("You do not have
  permission"), from GitHub, the office PC and Sam's Mac alike, but accepts
  them through the dashboard in Sam's own signed-in Chrome. So
  `dojour_holds.py` only plans, and a Claude scheduled task ("Dojour seat
  top-up", 7:43 AM and 4:43 PM Central, since Nov 18 2026: Sam, "Dojour seat
  blocks are supposed to be automated") runs the plan and adds the holds in
  his Chrome. The 8:20 AM GitHub run emails Sam only if seats are still open
  (his Mac was asleep). Don't try to make a script imitate a browser. Reading from Dojour
  works from anywhere.
- Sam's own Dojour holds (rows with no buyer email, e.g. "Shopify Sales")
  are not sales. Leave them out of any sales or agent count; agents read every
  number as paid tickets.
- `DOJOUR_STATE` is a saved browser login (Playwright storage state);
  `login_setup.py` makes it.

## The staff site (staff home, top bar, schedule)

- **`staff/tools.js` is the one list of staff tools.** The staff home page
  draws its tiles from it and the top bar (`staff/nav.js`) draws its "All
  tools" menu from it. A new tool is one new entry there, with the lowest
  login that may open it. A tool that opens to more people on a set day
  takes `opens` (the day) and `early` (who may use it before then). No tool
  uses them now: the Clock was held back that way until Sam opened it to
  everyone on Nov 17 2026.
  A staff page gets the top bar with one line:
  `<script src="/staff/nav.js"></script>`. Don't put the bar on pages
  customers or comics see (exchange, payme, the Shopify embeds).
- **The staff home page is `staff/index.html`** (live since Nov 17 2026, Sam:
  "Let's launch the new staff portal and the scheduler"): tonight's show,
  your next shift, What's new, the tools, what's coming up. `staff/new.html`
  was its preview and now only forwards there. "Tonight" and "Coming up" put
  two lists together: the show calendar (`schedule_needs()`, the same one the
  Schedule reads, free nights included) and ticket totals
  (`staff_show_counts()`). A free night is a show night and reads "Free"
  (Sam, Nov 17 2026: "There is a show tonight - the free mic", when the page
  only knew shows that had sold a ticket). The shared door login isn't given
  the calendar, so it sees ticketed shows only. `exchange_ticket.py --refresh`
  keeps a showtime on the calendar for six hours after it starts, so tonight's
  show doesn't drop off the page in the middle of the show.
- **`staff/look.css` is the simpler look** (Sam, Nov 15 2026: "simple and
  easy for people to read and use"). A page uses it by loading it after
  `staff.css` and putting `class="look"` on its `<body>`. Build new staff
  pages on it: big plain text, plain headings, one box per list with thin
  lines between rows, one bright button per box. The staff home page and the
  Schedule use it; older tools move over one at a time, checked on a phone.
- **`schedule/`** is the staff schedule that replaces When I Work (Sam, Nov 14
  2026). The rules (who sees drafts, who can take a shift, who gets told)
  live in the database, in `supabase/migrations/20261115040000_staff_schedule.sql`;
  the page only shows and asks. Every change that affects someone writes a
  row to `schedule_outbox`; `schedule_notify.py` sends those by email or text,
  whichever that person picked. GitHub drops most runs of a job that is
  scheduled every few minutes here (it started "Schedule notices" 2 to 4
  times a day instead of 68), so that workflow is one long run that looks
  every two minutes and starts its own next run when it ends, with the
  schedule as a backup. Pages don't start it. If notices stop, start it once
  by hand (Actions > Schedule notices > Run workflow). It sends nothing
  between 1 and 8 AM Central. Check rule changes with
  `supabase/tests/staff_schedule/` before applying them.
- **Shifts on your phone's calendar** (staff asked, Nov 23 2026: "sync our
  schedule from the staff portal to our iCal or Google Calendar"). My settings
  on the Schedule gives each person a private link (`my_calendar_feed()`) to
  the Edge Function `schedule-calendar` (deployed with Verify JWT off), an
  .ics of their own posted shifts that Apple or Google Calendar subscribes to
  and keeps checking. "Make a new link" stops the old one. What it shows is
  `schedule_calendar()`, service key only. Rules in
  `supabase/migrations/20261123230000_schedule_calendar.sql`, checks in
  `supabase/tests/schedule_calendar/`.
- **The Schedule says how many people each day needs** (Sam, Nov 17 2026:
  "The scheduler should read the calendar for upcoming events and then say
  how many people we need to schedule because of it"). The calendar is
  `exchange_showtimes`, the website's upcoming showtimes (free nights are on
  it at $0), rewritten by the sync every four hours. `schedule_needs()` in
  `supabase/migrations/20261117200000_staffing_needs.sql` works out each
  day's number: people on while we're open, more for a ticketed show or a
  free event, counted from 90 minutes before, or from an hour before when
  it starts at 6 PM or earlier (Sam, Nov 17 2026: "When we have a 6pm show
  the bartender shifts should start at 5pm rather than 5:30"; the current
  `schedule_needs()` is in
  `supabase/migrations/20261117230000_early_show_start.sql`). Managers see "Needs 3 people, 1
  scheduled" on each day, can change the numbers in a box under the week, and
  can set one day by hand (a holiday, a private party). The starting numbers
  came from three months of When I Work clock-ins and are Sam's to change.
  Checks: `supabase/tests/staffing_needs/`.
- **The Schedule has a usual week**, the template a week is built from (Sam,
  Nov 17 2026: "Can we pull up when i work so you can see what our schedules
  were like before and we can use that as the template going forward?"). It
  is a short list of shifts by day of the week with who usually works each
  one, worked out from When I Work's old schedules and clock-ins. Managers
  tap "Fill the usual week" on the Schedule and those shifts land on the week
  on screen as drafts: days that are over, already have a shift, or are set
  by hand to nobody are left alone, and a shift is left open when its person
  has that day off. "Save this week as the usual week" (in the box under the
  week) replaces it; the old one is kept, marked replaced. The rows are
  people's names and hours, so they live only in the database
  (`usual_shifts`), never in this repo. Rules in
  `supabase/migrations/20261117290000_usual_week.sql`, checks in
  `supabase/tests/usual_week/`.
- **A staff login can be marked "builds the schedule"** (Sam, Nov 18 2026:
  one of the bartenders "wants to take over making the schedule"). A manager
  login opens far more than the Schedule (Payroll's hours and tips, the
  Manager page with the staff logins, booking, supply orders), so this is a
  mark on a staff login instead. On the Schedule that login does what a
  manager does: drafts, posting, the usual week, a day's number set by hand,
  names and who is on the schedule, and answering time off (never its own; a
  manager answers that one). It is told the schedule's news that managers
  are told, but not the time clock's. Everywhere else it is still a staff
  login, and the box of staffing numbers stays with managers. The mark is
  `staff_roles.builds_schedule`, set in the database on Sam's word; there is
  no button for it, and who carries it is not written in this repo.
  `can_schedule()` is the question the Schedule's rules ask now: a new
  version of one of the Schedule's functions should ask it, not
  `is_manager()`. Rules in
  `supabase/migrations/20261118060000_schedule_builder.sql`, checks in
  `supabase/tests/schedule_builder/`.
- **Days we're closed** (Sam, Nov 24 2026: "mark on employee schedule we
  will be closed Christmas Day and New Year's Day"). `staffing_days.closed`
  marks a holiday: it needs nobody, every staff login sees its note on the
  Schedule (and the staff home's Tonight box), a rule on `shifts` refuses any
  shift on it, and each person's phone calendar shows it as an all-day
  "Sisyphus: Closed for ..." day. Whoever builds the schedule ticks "We're
  closed this day" in a day's People needed box. Closed now: Thanksgiving,
  Christmas Day, New Year's Day. Rules in
  `supabase/migrations/20261124190000_closed_days.sql`, checks in
  `supabase/tests/closed_days/`.
- **The events@ calendar on the Schedule** (Sam, Nov 24 2026: "can we pull
  those events from the calendar?" ... "the google calendar for
  events@sisyphusbrewing.com"). That Google Calendar holds everything: the
  shows, and what the website never sells (private parties, rentals, groups).
  `venue_calendar.py` (workflow "Venue calendar", hourly) reads it through its
  secret iCal address, kept only in `venue_calendar_feed` (service key), and
  saves title, day and times (never descriptions or guests) to
  `venue_calendar`; holds ("HOLD ...", "Possible ...") are left off. Every
  staff login sees an event on its day unless the website sells a show by that
  name that day; one with a start time counts like a free event toward the
  day's number, and a shift on a phone calendar says what else is on. Rules in
  `supabase/migrations/20261124200000_venue_calendar.sql`, checks in
  `supabase/tests/venue_calendar/` and `test_venue_calendar.py`. If Google's
  secret address is reset, save the new one in `venue_calendar_feed`.
- **`clock/`** is the time clock (Sam, Nov 16 2026: "people enter their shifts
  tied to the scheduler" and "clock in and out via tap with their phones").
  All staff use it since Nov 17 2026 (Sam: "they will be tracking their tips
  on that page as well, no more go-tab for clocking in and out"). It
  replaces When I Work's time clock and the "Tip Tracker" Google Sheet: an
  NFC tag at the bar that clocks a phone in or out when the phone is held
  to it (Sam, Nov 17 2026: "I would rather do nfc tap for clock in and out vs
  QR code"; the page's one big button does the same for a phone that can't
  tap), the night's credit tips typed per shift, "My
  hours" for the two-week pay period (Monday to Sunday twice, counted from Mon
  Nov 2 2026), and a Payroll tab for managers with hours and tips per person,
  last name first, the way Sam types them into ADP. The rules live in
  `supabase/migrations/20261117060000_time_clock.sql`; the page only shows
  and asks. Nothing is ever deleted (a removed shift is flagged), paid hours
  and paid tips are locked, and only the owner marks a payroll submitted. The
  link on the bar's sticker carries a code kept in the database
  (`clock_settings`), never in this repo. A tap clocks in at once (undo for
  two minutes) and clocks out after a four-second "Not yet" wait; nothing
  happens by itself within two minutes of the last punch, so a double read
  can't undo it. Without the tag, the big button only works on the club
  wifi (Sam, Nov 17 2026: "People can also clock in and out on their phone
  but they have to be connected to our wifi to do so"): the database compares
  where the request came from with the club's network, which a manager sets
  once from the Payroll tab ("The club wifi") while standing in the club.
  Until that is set the rule is off. That rule is in
  `supabase/migrations/20261117210000_clock_wifi.sql`. Clocking in, by the
  tag or by the button, first walks the person through any "What's new"
  updates they haven't read, one at a time, and "Got it" on the last one
  clocks them in (Sam, Nov 17 2026: "they should have to click through the
  updates before they can clock in"). Only updates posted since Nov 17 2026
  count (and since the login was made, for a new hire). This one is the
  page's doing, not the database's, on purpose: if the updates can't be
  loaded or a "Got it" can't be saved, nobody is kept off the clock.
  Clocking out never waits on it. Its notices ride the schedule's
  outbox (kinds starting `clock_`). Check rule changes with
  `supabase/tests/time_clock/` before applying them.
- **The cash drawer is counted on the Clock page** (Sam, Nov 24 2026: count
  it "when the first person of the day clocks in" and "at the end of the
  night ... and we can compare later"). The bar started taking cash that day.
  GoTab keeps one cash account per register that never closes (its "Require
  Reconciliation After Day" setting is off: it greyed the Cash buttons
  whenever a day was left open), so never close those accounts in GoTab.
  The first clock-in of the day opens "Count the drawer" (it starts at $300,
  `cash_settings`), the last clock-out opens the closing count; "Later" is
  always allowed. Counts are never changed or deleted (`cash_counts`, a
  recount is a new row). `cash_gotab` holds what GoTab says came in as cash
  each day, and Payroll's "Cash drawer" fold shows the counts beside it. The
  one drawer is on the Taproom receipt printer. Rules in
  `supabase/migrations/20261124220000_cash_drawer.sql`, checks in
  `supabase/tests/cash_drawer/`.
- **`doorshift/`** is the "I worked the door" form (Sam, Nov 17 2026: "We
  need a seperate form where people can submit if they worked the door"). The
  people at the door are mostly comics, not on the time clock or the payroll,
  and have no login of their own, so the page needs none (like `payme/`) and
  has no staff top bar. They pick the night, leave a name and a Venmo
  username, and it lands on the pay sheet (`payouts/`, owner only) under
  "Asking to be paid", marked Door. The form asks for no amount and sends
  none: what a door shift pays is Sam's to type when he approves, and the
  sheet offers what the last door shift on it was paid. Keep pay rates out of
  this repo; it is public. One per night; the pay sheet never mixes a door
  shift up with a comic's pay for the same show. It has no
  table of its own: it uses `pay_request()` and `pay_shows()`, the same two
  database calls as `payme/`, and booking@ gets the same email
  (`pay_request_notify.py`, worded for a door shift). The Door page links to
  it.
- **`booking/`** is the Booking board (Sam, Nov 14 2026, built for Grace):
  every weekend at a glance, what each show still needs (contract, W-9, host,
  feature, advance, emails) and the booking requests waiting for an answer.
  Almost all of it is read from what we already keep (show nights, ticket
  counts, advances, the pay sheet, comic scores, tap-card pitches) through one
  database function, `booking_board()`. Its own tables are `booking_shows`
  (dates pencilled in, host/feature, boxes ticked by hand) and
  `booking_threads` (one row per conversation in the booking@ inbox).
  `booking_inbox.py` fills `booking_threads` every hour by reading booking@
  over IMAP, read-only; it never sends, labels or marks anything.
  Each show on the board also has **"Every show needs"** (Sam, Nov 18 2026:
  manager, openers, rider, the emails for video, ticket updates and the
  settlement, how they get paid, the artist has the advance; "This is just
  the start"). The list is `SHOW_NEEDS` in `booking/index.html`: a new line
  is one entry there. Typed answers live in `booking_shows.info`; lines
  something else knows (the advance, the weekly report's `show_agents`,
  where the video went) fill themselves in, and a gap is flagged from three
  weeks out. The ticket update email is `show_agents` itself, and an email
  for the video typed there is where `recording_mail.py` sends it.
- **The events@ inbox is read the same way** (Sam, Nov 17 2026: "We should
  probably do this for the events@ email as well"). events@ is where the
  public writes and nobody owns it, so things sit. `events_inbox.py` (workflow
  "Events inbox", hourly) reads it with the same read-only reader as
  `booking_inbox.py` and keeps one row per conversation in `events_threads`:
  what it is (a private event or group, a ticket problem, an accessibility
  question, a donation request, a comic who belongs in booking@, a sales
  pitch), the dates and headcount they mentioned, and whose turn it is.
  Managers only. It never sends, labels or marks anything either, and both
  readers print counts only.
  Rows hold the first two lines of an email. To answer someone properly, run
  "Events inbox" by hand with `full_keys` (the conversations' keys): their
  whole text lands in `events_thread_text`, service key only (Dec 28 2026).
  The one exception is `inbox_trash.py` (workflow "Inbox trash", by hand
  only): it moves conversations Claude names in events@ or booking@ to Trash,
  never a permanent delete, and refuses any conversation someone at
  Sisyphus wrote in (Sam, Nov 18 2026: "it would be nice to not have to
  deal with stuff that is obvious trash ... In all 3 inboxes"). Managers work the list on **`inbox/`** (the
  "Events inbox" tile): To answer, Waiting on them, Done, with Open in Gmail,
  Done and Later on each; sales pitches sit folded at the bottom. Lease and
  press emails (kinds `owner`, `press`) are the owner's alone: the database
  never hands them to a manager login. Checks: `supabase/tests/events_inbox/`.
- **Sam's personal Gmail is read the same way** (Sam, Dec 8 2026: "I need help
  with that inbox as well"). `personal_inbox.py` (workflow "Personal inbox",
  hourly) keeps one row per conversation in `personal_threads`: who wrote, the
  first lines, still in the inbox or not, whose turn it is. Run by hand it
  also archives, trashes or marks as spam (never a conversation Sam wrote in)
  or labels the conversations Claude names, and `sweep` takes Gmail's
  Promotions, Social and Forums tabs and Updates older than two weeks out of
  the inbox (archive only). It never sends or writes an email. This is
  Sam's own mail: both of its tables answer to the service key only (no
  staff or manager login), and the address lives in
  `personal_inbox_settings`, never in this repo. Checks:
  `test_personal_inbox.py`.
- **The ticketing@ box office inbox is read too** (Sam, Dec 23 2026: "Can you
  help handle the refund process automatically when the replies are coming
  back", after a snowstorm email told 45 ticket holders to reply for a refund
  and nobody could see the replies). `ticketing_inbox.py` (workflow "Ticketing
  inbox", hourly) keeps one row per conversation a customer wrote in, in
  `ticketing_threads` (service key only): who wrote, the first lines, whether
  they ask for a refund (`wants_refund`), whose turn it is. Read-only: it
  never answers, and a refund is still Sam's own click in Shopify. It signs
  in with the box office mailer's own `SMTP_USER`/`SMTP_PASS` unless
  `TICKETING_IMAP_PASS` is set. Counts only in the log. To email one show's
  ticket holders, run "Email a customer" once per address. Checks:
  `test_ticketing_inbox.py`.
- **The books are read from Wave** (Sam, Dec 9 2026: "I'm in Wave and I can
  make an app with an api"). `wave_books.py` (workflow "Wave books", daily)
  saves every account's balance for the day in `wave_accounts`; Wave's API
  gives accounts and balances, not transactions or reports, so a month's
  numbers are the difference between two days' rows. It only reads: `ask()`
  refuses anything but a query. Both tables answer to the service key only,
  and the script prints counts only. Checks: `test_wave_books.py`.
- **Store receipts are kept for the books** (Sam, Dec 9 2026: "amazon
  sometimes is personal and some are business - you can reference my e-mail
  for receipts"). `purchase_receipts.py` (workflow "Purchase receipts", daily)
  saves Amazon order emails from Sam's personal Gmail, read-only, into
  `purchase_receipts` (service key only), so a card charge in Wave can be
  matched to what was bought. A new store is one line in `STORES`. Counts
  only in the log. Checks: `test_purchase_receipts.py`.
- **The mic stories post themselves** (Sam, Dec 9 2026: "the Tuesday open mic
  list should get automatically posted to the Sisyphus Story", and the same
  for promoting the Thursday Showcase). `social/weekly-mics/mic_story.js`
  draws them: Tuesday is tonight's list as a set list taped to the stage
  floor (the host, the running order the website shows at 6:35 PM,
  first-timers marked; it asks for the 6:30 draw first in case no staff page
  was open), Thursday is the bar receipt with today's date and the night's host
  when one is saved on `/mic/hosts.html`. The workflow "Mic stories" (by hand
  only) puts the picture on the `mic-stories` release. No script can post to
  Instagram, so two Claude scheduled tasks ("Tuesday mic list story", Tuesdays
  6:36 PM Central, and "Thursday Showcase story", Thursdays 11:47 AM) start
  the workflow and post the picture as a story through Metricool. No list, or
  no showcase on the calendar that day, means no story. Checks:
  `test_mic_story.py`.
- **Show clips end on the Sisyphus tag** (Sam, Dec 14 2026: "maybe a fun
  Sisyphus animation at the end"). `social/clip-outro/outro.js` draws it: the
  logo's tilted band is the hill, the boulder rolls down on its own, the little
  man pushes it back up. Two finished 4-second files sit beside it (wide
  1920x1080 and reel 1080x1920); a clip cut from the show cameras gets one
  joined on the end.
- **Reorder buttons** sit at the top of `supplies/` (Sam, Nov 17 2026: "it
  would be nice to have buttons to order stuff like that, Pretzels"). Each is
  the usual order email to one vendor (pretzels Von Hanson's, jerky Ye Olde
  Butcher Shoppe, sodas and Liquid Death Capitol Beverage, syrups Sweet Haven,
  seltzer ABV, kombucha J's), kept in `supply_reorders`. A manager taps Order,
  ticks each kind in or out (each pretzel flavor, each soda) and changes
  counts with − and +, taps Send; `place_reorder()` writes `supply_orders` (only
  counts change, never items or addresses; the same order twice in three days
  asks first) and `supply_notify.py` emails it from ticketing@ with sam@ and
  booking@ copied, replies to Sam. Rules in
  `supabase/migrations/20261117220000_supply_reorders.sql`, checks in
  `supabase/tests/supply_reorders/`.
- **`safe/`** is "Say something", for reporting unsafe behavior (Sam, Nov 17
  2026: "Let's make some thing for the Green Room where people can tap or go
  to a website if they need to report unsafe behavior"). No login, name
  optional, no staff top bar. Opened by the NFC tag on the Green Room sign
  (`?via=tag`), its QR code (`?via=qr`) or the link. `safety_report()` saves
  it (`supabase/migrations/20261117270000_safety_reports.sql`; only the
  owner login and the service key can read reports) and `job-applied` kind
  `safety` starts `safety_notify.py`, which emails Sam (sam@), Grace
  (booking@) or both, the reporter's pick, so someone can report about
  either of them. The Booking board skips these emails. The page promises
  nothing about the phone is kept (no address, nothing saved on the phone):
  keep that true. The sign is made by `safe/make_sign.py`.
- **`gift/`** is the tap gift cards (Sam, Nov 17 2026: "I want to offer gift
  cards now with the NFC chip writing ability"; spent at the club only, not
  on the website, Sam's pick). Each blank NFC card carries one link,
  `/gift/?c=<32 random letters>`, written with NFC Tools. A guest's tap shows
  the balance only; any signed-in staff login can Take off and Put on (Sam,
  Nov 17 2026: staff sell cards at night on a phone kept at the bar, where
  Android Chrome reads each card into the open page), each can undo their
  own change for two minutes. The
  balance is the sum of `gift_card_moves`; nothing there is ever changed or
  deleted (a trigger refuses it), and a lost card is switched off with its
  money moved to another card. New cards count from No. 1 since the Dec 15
  2026 launch (Sam: "start going forward with gift card #1"); the thirteen
  made before it are No. 9001 to 9013 (two raffle prizes still live, eleven
  test cards switched off;
  `supabase/migrations/20261215234500_gift_cards_start_at_one.sql`). GoTab can't read the cards: staff ring the
  sale and the payment in GoTab and do the balance on the page. Minnesota
  gift cards can't expire or carry fees. Rules in
  `supabase/migrations/20261118000000_gift_cards.sql`, checks in
  `supabase/tests/gift_cards/`. **`station/`** is the Boulder, the touch
  screen at the front bar (Sam, Nov 18 2026): an ESP32 screen board with a
  PN532 reader (wired in serial mode; on I2C it clashes with the board's own
  chip) that makes a new card from a blank in one go (`gift_card_new()`,
  write, read back, lock, load) and does Add and Take off for any card.
  The number printed on a card's front is the card's number (Sam, Dec 15
  2026: "we should put that on the front going forward"): the station asks
  for it and `gift_card_new(number)` makes exactly that card, refusing a
  number already used; a card with none printed gets the lowest free number.
  Printed numbers start at 101. Rule in
  `supabase/migrations/20261216040000_gift_card_printed_number.sql`.
  PlatformIO; the club wifi goes in a gitignored `secrets.h`, and the
  station signs in with its own staff login typed on the screen.
- **`night/`** is "Your night", the guest's page, and the first piece of our
  own point of sale (Sam, Nov 18 2026: "let's focus on building our own
  system that we can switch over to" and "I want to focus on the customer
  experience from check-out, through arrival, to that first beer and knowing
  what is going on. Helping people get comfortable in a new space quickly is
  key"). One phone page: a blue box that says what is happening right now
  (doors in 40 minutes, doors are open, you're in, the show's on), the night
  in five steps with "You are here" on the guest's step, and the tap list.
  A guest with tickets can pick a first beer, one per ticket; it costs
  nothing to pick and is paid at the bar. **`firstround/`** is the bar's
  list: a pick moves to "Pour now" when the door checks its guest in. No
  login for guests and no staff top bar on `night/`: `?k=<key>` is a guest's
  own link, no key shows only tonight's show, "Find my tickets" (email and
  last name) gets a key, and `?preview=1` walks a made-up guest through the
  night and saves nothing. **Guests are not sent this page yet** and the
  First round tile is owner only; don't email the link, put it on a tag or
  open the tile to staff until Sam says so. The words on the page are a
  first pass for Sam to change. Doors are taken as 30 minutes before
  showtime (the website's FAQ); a second show of the night never promises a
  door time. Rules in `supabase/migrations/20261119030000_guest_night.sql`,
  checks in `supabase/tests/guest_night/`. The bartender's register (tabs,
  payments, our own card reader) is the next piece, not built here.
- **`backup/`** is the nightly backup on the office PC (Sam, Nov 18 2026:
  "Can we use my PC currently as a back up?", until a NAS arrives). restic
  snapshots of the recordings, OBS and Companion settings, this repo and a
  dump of the database (read-only login `backup_reader`, Sam OKed Nov 18
  2026), 3:15 AM, in `C:\SisyphusBackup\restic` until the PC's 2 TB second
  drive gets a partition (needs one admin click at the PC). The task runs
  `run-backup.ps1`, which pulls `nightly.ps1` and `heartbeat.ps1` from main
  first. The same snapshots are copied to the NAS each night (found by its
  name, `sisyphus.lan`, because its address moves; a missing NAS is reported
  once and then weekly, not daily), and the NAS
  keeps the long history (14 nights, 8 weeks, 12 months); once that copy has
  worked the PC's own store keeps only 3 nights, because it sits on the same
  disk as the videos and that disk filled up on Dec 5 2026. The PC checks in every 10
  minutes (`device_heartbeat()`, which also puts its power settings back to
  never sleep) and `schedule_notify.py` emails Sam when it goes quiet for 30
  minutes, comes back, or a backup fails or is missed. Rules in
  `supabase/migrations/20261119040000_device_heartbeats.sql`. The restic
  password, the database password and the check-in code live only on the PC.
- **Printed checks for comics** (Sam, Nov 18 2026: "Need secure checks for
  printing at the taproom for comedians, can only work on my approval"; he
  picked a printed signature). On the pay sheet (`payouts/`), a line paid by
  Check gets "Print check"; the Checks tab is the register. Only the owner
  login approves (`check_approve()`); a trigger refuses any other way to
  approve, even with the service key. The office PC (`backup/checks/`,
  installed once at the PC by `setup-checks.ps1`, never auto-updated) prints
  approved checks every minute on its own small Brother (MICR toner, so the
  office Brother keeps normal toner; Sam prints a lot) and blank check stock, marks the
  line paid, and keeps a positive-pay file. The routing and account numbers
  and Sam's signature live only on that PC (Windows-encrypted), never in the
  database or this repo. Nothing is deleted; a voided number is never reused;
  every step is in `check_events`. `schedule_notify.py` emails Sam when a
  check waits for him, prints, fails or sticks. Rules in
  `supabase/migrations/20261119060000_comic_checks.sql`, checks in
  `supabase/tests/comic_checks/`.
- **Walk-on songs** (Sam, Nov 19 2026: "Before a show we should let comics pick
  a walk up song and we can integrate that into the deck"; he picked Spotify
  Premium on the office PC). Host, feature and headliner each pick on
  **`walkon/`** (`?s=<token>`, no login, no staff top bar; one link per run,
  copied from the Booking board's "Walk-on songs" line), and the headliner
  can also pick on the advance trip's last stop. Both use `walkon/song.js`
  (Apple's public song search, a 30-second listen, a start point). The song
  belongs to the comic and carries over to their next show. On show night
  the office PC helper `av/walkon/walkon.py` (port 8793, set up by
  `av/walkon/setup.ps1`, Spotify's key only in `%USERPROFILE%\.sisyphus\spotify.json`)
  reads `walkon_tonight()` and plays each song on the PC's Spotify; the deck's
  SHOW screen has WALK-ON and AFTER where the open mic's ON NOW and UP NEXT
  sit (open mic nights keep those). Rules in
  `supabase/migrations/20261119230000_walkon_songs.sql`, checks in
  `supabase/tests/walkon/` and `test_walkon.py`.
- **Show recordings** are cut on the office PC at 4 AM by
  `av/recordings/split_and_share.py` (one clip per comic, uploaded to Drive,
  a row each in `recordings`); `recording_mail.py` emails the links at 9 AM.
  Each clip's sound is brought up to a normal listening level as it is cut
  (Sam, Dec 28 2026: Jake Silberman's set "was hard to hear"; `LEVEL_SOUND`
  in the script, about -16 LUFS, picture untouched; `--no-level` turns it off).
  Videos stay on Google Drive for two weeks, then the job moves them to the
  NAS (`\\sisyphus.lan\sisyphus\recordings`), copy checked before anything
  leaves Drive (Sam, Dec 5 2026: "2 weeks on Drive, archive on the NAS"; 60
  days never fit in Drive). The comic's email gives the same date.
  The same job clears the PC a week later: the raw recordings, the clips, and
  the backup cameras' own files (any folder in Videos whose name ends in
  "backup"; Sam, Dec 5 2026: "We need to clean up the video files once we are
  done with them"). It won't cut a show without about twice its size free.
  The Task Scheduler task runs the plain local file
  `av/recordings/run-recordings.ps1`, which pulls the newest script and runs
  it. **A scheduled task on the office PC must only ever run a local file
  (`powershell -File ...`).** On Nov 20 2026 Microsoft Defender judged the
  old task, one hidden PowerShell line that downloaded the script from GitHub
  and ran it, to be malware and blocked it; nothing was cut that night and
  nothing said so. When a task there silently does nothing, read Defender's
  log first. Don't add Defender exclusions. The backup does the same:
  its task runs `backup/run-backup.ps1` (Nov 20 2026).
- **OBS starts through `av/obs/start-obs.ps1`** on the office PC (Dec 25 2026).
  After a power cut OBS used to stop on its "OBS Studio Crash Detected" box
  until someone clicked, so nothing could record (Nov 30 and Dec 25 2026). The
  PC's Startup shortcut runs this local file, which clears OBS's leftover
  "was running" markers and then starts it; it does nothing if OBS is already
  running. Copied to the PC by hand. The same power cut moved the cameras' and
  the front bar dock's addresses: they need reserved addresses on the router.
- **The showroom's gimbal cameras** (two OBSBOT Tail 2s since Nov 30 2026: the
  stage camera and the crowd camera behind the stage). `av/showcam/showcam.py`
  runs by hand on the office PC: `find` lists them, `add` sets OBS up for the
  crowd camera (input "Crowd cam", scene "Crowd cam backup" recording to its
  own folder, copied from the stage camera's setup), `repoint` fixes OBS after
  an address moved. It knows the cameras by serial number (kept on the PC in
  `.sisyphus\showcams.json`) and changes nothing while OBS records. The deck
  aims each camera by address (`CAMERA_URL`, `CROWD_CAMERA_URL` in
  `build_companion_config.py`), so the cameras need reserved addresses on the
  router. Checks: `test_showcam.py`.
  A restarted stage camera wakes up facing the pillar and OBS keeps its last
  picture, still saying "playing" (Sam, Dec 30 and 31 2026: "one of the
  cameras is pointed at the pillar?"; the 7 PM backup file was one still).
  `av/showcam/stage_watch.py` looks once a minute: off its saved shot twice
  running, it recalls preset 0, even mid-show; a frozen picture is reopened by
  writing the OBS source's own settings back (OBS's "restart" does nothing),
  never while OBS records. It can't power the camera off and on. Kept up by
  the local `run-stage-watch.ps1` (task "Sisyphus stage camera", on since Jan 1
  2027, Sam's yes; the files are copied to the PC by hand, not auto-updated).
  The camera also drifts with no restart (15 degrees, Jan 1 2027, cause
  unknown); the watcher fixes that too. Proven on a real restart Jan 1 2027:
  picture and aim both back within about 2.5 minutes.
  Log: `.sisyphus\stage-watch.log`. Checks: `test_stage_watch.py`.
- **The stage clock and its green room twin** (`timer/`). The comic's clock
  counts up from 0:00 and follows the deck's TIMER keys through one database
  row (`stage_timer`): a web page (`timer/`) and an LED panel on the stage
  (`timer/led/`, a small board that loads its own code from this site, so
  merging a change to `code.py` updates and restarts it while no set is
  running). The green room has the same clock (Sam, Dec 6 2026: "We need a
  clock in the green room that matches the stage stuff"): a wall clock in blue
  while nobody is on stage, the stage clock the moment a set starts. It is the
  same code with one setting: `timer/?room=green` for a screen (no buttons, the
  green room only watches), `CLOCK_ROOM = "green"` in `settings.toml` for a
  second LED panel. Both panels run the one `code.py`, so a mistake there
  breaks the stage clock too: run `test_stage_clock.py` first. The green room
  clock's SNOOZE bar puts tonight's show up in lights (Sam, Dec 30 2026: "a
  mode that's special for the show or headliner that night"): the name and
  showtimes come from the website's calendar through `clock_tonight()`
  (`supabase/migrations/20261231020000_clock_tonight.sql`, public facts only),
  and a night with no show gets Kevin as before. `timer/led/preview.py` draws
  the panel as a GIF, to show Sam a change before the clocks load it.
- **Green room lights** (Sam, Dec 1 2026: "Govee lights are all in the green
  room" and "Let's come up with a variety of scenes"). Five Govee bulbs and a
  floor lamp, on the same Govee cloud API as the taproom bulbs. The scenes are
  `GREEN_ROOM_SCENES` in `av/companion/build_companion_config.py`: a new scene
  is one entry there and one key on `green_room_page()`. On the deck: LIGHTS >
  GREEN ROOM. PRE-SHOW on HOME sets WARM UP and ALL OFF turns the room off;
  starting and ending a show leave the comics' pick alone. SEXY is a joke
  key on purpose (Sam, Dec 2 2026: "warning warning pervert alert"): red for a
  moment, an alarm flash, then plain bright white. It does nothing while the
  show look is on (Sam: it "doesn't work during shows"). Checks:
  `test_deck_green_room.py`.
- **The front taproom's two wall dimmers** (Sam, Dec 25 2026: Lutron Caseta, on the
  same bridge and office PC helper as the comedy room's house lights, under the
  names `taptables` and `taptrack`). "Taproom Tables" feeds Govee bulbs, so the
  deck holds it at 100% whenever the bar lights are asked for and never turns
  it off: a Govee bulb on a dimmed or dead circuit falls off the wifi and comes
  back bright white. "Taproom Track lighting" is ordinary track lights, and
  they follow the sun (Sam: "It's better to dim as the sun goes down" and they
  "come up 30 mins before we open each day"): `av/house-lights/track_sun.py`
  runs on the office PC (task "Sisyphus track lights" runs the local
  `run-track-sun.ps1`), on 30 minutes before opening at 100%, fading to 30%
  from 45 minutes before sunset to 30 after. The two numbers are at its top
  and are Sam's to change. Opening hours and closed days are the Schedule's
  own (`taproom_hours()`, `supabase/migrations/20261226010000_taproom_hours.sql`).
  It never turns them off: ALL OFF, BAR LIGHTS OFF and CLOSE UP do, and BAR
  LIGHTS ON or DAYTIME bring them back. PRE-SHOW and START SHOW leave them
  alone. The helper itself (`sisyphus-av\house-lights\server.js`) lives only on
  the PC. Checks: `test_track_sun.py`.
- **Barrel room and check-in table lights** (Sam, Dec 3 2026). Three Govee
  bulbs in the barrel room ("warm but dim") and a light bar on the check-in
  table in the hallway. No keys of their own: DAYTIME and PRE-SHOW on HOME
  set them and ALL OFF turns them off (`side_rooms()` in
  `build_companion_config.py`). Sam's office lights are on the same Govee
  account and are left off the deck on purpose. Checks:
  `test_deck_side_rooms.py`.
- **The front bar's own deck** (Sam, Dec 7 2026: "I want to get another
  stream deck for the front bar ... it would just run lights and other basic
  functions for the bar"). A Stream Deck Neo on an Elgato Network Dock (one
  PoE Ethernet cable, no computer), connected in Companion on Dec 13 2026 as
  "Front bar Neo" and kept to its own two pages. It
  lives on its own page, `front_bar_page()` in `build_companion_config.py`:
  BAR LIGHTS ON, DIM and OFF, PRINT MENUS, REFRESH TV MENU, tonight's guest
  count, and CLOSE UP (asks first; turns off the front bar bulbs and the
  storage closet only, `front_off()`). No key there may touch the comedy
  show: not the showroom, stage, hallway, green room, candles, recording or
  the comic's clock (Sam, Dec 16 2026: "The front bar stream deck shouldn't
  be able to do stuff to the comedy show"). Every deck load gives Companion's
  pages new ids, which dropped the Neo back onto HOME until Dec 21 2026; the
  loader (`av/companion/import-config.ps1`, `$lockedSurfaces` at its top) now
  puts it back on its two pages after each load and fails if that didn't
  stick. Checks: `test_deck_front_bar.py`.
- **`dial/`** is Dial a Mood, the wall dial by the green room door (Sam, Dec
  2 2026: "an old school push button type mood setting thing ... rotary style
  would be cool"). A 12-click knob and a SET button on a small ESP32 board
  (PlatformIO, wifi in a gitignored `secrets.h`). It keeps no scenes: each
  click presses that mood's key on the deck's GREEN ROOM page through
  Companion, so move a key there and `dial/src/moods.h` has to follow
  (`test_dial.py` fails until it does). Not built yet as of Dec 2 2026.
- **Wyze cameras** (Sam, Nov 20 2026: "Do Wyze cams integrate?" ... "Yeah set
  that up"). `av/cams/setup.ps1` installs go2rtc on the office PC (one Windows
  program, no Docker; it talks to the cameras directly on the club network).
  Sam adds his Wyze login and API key on go2rtc's own page on that PC; they
  stay in `%USERPROFILE%\.sisyphus\go2rtc.yaml`, which Claude never opens.
  Everything listens on 127.0.0.1 only, so nothing reaches either Wi-Fi. The
  task "Sisyphus cameras" runs the local `run-cams.ps1`, which keeps it up.
  Uses: OBS Media Source `rtsp://127.0.0.1:8554/<name>`, and
  `still.ps1 -Cam <name>` (or `-All`) for a picture in
  `sisyphus-av\cams\stills\`, e.g. to check the taproom lights after a look.
  Wyze OG and Pan v4 cameras don't work with it.
- **PRE-SHOW starts the music** (Sam, Dec 15 2026: "As part of the preshow on
  the stream deck it should make sure music is playing"). The comedy room's
  music is Spotify on the office PC, out through Windows' default sound output
  "OUT 3-4 (BEHRINGER X-AIR)" into the mixer's MUSIC channel. The room went
  silent three ways in a month: Windows moved the output to a new device (the
  desk's TESmart switch on Dec 12 2026, the NVIDIA output after a power-off on
  Nov 30), and on Dec 15 Spotify was playing on another Spotify device ("Web
  Player (Chrome)"), so nothing left the PC. PRE-SHOW runs the PC's local file
  `C:\Users\Sam\sisyphus-av\music\start-music.ps1` (kept here as
  `av/music/start-music.ps1`, with `keep-music-output.ps1` beside it): output
  back on the mixer, Spotify opened if closed, told to play if paused (a real
  play, never the play/pause key, so a second press can't pause it), then it
  listens for sound at the mixer output and, if there is none, picks "This
  computer" in Spotify's device list, then reopens Spotify once. The deck
  un-mutes MUSIC and fades it back if it was still out from a show. What it
  did is in `music\start-music.log` on the PC. The files are copied to the PC
  by hand (not auto-updated); nothing runs `keep-music-output.ps1` every
  minute, whatever its header says, unless Sam OKs that task. Checks:
  `test_deck_music.py`.
- **Hubspace lights** (Sam, Nov 20 2026): the LED string light over the sink
  area is Hubspace (Home Depot), not Govee, and has no official API. The
  office PC runs `av/hubspace/hubspace.py` (127.0.0.1:8794, started at logon
  by the "Sisyphus Hubspace helper" task running the local
  `run-hubspace.ps1`), which uses Hubspace's cloud through `aioafero`. Sam's
  login lives only in Windows Credential Locker ("sisyphus-hubspace"); he
  stores it himself with `set-login.ps1`. The deck's looks call
  `/set?name=Comedy&...` (`SINK_LOOK` in `build_companion_config.py`).
- **`home/`** is Sam's home wall board (the Apolosign, not a staff page). Its
  "Our house" part (Sam, Nov 22 2026) is house projects, goals and ideas Sam
  and Lindsey keep together on the phone page `home/projects/` (no login: a
  link key kept only in `home_boards`). Projects are steps in order; the wall
  shows each as a trail of stones. Rules in
  `supabase/migrations/20261122230000_home_projects.sql`, checks in
  `supabase/tests/home_projects/`.
  **`home/kitchen/`** is the kitchen display, the Google Nest Hub in Sam and
  Lindsey's kitchen (Sam, Nov 22 2026: "Lindsey wants more control over what
  shows up"): clock, weather, a big note, the family calendar, the kitchen
  list, Our house and (off at first) Sisyphus shows. It reads with the wall
  board's key; Lindsey changes it from `home/kitchen/phone/?k=<edit key>`.
  A Nest Hub can't open a web page by itself, so Sam's Mac puts it there by
  casting (a launchd job, `home/kitchen/cast/`), only when the Hub is idle.
  Rules in `supabase/migrations/20261123030000_home_kitchen.sql`, checks in
  `supabase/tests/home_kitchen/`.
- **`help/`** is Help (Sam, Nov 24 2026: "one that allows Staff to have that
  resource", and ways for Grace and staff to reach him directly). Ask: a chat
  helper, the Edge Function `staff-help`, that answers only from the staff
  handbook. The handbook lives in the database (`help_handbook`, one row per
  section with the lowest login that may read it), never in this repo, since
  the repo is public; its source text is kept in project files
  (`staff-help/handbook.md`). The helper has no tools: it can't see money,
  inboxes or anyone's details. Tell Sam: an idea, something needed from Sam
  (with a date), something broken, or an FYI (ideas and FYIs can go without a
  name); `schedule_notify.py` emails sam@ and Sam answers on the page's
  "Sam's list" (owner only), which tells the sender the way they picked on
  the Schedule. Nothing is kept on the phone. Rules in
  `supabase/migrations/20261124060000_staff_help.sql`, checks in
  `supabase/tests/staff_help/`.
- **A comic's own ad pixel** (Sam, Dec 15 2026, for Steve Gillespie's The
  Dose) goes in as a Shopify custom pixel (admin > Settings > Customer
  events), never in the theme: theme code can't run on checkout, so it could
  never report a sale. `pixels/` keeps a copy of each one's code; Shopify
  can't load it from a file, so paste a change there too. Each reports only
  its own show (page view, add to cart, checkout, purchase), loads nothing on
  any other page, and carries a stop date the morning after the last show
  (Sam: "take Steve's Pixel off of our site after his event is done"). Then
  delete it in Shopify.
- The door page (`index.html`) keeps working with no internet (Nov 18 2026):
  it saves tonight's lists on the phone, queues check-ins and sends them when
  the connection is back; `door-sw.js` keeps the page opening offline.
- This repo is public, so are its Actions logs. Scripts must not print staff
  names, email addresses, phone numbers or message text.

## Secrets

Workflows read secrets from GitHub Actions: `SHOPIFY_STORE`,
`SHOPIFY_CLIENT_ID`, `SHOPIFY_CLIENT_SECRET` (or `SHOPIFY_ACCESS_TOKEN`),
`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SMTP_HOST/PORT/USER/PASS`,
`FROM_EMAIL`, `DOJOUR_STATE`, `BOOKING_IMAP_PASS` (an app password for the
booking@ inbox, read by `booking_inbox.py`), `EVENTS_IMAP_PASS` (the same for
events@, read by `events_inbox.py`), `PERSONAL_IMAP_PASS` (the same for Sam's
personal Gmail, read by `personal_inbox.py`), `WAVE_API_TOKEN` (Wave's key, read
by `wave_books.py`), and (for schedule texts, once set
up) `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM`. Never print or commit their values.
`service_account.json` and `state.json` are gitignored for that reason.

## How to work here

1. **Find the real cause before fixing anything.** Read the failing
   workflow's log, the script, and the live data (Supabase, Shopify, the
   page itself) first. Don't guess and don't hand Sam trial-and-error steps.
   One fix per cause.
2. **Prove it works before saying it's done.** Run the tests, run the script
   in dry-run mode if it has one, open the page in Playwright on desktop and
   phone width, or query the data that should have changed. Say what you
   checked. "Should work" is not done.
3. **Tests:** `python -m unittest test_exchange_ticket test_settlement_draft test_sync_inventory test_dojour_refund test_split_and_share test_advance_auto test_voice_notes test_sales_by_day test_door_list_keep test_agent_reports test_dojour_holds test_door_count test_deck_music test_deck_lineup test_deck_recording test_deck_green_room test_deck_side_rooms test_deck_candles test_deck_front_bar test_deck_mics test_dial test_schedule_notify test_booking_inbox test_events_inbox test_shopify_pages test_pay_request_notify test_supply_orders test_safety_notify test_comic_ads_refresh test_inbox_trash test_personal_inbox test_recording_mail test_ticket_fee test_walkon test_venue_calendar test_showcam test_stage_watch test_stage_clock test_sign_handoff test_wave_books test_purchase_receipts test_maintain_shows test_mic_story test_track_sun test_ticketing_inbox`
   (`pip install requests icalendar recurring-ical-events` first).
   They also run on every pull request. Tests must not depend on today's date;
   build show dates relative to now. Never skip or delete a test to go green.
   Money math, ticket counts and anything that emails customers deserve a test.
4. **Pull requests:** work on a branch, open a PR, and merge it yourself once
   checks pass. Sam does not merge.
5. **Staff-facing change** (new page, new button, new process)? Add a row to
   the `staff_updates` table so staff see it in "What's new" on `/staff/`, and
   add a tile to the staff hub for any new tool.
6. **The live Shopify theme is off limits** to direct edits. Duplicate the
   live theme, edit the copy, check it, and give Sam a preview link and the
   theme name to publish.
7. **Never email or message anyone outside Sisyphus** from a new script
   unless Sam asked for it. Scheduled emails go to booking@ or to the person
   they're about.

## Design work: use Impeccable

Sam, Dec 9 2026: "I would like to use impecable.style in this project".
Impeccable (impeccable.style, by Paul Bakaus, Apache 2.0) is a design skill
for Claude, kept in this repo at `.claude/skills/impeccable/` (version 4.13.1)
so every thread has it.

- **Use it for anything people look at:** a staff page, a guest or comic page,
  a copy of the Shopify theme, a poster, an ad, a sign. Call it as
  `/impeccable` (for example `/impeccable critique staff/index.html`,
  `/impeccable polish`, `/impeccable audit`), or, if the skill isn't listed,
  read `.claude/skills/impeccable/SKILL.md` and follow it.
- **The brand comes first.** `PRODUCT.md` at the top of the repo is what the
  skill reads about Sisyphus: who uses each page, the colors (slate blue
  `#4A6C86`, charcoal `#393636`, gray `#918F90`, white), the tilted blue band
  headings, the hop and barrel badge that stays, Sam's voice. The skill's own
  rule is "the brief wins", so it improves a page inside those rules. It never
  swaps the palette, the logo or the look of the staff pages (`staff/look.css`)
  on its own taste. A new look is Sam's call, shown to him first.
- **Before calling UI work done**, run its checker once over what changed:
  `.claude/skills/impeccable/scripts/impeccable detect --json --changed`.
  Fix what is real (text too faint to read, things running off a phone
  screen) and say what you left and why. This is on top of opening the page
  in Playwright at phone and desktop width, not instead of it.
- Its automatic checks after every edit (hooks) are off on purpose
  (`.impeccable/config.json`): most threads here touch scripts, not pages.
  The first run in a new session downloads the checker from Impeccable's
  GitHub releases and checks it against `scripts/engine-checksums.txt`.
- To update: copy `.claude/skills/impeccable/` and `.claude/agents/impeccable-*.md`
  again from github.com/pbakaus/impeccable (its `.claude/` folder) in a pull
  request. Don't edit the skill's files by hand.

## Style

Code comments and emails are plain English for a non-programmer owner: say
what the thing does and why, with the date and "(Sam, <date>)" when it records
one of Sam's decisions. Keep scripts self-contained and dependency-light.
Times in workflows are UTC; note the Central time in a comment.
