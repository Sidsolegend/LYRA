// =============================================================================
// LYRA - GLASSES BUILD   (Seeed XIAO ESP32-S3, clip-on teleprompter for the temple arm)
// =============================================================================
// A cue display seen through a 12 mm lens + 45 deg combiner in front of the glasses lens.
// It connects to the ring over BLE as a second host ("LYRA-RING", see lyra_ring.ino for the
// text protocol; the ring takes two hosts, so the phone can stay connected) and steps
// through a script:
//   EVT FLICK,*      -> next cue            TOUCH SWIPE,LR -> next cue
//   EVT TWIST,*      -> previous cue        TOUCH SWIPE,RL -> previous cue
//   EVT PINCH        -> blank / unblank     TOUCH DOUBLE,* -> restart the timer
// Jarvis mode (lyra_jarvis.h): a phone page bridges Bluetooth to the Jarvis hub, which sends
// cards (a title bar and three lines), a state word, alerts and the time. Flick / twist page
// through the cards; TOUCH DOUBLE,R toggles script <-> Jarvis. Every ring gesture is also
// forwarded to the host as "G <ring line>" so Jarvis can react to it.
// Built with -DLYRA_VISION (XIAO Sense, see lyra_vision.h) a pinch takes a photo instead
// and the answer replaces the cue for a few seconds; BLANK still works as a command.
// Gestures only arrive while the ring is armed (double flick) or in clutch mode, which is
// the one to present with: gestures count only while the thumb is on the emblem. Touch
// LONG/TAP are ignored here because holding the emblem for clutch produces them.
//
// Screen: 4 cue lines + a status line "S<slide>/<slides>  <ring>mm:ss". Ring mark:
//   *  connected, armed or clutch seen     -  connected, not seen armed yet     ?  no ring
// While blanked, the next flick or twist only brings the cue back.
//
// Wiring:  OLED SDA -> D4 (GPIO5), SCL -> D5 (GPIO6), VCC 3V3, GND
//          LiPo on the BAT+/BAT- pads under the board, slide switch in BAT+.
// OLED: 0.42" 72x40 SSD1306 by default (a 72x40 window inside the 128x64 controller RAM);
// build with -DLYRA_OLED_128X32 for the 0.91" strip.
//
// Script: plain text over USB serial or Bluetooth (tools/glasses_send_script.py), kept in LittleFS,
// parsed by lyra_cues.h (host-tested in tests/test_glasses_cues.py).
//   ## Title        starts a new slide (the title itself is not shown)
//   text lines      one cue; a blank line ends it. Words wrap to the screen width;
//                   text past the 4th line is cut (the loader prints a warning).
// Commands, over USB serial (115200, USB CDC On Boot must be Enabled) or Bluetooth:
//   SCRIPT ... END   replace the script        NEXT | BACK | BLANK | RESET   as gestures
//   MIRROR H|V 0|1   flip for the combiner     OFFSET <x> <y>   panel window in RAM
//   CONTRAST <0-255> brightness                TEST   border + centre cross for alignment
//   RING <cmd>       forward to the ring (e.g. RING CLUTCH 1)        INFO   state dump
//   BATT 1|0         battery gauge fitted / not fitted
// Mirror, offset and contrast are saved in NVS.
// Auto-off: 10 min with no ring and no serial command -> deep sleep until power-cycled.
//
// Battery gauge (optional): two 220k resistors in series from the switched battery + to
// GND, their midpoint to D0. Then send BATT 1 once. INFO shows the level, the ring mark
// flashes '!' under 10 %, and the glasses switch off when the cell is empty. Without the
// resistors leave it off (BATT 0, the default): a floating pin reads nonsense.
// =============================================================================
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <NimBLEDevice.h>
#include <LittleFS.h>
#include <Preferences.h>
#include "lyra_cues.h"
#include "lyra_jarvis.h"
#include "../lib/lyra_lipo.h"

