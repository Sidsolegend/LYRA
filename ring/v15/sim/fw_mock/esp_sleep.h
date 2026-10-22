// Host-side stand-in for the ESP-IDF sleep API: records what the firmware arms before deep sleep.
#pragma once
#include <cstdint>
#include <stdexcept>
typedef enum { ESP_SLEEP_WAKEUP_UNDEFINED, ESP_SLEEP_WAKEUP_TIMER, ESP_SLEEP_WAKEUP_GPIO } esp_sleep_source_t;
typedef enum { ESP_GPIO_WAKEUP_GPIO_LOW = 0, ESP_GPIO_WAKEUP_GPIO_HIGH = 1 } esp_deepsleep_gpio_wake_up_mode_t;
namespace mock {
inline esp_sleep_source_t cause = ESP_SLEEP_WAKEUP_UNDEFINED;
inline uint64_t gpio_status = 0, armed_high = 0, armed_low = 0, timer_us = 0;
struct DeepSleep {};
}
inline esp_sleep_source_t esp_sleep_get_wakeup_cause() { return mock::cause; }
inline uint64_t esp_sleep_get_gpio_wakeup_status() { return mock::gpio_status; }
inline int esp_deep_sleep_enable_gpio_wakeup(uint64_t m, esp_deepsleep_gpio_wake_up_mode_t md) {
  (md == ESP_GPIO_WAKEUP_GPIO_HIGH ? mock::armed_high : mock::armed_low) |= m; return 0; }
inline int esp_sleep_enable_timer_wakeup(uint64_t us) { mock::timer_us = us; return 0; }
[[noreturn]] inline void esp_deep_sleep_start() { throw mock::DeepSleep{}; }
