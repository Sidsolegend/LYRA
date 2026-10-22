// LYRA ring firmware logic tests, run on the host: the REAL lyra_touch.h and lyra_power.h against
// fw_mock/ (fake pins, clock, ADC and sleep API).   c++ -std=c++17 -Ifw_mock fw_test.cpp && ./a.out
#include "Arduino.h"
#include "../../../optimized/firmware/lib/lyra_touch.h"
#include "../../../optimized/firmware/lib/lyra_power.h"
#include <vector>
#include <string>
using namespace lyra;
static int fails = 0, passes = 0;
static void check(bool ok, const char* what) { printf("  %s %s\n", ok ? "PASS" : "FAIL", what); ok ? passes++ : fails++; }

// run the touch service for `ms`, with pad L / R levels from callbacks; collect events
template <class FL, class FR>
static std::vector<TouchEvent> run(uint32_t ms, FL l, FR r) {
  std::vector<TouchEvent> ev;
  for (uint32_t i = 0; i < ms; i++) {
    mock::level[LYRA_PIN_TOUCH_L] = l(i); mock::level[LYRA_PIN_TOUCH_R] = r(i);
    TouchEvent e = touchService(); if (e != T_NONE) ev.push_back(e);
    mock::now++;
  }
  return ev;
}
static auto off = [](uint32_t) { return 0; };
static bool only(const std::vector<TouchEvent>& v, TouchEvent e) { return v.size() == 1 && v[0] == e; }
static void settle() { run(2000, off, off); }

int main() {
  printf("LYRA ring firmware logic tests (host)\n");
  touchInit();
  // ------------------------------------------------ v1.5: one pad, GPIO1 is the charger line
  touchSetSinglePad(true);
  settle();
  check(only(run(1000, [](uint32_t t) { return t < 120; }, off), T_TAP_L), "tap (120 ms) -> one TAP");
  settle();
  check(only(run(1200, [](uint32_t t) { return t < 100 || (t >= 250 && t < 350); }, off), T_DOUBLE_L), "two taps 150 ms apart -> one DOUBLE, no TAP");
  settle();
  check(only(run(1500, [](uint32_t t) { return t < 1100; }, off), T_LONG_L), "hold 1.1 s -> one LONG, no TAP on release");
  settle();
  check(run(1000, [](uint32_t t) { return (t % 50) < 5; }, off).empty(), "5 ms glitches every 50 ms (noise) -> nothing");
  settle();
  check(run(3000, off, [](uint32_t t) { return (t / 200) % 2; }).empty(), "charger line (GPIO1) toggling -> no touch events in single-pad mode");
  settle();
  {
    auto v = run(1500, [](uint32_t t) { return t < 100 || (t >= 700 && t < 800); }, off);
    check(v.size() == 2 && v[0] == T_TAP_L && v[1] == T_TAP_L, "two taps 600 ms apart -> two TAPs (not a double)");
  }
  // ------------------------------------------------ v1 two-pad mode: swipe still works
  touchSetSinglePad(false); settle();
  check(only(run(1200, [](uint32_t t) { return t < 150; }, [](uint32_t t) { return t >= 100 && t < 250; }), T_SWIPE_LR), "v1: L then R within 250 ms -> SWIPE L->R");
  touchSetSinglePad(true); settle();

  // ------------------------------------------------ battery %
  check(lipoPercent(3300) == 0 && lipoPercent(4200) == 100 && lipoPercent(3500) == 5, "lipoPercent: 3.3 V = 0 %, 3.5 V = 5 %, 4.2 V = 100 %");
  bool mono = true; for (int mv = 3200; mv < 4300; mv += 5) mono &= lipoPercent(mv) <= lipoPercent(mv + 5);
  check(mono, "lipoPercent never goes down as voltage goes up");
  // ------------------------------------------------ v1.5 charger status on GPIO1
  powerPinsInit(); powerSetBoardV15(true);
  check(chrgPin == 1 && mock::mode[1] == INPUT_PULLUP && mock::mode[20] == INPUT, "v1.5: charger status read on GPIO1 (pull-up), GPIO20 released");
  mock::vbat_mv = 4150; mock::level[1] = LOW; batteryUpdate();
  check(batt.charging && !batt.justFull, "CHRG low -> charging");
  mock::vbat_mv = 4190; mock::level[1] = HIGH; batteryUpdate();
  check(!batt.charging && batt.justFull, "CHRG goes high at 4.19 V -> FULL reported once");
  batteryUpdate();
  check(!batt.justFull, "...and only once");
  mock::level[1] = LOW; batteryUpdate(); mock::vbat_mv = 3700; batt.mv = 0; mock::level[1] = HIGH; batteryUpdate();
  check(!batt.justFull, "lifted off the dock at 3.7 V -> no false FULL");
  batt.mv = 0; mock::vbat_mv = 3490; batteryUpdate();
  check(batteryInReserve(), "3.49 V, not charging -> reserve (knock-only)");
  mock::level[1] = LOW; batteryUpdate();
  check(!batteryInReserve(), "...but not while charging");
  // ------------------------------------------------ wake reasons
  mock::cause = ESP_SLEEP_WAKEUP_TIMER; check(wakeReason() == WAKE_TIMER, "timer wake -> dock check-in");
  mock::cause = ESP_SLEEP_WAKEUP_GPIO; mock::gpio_status = 1ULL << 3; check(wakeReason() == WAKE_KNOCK, "GPIO3 (IMU INT1) -> knock");
  mock::gpio_status = 1ULL << 0; check(wakeReason() == WAKE_TOUCH, "GPIO0 -> touch");
  mock::gpio_status = 1ULL << 1; check(wakeReason() == WAKE_CHARGE, "v1.5: GPIO1 -> put on the dock (charge), not a touch");
  mock::cause = ESP_SLEEP_WAKEUP_UNDEFINED; check(wakeReason() == WAKE_POWER_ON, "no wake cause -> power-on");
  // ------------------------------------------------ what deep sleep arms
  auto sleep = [](bool charging, uint64_t timer) {
    mock::armed_high = mock::armed_low = mock::timer_us = 0; batt.charging = charging;
    try { deepSleepUntilTouchOrKnock(timer, true); } catch (mock::DeepSleep&) { return true; }
    return false;
  };
  check(sleep(false, 0) && mock::armed_high == ((1ULL << 0) | (1ULL << 3)) && mock::armed_low == (1ULL << 1) && mock::timer_us == 0,
        "asleep off the dock: wakes on touch / knock (high) and charger start (GPIO1 low)");
  check(sleep(true, 120000000ULL) && mock::armed_high == ((1ULL << 0) | (1ULL << 3)) && mock::armed_low == 0 && mock::timer_us == 120000000ULL,
        "asleep while charging: GPIO1 NOT armed (no wake loop), 2 min check-in timer instead");
  printf("RESULT: %d pass, %d fail\n", passes, fails);
  return fails ? 1 : 0;
}