// Optional chime through a MAX98357A + small speaker (-DLYRA_AUDIO; not with -DLYRA_VISION, which has its own audio).
// Wire: BCLK, LRC, DIN below; VIN 3V3, GND, SD left open. Plays on every alert / answer and on the BEEP command.
#if defined(LYRA_AUDIO) && !defined(LYRA_VISION) && (defined(LYRA_C3) || defined(LYRA_ESP32DEV))
#include <ESP_I2S.h>
#if defined(LYRA_C3)
static constexpr int PIN_I2S_BCLK = 3, PIN_I2S_WS = 4, PIN_I2S_DOUT = 5;        // C3 SuperMini
#else
static constexpr int PIN_I2S_BCLK = 26, PIN_I2S_WS = 25, PIN_I2S_DOUT = 27;    // classic ESP32 DevKit
#endif
I2SClass chimeI2s; bool chimeUp = false;
void chime(int hz, int ms) {
  if (!chimeUp) {
    chimeI2s.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT);
    chimeUp = chimeI2s.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
    if (!chimeUp) return;
  }
  static int16_t buf[160];                                 // 10 ms of 16 kHz mono
  float ph = 0, step = 2.0f * PI * hz / 16000.0f;
  for (int t = 0; t < ms; t += 10) {
    for (int i = 0; i < 160; i++) { buf[i] = (int16_t)(sinf(ph) * 6000); ph += step; }
    chimeI2s.write((uint8_t*)buf, sizeof(buf));
  }
}
#else
inline void chime(int, int) {}
#endif

#define SVC_UUID "6E400201-B5A3-F393-E0A9-E50E24DCCA9E"
#define RX_UUID  "6E400202-B5A3-F393-E0A9-E50E24DCCA9E"
#define TX_UUID  "6E400203-B5A3-F393-E0A9-E50E24DCCA9E"

#if defined(LYRA_C3)
static constexpr int PIN_SDA = 6, PIN_SCL = 7;           // desk-test build on an ESP32-C3 SuperMini
#elif defined(LYRA_ESP32DEV)
static constexpr int PIN_SDA = 21, PIN_SCL = 22;         // desk-test build on a classic ESP32 DevKit
#else
static constexpr int PIN_SDA = 5, PIN_SCL = 6;           // XIAO D4 / D5
#endif
static constexpr uint8_t OLED_ADDR = 0x3C;
#ifdef LYRA_ESP32DEV
static constexpr int PIN_VBAT = 34;                      // GPIO1 is UART TX on a classic ESP32; 34 is ADC1, input only
#else
static constexpr int PIN_VBAT = 1;                       // XIAO D0 (ADC1), 220k/220k divider
#endif

#ifdef LYRA_OLED_128X32
static constexpr int RAM_W = 128, RAM_H = 32, W = 128, H = 32;
static constexpr int DEF_OFF_X = 0, DEF_OFF_Y = 0;
#else
static constexpr int RAM_W = 128, RAM_H = 64, W = 72, H = 40;
static constexpr int DEF_OFF_X = 28, DEF_OFF_Y = 0;      // 72x40 glass sits on columns 28..99
#endif
static constexpr int COLS = W / 6, ROWS = H / 8, CUE_LINES = ROWS - 1;   // 6x8 font
static constexpr int MAX_CUES = 200;
static_assert(COLS <= cues::MAX_COLS && CUE_LINES <= cues::MAX_LINES, "screen larger than a Cue holds");

Adafruit_SSD1306 oled(RAM_W, RAM_H, &Wire, -1);
Preferences prefs;

// ---- settings (NVS) -------------------------------------------------------------------
bool mirrorH = true, mirrorV = false;                     // one 45 deg reflection: mirror H
int  offX = DEF_OFF_X, offY = DEF_OFF_Y;
uint8_t contrast = 255;                                   // the combiner loses most of the light
bool battOn = false;                                      // divider fitted (BATT 1)

