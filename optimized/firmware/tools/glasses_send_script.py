#!/usr/bin/env python3
"""Send a teleprompter script to the LYRA glasses, over USB or Bluetooth.

  pip install pyserial bleak
  python3 glasses_send_script.py /dev/cu.usbmodem1101 talk.txt     USB serial
  python3 glasses_send_script.py --ble talk.txt                    Bluetooth (glasses switched on, nearby)

Script format (lyra_glasses/lyra_cues.h): "## Title" starts a slide, a blank line ends a cue.
Each cue must fit the screen (4 lines of 12 characters on the 0.42" OLED); the glasses
print a warning for every cue they had to cut, and this tool shows those warnings.
Run glasses_preview.py first to see the cues without the glasses.
"""
import asyncio
import sys
import textwrap
import time

SVC = "6e400301-b5a3-f393-e0a9-e50e24dcca9e"
RX = "6e400302-b5a3-f393-e0a9-e50e24dcca9e"
TX = "6e400303-b5a3-f393-e0a9-e50e24dcca9e"
MAX_LINE = 200      # the glasses' Bluetooth line buffer is 255 bytes


def read_script(path):
    lines = []
    for l in open(path, encoding="utf-8").read().splitlines():
        l = l.rstrip()
        if l.strip() == "END":
            sys.exit('a line reading just "END" would end the upload early: reword it')
        # long lines are re-broken at spaces: consecutive lines belong to the same cue anyway
        lines += textwrap.wrap(l, MAX_LINE) if len(l.encode("utf-8")) > MAX_LINE else [l]
    return lines


def send_serial(port, lines):
    import serial
    with serial.Serial(port, 115200, timeout=0.2) as s:
        time.sleep(0.5)
        s.reset_input_buffer()
        s.write(b"SCRIPT\n")
        time.sleep(0.2)
        for l in lines:
            s.write((l + "\n").encode("utf-8"))
            time.sleep(0.005)                       # LittleFS writes slower than USB
        s.write(b"END\n")
        t0 = time.time()
        while time.time() - t0 < 3:                 # echo the loader's report
            out = s.readline().decode("utf-8", "replace").strip()
            if out:
                print(out)
                if out.startswith("# script:"):
                    return 0
    print("no report from the glasses: was the sketch built with USB CDC On Boot enabled?")
    return 1


async def send_ble(lines):
    from bleak import BleakClient, BleakScanner
    print("looking for LYRA-GLASSES ...")
    dev = await BleakScanner.find_device_by_filter(
        lambda d, ad: SVC in [u.lower() for u in ad.service_uuids], timeout=15)
    if not dev:
        print("glasses not found: switch them on and keep them close")
        return 1
    done = asyncio.Event()
    pending = bytearray()

    def on_tx(_, data):
        pending.extend(data)
        while b"\n" in pending:
            line, _, rest = bytes(pending).partition(b"\n")
            pending[:] = rest
            out = line.decode("utf-8", "replace").strip()
            if out:
                print(out)
            if out.startswith("# script:"):
                done.set()

    async with BleakClient(dev) as client:
        await client.start_notify(TX, on_tx)
        for l in ["SCRIPT"] + lines + ["END"]:
            # with response: each line is acknowledged, so the glasses set the pace
            await client.write_gatt_char(RX, (l + "\n").encode("utf-8"), response=True)
        try:
            await asyncio.wait_for(done.wait(), 5)
        except asyncio.TimeoutError:
            print("sent, but no report came back")
            return 1
    return 0


def main(argv):
    if len(argv) == 2 and argv[0] == "--ble":
        return asyncio.run(send_ble(read_script(argv[1])))
    if len(argv) == 2 and not argv[0].startswith("--"):
        return send_serial(argv[0], read_script(argv[1]))
    sys.exit("usage: glasses_send_script.py <serial port> <script.txt>\n"
             "       glasses_send_script.py --ble <script.txt>")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
