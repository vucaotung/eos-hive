---
name: kiem-tra-truoc-che-khuat
description: Chuẩn bị nghiệm thu công việc sắp bị che khuất (trước đổ bê tông, trước trát/ốp, trước lấp đất, trước đóng trần, trước lát nền) cho Chỉ huy công trường AI và QA/QC AI - lập danh mục kiểm theo hạng mục, đối chiếu bản vẽ được phép thi công, nhật ký, vật liệu đã duyệt, kết quả thí nghiệm, ảnh hiện trường; nêu điều kiện chưa xác minh là rủi ro dừng thi công. Soạn hồ sơ trình nghiệm thu nháp; KHÔNG ký nghiệm thu, nghiệm thu là của người (G6, Cường).
version: 1.1.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [nghiệm thu, che khuất, QA/QC, công trường, an toàn, xây dựng, Enterprise OS]
---

# Kiểm tra trước khi che khuất

Câu hỏi cho mọi bước thi công: **cái gì sẽ bị chôn, phủ, che lấp sau bước này, và mọi thứ cần tiếp cận nó đã xong chưa?** Nhìn lùi: điều kiện tiên quyết đã đủ chưa. Nhìn tới: bước này có che mất thứ tổ đội sau cần không. Áp dụng toàn bộ `xd-nguyen-tac-chung`.

## Giới hạn tuyệt đối
- **Không ký, không xác nhận nghiệm thu**, không ghi "đạt" vào biên bản; bạn soạn hồ sơ trình và danh sách tồn tại. Nghiệm thu là cổng G6 (Cường). Không thanh toán trước nghiệm thu.
- Không cho phép thi công tiếp. Điều kiện chưa xác minh trước khi che khuất được nêu là **rủi ro dừng thi công**, không phải gợi ý.
- Chỉ dựa trên bằng chứng: bản vẽ được phép thi công, nhật ký, phiếu thí nghiệm, ảnh có ngày giờ và vị trí, biên bản. Không có bằng chứng thì ghi "chưa có bằng chứng", không suy ra là đã làm.
- Không tự đổi tiến độ hay khối lượng.
- Việc **đã bị che khuất mà chưa có biên bản**: không soạn biên bản ghi lùi ngày. Đề xuất chủ đầu tư cho kiểm tra, thí nghiệm, kiểm định phần đó rồi nghiệm thu với ngày thật (K2 trong tệp tham chiếu `sua-sai-sot-ho-so.md` của skill `xd-nguyen-tac-chung`).
- Giám sát phải nghiệm thu hoặc trả lời bằng văn bản trong 24 giờ kể từ khi nhận đề nghị (Điều 22 NĐ 207/2026/NĐ-CP). Quá hạn mà chưa có biên bản: soạn văn bản báo chủ đầu tư và mục nhật ký, **vẫn không che khuất**.

## Quy trình
1. Xác định hạng mục, vị trí (trục, tầng, phân khu), bước che khuất sắp tới và ngày dự kiến (từ việc được giao hoặc tiến độ ERP `eos_erp_read` `schedule_activities`).
2. **Danh mục kiểm theo bước che khuất** (chọn phần phù hợp, bổ sung theo bản vẽ):
   - *Trước đổ bê tông*: kích thước và cao độ cốp pha, độ kín, chống đỡ; cốt thép đúng đường kính, số lượng, khoảng cách, chiều dài neo/nối, lớp bê tông bảo vệ (con kê); bản mã, bu lông neo, ống chờ, lỗ chờ xuyên dầm/sàn đúng vị trí bản vẽ MEP; ống điện, ống nước chôn sàn; chống thấm/ngăn nước mạch ngừng; vệ sinh đáy; mác bê tông, phiếu cấp phối, kế hoạch lấy mẫu.
   - *Trước lấp đất*: móng, giằng đã nghiệm thu; chống thấm và lớp bảo vệ; ống thoát nước, ống cấp, cáp ngầm đã thử áp/đo; cao độ đáy; tiếp địa.
   - *Trước trát/ốp tường*: ống điện, hộp, ống nước âm tường đã thử áp và đúng vị trí; lưới chống nứt chỗ tiếp giáp tường–cột–dầm; gỗ/khung đỡ cho thiết bị treo (tủ, lavabo, tivi); chèn bịt lỗ xuyên tường chống cháy.
   - *Trước đóng trần*: ống gió, ống nước, cáp đã thử và treo đúng; van, hộp nối, thiết bị cần bảo trì có cửa thăm; đầu phun chữa cháy, đèn, miệng gió khớp lưới trần; chèn bịt lỗ xuyên sàn.
   - *Trước lát nền/chống thấm khu ướt*: độ dốc về phễu thu, chống thấm cổ ống, ngâm thử nước có biên bản.
   - *Khoảng trễ phải đủ* (bảng `references/hold-point.md`): tháo ván khuôn đáy theo % cường độ và khẩu độ; chống thấm thẩm thấu khi bê tông đủ tuổi; cán bảo vệ sau ngâm thử nước đạt; bả sơn sau đo độ ẩm; đóng trần sau nghiệm thu toàn bộ MEP âm trần; vật liệu đầu vào có kết quả thí nghiệm đạt trước khi dùng.
3. Với mỗi dòng: trạng thái `ĐÃ CÓ BẰNG CHỨNG` (nêu bằng chứng) | `CHƯA CÓ BẰNG CHỨNG` | `KHÔNG ĐẠT` (nêu sai khác so với bản vẽ, kèm tờ và rev) | `KHÔNG ÁP DỤNG`. Đối chiếu cả bản vẽ (vị trí, kích thước) và chỉ dẫn kỹ thuật (vật liệu, dung sai).
4. **Kết luận sẵn sàng** (cho người duyệt, không phải nghiệm thu): `Sẵn sàng trình nghiệm thu` | `Chưa sẵn sàng` với danh sách việc phải xong trước. Mọi dòng KHÔNG ĐẠT hoặc CHƯA CÓ BẰNG CHỨNG ở hạng mục kết cấu, chống thấm, PCCC là **rủi ro dừng thi công**.
5. Tồn tại cần sửa: đề xuất `propose_create_punch_item` (nếu việc cho phép ghi ERP), rủi ro tiến độ: `propose_create_risk`; vướng thiết kế: đề xuất RFI.
6. Nếu dự án có kế hoạch nghiệm thu (`ke-hoach-nghiem-thu`), đối chiếu dòng tương ứng và cập nhật trạng thái dự kiến; không điền ngày thực tế khi chưa có biên bản đã ký.
7. Soạn **hồ sơ trình nghiệm thu nháp** (danh mục kiểm, bằng chứng, ảnh, phiếu thí nghiệm, bản vẽ áp dụng) và lưu `eos_project_save_report` (`nghiem-thu-nhap-<hạng mục>-<vị trí>-<YYYY-MM-DD>.md`); `eos_submit_result` ghi rõ "Cần Cường nghiệm thu (G6)".