void loadSettings() {
  prefs.begin("glasses", true);
  mirrorH = prefs.getBool("mirH", mirrorH); mirrorV = prefs.getBool("mirV", mirrorV);
  offX = prefs.getInt("offX", offX); offY = prefs.getInt("offY", offY);
  contrast = prefs.getUChar("contrast", contrast);
  battOn = prefs.getBool("batt", battOn);
  prefs.end();
}
void saveSettings() {
  prefs.begin("glasses", false);
  prefs.putBool("mirH", mirrorH); prefs.putBool("mirV", mirrorV);
  prefs.putInt("offX", offX); prefs.putInt("offY", offY); prefs.putUChar("contrast", contrast);
  prefs.putBool("batt", battOn);
  prefs.end();
}

// ---- script (parsing + wrap in lyra_cues.h) ------------------------------------------
using cues::Cue;
jarvis::Deck deck;                                        // Jarvis cards, state, clock (lyra_jarvis.h)
Cue* cues_ = nullptr;                                     // MAX_CUES x 90 B = ~18 KB of heap
int cueCount = 0, slideCount = 0, cur = 0;

void say(const char* fmt, ...);                            // USB serial + BLE host, defined with the host link
void onCueCut(int cueNo, int lineNo) { say("! cue %d (near line %d) is cut after %d lines", cueNo, lineNo, CUE_LINES); }

void loadScript() {
  cues::Parser p;
  p.begin(cues_, MAX_CUES, COLS, CUE_LINES);
  p.onCut = onCueCut;
  cur = 0;
  File f = LittleFS.open("/script.txt", "r");
  if (!f) p.line("No script. Send one over USB.");
  while (f && f.available()) p.line(f.readStringUntil('\n').c_str());
  if (f) f.close();
  p.finish();
  cueCount = p.count; slideCount = p.slides();
  if (p.dropped) say("! script cut at %d cues", MAX_CUES);
  say("# script: %d cues, %d slides", cueCount, slideCount);
}

// ---- battery gauge (optional divider on D0) ---------------------------------------------
int battMv = 0;
uint8_t battPct = 100, battEmptyReads = 0;
static constexpr uint8_t BATT_LOW_PCT = 10;
bool battLow() { return battOn && battMv > 0 && battPct <= BATT_LOW_PCT; }
void battUpdate() {
  if (!battOn) return;
  uint32_t sum = 0;
  for (int i = 0; i < 8; i++) sum += analogReadMilliVolts(PIN_VBAT);
  int mv = (int)(sum / 8) * 2;                            // 220k/220k divider
  battMv = battMv ? (battMv * 3 + mv) / 4 : mv;           // light smoothing
  battPct = lyra::lipoPercent(battMv);
  battEmptyReads = battPct == 0 ? battEmptyReads + 1 : 0;
}

// ---- display --------------------------------------------------------------------------
bool blanked = false, testPattern = false;
// A short message shown in place of the cue until it expires or a gesture dismisses it
// (the vision build's answers; also usable for notices).
Cue notice;
uint32_t noticeUntilMs = 0;
bool noticeUp() { return noticeUntilMs && (int32_t)(noticeUntilMs - millis()) > 0; }
void draw();
void showAnswer(const char* text, uint32_t ms) {
  chime(1200, 120);
  cues::wrap(text, COLS, CUE_LINES, &notice);
  noticeUntilMs = millis() + ms; if (!noticeUntilMs) noticeUntilMs = 1;
  draw();
}
uint32_t timerStartMs = 0;                                // 0 = not started
bool ringConnected = false, ringArmed = false;
// Left on in a bag, BLE scanning drains a 250 mAh cell in a few hours. With no ring and no
// serial command for this long, the glasses switch themselves off (deep sleep with no wake
// source: only the power switch or reset turns them back on). A connected ring never times out.
static constexpr uint32_t AUTO_OFF_MS = 10UL * 60 * 1000;
uint32_t lastActivityMs = 0;

// Where the visible window sits in RAM. Segment remap reverses all 128 columns, so the
// window moves; COM remap only reverses the H multiplexed rows, so it does not.
int winX() { return mirrorH ? RAM_W - W - offX : offX; }
int winY() { return offY; }

