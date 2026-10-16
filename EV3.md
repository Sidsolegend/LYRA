# LYRA → EV3 robotic arm

Drive a LEGO EV3 arm **live from LYRA wrist gestures** — and/or play standalone
preset/recorded routines on the arm. **Working end-to-end** as of 2026-06-27.

## Architecture (what actually works)

```
  wrist ESP32 ──USB serial──► Mac ──ssh──► Raspberry Pi ──USB──► EV3 brick
  lyra_ev3_bridge.ino   lyra_to_ev3.py    (192.168.86.34)      lyra_arm.py
```

**Why the Pi:** this Mac (macOS Darwin 25) can't network with the EV3 at all — no
USB-RNDIS driver, and Apple removed Bluetooth-PAN sharing. The **Raspberry Pi runs
Linux**, which talks to the EV3 over USB out of the box, so it's the hub. The wrist
stays on the Mac (powered + gestures over serial); the Mac relays commands to the
brick through the Pi.

| File | Runs on | Role |
|---|---|---|
| `firmware/lyra_ev3_bridge/lyra_ev3_bridge.ino` | ESP32 (wrist) | Same classifier as the daily build; emits gesture events over serial (+BLE). |
| `bridge/lyra_to_ev3.py` | Mac | Reads gestures (serial), maps to arm commands, pipes them Mac→Pi→EV3. Can `--record` a session. |
| `ev3/lyra_arm.py` | EV3 brick | Pybricks controller; runs a command loop (`BASE± LIFT± GRIP RAISE PARK …`). |
| `ev3/lyra_routines.py` | EV3 brick | Standalone routine player — presets + recorded sessions, button-driven, no computer needed. |
| `ev3/jog.py` `jog_base.py` `range_test.py` | EV3 brick | One-off tuning helpers. |

## Wiring (confirmed)

| Port | Part | Notes |
|---|---|---|
| **A** | base rotate | `+` = right (max 270°), `-` = left (max 360°). High-geared. |
| **B** | lift | `-` = **up**, sags to bottom (0) when released; `-180` top, `-160` travel-clearance. |
| **C** | gripper | firm grip (duty 75). |
| **S1** | touch sensor | **wired base HOME switch.** `home()` opt-in via `AUTO_HOME` (bounded two-way search). |
| **S3** | color sensor | wired & active; for the future auto-sort mode (unused so far). |

> **Homing:** the original `home()` drove the base the wrong way into its end-stop;
> it now does a bounded search both directions. Test it with the `HOME` command,
> flip `HOME_SPEED`'s sign if it searches the wrong way first, then set
> `AUTO_HOME = True` in `lyra_arm.py` for an absolute base zero on every launch
> (no more hand-centering).

Brick connects to the **Pi** by a **mini-USB → USB-A** cable: mini-USB into the brick's
small **"PC" port** (by the SD slot, *not* the rectangular host port), USB-A into the Pi.

## Gesture → arm mapping (edit `MAPPING` in `bridge/lyra_to_ev3.py`)

| Gesture | Arm |
|---|---|
| Double-flick | ARM / DISARM (nothing moves while disarmed) |
| Flick R / L | base right / left *(wait ~2s between flicks — see note)* |
| Twist CW / CCW | lift up / down |
| Pinch | gripper open ↔ close |

> **Flick timing gotcha:** the firmware can't tell a single flick from the first half
> of a double-flick until ~1.4s passes, so **space single flicks ~2s apart** or they
> pair into a double-flick (disarm). Twist & pinch fire instantly.

---

## RUN IT YOURSELF — live gesture control

One-time setup (SSH keys Mac→Pi and Pi→EV3, SD image, deployed code) is already done.
Each session, from the **Mac**:

**1. Power on** the EV3 (wait for the **green** light + menu) and the Pi. Plug the
**EV3 into the Pi** (mini-USB "PC" port → Pi USB-A).

**2. On the EV3 brick screen:** `Wireless and Networks → All Network Connections →
Wired → Connect`. Open that connection's details and **note its IP** (a `169.254.x.x`
link-local address — it can change between sessions).

