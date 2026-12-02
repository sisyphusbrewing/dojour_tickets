// Dial a Mood: where things are wired and where the deck lives.
#pragma once

// Companion on the office PC. The dial presses the deck's GREEN ROOM keys
// there, so the scenes are kept in one place (the deck) and the Govee key
// never has to live in this box. If the office PC's address changes, change
// it here and flash again.
#define COMPANION_HOST "192.168.86.42"
#define COMPANION_PORT 8000

// Pins, by the names printed on the XIAO ESP32C3. D0 (GPIO2), D8 and D9 are
// left alone on purpose: the chip reads them at power-up to decide how to
// start, and a switch holding one low would stop it starting.
#define PIN_DIAL   3   // D1 / A1: the rotary switch's middle lug (see README, "Wiring")
#define PIN_BUTTON 4   // D2: SET button, other side to GND
#define PIN_LAMP   5   // D3: the button's light, through a small transistor
#define PIN_BUZZER 6   // D4: piezo buzzer, other leg to GND
