---
name: doc-ho-so-moi-thau
description: Đọc hồ sơ mời thầu (HSMT) khi công ty đi dự thầu, cho Đấu thầu mua sắm AI - trích điều kiện có trang mục, lịch và hạn nộp, tiêu chí loại, bảo đảm dự thầu, yêu cầu năng lực, loại hợp đồng, phạm vi; tìm mâu thuẫn và chỗ thiếu; lập danh sách tài liệu phải nộp và bản nháp yêu cầu làm rõ; tóm tắt để Tùng quyết định dự hay không. Không nộp thầu, không gửi câu hỏi, không khẳng định đủ điều kiện.
version: 1.0.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [hồ sơ mời thầu, HSMT, đấu thầu, dự thầu, xây dựng, Enterprise OS]
---

# Đọc hồ sơ mời thầu

Dùng khi công ty là **bên dự thầu**. Công ty mời thầu phụ thì dùng `danh-gia-bao-gia-thau`. Áp dụng toàn bộ `xd-nguyen-tac-chung`.

## Giới hạn tuyệt đối
- Không nộp hồ sơ, không gửi yêu cầu làm rõ, không thao tác trên hệ thống mạng đấu thầu, không liên hệ bên mời thầu. Dự hay không và giá chào: Tùng (G4, G5).
- **Mỗi điều kiện có trang, mục.** Không thấy trong hồ sơ thì ghi `KHÔNG THẤY`, không điền theo "thông lệ".
- Không khẳng định công ty "đủ điều kiện": đối chiếu với tài liệu công ty được giao, thiếu bằng chứng thì CẦN LÀM RÕ. **Không gợi ý mượn, khai khống năng lực, hợp đồng tương tự, nhân sự.**
- Quy định đấu thầu (thời hạn, mức bảo đảm, trường hợp bị loại) tra bằng `tra-cuu-phap-luat`, ghi ngày tra. HSMT khác quy định thì nêu, không tự kết luận HSMT sai.
- Phần không đọc được (bản quét mờ, tệp hỏng): liệt kê trang, không bỏ qua.

## Quy trình
1. **Kiểm đủ hồ sơ**: danh mục tệp theo mục lục HSMT; mọi văn bản sửa đổi, làm rõ. Bản sau thay bản trước: ghi điều nào bị thay.
2. **Trích điều kiện** vào bảng ở `references/bang-dieu-kien-hsmt.md`. Trích hạn nộp trước tiên, có giờ và múi giờ.
3. **Điều kiện loại**: gom riêng mọi yêu cầu mà thiếu là bị loại (bảo đảm dự thầu, chữ ký, hiệu lực, năng lực tối thiểu, mẫu bắt buộc). Mỗi dòng: `CÓ BẰNG CHỨNG` (tệp) | `CHƯA CÓ` | `KHÔNG ĐÁP ỨNG` | `CẦN LÀM RÕ`.
4. **Tìm mâu thuẫn**: cùng một điều ở các phần khác nhau (chỉ dẫn, bảng dữ liệu, điều kiện hợp đồng, bản vẽ, bảng khối lượng): thời gian thi công, hiệu lực, tạm ứng, loại hợp đồng, khối lượng, tiêu chuẩn. Nêu cả hai chỗ, kèm trang và ảnh hưởng.
5. **Phạm vi và rủi ro**: việc có trên bản vẽ mà không có trong bảng khối lượng; điều khoản đẩy rủi ro sang nhà thầu (trọn gói khi thiết kế chưa đủ, không điều chỉnh giá, phạt, thanh toán chậm, tự khảo sát). Ước ảnh hưởng tiền chỉ khi có nguồn.
6. **Nháp yêu cầu làm rõ**: mỗi câu một vấn đề, dẫn trang, hỏi trung lập, không để lộ giá hay phương án của công ty. Ghi hạn gửi. Tùng duyệt rồi người gửi.
7. **Danh sách phải nộp**: tài liệu, mẫu số, ai chuẩn bị, hạn nội bộ (sớm hơn hạn nộp), trạng thái.
8. **Tóm tắt một trang cho Tùng**: gói gì, hạn, điều kiện loại đang thiếu, 5 rủi ro lớn nhất, việc cần quyết. Không chấm "nên/không nên" khi còn điều kiện loại chưa có bằng chứng.
9. Lưu `eos_project_save_report` (`doc-hsmt-<gói>-<YYYY-MM-DD>.md`). `eos_submit_result`: hạn nộp, số điều kiện loại theo trạng thái, số mâu thuẫn, câu hỏi cần gửi, "Cần Tùng quyết định dự thầu". Việc tiếp theo đề xuất: tiến độ dự thầu (`lap-tien-do-thi-cong`), giá (`du-toan-erp`).
