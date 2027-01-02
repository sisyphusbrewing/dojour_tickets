#!/usr/bin/env python3
"""Build the Sisyphus showroom Stream Deck + config for Bitfocus Companion.

Edit the PAGES section below, run this script, commit the file it writes
(sisyphus-deck.companionconfig), and merge. Then load it on the office PC with no
clicks: import-config.ps1 (next to this file) backs Companion up, pulls the deck from
main, swaps in only the buttons and checks the result. Add -DryRun to preview.

    python3 build_companion_config.py

How the deck works since Nov 12 2026 (Sam: "it needs to be intuitive"; staff found the old
nine pages behind one NEXT PAGE key hard to use):

  * Two screens for a whole night, and the deck moves between them by itself.
    HOME is where it sits all day: the four room looks in the order of a night
    (DAYTIME, PRE-SHOW, START SHOW, ALL OFF) and the bar keys. START SHOW brings up the
    SHOW screen (comic clock, wrap it up, end show); END SHOW asks "are you sure?" and
    then brings HOME back.
  * The four knobs are the same four things on both screens: MIC, MUSIC, LIGHTS, CLOCK.
    Turn = more or less. Push = that thing on or off (mic, play/pause, lights, clock
    start/stop). Tap the touch screen above a knob = that thing's extra choices, with BACK
    always top-left.
  * Nothing to hold down. Recording follows the SHOW look: START SHOW starts it, every
    other look stops it. HOME also has START RECORDING for a show that doesn't use our
    lights (Sam, Dec 9 2026): it starts the recording and changes nothing else. (On Nov 12 the old "tap to start, hold 3 s to
    stop" key got five taps that did nothing, so it looked broken, and a tap after the stop
    started a second file.) Starting it also puts OBS on the scene that has the room's
    sound (Nov 20 2026), so a show can't record silent because OBS was left on another scene.
  * The comic clock just starts (START CLOCK or push the CLOCK knob). The knob sets the
    set length, before or during the set.

Buttons are written in Companion's older plain "button" style on purpose: Companion
converts them to its current layered format on import, so this script does not have to
track that much more verbose layout.

Stream Deck + grid in Companion (4 columns):
    row 0, row 1  the 8 keys (120 x 120)
    row 2         the touch screen, one 200 x 100 tile above each knob. Tap = press actions.
    row 3         the 4 knobs (turn = rotate actions, push = press actions; no screen)
"""

import json
import pathlib
from urllib.parse import quote

OUT = pathlib.Path(__file__).with_name("sisyphus-deck.companionconfig")

# Connections the buttons use. On import, map XAIR to your existing X-Air
# connection; let Companion create HTTP as a new connection.
XAIR = "xair"
HTTP = "http"
OBS = "obs"
# Hallway Govee bulbs (R14C0 Smart Edison, no LAN Control), driven through Govee's cloud
# API. The API key is not in this file: it lives in a Companion custom variable named
# govee_key (Variables > Custom Variables), which the request header reads.
GOVEE_URL = "https://openapi.api.govee.com/router/api/v1/device/control"
HALL_BULBS = {
    "Hallway 1": "20:48:B0:A6:04:30:E2:FC",
    "Hallway 2": "E0:49:B0:A6:04:30:C2:68",
    "Middle hallway": "02:AF:B0:A6:04:33:26:CC",
}
# Front taproom Govee bulbs (Sam added them Nov 19 2026), as (sku, device id). Same cloud API and key.
TAPROOM_BULBS = {
    # Entryway 1 is the first bulb you see coming in (Sam, Nov 19 2026). It and Bar 4 still carry the
    # app's default name "Govee Edison Bulb"; Entryway 2 is named just "Entryway" in the app.
    "Entryway 1": ("H14C0", "02:B0:7C:E8:B1:25:64:58"),
    "Entryway 2": ("R14C0", "07:CC:B0:A6:04:33:69:DC"),
    "Ordering 1": ("H14C0", "02:F3:7C:E8:B1:24:C3:84"),
    "Ordering 2": ("H14C0", "02:AC:7C:E8:B1:3D:27:F0"),
    "Bar 1": ("H14C0", "02:AF:7C:E8:B1:3B:2C:9C"),
    "Bar 2": ("H14C0", "02:A8:7C:E8:B1:1E:3E:6C"),
    "Bar 3": ("H14C0", "04:C7:7C:E8:B1:26:60:38"),
    "Bar 4": ("H14C0", "06:60:7C:E8:B1:21:17:BC"),
    # 12 more over the rest of the front taproom (Sam added them Nov 20 2026 and named each spot
    # while we turned them green one at a time).
    "Row 1": ("H14C0", "02:AE:7C:E8:B1:3D:17:3C"),
    "Row 2": ("H14C0", "02:AF:68:EE:8F:16:B9:38"),
    "Row 3": ("H14C0", "03:2D:7C:E8:B1:3C:77:E8"),
    "Row 4": ("H14C0", "03:61:7C:E8:B1:1D:ED:70"),
    "Row 5": ("H14C0", "03:7A:7C:E8:B1:25:89:C8"),
    "Row 6": ("H14C0", "04:BB:7C:E8:B1:25:AF:40"),
    "Taproom table 1": ("H14C0", "06:05:7C:E8:B1:26:AD:74"),
    "Taproom table 2": ("H14C0", "1C:93:7C:E8:B1:3B:34:48"),
    "Taproom table 3": ("H14C0", "1B:45:7C:E8:B1:3C:66:40"),
    "Pinball 1": ("H14C0", "02:A7:7C:E8:B1:3C:34:64"),
    "Pinball 2": ("H14C0", "04:49:7C:E8:B1:3C:07:4C"),
    "Shuffleboard 3": ("H14C0", "04:01:7C:E8:B1:20:A8:70"),
    # Four more (Sam, Dec 14 2026: "The new taproom and booth lights will be part of the front
    # lighting scheme"). The table's name skips 4 and 5 because that is what Sam called it.
    "Taproom table 6": ("H14C0", "02:ED:7C:E8:B1:26:F3:AC"),
    "Hallway Booth": ("H14C0", "04:85:7C:E8:B1:25:70:B8"),
    "Middle Booth": ("H14C0", "02:FD:68:EE:8F:12:52:6C"),
    "Window Booth": ("H14C0", "02:EB:68:EE:8F:14:C6:68"),
}
# The taproom look (Sam, Nov 19 2026). Blue is our color and the room already has blue LEDs, so
# the bulbs are warm against it: Bar 1-4 "a dim like edison bulb light" (the bulbs' white stops at
# 2700K, so the warmer filament glow is a colour), Ordering 1-2 "a brighter orange", Entryway 1
# (the first thing people see) and Entryway 2 both in our slate blue, Entryway 1 the brighter one. The taproom is open
# through shows. DAYTIME (pressed by itself at opening, door_count.py) brings this look and ALL OFF
# turns it off; in between the BAR page has its own on/off (Sam, Nov 19 2026: a "show page" and a
# "bar page" until the front bar gets its own Stream Deck). PRE-SHOW and START SHOW leave it alone.
# Golden amber, not orange: Sam's Nov 20 2026 walk-through video showed #FF8C40 reading red/pink on
# these bulbs at low brightness, so the glow is pushed toward gold to look like a real filament.
EDISON = 0xFFA347
# Our blue for the entry bulbs. The old slate #3F6E9A came out teal on the bulbs in the same video;
# with less green it reads as the logo's blue.
ENTRY_BLUE = 0x2A4FD0
TAPROOM_LOOK = {
    "Entryway 1": (100, {"rgb": ENTRY_BLUE}),  # Sam, Nov 19 2026: "The first entryway light should be at 100% brightness with the blue color"
    "Entryway 2": (35, {"rgb": ENTRY_BLUE}),
    "Ordering 1": (100, {"rgb": 0xFF7200}),
    "Ordering 2": (100, {"rgb": 0xFF7200}),
    **{f"Bar {n}": (20, {"rgb": EDISON}) for n in range(1, 5)},
    # The rest of the room (Sam, Nov 20 2026: "Set a good cozy vibe for all of them"): everything
    # warm and low so the whole room reads as one cozy space with the bar's Edison glow, against the
    # blue LEDs.
    **{f"Row {n}": (55, {"rgb": EDISON}) for n in range(1, 7)},  # Sam, Nov 20 2026: "Up the brightness on the row lights"
    # Sam, Nov 20 2026: "The tables could use warmer light and be brighter too" (warmer than the
    # bulbs' 2700K white, so a soft amber colour).
    **{f"Taproom table {n}": (70, {"rgb": 0xFF9E4F}) for n in range(1, 4)},
    **{f"Pinball {n}": (35, {"rgb": EDISON}) for n in range(1, 3)},
    "Shuffleboard 3": (55, {"rgb": EDISON}),  # Sam, Nov 20 2026: "let's have that match the rest"
    # Added Dec 14 2026. Table 6 matches the other tables. The booths are tables people sit at, so
    # they get the tables' soft amber too; that one is our pick until Sam says otherwise.
    "Taproom table 6": (70, {"rgb": 0xFF9E4F}),
    **{f"{spot} Booth": (70, {"rgb": 0xFF9E4F}) for spot in ("Hallway", "Middle", "Window")},
}
# The green room, the comics' room backstage (Sam put Govee lights in on Dec 1 2026: "Govee
# lights are all in the green room" and "Let's come up with a variety of scenes"). Five bulbs
# and a floor lamp whose column is eight segments, bottom to top. Same cloud API and key.
GREEN_ROOM_BULBS = {
    "Green Room 1": ("H14C0", "02:AE:7C:E8:B1:1F:6F:98"),
    "Green Room 2": ("H14C0", "05:38:D4:05:92:C9:75:94"),
    "Elbow Lamp": ("H14C0", "02:A8:7C:E8:B1:26:F2:C4"),
    "Marks lamp": ("H14C0", "02:E8:7C:E8:B1:27:2B:94"),
    "Small lamp": ("H14C0", "0C:BB:7C:E8:B1:25:A6:18"),
}
GREEN_ROOM_FLOOR_LAMP = ("H16B0", "48:F6:FD:FF:B7:16:43:83")
FLOOR_LAMP_SEGMENTS = 8
_GR_MAIN = ("Green Room 1", "Green Room 2")
_GR_LAMPS = ("Elbow Lamp", "Marks lamp", "Small lamp")


def _green_scene(main, lamps, floor):
    """A scene where the two "Green Room" bulbs share one setting and the three lamps another.
    Each setting is (brightness %, colour). The floor lamp's colour may be a list of four
    colours, bottom to top, each taking a quarter of its column (four, not eight, to keep
    the number of commands one key sends to one lamp small)."""
    return {**{b: main for b in _GR_MAIN}, **{b: lamps for b in _GR_LAMPS}, "Floor lamp": floor}