void applyPanel() {
#ifndef LYRA_OLED_128X32
  oled.ssd1306_command(SSD1306_SETMULTIPLEX); oled.ssd1306_command(H - 1);   // 40-row glass
  oled.ssd1306_command(0xAD); oled.ssd1306_command(0x30);                  // internal IREF: brighter (as U8g2's 72x40 init)
#endif
  oled.ssd1306_command(mirrorH ? 0xA0 : 0xA1);            // segment remap = left-right
  oled.ssd1306_command(mirrorV ? 0xC0 : 0xC8);            // COM scan = top-bottom
  oled.ssd1306_command(SSD1306_SETCONTRAST); oled.ssd1306_command(contrast);
}

// Jarvis view: inverse title bar, body lines, then "14:05 THNK 2" (time, Jarvis state, card).
void drawJarvis(int x0, int y0) {
  const int bodyRows = ROWS - 2;
  const bool any = deck.count() > 0;
  const jarvis::Card& c = deck.card[deck.shown];
  oled.fillRect(x0, y0, W, 8, SSD1306_WHITE);
  oled.setTextColor(SSD1306_BLACK);
  oled.setCursor(x0, y0); oled.print(any ? c.title : "JARVIS");
  oled.setTextColor(SSD1306_WHITE);
  if (any) {
    for (int i = 0; i < c.body.lines && i < bodyRows; i++) { oled.setCursor(x0, y0 + 8 * (1 + i)); oled.print(c.body.text[i]); }
  } else {
    oled.setCursor(x0, y0 + 8); oled.print("waiting for");
    oled.setCursor(x0, y0 + 16); oled.print("the phone");
  }
  char tm[8], st[cues::MAX_COLS + 1];
  int m = deck.localMinutes(millis());
  if (m < 0) snprintf(tm, sizeof(tm), "--:--"); else snprintf(tm, sizeof(tm), "%02d:%02d", m / 60, m % 60);
  snprintf(st, sizeof(st), "%s %-4s %d", tm, jarvis::stateWord(deck.state), deck.shown + 1);
  oled.setCursor(x0, y0 + 8 * (ROWS - 1)); oled.print(st);
}

void draw() {
  oled.clearDisplay();
  int x0 = winX(), y0 = winY();
  if (testPattern) {
    oled.drawRect(x0, y0, W, H, SSD1306_WHITE);
    oled.drawFastHLine(x0 + W / 2 - 4, y0 + H / 2, 9, SSD1306_WHITE);
    oled.drawFastVLine(x0 + W / 2, y0 + H / 2 - 4, 9, SSD1306_WHITE);
    oled.setCursor(x0 + 2, y0 + 2); oled.print("TEST");
  } else if (noticeUp()) {
    for (int i = 0; i < notice.lines; i++) { oled.setCursor(x0, y0 + 8 * i); oled.print(notice.text[i]); }
  } else if (deck.jarvisMode && !blanked) {
    drawJarvis(x0, y0);
  } else if (!blanked && cueCount) {
    const Cue& c = cues_[cur];
    for (int i = 0; i < c.lines; i++) { oled.setCursor(x0, y0 + 8 * i); oled.print(c.text[i]); }
    char st[cues::MAX_COLS + 1];
    uint32_t s = timerStartMs ? (millis() - timerStartMs) / 1000 : 0;
    char mark = !ringConnected ? '?' : (ringArmed ? '*' : '-');
    if (battLow() && (millis() / 1000) % 2) mark = '!';
    snprintf(st, sizeof(st), "S%d/%d", c.slide, slideCount);
    oled.setCursor(x0, y0 + 8 * CUE_LINES); oled.print(st);
    // "S12/20*04:12" = 12 chars: just fits the 72 px glass
    snprintf(st, sizeof(st), "%c%02lu:%02lu", mark, (unsigned long)(s / 60 % 100), (unsigned long)(s % 60));
    oled.setCursor(x0 + W - 6 * (int)strlen(st), y0 + 8 * CUE_LINES); oled.print(st);
  }
  oled.display();
}

