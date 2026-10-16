# Assembled (display-only, NOT for printing) models of ring v1 and v2: every part in its assembled
# position, face up (+z), finger hole along y. Writes out/*_ASSEMBLED.stl (one merged mesh) and
# out/*_ASSEMBLED.3mf (separate coloured parts), plus a side-by-side v1/v2 file.
import os, numpy as np, trimesh
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE) + '/'; OUT = HERE + '/out/'
FLIP = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])      # v1 was modelled face down (-z)
GREEN, DARK, CLEAR, GREY = [40, 200, 70, 255], [20, 90, 40, 255], [190, 255, 200, 160], [120, 120, 120, 255]
V1 = [('band', R + 'lyra_band_US10.stl', GREEN), ('frame', R + 'lyra_logo_frame_hollow.stl', DARK),
      ('diffuser', R + 'lyra_diffuser.stl', CLEAR)]
V2 = [('band', OUT + 'hbo_band_US10.stl', GREEN), ('frame', OUT + 'hbo_frame.stl', DARK),
      ('gems', OUT + 'hbo_gems.stl', CLEAR), ('liner', OUT + 'hbo_liner.stl', GREY)]
def build(parts, flip):
    sc = trimesh.Scene()
    for name, f, col in parts:
        m = trimesh.load(f)
        if flip: m.apply_transform(FLIP)
        m.visual.face_colors = col; sc.add_geometry(m, node_name=name, geom_name=name)
    return sc
def colour_3mf(path, parts):
    # trimesh writes part names but no colours: add a basematerials group and point each object at it
    import zipfile, re, shutil
    zin = zipfile.ZipFile(path); files = {n: zin.read(n) for n in zin.namelist()}; zin.close()
    x = files['3D/3dmodel.model'].decode()
    mats = ''.join('<m:base name="%s" displaycolor="#%02X%02X%02X%02X" />' % (n, *c) for n, _, c in parts)
    x = x.replace('<resources>', '<resources><m:basematerials id="900">%s</m:basematerials>' % mats, 1)
    for k, (n, _, _) in enumerate(parts):
        x = re.sub(r'(<object id="\d+" name="%s")' % n, r'\1 pid="900" pindex="%d"' % k, x, count=1)
    files['3D/3dmodel.model'] = x.encode()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items(): z.writestr(n, d)
v1, v2 = build(V1, True), build(V2, False)
for tag, sc in (('v1', v1), ('v2', v2)):
    sc.export(OUT + 'ring_%s_ASSEMBLED.3mf' % tag); colour_3mf(OUT + 'ring_%s_ASSEMBLED.3mf' % tag, V1 if tag == 'v1' else V2)
    m = sc.to_geometry(); m.export(OUT + 'ring_%s_ASSEMBLED.stl' % tag)
    e = m.extents
    print('ring_%s_ASSEMBLED: %.1f wide x %.1f band width x %.1f tall (mm)' % (tag, e[0], e[1], e[2]))
# side by side on a common base line: v1 left, v2 right, 10 mm gap
a, b = v1.to_geometry(), v2.to_geometry()
a.apply_translation([-a.bounds[1, 0] - 5, 0, -a.bounds[0, 2]]); b.apply_translation([-b.bounds[0, 0] + 5, 0, -b.bounds[0, 2]])
trimesh.util.concatenate([a, b]).export(OUT + 'ring_v1_vs_v2_ASSEMBLED.stl')
print('ring_v1_vs_v2_ASSEMBLED: v1 left, v2 right')
