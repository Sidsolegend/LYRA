// =============================================================================
// LYRA glasses - vision add-on (build with -DLYRA_VISION, PSRAM = OPI PSRAM)
// =============================================================================
// Needs the XIAO ESP32-S3 **Sense** (camera board fitted). A pinch, or LOOK over
// serial / Bluetooth, takes one photo, sends it to glasses/server/vision_server.py
// over Wi-Fi, shows the short answer on the OLED and speaks the long one.
//
//   capture LED   D8 (GPIO7) -> 220R -> LED -> GND, facing forward. It is lit for
//                 as long as the camera is powered: do not remove it.
//   MAX98357A     BCLK D1 (GPIO2), LRC D2 (GPIO3), DIN D3 (GPIO4), SD D9 (GPIO8),
//                 VIN 3V3, GND; its outputs go to the bone-conduction transducer.
//   camera        on the Sense board's own pins (below), nothing to wire.
//   microphone    the Sense board's own PDM mic (clock GPIO42, data GPIO41), nothing to wire.
//
// Push-to-talk (TALK): the capture LED is lit for as long as the microphone is open and the
// screen says Listening. It records until about 1.2 s of quiet after you speak (at most 10 s),
// sends the recording to Jarvis and plays the answer. Nothing is stored on the glasses, and the
// microphone is never open between talks. Half duplex: the microphone and the speaker are never
// on together. Jarvis treats what you say as typed chat: it cannot approve anything.
//
// Commands (USB serial or Bluetooth), saved in NVS:
//   WIFI <ssid>,<password>     the network the server is on (a phone hotspot works)
//   SERVER http://<ip>:8000    where vision_server.py runs
//   VOLUME <0-100>             speech volume          SOUND 1|0   speech on / off
//   LOOK [question]            take a photo now; default "What am I looking at?"
//   JARVIS http://<ip>:8792    Jarvis's glasses route (settings.glasses_voice in jarvis2); at home
//   http://<ip>:8792, away from home https://<host>.ts.net:8443 (Tailscale Funnel on the hub).
//   With JARVIS and TOKEN set, LOOK asks Jarvis (Gemini Flash) instead of SERVER's vision_server.py.
//   TOKEN <16+ characters>     must equal GLASSES_TOKEN in jarvis2's .env (never printed back)
//   TALK                       push-to-talk now (the ring's long-press on the right pad does it too)
//
// Between looks the camera is off and Wi-Fi drops after a minute, so the battery
// only pays for the looks themselves. No photo is kept on the glasses.
// =============================================================================
#pragma once
#ifdef LYRA_VISION
#include <WiFi.h>
#include <HTTPClient.h>
#include <ESP_I2S.h>
#include "esp_camera.h"
#include "lyra_wav.h"
#include "lyra_roots.h"
#include <WiFiClientSecure.h>
#include <time.h>

namespace vision {

static constexpr int PIN_LED = 7, PIN_I2S_BCLK = 2, PIN_I2S_WS = 3, PIN_I2S_DOUT = 4, PIN_AMP_SD = 8;
static constexpr uint32_t WIFI_CONNECT_MS = 10000, WIFI_IDLE_OFF_MS = 60000, HTTP_TIMEOUT_MS = 30000;
static constexpr size_t MAX_AUDIO = 600 * 1024;           // about 18 s at 16 kHz mono

String ssid, pass, server, jarvis, token;
uint8_t volume = 70;
bool sound = true, i2sUp = false;
uint32_t lastUseMs = 0;
I2SClass i2s;

void load() {
  Preferences p; p.begin("vision", true);
  ssid = p.getString("ssid", ""); pass = p.getString("pass", ""); server = p.getString("server", "");
  jarvis = p.getString("jarvis", ""); token = p.getString("token", "");
  volume = p.getUChar("vol", volume); sound = p.getBool("sound", sound);
  p.end();
}
void save() {
  Preferences p; p.begin("vision", false);
  p.putString("ssid", ssid); p.putString("pass", pass); p.putString("server", server);
  p.putString("jarvis", jarvis); p.putString("token", token);
  p.putUChar("vol", volume); p.putBool("sound", sound);
  p.end();
}

void init() {
  pinMode(PIN_LED, OUTPUT); digitalWrite(PIN_LED, LOW);
  pinMode(PIN_AMP_SD, OUTPUT); digitalWrite(PIN_AMP_SD, LOW);    // amp asleep until there is speech
  load();
}

// XIAO ESP32-S3 Sense camera wiring (Seeed's camera_pins.h, CAMERA_MODEL_XIAO_ESP32S3)
bool cameraOn() {
  camera_config_t c = {};
  c.pin_pwdn = -1; c.pin_reset = -1; c.pin_xclk = 10; c.pin_sccb_sda = 40; c.pin_sccb_scl = 39;
  c.pin_d7 = 48; c.pin_d6 = 11; c.pin_d5 = 12; c.pin_d4 = 14; c.pin_d3 = 16; c.pin_d2 = 18; c.pin_d1 = 17; c.pin_d0 = 15;
  c.pin_vsync = 38; c.pin_href = 47; c.pin_pclk = 13;
  c.xclk_freq_hz = 20000000; c.ledc_timer = LEDC_TIMER_0; c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG; c.frame_size = FRAMESIZE_VGA; c.jpeg_quality = 12;
  c.fb_count = 1; c.fb_location = CAMERA_FB_IN_PSRAM; c.grab_mode = CAMERA_GRAB_LATEST;
  return esp_camera_init(&c) == ESP_OK;
}

bool wifiUp() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA); WiFi.begin(ssid.c_str(), pass.c_str());
  for (uint32_t t0 = millis(); millis() - t0 < WIFI_CONNECT_MS; delay(100))
    if (WiFi.status() == WL_CONNECTED) return true;
  return false;
}