# The scenes, a first pass for Sam to change. Each is (words on the key, the key's colour while
# it is on, what every light does). A new scene is one new entry here and one new key on
# green_room_page().
GREEN_ROOM_SCENES = {
    # The everyday one: the same golden filament glow as the bar.
    "warm": ("WARM\\nUP", 0xB06000, _green_scene((60, {"rgb": EDISON}), (45, {"rgb": EDISON}), (55, {"rgb": EDISON}))),
    # Everything white and full: finding a contact lens, cleaning up, checking your teeth.
    "bright": ("BRIGHT", 0x8A8A8A, _green_scene((100, {"kelvin": 4000}), (100, {"kelvin": 4000}), (100, {"kelvin": 4000}))),
    # Our blue overhead, warm lamps under it, and the floor lamp fading from blue up to gold.
    "sisyphus": ("SISYPHUS", 0x2A4FD0, _green_scene((70, {"rgb": ENTRY_BLUE}), (50, {"rgb": EDISON}),
                                                   (70, {"rgb": [ENTRY_BLUE, 0x5A6FC0, 0xC09A70, EDISON]}))),
    # Low and calm while the show is on, like the wings of a theatre: deep blue above, a little gold to see by.
    "show": ("SHOW\\nTIME", 0x1A2E8A, _green_scene((20, {"rgb": 0x1A2E8A}), (20, {"rgb": EDISON}), (20, {"rgb": 0x1A2E8A}))),
    # Red, orange and purple, like the hallway's sunset.
    "sunset": ("SUNSET", 0xC04A10, {
        "Green Room 1": (70, {"rgb": 0xFF4500}), "Green Room 2": (60, {"rgb": 0x8A2BE2}),
        "Elbow Lamp": (60, {"rgb": 0xFF8000}), "Marks lamp": (55, {"rgb": 0xFF2D6F}), "Small lamp": (50, {"rgb": 0xFF6A00}),
        "Floor lamp": (70, {"rgb": [0x8A2BE2, 0xFF2D6F, 0xFF4500, 0xFF8000]})}),
    # After the show: indigo overhead, amber lamps.
    "late": ("LATE\\nNIGHT", 0x4B3FBF, _green_scene((30, {"rgb": 0x4B3FBF}), (40, {"rgb": 0xFF9A3C}),
                                                     (35, {"rgb": [0x4B3FBF, 0x6A3CB8, 0x9A35A0, 0xC02A80]}))),
    # It is called the green room.
    "green": ("ACTUALLY\\nGREEN", 0x1F7A35, _green_scene((60, {"rgb": 0x00C040}), (50, {"rgb": 0x00C040}),
                                                         (60, {"rgb": [0x008A30, 0x00C040, 0x60E840, 0xC0FF50]}))),
    # Every light a different loud colour, standing still (the moving Govee scenes are too fast).
    "party": ("PARTY", 0xC0307A, {
        "Green Room 1": (90, {"rgb": 0xFF00C8}), "Green Room 2": (90, {"rgb": 0x00D0FF}),
        "Elbow Lamp": (80, {"rgb": 0xFFD000}), "Marks lamp": (80, {"rgb": 0x7A30FF}), "Small lamp": (80, {"rgb": 0x30FF60}),
        "Floor lamp": (90, {"rgb": [0xFF0000, 0xFFD000, 0x00D0FF, 0xFF00C8]})}),
    # The chocolate factory (Sam, Dec 2 2026: "Do a Willy wonka vibe for in there right now", then
    # "I think Willy wonka mixed with Sisyphus is the brand now"): the purple coat, the golden
    # ticket, bubblegum, candy teal and orange.
    "wonka": ("WONKA", 0x7A1FD0, {
        "Green Room 1": (80, {"rgb": 0x7A1FD0}), "Green Room 2": (85, {"rgb": 0xFFB800}),
        "Elbow Lamp": (75, {"rgb": 0xFF2D9A}), "Marks lamp": (75, {"rgb": 0x00C8B0}), "Small lamp": (70, {"rgb": 0xFF5A00}),
        "Floor lamp": (85, {"rgb": [0x7A1FD0, 0xFF2D9A, 0xFFB800, 0x00C8B0]})}),
}
# SEXY is a trap (Sam, Dec 2 2026: "One of the moods is sexy and if someone dials that it's like
# warning warning pervert alert"). The key looks like any other. Press it and the room goes low
# and red for a moment, then every light flashes like an alarm and the room lands on BRIGHT.
SEXY_BAIT = (25, {"rgb": 0xFF1040})
SEXY_BAIT_MS = 2500   # how long it lets you think it worked
SEXY_FLASH_MS = 900   # each half of the alarm flash
# Storage Closet bulb (H14C0, Sam added it Nov 19 2026). Sam: "Red at full brightness for preshow and
# then during show drop to a brightness where you can still see a little but it's red". By day it is a
# plain work light; ALL OFF turns it off at close.
CLOSET = ("H14C0", "02:BB:7C:E8:B1:22:E5:34")
# Sam, Nov 20 2026: "The closet preshow light needs to be normal light at like 50%" and "then do a 100% red for showtime".
CLOSET_LOOK = {"day": (100, {"kelvin": 4000}), "pre": (50, {"kelvin": 4000}), "show": (100, {"rgb": 0xFF0000})}
# Govee smart plugs (H5083, on/off only), switched with the hall lights (Sam, Oct 30 2026):
# ON with PRE-SHOW, OFF with HALL LIGHTS OFF.
PLUGS = {
    "Stage wall wash": "07:CF:7C:E8:B1:16:DF:50",
    "Sisyphus Sign": "0E:C4:D4:05:92:D7:D4:8C",
}
# Poster lamp + shuffleboard plugs (H5083): ON with DAYTIME and PRE-SHOW, OFF with ALL OFF (Sam, Nov 2 2026).
DAY_PLUGS = {
    "Poster Lamp": "13:BA:7C:E8:B1:07:95:64",
    "Shuffleboard": "09:CF:7C:E8:B1:04:45:40",
}
# Sam's pre-show look, read off the bulbs Oct 19 2026: (brightness %, RGB colour or white in K)
HALL_PRESHOW = {
    "Hallway 1": (100, {"rgb": 0x0000FF}),
    "Hallway 2": (11, {"kelvin": 2700}),
    "Middle hallway": (47, {"rgb": 0xFF8000}),
}
INTERNAL = "internal"  # Companion's own actions; not a connection, never exported
CONNECTIONS = {
    XAIR: {"label": "xair", "moduleId": "behringer-xair", "lastUpgradeIndex": 5},
    HTTP: {"label": "http", "moduleId": "generic-http", "lastUpgradeIndex": 3},
    OBS: {"label": "obs", "moduleId": "obs-studio", "lastUpgradeIndex": 10},  # module v4.0.0-beta.4
}

WHITE = 0xFFFFFF
BLACK = 0x000000
RED = 0xC00000
DARK = 0x202020
MENU_BLUE = 0x1E4C7A
TIMER_GREEN = 0x1F5F2E

SUPABASE = "https://idsdwkubqnavkazlteis.supabase.co"
SUPABASE_KEY = "sb_publishable_c77Jm5yL_nrOJmxxNe-_pg_mkvDHpJb"

# Prints today's taproom menu on the taproom printer: Edge renders menu/print.html to a PDF, SumatraPDF
# prints it (winget installs it the first time). Plain cmd, no PowerShell and nothing downloaded and run,
# because Defender flags the old "download a script and run it" PowerShell line as a virus (Oct 28 2026).
# Files live in C:\Users\Public\sisyphus-menu (no spaces, so no quotes are needed). The ^& are escaped so
# the outer cmd hands the whole chain to the detached `cmd /c` that shell_key starts.
# The printer is named outright (Dec 2 2026). The key used to print to "the default printer", and Windows
# on the office PC picks its own default: one print to the office Brother would have sent the menus there
# without a word. This is the office PC's queue for the Brother at the front bar.
MENU_COPIES = 5  # one press prints a stack for the bar (Sam, Oct 29 2026)
MENU_PRINTER = "Brother DCP-L2640DW (Taproom 192.168.86.23)"
_MENU = r"%PUBLIC%\sisyphus-menu"
_SUMATRA = r"%LOCALAPPDATA%\SumatraPDF\SumatraPDF.exe"
PRINT_MENU_COMMAND = " ^& ".join([
    f"cmd /c md {_MENU}",
    rf"del /q {_MENU}\taproom-menu.pdf",
    'start "" /wait /min msedge --headless=new --disable-gpu --no-first-run'
    rf" --user-data-dir={_MENU}\profile --no-pdf-header-footer --virtual-time-budget=15000"
    rf" --print-to-pdf={_MENU}\taproom-menu.pdf"
    " https://staff.sisyphusbrewing.com/menu/print.html?t=%RANDOM%",
    f"(if not exist {_SUMATRA} winget install -e --id SumatraPDF.SumatraPDF --silent"
    " --accept-package-agreements --accept-source-agreements)",
    rf'{_SUMATRA} -print-to "{MENU_PRINTER}" -print-settings noscale,{MENU_COPIES}x -silent {_MENU}\taproom-menu.pdf',
])

# --------------------------------------------------------------------------
# Building blocks
# --------------------------------------------------------------------------

_ids = 0


def _next_id(prefix):
    global _ids
    _ids += 1
    return f"{prefix}{_ids:04d}"


def _opts(options):
    # Companion stores every option as {value, isExpression}
    return {k: {"value": v, "isExpression": False} for k, v in options.items()}


def action(connection, definition, **options):
    act = {
        "type": "action",
        "id": _next_id("a"),
        "connectionId": connection,
        "definitionId": definition,
        "options": _opts(options),
    }
    if connection in CONNECTIONS:  # Companion's internal actions carry no upgrade index
        act["upgradeIndex"] = CONNECTIONS[connection]["lastUpgradeIndex"]
    return act


def feedback(connection, definition, style=None, **options):
    """`style` for on/off feedbacks; leave it out for ones that set colors themselves."""
    fb = {
        "type": "feedback",
        "id": _next_id("f"),
        "connectionId": connection,
        "definitionId": definition,
        "options": _opts(options),
        "isInverted": False,
    }
    if connection in CONNECTIONS:  # Companion's internal feedbacks carry no upgrade index
        fb["upgradeIndex"] = CONNECTIONS[connection]["lastUpgradeIndex"]
    if style is not None:
        fb["style"] = style
    return fb


def button(text, *, press=(), release=(), turn_left=(), turn_right=(), feedbacks=(),
           color=WHITE, bgcolor=BLACK, size="auto", expression=False, steps=None, step_expression=""):
    """One key, touch-screen tile or knob.

    Text always sizes itself to fit (`size` is ignored): the fixed sizes used until Nov 12 2026
    chopped words on the real deck ("DAYTI ME", "RECORD ING").

    `steps` is for a control whose press depends on what is going on: a list of press-action
    lists, with `step_expression` picking which one runs (1 = the first). Turning the knob does
    the same thing in every step.
    """
    rotary = bool(turn_left or turn_right)

    def action_sets(down):
        sets = {"down": list(down), "up": list(release)}
        if rotary:
            # fresh copies so every action keeps a unique id
            sets["rotate_left"] = [dict(a, id=_next_id("a")) for a in turn_left]
            sets["rotate_right"] = [dict(a, id=_next_id("a")) for a in turn_right]
        return {"action_sets": sets, "options": {"runWhileHeld": []}}

    presses = steps if steps else [press]
    return {
        "type": "button",
        "options": {"stepProgression": "expression" if step_expression else "auto",
                    "stepExpression": step_expression, "rotaryActions": rotary},
        "style": {
            "text": text,
            "textExpression": expression,
            "size": "auto",
            "alignment": "center:center",
            "pngalignment": "center:center",
            "color": color,
            "bgcolor": bgcolor,
            "show_topbar": "default",
            "png64": None,
        },
        "feedbacks": list(feedbacks),
        "steps": {str(i): action_sets(down) for i, down in enumerate(presses)},
        "localVariables": [],
    }


LIVE_GREEN = 0x1E5E2A
SHOW_COLOR = 0x5A2A82
BAR_COLOR = MENU_BLUE
TIMER_COLOR = TIMER_GREEN


def muted(text):
    """Style for an on/off feedback: red, and the text says it is muted."""
    return {"bgcolor": RED, "color": WHITE, "text": text}


def volume_knob(fader_action, mute_action, strip=None, mute_strip=None, step=2):
    """A knob: turn for volume (`step` percent per click), push to mute.

    The knobs have no screen; the touch strip segment above each one is its label
    (see strip_label). `strip` picks a numbered strip (e.g. {"type": "/ch/", "num": 1}).
    """
    fade = dict(duration=0, faderLim=True, **(strip or {}))  # never push past 0 dB
    return button(
        "",
        turn_right=[action(XAIR, fader_action, ticks=str(step), **fade)],
        turn_left=[action(XAIR, fader_action, ticks=str(-step), **fade)],
        press=[action(XAIR, mute_action, mute="2", **(mute_strip or {}))],
    )


def strip_label(name, level_var, mute_action, mute_feedback, mute_strip=None, feedback_strip=None):
    """The touch strip segment above a knob: what it controls and its level; tap mutes.

    Turns red and says MUTED while muted.
    """
    return button(
        f"{name}\\n$(xair:{level_var}) dB\\nturn knob",
        press=[action(XAIR, mute_action, mute="2", **(mute_strip or {}))],
        feedbacks=[feedback(XAIR, mute_feedback, muted(f"{name}\\nMUTED\\ntap to unmute"),
                            state="1", **(feedback_strip or {}))],
        bgcolor=DARK,
        size="14",
    )


def mute_key(name, mute_action, mute_feedback, mute_strip=None, feedback_strip=None):
    """A key that mutes/unmutes; green ON, red MUTED. Two short lines so the
    longest name (GOD MIC) still fits the key at a readable size."""
    return button(
        f"{name}\\nON\\ntap to mute",
        press=[action(XAIR, mute_action, mute="2", **(mute_strip or {}))],
        feedbacks=[feedback(XAIR, mute_feedback, muted(f"{name}\\nMUTED"),
                            state="1", **(feedback_strip or {}))],
        bgcolor=LIVE_GREEN,
    )


# What each knob controls. The house (Main LR) level stays where it is set in
# X AIR Edit, never on a knob (Sam, Oct 16 2026).
CHANNEL = lambda n: dict(  # noqa: E731
    fader_action="fad_a", mute_action="mute", mute_feedback="ch", level_var=f"f_ch{n}_d",
    strip={"type": "/ch/", "num": n}, mute_strip={"type": "/ch/", "num": n},
    feedback_strip={"theChannel": n},
)
# Pre-show music comes from the office PC over USB into channels 3/4 (linked, named MUSIC):
# Windows plays to "OUT 3-4", and on the XR18 a channel's USB return only hears the PC output
# with its own number. USB playback into the board was silent until the XR18 firmware went
# from 1.19 to 1.26 (Oct 29 2026); it replaces the headphone-jack cable into Aux In.
MUSIC = CHANNEL(3)
# Mics 3 and 4 are on channels 9 and 10 for nights with more people on stage (Oct 29 2026).
# The deck has a 2-mic and a 4-mic layout (MICS key on the SHOW page): with 4 mics the knobs
# ride the four mics instead of music and the god mic.
SOURCES_2 = [("MIC 1", CHANNEL(1)), ("MIC 2", CHANNEL(2)), ("MUSIC", MUSIC), ("GOD MIC", CHANNEL(5))]
SOURCES_4 = [("MIC 1", CHANNEL(1)), ("MIC 2", CHANNEL(2)), ("MIC 3", CHANNEL(9)), ("MIC 4", CHANNEL(10))]
# Mics 5 and 6 are on channels 11 and 12 (Sam, Dec 29 2026: "Add 11 and 12 to the deck as well").
# The deck has four knobs, so they get a second mic screen, next to the god mic's volume.
SOURCES_MORE = [("MIC 5", CHANNEL(11)), ("MIC 6", CHANNEL(12)), ("GOD MIC", CHANNEL(5))]


