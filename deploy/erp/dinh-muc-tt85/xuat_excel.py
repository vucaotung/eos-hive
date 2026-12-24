#!/usr/bin/env python3
"""Xuất file Excel soát xét từ thay-doi.json do build_tt85.py tạo.

    python3 xuat_excel.py thay-doi.json dinh-muc-TT85-2027-soat-xet.xlsx
"""
import json, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

LOAI = {"material": "Vật liệu", "labor": "Nhân công", "equipment": "Máy"}
SIDE = Side(style="thin", color="BFBFBF")


def sheet(wb, name, title, head, rows, widths):
    ws = wb.create_sheet(name)
    ws["A1"] = title
    ws["A1"].font = Font(name="Times New Roman", size=13, bold=True)
    ws.append([])
    ws.append(head)
    for r in rows:
        ws.append(list(r))
    for c in ws[3]:
        c.font = Font(name="Times New Roman", size=11, bold=True)
        c.fill = PatternFill("solid", fgColor="D9E2F3")
    for row in ws.iter_rows(min_row=3, max_col=len(head)):
        for c in row:
            if c.row > 3:
                c.font = Font(name="Times New Roman", size=11)
            c.alignment = Alignment(wrap_text=True, vertical="center" if c.row == 3 else "top", horizontal="center" if c.row == 3 else None)
            c.border = Border(left=SIDE, right=SIDE, top=SIDE, bottom=SIDE)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A4"
    if rows:
        ws.auto_filter.ref = f"A3:{get_column_letter(len(head))}{ws.max_row}"
    ws.page_setup.orientation, ws.page_setup.paperSize, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 9, 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "3:3"
    return ws


