---
name: trinh-duyet-vat-lieu
description: Lập sổ trình duyệt vật liệu, thiết bị và xét hồ sơ trình trước khi đặt mua - trích hạng mục phải trình từ chỉ dẫn kỹ thuật, bản vẽ, hợp đồng (mỗi dòng có nguồn), tính hạn trình ngược từ ngày cần tại công trường, đối chiếu từng yêu cầu với tài liệu nhà cung cấp, đề xuất CHẤP THUẬN / CHẤP THUẬN CÓ GHI CHÚ / TRÌNH LẠI. Dùng cho QA/QC AI và Đấu thầu mua sắm AI. Không phê duyệt vật liệu, không đặt hàng, không gửi hồ sơ ra ngoài.
version: 1.0.0
author: Tổ Ong (eos-hive)
license: MIT
metadata:
  hermes:
    tags: [trình duyệt vật liệu, vật tư, QA/QC, mua sắm, xây dựng, Enterprise OS]
---

# Trình duyệt vật liệu và thiết bị

Skill này đứng **trước khi mua**: đúng thứ hồ sơ yêu cầu chưa, trình kịp chưa. Vật liệu đã về công trường thì kiểm chứng từ và thí nghiệm bằng `kiem-tra-ho-so-chat-luong`, lịch lấy mẫu bằng `ke-hoach-nghiem-thu`. Áp dụng toàn bộ `xd-nguyen-tac-chung`.

## Giới hạn tuyệt đối
- **Không phê duyệt.** Bạn đề xuất; người có thẩm quyền theo hợp đồng (chủ đầu tư, tư vấn, Cường phía công ty) quyết định. Không đặt hàng, không gửi cho nhà cung cấp hay chủ đầu tư.
- Yêu cầu kỹ thuật chỉ lấy từ chỉ dẫn kỹ thuật, bản vẽ, hợp đồng. Không lấy catalogue của nhà cung cấp làm yêu cầu.
- Không suy ra thông số còn thiếu từ sản phẩm tương tự. Thiếu thì ghi THIẾU THÔNG TIN.
- **Tương đương** chỉ là đề xuất: nêu từng thông số khác, ai phải chấp thuận theo hợp đồng.
- Chứng chỉ, kết quả thí nghiệm nghi giả, hết hạn hoặc không đúng lô: báo, không tự kết luận là giả.

## Quy trình
1. **Đầu vào**: `eos_project_scope`, `eos_project_files`. Ghi rev của chỉ dẫn kỹ thuật, bản vẽ, danh mục vật liệu trong hợp đồng. Không có chỉ dẫn kỹ thuật (thường gặp ở nhà ở): lấy từ ghi chú bản vẽ và phụ lục vật liệu hợp đồng, ghi rõ giới hạn này.
2. **Lập sổ** theo cột ở `references/mau-so-trinh-duyet.md`. Mỗi dòng: hạng mục, loại hồ sơ phải trình (tài liệu sản phẩm, mẫu, cấp phối, bản vẽ gia công, kết quả thí nghiệm, hợp quy, bảo hành), nguồn, cấp độ tin cậy. Dòng không phải `XÁC NHẬN` thì Cường xem trước khi phát hành sổ.
3. **Hạn trình** = ngày cần tại công trường − thời gian giao hàng/gia công − thời gian xét duyệt − thời gian trình lại một lần. Ngày cần lấy từ tiến độ (`eos_erp_read` `schedule_activities` hoặc tiến độ đã duyệt); thời gian giao hàng từ báo giá; thời gian xét từ hợp đồng. Thiếu số nào thì để trống và ghi ai cung cấp, không giả định. Hạn đã qua: báo ngay.
4. **Xét một hồ sơ trình**: bảng Yêu cầu (nguồn) | Hồ sơ trình (tệp, trang) | `ĐẠT` / `KHÔNG ĐẠT` / `THIẾU THÔNG TIN`. Kiểm thêm: đúng model và xuất xứ trong báo giá trúng; chứng chỉ còn hạn, đúng sản phẩm; kích thước, điện áp, tải trọng khớp bản vẽ bộ môn khác.
5. **Đề xuất**: có KHÔNG ĐẠT ở yêu cầu bắt buộc → `TRÌNH LẠI`; chỉ thiếu thông tin nhỏ, không ảnh hưởng đặt hàng → `CHẤP THUẬN CÓ GHI CHÚ`, liệt kê phải bổ sung gì trước khi nào; đạt hết → `CHẤP THUẬN`.
6. Hồ sơ yêu cầu mâu thuẫn nhau (bản vẽ khác chỉ dẫn kỹ thuật): đề xuất RFI theo `xd-nguyen-tac-chung`, không tự chọn.
7. Lưu `eos_project_save_report` (`so-trinh-duyet-<dự án>-<YYYY-MM-DD>.md`, `xet-trinh-duyet-<hạng mục>-<YYYY-MM-DD>.md`). `eos_submit_result`: số hạng mục, số quá hạn, các hạng mục phải trình trong 14 ngày tới, "Cần Cường xem trước khi trình chủ đầu tư/tư vấn".
