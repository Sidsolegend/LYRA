# v1.5 build: insertion simulation (2026-11-27)

Scripts (untracked, ring/v15/audit/): `insert_sweep.py` (straight-down sweeps, manifold3d, ~240 MB),
`fit_routes.py` (lean copy of sim/fit_assembly.py routing, saves wire paths, ~800 MB), `capped.py` (memory cap).
Board files and print files were not changed.

Nothing found affects the board. Everything below is a build-order, document or print-tolerance fix.

| README step | Result | Finding | Fix | Board? |
|---|---|---|---|---|
| 3+4 solder cell leads with the cell hanging off the edge, then fold it under | **FAIL** | Leads soldered pointing outward. The fold forces a 180° U-turn of r 0.62 mm (below the 1.2 mm minimum for silicone wire). The U sticks out past the pad and hits the band/ledge 0.7–1.2 mm deep. It needs 6.3–7.5 mm of lead (README says 3–5). | Kapton first, then put the cell in its folded place, then solder the leads in an S from the cell end inward to the pad. Routed and checked: B+ 1.3 mm, B− 3.5 mm, bends r ≥ 1.8 mm. Cut B+ ≈ 2.5 mm, B− ≈ 4.5 mm (route + ~1 mm on the pad). | no |
| 5 motor wired to M+/M− | PASS (WARN) | Leads route 2.8 / 3.4 mm, bend r ≥ 1.3–1.8. The M+ joint is 0.15 mm above the motor's Kapton (an undersized print would touch). | Keep the M+ joint flat (< 0.8 mm) as the README says. | no |
| 6 rods soldered before lowering | PASS nominal / **WARN with FDM** | Rods 4.3 mm long go straight down, no angle needed. With holes printed 0.15 mm small (2.1 → 1.95 mm) both rods jam 2.3 mm before seating. | Print t5_hole_test first. Drill the two rod holes to 2.1 mm before step 8. File the rod ends flush AFTER step 8 (the README has it in step 6). | no |
| 8 board + cell + motor + rods lowered straight down | **PASS** nominal | Board, top and bottom parts (+0.15 hand lift), fillets, wire joints, rod rings, rods, folded cell, hanging motor and all four routed leads: nothing touches the band on the way down. With FDM −0.15: the board becomes zero-clearance in its cavity (0.15 mm per side nominal), and the M− lead rubs the pocket end wall by 0.05 mm (a soft wire, harmless). | Test-fit the board in the printed band before soldering anything to it; sand the cavity walls if tight. Hold the motor square under the board while lowering (0.2 mm side clearance in its slot). | no |
| 9 motor lid | PASS | Lid clears the seated motor, leads and cell (0 overlap), and sits on the band by design. | — | no |
| (missing) face plate / diffuser / gems / lens | **DOC GAP** | The README never says when they go on. The face plate must go on AFTER the lid: lowering the lid with the plate already on is blocked (15.6 mm³ overlap). Diffuser vs face plate: either order works. | Add step 10: diffuser, face plate, gems, lens, after the lid. | no |
| rework: board back out | PASS if the lid comes off | Straight up is the same free path. The face plate covers the lid, and the lid covers the motor slot, so the order out is face plate → lid → board (cell, motor and rods come with it; the rods slide out of loose holes). A glued lid or plate has to be cut free (reprint the 2.7 mm lid). | Tack the lid and face plate with a few spots of glue rather than a full bead, so they can come off. | no |

Note: the existing `sim/fit_assembly.py` peaks at 3.2 GB RSS (5.9 GB footprint). Don't run it on this 8 GB Mac
alongside anything else. `audit/fit_routes.py` does the same routing at ~800 MB.
