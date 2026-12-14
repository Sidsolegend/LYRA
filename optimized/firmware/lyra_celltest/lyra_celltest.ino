// LYRA cell test (ESP32-C3 SuperMini powered from the 301012 cell): does the cell hold up through
// boot RF calibration and BLE traffic, with or without the motor across the cell?
//   - build with -DFULL_CAL=1 to erase the PHY calibration every boot (a FULL RF calibration, the worst case);
//     by default the chip reuses the calibration it saved on its last full one, like the ring after its first boot
//   - boots and brown-out resets are counted in flash; read them later over USB (cell disconnected)
//   - BLE "LYRA-CELLTEST" notifies every 100 ms to keep the radio busy
//   - build with -DWAKE_TEST for the ring's normal path: BLE starts only after a deep-sleep wake, 15 s on, 2 s asleep
//   - LED (GPIO8): 3 fast flashes at boot, then a 1 Hz heartbeat
#include <NimBLEDevice.h>
#include <Preferences.h>
#include "esp_phy_init.h"
#ifndef FULL_CAL
#define FULL_CAL 0               // 1: erase the PHY calibration every boot (worst case: full RF cal)
#endif

static const int LED = 8;                 // SuperMini LED, active low
static NimBLECharacteristic *tx;
static uint32_t boots, brownouts, wakes, advs;
static bool woke;

static void led(bool on) { digitalWrite(LED, on ? LOW : HIGH); }

void setup() {
  pinMode(LED, OUTPUT);
  for (int i = 0; i < 3; i++) { led(true); delay(80); led(false); delay(80); }

  Preferences p; p.begin("celltest", false);
  boots = p.getUInt("boots", 0) + 1;
  brownouts = p.getUInt("brown", 0) + (esp_reset_reason() == ESP_RST_BROWNOUT ? 1 : 0);
  p.putUInt("boots", boots); p.putUInt("brown", brownouts);
  woke = esp_reset_reason() == ESP_RST_DEEPSLEEP;
  wakes = p.getUInt("wakes", 0) + (woke ? 1 : 0); advs = p.getUInt("advs", 0);
  p.putUInt("wakes", wakes);
  Serial.begin(115200);
  Serial.printf("# celltest boots=%u brownouts=%u wakes=%u advs=%u last_reset=%d\n", boots, brownouts, wakes, advs, (int)esp_reset_reason());
  p.end();
#ifdef WAKE_TEST                          // -DWAKE_TEST: start BLE only after a deep-sleep wake (no RF calibration then)
  if (!woke) {
#ifndef COLD_WAIT_MS
#define COLD_WAIT_MS 4000                 // -DCOLD_WAIT_MS=50: the ring firmware's cold-boot bounce exactly
#endif
    uint32_t t0 = millis();               // window to send 'C' over USB
    while (millis() - t0 < COLD_WAIT_MS) {
      if (Serial.available() && Serial.read() == 'C') {
        Preferences q; q.begin("celltest", false); q.clear(); q.end(); Serial.println("# counters cleared");
      }
      delay(10);
    }
    esp_sleep_enable_timer_wakeup(COLD_WAIT_MS < 1000 ? 50000ULL : 2000000ULL); esp_deep_sleep_start();
  }
#endif

#ifdef NO_RADIO                           // -DNO_RADIO: CPU only, no BLE (does the cell + wiring run the chip at all?)
  return;
#endif
  if (FULL_CAL) esp_phy_erase_cal_data_in_nvs();   // force a full RF calibration on this boot
  NimBLEDevice::init("LYRA-CELLTEST");
  NimBLEDevice::setPower(0);              // same as the ring
  NimBLEServer *s = NimBLEDevice::createServer();
  s->advertiseOnDisconnect(true);
  NimBLEService *svc = s->createService("6E400201-B5A3-F393-E0A9-E50E24DCCA9E");
  tx = svc->createCharacteristic("6E400203-B5A3-F393-E0A9-E50E24DCCA9E", NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);
  svc->start();
  NimBLEAdvertising *a = NimBLEDevice::getAdvertising();
  a->setName("LYRA-CELLTEST");
  a->addServiceUUID(svc->getUUID());
  a->start();
  Preferences p2; p2.begin("celltest", false); advs = p2.getUInt("advs", 0) + 1; p2.putUInt("advs", advs); p2.end();   // reached advertising
}

void loop() {
  static uint32_t last = 0;
  uint32_t now = millis();
  led((now / 100) % 10 == 0);             // heartbeat: 100 ms on per second
  if (now - last >= 100) {
    last = now;
    char b[48]; snprintf(b, sizeof(b), "boot %u up %lus brown %u", boots, (unsigned long)(now / 1000), brownouts);
    if (tx) { tx->setValue(b); tx->notify(); }
  }
  if (Serial.available() && Serial.read() == 'C') {   // 'C' over USB: reset the counters
    Preferences p; p.begin("celltest", false); p.clear(); p.end(); boots = brownouts = wakes = advs = 0;
    Serial.println("# counters cleared");
  }
#ifdef WAKE_TEST
#ifdef AUTO_RESTART                       // -DAUTO_RESTART: end each BLE phase with a software reset (a cold-boot path) instead
  if (woke && now > 15000) esp_restart();  // of a sleep, so the cold-boot bounce repeats hands-free
#endif
  if (woke && now > 15000) { esp_sleep_enable_timer_wakeup(2000000ULL); esp_deep_sleep_start(); }
#endif
  delay(5);
}
