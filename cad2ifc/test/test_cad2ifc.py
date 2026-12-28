"""Kiểm thử cad2ifc trên bản vẽ dựng giả (không cần hồ sơ thật).
Chạy: python -m unittest discover -s cad2ifc/test -t ."""
import math
import os
import tempfile
import unittest

import ezdxf
import yaml

from cad2ifc import build, qto
from cad2ifc.dxfgeo import read_sheet
from cad2ifc.recognize import pair_strips


def _kt(path):
    """Tường 250 bao quanh 8×6 m, một cửa 900 ở cạnh dưới, một tường 140 ngăn giữa, một tường xiên 30°."""
    d = ezdxf.new(); m = d.modelspace()
    W = {'layer': 'WALL'}
    # cạnh dưới có ô cửa x 3000–3900
    for a, b in (((0, 0), (3000, 0)), ((3900, 0), (8000, 0)), ((250, 250), (3000, 250)), ((3900, 250), (7750, 250))):
        m.add_line(a, b, dxfattribs=W)
    m.add_line((3000, 0), (3000, 250), dxfattribs={'layer': 'DOOR'})
    m.add_arc((3000, 250), 900, 0, 90, dxfattribs={'layer': 'DOOR'})
    m.add_line((0, 6000), (8000, 6000), dxfattribs=W); m.add_line((250, 5750), (7750, 5750), dxfattribs=W)
    m.add_line((0, 0), (0, 6000), dxfattribs=W); m.add_line((250, 250), (250, 5750), dxfattribs=W)
    m.add_line((8000, 0), (8000, 6000), dxfattribs=W); m.add_line((7750, 250), (7750, 5750), dxfattribs=W)
    m.add_line((4000, 250), (4000, 5750), dxfattribs=W); m.add_line((4140, 250), (4140, 5750), dxfattribs=W)
    # tường xiên 30°, dày 200, dài 3 m, đặt ngoài nhà
    a = math.radians(30); ux, uy = math.cos(a), math.sin(a); nx, ny = -uy, ux
    for off in (0, 200):
        m.add_line((10000 + nx * off, 1000 + ny * off), (10000 + nx * off + ux * 3000, 1000 + ny * off + uy * 3000),
                   dxfattribs=W)
    d.saveas(path)


def _kc(path):
    """Cột 220×220 ở 4 góc; dầm 220×450 bao quanh (cặp nét), nhãn; dấu X lỗ thang ô 1×1 m (không đủ lớn)."""
    d = ezdxf.new(); m = d.modelspace()
    for x, y in ((0, 0), (8000, 0), (0, 6000), (8000, 6000)):
        m.add_lwpolyline([(x - 110, y - 110), (x + 110, y - 110), (x + 110, y + 110), (x - 110, y + 110)], close=True,
                         dxfattribs={'layer': 'COT'})
        m.add_text('C1', dxfattribs={'layer': 'TXT', 'insert': (x + 200, y + 200)})
    B = {'layer': 'DAM'}
    for y in (0, 6000):
        m.add_line((0, y - 110), (8000, y - 110), dxfattribs=B); m.add_line((0, y + 110), (8000, y + 110), dxfattribs=B)
    for x in (0, 8000):
        m.add_line((x - 110, 0), (x - 110, 6000), dxfattribs=B); m.add_line((x + 110, 0), (x + 110, 6000), dxfattribs=B)
    m.add_text('D1(220X450)', dxfattribs={'layer': 'TXT', 'insert': (3000, 300)})
    d.saveas(path)


PROFILE = {
    'du_an': 'Nhà thử', 'ma_du_an': 'nha-thu', 'don_vi': 'mm',
    'tang': [{'ten': 'T1', 'cao_do': 0.0}, {'ten': 'T2', 'cao_do': 3.6}],
    'to': [{'tep': 'kc.dxf', 'tang': 'T1', 'lay': ['cot']}, {'tep': 'kt.dxf', 'tang': 'T1', 'lay': ['tuong']},
           {'tep': 'kc.dxf', 'tang': 'T2', 'lay': ['dam', 'san']}],
    'quy_tac': {
        'tuong': {'layers': ['WALL'], 'day_min': 90, 'day_max': 280, 'layers_cua': ['DOOR'], 'khe_cua_max': 3000},
        'cot': {'layers': ['COT'], 'canh_min': 150, 'canh_max': 800, 'nhan': r'^C\d'},
        'dam': {'layers': ['DAM'], 'rong_min': 100, 'rong_max': 420, 'dai_min': 400, 'noi_khe': 400,
                'mac_dinh': [{'tiet_dien': [220, 400]}]},
        'san': {'day': 120, 'mo_rong_bien': 110, 'layers_o_trong': ['X'], 'o_trong_min': 1000},
    },
}


