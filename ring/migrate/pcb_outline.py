# PCB outline for KiCad (Edge.Cuts), as seen from the COMPONENT side (= looking at the logo).
# Band coords -> KiCad view: X_k = -x, Y_k = y. +Y = magnet/charge end, -Y = antenna end.
from shapely.geometry import box, Point
W,H=20.0,27.0; NOTCH_R=2.8
notches=[(9.0,4.5),(-9.0,-4.5)]           # posts around the frame pegs (mirrored from band coords)
WIRE_SLOT=(-6.5,-3.5,6.2,7.2)             # x0,x1,y0,y1: battery wires come up from the pocket to the top socket
poly=box(-W/2,-H/2,W/2,H/2)
for x,y in notches: poly=poly.difference(Point(x,y).buffer(NOTCH_R,64))
poly=poly.buffer(-0.5,32).buffer(0.5,32)  # 0.5 mm corner rounding
slot=box(*[WIRE_SLOT[i] for i in (0,2,1,3)]).buffer(0.0)
out=['0','SECTION','2','ENTITIES']
segs=[]
for ring in (list(poly.exterior.coords), list(slot.exterior.coords)):
    segs+=list(zip(ring,ring[1:]))
for (x1,y1),(x2,y2) in segs:
    out+=['0','LINE','8','Edge.Cuts','10',f'{x1:.4f}','20',f'{y1:.4f}','11',f'{x2:.4f}','21',f'{y2:.4f}']
out+=['0','ENDSEC','0','EOF']
open('lyra_pcb_outline.dxf','w').write('\n'.join(out)+'\n')
print('area %.1f mm2, bounds'%poly.area, [round(b,2) for b in poly.bounds])
print('KiCad coords (mm, Y up, viewed from component side):')
print('  charge pads, BOTTOM side, >= 2.5 mm dia: (-5.0, 9.0) and (-8.2, 9.0)  [1.5 mm holes in the band below them]')
print('  battery under the board (bottom side, no parts): x -5..5, y -6..6')
print('  DIFFUSER KEEP-OUT, TOP side: circle r 6.7 at (0,0) - only the LED (0805 KT-0805G, at 0,0) inside it.')
print('    TOUCH = TWO half-ring pads on TOP layer, r 2.0..4.2, split by a 1.0 mm gap along the Y axis')
print('    (pad L: x < -0.5, pad R: x > 0.5) -> swipe runs ACROSS the finger. One TTP223 per pad.')
print('    Both TTP223 outputs -> GPIO 0..5 (deep-sleep wake pins). Ground guard ring around the pads.')
print('  battery socket, TOP side, <= 2.0 mm tall: zone x 0..6, y 7.3..10.8 (+Y strip)')
print('  wire slot (internal cutout, in the DXF): x -6.5..-3.5, y 6.2..7.2 - battery wire end faces +Y')
print('  coin motor (spring-contact type, in band pocket) centre (8.5, 10.6) r 3: 2 bare pads on BOTTOM side')
print('    under its contacts (place per the motor datasheet, inside y < 10.5); no other bottom parts')
print('  +Y end = magnet + charge pads.')
print('  -Y end = PRINTED ANTENNA (TI SWRA117D, 15.5 x 7.6 mm): y -13.5..-5.9 along the -Y edge.')
print('    NO copper on either layer in its clearance area, NO parts, battery metal kept at y > -6.')
print('  top side elsewhere: max part height 1.0 mm')
print('  PROGRAMMING PADS (TOP or BOTTOM, 1.0 mm): 3V3, GND, USB D+, USB D-, EN, GPIO9(BOOT) - flash before closing')
