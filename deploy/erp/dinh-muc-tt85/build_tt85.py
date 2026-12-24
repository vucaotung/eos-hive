#!/usr/bin/env python3
"""Hợp nhất sửa đổi của TT 85/2026/TT-BXD vào bộ định mức TT 38/2026 cho OpenConstructionERP.

    python3 build_tt85.py <TT38-erp-import.json[.gz]> <TT85-toan-van.txt> <bang-gia-bulk.json> <thư mục có quy_doi_phan_tram.py> <thư mục ra>

Ra: dinh-muc-TT85-2027-erp-import.json.gz (cả bộ, vùng VN_TT85_2027), bang-gia-TT85-erp-bulk.json,
thay-doi.json (nguồn cho file Excel). Vùng VN_TT38_2026 không bị đụng tới.

Bảng dự toán trong văn bản có ô gộp nên chép tay ở TABLES, rồi máy đối chiếu từng số với toàn văn.
Bảng cấp phối bê tông (C5xxx–C7xxx) và Phụ lục VII (11.xxxxx, 12.xxxxx) được đọc tự động.
"""
import collections, copy, gzip, json, os, re, sys

REGION = "VN_TT85_2027"
VB = "Thông tư 38/2026/TT-BXD, sửa đổi bởi Thông tư 85/2026/TT-BXD ngày 30/11/2026"
M, L, E = "material", "labor", "equipment"
TEN_PL = {"II": "Định mức dự toán xây dựng công trình",
          "IV": "Định mức dự toán lắp đặt máy và thiết bị công nghệ",
          "VI": "Định mức dự toán sửa chữa và bảo dưỡng công trình xây dựng"}


def T(nhom, pl, chuong, ten, dv, cols, rows, note=()):
    """cols: [(mã, nhãn cột)]; rows: [(loại, tên, đơn vị, [giá trị theo cột, None = '-'])]"""
    return dict(nhom=nhom, pl=pl, chuong=chuong, ten=ten, dv=dv, cols=cols, rows=rows, note=list(note))


VLK, MK = (M, "Vật liệu khác", "%"), (E, "Máy khác", "%")
NC = lambda n: (L, f"Nhân công nhóm {n}", "công")
R = lambda head, *v: (*head, list(v))
GO_SAT_BT = ["Tà vẹt gỗ, tà vẹt sợi tổng hợp", "Tà vẹt sắt", "Tà vẹt bê tông DƯL"]
KHO3 = ["Đường 1,00m", "Đường 1,435m", "Đường lồng"]
N95 = "Tà vẹt bê tông thường: áp dụng định mức tà vẹt bê tông DƯL, hao phí nhân công nhân hệ số 0,95."
RAY = ["Chiều dài ray ≤ 12,5m, R ≤ 500", "Chiều dài ray ≤ 12,5m, R > 500", "Chiều dài ray ≤ 25m, R ≤ 500", "Chiều dài ray ≤ 25m, R > 500"]
P50 = "Lắp ray P50: hao phí nhân công nhân hệ số 1,1."
VUON = "Hao phí vật liệu xác định theo hồ sơ thiết kế. Chưa bao gồm công tác thi công móng cột."


def ray(goc, nen, nc, note):
    return T(f"SE.473{goc}0", "VI", "III", f"Lắp ray P43 trên {nen}", "1 thanh",
             [(f"SE.473{goc}{i+1}", RAY[i]) for i in range(4)],
             [R((M, "Ray", "thanh"), 1, 1, 1, 1), R((M, "Lập lách", "đôi"), 1, 1, 1, 1),
              R((M, "Bu lông, rông đen", "cái"), 6, 6, 6, 6), R(VLK, .5, .5, .5, .5), R(NC(3), *nc)], note)


def lap_tv(goc, ten, cols, nc):
    n = len(cols)
    return T(f"SE.472{goc}0", "VI", "III", ten, "1 cái", [(f"SE.472{goc}{i+1}", c) for i, c in enumerate(cols)],
             [R((M, "Tà vẹt", "cái"), *[1] * n), R((M, "Phụ kiện tà vẹt đồng bộ", "bộ"), *[1] * n),
              R(VLK, *[.5] * n), R(NC(3), *nc)], [N95])


