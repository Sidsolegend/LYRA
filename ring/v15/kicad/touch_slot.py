# Open a narrow B.Cu-only slot through the touch-pad keep-out, so CHRG_N (a DC status line) can run under the pad on
# the bottom layer, 1 mm below it. In1 / In2 stay fully protected. Edits the .kicad_pcb text directly (KiCad's Python
# API segfaults on SaveBoard after this zone edit). Plain Python:
#   python3 touch_slot.py board.kicad_pcb slot_pieces.json
# slot_pieces.json = the pad keep-out polygon minus the slot (board mm, y up), one point list per piece (shapely).
import sys, json, uuid
PCB, PIECES = sys.argv[1], json.load(open(sys.argv[2]))
s = open(PCB).read()

def span(text, start):                       # (start, end) of the s-expression that opens at text[start]
    d = 0
    for j in range(start, len(text)):
        d += {'(': 1, ')': -1}.get(text[j], 0)
        if d == 0: return start, j + 1

i = s.find('"TOUCH_NO_TRACK_INNER_0"'); st, en = span(s, s.rfind('(zone', 0, i))
inner = s[st:en]
LAYERS3 = '(layers "B.Cu" "In1.Cu" "In2.Cu")'
assert LAYERS3 in inner, 'unexpected layer list'
pieces = []
for k, pts in enumerate(PIECES):
    z = inner.replace(LAYERS3, '(layers "B.Cu")').replace('"TOUCH_NO_TRACK_INNER_0"', '"TOUCH_NO_TRACK_B_%d"' % k)
    u0 = z.find('(uuid "') + 7; z = z[:u0] + str(uuid.uuid4()) + z[z.find('"', u0):]
    p0, p1 = span(z, z.find('(polygon'))
    z = z[:p0] + '(polygon (pts ' + ' '.join('(xy %.6f %.6f)' % (100 + x, 100 - y) for x, y in pts) + '))' + z[p1:]
    pieces.append(z)
s = s[:st] + inner.replace(LAYERS3, '(layers "In1.Cu" "In2.Cu")') + '\n\t' + '\n\t'.join(pieces) + s[en:]
open(PCB, 'w').write(s)
print('In1/In2 keep-out unchanged; B.Cu keep-out in %d pieces around the slot' % len(PIECES))
