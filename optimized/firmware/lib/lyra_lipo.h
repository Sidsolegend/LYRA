// =============================================================================
// lyra_lipo.h  -  1-cell LiPo voltage -> percent (plain C++, shared by the ring
// and the glasses; host-tested in tests/test_glasses_cues.py)
// =============================================================================
#pragma once
#include <stdint.h>

namespace lyra {

// LiPo open-circuit voltage -> % (typical 1-cell curve, light load)
inline uint8_t lipoPercent(int mv) {
  static const int16_t mvT[] = {3300, 3500, 3600, 3700, 3750, 3800, 3850, 3900, 4000, 4100, 4200};
  static const uint8_t pcT[] = {   0,    5,   10,   20,   30,   40,   50,   60,   75,   90,  100};
  if (mv <= mvT[0]) return 0;
  for (int i = 1; i < 11; i++)
    if (mv < mvT[i]) return pcT[i - 1] + (pcT[i] - pcT[i - 1]) * (mv - mvT[i - 1]) / (mvT[i] - mvT[i - 1]);
  return 100;
}

}  // namespace lyra
