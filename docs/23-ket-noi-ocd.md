# 23 · Kết nối OpenConstruction Design (OCD ↔ eos-hive ↔ ERP)

OpenConstruction Design (OCD, AGPL, bản mới nhất 2.0.3 ngày 15/12/2026) là trình soạn thảo BIM mở. Công ty **không fork** OCD hay ERP: cài bản phát hành, dùng nguyên các giao diện chúng có sẵn.
Mô hình đi một chiều: **SketchUp/ETABS → IFC → OCD (Z2) → bản sửa đổi trên ERP → người chấp nhận → ERP tính lại dự toán, tiến độ, khối lượng**.

## Kiến trúc

```
Kỹ sư / agent thiết kế ──SketchUp, ETABS──▶ IFC trong Drive (G:\My Drive\… trên Z2)
                                               │
 việc eos (agent do-boc, runner Z2) ──────────▶ runner/ocd.py ──ddc CLI (không cửa sổ)──▶ info · check · quantities · tool (chỉ đọc)
                                               │                                         └──▶ ddc publish → .ddcrev
                                               └──HTTP ddc-erp-link/1 (khóa ddcl_ 30 ngày)──▶ ERP /api/v1/design/projects/{id}/revisions  (trạng thái shared)
agent du-toan (Hermes) ──eos_erp_mcp_read design_*──▶ eos-mcp ──Bearer khóa MCP ERP──▶ ERP /api/v1/design/mcp  (tác động lên dự toán)
                       ──eos_erp_propose propose_design_revision_decision──▶ (đề xuất)  ──▶ Cường bấm Apply/chấp nhận trong ERP (cổng G3)
                                                                                             └─▶ ERP tính lại dự toán theo quy tắc VN (deploy/erp/ocd)
```

- **Hai đường độc lập.** Agent Hermes trên vps173 không cần Z2: chúng đọc mô hình đã lên ERP qua MCP của mô-đun Design. Runner trên Z2 chỉ lo phần cần tệp mô hình (đọc, kiểm, đóng gói, đẩy lên).
- **`ddc tool` = cùng danh mục công cụ mà MCP của OCD phục vụ** (MCP của cửa sổ OCD chỉ nghe `127.0.0.1:47621`, khóa gắn với phiên cửa sổ, nên agent ở máy khác không gọi thẳng được). Runner chỉ chạy công cụ **đọc** loại `cli`. Công cụ ghi (vẽ, sửa mô hình) phải làm trong cửa sổ OCD trên Z2, nơi mọi thay đổi của agent nằm trong bản nháp chờ người bấm Apply.
- **Không có đường nào để agent chấp nhận bản sửa đổi, công bố dự toán hay xóa.** Runner đẩy bản sửa đổi ở trạng thái `shared`; quyết định là của người (đề xuất `propose_design_revision_decision` chỉ là đề xuất).

## Những gì ERP 20.9 có sẵn (đọc từ mã nguồn, mô-đun `backend/app/modules/design`)

