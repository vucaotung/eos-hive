"""Dựng mô hình từ hồ sơ dự án (YAML): đọc từng tờ, nhận dạng, áp quy ước giao nhau, ghi IFC.

Quy ước giao nhau (theo lõi đo bóc do-boc-loi, mặc định cho nhà phố, biệt thự):
- Cột lấy hết chiều cao tầng; dầm cắt tại mép cột.
- Dầm phương giữ đủ (phuong_du, mặc định trục Y) lấy hết; dầm phương kia cắt tại mép dầm giữ đủ.
- Dầm lấy đủ tiết diện; sàn lấy diện tích phủ bì trừ ô trống (phần dầm nằm trong sàn do phần mềm dự toán tự trừ).
- Tường cắt tại mép cột; đỉnh tường theo từng đoạn dừng ở đáy dầm, đáy sàn phía trên nếu cat_duoi_dam.
- Bề dày xây, cao độ vùng (gara…), chiều cao cửa không ghi: lấy từ mục gia_dinh của hồ sơ, một chỗ duy nhất để sửa.
"""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field

import yaml
from shapely.geometry import LineString, Point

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
    openings: list = field(default_factory=list)    # mọi ô cửa, kể cả cửa không nằm trong tường
    stopped: list = field(default_factory=list)     # cột có dấu X (dừng ở tầng dưới)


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


def assumption(p, key, default=None):
    """Giá trị trong gia_dinh.<key>.gia_tri (kèm nguồn, trạng thái để kỹ sư duyệt)."""
    g = (p.get('gia_dinh') or {}).get(key)
    return default if g is None else g['gia_tri']


