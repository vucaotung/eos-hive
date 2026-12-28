"""Ảnh chồng cấu kiện nhận dạng lên nền nét DXF để kỹ sư nhìn duyệt."""
from __future__ import annotations

from PIL import Image, ImageDraw

COLORS = {'tuong': (0, 90, 255), 'cot': (220, 0, 0), 'dam': (0, 160, 60), 'san': (255, 200, 0), 'nen': (170, 170, 170)}


def render(path, sheets, walls=(), columns=(), beams=(), slabs=(), bbox=None, px_per_m=40, title=''):
    if bbox is None:
        xs, ys = [], []
        for sh in sheets:
            for s in sh.segs:
                xs += [s.ax, s.bx]
                ys += [s.ay, s.by]
        bbox = (min(xs), min(ys), max(xs), max(ys))
    x0, y0, x1, y1 = bbox
    k = px_per_m / 1000.0
    pad = 20
    W, H = int((x1 - x0) * k) + 2 * pad, int((y1 - y0) * k) + 2 * pad + 20
    im = Image.new('RGB', (W, H), 'white')
    d = ImageDraw.Draw(im, 'RGBA')

    def T(x, y):
        return (pad + (x - x0) * k, pad + 20 + (y1 - y) * k)

    for sl in slabs:
        polys = sl.polygon.geoms if sl.polygon.geom_type == 'MultiPolygon' else [sl.polygon]
        for p in polys:
            d.polygon([T(*q) for q in p.exterior.coords], fill=COLORS['san'] + (50,), outline=COLORS['san'] + (255,))
            for hole in p.interiors:
                d.polygon([T(*q) for q in hole.coords], fill=(255, 255, 255, 255), outline=COLORS['san'] + (255,))
    for sh in sheets:
        for s in sh.segs:
            d.line([T(s.ax, s.ay), T(s.bx, s.by)], fill=COLORS['nen'], width=1)
    for w in walls:
        d.polygon([T(*q) for q in w.strip.polygon().exterior.coords], fill=COLORS['tuong'] + (110,),
                  outline=COLORS['tuong'] + (255,))
    for b in beams:
        d.polygon([T(*q) for q in b.strip.polygon().exterior.coords], fill=COLORS['dam'] + (90,),
                  outline=COLORS['dam'] + (255,))
    for c in columns:
        d.polygon([T(*q) for q in c.polygon().exterior.coords], fill=COLORS['cot'] + (160,), outline=COLORS['cot'])
    d.text((pad, 4), title, fill=(0, 0, 0))
    im.save(path)
    return path