**3. The Pi's USB link comes up automatically.** A NetworkManager profile
(`ev3-usb`) now owns `usb0` and gives it `169.254.1.1/16` the moment the brick
connects — no per-session command. Just verify the Pi can reach the brick
(use the IP from step 2):
```bash
ssh sidsolegend@192.168.86.34 'ping -c2 169.254.10.110'
```
Because the brick's IP changes each session, the Pi→EV3 SSH may fail with
**host key verification failed** — clear and re-accept it once:
```bash
ssh sidsolegend@192.168.86.34 'ssh-keygen -R <brick-ip>; ssh -o StrictHostKeyChecking=accept-new robot@<brick-ip> true'
```

> One-time setup that made the link persistent (already done): the Pi runs
> **NetworkManager**, which kept wiping any hand-added `ip addr` on `usb0` within a
> minute (ping worked, then died, `usb0` showed no IP). Fixed for good with:
> ```bash
> sudo nmcli connection add type ethernet ifname usb0 con-name ev3-usb \
>   ipv4.method manual ipv4.addresses 169.254.1.1/16 ipv6.method ignore \
>   connection.autoconnect yes
> ```

**4. Plug the wrist (ESP32) into the Mac.** If its screen/serial spews garbage on
boot, **press the EN button once** (the bridge opens the port without resetting it,
so EN sticks).

**5. (only if code changed) Redeploy** to the brick via the Pi:
```bash
cd ~/Desktop/LYRA
for f in lyra_arm.py lyra_routines.py; do
  scp ev3/$f sidsolegend@192.168.86.34:~/$f
  ssh sidsolegend@192.168.86.34 "scp ~/$f robot@169.254.172.176:~/$f"
done
```

**6. Run the bridge** (first time: `pip install -r bridge/requirements.txt`):
```bash
cd ~/Desktop/LYRA
python3 -u bridge/lyra_to_ev3.py --serial                       # LIVE control
# python3 -u bridge/lyra_to_ev3.py --serial --dry-run           # test gestures, no movement
# python3 -u bridge/lyra_to_ev3.py --serial --record myrun.lyra # live + capture a routine
```
If the brick's IP isn't `169.254.172.176`, add `--ev3-target robot@<that-ip>`.
The brick **beeps** and prints `READY` when connected.

**7. Drive it:** **double-flick to ARM**, then flick (base), twist (lift), pinch (grip).
**Ctrl-C** to stop — the arm **parks back to start** automatically.

---

## Standalone routines (no Mac, no wrist)

`ev3/lyra_routines.py` plays choreographed **presets** and **recorded gesture
sessions** straight on the brick — deploy once, unplug, run from the brick.

