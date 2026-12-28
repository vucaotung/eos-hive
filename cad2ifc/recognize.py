"""Nhận dạng cấu kiện từ hình học DXF bằng luật cố định (không đoán bằng ảnh).

- Tường, dầm: dải giữa hai nét song song, khoảng cách trong [min, max], không có nét cùng hướng nằm giữa.
- Cột: đa giác kín hình chữ nhật (hoặc đường tròn) trên layer cột, cạnh trong [min, max]. Cột có dấu X là cột tầng
  dưới dừng lại ở tầng này (bo_dau_x), không dựng tiếp.
- Dầm: bỏ nét của khung ghi chú sàn (đa giác kín có chữ "S", "120"… bên trong).
- Sàn: các ô khép kín của lưới tim dầm, trừ ô có dấu X lớn (lỗ thang, thông tầng), mở rộng biên.
Mọi kết quả giữ handle DXF gốc để lần lại.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon, box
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
class Opening:
    """Ô cửa: đoạn [s, e] (mm) dọc theo tường chủ, hoặc dải đứng riêng khi cửa kín giữa hai cột."""
    strip: Strip       # vị trí trên mặt bằng, bề dày = tường chủ
    level: str
    label: str         # '' khi bản vẽ không ghi ký hiệu
    width: float       # m
    height: float      # m
    sill: float        # m, tính từ chân tường
    source: str
    assumed: bool = False   # chiều cao lấy từ gia_dinh, không có trên bản vẽ

    @property
    def is_door(self) -> bool:
        return self.label.startswith('D') or not self.label


@dataclass
class Wall:
    strip: Strip
    level: str
    height: float      # m, chiều cao lớn nhất tính từ chân
    type_name: str
    source: str
    t_drawn: int = 0   # mm, khoảng cách hai nét trên bản vẽ (có thể gồm trát)
    base: float = 0.0  # m, chân tường so với cao độ tầng
    top: list = field(default_factory=list)       # [(u0, u1, z)] đỉnh theo đoạn, z (m) so với chân; rỗng = phẳng
    openings: list = field(default_factory=list)
    flag: str = ''     # điều cần kỹ sư xác nhận

    def elevation(self) -> Polygon:
        """Mặt đứng tường (m): x dọc tường từ đầu s, y từ chân; chưa trừ cửa."""
        if not self.top:
            return box(0, 0, self.strip.length / 1000.0, self.height)
        return unary_union([box((a - self.strip.s) / 1000.0, 0, (b - self.strip.s) / 1000.0, z) for a, b, z in self.top])

    def opening_shapes(self):
        el = self.elevation()
        out = []
        for o in self.openings:
            a = (o.strip.s - self.strip.s) / 1000.0
            out.append(box(a, o.sill, a + o.width, o.sill + o.height).intersection(el))
        return out

    def net_area(self) -> float:
        return self.elevation().difference(unary_union(self.opening_shapes())).area if self.openings else self.elevation().area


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
    base: float = 0.0  # m, chân cột so với cao độ tầng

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


def _crossed(poly: Polygon, segs) -> bool:
    """Đa giác có dấu X: hai đoạn chéo khác chiều dốc, nằm gọn trong đa giác, dài ≥ 0,8 đường chéo."""
    x0, y0, x1, y1 = poly.bounds
    diag = math.hypot(x1 - x0, y1 - y0)
    zone = poly.buffer(10)
    signs = set()
    for s in segs:
        dx, dy = s.bx - s.ax, s.by - s.ay
        if abs(dx) < 20 or abs(dy) < 20 or s.length < 0.8 * diag:
            continue
        if x0 - 10 <= min(s.ax, s.bx) and max(s.ax, s.bx) <= x1 + 10 and zone.contains(LineString([(s.ax, s.ay), (s.bx, s.by)])):
            signs.add(dx * dy > 0)
    return len(signs) == 2


def find_columns(sheet: Sheet, rule: dict, level: str, height: float, stopped=None):
    """stopped: danh sách nhận các cột bị loại vì có dấu X (để báo cáo)."""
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
    cols = [c for c in cols if sheet.bbox is None or box(*sheet.bbox).contains(Point(c.x, c.y))]
    if rule.get('bo_dau_x', True):
        segs = sheet.segs_on(layers)
        crossed = [c for c in cols if _crossed(c.polygon(), segs)]
        cols = [c for c in cols if c not in crossed]
        if stopped is not None:
            stopped.extend(c for i, c in enumerate(crossed)
                           if not any(math.hypot(c.x - d.x, c.y - d.y) < 60 for d in crossed[:i]))
    # bỏ trùng: cùng một cột vẽ hai lần, hoặc hình nhỏ nằm quá nửa trong hình lớn (giữ hình lớn)
    uniq = []
    for c in sorted(cols, key=lambda c: -c.polygon().area):
        pg = c.polygon()
        if not any(pg.intersection(d.polygon()).area > 0.5 * pg.area for d in uniq):
            uniq.append(c)
    labels = [t for t in sheet.texts_on(rule.get('layers_nhan')) if label_re.search(t.text)]
    for c in uniq:
        near = min(labels, key=lambda t: math.hypot(t.x - c.x, t.y - c.y), default=None)
        if near and math.hypot(near.x - c.x, near.y - c.y) <= label_r:
            c.label = near.text
    return uniq


def bridge_gaps(strips, max_gap, blockers, openings=(), gaps=None):
    """Nối hai dải thẳng hàng, cùng bề rộng, cách nhau ≤ max_gap khi khe có cửa hoặc cột (blockers: hình shapely).
    Theo quy ước đo bóc, tường mẹ lấy cả mặt phẳng qua ô mở; ô cửa trừ riêng.
    openings: các ô cửa đã biết bề rộng (Strip); khe trùng ô cửa thì nối dù rộng hơn max_gap.
    gaps: danh sách nhận (Strip khe, có nét cửa) để dựng ô mở. Không nối khi khe đã có tường khác cùng phương."""
    from shapely.strtree import STRtree
    tree = STRtree(blockers) if blockers else None
    strips = sorted(strips, key=lambda w: (round(w.angle, 1), round(w.c), w.t, w.s))
    out = []
    for w in strips:
        m = out[-1] if out else None
        if m and abs(m.angle - w.angle) < 0.6 and abs(m.c - w.c) < 2 and m.t == w.t and 0 < w.s - m.e:
            gs = Strip(m.angle, m.lo, m.hi, m.e, w.s, (), m.t)
            gap = gs.polygon()
            known = any(gap.intersection(o.polygon()).area > 0.8 * o.polygon().intersection(gap.buffer(50)).area > 0
                        and abs(o.length - gs.length) < 120 for o in openings)
            other = any(p is not m and p is not w and abs((p.angle - m.angle + 90) % 180 - 90) < 0.6
                        and gap.intersection(p.polygon()).area > 0.3 * min(gap.area, p.polygon().area) for p in strips)
            hit = tree is not None and gs.length <= max_gap and len(tree.query(gap, predicate='intersects'))
            if (known or hit) and not other:
                if gaps is not None:
                    gaps.append(gs)
                out[-1] = Strip(m.angle, m.lo, m.hi, m.s, max(m.e, w.e),
                                tuple(sorted(set(m.handles) | set(w.handles))), m.t)
                continue
        out.append(w)
    return out


def _u_range(poly: Polygon, angle: float):
    us = [_frame(angle, x, y)[0] for x, y in poly.exterior.coords]
    return min(us), max(us)


_SIZE = re.compile(r'^(\d{3,4})\s*[xX×]\s*(\d{3,4})$')


def find_openings(sheet: Sheet, rule: dict, level: str):
    """Ô cửa từ nhãn (ký hiệu, 'rộng x cao', 'Bệ … n') và nét cửa. Vị trí: hai đầu nét cửa cách nhau đúng bề rộng ghi,
    gần nhãn nhất. Trả về (ô cửa, nhãn không định vị được)."""
    layers = rule.get('layers', [])
    label_re = re.compile(rule.get('nhan', r'^(D|W|VK)\d'))
    sizes = [(t, _SIZE.match(t.text)) for t in sheet.texts]
    sizes = [(t, int(m.group(1)), int(m.group(2))) for t, m in sizes if m]
    sills = [(t, re.search(r'(\d{2,4})', t.text)) for t in sheet.texts if t.text.startswith(rule.get('nhan_be', 'Bệ'))]
    r = rule.get('ban_kinh_nhan', 1100)
    tol = rule.get('sai_so_rong', 12)
    segs = [s for s in sheet.segs if s.layer in layers]
    pts = sorted({(round(p[0], 1), round(p[1], 1)) for s in segs for p in ((s.ax, s.ay), (s.bx, s.by))})
    found, lost = [], []
    for lab in (t for t in sheet.texts if label_re.search(t.text)):
        near = min(sizes, key=lambda q: math.hypot(q[0].x - lab.x, q[0].y - lab.y), default=None)
        if near is None or math.hypot(near[0].x - lab.x, near[0].y - lab.y) > r:
            lost.append(lab)
            continue
        t, w, h = near
        # bệ: dòng chữ dưới kích thước, cùng cụm nhãn
        sill = min(((math.hypot(q.x - t.x, q.y - t.y), int(m.group(1))) for q, m in sills
                    if m and abs(q.x - t.x) < 300 and 0 < t.y - q.y < 700), default=(0, 0))[1]
        reach = w / 2 + rule.get('ban_kinh_tim', 2600)
        cand = [p for p in pts if math.hypot(p[0] - lab.x, p[1] - lab.y) < reach]
        options = []
        for ang in (0.0, 90.0):
            runs = [(*sorted((_frame(ang, x.ax, x.ay)[0], _frame(ang, x.bx, x.by)[0])), _frame(ang, x.ax, x.ay)[1])
                    for x in segs if abs((x.angle - ang + 90) % 180 - 90) < 1]
            q = [_frame(ang, *p) for p in cand]
            lu, lv = _frame(ang, lab.x, lab.y)
            for u1, v1 in q:
                for u2, v2 in q:
                    if abs(u2 - u1 - w) <= tol and abs(v1 - v2) <= 260:
                        vm = (v1 + v2) / 2
                        # nét cửa phải chạy gần suốt bề rộng, để không ghép mép của hai cửa cạnh nhau
                        rest = [(u1, u2)]
                        for a, b, v in runs:
                            if abs(v - vm) <= 200:
                                rest = _subtract(rest, (a, b))
                        if sum(b - a for a, b in rest) > 0.1 * w:
                            continue
                        d = math.hypot((u1 + u2) / 2 - lu, vm - lv)
                        options.append(((round(d / 50), -abs(v1 - v2)), Strip(ang, min(v1, v2), max(v1, v2), u1, u2)))
        options.sort(key=lambda q: q[0])
        found.append((lab, w, h, sill, options))
    # nhãn chắc nhất chọn trước; hai nhãn không dùng chung một ô
    out = []
    for lab, w, h, sill, options in sorted(found, key=lambda q: q[4][0][0] if q[4] else (1e9, 0)):
        st = next((s for _, s in options if not any(s.polygon().buffer(120).intersection(o.strip.polygon().buffer(1)).length
                                                    > 0.4 * w for o in out)), None)
        if st is None:
            lost.append(lab)
        else:
            out.append(Opening(st, level, lab.text, w / 1000.0, h / 1000.0, sill / 1000.0, sheet.path))
    return out, lost


def join_ends(strips, raw, tol=40):
    """Chỉnh đầu tường sau khi đổi bề dày: đầu chạm tường ngang (chữ T) dừng ở mặt xây của tường đó; góc chữ L thì
    tường dày hơn (bằng nhau thì tường phương đứng) đi suốt, tường kia dừng ở mặt xây. raw: dải theo nét bản vẽ."""
    out = []
    for i, w in enumerate(strips):
        s, e = w.s, w.e
        for j, o in enumerate(strips):
            da = (o.angle - w.angle) % 180
            if i == j or not 45 < da < 135:
                continue
            # giao hai tim trong hệ của từng tường
            (ax, ay), (bx, by) = o.axis()
            u1, v1 = _frame(w.angle, ax, ay)
            u2, v2 = _frame(w.angle, bx, by)
            if abs(v2 - v1) < 1e-6:
                continue
            ux = u1 + (u2 - u1) * (w.c - v1) / (v2 - v1)
            x, y = w.to_xy(ux, w.c)
            uo = _frame(o.angle, x, y)[0]
            half_w, half_o = raw[i].t / 2, raw[j].t / 2
            if not o.s - half_w - tol <= uo <= o.e + half_w + tol:
                continue
            corner = uo < o.s + half_w + tol or uo > o.e - half_w - tol
            lead = corner and (w.t, 45 < w.angle < 135) > (o.t, 45 < o.angle < 135)
            for end in ('s', 'e'):
                pos = w.s if end == 's' else w.e
                if abs(pos - ux) > half_o + tol:
                    continue
                away = 1 if end == 's' else -1          # hướng từ giao điểm vào thân tường
                new = ux - away * o.t / 2 if lead else ux + away * o.t / 2
                if end == 's':
                    s = new
                else:
                    e = new
        out.append(Strip(w.angle, w.lo, w.hi, s, e, w.handles, w.t) if e - s > 1 else w)
    return out


def merge_overlaps(items):
    """items: [(dải, bề dày trên bản vẽ)]. Hai đoạn thẳng hàng, cùng bề dày, chạm hoặc chồng nhau thành một tường;
    phần chồng còn lại giữa hai tường khác nhau thì tường ngắn nhường tường dài."""
    items = sorted(items, key=lambda q: (round(q[0].angle, 1), round(q[0].c), q[0].t, q[0].s))
    out = []
    for w, d in items:
        m = out[-1][0] if out else None
        if m and abs(m.angle - w.angle) < 0.6 and abs(m.c - w.c) < 2 and m.t == w.t and w.s <= m.e + 1:
            out[-1] = (Strip(m.angle, m.lo, m.hi, m.s, max(m.e, w.e), tuple(sorted(set(m.handles) | set(w.handles))), m.t),
                       out[-1][1])
        else:
            out.append((w, d))
    keep = []
    for w, d in sorted(out, key=lambda q: -q[0].length):
        hit = [k.polygon() for k, _ in keep if k.polygon().intersection(w.polygon()).area > 1500]
        keep += [(s, d) for s in (cut_by_polygons([w], hit, 50, cover=0.05) if hit else [w])]
    return keep


def masonry_thickness(t: int, table) -> int:
    """Bề dày xây ứng với khoảng cách hai nét trên bản vẽ; ngoài bảng thì giữ nguyên."""
    for k, v in (table or {}).items():
        if int(k) == t:
            return int(v)
    return t


def find_walls(sheet: Sheet, rule: dict, level: str, height: float, columns=(), openings=(), gaps=None):
    segs = sheet.segs_on(rule['layers'])
    strips = pair_strips(segs, rule.get('day_min', 90), rule.get('day_max', 280), rule.get('dai_min', 200),
                         angle_tol=rule.get('lech_goc', 0.5), snap=rule.get('lam_tron', 10),
                         prefer=rule.get('uu_tien', 'thin'), merge_gap=rule.get('noi_khe', 5))
    if rule.get('layers_cua') or columns:
        blockers = [LineString([(x.ax, x.ay), (x.bx, x.by)]) for x in sheet.segs_on(rule.get('layers_cua') or ['\0'])]
        blockers += [c.polygon() for c in columns]
        strips = bridge_gaps(strips, rule.get('khe_cua_max', 3000), blockers, [o.strip for o in openings], gaps)
    raw = strips
    table = rule.get('be_day_xay')
    if table:
        thin = []
        for s in strips:
            t = masonry_thickness(s.t, table)
            thin.append(Strip(s.angle, s.c - t / 2, s.c + t / 2, s.s, s.e, s.handles, t))
        strips = join_ends(thin, raw)
    pairs = [(s, r.t) for s, r in zip(strips, raw)]
    if table:
        pairs = merge_overlaps(pairs)
    if columns and rule.get('cat_tai_cot', True):
        polys = [c.polygon() for c in columns]
        pairs = [(s, d) for w, d in pairs for s in cut_by_polygons([w], polys, rule.get('dai_min', 200),
                                                                   cover=rule.get('phu_cot', 0.5))]
    name = rule.get('ten_loai', 'Tường {t}')
    return [Wall(s, level, height, name.format(t=s.t), sheet.path, d) for s, d in pairs]


_SECTION = re.compile(r'\(\s*(\d{2,4})\s*[xX×]\s*(\d{2,4})\s*\)')


def _default_section(t: int, defaults):
    for d in defaults:
        if t <= d.get('rong_max', 1e9) and t >= d.get('rong_min', 0):
            return tuple(d['tiet_dien'])
    return (t, 450)


def note_boxes(sheet: Sheet, layers, text_re=r'^(S|\d{2,3})$'):
    """Khung ghi chú sàn: đa giác kín 4 đỉnh trên layer dầm có chữ 'S', '120'… nằm trong. Trả về các vùng;
    nét nằm gọn trong vùng (cạnh khung, vạch chia) không phải mép dầm."""
    rx = re.compile(text_re)
    notes = [Point(t.x, t.y) for t in sheet.texts if rx.match(t.text)]
    out = []
    for p in sheet.polys_on(layers):
        if len(p.pts) == 4 and Polygon(p.pts).area < 4e6:
            pg = Polygon(p.pts)
            if any(pg.contains(n) for n in notes):
                out.append(pg.buffer(5))
    return out


def section_labels(sheet: Sheet, rule: dict):
    out = []
    for t in sheet.texts_on(rule.get('layers_nhan')):
        m = _SECTION.search(t.text)
        if m:
            out.append((t, int(m.group(1)), int(m.group(2))))
    return out


def _along(text, angle: float, tol=10) -> bool:
    """Chữ nhãn dầm viết dọc theo dầm; nhãn khác hướng là của dầm khác. Hướng không rõ thì không loại."""
    return text.rot is None or abs((text.rot - angle + 90) % 180 - 90) <= tol


def relabel_spans(beams, sheet: Sheet, rule: dict):
    """Các dầm thẳng hàng bị nối thành một dải trước khi cắt nhịp, nên một tên có thể gán nhầm cho nhịp khác. Sau khi
    cắt, mỗi nhãn thuộc về nhịp gần nó nhất (cùng bề rộng, nhãn nằm trong phạm vi nhịp); nhịp không có nhãn giữ tên cũ."""
    r = rule.get('ban_kinh_nhan', 1500)
    tol = rule.get('sai_so_rong', 40)
    pick = {}                                  # số thứ tự nhịp → (khoảng cách, b, h, tên)
    for t, b, h in section_labels(sheet, rule):
        best = None
        for i, bm in enumerate(beams):
            u, _ = _frame(bm.strip.angle, t.x, t.y)
            if abs(b - bm.strip.t) > tol or not _along(t, bm.strip.angle) or not bm.strip.s - 200 <= u <= bm.strip.e + 200:
                continue
            d = LineString(bm.strip.axis()).distance(Point(t.x, t.y))
            if d <= r and (best is None or d < best[0]):
                best = (d, i)
        if best and (best[1] not in pick or best[0] < pick[best[1]][0]):
            pick[best[1]] = (best[0], b, h, t.text.split('(')[0].strip())
    for i, (_, b, h, name) in pick.items():
        beams[i].b, beams[i].h, beams[i].label = b, h, name
    return beams


def find_beams(sheet: Sheet, rule: dict, level: str):
    zones = note_boxes(sheet, rule['layers']) if rule.get('bo_khung_ghi_chu', True) else []
    segs = [s for s in sheet.segs_on(rule['layers'])
            if not any(z.contains(LineString([(s.ax, s.ay), (s.bx, s.by)])) for z in zones)]
    strips = pair_strips(segs, rule.get('rong_min', 100), rule.get('rong_max', 420), rule.get('dai_min', 400),
                         angle_tol=rule.get('lech_goc', 0.5), snap=rule.get('lam_tron', 10),
                         prefer=rule.get('uu_tien', 'thin'), merge_gap=rule.get('noi_khe', 400))
    labels = section_labels(sheet, rule)
    r = rule.get('ban_kinh_nhan', 1500)
    beams = []
    for s in strips:
        line = LineString(s.axis())
        best = None
        for t, b, h in labels:
            if abs(b - s.t) > rule.get('sai_so_rong', 40) or not _along(t, s.angle):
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