// 16-bit PCM in place, 0..100 %
void scale(uint8_t* wav, size_t len) {
  if (volume >= 100 || len < 44) return;
  int16_t* s = (int16_t*)(wav + 44);
  for (size_t i = 0, n = (len - 44) / 2; i < n; i++) s[i] = (int32_t)s[i] * volume / 100;
}

void speak(uint8_t* wav, size_t len) {
  if (!i2sUp) {
    i2s.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT);
    i2sUp = i2s.begin(I2S_MODE_STD, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);
    if (!i2sUp) { say("! I2S start failed"); return; }
  }
  scale(wav, len);
  digitalWrite(PIN_AMP_SD, HIGH); delay(15);              // amp wake-up
  i2s.playWAV(wav, len);
  delay(60); digitalWrite(PIN_AMP_SD, LOW);
}

// https:// addresses need the right time to check the certificate: ask the internet for it.
bool clockOk() {
  if (time(nullptr) > 1700000000) return true;
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  for (uint32_t t0 = millis(); millis() - t0 < 6000; delay(100))
    if (time(nullptr) > 1700000000) return true;
  return false;
}

// Starts an HTTP request to `url`; https:// ones trust only the two roots above. `tls` must outlive `http`.
bool openUrl(HTTPClient& http, WiFiClientSecure& tls, const String& url) {
  if (!url.startsWith("https://")) return http.begin(url);
  if (!clockOk()) return false;
  tls.setCACert(LYRA_ROOTS);
  return http.begin(tls, url);
}

const char* failText(int code) {
  return code == 401 ? "Bad token" : code == 429 ? "Slow down" : code == 413 ? "Too big" :
         code == 504 ? "Too slow" : code < 0 ? "No Jarvis" : "Jarvis error";
}