class Cad2IfcTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        _kt(os.path.join(cls.tmp, 'kt.dxf'))
        _kc(os.path.join(cls.tmp, 'kc.dxf'))
        p = dict(PROFILE, _dir=cls.tmp)
        cls.m = build.recognize(p, cls.tmp)
        cls.ifc = build.write_ifc(cls.m, os.path.join(cls.tmp, 'nha.ifc'))

    def test_columns(self):
        self.assertEqual(len(self.m.columns), 4)
        self.assertTrue(all(c.type_name == 'C 220x220' and c.label == 'C1' for c in self.m.columns))
        self.assertAlmostEqual(self.m.columns[0].height, 3.6)

    def test_wall_bridges_door_and_skew(self):
        t250 = [w for w in self.m.walls if w.strip.t == 250]
        # cạnh dưới được nối qua ô cửa: một tường liền (đã cắt tại cột góc)
        bottom = [w for w in t250 if abs(w.strip.angle) < 1 and w.strip.c < 300]
        self.assertEqual(len(bottom), 1)
        self.assertTrue(any(w.strip.t == 140 for w in self.m.walls))
        skew = [w for w in self.m.walls if abs(w.strip.angle - 30) < 0.6]
        self.assertEqual(len(skew), 1)
        self.assertEqual(skew[0].strip.t, 200)
        self.assertAlmostEqual(skew[0].strip.length, 3000, delta=1)

    def test_beams_section_and_cut(self):
        self.assertTrue(self.m.beams)
        labelled = [b for b in self.m.beams if b.label == 'D1']
        self.assertTrue(labelled and labelled[0].h == 450)
        # dầm phương X bị cắt tại cột và tại mép dầm phương Y: không phần nào lọt vào cột
        for b in self.m.beams:
            for c in self.m.columns:
                self.assertLess(b.strip.polygon().intersection(c.polygon()).area, 1.0)

    def test_slab(self):
        self.assertEqual(len(self.m.slabs), 1)
        # lưới tim dầm 8×6 m + 110 mm mỗi phía
        self.assertAlmostEqual(self.m.slabs[0].polygon.area / 1e6, 8.22 * 6.22, places=2)

    def test_qto_from_ifc(self):
        rows = qto.elements(self.ifc)
        cols = [r for r in rows if r['lop'] == 'IfcColumn']
        self.assertEqual(len(cols), 4)
        self.assertAlmostEqual(sum(r['the_tich_m3'] for r in cols), 4 * 0.22 * 0.22 * 3.6, places=4)
        slab = [r for r in rows if r['lop'] == 'IfcSlab'][0]
        self.assertAlmostEqual(slab['the_tich_m3'], 8.22 * 6.22 * 0.12, places=3)

    def test_stable_ids(self):
        p = dict(PROFILE, _dir=self.tmp)
        m2 = build.recognize(p, self.tmp)
        ifc2 = build.write_ifc(m2, os.path.join(self.tmp, 'nha2.ifc'))
        a = {r['global_id'] for r in qto.elements(self.ifc)}
        b = {r['global_id'] for r in qto.elements(ifc2)}
        self.assertEqual(a, b)

    def test_pair_strips_rejects_line_between(self):
        sh = read_sheet(os.path.join(self.tmp, 'kt.dxf'))
        segs = [s for s in sh.segs if s.layer == 'WALL' and abs(s.angle - 90) < 1]
        strips = pair_strips(segs, 90, 4500, 200)
        # không được ghép mặt ngoài tường trái với mặt tường ngăn ở giữa (có nét khác nằm giữa)
        self.assertFalse(any(s.t > 300 for s in strips))


if __name__ == '__main__':
    unittest.main()
