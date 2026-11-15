// =============================================================================
// LYRA glasses - Jarvis display protocol (plain C++, host-tested in
// tests/test_glasses_cues.py)
// =============================================================================
// A phone page bridges Bluetooth to the Jarvis hub, which sends short text lines.
// This header parses them into a small "deck" of cards the glasses can page through.
//
// Host -> glasses, one line each, ASCII, "J " first:
//   J CLOCK <epoch> <utc offset minutes>     set the time (no RTC on the glasses)
//   J STATE <idle|listening|thinking|speaking|offline>
//   J CARD <n> <title>|<body>                n = 0..5; title up to 12 characters, body
//                                            word-wrapped onto 3 lines of 12; an empty
//                                            title and body clears the card
//   J ALERT <text>                           shown over whatever is up for a few seconds
//   J MODE <jarvis|script>                   which view the glasses show
//   J CLEAR                                  empty every card
// Nothing here can run an action: the worst a line can do is change what is drawn.
// =============================================================================
#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lyra_cues.h"

namespace jarvis {

static constexpr int MAX_CARDS = 6, TITLE_COLS = 12, BODY_LINES = 3;
static constexpr int MAX_ALERT = 60;

enum State : uint8_t { S_IDLE, S_LISTENING, S_THINKING, S_SPEAKING, S_OFFLINE };
enum Result : uint8_t { JR_NOT_MINE, JR_OK, JR_BAD };       // JR_NOT_MINE: not a "J " line

struct Card {
  bool used = false;
  char title[TITLE_COLS + 1] = {0};
  cues::Cue body;                                         // wrapped, BODY_LINES lines
};

// 4 characters for the status strip
inline const char* stateWord(State s) {
  switch (s) {
    case S_LISTENING: return "LSTN";
    case S_THINKING:  return "THNK";
    case S_SPEAKING:  return "SAY";
    case S_OFFLINE:   return "OFFL";
    default:          return "idle";
  }
}

struct Deck {
  Card card[MAX_CARDS];
  State state = S_OFFLINE;
  bool jarvisMode = false;
  int shown = 0;                                          // index of the card on screen
  char alert[MAX_ALERT + 1] = {0};
  bool alertPending = false;                              // set by "J ALERT", taken by the sketch
  // clock: seconds since the epoch, local time = epoch + offset, advanced by millis()
  uint32_t clockEpoch = 0, clockAtMs = 0;
  int32_t clockOffsetS = 0;
  bool clockSet = false;

  int count() const { int n = 0; for (auto& c : card) n += c.used; return n; }

  // Next / previous used card from `shown` (wraps). Stays put when there is none.
  void step(int dir) {
    if (!count()) return;
    for (int i = 1; i <= MAX_CARDS; i++) {
      int k = ((shown + dir * i) % MAX_CARDS + MAX_CARDS) % MAX_CARDS;
      if (card[k].used) { shown = k; return; }
    }
  }
  // After a card was cleared: move to the next used one if the shown one is gone.
  void fixShown() {
    if (card[shown].used) return;
    for (int i = 1; i <= MAX_CARDS; i++) {
      int k = (shown + i) % MAX_CARDS;
      if (card[k].used) { shown = k; return; }
    }
  }

  // local time as minutes since midnight, or -1 if the clock was never set
  int localMinutes(uint32_t nowMs) const {
    if (!clockSet) return -1;
    int64_t t = (int64_t)clockEpoch + (int64_t)((nowMs - clockAtMs) / 1000) + clockOffsetS;
    int m = (int)((t / 60) % 1440);
    return m < 0 ? m + 1440 : m;
  }

  static State parseState(const char* w) {
    if (!strcmp(w, "idle")) return S_IDLE;
    if (!strcmp(w, "listening")) return S_LISTENING;
    if (!strcmp(w, "thinking")) return S_THINKING;
    if (!strcmp(w, "speaking")) return S_SPEAKING;
    return S_OFFLINE;
  }

  // ASCII only: drop anything the 6x8 font cannot draw
  static void clean(char* dst, size_t cap, const char* src, size_t n) {
    size_t j = 0;
    for (size_t i = 0; i < n && j + 1 < cap; i++) {
      unsigned char ch = (unsigned char)src[i];
      if (ch >= 32 && ch < 127) dst[j++] = (char)ch;
    }
    dst[j] = 0;
  }

  Result handle(const char* line, uint32_t nowMs, int cols = 12) {
    if (strncmp(line, "J ", 2)) return JR_NOT_MINE;
    const char* a = line + 2;
    if (!strncmp(a, "CLOCK ", 6)) {
      char* end;
      long long e = strtoll(a + 6, &end, 10);
      long off = strtol(end, &end, 10);
      if (e < 1000000000LL || e > 4000000000LL || off < -840 || off > 840) return JR_BAD;
      clockEpoch = (uint32_t)e; clockAtMs = nowMs; clockOffsetS = (int32_t)off * 60; clockSet = true;
      return JR_OK;
    }
    if (!strncmp(a, "STATE ", 6)) { state = parseState(a + 6); return JR_OK; }
    if (!strncmp(a, "MODE ", 5)) {
      if (!strcmp(a + 5, "jarvis")) jarvisMode = true;
      else if (!strcmp(a + 5, "script")) jarvisMode = false;
      else return JR_BAD;
      return JR_OK;
    }
    if (!strcmp(a, "CLEAR")) { for (auto& c : card) c.used = false; shown = 0; return JR_OK; }
    if (!strncmp(a, "ALERT ", 6)) {
      clean(alert, sizeof(alert), a + 6, strlen(a + 6));
      if (!alert[0]) return JR_BAD;
      alertPending = true;
      return JR_OK;
    }
    if (!strncmp(a, "CARD ", 5)) {
      char* end;
      long n = strtol(a + 5, &end, 10);
      if (end == a + 5 || n < 0 || n >= MAX_CARDS) return JR_BAD;
      if (*end == ' ') end++;
      const char* bar = strchr(end, '|');
      Card& c = card[n];
      if (!*end) { c.used = false; fixShown(); return JR_OK; }                // "J CARD 2": clear it
      if (!bar) return JR_BAD;                                                // title and body, always
      char t[TITLE_COLS + 1], body[cues::MAX_TEXT];
      clean(t, sizeof(t), end, (size_t)(bar - end));
      clean(body, sizeof(body), bar + 1, strlen(bar + 1));
      if (!t[0] && !body[0]) { c.used = false; fixShown(); return JR_OK; }
      strncpy(c.title, t, TITLE_COLS); c.title[TITLE_COLS] = 0;
      cues::wrap(body, cols < cues::MAX_COLS ? cols : cues::MAX_COLS, BODY_LINES, &c.body);   // cut, never an error
      c.used = true;
      if (count() == 1) shown = (int)n;
      return JR_OK;
    }
    return JR_BAD;
  }
};

}  // namespace jarvis
