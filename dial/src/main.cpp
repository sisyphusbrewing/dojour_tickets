// Dial a Mood: the wall dial by the green room door (Sam, Dec 2 2026: "an old
// school push button type mood setting thing ... rotary style would be cool",
// "Dial a mood", "Maybe a click thing like a sauna?").
//
// Turn the knob to a mood, push SET. The dial then presses that mood's key on
// the Stream Deck's GREEN ROOM page, over the wifi, through Companion on the
// office PC. So a mood is defined once, on the deck, and this box holds no
// Govee key. Turning the knob alone changes nothing.
#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include "config.h"
#include "secrets.h"
#include "moods.h"

static String companion(const char *path) {
  return String("http://") + COMPANION_HOST + ":" + COMPANION_PORT + path;
}

static void lamp(bool on) { digitalWrite(PIN_LAMP, on ? HIGH : LOW); }

static void beep(int hz, int ms) { tone(PIN_BUZZER, hz, ms); delay(ms); noTone(PIN_BUZZER); }

static void blink(int times, int ms) {
  for (int i = 0; i < times; i++) { lamp(false); delay(ms); lamp(true); delay(ms); }
}

// Keep the wifi up. The lamp is dark while there is no wifi, so a dead dial
// looks dead instead of looking ready.
static bool online() {
  if (WiFi.status() == WL_CONNECTED) return true;
  lamp(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(250);
  return WiFi.status() == WL_CONNECTED;
}

// The click the knob is on now: the middle of five readings, so one noisy
// reading can't pick the mood next door. -1 while between clicks.
static int last_mv = 0;   // the last reading, kept for the once-a-second line on the USB cable
static int read_click() {
  int v[5];
  for (int &x : v) { x = analogReadMilliVolts(PIN_DIAL); delay(2); }
  for (int i = 0; i < 5; i++) for (int j = i + 1; j < 5; j++) if (v[j] < v[i]) { int t = v[i]; v[i] = v[j]; v[j] = t; }
  last_mv = v[2];
  return click_from_mv(v[2]);
}

static bool press_key(int row, int col) {
  HTTPClient http;
  http.setConnectTimeout(3000);
  http.setTimeout(4000);
  char path[48];
  snprintf(path, sizeof path, "/api/location/%d/%d/%d/press", GREEN_PAGE, row, col);
  http.begin(companion(path));
  int code = http.POST("");
  http.end();
  return code == 200;
}

// Is a show on? The deck knows (its room_look). If we can't ask, say no show:
// the deck's own SEXY key refuses during a show anyway, this only decides
// whether the box makes a noise.
static bool show_is_on() {
  HTTPClient http;
  http.setConnectTimeout(2000);
  http.setTimeout(2000);
  http.begin(companion("/api/custom-variable/room_look/value"));
  bool show = http.GET() == 200 && http.getString().indexOf("show") >= 0;
  http.end();
  return show;
}

// "Warning warning pervert alert" (Sam, Dec 2 2026). The lights do their own
// alarm from the deck; this is the box's part, timed to start when the lights
// stop pretending.
static void pervert_alert() {
  delay(2500);
  for (int i = 0; i < 6; i++) { lamp(false); beep(1900, 160); lamp(true); beep(1300, 160); }
}

static void set_mood(int click) {
  bool trap = click == SEXY;
  if (click == SURPRISE) click = surprise_pick(esp_random());
  const Mood &m = MOODS[click];
  if (!online()) { beep(220, 500); return; }
  bool quiet = trap && show_is_on();       // never a siren backstage mid-show
  if (!press_key(m.row, m.col)) {          // the office PC or Companion is off
    Serial.println("SET: the office PC did not answer");
    blink(3, 300); beep(220, 500);
    return;
  }
  if (quiet) { blink(2, 120); return; }
  if (trap) { pervert_alert(); return; }
  Serial.printf("SET: done, pressed %s\n", m.name);
  beep(1568, 70);                          // a small "done"
  blink(1, 90);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_LAMP, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  analogSetPinAttenuation(PIN_DIAL, ADC_11db);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  lamp(online());
}

void loop() {
  static uint32_t checked = 0;
  static int click = 0;
  if (millis() - checked > 5000) { checked = millis(); lamp(online()); }

  int now = read_click();
  if (now >= 0) click = now;               // between clicks: keep the last good one

  // Once a second, say on the USB cable what the dial sees, so a wiring
  // mistake can be found from a computer without opening the box (Dec 17
  // 2026, first bench test). No names or passwords: the wifi is only up/down.
  static uint32_t said = 0;
  if (millis() - said > 1000) {
    said = millis();
    Serial.printf("dial: %d mV, %s%s, wifi %s, button %s\n", last_mv, now >= 0 ? "" : "between clicks, last ",
                  MOODS[click].name, WiFi.status() == WL_CONNECTED ? "up" : "down",
                  digitalRead(PIN_BUTTON) == LOW ? "down" : "up");
  }

  if (digitalRead(PIN_BUTTON) == LOW) {
    delay(30);                             // a real press, not a bounce
    if (digitalRead(PIN_BUTTON) == LOW) {
      Serial.printf("SET: %s\n", MOODS[click].name);
      set_mood(click);
      while (digitalRead(PIN_BUTTON) == LOW) delay(10);   // one press, one mood
    }
  }
  delay(15);
}
