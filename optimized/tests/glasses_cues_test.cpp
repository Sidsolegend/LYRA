// Host harness for firmware/lyra_glasses/lyra_cues.h, driven by test_glasses_cues.py.
// Usage: glasses_cues_test <case>; exit 0 = pass, otherwise prints the failed check.
#include <cstdio>
#include <cstring>
#include <string>
#include "../firmware/lyra_glasses/lyra_cues.h"
#include "../firmware/lib/lyra_lipo.h"
#include "../firmware/lyra_glasses/lyra_jarvis.h"

using cues::Cue;
using cues::Parser;

static int fails = 0;
#define CHECK(cond) do { if (!(cond)) { std::printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond); fails++; } } while (0)
#define EQS(a, b) do { if (std::string(a) != std::string(b)) { std::printf("FAIL %s:%d  \"%s\" != \"%s\"\n", __FILE__, __LINE__, std::string(a).c_str(), std::string(b).c_str()); fails++; } } while (0)

static Cue book[16];
static int cuts[16], cutCount = 0;
static void onCut(int cueNo, int) { cuts[cutCount++] = cueNo; }

static Parser parse(const char* const* lines, int n, int maxCues = 16, int cols = 12, int maxLines = 4) {
  Parser p;
  cutCount = 0;
  p.begin(book, maxCues, cols, maxLines);
  p.onCut = onCut;
  for (int i = 0; i < n; i++) p.line(lines[i]);
  p.finish();
  return p;
}
#define PARSE(...) ([&] { static const char* L[] = {__VA_ARGS__}; return parse(L, sizeof(L) / sizeof(*L)); }())

static void wrap_fits_on_word_boundaries() {
  Cue c;
  CHECK(cues::wrap("Hi, I'm Sid. I built Lyra, a ring.", 12, 4, &c));
  CHECK(c.lines == 4);
  EQS(c.text[0], "Hi, I'm Sid.");     // exactly 12: no early break
  EQS(c.text[1], "I built");          // "I built Lyra," is 13: Lyra moves down
  EQS(c.text[2], "Lyra, a");
  EQS(c.text[3], "ring.");
}

static void wrap_hard_splits_long_words() {
  Cue c;
  CHECK(cues::wrap("supercalifragilistic ok", 12, 4, &c));
  EQS(c.text[0], "supercalifra");
  EQS(c.text[1], "gilistic ok");
}

static void wrap_collapses_spaces() {
  Cue c;
  CHECK(cues::wrap("   a    b   ", 12, 4, &c));
  CHECK(c.lines == 1);
  EQS(c.text[0], "a    b");
}

static void wrap_reports_overflow_and_keeps_what_fits() {
  Cue c;
  CHECK(!cues::wrap("one two three four five six seven eight nine ten eleven twelve", 12, 2, &c));
  CHECK(c.lines == 2);
  EQS(c.text[0], "one two");
  EQS(c.text[1], "three four");
}

static void wrap_empty_is_zero_lines() {
  Cue c;
  CHECK(cues::wrap("", 12, 4, &c));
  CHECK(c.lines == 0);
}

static void parser_splits_cues_on_blank_lines() {
  Parser p = PARSE("Hello there", "everyone", "", "", "Second cue", "", "Third");
  CHECK(p.count == 3);
  EQS(book[0].text[0], "Hello there");
  EQS(book[0].text[1], "everyone");
  EQS(book[1].text[0], "Second cue");
  EQS(book[2].text[0], "Third");
}

static void parser_counts_slides() {
  Parser p = PARSE("## Intro", "Hi", "", "Me", "## Demo", "Flick", "## Close", "Thanks");
  CHECK(p.count == 4);
  CHECK(book[0].slide == 1 && book[1].slide == 1);
  CHECK(book[2].slide == 2);
  CHECK(book[3].slide == 3);
  CHECK(p.slides() == 3);
}

static void parser_text_before_first_heading_is_slide_one() {
  Parser p = PARSE("Opening line", "## Next", "Body");
  CHECK(book[0].slide == 1);
  CHECK(book[1].slide == 2);
  CHECK(p.slides() == 2);
}

