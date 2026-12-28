#!/usr/bin/env python3
"""Soát phần số học của một file dự toán Excel (.xlsx/.xlsm) do bên khác lập. CHỈ ĐỌC file gốc.

    python3 -I soat_file_du_toan.py du-toan.xlsx --out-dir ket-qua [--sheet "Dự toán"] [--cot F:G:H] [--ma-hop-le ma.json]

Kiểm: thành tiền = khối lượng x đơn giá; công thức trỏ sang dòng khác; ô gõ số cứng; dòng tổng (SUM) sót dòng; mã định mức không có trong danh mục.
Dòng hoặc cột không đọc được số thì ghi CẦN LÀM RÕ, không bỏ qua. Không kiểm giá, hao phí, tỷ lệ chi phí: xem references/soat-file-du-toan.md.
--cot KL:DG:TT  chữ cái cột khối lượng, đơn giá, thành tiền; nhiều cặp giá cách nhau dấu phẩy (F:G:J,F:H:K).
--ma-hop-le     tệp .txt (mỗi dòng một mã) hoặc .json (danh sách đối tượng có "code", như tệp nhập ERP).
Cần openpyxl. File .xls: lưu lại thành .xlsx trước. Mã thoát: 0 không có lỗi, 1 có lỗi hoặc điểm cần làm rõ, 2 không soát được."""
import argparse, json, re, sys, unicodedata
from pathlib import Path

LOI, RO, NHAC = 'LỖI', 'CẦN LÀM RÕ', 'NHẮC'


def kd(v):
    t = str(v or '').replace('đ', 'd').replace('Đ', 'D')
    t = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', t).strip().lower()


