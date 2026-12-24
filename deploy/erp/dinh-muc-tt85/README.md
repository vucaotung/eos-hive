# Định mức TT 38/2026 đã gồm sửa đổi TT 85/2026/TT-BXD

TT 85 có hiệu lực từ 15/01/2027. Bộ này nằm ở vùng ERP riêng `VN_TT85_2027`, chạy song song với `VN_TT38_2026`. Dự toán đã phê duyệt trước ngày hiệu lực và gói thầu đã ký hợp đồng thi công vẫn theo quy định chuyển tiếp ở Điều 3.

- `dinh-muc-TT85-2027-erp-import.json.gz`: 9.976 mã (9.486 mã TT 38, trong đó 14 mã được sửa; 490 mã mới). Dòng % đã đổi thành tiền theo bảng giá đi kèm.
- `bang-gia-TT85-erp-bulk.json`: bảng giá Hà Nội quý III/2026 và các dòng quy đổi %.
- `TT85-2026-toan-van.txt`: toàn văn TT 85 dùng làm đầu vào.
- `build_tt85.py`: tạo hai file trên và `thay-doi.json`. Bảng dự toán chép tay được đối chiếu từng số với toàn văn; bảng cấp phối đọc tự động.
- `xuat_excel.py`: tạo file Excel soát xét từ `thay-doi.json`.

Tạo lại (cần `quy_doi_phan_tram.py`, bộ TT 38 và bảng giá trong `deploy/erp/dinh-muc/`, PR #20):

    python3 build_tt85.py ../dinh-muc/dinh-muc-TT38-2026-erp-import.json.gz TT85-2026-toan-van.txt \
        ../dinh-muc/bang-gia-HN-2026Q3-erp-bulk.json ../dinh-muc <thư mục ra>

Nạp trên VPS 169 bằng hai script của `deploy/erp/dinh-muc/`:

    python3 import_to_erp.py dinh-muc-TT85-2027-erp-import.json.gz
    python3 apply_prices.py bang-gia-TT85-erp-bulk.json --region VN_TT85_2027

Gỡ: `DELETE /api/v1/costs/actions/clear-region/VN_TT85_2027` (chỉ admin).

Chưa làm: cấp phối Phụ lục VII (740 mã) chưa nạp; 44 mã có sẵn từ bộ TT 38 còn dòng lệch hoặc thiếu đơn vị, cần đối chiếu văn bản gốc. Vùng mặc định của eos (`ERP_COST_REGION`) vẫn là `VN_TT38_2026`.