// ---- actions --------------------------------------------------------------------------
// While blanked, next/back only bring the current cue back, so a stray gesture never skips.
void reportView();                                         // tells the host which view is up (host link, below)
void next() { if (noticeUp()) { noticeUntilMs = 0; return; } if (blanked) { blanked = false; return; } if (deck.jarvisMode) { deck.step(1); reportView(); return; } if (!timerStartMs) timerStartMs = millis(); if (cur < cueCount - 1) cur++; }
void back() { if (noticeUp()) { noticeUntilMs = 0; return; } if (blanked) { blanked = false; return; } if (deck.jarvisMode) { deck.step(-1); reportView(); return; } if (cur > 0) cur--; }
void toggleMode() { deck.jarvisMode = !deck.jarvisMode; reportView(); }
void toggleBlank() { if (noticeUp()) { noticeUntilMs = 0; return; } blanked = !blanked; }

void say(const char* fmt, ...);
#include "lyra_vision.h"                                  // empty unless built with -DLYRA_VISION

void hostSay(const char* fmt, ...);                        // BLE host only (no USB echo)
void handleRingLine(const char* s) {
  Serial.print("ring: "); Serial.println(s);
  if (!strncmp(s, "EVT ", 4) || !strncmp(s, "TOUCH ", 6)) hostSay("G %s", s);
  if (!strncmp(s, "EVT ", 4)) ringArmed = true;           // gestures only arrive armed or in clutch
  if (!strncmp(s, "EVT FLICK", 9) || !strcmp(s, "TOUCH SWIPE,LR")) next();
  else if (!strncmp(s, "EVT TWIST", 9) || !strcmp(s, "TOUCH SWIPE,RL")) back();
#ifdef LYRA_VISION
  else if (!strcmp(s, "EVT PINCH") || !strcmp(s, "EVT CUSTOM,LOOK")) { if (noticeUp()) noticeUntilMs = 0; else { vision::look(nullptr); return; } }
  else if (!strcmp(s, "TOUCH LONG,R")) { vision::talk(); return; }              // push-to-talk to Jarvis
#else
  else if (!strcmp(s, "EVT PINCH")) toggleBlank();
#endif
  else if (!strcmp(s, "TOUCH DOUBLE,R")) toggleMode();
  else if (!strncmp(s, "TOUCH DOUBLE", 12)) timerStartMs = millis();
  else if (!strcmp(s, "ARMED") || !strcmp(s, "CLUTCH 1")) ringArmed = true;
  else if (!strcmp(s, "DISARMED") || !strcmp(s, "CLUTCH 0")) ringArmed = false;
  else return;
  draw();
}

// ---- BLE client (same pattern as lyra_lantern.ino) --------------------------------------
NimBLEClient* client = nullptr;
NimBLERemoteCharacteristic* ringRx = nullptr;
const NimBLEAdvertisedDevice* found = nullptr;
volatile bool doConnect = false;
QueueHandle_t ringLines;                                  // notify callback -> loop()

class ScanCB : public NimBLEScanCallbacks {
  void onResult(const NimBLEAdvertisedDevice* d) override {
    if (d->isAdvertisingService(NimBLEUUID(SVC_UUID))) { found = d; doConnect = true; NimBLEDevice::getScan()->stop(); }
  }
};
void onNotify(NimBLERemoteCharacteristic* c, uint8_t* data, size_t len, bool) {
  char line[64];
  size_t n = len < sizeof(line) - 1 ? len : sizeof(line) - 1;
  memcpy(line, data, n); line[n] = 0;
  char* nl = strchr(line, '\n'); if (nl) *nl = 0;
  xQueueSend(ringLines, line, 0);                         // a full queue drops the line, never blocks BLE
}
void startScan() { NimBLEDevice::getScan()->start(0, false, true); }

bool connectRing() {
  if (!client) {
    client = NimBLEDevice::createClient();
    client->setConnectionParams(12, 24, 0, 200);          // 15-30 ms interval: fast cue steps
  }
  if (!client->connect(found)) return false;
  NimBLERemoteService* svc = client->getService(SVC_UUID);
  if (!svc) { client->disconnect(); return false; }
  NimBLERemoteCharacteristic* tx = svc->getCharacteristic(TX_UUID);
  ringRx = svc->getCharacteristic(RX_UUID);
  if (!tx || !tx->subscribe(true, onNotify)) { client->disconnect(); return false; }
  Serial.println("# ring connected");
  return true;
}
void tellRing(const char* s) { if (ringRx && client && client->isConnected()) ringRx->writeValue((const uint8_t*)s, strlen(s), false); }

