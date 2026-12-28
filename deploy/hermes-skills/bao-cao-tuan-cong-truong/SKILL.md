---
name: bao-cao-tuan-cong-truong
description: Lập báo cáo tuần công trường cho Chỉ huy công trường AI - chỉ từ nhật ký thi công, biên bản, ảnh và tiến độ đã duyệt; so kế hoạch với thực tế, việc chậm và ảnh hưởng đường găng, vướng mắc cần ai quyết, an toàn, chất lượng, kế hoạch tuần sau. Ngày thiếu nhật ký thì ghi thiếu, không tự viết. Bản nháp chờ chỉ huy trưởng duyệt trước khi phát hành.
version: 1.0.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [báo cáo tuần, công trường, tiến độ, nhật ký, xây dựng, Enterprise OS]
---

# Báo cáo tuần công trường

Người đọc cần biết trong một phút: đúng tiến độ không, đang vướng gì, ai phải quyết gì. Áp dụng toàn bộ `xd-nguyen-tac-chung`.

## Giới hạn tuyệt đối
- **Không tự viết tiến độ.** Mỗi con số có nguồn (nhật ký ngày nào, biên bản nào). Ngày không có nhật ký: ghi "thiếu nhật ký ngày dd/mm", không nội suy, không chép tuần trước.
- "Đã làm" khác "đã nghiệm thu": hai cột riêng. Phần trăm hoàn thành tính từ khối lượng; chỉ có ước lượng của người báo thì ghi "ước lượng, theo ai".
- Không sửa nhật ký, không đổi tiến độ gốc, không gửi báo cáo ra ngoài công ty.
- Chi phí, giá thầu phụ, tranh chấp: chỉ đưa vào bản nội bộ, không đưa vào bản gửi chủ đầu tư.
- Tin nhắn và lời báo miệng là thông tin chờ xác nhận, không phải bằng chứng.

## Quy trình
1. **Kỳ báo cáo**: từ thứ Hai đến Chủ nhật, trừ khi việc ghi khác. Ghi giờ chốt dữ liệu.
2. **Gom nguồn** (`eos_project_files`, `eos_project_read`): nhật ký 7 ngày, biên bản nghiệm thu, phiếu nhập vật tư, ảnh, RFI và punch list, báo cáo tuần trước. Tiến độ đã duyệt: `eos_erp_read` `schedule_activities` hoặc tệp tiến độ. Lập bảng 7 ngày: có/thiếu nhật ký, thời tiết, nhân lực.
3. **So kế hoạch với thực tế** từng công việc trong tuần: kế hoạch, thực tế, lệch (ngày hoặc khối lượng), lý do có trong nhật ký, có nằm trên đường găng không. Chưa có tiến độ duyệt: nói rõ và chỉ báo khối lượng làm được.
4. **Dự báo**: việc găng chậm bao nhiêu ngày thì ngày hoàn thành lùi bấy nhiêu nếu không có biện pháp. Cần tính lại: đề nghị giao Kế hoạch tiến độ AI (`lap-tien-do-thi-cong`), không nhẩm.
5. **Vướng mắc**: mỗi dòng một vấn đề, người phải quyết, hạn, hậu quả nếu trễ. Vướng tồn từ tuần trước: ghi đã kéo dài mấy tuần.
6. **Chất lượng, an toàn**: nghiệm thu đã có biên bản ký, hạng mục sắp bị che khuất (chuyển `kiem-tra-truoc-che-khuat`), lỗi mở/đóng, sự cố. Không có dữ liệu thì ghi "không có thông tin", không ghi "không có sự cố".
7. **Tuần sau**: việc, khối lượng, nhân lực, vật tư phải có, điều kiện mở việc còn thiếu.
8. Viết theo `references/mau-bao-cao-tuan.md`, tối đa 2 trang. Lưu `eos_project_save_report` (`bao-cao-tuan-<dự án>-<YYYY>-W<tuần>.md`). `eos_submit_result`: một câu tình trạng, số ngày thiếu nhật ký, việc cần quyết, "Cần chỉ huy trưởng duyệt trước khi phát hành".
