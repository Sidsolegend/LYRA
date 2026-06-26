# LYRA → EV3 robotic arm

Drive a LEGO EV3 arm live from LYRA wrist gestures.

```
  wrist ESP32 ──gesture events──► your Mac ──commands over SSH──► EV3 brick
  lyra_ev3_bridge.ino    │        lyra_to_ev3.py                  lyra_arm.py
                         └─ USB serial (default) or BLE
```

The wrist only *reports* gestures (`FLICK,R`). The **mapping** lives in a Python
script on the Mac, so you tune it without reflashing. The **EV3** just executes
motor commands.

> **Input mode.** The firmware emits each gesture both over BLE *and* to USB
> serial. The bridge defaults to **serial** (`--serial`) — it's the most reliable
> and was what we brought up on. BLE (`--ble`) is supported but the ESP32's
> advertised name can be flaky/cached; use serial unless you specifically want
> the wrist untethered from the Mac.

## Pieces (all in this repo)

| File | Runs on | Role |
|---|---|---|
| `firmware/lyra_ev3_bridge/lyra_ev3_bridge.ino` | ESP32 (wrist) | Same hybrid classifier as the daily build; emits gesture events over BLE-UART instead of HID keys. |
| `bridge/lyra_to_ev3.py` | Mac/PC | Reads gestures over USB serial (default) or BLE, maps them to arm commands, pipes them to the brick over SSH. |
| `ev3/lyra_arm.py` | EV3 brick | Pybricks MicroPython. Homes, self-tests, then runs one command per stdin line. |

## Wiring (must match `lyra_arm.py`)

| Port | Part | Role |
|---|---|---|
| **A** | Large motor | Base rotate |
| **B** | Large motor | Shoulder / lift |
| **C** | Medium motor | Gripper |
| **S1** | Touch sensor | Base home switch *(optional)* |
| **S3** | Color sensor | Unused in v1 *(optional)* |

## Gesture → arm mapping (v1)

| Gesture | Arm action |
|---|---|
| **Double-flick** | ARM / DISARM (safety toggle — nothing moves while disarmed) |
| **Flick right / left** | Base rotate right / left (one step) |
| **Twist CW / CCW** | Lift up / down (one step) |
| **Pinch** | Gripper open ↔ close (toggle) |

Edit `MAPPING` at the top of `bridge/lyra_to_ev3.py` to change any of this.

---

## Bring-up order (do these in sequence)

### ① Verify the brick (do this the moment it's powered + wired)

Boot the EV3. **First, confirm what's on the SD card** — this whole guide assumes
the **LEGO EV3 MicroPython (Pybricks)** image:

- A Pybricks/ev3dev SD shows a **text-based menu** ("File Browser", "Device
  Browser", "Wireless and Networks"…) on a black screen.
- The **stock LEGO firmware** shows the red/grey LEGO icon menus. ← if you see
  this, we need to flash an EV3 MicroPython SD card first; tell me and I'll walk
  you through it.

### ② Prove the wiring (no wrist, no Mac yet)

Copy `ev3/lyra_arm.py` onto the brick and run it standalone. Easiest path is the
**VS Code "LEGO MINDSTORMS EV3 MicroPython" extension** (connect over USB,
Download + Run). Or over SSH (ev3dev creds are user `robot`, password `maker`):

```bash
scp ev3/lyra_arm.py robot@ev3dev.local:~/
ssh robot@ev3dev.local "brickrun -r -- pybricks-micropython ~/lyra_arm.py"
```

On launch it **homes the base** (if the touch sensor is wired) and **jogs each
motor** A→B→C a little. Watch:
- Each motor moves → port is right.
- Wrong motor moves for "base/lift/grip" → swap the cables (or swap `Port.A/B/C`).
- Base homes the wrong way → flip the sign of `HOME_SPEED`.

It then prints `READY` and waits. You can type commands straight in (the SSH
session's stdin), e.g. `BASE+`, `LIFT-`, `GRIP`, then Enter.

### ③ Flash the wrist

In Arduino IDE, open `firmware/lyra_ev3_bridge/lyra_ev3_bridge.ino`, select your
ESP32 board, **Upload**. (Same NimBLE-Arduino 2.x library as the calibration
build. **Do not** "Erase All Flash Contents" — it keeps your calibrated NVS
profile.) It advertises as **`LYRA-ARM`**.

### ④ Run the bridge on the Mac

```bash
pip install -r bridge/requirements.txt          # pyserial (+ bleak for --ble)
python3 bridge/lyra_to_ev3.py --serial --dry-run   # first: confirm gestures arrive
python3 bridge/lyra_to_ev3.py --serial             # then: full pipeline to the EV3
```

`--dry-run` reads the wrist and prints each gesture + the command it *would*
send, without touching the EV3 — the safest way to confirm the wrist half works.
Drop the flag for the real thing.

The port auto-detects (`/dev/cu.usbserial-*`); pass it explicitly if needed:
`--serial /dev/cu.usbserial-0001`. For the BLE path instead, use `--ble`.

> Two serial gotchas: **close the Arduino Serial Monitor first** (only one
> program can hold the port), and the **ESP32 resets when the port opens** — hold
> the wrist still for ~1 s so its boot gyro-calibration is clean.

**To operate:** double-flick to **ARM**, then flick/twist/pinch. Double-flick
again to disarm.

---

## Tuning

- **Motion size / speed / limits** → constants at the top of `ev3/lyra_arm.py`
  (`BASE_STEP`, `LIFT_STEP`, `*_SPEED`, `BASE_MIN/MAX`, `LIFT_MIN/MAX`, `GRIP_DUTY`).
- **Which gesture does what** → `MAPPING` in `bridge/lyra_to_ev3.py`.
- **Gesture sensitivity** → flash the calibration build + push a profile from the
  LYRA app; this firmware reads the same NVS (`gyroFloor`, `ratioCut`, customs).

## Troubleshooting

- **Serial port won't open / "resource busy"** → close the Arduino Serial Monitor
  (or any other app holding the port).
- **`Could not find 'LYRA-ARM'` (--ble)** → ESP32 name caching is flaky; just use
  `--serial`. Otherwise: wrist not powered/flashed, or macOS Bluetooth permission
  not granted to your terminal.
- **Gestures print but the arm doesn't move** → run the EV3 step alone (②); check
  SSH reachability (`ssh robot@ev3dev.local`) and the `--ev3-host` value.
- **`brickrun: not found`** → the SD isn't the Pybricks image (see ①).
- **Arm moves the wrong axis** → swap cables or remap `Port.A/B/C` in `lyra_arm.py`.

## Open decisions / not done yet

- **Wrist → Mac is USB serial** for now (brought up + confirmed working). BLE is
  in the firmware too but the advertised name is flaky; revisit if we want the
  wrist untethered.
- **Mac → EV3 transport is SSH-stdin** (robust, needs no extra brick libraries).
  Confirmed once the brick is reachable at `ev3dev.local`. If you'd rather go
  wireless brick-side, we can switch to Wi-Fi (same SSH) or Bluetooth.
- **Auto color-sort mode** (drop object → color sensor sorts it) is a planned
  second mode, switched in via a future gesture. Not built yet.
- `sys.stdin.readline()` on the LEGO MicroPython image is assumed available
  (it's the standard unix-port stream) — verified in step ②.
```
