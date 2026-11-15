// Writes lyra_wav.h's header for N bytes of a 440 Hz-ish tone to stdout, then prints rms to stderr.
#include <cstdio>
#include <cstdlib>
#include <vector>
#include "../firmware/lyra_glasses/lyra_wav.h"
int main(int argc, char** argv) {
  size_t n = argc > 1 ? (size_t)atoi(argv[1]) : 1600;
  std::vector<int16_t> pcm(n);
  for (size_t i = 0; i < n; i++) pcm[i] = (i / 18) % 2 ? 1000 : -1000;       // square wave, rms 1000
  uint8_t h[44];
  lyrawav::header(h, (uint32_t)(n * 2));
  fwrite(h, 1, 44, stdout);
  fwrite(pcm.data(), 2, n, stdout);
  fprintf(stderr, "%u %u\n", lyrawav::rms(pcm.data(), n), lyrawav::rms(pcm.data(), 0));
  return 0;
}
