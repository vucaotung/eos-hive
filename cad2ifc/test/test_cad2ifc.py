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
from cad2ifc.recognize import Strip, join_ends, pair_strips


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


def _v2(tmp):
    """Nhà 6×4 m hai tầng cho các luật bản 0.2: cột có dấu X, khung ghi chú sàn, cao độ vùng, cửa có nhãn, trát."""
    def rect(m, x0, y0, x1, y1, layer):
        m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={'layer': layer})

    def text(m, s, x, y):
        m.add_text(s, dxfattribs={'layer': 'TXT', 'insert': (x, y)})

    d = ezdxf.new(); m = d.modelspace()                       # cột: C2 đi tiếp; C1 có dấu X; C2B mảnh nằm chồng cột X
    rect(m, -110, -110, 110, 110, 'COT'); text(m, 'C2', 200, 200)
    rect(m, 5800, -110, 6200, 110, 'COT')
    m.add_line((5800, -110), (6200, 110), dxfattribs={'layer': 'COT'})
    m.add_line((5800, 110), (6200, -110), dxfattribs={'layer': 'COT'})
    rect(m, 5950, -300, 6060, 300, 'COT')
    d.saveas(os.path.join(tmp, 'cot.dxf'))

    d = ezdxf.new(); m = d.modelspace()                       # dầm 220 quanh nhà, hai nhịp cùng trục khác tiết diện
    B = {'layer': 'DAM'}
    for y in (0, 4000):
        for off in (-110, 110):
            m.add_line((-110, y + off), (6110, y + off), dxfattribs=B)
    for x in (0, 3000, 6000):
        for off in (-110, 110):
            m.add_line((x + off, -110), (x + off, 4110), dxfattribs=B)
    text(m, 'D1(220X450)', 1200, 300); text(m, 'D2(220X300)', 4200, 300)
    rect(m, 700, 1500, 2300, 2500, 'DAM'); m.add_line((1500, 1500), (1500, 2500), dxfattribs=B)
    m.add_line((1650, 1500), (1650, 2500), dxfattribs=B)       # vạch chia trong khung: cách nhau 150, dễ thành dầm giả
    text(m, 'S', 900, 1900); text(m, '120', 1900, 1600)
    d.saveas(os.path.join(tmp, 'dam.dxf'))

    d = ezdxf.new(); m = d.modelspace()                       # tường 250 dưới dầm y = 0, cửa sổ W1 900×1200 bệ 900
    W = {'layer': 'WALL'}
    for y in (-125, 125):
        m.add_line((110, y), (2000, y), dxfattribs=W); m.add_line((2900, y), (5700, y), dxfattribs=W)
        m.add_line((2000, y), (2900, y), dxfattribs={'layer': 'DOOR'})
    text(m, 'W1', 2300, 900); text(m, '900 x 1200', 2100, 660); text(m, 'Bệ cửa 900', 2120, 160)
    d.saveas(os.path.join(tmp, 'tuong.dxf'))
    q = {k: dict(v) for k, v in PROFILE['quy_tac'].items()}
    q['tuong'].update(cat_duoi_dam=True, phu_dam=0.1)
    q['cot']['canh_min'] = 100
    q['cua'] = {'layers': ['DOOR']}
    return {'du_an': 'Nhà thử 2', 'ma_du_an': 'nha-thu-2', 'don_vi': 'mm', '_dir': tmp,
            'tang': [{'ten': 'T1', 'cao_do': 0.85}, {'ten': 'T2', 'cao_do': 4.35}],
            'gia_dinh': {'be_day_xay': {'gia_tri': {250: 220}, 'nguon': 'thử'},
                         'cao_do_vung': {'gia_tri': [{'tang': 'T1', 'cao_do': 0.65, 'khung': [0, -500, 6000, 500]}]}},
            'thuoc_tinh': {'tuong': [{'vat_lieu': 'Gạch', 'chiu_luc': False, 'ma_dinh_muc': 'AE.22220'}],
                           'dam': [{'mac_be_tong': 'M250', 'chiu_luc': True}]},
            'to': [{'tep': 'cot.dxf', 'tang': 'T1', 'lay': ['cot'], 'phien_ban': 'A'},
                   {'tep': 'dam.dxf', 'tang': 'T2', 'lay': ['dam', 'san']},
                   {'tep': 'tuong.dxf', 'tang': 'T1', 'lay': ['tuong']}],
            'quy_tac': q}


