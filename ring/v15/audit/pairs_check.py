"""manifold3d: overlap volume and min gap for every assembled ring pair, and peg/plug vs the lantern centre socket."""
import numpy as np, trimesh, manifold3d, itertools
OA = "v15/out/A"; L = "lantern/v15"
def man(f):
    m = trimesh.load(f)
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
ring = {p: man(f"{OA}/{p}.stl") for p in ["band", "face_plate", "diffuser", "gems", "lens", "motor_lid"]}
for k, v in ring.items(): print(f"{k}: {str(v.status()).split('.')[-1]} vol={v.volume():.3f}", flush=True)
for a, b in itertools.combinations(ring, 2):
    ov = (ring[a] ^ ring[b]).volume(); gap = ring[a].min_gap(ring[b], 2.0)
    print(f"{a:10s} x {b:10s} overlap={ov:.4f} mm3  min_gap={gap:.3f} mm{'  COLLIDES' if ov > 1e-3 else ''}", flush=True)
sock = man(f"{L}/lantern_center_socket_60.stl")
for p in ["lantern_peg_removable", "lantern_display_plug"]:
    m = man(f"{L}/{p}.stl")
    print(f"{p} x socket: status={str(m.status()).split('.')[-1]} overlap={(m ^ sock).volume():.4f} min_gap={m.min_gap(sock, 2.0):.3f}", flush=True)
