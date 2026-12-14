# Route lyra_ring.kicad_pcb with Freerouting, then pour GND on both layers.
# Run with KiCad's Python:  .../Python.framework/Versions/3.9/bin/python3 route.py <freerouting-2.5.0.jar> [passes]
# Needs Java 21+ (brew openjdk at /opt/homebrew/opt/openjdk/bin/java). The native freerouting-cli 2.5.0
# crashes (GraalVM serialization bug) - use the jar.
# Steps: export Specctra DSN -> freerouting-cli -> import SES -> GND zones -> fill -> save.
import sys, os, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
import pcbnew
FR = sys.argv[1]
PASSES = sys.argv[2] if len(sys.argv) > 2 else '40'
KEEP = '--keep' in sys.argv          # incremental: keep existing tracks, route only what's left
PCB = os.path.join(HERE, 'lyra_ring.kicad_pcb')
DSN, SES = os.path.join(HERE, 'lyra_ring.dsn'), os.path.join(HERE, 'lyra_ring.ses')
MM = pcbnew.FromMM

board = pcbnew.LoadBoard(PCB)
tracks = list(board.GetTracks())               # (list tracks BEFORE removing zones: KiCad's swig
zones = list(board.Zones())                    #  iterator breaks after a zone is removed)
for t in tracks:
    if not t.IsLocked() and not KEEP: board.Remove(t)
for z in zones:                                # re-runs start from an unpoured board (inner planes stay)
    if not z.GetIsRuleArea() and not z.GetZoneName().startswith('PLANE_'): board.Remove(z)
if not pcbnew.ExportSpecctraDSN(board, DSN): raise SystemExit('DSN export failed')
# KiCad exports every layer as (type signal); make In1 power-only so Freerouting never routes
# signals across the GND plane (that fragments it) and connects GND pins with vias instead
d = open(DSN).read()
import re
d = re.sub(r'(\(layer In1\.Cu\s*\(type )signal\)', r'\1power)', d)
if os.environ.get('PLANE_3V3', '0') == '1':                       # v2: In2 is the 3V3 plane
    d = re.sub(r'(\(layer In2\.Cu\s*\(type )signal\)', r'\1power)', d)
open(DSN, 'w').write(d)
JAVA = '/opt/homebrew/opt/openjdk/bin/java'
r = subprocess.run([JAVA, '-Djava.awt.headless=true', '-XX:ActiveProcessorCount=2', '-jar', FR, '--gui.enabled=false', '-de', DSN, '-do', SES,
                    '--router.autorouter.max_passes=' + PASSES, '--router.hole_clearance_um=250',
                    '--router.copper_to_edge_clearance_um=330', '--router.automatic_neckdown=false',
                    '-mt', '2', '-Xmx2g'][:-1], capture_output=True, text=True)
tail = (r.stdout + r.stderr).strip().splitlines()[-8:]
print('\n'.join(tail))
if not os.path.exists(SES): raise SystemExit('no session file from freerouting')
if not pcbnew.ImportSpecctraSES(board, SES): raise SystemExit('SES import failed')

# Leftover copper: GND fill on F/B and a 3V3 fill on In2 (signal layer) catch fragments the router
# left; In1 stays the solid GND plane. Islands with nothing on them are removed.
gnd, v33 = board.FindNet('GND'), board.FindNet('3V3')
bb = board.GetBoardEdgesBoundingBox()
for layer, n, name in ((pcbnew.F_Cu, gnd, 'FILL_GND_F'), (pcbnew.B_Cu, gnd, 'FILL_GND_B')) + (() if os.environ.get('PLANE_3V3', '0') == '1' else ((pcbnew.In2_Cu, v33, 'FILL_3V3_In2'),)):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(n); z.SetZoneName(name); z.SetAssignedPriority(0)
    z.SetMinThickness(MM(0.15)); z.SetLocalClearance(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(MM(0.2)); z.SetThermalReliefSpokeWidth(MM(0.2))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(pcbnew.VECTOR2I(x, y))
    board.Add(z)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(PCB, board)
print('routed + poured ->', PCB, 'tracks', len(board.GetTracks()))
