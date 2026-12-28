"""Ảnh 3D trục đo của tệp IFC (để duyệt nhanh, không cần phần mềm BIM)."""
from __future__ import annotations

import ifcopenshell
import ifcopenshell.geom as G
import numpy as np

COLORS = {'IfcWall': '#4f7df0', 'IfcColumn': '#d33', 'IfcBeam': '#2a9d5c', 'IfcSlab': '#e9c46a'}


def render(ifc_path, png_path, title='', elev=28, azim=-60):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    f = ifcopenshell.open(ifc_path)
    s = G.settings()
    s.set('use-world-coords', True)
    fig = plt.figure(figsize=(14, 7), dpi=110)
    ax = fig.add_subplot(111, projection='3d')
    allv = []
    for cls, col in COLORS.items():
        tris = []
        for e in f.by_type(cls):
            sh = G.create_shape(s, e)
            v = np.array(sh.geometry.verts).reshape(-1, 3)
            fc = np.array(sh.geometry.faces).reshape(-1, 3)
            tris.extend(v[fc])
            allv.append(v)
        if tris:
            pc = Poly3DCollection(tris, facecolor=col, edgecolor='none', alpha=0.55 if cls == 'IfcSlab' else 0.9)
            ax.add_collection3d(pc)
    v = np.vstack(allv)
    lo, hi = v.min(0), v.max(0)
    ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1]); ax.set_zlim(lo[2], hi[2])
    ax.set_box_aspect(hi - lo)
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title)
    fig.savefig(png_path, bbox_inches='tight')
    plt.close(fig)
    return png_path
