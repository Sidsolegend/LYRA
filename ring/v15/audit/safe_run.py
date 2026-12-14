"""Run 3D check jobs ONE AT A TIME with a memory watchdog (this Mac has 8 GB; parallel CGAL/OCC runs crashed it).
Each job: (name, argv, out_file). A job whose process tree passes LIMIT_MB is killed and logged as KILLED.
Finished jobs (out file ends with an 'exit=' line) are skipped, so the run can be resumed.
usage: python safe_run.py            (from ring/)
       python safe_run.py --body     (then, alone: full check of the lantern body, 3 GB cap)
"""
import subprocess, time, os, sys, glob, psutil

LIMIT_MB = 2000  # one job at a time; disk has only ~7 GB free for swap, so stay well inside RAM
BODY = "--body" in sys.argv  # full check of the 1.45M-triangle lantern body, run alone with a higher cap
if BODY: LIMIT_MB = 2500
PY = ".venv/bin/python"; A = "v15/audit"; OA = "v15/out/A"; L = "lantern/v15"; S = f"{A}/scad"
os.makedirs(S, exist_ok=True)

jobs = []
# 1. trimesh/manifold3d per file (one process each)
for f in sorted(glob.glob("v15/print_A/[1-6t]*.stl")) + sorted(glob.glob(f"{L}/*_PRINT.stl")) + \
         [f"{L}/lantern_base_60.stl", f"{L}/lantern_top_60.stl", f"{L}/lantern_handle_60.stl"]:
    jobs.append((f"mesh {os.path.basename(f)}", [PY, "-u", f"{A}/mesh_check.py", f], f"{A}/mesh/{os.path.basename(f)}.out"))
# 1.45M-triangle body: validity only
jobs.append(("valid lantern_body_hollow_60", [PY, "-u", f"{A}/mesh_check.py", "--valid-only", f"{L}/lantern_body_hollow_60.stl"],
             f"{A}/mesh/lantern_body_hollow_60.stl.out"))
if BODY:
    jobs = [("FULL mesh lantern_body_hollow_60", [PY, "-u", f"{A}/mesh_check.py", "--print-pose", f"{L}/lantern_body_hollow_60.stl"],
             f"{A}/mesh/lantern_body_hollow_60.FULL.out")]
# 2. manifold3d: every assembled ring pair + peg/plug vs socket
jobs.append(("manifold pairs", [PY, "-u", f"{A}/pairs_check.py"], f"{A}/pairs_check.out"))
# 3. OpenSCAD (CGAL) only on the light parts (band/gems/lens are 90k-163k triangles: too heavy for CGAL on 8 GB)
def scad(name, body):
    p = f"{S}/{name}.scad"; open(p, "w").write(body + "\n")
    jobs.append((f"openscad {name}", ["openscad", "-o", f"{S}/{name}.stl", p], f"{S}/{name}.log"))
for p in ["face_plate", "diffuser", "motor_lid"]:
    scad(f"solo_{p}", f'difference(){{import("{os.path.abspath(OA)}/{p}.stl");translate([999,999,999])cube(1);}}')
scad("solo_lantern_center_socket_60", f'difference(){{import("{os.path.abspath(L)}/lantern_center_socket_60.stl");translate([999,999,999])cube(1);}}')
for a, b in [("face_plate", "diffuser"), ("face_plate", "motor_lid"), ("diffuser", "motor_lid")]:
    scad(f"x_{a}__{b}", f'intersection(){{import("{os.path.abspath(OA)}/{a}.stl");import("{os.path.abspath(OA)}/{b}.stl");}}')
# 4. build123d: board STEP -> placed component meshes + bought parts, then manifold3d collisions/gaps against the ring
jobs.append(("build123d board fit", [PY, "-u", f"{A}/fit_b3d.py"], f"{A}/fit_b3d.out"))
jobs.append(("board fit collisions", [PY, "-u", f"{A}/fit_collide.py"], f"{A}/fit_collide.out"))

if BODY: jobs = jobs[[j[0] for j in jobs].index('FULL mesh lantern_body_hollow_60'):][:1]


def tree_mb(p):
    try:
        procs = [p] + p.children(recursive=True)
        return sum(x.memory_info().rss for x in procs if x.is_running()) / 2**20
    except psutil.Error:
        return 0.0


os.makedirs(f"{A}/mesh", exist_ok=True)
for i, (name, argv, out) in enumerate(jobs, 1):
    if os.path.exists(out) and "exit=" in (t := open(out).read()[-200:]) and "KILLED" not in t:
        print(f"[{i}/{len(jobs)}] skip (done) {name}", flush=True); continue
    t0 = time.time(); peak = 0.0; killed = False
    with open(out, "w") as fo:
        pr = subprocess.Popen(argv, stdout=fo, stderr=subprocess.STDOUT)
        pp = psutil.Process(pr.pid)
        while pr.poll() is None:
            mb = tree_mb(pp); peak = max(peak, mb)
            if mb > LIMIT_MB:
                for x in pp.children(recursive=True) + [pp]:
                    try: x.kill()
                    except psutil.Error: pass
                killed = True; pr.wait(); break
            time.sleep(0.5)
    rc = pr.returncode
    with open(out, "a") as fo:
        fo.write(f"\n{'KILLED over %d MB ' % LIMIT_MB if killed else ''}exit={rc} secs={time.time()-t0:.0f} peak_mb={peak:.0f}\n")
    print(f"[{i}/{len(jobs)}] {name}: {'KILLED ' if killed else ''}exit={rc} {time.time()-t0:.0f}s peak {peak:.0f} MB", flush=True)
print("ALL DONE", flush=True)
