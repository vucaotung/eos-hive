# Nhật ký thay đổi

Theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/) và [Semantic Versioning](https://semver.org/lang/vi/).
Trong giai đoạn 0.x, mọi thay đổi lược đồ CSDL có thể phá vỡ; đã triển khai thật thì phải đi qua migration (xem docs/02).

## Chưa phát hành — Gộp 3 bộ plugin xây dựng: vá soát thanh toán, 5 skill mới (khởi động lại eos-mcp, chưa cài lên máy)
Tùng chọn 28/12 sau khi so 24 skill của 3 bộ plugin ngoài với eos. Viết lại theo bối cảnh eos, không cài plugin và không chép mã.
- `eos_soat_thanh_toan`: khối lượng cộng dồn qua các đợt không vượt thiết kế (`khoi_luong_da_thanh_toan`); đối chiếu số dư tạm ứng với tạm ứng ban đầu và đã thu hồi; thiếu số dư, thiếu hạn bảo lãnh hoặc bảo lãnh hết hạn trong 30 ngày sau thanh toán thì CẦN LÀM RÕ; hạng mục đã loại ở đợt trước đề nghị lại thì nêu ra. Các trường mới đều tùy chọn, nhưng từ đợt 2 thiếu số cộng dồn sẽ có thêm dòng CẦN LÀM RÕ. Skill `soat-ho-so-thanh-toan` 1.2.0 thêm phần quyết toán.
- Công cụ mới `eos_tinh_tien_do` (`mcp/src/tiendo.mjs`, mã có `erp_read`, thuần tính toán): số ngày theo năng suất, quan hệ FS/SS/FF, đường găng, dự phòng, lịch nghỉ, so hạn hợp đồng.
- `du-toan-erp` 1.3.0: soát file dự toán Excel của bên khác theo 6 nhóm lỗi; `scripts/soat_file_du_toan.py` (chỉ đọc, chạy trên máy có Python). `xd-nguyen-tac-chung` 1.2.0: mỗi RFI một vấn đề, có hạn cần trả lời và lý do.
- Skill mới 1.0.0: `trinh-duyet-vat-lieu` (qaqc-hse, dau-thau-mua-sam), `bao-cao-tuan-cong-truong` (chi-huy-ct), `lap-tien-do-thi-cong` (ke-hoach-tien-do), `soan-hop-dong-thau-phu` và `doc-ho-so-moi-thau` (dau-thau-mua-sam). `deploy/setup_agents_xd.sql` gắn cộng thêm, agent vẫn tắt.

## Chưa phát hành — Skill hồ sơ chất lượng và kế hoạch nghiệm thu (chưa cài lên máy)
Từ 5 thư mục Drive Tùng gửi 17/12 (danh mục BBNT, kiểm tra HSCL, mẫu HĐ dịch vụ hồ sơ, đọc hồ sơ dân dụng và giao thông). Nội dung viết lại, không chép nguyên văn; cập nhật theo Luật Xây dựng 135/2025/QH15, NĐ 207/2026/NĐ-CP (thay NĐ 06/2021), TT 32/2026/TT-BXD. Không đưa vào agent các điều khoản kiểu ký hộ, sửa nhật ký cho khớp hồ sơ, mua chứng chỉ/hóa đơn.
- Skill mới `kiem-tra-ho-so-chat-luong` 1.0.0 (tiêu chí T1–T8, dữ liệu tham chiếu, mẫu Excel báo cáo lỗi) cho qaqc-hse, tai-chinh.
- Skill mới `ke-hoach-nghiem-thu` 1.0.0 (kế hoạch nghiệm thu và lấy mẫu TRƯỚC khi làm; quy trình dân dụng, giao thông, hạ tầng; mẫu Excel danh mục BBNT) cho qaqc-hse, chi-huy-ct, ke-hoach-tien-do.
- `xd-nguyen-tac-chung` 1.1.0: căn cứ pháp lý 2026; quy tắc sửa sai sót hồ sơ (được phép S1–S7: đính chính có chứng cứ, ghi ngày hiện tại, giữ bản gốc; cấm K1–K7: lùi ngày, ký thay, sửa nhật ký, chứng chỉ mua).
- `du-toan-erp` 1.2.0: checklist đọc hồ sơ dân dụng, giao thông trước khi bóc. `kiem-tra-truoc-che-khuat` 1.1.0: hold point, không lập biên bản bổ sung lùi ngày cho phần đã che. `soat-ho-so-thanh-toan` 1.1.0: bước soát hồ sơ chất lượng của đợt.
- `deploy/setup_agents_xd.sql`: gắn skill mới (chạy lại cộng thêm, agent vẫn tắt).

## Chưa phát hành — Sửa đường đọc ERP 20.9.0 (khởi động lại eos-mcp; vá 1 dòng ERP trên vps169)
- ERP 20.9.0 không nhận `X-API-Key` ở route REST dữ liệu: `eos_erp_read` đọc dự án, BOQ, tiến độ, tài liệu qua công cụ chỉ đọc của MCP ERP (`mcpRouteFor`); tham số vẫn qua `cleanQuery`.
- `eos_erp_costdb` tra giá qua `search_cost_database` của MCP ERP (cần bản vá 1 dòng phía ERP, docs/22).

## Chưa phát hành — Kết nối OpenConstructionERP (cần migration 0038, khởi động lại eos-mcp, sửa Caddy, .env mới)
Bước 4 kế hoạch "Công ty xây dựng quản lý do AI": agent đọc ERP và gửi đề xuất chờ người Apply; ERP báo sự kiện về việc. Chi tiết, thứ tự triển khai: docs/22.
- CSDL (`db/67_erp.sql`, migration 0038): `company_settings.erp_enabled`; `agents.erp_access` (none/read/draft); phạm vi mã `erp_read`, `erp_draft` chỉ cho mã agent và chỉ khi `erp_access` cho phép (trigger); `mcp_token_issue_agent` thêm `erp_*` theo `erp_access`. Bảng `agent.erp_links` (dự án eos ↔ dự án ERP một–một; BOQ/PO/… gắn việc), `agent.erp_drafts` (nhật ký `propose_*`, chống gửi trùng, 200/giờ/agent), `agent.erp_events` (webhook, chống trùng). Hàm `agent.mcp_erp_*`, `agent.erp_event_ingest`, `agent.app_erp_settings`.
- MCP (`mcp/src/erp.mjs`, `tools.mjs`): `eos_erp_links`, `eos_erp_read`, `eos_erp_costdb` (REST `/costs/?region=VN_TT38_2026`, thay `search_cost_database` lỗi ở ERP 20.9.0), `eos_erp_mcp_read`, `eos_erp_link`, `eos_erp_propose`. Chỉ hiện với mã có `erp_*`. REST chỉ GET trên danh sách cho phép; MCP chỉ công cụ có tên; không có đường publish/duyệt/xóa/thanh toán.
- Webhook (`mcp/src/erpwebhook.mjs`): `POST /erp/webhook`, chữ ký `X-OE-Signature` (t=,v1= HMAC-SHA256) của ERP, lệch giờ ≤ 300 giây, chống trùng theo `event_id`.
- `deploy/setup_erp.sql`, `deploy/eos-mcp.env.example` (ERP_*), `deploy/Caddyfile.mcp.snippet` (`/erp/webhook`), hướng dẫn agent (`eos_guide agent`).
- Mức hành động (migration 0039, `db/67_erp.sql`): `erp.read` L0, `erp.propose` L1; công bố dự toán, gửi/trao thầu, đặt mua, ký nghiệm thu, ghi thanh toán là L3 (người làm trong ERP).
- Agent công ty xây dựng (`deploy/setup_agents_xd.sql`, chạy với `-v company=… -v owner_email=…`): khai 11 agent của kế hoạch (ceo, tk-kien-truc, tk-ket-cau-mep, tham-tra-qc, do-boc, du-toan, dau-thau-mua-sam, ke-hoach-tien-do, chi-huy-ct, qaqc-hse, tai-chinh), tạo ở trạng thái **tắt**, `erp_access` theo vai trò; chạy lại không trùng. Agent thiết kế và đo bóc chạy trên Z2 (executor runner), còn lại chạy Hermes.
- Skill Hermes `du-toan-erp` 1.0.0: khối lượng đã duyệt → đơn giá `eos_erp_costdb` (VN_TT38_2026) → đề xuất BOQ `propose_*` → báo cáo, "cần báo giá" khi thiếu giá; Cường duyệt BOQ, Tùng duyệt giá chào khách.
- Skill Hermes cho agent xây dựng (tham khảo `dleerdefi/claude-code-construction` (MIT) và bài BuildGreen về AI agent trong QLDA, chuyển sang bối cảnh Việt Nam): `xd-nguyen-tac-chung` (thứ bậc hồ sơ, bản được phép thi công, cấp độ tin cậy, mẫu đầu ra nguồn/dữ liệu tính đến/thông tin thiếu/cần duyệt), `tham-tra-ho-so-thiet-ke` (tìm cái thiếu, dấu hiệu nguy hiểm, giao diện phối hợp, khoảng hở phạm vi), `kiem-tra-truoc-che-khuat` (hồ sơ trình nghiệm thu nháp, không ký), `danh-gia-bao-gia-thau` (BAO GỒM/LOẠI TRỪ/IM LẶNG, quy đổi giá, đề xuất có điều kiện, không trao thầu). `setup_agents_xd.sql` thêm các skill này vào agent (cộng thêm, không xóa skill đã gắn). `install_skill.sh` không báo lỗi khi skill không có `references/`.
- Soát hồ sơ thanh toán (từ bộ "soát hồ sơ thanh toán" Tùng gửi 14/12): công cụ `eos_soat_thanh_toan` (`mcp/src/thanhtoan.mjs`, chỉ cho mã có `erp_*`, thuần tính toán) theo 9 tiêu chí, sửa so với bản gốc: tiền làm tròn đến đồng, thu hồi tạm ứng không vượt số dư, thiếu khối lượng nghiệm thu thì CẦN LÀM RÕ (không coi bằng khối lượng đề nghị), có VAT. Skill `soat-ho-so-thanh-toan` cho agent tai-chinh. Kiểm thử `mcp/test/thanhtoan.test.mjs` (ví dụ đợt 3 của bộ mẫu ra đúng 588.334.400 / 521.809.500 / chênh 66.524.900 đ).
- Kiểm thử: `db/test_erp.sql`, `mcp/test/erp.test.mjs`, `mcp/test/e2e.mjs` (ERP giả lập: REST chỉ GET, propose không trùng, webhook ký/quá hạn/trùng). Số bảng chuẩn 125.

## 0.6.4 — Nạp văn bản dài hơn 200.000 ký tự vào WeKnora (khởi động lại eos-mcp, cài lại skill; không migration)
Lần nạp KB `phap-luat` ngày 24/11/2026 kẹt ba nghị định: NĐ 217/2026 (299.719 ký tự), NĐ 96/2026 (330.742), NĐ 207/2026 (205.676). `knowledge/manual` của WeKnora từ chối nội dung > 200.000 ký tự; đây là hằng số cứng `manualContentMaxLength` trong `internal/application/service/knowledge.go`, không có tham số KB hay biến môi trường để nâng.
- `mcp/src/weknora.mjs`: `addMarkdownAuto` — ≤ 200.000 ký tự (đếm theo rune như WeKnora) vẫn nạp qua `knowledge/manual`; dài hơn thì tải tệp `.md` (UTF-8, `text/markdown`) qua `knowledge/file`, đường này chỉ bị giới hạn `MAX_FILE_SIZE_MB` (mặc định 50 MB). Tên tệp = tiêu đề tài liệu, bỏ ký tự cấm (`/`, `:`…). Trùng nội dung (409) coi như đã nạp.
- `eos_law_ingest` và `eos_kb_ingest` dùng `addMarkdownAuto`. Kết quả `eos_law_ingest` có thêm `nap_qua` (`manual`|`file`) và `duplicate`. Profile pháp chế không cần thêm quyền hay công cụ HTTP: khóa WeKnora vẫn chỉ nằm ở máy chủ MCP.
- Skill `nap-van-ban-phap-luat` 1.3.0: không còn giới hạn độ dài khi nạp, không chia nhỏ văn bản.
- Kiểm thử: `mcp/test/weknora.test.mjs` (ngưỡng đúng 200.000 ký tự đi manual, dài hơn đi file, tên tệp).

## 0.6.3 — Pháp chế nạp văn bản pháp luật theo lệnh trực tiếp, không cần thẻ Kanban (cần migration 0037, khởi động lại eos-mcp, cài lại skill)
Chủ sở hữu muốn nhắn thẳng cho agent pháp chế (Telegram) để nạp văn bản, không phải tạo việc trên Dẹo Work. Trước đây mọi công cụ `eos_law_*` bắt buộc `task` và thẻ đang chạy.
- **Việc thường trực** (`agent.app_law_standing_enable`, chủ sở hữu/quản trị bật một lần cho công ty): việc `law_ingest` có `scope.standing = true`, trạng thái `in_progress` nên không bao giờ sinh thẻ Kanban. Hủy việc để tắt.
- `eos_law_save`, `eos_law_save_from_source`, `eos_law_ingest`, `eos_law_mark`, `eos_law_list`: `task` không bắt buộc; thiếu thì máy chủ dùng việc thường trực (`agent.mcp_law_standing()`), báo rõ khi chưa bật hoặc agent được bật ở nhiều công ty. Có `task` thì hành vi như cũ.
- Chỉ các hàm pháp luật và ghi nhận tải Drive (`agent.mcp_upload_begin`) chấp nhận việc thường trực, qua `agent._law_agent`; `agent._agent_for_task` không đổi nên các công cụ khác (nộp kết quả, tiến độ, bình luận…) vẫn đòi thẻ, agent không đóng được việc thường trực. Nhật ký (`core.audit_log`, `kb.law_sources`) vẫn ghi theo mã việc.
- Skill `nap-van-ban-phap-luat` 1.2.0: mục "Lệnh trực tiếp" (bỏ trống task, trả lời báo cáo ngay trong trò chuyện, chỉ nạp/đánh dấu).
- Kiểm thử: `db/test_law.sql` (7b), `mcp/test/e2e.mjs` (gọi không task). E2E web: việc định kỳ `skip_holidays = false` để không hỏng vào thứ Bảy/CN.

## 0.6.2 — Wiki và tóm tắt WeKnora viết tiếng Việt (khởi động lại eos-mcp; không migration)
Lần nạp thử thật đầu tiên vào KB dự án có Wiki (T-104, 15 tài liệu) sinh 20 trang Wiki toàn tiếng Trung. WeKnora chọn ngôn ngữ xử lý tài liệu theo `WEKNORA_LANGUAGE` → header `Accept-Language` → mặc định `zh-CN`; máy chủ MCP không gửi header nên mọi prompt Wiki ("Write ALL names… in {{.Language}}") nhận tiếng Trung, lấn át dòng hướng dẫn trong `wiki_config`.
- Máy khách WeKnora (`mcp/src/weknora.mjs`) gửi `Accept-Language: Vietnamese` ở mọi lệnh gọi (WeKnora đưa nguyên mã lạ vào prompt); đổi được bằng `WEKNORA_DOC_LANGUAGE`.
- `deploy/weknora/*.txt`: thêm dòng NGÔN NGỮ (tiếng Việt) cho Wiki dự án, trang tổng quan và Wiki pháp luật (repo khớp cấu hình đã đặt trên KB `phap-luat`, `tieu-chuan`).
- Vận hành (không trong mã): eos-mcp tin thêm chứng chỉ trung gian GlobalSign RSA OV SSL CA 2018 (`NODE_EXTRA_CA_CERTS`) vì `g7.cdnchinhphu.vn` gửi thiếu chuỗi chứng chỉ, làm `eos_law_save_from_source` không tải được tệp Công báo.

## 0.6.1 — Nạp văn bản pháp luật dài: máy chủ tự tải nguyên văn (cần migration 0036, khởi động lại eos-mcp, cài lại skill)
Lần nạp thử thật đầu tiên (T-94, một luật ~137.000 ký tự) bị chặn: `eos_law_save` bắt agent chép lại toàn văn qua tham số, trong khi `web_extract` cắt ở ~100.000 ký tự và worker `eos-*` không có công cụ đọc tệp.
- **`eos_law_save_from_source`** (phạm vi `law_ingest`, chỉ `phap-che`): agent truyền `file_url` (tệp DOCX/DOC/PDF/HTML toàn văn trên nguồn chính thống) và thông tin nhận diện; máy chủ kiểm thông tin và quyền trước khi tải, tải (≤ 30 MB, timeout, tự xử lý chuyển hướng và kiểm lại tên miền ở mỗi chặng, chặn IP nội bộ), nhận dạng loại tệp theo nội dung, chuyển Markdown bằng `pipeline/law_convert.py` (venv của runner; không OCR). Trọng tâm là cấu trúc: `#` Chương/Phụ lục, `##` Mục, `###` Điều; khoản và điểm mỗi cái một đoạn, không thụt lề; bảng giữ dạng bảng; không số trang, tiêu đề/chân trang của bản in; đoạn bị cắt khi sang trang được nối lại; văn bản dẫn chiếu ghi vào front matter `dan_chieu` và đầu nội dung nạp KB. từ chối trang scan, bản lỗi font TCVN3/VNI và tệp không chứa số hiệu, rồi lưu như `eos_law_save`. Kết quả trả số điều, số ký tự, đoạn đầu/cuối để agent đối chiếu trước khi nạp. Tên miền tải: `LAW_FILE_DOMAINS` (mặc định nguồn chính thống + `*.chinhphu.vn`, `*.cdnchinhphu.vn`).
- **Migration 0036:** `agent._law_ctx` và `agent.mcp_law_list` nhận thẻ ở trạng thái `todo` (cầu nối ghi `running` chậm vài giây sau khi worker đã chạy, làm lần gọi `eos_law_*` đầu bị từ chối).
- Skill `nap-van-ban-phap-luat` 1.1.0: mặc định dùng `eos_law_save_from_source`, giữ `eos_law_save` cho văn bản ngắn; thêm mục "Giới hạn công cụ với văn bản dài" (bài học agent tự ghi ở lần nạp thử, đã chỉnh: không dùng trình xem trung gian làm nguồn).

## 0.6.0 — Agent Quản trị dữ liệu: ảnh, Wiki, 20 bước, pháp luật, bảo trì Wiki (chưa triển khai; cần migration 0031–0035, skill mới, WeKnora v0.9.0)
Z2 đã cài lại Windows 11 (bản Linux, `~/work/deo-sync`, runner Z2 và cron sao lưu đã mất): xem `prompts/70-handoff-z2-windows.md`. Đã có trong bản này (mã, test, tài liệu): máy chủ MCP, CSDL, skill, tài liệu. Pipeline, benchmark OCR, ảnh và front matter mới đã làm ở Pha 1–3 (xem các mục bên dưới). **Còn lại** (Pha 8, cần máy thật): chuyển runner lên VPS 169, cài Tesseract kèm `vie` best, nâng WeKnora (`docs/20` mục 1; triển khai: `prompts/60-trien-khai-v06.md`).
- **Kho tri thức:** `ensureKb` sao chép `indexing_strategy`, `wiki_config`, `vlm_config` từ KB mẫu (`WEKNORA_TEMPLATE_KB`, mặc định đề xuất `_mau-du-an`); thiếu trường thì bỏ qua, WeKnora cũ từ chối thì tạo lại bằng cấu hình lõi. `eos_kb_ingest` nạp **ảnh** ≤ 10 MB (`knowledge/file`, 409 = đã có) và ghi `custom_metadata` (`drive_link`, `duong_dan`, `buoc`, `giai_doan`); WeKnora cũ (v0.8.x) không có metadata thì ghi log một lần, không làm lỗi tệp.
- **Mã bước 01–20:** `kb.file_steps` + công cụ `eos_project_tag_step` (migration 0033; stage `data_quality`, chỉ `quan-tri-du-lieu`); `doc.records.buoc` + `eos_catalog_upsert` nhận `buoc` (0032).
- **Luồng văn bản pháp luật (`phap-che`):** phạm vi mã `law_ingest` (chỉ `phap-che`, ràng buộc bằng trigger), `kb.law_sources`, công cụ `eos_law_save` (kiểm nguồn chính thống `LAW_SOURCE_DOMAINS`), `eos_law_ingest` (KB bật Wiki, chống nạp trùng), `eos_law_mark` (chỉ đánh dấu, **không xóa**), `eos_law_list`; việc do chủ sở hữu/quản trị tạo (Dự án → Nạp văn bản pháp luật, `app_law_task_create`); migration 0031, `deploy/setup_law.sql`.
- **Bảo trì Wiki:** việc định kỳ mang agent và phạm vi chỉ đọc (`work.recurrences.agent_code/scope`, migration 0034): `wiki_lint` (quan-tri-du-lieu, hằng tuần) và `law_review` (phap-che, hằng tháng); `deploy/setup_wiki_maintenance.sql` tạo 2 mẫu **không bật sẵn**; `ops/wiki_lint.py` + fixture làm bộ kiểm tham chiếu; quy tắc gộp trang ở `deploy/weknora/*.txt`.
- **Agent và skill:** agent `ks-kinh-te-xd` (tắt khi mới tạo); skill mới `so-do-20-buoc`, `tra-cuu-phap-luat`, `nap-van-ban-phap-luat`, `qlda-chuan-bi`, `qlda-thuc-hien`, `qlda-ket-thuc`, `bao-tri-wiki`, `ra-hieu-luc-phap-luat`; cập nhật `kb-quan-tri-du-lieu` 1.1.0, `ho-so-danh-muc` 1.1.0, `dieu-phoi-du-an` 1.1.0 (giai đoạn `buoc_20_kiem`, giao việc `buoc_NN`), `enterprise-os-guide` 1.4.0, `ra-soat-phap-che` 1.1.0; playbook `project-intake` thêm giai đoạn 6 (migration 0035). Các skill 20 bước là **bản khung cần duyệt**, không chứa số hiệu pháp luật.
- Hạ tầng: `deploy/eos-runner.service` (VPS 169); `scripts/check_skills.py` (`make test-skills`); `scripts/check_migrations_v06.sh` thay cho kiểm riêng từng migration; `issue_agent_token.sh` in phạm vi mã.
- Mặc định chờ Tùng xác nhận: KB mẫu `_mau-du-an`; tài khoản rclone ai666; mã bước cột `doc.records.buoc`; KB pháp luật dùng chung `phap-luat`/`tieu-chuan`; ảnh nạp hết sau khi nén; `wiki_lint` thứ Hai, `law_review` ngày 1; allowlist `ks-kinh-te-xd` chỉ ID Telegram của Tùng.
- Tài liệu: `docs/20`, cập nhật `docs/11`, `12`, `13`, `17`; `prompts/60-trien-khai-v06.md`.
- **Pipeline hồ sơ dựng lại bằng Python (`pipeline/`, Pha 1):** `deo-sync` (bash + rclone) đã mất cùng bản Linux của Z2 nên được dựng lại theo hợp đồng với runner và MCP: `python -m pipeline fetch|run|push`; tải/đẩy Drive bằng Drive API (OAuth `GOOGLE_*`, không cần rclone) hoặc `--source-dir` (Drive for Desktop trên Z2). Chạy trên Windows và Linux. Đầu ra chuẩn hóa: front matter `drive_link`, `duong_dan` (đường dẫn gốc, dấu `/`), `md5`, `so_trang`, `ocr_conf_tb`, `buoc: ""`, `giai_doan: ""` (thay `drive_url`, `source_path`, `sha256` của bản cũ); PDF theo từng trang với dấu `[[trang N]]`; mục lục có thêm mục Cần soát, Lỗi, Không chuyển đổi, Đã đổi tên; tên tệp an toàn cho Windows; không tải dwg/dgn/video/nén/tệp thiết kế. OCR trang scan và ảnh: Pha 2–3.
- **OCR và ảnh (Pha 2–3):** benchmark trên 20 trang scan A4 thật: Tesseract `vie` 3,1 giây/trang, RAM ~0,3 GB, giữ ~29% chữ có dấu; PP-OCRv5 `vi` ~42 giây/trang, RAM ~5,8 GB và PP-OCRv6 ~105 giây/trang, chỉ giữ 13–17% chữ có dấu (bảng ký tự 44–46/134 chữ Việt). **Chọn Tesseract `vie` bản best.** Pipeline OCR từng trang (trang có lớp chữ lấy chữ, trang scan render rồi OCR), trang dưới 0,80 vào "Cần soát", `ocr_conf_tb`; ảnh nén JPEG ≤ 2000 px/q85/≤ 10 MB, HEIC đổi JPEG giữ ngày chụp EXIF, đầu ra cạnh tệp `.md`. `pipeline/bench/` (CER, lỗi dấu, số tiền/số văn bản sai, giây/trang, RAM). Cần `TESSERACT_CMD`/`TESSDATA_DIR` (Linux: `apt install tesseract-ocr`, dữ liệu best tải thủ công).
- **Runner:** gọi `python -m pipeline` thay `bash fetch_drive.sh`/`run_project.sh` và `rclone`; `DEO_SYNC_DIR` mặc định `pipeline/` trong repo; `WORK_DIR` đặt được; đọc danh sách tệp đã đẩy từ `push/<slug>.json`. `deploy/eos-runner.service` bỏ rclone, dùng venv. CI thêm job `pipeline` (ubuntu-24.04 + LibreOffice). Lưu ý: `RCLONE_REMOTE` không còn tác dụng.

## 0.5.0 — Tạo việc nâng cao: 11 tính năng (chưa triển khai; cần migration 0030, skill 1.3.0, cron nhắc việc)
- Đính kèm link Drive lúc tạo; mẫu việc; nhân bản việc (kèm việc con); phụ thuộc "B chờ A" (chặn Chờ duyệt/Xong khi A còn mở, báo khi hết chờ); gõ nhanh một dòng; nhắc hạn riêng từng việc (job 10 phút); tạo hàng loạt (dán danh sách/CSV, ≤ 100); tạo từ tin nhắn Zalo/Telegram qua Mai (skill 1.3.0, `eos_task_save` nhận `tags`); nhãn + gợi ý nhãn + lọc theo nhãn; cảnh báo trùng khi gõ tên; việc định kỳ hằng năm, kết thúc không bao giờ / đến ngày / sau n lần.
- Chi tiết, giới hạn và việc cần làm sau triển khai: docs/19.

## 0.4.0 — Giao diện Nocturne giai đoạn 4: thông báo, việc định kỳ, chi tiết việc, tạo việc bằng AI (chưa triển khai; cần migration 0026–0029)
- Chuông thông báo (giao việc, nhắc tên, bình luận, duyệt, xong, đề xuất AI); việc định kỳ (job ngày); checklist + mẫu, người theo dõi, nhật ký đổi gì, thời lượng, menu `@`; tạo việc bằng AI giao cho Mai (`eos_task_propose` chỉ đề xuất, người dùng xác nhận); phóng to Gantt/Mindmap.
- Skill `enterprise-os-guide` 1.2.0 (quy trình thẻ phân tích yêu cầu). Mai bật nhận thẻ ở chế độ nội bộ. Lịch ngày/Google Calendar tạm dừng theo quyết định.

## 0.3.0 — Giao diện Nocturne giai đoạn 3: phần còn lại của thiết kế (chưa triển khai)
- Tổng quan (chỉ số, mục tiêu tuần, dự báo, burndown), Nhân sự (tải, KPI, xuất CSV), trang Dự án (Kanban/Danh sách sửa tại chỗ/Mindmap/Gantt), nhóm Sắp tới/Bất cứ lúc nào/Hoàn thành/Backlog, Cài đặt (màu chủ đạo đã đo WCAG AA, mật độ, mục tiêu tuần), mobile (vuốt trái, nhấn giữ chọn nhiều, Eisenhower thu gọn, tab chi tiết, bottom sheet). Không đổi CSDL. Phần cần backend: docs/18.

## 0.2.9 — Giao diện Nocturne 2b/2c: Eisenhower và Lịch (chưa triển khai; cần migration 0025)
- Cờ Quan trọng/Khẩn cấp + ngày bắt đầu (migration 0025: `work.tasks.important/urgent`, `app_task_save`, `_task_json`); trang Eisenhower kéo thả/menu đổi cờ; trang Lịch Tháng/Tuần/Timeline; form giao việc có hai cờ và ngày bắt đầu. Thêm test DB và web e2e (22 bước).

## 0.2.8 — Giao diện Nocturne giai đoạn 2a: chi tiết việc và form giao việc (chưa triển khai)
- Panel chi tiết việc theo thiết kế (820px, chip, cột phải, trao đổi dạng chat có nhãn AI, việc con có tiến độ, đánh dấu bị chặn, hủy việc); việc mở đồng bộ URL (`?t=`), sao chép link.
- Form giao việc: "Thêm chi tiết", Ctrl+Enter, phím N. Không đổi CSDL/API. Chi tiết và phần còn thiếu: docs/18.

## 0.2.7 — Giao diện Nocturne (giai đoạn 1, chưa triển khai)
- Token Nocturne sáng/tối (mặc định tối), font Inter, hệ mã hoá trạng thái và ưu tiên, avatar AI vuông có nhãn "AI", dòng việc mới, sidebar 3 nhóm, topbar có tìm kiếm, tab dưới mobile 5 mục và màn Thêm. Không đổi CSDL.
- `design/`: gói thiết kế tham chiếu (không phải mã production). Tiến độ và khoảng cách dữ liệu: docs/18.

## Chưa phát hành
- `scripts/issue_agent_token.sh --revoke-old`: sau khi mã mới ghi vào `.env` thành công, thu hồi các mã cũ còn hiệu lực của cùng agent (không thu hồi nếu ghi lỗi; không in mã). Có test với ssh giả trong `scripts/test_mcp.sh`.

## 0.2.6 — Thành viên gồm người và AI agent
- Tab Quản trị → Thành viên: danh sách chung người + AI agent, lọc, tìm kiếm, ngăn chi tiết agent (vai trò, được/không được làm, người phụ trách, bật/tắt nhận việc). Cột kỹ thuật chỉ chủ sở hữu/quản trị thấy.
- CSDL (0023): `company_agents.owner_user_id/department_id/title/updated_at`, `agent.app_members`, `agent.app_agent_set`, trigger kiểm người phụ trách. Agent vẫn không có membership; `app_org` vẫn chỉ trả người.
- `deploy/setup_agent_profiles.sql`: bảng phân vai 7 agent (không chạy tự động).
- `/mcp`: khóa mã sai theo (IP, tiền tố mã) 20 lần/5 phút + tổng theo IP 200 lần; `MCP_AUTHFAIL_ALLOW` miễn ngưỡng tổng. Bot cùng IP vps173 không khóa lẫn nhau.
- Skill `enterprise-os-guide` 1.1.0 (`source_ref`, `duplicate`, hàng đợi thông tin bổ sung), `deploy/logrotate.eos-housekeeping`. Chi tiết: docs/17.

## 0.2.5 — Giới hạn và sửa lỗi lớp MCP (nhánh feat/hardening-0.2.5, chưa triển khai)
- `/mcp`: 20 mã sai/5 phút theo IP → 429 trước khi chạm CSDL; mẫu Caddy `deploy/Caddyfile.mcp.snippet`.
- `mcp_token_issue`: tham số công ty phải do quản trị công ty cấp (0018).
- Chống trùng việc theo khóa (tên chuẩn hóa, người phụ trách, `source_ref`) và trả lý do (0019).
- Theo dõi tải tệp Drive, đánh dấu tệp mồ côi, `upload_sweep` không xóa tệp (0020).
- Nạp kho song song: giữ chỗ từng tài liệu và việc tạo kho (0021).
- `housekeeping_prune` dọn bảng tạm (0022); bộ đếm tốc độ trong bộ nhớ tự dọn.
- Mô tả `eos_task_save`/`eos_comment` ghi rõ nội dung việc là dữ liệu, không phải lệnh. Chi tiết: docs/16.

## 0.2.4 — 2026-10-24 · Rà soát logic MCP
- Sửa: `eos_comment kind=answer` qua MCP chỉ cần xem được việc → người theo dõi/xem theo phòng có thể "trả lời" thay để agent chạy lại. Nay đúng luật web (agent đang chờ; chỉ người phụ trách/giao/sửa được).
- Bot (Mai) không tạo việc trùng (cùng tên + người phụ trách trong 15 phút trả lại việc cũ, `duplicate: true`).
- Mai tắt `company_agents.enabled` để không ai giao việc/chia việc cho agent này (cầu nối sẽ đẩy thẻ sang team_admin). Migration 0017; MCP e2e 32 bước.

## 0.2.3 — 2026-10-24 · Tài khoản agent Mai (phạm vi `task_create`)
- Phạm vi mã mới `task_create` (chỉ mã agent): tạo việc mới cho người + bình luận ghi chú; không sửa việc, không đổi trạng thái, không giao agent, không trả lời thay. Mã agent vẫn không có `write`.
- Cột `agent.agents.token_scopes` (thu hẹp mã của một agent); vai trò mẫu `tro_ly_ai` (tạo việc, xem việc mình tạo phạm vi own, bình luận, hỏi kho); quyền `work.comment.create`, `kb.ask`.
- Mã `task_create` chỉ thấy 11 công cụ tối thiểu; `agent._web_me` chấp nhận agent có `task_create`; `mcp_task_save` chặn sửa/đổi trạng thái/giao agent ở lớp CSDL. Migration 0016; kiểm thử MCP 31 bước.

## 0.2.2 — 2026-10-24 · Hợp nhất Ever Teams → Enterprise OS
- Gỡ Ever Teams: dừng 14 container (giữ volume), Caddy `teams.*` chuyển hướng về Enterprise OS, gỡ MCP/plugin/skill/persona Ever khỏi `team_admin`, `ks-kinh-te-xd`, `ops-admin` (`ops/hermes_remove_everteams.py`, có sao lưu); nhập 21 việc Ever vào EOS.
- Bản tin ngày/tuần từ EOS (`eos_company_digest`, `ops/eos_report.py`) thay cron Ever; cron Ever tạm dừng.
- Công cụ MCP mới: `eos_list_members`, `eos_task_save`, `eos_company_digest` (18 công cụ). Migration 0014, 0015 (đóng lượt chạy workflow khi việc xong).
- Skill `enterprise-os-guide` cho Mai/ks; `scripts/issue_user_token.sh`.
- Tài liệu: `docs/13` (kiểm kê, luồng chuẩn), `docs/14` (so sánh kế hoạch, đề xuất), `prompts/50` (prompt tổng hợp báo cáo); cập nhật `prompts/00-MASTER.md`.

## [0.2.1] — 2026-10-23

### Đổi
- **Logo mới**: ô tổ ong (Tổ Ong) có người và AI agent (tia sáng) cạnh nhau, dấu duyệt đỏ son ở góc. Component `Logo.jsx`, bản vector `web/public/logo.svg`, favicon SVG, bộ icon PNG (192, 512, apple-touch, maskable).
- Tên hiển thị của giao diện: **Enterprise OS | AI agent and Human collab platform** (thay "Dẹo Work"): tiêu đề trang, thanh bên, màn đăng nhập, manifest cài đặt ứng dụng.

### Thêm
- **"Phải duyệt" trong cửa sổ Giao việc**: ô "Duyệt kết quả" có hai lựa chọn: *Không cần duyệt (nộp là xong)* và *Phải duyệt (chờ duyệt, được duyệt mới hoàn thành)*; chọn phải duyệt thì chọn "Ai duyệt". Mỗi công ty có sẵn ba quy trình: **Người giao duyệt**, **Trưởng phòng duyệt**, **Quản trị công ty duyệt** (tạo tự động, không cần quản trị dựng trước). Trước đó ô này chỉ có "Không cần duyệt" vì công ty chưa có quy trình nào.
- Bước duyệt mới **"Người giao việc"** (`approver_kind = 'creator'`, cũng chọn được khi tạo quy trình tùy biến). Người nộp không tự duyệt: khi người giao cũng là người làm thì trưởng phòng (hoặc quản trị nếu phòng chưa có trưởng phòng) duyệt thay.
- **Trạng thái duyệt của việc** `work.tasks.approval_status`: `none` · `pending` (chờ duyệt) · `approved` (đã duyệt) · `rejected` (bị trả lại). Hiện ở ngăn chi tiết ("Duyệt: …· chờ duyệt / đã duyệt / bị trả lại").
- **Ràng buộc ở CSDL**: việc gắn quy trình chỉ chuyển sang Xong khi `approval_status = 'approved'` (trigger `tasks_need_approval`), kể cả khi ai đó cập nhật trực tiếp. Không đổi quy trình khi việc đang chờ duyệt hoặc đã xong.
- Migration `0010`.

### Sửa
- **Việc đứng yên sau khi người trả lời agent** (T-37): agent chạy lại rồi chặn lần nữa (ở đây vì người phụ trách chưa thiết lập thư mục Drive nên không lưu được .docx), nhưng sự kiện bị bỏ qua nên Dẹo Work không hiện câu hỏi/lý do mới và việc cứ "Đang làm". Hai lỗi chồng nhau: khóa sự kiện của cầu nối trùng khóa lượt trước (nay có `epoch` tăng mỗi lần gửi câu trả lời), và thẻ vẫn ở trạng thái "chặn" sau khi trả lời nên lần chặn kế tiếp bị coi là "không đổi" (nay thẻ chuyển "đang chạy" ngay khi trả lời). Migration `0013`; test CSDL và test cầu nối.
- **Thư mục Drive đã khai báo nhưng chưa kiểm tra (`pending`) không dùng được** (T-37): chưa có tiến trình nào chuyển trạng thái sang `ok`, nên mọi agent lưu tệp cho người đó đều bị chặn mãi. Nay các công cụ lưu Drive (`eos_save_to_drive`, `eos_draft_document`, `eos_project_save_report`) chấp nhận `pending`, và nếu agent không ghi được (403/404) thì báo rõ: chia sẻ thư mục quyền Người chỉnh sửa cho tài khoản agent. Chỉ `none` (chưa khai báo) và `error` bị chặn.
- Cửa sổ Giao việc cảnh báo khi giao agent cho người chưa thiết lập thư mục Drive.
- **Việc đã Xong nhưng không có kết quả / không có nút mở kết quả** (T-37): người dùng bấm "Nộp kết quả" ngay lúc agent đang hỏi lại, việc bị đóng không có kết quả nào và agent bị bỏ rơi. Nay: (1) việc đang giao cho agent **không còn nút nộp** (người trả lời agent, chờ agent nộp, hoặc bỏ giao agent ở Sửa); CSDL cũng chặn; (2) nộp việc phải kèm **tóm tắt kết quả hoặc tài liệu/link**; (3) ngăn chi tiết việc đã xong/chờ duyệt có khối **Kết quả**: tóm tắt và các nút **"Mở: <tên tệp>"** cho mọi tài liệu, link và tệp báo cáo; không có kết quả thì nói rõ. Migration `0012`.
- Ngăn chi tiết: lời của agent không còn hiện là "Người dùng"; bỏ dòng "chạy trên agent:…".
- **Kết quả của agent không nhìn thấy được**: danh mục hồ sơ (`doc.records`) không có màn hình nào, và kết quả/tóm tắt của việc đã xong chỉ nằm trong phần trao đổi. Nay có hộp **Kết quả** ở thẻ dự án (nút "Xem kết quả"): tổng quan và kết quả từng việc của lần chạy, danh mục hồ sơ theo nhóm (số hiệu, ngày, giá trị, link tệp nguồn), báo cáo và tài liệu agent lưu, kho tri thức; ngăn chi tiết việc có mục **Kết quả** khi việc đã xong hoặc chờ duyệt. Migration `0011` (`agent.app_project_results`).
- `agent.mcp_submit` (nộp qua MCP của người) với việc có quy trình trước đây đặt Chờ duyệt mà **không mở yêu cầu duyệt**, nên không ai duyệt được; nay đi qua cùng động cơ duyệt (`agent._approval_start`).

## [0.2.0] — 2026-10-22

### Thêm
- **Quy trình nạp hồ sơ dự án** (`docs/12`): từ một thư mục Drive, hệ thống lập dự án, giao việc gốc cho Điều phối, **điều phối chia việc cho các agent theo kỹ năng và ghi phạm vi (`scope`) từng việc vào CSDL** (`agent.task_scopes`), người theo dõi (người thật) phụ trách và duyệt. Màn hình Dự án có **Nạp hồ sơ dự án**, thẻ dự án hiện tiến độ lần chạy, ngăn chi tiết việc hiện phạm vi.
- Agent kiểu **runner** (`agent.agents.executor`): dịch vụ trên Z2 tự nhận việc qua MCP (không qua hộp thư đi/Kanban), chạy pipeline `deo-sync` (tải, Markdown + OCR, mục lục), đẩy Markdown lên Drive, đăng ký tệp, hỏi người nạp WeKnora. `runner/eos_z2_runner.py`, `deploy/eos-z2-runner.service`, `scripts/issue_runner_token.sh`.
- Công cụ MCP: `eos_project_scope`, `eos_project_files`, `eos_project_read` (đọc Markdown trong đúng thư mục của lần chạy, kiểm theo CSDL), `eos_catalog_upsert` (danh mục hồ sơ `doc.records`), `eos_project_save_report`, `eos_runner_claim/report/setup`; `eos_delegate` nhận `scope`. Phạm vi mã `project` và `runner` (chỉ mã agent).
- **Agent Hermes nạp kho tri thức WeKnora**: công cụ MCP `eos_kb_ingest` (phạm vi mã `ingest`, chỉ agent module kb, chỉ trong việc `stage=kb_ingest` giao đúng agent đó). Máy chủ MCP trên vps169 giữ khóa WeKnora (`WEKNORA_BASE_URL`, `WEKNORA_API_KEY` trong `mcp/.env`), tạo KB của dự án nếu chưa có (sao chép cấu hình từ KB mẫu), nạp tối đa 20 tệp Markdown/lần qua `knowledge/manual`, bỏ mục lục và tệp đã nạp, ghi `kb.sources`. Hermes trên vps173 không thấy khóa (`DEO-INGEST-RULE` vẫn đúng). Migration `0009`.
- Skill Hermes: `dieu-phoi-du-an`, `ho-so-danh-muc` (Văn thư), `ra-soat-phap-che`, `kb-quan-tri-du-lieu`; `deploy/setup_project_workflow.sql`.
- Migration `0008`; bảng `agent.workflows`, `workflow_runs`, `task_scopes` (111 bảng). `make test-runner`; nghiệm thu **A9** (runner Z2 nhận việc qua MCP, chặn và hỏi người khi gặp giai đoạn lạ); `make audit` kiểm mã runner chỉ có phạm vi `runner` và mã người không có phạm vi dành riêng cho agent.

### Sửa
- `scripts/install_skill.sh`: bản skill cũ được sao lưu **ngoài** cây skills (`<profile>/skill-backups/`). Trước đó để `.bak.<giờ>` cạnh skill nên Hermes thấy hai skill trùng tên và mọi thẻ Kanban của profile hỏng (`kanban_skills_unavailable`), phát hiện ở lần chạy thật đầu tiên.

### Đổi
- `agent.delegate`: việc con trong một lần chạy bắt buộc có `scope`. Trả lời câu hỏi của thẻ runner đưa thẻ về sẵn sàng (không gửi lệnh sang cầu nối Hermes). Huỷ việc của runner không tạo lệnh hủy cho cầu nối.
- Mã agent hiện có được cấp thêm phạm vi `project` (migration 0008, không cần đổi mã trong profile).

### Hạn chế
- `phap-che` chưa có profile Hermes; trợ lý Mai chưa được nối; xem `docs/12`.

## [0.1.0] — 2026-10-22

### Thêm
- **Dẹo Work trên lược đồ 108 bảng** (`docs/10`): đưa giao diện quản lý dự án và công việc cũ (`legacy/deo-work`, React + HeroUI + Tailwind, chế độ tối, di động) lên Tổ Ong, chạy ở `/app`. Màn hình Hôm nay, Việc (danh sách và Kanban, lọc, tìm, ngăn chi tiết, việc con, link Drive), Duyệt (con dấu, nhiều bước), Báo cáo, Quản trị (thành viên, mã mời, phòng ban, quy trình duyệt, dự án), Tài khoản (thư mục Drive, Kết nối AI, giao diện sáng/tối). Trang agent cũ được gộp: **Kết nối AI** nằm ở Tài khoản; **Agent và MCP** (cầu nối, agent, mã MCP, nhật ký gọi) là tab trong Quản trị cho người quản trị hệ thống; kết quả agent nộp hiện trong Duyệt và ngăn chi tiết (chấp nhận hoặc trả lại).
- **Mã mời** như thiết kế cũ: link mời hoặc nhập mã sau khi đăng nhập Google; mã gắn vai trò, phòng ban, email, số lượt, hạn; trưởng phòng chỉ mời thành viên vào phòng mình.
- **Vai trò mẫu và quyền** (`owner`, `admin`, `member`; trưởng phòng = `is_dept_head`) và **động cơ duyệt nhiều bước** (1–6 bước: trưởng phòng, quản trị, chủ sở hữu, người cụ thể) trên `core.approval_*`; `agent.accept_result` nay mở yêu cầu duyệt khi việc của agent có quy trình (trước đó trả `to_approval` mà không làm gì).
- Migration `0006` và `0007` (dự án), `db/61_app.sql`: hàm `agent.app_*` (jsonb vào, jsonb ra, kiểm quyền trong hàm), `core.invites.dept_head`, gán vai trò cho thành viên hiện có.
- **Tab Dự án** trong thanh điều hướng: danh sách dự án kèm tiến độ; thêm, cài đặt (mô tả, trạng thái, người quản lý, ngày, Drive), thành viên dự án và xóa dự án. Bỏ tab Dự án trong Quản trị. Migration `0007` (`app_project_save` mở rộng, `app_project_member_set/remove`, `app_project_delete`, `_can_manage_project`).
- `make ui` dựng giao diện; CI kiểm bản dựng `web/public` khớp mã nguồn `web/ui`.

### Đổi
- Máy chủ web (`web/src`) viết lại thành API JSON bảng trắng + phục vụ giao diện React dựng sẵn; bỏ trang HTML dựng ở máy chủ. Đăng nhập Google nay chuyển về màn đăng nhập của ứng dụng (`#/login?e=…`) thay vì trang HTML riêng. Phông chữ tự lưu.
- CSP: `style-src` thêm `'unsafe-inline'` (thư viện giao diện đặt `style` theo phần tử); `script-src` vẫn chỉ `'self'`. `make audit` báo cảnh báo; A8 kiểm script-src chặt.
- Thu hồi quyền `web_svc` với `web_login`, `web_me`, `web_create_task`, `web_task`, `web_cancel_task`, `mcp_my_tasks`, `mcp_my_day`, `mcp_comment`, `accept_result`, `reject_result` (thay bằng `app_*`; hàm cũ còn trong CSDL).
- Cấu hình web: `API_RATE_PER_MIN` (mặc định 600/phút/người) thay `WRITE_RATE_PER_MIN`; thêm `AGENT_DRIVE_EMAIL`, `MCP_URL`.

### Sửa
- Caddy: gốc `work.enterpriseos.bond/` chuyển sang `/app/` (trước đó chỉ trả chữ "Enterprise OS"); sửa cú pháp `redir` thiếu `*` làm `/app` và `/` không chuyển hướng; đường lạ trả 404. A8 kiểm các chuyển hướng này.

### Hạn chế
- Chưa có tiến trình kiểm tra thư mục Drive của người dùng (trạng thái chỉ dừng ở "đã lưu"); xem `docs/10`.

## [Chưa phát hành]

## [0.0.5] — 2026-10-20

### Thêm
- **Giao diện web `/app`** (`web/`, `docs/10`): hộp việc, tạo việc giao agent, duyệt kết quả agent (chấp nhận hoặc trả lại có lý do), trả lời câu hỏi của agent, kết nối AI (cấp/thu hồi mã MCP), quản trị (agent, cầu nối, mã MCP, nhật ký gọi MCP). Đăng nhập Google chỉ cho người đã có trong `core.users`; phiên cookie ký HMAC; CSRF; CSP chặt; giới hạn tốc độ. Web chỉ gọi hàm `SECURITY DEFINER` qua vai trò `web_svc`. `deploy/eos-web.service`, `deploy/eos-web.env.example`, `deploy/Caddyfile.web.snippet`; `make test-web` (24 bước, Google giả lập kèm kiểm PKCE) và kịch bản nghiệm thu A8.
- Migration `0005`: vai trò `web_svc`, hàm `agent.web_*`.
- `make audit` (`scripts/security_audit.sh`): kiểm toán bảo mật chỉ đọc theo checklist `docs/06`, nay gồm cả giao diện web và quyền hàm CSDL; `scripts/security_accepted.txt` ghi rủi ro đã được chủ sở hữu chấp nhận (ngày, người, lý do).
- `make restore-drill` (`scripts/restore_drill.sh`): diễn tập khôi phục tự động, giải mã trên vps169 (mật khẩu sao lưu không rời máy), đối chiếu số bảng, số dòng, hàm và trigger với CSDL thật.

### Sửa
- **Quyền hàm schema `agent`**: `REVOKE ALL … FROM PUBLIC` ở giữa `db/60_agent.sql` bỏ sót các hàm tạo sau đó (từ v0.0.0: `mcp_*`, `delegate`, `mcp_token_issue_agent`; thêm các hàm ở migration 0001-0004), nên `agent_bridge` gọi được cả những hàm đó. Migration `0005` thu hồi lại cho toàn schema; `test_agent.sql` khẳng định không hàm nào cho PUBLIC chạy và cầu nối chỉ gọi 4 hàm.
- `docs/06`: checklist ghi trạng thái thật, liên kết tới kiểm tra tự động; thêm mục giao diện web, lưu ý cổng 8644 và Caddy thiếu `rate_limit`.
- `web_task` trả đủ báo cáo của agent (độ tin cậy, rủi ro còn lại, việc tiếp theo, kiểm tra, nguồn) cho màn hình duyệt.

## [0.0.4] — 2026-10-20

### Thêm
- **Văn thư AI soạn dự thảo công văn và quyết định theo NĐ 30** (`docs/09`): skill Hermes `nd30-van-thu` (`deploy/hermes-skills/`), công cụ MCP `eos_draft_document` (dựng `.docx` ở máy chủ, lưu Drive người phụ trách, gắn vào việc), phạm vi mã `draft` chỉ cho agent module `doc`, hàm SQL `mcp_agent_drive_target` và `mcp_agent_register_file`, migration `0003`. Phụ thuộc mới `docx@9.9.0` (ghim, không script cài đặt). `scripts/install_skill.sh`.
- Kiểm thử: `mcp/test/vanban.test.mjs` kiểm thông số thể thức trên XML của tệp (12 bài) và 5 bước e2e mới; ví dụ của skill được kiểm hợp lệ.

### Sửa
- `setup_agents.sql`: agent `van-thu` nạp skill `nd30-van-thu`.
- **Nhật ký ghi nhầm người thay vì agent** (phát hiện bởi A7): `agent._mcp_actor()` trả `agent:<mã>` khi lời gọi đến từ agent (migration `0004`); trước đó tệp do Văn thư AI soạn gắn vào việc với actor `user:<người phụ trách>`. Có kiểm thử.
- Nhật ký gọi MCP của `eos_draft_document` ghi thêm `cap_ky`, `ngay_dien`, `du_thao` (không ghi nội dung).
- Nghiệm thu: kịch bản **A7** (Văn thư soạn công văn đủ thông tin; thiếu thông tin thì hỏi, không bịa, không tạo tệp).

## [0.0.3] — 2026-10-20

### Thêm
- Kịch bản nghiệm thu **A6 Chia việc con** (`make acceptance`).

### Sửa
- **Báo cáo bị từ chối khi `confidence` do LLM điền sai dạng** (phát hiện bởi A6; worker nộp `1` và `high`): migration `0002` thêm `agent._norm_confidence` và trigger `reports_norm_confidence` chuẩn hóa về `cao|trung_binh|thap` (giá trị lạ → NULL). Trước đó `ingest_event` lỗi 23514, cầu nối thử lại vô hạn và việc không bao giờ Xong. Nội dung thẻ nêu rõ giá trị hợp lệ. Có kiểm thử trong `db/test_agent.sql`.
- `docs/05`: lệnh `unblock` thủ công đặt `--board` đúng chỗ; thêm 3 dòng xử lý sự cố mới.
- `scripts/acceptance.sh`: một kết nối SSH dùng chung (`ControlMaster`) và `dbq` tự thử lại khi `ssh` trả 255 (một cổng chập chờn ở lượt đầy đủ đầu tiên); lượt đầy đủ sau đó 43/44, riêng cổng chập chờn đạt ở lượt chạy lại.

## [0.0.2] — 2026-10-20

### Thêm
- **Nghiệm thu tự động trên máy thật** (`make acceptance`, `scripts/acceptance.sh`, `scripts/acceptance/mcp.mjs`): 5 kịch bản (vòng đời, quyền MCP, làm lại, hủy việc, chịu lỗi), tự dọn dữ liệu thử; hướng dẫn ở `docs/03` §7.1.
- Thư mục `db/migrations/` với migration đầu tiên `0001_cancel_outbox.sql` (bảng ghi phiên bản `core.schema_migrations` đi cùng 0.1.0).

### Sửa
- **Hủy việc không dừng thẻ Kanban** (phát hiện bởi kịch bản A4): thêm trigger `agent.tasks_cancel` phát `agent.outbox` kind=`cancel` (thẻ đã chạy) hoặc hủy lệnh `dispatch` chờ (thẻ chưa tạo). Có kiểm thử trong `db/test_agent.sql`; đã áp lên CSDL thật bằng migration 0001.

## [0.0.1] — 2026-10-20

Triển khai lần đầu lên máy thật (Z2, VPS 169, VPS 173) và nghiệm thu đầu–cuối.

### Sửa
- **Cầu nối ↔ Hermes thật** (`bridge/`, nhánh `fix/real-hermes`; kiểm chứng trên Hermes 0.22.1, `docs/07`): `--board` đứng trước động từ; tự tạo board khi chưa có; đọc `show --json` đúng chỗ (`task.status`, `latest_summary`, `runs[-1].metadata`, `events[blocked].payload.reason`); đối soát không dùng `updated_at`; thêm `plugin.yaml` cho plugin; `fake_hermes.py` khớp dạng thật; thêm `bridge/test/test_fixtures.py` + mẫu thật `bridge/test/fixtures/`. Hook `claimed` không bắn từ profile `eos-*` (chạy ở dispatcher của profile `default`): bù bằng đối soát 60 s (`docs/07` A13). Cầu nối phát `claimed` ngầm một lần trước `blocked`/`completed` để việc luôn qua Đang làm; unit đặt `PYTHONUNBUFFERED=1` (nhật ký không bị đệm).
- `deploy/setup_agents.sql`: agent `thu-thu` đổi thành `quan-tri-du-lieu` (profile `eos-quan-tri-du-lieu`, module `kb`); thêm `phap-che` giữ chỗ (`specialist`, module `doc` tạm vì cột `module` không cho để trống, `max_level` 0, tắt) cho đến khi được định nghĩa. Cập nhật tài liệu và prompt liên quan. Dữ liệu giả của bộ kiểm thử cầu nối vẫn dùng `thu-thu` (chỉ là mẫu).

### Thêm
- Kiểm chứng toàn bộ giả định Hermes Kanban trên Hermes 0.22.1 (`docs/07`); nghiệm thu: giao việc → thẻ → hỏi lại → trả lời → báo xong → chấp nhận; ghi Drive thật; khôi phục sao lưu thử (108 bảng).

## [0.0.0] — 2026-10-19

Bản nền đầu tiên: lược đồ, lớp AI agent, máy chủ MCP, cầu nối Kanban, tài liệu. **Chưa chạy trên máy thật.**
Dự án đặt tên Tổ Ong (eos-hive), tách ra từ chuỗi thiết kế PA1 → Dẹo Việc → Dẹo Work → Enterprise OS.

### Thêm
- **CSDL** (`db/`, PostgreSQL 16): 108 bảng, 5 view, 7 schema — `core` (tổ chức, người, quyền, duyệt nhiều cấp, tệp, nhật ký), `work` (việc, việc con, bình luận), `doc` (công văn đến–đi theo NĐ 30, kho hồ sơ), `hr` (chấm công, đơn từ, phép, lương, KPI), `crm` (khung), `kb` (Kho dữ liệu chung, ánh xạ WeKnora), `agent` (lớp AI agent).
- **Lớp AI agent** (`db/60_agent.sql`, 15 bảng): danh mục agent (điều phối, phân hệ, chuyên môn), mức tự chủ L0–L3 cho 19 hành động, xác nhận L2 (hết hạn sau 3 ngày), thẻ Kanban, hộp thư đi, sự kiện chống trùng, báo cáo hoàn thành có hợp đồng, làm lại tối đa 2 lần, chia việc (tối đa 8 việc con, 2 tầng, có thứ tự, thẻ tổng hợp), mã MCP, nhật ký MCP, ghi Drive.
- **Máy chủ MCP** (`mcp/`, Node 22): Streamable HTTP không trạng thái; 15 công cụ cho agent cá nhân, 3 công cụ cho worker agent; 6 chủ đề hướng dẫn; 2 lời nhắc. Mã `eos_` + 48 hex, chỉ lưu băm SHA-256, hạn ≤ 365 ngày, ≤ 5 mã/người, giới hạn 120 lần/phút.
- **Cầu nối Hermes Kanban** (`bridge/`, Python 3): hộp thư đi → `hermes kanban`; hook → `agent.ingest_event`; đối soát 10 phút. Kèm plugin Hermes `eos_bridge`.
- **Triển khai** (`deploy/`): đơn vị systemd cho MCP và cầu nối, mẫu biến môi trường, đoạn Caddy, `setup_agents.sql` (4 agent: Điều phối, Văn thư, Nhân sự, Quản trị dữ liệu; kèm Pháp chế giữ chỗ, tắt), `mint_bridge_jwt.py`.
- **Kiểm thử**: `test_schema.sql`, `test_agent.sql`, MCP đầu–cuối 16 bước (Drive giả lập), cầu nối 7 bước (PostgREST thật, Hermes giả lập). Script chạy được trên máy bất kỳ có Postgres (`scripts/`), kèm CI GitHub Actions.
- **Tài liệu** (`docs/`): tổng quan, kiến trúc, hướng dẫn phát triển, sổ tay vận hành, hướng dẫn sử dụng theo vai trò, xử lý sự cố, bảo mật, các giả định cần kiểm chứng. Gói prompt triển khai cho Claude Code (`prompts/`).
- **Tham chiếu cũ** (`legacy/`): web app Dẹo Work và PWA Dẹo Việc, viết cho lược đồ `work` đời PA1; chưa chuyển sang lược đồ 108 bảng.

### Đã biết còn thiếu (không phải lỗi, là chưa làm)
- Chưa có RPC cho app web, chính sách RLS, dữ liệu khởi tạo (giai đoạn 1). Chưa có màn hình web cho hộp việc của agent.
- Chưa có OAuth cho MCP: chỉ dùng mã Bearer, nên chưa nối được Claude.ai / ChatGPT bản web.
- Chưa có công cụ MCP hỏi Kho dữ liệu chung (cần API WeKnora). `agent.routing_rules` và `agent.routines` mới có bảng, chưa có bộ kích hoạt.
- **Cầu nối chưa thử với Hermes thật.** Dạng JSON của `hermes kanban show --json`, tham số hook và cách cài plugin là giả định — xem `docs/07-gia-dinh-can-kiem-chung.md`.
- Phân vùng `core.audit_log` chỉ có 2026 và 2027, không có phân vùng mặc định: từ 01/01/2028 ghi nhật ký sẽ lỗi nếu chưa tạo (docs/03 §4.1).
- Số liệu thuế, bảo hiểm trong `hr.payroll_settings` phải do kế toán nhập theo quy định hiện hành.