def _zone_offset(p, level, elev, x, y):
    """Chênh cao độ sàn (m) tại điểm (mm) so với cao độ tầng, theo gia_dinh.cao_do_vung."""
    for z in assumption(p, 'cao_do_vung', []):
        x0, y0, x1, y1 = z['khung']
        if z['tang'] == level and x0 <= x <= x1 and y0 <= y <= y1:
            return round(float(z['cao_do']) - elev[level], 3)
    return 0.0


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
            m.sheets[f] = read_sheet(os.path.join(src, f), origin=tuple(spec.get('goc', (0, 0))),
                                     bbox=spec.get('khung', bbox), scale=scale,
                                     text_bbox=spec.get('khung_nhan'))
        return m.sheets[f]

    specs = p['to']
    # 1. cột trước (tường, dầm cần cột để cắt)
    for spec in specs:
        if 'cot' in spec['lay']:
            lv = spec['tang']
            if lv not in nxt:
                m.notes.append(f'{spec["tep"]}: tầng {lv} không có tầng trên, bỏ qua cột')
                continue
            cols = R.find_columns(sheet(spec), q['cot'], lv, elev[nxt[lv]] - elev[lv], m.stopped)
            for x in spec.get('khong_dung', []):
                drop = [c for c in cols if c.label == x['nhan']]
                cols = [c for c in cols if c not in drop]
                m.notes.append(f'{lv}: không dựng {len(drop)} cột {x["nhan"]}. {x["ly_do"]}')
            for c in cols:
                c.base = _zone_offset(p, lv, elev, c.x, c.y)
                c.height = round(c.height - c.base, 3)
            m.columns += cols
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
        # từ đây dùng bề rộng danh nghĩa theo nhãn, đặt đúng tim (nét vẽ có chỗ rộng hẹp hơn vài cm)
        for b in beams:
            s = b.strip
            b.strip = R.Strip(s.angle, s.c - b.b / 2, s.c + b.b / 2, s.s, s.e, s.handles, s.t)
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
            for piece in R.cut_by_polygons([b.strip], polys, q['dam'].get('dai_min', 400) / 4, cover=0.1):
                out.append(R.Beam(piece, b.level, b.b, b.h, b.label, b.source))
        m.beams += R.relabel_spans(out, sh, q['dam'])

    # 3. tường
    for spec in specs:
        if 'tuong' not in spec['lay']:
            continue
        lv = spec['tang']
        if lv not in nxt:
            m.notes.append(f'{spec["tep"]}: tầng {lv} không có tầng trên, bỏ qua tường')
            continue
        h = elev[nxt[lv]] - elev[lv]
        rule = dict(q['tuong'], be_day_xay=assumption(p, 'be_day_xay'))
        ops, lost = R.find_openings(sheet(spec), q['cua'], lv) if 'cua' in q else ([], [])
        for t in lost:
            m.notes.append(f'{lv}: nhãn cửa {t.text} gần ({t.x / 1000:.2f}, {t.y / 1000:.2f}) không định vị được')
        gaps = []
        walls = R.find_walls(sheet(spec), rule, lv, h, cols_by_level.get(lv, []), ops, gaps)
        m.raw.setdefault('walls', []).extend(R.find_walls(sheet(spec), q['tuong'], lv, h))

        def finish(w, x, y):
            w.base = _zone_offset(p, lv, elev, x, y)
            w.height = round(h - w.base, 3)
            if q['tuong'].get('cat_duoi_dam'):
                w.top = _top_profile(w, [b for b in m.beams if b.level == nxt[lv]],
                                     [s for s in m.slabs if s.level == nxt[lv]], q['tuong'].get('phu_dam', 0.3))
                w.height = round(max(z for _, _, z in w.top), 3)
            return w

        def make_wall(o, x, y):
            t = int(assumption(p, 'day_tuong_tai_cua', 220))
            st = R.Strip(o.strip.angle, o.strip.c - t / 2, o.strip.c + t / 2, o.strip.s, o.strip.e, (), t)
            o.strip = st
            return finish(R.Wall(st, lv, h, q['tuong'].get('ten_loai', 'Tường {t}').format(t=t), o.source, t,
                                 flag='Bề dày tường tại cửa là giả định'), x, y)

        for w in walls:
            x, y = w.strip.to_xy((w.strip.s + w.strip.e) / 2, w.strip.c)
            finish(w, x, y)
        if 'cua' in q:
            _place_openings(m, sheet(spec), walls, ops, gaps, q['cua'], assumption(p, 'cua_khong_nhan', {}).get(lv), lv,
                             make_wall)
        for f in spec.get('can_xac_nhan', []):
            near = min(walls, key=lambda w: w.strip.polygon().distance(Point(*f['tai'])), default=None)
            if near is not None:
                near.flag = f['noi_dung']
            m.notes.append(f'{lv}: {f["noi_dung"]} (gần {f["tai"][0] / 1000:.2f}, {f["tai"][1] / 1000:.2f})')
        m.walls += walls
    return m


def _top_profile(w, beams, slabs, cover):
    """Đỉnh tường theo đoạn [(u0, u1, z)], z (m) tính từ chân: dưới dầm (khi dầm phủ ≥ cover bề dày tường), dưới sàn."""
    s, wp = w.strip, w.strip.polygon()
    drops = []                                             # (u0, u1, mm hạ từ cao độ tầng trên)
    for obj, d in [(b.strip.polygon(), b.h) for b in beams] + [(x.polygon, x.thickness) for x in slabs]:
        ov = wp.intersection(obj)
        for g in getattr(ov, 'geoms', [ov]):
            if g.geom_type != 'Polygon' or g.area < 100:
                continue
            a, b = R._u_range(g, s.angle)
            if g.area >= cover * (b - a) * s.t:
                drops.append((max(a, s.s), min(b, s.e), d))
    cuts = sorted({s.s, s.e, *(x for a, b, _ in drops for x in (a, b))})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1:
            continue
        mid = (a + b) / 2
        z = round(w.height - max((d for p, q, d in drops if p <= mid <= q), default=0) / 1000.0, 3)
        if out and out[-1][2] == z:
            out[-1] = (out[-1][0], b, z)
        else:
            out.append((a, b, z))
    out[0] = (s.s, *out[0][1:])
    out[-1] = (out[-1][0], s.e, out[-1][2])
    for i in range(1, len(out)):
        out[i] = (out[i - 1][1], *out[i][1:])
    return out