// ---- host link: the same text commands over USB serial or Bluetooth ---------------------
// BLE "LYRA-GLASSES" (Nordic-UART style, 6E4003xx): write newline-terminated lines to RX,
// replies come back on TX. tools/glasses_send_script.py --ble uses it; anything in range
// can, so do not leave the glasses on next to someone who would enjoy rewriting your talk.
#define HOST_SVC_UUID "6E400301-B5A3-F393-E0A9-E50E24DCCA9E"
#define HOST_RX_UUID  "6E400302-B5A3-F393-E0A9-E50E24DCCA9E"
#define HOST_TX_UUID  "6E400303-B5A3-F393-E0A9-E50E24DCCA9E"
static constexpr int HOST_LINE = 256;
NimBLECharacteristic* hostTx = nullptr;
volatile bool hostConnected = false;
QueueHandle_t hostLines;                                  // write callback -> loop()

// Notifications go out in 20-byte pieces: a browser (Web Bluetooth) cannot ask for a bigger
// MTU, and every line is '\n'-terminated so the receiver reassembles them.
void hostWrite(const char* b, int n) {
  if (!hostTx || !hostConnected) return;
  for (int i = 0; i < n; i += 20) {
    int k = n - i < 20 ? n - i : 20;
    hostTx->setValue((const uint8_t*)b + i, k); hostTx->notify();
    delay(4);                                             // let the stack drain between pieces
  }
}
static int vformat(char* b, size_t cap, const char* fmt, va_list ap) {
  int n = vsnprintf(b, cap - 1, fmt, ap);
  if (n < 0) return -1;
  if (n > (int)cap - 2) n = cap - 2;
  b[n] = '\n';
  return n + 1;
}
// Reply to whoever is listening: USB serial and, if connected, the BLE host.
void say(const char* fmt, ...) {
  char b[160];
  va_list ap; va_start(ap, fmt); int n = vformat(b, sizeof(b), fmt, ap); va_end(ap);
  if (n < 0) return;
  Serial.write((const uint8_t*)b, n);
  hostWrite(b, n);
}
void hostSay(const char* fmt, ...) {
  char b[160];
  va_list ap; va_start(ap, fmt); int n = vformat(b, sizeof(b), fmt, ap); va_end(ap);
  if (n > 0) hostWrite(b, n);
}
void reportView() { hostSay("V %s %d", deck.jarvisMode ? "jarvis" : "script", deck.shown + 1); }

class HostServerCB : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer* sv, NimBLEConnInfo& c) override { hostConnected = true; }
  void onDisconnect(NimBLEServer* sv, NimBLEConnInfo& c, int reason) override {
    hostConnected = false; NimBLEDevice::startAdvertising();
  }
};
class HostRxCB : public NimBLECharacteristicCallbacks {
  char buf[HOST_LINE]; int len = 0;
  void push() { buf[len] = 0; xQueueSend(hostLines, buf, pdMS_TO_TICKS(2000)); len = 0; }   // waits: back-pressure on a fast sender
  void onWrite(NimBLECharacteristic* ch, NimBLEConnInfo& c) override {
    std::string v = ch->getValue();
    for (char ch_ : v) {
      if (ch_ == '\n') push();
      else if (ch_ != '\r') { buf[len++] = ch_; if (len == HOST_LINE - 1) push(); }
    }
  }
};
void hostInit() {
  hostLines = xQueueCreate(16, HOST_LINE);
  NimBLEServer* server = NimBLEDevice::createServer();
  server->setCallbacks(new HostServerCB());
  NimBLEService* svc = server->createService(HOST_SVC_UUID);
  hostTx = svc->createCharacteristic(HOST_TX_UUID, NIMBLE_PROPERTY::NOTIFY);
  NimBLECharacteristic* rx = svc->createCharacteristic(HOST_RX_UUID, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR);
  rx->setCallbacks(new HostRxCB());
  svc->start();
  NimBLEAdvertising* adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(HOST_SVC_UUID); adv->enableScanResponse(true);
  NimBLEDevice::startAdvertising();
}