| Thành phần | Chi tiết |
| --- | --- |
| Liên kết trình soạn thảo | ERP tạo tệp `.ddclink` (`ddc-link/1`, mã dùng một lần, **5 phút**) cho người có quyền publish. Đổi mã ở `POST /api/v1/design/link/exchange` lấy khóa `ddcl_…` **30 ngày, một dự án**. |
| Đẩy bản sửa đổi | Giữ khóa `POST /projects/{id}/lock`, tải `.ddcrev` (multipart `package`, ≤ 2 GiB) `POST /projects/{id}/revisions`, nhả khóa `DELETE /projects/{id}/lock`. Header `X-DDC-Link: 1`, `Authorization: Bearer ddcl_…`. |
| Chấp nhận | `POST /revisions/{id}/accept` chỉ người (chủ dự án, admin, manager): tính lại dự toán, tiến độ, khối lượng; tùy cài đặt dự án thì soạn lệnh thay đổi. |
| MCP Design | `POST /api/v1/design/mcp`, cùng khóa MCP của ERP, **tắt mặc định** (`OE_DESIGN_MCP_ENABLED`). 7 công cụ đọc: `design_get_project`, `design_get_brief`, `design_list_revisions`, `design_get_job`, `design_get_revision_impact`, `design_get_estimate`, `design_extract_brief_draft`. 4 đề xuất: `propose_design_brief_values`, `propose_design_revision_decision`, `propose_design_estimate_rules`, `propose_design_generation`. |
| Quy tắc dự toán | `ddc-rules/1`: chọn cấu kiện theo `ifc_class`/`type_key`/vật liệu/tầng, đọc khối lượng, tìm đơn giá trong cơ sở giá của vùng dự án bằng `cost_query`. Bộ mẫu chỉ có **DE, US**; bộ Việt Nam của công ty: `deploy/erp/ocd/vn_nha_o_tt38.json` (16 quy tắc, công tác TT38, đã qua bộ kiểm `rules.validate_document` của ERP). Cài bằng `POST /projects/{id}/estimate/rules` (người quản lý dự án, đăng nhập); ERP tạo một BOQ riêng cho dự toán theo mô hình, **không đụng BOQ hợp đồng**. |
| Sinh mô hình trên máy chủ | Tùy chọn `OE_DESIGN_DDC_CLI` (đường dẫn `ddc` Linux trong container). Chưa bật. |

Trước bản này `eos_erp_propose` liệt kê 4 tên sai (`propose_revision_decision`, `propose_estimate_rules`, `propose_generation`, `propose_design_brief_values` gửi nhầm đường `/mcp`); đã sửa theo tên thật của ERP 20.9.

## Runner: ba giai đoạn OCD (`runner/ocd.py`)

Việc giao cho agent runner (ví dụ `do-boc`) ghi tham số trong **mô tả việc**, mỗi tham số một dòng (hoặc trong `scope` của quy trình dự án):

```
stage: ocd_publish
model: G:\My Drive\VinaCopper_Phú Hải\Khu đất Đại Bái\Nhà biệt thự\99_AGENT\mo-hinh\KT-dot1.ifc
erp_project: 3375c606-…            (bỏ trống nếu runner chỉ liên kết một dự án ERP)
message: Mô hình kiến trúc đợt 1 từ SketchUp
```

| `stage` | Làm gì | Kết quả |
| --- | --- | --- |
| `ocd_check` | IFC → `.ddc` riêng (`ddc open <ifc> --export ddc:1.7 <out>`; tệp gốc chỉ đọc), `ddc info`, `ddc check`, `ddc tool quantities` theo hạng mục / loại / tầng | Bình luận bảng khối lượng + số phát hiện kiểm tra; JSON đầy đủ trong `WORK_DIR/ocd/T-<id>/` |
| `ocd_publish` | Như trên, rồi `ddc publish --ifc` → `.ddcrev`, đẩy lên ERP (trạng thái `shared`) | Mã bản sửa đổi; dừng và hỏi nếu mô hình còn **lỗi** kiểm tra (người trả lời "vẫn đẩy" để bỏ qua), chưa có liên kết, hay người khác đang giữ khóa |
| `ocd_tool` | Khối ```` ```json [{"tool": "query_elements", "args": {"filter": "category=wall"}}] ``` ```` — tối đa 40 công cụ **chỉ đọc** | Kết quả từng công cụ trong bình luận |

Giới hạn an toàn: tệp mô hình phải nằm trong `OCD_ROOTS`; chỉ đuôi `.ddc/.ifc/.ifczip`; lệnh ngoài chạy bằng danh sách đối số; `.ddclink` có `erp_url` khác `OCD_ERP_URL` bị xóa mà không gửi mã; khóa `ddcl_` chỉ nằm trong `OCD_TOKENS` (600), không lên Enterprise OS, không vào log; ERP trả 401 thì khóa bị xóa và runner hỏi lại người.

