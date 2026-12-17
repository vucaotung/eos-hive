# Định mức xây dựng TT 38/2026/TT-BXD cho OpenConstructionERP

- `dinh-muc-TT38-2026-erp-import.json.gz`: 9.486 công tác (Phụ lục I–VI, gồm 454 cấp phối), định dạng `CostItemCreate` của ERP 20.9.0, region `VN_TT38_2026`, đơn giá 0 (tính bằng bảng giá tài nguyên).
- `import_to_erp.py`: nạp qua `POST /api/v1/costs/bulk/`, chạy trên VPS 169 với `OE_URL=http://127.0.0.1:8090`.
- `dump_docx.py`, `parse_phu_luc.py`, `build_erp_json.py`: tái tạo file từ `Phu luc.doc` (đổi sang .docx bằng LibreOffice trước).
- Chưa gồm: Phụ lục VII, VIII; sửa đổi TT 85/2026/TT-BXD (hiệu lực 15/01/2027).