static void parser_empty_slides_collapse() {
  Parser p = PARSE("## A", "## B", "x", "## C", "## D");
  CHECK(p.count == 1);
  CHECK(book[0].slide == 1);
  CHECK(p.slides() == 1);
}

static void parser_handles_crlf_and_indent() {
  Parser p = PARSE("  ## Intro\r", "\tHello\r", "\r", "World  \r");
  CHECK(p.count == 2);
  EQS(book[0].text[0], "Hello");
  EQS(book[1].text[0], "World");
}

static void parser_single_hash_is_text() {
  Parser p = PARSE("#1 tip");
  CHECK(p.count == 1);
  EQS(book[0].text[0], "#1 tip");
}

static void parser_reports_cut_cues() {
  Parser p = PARSE("short", "", "this cue is far too long to fit on four lines of twelve characters each", "", "ok");
  CHECK(p.count == 3);
  CHECK(cutCount == 1 && cuts[0] == 2);
}

static void parser_drops_cues_past_capacity() {
  static const char* L[] = {"a", "", "b", "", "c"};
  Parser p = parse(L, 5, 2);
  CHECK(p.count == 2);
  CHECK(p.dropped);
}

static void parser_empty_script_has_one_slide() {
  static const char* L[] = {""};
  Parser p = parse(L, 1);
  CHECK(p.count == 0);
  CHECK(p.slides() == 1);
}

static void parser_survives_overlong_cue_text() {
  std::string big(2000, 'x');
  static const char* L[1];
  L[0] = big.c_str();
  Parser p = parse(L, 1);
  CHECK(p.count == 1);
  CHECK(cutCount == 1);
  CHECK(std::strlen(book[0].text[3]) == 12);
}

static void lipo_percent_endpoints_and_midpoints() {
  CHECK(lyra::lipoPercent(3000) == 0);
  CHECK(lyra::lipoPercent(3300) == 0);
  CHECK(lyra::lipoPercent(3850) == 50);
  CHECK(lyra::lipoPercent(3950) == 67);     // halfway between 60 % and 75 %, rounded down
  CHECK(lyra::lipoPercent(4200) == 100);
  CHECK(lyra::lipoPercent(4350) == 100);
}

static void lipo_percent_never_decreases() {
  int last = 0;
  for (int mv = 3000; mv <= 4300; mv += 5) {
    int p = lyra::lipoPercent(mv);
    CHECK(p >= last);
    last = p;
  }
}

// ---- Jarvis display protocol (lyra_jarvis.h) ----------------------------------------------
using jarvis::Deck;

static void jarvis_card_sets_title_and_wraps_body() {
  Deck d;
  CHECK(d.handle("J CARD 1 NEXT|Physics paper 1 at 9am in room 204", 0) == jarvis::JR_OK);
  CHECK(d.count() == 1 && d.card[1].used && d.shown == 1);
  EQS(d.card[1].title, "NEXT");
  CHECK(d.card[1].body.lines == 3);
  EQS(d.card[1].body.text[0], "Physics");
  EQS(d.card[1].body.text[1], "paper 1 at");
  EQS(d.card[1].body.text[2], "9am in room");
}

static void jarvis_card_clears() {
  Deck d;
  d.handle("J CARD 0 A|x", 0); d.handle("J CARD 3 B|y", 0);
  CHECK(d.count() == 2);
  CHECK(d.handle("J CARD 0", 0) == jarvis::JR_OK);
  CHECK(d.count() == 1 && !d.card[0].used);
  CHECK(d.handle("J CARD 3 |", 0) == jarvis::JR_OK);            // empty title and body also clears
  CHECK(d.count() == 0);
}

