#!/usr/bin/env python3
"""Kiểm thử skill du-toan-erp: scripts/soat_file_du_toan.py (cần openpyxl)."""
import hashlib, importlib.util, json, os, re, tempfile, unittest, zipfile
from pathlib import Path
from openpyxl import Workbook

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'deploy', 'hermes-skills', 'du-toan-erp', 'scripts', 'soat_file_du_toan.py')
sp = importlib.util.spec_from_file_location('soat', F); M = importlib.util.module_from_spec(sp); sp.loader.exec_module(M)
TD = ['STT', 'Mã hiệu', 'Tên công tác', 'Đơn vị', 'Khối lượng', 'Đơn giá', 'Thành tiền']


def ghi(d, dong, tinh=None, td=TD, ten='Dự toán'):
    """Lưu xlsx rồi chèn kết quả công thức (openpyxl không tính), giống file đã lưu bằng Excel."""
    p = os.path.join(d, 'dt.xlsx'); wb = Workbook(); ws = wb.active; ws.title = ten
    ws.append(['BẢNG DỰ TOÁN']); ws.append(td)
    for x in dong: ws.append(x)
    wb.save(p)
    if tinh:
        z = zipfile.ZipFile(p); tep = {n: z.read(n) for n in z.namelist()}; z.close()
        s = tep['xl/worksheets/sheet1.xml'].decode()
        for o, v in tinh.items():
            s, k = re.subn(rf'(<c r="{o}"[^>]*><f>[^<]*</f>)<v ?/?>(</v>)?', rf'\g<1><v>{v}</v>', s); assert k == 1, o
        tep['xl/worksheets/sheet1.xml'] = s.encode()
        with zipfile.ZipFile(p, 'w') as z:
            for n, b in tep.items(): z.writestr(n, b)
    return p


class T(unittest.TestCase):
    def chay(self, dong, tinh=None, them=(), **k):
        with tempfile.TemporaryDirectory() as d:
            p = ghi(d, dong, tinh, **k); h = hashlib.sha256(Path(p).read_bytes()).digest()
            ma = M.main([p, '--out-dir', os.path.join(d, 'kq'), *them])
            self.assertEqual(h, hashlib.sha256(Path(p).read_bytes()).digest(), 'không được sửa file gốc')
            j = os.path.join(d, 'kq', 'soat-file-du-toan.json')
            return ma, json.loads(Path(j).read_text(encoding='utf-8')) if os.path.exists(j) else None

    def test_dung(self):
        ma, r = self.chay([[1, 'AF.11111', 'Bê tông lót', 'm3', 10, 100, '=E3*F3'], [2, 'AF.11112', 'Bê tông móng', 'm3', '=2+3', 200, '=ROUND(E4*F4,0)'], [None, None, 'Tổng cộng', None, None, None, '=SUM(G3:G4)']],
                          {'G3': 1000, 'E4': 5, 'G4': 1000, 'G5': 2000})
        self.assertEqual((ma, r['so_dong'], r['phat_hien']), (0, 2, []))

    def test_loi(self):
        ma, r = self.chay([[1, 'A', 'Trỏ sai dòng', 'm3', 10, 100, '=E9*F9'], [2, 'B', 'KL là công thức, tiền gõ sai', 'm3', '=5+5', 100, 999999], [3, 'C', 'Gõ cứng đúng', 'm3', 1, 100, 100],
                           [None, None, 'Cộng', None, None, None, '=SUM(G3:G4)']], {'G3': 1000, 'E4': 10, 'G6': 1000999})
        loi = [(x['o'], x['noi_dung']) for x in r['phat_hien'] if x['muc'] == M.LOI]
        self.assertEqual(ma, 1); self.assertEqual([o for o, _ in loi], ['Dự toán!G3', 'Dự toán!G4', 'Dự toán!G6'])
        self.assertIn('trỏ sang dòng 9', loi[0][1]); self.assertIn('không gồm dòng 5', loi[2][1])
        self.assertEqual(r['dem'][M.NHAC], 2)

    def test_khong_doc_duoc_thi_can_lam_ro(self):
        ma, r = self.chay([[1, 'A', 'Chưa lưu kết quả', 'm3', '=5+5', 100, '=E3*F3'], [2, 'B', 'Thiếu đơn giá', 'm3', 5, None, 500]])
        self.assertEqual(ma, 1); self.assertEqual(r['dem'][M.RO], 2); self.assertEqual(r['dem'][M.LOI], 0)

    def test_ma_dinh_muc(self):
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f: json.dump([{'code': 'AF.11111'}], f)
        dong = [[1, 'af.11111', 'Có mã', 'm3', 1, 1, '=E3*F3'], [2, 'TT.01', 'Tạm tính', 'm3', 1, 1, '=E4*F4'], [3, None, 'Không mã', 'm3', 1, 1, '=E5*F5']]
        _, r = self.chay(dong, {'G3': 1, 'G4': 1, 'G5': 1}, ['--ma-hop-le', f.name]); os.unlink(f.name)
        self.assertEqual([x['o'] for x in r['phat_hien']], ['Dự toán!B4', 'Dự toán!B5'])

    def test_nhieu_cot_gia(self):
        td = ['Mã hiệu', 'Nội dung công việc', 'ĐVT', 'Khối lượng', 'Đơn giá VL', 'Đơn giá NC', 'Thành tiền VL', 'Thành tiền NC']
        _, r = self.chay([['A', 'Xây', 'm3', 2, 10, 20, 20, 45]], td=td)
        self.assertEqual([x['o'] for x in r['phat_hien'] if x['muc'] == M.LOI], ['Dự toán!H3'])
        _, r = self.chay([['A', 'Xây', 'm3', 2, 10, 20, 20, 45]], td=td, them=['--cot', 'D:E:G'])
        self.assertEqual(r['dem'][M.LOI], 0)

    def test_khong_soat_duoc(self):
        self.assertEqual(self.chay([[1, 2]], td=['a', 'b'])[0], 2)
        self.assertEqual(self.chay([])[0], 2)
        self.assertEqual(self.chay([[1]], them=['--sheet', 'Không có'])[0], 2)


if __name__ == '__main__':
    unittest.main()
