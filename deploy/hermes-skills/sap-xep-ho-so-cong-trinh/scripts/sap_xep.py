#!/usr/bin/env python3
"""Sắp xếp hồ sơ pháp lý và hồ sơ chất lượng công trình.

  quet   THU_MUC -p phieu.json --du-an MA [--loai nha_o|day_du]   đọc tệp, đề xuất thông tin, tìm trùng
  bang   phieu.json -o duyet.xlsx                                 bảng cho người duyệt
  nhan   phieu.json duyet.xlsx --nguoi "Tên"                      nhận lại bảng người duyệt đã đánh dấu
  duyet  phieu.json --nguoi "Tên" --can-cu "..." --id 1,2|--tat-ca  ghi lời duyệt của người
  kiem   phieu.json                                               việc còn chặn xuất, hồ sơ còn thiếu
  xuat   phieu.json -o BO_HO_SO.zip                               đóng gói bộ đã duyệt

Không sửa, không xóa, không đổi tên tệp gốc. Cần Python 3.9+, openpyxl, pypdf. OCR chỉ chạy khi máy có pdftoppm và tesseract (gói tiếng Việt)."""
import argparse, datetime as dt, hashlib, json, os, re, shutil, subprocess, sys, tempfile, unicodedata, urllib.parse, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

DM = json.loads((Path(__file__).resolve().parent.parent / 'references' / 'danh-muc.json').read_text(encoding='utf-8'))
MUC = {m['ma']: m for m in DM['muc']}
TINH_TRANG = ['bản ký', 'bản chụp', 'bản nháp', 'chưa rõ']
XU_LY = ['giữ', 'bỏ']
# các ô người duyệt nhìn thấy; đổi một ô là lời duyệt cũ hết giá trị
TRUONG = ['ma', 'so_hieu', 'khong_so', 'ngay', 'khong_ngay', 'loai', 'tieu_de', 'don_vi', 'trich_yeu', 'tinh_trang', 'xu_ly', 'ly_do', 'phan', 'ghi_chu']
BO_QUA = {'thumbs.db', 'desktop.ini', '.ds_store'}
LOAI_VB = [('phu luc', 'Phụ lục'), ('bien ban', 'Biên bản'), ('quyet dinh', 'Quyết định'), ('giay phep', 'Giấy phép'), ('hop dong', 'Hợp đồng'), ('to trinh', 'Tờ trình'),
           ('thong bao', 'Thông báo'), ('bao cao', 'Báo cáo'), ('nhat ky', 'Nhật ký'), ('ban ve', 'Bản vẽ'), ('chung nhan', 'Chứng nhận'), ('phieu', 'Phiếu')]


def loi(msg):
    print('LỖI: ' + msg, file=sys.stderr); sys.exit(2)


def gon(s): return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', str(s if s is not None else ''))).strip()


def tron(s):
    s = unicodedata.normalize('NFD', gon(s))
    return ''.join(c for c in s if not unicodedata.combining(c)).replace('đ', 'd').replace('Đ', 'D').lower()


def ten_an_toan(s, dai):
    s = ''.join(c for c in unicodedata.normalize('NFD', gon(s)) if not unicodedata.combining(c)).replace('đ', 'd').replace('Đ', 'D')
    s = re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-')
    if len(s) > dai:
        s = s[:dai + 1].rsplit('-', 1)[0] if '-' in s[:dai + 1] else s[:dai]
    return s


