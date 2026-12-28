"""Đo bóc từ tệp IFC bất kỳ (dựng bằng cad2ifc, hay xuất từ SketchUp, ETABS, OCD).

Lấy Qto_*BaseQuantities nếu có; thiếu thì tính từ hình học (IfcOpenShell). Ghi cả nguồn của từng số.
Quy ước giao nhau nằm ở bước dựng (build.py); ở đây chỉ cộng.
"""
from __future__ import annotations

import csv
from collections import defaultdict

import ifcopenshell
import ifcopenshell.geom as G
import ifcopenshell.util.element as ue
import ifcopenshell.util.shape as us

CLASSES = ('IfcColumn', 'IfcBeam', 'IfcSlab', 'IfcWall', 'IfcWallStandardCase', 'IfcFooting', 'IfcMember',
           'IfcStair', 'IfcRoof', 'IfcDoor', 'IfcWindow', 'IfcPile', 'IfcCovering', 'IfcRailing', 'IfcPlate')
VN = {'IfcColumn': 'Cột', 'IfcBeam': 'Dầm', 'IfcSlab': 'Sàn', 'IfcWall': 'Tường', 'IfcWallStandardCase': 'Tường',
      'IfcFooting': 'Móng', 'IfcMember': 'Thanh', 'IfcStair': 'Cầu thang', 'IfcRoof': 'Mái', 'IfcDoor': 'Cửa đi',
      'IfcWindow': 'Cửa sổ', 'IfcPile': 'Cọc', 'IfcCovering': 'Hoàn thiện', 'IfcRailing': 'Lan can', 'IfcPlate': 'Tấm'}


def _qto(e):
    out = {}
    for name, props in ue.get_psets(e, qtos_only=True).items():
        for k, v in props.items():
            if k != 'id' and isinstance(v, (int, float)):
                out[k] = float(v)
    return out


def elements(path):
    """Mỗi phần tử: lớp, loại, tầng, tag, dài, diện tích, thể tích, nguồn số."""
    f = ifcopenshell.open(path)
    settings = G.settings()
    settings.set('use-world-coords', True)
    rows = []
    for cls in CLASSES:
        for e in f.by_type(cls, include_subtypes=False):
            q = _qto(e)
            t = ue.get_type(e)
            st = ue.get_container(e)
            vol = q.get('NetVolume', q.get('GrossVolume'))
            src = 'Qto'
            if vol is None and e.Representation is not None:
                try:
                    vol = us.get_volume(G.create_shape(settings, e).geometry)
                    src = 'hình học'
                except Exception:
                    vol, src = None, 'không đọc được hình học'
            area = q.get('NetArea', q.get('NetSideArea', q.get('GrossArea', q.get('NetFootprintArea', q.get('Area')))))
            rows.append({
                'lop': cls, 'cau_kien': VN.get(cls, cls), 'loai': (t.Name if t else e.Name) or '',
                'tang': st.Name if st else '', 'tag': e.Tag or '', 'global_id': e.GlobalId,
                'dai_m': q.get('Length'), 'dien_tich_m2': area, 'the_tich_m3': vol, 'nguon_so': src,
            })
    return rows


def summary(rows):
    agg = defaultdict(lambda: {'so_luong': 0, 'dai_m': 0.0, 'dien_tich_m2': 0.0, 'the_tich_m3': 0.0})
    for r in rows:
        a = agg[(r['tang'], r['cau_kien'], r['loai'])]
        a['so_luong'] += 1
        for k in ('dai_m', 'dien_tich_m2', 'the_tich_m3'):
            a[k] += r[k] or 0.0
    return [{'tang': k[0], 'cau_kien': k[1], 'loai': k[2], **v} for k, v in sorted(agg.items())]


def write_csv(rows, path):
    if not rows:
        return path
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()})
    return path


def markdown(summ):
    lines = ['| Tầng | Cấu kiện | Loại | SL | Dài (m) | Diện tích (m²) | Thể tích (m³) |', '|---|---|---|---:|---:|---:|---:|']
    tot = defaultdict(float)
    for r in summ:
        lines.append(f"| {r['tang']} | {r['cau_kien']} | {r['loai']} | {r['so_luong']} | {r['dai_m']:.2f} | "
                     f"{r['dien_tich_m2']:.2f} | {r['the_tich_m3']:.3f} |")
        tot[r['cau_kien']] += r['the_tich_m3']
    lines.append('')
    lines.append('Tổng thể tích theo cấu kiện: ' + ', '.join(f'{k} {v:.2f} m³' for k, v in sorted(tot.items())))
    return '\n'.join(lines)
