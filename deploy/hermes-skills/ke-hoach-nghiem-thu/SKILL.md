---
name: ke-hoach-nghiem-thu
description: Lập kế hoạch nghiệm thu (ITP) và danh mục biên bản nghiệm thu (BBNT) dự kiến cho QA/QC AI, Chỉ huy công trường AI, Kế hoạch tiến độ AI - từ bản vẽ, BOQ, hợp đồng, chỉ dẫn kỹ thuật, tiến độ; tự nhận loại công trình (dân dụng, giao thông, hạ tầng kỹ thuật), dựng ma trận đầu việc × vùng nghiệm thu theo trình tự thi công, lịch dự kiến tránh ngày nghỉ/thời tiết xấu, kế hoạch lấy mẫu; rồi theo dõi ngày thực tế từ nhật ký. Chỉ là kế hoạch và bảng theo dõi; không tạo ngày giờ cho việc đã làm, không lập hay ký biên bản thật.
version: 1.0.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [kế hoạch nghiệm thu, ITP, danh mục BBNT, QA/QC, tiến độ, xây dựng, Enterprise OS]
---

# Kế hoạch nghiệm thu và danh mục BBNT

Kế hoạch nghiệm thu trả lời trước khi làm: **việc nào phải nghiệm thu, ở đâu, theo thứ tự nào, lấy mẫu gì, dự kiến khi nào**. Áp dụng toàn bộ `xd-nguyen-tac-chung` (cả tệp tham chiếu `sua-sai-sot-ho-so.md` của skill đó). Dựng lại từ bộ "Lập danh mục BBNT" Tùng chia sẻ (12/2026), đổi mục đích thành kế hoạch trước thi công và theo dõi thực tế.

## Giới hạn tuyệt đối
- **Kế hoạch ≠ hồ sơ.** Cột *Ngày dự kiến* do bạn đề xuất; cột *Ngày thực tế* chỉ điền từ bằng chứng (nhật ký, biên bản đã ký, phiếu lấy mẫu, phiếu giao hàng). Không có bằng chứng thì để trống và đánh dấu "chưa có bằng chứng".
- **Không dựng danh mục cho việc đã thi công** bằng cách suy ngày từ tiến độ, thời tiết hay công thức. Với công trình đang thi công, phần đã làm lấy ngày từ nhật ký và biên bản; thiếu thì báo thiếu (xem K2 trong `sua-sai-sot-ho-so.md`).
- Công thức ngày lấy mẫu (= ngày nghiệm thu; vữa −2/−3 ngày; R7 = +7; R28 = +28) **chỉ dùng cho lịch dự kiến**.
- Không ký, không gửi lịch cho chủ đầu tư/tư vấn giám sát; kế hoạch trình Cường (G6). Kế hoạch thí nghiệm phải được chủ đầu tư chấp thuận (NĐ 207/2026 Điều 15; TT 32/2026 Điều 2), và **điều chỉnh** kế hoạch cũng phải được chấp thuận trước.
- Không bịa đầu việc, khối lượng, mác vật liệu, vị trí. Thiếu thông số ghi "[Cần xác nhận theo chỉ dẫn kỹ thuật/bản vẽ]".

## Quy trình
1. **Nhận diện dự án** (`eos_project_scope`, `eos_project_files`): tên, loại công trình, quy mô phân vùng (khối, tầng, zone, trục; hoặc tuyến, lý trình, mố trụ; hoặc lô, tuyến ống, ô lưới san nền), thời gian thi công, hồ sơ có/thiếu (bản vẽ được phép thi công, BOQ, hợp đồng và phụ lục, chỉ dẫn kỹ thuật, tiến độ, kế hoạch thí nghiệm). Chọn quy trình:
   - Dân dụng, nhà xưởng, biệt thự: `references/quy-trinh-dan-dung.md`
   - Đường, cầu, cống: `references/quy-trinh-giao-thong.md`
   - Khu đô thị, khu công nghiệp, cụm dân cư: `references/quy-trinh-ha-tang-ky-thuat.md`
   - Hỗn hợp: từng hạng mục theo quy trình của nó, một trục thời gian chung.
