"""run a command with a memory cap (kills it above CAP MB): python capped.py CAP cmd..."""
import sys, subprocess, psutil, time
cap = float(sys.argv[1]); p = subprocess.Popen(sys.argv[2:]); pp = psutil.Process(p.pid); peak = 0
while p.poll() is None:
    try: m = sum(x.memory_info().rss for x in [pp] + pp.children(recursive=True)) / 2**20
    except psutil.Error: m = 0
    peak = max(peak, m)
    if m > cap: p.kill(); p.wait(); print('KILLED over %d MB' % cap); sys.exit(9)
    time.sleep(0.3)
print('exit %d, peak %d MB' % (p.returncode, peak))
