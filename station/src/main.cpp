// The Boulder: the gift card station at the front bar (Sam, Nov 18 2026: "a
// fun thing for the front ... with the boulder and the touch screen so people
// can type the amount in and hit add and write the card right there").
//
// What it does:
//   New card     tap New card, type the amount, type the number printed on
//                the card (or say it has none), set the blank card on the
//                boulder. The station makes the card in the database, writes
//                its link on the card, reads it back, locks it, and puts the
//                money on. Then: "Ring $25 on the Gift card item in GoTab."
//   A card       set any gift card on the boulder: its number and balance,
//                with Add and Take off.
//   Undo         every Add or Take off can be undone for two minutes.
//
// The rules (who may do what, never below $0, $500 at a time, nothing ever
// deleted) live in the database (supabase/migrations/2026111800*_gift_*.sql),
// the same ones the /gift/ page follows. This screen only shows and asks.
// The station signs in with its own staff login, typed once by a manager.
#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoOTA.h>
#include <lvgl.h>
#include "board.h"
#include "config.h"
#include "feedback.h"
#include "reader.h"
#include "secrets.h"
#include "supa.h"

// ---------- what the screen is doing ----------
enum Screen { S_SIGNIN, S_HOME, S_AMOUNT, S_NUMBER, S_WAIT_BLANK, S_CARD, S_DONE, S_MSG };
enum Mode { M_NEW, M_ADD, M_TAKE };

static Screen screen = S_HOME;
static Mode mode = M_NEW;
static long cents = 0;                 // the amount being typed
static uint32_t touchedAt = 0;         // for going back home when left alone
static bool readerOk = false;

// The card on screen.
static String cardCode;
static int cardNumber = 0;
static long cardBalance = 0;           // cents
static bool cardActive = true;

// A new card being made: the database row exists once newCode is set.
static String newCode;
static int newNumber = 0;
// The number printed on the front of the blank in the bartender's hand (Sam,
// Dec 15 2026: "we should put that on the front going forward"). 0 means the
// card has no number printed on it and gets the next free one.
static long printedNumber = 0;
static uint8_t newUid[7];
static uint8_t newUidLen = 0;

static long undoMove = 0;              // the last change, for Undo
static uint32_t undoUntil = 0;

// LVGL calls back in the middle of drawing, so buttons only leave a note here
// and loop() acts on it.
enum Act { A_NONE, A_NEW, A_ADD, A_TAKE, A_HOME, A_CONFIRM, A_UNDO, A_SIGNIN, A_KEY, A_QUICK, A_NUMBER_OK, A_NO_NUMBER };
static volatile Act act = A_NONE;
static intptr_t actArg = 0;

// Signing in.
static lv_obj_t *taUser = nullptr, *taPass = nullptr;
static lv_obj_t *amountLabel = nullptr;
static lv_obj_t *numberLabel = nullptr;
static lv_obj_t *signinStatus = nullptr;   // the "Wifi ... Card reader ..." line on the sign-in screen
static String signinErr;

// ---------- money as text ----------
static String money(long c) {
  char b[24];
  snprintf(b, sizeof b, "$%ld.%02ld", c / 100, labs(c) % 100);
  return b;
}
static long to_cents(JsonVariant v) { return lround(v.as<double>() * 100.0); }

// ---------- look ----------
static const lv_color_t SLATE = lv_color_hex(0x4A6378);
static const lv_color_t INK = lv_color_hex(0x2B2929);
static const lv_color_t GOOD = lv_color_hex(0x2E7D4F);
static const lv_color_t BAD = lv_color_hex(0xB3261E);

static void on_click(lv_event_t *e) {
  touchedAt = millis();
  act = (Act)(intptr_t)lv_event_get_user_data(e);
  actArg = (intptr_t)lv_obj_get_user_data(lv_event_get_target(e));
}