def sound_controls(sources):
    """Knobs, touch strip labels and mute keys, identical on every page so the
    knobs always do the same thing whatever page the deck is on."""
    controls = {}
    for col, (name, s) in enumerate(sources):
        controls[(2, col)] = strip_label(name, s["level_var"], s["mute_action"], s["mute_feedback"],
                                         s.get("mute_strip"), s.get("feedback_strip"))
        controls[(3, col)] = volume_knob(s["fader_action"], s["mute_action"],
                                         s.get("strip"), s.get("mute_strip"))
    return controls


def show_mute_keys(sources):
    """Bottom key row: one mute key above each knob, same order."""
    return {(1, col): mute_key(name, s["mute_action"], s["mute_feedback"],
                               s.get("mute_strip"), s.get("feedback_strip"))
            for col, (name, s) in enumerate(sources)}


# Portable deck battery (Sam, Nov 11 2026): the Pi's UPS HAT sends its charge % to custom
# variable deck_battery every minute (av/pi-satellite-setup.sh). It only matters when it is
# low, so the top-right key (ALL OFF / END SHOW) says so at 20% or less. 0 means no reading
# yet (Pi just booted, or on wall power without the HAT).
BATTERY_LOW = "$(custom:deck_battery) > 0 && $(custom:deck_battery) <= 20"
GREY = 0x2F2F2F     # a key that is there to press but is not "on"
BACK_GREY = 0x505050


def set_var(name, value, expression=False):
    """Set one of Companion's custom variables. With expression=True the value is worked out
    when the key is pressed. (Companion 5.1 ignores the old "custom_variable_set_expression"
    on import, so this is "custom_variable_set_value" with the value marked as an expression.)"""
    act = action(INTERNAL, "custom_variable_set_value", name=name, value=value)
    act["options"]["value"]["isExpression"] = expression
    return act


def set_number(name, number):
    """Set a custom variable to a number (kept as a number, so the clock maths never sees text)."""
    return set_var(name, str(number), expression=True)


def go(page):
    """Show another page on the deck that was pressed. "back" = the page it came from."""
    return action(INTERNAL, "set_page", surfaceId="self", page=page)


def when(expr, **style):
    """Restyle a key while `expr` is true (bgcolor, color, text)."""
    return feedback(INTERNAL, "check_expression", style=style, expression=expr)


def battery_warning(name):
    return when(BATTERY_LOW, bgcolor=0xB06000, color=WHITE,
                text=f"{name}\\nPLUG IN DECK\\nbatt $(custom:deck_battery)%")


# The battery is always on the deck, not only when it is low (Sam, Dec 6 2026: "We should
# have a battery readout on the stream deck"): the top-right key (ALL OFF / END SHOW) carries
# a "battery 87%" line. No reading (0) = no line. The low warning above still takes over.
BATTERY_KNOWN = "$(custom:deck_battery) > 0"
BATTERY_LINE = "battery $(custom:deck_battery)%"


def battery_readout(name, lit=None):
    """Feedbacks for the top-right key, in order: the battery line, the same with "on now"
    when this key's look is on (`lit` = (look, colour)), then the low warning."""
    out = [when(BATTERY_KNOWN, text=f"{name}\\n{BATTERY_LINE}")]
    if lit:
        look, colour = lit
        out.append(when(f"({look_is(look)}) && {BATTERY_KNOWN}", bgcolor=colour, color=WHITE,
                        text=f"{name}\\non now\\n{BATTERY_LINE}"))
    return out + [battery_warning(name)]


def supabase_call(rpc, body=None, raw_body=None, into=""):
    """Calls one of our Supabase functions (menu board, stage timer). `raw_body` is for a
    body with a Companion variable in it, which Companion fills in when the key is pressed.
    `into` = a custom variable that keeps what the function answers (as JSON text)."""
    return action(
        HTTP, "post",
        url=f"{SUPABASE}/rest/v1/rpc/{rpc}",
        body=raw_body if raw_body is not None else json.dumps(body or {}),
        header=json.dumps({"apikey": SUPABASE_KEY}),
        contenttype="application/json",
        jsonResultDataVariable=into,
        result_stringify=True,
        statusCodeVariable="",
    )


def supabase_key(text, rpc, body=None, bgcolor=MENU_BLUE):
    """A key that calls one of our Supabase functions."""
    return button(text, press=[supabase_call(rpc, body)], bgcolor=bgcolor)


def menu_refresh_key():
    """Tells the taproom TV menu board to reload."""
    return supabase_key("REFRESH\\nTV MENU\\nscreen", "bump_menu_refresh")


# --------------------------------------------------------------------------
# The comic clock (staff.sisyphusbrewing.com/timer/, see timer/README.md)
#
# Sam, Nov 12 2026: "The clock running needs to be intuitive. Right now, the clock doesn't
# work or start until you pick a time key." So START CLOCK (or a push of the CLOCK knob)
# just starts it, using the set length the deck is holding (custom variable timer_min,
# 7 minutes until someone changes it). Turning the CLOCK knob changes the length a minute at
# a time, before or during a set. The deck keeps its own copy of the clock (timer_t0 = when
# the set started, timer_wrap = WRAP IT UP is on) so the touch screen can show it; a set
# started from the timer web page does not show here.
# --------------------------------------------------------------------------
CLOCK_DEFAULT_MIN = 7
CLOCK_MAX_MIN = 90   # the timer_start rpc's own limit
CLOCK_PRESETS = [3, 5, 7, 10, 15, 20, 45]
_MIN = "$(custom:timer_min)"
_E = "($(internal:time_unix) - $(custom:timer_t0))"  # seconds into the set
_L = f"({_MIN} * 60)"                                 # set length in seconds
CLOCK_RUNNING = "$(custom:timer_t0) != 0"
# red from the light on (1 min left, or WRAP IT UP pressed)
CLOCK_RED = f"$(custom:timer_t0) != 0 && ($(custom:timer_wrap) == 1 || {_L} - {_E} <= 60)"


def clock_start():
    return [supabase_call("timer_start", raw_body='{"minutes": $(custom:timer_min)}'),
            set_var("timer_t0", "$(internal:time_unix)", expression=True),
            set_number("timer_wrap", 0)]


def clock_stop():
    return [supabase_call("timer_stop"), set_number("timer_t0", 0), set_number("timer_wrap", 0)]


def clock_wrap():
    """WRAP IT UP on the comic's clock right now; press again to clear."""
    return [supabase_call("timer_light"),
            set_var("timer_wrap", "1 - $(custom:timer_wrap)", expression=True)]


def clock_nudge(minutes):
    """One click of the CLOCK knob: a minute more or less (1 to 90). The rpc moves a running
    set by the same amount; a stopped clock gets the deck's length when it next starts.
    The rpc also clears WRAP IT UP, so the deck's copy is cleared with it (otherwise the
    WRAP IT UP key and the comic's screen end up saying opposite things)."""
    if minutes > 0:
        new = f"{_MIN} >= {CLOCK_MAX_MIN} ? {CLOCK_MAX_MIN} : {_MIN} + {minutes}"
    else:
        new = f"{_MIN} <= 1 ? 1 : {_MIN} - {-minutes}"
    return [set_var("timer_min", new, expression=True), set_number("timer_wrap", 0),
            supabase_call("timer_add", {"seconds": minutes * 60})]


# What the touch screen above the CLOCK knob says. Companion 5.1 expressions don't join text
# with "+" (it adds as numbers, giving NaN), so the text is built with concat().
CLOCK_TILE = (
    f"$(custom:timer_t0) == 0 ? concat('CLOCK\\n', {_MIN}, ' MIN SET\\npush = start') : "
    f"concat(secondsToTimestamp({_E}, 'mm:ss'), ' of ', {_MIN}, ':00\\n', "
    f"{_E} >= {_L} + 60 ? 'FAMOUS?' : "
    f"{_E} >= {_L} ? 'OVER TIME' : "
    f"($(custom:timer_wrap) == 1 || {_L} - {_E} <= 30) ? 'WRAP IT UP' : "
    f"{_L} - {_E} <= 60 ? 'LIGHT IS ON' : 'push = stop')"
)
# name: (what it is for, value a new one starts with)
CUSTOM_VARIABLES = {
    "timer_t0": ("Comic clock: unix time the set started on the deck (0 = stopped)", 0),
    "timer_min": ("Comic clock: set length in minutes (the CLOCK knob)", CLOCK_DEFAULT_MIN),
    "timer_wrap": ("Comic clock: 1 while WRAP IT UP is on", 0),
    "green_look": ("Green room scene pressed last (warm, bright, sisyphus, ... off)", "off"),
    "room_look": ("Which room look was pressed last: day, pre, show or off", "day"),
    "rec_hand": ("1 while a recording started with the START RECORDING key is running", 0),
    "house_tables": ("House lights Tables level %, written by the house-lights service", 0),
    "house_bar": ("House lights Bar level %, written by the house-lights service", 0),
    "stage_look": ("Stage lights look, written by the stage-lights service (wash, show, warm, blue, ... off)", 0),
    "deck_battery": ("Portable deck battery %, written every minute by the Pi (av/pi-satellite-setup.sh)", 0),
    # Guests still to come, written every 30 s by av/door-count/door_count.py on the office PC
    "door_show": ("Door count: which show it is for, e.g. 8 PM", ""),
    "door_left": ("Door count: guests not checked in yet (-1 = no show to count)", -1),
    "door_total": ("Door count: tickets for that show", 0),
    "door_at": ("Door count: unix time of the last reading (old = don't show it)", 0),
    "music_out": ("Music: 1 while it is faded out for a show (START SHOW, or the FADE OUT key)", 0),
    "bar_look": ("Front bar lights: on, dim or off, as a deck last set them", "off"),
    "candles": ("Table candles: 1 while the deck last turned them on (PRE-SHOW or the CANDLES key)", 0),
    "mic": ("Open mic lineup: what the mic_deck function last answered (JSON)", '{"on":false}'),
    # Walk-on songs, written by av/walkon/walkon.py on the office PC
    "walkon_count": ("Walk-on songs: people on tonight's show (0 = none, the keys stay blank)", 0),
    "walkon_name": ("Walk-on songs: who walks on next", ""),
    "walkon_role": ("Walk-on songs: Host, Feature or Headliner", ""),
    "walkon_song": ("Walk-on songs: their song ('' = none picked)", ""),
    "walkon_then": ("Walk-on songs: who comes after them", ""),
    "walkon_playing": ("Walk-on songs: 1 while a walk-on song is playing", 0),
}


# --------------------------------------------------------------------------
# The open mic lineup (Sam, Nov 17 2026: "Can we have the comedy line up run through the
# Stream Deck for the tuesday night shows?" ... "When it says start show it pulls the day of
# the show" ... "it says like who is on, and how much time left and they would hit start
# next comic when that person has finished").
#
# START SHOW asks the database for tonight's lineup (mic_deck 'load'; the function is in
# supabase/migrations/20261118020000_mic_deck_lineup.sql) and keeps the answer in the custom
# variable "mic". On a night with a drawn lineup the SHOW screen then has:
#     ON NOW    the comic on stage and their time left (red with a minute left)
#     UP NEXT   who is next and their set length; tap = they aren't here, skip them
#               (they go to the end; skipped twice, they're off)
#     START NEXT COMIC  (where START CLOCK sits) the next comic goes on and their clock starts
#               at their length: 3 min drawn, 5 min booked or last (the database decides,
#               and starts the comic's clock itself)
# Any other night "mic" says {"on":false}, the two keys stay blank and START CLOCK works
# the way it always has.
# --------------------------------------------------------------------------
LINEUP_OFF = '{"on":false}'
NEXT_COMIC_GUARD_S = 5   # a second tap this soon after a start is ignored (a double tap would skip a comic)


def mic(field):
    """One field of the lineup answer, e.g. mic('now') = the comic on stage."""
    return f"jsonpath(jsonparse($(custom:mic)), '$.{field}')"


LINEUP_ON = f"{mic('total')} > 0"
_NOW, _NEXT = mic("now"), mic("next")


def lineup_call(move):
    return supabase_call("mic_deck", {"move": move}, into="mic")


def lineup_next():
    """START NEXT COMIC: the deck's own copy of the clock starts at the next comic's length
    (read before the answer comes back, so it is still the comic UP NEXT), and the database
    moves the lineup on and starts the comic's clock."""
    return [set_var("timer_min", mic("next_min"), expression=True),
            set_var("timer_t0", "$(internal:time_unix)", expression=True),
            set_number("timer_wrap", 0),
            lineup_call("next")]


# --------------------------------------------------------------------------
# Walk-on songs (Sam, Nov 19 2026: "Before a show we should let comics pick a walk up song
# and we can integrate that into the deck"). Comics pick on the walk-on page or in the
# advance; av/walkon/walkon.py on the office PC knows tonight's people (host, feature,
# headliner, in that order) and plays each one's song on Spotify from where they asked.
# On a night without an open mic lineup, the two keys the lineup uses on the SHOW screen are:
#     WALK-ON  who walks on next. Tap = their song plays and the music fader comes back up.
#              Tap again (or START CLOCK, or a minute later the PC does it) = the fader fades
#              out, the playlist goes back to where it was underneath, and the key moves on.
#     AFTER    who comes after them; tap = skip the one up next (wraps around).
# A comic with no song: the tap brings the house music back, like the MUSIC knob push.
# --------------------------------------------------------------------------
WALKON_URL = "http://127.0.0.1:8793/walkon"
WALKON_ON = "$(custom:walkon_count) > 0"
WALKON_PLAYING = "$(custom:walkon_playing) == 1"