def _place_openings(m, sheet, walls, ops, gaps, rule, blank, level, make_wall):
    """Gắn ô cửa vào tường chủ; khe có nét cửa mà không có nhãn thì dựng cửa với chiều cao giả định (blank, m)."""
    def host(st):
        pg = st.polygon() if st.hi - st.lo > 1 else st.polygon().buffer(1)
        c = pg.centroid
        for w in walls:
            if abs((w.strip.angle - st.angle + 90) % 180 - 90) > 1:
                continue
            u, v = R._frame(w.strip.angle, c.x, c.y)
            if w.strip.s - 1 <= u - st.length / 2 + 60 and u + st.length / 2 - 60 <= w.strip.e + 1 \
                    and abs(v - w.strip.c) <= w.t_drawn / 2 + 60:
                return w, u
        return None, None

    def put(o):
        w, u = host(o.strip)
        if w is not None:
            half = o.width * 500
            a = min(max(u - half, w.strip.s), max(w.strip.e - 2 * half, w.strip.s))
            o.strip = R.Strip(w.strip.angle, w.strip.lo, w.strip.hi, a, a + 2 * half, (), w.strip.t)
            w.openings.append(o)
        m.openings.append(o)
        return w

    # ô cửa rộng kín giữa hai tường ngang: không có dải tường để cắt, nhưng còn bệ hoặc phần xây trên cửa
    alone = []
    made = 0
    for o in ops:
        if put(o) is not None:
            continue
        x, y = o.strip.to_xy((o.strip.s + o.strip.e) / 2, o.strip.c)
        w = make_wall(o, x, y)
        if o.sill > 0 or w.height - o.height > rule.get('xay_tren_cua_min', 0.3):
            w.openings.append(o)
            walls.append(w)
            made += 1
        else:
            alone.append(o.label)
    if made:
        m.notes.append(f'{level}: {made} cửa kín giữa hai tường ngang, dựng thêm phần xây bệ và trên cửa theo bề dày giả định')
    if alone:
        m.notes.append(f'{level}: cửa không nằm trong tường (kín giữa hai cột hoặc tường), dựng riêng: {", ".join(alone)}')
    doors = [LineString([(x.ax, x.ay), (x.bx, x.by)]) for x in sheet.segs_on(rule['layers'])]
    lo, hi = rule.get('khe_min', 600), rule.get('khe_max', 1500)
    done = [o.strip.polygon() for o in ops]
    n = 0
    for g in gaps:
        gp = g.polygon()
        if any(gp.intersection(d).area > 0.2 * gp.area for d in done):
            continue
        if not any(gp.buffer(30).intersects(d) for d in doors):
            continue
        x, y = g.to_xy((g.s + g.e) / 2, g.c)
        if not lo <= g.length <= hi or blank is None:
            m.notes.append(f'{level}: khe {g.length / 1000:.2f} m gần ({x / 1000:.2f}, {y / 1000:.2f}) có nét cửa, không có '
                           'nhãn; tường đang tính liền, cần xác nhận')
            continue
        put(R.Opening(g, level, '', g.length / 1000.0, float(blank), 0.0, sheet.path, True))
        n += 1
    if n:
        m.notes.append(f'{level}: {n} cửa trong nhà không có nhãn, dựng cao {blank:.2f} m theo giả định')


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
    w = Writer(p['du_an'], p.get('ma_du_an', p['du_an']), p['tang'], props=p.get('thuoc_tinh'),
               revisions={s['tep']: s.get('phien_ban', '') for s in p['to']}, plaster=assumption(p, 'trat_moi_mat', 0))
    w.assumptions(p.get('gia_dinh') or {})
    for c in m.columns:
        w.column(c, c.height)
    for b in m.beams:
        w.beam(b)
    for s in m.slabs:
        w.slab(s)
    count = {}
    for x in m.walls:
        k = count[x.level] = count.get(x.level, 0) + 1
        w.wall(x, tag=f'TX{[t["ten"] for t in p["tang"]].index(x.level) + 1}-{k:03d}')
    hosted = {id(o) for x in m.walls for o in x.openings}
    for o in m.openings:
        if id(o) not in hosted:
            w.opening_fill(o, None)
    return w.write(out_path)