static lv_obj_t *new_screen() {
  signinStatus = nullptr;   // it belonged to the screen being replaced
  lv_obj_t *s = lv_obj_create(NULL);
  lv_obj_set_style_bg_color(s, INK, 0);
  lv_obj_set_style_text_color(s, lv_color_white(), 0);
  lv_obj_clear_flag(s, LV_OBJ_FLAG_SCROLLABLE);
  return s;
}
static lv_obj_t *label(lv_obj_t *p, const String &t, const lv_font_t *f, lv_align_t al, int x, int y) {
  lv_obj_t *l = lv_label_create(p);
  lv_label_set_text(l, t.c_str());
  lv_obj_set_style_text_font(l, f, 0);
  lv_obj_set_style_text_align(l, LV_TEXT_ALIGN_CENTER, 0);
  lv_obj_align(l, al, x, y);
  return l;
}
static lv_obj_t *button(lv_obj_t *p, const String &t, Act a, lv_color_t c, int w, int h, lv_align_t al, int x, int y, intptr_t arg = 0) {
  lv_obj_t *b = lv_btn_create(p);
  lv_obj_set_size(b, w, h);
  lv_obj_align(b, al, x, y);
  lv_obj_set_style_bg_color(b, c, 0);
  lv_obj_set_style_radius(b, 16, 0);
  lv_obj_set_user_data(b, (void *)arg);
  lv_obj_add_event_cb(b, on_click, LV_EVENT_CLICKED, (void *)(intptr_t)a);
  lv_obj_t *l = lv_label_create(b);
  lv_label_set_text(l, t.c_str());
  lv_obj_set_style_text_font(l, &lv_font_montserrat_28, 0);
  lv_obj_center(l);
  return b;
}
static void show(lv_obj_t *s, Screen which) {
  lv_scr_load_anim(s, LV_SCR_LOAD_ANIM_FADE_ON, 150, 0, true);
  screen = which;
  touchedAt = millis();
}
// Put a "working" note up and draw it now, before a slow call.
static void busy(const String &t) {
  lv_obj_t *s = new_screen();
  label(s, t, &lv_font_montserrat_36, LV_ALIGN_CENTER, 0, 0);
  lv_scr_load(s);
  lv_refr_now(NULL);
}

// ---------- screens ----------
static void show_home() {
  lv_obj_t *s = new_screen();
  label(s, "SISYPHUS GIFT CARDS", &lv_font_montserrat_20, LV_ALIGN_TOP_MID, 0, 26);
  label(s, readerOk ? "Set a card on the boulder" : "The card reader isn't answering.\nCheck its wires.",
        &lv_font_montserrat_48, LV_ALIGN_CENTER, 0, -40);
  label(s, "to see what's on it", &lv_font_montserrat_28, LV_ALIGN_CENTER, 0, 30);
  button(s, "New card", A_NEW, SLATE, 340, 90, LV_ALIGN_BOTTOM_MID, 0, -36);
  newCode = ""; newNumber = 0; newUidLen = 0; printedNumber = 0;
  fx_idle();
  show(s, S_HOME);
}

static void show_msg(const String &t, bool bad = true) {
  lv_obj_t *s = new_screen();
  lv_obj_t *l = label(s, t, &lv_font_montserrat_36, LV_ALIGN_CENTER, 0, -50);
  lv_obj_set_width(l, 720);
  lv_label_set_long_mode(l, LV_LABEL_LONG_WRAP);
  button(s, "OK", A_HOME, bad ? BAD : SLATE, 260, 84, LV_ALIGN_BOTTOM_MID, 0, -36);
  if (bad) fx_error();
  show(s, S_MSG);
}

static void update_amount() {
  if (amountLabel) lv_label_set_text(amountLabel, money(cents).c_str());
}

