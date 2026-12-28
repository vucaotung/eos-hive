"""Đọc hình học thô từ DXF: đoạn thẳng, đa giác kín, đường tròn, chữ — theo layer, trong khung cắt.

Mọi tọa độ trả về theo mm của bản vẽ, đã trừ gốc (origin) của tờ. Mỗi phần tử giữ handle DXF để lần về nét gốc.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

import ezdxf
from ezdxf.math import Vec2


@dataclass(frozen=True)
class Seg:
    ax: float
    ay: float
    bx: float
    by: float
    layer: str
    handle: str

    @property
    def length(self) -> float:
        return math.hypot(self.bx - self.ax, self.by - self.ay)

    @property
    def angle(self) -> float:
        """Hướng trong [0, 180) độ."""
        return math.degrees(math.atan2(self.by - self.ay, self.bx - self.ax)) % 180.0


@dataclass(frozen=True)
class Poly:
    pts: tuple  # ((x, y), ...) không lặp điểm đầu
    layer: str
    handle: str


@dataclass(frozen=True)
class Circle:
    x: float
    y: float
    r: float
    layer: str
    handle: str


@dataclass(frozen=True)
class Text:
    x: float
    y: float
    text: str
    layer: str
    handle: str
    rot: float | None = None   # hướng chữ, [0, 180) độ; None khi tệp không ghi


@dataclass
class Sheet:
    path: str
    bbox: tuple | None = None
    segs: list = field(default_factory=list)
    polys: list = field(default_factory=list)
    circles: list = field(default_factory=list)
    texts: list = field(default_factory=list)

    def segs_on(self, layers) -> list:
        return [s for s in self.segs if _match(s.layer, layers)]

    def polys_on(self, layers) -> list:
        return [p for p in self.polys if _match(p.layer, layers)]

    def circles_on(self, layers) -> list:
        return [c for c in self.circles if _match(c.layer, layers)]

    def texts_on(self, layers=None) -> list:
        return [t for t in self.texts if layers is None or _match(t.layer, layers)]


def _match(layer: str, layers) -> bool:
    return layer in layers if layers else True


_MTEXT_CODES = re.compile(r'\\[A-Za-z][^;\\]*;|\\P|[{}]')


def _clean(txt: str) -> str:
    return _MTEXT_CODES.sub(' ', txt).strip()


def read_sheet(path: str, origin=(0.0, 0.0), bbox=None, scale: float = 1.0, text_bbox=None) -> Sheet:
    """Đọc một tờ DXF. origin: tọa độ (mm) của gốc dự án trên tờ; bbox: (x0, y0, x1, y1) sau khi trừ gốc;
    text_bbox: khung riêng cho chữ (nhãn cửa thường đặt ngoài nhà), mặc định như bbox;
    scale: hệ số đổi đơn vị tờ sang mm (tờ đã là mm thì 1)."""
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    ox, oy = origin
    sh = Sheet(path=path, bbox=tuple(bbox) if bbox else None)

    def tf(x, y):
        return ((x * scale) - ox, (y * scale) - oy)

    def inside(*pts, box=bbox):
        if box is None:
            return True
        x0, y0, x1, y1 = box
        return any(x0 <= x <= x1 and y0 <= y <= y1 for x, y in pts)

    def clip(a, b):
        """Cắt đoạn theo khung (Liang–Barsky); None nếu nằm ngoài."""
        if bbox is None:
            return (*a, *b)
        x0, y0, x1, y1 = bbox
        dx, dy = b[0] - a[0], b[1] - a[1]
        t0, t1 = 0.0, 1.0
        for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
            if p == 0:
                if q < 0:
                    return None
                continue
            r = q / p
            if p < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return None
        if (t1 - t0) * math.hypot(dx, dy) < 1.0:
            return None
        return (a[0] + t0 * dx, a[1] + t0 * dy, a[0] + t1 * dx, a[1] + t1 * dy)

    def add_path(pts, closed, layer, handle):
        if closed and len(pts) >= 3:
            if inside(*pts):
                sh.polys.append(Poly(tuple(pts), layer, handle))
            pts = pts + [pts[0]]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if math.hypot(x2 - x1, y2 - y1) < 1.0:
                continue
            c = clip((x1, y1), (x2, y2))
            if c:
                sh.segs.append(Seg(*c, layer, handle))

    for e in msp:
        t = e.dxftype()
        layer, handle = e.dxf.layer, e.dxf.handle
        if t == 'LINE':
            a, b = e.dxf.start, e.dxf.end
            add_path([tf(a.x, a.y), tf(b.x, b.y)], False, layer, handle)
        elif t == 'LWPOLYLINE':
            # bỏ qua cung (bulge): tường, dầm, cột trong hồ sơ này là đoạn thẳng
            pts = [tf(p[0], p[1]) for p in e.get_points('xy')]
            closed = bool(e.closed) or (len(pts) > 2 and Vec2(pts[0]).isclose(Vec2(pts[-1]), abs_tol=1.0))
            if closed and Vec2(pts[0]).isclose(Vec2(pts[-1]), abs_tol=1.0):
                pts = pts[:-1]
            add_path(pts, closed, layer, handle)
        elif t == 'POLYLINE' and not e.is_3d_polyline and not e.is_poly_face_mesh:
            pts = [tf(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
            add_path(pts, e.is_closed, layer, handle)
        elif t == 'CIRCLE':
            x, y = tf(e.dxf.center.x, e.dxf.center.y)
            if inside((x, y)):
                sh.circles.append(Circle(x, y, e.dxf.radius * scale, layer, handle))
        elif t in ('TEXT', 'MTEXT'):
            p = e.dxf.insert
            x, y = tf(p.x, p.y)
            txt = e.dxf.text if t == 'TEXT' else e.text
            if inside((x, y), box=text_bbox or bbox):
                sh.texts.append(Text(x, y, _clean(txt), layer, handle,
                                     round(e.dxf.rotation, 1) % 180 if e.dxf.hasattr('rotation') else None))
    if any(t.rot is not None for t in sh.texts):
        # tệp có ghi hướng chữ: chữ không có thuộc tính là chữ ngang. Không chữ nào có thì hướng đã mất khi xuất tệp.
        sh.texts = [t if t.rot is not None else replace(t, rot=0.0) for t in sh.texts]
    return sh