**Liên kết một dự án ERP (người làm, 30 ngày một lần):** đăng nhập ERP bằng tài khoản có quyền publish → mở dự án (ví dụ Biệt thự Đại Bái, PRJ-2026-0001) → mô-đun Design → nút mở bằng trình soạn thảo desktop (ERP tải về tệp `.ddclink`; tên nút có thể khác theo ngôn ngữ giao diện) → chép vào `OCD_LINKS_DIR` trên Z2 **trong 5 phút**. Runner đổi mã ở vòng hỏi việc kế tiếp (≤ 30 giây) và xóa tệp. Khóa đứng tên người tạo liên kết (bản sửa đổi ghi người đó là người đẩy).

## Triển khai (theo thứ tự; bước có ★ cần chủ sở hữu đồng ý vì chạm máy thật)

1. ★ **ERP (vps169)**: thêm vào biến môi trường của container backend ERP (tệp env mà `/opt/apps/openconstructionerp/docker-compose*.yml` đọc): `OE_DESIGN_MCP_ENABLED=true`, `OE_DESIGN_PUBLIC_URL=https://erp.enterpriseos.bond`. Khởi động lại ERP (~3,5 phút mới healthy). Kiểm: `tools/list` ở `/api/v1/design/mcp` bằng khóa MCP có `design_list_revisions`. Bản vá 1 dòng `erp_chat/tools.py` vẫn giữ (docs/22).
2. ★ **eos-mcp (vps169)**: đưa bản này lên, khởi động lại `eos-mcp`. Không có migration.
3. ★ **Quy tắc dự toán VN cho dự án**: với tài khoản quản trị ERP: `POST /api/v1/design/projects/<id dự án ERP>/estimate/rules` với nội dung `deploy/erp/ocd/vn_nha_o_tt38.json` (JWT đăng nhập; khóa API/MCP không làm được). Cường điền hàm lượng thép, hệ số ván khuôn có nguồn khi có hồ sơ kết cấu.
4. **Z2**: nâng OCD 2.0.0 → **2.0.3** (Z2 đang ở 2.0.0). Kiểm `ddc tool list` và `ddc publish --help` chạy (bản phát hành có tính năng `ai` và `link`).
5. **Runner đo bóc trên Z2** (Windows: Python 3.11+, chạy bằng Task Scheduler "khi đăng nhập" hoặc NSSM):
   - Mã agent: `EOS_RUNNER_ENV=~/.config/eos-hive/runner-do-boc.env scripts/issue_runner_token.sh vps169 90 do-boc` (từ máy có ssh vps169), chép tệp sang Z2.
   - Thêm vào `runner-do-boc.env`: `OCD_DDC=C:\Apps\OpenConstructionDesign\OpenConstructionDesign-v2.0.3\ddc.exe`, `OCD_ROOTS=G:\My Drive\VinaCopper_Phú Hải\Khu đất Đại Bái` (nhiều thư mục cách nhau bằng `;`), `OCD_LINKS_DIR=C:\EOS\ocd-links`, `OCD_TOKENS=C:\EOS\ocd-tokens.json` (NTFS: chỉ tài khoản chạy runner đọc được), `WORK_DIR=C:\EOS\work`.
   - Chạy: `set EOS_RUNNER_ENV=…\runner-do-boc.env && python runner\eos_z2_runner.py` (`--once` để thử một việc).
   - Bật agent `do-boc` trong `company_agents` (đang tắt từ `setup_agents_xd.sql`).
6. **Thử khói (Đại Bái)**: tạo việc cho `do-boc` với `stage: ocd_check` trên một IFC trong `99_AGENT` → xem bình luận khối lượng → liên kết ERP (mục trên) → việc `stage: ocd_publish` → agent `du-toan` đọc `design_get_revision_impact` và đề xuất quyết định → Cường chấp nhận trong ERP → `design_get_estimate` có dòng.