static void show_amount(Mode m) {
  mode = m;
  cents = 0;
  lv_obj_t *s = new_screen();
  String head = m == M_NEW ? "New card: how much goes on it?"
              : m == M_ADD ? "Add to card #" + String(cardNumber)
              : "Take off card #" + String(cardNumber) + "  (it has " + money(cardBalance) + ")";
  label(s, head, &lv_font_montserrat_28, LV_ALIGN_TOP_LEFT, 30, 24);
  amountLabel = label(s, "$0.00", &lv_font_montserrat_48, LV_ALIGN_TOP_LEFT, 30, 90);

  const int quick[] = QUICK_AMOUNTS;
  for (int i = 0; i < 3; i++)
    button(s, "$" + String(quick[i]), A_QUICK, SLATE, 110, 64, LV_ALIGN_TOP_LEFT, 30 + i * 122, 180, quick[i] * 100);
  if (m == M_TAKE && cardBalance > 0)
    button(s, "All of it", A_QUICK, SLATE, 352, 64, LV_ALIGN_TOP_LEFT, 30, 256, cardBalance);

  // The number pad on the right. Typing shifts in from the cents: 2 5 0 0 is $25.00.
  static const char *keys[] = {"1", "2", "3", "\n", "4", "5", "6", "\n", "7", "8", "9", "\n", "00", "0", LV_SYMBOL_BACKSPACE, ""};
  lv_obj_t *pad = lv_btnmatrix_create(s);
  lv_btnmatrix_set_map(pad, keys);
  lv_obj_set_size(pad, 360, 330);
  lv_obj_align(pad, LV_ALIGN_TOP_RIGHT, -20, 20);
  lv_obj_set_style_text_font(pad, &lv_font_montserrat_36, 0);
  lv_obj_add_event_cb(pad, [](lv_event_t *e) {
    lv_obj_t *o = lv_event_get_target(e);
    const char *t = lv_btnmatrix_get_btn_text(o, lv_btnmatrix_get_selected_btn(o));
    if (!t) return;
    touchedAt = millis();
    if (!strcmp(t, LV_SYMBOL_BACKSPACE)) cents /= 10;
    else if (cents < 100000) cents = cents * (t[1] ? 100 : 10) + atoi(t);
    if (cents > 99999) cents = 99999;
    update_amount();
  }, LV_EVENT_VALUE_CHANGED, nullptr);

  String go = m == M_TAKE ? "Take off" : m == M_ADD ? "Add" : "Next";
  button(s, "Cancel", A_HOME, lv_color_hex(0x555050), 200, 84, LV_ALIGN_BOTTOM_LEFT, 30, -24);
  button(s, go, A_CONFIRM, m == M_TAKE ? BAD : GOOD, 360, 84, LV_ALIGN_BOTTOM_RIGHT, -20, -24);
  show(s, S_AMOUNT);
}

// New card, second question: which number is printed on it? The database
// makes exactly that card, so the number on the front is the number in the
// system. A card with no number printed (the first sheets, Dec 15 2026) takes
// the next free number, as every card did before.
static void update_number() {
  if (numberLabel) lv_label_set_text(numberLabel, printedNumber > 0 ? ("#" + String(printedNumber)).c_str() : "#");
}

static void show_number() {
  printedNumber = 0;
  lv_obj_t *s = new_screen();
  label(s, "What number is printed\non the card?", &lv_font_montserrat_28, LV_ALIGN_TOP_LEFT, 30, 24);
  numberLabel = label(s, "#", &lv_font_montserrat_48, LV_ALIGN_TOP_LEFT, 30, 110);
  label(s, money(cents) + " goes on it", &lv_font_montserrat_20, LV_ALIGN_TOP_LEFT, 30, 190);
  button(s, "No number on it", A_NO_NUMBER, SLATE, 352, 64, LV_ALIGN_TOP_LEFT, 30, 256);

  static const char *keys[] = {"1", "2", "3", "\n", "4", "5", "6", "\n", "7", "8", "9", "\n", " ", "0", LV_SYMBOL_BACKSPACE, ""};
  lv_obj_t *pad = lv_btnmatrix_create(s);
  lv_btnmatrix_set_map(pad, keys);
  lv_obj_set_size(pad, 360, 330);
  lv_obj_align(pad, LV_ALIGN_TOP_RIGHT, -20, 20);
  lv_obj_set_style_text_font(pad, &lv_font_montserrat_36, 0);
  lv_obj_add_event_cb(pad, [](lv_event_t *e) {
    lv_obj_t *o = lv_event_get_target(e);
    const char *t = lv_btnmatrix_get_btn_text(o, lv_btnmatrix_get_selected_btn(o));
    if (!t || t[0] == ' ') return;
    touchedAt = millis();
    if (!strcmp(t, LV_SYMBOL_BACKSPACE)) printedNumber /= 10;
    else if (printedNumber < 10000) printedNumber = printedNumber * 10 + atoi(t);   // the database takes 1 to 99999
    update_number();
  }, LV_EVENT_VALUE_CHANGED, nullptr);

  button(s, "Cancel", A_HOME, lv_color_hex(0x555050), 200, 84, LV_ALIGN_BOTTOM_LEFT, 30, -24);
  button(s, "Next", A_NUMBER_OK, GOOD, 360, 84, LV_ALIGN_BOTTOM_RIGHT, -20, -24);
  show(s, S_NUMBER);
}

