// =============================================================================
// lyra_ring_nrf_pins.h  -  LYRA ring v1.5-nRF (nRF52840-QFAA) pin map
// =============================================================================
// Source of truth: ring/v15_nrf/kicad/gen_sch.py (NRF dict). Raw nRF GPIO numbers:
// P0.n = n, P1.n = 32 + n. With a board variant whose g_ADigitalPinMap is the
// identity (Arduino pin k -> GPIO k), these are also the Arduino pin numbers.
//
// Hardware notes for the variant / firmware:
//  - No 32.768 kHz crystal: use the internal LFRC (Adafruit/Seeed core: #define USE_LFRC
//    in variant.h; Bluefruit then calibrates it).
//  - DC/DC inductors ARE fitted (10 uH + 15 nH on DCC): REG1 DC/DC may be enabled
//    (NRF_POWER->DCDCEN = 1, or sd_power_dcdc_mode_set(NRF_POWER_DCDC_ENABLE)).
//  - VDD comes from the TPS7A20 3.3 V LDO (QFN48: VDD and VDDH are tied inside, normal
//    voltage mode). REG0 / UICR.REGOUT0 is not used.
//  - No USB on the QFN48 package: flash over SWD (pads TP_SWDIO / TP_SWDCLK / TP_3V3 /
//    TP_GND / TP_NRESET on the bottom, under the battery). See FLASHING.md.
//  - "Low frequency I/O only" pins (P0.02/03/28-31, P1.15, P0.09/10) carry only slow
//    signals here; I2C and the 20 kHz motor PWM are on standard-drive pins.
// =============================================================================
#pragma once

#define LYRA_NRF_GPIO(port, pin) ((port) * 32 + (pin))

#define LYRA_PIN_SCL        LYRA_NRF_GPIO(0, 4)    // P0.04  pin 4   I2C SCL (4.7k pull-up R9)
#define LYRA_PIN_SDA        LYRA_NRF_GPIO(0, 5)    // P0.05  pin 5   I2C SDA (4.7k pull-up R8)
#define LYRA_PIN_LED        LYRA_NRF_GPIO(0, 7)    // P0.07  pin 6   33R -> green LED, active HIGH
#define LYRA_PIN_MOTOR      LYRA_NRF_GPIO(1, 0)    // P1.00  pin 24  100R -> AO3400A gate (10k pull-down), 20 kHz PWM OK
#define LYRA_PIN_CHRG       LYRA_NRF_GPIO(0, 3)    // P0.03  pin 39  TP4054 ~CHRG, open drain, 10k pull-up R31: LOW = charging
#define LYRA_PIN_VBAT       LYRA_NRF_GPIO(0, 2)    // P0.02  pin 40  AIN0, VBAT / 2 (1M/1M + 100 nF)
#define LYRA_AIN_VBAT       0                      //                SAADC channel input AIN0
#define LYRA_PIN_TOUCH_L    LYRA_NRF_GPIO(0, 29)   // P0.29  pin 42  TTP223 OUT, active HIGH (wake: GPIO SENSE high)
#define LYRA_PIN_IMU_INT    LYRA_NRF_GPIO(0, 30)   // P0.30  pin 43  LSM6DSV INT1 (wake: GPIO SENSE high)
#define LYRA_PIN_NRESET     LYRA_NRF_GPIO(0, 18)   // P0.18  pin 16  pin reset (TP_NRESET); enable via UICR PSELRESET

#define LYRA_IMU_I2C_ADDR   0x6A                   // LSM6DSV, SA0 = GND
