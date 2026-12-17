"""Dựng mô hình từ hồ sơ dự án (YAML): đọc từng tờ, nhận dạng, áp quy ước giao nhau, ghi IFC.

Quy ước giao nhau (theo lõi đo bóc do-boc-loi, mặc định cho nhà phố, biệt thự):
- Cột lấy hết chiều cao tầng; dầm cắt tại mép cột.
- Dầm phương giữ đủ (phuong_du, mặc định trục Y) lấy hết; dầm phương kia cắt tại mép dầm giữ đủ.
- Dầm lấy đủ tiết diện; sàn lấy diện tích phủ bì trừ ô trống (phần dầm nằm trong sàn do phần mềm dự toán tự trừ).
- Tường cắt tại mép cột; chiều cao tường = chênh cao độ tầng, hoặc tới đáy dầm nếu cat_duoi_dam.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

import yaml

from . import recognize as R
from .dxfgeo import read_sheet
from .ifcwrite import Writer


@dataclass
class Model:
    profile: dict
    sheets: dict = field(default_factory=dict)      # tên tệp → Sheet
    walls: list = field(default_factory=list)
    columns: list = field(default_factory=list)
    beams: list = field(default_factory=list)
    slabs: list = field(default_factory=list)
    notes: list = field(default_factory=list)       # câu hỏi, cảnh báo cho kỹ sư
    raw: dict = field(default_factory=dict)         # dầm, tường trước khi cắt (để đối chiếu)


def load_profile(path):
    with open(path, encoding='utf8') as fh:
        p = yaml.safe_load(fh)
    p['_dir'] = os.path.dirname(os.path.abspath(path))
    return p


def _levels(p):
    lv = sorted(p['tang'], key=lambda x: x['cao_do'])
    names = [x['ten'] for x in lv]
    elev = {x['ten']: float(x['cao_do']) for x in lv}
    nxt = {names[i]: names[i + 1] for i in range(len(names) - 1)}
    return names, elev, nxt


def _is_dir(angle, axis, tol=10):
    a = angle % 180
    if axis == 'x':
        return a < tol or a > 180 - tol
    return abs(a - 90) < tol


def recognize(profile, src_dir=None) -> Model:
    p = profile
    q = p['quy_tac']
    src = src_dir or p.get('thu_muc') or p['_dir']
    names, elev, nxt = _levels(p)
    m = Model(p)
    scale = {'mm': 1.0, 'cm': 10.0, 'm': 1000.0}[p.get('don_vi', 'mm')]
    bbox = p.get('khung')

    def sheet(spec):
        f = spec['tep']
        if f not in m.sheets:
            m.sheets[f] = read_sheet(os.path.join(src, f), origin=tuple(spec.get('goc', (0, 0))), bbox=bbox, scale=scale)
        return m.sheets[f]

    specs = p['to']
    # 1. cột trước (tường, dầm cần cột để cắt)
    for spec in specs:
        if 'cot' in spec['lay']:
            lv = spec['tang']
            if lv not in nxt:
                m.notes.append(f'{spec["tep"]}: tầng {lv} không có tầng trên, bỏ qua cột')
                continue
            m.columns += R.find_columns(sheet(spec), q['cot'], lv, elev[nxt[lv]] - elev[lv])
    cols_by_level = {}
    for c in m.columns:
        cols_by_level.setdefault(c.level, []).append(c)

    # 2. dầm, sàn
    for spec in specs:
        if 'dam' not in spec['lay']:
            continue
        lv = spec['tang']
        sh = sheet(spec)
        beams = R.find_beams(sh, q['dam'], lv)
        m.raw.setdefault('beams', []).extend(beams)
        if 'san' in spec['lay']:
            sl = R.find_slab(beams, sh, q['san'], lv)
            if sl:
                m.slabs.append(sl)
            else:
                m.notes.append(f'{spec["tep"]}: không khép được ô sàn từ lưới dầm')
        # cột có đoạn trùng cao độ dầm: cột tầng dưới (đỉnh = tầng này) và cột tầng này
        below = [n for n in names if nxt.get(n) == lv]
        cols = cols_by_level.get(lv, []) + sum((cols_by_level.get(n, []) for n in below), [])
        beams = R.cut_beams(beams, cols, q['dam'])
        # dầm phương còn lại cắt tại mép dầm phương giữ đủ
        full_axis = q['dam'].get('phuong_du', 'y')
        full = [b for b in beams if _is_dir(b.strip.angle, full_axis)]
        polys = [b.strip.polygon() for b in full]
        out = list(full)
        for b in beams:
            if b in full:
                continue
            for piece in R.cut_by_polygons([b.strip], polys, q['dam'].get('dai_min', 400) / 4):
                out.append(R.Beam(piece, b.level, b.b, b.h, b.label, b.source))
        m.beams += out

    # 3. tường
    for spec in specs:
        if 'tuong' not in spec['lay']:
            continue
        lv = spec['tang']
        if lv not in nxt:
            m.notes.append(f'{spec["tep"]}: tầng {lv} không có tầng trên, bỏ qua tường')
            continue
        h = elev[nxt[lv]] - elev[lv]
        walls = R.find_walls(sheet(spec), q['tuong'], lv, h, cols_by_level.get(lv, []))
        m.raw.setdefault('walls', []).extend(R.find_walls(sheet(spec), q['tuong'], lv, h))
        if q['tuong'].get('cat_duoi_dam'):
            above = [b for b in m.beams if b.level == nxt[lv]]
            for w in walls:
                hb = _beam_over(w, above)
                if hb:
                    w.height = round(h - hb / 1000.0, 3)
        m.walls += walls
    return m


def _beam_over(w, beams):
    """Chiều cao (mm) của dầm nằm trên tường, nếu dầm phủ ≥ 50 % chiều dài tường."""
    wp = w.strip.polygon()
    best = 0
    for b in beams:
        if abs((b.strip.angle - w.strip.angle + 90) % 180 - 90) > 1:
            continue
        ov = wp.intersection(b.strip.polygon())
        if ov.area > 0 and ov.area / max(wp.area, 1) >= 0.5 * min(1.0, b.strip.t / max(w.strip.t, 1)):
            best = max(best, b.h)
    return best


def checks(m: Model):
    """Kiểm trước khi ghi: tường trùng/chồng nhau, cột trùng tâm. Trả về danh sách cảnh báo."""
    warn = []
    by_level = {}
    for w in m.walls:
        by_level.setdefault(w.level, []).append(w)
    for lv, ws in by_level.items():
        polys = [w.strip.polygon() for w in ws]
        for i in range(len(ws)):
            for j in range(i + 1, len(ws)):
                a = polys[i].intersection(polys[j]).area
                lim = 2.0 * max(ws[i].strip.t, ws[j].strip.t) ** 2   # cho phép góc nối chữ L, T
                if a > lim:
                    (x, y), _ = ws[i].strip.axis()
                    warn.append(f'{lv}: tường chồng nhau {a / 1e6:.3f} m² gần ({x / 1000:.2f}, {y / 1000:.2f})')
    seen = []
    for c in m.columns:
        for d in seen:
            if d.level == c.level and math.hypot(c.x - d.x, c.y - d.y) < 60:
                warn.append(f'{c.level}: cột trùng tâm ({c.x / 1000:.2f}, {c.y / 1000:.2f})')
        seen.append(c)
    return warn


def write_ifc(m: Model, out_path):
    p = m.profile
    w = Writer(p['du_an'], p.get('ma_du_an', p['du_an']), p['tang'])
    for c in m.columns:
        w.column(c, c.height)
    for b in m.beams:
        w.beam(b)
    for s in m.slabs:
        w.slab(s)
    for x in m.walls:
        w.wall(x, x.height)
    return w.write(out_path)