static void show_wait_blank(const String &note = "") {
  lv_obj_t *s = new_screen();
  if (note.length()) {
    lv_obj_t *n = label(s, note, &lv_font_montserrat_28, LV_ALIGN_BOTTOM_MID, 0, -140);
    lv_obj_set_style_text_color(n, lv_color_hex(0xFF8A80), 0);
  }
  label(s, money(cents) + (printedNumber > 0 ? " on new card #" + String(printedNumber) : String(" on a new card")),
        &lv_font_montserrat_28, LV_ALIGN_TOP_MID, 0, 30);
  label(s, "Set a blank card\non the boulder", &lv_font_montserrat_48, LV_ALIGN_CENTER, 0, -20);
  button(s, "Cancel", A_HOME, lv_color_hex(0x555050), 260, 84, LV_ALIGN_BOTTOM_MID, 0, -36);
  show(s, S_WAIT_BLANK);
}

static void show_card() {
  lv_obj_t *s = new_screen();
  label(s, "GIFT CARD #" + String(cardNumber), &lv_font_montserrat_28, LV_ALIGN_TOP_MID, 0, 30);
  if (!cardActive) {
    label(s, "Switched off", &lv_font_montserrat_48, LV_ALIGN_CENTER, 0, -40);
    label(s, "Ask a manager. Its money moved to another card.", &lv_font_montserrat_28, LV_ALIGN_CENTER, 0, 30);
    button(s, "Done", A_HOME, SLATE, 260, 84, LV_ALIGN_BOTTOM_MID, 0, -36);
    fx_error();
  } else {
    lv_obj_t *bal = label(s, money(cardBalance), &lv_font_montserrat_48, LV_ALIGN_CENTER, 0, -70);
    lv_obj_set_style_transform_zoom(bal, 512, 0);   // twice as big
    label(s, "left on this card", &lv_font_montserrat_28, LV_ALIGN_CENTER, 0, 20);
    button(s, "Take off", A_TAKE, BAD, 230, 90, LV_ALIGN_BOTTOM_LEFT, 30, -30);
    button(s, "Add", A_ADD, GOOD, 230, 90, LV_ALIGN_BOTTOM_MID, 0, -30);
    button(s, "Done", A_HOME, lv_color_hex(0x555050), 230, 90, LV_ALIGN_BOTTOM_RIGHT, -30, -30);
  }
  show(s, S_CARD);
}

static void show_done(const String &big, const String &todo) {
  lv_obj_t *s = new_screen();
  lv_obj_set_style_bg_color(s, GOOD, 0);
  label(s, big, &lv_font_montserrat_48, LV_ALIGN_CENTER, 0, -90);
  lv_obj_t *l = label(s, todo, &lv_font_montserrat_36, LV_ALIGN_CENTER, 0, 10);
  lv_obj_set_width(l, 740);
  lv_label_set_long_mode(l, LV_LABEL_LONG_WRAP);
  if (undoMove) button(s, "Undo", A_UNDO, lv_color_hex(0x1F5537), 230, 84, LV_ALIGN_BOTTOM_LEFT, 40, -30);
  button(s, "Done", A_HOME, INK, 300, 84, LV_ALIGN_BOTTOM_RIGHT, -40, -30);
  fx_ok();
  show(s, S_DONE);
}