TABLES = [
    # Phụ lục I TT85 -> Phụ lục II TT38
    T("AC.43200", "II", "III", "Thi công cọc xi măng đất hàm lượng xi măng 180kg/m3, đường kính D1600mm bằng công nghệ RAS", "10m",
      [("AC.43210", "")],
      [R((M, "Xi măng", "kg"), 3798), R((M, "Nước", "m3"), 3.798), R(VLK, 5), R(NC(2), .957),
       R((E, "Máy khoan cọc xi măng đất 120 tấn, đầu khoan RAS 180 kW", "ca"), .153), R((E, "Máy bơm vữa 15-24 m3/h", "ca"), .183),
       R((E, "Trạm trộn vữa xi măng 24 m3/h", "ca"), .264), R((E, "Hệ thống kiểm soát khoan RAS", "ca"), .153), R(MK, 5)],
      ["Hàm lượng xi măng khác 180kg/m3: hao phí xi măng nhân tỷ lệ hàm lượng mới / 180. Nước và xi măng trộn tỷ lệ 1:1."]),
    T("AD.32600", "II", "IV", "Lắp đặt cột và biển báo", "1 cái",
      [("AD.32610", "Biển có 01 cột chống, diện tích 0,8m2≤S≤2m2"), ("AD.32620", "Biển có 02 cột chống, diện tích 1m2≤S≤3m2"),
       ("AD.32630", "Biển có 04 cột chống, diện tích 3m2≤S≤8m2"), ("AD.32640", "Biển có 06 cột chống, diện tích 7m2≤S≤15m2")],
      [R((M, "Biển báo", "cái"), 1, 1, 1, 1), R((M, "Cột biển báo", "cái"), 1, 2, 2, 3), R((M, "Cột chống xiên", "cái"), None, None, 2, 3),
       R(NC(2), .61, .70, .85, 1.02), R((E, "Cần trục ôtô 5 t", "ca"), .110, .122, .151, .177), R(MK, 2, 2, 2, 2)], [VUON]),
    T("AD.32700", "II", "IV", "Lắp đặt cột và biển báo cần vươn", "1 cái",
      [("AD.32710", "Biển báo có diện tích 10m2≤S≤20m2"), ("AD.32720", "Biển báo có diện tích 20m2<S≤30m2")],
      [R((M, "Biển báo (gồm cần vươn)", "cái"), 1, 1), R((M, "Cột biển báo cần vươn", "cái"), 1, 1), R(NC(2), 1.27, 1.32),
       R((E, "Cần trục ôtô 10 t", "ca"), .498, .513), R(MK, 2, 2)],
      [VUON, "Biển trên 30m2: áp dụng AD.32720, nhân công và máy thi công nhân hệ số 1,05."]),
    T("AD.33200", "II", "IV", "Lắp đặt tiêu phản quang trên tôn lượn sóng, trên bề mặt bê tông", "10 cái",
      [("AD.33210", "Tôn lượn sóng"), ("AD.33220", "Bề mặt bê tông")],
      [R((M, "Tiêu phản quang", "cái"), 10, 10), R((M, "Bu lông M12x30", "cái"), 10, 10), R(NC(2), .090, .140),
       R((E, "Máy khoan bê tông cầm tay 0,62 kW", "ca"), None, .020), R((E, "Máy siết bu lông", "ca"), None, .007)]),
    T("AD.34410", "II", "IV", "Lắp đặt dải phân cách mềm bằng cột cao su", "1 cột", [("AD.34410", "")],
      [R((M, "Cột cao su", "cột"), 1), R((M, "Bu lông M12x100", "cái"), 3), R(NC(2), .06),
       R((E, "Máy khoan bê tông cầm tay 0,62 kW", "ca"), .007), R((E, "Máy siết bu lông", "ca"), .002)]),
    T("AF.88410", "II", "VI", "Gia công ván khuôn, hệ treo đỡ ván khuôn dầm cầu đúc hẫng", "1m2 bề mặt bê tông", [("AF.88410", "")],
      [R((M, "Thép hình", "kg"), 3.683), R((M, "Thép tấm", "kg"), 1.786), R((M, "Que hàn", "kg"), 1.5), R(VLK, 1.5), R(NC(2), .88),
       R((E, "Máy hàn 23 kW", "ca"), .375), R((E, "Máy cắt uốn 5 kW", "ca"), .020), R((E, "Máy khoan đứng 4,5 kW", "ca"), .020),
       R((E, "Máy nén khí 600 m3/h", "ca"), .020), R((E, "Máy mài 2,7 kW", "ca"), .015), R(MK, 5)]),
    T("AL.19300", "II", "XI", "Cắt vát tạo mép khe bê tông xi măng", "10m", [("AL.19310", "")],
      [R((M, 'Lưỡi cắt chuyên dụng 12" x 250mm x 1"', "cái"), .050), R((M, "Nước", "m3"), .120), R(NC(2), .35),
       R((E, "Máy cắt vát 20,5 cv", "ca"), .065), R((E, "Máy nén khí 600 m3/h", "ca"), .018), R(MK, 1)],
      ["Đơn vị tính định mức xác định cho 10m khe bê tông đã có sẵn."]),
    T("AL.61100", "II", "XI", "Lắp dựng, tháo dỡ dàn giáo ngoài", "100m2",
      [("AL.61110", "Chiều cao ≤ 16m"), ("AL.61120", "Chiều cao ≤ 50m"), ("AL.61130", "Chiều cao > 50m")],
      [R((M, "Gỗ ván", "m3"), .035, .04, .05), R((M, "Giáo thép", "kg"), 9.5, 9.5, 9.5), R((M, "Thép tròn Φ≤18", "kg"), 1.5, 2, 2.5),
       R((M, "Thép hình", "kg"), 3, 3.5, 4.5), R(VLK, 10, 15, 20), R(NC(1), 5.5, 6.5, 7.2),
       R((E, "Cần trục tháp 25 t", "ca"), .015, .018, None), R((E, "Cần trục tháp 40 t", "ca"), None, None, .020), R(MK, 5, 5, 5)]),
    T("AL.61200", "II", "XI", "Lắp dựng, tháo dỡ dàn giáo trong có chiều cao > 3,6m", "100m2",
      [("AL.61210", "Chiều cao 3,6m"), ("AL.61220", "Mỗi 1,2m tăng thêm")],
      [R((M, "Gỗ ván", "m3"), .036, None), R((M, "Giáo thép", "kg"), 9.5, 2.12), R(VLK, 20, None), R(NC(1), 3.5, .96)]),
    # Phụ lục II TT85 -> Phụ lục IV TT38
    T("ML.03200", "IV", "XI", "Lắp đặt máy phát tuabin thủy lực > 50 tấn", "1 tấn",
      [("ML.03201", "Máy phát có khối lượng ≤100 tấn"), ("ML.03202", "Máy phát có khối lượng ≤150 tấn"), ("ML.03203", "Máy phát có khối lượng ≤200 tấn")],
      [R((M, "Mỡ các loại", "kg"), 2.668, 2.541, 2.420), R((M, "Dầu các loại", "kg"), 3.087, 2.940, 2.800), R((M, "Thép các loại", "kg"), 4.123, 3.927, 3.740),
       R((M, "Que hàn", "kg"), 1.482, 1.411, 1.344), R((M, "Que hàn đồng", "kg"), .110, .105, .100), R((M, "Khí gas", "kg"), .308, .294, .280),
       R((M, "Ôxy", "chai"), .154, .147, .140), R((M, "Khí argon", "bình"), .001, .001, .001), R((M, "Đồng lá", "kg"), .088, .084, .080),
       R((M, "Dây chì", "kg"), .198, .189, .180), R((M, "Bu lông", "bộ"), 10.297, 9.807, 9.340), R((M, "Gỗ nhóm 4", "m3"), .022, .021, .020),
       R(VLK, 7, 7, 7), R(NC(4), 75.59, 71.99, 68.57), R((E, "Cầu trục 250 t (V.hành)", "ca"), .397, .378, .360), R((E, "Cần cẩu 40 t", "ca"), .170, .162, .154),
       R((E, "Máy hàn điện 50 kW", "ca"), 1.023, .974, .928), R((E, "Máy hàn hơi 1000 l/h", "ca"), .281, .268, .255), R(MK, 2, 2, 2)]),
    T("MO.01500", "IV", "XIV", "Lắp đặt đường ống thép áp lực trong hầm nhà máy thủy điện", "1 tấn",
      [("MO.01501", "Đoạn nằm ngang"), ("MO.01502", "Đoạn đứng, nghiêng")],
      [R((M, "Mỡ các loại", "kg"), .042, .042), R((M, "Thép các loại", "kg"), 8.805, 8.805), R((M, "Que hàn", "kg"), 3.84, 3.84),
       R((M, "Que hàn than", "kg"), .108, .108), R((M, "Khí gas", "kg"), .766, .766), R((M, "Ôxy", "chai"), .383, .383), R((M, "Đá mài", "viên"), .315, .315),
       R(VLK, 1, 1), R(NC(4), 34.45, 41.34), R((E, "Cần cẩu 25 t", "ca"), .148, .165), R((E, "Ôtô đầu kéo 150 cv", "ca"), .203, .226),
       R((E, "Rơ moóc 15 t", "ca"), .203, .226), R((E, "Máy hàn điện 50 kW", "ca"), 1.279, 1.421), R((E, "Máy nén khí 600 m3/h", "ca"), .126, .141),
       R((E, "Máy mài 1,0 kW", "ca"), .260, .289), R((E, "Tời điện 5 t", "ca"), 1.489, 1.654), R(MK, 1, 1)],
      ["Đoạn ống có độ dốc ≤ 15° tính là ống nằm ngang, > 15° đến 90° tính là ống nghiêng."]),
    # Phụ lục III TT85 -> Phụ lục VI TT38
    T("SE.35300", "VI", "III", "Thay thế tủ điều khiển đèn tín hiệu giao thông", "1 tủ", [("SE.35310", "")],
      [R((M, "Tủ điều khiển đèn tín hiệu", "bộ"), 1), R((L, "Kỹ sư", "công"), .125), R(NC(4), 1.54)]),
    T("SE.35400", "VI", "III", "Thay thế vỏ tủ điều khiển đèn tín hiệu giao thông", "1 vỏ tủ", [("SE.35410", "")],
      [R((M, "Vỏ tủ điều khiển đèn tín hiệu", "cái"), 1), R((L, "Kỹ sư", "công"), .06), R(NC(4), 1.22)]),
    T("SE.44440", "VI", "III", "Tháo dỡ ghi", "1 bộ", [(f"SE.4444{i+1}", k.replace("Đường", "Đường khổ") if i < 2 else k) for i, k in enumerate(KHO3)],
      [R(NC(3), 13.043, 15.478, 18.435)]),
    T("SE.44450", "VI", "III", "Thay ray hộ luân ghi (ray chân thỏ)", "1 thanh", [("SE.44451", "")],
      [R((M, "Ray hộ luân", "thanh"), 1), R((M, "Đệm", "cái"), 7), R((M, "Củ đậu", "cái"), 5), R((M, "Suốt", "cái"), 10),
       R((M, "Đinh tirơpông", "cái"), 28), R((M, "Móng trâu", "cái"), 4), R(VLK, .5), R(NC(3), 3.65)]),
    T("SE.45300", "VI", "III", "Làm lại nền đá lòng đường", "1m",
      [(f"SE.4531{i+1}", f"Tà vẹt gỗ, tà vẹt sợi tổng hợp - {k}") for i, k in enumerate(KHO3)] + [("SE.45321", "Tà vẹt sắt")]
      + [(f"SE.4533{i+1}", f"Tà vẹt bê tông các loại - {k}") for i, k in enumerate(KHO3)],
      [R(NC(2), 1.35, 1.6, 2.25, 1.35, 1.41, 1.66, 2.33)], ["Đường lắp ray thứ 3, ray hộ bánh: hao phí nhân công nhân hệ số 1,05."]),
    T("SE.45400", "VI", "III", "Nâng, giật, chèn đường", "1 tà vẹt",
      [("SE.45411", GO_SAT_BT[0]), ("SE.45412", "Tà vẹt sắt"), ("SE.45413", "Tà vẹt bê tông các loại")],
      [R(NC(3), .232, .252, .301), R((E, "Kích 15 t", "ca"), .012, .013, .016), R((E, "Máy thủy bình", "ca"), .002, .002, .002),
       R((E, "Máy toàn đạc", "ca"), .001, .001, .001)], ["Đường lồng, ray thứ 3, ray hộ bánh: hao phí nhân công nhân hệ số 1,05."]),
    T("SE.45500", "VI", "III", "Làm vai đá đường sắt", "1m", [("SE.45511", "Khổ 1000mm"), ("SE.45512", "Khổ 1435mm và khổ lồng")], [R(NC(2), .030, .032)]),
    T("SE.45600", "VI", "III", "Làm lại nền đá ghi", "1 bộ", [(f"SE.4561{i+1}", k) for i, k in enumerate(KHO3)], [R(NC(2), 24.25, 29.05, 35.09)]),
    T("SE.45700", "VI", "III", "Nâng, giật, chèn ghi", "1 bộ", [(f"SE.4571{i+1}", k) for i, k in enumerate(KHO3)],
      [R(NC(3), 4.397, 7.547, 7.652), R((E, "Kích 15 t", "ca"), .210, .210, .210)]),
    T("SE.47110", "VI", "III", "Tháo ray", "10m ray", [(f"SE.4711{i+1}", "Ray đặt trên " + k[0].lower() + k[1:]) for i, k in enumerate(GO_SAT_BT)],
      [R(NC(3), .696, .703, .804)], ["Ray đặt trên tà vẹt bê tông thường: áp dụng định mức trên tà vẹt bê tông DƯL, hao phí nhân công nhân hệ số 0,95."]),
    T("SE.47120", "VI", "III", "Tháo tà vẹt trên đường khổ 1,00m", "1 cái", [(f"SE.4712{i+1}", k) for i, k in enumerate(GO_SAT_BT)], [R(NC(3), .148, .165, .287)], [N95]),
    T("SE.47130", "VI", "III", "Tháo tà vẹt trên đường khổ 1,435m", "1 cái", [("SE.47131", GO_SAT_BT[0]), ("SE.47132", GO_SAT_BT[2])], [R(NC(3), .261, .339)], [N95]),
    T("SE.47140", "VI", "III", "Tháo tà vẹt trên đường lồng", "1 cái", [("SE.47141", GO_SAT_BT[0]), ("SE.47142", GO_SAT_BT[2])], [R(NC(3), .299, .496)], [N95]),
    lap_tv(1, "Lắp tà vẹt trên đường khổ 1,00m", GO_SAT_BT, [.226, .235, .330]),
    lap_tv(2, "Lắp tà vẹt trên đường khổ 1,435m", [GO_SAT_BT[0], GO_SAT_BT[2]], [.27, .40]),
    lap_tv(3, "Lắp tà vẹt trên đường lồng", [GO_SAT_BT[0], GO_SAT_BT[2]], [.313, .69]),
    ray(1, "tà vẹt gỗ, tà vẹt sợi tổng hợp", [1.13, .94, 2.06, 1.42], [P50]),
    ray(2, "tà vẹt sắt", [1.57, 1.30, 2.85, 1.98], [P50]),
    ray(3, "tà vẹt bê tông dự ứng lực", [2.25, 1.87, 3.31, 2.83], [P50, "Ray trên tà vẹt bê tông thường: hao phí nhân công nhân hệ số 0,95."]),
    T("SE.51100", "VI", "III", "Lắp mới hệ mặt cầu và tháo dỡ hệ mặt cầu cũ", "1m2",
      [("SE.51111", "Lắp mới hệ mặt cầu"), ("SE.51121", "Tháo dỡ hệ mặt cầu cũ")],
      [R((M, "Thép hình", "kg"), 31.31, None), R((M, "Tà vẹt cầu", "cái"), 3.17, None), R((M, "Đinh crămpông", "cái"), 19.02, None),
       R((M, "Ôxy", "chai"), .02, .03), R((M, "Khí gas", "kg"), .01, .01), R((M, "Bu lông móc cầu", "cái"), 6.34, None),
       R((M, "Bu lông phòng xô", "cái"), .78, None), R((M, "Ván tuần cầu", "m3"), .01, None), R((M, "Đinh 10 cm", "kg"), .15, None),
       R(VLK, 5, None), R(NC(3), 5.77, 2.74), R((E, "Máy khoan 4,5 kW", "ca"), .038, None), R(MK, 2, None)]),
    T("SE.51200", "VI", "III", "Di chuyển, nâng hạ dầm cầu thép, chiều dài dầm ≤ 30m", "1 dầm",
      [("SE.51211", "Di chuyển dầm cầu"), ("SE.51221", "Nâng hạ dầm cầu")],
      [R((M, "Ray", "kg"), 3.98, None), R((M, "Lập lách", "bộ"), .08, None), R((M, "Gỗ kê", "m2"), .02, .097),
       R((M, "Đinh crămpông", "cái"), 5.8, None), R((M, "Đinh đỉa", "cái"), None, 7.3), R(NC(3), 9.68, 16.05)]),
    T("SE.53111", "VI", "III", "Đắp bao tải đất, cát", "1m3", [("SE.53111", "")],
      [R((M, "Đất (cát)", "m3"), 1.22), R((M, "Bao tải dứa (1m x 0,6m)", "cái"), 24), R(VLK, 1), R(NC(1), 1.26)],
      ["Đất (cát) là thể tích vật liệu ở trạng thái nở rời tại nơi xúc khi đóng bao."]),
]