// One look. Blocks for a few seconds; the display says what is happening.
void look(const char* question) {
  lastUseMs = millis();
  const bool viaJarvis = jarvis.length() && token.length() >= 16;     // else the old vision_server.py
  if (!ssid.length() || (!viaJarvis && !server.length())) { showAnswer("Set WIFI and JARVIS+TOKEN", 6000); return; }

  showAnswer("Looking...", 60000);
  digitalWrite(PIN_LED, HIGH);                            // on before the sensor is powered
  if (!cameraOn()) { digitalWrite(PIN_LED, LOW); showAnswer("Camera not found", 6000); return; }
  camera_fb_t* fb = esp_camera_fb_get();                  // first frame: exposure still settling
  if (fb) esp_camera_fb_return(fb);
  delay(150);
  fb = esp_camera_fb_get();
  if (!fb) { esp_camera_deinit(); digitalWrite(PIN_LED, LOW); showAnswer("Photo failed", 6000); return; }

  String text; uint8_t* audio = nullptr; size_t audioLen = 0; int code = -1;
  if (!wifiUp()) text = "No Wi-Fi";
  else {
    showAnswer("Thinking...", 60000);
    WiFiClientSecure tls;
    HTTPClient http;
    const String url = viaJarvis ? jarvis + "/glasses/look" : server + (sound ? "/identify" : "/identify?audio=0");
    if (!openUrl(http, tls, url)) { esp_camera_fb_return(fb); esp_camera_deinit(); digitalWrite(PIN_LED, LOW); showAnswer("No clock or address", 4000); return; }
    if (viaJarvis) http.addHeader("X-Glasses-Token", token);
    http.setTimeout(HTTP_TIMEOUT_MS);
    const char* keep[] = {"X-Text"};
    http.collectHeaders(keep, 1);
    http.addHeader("Content-Type", "image/jpeg");
    if (question && *question) http.addHeader("X-Question", question);
    code = http.POST(fb->buf, fb->len);
    if (code == 200) {
      text = http.header("X-Text");
      int size = http.getSize();
      if (sound && size > 44 && (size_t)size <= MAX_AUDIO && (audio = (uint8_t*)ps_malloc(size))) {
        NetworkClient* in = http.getStreamPtr();
        for (uint32_t t0 = millis(); audioLen < (size_t)size && millis() - t0 < HTTP_TIMEOUT_MS;) {
          int n = in->read(audio + audioLen, size - audioLen);
          if (n > 0) { audioLen += n; t0 = millis(); } else delay(2);
        }
        if (audioLen != (size_t)size) audioLen = 0;       // cut short: text only
      }
    } else text = viaJarvis ? failText(code) : code < 0 ? "No server" : "Server error";
    http.end();
  }
  esp_camera_fb_return(fb);
  esp_camera_deinit();
  digitalWrite(PIN_LED, LOW);                             // camera is off again

  say("# look: %s (http %d, %u bytes of speech)", text.c_str(), code, (unsigned)audioLen);
  showAnswer(text.length() ? text.c_str() : "No answer", 12000);
  if (audioLen) speak(audio, audioLen);
  free(audio);
  lastUseMs = millis();
}

// ---- push-to-talk ---------------------------------------------------------------------
static constexpr int PIN_MIC_CLK = 42, PIN_MIC_DATA = 41;
static constexpr uint32_t TALK_MAX_MS = 10000, TALK_WAIT_MS = 4000, TALK_QUIET_MS = 1200;
static constexpr size_t TALK_MAX_BYTES = 16000 * 2 * 10;

using lyrawav::rms;
void wavHeader(uint8_t* h, uint32_t pcm) { lyrawav::header(h, pcm); }

// Opens the microphone, records one utterance into buf+44, closes it. Returns PCM bytes (0 = none).
size_t record(uint8_t* buf) {
  if (i2sUp) { i2s.end(); i2sUp = false; }                // the speaker's port is closed first
  digitalWrite(PIN_AMP_SD, LOW);
  I2SClass mic;
  mic.setPinsPdmRx(PIN_MIC_CLK, PIN_MIC_DATA);
  if (!mic.begin(I2S_MODE_PDM_RX, 16000, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO)) { say("! mic start failed"); return 0; }
  int16_t* pcm = (int16_t*)(buf + 44);
  const size_t chunk = 320;                               // 20 ms
  size_t n = 0; bool spoke = false; uint32_t noise = 0, thr = 0, quietSince = 0;
  uint32_t t0 = millis();
  for (int i = 0; i < 6; i++) { int16_t junk[chunk]; mic.readBytes((char*)junk, sizeof(junk)); }   // mic settling
  for (int i = 0; i < 10; i++) {                          // ~200 ms of room noise sets the threshold
    mic.readBytes((char*)(pcm + n), chunk * 2);
    noise = max(noise, rms(pcm + n, chunk));
  }
  thr = max<uint32_t>(noise * 3, 400);
  while (millis() - t0 < TALK_MAX_MS && (n + chunk) * 2 <= TALK_MAX_BYTES) {
    size_t got = mic.readBytes((char*)(pcm + n), chunk * 2) / 2;
    if (!got) { delay(2); continue; }
    uint32_t level = rms(pcm + n, got);
    n += got;
    if (level > thr) { spoke = true; quietSince = 0; }
    else if (spoke) { if (!quietSince) quietSince = millis(); else if (millis() - quietSince > TALK_QUIET_MS) break; }
    else if (millis() - t0 > TALK_WAIT_MS) break;       // nobody spoke
  }
  mic.end();
  if (!spoke) return 0;
  wavHeader(buf, n * 2);
  return n * 2;
}

