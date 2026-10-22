// Host-side stand-in for the Arduino core: just enough for lyra_touch.h / lyra_power.h.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <map>
#define HIGH 1
#define LOW 0
#define INPUT 0x01
#define INPUT_PULLUP 0x05
#define RTC_DATA_ATTR
namespace mock {
inline uint32_t now = 0;                                  // ms
inline std::map<int, int> level, mode;                    // pin -> level / pinMode
inline int vbat_mv = 3900;                                // what the divider sees x2
}
inline uint32_t millis() { return mock::now; }
inline int digitalRead(int p) { return mock::level.count(p) ? mock::level[p] : (mock::mode[p] == INPUT_PULLUP ? HIGH : LOW); }
inline void pinMode(int p, int m) { mock::mode[p] = m; }
inline void analogReadResolution(int) {}
inline uint32_t analogReadMilliVolts(int) { return mock::vbat_mv / 2; }
struct MockSerial { void flush() {} void println(const char*) {} };
inline MockSerial Serial;