def walkon(path):
    return action(HTTP, "get", url=f"{WALKON_URL}/{path}", header="",
                  jsonResultDataVariable="", result_stringify=True, statusCodeVariable="")


def walkon_play():
    """The song starts on the PC; the fader comes back if the show faded it out."""
    return [walkon("play"), set_number("walkon_playing", 1)]


def walkon_fade():
    """Fader down over the usual 3 s, then the PC puts the playlist back and moves on."""
    return music_fade_out() + walkon_stop()


def walkon_stop():
    """The song is over without a fade: someone already faded the music out by hand (fading
    again would remember silence as the level to come back to)."""
    return [walkon("stop"), set_number("walkon_playing", 0)]


WALKON_TEXT = (
    f"!({WALKON_ON}) ? '' : "
    f"{WALKON_PLAYING} ? concat('PLAYING\\n', $(custom:walkon_name), '\\ntap = fade') : "
    f"concat('WALK-ON\\n', $(custom:walkon_name), '\\n', $(custom:walkon_song) == '' ? 'house music' : 'tap = play')"
)
AFTER_TEXT = (
    f"!({WALKON_ON}) || $(custom:walkon_then) == '' ? '' : "
    f"concat('AFTER\\n', $(custom:walkon_then), '\\ntap = skip')"
)
# 1 nothing (open mic night, or nobody tonight); 2 play, music faded out for the show;
# 3 play, music already up; 4 playing: fade it out; 5 playing but faded by hand: just stop
WALKON_STEP = (
    f"{LINEUP_ON} || !({WALKON_ON}) ? 1 : "
    f"{WALKON_PLAYING} ? ($(custom:music_out) == 1 ? 5 : 4) : ($(custom:music_out) == 1 ? 2 : 3)"
)

ON_NOW_TEXT = (
    f"!({LINEUP_ON}) ? ({WALKON_TEXT}) : "
    f"{mic('n')} == 0 ? 'HOST\\nIS UP' : "
    f"{_NOW} == '' ? 'LINEUP\\nDONE' : "
    f"$(custom:timer_t0) == 0 ? concat('ON NOW\\n', {_NOW}) : "
    f"{_E} >= {_L} ? concat('ON NOW\\n', {_NOW}, '\\nOVER ', secondsToTimestamp({_E} - {_L}, 'mm:ss')) : "
    f"concat('ON NOW\\n', {_NOW}, '\\n', secondsToTimestamp({_L} - {_E}, 'mm:ss'), ' left')"
)
UP_NEXT_TEXT = (
    f"!({LINEUP_ON}) ? ({AFTER_TEXT}) : "
    f"{_NEXT} == '' ? ({_NOW} == '' ? '' : 'LAST\\nCOMIC\\nIS UP') : "
    f"concat('UP NEXT\\n', {_NEXT}, '\\n', {mic('next_min')}, ' MIN\\ntap = skip')"
)
NEXT_COMIC_TEXT = (
    f"!({LINEUP_ON}) ? 'START\\nCLOCK' : "
    f"{_NEXT} != '' ? 'START\\nNEXT\\nCOMIC' : "
    f"{_NOW} != '' ? 'LAST ONE\\nDONE\\ntap = stop' : 'LINEUP\\nDONE'"
)
NEXT_COMIC_STEP = (
    f"!({LINEUP_ON}) ? ({WALKON_PLAYING} ? ($(custom:music_out) == 1 ? 6 : 5) : 1) : "
    f"($(custom:timer_t0) != 0 && $(internal:time_unix) - $(custom:timer_t0) < {NEXT_COMIC_GUARD_S}) ? 4 : "
    f"({_NEXT} != '' ? 2 : 3)"
)


def on_now_key():
    """ON NOW on an open mic night; WALK-ON any other night with people on the show."""
    return button(ON_NOW_TEXT, expression=True, bgcolor=BLACK,
                  steps=[[], walkon_play() + music_bring_back(1000), walkon_play(), walkon_fade(), walkon_stop()],
                  step_expression=WALKON_STEP,
                  feedbacks=[when(f"!({LINEUP_ON}) && {WALKON_ON}", bgcolor=0x16324A, color=WHITE),
                             when(f"!({LINEUP_ON}) && {WALKON_PLAYING}", bgcolor=0xB06000, color=WHITE),
                             when(f"{LINEUP_ON} && {CLOCK_RUNNING}", bgcolor=0x1F7A35, color=WHITE),
                             when(f"{LINEUP_ON} && {CLOCK_RED}", bgcolor=RED, color=WHITE)])


def up_next_key():
    return button(UP_NEXT_TEXT, expression=True, bgcolor=BLACK,
                  steps=[[], [lineup_call("skip")], [walkon("skip")]],
                  step_expression=(f"({LINEUP_ON}) ? ({_NEXT} != '' ? 2 : 1) : "
                                   f"({WALKON_ON} && !({WALKON_PLAYING}) && $(custom:walkon_then) != '' ? 3 : 1)"),
                  feedbacks=[when(f"{LINEUP_ON} && {_NEXT} != ''", bgcolor=GREY, color=WHITE),
                             when(f"!({LINEUP_ON}) && {WALKON_ON} && $(custom:walkon_then) != ''", bgcolor=GREY, color=WHITE)])


def next_comic_key():
    """START CLOCK, or START NEXT COMIC on a night with a lineup."""
    return button(NEXT_COMIC_TEXT, expression=True, bgcolor=0x1F7A35,
                  steps=[clock_start() + [lineup_call("load")],   # no lineup: the clock as always
                         lineup_next(),                           # next comic on
                         clock_stop() + [lineup_call("next")],    # last comic finished
                         [],                                      # a double tap: ignored
                         clock_start() + [lineup_call("load")] + walkon_fade(),   # comic's up: walk-on fades
                         clock_start() + [lineup_call("load")] + walkon_stop()],  # ... already faded by hand
                  step_expression=NEXT_COMIC_STEP,
                  feedbacks=[when(f"!({LINEUP_ON}) && {CLOCK_RUNNING}", bgcolor=0x2FA04A, color=WHITE,
                                  text="RESTART\\nCLOCK\\nnext comic")])


def clock_tile():
    """Touch screen above the CLOCK knob: the comic's clock. Tap = the set-length choices."""
    return button(CLOCK_TILE, expression=True, press=[go(PAGE_CLOCK)], bgcolor=DARK,
                  feedbacks=[when(CLOCK_RUNNING, bgcolor=0x1F7A35, color=WHITE),
                             when(CLOCK_RED, bgcolor=RED, color=WHITE)])


def clock_knob():
    """Turn = set length. Push = start if the clock is stopped, stop if it is running."""
    return button("", turn_right=clock_nudge(1), turn_left=clock_nudge(-1),
                  steps=[clock_start(), clock_stop()],
                  step_expression="$(custom:timer_t0) == 0 ? 1 : 2")


def shell_key(text, command, bgcolor=MENU_BLUE):
    """A key that runs a command on the office PC.

    Needs Companion's launcher settings, "Dangerous Features", shell commands on.
    Companion stops a command after at most 20 s, so `start` detaches it to run
    as long as it needs.
    """
    return button(
        text,
        press=[action(INTERNAL, "exec", path=f'start "" /min {command}', cwd="",
                      timeout=5000, targetVariable="")],
        bgcolor=bgcolor,
    )


def print_menu_key():
    """Prints today's taproom menu (see PRINT_MENU_COMMAND)."""
    return shell_key(f"PRINT\\n{MENU_COPIES} PAPER\\nMENUS", PRINT_MENU_COMMAND)


def govee(bulb, kind, instance, value, sku="R14C0", device=None):
    """One Govee cloud command to one hallway bulb (or, with sku/device, any Govee device)."""
    return action(
        HTTP, "post",
        url=GOVEE_URL,
        body=json.dumps({"requestId": "deck", "payload": {
            "sku": sku, "device": device or HALL_BULBS[bulb],
            "capability": {"type": f"devices.capabilities.{kind}", "instance": instance, "value": value}}}),
        header=json.dumps({"Govee-API-Key": "$(internal:custom_govee_key)"}),
        contenttype="application/json",
        jsonResultDataVariable="",
        result_stringify=True,
        statusCodeVariable="",
    )


# Daytime: all three soft warm white. Sam asked for 2600K; 2700K is the bulbs' warmest (Oct 20 2026).
# 30% (Sam, Nov 18 2026: "the hallway lights should be dimmer for daytime mode"; was 60%).
HALL_DAYTIME = {bulb: (30, {"kelvin": 2700}) for bulb in HALL_BULBS}


def hall_look(look, bulb):
    level, colour = look[bulb]
    colour_cmd = (govee(bulb, "color_setting", "colorRgb", colour["rgb"]) if "rgb" in colour
                  else govee(bulb, "color_setting", "colorTemperatureK", colour["kelvin"]))
    return [govee(bulb, "on_off", "powerSwitch", 1), colour_cmd, govee(bulb, "range", "brightness", level)]


def bulb_look(level, colour, sku, device):
    """Power on, colour (RGB or white in K), then brightness, for one bulb."""
    colour_cmd = (govee(None, "color_setting", "colorRgb", colour["rgb"], sku=sku, device=device)
                  if "rgb" in colour else
                  govee(None, "color_setting", "colorTemperatureK", colour["kelvin"], sku=sku, device=device))
    return [govee(None, "on_off", "powerSwitch", 1, sku=sku, device=device), colour_cmd,
            govee(None, "range", "brightness", level, sku=sku, device=device)]


# DIM on the front bar's own deck (Dec 7 2026): the same colours with every bulb at half its
# usual brightness, never under 5%. A first pick, Sam's to change.
TAPROOM_DIM = 0.5


# The front taproom's two wall dimmers (Sam put in Lutron Caseta dimmers and added them to the
# bridge on Dec 25 2026). The same helper on the office PC as the comedy room's house lights,
# under their own names, which the comedy room keys (full, show, off, the knobs) never touch.
#   taptables  "Taproom Tables": it feeds Govee bulbs, and a Govee bulb on a dimmed circuit
#              flickers and falls off the wifi. So it is held at 100% and the bulbs do the
#              dimming (Sam, Dec 16 2026: "at least we will have control over that vs now").
#              Never off: a bulb with no power can't hear the deck, and comes back white.
#   taptrack   "Taproom Track lighting": ordinary track lights, no Govee (Sam: "The track
#              lighting dimmer is it's own thing"). av/house-lights/track_sun.py on the office
#              PC sets its level from the sun, once a minute, from 30 minutes before we open.
#              The deck only turns it off, with the bar lights. Turning the bar lights back
#              on brings it back too: the sun script sees bar_look change and takes over
#              within a minute, at the right level for the hour.
TAP_TABLES, TAP_TRACK = "taptables", "taptrack"


def tap_dimmer(zone, pct):
    return house(f"level?zone={zone}&pct={pct}&fade=2")


def taproom(on):
    """The front bar bulbs: True = the usual look, "dim" = the same look at half brightness,
    False = off. Remembered in bar_look (on, dim or off) so the keys can light up. The track
    lights go off with them (and the sun script brings them back when the bulbs come on); the
    tables dimmer is put back to full whenever the bulbs are asked for."""
    if not on:
        return ([govee(None, "on_off", "powerSwitch", 0, sku=sku, device=d) for sku, d in TAPROOM_BULBS.values()]
                + [tap_dimmer(TAP_TRACK, 0), set_var("bar_look", "off")])
    out = [tap_dimmer(TAP_TABLES, 100)]
    for name, (sku, d) in TAPROOM_BULBS.items():
        level, colour = TAPROOM_LOOK[name]
        if on == "dim":
            level = max(5, round(level * TAPROOM_DIM))
        out += bulb_look(level, colour, sku, d)
    return out + [set_var("bar_look", "dim" if on == "dim" else "on")]


def closet(look):
    if look == "off":
        return [govee(None, "on_off", "powerSwitch", 0, sku=CLOSET[0], device=CLOSET[1])]
    return bulb_look(*CLOSET_LOOK[look], *CLOSET)


# A key's commands all leave at the same instant, and Govee sometimes drops one or takes a
# light's brightness before its colour: on Dec 2 2026 SHOW TIME left one bulb on the last
# scene's colour and WONKA left the floor lamp at the last brightness. So a scene goes out
# in three steps with a short pause between: every light on, then colours, then brightness.
GREEN_STEP_MS = 400


def wait(ms):
    """Hold the rest of a key's actions back for this long."""
    return action(INTERNAL, "wait", time=ms)