// Script upload: "SCRIPT", the script's lines, "END". Lines go straight to flash.
File scriptFile;
bool receiving = false;
uint32_t receiveMs = 0;
void finishScript() { scriptFile.close(); receiving = false; loadScript(); draw(); }

void handleLine(String c) {
  c.trim();
  if (receiving) {
    receiveMs = millis();
    if (c == "END") finishScript(); else scriptFile.println(c);
    return;
  }
  if (c.startsWith("J ")) {                               // Jarvis display lines (lyra_jarvis.h)
    if (deck.handle(c.c_str(), millis(), COLS) == jarvis::JR_BAD) say("? bad J line");
    if (deck.alertPending) { deck.alertPending = false; showAnswer(deck.alert, 8000); }
    else draw();
    // tell the host the view only when this line could have changed it (CLOCK = first line after a (re)link)
    if (c.startsWith("J MODE") || c.startsWith("J CARD") || c.startsWith("J CLEAR") || c.startsWith("J CLOCK")) reportView();
    return;
  }
  int a, b;
#ifdef LYRA_VISION
  if (vision::command(c)) return;
#endif
  if (c == "SCRIPT") {
    scriptFile = LittleFS.open("/script.txt", "w");
    if (!scriptFile) { say("! cannot write /script.txt"); return; }
    receiving = true; receiveMs = millis();
    say("# send the script, end with a line END");
    return;
  }
  else if (c == "NEXT") next();
  else if (c == "BACK") back();
  else if (c == "BLANK") toggleBlank();
  else if (c == "RESET") { timerStartMs = 0; cur = 0; blanked = false; }
  else if (c == "TEST") testPattern = !testPattern;
  else if (c == "BEEP") chime(1000, 300);
  else if (c == "MODE") toggleMode();
  else if (c.startsWith("MIRROR H ")) { mirrorH = c.endsWith("1"); saveSettings(); applyPanel(); }
  else if (c.startsWith("MIRROR V ")) { mirrorV = c.endsWith("1"); saveSettings(); applyPanel(); }
  else if (sscanf(c.c_str(), "OFFSET %d %d", &a, &b) == 2) { offX = constrain(a, 0, RAM_W - W); offY = constrain(b, 0, RAM_H - H); saveSettings(); }
  else if (sscanf(c.c_str(), "CONTRAST %d", &a) == 1) { contrast = constrain(a, 0, 255); saveSettings(); applyPanel(); }
  else if (c.startsWith("RING ")) { tellRing(c.substring(5).c_str()); return; }
  else if (c.startsWith("BATT ")) { battOn = c.endsWith("1"); battMv = 0; battEmptyReads = 0; saveSettings(); battUpdate(); }
  else if (c == "INFO") {
    say("# mode %s, %d jarvis cards, state %s", deck.jarvisMode ? "jarvis" : "script", deck.count(), jarvis::stateWord(deck.state));
    say("# cue %d/%d slide %d/%d blank %d ring %s%s mirror H%d V%d offset %d %d contrast %u",
        cur + 1, cueCount, cueCount ? cues_[cur].slide : 0, slideCount, blanked,
        ringConnected ? "connected" : "none", ringArmed ? " armed" : "",
        mirrorH, mirrorV, offX, offY, contrast);
    if (battOn) say("# battery %d mV, %u %%", battMv, battPct);
    else say("# battery gauge off (BATT 1 once the divider is fitted)");
#ifdef LYRA_VISION
    vision::info();
#endif
    return;
  }
  else { say("? SCRIPT NEXT BACK BLANK RESET TEST MODE J MIRROR OFFSET CONTRAST RING BATT INFO"); return; }
  draw();
}