def bam(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def ngay_hop_le(d, m, y):
    try: return dt.date(int(y), int(m), int(d)).isoformat() if 1950 <= int(y) <= 2100 else ''
    except ValueError: return ''


# ---------- đọc tệp ----------
def doc_docx(p):
    with zipfile.ZipFile(p) as z: root = ET.fromstring(z.read('word/document.xml'))
    w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    return '\n'.join(''.join(t.text or '' if t.tag == w + 't' else ' ' for t in para.iter() if t.tag in (w + 't', w + 'tab', w + 'br')) for para in root.iter(w + 'p'))


def ocr_trang_dau(p):
    if not (shutil.which('pdftoppm') and shutil.which('tesseract')): return ''
    with tempfile.TemporaryDirectory() as t:
        try:
            subprocess.run(['pdftoppm', '-r', '200', '-f', '1', '-l', '1', '-png', str(p), t + '/a'], check=True, capture_output=True, timeout=120)
            return '\n'.join(subprocess.run(['tesseract', str(i), '-', '-l', 'vie'], check=True, capture_output=True, timeout=180).stdout.decode('utf-8', 'replace') for i in sorted(Path(t).glob('*.png')))
        except (subprocess.SubprocessError, OSError): return ''


def doc_tep(p, r):
    """trả chữ từng trang (Word: một phần tử); ghi cờ vào r"""
    ext = p.suffix.lower()
    if ext == '.pdf':
        import logging
        from pypdf import PdfReader
        logging.getLogger('pypdf').setLevel(logging.CRITICAL)
        try:
            rd = PdfReader(str(p))
            if rd.is_encrypted and not rd.decrypt(''): raise ValueError('có mật khẩu')
            r['so_trang'] = len(rd.pages)
            trang = []
            for pg in rd.pages:
                try: trang.append(gon_dong(pg.extract_text() or ''))
                except Exception: trang.append('')
        except Exception as e:
            r['co'].append(f'Không mở được PDF ({type(e).__name__}). Kiểm tra mật khẩu hoặc tệp hỏng.'); return []
        with open(p, 'rb') as f:
            r['ky_so'] = b'/ByteRange' in f.read()
        if r['ky_so']: r['co'].append('Có dấu hiệu ký số; công cụ không xác thực chữ ký.')
        trong = sum(1 for t in trang if len(t.strip()) < 20)
        if trong:
            r['co'].append(f'{trong}/{len(trang)} trang không có lớp chữ (bản scan hoặc bản vẽ): CẦN LÀM RÕ, mở tệp xem bằng mắt.')
            if len(trang[0].strip()) < 20:
                o = ocr_trang_dau(p)
                if o.strip(): trang[0] = gon_dong(o); r['co'].append('Trang 1 đọc bằng OCR: đối chiếu số, ngày, tên với ảnh.')
        return trang
    if ext == '.docx':
        try: return [gon_dong(doc_docx(p))]
        except Exception as e: r['co'].append(f'Không đọc được Word ({type(e).__name__}).'); return []
    r['co'].append(f'Tệp {ext or "không đuôi"} không tự đọc được nội dung: CẦN LÀM RÕ, mở tệp xem bằng mắt.')
    return []


def gon_dong(t): return '\n'.join(x for x in (re.sub(r'[ \t\xa0]+', ' ', d).strip() for d in unicodedata.normalize('NFC', t).splitlines()) if x)


# ---------- đề xuất ----------
def doan_ma(chuoi):
    """mã mục có từ khóa dài nhất khớp trọn từ"""
    best = ('', 0)
    for m in DM['muc']:
        for k in m['tu_khoa']:
            if len(k) > best[1] and re.search(r'(?<![a-z0-9])' + re.escape(k) + r'(?![a-z0-9])', chuoi): best = (m['ma'], len(k))
    return best[0]


def de_xuat(r, trang, ten):
    chu = '\n'.join(trang)
    dau = chu[:2500]
    ten_tr = re.sub(r'[_\-.]+', ' ', tron(ten))
    dong = dau.splitlines()
    # tiêu đề: từ dòng bắt đầu bằng tên loại văn bản
    tieu = ''
    for d in dong[:40]:
        if any(tron(d).startswith(k) for k, _ in LOAI_VB) and len(d) < 200:
            tieu = d; break
    r['tieu_de'] = tieu or gon(re.sub(r'[_]+', ' ', Path(ten).stem))
    r['ma'] = doan_ma(tron(tieu))
    if not r['ma']:
        r['ma'] = doan_ma(ten_tr) or doan_ma(tron(dau))
        if r['ma']: r['co'].append('Mục đoán theo tên tệp hoặc thân văn bản, không theo tiêu đề: mở tệp xem có đúng loại không.')
    r['loai'] = next((v for k, v in LOAI_VB if tron(r['tieu_de']).startswith(k)), '') or next((v for k, v in LOAI_VB if k in ten_tr), 'Tài liệu khác')
    phan_dau = re.split(r'Kính gửi|Căn cứ', dau)[0][:900]
    m = re.search(r'S[ốỐ]\s*:\s*([0-9][0-9A-Za-zĐđÀ-ỹ./&\-]*(?:\s?[/\-]\s?[0-9A-ZĐa-z.&]+)*)', phan_dau)
    if m and not re.match(r'\d+$', m.group(1)) or m and len(m.group(1)) > 2: r['so_hieu'] = re.sub(r'\s*([/\-])\s*', r'\1', m.group(1)).rstrip('.,-')
    # ngày
    for m in re.finditer(r'ng[àa]y\s*[:.]?\s*(\d{1,2})\s*(?:th[áa]ng|[/.\-])\s*(\d{1,2})\s*(?:n[ăa]m|[/.\-])\s*(\d{4})', chu[:6000], re.I):
        truoc = tron(chu[max(0, m.start() - 60):m.start()])
        if re.search(r'can cu|theo |cap $|khoi cong|hoan thanh|sinh', truoc): continue
        d = ngay_hop_le(*m.groups())
        if d: r['ngay'] = d; break
        r['co'].append(f'Ngày ghi trong tệp không có thật: "{gon(m.group(0))}".')
    for m in re.finditer(r'th[áa]ng\s*(\d{1,2})\s*n[ăa]m\s*(\d{4})', chu, re.I):
        if not 1 <= int(m.group(1)) <= 12:
            r['co'].append(f'Ngày ghi trong tệp không có thật: "{gon(m.group(0))}" (kiểm tra mọi biên bản trong tệp).'); break
    goi_y = re.search(r'(?<!\d)(\d\d)(\d\d)(\d\d)(?!\d)', ten)
    if goi_y:
        g = ngay_hop_le(goi_y.group(3), goi_y.group(2), '20' + goi_y.group(1))
        if g and g != r['ngay']: r['co'].append(f'Tên tệp gợi ý ngày {g}, ' + (f'trong tệp đọc được {r["ngay"]}.' if r['ngay'] else 'chưa đọc được ngày trong tệp.'))
    if re.search(r'(?:\.{4,}|…{2,}|_{6,})', chu): r['co'].append('Còn chỗ để trống (…): có thể là bản chưa điền xong.'); r['tinh_trang'] = 'bản nháp'
    quoc_hieu = len(re.findall(r'cong hoa xa hoi chu nghia viet nam', re.sub(r'\s+', ' ', tron(chu))))
    if quoc_hieu > 1: r['co'].append(f'Tệp có thể ghép {quoc_hieu} văn bản: khai từng văn bản ở "phan".')
    if Path(ten).suffix.lower() in ('.doc', '.docx', '.xls', '.xlsx') and r['tinh_trang'] == 'chưa rõ':
        r['tinh_trang'] = 'bản nháp'; r['co'].append('Tệp soạn thảo, không phải bản ký.')


def tim_trung(ds, trang_theo_id):
    """trùng tuyệt đối theo băm; giống nội dung theo chữ từng trang; cùng số và ngày"""
    thay = {}
    for r in ds:
        r['trung_voi'] = None; r['lien_quan'] = []
        if r['bam'] in thay: r['trung_voi'] = thay[r['bam']]['id']
        else: thay[r['bam']] = r
    goc = [r for r in ds if not r['trung_voi']]
    dau_trang = {}
    for r in goc:
        dau_trang[r['id']] = [hashlib.md5(re.sub(r'\W', '', tron(t)).encode()).hexdigest() if len(re.sub(r'\W', '', tron(t))) > 75 else '' for t in trang_theo_id.get(r['id'], [])]
    for i, a in enumerate(goc):
        for b in goc[i + 1:]:
            A, B = dau_trang[a['id']], dau_trang[b['id']]
            chung = {x for x in A if x} & {x for x in B if x}
            if chung:
                a['lien_quan'].append(f'{len(chung)} trang chữ giống #{b["id"]} {b["nguon"]}'); b['lien_quan'].append(f'{len(chung)} trang chữ giống #{a["id"]} {a["nguon"]}')
            elif a['so_hieu'] and a['so_hieu'] == b['so_hieu'] and a['ngay'] == b['ngay']:
                a['lien_quan'].append(f'Cùng số và ngày với #{b["id"]} {b["nguon"]}'); b['lien_quan'].append(f'Cùng số và ngày với #{a["id"]} {a["nguon"]}')


# ---------- phiếu ----------
def mo(p):
    try: d = json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError) as e: loi(f'không mở được phiếu {p}: {e}')
    if d.get('phien_ban') != 1 or not isinstance(d.get('ho_so'), list): loi('tệp này không phải phiếu của công cụ.')
    return d


