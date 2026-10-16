#!/usr/bin/env python3
"""
LYRA wrist  ->  EV3 arm bridge  (runs on your Mac/PC).

Reads gesture events from the LYRA wristband and forwards arm commands to the
EV3 brick. Two input modes:

  --serial [PORT]   read events over USB serial   (default, most reliable)
  --ble             read events over BLE (Nordic-UART, name LYRA-ARM)

Both feed the same mapping and the same EV3 link:

    wrist (ESP32) --serial or BLE--> THIS SCRIPT --stdin over SSH--> EV3 lyra_arm.py

Setup:
    pip install -r requirements.txt          # pyserial (+ bleak for --ble)

Run (serial, auto-detect the port):
    python3 lyra_to_ev3.py --serial --dry-run     # confirm gestures arrive
    python3 lyra_to_ev3.py --serial               # full pipeline to the EV3
    python3 lyra_to_ev3.py --serial /dev/cu.usbserial-0001   # explicit port
"""
import argparse
import glob
import subprocess
import time

# Gesture event (from the wrist firmware)  ->  EV3 command (to lyra_arm.py).
# Tweak this freely -- it's all on the Mac side, no reflashing.
MAPPING = {
    "FLICK,R":   "BASE+",   # flick right  -> base rotates right
    "FLICK,L":   "BASE-",   # flick left   -> base rotates left
    "TWIST,CW":  "LIFT+",   # twist CW     -> lift up
    "TWIST,CCW": "LIFT-",   # twist CCW    -> lift down
    "PINCH":     "GRIP",    # pinch        -> open/close gripper
}

# --cartesian: the same gestures nudge the gripper TIP through space (inverse
# kinematics on the brick) instead of rotating individual joints.
MAPPING_CARTESIAN = {
    "FLICK,R":   "JOG Y-",  # flick right  -> tip moves right
    "FLICK,L":   "JOG Y+",  # flick left   -> tip moves left
    "TWIST,CW":  "JOG Z+",  # twist CW     -> tip up
    "TWIST,CCW": "JOG Z-",  # twist CCW    -> tip down
    "PINCH":     "GRIP",
}

CARTESIAN = False        # set by --cartesian

SERIAL_BAUD = 115200
TX_UUID = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"  # BLE Nordic-UART TX (notify)


