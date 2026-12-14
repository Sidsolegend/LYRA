"""Count non-manifold vertices (faces around a vertex form >1 fan) - CGAL/OpenSCAD reject these; trimesh 'watertight' does not."""
import sys, trimesh, numpy as np, collections
for f in sys.argv[1:]:
    m = trimesh.load(f)
    vf = collections.defaultdict(list)
    for fi, tri in enumerate(m.faces):
        for v in tri: vf[v].append(fi)
    bad = []
    for v, fl in vf.items():
        # connect faces around v that share an edge containing v
        par = {x: x for x in fl}
        def find(x):
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        ed = collections.defaultdict(list)
        for fi in fl:
            for u in m.faces[fi]:
                if u != v: ed[u].append(fi)
        for u, fs in ed.items():
            for a in fs[1:]: par[find(a)] = find(fs[0])
        if len({find(x) for x in fl}) > 1: bad.append(v)
    pts = m.vertices[bad]
    print(f"{f.split('/')[-1]}: {len(bad)} non-manifold vertices", pts[:6].round(3).tolist())
