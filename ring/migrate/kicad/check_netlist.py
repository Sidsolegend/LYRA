# Verifies KiCad's own netlist export matches PARTS in gen_sch.py pin-for-pin.
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexp import parse, find, find1
import gen_sch
net = parse(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lyra_ring.net')).read())[0]
got = {}
for n in find(find1(net, 'nets'), 'net'):
    name = find1(n, 'name')[1].lstrip('/')
    for nd in find(n, 'node'): got[(find1(nd, 'ref')[1], find1(nd, 'pin')[1])] = name
bad = total = 0
for ref, lib, sym, val, fp, lcsc, nets, dnp in gen_sch.PARTS:
    for pin, want in nets.items():
        total += 1; g = got.get((ref, pin))
        if want is None:
            if g and not g.startswith('unconnected'): bad += 1; print('NC pin connected?', ref, pin, g)
        elif g != want: bad += 1; print('MISMATCH', ref, pin, 'want', want, 'got', g)
print('checked %d pin assignments, mismatches: %d' % (total, bad))
sys.exit(1 if bad else 0)
