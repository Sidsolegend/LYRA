// WAV header + loudness for the glasses' push-to-talk. No Arduino calls, so the host compiles
// the exact code the glasses run (tests/test_glasses_wav.py).
#pragma once
#include <cstdint>
#include <cstring>
#include <cmath>
#include <cstddef>

namespace lyrawav {

inline void put32(uint8_t* p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
inline void put16(uint8_t* p, uint16_t v) { p[0] = v; p[1] = v >> 8; }

// 44-byte header for 16 kHz mono 16-bit PCM of `pcm` bytes (what Jarvis's /glasses/ask expects)
inline void header(uint8_t* h, uint32_t pcm) {
  memcpy(h, "RIFF", 4); put32(h + 4, 36 + pcm); memcpy(h + 8, "WAVEfmt ", 8);
  put32(h + 16, 16); put16(h + 20, 1); put16(h + 22, 1); put32(h + 24, 16000);
  put32(h + 28, 32000); put16(h + 32, 2); put16(h + 34, 16); memcpy(h + 36, "data", 4); put32(h + 40, pcm);
}

// root-mean-square level of n samples
inline uint32_t rms(const int16_t* s, size_t n) {
  uint64_t acc = 0;
  for (size_t i = 0; i < n; i++) acc += (int64_t)s[i] * s[i];
  return n ? (uint32_t)std::sqrt((double)(acc / n)) : 0;
}

}  // namespace lyrawav