2. **Khung đầu việc**: từ BOQ, bản vẽ, chỉ dẫn kỹ thuật, lập danh sách nghiệm thu vật liệu đầu vào và nghiệm thu công việc theo trình tự thi công của quy trình; mỗi đầu việc có mã nhóm (TRACDAC, DAODAT, DAPDAT, VANKHUON, COTTHEP, BETONG, XAYGACH, TRAT, LANG_LAT, OP, CHONGTHAM, SON, MEP, PCCC, CPDD, BTN…), tiêu chuẩn áp dụng **lấy từ danh mục tiêu chuẩn của dự án** (bảng ở quy trình chỉ là gợi ý), quy tắc lấy mẫu.
3. **Ma trận đầu việc × vùng** (sheet 1 của mẫu): ô nào vùng không có đầu việc thì để trống. Vật liệu đầu vào xếp trước công việc dùng nó (đủ thời gian thí nghiệm, bảng ở tệp tham chiếu `du-lieu-tham-chieu.md` mục 2 của skill `kiem-tra-ho-so-chat-luong`).
4. **Lịch dự kiến**: theo tiến độ (ERP `eos_erp_read` `schedule_activities` nếu có), các khoảng trễ kỹ thuật bắt buộc của quy trình, lịch nghỉ, dự báo/thống kê thời tiết (công tác ngoài trời nhạy mưa: đổ bê tông lộ thiên, lu lèn, BTN, sơn ngoài, chống thấm lộ thiên). Cùng ngày nhiều biên bản cùng người ký thì đề xuất giờ cách nhau hợp lý trong giờ hành chính. Đây là lịch đề xuất; dời lịch dự kiến là được (S2).
5. **Danh mục chi tiết** (sheet 2): mỗi ô có ngày ở sheet 1 thành một dòng (liên kết công thức), thêm giờ dự kiến, ngày lấy mẫu dự kiến, mác/độ chặt, khối lượng dự kiến, tiêu chuẩn, và các cột thực tế: ngày giờ thực tế, số biên bản đã ký, nguồn bằng chứng, trạng thái (Kế hoạch / Đã nghiệm thu / Trễ / Chưa có bằng chứng).
6. **Tự kiểm** trước khi trình: (a) vật liệu trước công việc; (b) trình tự và hold point; (c) giờ dự kiến không chồng cho cùng người ký; (d) tiêu chuẩn đúng loại và còn hiệu lực ở ngày dự kiến; (e) không có ngày dự kiến rơi vào ngày nghỉ; (f) không có ô "thực tế" nào thiếu nguồn.
7. Xuất Excel theo `templates/mau-danh-muc-bbnt.xlsx` (dd/mm/yyyy, hh:mm; công thức liên kết giữ nguyên), lưu `eos_project_save_report` (`ke-hoach-nghiem-thu-<hạng mục>-<YYYY-MM-DD>.md` + xlsx). `eos_submit_result`: số đầu việc, số biên bản dự kiến, mốc hold point quan trọng, hồ sơ còn thiếu; "Cần Cường duyệt (G6); kế hoạch thí nghiệm cần chủ đầu tư chấp thuận".

## Theo dõi trong thi công
Hằng tuần (hoặc khi Chỉ huy công trường AI cập nhật nhật ký): điền cột thực tế từ nhật ký và biên bản đã ký, đánh dấu Trễ khi quá ngày dự kiến mà chưa nghiệm thu, báo trước các việc sắp bị che khuất (chuyển sang `kiem-tra-truoc-che-khuat`). Lệch giữa kế hoạch và thực tế là bình thường; **không** sửa thực tế cho khớp kế hoạch.
