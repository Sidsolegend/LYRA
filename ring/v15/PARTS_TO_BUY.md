# v1.5 - parts to buy

Stock checked 2026-10-15 (JLCPCB/LCSC). Order the LCSC parts in the **same checkout as the JLCPCB board**,
so they ship together and you don't pay shipping twice.

## LCSC: the 4 parts you solder on the board's bottom, plus the motor
Buy extras: they're cents each, and a spare matters when one pings off the tweezers.

| Ref | Part | LCSC # | Package | Qty | ~Price each |
|---|---|---|---|---|---|
| U5 | TP4054 charger | C32574 | SOT-23-5 | 5 | $0.13 |
| D2 | B5819WS diode | C64886 | SOD-323 | 5 | $0.03 |
| C30 | 1 uF 0805 | C28323 | 0805 | 10 | $0.05 |
| C31 | 10 uF 0805 | C15850 | 0805 | 10 | $0.07 |
| motor | LCM04084521-B1 brick motor 4.5 x 4.5 x 11.6 mm | C2992359 | wired | 3 | $1.14 |

The motor has **only ~63 in stock**, so order it soon. Total for this section: about $5.

## AliExpress: ring
| # | Search for | Qty | ~Price | Check with |
|---|---|---|---|---|
| 1 | "301012 lipo 3.7V 30mAh" **with protection board, wire leads** | 3 | $4-8 | `print_A/t3_battery_dummy_301012`: must fit **10 x 12 x 3.0 mm including the protection board** |
| 2 | "2mm brass rod" (charge pins: 2 pieces of 4.3 mm per ring) | 1 | ~$2 | the ring's charge holes (2.1 mm) |
| 3 | thin silicone wire, 30 AWG (battery + motor to the pads) | 1 | ~$2 | |
| 4 | "3x1mm neodymium magnet" (same as v1) | 1 pack | ~$1 | face-plate hole under the +y gem; triggers the lantern's hall sensor |
| 5 | Kapton tape, thin | 1 | ~$2 | over the programming pads (under the battery) and on the motor's top |
| 6 | LSM6DSV16X breakout (Adafruit / SparkFun), optional | 1 | ~$13 | test the IMU firmware on the SuperMini before the board arrives |

Battery: buy one whose listing says **12 x 10 x 3 mm overall** (e.g. GLOBAL BATTERY Store, AliExpress item
1005011938531842) and ask the seller whether 12 mm includes the protection board. The pocket is 12.4 x 10.4 mm.

## AliExpress: lantern dock (only when you build the dock)
The same as v1 (see `../v1/PARTS_TO_BUY.md`): P100 pogo pins, a 3-pin magnetic pogo connector, A3144 hall
sensor, and a USB-C breakout. Dock files for this ring are in `../lantern/v15/`.

## Already on the JLCPCB board (no action)
ESP32-C3, LSM6DSV motion sensor (C41785564, 801 in stock), TPS7A2033 regulator (C2871641), TTP223 touch
chip, AO3400A motor FET (Q1), crystal, antenna, LED and all the small caps and resistors.

**Don't use a TP4056 charger module** to charge the 30 mAh cell: they charge at 1 A by default and will
destroy it. The board's own charger (TP4054, about 21 mA) does the charging.