// Is the wifi up, is the card reader answering: said on the sign-in screen and
// in the start-up messages, so whoever wires or moves the station knows before
// there is a login to sign in with (Sam at the bench, Nov 25 2026: screen and
// reader hooked up, and no way to tell if the reader's wires were right).
static bool wifi_up() { return WiFi.status() == WL_CONNECTED; }
static void paint_status() {
  if (!signinStatus) return;
  static String shown;
  String now = String("Wifi: ") + (wifi_up() ? "connected" : "NOT connected") +
               "      Card reader: " + (readerOk ? "answering" : "NOT answering");
  if (now == shown && lv_obj_get_user_data(signinStatus)) return;
  shown = now;
  lv_obj_set_user_data(signinStatus, (void *)1);   // this label has been filled in
  lv_label_set_text(signinStatus, now.c_str());
  lv_obj_set_style_text_color(signinStatus, lv_color_hex(wifi_up() && readerOk ? 0x9BE7A5 : 0xFFD180), 0);
}

static void show_signin() {
  lv_obj_t *s = new_screen();
  label(s, "Sign the station in (managers, once)", &lv_font_montserrat_28, LV_ALIGN_TOP_LEFT, 24, 16);
  taUser = lv_textarea_create(s);
  lv_textarea_set_one_line(taUser, true);
  lv_textarea_set_placeholder_text(taUser, "Station's username");
  lv_obj_set_size(taUser, 360, 56);
  lv_obj_align(taUser, LV_ALIGN_TOP_LEFT, 24, 60);
  taPass = lv_textarea_create(s);
  lv_textarea_set_one_line(taPass, true);
  lv_textarea_set_password_mode(taPass, true);
  lv_textarea_set_placeholder_text(taPass, "Password");
  lv_obj_set_size(taPass, 360, 56);
  lv_obj_align(taPass, LV_ALIGN_TOP_LEFT, 400, 60);
  lv_obj_t *kb = lv_keyboard_create(s);
  lv_obj_set_size(kb, 800, 260);
  lv_obj_align(kb, LV_ALIGN_BOTTOM_MID, 0, 0);
  lv_keyboard_set_textarea(kb, taUser);
  auto focus = [](lv_event_t *e) { lv_keyboard_set_textarea((lv_obj_t *)lv_event_get_user_data(e), lv_event_get_target(e)); };
  lv_obj_add_event_cb(taUser, focus, LV_EVENT_FOCUSED, kb);
  lv_obj_add_event_cb(taPass, focus, LV_EVENT_FOCUSED, kb);
  lv_obj_add_event_cb(kb, [](lv_event_t *) { act = A_SIGNIN; }, LV_EVENT_READY, nullptr);
  button(s, "Sign in", A_SIGNIN, GOOD, 200, 50, LV_ALIGN_TOP_RIGHT, -24, 140);
  signinStatus = label(s, "", &lv_font_montserrat_20, LV_ALIGN_TOP_LEFT, 24, 124);
  paint_status();
  if (signinErr.length()) {
    lv_obj_t *e = label(s, signinErr, &lv_font_montserrat_20, LV_ALIGN_TOP_LEFT, 24, 156);
    lv_obj_set_style_text_color(e, lv_color_hex(0xFF8A80), 0);
  }
  show(s, S_SIGNIN);
}

// ---------- doing things ----------
static bool look(const String &code, String &err) {
  JsonDocument a, r;
  a["p_code"] = code;
  if (!supa_rpc("gift_card_look", a, r, err)) return false;
  if (!(r["found"] | false)) { err = "That card isn't one of ours."; return false; }
  cardCode = code;
  cardNumber = r["number"] | 0;
  cardBalance = to_cents(r["balance"]);
  cardActive = r["active"] | false;
  return true;
}

// Put money on or take it off the card on screen.
static bool move_money(bool on, long c, const char *note, String &err) {
  JsonDocument a, r;
  a["p_code"] = cardCode;
  a["p_amount"] = serialized(String(c / 100) + "." + (c % 100 < 10 ? "0" : "") + String(c % 100));
  a["p_note"] = note;
  if (!supa_rpc(on ? "gift_card_load" : "gift_card_spend", a, r, err)) return false;
  cardBalance = to_cents(r["balance"]);
  undoMove = r["move"] | 0L;
  undoUntil = millis() + 115000UL;   // the database allows 2 minutes; stop offering a bit sooner
  return true;
}

