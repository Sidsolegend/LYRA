# Flashing the v1.5-nRF ring (SWD)

The nRF52840 QFN48 package has no USB, so the first flash (and any recovery) goes over SWD.
Do it **before the battery goes on** (the pads are under it).

## Pads (bottom side, one row, where v1.5 had its USB / EN / BOOT pads)

| Pad | Signal | Programmer |
|---|---|---|
| TP_3V3 | 3.3 V | 3.3 V supply (powers the ring while flashing; no battery) |
| TP_GND | GND | GND |
| TP_SWDIO | SWDIO | SWDIO |
| TP_SWDCLK | SWDCLK | SWCLK |
| TP_NRESET | P0.18 / reset | optional (SRST) |

## Option A: Raspberry Pi as the programmer (free)

Wiring (BCM numbering): GPIO24 -> SWDIO, GPIO25 -> SWDCLK, GND -> GND, Pi 3.3 V -> TP_3V3.

```bash
sudo apt install openocd
openocd -f interface/raspberrypi-native.cfg -c "transport select swd" \
        -c "adapter gpio swclk 25" -c "adapter gpio swdio 24" \
        -f target/nrf52.cfg -c "init; nrf5 mass_erase; program firmware.hex verify reset exit"
```

(Older OpenOCD versions use `bcm2835gpio swd_nums 25 24` instead of the `adapter gpio` lines.)

## Option B: a Pi Pico running Raspberry Pi's debugprobe firmware (~$4)

```bash
openocd -f interface/cmsis-dap.cfg -f target/nrf52.cfg \
        -c "init; nrf5 mass_erase; program firmware.hex verify reset exit"
```

## Firmware

- Arduino: Seeed/Adafruit nRF52 core (the one `lyra_daily_hid_nrf52` already uses) with a small
  custom variant for this board: identity pin map, `USE_LFRC` (no 32 kHz crystal). Pin numbers are
  in `lyra_ring_nrf_pins.h`.
- Flash the SoftDevice + bootloader once over SWD; after that, updates can go over BLE (OTA DFU).
