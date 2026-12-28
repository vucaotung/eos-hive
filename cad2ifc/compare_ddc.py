"""So mô hình dựng bằng cad2ifc với mô hình OCD (.ddc, SQLite) đã dựng tay: số lượng, chiều dài, vị trí cột."""
from __future__ import annotations

import math
import sqlite3
from collections import Counter, defaultdict


def read_ddc(path):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    lv = dict(c.execute('select id, name from level'))
    out = {'walls': defaultdict(lambda: [0, 0.0]), 'cols': defaultdict(list), 'beams': defaultdict(lambda: [0, 0.0]),
           'slab_area': {}, 'openings': c.execute('select count(*) from opening').fetchone()[0]}
    for l, ax, ay, bx, by, name in c.execute(
            'select w.level, ax, ay, bx, by, t.name from wall w join wall_type t on t.id = w.wtype'):
        k = (lv[l], name)
        out['walls'][k][0] += 1
        out['walls'][k][1] += math.hypot(bx - ax, by - ay)
    for l, x, y, name in c.execute('select c.level, x, y, m.name from col c join member_type m on m.id = c.mtype'):
        out['cols'][lv[l]].append((x, y, name))
    for l, ax, ay, bx, by in c.execute('select level, ax, ay, bx, by from beam'):
        out['beams'][lv[l]][0] += 1
        out['beams'][lv[l]][1] += math.hypot(bx - ax, by - ay)
    for l, a in c.execute('select s.level, q.area from slab s join slab_qty q on q.slab = s.id'):
        out['slab_area'][lv[l]] = out['slab_area'].get(lv[l], 0) + a
    return out


def compare(model, ddc_path, tol_mm=60):
    d = read_ddc(ddc_path)
    rep = []
    rep.append('## Cột: ghép theo vị trí (sai lệch ≤ %d mm)\n' % tol_mm)
    rep.append('| Tầng | cad2ifc | OCD | Khớp vị trí | Chỉ có ở cad2ifc | Chỉ có ở OCD |')
    rep.append('|---|---:|---:|---:|---|---|')
    levels = sorted({c.level for c in model.columns} | set(d['cols']))
    for lv in levels:
        mine = [c for c in model.columns if c.level == lv]
        theirs = d['cols'].get(lv, [])
        used, matched = set(), 0
        only_mine = []
        for c in mine:
            j = next((i for i, (x, y, _) in enumerate(theirs)
                      if i not in used and math.hypot(x * 1000 - c.x, y * 1000 - c.y) <= tol_mm), None)
            if j is None:
                only_mine.append(f'{c.label or c.type_name} ({c.x / 1000:.2f}, {c.y / 1000:.2f})')
            else:
                used.add(j)
                matched += 1
        only_theirs = [f'{n} ({x:.2f}, {y:.2f})' for i, (x, y, n) in enumerate(theirs) if i not in used]
        rep.append(f'| {lv} | {len(mine)} | {len(theirs)} | {matched} | {"; ".join(only_mine) or "–"} | '
                   f'{"; ".join(only_theirs) or "–"} |')
    rep.append('\n## Tường: chiều dài theo bề dày (m)\n')
    rep.append('Lưu ý: cad2ifc cắt tường tại mép cột; OCD dựng tường chạy qua cột.\n')
    rep.append('| Tầng | Loại | cad2ifc SL | cad2ifc dài (cắt tại cột) | cad2ifc dài (chưa cắt) | OCD SL | OCD dài |')
    rep.append('|---|---|---:|---:|---:|---:|---:|')
    mine = defaultdict(lambda: [0, 0.0])
    raw = defaultdict(float)
    for w in model.walls:
        mine[(w.level, w.type_name)][0] += 1
        mine[(w.level, w.type_name)][1] += w.strip.length / 1000
    for w in model.raw.get('walls', []):
        raw[(w.level, w.type_name)] += w.strip.length / 1000
    for k in sorted(set(mine) | set(d['walls'])):
        a, b = mine.get(k, [0, 0.0]), d['walls'].get(k, [0, 0.0])
        rep.append(f'| {k[0]} | {k[1]} | {a[0]} | {a[1]:.2f} | {raw.get(k, 0):.2f} | {b[0]} | {b[1]:.2f} |')
    rep.append('\n## Dầm, sàn\n')
    rep.append('Lưu ý: cad2ifc cắt dầm tại mép cột và dầm phương X tại mép dầm phương Y; OCD dựng dầm tim–tim qua cột.\n')
    rep.append('| Tầng | cad2ifc dầm SL | cad2ifc dầm dài (đã cắt, m) | cad2ifc dầm dài (chưa cắt, m) | OCD dầm SL | OCD dầm dài (m) | cad2ifc sàn (m²) | OCD sàn (m²) |')
    rep.append('|---|---:|---:|---:|---:|---:|---:|---:|')
    for lv in sorted({b.level for b in model.beams} | set(d['beams'])):
        mb = [b for b in model.beams if b.level == lv]
        ms = sum(s.polygon.area for s in model.slabs if s.level == lv) / 1e6
        ob = d['beams'].get(lv, [0, 0.0])
        rb = sum(b.strip.length for b in model.raw.get('beams', []) if b.level == lv) / 1000
        rep.append(f'| {lv} | {len(mb)} | {sum(b.strip.length for b in mb) / 1000:.2f} | {rb:.2f} | {ob[0]} | {ob[1]:.2f} | '
                   f'{ms:.2f} | {d["slab_area"].get(lv, 0):.2f} |')
    rep.append(f'\nCửa trong OCD: {d["openings"]} (cad2ifc giai đoạn 1 chưa dựng cửa).')
    return '\n'.join(rep)