// A blank card is on the boulder and the amount is typed: make the card.
static void make_card(const Tag &t) {
  String err;
  if (!newCode.length()) {
    busy("Making a new card...");
    JsonDocument a, r;
    if (printedNumber > 0) a["p_number"] = printedNumber;   // none printed: the database picks the next free one
    if (!supa_rpc("gift_card_new", a, r, err)) { show_msg(err); return; }
    newCode = (const char *)(r["code"] | "");
    newNumber = r["number"] | 0;
  }
  memcpy(newUid, t.uid, t.uidLen);
  newUidLen = t.uidLen;
  busy("Writing card #" + String(newNumber) + "...\nKeep it on the boulder");
  fx_dark();   // no light noise on the reader's wire while the card is written
  if (!reader_write(newCode.c_str(), err)) {
    fx_error();
    show_wait_blank(err);  // the same card number is kept: set it down again
    return;
  }
  cardCode = newCode;
  cardNumber = newNumber;
  cardBalance = 0;
  cardActive = true;
  long c = cents;
  newCode = ""; newNumber = 0; newUidLen = 0;
  busy("Putting " + money(c) + " on card #" + String(cardNumber) + "...");
  if (!move_money(true, c, "New card at the Boulder", err)) {
    show_msg("Card #" + String(cardNumber) + " is made, but the money didn't go on: " + err +
             "\nSet it down again and tap Add.");
    return;
  }
  show_done("Card #" + String(cardNumber) + " has " + money(cardBalance),
            "Now ring " + money(c) + " on the \"Gift card\" item in GoTab and take the payment.");
}

static void confirm_amount() {
  if (cents <= 0) return;
  String err;
  if (mode == M_NEW) {
    if (cents > 50000) { show_msg("At most $500 at a time."); return; }
    show_number();   // next: which number is printed on it
    return;
  }
  if (mode == M_TAKE && cents > cardBalance) {
    show_msg("This card only has " + money(cardBalance) + ". Take that off and they pay the rest the usual way.");
    return;
  }
  long c = cents;
  busy(mode == M_ADD ? "Adding..." : "Taking off...");
  if (!move_money(mode == M_ADD, c, "At the Boulder", err)) { show_msg(err); return; }
  if (mode == M_ADD)
    show_done(money(c) + " added. Card #" + String(cardNumber) + " has " + money(cardBalance),
              "Now ring " + money(c) + " on the \"Gift card\" item in GoTab and take the payment.");
  else
    show_done(money(c) + " off. " + money(cardBalance) + " left on card #" + String(cardNumber),
              "Now close the tab in GoTab with the \"Gift card\" payment for " + money(c) + ".");
}

// The amount and the card's number are both known: write the card. The blank
// may already be sitting on the boulder.
static void start_new_card() {
  if (newUidLen && reader_still_there()) {
    Tag t; memcpy(t.uid, newUid, newUidLen); t.uidLen = newUidLen; t.kind = TAG_BLANK;
    make_card(t);
  } else show_wait_blank();
}

static void undo() {
  String err;
  if (!undoMove || (int32_t)(millis() - undoUntil) > 0) { show_msg("Too late to undo. Ask a manager."); return; }
  busy("Undoing...");
  JsonDocument a, r;
  a["p_move"] = undoMove;
  undoMove = 0;
  if (!supa_rpc("gift_card_undo", a, r, err)) { show_msg(err); return; }
  cardBalance = to_cents(r["balance"]);
  show_msg("Undone. Card #" + String(cardNumber) + " has " + money(cardBalance) +
           " again.\nIf you rang it in GoTab, void it there too.", false);
}