# Quy định áp dụng sửa đổi, bổ sung, hao phí giữ nguyên: (tiền tố mã, ghi chú, căn cứ)
NOTES = [
    ("AC.124", "TT85 sửa thành phần công việc: gồm cả lắp đặt và tháo hệ thép hình định vị cọc, vận chuyển cọc trong phạm vi 30m.", "Phụ lục I, khoản 2"),
    ("AF.25", "Đoạn cọc khoan nhồi có ống chống tạm, ống vách để lại: mức hao hụt vữa bê tông bằng 5%.", "Phụ lục I, khoản 8"),
    ("AF.35", "Đoạn cọc khoan nhồi có ống chống tạm, ống vách để lại: mức hao hụt vữa bê tông bằng 5%.", "Phụ lục I, khoản 9"),
    ("AG.521", "Di chuyển dầm bằng xe goòng đến vị trí lao lắp tính riêng theo AG.52200. Chưa bao gồm lắp dựng, tháo dỡ thiết bị cẩu lao dầm.", "Phụ lục I, khoản 14"),
    ("MO.016", "Đoạn ống có độ dốc ≤ 15° tính là ống nằm ngang, > 15° đến 90° tính là ống nghiêng.", "Phụ lục II, khoản 3"),
]
GUIDES = [
    ("Chương II PL II (trước Bảng 2.1)", "Đào đất bằng máy đào gầu nhỏ hơn 0,4m3: áp dụng định mức máy đào gầu 0,4m3 tương ứng.", "Phụ lục I, khoản 1"),
    ("Cấp phối vữa bê tông, PL II", "Mác bê tông theo mẫu lập phương 150mm (TCVN 3118:2022). Phụ gia: dẻo hóa 0,5–0,8%, siêu dẻo 0,5–1%, SDC 0,5–1,5% khối lượng xi măng.", "Phụ lục I, khoản 11"),
    ("Bê tông chống thấm, PL II", "Xi măng +5%, cát +12%, đá giảm tương ứng. Áp dụng cả cho cấp B12,5-W2 đến B30-W10. Cấp phối có xỉ S95 (C4xxx, C7xxx) không điều chỉnh.", "Phụ lục I, khoản 13"),
    ("Bê tông cát mịn, PL II", "Xi măng +5%, cát -12%, đá tăng tương ứng; cho mác ≤ M300, cấp ≤ B25.", "Phụ lục I, khoản 13"),
    ("Bê tông chịu uốn, PL II", "Xi măng +5%, cát +12%, đá giảm tương ứng; tính theo mác (bảng 1.1, 1.2).", "Phụ lục I, khoản 13"),
    ("Bê tông không co ngót, PL II", "Xi măng +5%, phụ gia nở trung bình 6% lượng xi măng, cát giảm tương ứng.", "Phụ lục I, khoản 13"),
    ("Sửa chữa trong hầm đường sắt đang khai thác, PL VI", "Hao phí nhân công định mức sửa chữa nhân hệ số 1,15.", "Phụ lục III, khoản 1"),
    ("PL VI", "Chương III đổi tên thành “Công tác sửa chữa công trình giao thông”.", "Phụ lục III, khoản 2"),
]


