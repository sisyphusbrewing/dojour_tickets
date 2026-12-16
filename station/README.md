# The Boulder (gift card station)

The touch screen at the front bar that makes and reads the tap gift cards
(Sam, Nov 18 2026). It does what `/gift/` does on a staff phone, plus making
a new card from a blank in one go:

1. **New card**: tap New card, type the amount, then the number printed on
   the front of the card ("No number on it" for a card without one, which
   gets the next free number), and set the blank card on the boulder. The
   station makes exactly that card (`gift_card_new(number)`), writes its link,
   reads it back, locks it, and puts the money on (`gift_card_load()`). Then
   it says: ring that amount on the "Gift card" item in GoTab.
2. **Any gift card**: set it on the boulder to see its number and balance,
   then Add or Take off. Undo works for two minutes, same as the phone page.

The database rules are the same ones the phone page follows
(`supabase/migrations/20261118*_gift_*.sql`). This screen only shows and asks.

## Parts

- Waveshare ESP32-S3-Touch-LCD-4.3 (the screen and the brains)
- PN532 card reader, **set to serial mode** (HSU: both DIP switches off)
- NTAG215 blank white cards
- MonkMakes NeoPixel LED bar (10 LEDs), the footlight under the little man
- A USB-C plug with screw terminals (or a spare USB cable, cut), for the
  reader's two data wires
- No buzzer: the board has no pin left for one (see `include/config.h`)

## Wiring

**Worked out from Waveshare's schematic on Nov 23 2026 and not yet tried on
the real board.** Try it loose on the bench before anything goes in the box.

The screen board has two USB-C sockets on one edge. Power goes in the one
marked **UART**. The one marked **USB** carries the card reader's wires.

Why so roundabout: the reader can't go on the board's I2C plug (it answers at
address 0x24, the same as the board's own CH422G chip, which runs the
backlight and the touch reset), and the board's serial pins (GPIO43/44) only
go to the chip behind the UART socket, with nowhere to hook a wire. The two
data lines of the USB socket are GPIO19 and GPIO20, and the station doesn't
need them for USB, so the reader talks there.

| From | To |
|------|----|
| USB socket, D- (white wire in a USB cable), GPIO19 | reader TXD |
| USB socket, D+ (green wire), GPIO20 | reader RXD |
| USB socket, GND (black wire) | reader GND |
| USB socket, 5 V (red wire) | nothing: cap it or tape it off, it is live |
| Sensor plug, 3.3 V | reader VCC, and the LED bar's power |
| Sensor plug, GND | LED bar GND |
| Sensor plug, signal (GPIO6) | LED bar data in |

The reader gets 3.3 V, not 5 V, on purpose: its serial lines then stay at
3.3 V, which is all the screen board's pins take. The LED bar runs off the
same 3.3 V and is kept dim (`LED_BRIGHTNESS`) so it doesn't load the board.

If the reader isn't answering, the home screen says so and the station looks
for it again every ten seconds.

## Flashing it

1. Install PlatformIO (`pip install platformio`).
2. Copy `include/secrets.example.h` to `include/secrets.h` and put in the
   club wifi. `secrets.h` is gitignored; never commit it (this repo is public).
3. Plug the board's **UART** socket into the computer with a USB-C cable that
   carries data, and run `pio run -t upload` in this folder.
4. On first start the screen asks a manager to sign the station in. Use the
   station's own staff login. The station keeps only a sign-in token, not the
   password. To end it, change that login's password.

The sign-in screen has a line that says whether the wifi is connected and
whether the card reader is answering, so the wiring can be checked before the
station has a login. The same comes out of the UART socket as start-up
messages (115200 baud: `wifi: ...`, `reader: ...`, `station: ...`), never the
wifi name or password.

The picture is turned half way round (`SCREEN_TURNED` in `include/config.h`)
because that is how the screen sits in the Boulder: on the bench, stand the
board with its USB-C sockets on the left.

## Testing on a spare card

`LOCK_CARDS` in `include/config.h` locks every card after writing it, so
nobody can change its link with a phone. Locking can't be undone. Set it to 0
only while trying things on a spare blank, and back to 1 before real cards.