void talk() {
  lastUseMs = millis();
  if (!ssid.length() || !jarvis.length() || token.length() < 16) { showAnswer("Set WIFI, JARVIS, TOKEN", 6000); return; }
  uint8_t* buf = (uint8_t*)ps_malloc(44 + TALK_MAX_BYTES);
  if (!buf) { showAnswer("Out of memory", 4000); return; }
  digitalWrite(PIN_LED, HIGH);                            // lit for exactly as long as the mic is open
  showAnswer("Listening...", 15000);
  size_t pcm = record(buf);
  digitalWrite(PIN_LED, LOW);
  if (!pcm) { free(buf); showAnswer("Didn't hear you", 3000); return; }

  String text; uint8_t* audio = nullptr; size_t audioLen = 0; int code = -1;
  if (!wifiUp()) text = "No Wi-Fi";
  else {
    showAnswer("Thinking...", 60000);
    WiFiClientSecure tls;
    HTTPClient http;
    if (!openUrl(http, tls, jarvis + "/glasses/ask")) { free(buf); showAnswer("No clock or address", 4000); return; }
    http.setTimeout(HTTP_TIMEOUT_MS);
    const char* keep[] = {"X-Text"};
    http.collectHeaders(keep, 1);
    http.addHeader("Content-Type", "audio/wav");
    http.addHeader("X-Glasses-Token", token);
    code = http.POST(buf, 44 + pcm);
    if (code == 200) {
      text = http.header("X-Text");
      int size = http.getSize();
      if (sound && size > 44 && (size_t)size <= MAX_AUDIO && (audio = (uint8_t*)ps_malloc(size))) {
        NetworkClient* in = http.getStreamPtr();
        for (uint32_t t1 = millis(); audioLen < (size_t)size && millis() - t1 < HTTP_TIMEOUT_MS;) {
          int got = in->read(audio + audioLen, size - audioLen);
          if (got > 0) { audioLen += got; t1 = millis(); } else delay(2);
        }
        if (audioLen != (size_t)size) audioLen = 0;
      }
    } else text = failText(code);
    http.end();
  }
  free(buf);                                              // the recording is gone
  say("# talk: %s (http %d, %u bytes of speech)", text.c_str(), code, (unsigned)audioLen);
  showAnswer(text.length() ? text.c_str() : "No answer", 12000);
  if (audioLen) speak(audio, audioLen);
  free(audio);
  lastUseMs = millis();
}

// true if the line was a vision command
bool command(const String& c) {
  int v;
  if (c.startsWith("WIFI ")) {
    int comma = c.indexOf(',');
    if (comma < 0) { say("? WIFI <ssid>,<password>"); return true; }
    ssid = c.substring(5, comma); pass = c.substring(comma + 1); save();
    WiFi.disconnect(true);
    say("# wifi set to %s", ssid.c_str());
  }
  else if (c.startsWith("SERVER ")) { server = c.substring(7); server.trim(); if (server.endsWith("/")) server.remove(server.length() - 1); save(); say("# server %s", server.c_str()); }
  else if (sscanf(c.c_str(), "VOLUME %d", &v) == 1) { volume = constrain(v, 0, 100); save(); }
  else if (c.startsWith("SOUND ")) { sound = c.endsWith("1"); save(); }
  else if (c.startsWith("JARVIS ")) { jarvis = c.substring(7); jarvis.trim(); if (jarvis.endsWith("/")) jarvis.remove(jarvis.length() - 1); save(); say("# jarvis %s", jarvis.c_str()); }
  else if (c.startsWith("TOKEN ")) { token = c.substring(6); token.trim(); save(); say("# token %s", token.length() >= 16 ? "set" : "too short (16+ characters)"); }
  else if (c == "TALK") talk();
  else if (c == "LOOK") look(nullptr);
  else if (c.startsWith("LOOK ")) look(c.c_str() + 5);
  else return false;
  return true;
}

void service() {
  if (WiFi.getMode() != WIFI_OFF && millis() - lastUseMs > WIFI_IDLE_OFF_MS) { WiFi.disconnect(true); WiFi.mode(WIFI_OFF); }
}

void info() {
  say("# talk: jarvis %s token %s", jarvis.length() ? jarvis.c_str() : "unset", token.length() >= 16 ? "set" : "unset");
  say("# vision: wifi %s (%s) server %s volume %u sound %d",
      ssid.length() ? ssid.c_str() : "unset", WiFi.status() == WL_CONNECTED ? "up" : "down",
      server.length() ? server.c_str() : "unset", volume, sound);
}

}  // namespace vision
#endif