**Play:** run it on the brick (VS Code "Run", or `ssh …pi… "ssh …ev3… 'brickrun -r --
pybricks-micropython ~/lyra_routines.py'"`, or from the brick's File Browser). Use
**Up/Down** to pick a routine, **Center** to play; it parks at the end.

**Record your own** (the "gesture → preset" workflow):
1. `python3 -u bridge/lyra_to_ev3.py --serial --record mymove.lyra`
2. Gesture the sequence you want, then **Ctrl-C**.
3. Copy `mymove.lyra` to the brick next to `lyra_routines.py`:
   ```bash
   scp mymove.lyra sidsolegend@192.168.86.34:~/ && \
   ssh sidsolegend@192.168.86.34 "scp ~/mymove.lyra robot@169.254.172.176:~/"
   ```
4. It shows up in the menu prefixed `*`. (A `.lyra` file is just `COMMAND DELAY_MS` lines.)

Edit the `PRESETS` dict at the top of `lyra_routines.py` to hand-write routines.

---

## Tuning
- Motion/limits/steps → constants at the top of `ev3/lyra_arm.py` **and**
  `ev3/lyra_routines.py` (keep them in sync). Helpers: `jog.py`, `jog_base.py`,
  `range_test.py`.
- Gesture→command mapping → `MAPPING` in `bridge/lyra_to_ev3.py` (no reflashing).
- Gesture sensitivity → flash the calibration build + push a profile from the LYRA app
  (this firmware reads the same NVS).

## Troubleshooting
- **Brick boots and dies midway / cuts out mid-demo** → **weak batteries browning out
  under motor load.** The AA box has no charge port (only the rechargeable pack does),
  and used AA alkalines sag in voltage the instant motors pull current — they read
  "fine" at rest and still cut the brick off under load. Holding the lift raised is a
  *constant* load, so it dies partway through. Fix: **6 fresh AAs** (or charged NiMH).
- **Pi sees no LEGO USB / `usb0` doesn't exist** → brick is off, asleep, mid-boot, or
  the mini-USB worked loose from the **"PC" port**. Confirm the green menu, re-seat the
  cable. (Distinct from "usb0 exists but has no IP", which the NM rule now prevents.)
- **ESP32 boot loop / garbage on serial** → press **EN** once (the bridge already opens
  the port without holding the reset line; if you hand-roll a reader, set `dtr=rts=False`).
- **Wrist boots with `WHO_AM_I 0x0` / "sensor not responding"** (and a fallback gyro
  zero like `GX0=34 GY0=657 GZ0=152`) → the IMU didn't init; **press EN once**. A good
  boot prints `WHO_AM_I 0x70` and a real `# gyro zero:` line.
- **`Resource busy` / `could not open port …usbserial…`** → another program holds the
  serial port — usually the **Arduino IDE Serial Monitor**. Close it; the bridge relays
  the firmware's `[fw]` serial lines anyway.
- **`Host key verification failed`** (Pi→EV3) → the brick's IP changed; clear & re-accept
  the key (see step 3).
- **`ping <brick-ip>` fails from the Pi** → the brick fell back to a *different*
  `169.254.x.x` (re-read it in step 2). The Pi's `usb0` IP is persistent now (NM rule).
- **Watch the live feed yourself** → the bridge logs every event; `tail -f` its output
  to see `[fw] gesture:` detections, `ARMED`/`DISARMED`, and `-> EV3: <cmd>` lines.
- **Single flicks not firing / it keeps disarming** → space flicks ~2s apart.
- **Stopping the bridge** → use **Ctrl-C** so the arm parks back to start; a hard
  `kill` skips the park (the lift then sags).
- **Arm lurches into its base end-stop** → don't re-enable `home()` until a touch sensor
  is positioned as a real base limit.
- **`brickrun: not found`** → wrong SD image; needs the EV3 MicroPython (Pybricks) card.

See `app/NOTES.md` for the app↔firmware contract and the wider project context.

---

## Inverse kinematics / Cartesian control (new, NOT yet run on hardware)

`ev3/lyra_kin.py` adds a Cartesian layer to `lyra_arm.py`. Copy **both** files to the
brick (same folder). Without `lyra_kin.py` the arm behaves exactly as before.

The arm has two positioning joints (base yaw + lift pitch), so IK projects the target
onto the circle the tip can reach and reports the miss distance (`WARN unreachable by
N cm`). Moves are joint-synchronised with a min-jerk profile (no start/stop jolt), and
the planner auto-raises the lift before any base swing.

| Command | Does |
|---|---|
| `GOTO x y z` | tip to (x,y,z) cm, safe raise→swing→lower routing |
| `LINE x y z` | straight tool-space line (IK each 40 ms tick) |
| `JOG X+ X- Y+ Y- Z+ Z-` | nudge tip 2 cm along a world axis |
| `POS` | print tip position + joint angles |
| `WP SAVE n` / `WP GO n` / `SEQ a b c` | named waypoints and sequences |

Gesture jogging: `python3 -u bridge/lyra_to_ev3.py --serial --cartesian`
(flick = tip left/right, twist = tip up/down, pinch = grip).

Desktop math tests: `python3 ev3/test_kin.py`.

### Calibrating the kinematics
The numbers in `lyra_kin.py` are placeholders. Measure and set:
1. `SHOULDER_H`, `LINK_L` — shoulder axis height and axis→gripper-tip length (cm).
2. `BASE_DEG_PER_YAW` — rotate the base by hand-measured 90° with `BASE+` steps, divide
   motor degrees by 90. Check the sign: `+` motor = right, so yaw is `-motor/ratio`.
3. `LIFT_DEG_PER_PITCH` and `PITCH_AT_LIFT_ZERO` — pitch of the arm at the sagged bottom
   (0) and at `LIFT_TOP` (-180); ratio = 180 / pitch swing.
Then `POS` at a known pose should match a ruler. First hardware run: use `LINE` with
tiny moves (`JOG Z+`) and keep a hand near the power button.
