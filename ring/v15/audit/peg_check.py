"""peg / display plug vs centre socket, without OpenSCAD (CGAL rejects their 3 non-manifold vertices).
manifold3d first; build123d (OCC) as the second engine."""
import sys, numpy as np, trimesh, manifold3d
import build123d as b
L = "/Users/sidsolegend/Desktop/LYRA/ring/lantern/v15"
def man(f):
    m = trimesh.load(f)
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
sock = man(f"{L}/lantern_center_socket_60.stl")
print("socket manifold3d:", sock.status(), round(sock.volume(), 3), flush=True)
for p in ["lantern_peg_removable", "lantern_display_plug"]:
    m = man(f"{L}/{p}.stl")
    st = str(m.status()).split(".")[-1]
    ov = (m ^ sock).volume() if st == "NoError" else None
    print(f"manifold3d {p}: status={st} vol={round(m.volume(),3)} overlap_with_socket={ov}", flush=True)
socc = b.Mesher().read(f"{L}/lantern_center_socket_60.stl")[0]
for p in ["lantern_peg_removable", "lantern_display_plug"]:
    s = b.Mesher().read(f"{L}/{p}.stl")
    sol = s[0] if len(s) == 1 else b.Compound(s)
    r = sol & socc
    v = r.volume if r else 0.0
    d = sol.distance_to(socc) if v < 1e-6 else None
    print(f"build123d {p}: shapes={len(s)} valid={all(x.is_valid for x in s)} vol={sol.volume:.3f} overlap={v:.4f} gap={d}", flush=True)