// A card was set down.
static void on_tag(const Tag &t) {
  // For whoever is watching the start-up messages: what kind of card, never what is on it.
  Serial.print(t.kind == TAG_BLANK ? "card: a blank one (" : t.kind == TAG_OURS ? "card: one of our gift cards (" :
               t.kind == TAG_UNREAD ? "card: couldn't read all of it (" : "card: some other card (");
  Serial.print(reader_card_note());
  Serial.println(")");
  fx_card();
  String err;
  if (screen == S_WAIT_BLANK) {
    bool sameAsBefore = newUidLen && t.uidLen == newUidLen && !memcmp(t.uid, newUid, newUidLen);
    if (t.kind == TAG_BLANK || (sameAsBefore && (t.kind == TAG_OTHER || t.kind == TAG_UNREAD || (t.kind == TAG_OURS && newCode == t.code)))) {
      make_card(t);
    } else if (t.kind == TAG_UNREAD) {
      fx_error();
      show_wait_blank("Couldn't read that card. Set it flat in the middle and hold it still.");
    } else if (t.kind == TAG_OURS) {
      fx_error();
      show_wait_blank("That card is already a gift card. Use a blank one.");
    } else {
      fx_error();
      show_wait_blank("That card can't be written. Use a blank one.");
    }
    return;
  }
  if (screen != S_HOME && screen != S_CARD && screen != S_DONE && screen != S_MSG) return;
  if (t.kind == TAG_BLANK) {
    memcpy(newUid, t.uid, t.uidLen);
    newUidLen = t.uidLen;
    show_amount(M_NEW);
    newUidLen = t.uidLen;   // show_amount doesn't clear it; kept so Next writes this card
    return;
  }
  // A card that let go part way is not "some other card" (Sam saw that message on Dec 4 2026 for a blank that
  // was moving or near metal): say what to do instead.
  if (t.kind == TAG_UNREAD) { show_msg("Couldn't read the whole card.\nSet it flat in the middle of the boulder and hold it still."); return; }
  if (t.kind == TAG_OTHER) { show_msg("That's not a Sisyphus gift card."); return; }
  busy("Reading card...");
  if (!look(t.code, err)) { show_msg(err); return; }
  undoMove = 0;
  show_card();
}

// ---------- new software over the wifi ----------
// Sam, Dec 15 2026: "Can't we change the software over the network for the
// boulder?" Until now every change meant carrying a laptop and a USB cable to
// the bar. With OTA_PASS set in secrets.h the station listens on the club
// wifi (as "boulder") for new software sent from Sam's Mac with that
// password; without it this is switched off. It only listens while the home
// or sign-in screen is up and nobody is touching it, so it can never cut in
// while a card is being made or money is moving. A load that fails part way
// leaves the old software running.
#ifdef OTA_PASS
static bool otaOn = false;
static void ota_begin() {
  ArduinoOTA.setHostname("boulder");
  ArduinoOTA.setPassword(OTA_PASS);
  ArduinoOTA.onStart([]() {
    fx_dark();
    busy("New software is loading...\nLeave the station alone for a minute.");
    lv_timer_handler();
    Serial.println("update: started");
  });
  ArduinoOTA.onEnd([]() { Serial.println("update: done, restarting"); });
  ArduinoOTA.onError([](ota_error_t e) {
    Serial.print("update: failed, code ");
    Serial.println((int)e);
    fx_idle();
    if (supa_signed_in()) show_home(); else show_signin();
  });
  ArduinoOTA.begin();
  otaOn = true;
  Serial.println("update: listening on the wifi");
}
#endif

// ---------- start ----------
void setup() {
  Serial.begin(115200);
  Serial.println("\nBoulder station starting");
  board_begin();
  fx_begin();
  busy("Starting...");
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(250);
  // Start-up messages (out of the socket marked UART, 115200). Never the wifi
  // name or password, only whether each thing is working.
  Serial.println(wifi_up() ? "wifi: connected" : "wifi: NOT connected (it keeps trying)");
  readerOk = reader_begin();
  Serial.println(readerOk ? "reader: answering" : "reader: NOT answering");
  Serial.println(supa_signed_in() ? "station: signed in" : "station: waiting for a manager to sign it in");
  if (supa_signed_in()) show_home();
  else show_signin();
}

