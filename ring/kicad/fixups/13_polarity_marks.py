# Polarity marks on the bottom silkscreen (where the battery, charge pins and motor go in by hand).
# Reversing the cell would destroy the charger/regulator, so every hand-assembled pad pair gets +/-.
import pcbnew, sys
MM, TO = pcbnew.FromMM, pcbnew.ToMM
pcb = sys.argv[1] if len(sys.argv) > 1 else 'lyra_ring.kicad_pcb'
b = pcbnew.LoadBoard(pcb)
def pad(ref, n='1'):
    p = [x for x in b.FindFootprintByReference(ref).Pads() if x.GetNumber() == n][0]
    bb = p.GetBoundingBox(); return TO(p.GetX()), TO(p.GetY()), TO(bb.GetWidth()) / 2, TO(bb.GetHeight()) / 2
def text(s, x, y, size=0.9):
    t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(pcbnew.B_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    t.SetTextThickness(MM(0.15)); t.SetMirrored(True); b.Add(t)
# battery tabs J1: pad 1 VBAT (+), pad 2 GND (-): marks just inside the gap between the pads
x1, y1, w1, h1 = pad('J1', '1'); x2, y2, w2, h2 = pad('J1', '2')
text('+', x1 + w1 + 0.7, y1); text('-', x2 - w2 - 0.7, y2)
text('BAT', (x1 + x2) / 2, y1 + h1 + 0.3, 0.8)
# charge pins: TP_CHGP (+5V in) / TP_CHGN (GND), marks below the pads
for ref, s in (('TP_CHGP', '+'), ('TP_CHGN', '-')):
    x, y, w, h = pad(ref); text(s, x, y + h + 0.7)
# motor: TP_MP (VBAT, +) / TP_MN (switched -)
for ref, s in (('TP_MP', 'M+'), ('TP_MN', 'M-')):
    x, y, w, h = pad(ref); text(s, x, y + h + 0.6, 0.8)
pcbnew.SaveBoard(pcb, b)
print('added polarity marks')