def vn(s):
    s = s.strip()
    return float(s.replace(".", "").replace(",", ".")) if "," in s else float(s)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def split_admix(s):
    return re.findall(r"dẻo hóa|siêu dẻo|SDC|-", s)


def parse_mix(text):
    """Đọc các bảng cấp phối. Ô phụ gia gộp cho cả nhóm đá: n nhãn ứng với n dòng cuối của nhóm."""
    out, sec, slump, hdr, da, group = [], "", "", [], "", []

    def flush():
        if not group:
            return
        lab, dose = group[0].pop("_lab"), group[0].pop("_dose")
        for g in group[1:]:
            lab, dose = lab or g["_lab"], dose or g["_dose"] or []
            g.pop("_lab"), g.pop("_dose")
        assert len(lab) <= len(group), (group[0]["code"], lab)
        for g, a in zip(group[len(group) - len(lab):], lab):
            g["phu_gia"] = "" if a == "-" else a
        if dose:
            assert len(dose) == len(group), (group[0]["code"], dose)
            for g, a in zip(group, dose):
                g["lieu"] = None if a == "-" else vn(a)
        group.clear()

    for ln in text.splitlines():
        if not ln.startswith("|"):
            m = re.match(r"^(1\.[456]\.|11\.\d\d000)\s*(ĐỊNH MỨC.+)", ln)
            if m:
                flush(); sec = f"{m[1]} {m[2]}"
            m = re.match(r"^(1\.\d\.\d\.|11\.\d{5})\s*(Độ .+)", ln)
            if m:
                flush(); slump = f"{m[1]} {m[2]}"
            continue
        c = cells(ln)
        if any("Xi măng (kg)" == x for x in c):
            hdr = [x for x in c if x and not x.startswith("Phụ gia")]
            continue
        if re.match(r"^(C[567]\d{3}|11\.\d{5})$", c[0]):
            if c[1]:
                flush(); da = c[1]
            n = len(hdr)
            vals = [vn(x) for x in c[3:3 + n]]
            tail = c[3 + n:]
            doc = {"code": c[0], "sec": sec, "slump": slump, "da": da, "cap": c[2], "vals": dict(zip(hdr, vals)),
                   "phu_gia": "", "lieu": None, "_lab": [], "_dose": []}
            if len(tail) == 2:   # Phụ lục VII cát nghiền: liều (%), loại
                doc["_dose"], doc["_lab"] = tail[0].split(), split_admix(tail[1])
                if tail[0] and len(doc["_dose"]) == 1:
                    doc["lieu"], doc["_dose"] = vn(tail[0]), []
            elif tail:
                doc["_lab"] = split_admix(tail[0])
            group.append(doc)
        elif re.match(r"^12\.10\d{3}$", c[0]):
            flush()
            da = c[1] or da
            out.append({"code": c[0], "sec": "Cấp phối vữa xi măng sử dụng cát nghiền", "slump": "PCB 30" if c[0] < "12.102" else "PC 40 và PCB 40",
                        "da": da, "cap": "M" + c[2], "vals": dict(zip(["Xi măng (kg)", "Cát nghiền (m3)", "Nước (lít)"], map(vn, c[3:6]))), "phu_gia": "", "lieu": None})
            continue
        else:
            continue
        out.append(doc)
    flush()
    return out


