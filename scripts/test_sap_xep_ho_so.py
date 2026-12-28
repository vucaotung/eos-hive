#!/usr/bin/env python3
"""Kiểm thử công cụ của skill sap-xep-ho-so-cong-trinh (make test-ho-so). Cần openpyxl, pypdf. Dữ liệu tự tạo, không dùng hồ sơ thật."""
import json, os, shutil, subprocess, sys, tempfile, unicodedata, unittest, zipfile
from pathlib import Path
from openpyxl import load_workbook
from pypdf import PdfWriter

SKILL = Path(__file__).resolve().parent.parent / 'deploy' / 'hermes-skills' / 'sap-xep-ho-so-cong-trinh'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def docx(p, dong):
    p.parent.mkdir(parents=True, exist_ok=True)
    esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;')
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('word/document.xml', f'<w:document xmlns:w="{W}"><w:body>' + ''.join(f'<w:p><w:r><w:t>{esc(d)}</w:t></w:r></w:p>' for d in dong) + '</w:body></w:document>')


def pdf(p, mat_khau=None):
    w = PdfWriter(); w.add_blank_page(200, 200)
    if mat_khau: w.encrypt(mat_khau, algorithm='RC4-128')
    with open(p, 'wb') as f: w.write(f)


class Test(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp(prefix='hồ sơ ')); self.goc = self.t / 'thư mục gốc'; self.goc.mkdir()
        shutil.copytree(SKILL, self.t / 'da cai' / 'skill'); self.tool = self.t / 'da cai' / 'skill' / 'scripts' / 'sap_xep.py'   # chạy như đã cài ở nơi khác
        self.p = self.t / 'phieu.json'; self.zip = self.t / 'bo.zip'
        docx(self.goc / 'a' / 'gpxd.docx', ['UBND XÃ MẪU', 'Số: 26/GPXD-UBND', 'Xã Mẫu, ngày 05 tháng 03 năm 2026', 'GIẤY PHÉP XÂY DỰNG', 'Căn cứ Luật số 135/2025/QH15 ngày 10 tháng 12 năm 2025'])
        docx(self.goc / 'bien ban.docx', ['CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM', 'BIÊN BẢN NGHIỆM THU CÔNG VIỆC', 'Hồi …… giờ, ngày…..tháng 25 năm 2026', 'CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM', 'BIÊN BẢN NGHIỆM THU VẬT LIỆU'])
        pdf(self.goc / unicodedata.normalize('NFD', 'Hoàn công tầng 1.pdf'))

    def tearDown(self): shutil.rmtree(self.t)

    def chay(self, *a, ok=True):
        r = subprocess.run([sys.executable, '-I', str(self.tool), *map(str, a)], capture_output=True, text=True, encoding='utf-8', cwd=self.t.parent)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr); self.assertNotIn('Traceback', r.stderr)
        return r.stdout + r.stderr

    def quet(self): return self.chay('quet', self.goc, '-p', self.p, '--du-an', 'MAU', '--loai', 'day_du')
    def doc(self): return json.loads(self.p.read_text(encoding='utf-8'))
    def r(self, d, ten): return next(x for x in d['ho_so'] if ten in unicodedata.normalize('NFC', x['nguon']))

    def dien(self, sua=None):
        d = self.doc()
        for x in d['ho_so']:
            x.update(tinh_trang='bản ký', khong_so=not x['so_hieu'], khong_ngay=not x['ngay'], ma=x['ma'] or 'B9.1')
        if sua: sua(d)
        self.p.write_text(json.dumps(d, ensure_ascii=False), encoding='utf-8')

    def duyet(self): return self.chay('duyet', self.p, '--nguoi', 'Người thử', '--can-cu', 'kiểm thử', '--tat-ca')

    def test_de_xuat_va_canh_bao(self):
        self.quet(); d = self.doc(); g = self.r(d, 'gpxd'); b = self.r(d, 'bien ban'); h = self.r(d, 'Hoàn công')
        self.assertEqual((g['ma'], g['so_hieu'], g['ngay']), ('A3.1', '26/GPXD-UBND', '2026-03-05'))
        self.assertEqual((b['ngay'], b['tinh_trang']), ('', 'bản nháp')); co = ' '.join(b['co'])
        for x in ('không có thật', 'để trống', 'ghép 2 văn bản'): self.assertIn(x, co)
        self.assertEqual(h['tinh_trang'], 'chưa rõ'); self.assertIn('CẦN LÀM RÕ', ' '.join(h['co'])); self.assertIn('theo tên tệp', ' '.join(h['co']))

    def test_khong_xuat_khi_chua_duyet(self):
        self.quet(); self.assertIn('chưa duyệt', self.chay('xuat', self.p, '-o', self.zip, ok=False)); self.assertFalse(self.zip.exists())
        self.duyet(); self.assertIn('thiếu', self.chay('xuat', self.p, '-o', self.zip, ok=False))   # duyệt không vượt được ô thiếu

    def test_xuat_giu_nguyen_goc(self):
        shutil.copy(self.goc / 'bien ban.docx', self.goc / 'z ban sao.docx'); truoc = {p: p.read_bytes() for p in self.goc.rglob('*') if p.is_file()}
        self.quet()
        def sua(d):
            b = self.r(d, 'bien ban'); b['tinh_trang'] = 'bản nháp'; b['ghi_chu'] = '=1+1'
            b['phan'] = [dict(ma='B4.1', tieu_de='Nghiệm thu công việc'), dict(ma='B2.3', tieu_de='Nghiệm thu vật liệu')]
        self.dien(sua); self.duyet(); self.chay('xuat', self.p, '-o', self.zip)
        self.assertEqual(truoc, {p: p.read_bytes() for p in self.goc.rglob('*') if p.is_file()})
        with zipfile.ZipFile(self.zip) as z:
            ten = z.namelist(); self.assertEqual(len(ten), 5, ten); self.assertTrue(all(t.isascii() for t in ten))
            self.assertIn('A_PHAP_LY/A3_GIAY_PHEP_KHOI_CONG/A3.1-01_26-GPXD-UBND_GIAY-PHEP-XAY-DUNG_2026-03-05.docx', ten); self.assertEqual(sum('_NHAP' in t for t in ten), 1)
            z.extract('DanhMuc.xlsx', self.t)
        wb = load_workbook(self.t / 'DanhMuc.xlsx'); ws = wb['DanhMuc']; self.assertEqual(ws.max_row, 5)   # 3 tệp, một tệp có 2 văn bản
        self.assertFalse(any(c.data_type == 'f' for hang in ws for c in hang))
        thieu = {h[0].value: h[4].value for h in wb['ConThieu'].iter_rows(min_row=2)}
        self.assertEqual(thieu['A3.1'], 'Có 1'); self.assertIn('bản nháp', thieu['B2.3']); self.assertEqual(thieu['B2.1'], 'CHƯA THẤY')
        self.assertTrue(any('Trùng tuyệt đối' in h[3].value for h in wb['DoiChieu'].iter_rows(min_row=2)))
        self.chay('xuat', self.p, '-o', self.zip, ok=False)   # không ghi đè

    def test_sua_sau_duyet_va_goc_doi(self):
        self.quet(); self.dien(); self.duyet(); d = self.doc(); d['ho_so'][0]['so_hieu'] = '99/KHAC'; self.p.write_text(json.dumps(d), encoding='utf-8')
        self.assertIn('chưa duyệt lại sau khi sửa', self.chay('xuat', self.p, '-o', self.zip, ok=False)); self.duyet()
        docx(self.goc / 'bien ban.docx', ['khác']); self.assertIn('đã thay đổi', self.chay('xuat', self.p, '-o', self.zip, ok=False)); self.assertEqual(list(self.t.glob('*.tam')), [])
        self.quet(); d = self.doc(); self.assertTrue(self.r(d, 'gpxd')['duyet']); self.assertIsNone(self.r(d, 'bien ban')['duyet'])   # quét lại: chỉ tệp đổi mất duyệt

    def test_bang_duyet_excel(self):
        self.quet(); self.dien(); x = self.t / 'duyet.xlsx'; self.chay('bang', self.p, '-o', x)
        wb = load_workbook(x); ws = wb['Duyet']; cot = {c.value: c.column for c in ws[1]}
        for i in range(2, ws.max_row + 1): ws.cell(i, cot['DUYỆT (x)'], 'X' if i > 2 else None)
        ws.cell(3, cot['Ngày văn bản'], '31/02/2026'); ws.cell(3, cot['Không ngày (x)'], None); ws.cell(4, cot['Ngày văn bản'], '07/04/2026'); wb.save(x)
        self.assertIn('2 dòng được duyệt', self.chay('nhan', self.p, x, '--nguoi', 'Người thử')); d = self.doc()['ho_so']
        self.assertIsNone(d[0]['duyet']); self.assertEqual(d[2]['ngay'], '2026-04-07'); self.assertIn('ngày sai', self.chay('kiem', self.p, ok=False))

    def test_tep_la(self):
        pdf(self.goc / 'khoa.pdf', 'bi-mat'); (self.goc / 'hong.pdf').write_bytes(b'%PDF-1.4 hong'); (self.goc / 'bv.dwg').write_bytes(b'AC1032'); (self.goc / '~$tam.docx').write_bytes(b'x'); (self.goc / 'rong.pdf').write_bytes(b'')
        self.quet(); d = self.doc(); self.assertEqual(len(d['ho_so']), 6); self.assertEqual(len(d['khong_quet']), 2)
        for t in ('khoa', 'hong'): self.assertIn('Không mở được', ' '.join(self.r(d, t)['co']))
        self.assertIn('CẦN LÀM RÕ', ' '.join(self.r(d, 'bv.dwg')['co']))
        self.chay('quet', self.goc, '-p', self.goc / 'p.json', '--du-an', 'M', '--loai', 'nha_o', ok=False)   # phiếu trong thư mục gốc

    def test_bo_phai_co_ly_do(self):
        self.quet(); self.dien(lambda d: d['ho_so'][0].update(xu_ly='bỏ')); self.duyet(); self.assertIn('lý do', self.chay('xuat', self.p, '-o', self.zip, ok=False))
        self.dien(lambda d: d['ho_so'][0].update(xu_ly='bỏ', ly_do='bản cũ')); self.duyet(); self.chay('xuat', self.p, '-o', self.zip)


if __name__ == '__main__': unittest.main()
