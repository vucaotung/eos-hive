"""Dòng lệnh cad2ifc.

  python -m cad2ifc dung  <ho-so.yaml> [--nguon THƯ_MỤC] [--ra THƯ_MỤC] [--ddc mo-hinh.ddc]
      đọc DXF theo hồ sơ → IFC + ảnh chồng nền từng tờ + ảnh 3D + bảng khối lượng + báo cáo kiểm
  python -m cad2ifc boc   <mo-hinh.ifc> [--ra THƯ_MỤC]
      đo bóc từ IFC bất kỳ (SketchUp, ETABS, OCD…) → CSV chi tiết + bảng tổng hợp Markdown
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__, build, qto


def _dung(a):
    p = build.load_profile(a.ho_so)
    out = a.ra or os.path.join(os.getcwd(), 'cad2ifc-' + p.get('ma_du_an', 'du-an'))
    os.makedirs(out, exist_ok=True)
    m = build.recognize(p, a.nguon)
    warns = build.checks(m)
    code = p.get('ma_du_an', 'mo-hinh')
    ifc = build.write_ifc(m, os.path.join(out, f'{p.get("ten_tep", code)}.ifc'))
    from . import overlay, render3d
    for spec in p['to']:
        sh = m.sheets[spec['tep']]
        lv = spec['tang']
        overlay.render(os.path.join(out, f'chong-{os.path.splitext(spec["tep"])[0]}.png'), [sh],
                       walls=[w for w in m.walls if w.source == sh.path],
                       columns=[c for c in m.columns if c.source == sh.path],
                       beams=[b for b in m.beams if b.source == sh.path],
                       slabs=[s for s in m.slabs if s.source == sh.path],
                       bbox=p.get('khung'), title=f'{spec["tep"]} · {lv}')
    render3d.render(ifc, os.path.join(out, f'{code}-3d.png'), title=p['du_an'])
    rows = qto.elements(ifc)
    qto.write_csv(rows, os.path.join(out, 'khoi-luong-chi-tiet.csv'))
    summ = qto.summary(rows)
    report = [f'# Kiểm mô hình {p["du_an"]}', '', f'cad2ifc {__version__}. Tệp: {os.path.basename(ifc)}.', '',
              f'Cột {len(m.columns)}, tường {len(m.walls)}, dầm {len(m.beams)}, sàn {len(m.slabs)}, '
              f'cửa {len(m.openings)} ({sum(not o.label for o in m.openings)} cửa không có nhãn). '
              f'Bỏ {len(m.stopped)} cột có dấu X (cột tầng dưới dừng lại).', '',
              '## Giả định đang dùng (sửa ở mục gia_dinh của hồ sơ)', ''] + \
             [f'- {k}: {v["gia_tri"]}. Nguồn: {v.get("nguon", "")}. Trạng thái: {v.get("trang_thai", "chờ kỹ sư xác nhận")}.'
              for k, v in (p.get('gia_dinh') or {}).items()] + ['',
              '## Cảnh báo', ''] + ([f'- {w}' for w in warns + m.notes] or ['- Không có.']) + \
             ['', '## Khối lượng từ IFC', '', qto.markdown(summ)]
    if a.ddc:
        from .compare_ddc import compare
        report += ['', '# Đối chiếu với mô hình OCD', '', compare(m, a.ddc)]
    with open(os.path.join(out, 'BAO-CAO.md'), 'w', encoding='utf8') as fh:
        fh.write('\n'.join(report) + '\n')
    print(json.dumps({'ifc': ifc, 'thu_muc': out, 'cot': len(m.columns), 'tuong': len(m.walls),
                      'dam': len(m.beams), 'san': len(m.slabs), 'canh_bao': len(warns) + len(m.notes)},
                     ensure_ascii=False))
    return 0


def _boc(a):
    out = a.ra or os.path.dirname(os.path.abspath(a.ifc))
    os.makedirs(out, exist_ok=True)
    rows = qto.elements(a.ifc)
    base = os.path.splitext(os.path.basename(a.ifc))[0]
    qto.write_csv(rows, os.path.join(out, f'{base}-khoi-luong.csv'))
    md = qto.markdown(qto.summary(rows))
    with open(os.path.join(out, f'{base}-khoi-luong.md'), 'w', encoding='utf8') as fh:
        fh.write(md + '\n')
    print(md)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cad2ifc', description='Dựng IFC từ DXF và đo bóc từ IFC')
    ap.add_argument('--version', action='version', version=__version__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('dung', help='dựng IFC từ DXF theo hồ sơ YAML')
    d.add_argument('ho_so')
    d.add_argument('--nguon', help='thư mục chứa DXF (mặc định: thu_muc trong hồ sơ)')
    d.add_argument('--ra', help='thư mục kết quả')
    d.add_argument('--ddc', help='mô hình OCD (.ddc) để đối chiếu')
    d.set_defaults(fn=_dung)
    b = sub.add_parser('boc', help='đo bóc từ IFC')
    b.add_argument('ifc')
    b.add_argument('--ra')
    b.set_defaults(fn=_boc)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == '__main__':
    sys.exit(main())