def _green_set(look_for):
    """On, colour, brightness for all six lights, a step at a time. `look_for(name)` gives
    (brightness %, colour) for a light; the floor lamp's colour may be a list of bands."""
    lights = [*GREEN_ROOM_BULBS.items(), ("Floor lamp", GREEN_ROOM_FLOOR_LAMP)]
    on, colours, levels = [], [], []
    for name, (sku, d) in lights:
        level, colour = look_for(name)
        on.append(govee(None, "on_off", "powerSwitch", 1, sku=sku, device=d))
        if isinstance(colour.get("rgb"), list):
            per = FLOOR_LAMP_SEGMENTS // len(colour["rgb"])
            colours += [govee(None, "segment_color_setting", "segmentedColorRgb",
                              {"segment": list(range(i * per, (i + 1) * per)), "rgb": rgb}, sku=sku, device=d)
                        for i, rgb in enumerate(colour["rgb"])]
        elif "rgb" in colour:
            colours.append(govee(None, "color_setting", "colorRgb", colour["rgb"], sku=sku, device=d))
        else:
            colours.append(govee(None, "color_setting", "colorTemperatureK", colour["kelvin"], sku=sku, device=d))
        levels.append(govee(None, "range", "brightness", level, sku=sku, device=d))
    return on + [wait(GREEN_STEP_MS)] + colours + [wait(GREEN_STEP_MS)] + levels


def green_room(scene):
    """One green room scene on all six lights ("off" turns them off), remembered in green_look
    so its key can light up."""
    state = [set_var("green_look", scene)]
    if scene == "off":
        return [govee(None, "on_off", "powerSwitch", 0, sku=sku, device=d)
                for sku, d in (*GREEN_ROOM_BULBS.values(), GREEN_ROOM_FLOOR_LAMP)] + state
    look = GREEN_ROOM_SCENES[scene][2]
    return state + _green_set(lambda name: look[name])


def green_sexy():
    """The trap: low red, then the alarm (full, dim, full), then plain bright white. Seven
    commands to each light in all, so Govee keeps up."""
    lights = [*GREEN_ROOM_BULBS.values(), GREEN_ROOM_FLOOR_LAMP]

    def all_lights(kind, instance, value):
        return [govee(None, kind, instance, value, sku=sku, device=d) for sku, d in lights]

    return ([set_var("green_look", "sexy")]
            + _green_set(lambda name: SEXY_BAIT)
            + [wait(SEXY_BAIT_MS)] + all_lights("range", "brightness", 100)
            + [wait(SEXY_FLASH_MS)] + all_lights("range", "brightness", 5)
            + [wait(SEXY_FLASH_MS)] + all_lights("range", "brightness", 100)
            + [wait(SEXY_FLASH_MS)] + all_lights("color_setting", "colorTemperatureK", 4000)
            + [set_var("green_look", "bright")])


def green_sexy_key():
    """SEXY does nothing while the show look is on (Sam, Dec 2 2026: "We can also make sure
    the sexy/pervert alert mode doesn't work during shows"): an alarm flash and full white
    backstage would spill into the room. The key says so instead."""
    return button("SEXY", bgcolor=GREY, steps=[green_sexy(), []],
                  step_expression=SHOW_IS_ON_STEP,
                  feedbacks=[when("$(custom:green_look) == 'sexy'", bgcolor=RED, color=WHITE, text="PERVERT\\nALERT"),
                             when(look_is("show"), bgcolor=DARK, color=WHITE, text="SEXY\\nnot during\\nthe show")])


def green_scene_key(scene):
    text, lit, _ = GREEN_ROOM_SCENES[scene]
    return button(text, bgcolor=GREY, press=green_room(scene),
                  feedbacks=[when(f"$(custom:green_look) == '{scene}'", bgcolor=lit, color=WHITE, text=f"{text}\\non now")])


def green_off_key():
    return button("GREEN ROOM\\nOFF", bgcolor=GREY, press=green_room("off"),
                  feedbacks=[when("$(custom:green_look) == 'off'", bgcolor=0x555555, color=WHITE, text="GREEN ROOM\\noff now")])


def plugs(on, which=PLUGS):
    return [govee(None, "on_off", "powerSwitch", 1 if on else 0, sku="H5083", device=d) for d in which.values()]


# House lights: two Lutron Caséta dimmers (Tables, Bar) on a standard Smart Bridge. A small local
# service on the office PC (C:\\Users\\Sam\\sisyphus-av\\house-lights, LEAP, no cloud) takes plain GETs.
HOUSE_URL = "http://127.0.0.1:8790/house"


def house(path):
    """full = 100/100, off = 0/0 (3 s fade),
    or level?zone=tables|bar&pct=0-100&fade=seconds for one zone."""
    return action(HTTP, "get", url=f"{HOUSE_URL}/{path}", header="",
                  jsonResultDataVariable="", result_stringify=True, statusCodeVariable="")


def house_both(pct, fade=3):
    return [house(f"level?zone={z}&pct={pct}&fade={fade}") for z in ("tables", "bar")]


# Table candles (flameless LED, IR remote) through an Athom Tasmota IR blaster on the Wi-Fi,
# "Candles IR" at 192.168.86.27 (Sam, Nov 5 2026). Codes learned off the candle remote:
# NEC 32-bit. Repeat 1 sends each press twice so candles at the edge of the beam still catch it.
# ON with PRE-SHOW, stay on through SHOW, OFF with DAYTIME and ALL OFF.
# Nov 19 2026: all three are on the wifi (Sam). "Candles IR" moved from .27 to .74; Candles IR 3 is new.
CANDLE_BLASTERS = ["192.168.86.74", "192.168.86.45", "192.168.86.81"]  # Candles IR, IR 2, IR 3
CANDLE_CODES = {True: "0x10ED00FF", False: "0x10ED40BF"}


# Each ON or OFF goes out as CANDLE_BURSTS pulses, CANDLE_GAP tenths of a second apart, so a
# candle that missed the first one still catches a later one (Sam, Nov 19 2026: "they should
# probably send the pulse multiple times for each on and for each off"). Four pulses, two
# seconds apart, since Dec 14 2026 (Sam: "it should turn them on 4 pulses spaced out and then
# when you turn them off 4 spaced out pulses", then "slower is probably safer let's do 2 second
# pauses"; it was three, half a second apart). The blaster spaces them itself (Tasmota Backlog +
# Delay, in tenths of a second), so a key press is still one quick call to each blaster and the
# last pulse lands about six seconds later. ON and OFF are separate codes, so a repeat can never
# flip a candle back.
CANDLE_BURSTS = 4
CANDLE_GAP = 20  # tenths of a second between pulses: two seconds
# The three blasters take turns instead of all firing at the same instant: the second starts
# 0.6 of a second after the first and the third 1.3 seconds after, so each one's pulses land in
# the quiet between the others' (a pulse lasts well under half a second). Found Dec 14 2026 on
# the crowd camera: with all three firing together ON lit 6 of 6 candles, but OFF left one or two
# lit each time, and each of those went off on the first try from one blaster on its own. A
# candle that sees two blasters at once hears a garble.
CANDLE_STAGGER = [0, 6, 13]  # tenths of a second each blaster waits before its first pulse


def candles(on):
    send = "IRsend " + json.dumps({"Protocol": "NEC", "Bits": 32, "Data": CANDLE_CODES[on], "Repeat": 1},
                                  separators=(",", ":"))
    pulses = f";Delay {CANDLE_GAP};".join([send] * CANDLE_BURSTS)
    out = []
    for ip, wait in zip(CANDLE_BLASTERS, CANDLE_STAGGER):
        body = quote("Backlog " + (f"Delay {wait};" if wait else "") + pulses, safe="")
        out.append(action(HTTP, "get", url=f"http://{ip}/cm?cmnd={body}", header="",
                          jsonResultDataVariable="", result_stringify=True, statusCodeVariable=""))
    return out


CANDLE_COLOR = 0xB06000

# Hubspace LED string light over the sink area (Hubspace app name "Comedy"), run through the
# Hubspace helper on the office PC (av/hubspace/hubspace.py, 127.0.0.1:8794). Sam, Nov 20 2026:
# solid blue at full for showtime ("the current color is great"); other times "bright task
# lighting". ALL OFF turns it off.
HUBSPACE = "http://127.0.0.1:8794"
SINK_LIGHT = "Comedy"
SINK_LOOK = {"day": "brightness=100&color=4000K", "pre": "brightness=100&color=4000K",
             "show": "brightness=100&color=0000FF", "off": "on=0"}


def sink(look):
    return [action(HTTP, "get", url=f"{HUBSPACE}/set?name={quote(SINK_LIGHT)}&{SINK_LOOK[look]}", header="",
                   jsonResultDataVariable="", result_stringify=True, statusCodeVariable="")]



CANDLES_ON = "$(custom:candles) == 1"


def candles_set(on):
    """Candles on or off, remembered in custom:candles so the CANDLES key shows what the deck last did."""
    return candles(on) + [set_number("candles", 1 if on else 0)]


def candles_key():
    """CANDLES on the HOME page (Sam, Nov 19 2026, where PRINT MENUS used to be): a tap flips the
    table candles. IR can't report back, so the key follows what the deck last sent: PRE-SHOW
    turns them on, DAYTIME and ALL OFF turn them off, and so does this key. Amber while on."""
    return button("CANDLES\\nOFF\\ntap for on", bgcolor=DARK,
                  steps=[candles_set(True), candles_set(False)],
                  step_expression=f"{CANDLES_ON} ? 2 : 1",
                  feedbacks=[when(CANDLES_ON, bgcolor=CANDLE_COLOR, color=WHITE, text="CANDLES\\nON\\ntap for off")])


# House-light dimmer knobs on the BAR pages (Sam, Nov 4 2026): knob 1 = TABLES, knob 2 = BAR.
# Turn = 5% per click, push (or tap the strip) = on/off. The house-lights service does the
# maths (/house/step, /house/toggle) and writes each zone's level into custom variables
# house_tables / house_bar so the strip shows it, including changes from the wall or the app.
DIM_STEP = 5


def dimmer_knob(zone):
    return button(
        "",
        turn_right=[house(f"step?zone={zone}&delta={DIM_STEP}")],
        turn_left=[house(f"step?zone={zone}&delta=-{DIM_STEP}")],
        press=[house(f"toggle?zone={zone}")],
    )


def dimmer_strip(zone, name):
    var = f"$(custom:house_{zone})"
    return button(
        f"{name}\\nLIGHTS {var}%\\nturn knob",
        press=[house(f"toggle?zone={zone}")],
        feedbacks=[feedback(INTERNAL, "check_expression", style={"bgcolor": 0x6A5A30, "color": WHITE},
                            expression=f"{var} > 0")],
        bgcolor=DARK,
        size="14",
    )


def bar_knobs():
    """BAR pages: two light dimmers, then MUSIC and GOD MIC as on the 2-mic pages."""
    controls = sound_controls(SOURCES_2)
    for col, (zone, name) in enumerate((("tables", "TABLES"), ("bar", "BAR"))):
        controls[(2, col)] = dimmer_strip(zone, name)
        controls[(3, col)] = dimmer_knob(zone)
    return controls


# Stage lights (Nov 5 2026): the 4 ADJ 12P Hex over a PKnight Art-Net node, driven by a small
# local service on the office PC. GET /stage/<look>?fade=seconds; it writes the look it is on
# into custom variable stage_look so the deck can light up the matching key.
STAGE_URL = "http://127.0.0.1:8792/stage"
STAGE_FADE = 2  # seconds
STAGE_COLOR = 0x2A3F6A
# PRE-SHOW = blue wash, SHOW = warm all around (Sam, Nov 5 2026)
STAGE_PRESHOW = "blue"
STAGE_SHOW = "show"  # white + warm + some amber; "warm" is the deeper amber mood look


def stage(look, fade=STAGE_FADE):
    return action(HTTP, "get", url=f"{STAGE_URL}/{look}?fade={fade}", header="",
                  jsonResultDataVariable="", result_stringify=True, statusCodeVariable="")


def stage_on(look):
    return f"$(custom:stage_look) == '{look}'"


# Look keys: (label, look, colour the key turns while that look is on)
STAGE_LOOKS = [
    ("WASH", "wash", 0x7A6A50),
    ("SHOW", "show", SHOW_COLOR),
    ("WARM", "warm", 0xB06000),
    ("WHITE", "white", 0x9A9A9A),
    ("UV", "uv", 0x4B1E8A),
]
# One COLOR key steps through these, one per press
STAGE_COLORS = [("PINK", "pink", 0xC0307A), ("BLUE", "blue", 0x1F4FC0),
                ("RED", "red", 0xC00000), ("PURPLE", "purple", 0x6A2AA0)]


def stage_look_key(label, look, lit):
    return button(f"STAGE\\n{label}", bgcolor=DARK, size="18", press=[stage(look)],
                  feedbacks=[feedback(INTERNAL, "check_expression", style={"bgcolor": lit, "color": WHITE},
                                      expression=stage_on(look))])


def stage_color_key():
    """Each press moves to the next colour (pink, blue, red, purple); lit in the colour that's on."""
    key = button("STAGE\\nCOLOR\\ntap to step", bgcolor=DARK, size="18", press=[stage(STAGE_COLORS[0][1])],
                 feedbacks=[feedback(INTERNAL, "check_expression",
                                     style={"bgcolor": lit, "color": WHITE, "text": f"STAGE\\n{label}\\ntap for next"},
                                     expression=stage_on(look)) for label, look, lit in STAGE_COLORS])
    for i, (_, look, _) in enumerate(STAGE_COLORS[1:], start=1):
        key["steps"][str(i)] = {"action_sets": {"down": [stage(look)], "up": []}, "options": {"runWhileHeld": []}}
    return key


