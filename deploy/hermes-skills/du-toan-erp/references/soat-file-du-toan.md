# Soát file dự toán Excel: 6 nhóm lỗi

Dùng khi thẩm tra file dự toán đã lập. File gốc chỉ đọc. Ghi vào báo cáo: tên file, ngày nhận, người lập, phiên bản, phạm vi soát.

| # | Nhóm | Cách kiểm | Ai/công cụ |
|---|---|---|---|
| 1 | Thành tiền | Khối lượng × đơn giá; công thức trỏ sang dòng khác; ô gõ số cứng | script |
| 2 | Dòng tổng | Phạm vi SUM sót dòng; tổng gõ số cứng; tổng ghép nhiều phần thì kiểm tay | script + người |
| 3 | Mã định mức | Mã có trong danh mục đã nạp; mã tạm tính phải có diễn giải và báo giá | script với `--ma-hop-le`, rồi `eos_erp_costdb` |
| 4 | Giá vật liệu, nhân công, máy | So với công bố giá đúng địa phương, đúng kỳ, hoặc báo giá kèm theo. Chưa rõ quy cách, cự ly vận chuyển, thời điểm giá thì ghi CẦN LÀM RÕ | `eos_erp_costdb`, hồ sơ giá |
| 5 | Hao phí | So với định mức của đúng mã; khác định mức phải có thuyết minh biện pháp thi công | `eos_erp_mcp_read` (`find_norm`), văn bản định mức |
| 6 | Tỷ lệ chi phí | Chi phí chung, thu nhập chịu thuế tính trước, nhà tạm, VAT… đúng loại công trình và quy định hiện hành. **Tra lúc soát, không dùng tỷ lệ nhớ sẵn**; ghi số hiệu, điều khoản, ngày tra | `tra-cuu-phap-luat` |

Chạy script (cần `openpyxl`; file `.xls` lưu lại thành `.xlsx`):

```
python3 -I scripts/soat_file_du_toan.py <file.xlsx> --sheet "<tên sheet>" --ma-hop-le <danh-muc-ma.json> --out-dir <thư mục kết quả>
```

- File phải được Excel lưu sau lần tính cuối, nếu không script ghi CẦN LÀM RÕ vì chưa có kết quả công thức.
- Bảng có nhiều cột khối lượng: chỉ rõ `--cot KL:DG:TT`.
- Script soát **một sheet** mỗi lần, không kiểm nhóm 4, 5, 6 và liên kết giữa các sheet. "0 lỗi" không có nghĩa là dự toán đúng.

## Mẫu báo cáo

1. Kết luận một câu: số lỗi, tổng ảnh hưởng tiền (chỉ cộng các lỗi tính được), dùng được hay phải sửa.
2. Bảng phát hiện, xếp theo số tiền ảnh hưởng: Nhóm | Sheet và ô | Hạng mục | Giá trị trong file | Giá trị đối chiếu | Chênh lệch | Căn cứ | Đề xuất xử lý.
3. Tách ba loại: **lỗi chắc chắn**, **cần làm rõ**, **chưa đủ dữ liệu để soát**. Không gộp loại hai vào loại một.
4. Phạm vi chưa soát.
5. "Cần Cường duyệt (G4 BOQ)"; giá chào khách do Tùng chốt.
