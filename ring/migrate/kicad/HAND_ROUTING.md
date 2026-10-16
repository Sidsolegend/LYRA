# Hand routing: no longer needed

As of 2026-10-10 the board is fully routed and checked: KiCad DRC 0 errors / 0 warnings /
0 unconnected, schematic parity 0, 3D fit PASS. What changed and why: `fixups/README.md`.

If you open it in KiCad: open `lyra_ring.kicad_pro` -> PCB Editor (this file holds the 4-layer
rules; opening the .kicad_pcb any other way shows false errors). Don't move parts: the ring
fit check (`ring/check_board_3d.py`) assumes these positions.

Order files: `./export_jlc.sh` -> `jlc/` (Gerbers incl. both inner layers, drill, BOM, CPL).