static void jarvis_card_rejects_bad_lines() {
  Deck d;
  CHECK(d.handle("J CARD 9 T|b", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J CARD -1 T|b", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J CARD x T|b", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J CARD 2 no bar here", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J NOPE", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J MODE sideways", 0) == jarvis::JR_BAD);
  CHECK(d.count() == 0);
}

static void jarvis_ignores_other_lines() {
  Deck d;
  CHECK(d.handle("NEXT", 0) == jarvis::JR_NOT_MINE);
  CHECK(d.handle("JARVIS CARD 1 a|b", 0) == jarvis::JR_NOT_MINE);
  CHECK(d.handle("", 0) == jarvis::JR_NOT_MINE);
}

static void jarvis_step_wraps_over_used_cards() {
  Deck d;
  d.handle("J CARD 0 A|a", 0); d.handle("J CARD 2 B|b", 0); d.handle("J CARD 5 C|c", 0);
  d.shown = 0;
  d.step(1); CHECK(d.shown == 2);
  d.step(1); CHECK(d.shown == 5);
  d.step(1); CHECK(d.shown == 0);
  d.step(-1); CHECK(d.shown == 5);
  Deck e; e.step(1); CHECK(e.shown == 0);                      // no cards: stays put
}

static void jarvis_clearing_the_shown_card_moves_on() {
  Deck d;
  d.handle("J CARD 1 A|a", 0); d.handle("J CARD 4 B|b", 0);
  d.shown = 1;
  d.handle("J CARD 1", 0);
  CHECK(d.shown == 4);
}

static void jarvis_clear_empties_everything() {
  Deck d;
  d.handle("J CARD 1 A|a", 0); d.handle("J CARD 4 B|b", 0);
  CHECK(d.handle("J CLEAR", 0) == jarvis::JR_OK);
  CHECK(d.count() == 0 && d.shown == 0);
}

static void jarvis_state_words() {
  Deck d;
  d.handle("J STATE thinking", 0); CHECK(d.state == jarvis::S_THINKING);
  EQS(jarvis::stateWord(d.state), "THNK");
  d.handle("J STATE listening", 0); EQS(jarvis::stateWord(d.state), "LSTN");
  d.handle("J STATE speaking", 0); EQS(jarvis::stateWord(d.state), "SAY");
  d.handle("J STATE idle", 0); EQS(jarvis::stateWord(d.state), "idle");
  d.handle("J STATE nonsense", 0); CHECK(d.state == jarvis::S_OFFLINE);
}

static void jarvis_clock_advances_with_millis() {
  Deck d;
  CHECK(d.localMinutes(0) == -1);                              // never set
  // 1700000000 = 2023-11-14 22:13:20 UTC; Singapore is UTC+8 -> 06:13
  CHECK(d.handle("J CLOCK 1700000000 480", 5000) == jarvis::JR_OK);
  CHECK(d.localMinutes(5000) == 6 * 60 + 13);
  CHECK(d.localMinutes(5000 + 100000) == 6 * 60 + 15);          // +100 s: 22:15:00 UTC is 06:15 here
  CHECK(d.localMinutes(5000 + 3 * 3600 * 1000UL) == 9 * 60 + 13);
  CHECK(d.handle("J CLOCK 1700000000 -300", 0) == jarvis::JR_OK);
  CHECK(d.localMinutes(0) == 17 * 60 + 13);                    // UTC-5: 17:13
}

static void jarvis_clock_rejects_nonsense() {
  Deck d;
  CHECK(d.handle("J CLOCK 5 0", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J CLOCK 1700000000 900", 0) == jarvis::JR_BAD);
  CHECK(d.handle("J CLOCK abc", 0) == jarvis::JR_BAD);
  CHECK(!d.clockSet);
}

static void jarvis_alert_is_cleaned_and_flagged() {
  Deck d;
  CHECK(d.handle("J ALERT Approve print? caf\xc3\xa9 \x01ok", 0) == jarvis::JR_OK);
  CHECK(d.alertPending);
  EQS(d.alert, "Approve print? caf ok");
  d.alertPending = false;
  CHECK(d.handle("J ALERT \x01\x02", 0) == jarvis::JR_BAD);
  CHECK(!d.alertPending);
  std::string big(200, 'x');
  CHECK(d.handle(("J ALERT " + big).c_str(), 0) == jarvis::JR_OK);
  CHECK(std::strlen(d.alert) == (size_t)jarvis::MAX_ALERT);
}

static void jarvis_mode_switch() {
  Deck d;
  CHECK(!d.jarvisMode);
  d.handle("J MODE jarvis", 0); CHECK(d.jarvisMode);
  d.handle("J MODE script", 0); CHECK(!d.jarvisMode);
}

static void jarvis_long_body_is_cut_not_rejected() {
  Deck d;
  std::string line = "J CARD 0 A VERY LONG TITLE THAT IS CUT|" + std::string(400, 'w') + " " + std::string(100, 'z');
  CHECK(d.handle(line.c_str(), 0) == jarvis::JR_OK);
  CHECK(std::strlen(d.card[0].title) == (size_t)jarvis::TITLE_COLS);
  CHECK(d.card[0].body.lines >= 1 && d.card[0].body.lines <= jarvis::BODY_LINES);
  for (int i = 0; i < d.card[0].body.lines; i++) CHECK(std::strlen(d.card[0].body.text[i]) <= 12);
}

static void jarvis_strip_display_uses_wider_wrap() {
  Deck d;
  d.handle("J CARD 0 NEXT|Physics paper one at nine in room 204", 0, 21);
  CHECK(d.card[0].body.lines == 2);                            // 20 + 16 characters
  EQS(d.card[0].body.text[0], "Physics paper one at");
  EQS(d.card[0].body.text[1], "nine in room 204");
}

struct Case { const char* name; void (*fn)(); };
static const Case CASES[] = {
  {"wrap_fits_on_word_boundaries", wrap_fits_on_word_boundaries},
  {"wrap_hard_splits_long_words", wrap_hard_splits_long_words},
  {"wrap_collapses_spaces", wrap_collapses_spaces},
  {"wrap_reports_overflow_and_keeps_what_fits", wrap_reports_overflow_and_keeps_what_fits},
  {"wrap_empty_is_zero_lines", wrap_empty_is_zero_lines},
  {"parser_splits_cues_on_blank_lines", parser_splits_cues_on_blank_lines},
  {"parser_counts_slides", parser_counts_slides},
  {"parser_text_before_first_heading_is_slide_one", parser_text_before_first_heading_is_slide_one},
  {"parser_empty_slides_collapse", parser_empty_slides_collapse},
  {"parser_handles_crlf_and_indent", parser_handles_crlf_and_indent},
  {"parser_single_hash_is_text", parser_single_hash_is_text},
  {"parser_reports_cut_cues", parser_reports_cut_cues},
  {"parser_drops_cues_past_capacity", parser_drops_cues_past_capacity},
  {"parser_empty_script_has_one_slide", parser_empty_script_has_one_slide},
  {"parser_survives_overlong_cue_text", parser_survives_overlong_cue_text},
  {"lipo_percent_endpoints_and_midpoints", lipo_percent_endpoints_and_midpoints},
  {"lipo_percent_never_decreases", lipo_percent_never_decreases},
  {"jarvis_card_sets_title_and_wraps_body", jarvis_card_sets_title_and_wraps_body},
  {"jarvis_card_clears", jarvis_card_clears},
  {"jarvis_card_rejects_bad_lines", jarvis_card_rejects_bad_lines},
  {"jarvis_ignores_other_lines", jarvis_ignores_other_lines},
  {"jarvis_step_wraps_over_used_cards", jarvis_step_wraps_over_used_cards},
  {"jarvis_clearing_the_shown_card_moves_on", jarvis_clearing_the_shown_card_moves_on},
  {"jarvis_clear_empties_everything", jarvis_clear_empties_everything},
  {"jarvis_state_words", jarvis_state_words},
  {"jarvis_clock_advances_with_millis", jarvis_clock_advances_with_millis},
  {"jarvis_clock_rejects_nonsense", jarvis_clock_rejects_nonsense},
  {"jarvis_alert_is_cleaned_and_flagged", jarvis_alert_is_cleaned_and_flagged},
  {"jarvis_mode_switch", jarvis_mode_switch},
  {"jarvis_long_body_is_cut_not_rejected", jarvis_long_body_is_cut_not_rejected},
  {"jarvis_strip_display_uses_wider_wrap", jarvis_strip_display_uses_wider_wrap},
};

int main(int argc, char** argv) {
  if (argc == 2 && !std::strcmp(argv[1], "--list")) {
    for (const Case& c : CASES) std::printf("%s\n", c.name);
    return 0;
  }
  for (const Case& c : CASES)
    if (argc == 2 && !std::strcmp(argv[1], c.name)) { c.fn(); return fails ? 1 : 0; }
  std::printf("unknown case\n");
  return 2;
}
