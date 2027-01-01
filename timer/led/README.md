# Stage clock (LED)

A red/white LED digital clock that sits on the stage floor facing the comic and
follows the same Stream Deck timer buttons as the timer page.

## Parts (about $70)

- Adafruit Matrix Portal S3 (product 5778)
- 64x32 RGB LED matrix, 4 mm pitch, about 10" x 5" (Adafruit 2278)
- 5 V 4 A USB-C power supply, or any good USB-C charger
- Optional: a small black box or wedge so it tilts up at the comic and the
  audience sees only the back

## Setup (once, about 20 minutes)

1. Press the Matrix Portal onto the panel's **INPUT** header (the arrows on the
   back of the panel point away from it). Screw the panel's red power lead to
   the board's `+5V` post and the black to `GND`.
2. Install CircuitPython 10 for "Adafruit Matrix Portal S3" from
   https://circuitpython.org/board/adafruit_matrixportal_s3/ : plug in USB-C,
   double-click the reset button, drag the .uf2 onto the `MATRIXS3BOOT` drive.
   It reboots as `CIRCUITPY`.
3. Copy everything inside the ready-made kit's `CIRCUITPY` folder
   (`boot.py`, `code.py`, `kevin.py`, `roots.pem`, `settings.toml`, `lib/`) onto the `CIRCUITPY` drive. The kit is
   in the project files at `av/timer/stage-clock-CIRCUITPY.zip`; to rebuild it,
   take `code.py` and `settings.toml` from here and the libraries with
   `circup install adafruit_matrixportal adafruit_display_text adafruit_requests adafruit_connection_manager`.
4. Open `settings.toml` on the drive and fill in the Wi-Fi name and password.
   The board restarts on save.

It shows `WIFI` while connecting, then the timer. The time the comic has done is big on top
and counts up from 0:00; the time left is small underneath ("3:21 LEFT"). Dim gray when
stopped, white while running, red at the light. At 30 seconds left (or when the deck's WRAP IT UP
key is pressed) a present gets wrapped (box drops in, red paper, ribbon, bow), then WRAP IT UP flashes, and the
small line keeps flashing WRAP IT UP. Time added to a running set (deck TIME knob) gets a
rainbow BONUS TIME burst with the added time. Time taken away gets a game-show buzzer: red flashes, a big red X, then the lost time
shakes in red with PENALTY! / BAD COMIC / BOOOOO. Over time, the small line scrolls "YOU BETTER
KNOW WHAT YOU ARE DOING....", then "NO SERIOUSLY.... ARE YOU FAMOUS?" a minute over, with how far
over in between; the big time keeps counting.

## The green room clock

The green room gets the same clock (Sam, Dec 6 2026: "We need a clock in the
green room that matches the stage stuff"): same parts, same kit, same files.
The one difference is a line in that board's `settings.toml`:

    CLOCK_ROOM = "green"

With it the panel is a wall clock while nobody is on stage (the time of day in
blue, AM or PM underneath; it sets itself and handles daylight saving), and the
moment the deck starts a set it becomes the stage clock: time done big, and the
small line trading between "3:21 LEFT" and "ON STAGE". Wrap it up, bonus time,
the penalty buzzer and Kevin all work the same. Both clocks load the same
`code.py` from the site, so they always match.

No panel yet? Any screen works today: open
https://staff.sisyphusbrewing.com/timer/?room=green full screen. It has no
buttons, so nobody in the green room can start or stop the comic's clock.

## Updates over Wi-Fi

`boot.py` checks https://staff.sisyphusbrewing.com/timer/led/ every time the
clock is powered up or RESET is pressed, and swaps in a newer `code.py` or
`kevin.py` by itself. Merge the change and wait a couple of minutes for the site to
publish. You don't need to press RESET: while the clock is stopped (never mid-set) it checks
the site every 2 minutes, and when something changed it shows NEW / UPDATING... and
restarts itself to load it. RESET still works if you want it right away. A file that doesn't download whole or doesn't
compile is skipped, so a bad copy never replaces a good one.

Because the board writes its own files, the computer sees `CIRCUITPY` as
read-only. To copy files over USB (new libraries, Wi-Fi settings), hold
**DOWN** while pressing **RESET**; the drive is writable until the next reset.

Press **UP** for Kevin (`kevin.py`): a pixel guy in a robe with an empty mug
asking for another beer. Press **DOWN** (or UP again) to go back to the timer. Kevin works
even when Wi-Fi doesn't.

## The green room's SNOOZE bar: tonight's show in lights

On the green room clock the SNOOZE bar presses UP. On a show night that puts
tonight's show up (Sam, Dec 30 2026): a curtain opens, TONIGHT, the show's name
rolls by big inside a ring of marquee bulbs, then the showtime (EARLY SHOW and
LATE SHOW when there are two), and the clock comes back by itself after about
15 seconds. Nobody sets it: the clock asks the website's calendar what is on
(`clock_tonight()`, every ten minutes while nobody is on stage). Each show gets
its own colours, picked from its name. A second press during the marquee is
Kevin; DOWN is the clock. A night with no show is Kevin, as is the stage clock
always.

To see a change before it goes on the clocks, draw it as a GIF:
`python timer/led/preview.py out.gif --room green --press 2:UP --tonight '{"shows": [{"title": "Some Comic", "times": ["7:00"]}]}'`
