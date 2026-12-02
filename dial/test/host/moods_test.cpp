// Checks the dial's arithmetic on a computer:  g++ -std=c++17 -I ../../src moods_test.cpp && ./a.out
#include <cassert>
#include <cstdio>
#include <cstring>
#include "moods.h"

int main() {
  assert(MOOD_COUNT == 12);
  assert(!strcmp(MOODS[SEXY].name, "SEXY") && !strcmp(MOODS[SURPRISE].name, "SURPRISE ME"));
  const int step = DIAL_TOP_MV / 11;
  for (int n = 0; n < 12; n++) {
    // dead on, and 5% resistors plus a noisy reading (60 mV either way) still read as click n
    assert(click_from_mv(n * step) == n);
    assert(click_from_mv(n * step + 60) == n);
    assert(click_from_mv(n * step - 60) == n || n == 0);
  }
  assert(click_from_mv(-40) == 0);
  assert(click_from_mv(3300) >= -1 && click_from_mv(3300) <= 11);  // never out of range
  // halfway between two clicks is "between", not a guess
  for (int n = 0; n < 11; n++) assert(click_from_mv(n * step + step / 2) == -1);
  // SURPRISE ME never lands on OFF, BRIGHT, SHOW TIME, SEXY or itself, and can reach every mood it may
  bool seen[12] = {};
  for (uint32_t r = 0; r < 1000; r++) { int i = surprise_pick(r * 2654435761u); assert(MOODS[i].in_surprise); seen[i] = true; }
  for (int i = 0; i < 12; i++) assert(seen[i] == MOODS[i].in_surprise);
  // every mood but SURPRISE ME has a key
  for (int i = 0; i < 12; i++) assert((MOODS[i].row >= 0) == (i != SURPRISE));
  puts("ok");
  return 0;
}