def luu(p, d):
    t = Path(str(p) + '.tam'); t.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(t, p)


def dau_van(r): return hashlib.sha256(json.dumps([r['bam']] + [r.get(k) for k in TRUONG], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def da_duyet(r): return bool(r.get('duyet')) and r['duyet'].get('dau_van') == dau_van(r)


def van_de(r):
    v = []
    if r['trung_voi']: return v
    if r['xu_ly'] not in XU_LY: v.append('xử lý phải là giữ hoặc bỏ')
    if r['xu_ly'] == 'bỏ':
        if not gon(r['ly_do']): v.append('bỏ tệp phải ghi lý do')
    else:
        if r['ma'] not in MUC: v.append('chưa xếp mục')
        if not gon(r['tieu_de']): v.append('thiếu tên văn bản')
        if not gon(r['so_hieu']) and not r['khong_so']: v.append('thiếu số hiệu (hoặc xác nhận không số)')
        if not r['ngay'] and not r['khong_ngay']: v.append('thiếu ngày (hoặc xác nhận không ngày)')
        if r['ngay']:
            try: dt.date.fromisoformat(r['ngay'])
            except ValueError: v.append(f'ngày sai: {r["ngay"]}')
        if r['tinh_trang'] not in TINH_TRANG or r['tinh_trang'] == 'chưa rõ': v.append('chưa rõ tình trạng (bản ký / bản chụp / bản nháp)')
        for i, p in enumerate(r['phan'], 1):
            if p.get('ma') not in MUC or not gon(p.get('tieu_de')): v.append(f'văn bản con {i} thiếu mục hoặc tên')
    if not da_duyet(r): v.append('chưa duyệt' + (' lại sau khi sửa' if r.get('duyet') else ''))
    return v


def quet(a):
    goc = Path(a.thu_muc).resolve()
    if not goc.is_dir(): loi(f'không thấy thư mục {goc}')
    phieu = Path(a.phieu).resolve()
    if goc in phieu.parents: loi('đặt phiếu ngoài thư mục hồ sơ gốc.')
    cu = mo(phieu) if phieu.exists() else None
    if cu and cu['goc'] != str(goc): print(f'Lưu ý: phiếu cũ quét ở {cu["goc"]}; ghép theo nội dung tệp.')
    nho = {r['bam']: r for r in (cu['ho_so'] if cu else []) if not r['trung_voi']}
    chu_dir = Path(str(phieu) + '.chu'); chu_dir.mkdir(parents=True, exist_ok=True)
    for f in chu_dir.glob('*.txt'): f.unlink()
    ds, bo, trang_id = [], [], {}
    tep = []
    for thu, con, ten in os.walk(goc):
        con[:] = sorted(c for c in con if not c.startswith('.') and not os.path.islink(os.path.join(thu, c)))
        tep += [Path(thu) / t for t in sorted(ten)]
    for p in tep:
        rel = p.relative_to(goc).as_posix()
        if p.is_symlink() or p.name.lower() in BO_QUA or p.name.startswith(('~$', '.')) or p.stat().st_size == 0:
            bo.append(rel + (' (tệp rỗng)' if not p.is_symlink() and p.stat().st_size == 0 else '')); continue
        r = dict(id=len(ds) + 1, nguon=rel, bam=bam(p), so_trang=None, ky_so=False, co=[], ma='', so_hieu='', khong_so=False, ngay='', khong_ngay=False, loai='', tieu_de='',
                 don_vi='', trich_yeu='', tinh_trang='chưa rõ', xu_ly='giữ', ly_do='', phan=[], ghi_chu='', duyet=None, trung_voi=None, lien_quan=[])
        if not any(x['bam'] == r['bam'] for x in ds):
            trang = doc_tep(p, r); trang_id[r['id']] = trang; de_xuat(r, trang, p.name)
            (chu_dir / f'{r["id"]}.txt').write_text('\n\n'.join(f'--- trang {i} ---\n{t}' for i, t in enumerate(trang, 1)), encoding='utf-8')
            if r['bam'] in nho:
                for k in TRUONG + ['duyet']: r[k] = nho[r['bam']][k]
        ds.append(r)
    tim_trung(ds, trang_id)
    if not ds: loi('thư mục không có tệp nào.')
    mat = [r['nguon'] for h, r in nho.items() if h not in {x['bam'] for x in ds}]
    loai = a.loai or (cu or {}).get('loai')
    if not loai: loi('chọn --loai nha_o hoặc day_du (xem mục 1 của SKILL.md).')
    luu(phieu, dict(phien_ban=1, du_an=a.du_an or (cu or {}).get('du_an') or loi('thiếu --du-an'), loai=loai, goc=str(goc), quet_luc=dt.datetime.now().isoformat(timespec='seconds'), khong_quet=bo, khong_ap_dung=(cu or {}).get('khong_ap_dung', {}), ho_so=ds))
    print(f'Đã quét {len(ds)} tệp ({sum(1 for r in ds if r["trung_voi"])} trùng tuyệt đối). Bỏ qua {len(bo)} tệp hệ thống hoặc rỗng. Chữ đọc được: {chu_dir}')
    if mat: print('Có trong phiếu cũ, nay không thấy (đã đổi nội dung hoặc bị chuyển): ' + '; '.join(mat))
    for r in ds: print(f'#{r["id"]} {r["nguon"]} | mục {r["ma"] or "?"} | số {r["so_hieu"] or "?"} | ngày {r["ngay"] or "?"} | {r["tinh_trang"]}' + (f' | TRÙNG #{r["trung_voi"]}' if r['trung_voi'] else '') + ''.join('\n    - ' + c for c in r['co'] + r['lien_quan']))


# ---------- Excel ----------
COT_DUYET = [('ID', 'id', 6), ('Tệp gốc', 'nguon', 44), ('Mục', 'ma', 8), ('Tên mục', None, 34), ('Số hiệu', 'so_hieu', 20), ('Không số (x)', 'khong_so', 9), ('Ngày văn bản', 'ngay', 13), ('Không ngày (x)', 'khong_ngay', 9),
             ('Loại', 'loai', 13), ('Tên văn bản', 'tieu_de', 44), ('Đơn vị lập / ban hành', 'don_vi', 28), ('Trích yếu', 'trich_yeu', 44), ('Tình trạng', 'tinh_trang', 12), ('Xử lý', 'xu_ly', 8), ('Lý do bỏ', 'ly_do', 24),
             ('Ghi chú', 'ghi_chu', 36), ('Văn bản con', None, 40), ('Cần xem', None, 60), ('DUYỆT (x)', None, 10)]


def bang_excel(ws, cot, dong):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    for j, (t, w) in enumerate(cot, 1):
        c = ws.cell(1, j, t); c.font = Font(name='Arial', bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='173C4E'); c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
        ws.column_dimensions[get_column_letter(j)].width = w
    for i, d in enumerate(dong, 2):
        for j, v in enumerate(d, 1):
            link = None
            if isinstance(v, tuple): v, link = v
            if isinstance(v, str): v = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', v)
            c = ws.cell(i, j, v)
            if isinstance(v, str) and v: c.data_type = 's'   # chữ lấy từ hồ sơ không bao giờ thành công thức
            if isinstance(v, dt.date): c.number_format = 'dd/mm/yyyy'
            c.font = Font(name='Arial', color='115F96' if link else '000000', underline='single' if link else None); c.alignment = Alignment(wrap_text=True, vertical='top')
            if link: c.hyperlink = link
    ws.freeze_panes = 'C2'; ws.auto_filter.ref = f'A1:{get_column_letter(len(cot))}{max(1, len(dong)) + 1}'
    ws.page_setup.orientation = 'landscape'; ws.page_setup.paperSize = 8; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0; ws.sheet_properties.pageSetUpPr.fitToPage = True; ws.print_title_rows = '1:1'


def ngay_o(s):
    try: return dt.date.fromisoformat(s)
    except ValueError: return s


def bang(a):
    from openpyxl import Workbook
    from openpyxl.styles import PatternFill, Protection
    from openpyxl.worksheet.datavalidation import DataValidation
    d = mo(a.phieu); wb = Workbook(); ws = wb.active; ws.title = 'Duyet'
    dong = []
    for r in d['ho_so']:
        if r['trung_voi']: continue
        o = []
        for ten, k, _ in COT_DUYET:
            if ten == 'Tên mục': o.append(MUC.get(r['ma'], {}).get('ten', ''))
            elif ten == 'Văn bản con': o.append('\n'.join(f'{p["ma"]} {p["tieu_de"]}' for p in r['phan']))
            elif ten == 'Cần xem': o.append('\n'.join(r['co'] + r['lien_quan'] + [v for v in van_de(r) if not v.startswith('chưa duyệt')]))
            elif ten == 'DUYỆT (x)': o.append('x' if da_duyet(r) else '')
            elif isinstance(r[k], bool): o.append('x' if r[k] else '')
            elif k == 'ngay': o.append(ngay_o(r[k]) if r[k] else '')
            else: o.append(r[k])
        dong.append(o)
    bang_excel(ws, [(t, w) for t, _, w in COT_DUYET], dong)
    vang = PatternFill('solid', fgColor='FFF0D0')
    for hang in ws.iter_rows(min_row=2):
        for c in hang:
            if COT_DUYET[c.column - 1][0] in ('Cần xem', 'DUYỆT (x)'): c.fill = vang
    n = len(dong) + 1
    for cot, gt in (('M', TINH_TRANG), ('N', XU_LY)):
        v = DataValidation(type='list', formula1='"' + ','.join(gt) + '"'); ws.add_data_validation(v); v.add(f'{cot}2:{cot}{n}')
    v = DataValidation(type='list', formula1=f'=Muc!$A$2:$A${len(MUC) + 1}'); ws.add_data_validation(v); v.add(f'C2:C{n}')
    w2 = wb.create_sheet('Muc'); bang_excel(w2, [('Mã', 8), ('Tên mục', 70), ('Nguồn', 34), ('Thư mục', 44)], [[m['ma'], m['ten'], m['nguon'], DM['thu_muc'][m['ma'][:2]]] for m in DM['muc']])
    wb.save(a.o); print(f'Đã tạo {a.o}: {len(dong)} tệp chờ duyệt. Người duyệt sửa ô sai rồi đánh x ở cột cuối.')


def nhan(a):
    from openpyxl import load_workbook
    d = mo(a.phieu); ws = load_workbook(a.bang, data_only=True)['Duyet']; dau = [gon(c.value) for c in ws[1]]
    if dau[:len(COT_DUYET)] != [c[0] for c in COT_DUYET]: loi('bảng không đúng mẫu (thiếu hoặc đổi thứ tự cột).')
    theo = {r['id']: r for r in d['ho_so']}; sua = ok = 0; van = []
    for hang in ws.iter_rows(min_row=2, values_only=True):
        if hang[0] is None: continue
        r = theo.get(int(hang[0]))
        if not r or r['trung_voi'] or gon(hang[1]) != gon(r['nguon']): van.append(f'dòng ID {hang[0]} không khớp phiếu (phiếu đã quét lại?), bỏ qua'); continue
        truoc = dau_van(r)
        for (ten, k, _), v in zip(COT_DUYET, hang):
            if k in (None, 'id', 'nguon'): continue
            if k in ('khong_so', 'khong_ngay'): r[k] = gon(v).lower() == 'x'
            elif k == 'ngay':
                if isinstance(v, (dt.datetime, dt.date)): r[k] = v.strftime('%Y-%m-%d')
                else:
                    m = re.fullmatch(r'(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})', gon(v)); r[k] = (ngay_hop_le(*m.groups()) or gon(v)) if m else gon(v)
            elif gon(v) != gon(r[k]): r[k] = gon(v)
        sua += dau_van(r) != truoc
        if gon(hang[len(COT_DUYET) - 1]).lower() == 'x':
            if not da_duyet(r): ghi_duyet(r, a.nguoi, 'bảng duyệt ' + Path(a.bang).name)
            ok += 1
        else: r['duyet'] = None
    luu(a.phieu, d); print(f'Nhận bảng: {sua} dòng có sửa, {ok} dòng được duyệt bởi {a.nguoi}.'); [print('- ' + v) for v in van]


def ghi_duyet(r, nguoi, can_cu): r['duyet'] = dict(nguoi=nguoi, can_cu=can_cu, luc=dt.datetime.now().isoformat(timespec='seconds'), dau_van=dau_van(r))


def duyet(a):
    d = mo(a.phieu)
    if not gon(a.nguoi) or not gon(a.can_cu): loi('phải ghi người duyệt và căn cứ (tin nhắn, bảng, biên bản nào).')
    try: ids = {int(x) for x in a.id.split(',')} if a.id else {r['id'] for r in d['ho_so'] if not r['trung_voi']}
    except ValueError: loi('--id là danh sách số, ví dụ 1,2,5')
    la = ids - {r['id'] for r in d['ho_so']}
    if la: loi(f'không có ID {sorted(la)}')
    for r in d['ho_so']:
        if r['id'] in ids and not r['trung_voi']: ghi_duyet(r, a.nguoi, a.can_cu)
    luu(a.phieu, d); print(f'Đã ghi lời duyệt của {a.nguoi} cho {len(ids)} tệp.')


# ---------- còn thiếu ----------
def con_thieu(d):
    co = {}
    for r in d['ho_so']:
        if r['trung_voi'] or r['xu_ly'] == 'bỏ': continue
        for ma in ({p['ma'] for p in r['phan']} or {r['ma']}): co.setdefault(ma, []).append(r)
    ra = []
    for m in DM['muc']:
        can = m['can'][d['loai']]; r = co.get(m['ma'], []); kad = d.get('khong_ap_dung', {}).get(m['ma'])
        chinh = [x for x in r if x['tinh_trang'] in ('bản ký', 'bản chụp')]
        tt = f'Có {len(chinh)}' if chinh else f'Chỉ có {len(r)} bản nháp hoặc chưa rõ' if r else 'Không áp dụng: ' + kad if kad else 'Không áp dụng' if can == 'không áp dụng' else 'CHƯA THẤY' if can in ('cần có', 'nên có') else 'Chưa thấy (chỉ khi có phát sinh)'
        ra.append([m['ma'], m['ten'], m['nguon'], can, tt])
    return ra


def kiem(a):
    d = mo(a.phieu); chan = [(r, van_de(r)) for r in d['ho_so']]; chan = [(r, v) for r, v in chan if v]
    print(f'{len(d["ho_so"])} tệp, {len(chan)} tệp còn chặn xuất.')
    for r, v in chan: print(f'#{r["id"]} {r["nguon"]}: ' + '; '.join(v))
    print('\nHồ sơ chưa thấy hoặc mới có bản nháp:')
    for x in con_thieu(d):
        if x[4].startswith(('CHƯA', 'Chỉ')): print(f'- {x[0]} {x[1]} ({x[2]}, {x[3]}): {x[4]}')
    return not chan


# ---------- xuất ----------
def ke_hoach(d):
    giu = [r for r in d['ho_so'] if not r['trung_voi'] and r['xu_ly'] == 'giữ']; dem = {}; duong = {}
    for r in sorted(giu, key=lambda r: (r['ma'], r['ngay'] or '9999', r['id'])):
        dem[r['ma']] = dem.get(r['ma'], 0) + 1
        so = 'KS' if r['khong_so'] else ten_an_toan(r['so_hieu'], 30); ng = 'KN' if r['khong_ngay'] else r['ngay']
        ten = f'{r["ma"]}-{dem[r["ma"]]:02d}_{so}_{ten_an_toan(r["tieu_de"], 50)}_{ng}' + ('_NHAP' if r['tinh_trang'] == 'bản nháp' else '') + Path(r['nguon']).suffix.lower()
        duong[r['id']] = f'{DM["thu_muc"][r["ma"][:2]]}/{ten}'
    return giu, duong


def xuat(a):
    from openpyxl import Workbook, load_workbook
    d = mo(a.phieu); ra = Path(a.o).resolve(); goc = Path(d['goc'])
    if ra.suffix.lower() != '.zip': loi('tệp xuất phải có đuôi .zip')
    if goc in ra.parents: loi('đặt tệp xuất ngoài thư mục hồ sơ gốc.')
    if ra.exists(): loi(f'{ra} đã có; đặt tên khác.')
    chan = [f'#{r["id"]} {r["nguon"]}: ' + '; '.join(van_de(r)) for r in d['ho_so'] if van_de(r)]
    if chan: loi('chưa xuất được, còn mục phải xử lý:\n' + '\n'.join(chan))
    giu, duong = ke_hoach(d); theo = {r['id']: r for r in d['ho_so']}
    if not giu: loi('không có tệp nào được giữ.')
    lk = lambda r: (duong[r['id']].split('/')[-1], urllib.parse.quote(duong[r['id']]))
    dm, stt = [], 0
    for r in sorted(giu, key=lambda r: duong[r['id']]):
        for p in r['phan'] or [r]:
            stt += 1; con = p is not r
            ng = p.get('ngay', '') if con else r['ngay']; so = p.get('so_hieu', '') if con else r['so_hieu']
            dm.append([stt, p['ma'], MUC[p['ma']]['ten'], so or 'Không số', ngay_o(ng) if ng else 'Không ghi ngày', p.get('loai') or r['loai'], p['tieu_de'], p.get('don_vi') or r['don_vi'], p.get('trich_yeu') or ('' if con else r['trich_yeu']), r['tinh_trang'],
                       p.get('trang') or r['so_trang'] or '', lk(r), ' '.join(x for x in [r['ghi_chu'], p.get('ghi_chu', '') if con else '', 'Có dấu hiệu ký số.' if r['ky_so'] else ''] if x)])
    wb = Workbook(); ws = wb.active; ws.title = 'DanhMuc'
    bang_excel(ws, [('STT', 6), ('Mục', 8), ('Nhóm hồ sơ', 34), ('Số hiệu', 22), ('Ngày', 14), ('Loại', 13), ('Tên văn bản', 46), ('Đơn vị lập / ban hành', 30), ('Trích yếu', 46), ('Tình trạng', 12), ('Trang', 9), ('Tệp', 50), ('Ghi chú', 40)], dm)
    dc = []
    for r in d['ho_so']:
        t = theo[r['trung_voi']] if r['trung_voi'] else r; dy = t['duyet']
        if t['xu_ly'] == 'bỏ': moi, cach = '', ('Trùng tuyệt đối với tệp đã bỏ #%d' % t['id'] if r['trung_voi'] else 'Bỏ khỏi bộ: ' + r['ly_do'])
        else: moi, cach = lk(t), ('Trùng tuyệt đối #%d, giữ một bản' % t['id'] if r['trung_voi'] else 'Đổi tên, giữ nguyên nội dung')
        dc.append([r['id'], r['nguon'], moi, cach, '\n'.join(r['co'] + r['lien_quan']), r['bam'], f'{dy["nguoi"]}, {dy["luc"]}, {dy["can_cu"]}'])
    bang_excel(wb.create_sheet('DoiChieu'), [('ID', 6), ('Tệp gốc', 50), ('Tệp trong bộ', 50), ('Cách xử lý', 34), ('Điểm cần xem khi đọc tệp', 60), ('SHA-256', 30), ('Người duyệt', 36)], dc)
    thieu = con_thieu(d)
    bang_excel(wb.create_sheet('ConThieu'), [('Mục', 8), ('Hồ sơ', 60), ('Nguồn', 34), ('Mức cần', 16), ('Tình trạng', 36)], thieu)
    tam = ra.with_name(ra.name + '.tam'); ra.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(tam, 'w', zipfile.ZIP_STORED) as z:
            for r in giu:
                p = goc / r['nguon']
                if not p.is_file() or bam(p) != r['bam']: loi(f'tệp gốc đã thay đổi hoặc mất: {r["nguon"]}. Quét lại rồi duyệt lại.')
                z.write(p, duong[r['id']])
            wb.save(t + '/dm.xlsx'); z.write(t + '/dm.xlsx', 'DanhMuc.xlsx')
            z.writestr('DOC_TRUOC.txt', '\ufeff' + '\r\n'.join([f'BỘ HỒ SƠ {d["du_an"]}', f'Lập ngày {dt.date.today():%d/%m/%Y}. {len(d["ho_so"])} tệp gốc, {len(giu)} tệp trong bộ.', 'Mở DanhMuc.xlsx sau khi giải nén toàn bộ. Ba bảng: danh mục, đối chiếu tệp gốc, hồ sơ còn thiếu.',
                       'Nội dung từng tệp giữ nguyên so với bản gốc (đã so SHA-256). Tên có đuôi _NHAP là bản chưa ký.', 'Bộ này không xác nhận giá trị pháp lý, chữ ký hay chất lượng công trình.']))
        with zipfile.ZipFile(tam) as z:   # đọc lại để kiểm
            for r in giu:
                h = hashlib.sha256()
                with z.open(duong[r['id']]) as f:
                    for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
                if h.hexdigest() != r['bam']: loi(f'tệp trong ZIP khác bản gốc: {duong[r["id"]]}')
            ten = set(z.namelist())
            with z.open('DanhMuc.xlsx') as f: w = load_workbook(f)
            for sh in ('DanhMuc', 'DoiChieu'):
                for hang in w[sh].iter_rows(min_row=2):
                    for c in hang:
                        if c.hyperlink and urllib.parse.unquote(c.hyperlink.target) not in ten: loi(f'liên kết hỏng ở {sh}!{c.coordinate}')
        os.replace(tam, ra)
    finally:
        if tam.exists(): tam.unlink()
    print(f'Đã xuất {ra}: {len(giu)} tệp, {stt} văn bản trong danh mục; băm và liên kết đều khớp. Chưa thấy hoặc mới có bản nháp: {sum(1 for x in thieu if x[4].startswith(("CHƯA", "Chỉ")))} mục.')


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest='lenh', required=True)
    q = sp.add_parser('quet'); q.add_argument('thu_muc'); q.add_argument('-p', '--phieu', required=True); q.add_argument('--du-an'); q.add_argument('--loai', choices=['nha_o', 'day_du'])
    q = sp.add_parser('bang'); q.add_argument('phieu'); q.add_argument('-o', required=True)
    q = sp.add_parser('nhan'); q.add_argument('phieu'); q.add_argument('bang'); q.add_argument('--nguoi', required=True)
    q = sp.add_parser('duyet'); q.add_argument('phieu'); q.add_argument('--nguoi', required=True); q.add_argument('--can-cu', required=True); g = q.add_mutually_exclusive_group(required=True); g.add_argument('--id'); g.add_argument('--tat-ca', action='store_true')
    q = sp.add_parser('kiem'); q.add_argument('phieu')
    q = sp.add_parser('xuat'); q.add_argument('phieu'); q.add_argument('-o', required=True)
    a = ap.parse_args(); kq = globals()[a.lenh](a)
    if a.lenh == 'kiem' and not kq: sys.exit(1)


if __name__ == '__main__': main()