## Checking the card code without the hardware

`test/host/` runs the card code on a computer:

- `reader_test.cpp` runs `src/reader.cpp` against a pretend card: blank card
  found, link written, read back, locked, read as ours, a locked card
  refused, someone else's card refused.
- `pn532_test.cpp` runs `src/pn532.cpp` (how the station talks to the reader
  over its two serial wires) against a pretend reader chip: old bytes left in
  the line, an answer that never comes, a garbled answer, a reader that isn't
  there.

      g++ -std=c++17 -Itest/host -Iinclude -Isrc test/host/reader_test.cpp test/host/pn532_fake.cpp src/reader.cpp -o /tmp/reader_test && /tmp/reader_test
      g++ -std=c++17 -Itest/host -Iinclude -Isrc test/host/pn532_test.cpp src/pn532.cpp -o /tmp/pn532_test && /tmp/pn532_test

## When a card does nothing

While it runs, the station prints one line every five seconds out of the UART
socket (115200), and a line for each card set down. Never what is on a card.

    reader: 120 asked, 120 acknowledged, 120 answered, 31 pages, 0 refused, 2 cards seen
    card: a blank one (chip 0044/00, 7-byte id)
    card: some other card (chip 0004/08, 4-byte id; couldn't read it (reader code 14))

How to read the counts:

- **asked climbs alone:** the reader isn't hearing the station. A plug or a
  wire (the screen says "The card reader isn't answering" too).
- **asked, acknowledged and answered climb together, cards seen stays 0 with a
  card on it:** the wires are fine and the reader can't sense the card. Look
  for metal first. On Sam's bench (Nov 25 2026) the reader lay on a thin mat
  on a steel table and saw nothing; on a book, clear of the steel, it read
  every page first try. Keep the reader a couple of inches from any sheet of
  metal, in the Boulder and on the bench.
- **cards seen climbs but the card is turned away:** the words in brackets say
  why. Chip 0044/00 with a 7-byte id is the kind our cards are; 0004/08 is the
  white card that comes in the bag with the reader, which can't be a gift
  card. "refused" counts pages the card didn't give up; a few now and then
  are retried without anyone noticing, a lot means the card is too far away
  or moving.
- **"couldn't read all of it" again and again, stopping at a different page
  each time:** the reader finds the card and loses it part way, a weak
  signal. The brackets give the reader's code for the page that stopped it
  and, when it differs, the code from that page's first try ("reader code
  27, first 01"). 27 alone only says the card was gone by the last try; the
  first code says why it went (01: it stopped answering, 02/03/05: its answers
  were damaged on the way). Since Dec 4 2026 the station reads a card four
  pages per question (8 questions for the whole link instead of 31), so a
  weak signal has far fewer chances to cut it off.
  A read that fails is also tried again by itself about a second later, up
  to five times, while the card lies there ("card: reading it again", and
  "try 3" on the line of a card that needed three); the screen says "Reading
  the card..." meanwhile.
  A card just sensed gets a third of a second to land before its first read,
  and while writing a card the station keeps looking for it for up to a
  second and a half after a failed step before trying that step again.
  A card that can't be found again after a failed read (it often can't, until
  it is lifted) gets the same thing done for it: the reader's radio is
  switched off for a moment and on again. "found again after resting the
  radio" on a card's line says that worked.

## New software over the wifi

Sam, Dec 15 2026: "Can't we change the software over the network for the
boulder?" Yes, once the station carries a build with `OTA_PASS` set in
`include/secrets.h` (one last load by USB cable). After that, from a computer
on the club network with that same `secrets.h`:

    pio run -t upload --upload-protocol espota --upload-port boulder.local --upload-flags --auth=<the password>

(or the station's address in place of `boulder.local`). The station only
listens while its home or sign-in screen is up and nobody has touched it for
three seconds, so a load can't cut in while a card is being made; the screen
says "New software is loading..." and it restarts by itself. A load that
fails part way leaves the old software running. Without `OTA_PASS` the
station takes software by USB only. The password stays in `secrets.h` on the
loading computer, never in this repo.