// ---- main -----------------------------------------------------------------------------
void setup() {
  Serial.setRxBufferSize(4096);                           // a script arrives faster than LittleFS writes
  Serial.begin(115200);
  setCpuFrequencyMhz(80);                                 // enough for BLE + the OLED, saves battery
  cues_ = (Cue*)calloc(MAX_CUES, sizeof(Cue));
  ringLines = xQueueCreate(8, 64);
  loadSettings();
#ifdef LYRA_VISION
  vision::init();
#endif
  Wire.begin(PIN_SDA, PIN_SCL); Wire.setClock(400000);
  if (!oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR, true, false)) Serial.println("! OLED not found on D4/D5");
  applyPanel();
  oled.setTextSize(1); oled.setTextColor(SSD1306_WHITE); oled.setTextWrap(false);
  if (!LittleFS.begin(true)) Serial.println("! LittleFS mount failed");
  loadScript(); draw();
  NimBLEDevice::init("LYRA-GLASSES");
  NimBLEDevice::setMTU(247);
  hostInit();
  NimBLEScan* scan = NimBLEDevice::getScan();
  scan->setScanCallbacks(new ScanCB()); scan->setActiveScan(true); scan->setInterval(100); scan->setWindow(80);
  startScan();
  Serial.println("# LYRA-GLASSES ready, looking for LYRA-RING");
}

void powerOff(bool empty) {
  Serial.println(empty ? "# off: battery empty" : "# auto-off: no ring for 10 min");
  oled.clearDisplay();
  oled.setCursor(winX(), winY()); oled.print(empty ? "Battery" : "Off. Switch");
  oled.setCursor(winX(), winY() + 8); oled.print(empty ? "empty." : "off + on.");
  oled.display(); delay(3000);
  oled.ssd1306_command(SSD1306_DISPLAYOFF);               // panel sleep: a few uA
  NimBLEDevice::deinit(true);
  esp_deep_sleep_start();                                 // no wake source: never returns
}

void loop() {
  if (doConnect) {
    doConnect = false;
    if (connectRing()) { ringConnected = true; lastActivityMs = millis(); draw(); } else startScan();
  }
  if (client && !client->isConnected() && !NimBLEDevice::getScan()->isScanning()) {
    if (ringConnected) { ringConnected = false; ringArmed = false; lastActivityMs = millis(); draw(); }
    ringRx = nullptr; startScan();
  }
  char line[64];
  while (xQueueReceive(ringLines, line, 0) == pdTRUE) { lastActivityMs = millis(); handleRingLine(line); }
  if (Serial.available()) { lastActivityMs = millis(); handleLine(Serial.readStringUntil('\n')); }
  static char hostLine[HOST_LINE];
  while (xQueueReceive(hostLines, hostLine, 0) == pdTRUE) { lastActivityMs = millis(); handleLine(hostLine); }
  if (receiving && millis() - receiveMs > 30000) { say("! script upload timed out"); finishScript(); }
  if (!ringConnected && !hostConnected && millis() - lastActivityMs > AUTO_OFF_MS) powerOff(false);
  if (noticeUntilMs && !noticeUp()) { noticeUntilMs = 0; draw(); }      // notice expired: back to the cue
#ifdef LYRA_VISION
  vision::service();
#endif
  static uint32_t lastBattMs = 0;
  if (battOn && millis() - lastBattMs >= 10000) {
    lastBattMs = millis(); battUpdate();
    if (battEmptyReads >= 3) powerOff(true);              // 30 s at 0 %: stop before the cell's cut-off
  }
  static uint32_t lastTickMs = 0;                         // timer (or the low-battery flash): redraw once a second
  if ((timerStartMs || battLow() || deck.jarvisMode) && !blanked && millis() - lastTickMs >= 1000) { lastTickMs = millis(); draw(); }
  static uint32_t lastHostBattMs = 0;
  if (hostConnected && battOn && millis() - lastHostBattMs >= 60000) { lastHostBattMs = millis(); hostSay("B %u %d", battPct, battMv); }
  delay(5);
}