def norm(s):
    return re.sub(r"[\s.]", "", s.lower())


def main():
    src, txt, prices, scr, outdir = sys.argv[1:6]
    base = json.load((gzip.open if src.endswith(".gz") else open)(src, "rt", encoding="utf-8"))
    text = open(txt, encoding="utf-8").read()
    pr = json.load(open(prices, encoding="utf-8"))
    pr = pr["items"] if isinstance(pr, dict) else pr
    sys.path.insert(0, scr)
    import quy_doi_phan_tram as qd
    price = {r["resource_key"]: float(r["unit_price"]) for r in pr}

    # tên tài nguyên: dùng đúng cách viết đã có trong bộ TT38 để khớp giá
    use = collections.Counter((c["type"], c["name"], c["unit"]) for x in base for c in x["components"])
    known = {}
    for (t, n, u), k in sorted(use.items(), key=lambda kv: (qd.key(kv[0][1]) in price, kv[1])):
        known[(t, norm(n), u)] = n
    renamed = {}

    def comp(t, n, u, q):
        k = known.get((t, norm(n), u))
        if k and k != n:
            renamed[n] = k
        return {"name": k or n, "code": "", "unit": u, "quantity": float(q), "type": t}

    def item(code, desc, dv, pl, chuong, nhom, loai, comps, note):
        return {"code": code, "description": desc, "descriptions": {"vi": desc}, "unit": re.sub(r"^1\s*(?=(m|cái|tấn|bộ|thanh|cột|tủ|vỏ|tà|dầm))", "", dv),
                "rate": "0", "currency": "VND", "source": "TT85/2026/TT-BXD", "region": REGION,
                "classification": {"dinh_muc_vn": code, "phu_luc": pl, "chuong": chuong}, "components": comps,
                "tags": ["dinh-muc", "TT38-2026", "TT85-2026", f"phu-luc-{pl}", loai],
                "metadata": {"van_ban": VB, "phu_luc": pl, "ten_phu_luc": TEN_PL[pl], "chuong": chuong, "ma_nhom": nhom,
                             "don_vi_goc": dv, "loai": loai, "ghi_chu": note, "chua_gom_TT85": False}}

    # 1. Kiểm từng số chép tay có trong đoạn văn bản của đúng bảng đó
    for t in TABLES:
        i = text.index(t["nhom"] + " ", text.index("Phụ lục I SỬA"))
        while not re.search(r"^\|", text[i:i + 2500], re.M) or text[i - 1] not in '“\n"':
            i = text.index(t["nhom"] + " ", i + 5)
        j = min([k for k in (text.find("”.", i), ) if k > 0] or [i + 6000])
        seg = collections.Counter(vn(x) for x in re.findall(r"(?<![\w.,])\d+(?:[.,]\d+)?(?![\w])", text[i:j].replace("3.798 ", "3798 ")))
        for ty, n, u, vals in t["rows"]:
            for v in vals:
                assert v is None or float(v) in seg, (t["nhom"], n, v)

    # 2. Bộ TT38, chuyển vùng
    items = {}
    for x in copy.deepcopy(base):
        x["region"] = REGION
        x["metadata"].update(chua_gom_TT85=False, van_ban=VB)
        x["tags"] = [*x["tags"], "TT85-2026"] if "TT85-2026" not in x["tags"] else x["tags"]
        items[x["code"]] = x
    old = {x["code"]: x for x in base}

    # 3. Sửa lỗi tách bảng có sẵn trong bộ TT38
    fixes = []
    TACH = {"SB.72410": [(M, "Tấm nhựa+khung xương", "m2"), VLK, NC(3)],
            "SB.73811": [(M, "Gỗ xẻ", "m3"), (M, "Đinh các loại", "kg"), NC(3)],
            "SB.73812": [(M, "Gỗ xẻ", "m3"), (M, "Đinh các loại", "kg"), NC(3)],
            "SF.11511": [(M, "Tấm bê tông (40x40) cm", "tấm"), (M, "Vữa xi măng", "m3"), NC(1)]}
    for code, x in items.items():
        c = x["components"]
        if code.startswith("AA.2251") and len(c) == 80 and c == c[:8] * 10:
            x["components"] = c[:8]
            fixes.append((code, x["description"], "Hao phí bị lặp 10 lần (80 dòng), giữ lại 8 dòng"))
        if code in TACH:
            assert [k["unit"] for k in c] == [h[2] for h in TACH[code]], code
            x["components"] = [comp(*h, k["quantity"]) for h, k in zip(TACH[code], c)]
            fixes.append((code, x["description"], "Tên vật liệu và nhân công bị dính vào nhau, tách lại 3 dòng"))

        am = [k for k in c if k["quantity"] < 0]
        if am:
            if code.startswith("AF.35"):  # dấu "-" (không dùng) ở cột trên cạn bị đọc thành -1
                assert [(k["name"], k["quantity"]) for k in am] == [("Tàu kéo 150 cv", -1.0)], code
                x["components"] = [k for k in c if k["quantity"] >= 0]
                fixes.append((code, x["description"], 'Tàu kéo 150 cv ghi -1 ca (dấu "-" nghĩa là không dùng), bỏ dòng này'))
            else:
                assert code == "AG.21321" and am[0]["quantity"] == -1.06, code
                am[0]["quantity"] = 1.06
                fixes.append((code, x["description"], "Tấm mái D5 ghi -1,06 m2, sửa thành 1,06 m2"))
        for k in x["components"]:
            if k["name"] == "Vât liệu khác":
                k["name"] = "Vật liệu khác"
                fixes.append((code, x["description"], 'Lỗi gõ "Vât liệu khác" làm dòng 5% không được tính'))

    # 4. TT85: bảng dự toán
    changes = []
    sig = lambda x: [(c["type"], c["name"], c["unit"], c["quantity"]) for c in x["components"]]
    for t in TABLES:
        for i, (code, label) in enumerate(t["cols"]):
            comps = [comp(ty, n, u, v[i]) for ty, n, u, v in t["rows"] if v[i] is not None]
            desc = t["ten"] + (f" - {label}" if label else "")
            new = item(code, desc, t["dv"], t["pl"], t["chuong"], t["nhom"], "dinh_muc", comps, t["note"])
            if code in old:
                new["description"], new["descriptions"], new["unit"] = old[code]["description"], old[code]["descriptions"], old[code]["unit"]
            changes.append(("sửa" if code in old else "mới", code, sig(old[code]) if code in old else None, sig(new)))
            items[code] = new
    # 5. TT85: cấp phối theo cấp cường độ
    mix = parse_mix(text)
    NAMES = {"Xi măng (kg)": ("Xi măng", "kg"), "Xỉ S95 (kg)": ("Xi lò cao S95", "kg"), "Cát vàng (m3)": ("Cát vàng", "m3"),
             "Đá dăm (m3)": ("Đá dăm", "m3"), "Nước (lít)": ("Nước", "lít")}
    for m in mix:
        if not m["code"].startswith("C"):
            continue
        assert m["code"] not in old, m["code"]
        desc = f"ĐỊNH MỨC CẤP PHỐI VỮA BÊ TÔNG - 1. BÊ TÔNG THÔNG THƯỜNG / {m['sec'].replace('ĐỊNH MỨC CẤP PHỐI', 'Cấp phối').replace('VỮA BÊ TÔNG SỬ DỤNG XI MĂNG', 'vữa bê tông sử dụng xi măng')} / {m['slump']} / {m['da']} - Cấp cường độ chịu nén - {m['cap']}"
        comps = [comp(M, *NAMES[k], v) for k, v in m["vals"].items()]
        items[m["code"]] = item(m["code"], desc, "1m3", "II", "VI", "", "cap_phoi", comps, [f"Phụ gia: {m['phu_gia']}"] if m["phu_gia"] else [])
        changes.append(("mới", m["code"], None, sig(items[m["code"]])))
    # 6. TT85: ghi chú áp dụng
    noted = []
    for pre, note, cc in NOTES:
        hit = [c for c in items if c.startswith(pre)]
        assert hit, pre
        for c in hit:
            items[c]["metadata"]["ghi_chu"] = [*items[c]["metadata"]["ghi_chu"], "TT85: " + note]
            noted.append((c, items[c]["description"], note, cc))
    # 7. Như bộ đang chạy trên ERP: nước tính theo m3 là tài nguyên riêng, dòng % đổi thành tiền
    for x in items.values():
        for c in x["components"]:
            if c["name"] == "Nước" and c["unit"] == "m3":
                c["name"] = "Nước (m3)"
    full = sorted(items.values(), key=lambda x: (["I", "II", "III", "IV", "V", "VI"].index(x["metadata"]["phu_luc"]), x["code"]))
    raw = copy.deepcopy(full)
    ch, names, stats = qd.run(full, price)
    conv = {it["code"]: comps for it, comps in ch}
    for x in full:
        x["components"] = conv.get(x["code"], x["components"])
    have = {r["resource_key"] for r in pr}
    extra = [r for r in qd.price_rows(names) if r["resource_key"] not in have]
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "dinh-muc-TT85-2027-erp-import.json.gz"), "wb") as f, gzip.GzipFile(fileobj=f, mode="wb", mtime=0) as g:
        g.write(json.dumps(full, ensure_ascii=False).encode())
    json.dump({"items": pr + extra}, open(os.path.join(outdir, "bang-gia-TT85-erp-bulk.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    # Dòng lệch đơn vị có sẵn trong bộ TT38: chỉ liệt kê, cần đối chiếu văn bản gốc, không tự sửa
    soat = [(x["code"], x["description"], x["metadata"]["phu_luc"], c["name"], c["unit"], c["quantity"]) for x in full
            for c in x["components"] if not c["unit"] or c["unit"] == "%"]
    changed = {c for _, c, _, _ in changes}
    miss = collections.defaultdict(list)
    for x in raw:
        if x["code"] in changed:
            for c in x["components"]:
                if c["unit"] != "%" and qd.key(c["name"]) not in price:
                    miss[(c["name"], c["unit"], c["type"])].append(x["code"])
    json.dump({"changes": changes, "desc": {x["code"]: [x["description"], x["metadata"]["don_vi_goc"], x["metadata"]["phu_luc"], x["metadata"]["ghi_chu"]] for x in raw if x["code"] in changed},
               "raw": raw, "fixes": fixes, "noted": noted, "soat": soat, "guides": GUIDES, "mix7": [m for m in mix if not m["code"].startswith("C")],
               "missing": [[*k, v] for k, v in miss.items()], "renamed": renamed},
              open(os.path.join(outdir, "thay-doi.json"), "w", encoding="utf-8"), ensure_ascii=False)
    n = collections.Counter(k for k, *_ in changes)
    print("TT38:", len(base), "| sửa:", n["sửa"], "| mới:", n["mới"], "| tổng:", len(full))
    print("PL VII (chưa nạp):", len([m for m in mix if not m["code"].startswith("C")]), "| ghi chú:", len(noted), "| sửa lỗi tách bảng:", len(fixes))
    print("dòng %:", dict(stats), "| giá thêm:", len(extra), "| tài nguyên mới chưa có giá:", len(miss))
    print("đổi cách viết:", renamed)
    print("cần soát đơn vị:", len(soat), "dòng,", len({r[0] for r in soat}), "công tác")


if __name__ == "__main__":
    main()