def main():
    d = json.load(open(sys.argv[1], encoding="utf-8"))
    raw = {x["code"]: x for x in d["raw"]}
    sua = [(c, o, n) for k, c, o, n in d["changes"] if k == "sửa"]
    moi = [c for k, c, _, _ in d["changes"] if k == "mới"]
    dt = [c for c in moi if raw[c]["metadata"]["loai"] == "dinh_muc"]
    cp = [c for c in moi if raw[c]["metadata"]["loai"] == "cap_phoi"]
    wb = Workbook()
    wb.remove(wb.active)
    q = lambda x: f"{x:g}".replace(".", ",") if x is not None else ""

    def diff(o, n):
        rows, used = [], set()
        for t, name, u, v in o:
            m = next((i for i, r in enumerate(n) if i not in used and r[0] == t and r[1].lower().replace(" ", "") == name.lower().replace(" ", "")), None)
            if m is None:
                rows.append((t, name, u, v, None, "Bỏ"))
            else:
                used.add(m)
                w = n[m]
                rows.append((t, w[1], w[2] if u == w[2] else f"{u or '(trống)'} → {w[2]}", v, w[3],
                             "Giữ nguyên" if (u.lower(), v) == (w[2].lower(), w[3]) else "Sửa"))
        rows += [(t, name, u, None, v, "Thêm") for i, (t, name, u, v) in enumerate(n) if i not in used]
        return rows

    tong = [
        ("Văn bản", "Thông tư 85/2026/TT-BXD ngày 30/11/2026, sửa đổi, bổ sung Thông tư 38/2026/TT-BXD"),
        ("Hiệu lực", "Từ 15/01/2027 (Điều 2). Trước ngày này vẫn áp dụng TT 38 chưa sửa."),
        ("Chuyển tiếp (Điều 3)", "Dự toán đã phê duyệt trước ngày hiệu lực không phải phê duyệt lại. Gói thầu đã ký hợp đồng thi công thực hiện theo hợp đồng."),
        ("Vùng dữ liệu trên ERP", "VN_TT85_2027 (vùng mới). Vùng VN_TT38_2026 giữ nguyên."),
        ("Tổng số mã trong vùng mới", len(raw)),
        ("Mã sửa hao phí", len(sua)),
        ("Mã công tác mới", len(dt)),
        ("Mã cấp phối bê tông mới (C5–C7, theo cấp cường độ B)", len(cp)),
        ("Mã có thêm quy định áp dụng", len(d["noted"])),
        ("Mã sửa lỗi nhập liệu cũ", len(d["fixes"])),
        ("Mã còn lệch đơn vị, cần đối chiếu văn bản gốc", len({r[0] for r in d["soat"]})),
        ("Tài nguyên trong mã sửa/mới chưa có giá", len(d["missing"])),
        ("Cấp phối PL VII chưa nạp ERP", len(d["mix7"])),
        ("Nguồn", "https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/12/85-bxd.signed.pdf ; https://lawgical.vn/tra-cuu/van-ban/thong-tu-85-2026-tt-bxd"),
    ]
    sheet(wb, "Tổng hợp", "Cập nhật Thông tư 85/2026/TT-BXD vào bộ định mức TT 38/2026", ["Nội dung", "Giá trị"], tong, [52, 100])
    sheet(wb, "Mã sửa", "Mã đã có trong TT 38 được TT 85 sửa: trước và sau", ["Mã hiệu", "Công tác", "Loại", "Thành phần hao phí", "Đơn vị", "TT 38", "TT 85", "Thay đổi"],
          [(c, raw[c]["description"], LOAI[t], n, u, o, v, s) for c, old, new in sua for t, n, u, o, v, s in diff(old, new)], [12, 50, 12, 42, 16, 11, 11, 14])
    sheet(wb, "Công tác mới", "Công tác mới theo TT 85", ["Mã hiệu", "Công tác", "ĐVT", "Loại", "Thành phần hao phí", "Đơn vị", "Hao phí", "Ghi chú"],
          [(c, raw[c]["description"], raw[c]["metadata"]["don_vi_goc"], LOAI[k["type"]], k["name"], k["unit"], k["quantity"], " ".join(raw[c]["metadata"]["ghi_chu"]) if i == 0 else "")
           for c in dt for i, k in enumerate(raw[c]["components"])], [12, 55, 10, 12, 42, 10, 11, 50])
    cols = ["Xi măng", "Xi lò cao S95", "Cát vàng", "Đá dăm", "Nước"]
    sheet(wb, "Cấp phối C5-C7", "Cấp phối vữa bê tông theo cấp cường độ chịu nén (Phụ lục II), cho 1 m3", ["Mã hiệu", "Cấp phối", "Xi măng (kg)", "Xỉ lò cao S95 (kg)", "Cát vàng (m3)", "Đá dăm (m3)", "Nước (lít)", "Phụ gia"],
          [(c, raw[c]["description"].split(" / ", 1)[1], *[{k["name"]: k["quantity"] for k in raw[c]["components"]}.get(n) for n in cols],
            "".join(raw[c]["metadata"]["ghi_chu"]).replace("Phụ gia: ", "")) for c in cp], [10, 90, 12, 14, 12, 12, 11, 14])
    keys = list(dict.fromkeys(k for m in d["mix7"] for k in m["vals"]))
    sheet(wb, "Cấp phối PL VII", "Cấp phối vật liệu Phụ lục VII theo TT 85 (chưa nạp ERP)", ["Mã hiệu", "Nhóm", "Độ sụt / xi măng", "Cốt liệu", "Cấp / mác", *keys, "Phụ gia", "Liều dùng (%)"],
          [(m["code"], m["sec"], m["slump"], m["da"], m["cap"], *[m["vals"].get(k) for k in keys], m["phu_gia"], m["lieu"]) for m in d["mix7"]],
          [12, 50, 26, 34, 10, *[12] * len(keys), 13, 11])
    sheet(wb, "Quy định áp dụng", "Quy định áp dụng được TT 85 bổ sung", ["Phạm vi", "Công tác", "Quy định", "Căn cứ"],
          [(a, "", b, c) for a, b, c in d["guides"]] + d["noted"], [26, 50, 80, 24])
    sheet(wb, "Lỗi cũ đã sửa", "Lỗi nhập liệu của bộ TT 38, đã sửa trong vùng mới (vùng TT 38 vẫn còn lỗi)", ["Mã hiệu", "Công tác", "Lỗi và cách sửa"], d["fixes"], [12, 70, 65])
    sheet(wb, "Cần soát đơn vị", "Dòng lệch hoặc thiếu đơn vị có sẵn trong bộ TT 38, chưa sửa, cần đối chiếu văn bản gốc", ["Mã hiệu", "Công tác", "Phụ lục", "Thành phần hao phí", "Đơn vị đang ghi", "Hao phí"], d["soat"], [12, 70, 9, 42, 14, 11])
    sheet(wb, "Thiếu giá", "Tài nguyên trong mã sửa và mã mới chưa có giá", ["Tài nguyên", "Đơn vị", "Loại", "Mã dùng đến", "Giá (đ)"],
          [(n, u, LOAI[t], ", ".join(v), None) for n, u, t, v in d["missing"]], [48, 10, 12, 80, 16])
    for ws in wb:
        for row in ws.iter_rows(min_row=4):
            for c in row:
                if isinstance(c.value, float):
                    c.number_format = "#,##0.####"
    wb.save(sys.argv[2])
    print({ws.title: ws.max_row - 3 for ws in wb})


if __name__ == "__main__":
    main()