def stage_keys():
    keys = [stage_look_key(*look) for look in STAGE_LOOKS] + [stage_color_key()]
    keys.append(button("STAGE\\nOFF", bgcolor=DARK, size="18", press=[stage("off")],
                       feedbacks=[feedback(INTERNAL, "check_expression", style={"bgcolor": RED, "color": WHITE},
                                           expression=stage_on("off"))]))
    spots = [(0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
    return dict(zip(spots, keys))


# --------------------------------------------------------------------------
# The four room looks. Each one sets the hallway, plugs, house lights, candles and stage
# together (Sam, Nov 2 2026), remembers itself in room_look so its key can light up, and
# starts or stops the recording: recording runs while the SHOW look is on and at no other time.
# --------------------------------------------------------------------------
# The OBSBOT Tail 2 stage camera. Its address moves at every power cut until the router
# gives it a fixed one: .31, then .27 after the Nov 30 2026 power cut, then .68 after the
# Dec 25 2026 one (the breaker was off for the taproom's new dimmers). That time it also
# came back aimed at the ceiling, and START SHOW's preset call was still going to the old
# address, so the show would have recorded the ceiling. Checked by picture and by serial
# number (av/showcam/showcam.py find) on Dec 25. Reserve the address on the router.
CAMERA_URL = "http://192.168.86.68/camera/sdk"
# The second OBSBOT Tail 2, the crowd camera behind the stage (it arrived Nov 30 2026).
# Its crowd shot is saved as its preset 1, so START SHOW aims it too. At .76 from Dec 1
# 2026, at .70 after the Dec 25 2026 power cut, at .50 since Sam restarted it by hand on
# Dec 28 2026. That restart was the fix for its aim call failing at every show start since
# Dec 22: the part of the camera that moves it had frozen (video kept running), and it
# answered this call with a 500 until it was switched off and on. If that comes back,
# GET <this address>/ptz/preset answers 400 instead of listing its saved shot. Like the
# stage camera, its address can move until the router pins it.
CROWD_CAMERA_URL = "http://192.168.86.50/camera/sdk"


# The one OBS scene a show is recorded on: both cameras, and the only scene with the room's
# sound on it ("Room " and "Audience"). The other scenes ("OBSBOT backup", "Blackmagic wide")
# are picture only. On Nov 20 2026 a test take started while OBS sat on "Blackmagic wide"
# came out silent, and a show started that way would have too, so starting the recording
# now puts OBS back on this scene first. If the scene is ever renamed in OBS, rename it here.
OBS_SHOW_SCENE = "Scene"


def record(on):
    """OBS module v4 "Scene - Set Program Scene" and "Recording - Controls". Start first puts
    OBS on the show scene (see OBS_SHOW_SCENE), then starts the recording, and also points the
    camera at its Stage preset (preset 1, id 0), which undoes any drift: on Nov 8 it followed
    a front table all show. The crowd camera, once it has an address, is aimed the same way."""
    if not on:
        return [action(OBS, "recording", action="stop")]
    return ([action(OBS, "set_scene", scene=OBS_SHOW_SCENE),
             action(OBS, "recording", action="start")]
            + [action(HTTP, "put", url=f"{url}/ptz/preset", body='{"operation":"call","id":0}', header="",
                      contenttype="application/json", jsonResultDataVariable="", result_stringify=True,
                      statusCodeVariable="")
               for url in (CAMERA_URL, CROWD_CAMERA_URL) if url])


# START RECORDING on HOME (Sam, Dec 9 2026: "Add a separate start recording button" ...
# "Sometimes shows won't use our normal lighting"). START SHOW is the key that starts the
# recording, and it also takes the room to our show lights and fades the music, so a show
# with its own lighting was skipping it and going unrecorded. This key starts the recording
# and nothing else: no lights, no music, no mic. While it records the key is red with the
# running time, and a tap asks "STOP THE RECORDING?" first, so a stray press can't cut a show
# short. rec_hand remembers the recording was started this way: DAYTIME and PRE-SHOW then
# leave it running (someone setting the lights by hand mid-show must not stop it). ALL OFF
# still stops it, so a recording nobody stopped ends when the room is closed.
REC_BY_HAND = "$(custom:rec_hand) == 1"
OBS_RECORDING = "$(obs:recording) == 'Recording'"


def without_record_stop(actions):
    """The same actions, minus stopping the recording (fresh copies: every action needs its own id)."""
    return [dict(a, id=_next_id("a")) for a in actions
            if not (a["connectionId"] == OBS and a["definitionId"] == "recording")]


def start_recording_key():
    return button("START\\nRECORDING", bgcolor=GREY,
                  steps=[record(True) + [set_number("rec_hand", 1)], [go(PAGE_REC_STOP)]],
                  step_expression=f"{OBS_RECORDING} ? 2 : 1",
                  feedbacks=[feedback(OBS, "recording",
                                      {"bgcolor": RED, "color": WHITE,
                                       "text": "REC\\n$(obs:recording_timecode)\\ntap = stop"})])


# The barrel room and the check-in table (Sam, Dec 3 2026: "I added govee lights to the
# barrel room, my office and the check in table"). Same Govee cloud API and key. They have
# no keys of their own: DAYTIME and PRE-SHOW on HOME set them and ALL OFF turns them off.
# Sam's office lights are his own and are left off the deck.
BARREL_ROOM_BULBS = {
    "Barrel Room 1": ("H14C0", "02:B1:D4:05:92:C7:AF:84"),
    "Barrel Room 2": ("H14C0", "02:B2:7C:E8:B1:20:7E:AC"),
    "Barrel Room 3": ("H14C0", "02:A7:7C:E8:B1:23:48:88"),
}
# Sam, Dec 3 2026: "The barrel room should have a warm but dim vibe". Edison gold at 20%.
BARREL_ROOM_LOOK = (20, {"rgb": 0xFFA347})
# A light bar on the check-in table, which is in the hallway (Sam, Dec 3 2026), so it goes
# with the hallway: soft warm white by day, and Hallway 1's blue for a show, which is also
# what Sam had it on the day he put it in.
CHECK_IN_TABLE = ("H6022", "86:61:CA:54:03:C6:6C:2C")
CHECK_IN_LOOK = {"day": (30, {"kelvin": 2700}), "pre": (100, {"rgb": 0x0000FF})}


def side_rooms(look):
    """The barrel room and the check-in table for a room look ("day", "pre" or "off"). On,
    then colours, then brightness, with a pause between, like the green room: it goes last
    on a key because the pauses hold back whatever comes after."""
    lights = [*BARREL_ROOM_BULBS.values(), CHECK_IN_TABLE]
    if look == "off":
        return [govee(None, "on_off", "powerSwitch", 0, sku=sku, device=d) for sku, d in lights]
    looks = [BARREL_ROOM_LOOK] * len(BARREL_ROOM_BULBS) + [CHECK_IN_LOOK[look]]
    on, colours, levels = [], [], []
    for (sku, d), (level, colour) in zip(lights, looks):
        on.append(govee(None, "on_off", "powerSwitch", 1, sku=sku, device=d))
        colours.append(govee(None, "color_setting", "colorRgb", colour["rgb"], sku=sku, device=d) if "rgb" in colour
                       else govee(None, "color_setting", "colorTemperatureK", colour["kelvin"], sku=sku, device=d))
        levels.append(govee(None, "range", "brightness", level, sku=sku, device=d))
    return [wait(GREEN_STEP_MS)] + on + [wait(GREEN_STEP_MS)] + colours + [wait(GREEN_STEP_MS)] + levels


def look_daytime():
    return ([a for bulb in HALL_BULBS for a in hall_look(HALL_DAYTIME, bulb)]
            + taproom(True) + closet("day") + sink("day") + plugs(True, DAY_PLUGS) + [house("full")] + candles_set(False)
            + record(False) + [set_var("room_look", "day")])


def look_preshow():
    return ([a for bulb in HALL_BULBS for a in hall_look(HALL_PRESHOW, bulb)]
            + closet("pre") + sink("pre") + plugs(True) + plugs(True, DAY_PLUGS) + house_both(20) + candles_set(True)  # house 20% (Sam, Nov 5 2026)
            + [stage(STAGE_PRESHOW)] + record(False) + [set_var("room_look", "pre")])


def look_show():
    # house lights off (Sam, Nov 2); hallway same as PRE-SHOW (Sam, Nov 5 2026). The stage mic
    # is switched on in case it was left muted.
    return ([a for bulb in HALL_BULBS for a in hall_look(HALL_PRESHOW, bulb)]
            + closet("show") + sink("show") + house_both(0) + [stage(STAGE_SHOW)]
            + [action(XAIR, "mute", mute="1", type="/ch/", num=1)]
            + record(True) + [set_number("rec_hand", 0), set_var("room_look", "show")])


def look_off():
    return ([govee(bulb, "on_off", "powerSwitch", 0) for bulb in HALL_BULBS]
            + taproom(False) + green_room("off") + side_rooms("off") + closet("off") + sink("off") + plugs(False) + plugs(False, DAY_PLUGS) + [house("off")] + candles_set(False)
            + [stage("off")] + record(False) + clock_stop() + [set_number("rec_hand", 0), set_var("room_look", "off")])


def look_is(look):
    return f"$(custom:room_look) == '{look}'"


# What the START SHOW key says (Sam, Nov 13 2026: "it should pull how many guests we are
# waiting on"). av/door-count/door_count.py on the office PC reads the door app's check-ins
# and writes the next show's numbers into the door_* variables, so the key reads
#     START / 8 PM SHOW / 31 TO COME      then      START / 8 PM SHOW / ALL HERE
# With no show left tonight, or a reading more than 3 minutes old (script or internet
# down), it is plain START SHOW: a stale count never sits on the deck. Lines are kept to
# 10 letters so the words stay as big as on the other keys.
DOOR_FRESH = "$(internal:time_unix) - $(custom:door_at) < 180 && $(custom:door_left) >= 0"
START_SHOW_TEXT = (
    "$(custom:room_look) == 'show' ? 'SHOW IS ON\\ntap to open' : "
    f"({DOOR_FRESH}) ? concat('START\\n', $(custom:door_show), ' SHOW\\n', "
    "$(custom:door_left) < 1 ? 'ALL HERE' : concat($(custom:door_left), ' TO COME')) : 'START\\nSHOW'"
)


RESET_SOUND_SETTLE_MS = 1000  # time for the mixer to finish loading the mix before the god mic is switched on


def reset_sound_key():
    """Loads XR18 snapshot 1 "SHOW", the known-good show mix, then switches the god mic back
    on. The saved mix has the god mic muted, from before the mic had its own push-to-talk
    button, so a reset used to silence it (Sam, Jan 1 2027: "fix reset sound"). It is done
    here, a second after the mix loads, and not by re-saving the mix: the mix gets re-saved
    for other reasons and a save made while the GOD MIC key was off would undo it."""
    return button(
        "RESET\\nSOUND\\nshow mix",
        press=[action(XAIR, "load_snap", snap="1"), wait(RESET_SOUND_SETTLE_MS)] + god_mic_live(),
        bgcolor=0x7A3A00,
    )


# --------------------------------------------------------------------------
# Music: Spotify on the office PC, playing into the mixer's MUSIC channel.
# The deck presses the PC's own media keys (play/pause, next, previous), so it cannot yet
# show the song or know whether it is playing.
# --------------------------------------------------------------------------
MEDIA_PLAY_PAUSE, MEDIA_NEXT, MEDIA_PREVIOUS = 179, 176, 177  # Windows media key codes


def media_key(code):
    command = ('powershell -NoProfile -WindowStyle Hidden -Command '
               f'"(New-Object -ComObject WScript.Shell).SendKeys([char]{code})"')
    return action(INTERNAL, "exec", path=f'start "" /min {command}', cwd="", timeout=5000, targetVariable="")


def music_unmute():
    """The old deck "paused" music by muting its channel; make sure that isn't left on."""
    return action(XAIR, "mute", mute="1", **MUSIC["mute_strip"])


def play_pause():
    return [media_key(MEDIA_PLAY_PAUSE), music_unmute()]


# PRE-SHOW makes sure there is music (Sam, Dec 15 2026: "As part of the preshow on the stream
# deck it should make sure music is playing"). The office PC runs its own local file,
# av/music/start-music.ps1: sound output back on the mixer, Spotify opened if it was closed
# and told to play if it was paused. It is a real "play", not the play/pause key, so a second
# press of PRE-SHOW never pauses the music. The deck then un-mutes MUSIC on the mixer.
START_MUSIC = r"C:\Users\Sam\sisyphus-av\music\start-music.ps1"


def music_start():
    command = f'powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{START_MUSIC}"'
    return [action(INTERNAL, "exec", path=f'start "" /min {command}', cwd="", timeout=5000, targetVariable=""),
            music_unmute()]


def preshow_key(text, look, look_actions, lit):
    """PRE-SHOW: music first, then the look. Four choices, because two things can be true when
    it is pressed: a recording was started by hand (leave it running), and the music is still
    faded out from a show that never got END SHOW (fade it back; un-muting alone would leave
    silence). `look_actions` builds the look afresh for each choice: every action needs its own id."""
    def choice(keep_recording, music_is_out):
        actions = look_actions()
        if keep_recording:
            actions = without_record_stop(actions)
        return music_start() + (music_bring_back() if music_is_out else []) + actions
    return button(text, bgcolor=GREY,
                  steps=[choice(False, False), choice(True, False), choice(False, True), choice(True, True)],
                  step_expression=f"({REC_BY_HAND} ? 2 : 1) + ({MUSIC_OUT} ? 2 : 0)",
                  feedbacks=[when(look_is(look), bgcolor=lit, color=WHITE, text=f"{text}\\non now")])


# Music follows the show (Sam, Nov 13 2026: "the music didn't automatically turn down when I
# hit start show"). START SHOW fades the MUSIC channel out on the mixer and END SHOW fades it
# back to where it was. It is done on the mixer, not by pausing Spotify, because the deck can
# only "press play/pause" on the PC: if Spotify were already paused, that would start it.
# The mixer module remembers the level (its own "store" and "recall"), and music_out says the
# music is out, so the MUSIC knob and END SHOW know to bring it back.
MUSIC_OUT = "$(custom:music_out) == 1"
MUSIC_FADE_MS = 3000   # the same 3 seconds the room lights take


def music_fade_out():
    """Remember the MUSIC level, then fade it to silence. Never run this while the music is
    already out: it would remember silence as the level to come back to."""
    return [action(XAIR, "fad_s", store="me", **MUSIC["strip"]),
            action(XAIR, "fad", fad="0.0", duration=MUSIC_FADE_MS, faderLim=True, **MUSIC["strip"]),
            set_number("music_out", 1)]


def music_bring_back(ms=MUSIC_FADE_MS):
    """Fade MUSIC back to the level it had before music_fade_out()."""
    return [action(XAIR, "fad_r", store="me", duration=ms, faderLim=True, **MUSIC["strip"]),
            music_unmute(), set_number("music_out", 0)]


def music_fade_key():
    """MUSIC screen: the same fade by hand, for a night that doesn't use START SHOW."""
    return button("FADE\\nMUSIC\\nOUT", bgcolor=0x16324A,
                  steps=[music_fade_out(), music_bring_back()], step_expression=f"{MUSIC_OUT} ? 2 : 1",
                  feedbacks=[when(MUSIC_OUT, bgcolor=0xB06000, color=WHITE, text="MUSIC OUT\\ntap to\\nbring back")])


# --------------------------------------------------------------------------
# The four knobs and the touch-screen tile above each: MIC, MUSIC, LIGHTS, CLOCK.
# The same on HOME and SHOW, so a knob never changes what it does mid-night.
# --------------------------------------------------------------------------
PAGE_HOME, PAGE_SHOW, PAGE_END, PAGE_MIC, PAGE_MUSIC, PAGE_LIGHTS, PAGE_CLOCK, PAGE_BAR, PAGE_GREEN = 1, 2, 3, 4, 5, 6, 7, 8, 9
PAGE_FRONT, PAGE_FRONT_CLOSE = 10, 11  # the front bar's own small deck
PAGE_REC_STOP = 12  # "STOP THE RECORDING?" for the START RECORDING key
PAGE_MIC_MORE = 13  # mics 5 and 6, opened from the MIC page
MIC = CHANNEL(1)  # the stage mic. Mics 2-4 are on the MIC page, 5 and 6 one tap further.


def main_controls():
    def level_knob(source, push=(), **steps):
        fade = dict(duration=0, faderLim=True, **source["strip"])  # never push past 0 dB
        return button("", press=push, **steps,
                      turn_right=[action(XAIR, source["fader_action"], ticks="2", **fade)],
                      turn_left=[action(XAIR, source["fader_action"], ticks="-2", **fade)])

    def is_muted(source, text):
        return feedback(XAIR, source["mute_feedback"], muted(text), state="1", **source["feedback_strip"])

    both = ("tables", "bar")
    return {
        (2, 0): button("MIC\\nvolume $(xair:f_ch1_p)\\npush = on/off", press=[go(PAGE_MIC)], bgcolor=0x143A1D,
                       feedbacks=[is_muted(MIC, "MIC IS OFF\\npush knob\\nto turn on")]),
        (3, 0): level_knob(MIC, [action(XAIR, "mute", mute="2", **MIC["mute_strip"])]),
        (2, 1): button("MUSIC\\nvolume $(xair:f_ch3_p)\\npush = play/pause", press=[go(PAGE_MUSIC)], bgcolor=0x16324A,
                       feedbacks=[when(MUSIC_OUT, bgcolor=DARK, color=WHITE, text="MUSIC OUT\\nFOR SHOW\\npush = back"),
                                  is_muted(MUSIC, "MUSIC MUTED\\npush knob\\nto turn on")]),
        # Push = play/pause, except while the music is out for the show: then one push brings
        # it back (walk-on music) and the next push is play/pause again.
        (3, 1): level_knob(MUSIC, steps=[play_pause(), music_bring_back(1000)],
                           step_expression=f"{MUSIC_OUT} ? 2 : 1"),
        (2, 2): button("LIGHTS\\n$(custom:house_tables)%\\npush = on/off", press=[go(PAGE_LIGHTS)], bgcolor=DARK,
                       feedbacks=[when("$(custom:house_tables) > 0", bgcolor=0x6A5A30, color=WHITE)]),
        (3, 2): button("", press=[house(f"toggle?zone={z}") for z in both],
                       turn_right=[house(f"step?zone={z}&delta={DIM_STEP}") for z in both],
                       turn_left=[house(f"step?zone={z}&delta=-{DIM_STEP}") for z in both]),
        (2, 3): clock_tile(),
        (3, 3): clock_knob(),
    }


# Which of the two main screens the deck belongs on right now: SHOW while the show look is on,
# HOME the rest of the time. Used as a step picker (1 = first choice, 2 = second).
SHOW_IS_ON_STEP = "$(custom:room_look) == 'show' ? 2 : 1"


def go_main(first=()):
    """Press choices for a key that returns to the main screen: HOME, or SHOW during a show.
    (Not Companion's own "back": that does nothing after a restart, which would strand the
    deck on an extras page.)"""
    return dict(steps=[[*first, go(PAGE_HOME)], [*[dict(a, id=_next_id("a")) for a in first], go(PAGE_SHOW)]],
                step_expression=SHOW_IS_ON_STEP)


def back_key():
    return button("BACK", bgcolor=BACK_GREY, **go_main())


def god_mic_key():
    """The announcer's mic in the office (channel 5). Green while it is live."""
    god = CHANNEL(5)
    return button("GOD MIC\\nIS LIVE\\ntap = off", bgcolor=0x1F7A35,
                  press=[action(XAIR, "mute", mute="2", **god["mute_strip"])],
                  feedbacks=[feedback(XAIR, "ch", {"bgcolor": GREY, "color": WHITE, "text": "GOD MIC\\ntap to talk"},
                                      state="1", **god["feedback_strip"])])


def god_mic_live():
    """Switch the god mic's channel on. The god mic has its own push-to-talk button since
    Dec 21 2026, so a live channel is silent until someone holds the button. PRE-SHOW does
    this so the announcer never has to find the GOD MIC key first (Sam, Dec 29 2026: "The
    god mic can be live during preshow now - added a mic that is push to talk")."""
    return [action(XAIR, "mute", mute="1", **CHANNEL(5)["mute_strip"])]


def look_key(text, look, actions, lit, extra=(), keeps_hand_recording=False):
    """A room-look key: grey until it is the look that is on, then its own colour. With
    keeps_hand_recording, the look leaves a recording started with START RECORDING running."""
    press = (dict(steps=[actions, without_record_stop(actions)], step_expression=f"{REC_BY_HAND} ? 2 : 1")
             if keeps_hand_recording else dict(press=actions))
    return button(text, bgcolor=GREY, **press,
                  feedbacks=[when(look_is(look), bgcolor=lit, color=WHITE, text=f"{text}\\non now"), *extra])


def home_page():
    return {
        "name": "HOME",
        "controls": {
            # the night, left to right
            (0, 0): look_key("DAYTIME", "day", look_daytime() + side_rooms("day"), 0xB08A2E, keeps_hand_recording=True),
            # DAYTIME and PRE-SHOW also set the barrel room and the check-in table.
            # PRE-SHOW also warms up the green room. Only this key does: END SHOW brings the
            # pre-show look back too, and that must not change the scene the comics picked.
            # PRE-SHOW also makes sure music is playing (Sam, Dec 15 2026), and switches the
            # god mic on: its own button keeps it silent until held (Sam, Dec 29 2026). Only
            # this key does, so END SHOW never undoes a GOD MIC key someone tapped off.
            (0, 1): preshow_key("PRE-SHOW", "pre", lambda: god_mic_live() + look_preshow() + green_room("warm") + side_rooms("pre"), 0x8A6400),
            # If the show look is already on (the deck restarted mid-show), a tap only opens
            # the SHOW screen; it does not run the look again. The music fades out with the
            # lights, unless it was already faded out by hand (third choice).
            (0, 2): button(START_SHOW_TEXT, expression=True, bgcolor=SHOW_COLOR,
                           steps=[look_show() + music_fade_out() + [lineup_call("load"), walkon("load"), go(PAGE_SHOW)],
                                  [lineup_call("load"), walkon("load"), go(PAGE_SHOW)],
                                  look_show() + [lineup_call("load"), walkon("load"), go(PAGE_SHOW)]],
                           step_expression=f"$(custom:room_look) == 'show' ? 2 : ({MUSIC_OUT} ? 3 : 1)",
                           feedbacks=[when(look_is("show"), bgcolor=RED, color=WHITE)]),
            (0, 3): look_key("ALL OFF", "off", look_off(), 0x555555, extra=battery_readout("ALL OFF", ("off", 0x555555))),
            (1, 0): god_mic_key(),
            # START RECORDING took NEXT SONG's spot (Sam, Dec 9 2026). NEXT SONG is still one
            # tap away: tap MUSIC above its knob, or FRONT BAR.
            (1, 1): start_recording_key(),
            # PRINT MENUS and REFRESH TV MENU came off the deck (Sam, Nov 19 2026: "we don't need the
            # print and refresh on the main page"); both now sit on the BAR page, and CANDLES
            # took the print spot.
            (1, 2): candles_key(),
            (1, 3): button("FRONT\\nBAR\\n>", bgcolor=0x1E4C7A, press=[go(PAGE_BAR)]),
            **main_controls(),
        },
    }


def show_page():
    """What the deck shows while a show is on. END SHOW is the only way back to HOME, so no
    stray press can bring the house lights up or stop the recording mid-show."""
    return {
        "name": "SHOW",
        "controls": {
            # Orange and saying so if OBS is not recording; a tap then starts it.
            (0, 0): button("SHOW IS ON\\nNOT RECORDING\\ntap = record", bgcolor=0xB06000, press=record(True),
                           feedbacks=[feedback(OBS, "recording",
                                               {"bgcolor": RED, "color": WHITE,
                                                "text": "SHOW IS ON\\nREC\\n$(obs:recording_timecode)"})]),
            (0, 3): button("END\\nSHOW", bgcolor=GREY, press=[go(PAGE_END)], feedbacks=battery_readout("END SHOW")),
            (1, 0): god_mic_key(),
            # Tuesday open mic: who is on and who is next (blank any other night)
            (0, 1): on_now_key(),
            (0, 2): up_next_key(),
            (1, 1): next_comic_key(),
            (1, 2): button("WRAP\\nIT UP", bgcolor=0x8A1C1C, press=clock_wrap(),
                           feedbacks=[when("$(custom:timer_wrap) == 1", bgcolor=0xFF2020, color=WHITE,
                                           text="WRAP IT UP\\nIS ON\\ntap = clear")]),
            (1, 3): button("STOP\\nCLOCK", bgcolor=GREY, press=clock_stop(),
                           feedbacks=[when(CLOCK_RUNNING, bgcolor=0x7A3A00, color=WHITE)]),
            **main_controls(),
        },
    }


def end_show_page():
    """"Are you sure?" NO sits where END SHOW was, so a double tap on END SHOW cancels itself.
    YES brings the pre-show look back (which stops the recording), stops the comic clock,
    fades the music back in if it is still out, and returns to HOME."""
    return {
        "name": "END SHOW?",
        "controls": {
            (0, 0): button("END THE\\nSHOW?", bgcolor=BLACK),
            (0, 3): button("NO\\nGO BACK", bgcolor=BACK_GREY, press=[go(PAGE_SHOW)]),
            (1, 1): button("YES\\nEND SHOW\\nlights up", bgcolor=RED,
                           steps=[look_preshow() + clock_stop() + [set_var("mic", LINEUP_OFF), walkon("stop"), set_number("walkon_playing", 0), go(PAGE_HOME)],
                                  look_preshow() + clock_stop() + music_bring_back()
                                  + [set_var("mic", LINEUP_OFF), walkon("stop"), set_number("walkon_playing", 0), go(PAGE_HOME)]],
                           step_expression=f"{MUSIC_OUT} ? 2 : 1"),
            **main_controls(),
        },
    }


def stop_recording_page():
    """"Are you sure?" for a recording started with START RECORDING. NO sits where that key
    is, so a double tap on it cancels itself. YES stops the recording and nothing else."""
    return {
        "name": "STOP RECORDING?",
        "controls": {
            (0, 0): button("STOP THE\\nRECORDING?", bgcolor=BLACK),
            (1, 1): button("NO\\nKEEP\\nRECORDING", bgcolor=BACK_GREY, press=[go(PAGE_HOME)]),
            (0, 3): button("YES\\nSTOP\\nRECORDING", bgcolor=RED,
                           press=record(False) + [set_number("rec_hand", 0), go(PAGE_HOME)]),
            **main_controls(),
        },
    }


def mic_page():
    """Tap MIC: stage mics 1 to 4, each on its own knob (turn = volume, push or tap = on/off),
    an on/off key for each, RESET SOUND, and the way to mics 5 and 6."""
    return {
        "name": "MIC",
        "controls": {
            (0, 0): back_key(),
            (0, 1): reset_sound_key(),
            (0, 3): button("MICS\\n5 + 6\\n>", bgcolor=0x143A1D, press=[go(PAGE_MIC_MORE)]),
            **show_mute_keys(SOURCES_4),
            **sound_controls(SOURCES_4),
        },
    }


def mic_more_page():
    """MICS 5 + 6 on the MIC screen: those two mics and the god mic, worked the same way (knob =
    volume, key = on/off). The god mic's QUIETER and LOUDER keys were on the MIC screen until
    Dec 29 2026; here it has a knob instead."""
    return {
        "name": "MICS 5 + 6",
        "controls": {
            (0, 0): button("BACK\\nto mics\\n1 to 4", bgcolor=BACK_GREY, press=[go(PAGE_MIC)]),
            **show_mute_keys(SOURCES_MORE),
            **sound_controls(SOURCES_MORE),
        },
    }


# Bluetooth: a receiver on the mixer's line in (Aux In), so a phone or laptop can play in the
# room without the office PC (Sam, Dec 6 2026: "Can we have that volume available to control
# on the stream deck?"). The mixer treats the Aux In as its own strip, with its own actions.
BLUETOOTH_STEP = 3  # percent of the fader per tap, the same as the god mic's keys


def bluetooth_keys():
    """MUSIC screen, bottom row: Bluetooth on/off with its level, QUIETER and LOUDER."""
    fade = dict(duration=0, faderLim=True)  # never push past 0 dB
    blue = 0x1F4E8C
    return {
        (1, 0): button("BLUETOOTH\\nvolume $(xair:f_rtn_aux_p)\\ntap = off", bgcolor=blue,
                       press=[action(XAIR, "usbMute", mute="2")],
                       feedbacks=[feedback(XAIR, "rtn_aux", muted("BLUETOOTH\\nIS OFF\\ntap = on"), state="1")]),
        (1, 2): button("BLUETOOTH\\nQUIETER", bgcolor=blue,
                       press=[action(XAIR, "usbFad_a", ticks=str(-BLUETOOTH_STEP), **fade)]),
        (1, 3): button("BLUETOOTH\\nLOUDER", bgcolor=blue,
                       press=[action(XAIR, "usbFad_a", ticks=str(BLUETOOTH_STEP), **fade)]),
    }


def music_page():
    return {
        "name": "MUSIC",
        "controls": {
            (0, 0): back_key(),
            (0, 1): button("PLAY /\\nPAUSE", bgcolor=0x16324A, press=play_pause()),
            (0, 2): button("NEXT\\nSONG", bgcolor=0x16324A, press=[media_key(MEDIA_NEXT)]),
            (0, 3): button("LAST\\nSONG", bgcolor=0x16324A, press=[media_key(MEDIA_PREVIOUS)]),
            (1, 1): music_fade_key(),
            **bluetooth_keys(),
            **main_controls(),
        },
    }


def bar_page():
    """The front bar's own page (Sam, Nov 19 2026: a "show page" and a "bar page" until the front
    bar gets its own Stream Deck): the bar lights, and the menu keys that came off HOME (Sam: "I
    didn't want the print menu thing to go away completely")."""
    bar_on = "$(custom:bar_look) == 'on'"
    return {
        "name": "BAR",
        "controls": {
            (0, 0): button("BACK", bgcolor=BACK_GREY, press=[go(PAGE_HOME)]),
            (0, 1): button("BAR\\nLIGHTS\\nON", bgcolor=GREY, press=taproom(True),
                           feedbacks=[when(bar_on, bgcolor=0xB06000, color=WHITE, text="BAR\\nLIGHTS\\non now")]),
            (0, 2): button("BAR\\nLIGHTS\\nOFF", bgcolor=GREY, press=taproom(False),
                           feedbacks=[when("$(custom:bar_look) == 'off'", bgcolor=0x555555, color=WHITE, text="BAR\\nLIGHTS\\noff now")]),
            (1, 0): button("NEXT\\nSONG", bgcolor=GREY, press=[media_key(MEDIA_NEXT)]),
            (1, 2): print_menu_key(),
            (1, 3): menu_refresh_key(),
            **main_controls(),
        },
    }


# --------------------------------------------------------------------------
# The front bar's own deck (Sam, Dec 7 2026: "I want to get another stream deck for the front
# bar" ... "It can be more simple as it would just run lights and other basic functions for
# the bar"). A Stream Deck Neo on an Elgato Network Dock: eight keys in two rows, no knobs.
# It lives on its own page (set as that deck's page in Companion > Surfaces) and never shows
# the showroom's pages, so nothing pressed at the front bar can touch the mics, the stage or
# the house lights mid-show. The one key that reaches past the bar is CLOSE UP, which asks
# first and does nothing while a show is on.
# Under the keys the Neo has two touch spots and a small screen; they are left plain until the
# deck is here and we can see how Companion lays them out.
# --------------------------------------------------------------------------
FRONT_TONIGHT_TEXT = (
    f"({DOOR_FRESH}) ? concat($(custom:door_show), ' SHOW\\n', "
    "$(custom:door_left) < 1 ? 'ALL HERE' : concat($(custom:door_left), ' TO COME')) : 'GUESTS\\nno count\\nright now'"
)


def front_bar_page():
    def bar_key(text, look, to, lit):
        return button(f"BAR\\nLIGHTS\\n{text}", bgcolor=GREY, press=taproom(to),
                      feedbacks=[when(f"$(custom:bar_look) == '{look}'", bgcolor=lit, color=WHITE,
                                      text=f"BAR\\nLIGHTS\\n{text.lower()} now")])

    return {
        "name": "FRONT BAR",
        "controls": {
            (0, 0): bar_key("ON", "on", True, 0xB06000),
            (0, 1): bar_key("DIM", "dim", "dim", 0x7A4A10),
            (0, 2): bar_key("OFF", "off", False, 0x555555),
            (0, 3): button("CLOSE UP\\nfront\\nlights off", bgcolor=0x7A1C1C,
                           steps=[[go(PAGE_FRONT_CLOSE)], []], step_expression=SHOW_IS_ON_STEP,
                           feedbacks=[when(look_is("show"), bgcolor=DARK, color=WHITE,
                                           text="CLOSE UP\\nnot during\\nthe show")]),
            (1, 0): print_menu_key(),
            (1, 1): menu_refresh_key(),
            # Reading only: the same guest count the showroom deck's START SHOW key carries.
            (1, 2): button(FRONT_TONIGHT_TEXT, expression=True, bgcolor=DARK),
            # The Neo's little screen is the one spot (2, 1); (2, 2) doesn't exist on it, so
            # the page's name goes here (found when the deck was connected, Dec 13 2026).
            (2, 1): button("FRONT BAR", bgcolor=BLACK),
        },
    }


def front_off():
    """What the front bar's CLOSE UP turns off: the front bar bulbs and the storage closet.
    Nothing of the comedy show: not the showroom, the stage, the hallway, the green room, the
    candles, the recording or the comic's clock (Sam, Dec 16 2026: "The front bar stream deck
    shouldn't be able to do stuff to the comedy show"). It was the showroom deck's ALL OFF
    until then, which worked while doors were open. room_look is left alone too."""
    return taproom(False) + closet("off")


def front_close_page():
    """"Are you sure?" for CLOSE UP. NO sits where CLOSE UP was, so a double tap cancels
    itself. YES turns off the front of the house only (front_off). If a show started while
    this page was up, YES only goes back."""
    return {
        "name": "CLOSE UP?",
        "controls": {
            (0, 0): button("TURN\\nTHE FRONT\\nOFF?", bgcolor=BLACK),
            (0, 3): button("NO\\nGO BACK", bgcolor=BACK_GREY, press=[go(PAGE_FRONT)]),
            (1, 1): button("YES\\nCLOSE UP\\nfront off", bgcolor=RED,
                           steps=[front_off() + [go(PAGE_FRONT)], [go(PAGE_FRONT)]],
                           step_expression=SHOW_IS_ON_STEP),
        },
    }


def lights_page():
    """Tap LIGHTS: the stage looks on the keys, the two house dimmers on knobs 1 and 2, and
    the candles on the touch screen (IR can't report back, so ON and OFF are separate taps)."""
    controls = {(0, 0): back_key(), **stage_keys()}
    for col, (zone, name) in enumerate((("tables", "TABLES"), ("bar", "BAR"))):
        controls[(2, col)] = dimmer_strip(zone, name)
        controls[(3, col)] = dimmer_knob(zone)
    # One CANDLES tap that flips them (the same key as HOME's) made room for the green room
    # (Dec 1 2026); ON and OFF used to be two taps here.
    controls[(2, 2)] = candles_key()
    controls[(2, 3)] = button("GREEN\\nROOM\\n>", bgcolor=0x1F7A35, press=[go(PAGE_GREEN)])
    return {"name": "LIGHTS", "controls": controls}


def green_room_page():
    """LIGHTS > GREEN ROOM: one key per scene, lit while it is the one that is on. PRE-SHOW on
    HOME sets WARM UP and ALL OFF turns the room off; in between whoever is at the deck picks."""
    main = main_controls()
    spots = [(0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
    scenes = ["warm", "bright", "sisyphus", "show", "sunset", "late", "green"]
    controls = {(0, 0): button("BACK", bgcolor=BACK_GREY, press=[go(PAGE_LIGHTS)]),
                **{spot: green_scene_key(scene) for spot, scene in zip(spots, scenes)},
                # the four screen spots are WONKA, SEXY, PARTY and OFF; mic and music stay on
                # their knobs underneath, as on every page
                (2, 0): green_scene_key("wonka"), (2, 1): green_sexy_key(),
                **{spot: main[spot] for spot in ((3, 0), (3, 1))},
                (2, 2): green_scene_key("party"),
                (2, 3): green_off_key()}
    return {"name": "GREEN ROOM", "controls": controls}


def clock_page():
    """Tap CLOCK: one tap picks a set length and returns to the main screen. It does not start
    the clock."""
    spots = [(0, 1), (0, 2), (0, 3), (1, 0), (1, 1), (1, 2), (1, 3)]
    controls = {(0, 0): back_key(), **main_controls()}
    for spot, minutes in zip(spots, CLOCK_PRESETS):
        controls[spot] = button(f"{minutes} MIN\\nSET", bgcolor=GREY,
                                **go_main([set_number("timer_min", minutes)]),
                                feedbacks=[when(f"{_MIN} == {minutes}", bgcolor=0x1F7A35, color=WHITE)])
    return {"name": "CLOCK", "controls": controls}


# --------------------------------------------------------------------------
# PAGES: edit the page functions above. Keys are (row, column).
# --------------------------------------------------------------------------
PAGES = {
    PAGE_HOME: home_page(),
    PAGE_SHOW: show_page(),
    PAGE_END: end_show_page(),
    PAGE_MIC: mic_page(),
    PAGE_MUSIC: music_page(),
    PAGE_LIGHTS: lights_page(),
    PAGE_CLOCK: clock_page(),
    PAGE_BAR: bar_page(),
    PAGE_GREEN: green_room_page(),
    PAGE_FRONT: front_bar_page(),
    PAGE_FRONT_CLOSE: front_close_page(),
    PAGE_REC_STOP: stop_recording_page(),
    PAGE_MIC_MORE: mic_more_page(),
}


GRID = {"minColumn": 0, "maxColumn": 3, "minRow": 0, "maxRow": 3}

# --------------------------------------------------------------------------


def build():
    pages = {}
    for number, page in PAGES.items():
        controls = {}
        for (row, col), control in page["controls"].items():
            controls.setdefault(str(row), {})[str(col)] = control
        pages[str(number)] = {"name": page["name"], "controls": controls, "gridSize": GRID}

    instances = {
        cid: {**info, "config": {}, "isFirstInit": False, "enabled": True, "sortOrder": i}
        for i, (cid, info) in enumerate(CONNECTIONS.items())
    }
    instances[OBS]["config"] = {"host": "127.0.0.1", "port": 4455, "pass": ""}
    instances[HTTP]["config"] = {
        "prefix": "", "proxyAddress": "", "authType": "none",
        "rejectUnauthorized": True, "insecureHTTPParser": False,
    }

    return {
        "version": 12,
        "type": "full",
        "companionBuild": "sisyphus-generator",
        "pages": pages,
        "instances": instances,
        "triggers": {},
        "custom_variables": {
            name: {"description": desc, "defaultValue": default, "persistCurrentValue": False, "sortOrder": i}
            for i, (name, (desc, default)) in enumerate(CUSTOM_VARIABLES.items())
        },
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=2) + "\n")
    print(f"wrote {OUT}")
