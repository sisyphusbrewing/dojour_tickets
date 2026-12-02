// Dial a Mood: what each click of the dial means. Nothing in this file touches
// the board, so it is checked on a computer (test/host/moods_test.cpp), and
// test_dial.py checks the keys below against the deck that is really built.
#pragma once
#include <stdint.h>

// The deck page with the green room keys (LIGHTS > GREEN ROOM).
static const int GREEN_PAGE = 9;

struct Mood {
  const char *name;   // what is printed on the dial
  int8_t row, col;    // that mood's key on the deck's GREEN ROOM page; -1 = no key of its own
  bool in_surprise;   // may SURPRISE ME land on it?
};

// Clockwise from OFF at the bottom, one per click. Twelve clicks.
static const Mood MOODS[] = {
  {"OFF",            2, 3, false},
  {"WARM UP",        0, 1, true},
  {"BRIGHT",         0, 2, false},
  {"SISYPHUS",       0, 3, true},
  {"SHOW TIME",      1, 0, false},
  {"SUNSET",         1, 1, true},
  {"LATE NIGHT",     1, 2, true},
  {"ACTUALLY GREEN", 1, 3, true},
  {"PARTY",          2, 2, true},
  {"WONKA",          2, 0, true},
  {"SEXY",           2, 1, false},   // the trap. The deck refuses it during a show.
  {"SURPRISE ME",   -1, -1, false},  // picks one of the in_surprise moods
};
static const int MOOD_COUNT = sizeof(MOODS) / sizeof(MOODS[0]);
static const int SEXY = 10;
static const int SURPRISE = 11;

// The switch is wired as a chain of eleven equal resistors, lug to lug, with
// the bottom of the chain on GND and the top going to 3.3 V through one
// bigger resistor (so the top click stays inside what the chip can measure).
// Click n therefore reads n elevenths of DIAL_TOP_MV.
//   11 x 1k chain, 4.7k on top: 3300 mV x 11 / 15.7 = 2312 mV at the top click.
static const int DIAL_TOP_MV = 2312;

// Which click a reading in millivolts is, or -1 while the switch is between
// clicks (a reading too far from every click to trust).
static inline int click_from_mv(int mv) {
  const int step = DIAL_TOP_MV / (MOOD_COUNT - 1);          // about 210 mV a click
  int n = (mv + step / 2) / step;
  if (n < 0) n = 0;
  if (n > MOOD_COUNT - 1) n = MOOD_COUNT - 1;
  int off = mv - n * step;
  if (off < 0) off = -off;
  return off <= step * 35 / 100 ? n : -1;
}

// SURPRISE ME: the r-th of the moods it may land on (r is any number).
static inline int surprise_pick(uint32_t r) {
  int n = 0;
  for (int i = 0; i < MOOD_COUNT; i++) n += MOODS[i].in_surprise ? 1 : 0;
  int want = (int)(r % (uint32_t)n);
  for (int i = 0; i < MOOD_COUNT; i++)
    if (MOODS[i].in_surprise && want-- == 0) return i;
  return 1;
}
