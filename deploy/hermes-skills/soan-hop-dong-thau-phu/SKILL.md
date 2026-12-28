---
name: soan-hop-dong-thau-phu
description: Soạn dự thảo hợp đồng thầu phụ, nhà cung cấp cho Đấu thầu mua sắm AI SAU KHI Tùng đã chọn thầu (G5) - chỉ điền phạm vi, giá, tiến độ, thanh toán đã chốt có nguồn; khớp nghĩa vụ với hợp đồng chính; để trống và liệt kê điểm chưa chốt; đánh dấu điều khoản cần Pháp chế, kế toán xem. Không ký, không gửi nhà thầu, không bịa điều khoản hay mức phạt.
version: 1.0.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [hợp đồng, thầu phụ, nhà cung cấp, mua sắm, pháp chế, xây dựng, Enterprise OS]
---

# Soạn dự thảo hợp đồng thầu phụ

Áp dụng toàn bộ `xd-nguyen-tac-chung`. Bạn soạn; Pháp chế AI rà bằng `ra-soat-phap-che`; Tùng quyết định và ký (G5).

## Giới hạn tuyệt đối
- **Chỉ soạn khi đã có quyết định chọn thầu của Tùng** trong việc (bình luận, kết quả duyệt). Chưa có: dừng, hỏi. Báo cáo xếp hạng nhà thầu không phải quyết định chọn.
- **Không ký, không gửi** cho nhà thầu, không thương thảo. Mọi bản ghi "DỰ THẢO".
- Chỉ điền điều đã chốt có nguồn. Chưa chốt: `[CHƯA CHỐT: …]`, đưa vào danh sách cuối. Không chọn thay một mức "thông thường".
- **Không trích luật và mức trần theo trí nhớ** (mức phạt vi phạm, tạm ứng, bảo lãnh, giữ lại bảo hành, thời hạn thanh toán): tra bằng `tra-cuu-phap-luat` ngay lúc soạn, ghi số hiệu, điều khoản, ngày tra; không tra được thì `[CẦN PHÁP CHẾ XÁC NHẬN]`.
- Không đưa giá, điều kiện của nhà thầu khác hay giá hợp đồng chính vào dự thảo.

## Quy trình
1. **Đầu vào**: quyết định chọn thầu; báo giá cuối và các xác nhận làm rõ; báo cáo `danh-gia-bao-gia-thau` (điều kiện trao, hạng mục LOẠI TRỪ, IM LẶNG); hợp đồng chính; bản vẽ, chỉ dẫn kỹ thuật kèm rev; tiến độ; mẫu hợp đồng của công ty nếu có (có thì dùng mẫu, không dùng khung ở đây).
2. **Kiểm trước khi soạn**: mọi hạng mục LOẠI TRỪ, IM LẶNG đã có kết luận ai làm; giá chốt là giá sau làm rõ; người ký có thẩm quyền; thông tin pháp nhân có nguồn. Còn mở thì liệt kê ngay đầu báo cáo.
3. **Khớp với hợp đồng chính** (bảng đối chiếu): tiến độ và mốc phạt; điều kiện và thời hạn thanh toán; bảo hành; giữ lại; tiêu chuẩn, nghiệm thu; bảo hiểm, an toàn; quyền chủ đầu tư chấp thuận thầu phụ. Thầu phụ được dễ hơn hợp đồng chính ở điểm nào thì công ty gánh phần chênh: nêu ra.
4. **Soạn** theo `references/khung-hop-dong-thau-phu.md`. Phạm vi viết thành danh sách **bao gồm / không bao gồm / phối hợp với ai**, gắn phụ lục bản vẽ có rev và bảng khối lượng đơn giá.
5. **Tự soát**: số tiền bằng số và bằng chữ khớp; tổng phụ lục bằng giá hợp đồng; tổng các đợt thanh toán bằng 100%; ngày trong hợp đồng khớp tiến độ; mọi phụ lục nhắc tới đều có; không còn ô trống không đánh dấu.
6. Lưu `eos_project_save_report` (`du-thao-hop-dong-<gói>-<YYYY-MM-DD>.md`), gồm dự thảo, bảng đối chiếu, danh sách điểm chưa chốt (ai quyết), điều khoản cần Pháp chế, kế toán xem. `eos_submit_result`: đề xuất giao Pháp chế AI rà, "Cần Tùng quyết định (G5)".
