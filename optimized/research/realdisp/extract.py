#!/usr/bin/env python3
"""
extract.py - pull the two lower-arm sensors (RLA, LLA) and the activity label
out of the REALDISP zip without unzipping it (7 GB uncompressed), and cache
them as small .npz files.

REALDISP log layout (dataset manual, Tables 3-5): tab-separated, 120 columns.
col 0-1 timestamp, then 9 sensors x 13 values in the order
RLA, RUA, BACK, LUA, LLA, RC, RT, LT, LC; per sensor
ACC x,y,z (m/s^2), GYR x,y,z (rad/s), MAG x,y,z, QUAT 1-4; col 119 = label.

Usage: python3 -I extract.py <realdisp.zip> <cache_dir>
       (set REALDISP_ALL_SENSORS=1 to keep all nine sensors)
"""
import os, sys, zipfile
import numpy as np
import pandas as pd

ALL = ("RLA", "RUA", "BACK", "LUA", "LLA", "RC", "RT", "LT", "LC")
SENSORS = {"RLA": 0, "LLA": 4}
if os.environ.get("REALDISP_ALL_SENSORS") == "1":
    SENSORS = {n: i for i, n in enumerate(ALL)}
COLS = {}
for name, i in SENSORS.items():
    base = 2 + 13 * i
    COLS[name] = list(range(base, base + 6))          # acc xyz, gyr xyz
USE = sorted(c for v in COLS.values() for c in v) + [119]

def main(zpath, out):
    os.makedirs(out, exist_ok=True)
    z = zipfile.ZipFile(zpath)
    logs = sorted(n for n in z.namelist() if n.endswith(".log"))
    for k, name in enumerate(logs, 1):
        dst = os.path.join(out, name.replace(".log", ".npz"))
        if not os.path.exists(dst):
            with z.open(name) as f:
                df = pd.read_csv(f, sep="\t", header=None, usecols=USE, dtype=np.float32, engine="c")
            arrs = {s: df[c].to_numpy() for s, c in COLS.items()}
            np.savez_compressed(dst, label=df[119].to_numpy().astype(np.int16), **arrs)
        print(f"{k}/{len(logs)} {name}", flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
