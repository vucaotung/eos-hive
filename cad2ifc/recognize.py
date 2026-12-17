"""Nhận dạng cấu kiện từ hình học DXF bằng luật cố định (không đoán bằng ảnh).

- Tường, dầm: dải giữa hai nét song song, khoảng cách trong [min, max], không có nét cùng hướng nằm giữa.
- Cột: đa giác kín hình chữ nhật (hoặc đường tròn) trên layer cột, cạnh trong [min, max].
- Sàn: các ô khép kín của lưới tim dầm, trừ ô có dấu X lớn (lỗ thang, thông tầng), mở rộng biên.
Mọi kết quả giữ handle DXF gốc để lần lại.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

from .dxfgeo import Seg, Sheet


# ---------------------------------------------------------------- dải song song

@dataclass
class Strip:
    """Dải chữ nhật trong hệ trục xoay theo hướng angle (độ): u dọc, v ngang. Đơn vị mm."""
    angle: float
    lo: float          # v của mặt dưới
    hi: float          # v của mặt trên
    s: float           # u đầu
    e: float           # u cuối
    handles: tuple = ()
    t: int = 0         # bề rộng làm tròn (mm)

    @property
    def c(self) -> float:
        return (self.lo + self.hi) / 2

    @property
    def length(self) -> float:
        return self.e - self.s

    def to_xy(self, u: float, v: float):
        a = math.radians(self.angle)
        return (u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a))

    def axis(self):
        """Hai đầu tim (mm)."""
        return self.to_xy(self.s, self.c), self.to_xy(self.e, self.c)

    def polygon(self) -> Polygon:
        return Polygon([self.to_xy(self.s, self.lo), self.to_xy(self.e, self.lo),
                        self.to_xy(self.e, self.hi), self.to_xy(self.s, self.hi)])


def _frame(angle: float, x: float, y: float):
    a = math.radians(angle)
    return (x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a))


def _cluster_by_angle(segs, tol):
    """Gom các đoạn cùng hướng (sai lệch ≤ tol độ, kể cả quanh 0/180)."""
    items = sorted((((s.angle if s.angle < 180 - tol else s.angle - 180), s) for s in segs), key=lambda it: it[0])
    groups, cur = [], []
    for ang, s in items:
        if cur and ang - cur[-1][0] > tol:
            groups.append(cur)
            cur = []
        cur.append((ang, s))
    if cur:
        groups.append(cur)
    # nối nhóm đầu và cuối nếu bao quanh 0/180
    if len(groups) > 1 and groups[0][0][0] + 180 - groups[-1][-1][0] <= tol:
        groups[0] = [(a - 180, s) for a, s in groups[-1]] + groups[0]
        groups.pop()
    out = []
    for g in groups:
        longest = max(g, key=lambda it: it[1].length)
        out.append((longest[0] % 180, [s for _, s in g]))
    return out


def _subtract(iv, cut):
    out = []
    for s, e in iv:
        if cut[1] <= s or cut[0] >= e:
            out.append((s, e))
            continue
        if cut[0] > s:
            out.append((s, cut[0]))
        if cut[1] < e:
            out.append((cut[1], e))
    return out


def pair_strips(segs, w_min, w_max, min_len, angle_tol=0.5, snap=10, prefer='thin', merge_gap=5.0,
                require_empty_between=True):
    """Ghép cặp nét song song thành dải. prefer: 'thin' hoặc 'thick' khi hai cách ghép tranh nhau."""
    result = []
    for ang, group in _cluster_by_angle(segs, angle_tol):
        lines = {}
        for s in group:
            u1, v1 = _frame(ang, s.ax, s.ay)
            u2, v2 = _frame(ang, s.bx, s.by)
            key = (round((v1 + v2) / 2, 1), round(min(u1, u2), 1), round(max(u1, u2), 1))
            lines.setdefault(key, set()).add(s.handle)
        L = sorted(lines)
        cands = []
        for i, a in enumerate(L):
            for b in L[i + 1:]:
                d = b[0] - a[0]
                if d > w_max:
                    break
                if d < w_min:
                    continue
                s, e = max(a[1], b[1]), min(a[2], b[2])
                if e - s < min_len:
                    continue
                if require_empty_between:
                    # có nét cùng hướng nằm giữa và phủ quá nửa đoạn chung thì không phải một dải
                    blocked = False
                    for m in L[i + 1:]:
                        if m[0] >= b[0] - 0.5:
                            break
                        if m[0] <= a[0] + 0.5:
                            continue
                        if min(e, m[2]) - max(s, m[1]) > 0.5 * (e - s):
                            blocked = True
                            break
                    if blocked:
                        continue
                cands.append(Strip(ang, a[0], b[0], s, e, tuple(sorted(lines[a] | lines[b])),
                                   int(round(d / snap) * snap)))
        sign = 1 if prefer == 'thin' else -1
        cands.sort(key=lambda w: (sign * w.t, -w.length))
        kept = []
        for w in cands:
            iv = [(w.s, w.e)]
            for k in kept:
                if k.lo - 5 < w.hi and w.lo < k.hi - 5:
                    iv = _subtract(iv, (k.s, k.e))
            for s, e in iv:
                if e - s >= min_len:
                    kept.append(Strip(w.angle, w.lo, w.hi, s, e, w.handles, w.t))
        # nối các đoạn thẳng hàng, cùng bề rộng, chạm hoặc cách nhau ≤ merge_gap
        kept.sort(key=lambda w: (round(w.c), w.t, w.s))
        merged = []
        for w in kept:
            m = merged[-1] if merged else None
            if m and abs(m.c - w.c) < 2 and m.t == w.t and w.s <= m.e + merge_gap:
                merged[-1] = Strip(m.angle, m.lo, m.hi, m.s, max(m.e, w.e),
                                   tuple(sorted(set(m.handles) | set(w.handles))), m.t)
            else:
                merged.append(w)
        result.extend(merged)
    return result


def cut_by_polygons(strips, polys, min_len, cover=0.5):
    """Cắt dải tại chỗ giao với đa giác (cột): bỏ đoạn mà đa giác phủ quá cover bề rộng dải."""
    out = []
    for w in strips:
        iv = [(w.s, w.e)]
        for p in polys:
            pts = [_frame(w.angle, x, y) for x, y in p.exterior.coords]
            vs = [q[1] for q in pts]
            us = [q[0] for q in pts]
            ov = min(max(vs), w.hi) - max(min(vs), w.lo)
            if ov > cover * (w.hi - w.lo):
                iv = _subtract(iv, (min(us), max(us)))
        for s, e in iv:
            if e - s >= min_len:
                out.append(Strip(w.angle, w.lo, w.hi, s, e, w.handles, w.t))
    return out


# ---------------------------------------------------------------- cấu kiện

@dataclass
class Wall:
    strip: Strip
    level: str
    height: float      # m
    type_name: str
    source: str


@dataclass
class Column:
    x: float           # mm, tâm
    y: float
    b: float           # mm, cạnh theo hướng rotation
    h: float
    rotation: float    # độ
    level: str
    height: float      # m
    label: str
    shape: str         # 'rect' | 'circle'
    handles: tuple
    source: str

    @property
    def type_name(self) -> str:
        if self.shape == 'circle':
            return f'C D{int(round(self.b))}'
        return f'C {int(round(self.b))}x{int(round(self.h))}'

    def polygon(self) -> Polygon:
        if self.shape == 'circle':
            return Point(self.x, self.y).buffer(self.b / 2, 32)
        a = math.radians(self.rotation)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            u, v = du * self.b / 2, dv * self.h / 2
            pts.append((self.x + u * ca - v * sa, self.y + u * sa + v * ca))
        return Polygon(pts)


@dataclass
class Beam:
    strip: Strip
    level: str         # tầng có mặt trên dầm
    b: int             # mm
    h: int             # mm
    label: str
    source: str

    @property
    def type_name(self) -> str:
        return f'D {self.b}x{self.h}'


@dataclass
class Slab:
    polygon: Polygon   # mm, có thể có lỗ
    level: str
    thickness: int     # mm
    source: str
    voids: list = field(default_factory=list)


def find_columns(sheet: Sheet, rule: dict, level: str, height: float):
    layers = rule['layers']
    lo, hi = rule.get('canh_min', 150), rule.get('canh_max', 1200)
    label_re = re.compile(rule.get('nhan', r'^C'))
    label_r = rule.get('ban_kinh_nhan', 1500)
    cols = []
    for p in sheet.polys_on(layers):
        if len(p.pts) != 4:
            continue
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p.pts
        e1, e2 = (x1 - x0, y1 - y0), (x2 - x1, y2 - y1)
        l1, l2 = math.hypot(*e1), math.hypot(*e2)
        if not (lo <= l1 <= hi and lo <= l2 <= hi):
            continue
        if abs(e1[0] * e2[0] + e1[1] * e2[1]) > 0.02 * l1 * l2:
            continue  # không vuông góc
        ang = math.degrees(math.atan2(e1[1], e1[0])) % 180
        b, h = l1, l2
        if 45 < ang < 135:          # chuẩn hóa: rotation trong (-45, 45]
            ang -= 90
            b, h = l2, l1
        elif ang >= 135:
            ang -= 180
        cx, cy = (x0 + x2) / 2, (y0 + y2) / 2
        cols.append(Column(cx, cy, round(b), round(h), round(ang, 3), level, height, '', 'rect', (p.handle,),
                           sheet.path))
    for c in sheet.circles_on(layers):
        if lo <= 2 * c.r <= hi:
            cols.append(Column(c.x, c.y, round(2 * c.r), round(2 * c.r), 0.0, level, height, '', 'circle',
                               (c.handle,), sheet.path))
    # bỏ trùng (cùng tâm trong 60 mm)
    uniq = []
    for c in cols:
        if not any(abs(c.x - d.x) < 60 and abs(c.y - d.y) < 60 for d in uniq):
            uniq.append(c)
    labels = [t for t in sheet.texts_on(rule.get('layers_nhan')) if label_re.search(t.text)]
    for c in uniq:
        near = min(labels, key=lambda t: math.hypot(t.x - c.x, t.y - c.y), default=None)
        if near and math.hypot(near.x - c.x, near.y - c.y) <= label_r:
            c.label = near.text
    return uniq


def bridge_gaps(strips, max_gap, blockers):
    """Nối hai dải thẳng hàng, cùng bề rộng, cách nhau ≤ max_gap khi khe có cửa hoặc cột (blockers: hình shapely).
    Theo quy ước đo bóc, tường mẹ lấy cả mặt phẳng qua ô mở; ô cửa trừ riêng."""
    from shapely.strtree import STRtree
    tree = STRtree(blockers) if blockers else None
    strips = sorted(strips, key=lambda w: (round(w.angle, 1), round(w.c), w.t, w.s))
    out = []
    for w in strips:
        m = out[-1] if out else None
        if (m and abs(m.angle - w.angle) < 0.6 and abs(m.c - w.c) < 2 and m.t == w.t
                and 0 < w.s - m.e <= max_gap and tree is not None):
            gap = Strip(m.angle, m.lo, m.hi, m.e, w.s).polygon()
            if len(tree.query(gap, predicate='intersects')):
                out[-1] = Strip(m.angle, m.lo, m.hi, m.s, max(m.e, w.e),
                                tuple(sorted(set(m.handles) | set(w.handles))), m.t)
                continue
        out.append(w)
    return out


def find_walls(sheet: Sheet, rule: dict, level: str, height: float, columns=()):
    segs = sheet.segs_on(rule['layers'])
    strips = pair_strips(segs, rule.get('day_min', 90), rule.get('day_max', 280), rule.get('dai_min', 200),
                         angle_tol=rule.get('lech_goc', 0.5), snap=rule.get('lam_tron', 10),
                         prefer=rule.get('uu_tien', 'thin'), merge_gap=rule.get('noi_khe', 5))
    if rule.get('layers_cua') or columns:
        blockers = [LineString([(x.ax, x.ay), (x.bx, x.by)]) for x in sheet.segs_on(rule.get('layers_cua') or ['\0'])]
        blockers += [c.polygon() for c in columns]
        strips = bridge_gaps(strips, rule.get('khe_cua_max', 3000), blockers)
    if columns and rule.get('cat_tai_cot', True):
        strips = cut_by_polygons(strips, [c.polygon() for c in columns], rule.get('dai_min', 200))
    name = rule.get('ten_loai', 'Tường {t}')
    return [Wall(s, level, height, name.format(t=s.t), sheet.path) for s in strips]


_SECTION = re.compile(r'\(\s*(\d{2,4})\s*[xX×]\s*(\d{2,4})\s*\)')


def _default_section(t: int, defaults):
    for d in defaults:
        if t <= d.get('rong_max', 1e9) and t >= d.get('rong_min', 0):
            return tuple(d['tiet_dien'])
    return (t, 450)


def find_beams(sheet: Sheet, rule: dict, level: str):
    segs = sheet.segs_on(rule['layers'])
    strips = pair_strips(segs, rule.get('rong_min', 100), rule.get('rong_max', 420), rule.get('dai_min', 400),
                         angle_tol=rule.get('lech_goc', 0.5), snap=rule.get('lam_tron', 10),
                         prefer=rule.get('uu_tien', 'thin'), merge_gap=rule.get('noi_khe', 400))
    labels = []
    for t in sheet.texts_on(rule.get('layers_nhan')):
        m = _SECTION.search(t.text)
        if m:
            labels.append((t, int(m.group(1)), int(m.group(2))))
    r = rule.get('ban_kinh_nhan', 1500)
    beams = []
    for s in strips:
        line = LineString(s.axis())
        best = None
        for t, b, h in labels:
            if abs(b - s.t) > rule.get('sai_so_rong', 40):
                continue
            d = line.distance(Point(t.x, t.y))
            if d <= r and (best is None or d < best[0]):
                best = (d, t.text, b, h)
        if best:
            beams.append(Beam(s, level, best[2], best[3], best[1].split('(')[0].strip(), sheet.path))
        else:
            b, h = _default_section(s.t, rule.get('mac_dinh', []))
            beams.append(Beam(s, level, int(b), int(h), '', sheet.path))
    return beams


def cut_beams(beams, columns, rule: dict):
    """Cắt dầm tại cột (dầm tính tới mép cột). Gọi sau find_slab, vì lưới sàn cần tim dầm liền."""
    if not columns or not rule.get('cat_tai_cot', True):
        return beams
    polys = [c.polygon() for c in columns]
    out = []
    for bm in beams:
        for piece in cut_by_polygons([bm.strip], polys, rule.get('dai_min', 400) / 4):
            out.append(Beam(piece, bm.level, bm.b, bm.h, bm.label, bm.source))
    return out


def find_voids(sheet: Sheet, layers, min_size):
    """Dấu X lớn: hai đoạn chéo cắt nhau, mỗi đoạn có hình chiếu ≥ min_size theo cả hai phương."""
    diag = [s for s in sheet.segs_on(layers)
            if abs(s.bx - s.ax) >= min_size and abs(s.by - s.ay) >= min_size]
    pts = []
    for i, a in enumerate(diag):
        la = LineString([(a.ax, a.ay), (a.bx, a.by)])
        for b in diag[i + 1:]:
            if (a.bx - a.ax) * (a.by - a.ay) * (b.bx - b.ax) * (b.by - b.ay) >= 0:
                continue  # cùng chiều dốc, không phải dấu X
            p = la.intersection(LineString([(b.ax, b.ay), (b.bx, b.by)]))
            if p.geom_type == 'Point':
                pts.append(p)
    return pts


def find_slab(beams, sheet: Sheet, rule: dict, level: str):
    """Sàn = hợp các ô lưới tim dầm, trừ ô có dấu X lớn, mở rộng biên ngoài thêm mo_rong_bien mm."""
    if not beams:
        return None
    lines = []
    for bm in beams:
        (ax, ay), (bx, by) = bm.strip.axis()
        L = math.hypot(bx - ax, by - ay)
        ext = rule.get('noi_dai_tim', 300)
        ux, uy = (bx - ax) / L, (by - ay) / L
        lines.append(LineString([(ax - ux * ext, ay - uy * ext), (bx + ux * ext, by + uy * ext)]))
    cells = list(polygonize(unary_union(lines)))
    voids = find_voids(sheet, rule.get('layers_o_trong', []), rule.get('o_trong_min', 1000))
    keep = [c for c in cells if not any(c.contains(p) for p in voids)]
    holes = [c for c in cells if any(c.contains(p) for p in voids)]
    if not keep:
        return None
    area = unary_union(keep).buffer(rule.get('mo_rong_bien', 110), join_style='mitre')
    if area.geom_type == 'MultiPolygon':
        area = max(area.geoms, key=lambda g: g.area)
    return Slab(area, level, rule.get('day', 120), sheet.path, holes)
