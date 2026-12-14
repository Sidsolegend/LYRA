"""Route the open connections of nrf_stage1.kicad_pcb with finish3.py (A*), pass after pass, one process at a time
under a memory cap (8 GB Mac). Keeps a pass only if the DRC's unconnected count drops and copper errors don't rise.
   python3 nrf_route.py [passes]      -> nrf_routed.kicad_pcb"""
import subprocess, json, shutil, sys, time, os, psutil, collections
KPY = '/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3'
K = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
CAP = 2000
ENV = dict(os.environ, TW_POWER='0.2', TW_DEF='0.1', VIA_D='0.45', VIA_H='0.3', HOLE_CLR='0.25', GRID=os.environ.get('GRID', '0.05'),
           EDGE='0.26', CLR='0.104', VIA_PAD_OVERLAP='0.15')
def drc(pcb, out):
    shutil.copy('lyra_ring.kicad_pro', pcb[:-10] + '.kicad_pro'); shutil.copy('lyra_ring.kicad_sch', pcb[:-10] + '.kicad_sch')
    subprocess.run([K, 'pcb', 'drc', '--severity-all', '--schematic-parity', '--format', 'json', '-o', out, pcb], capture_output=True)
    d = json.load(open(out)); e = [v for v in d['violations'] if v['severity'] == 'error' and v['type'] not in ('starved_thermal',)]
    return len(e), len(d['unconnected_items']), collections.Counter(v['type'] for v in e)
def run(cmd):
    p = subprocess.Popen(cmd, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); pp = psutil.Process(p.pid); peak = 0
    while p.poll() is None:
        try: m = pp.memory_info().rss / 2**20
        except psutil.Error: m = 0
        peak = max(peak, m)
        if m > CAP: p.kill(); p.wait(); return 'KILLED %d MB' % m
        time.sleep(0.5)
    return 'ok peak %d MB' % peak
best = 'nrf_routed.kicad_pcb'
if not os.path.exists(best): shutil.copy('nrf_stage1.kicad_pcb', best)
e0, u0, _ = drc(best, 'r0.json'); print(f'start: {e0} errors, {u0} open', flush=True)
for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 8):
    shutil.copy(best, 'rcand.kicad_pcb')
    t = time.time()
    d0 = json.load(open('r0.json')); open_nets = sorted({u['items'][0]['description'].split('[')[1].split(']')[0] for u in d0['unconnected_items'] if '[' in u['items'][0]['description']})
    skip = set(filter(None, os.environ.get('SKIP', '').split(','))); only = [n for n in open_nets if n not in skip]
    if os.environ.get('ONLY'): only = [n for n in open_nets if n in os.environ['ONLY'].split(',')]
    if not only: print('nothing to route'); break
    r = run([KPY, 'finish3.py', 'rcand.kicad_pcb', 'r0.json', ENV['CLR'], ','.join(only)])
    e1, u1, ec = drc('rcand.kicad_pcb', 'r1.json')
    keep = u1 < u0 and e1 <= e0
    print(f'pass {i+1}: {r}, {time.time()-t:.0f}s -> {e1} errors {dict(ec)}, {u1} open  {"KEPT" if keep else "rejected"}', flush=True)
    if keep: shutil.copy('rcand.kicad_pcb', best); shutil.copy('r1.json', 'r0.json'); e0, u0 = e1, u1
    else: break
print('DONE', e0, 'errors', u0, 'open', flush=True)
