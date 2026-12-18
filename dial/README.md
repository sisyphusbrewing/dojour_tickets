# Dial a Mood

The wall dial by the green room door (Sam, Dec 2 2026: "an old school push
button type mood setting thing, we can 3d print it, rotary style would be
cool", "Dial a mood", "Maybe a click thing like a sauna?").

Turn the knob to a mood, push SET. Twelve clicks: Off, Warm up, Bright,
Sisyphus, Show time, Sunset, Late night, Actually green, Party, Wonka, Sexy
and Surprise me.

- The dial keeps no scenes. Each click presses that mood's key on the Stream
  Deck's GREEN ROOM page, over the wifi, through Companion on the office PC.
  Change a scene on the deck and the dial changes with it. The Govee key is
  never in this box.
- Turning the knob changes nothing until SET is pushed.
- **Sexy is a trap** (Sam: "warning warning pervert alert"): the lights go
  red, then flash and land on plain white, and the box sounds a siren. During
  a show the deck refuses it and the box stays silent.
- **Surprise me** picks one of the colourful moods at random. It never picks
  Off, Bright, Show time or Sexy.
- The SET button is lit while the dial has wifi and dark when it doesn't. A
  low beep and three slow blinks mean the office PC didn't answer.

`test_dial.py` (in the main test run) checks that every click points at the
right key on the deck that is really built.

## Parts

- Seeed XIAO ESP32C3 (the brains; USB-C for power)
- 12-position rotary switch, 1 pole, panel mount, solder lugs: Electroswitch
  C5P0112N-A (DigiKey 451-1027-ND), with its stop set to all 12 positions.
  DigiKey's page says a 1/4 inch (6.35 mm) shaft with a flat, 14.3 mm long,
  a 9.8 mm hole in the panel and 20 mm of body behind it. Measure the real
  one before drawing the plate.
- 30 mm arcade button with a light in it (Adafruit 3488, yellow; 30 mm hole)
- A small piezo buzzer, the plain kind with no circuit of its own (TDK
  PS1240P02BT)
- Eleven 1k resistors, one 4.7k, one more 1k, and one small NPN transistor
  (2N3904 or 2N2222) for the button's light
- A USB-C cable and any 5 V phone charger

## Wiring

**Worked out on paper on Dec 2 2026 and not yet tried on real parts.** Try it
loose on the bench before anything goes in the box.

| From | To |
|---|---|
| Rotary switch: a 1k resistor from each outer lug to the next (eleven in all, lug 1 to lug 12) | |
| Rotary switch lug 1 (the OFF click) | GND |
| Rotary switch lug 12 (the SURPRISE ME click) | 4.7k resistor, then 3V3 |
| Rotary switch middle (common) lug | D1 |
| SET button switch, one side | D2 |
| SET button switch, other side | GND |
| D3 | 1k resistor, then the transistor's base |
| Transistor emitter | GND |
| Transistor collector | the button light's − leg |
| The button light's + leg | 5V |
| Buzzer | D4 and GND |

The resistor chain turns the knob's twelve clicks into twelve voltages on one
wire, so the switch needs three wires to the board instead of thirteen. D0,
D8 and D9 are left empty on purpose: the chip reads them when it powers up.

If the moods come out mirrored (Warm up where Surprise me should be), the
switch's lugs run the other way round: swap the GND wire and the 4.7k wire.

## Build

    cp include/secrets.example.h include/secrets.h   # fill in the club wifi
    pio run -t upload

The office PC's address is in `include/config.h`.

## First load and bench test (learned on the real parts, Dec 17 2026)

- **Clip the antenna on.** The board has none built in. Without the stick-on
  antenna it joined the wifi slowly and lost a press now and then; with it, it
  joins at once. The antenna rides inside the back box.
- **The computer only sees the board with B held.** Hold the tiny B button
  while plugging the USB-C cable in, let go after two seconds. A cable that
  only charges shows a red light on the board and nothing on the computer.
- **The board says what it sees** once a second on the USB cable (115200):
  `dial: 423 mV, BRIGHT, wifi up, button up`. Each click is about 210 mV
  above the last one, OFF near 0. Every click reading 0 means the knob's
  chain is not getting its 3.3 V or a joint is loose.
- **What the SET light says after a push:** one quick blink and a short high
  beep is "done". Three slow blinks and a low beep is "nobody answered": the
  office PC or Companion is off, or the address in `include/config.h` is
  wrong.
