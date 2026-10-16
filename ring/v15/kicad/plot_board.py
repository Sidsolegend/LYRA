# Plot a board dump (from dump_geom in KiCad Python) with the DRC's open connections, top and bottom side by side.
#   python3 plot_board.py geom.json drc.json out.png      (needs matplotlib)
import json, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon, Circle
g = json.load(open(sys.argv[1])); d = json.load(open(sys.argv[2]))
fig, axs = plt.subplots(1, 2, figsize=(22, 11))
LC = {'F.Cu': '#d33', 'In1.Cu': '#c9c', 'In2.Cu': '#3a3', 'B.Cu': '#36d'}
for ax, side in zip(axs, 'FB'):
    ax.add_patch(Polygon(g['outline'], fill=False, lw=1.5, color='k'))
    for L, net, pts in g.get('fills', []):
        if (side == 'F' and L == 'F.Cu') or (side == 'B' and L == 'B.Cu'):
            ax.add_patch(Polygon(pts, fill=True, alpha=0.12, color='#b80' if net == 'GND' else 'g'))
    for n, pts in g['keep']: ax.add_patch(Polygon(pts, fill=True, alpha=0.08, color='orange'))
    for t in g['tracks']:
        L = t[4]
        if not ((side == 'F' and L in ('F.Cu', 'In1.Cu', 'In2.Cu')) or (side == 'B' and L in ('B.Cu', 'In2.Cu'))): continue
        ax.plot([t[0], t[2]], [t[1], t[3]], color=LC.get(L, 'k'), lw=t[5] * 28, alpha=0.85 if L[0] in 'FB' else 0.45, solid_capstyle='round')
    for (x0, y0), (x1, y1), net, ly, th in g['pads']:
        if ly != side and not th: continue
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, color='#b80' if net == 'GND' else '#888', alpha=0.8))
    for x, y, n in g['vias']: ax.add_patch(Circle((x, y), 0.225, color='k', alpha=0.6))
    for r, x, y, s in g['fp']:
        if s == side: ax.text(x, y, r, fontsize=7, ha='center', va='center', color='navy', weight='bold')
    for i, u in enumerate(d['unconnected_items']):
        a, b = u['items'][0]['pos'], u['items'][1]['pos']; net = u['items'][0]['description'].split('[')[1].split(']')[0]
        xa, ya, xb, yb = a['x'] - 100, 100 - a['y'], b['x'] - 100, 100 - b['y']
        ax.plot([xa, xb], [ya, yb], 'm--', lw=1.5); ax.text((xa + xb) / 2, (ya + yb) / 2, '%d %s' % (i + 1, net), color='m', fontsize=9, weight='bold')
    ax.set_aspect('equal'); ax.set_xlim(-10.5, 10.5); ax.set_ylim(-10.5, 10.5); ax.grid(alpha=0.2)
    ax.set_title(('TOP (F + inner)' if side == 'F' else 'BOTTOM (B + In2)') + ' - magenta = open')
plt.tight_layout(); plt.savefig(sys.argv[3], dpi=90)