def so(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def vnd(v):
    return f'{v:,.0f}'.replace(',', '.') if so(v) is not None else str(v)


def tim_cot(ws, cot):
    """Trả (dòng tiêu đề, cột mã, cột tên, [(KL, DG, TT)]). Lỗi thì ném ValueError có hướng dẫn."""
    from openpyxl.utils import column_index_from_string as ci
    for r in range(1, min(ws.max_row, 40) + 1):
        o = {c: kd(ws.cell(r, c).value) for c in range(1, ws.max_column + 1)}
        kl = [c for c, t in o.items() if t.startswith('khoi luong')]
        dg = [c for c, t in o.items() if t.startswith('don gia')]
        tt = [c for c, t in o.items() if t.startswith('thanh tien')]
        if not (kl and dg and tt) and not (cot and (kl or dg or tt)):
            continue
        ma = next((c for c, t in o.items() if t.startswith(('ma ', 'ma', 'so hieu')) and 'may' not in t), None)
        ten = next((c for c, t in o.items() if re.match(r'(ten|noi dung|dien giai|hang muc|danh muc)', t)), None)
        if cot:
            return r, ma, ten, [tuple(ci(x.strip().upper()) for x in b.split(':')) for b in cot.split(',')]
        if len(kl) != 1 or len(dg) != len(tt):
            raise ValueError(f'dòng tiêu đề {r} có {len(kl)} cột khối lượng, {len(dg)} đơn giá, {len(tt)} thành tiền: chỉ rõ bằng --cot')
        return r, ma, ten, [(kl[0], a, b) for a, b in zip(dg, tt)]
    raise ValueError('không thấy dòng tiêu đề có Khối lượng, Đơn giá, Thành tiền trong 40 dòng đầu: chỉ rõ --sheet, --cot')


def soat(ws, wv, cot=None, ma_hop_le=None, dung_sai=1.0):
    hang, c_ma, c_ten, cap = tim_cot(ws, cot)
    kq, so_dong, chua_luu = [], 0, []
    def them(muc, o, nd, hien='', dung=''):
        kq.append({'muc': muc, 'o': f'{ws.title}!{o}', 'noi_dung': nd, 'hien_tai': str(hien), 'doi_chieu': str(dung)})
    nhom = {tt: [] for _, _, tt in cap}   # dòng công việc kể từ dòng tổng trước
    for r in range(hang + 1, ws.max_row + 1):
        ten = str((ws.cell(r, c_ten).value if c_ten else '') or '').strip()
        ma = str((ws.cell(r, c_ma).value if c_ma else '') or '').strip()
        nhan = kd(ten) or kd(ma)
        la_tong = nhan.startswith(('tong', 'cong ', 'cong:')) or nhan == 'cong'
        co_dong = False
        for kl, dg, tt in cap:
            f, v = ws.cell(r, tt).value, wv.cell(r, tt).value
            o = ws.cell(r, tt).coordinate
            if la_tong:
                m = re.fullmatch(r'=SUM\(\$?[A-Z]+\$?(\d+):\$?[A-Z]+\$?(\d+)\)', str(f or '').replace(' ', '').upper())
                if m and nhom[tt]:
                    a, b = int(m[1]), int(m[2])
                    sot = [x for x in nhom[tt] if not a <= x <= b]
                    if sot:
                        them(LOI, o, f'Dòng tổng không gồm dòng {", ".join(map(str, sot))}', f, f'dòng {nhom[tt][0]} đến {nhom[tt][-1]}')
                elif so(f) is not None:
                    them(NHAC, o, 'Dòng tổng gõ số cứng, không phải công thức', vnd(f))
                elif f is not None and nhom[tt] and not m:
                    them(RO, o, 'Dòng tổng không phải một SUM đơn giản: kiểm tay phạm vi cộng', f)
                nhom[tt] = []
                continue
            fk, fd = ws.cell(r, kl).value, ws.cell(r, dg).value
            if fd is None and f is None:
                continue
            if fk is None and f is None:
                continue
            k, d = so(wv.cell(r, kl).value), so(wv.cell(r, dg).value)
            nhom[tt].append(r); co_dong = True
            for ten_cot, goc, gia in (('khối lượng', fk, k), ('đơn giá', fd, d), ('thành tiền', f, so(v))):
                if gia is not None:
                    continue
                if isinstance(goc, str) and goc.startswith('='):
                    chua_luu.append(ws.cell(r, {'khối lượng': kl, 'đơn giá': dg}.get(ten_cot, tt)).coordinate)
                else:
                    them(RO, o, f'{ten or ma}: không đọc được {ten_cot} (để trống hoặc không phải số)', goc if goc is not None else '')
            if isinstance(f, str) and f.startswith('='):
                khac = sorted({int(x) for x in re.findall(r"(?<![A-Za-z0-9_!'.])\$?[A-Z]{1,3}\$?(\d+)(?![\d(])", f.upper())} - {r})
                if khac:
                    them(LOI, o, f'{ten or ma}: công thức thành tiền trỏ sang dòng {", ".join(map(str, khac))}', f, f'dòng {r}')
            elif so(f) is not None:
                them(NHAC, o, f'{ten or ma}: thành tiền gõ số cứng', vnd(f))
            if None not in (k, d, so(v)) and abs(k * d - v) > dung_sai:
                them(LOI, o, f'{ten or ma}: thành tiền khác khối lượng x đơn giá', vnd(v), vnd(k * d))
        if co_dong:
            so_dong += 1
            if ma_hop_le is not None and c_ma:
                if not ma:
                    them(RO, ws.cell(r, c_ma).coordinate, f'{ten}: không có mã định mức')
                elif ma.upper() not in ma_hop_le:
                    them(RO, ws.cell(r, c_ma).coordinate, f'{ten}: mã không có trong danh mục đã nạp (mã tạm tính, mã cũ hoặc gõ sai)', ma)
    if chua_luu:
        them(RO, chua_luu[0], f'{len(chua_luu)} ô công thức chưa có kết quả lưu trong file ({", ".join(chua_luu[:10])}{"…" if len(chua_luu) > 10 else ""}): chưa so được thành tiền các dòng này; mở bằng Excel, lưu lại rồi soát lại')
    return kq, so_dong


def doc_ma(p):
    t = Path(p).read_text(encoding='utf-8-sig')
    ds = [x['code'] for x in json.loads(t)] if p.lower().endswith('.json') else t.split()
    if not ds:
        raise ValueError('danh mục mã trống')
    return {str(x).strip().upper() for x in ds}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Soát số học file dự toán Excel, chỉ đọc file gốc')
    ap.add_argument('file'); ap.add_argument('--sheet'); ap.add_argument('--cot'); ap.add_argument('--ma-hop-le')
    ap.add_argument('--out-dir', required=True)
    a = ap.parse_args(argv)
    try:
        from openpyxl import load_workbook
        wb, wv = load_workbook(a.file), load_workbook(a.file, data_only=True)
        if a.sheet and a.sheet not in wb.sheetnames:
            raise ValueError(f'không có sheet "{a.sheet}"; các sheet: {", ".join(wb.sheetnames)}')
        ma = doc_ma(a.ma_hop_le) if a.ma_hop_le else None
        ten = a.sheet or wb.active.title
        kq, n = soat(wb[ten], wv[ten], a.cot, ma)
        if not n:
            raise ValueError('không đọc được dòng công việc nào: kiểm lại --sheet, --cot')
    except Exception as e:
        print(f'KHÔNG SOÁT ĐƯỢC: {e}', file=sys.stderr); return 2
    dem = {m: sum(x['muc'] == m for x in kq) for m in (LOI, RO, NHAC)}
    out = Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    c = lambda s: str(s).replace('|', '/').replace('\n', ' ')
    md = ['# SOÁT FILE DỰ TOÁN: BẢN NHÁP (kỹ sư kiểm tra trước khi dùng)', '', f'- File: {c(Path(a.file).name)}, sheet {c(ten)}, {n} dòng công việc',
          f'- Kết quả: **{dem[LOI]} lỗi, {dem[RO]} cần làm rõ, {dem[NHAC]} nhắc**', '- Danh mục mã định mức: ' + (c(Path(a.ma_hop_le).name) if ma else 'chưa kiểm (không nạp danh mục)'),
          '- Chưa kiểm: giá vật liệu, hao phí, tỷ lệ chi phí, các sheet khác.', '', '| Mức | Ô | Nội dung | Hiện tại | Đối chiếu |', '|---|---|---|---|---|']
    md += [f"| {x['muc']} | {c(x['o'])} | {c(x['noi_dung'])} | {c(x['hien_tai'])} | {c(x['doi_chieu'])} |" for x in sorted(kq, key=lambda x: (LOI, RO, NHAC).index(x['muc']))]
    (out / 'soat-file-du-toan.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    (out / 'soat-file-du-toan.json').write_text(json.dumps({'file': Path(a.file).name, 'sheet': ten, 'so_dong': n, 'dem': dem, 'phat_hien': kq}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{n} dòng: {dem[LOI]} lỗi, {dem[RO]} cần làm rõ, {dem[NHAC]} nhắc -> {out / "soat-file-du-toan.md"}')
    return 1 if dem[LOI] or dem[RO] else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