class Ev3Link:
    """Pipes command lines into lyra_arm.py on the brick.

    The Mac can't reach the EV3 directly, so commands are routed THROUGH the Pi:
        Mac -> ssh pi_host -> ssh ev3_target -> brickrun ... lyra_arm.py (stdin)
    Set pi_host="" to talk to the brick directly (if ever reachable)."""

    def __init__(self, pi_host, ev3_target, remote_script, dry_run):
        self.dry_run = dry_run
        self.proc = None
        if dry_run:
            return
        run = "brickrun -r -- pybricks-micropython " + remote_script
        if pi_host:
            inner = 'ssh %s "%s"' % (ev3_target, run)
            cmd = ["ssh", pi_host, inner]
            print("EV3: launching lyra_arm.py on", ev3_target, "via", pi_host)
        else:
            cmd = ["ssh", ev3_target, run]
            print("EV3: launching lyra_arm.py on", ev3_target)
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            bufsize=1, text=True)

    def send(self, command):
        print("   -> EV3:", command)
        if self.dry_run or not self.proc:
            return
        try:
            self.proc.stdin.write(command + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as e:
            print("   EV3 link error:", e)

    def close(self):
        if self.proc:
            try:
                self.proc.stdin.close()
            except Exception:
                pass
            self.proc.terminate()


class Recorder:
    """Logs each command sent to the arm, with the gap (ms) since the previous
    one, as 'CMD DELAY_MS' lines -- a .lyra routine that ev3/lyra_routines.py can
    replay standalone. So a live gesture run becomes a reusable preset."""

    def __init__(self, path):
        self.fh = open(path, "w") if path else None
        self.last = None
        if self.fh:
            print("Recording routine ->", path)

    def log(self, cmd):
        if not self.fh:
            return
        now = time.monotonic()
        gap = 0 if self.last is None else int((now - self.last) * 1000)
        self.last = now
        self.fh.write("%s %d\n" % (cmd, gap))
        self.fh.flush()

    def close(self):
        if self.fh:
            self.fh.close()


def on_event(ev, link, recorder=None):
    """Shared handler: one gesture event string -> maybe an EV3 command."""
    if not ev:
        return
    print("gesture:", ev)
    if ev in ("ARMED", "DISARMED"):
        return                      # status only; movement is gated on-device
    cmd = (MAPPING_CARTESIAN if CARTESIAN else MAPPING).get(ev)
    if cmd:
        link.send(cmd)
        if recorder:
            recorder.log(cmd)
    elif ev.startswith("CUSTOM,"):
        print("   (custom gesture, no mapping yet:", ev, ")")


# ---------------------------------------------------------------------------
# Serial mode (default)
# ---------------------------------------------------------------------------
def autodetect_port():
    cands = glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.SLAB_USBtoUART*") \
        + glob.glob("/dev/cu.wchusbserial*") + glob.glob("/dev/ttyUSB*") \
        + glob.glob("/dev/ttyACM*")
    return cands[0] if cands else None


def run_serial(args):
    import serial  # pyserial

    port = args.serial if isinstance(args.serial, str) else autodetect_port()
    if not port:
        print("No serial port found. Plug in the ESP32, or pass it explicitly:")
        print("   python3 lyra_to_ev3.py --serial /dev/cu.usbserial-XXXX")
        return
    print("Opening serial", port, "@", SERIAL_BAUD)
    # The firmware emits each gesture to Serial as a line like "  -> FLICK,R".
    # Open WITHOUT asserting DTR/RTS: on an ESP32 those drive the EN/boot lines,
    # and pyserial's default (both asserted) holds the board in a reset loop.
    # Leaving them low lets the board run normally (press EN once if it boots
    # into garbage).
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = SERIAL_BAUD
    ser.timeout = 1
    ser.dtr = False
    ser.rts = False
    ser.open()
    link = Ev3Link(args.pi_host, args.ev3_target, args.remote_script, args.dry_run)
    recorder = Recorder(args.record)
    print("Listening. Double-flick to ARM the wrist, then gesture. Ctrl-C to quit.")
    try:
        while True:
            raw = ser.readline()
            if not raw:
                continue
            line = raw.decode("utf-8", "ignore").strip()
            if line.startswith("->"):           # a gesture event from notifyLine()
                on_event(line[2:].strip(), link, recorder)
            elif line:                            # firmware debug / boot messages
                print("  [fw]", line)
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        recorder.close()
        link.close()
        ser.close()


# ---------------------------------------------------------------------------
# BLE mode (--ble)
# ---------------------------------------------------------------------------
def run_ble(args):
    import asyncio
    from bleak import BleakScanner, BleakClient

    async def go():
        link = Ev3Link(args.pi_host, args.ev3_target, args.remote_script, args.dry_run)
        recorder = Recorder(args.record)
        print("Scanning for '%s' ..." % args.name)
        device = await BleakScanner.find_device_by_filter(
            lambda d, ad: (d.name or "") == args.name, timeout=15.0)
        if device is None:
            print("Could not find '%s'. Is the wristband advertising?" % args.name)
            link.close()
            return
        print("Found", device.address, "- connecting...")
        buf = {"s": ""}

        def handle(_, data):
            buf["s"] += data.decode("utf-8", "ignore")
            while "\n" in buf["s"]:
                ln, buf["s"] = buf["s"].split("\n", 1)
                on_event(ln.strip(), link, recorder)

        async with BleakClient(device) as client:
            await client.start_notify(TX_UUID, handle)
            print("Connected. Double-flick to ARM, then gesture. Ctrl-C to quit.")
            try:
                while client.is_connected:
                    await asyncio.sleep(1.0)
            finally:
                recorder.close()
                link.close()

    try:
        asyncio.run(go())
    except KeyboardInterrupt:
        print("\nbye")


def main():
    p = argparse.ArgumentParser(description="Bridge LYRA wrist gestures to an EV3 arm.")
    p.add_argument("--serial", nargs="?", const=True, default=None,
                   metavar="PORT",
                   help="read over USB serial (optionally give the port; "
                        "auto-detects if omitted)")
    p.add_argument("--ble", action="store_true", help="read over BLE instead of serial")
    p.add_argument("--name", default="LYRA-ARM", help="BLE name (--ble mode)")
    p.add_argument("--pi-host", default="sidsolegend@192.168.86.34", help="SSH target for the Pi hub ("" = talk to brick directly)")
    p.add_argument("--ev3-target", default="robot@169.254.172.176", help="SSH target for the EV3 brick (reachable from the Pi)")
    p.add_argument("--remote-script", default="lyra_arm.py", help="lyra_arm.py path on the brick")
    p.add_argument("--record", default=None, metavar="FILE.lyra",
                   help="also save the session as a replayable routine (for lyra_routines.py)")
    p.add_argument("--cartesian", action="store_true",
                   help="gestures jog the gripper tip in x/y/z (IK) instead of single joints")
    p.add_argument("--dry-run", action="store_true",
                   help="print commands instead of sending them to the EV3")
    args = p.parse_args()
    global CARTESIAN
    CARTESIAN = args.cartesian

    if args.ble:
        run_ble(args)
    else:
        if args.serial is None:       # default to serial auto-detect
            args.serial = True
        run_serial(args)


if __name__ == "__main__":
    main()