## Chưa làm / giới hạn

- Runner Z2 chưa gọi Claude Code: phần "AI vẽ mô hình" (công cụ ghi qua MCP cửa sổ OCD, người bấm Apply) vẫn là thao tác có người ngồi trước Z2. Bước sau: giai đoạn runner chạy `claude -p` với MCP `ddc-editor` cho việc của `tk-kien-truc`, `tk-ket-cau-mep`.
- Chuyển IFC → `.ddc` bằng `ddc open … --export ddc:1.7` (thử 16/12 trên Z2 với IFC do `ddc new` tạo; `ddc run` kịch bản rỗng báo "the script created nothing"). Chưa thử với IFC thật từ SketchUp/ETABS.
- Liên kết lần đầu khi dự án chưa có bản sửa đổi: `POST /link/code` với `action: "new"` (`open` cần `revision_id`, ERP trả 422).
- Trên Windows `chmod 600` không có tác dụng: siết quyền thư mục chứa `OCD_TOKENS` và runner.env bằng `icacls` (chỉ tài khoản chạy runner, SYSTEM, Administrators). Tệp .cmd chạy runner đặt `PYTHONUTF8=1` để đọc đúng đường dẫn có dấu.
- Khớp đơn giá tự động của ERP là tìm theo chữ (`cost_query`); hạng mục không khớp được gắn cờ `cost_no_match`, không đoán. Đơn vị `100m2`/`tấn` của TT38 ERP tự quy đổi khi cùng gốc đơn vị.
- ERP không phát webhook khi bản sửa đổi được chấp nhận qua đề xuất; agent đọc lại `design_list_revisions`.

## Nhật ký triển khai 16/12/2026 (vps169, Z2)

| Bước | Kết quả | Sao lưu / gỡ |
| --- | --- | --- |
| ERP: `OE_DESIGN_MCP_ENABLED`, `OE_DESIGN_PUBLIC_URL` trong `docker-compose.override.yml` (bản vá erp_chat giữ nguyên) | `/api/v1/design/mcp` 32 công cụ; `/api/v1/mcp/` vẫn chạy; healthy sau ~5 phút | `/opt/apps/openconstructionerp/docker-compose.override.yml.bak-20261216` → chép đè, `docker compose up -d app` |
| eos-mcp lên 6481e65 | `design_list_revisions` Đại Bái trả `[]` | `/opt/backup/eos-code-pre-ocd-202612160800.tgz` → giải nén vào /opt/apps, `systemctl restart eos-mcp` |
| Quy tắc VN vào dự án ERP Đại Bái (3375c606…) | 16 quy tắc, BOQ riêng `38cf0d9d…` | xóa BOQ đó trong ERP |
| OCD 2.0.3 trên Z2 (`C:\Apps\OpenConstructionDesign\OpenConstructionDesign-v2.0.3`, sha256 khớp) | ddc chạy; MCP `ddc-editor` trỏ cổng cửa sổ, không cần sửa | bản 2.0.0 còn nguyên |
| Runner `do-boc` (`C:\EOS\eos-hive`, Task Scheduler "EOS runner do-boc", `C:\EOS\run-runner-do-boc.cmd`, log `C:\EOS\work\runner-do-boc.log`); bật `agents.active` + `company_agents.enabled` (Valnex) | `--once` idle; mã tiền tố `eos_9722c5b2`, 90 ngày | `/opt/backup/do-boc-rows-20261216.jsonl`; `Unregister-ScheduledTask`, đặt lại active/enabled = false, thu hồi mã |
| Liên kết ERP (`action: new`, tài khoản admin) | khóa `ddcl_` trong `C:\EOS\ocd-tokens.json` | tự hết hạn sau 30 ngày |

Chưa thử khói `ocd_check`: thư mục Đại Bái chưa có IFC. Skill `du-toan-erp` 1.2.0 chưa cài lên vps173.
