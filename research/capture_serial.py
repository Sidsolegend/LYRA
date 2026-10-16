#!/usr/bin/env python3
"""
capture_serial.py - record a LYRA collect-build session straight to CSV.

Reads the serial port that lyra_collect_serial.ino prints to, drops the "#"
status lines, keeps the 12-column data rows, and appends them to a file. What
lands on disk is exactly what the device emitted: no editing, no conversion,
nothing retyped.

Usage:
    python3 research/capture_serial.py                       # auto-detect port
    python3 research/capture_serial.py --port /dev/cu.usbmodem101
    python3 research/capture_serial.py --out research/session_2026_08_26.csv

Type the label/subject commands into the SAME serial monitor session you would
normally use, or pass them here with --send:
    @alice          set subject
    FLICK           label the next reps
    @zero           re-zero the gyro (hold still)

Ctrl-C to stop. Prints a per-label tally on exit.
"""

import argparse
import csv
import os
import sys
from collections import Counter

try:
    import serial                     # pyserial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial not installed.  pip3 install pyserial")

HEADER = ["subject", "label", "peakGyro", "ratio", "durationCount",
          "gySigned", "gzSigned", "peakAccel", "accelMean", "accelStd",
          "spikeCount", "classified"]


def autodetect():
    """Pick the most likely ESP32 port."""
    cands = [p.device for p in list_ports.comports()
             if any(k in p.device for k in ("usbmodem", "usbserial", "wchusbserial", "SLAB"))]
    if not cands:
        sys.exit("No ESP32-looking serial port found. Plug the board in, or pass --port.\n"
                 "Ports seen: " + (", ".join(p.device for p in list_ports.comports()) or "none"))
    return cands[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--out", default="research/serial_capture.csv")
    ap.add_argument("--send", default=None,
                    help="command to send once on connect, e.g. '@alice'")
    args = ap.parse_args()

    port = args.port or autodetect()
    fresh = not os.path.exists(args.out) or os.path.getsize(args.out) == 0

    print(f"# port   : {port}")
    print(f"# out    : {args.out} ({'new file' if fresh else 'appending'})")
    print("# Ctrl-C to stop.\n")

    tally = Counter()
    kept = 0

    with serial.Serial(port, args.baud, timeout=1) as ser, \
         open(args.out, "a", newline="") as fh:
        w = csv.writer(fh)
        if fresh:
            w.writerow(HEADER)

        if args.send:
            ser.write((args.send + "\n").encode())

        try:
            while True:
                raw = ser.readline().decode("utf-8", "replace").strip()
                if not raw:
                    continue
                if raw.startswith("#"):                 # device status line
                    print(raw)
                    continue
                if raw.startswith("subject,"):          # device's own header
                    continue

                parts = raw.split(",")
                if len(parts) != 12:                    # torn / partial line
                    print(f"!! skipped malformed line: {raw!r}")
                    continue

                w.writerow(parts)
                fh.flush()                              # survive an unplug
                kept += 1
                tally[parts[1]] += 1
                print(f"[{kept:4}] {parts[1]:8} -> {parts[11]:6}  "
                      f"peakGyro={parts[2]:>7}  ratio={parts[3]:>6}")
        except KeyboardInterrupt:
            pass

    print(f"\n# wrote {kept} rows to {args.out}")
    for lab, n in sorted(tally.items()):
        print(f"#   {lab:10} {n}")


if __name__ == "__main__":
    main()