void loop() {
  lv_timer_handler();
  fx_tick();

  Act a = act;
  act = A_NONE;
  String err;
  switch (a) {
    case A_NONE: break;
    case A_NEW: newUidLen = 0; show_amount(M_NEW); break;
    case A_ADD: show_amount(M_ADD); break;
    case A_TAKE: show_amount(M_TAKE); break;
    case A_HOME: show_home(); break;
    case A_QUICK: cents = actArg; update_amount(); break;
    case A_CONFIRM: confirm_amount(); break;
    case A_NUMBER_OK: if (screen == S_NUMBER && printedNumber > 0) start_new_card(); break;
    case A_NO_NUMBER: if (screen == S_NUMBER) { printedNumber = 0; start_new_card(); } break;
    case A_UNDO: undo(); break;
    case A_SIGNIN: {
      String u = lv_textarea_get_text(taUser), p = lv_textarea_get_text(taPass);
      busy("Signing in...");
      if (supa_sign_in(u, p, err)) { signinErr = ""; show_home(); }
      else { signinErr = err; show_signin(); }
      break;
    }
    default: break;
  }

  // No reader at start-up (a loose wire, or it was plugged in afterwards):
  // look again every ten seconds while the home screen is up, so nobody has
  // to restart the station. On the sign-in screen too, but only when nobody
  // has touched it for three seconds: a look holds the screen for a moment,
  // which would drop letters while someone types.
  static uint32_t lastLook = 0;
  bool quiet = screen == S_HOME || (screen == S_SIGNIN && lv_disp_get_inactive_time(NULL) > 3000);
  if (!readerOk && quiet && millis() - lastLook > 10000) {
    lastLook = millis();
    readerOk = reader_begin();
    if (readerOk) {
      Serial.println("reader: answering");
      if (screen == S_HOME) show_home();
    }
  }
#ifdef OTA_PASS
  // New software over the wifi: start listening once the wifi is up, and
  // only answer while the station is quiet.
  if (!otaOn && wifi_up()) ota_begin();
  if (otaOn && quiet && lv_disp_get_inactive_time(NULL) > 3000) ArduinoOTA.handle();
#endif
  // Every five seconds: one line of counts in the start-up messages, and a
  // check that the reader still answers. If it has gone quiet (a wire came
  // loose), say so on the home screen and go back to looking for it.
  static uint32_t lastReport = 0;
  if (millis() - lastReport > 5000) {
    lastReport = millis();
    if (readerOk) Serial.println(reader_report());
    if (readerOk && reader_went_quiet()) {
      readerOk = false;
      Serial.println("reader: stopped answering");
      if (screen == S_HOME) show_home();
    }
  }
  // Keep the sign-in screen's wifi and reader line true.
  static uint32_t lastStatus = 0;
  if (screen == S_SIGNIN && millis() - lastStatus > 1000) {
    lastStatus = millis();
    paint_status();
  }

  // Watch the reader, except while signing in or typing an amount or a card number.
  static uint32_t lastPoll = 0;
  if (readerOk && screen != S_SIGNIN && screen != S_AMOUNT && screen != S_NUMBER && millis() - lastPoll > 150) {
    lastPoll = millis();
    Tag t;
    // A read that failed part way is tried again by itself about a second
    // later (reader.cpp). While that goes on, say so, so nobody lifts the
    // card or thinks nothing is happening; each failed try gets its line in
    // the start-up messages.
    static uint8_t toldTries = 0;
    static bool wasTrying = false;
    bool got = reader_poll(t);
    // Lights out from the moment a card is sensed until it has been read
    // (feedback.cpp says why); the wave comes back if the card just went away.
    if (reader_trying()) fx_dark();
    else if (wasTrying && !got) fx_idle();
    wasTrying = reader_trying();
    if (got) { toldTries = 0; on_tag(t); }
    else if (reader_trying() && reader_tries() != toldTries) {
      toldTries = reader_tries();
      Serial.print("card: reading it again (");
      Serial.print(reader_card_note());
      Serial.println(")");
      if (toldTries == 1) busy("Reading the card...\nLeave it flat on the boulder.");
    }
  }

  // Left alone: go back home.
  if ((screen == S_CARD || screen == S_DONE || screen == S_MSG || screen == S_AMOUNT || screen == S_NUMBER || screen == S_WAIT_BLANK) &&
      millis() - touchedAt > IDLE_BACK_MS) show_home();
  // A database answer said we're signed out.
  if (screen != S_SIGNIN && !supa_signed_in()) show_signin();

  delay(5);
}