class RulesV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.m = build.recognize(_v2(cls.tmp), cls.tmp)
        cls.ifc = build.write_ifc(cls.m, os.path.join(cls.tmp, 'v2.ifc'))

    def test_crossed_column_is_dropped_but_slim_one_kept(self):
        self.assertEqual(sorted(c.type_name for c in self.m.columns), ['C 110x600', 'C 220x220'])
        self.assertEqual([c.type_name for c in self.m.stopped], ['C 400x220'])

    def test_note_box_is_not_a_beam(self):
        for b in self.m.beams:
            x0, y0, x1, y1 = b.strip.polygon().bounds
            self.assertFalse(x0 > 600 and x1 < 2400 and y0 > 1400 and y1 < 2600, b)

    def test_section_per_span(self):
        spans = {b.label: b.h for b in self.m.beams if abs(b.strip.c) < 1 and abs(b.strip.angle) < 1}
        self.assertEqual(spans, {'D1': 450, 'D2': 300})

    def test_wall_stops_under_each_beam_and_starts_at_zone_level(self):
        self.assertEqual(len(self.m.walls), 1)
        w = self.m.walls[0]
        self.assertEqual((w.strip.t, w.t_drawn), (220, 250))
        self.assertAlmostEqual(w.base, -0.2)
        # sàn tầng trên 4,35; chân 0,65; dưới dầm 450 còn 3,25 m, dưới dầm 300 còn 3,40 m
        self.assertEqual(sorted({z for _, _, z in w.top}), [3.25, 3.4])

    def test_opening_from_label_is_deducted(self):
        w = self.m.walls[0]
        o = w.openings[0]
        self.assertEqual((o.label, o.width, o.height, o.sill), ('W1', 0.9, 1.2, 0.9))
        self.assertAlmostEqual(w.elevation().area - w.net_area(), 0.9 * 1.2, places=6)
        import ifcopenshell
        import ifcopenshell.geom as G
        import ifcopenshell.util.element as ue
        import ifcopenshell.util.shape as us
        f = ifcopenshell.open(self.ifc)
        e = f.by_type('IfcWall')[0]
        self.assertEqual(len(f.by_type('IfcWindow')), 1)
        psets = ue.get_psets(e)
        self.assertAlmostEqual(us.get_volume(G.create_shape(G.settings(), e).geometry),
                               psets['Qto_WallBaseQuantities']['NetVolume'], places=4)
        self.assertEqual(psets['VN_DuToan']['MaDinhMuc'], 'AE.22220')
        self.assertIn('be_day_xay', ue.get_psets(f.by_type('IfcBuilding')[0])['EOS_GiaDinh'])

    def test_wall_joints_close_after_thinning(self):
        # góc chữ L tường 250 vẽ theo mặt trát; sau khi về 220 hai tường chạm nhau, không chồng, không hở
        raw = [Strip(0, 0, 250, 250, 3000, (), 250), Strip(90, -250, 0, 250, 2000, (), 250)]
        thin = [Strip(s.angle, s.c - 110, s.c + 110, s.s, s.e, (), 220) for s in raw]
        a, b = (s.polygon() for s in join_ends(thin, raw))
        self.assertLess(a.intersection(b).area, 1)
        self.assertAlmostEqual(a.union(b).area / 1e6, (2.985 + 1.765) * 0.22, places=3)


if __name__ == '__main__':
    unittest.main()
